# Isolated Learning Environments and the Rule Against Testing on Real Data

> **Chapter:** Basic Operations  
> **Module:** DATABASE_FUNDAMENTALS

When learning SQL, testing an UPDATE statement, verifying a migration, or practicing record deletion, learners need a database they can modify and even break without affecting real operations. If a production connection is used by mistake, a poorly written statement can alter records in bulk, cause data loss, propagate side effects to other systems, or cause service disruption.

An **isolated learning environment** is a system created specifically for learning and experimentation, with its own dedicated database, accounts, data, configuration, and network boundaries. This environment must be clearly identifiable, privilege-restricted, and reproducible or removable through a defined procedure.

The central principle of this lesson is **never run experiments, exercises, unverified migrations, or destructive operations on real data**. Use synthetic data generated for learning purposes. Even a copy of production data with a few masked fields may still contain identifying information, secrets, or data relationships that allow re-identification; therefore, never arbitrarily copy real data to a personal machine, sandbox, or learning environment.

This lesson covers separating local, test, staging, and production environments; creating an isolated database; building synthetic data; managing accounts and secrets; verifying connection targets; practicing SQL/migrations/backups in a sandbox; and handling cases where you discover you are connected to the wrong system.

## Learning Objectives

After this lesson, you can:

1. Explain why a learning environment must be separated from production and environments containing real data.
2. Distinguish local, test, development, staging, and production by purpose, privileges, and data type.
3. Create a dedicated sandbox database using a container or local DBMS.
4. Generate synthetic data with valid structure that does not represent real people.
5. Separate connection strings, accounts, secrets, and privileges across environments.
6. Establish network boundaries and verify database identity before running commands.
7. Practice SELECT, INSERT, UPDATE, DELETE, DDL, and migrations safely in a sandbox.
8. Create backups and test restores using synthetic data.
9. Design guardrails, review processes, and CI checks to avoid accidentally running commands against production.
10. Recognize the limits of rollback, masking, and staging when assessing data risk.

## 1. Why Not Experiment on Real Data?

### 1.1. A Learning Statement Can Cause Real Consequences

Practice exercises often include operations such as:

- UPDATE to modify data.
- DELETE to test filter conditions.
- DROP or ALTER to understand schema structure.
- Running migrations to add, rename, or drop columns.
- Testing transactions, locks, and concurrent access.
- Importing/exporting data.
- Creating indexes, triggers, views, or stored procedures.
- Checking access privileges and account configuration.

These operations are valid in a learning environment. On a real system, they can corrupt records, interfere with active transactions, alter privileges, cause data loss, or create heavy load.

A statement missing a WHERE clause can affect every row:

```sql
-- Dangerous example if run by mistake on a real database:
UPDATE students
SET status = 'INACTIVE';
```

Learning intent does not reduce the impact of a statement. Practice statements on a synthetic database, verify the number of affected rows, and only operate on a confirmed environment.

### 1.2. Real Data Carries Its Own Risks

Production data may contain:

- Full names, email addresses, phone numbers, and street addresses.
- Identifiers, academic records, or activity history.
- Payment details, contracts, or financial data.
- Tokens, password hashes, credentials, or sensitive technical data.
- Relationships between records that identify an individual even if several fields are masked.

This data can leak through terminals, dump files, screenshots, logs, notebooks, shell history, backups, or repositories. Copying real data to a less protected machine expands the risk surface.

### 1.3. Rollback Is Not a License to Test on Production

Some people assume they can start a transaction, test a command, and then ROLLBACK, thinking nothing is risky. This mindset is unsafe because:

- Not every operation executes inside a transaction or can be rolled back in every DBMS.
- Some DDL statements, administrative tasks, or system operations have their own commit rules.
- Sequences, files, messages, emails, webhooks, or external services may not be undone along with the transaction.
- A test query can still lock rows, consume CPU/I/O, or increase latency.
- The operator might forget to rollback, commit by mistake, or run on a different connection.
- The commit outcome may be ambiguous if the connection drops during confirmation.

Rollback is a transaction-control tool inside a sandbox; it does not replace safe environment boundaries.

## 2. Environments and Usage Boundaries

Environment names may vary across organizations, but their purposes must be clearly separated.

