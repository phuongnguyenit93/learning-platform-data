# Adding a Database Service and Integration Test Reporting

Applications often need a database to verify real business workflows. Unit tests can run quickly without external services, whereas integration tests verify that the application connects, queries, writes data, and handles transactions properly against the database management system the system uses. GitLab CI/CD supports running service containers alongside a job to create an ephemeral test environment, then collecting test results into reports that the team can inspect directly in pipelines and merge requests.

This lab belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. Learners will add a PostgreSQL service to `.gitlab-ci.yml`, wait for the database to become ready, apply migrations, run integration tests, and export JUnit and Cobertura reports. This workflow automates testing and packaging with a repeatable pipeline while keeping secrets and test data within a safe boundary.

## Learning Outcomes

Upon completion, learners will be able to:

- Declare a database service using `services` and assign a stable hostname using `alias`.
- Configure environment variables so the application inside the job connects to the database service.
- Distinguish between a service container starting up and the database being ready to accept connections.
- Prepare the schema with migrations or fixtures before running integration tests.
- Export JUnit XML and Cobertura coverage reports as GitLab job artifacts.
- Read reports when a job fails and troubleshoot connection, migration, or test errors.

## Job and Database Service Model

In this example, the job runs inside a Python container while PostgreSQL runs in a separate service container. GitLab Runner connects both the job container and the service container to the job network. The alias `db` becomes the hostname that processes inside the job use to connect to PostgreSQL.

```mermaid
flowchart LR
    P[GitLab pipeline] --> J[Integration test job]
    J -->|DNS: db:5432| DB[(PostgreSQL service)]
    J --> M[Apply migrations]
    M --> DB
    J --> T[Run integration tests]
    T --> DB
    J --> R[JUnit XML and Cobertura]
    R --> A[GitLab artifacts and test report]
```

The job container and database service have lifecycles tied to the job. On each pipeline run, GitLab Runner creates the corresponding service environment; when the job finishes, the ephemeral service is cleaned up according to the runner lifecycle. Data written to the database during a job is not persistent across different pipelines. Always create the schema and sample data from migrations, fixtures, or seed scripts on every run.

### Declaring the Service

A service is declared under `services` on the job:

```yaml
integration_test:
  stage: test
  image: python:3.12-bookworm
  services:
    - name: postgres:16
      alias: db
```

`image` is the container holding the tools that run the job; `services` are supporting containers needed by the job, such as PostgreSQL, Redis, or a mock API service. `alias` creates a memorable hostname for the application to connect to. With alias `db`, connection settings should use host `db` and default port `5432`.

Do not use `localhost` or `127.0.0.1` as the service host in a standard Docker executor setup: those addresses point back to the job container itself. If the runner uses a special executor or network configuration, verify how the runner provides networking and service hostnames before applying the example.

### Passing Configuration to PostgreSQL

The official PostgreSQL image supports initialization variables such as `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD`. Declare them at the job level so the service receives the configuration at startup:

```yaml
variables:
  POSTGRES_DB: app_test
  POSTGRES_USER: ci_app
  POSTGRES_PASSWORD: ci-only-password
```

The static password in this example is solely for the ephemeral database created exclusively inside the test job. Do not use this value for shared or production environments. If the test environment requires separate secrets, use CI/CD variables scoped appropriately by project, environment, and protected ref. Avoid printing environment variables or connection strings containing passwords to logs.

The application connects via the service hostname:

```text
postgresql://ci_app:ci-only-password@db:5432/app_test
```

Depending on the database library, the application may accept a URL via `DATABASE_URL` or separate variables such as `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD`. Choose a convention consistent with the application configuration.

## Waiting for the Database to Be Ready

The runner may wait for the service to open its declared ports before executing the script. However, an open TCP port does not necessarily mean the database has finished initializing and is ready to accept queries. PostgreSQL may need extra time to create the database, user, and apply initial settings.

Therefore, the job should include a readiness check using `pg_isready` or an equivalent connection probe. `pg_isready` is provided by the PostgreSQL client; the sample Python image needs `postgresql-client` installed before using it.

```yaml
before_script:
  - apt-get update -qq
  - apt-get install -y --no-install-recommends postgresql-client
  - python -m pip install -r requirements-dev.txt
  - mkdir -p reports
script:
  - |
    attempt=0
    until pg_isready -h db -p 5432 -U "$POSTGRES_USER" -d "$POSTGRES_DB"; do
      attempt=$((attempt + 1))
      if [ "$attempt" -ge 30 ]; then
        echo "PostgreSQL did not become ready" >&2
        exit 1
      fi
      sleep 2
    done
```

