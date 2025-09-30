import click, pytest, sys
from flask.cli import with_appcontext, AppGroup

from App.database import db, get_migrate
from App.models import User, StudentProfile, EmployerProfile, Position
from App.main import create_app
from App.controllers import (
    create_user,
    get_all_users_json,
    get_all_users,
    initialize,
)

# Import our internship controllers
from App.controllers.positions import create_position, list_positions
from App.controllers.shortlist import (
    staff_shortlist_student,
    employer_respond_shortlist,
    get_student_shortlists,
)

app = create_app()
migrate = get_migrate(app)

'''
Database init
'''
@app.cli.command("init", help="Creates and initializes the database")
def init():
    initialize()
    print('database initialized')


'''
User Commands
'''
user_cli = AppGroup('user', help='User object commands')

@user_cli.command("create", help="Creates a user")
@click.argument("username", default="rob")
@click.argument("password", default="robpass")
def create_user_command(username, password):
    create_user(username, password)
    print(f'{username} created!')

@user_cli.command("list", help="Lists users in the database")
@click.argument("format", default="string")
def list_user_command(format):
    if format == 'string':
        print(get_all_users())
    else:
        print(get_all_users_json())

app.cli.add_command(user_cli)


'''
Test Commands
'''
test = AppGroup('test', help='Testing commands') 

@test.command("user", help="Run User tests")
@click.argument("type", default="all")
def user_tests_command(type):
    if type == "unit":
        sys.exit(pytest.main(["-k", "UserUnitTests"]))
    elif type == "int":
        sys.exit(pytest.main(["-k", "UserIntegrationTests"]))
    else:
        sys.exit(pytest.main(["-k", "App"]))

app.cli.add_command(test)


'''
Internship Platform Commands
'''
internship_cli = AppGroup('intern', help='Internship Platform commands')

@internship_cli.command("seed-demo", help="Seed demo users, profiles, and a sample position")
def seed_demo():
    with app.app_context():
        if User.query.filter_by(username='staff1').first():
            click.echo("Demo already seeded.")
            return
        # Staff
        staff = User(username='staff1', email='staff1@example.com', role='staff')
        staff.set_password('pass')
        # Employer
        employer_user = User(username='employer1', email='hr@example.com', role='employer')
        employer_user.set_password('pass')
        # Students
        student1 = User(username='student1', email='s1@example.com', role='student')
        student1.set_password('pass')
        student2 = User(username='student2', email='s2@example.com', role='student')
        student2.set_password('pass')
        db.session.add_all([staff, employer_user, student1, student2])
        db.session.commit()

        # Profiles
        emp_prof = EmployerProfile(user_id=employer_user.id, company_name="Acme Ltd", contact_email="hr@acme.example")
        sp1 = StudentProfile(user_id=student1.id, name="Alice")
        sp2 = StudentProfile(user_id=student2.id, name="Bob")
        db.session.add_all([emp_prof, sp1, sp2])
        db.session.commit()

        # Position
        pos = Position(
            employer_id=emp_prof.id,
            title="Software Intern",
            description="6 month internship",
            skills="python,sql",
            capacity=1,
        )
        db.session.add(pos)
        db.session.commit()

        click.echo("Seeded demo data: staff1/pass, employer1/pass, student1/pass, student2/pass")

@internship_cli.command("list-positions", help="List open internship positions")
def cli_list_positions():
    with app.app_context():
        pos = list_positions(open_only=True)
        for p in pos:
            click.echo(f"[{p.id}] {p.title} (company: {p.employer.company_name}) status={p.status} capacity={p.capacity}")

@internship_cli.command("shortlist-student", help="Staff shortlists a student for a position")
@click.argument("staff_username")
@click.argument("position_id", type=int)
@click.argument("student_username")
def cli_shortlist(staff_username, position_id, student_username):
    with app.app_context():
        staff = User.query.filter_by(username=staff_username).first()
        student = User.query.filter_by(username=student_username).first()
        if not staff or not student:
            click.echo("User not found")
            return
        s = staff_shortlist_student(staff, position_id, student)
        click.echo(f"Shortlisted student_id={s.student_id} to position_id={s.position_id} (shortlist id={s.id})")

@internship_cli.command("employer-respond", help="Employer accepts/rejects a shortlisted student")
@click.argument("employer_username")
@click.argument("shortlist_id", type=int)
@click.argument("action")
def cli_employer_respond(employer_username, shortlist_id, action):
    with app.app_context():
        emp = User.query.filter_by(username=employer_username).first()
        if not emp:
            click.echo("Employer not found")
            return
        accept = action.lower() in ['accept','yes','y']
        sl = employer_respond_shortlist(emp, shortlist_id, accept=accept)
        click.echo(f"Shortlist {sl.id} status={sl.status}")

@internship_cli.command("student-view", help="Student views their shortlisted positions and status")
@click.argument("student_username")
def cli_student_view(student_username):
    with app.app_context():
        u = User.query.filter_by(username=student_username).first()
        if not u:
            click.echo("Student not found")
            return
        rows = get_student_shortlists(u)
        if not rows:
            click.echo("No shortlists")
            return
        for r in rows:
            click.echo(f"Shortlist[{r.id}] Position[{r.position.id}] {r.position.title} - status={r.status}")

app.cli.add_command(internship_cli)