| Environment | Purpose | Appropriate Data | Typical Privileges |
|---|---|---|---|
| **Local / learning** | Learning, testing SQL, exploring schemas | Synthetic data | Broad privileges inside a private sandbox |
| **Test / CI** | Automated testing, regression | Reproducible fixtures and synthetic data | Privileges granted by the test harness, only in the test DB |
| **Development** | Feature development | Synthetic data | Restricted development privileges |
| **Staging** | Release rehearsal and integration verification | Synthetic data or separately approved datasets | Near-production privileges with strict controls |
| **Production** | Serving real users and business operations | Real data governed by policy | Least-privilege runtime access; changes require a formal process |

### 2.1. Local / learning

This is the appropriate place for SQL exercises, testing indexes, creating tables, dropping schemas, and inspecting errors. Learners should spin up their own database or container, using a localhost port and synthetic data.

The environment can be recreated whenever needed. Deleting data in the sandbox must be intentional, with the exact project/volume verified before running commands.

### 2.2. Test / CI

Each test run should have its own dedicated database or schema created from deterministic migrations and fixtures. After execution, the environment can be destroyed and recreated.

Do not let automated test suites connect to a shared development database, and certainly never use production credentials. A test must fail-fast if the target database cannot be determined.

### 2.3. Development

Development serves daily programming work and may be shared by multiple people. Therefore, privileges to drop or reset an entire database can affect others. Teams should agree on conventions for per-user or per-feature schemas/branches, database naming, and reset procedures.

### 2.4. Staging

Staging helps verify configurations and integration flows close to production. However, staging is not automatically a safe environment if it contains a copy of real data or has privileges to connect to real systems.

Use synthetic data. If an organization grants an exception to use transformed data, that requires an approval process, re-identification assessment, access restrictions, an expiration window, and dedicated safeguards. Learners do not grant this exception themselves.

### 2.5. Production

Production is the environment serving business operations. Exercises and ad-hoc experiments do not belong in this environment. Observing production must follow operational privileges and procedures; when investigating, prefer dashboards, controlled logs, and approved read-only queries.

Never run experimental commands, unrehearsed migrations, ad-hoc benchmarks, exploratory DELETE/UPDATE statements, or DDL operations on production.

## 3. Designing a Safe Sandbox

A useful sandbox needs clear boundaries across multiple layers, not just a renamed database.

### 3.1. Minimum Boundaries

A learning environment should have:

- A dedicated database or instance.
- A database name clearly identifiable as lab/test.
- Accounts and passwords used exclusively for the sandbox.
- Dedicated connection strings, sharing no production secrets.
- Ports bound only to localhost if access is only needed on the local machine.
- No write privileges to production or live business services.
- Synthetic data generated from scripts/fixtures.
- Separate backups that can be deleted and restored safely.
- Logs that do not contain credentials or sensitive data.
- A reset procedure that targets the exact database and volume.

### 3.2. Isolation with Containers

Containers make it easy to run a consistent DBMS without installing multiple versions directly on the host. The example below creates a local PostgreSQL instance:

```yaml
services:
  db:
    image: postgres:17
    env_file:
      - .env
    environment:
      POSTGRES_DB: learning_lab
      POSTGRES_USER: lab_owner
    ports:
      - "127.0.0.1:55432:5432"
    volumes:
      - lab_pgdata:/var/lib/postgresql/data

volumes:
  lab_pgdata:
```

Create a **.env.example** file with a dummy password intended only for the local machine:

```text
POSTGRES_PASSWORD=replace-with-a-local-only-random-password
```

Copy it to **.env**, replace the value with a random sandbox secret, and do not commit **.env** to the repository. The compose file uses **env_file** to pass variables into the container. Never reuse a password from any real environment.

The port mapping **127.0.0.1:55432:5432** binds only on the machine's loopback interface. If you omit the loopback address and publish the port on all interfaces, the database may become accessible from a broader network depending on the firewall.

### 3.3. Starting and Verifying the Container

Run the commands inside the exact directory containing the compose file and **.env**:

```powershell
docker compose up -d
docker compose ps
docker compose logs db
```

Verify that the container is in the running state as configured and the logs show no initialization errors. Then connect to the configured local port:

```text
Host: 127.0.0.1
Port: 55432
Database: learning_lab
User: lab_owner
```

This is an illustrative example. Choose an image tag supported and tested by your organization; for pipelines requiring exact reproducibility, pin the image digest as well. Do not pull the latest image uncontrollably for critical test environments.