The loop waits for up to roughly one minute. When the database does not become ready, the job fails with a clear error rather than hanging indefinitely or letting dozens of tests fail from the same connection cause. For frequently running pipelines, you can build a CI image with `postgresql-client` and required dependencies preinstalled to reduce installation time per job.

A readiness check only confirms the database accepts connections. It does not confirm that the latest schema has been created, migrations succeeded, or business data is ready. Those checks belong to the migration and fixture preparation steps.

## Applying Migrations and Preparing Test Data

Integration tests should run against a schema created by the application's own migrations. This catches cases where migrations are missing, out of order, or incompatible with a fresh database.

For a Python application using Alembic, the migration command typically looks like:

```bash
python -m alembic upgrade head
```

Place this command after the readiness check and before the tests. For other frameworks or languages, substitute the project's migration command, such as Django, Rails, or an internal migration tool. Do not skip migrations by relying on a manually pre-seeded database, as that can hide bugs in the environment initialization process.

After migrations, prepare test data with repeatable fixtures or seed scripts. Each test should create its own data, use transactions/rollbacks, or clean up data after running. Do not let tests depend on execution order or leftover data from previous runs.

Example Python integration test checking basic connectivity and querying with `psycopg`:

```python
import os

import psycopg


def test_database_accepts_queries():
    database_url = os.environ["DATABASE_URL"]

    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            assert cursor.fetchone() == (1,)
```

Ensure `psycopg`, `pytest`, and `pytest-cov` are declared in test dependencies. Real tests should verify the behavior of the application's repository or service layer—for instance, creating a record, reading it back, and verifying constraints or transactions work properly. Avoid checking only `SELECT 1` and treating it as sufficient proof of full database integration.

## Generating Test and Coverage Reports

GitLab can parse JUnit XML reports to display passed, failed, and skipped test counts in the pipeline or merge request UI. With Python and pytest, use the `--junitxml` option:

```bash
python -m pytest tests/integration \
  --junitxml=reports/integration-junit.xml
```

If coverage reporting is needed, `pytest-cov` can output Cobertura-compatible XML:

```bash
python -m pytest tests/integration \
  --junitxml=reports/integration-junit.xml \
  --cov=app \
  --cov-report=xml:reports/coverage.xml \
  --cov-report=term
```

Here `app` is the package to measure coverage for; replace it with the project's actual package. `--cov-report=term` prints a summary to the log, while `--cov-report=xml` generates the file for GitLab to display line-by-line coverage in merge requests if supported by your GitLab version and UI.

Declare the reports in `.gitlab-ci.yml`:

```yaml
artifacts:
  when: always
  expire_in: 1 week
  paths:
    - reports/
  reports:
    junit: reports/integration-junit.xml
    coverage_report:
      coverage_format: cobertura
      path: reports/coverage.xml
```

The settings serve distinct roles:

- `artifacts:reports:junit` registers the JUnit file so GitLab parses test results and displays the report.
- `artifacts:reports:coverage_report` registers the Cobertura file so GitLab processes line-by-line coverage information.
- `artifacts:paths` saves the files so users can download or inspect them directly. `when: always` retains generated files even when tests fail; `expire_in` limits artifact retention.

To display the overall coverage percentage in pipelines or merge requests, you can also declare a `coverage` attribute with a regular expression matching the summary line in the job log. This extracts the percentage from job output independently of `coverage_report`, which provides line-level coverage.

```yaml
coverage: '/TOTAL\s+\d+\s+\d+\s+(\d+%)/'
```

The regular expression must match the actual output format of the coverage tool. If you upgrade `pytest-cov` or change the report format, re-verify the log to avoid situations where the job produces XML but GitLab fails to extract the percentage.

## Complete Sample Pipeline

The example below assumes the project uses Python, pytest, pytest-cov, psycopg, and Alembic. If the project already has a `test` stage and dependencies managed in `requirements-dev.txt`, you can add this job to the existing `.gitlab-ci.yml`. If no corresponding stage exists, add `test` to the `stages` list in the project's pipeline order.

