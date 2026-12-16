# Building Integration Tests with Database Containers and Reliable Cleanup

Integration tests need to verify how multiple components work together, typically including the application, database, migrations, repositories, and one or more supporting services. If tests use a shared database or leftover data from a previous run, results can depend on execution order, parallel runs will collide, and bugs become difficult to reproduce. If the database is not cleaned up after a test fails, subsequent runs may continue failing or bloat the test environment.

A reliable approach is to launch a real database inside a container for testing, create an isolated data space per execution, run migrations the same way the application does, and clean up according to fixture lifecycle. The container provides an isolated database service; a dedicated database or schema provides isolation between tests; ordered cleanup ensures resources are released even when assertions or setup fail.

This practice builds a model using PostgreSQL, Docker, Testcontainers, and pytest. Similar principles apply to MySQL, SQL Server, or other database containers. The goal is to create integration tests that run locally and in CI, support parallel execution, provide evidence on failure, and leave behind no unintended data or containers.

## 1. Desired Outcomes

After this practice, an integration test suite should satisfy:

- Use a real database engine inside a container, with an explicitly pinned version.
- Wait for database readiness via health checks or a readiness strategy rather than relying on fixed sleeps.
- Run application migrations on the test database.
- Each test execution gets its own database or schema, avoiding unintended data sharing.
- Application and background workers are stopped before dropping the database.
- The database is dropped even when tests or migrations fail.
- The container is stopped when the suite ends and necessary logs are saved before teardown.
- CI clearly reports test failures, infrastructure errors, missing evidence, and cleanup failures.

## 2. Practice Architecture

The chosen model is **one PostgreSQL container per pytest session, one dedicated database per test function**. This balances container startup time with data isolation:

- The container starts once per session and provides a real PostgreSQL instance.
- Each test creates a randomly named database.
- Migrations run on the new database before the test begins.
- The test receives its own engine or connection pointing to its database.
- When the test finishes, the application pool is disposed and the database is dropped.
- When the session finishes, Testcontainers stops the container and frees managed resources.

~~~mermaid
flowchart TD
    A[pytest session starts] --> B[Start PostgreSQL container]
    B --> C[Wait for database readiness]
    C --> D[Test execution starts]
    D --> E[Create dedicated database]
    E --> F[Run application migrations]
    F --> G[Initialize app and connection pool]
    G --> H[Run integration test]
    H --> I[Collect report and evidence]
    I --> J[Stop workers and dispose connection pool]
    J --> K[Drop test database]
    K --> L{More tests?}
    L -->|Yes| D
    L -->|No| M[Collect container logs if needed]
    M --> N[Stop and remove container]
~~~

If a suite has thousands of tests, creating a new database and running migrations for every single test can be time-consuming. In that case, dedicated schemas, per-worker databases, or transaction rollbacks can be used for qualifying tests. Do not reduce isolation solely for speed without verifying that tests do not share state.

## 3. Environment Preparation

Prerequisites:

- Docker Engine or Docker Desktop running.
- Python and pytest matching the project version.
- Testcontainers for Python.
- SQLAlchemy and the corresponding PostgreSQL driver.
- The migration tool used by the application, e.g., Alembic.
- Permission to access the Docker daemon from the local terminal or CI runner.

Example installing dependencies in the project environment:

~~~bash
python -m pip install pytest testcontainers[postgres] sqlalchemy psycopg2-binary alembic
~~~

In a real project, add the packages to the dependency lockfile and use the exact team-approved versions. Do not install arbitrary dependencies on each CI run, as results may change over time.

Check Docker before running:

~~~bash
docker version
docker info
~~~

If the Docker daemon is not ready, that is an infrastructure preparation failure. Do not classify all tests as failed when no test has been dispatched yet.

### Pinning Image Versions

Do not use the `latest` tag for test databases. The tag can point to a different version over time, altering SQL behavior, extensions, collation, or migrations.

Example:

~~~python
PostgresContainer("postgres:16-alpine")
~~~