### 3.4. Distinguishing Persistent Data from Ephemeral Data

The named volume **lab_pgdata** preserves data across container stops. This is convenient for multi-session learning, but remember that data does not automatically disappear when the container stops.

If you need an ephemeral environment, create a separate database/project or use a per-session volume. Only delete a volume after verifying the exact project and confirming the data is no longer needed. The volume deletion command is a destructive operation for local data:

```powershell
docker compose down -v
```

Only run this command inside a sandbox directory you own, after confirming the compose project and target volume. Never run a similar reset command on a shared host or project without verifying privileges and scope.

## 4. Verifying the Right Database Before Practicing

Do not rely on terminal colors, tab names, or memory to identify the environment. Before impactful operations, verify connection details directly from the DBMS session itself.

### 4.1. Checking PostgreSQL Session Identity

```sql
SELECT
    current_database() AS database_name,
    current_user AS database_user,
    inet_server_addr() AS server_address,
    inet_server_port() AS server_port,
    current_setting('server_version') AS server_version;
```

For the example sandbox, the database must be **learning_lab** and the port must match the local configuration. The server address may be NULL when using a Unix socket; understand the actual transport instead of treating NULL as an error.

### 4.2. Verifying at the Application Layer

The application can validate both the configured environment and the actual database:

```python
ALLOWED_ENVIRONMENTS = {"local", "test"}
ALLOWED_DATABASES = {"learning_lab", "learning_test"}

if settings.environment not in ALLOWED_ENVIRONMENTS:
    raise RuntimeError("This operation is allowed only in local/test")

actual_database = connection.execute(
    "SELECT current_database()"
).fetchone()[0]

if actual_database not in ALLOWED_DATABASES:
    raise RuntimeError("Unexpected database target")
```

This is an additional guardrail, not the sole security mechanism. A database name can be misconfigured or spoofed. You must verify hostname/port, credentials, network boundaries, and actual DB privileges. For other DBMSs, use the corresponding query to verify the server and database.

### 4.3. Failing Closed

If the environment or target database cannot be determined, stop the operation. Do not guess that the connection is "probably local." When information is missing, ask an administrator to verify the configuration instead of proceeding with commands.

A useful operational rule: any script that can modify data must require an explicit target confirmation, print the target in its output, and reject any environment not in the allowlist.

## 5. Generating Synthetic Data

Synthetic data is generated to simulate business structure and rules without using records of real people.

### 5.1. Synthetic Data Must Be Structurally Valid

A good fixture should respect:

- Data types and column lengths.
- Primary keys and foreign keys.
- UNIQUE, NOT NULL, and CHECK constraints.
- One-to-many and many-to-many relationships.
- Status and time distributions appropriate for the exercise.
- Edge cases such as empty strings, Unicode, leap days, and large values.

Synthetic data does not need to mirror production distributions if the goal is only learning syntax. If you need to test performance or data distribution, generate synthetic data according to a defined statistical model.

### 5.2. Simple Fixture Example

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL
        CHECK (status IN ('ACTIVE', 'PAUSED', 'COMPLETED'))
);

CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    course_name TEXT NOT NULL
);

CREATE TABLE enrollments (
    enrollment_id BIGINT PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at DATE NOT NULL,
    UNIQUE (student_id, course_id)
);

INSERT INTO students (student_id, full_name, email, status)
VALUES
    (101, 'Nguyen An Lab', 'student101@example.invalid', 'ACTIVE'),
    (102, 'Tran Binh Lab', 'student102@example.invalid', 'PAUSED'),
    (103, 'Le Chi Lab', 'student103@example.invalid', 'COMPLETED');

INSERT INTO courses (course_id, course_name)
VALUES
    (201, 'SQL Fundamentals'),
    (202, 'Database Design');

INSERT INTO enrollments
    (enrollment_id, student_id, course_id, enrolled_at)
VALUES
    (301, 101, 201, DATE '2026-01-10'),
    (302, 102, 202, DATE '2026-01-12');
```

The email domain **example.invalid** is reserved for examples and does not represent real contact addresses. Names and codes in the fixture are fictitious data. Do not replace fixtures with real student lists to make exercises look "more realistic."

### 5.3. Generating Data at Scale

When testing indexes, query plans, or pagination with many rows, you can generate synthetic data via a script or dedicated tool. Fix the seed so results are reproducible:

```python
from random import Random