```yaml
stages:
  - test

integration_test:
  stage: test
  image: python:3.12-bookworm
  services:
    - name: postgres:16
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: ci_app
    POSTGRES_PASSWORD: ci-only-password
  before_script:
    - apt-get update -qq
    - apt-get install -y --no-install-recommends postgresql-client
    - python -m pip install -r requirements-dev.txt
    - mkdir -p reports
  script:
    - |
      attempt=0
      until pg_isready -h db -p 5432 -U "$POSTGRES_USER" -d "$POSTGRES_DB"; do
        attempt=$((attempt + 1))
        if [ "$attempt" -ge 30 ]; then
          echo "PostgreSQL did not become ready" >&2
          exit 1
        fi
        sleep 2
      done
    - export DATABASE_URL="postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@db:5432/${POSTGRES_DB}"
    - python -m alembic upgrade head
    - python -m pytest tests/integration --junitxml=reports/integration-junit.xml --cov=app --cov-report=xml:reports/coverage.xml --cov-report=term
  coverage: '/TOTAL\s+\d+\s+\d+\s+(\d+%)/'
  artifacts:
    when: always
    expire_in: 1 week
    paths:
      - reports/
    reports:
      junit: reports/integration-junit.xml
      coverage_report:
        coverage_format: cobertura
        path: reports/coverage.xml
```

The job executes the steps in order: starts the PostgreSQL service, installs tools and dependencies, waits for the database to accept connections, constructs `DATABASE_URL`, applies migrations, runs tests, and uploads reports to GitLab. The job still fails if migrations or tests exit with a non-zero status; `when: always` only controls artifact saving and does not turn failed tests into a passing job.

In real-world projects, pin images to tested versions or digests, use a PostgreSQL version compatible with production, and manage dependencies with a lockfile. The example uses the `postgres:16` tag for illustration; teams can replace it with the specific supported version. Avoid using `latest` for database services because the version can change between runs.

## Reading Results and Common Troubleshooting

| Symptom | Possible Cause | Inspection and Resolution |
|---|---|---|
| `could not translate host name "db"` | Service not declared, wrong alias, or runner does not provide expected service networking | Check `services`, `alias`, executor, and runner network settings |
| `connection refused` | Database has not opened its port or finished initializing | Check service logs and the readiness loop; increase the bounded timeout if needed |
| `password authentication failed` | Job user/password mismatch with service initialization variables or application reading the wrong variable | Compare `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `DATABASE_URL`; never print passwords to logs |
| `database does not exist` | Incorrect `POSTGRES_DB` or application connecting to the wrong database name | Check configuration variables and connection URL |
| Migration fails | Migration relies on missing extensions, permissions, or unprepared schema | Inspect migration logs, verify PostgreSQL version and dependencies; fix the migration or preparation step |
| Tests pass individually but fail as a full suite | Tests share data, depend on execution order, or do not clean up data | Isolate fixtures, use transactions, create per-test data, and check concurrency |
| Job fails with no JUnit XML | Tests did not reach report generation, directory does not exist, or report path is wrong | Create the directory before testing, verify the pytest command and the path in `artifacts:reports:junit` |
| GitLab does not display coverage | XML not generated, wrong format, or mismatched path | Check `pytest-cov`, `coverage.xml`, `coverage_format`, and `path` |

When a test fails, open the job log to determine whether the error occurred during service startup, readiness, migration, or test assertion. Then open the Tests tab or artifact report to see which test cases failed. If the job failed before generating reports, the artifacts may not contain JUnit or coverage files; resolve the initialization error first.

## Verifying Your Changes

After adding the job, test each of the following scenarios in order:

1. Run the pipeline on a regular branch and confirm the job resolves the hostname `db`.
2. Confirm the readiness check completes before migrations run.
3. Intentionally break one test on a test branch; confirm the job status is failed and the JUnit report is still uploaded if the file was created.
4. Open the Tests report to verify test names, statuses, and error details.
5. Inspect the artifacts for `integration-junit.xml` and `coverage.xml`; confirm GitLab recognizes the report formats.
6. Restore the test, run a passing pipeline, and check the coverage percentage if the regex is configured.
7. Confirm the database service only holds job test data and does not share credentials with deployment environments.

Do not mark a pipeline as successful just because reports were uploaded. Success criteria still require migrations to complete and all mandatory integration tests to pass. Reports provide visibility into quality; they do not replace test exit codes.

## Handoff Checklist

- [ ] Database service uses a compatible version and has a clear alias.
- [ ] Job connects via the service hostname rather than `localhost`.
- [ ] Database configuration variables are passed consistently without exposing credentials.
- [ ] A readiness check with a bounded wait time is in place.
- [ ] Migrations and fixtures run before integration tests.
- [ ] Tests isolate data and do not depend on execution order.
- [ ] JUnit XML is declared under `artifacts:reports:junit`.
- [ ] Cobertura XML is declared under `artifacts:reports:coverage_report` if line coverage is needed.
- [ ] Artifacts have an appropriate retention period and are still collected when tests fail.
- [ ] Both passing pipelines and failing pipelines with reports have been verified.

Once complete, every pipeline run provisions an ephemeral database per the declared configuration, runs migrations and integration tests in the same environment, and saves results as reports for the team to review before merging changes or deploying.