For strict reproducibility requirements, you can pin an organization-approved image digest. Plan test database version upgrades and run compatibility checks before switching.

## 4. Starting the Database Container and Waiting for Readiness

Testcontainers manages container lifecycle and waits for readiness per module configuration. Use a context manager or a pytest yield fixture to ensure the container is stopped when the session ends.

~~~python
import pytest
from testcontainers.postgres import PostgresContainer


@pytest.fixture(scope="session")
def postgres_server():
    with PostgresContainer("postgres:16-alpine") as postgres:
        yield postgres
~~~

The session fixture starts the database once for the entire pytest session. Testcontainers provides the connection URL after the container starts:

~~~python
connection_url = postgres_server.get_connection_url()
~~~

Do not assume the port inside the container is the same as the port on the host machine. Testcontainers usually maps ports dynamically; always use the URL provided by the container. This avoids collisions when multiple test runs execute simultaneously on the same machine.

### Readiness Differs from Container Running

A container in the running state does not guarantee the database is accepting connections yet. The database may still be initializing users, creating default databases, or running recovery. Wait for Testcontainers' health check/readiness strategy and optionally verify with a real connection:

~~~python
from sqlalchemy import create_engine, text


def assert_database_ready(connection_url):
    engine = create_engine(connection_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    finally:
        engine.dispose()
~~~

If readiness fails, save container logs and classify as a setup/infra failure. Do not add fixed sleeps as a default workaround: fast machines wait unnecessarily, while slow machines may still not be ready after that time.

## 5. Creating a Dedicated Database per Test

A dedicated database prevents tests from seeing another test's data. It also enables tests to run in parallel without overwriting each other's tables.

The example below uses SQLAlchemy to create a randomly named database. The name is generated from a UUID hex containing only safe characters; PostgreSQL does not allow bind parameters for database identifiers in a CREATE DATABASE statement, so the name source must be restricted and enclosed in identifier quotes.

~~~python
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


@pytest.fixture
def db_engine(postgres_server):
    admin_url = make_url(postgres_server.get_connection_url())
    database_name = "test_" + uuid.uuid4().hex

    admin_engine = create_engine(
        admin_url,
        isolation_level="AUTOCOMMIT",
        pool_pre_ping=True,
    )

    test_engine = None
    try:
        with admin_engine.connect() as connection:
            connection.execute(
                text(f'CREATE DATABASE "{database_name}"')
            )

        test_url = admin_url.set(database=database_name)
        test_engine = create_engine(test_url, pool_pre_ping=True)

        apply_project_migrations(test_engine)
        yield test_engine
    finally:
        try:
            if test_engine is not None:
                test_engine.dispose()
        finally:
            try:
                with admin_engine.connect() as connection:
                    connection.execute(
                        text(
                            f'DROP DATABASE IF EXISTS "{database_name}" WITH (FORCE)'
                        )
                    )
            finally:
                admin_engine.dispose()
~~~

apply_project_migrations represents the project's actual migration command. Invoke Alembic, Flyway, or whichever migration tool is used; do not substitute metadata.create_all() if the goal is to verify a migration path matching real deployment. The WITH (FORCE) option requires a PostgreSQL version supporting that syntax; the PostgreSQL 16 image above meets that condition.

Nested try/finally blocks ensure database drop and admin engine disposal are still attempted even if disposing the test engine fails. test_engine.dispose() closes the fixture's pool before dropping the database. If the application creates its own engine, the application must be shut down and that engine disposed before the db_engine fixture tears down. In real projects, record test errors and teardown errors separately so a cleanup exception does not mask the original cause.

### Why Not Simply Truncate All Tables?

Truncating can work for some suites, but easily misses:

- Newly added tables not yet in the cleanup list.
- Sequences, materialized views, large objects, or extension state.
- Data written via a separate connection.
- Background workers continuing to write after cleanup.
- Committed transactions or tests modifying the schema.

A dedicated database cleans up in a single database-level operation and reduces dependence on a table list. In return, creating a database and running migrations per test takes more time.

## 6. Binding the Application to the Test Database

The application should receive database configuration or an engine from a test fixture rather than connecting directly to a developer's default database. How to inject this depends on application architecture.

Example fixture initializing the app with the created engine:

~~~python
@pytest.fixture
def app(db_engine):
    application = create_app(database_engine=db_engine)
    try:
        yield application
    finally:
        application.stop_background_workers()
~~~

Because app depends on db_engine, pytest tears down app before db_engine. Consequently, background workers are stopped first, then the engine is disposed, and finally the database is dropped.

An integration test can verify both the HTTP path and persisted data:

~~~python
from sqlalchemy import text


def test_order_is_persisted(app, db_engine):
    response = app.post(
        "/orders",
        json={"customer_id": "customer-test-01", "items": [{"sku": "A1", "quantity": 2}]},
    )

    assert response.status_code == 201
    order_id = response.json()["id"]

    with db_engine.connect() as connection:
        row = connection.execute(
            text("SELECT id, status FROM orders WHERE id = :order_id"),
            {"order_id": order_id},
        ).one()

    assert row.status == "created"
~~~

The test above verifies that the application handles the request and writes data into real PostgreSQL. In a project, use the application's real factories, clients, and repositories; only swap out connection configuration and out-of-scope dependencies.

## 7. Running Migrations and Controlled Seed Data

The new database needs the exact schema expected by the application. Run real migrations instead of creating tables via a test-only shortcut, because if the two schema creation paths diverge, integration tests can pass while real deployment fails.

Workflow:

1. Create an empty database.
2. Run migrations from base to head the way the application deploys.
3. Verify migrations completed and schema version is correct.
4. Seed minimal data for the test.
5. Run the test.
6. Dispose connections and drop the database.

Seed data should:

- Have deterministic IDs or be generated uniquely for the execution.
- Contain only the data needed for the behavior under test.
- Not rely on leftover data from other tests.
- Maintain valid foreign key relationships.
- Be cleaned up or reside inside a database that will be dropped after the test.

Do not seed a massive dataset for every test if most tests only need a few records. Small fixtures make tests faster and clarify the exact conditions needed to reproduce bugs.

## 8. When to Use Transaction Rollback Instead of a Dedicated Database?

Transaction rollback can be faster if the application and test share a single connection/transaction and all writes occur within that transaction.

Conceptual pattern:

~~~python
@pytest.fixture
def db_connection(engine):
    connection = engine.connect()
    transaction = connection.begin()
    try:
        yield connection
    finally:
        transaction.rollback()
        connection.close()
~~~

This pattern works for repository or service tests that allow injecting a connection and do not commit transactions externally. It is unreliable if:

- The application opens another connection from a pool.
- Code calls commit() on an independent transaction.
- Background workers write data via another process/connection.
- Tests verify transaction boundaries or multiple concurrent transactions.
- DDL or database operations do not roll back as expected.

For integration tests going through a real HTTP server, workers, or multiple connections, a dedicated database/schema is usually safer. Transaction rollback can be used for simple tests and dedicated databases for complex end-to-end/integration tests. Cleanup strategies must be explicitly documented per test tier.

## 9. Reliable Cleanup in the Right Order

Cleanup must run even when setup, assertions, or another teardown step fails. Recommended order:

1. Stop accepting new work from the test or application.
2. Stop background workers, schedulers, consumers, and asynchronous tasks.
3. Close sessions, connections, and dispose the application connection pool.
4. Collect logs/evidence to keep before resources vanish.
5. Drop the test's dedicated database or schema.
6. Dispose the admin engine and management clients.
7. When the entire session ends, stop the container and remove resources created by Testcontainers.

If you drop the database before workers stop, workers may keep connecting and create noisy errors. If you stop the container before collecting logs, evidence of startup or query errors may be lost.

### Cleanup Principles

- Use yield fixtures or try/finally, never just cleanup code at the end of the test.
- Cleanup must be safe to run more than once (idempotent) if the framework calls teardown after a partial failure.
- Use resource names namespaced by test/run to avoid accidentally deleting other resources.
- Do not use global cleanup commands such as deleting every running container on the machine.
- If cleanup fails, report the cleanup failure separately and keep logs; do not mark the test as a complete pass.
- Set timeouts on worker shutdown and connection close so teardown does not hang indefinitely.

### Handling Cleanup Errors

If a test fails and cleanup also fails, both pieces of information must be preserved. The assertion error is the test result; the drop database error is a teardown error. Do not let a cleanup exception completely overwrite the original exception. The framework or fixture manager must record the original exception alongside the teardown error in the report.

In CI, a scheduled or post-job cleanup task scoped by run ID can clean up leftover resources if a runner is terminated abruptly and fixture teardown could not run. That job must only delete resources carrying labels/IDs belonging to the current pipeline, have limited permissions, and log cleanup results.

## 10. Safe Parallel Execution

A dedicated database per test allows multiple tests to run concurrently without overwriting each other's tables. Random database names reduce collisions, but connection limits and resources still need management.

When running in parallel:

- Each execution creates its own database or schema.
- Do not share connections or transactions between unrelated tests.
- Set worker limits suited to CPU, RAM, and PostgreSQL `max_connections`.
- Avoid starting a separate container per test if a shared container with dedicated databases satisfies isolation.
- If using a database per worker to reduce migration overhead, ensure tests within the same worker do not run concurrently on the same database.
- Use namespaces/labels tied to the run ID so resources can be cleaned up after failures.

A shared database server is still a shared resource. Tests can contend for CPU, I/O, or connection pools even when data is isolated. If load makes tests flaky, analyze resource metrics and reduce concurrency rather than arbitrarily increasing timeouts.

## 11. Collecting Evidence Before Teardown

Database containers help reproduce near-real environments, but when tests fail, sufficient evidence is needed to understand what happened.

Store:

- Test ID, test run ID, execution ID, attempt, and commit SHA.
- Image name/tag or digest, PostgreSQL version, and container ID.
- Migration revision and schema version.
- Database name or test namespace.
- Connection errors, SQLSTATE, sanitized query context, and timestamps.
- Container logs, application logs, and trace/correlation IDs.
- Setup, readiness, and cleanup results.
- JUnit/XML report along with related artifacts.

Do not log passwords, full connection strings with credentials, tokens, or personal data. Use password-masked connection URLs and synthetic fixtures.

If a test fails, capture container logs before the container stops. If tests pass, not all logs need long-term retention; metadata and reports can be saved per retention policy. For failures, retain enough evidence to reproduce during investigation.

## 12. Integrating into CI/CD

CI runners need permission to use Docker or a Testcontainers-compatible runtime. Configuration depends on the CI provider:

- Docker-in-Docker or Docker socket binding.
- Self-hosted runner with a Docker daemon.
- Remote Docker host with a secured connection.
- Pre-declared service container if the pipeline does not allow Testcontainers to manage containers directly.

Do not assume every runner has access to the Docker socket. Verify security policies, permissions, and runner cleanup before use. Avoid granting broader privileged permissions than necessary.

A typical test job:

~~~yaml
integration-tests:
  runs-on: ubuntu-latest
  timeout-minutes: 20
  steps:
    - uses: actions/checkout@v4
    - uses: actions/setup-python@v5
      with:
        python-version: "3.12"
    - name: Install locked dependencies
      run: python -m pip install -r requirements-test.txt
    - name: Run database integration tests
      run: pytest tests/integration --junitxml=artifacts/integration.xml
    - name: Upload test report
      if: always()
      uses: actions/upload-artifact@v4
      with:
        name: integration-test-report
        path: artifacts/
~~~

This is an abbreviated example. In a real workflow, create the artifacts directory beforehand or configure reports into an existing directory. A step can be added to collect Docker/container logs when tests fail and before Testcontainers teardown; exact mechanics depend on the project's fixtures/plugins.

CI must distinguish:

- Test assertion failures.
- Database container startup/readiness failures.
- Migration failures.
- Test data/setup failures.
- Teardown/cleanup failures.
- Artifact upload/evidence failures.

If the database container fails to start, do not report all tests as failed assertions. That is an infrastructure/setup error and must be classified separately on dashboards.

## 13. Managing Leftover Resources After Abrupt Runner Termination

Fixture teardown cannot run if the process is killed, the runner machine loses power, or the job is hard-terminated. Therefore, additional safeguards are needed:

- Attach labels or metadata to containers/networks/volumes per test run.
- Set an overall job timeout and cleanup grace period.
- Use the Testcontainers resource reaper if supported by the environment and properly configured.
- Have scheduled cleanup targeting only expired test resources belonging to managed runners/projects.
- Limit retention for volumes/logs/artifacts to prevent disk exhaustion.
- Monitor lingering containers, volumes, and networks per runner.

Do not run global prune commands or delete every container on a shared runner to fix one test. Global commands can delete another job's resources. Cleanup must be based on owner labels, run ID, and expiry.

## 14. Verifying the Reliability of the Practice

After building the fixtures, test both success and failure paths:

1. Run a passing test and verify the database is created and then dropped.
2. Intentionally fail an assertion; verify the report records the failure and the database is still cleaned up.
3. Fail a migration on a test branch; verify `finally` still drops the created database.
4. Run two tests in parallel; verify each uses a different database and does not read the other's data.
5. Stop or fail a background worker; verify shutdown happens before dropping the database.
6. Stop the Docker daemon or use an invalid image in a test environment; verify setup failure is classified separately.
7. Verify no containers remain after the session finishes normally.
8. Verify artifacts/reports are uploaded even when tests fail.

Do not leave intentional errors on the main branch. Use test fixtures or a test branch to verify teardown paths.

## 15. Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Using a shared database for all tests | Leftover data and order-dependent tests | Dedicated database/schema or appropriate transaction |
| Checking only that the container is running | Tests connect before the database is ready | Use readiness strategy and test with a real connection |
| Using the `latest` tag | Results change when image updates | Pin version/digest and upgrade in a controlled way |
| Using fixed sleep | Slow on fast machines, still flaky on slow ones | Wait for health/readiness conditions |
| Cleaning up only at the end of the test | Exceptions skip cleanup | Use yield fixtures and `finally` |
| Dropping database while app still holds connections | Teardown error or workers keep writing | Stop workers and dispose pool first |
| Using transaction rollback for multi-connection apps | Commits on other connections are not rolled back | Use dedicated database/schema or control transaction boundaries |
| Deleting all containers when CI finishes | Affects other jobs on shared runners | Clean up by label/run ID and owner |
| Not saving logs before stopping container | Loses investigation evidence | Collect logs before teardown |
| Classifying startup errors as test failures | Misreports product quality | Separate setup/infra, test, and cleanup results |

## 16. Completion Criteria

Integration tests with database containers can be considered reliable when:

- Database image and toolchain versions are pinned.
- Container startup and readiness are verified automatically.
- Actual application migrations run on the new database.
- Tests have dedicated databases/schemas or a transaction strategy proven appropriate.
- Application, workers, and connection pools are closed before dropping the database.
- Cleanup runs in `finally`/fixture teardown and handles setup failures too.
- Resources are identified per test/run; out-of-scope resources are not deleted.
- Sufficient evidence exists to investigate test failures, startup failures, and cleanup failures.
- Parallel runs do not cause data collisions and CI can classify results clearly.

Execute the practice in order: start the PostgreSQL container, create a dedicated database, run migrations, run a write/read test, and verify the database is dropped. Repeat with an intentionally failing test and two tests running in parallel. When both success and failure paths leave useful reports, leave no leftover resources, and do not affect other executions, you have a reliable foundation for database-container integration testing and cleanup.