rng = Random(20261215)

statuses = ["ACTIVE", "PAUSED", "COMPLETED"]

def synthetic_student(student_id):
    return {
        "student_id": student_id,
        "full_name": f"Student Lab {student_id}",
        "email": f"student{student_id}@example.invalid",
        "status": rng.choice(statuses),
    }
```

The example uses sequential names/codes to avoid accidentally generating personal information. For exercises requiring diverse names, use a fictitious dataset or a synthetic data library; check licenses, configure locale properly, and ensure no personal data is imported from external sources.

### 5.4. Do Not Use Masked Real Data as a Shortcut

Masking, tokenization, and pseudonymization can reduce direct identifiability but do not guarantee anonymous data. Combinations such as age, region, timestamps, classes, transaction history, or relationships across tables can still enable re-identification.

Therefore:

- Do not export production dumps to your local machine.
- Do not copy production backups into a sandbox.
- Do not upload real CSV files to notebooks or online services.
- Do not use screenshots containing real information as fixtures.
- Do not assume removing names/emails is sufficient.
- Only use data approved through a dedicated process if the organization has an exception; default exercises still use synthetic data.

## 6. Dedicated Accounts and Privileges for the Sandbox

Separating the database is not enough if the sandbox account still holds privileges on real systems. Each environment needs its own credentials and least privileges.

### 6.1. Separating Owner and Application Accounts

In a PostgreSQL sandbox, you can create a separate application role:

```sql
CREATE ROLE lab_app LOGIN PASSWORD 'local-only-change-this-password';

GRANT CONNECT ON DATABASE learning_lab TO lab_app;
GRANT USAGE ON SCHEMA public TO lab_app;

GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLE students, courses, enrollments
TO lab_app;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA public
TO lab_app;
```

The password in the example is only a local placeholder. In real practice, set a random password through an interactive prompt or secret store, never storing it in source code or documentation. The owner account is used for schema creation/migrations; the runtime account only holds privileges needed for the exercise.

### 6.2. Do Not Use Superuser for Applications

Superusers can bypass many protective boundaries and alter privileges, schemas, or configurations. Only use an administrative account inside the sandbox when the exercise explicitly requires it and the learner understands the scope.

For everyday applications:

- Separate the migration account from the runtime account.
- Separate read-only from read-write when business logic permits.
- Do not grant role or database creation privileges to application accounts.
- Do not reuse credentials across local, test, staging, and production.
- Rotate or revoke sandbox credentials when no longer needed.

### 6.3. File Permissions and Secrets

Protect configuration files containing passwords with appropriate filesystem permissions. Add `.env`, dump files, private certificates, and credentials to `.gitignore` per project policy. Do not pass secrets on the command line if shell history or process listings can record them; prefer a secret manager or interactive prompt.

If a secret was ever committed, deleting it from the current file is not enough; you must rotate/revoke it because Git history or artifacts may still contain the old value.

## 7. Network and Dependency Isolation

A safe sandbox must prevent accidentally sending emails, payments, webhooks, or requests to real services.

### 7.1. Open Only Necessary Network Paths

- Bind the database to localhost if only the current machine needs access.
- Do not expose the DB port to the Internet.
- Use firewalls/security groups to restrict access sources.
- Do not allow the sandbox to route to the production subnet without an approved need.
- Use clearly distinguishable DNS/hostnames for the lab.
- Do not open tunnels or port-forwards to the real DB for "learning convenience."

### 7.2. Use Mocked Services

If an exercise involves email, payments, queues, or object storage, use a mock server, local emulator, or dedicated test account. Never use production API keys.

For example, a course enrollment flow can write email events to an outbox table instead of sending real emails. A test worker can write content to the console or a fake mailbox.

### 7.3. Separating Endpoints and Configuration

Use explicit per-environment configuration:

```text
LOCAL_DATABASE_URL = connection to learning_lab on localhost
TEST_DATABASE_URL  = connection to dedicated CI database
STAGING_DATABASE_URL = managed staging secret and endpoint
PRODUCTION_DATABASE_URL = production secret provided at runtime
```

Actual values should be supplied via a secret manager or deployment environment. Never set a production endpoint as a default in `.env.example` or developer configurations.

## 8. Safe SQL Practice in the Sandbox

### 8.1. Inspect Before Modifying

Start with a SELECT to understand the scope:

```sql
SELECT student_id, full_name, status
FROM students
WHERE student_id = 101;
```

Before an UPDATE or DELETE, test the condition using a SELECT with the same WHERE clause. Verify the expected row count and primary keys. For lessons, use synthetic data and confirm the database is learning_lab.

### 8.2. Test UPDATE with a Narrow Scope

```sql
UPDATE students
SET status = 'PAUSED'
WHERE student_id = 101;
```

After the operation, read the row back to verify the result:

```sql
SELECT student_id, status
FROM students
WHERE student_id = 101;
```

In a sandbox, you can test different conditions to understand how many rows are affected. Never remove WHERE to "see what happens" on a real system.

### 8.3. Use Transactions for Exercises

```sql
BEGIN;

UPDATE students
SET status = 'ACTIVE'
WHERE student_id = 102;

SELECT student_id, status
FROM students
WHERE student_id = 102;

ROLLBACK;
```

This is a sandbox exercise. After rollback, the status must return to its pre-transaction value. Verify with a fresh SELECT.

### 8.4. DELETE and DDL

You can learn DELETE, DROP, ALTER, and TRUNCATE in a dedicated database. Before running, verify the database name, schema, privileges, and that the data can be deleted. Recreate the sandbox from migrations/fixtures after the exercise if needed.

DDL or administrative commands can have different transaction rules across DBMSs. Do not rely on the assumption that ROLLBACK always undoes every operation.

## 9. Migrations and Schema Changes

Migrations alter database structure and sometimes data. This is where broad impact easily occurs if run against the wrong environment.

### 9.1. Migration Rehearsal Workflow

A safe workflow:

1. Create a fresh sandbox from a known schema version.
2. Load synthetic fixtures.
3. Verify the target database and DBMS version.
4. Run the migration in the sandbox.
5. Inspect the schema, data, indexes, and constraints after the migration.
6. Run application tests and critical queries.
7. Test the rollback path if the migration supports one.
8. Record execution time and locking impact.
9. Destroy or retain the sandbox according to learning policy.

### 9.2. Migrations Are Not Always Reversible

For example, adding a nullable column is usually easier to undo than dropping a column that already held data. A migration can lose information if it drops/overwrites columns or changes types without preserving values.

Therefore, testing a migration on fixtures is insufficient if the fixtures lack edge-case data. Create fixtures for NULLs, long strings, Unicode, out-of-range values, and foreign key relationships.

### 9.3. Never Run Experimental Migrations Directly on Production

Before release, migrations must be reviewed, rehearsed in an appropriate environment, paired with a backup/restore plan, and scheduled within an organizational change window. Lessons and ad-hoc experiments run only in a sandbox.

## 10. Backup and Restore in a Learning Environment

A backup is a copy for recovery. Backup/restore exercises must use synthetic data and a separate restore target.

### 10.1. Creating a Sandbox Backup

PostgreSQL example:

```powershell
pg_dump -Fc -h 127.0.0.1 -p 55432 -U lab_owner -d learning_lab -f learning_lab.dump
```

Dump files must also be protected because they contain all data in the database. Even when containing only synthetic data, keep the file in the sandbox directory and out of the repository unless needed.

### 10.2. Restoring to a New Database

Create a dedicated target database, then restore:

```powershell
createdb -h 127.0.0.1 -p 55432 -U lab_owner learning_restore_test
pg_restore -h 127.0.0.1 -p 55432 -U lab_owner -d learning_restore_test learning_lab.dump
```

After restoring, check table counts, row counts, constraints, indexes, and sample queries. Never overwrite another database simply because its name looks similar.

### 10.3. Verifying Whether a Backup Is Usable

The existence of a dump file does not prove it can be restored. Actually restore it into a new database, verify integrity, and measure duration. For real systems, backup/restore procedures must follow runbooks and receive authorized approval; never use production backups as learning data.

## 11. Automated Testing and Ephemeral Databases

CI can provision a dedicated DB per job to prevent tests from interfering with each other.

### 11.1. Reproducible Fixtures

A test suite should:

- Create the schema from migrations.
- Load synthetic fixtures with a deterministic seed.
- Run tests in a dedicated database.
- Clean up data after tests or destroy the database/instance.
- Avoid depending on test execution order.
- Avoid reading data from external environments.

### 11.2. Separating Databases Per Job

If multiple CI jobs share one database, tests can delete another job's data or cause race conditions. Use a separate database/schema per job ID or a dedicated DB container, depending on platform capabilities.

Do not let pipelines share a default connection string variable that could point to staging/production.

### 11.3. Blocking Tests If the Target Is Wrong

The test harness should validate the environment and database name before running fixtures or cleanup. If it does not match the allowlist, the test must fail before sending any SQL commands. Cleanup steps must only drop schemas/databases created by that specific job.

## 12. Safety Rules Before Impactful Operations

Use a short checklist before running UPDATE, DELETE, DDL, migrations, imports, or restores:

1. **Environment:** Has local, test, or sandbox been confirmed?
2. **Server:** Do the hostname/IP and port match the lab machine?
3. **Database:** Is the database name on the allowlist?
4. **Account:** Does the user have the right privileges and dedicated credentials?
5. **Data:** Is the data synthetic rather than real data?
6. **Scope:** Which tables/rows does the statement affect?
7. **Volume:** Is the expected row count reasonable?
8. **Recoverability:** Are sandbox fixtures or backups available to recreate state?
9. **Side effects:** Will any triggers, queues, webhooks, emails, or external services be triggered?
10. **Evidence:** Is there a log or output confirming the target and result?

If any answer is unclear, stop and verify. Do not rely on a statement "looking harmless."

## 13. Guardrails for Scripts and Administrative Tools

### 13.1. Require Explicit Target Confirmation

Impactful scripts should require an explicit environment flag such as `--environment local` and reject other values. Do not infer the target from the Git branch name or machine hostname.

### 13.2. Multi-Layer Allowlist Checks

You can combine:

- Environment variable must be local/test.
- Database name must be in the sandbox allowlist.
- Host/port must match the local configuration.
- Credentials must belong to a lab account.
- Network route must not reach the production subnet.
- DB account has no privileges on production.

No single database-name check is sufficient protection. If one layer is misconfigured, another layer must still block the operation.

### 13.3. Preview Before Execution

For scripts that modify data, provide a preview or dry-run mode:

- Print the target environment and database.
- Safely display the statement/objects to be affected.
- Count the rows matching the condition.
- Require explicit confirmation when scope exceeds a threshold in the sandbox.
- Log the execution result and number of modified rows.

Dry runs should also be executed on the sandbox; even a preview SELECT on production must comply with production access privileges and procedures.

### 13.4. Do Not Treat Confirmation Prompts as the Only Boundary

Users can press the wrong key, or automation can bypass prompts. Use DB privileges, network isolation, and allowlists as technical boundaries. Prompts are only an additional reminder layer.

## 14. When You Discover You Are Connected to the Wrong Environment

If you realize your terminal or application is connected to an unintended database:

1. Immediately stop the operation you were about to run.
2. Do not run additional SQL queries to "check if it's production."
3. If you have not sent any modifying command, close the session safely and notify the responsible owner if needed.
4. If you have already sent a command, do not run additional corrective commands or rollbacks without understanding the transaction state.
5. Record the timestamp, tool, displayed target, and command sent; do not copy sensitive data into the report.
6. Notify administrators/operations following your organization's incident process.
7. Let authorized personnel assess transactions, locks, affected data, and recovery needs.
8. After resolution, fix the configuration and add guardrails to prevent recurrence.

If a transaction is definitely still open, the responsible person may decide to roll back per the runbook. However, when commit state is unclear or external side effects exist outside the DB, do not guess the outcome.

## 15. Common Mistakes

| Mistake | Why It Is Dangerous | Proper Approach |
|---|---|---|
| Using production to test a small SQL query | The statement can affect real data or load | Use a sandbox and fixtures |
| Sharing connection strings across environments | Easy to hit the wrong target when switching config | Separate secrets and endpoints |
| Only renaming the database to test | The database may still sit on a real server or have broad privileges | Verify host, port, credentials, and network |
| Copying a production dump to a laptop | Expands where sensitive data is stored | Generate synthetic data |
| Assuming masking a few columns makes data anonymous | Re-identification is possible via data combinations | Do not copy arbitrarily; exceptions require formal approval |
| Letting a lab app use superuser | A code bug can break the entire instance | Separate owner and runtime roles |
| Publishing the DB port on all interfaces | Others on the network may access it if firewall permits | Bind localhost and restrict via firewall |
| Thinking rollback undoes everything | Operations outside transactions or external DB effects remain | Test only in a sandbox |
| Sharing one database across multiple test jobs | Tests can delete or overwrite each other's data | Dedicated DB/schema/container per job |
| Restoring over an active database | Can destroy target data | Restore to a new database in the sandbox |
| Deleting volumes without checking the project | May erase needed local data or someone else's data | Confirm project and volume first |
| Relying only on confirmation prompts | Users or automation can bypass them | Enforce guardrails via privileges, network, and allowlists |
| Leaving .env or dumps in Git | Secrets and data may persist in repo history | Ignore, audit, and rotate secrets |
| Calling real emails/webhooks in tests | External side effects cannot be rolled back | Mock or use simulated endpoints |
| Assuming staging is always safe | Staging may contain real data and broad privileges | Verify data, credentials, and network |

## 16. Practice Scenario: Creating an Isolated SQL Learning Environment

You need to learn SELECT, JOIN, UPDATE, transactions, indexes, and backups using PostgreSQL.

### 16.1. Preparation

1. Create a dedicated sandbox directory in your learning workspace.
2. Create a compose file with a PostgreSQL service and a loopback port.
3. Create `.env` containing a local-only password; ensure `.env` is not committed.
4. Start the container and verify it is running.
5. Connect to `127.0.0.1:55432`, database `learning_lab`.
6. Run a query confirming the current database, user, and server version.

### 16.2. Creating Schema and Synthetic Data

Run the commands to create the `students`, `courses`, and `enrollments` tables and fixtures from Section 5. Verify:

```sql
SELECT COUNT(*) FROM students;
SELECT COUNT(*) FROM courses;
SELECT COUNT(*) FROM enrollments;
```

Expected results are 3, 2, and 2 rows respectively. Test foreign keys in the sandbox by attempting to insert an enrollment with a non-existent `student_id`; the DBMS must reject it due to the foreign key.

### 16.3. Controlled Practice

- SELECT students by status.
- JOIN students with enrollments and courses.
- UPDATE the status of a specific `student_id`.
- BEGIN, UPDATE, SELECT, ROLLBACK, and verify the data reverted.
- Create an index on a frequently filtered column and compare EXPLAIN output.
- Create a custom-format backup.
- Restore into `learning_restore_test`.
- Recount rows and run a JOIN query after restoring.

### 16.4. Boundary Verification

Before each group of operations, run the query confirming the database. Use the `lab_app` account for application queries and only use `lab_owner` when creating schemas or running migrations. Never configure production endpoints in compose files, `.env`, or IDE connection profiles.

### 16.5. Ending the Session

If you need to preserve results, save the schema and fixture scripts for reproduction; keep synthetic dumps in a controlled directory. If you want to reset, confirm the exact project and volume before deleting. Record the image version and commands used so the next session is repeatable.

## 17. Safe Learning Environment Checklist

Before starting a practice exercise:

- [ ] A dedicated database or container is created for learning.
- [ ] The database name clearly indicates it is lab/test.
- [ ] Host and port are verified; bound only to localhost where appropriate.
- [ ] Dedicated credentials, using no secrets from real environments.
- [ ] Runtime account has least privileges.
- [ ] Data consists of synthetic fixtures, not a production dump.
- [ ] No real email, payment, webhook, or live service endpoints are in test flows.
- [ ] `.env` files, secrets, and dumps are not committed to the repository.
- [ ] Scripts enforce an environment/database allowlist check.
- [ ] Schema and fixtures can be reproduced.
- [ ] Backup/restore exercises use only sandbox data and a separate restore target.
- [ ] Scope and row counts are verified before UPDATE/DELETE.
- [ ] Triggers, cascades, and statement side effects are checked.
- [ ] Cleanup targets only the exact sandbox project, database, and volume.
- [ ] A stop-and-report procedure exists if a wrong connection is detected.

## 18. Self-Check Exercises

**Question 1.** Why should you not use production to test an UPDATE or DELETE statement even if you plan to roll back?

**Question 2.** Distinguish local, test, staging, and production by intended purpose.

**Question 3.** Does a database named `learning_test` prove it is safe for experimentation? Why or why not?

**Question 4.** Name at least five isolation layers of a sandbox.

**Question 5.** Why is the database port in the compose example bound to `127.0.0.1`?

**Question 6.** How does synthetic data differ from masked production data?

**Question 7.** List three risks of copying a production dump to a personal machine.

**Question 8.** Why should the database owner be separated from the runtime account?

**Question 9.** What must you verify before running UPDATE or DELETE?

**Question 10.** Why does rollback not guarantee undoing emails, webhooks, or messages already sent externally?

**Question 11.** List the steps to rehearse a migration in a sandbox.

**Question 12.** Why is a backup only considered reliable after testing a restore?

**Question 13.** How can you prevent one test job from deleting another CI job's database?

**Question 14.** Name at least four checks that should exist in an administrative script's guardrail.

**Question 15.** If the target database cannot be determined, what should a script do?

**Question 16.** Why is staging not safe by default?

**Question 17.** When you discover you are connected to production by mistake before running a modifying command, what should you do?

**Question 18.** When a command has already executed and its commit state is unclear, why should you not run additional corrective commands yourself?

**Question 19.** In the practice scenario, why is it necessary to check row counts after loading fixtures and after restoring?

**Question 20.** Propose a short workflow for creating, using, and closing a sandbox for a SQL learning session.

### Suggested Answers

1. The statement can cause real effects before rollback; not every operation can be rolled back, queries still hold locks/consume resources, and external side effects outside the DB may occur.
2. Local is for learning/development on one's machine; test is for reproducible automated testing; staging rehearses releases; production serves real business operations with restricted privileges.
3. No. It could reside on a real server, have broad privileges, or contain real data; you must verify host, port, credentials, network, and data type.
4. Separate database, separate credentials, separate privileges, isolated network, synthetic fixtures, separate secrets, port restrictions, separate backups, and guardrails.
5. To allow connections only via the local machine's loopback interface, reducing the chance of direct access from other machines on the network.
6. Synthetic data is newly generated and does not represent real records; masked data can still retain relationships or attribute combinations that enable re-identification.
7. Exposing personal data, leaking via dumps/logs/repositories, and expanding access surface outside protected systems.
8. Owner needs to create schemas/migrations; runtime only needs operational privileges. Separating privileges reduces impact if application code or credentials are compromised.
9. Environment, host/port, database, user, data type, WHERE condition, expected row count, triggers/cascades, and reproducibility.
10. Emails/webhooks/messages may already have been received by external services; DB transactions do not control rollback of external systems.
11. Create sandbox, load fixtures, verify target, run migration, inspect schema/data/constraints, test application, test rollback if supported, and record results.
12. Files may be corrupted, lack privileges, miss objects, or be incompatible; only an actual restore verifies recoverability.
13. Provision a dedicated database/schema/container per job ID and ensure cleanup only removes resources created by that job.
14. Check environment allowlist, database name, hostname/port, credentials/role, network, and impact scope.
15. Fail closed, stop the operation, and require verification; never guess the target.
16. Staging may contain real data, broad credentials, or connections to real services; data, privileges, and network must all be assessed.
17. Stop immediately, run no further test SQL, close the session safely, and notify the responsible person per procedure if needed.
18. Transaction state may be unclear and additional commands may worsen the situation; authorized personnel must inspect state per the runbook.
19. To confirm fixtures match expected counts and restore preserved structure, data, and constraints.
20. Create a dedicated database/container, configure local secrets, load synthetic fixtures, verify target, practice using the checklist, backup/restore if needed, then retain or delete the exact sandbox intentionally.

## Key Takeaways

- Learning SQL, testing migrations, benchmarking, and destructive operations belong only in a **dedicated sandbox environment** with synthetic data.
- Local, test, development, staging, and production have different purposes, privileges, and data; a database name alone does not prove a target is safe.
- Separate databases, credentials, networks, secrets, and privileges; use fail-closed guardrails to reject unclear targets.
- Never copy production dumps arbitrarily, even if several fields are masked; data can still be re-identified through attributes and relationships.
- Rollback does not undo all DDL, external DB side effects, or resource costs; never use rollback as an excuse to test on production.
- Before impactful operations, verify the environment, server, database, account, data, and affected row scope.
- Backups must be restore-tested in a sandbox; cleanup must target only the confirmed database, project, and volume.
