# Running Test Applications Against a Database Service

## Objectives

After this lesson, you will be able to configure GitLab CI/CD to run integration tests for a Java application against a dedicated database service. You will learn how to declare a PostgreSQL service, connect from the job via a hostname alias, pass JDBC settings, wait for the database to become ready, prepare the schema, and run the test suite.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing pipelines using `.gitlab-ci.yml` from jobs, stages, and runners to building, testing, packaging, and deployment. A Java application often requires a database or backing service to test processing flows close to real runtime behavior. GitLab service containers spin up those services per job without relying on a production database or maintaining a separate test server.

## Job Container and Database Service

In GitLab CI/CD, `image` defines the container holding the tools that run job commands. `services` declares auxiliary containers running alongside the job, such as PostgreSQL, Redis, or a message broker. The job and service are connected over a network configured by the runner.

With PostgreSQL as an example:

```mermaid
flowchart LR
    A[GitLab Runner] --> B[Job container: Maven + JDK]
    A --> C[Service container: PostgreSQL]
    B -->|JDBC via hostname db:5432| C
    B --> D[Maven integration tests]
```

The job container runs Maven and the application under test. The PostgreSQL service runs the database separately. When the alias `db` is declared, the application inside the job connects to `db:5432`.

**Do not use `localhost` to connect to a service container.** Inside the job container, `localhost` points to the job container itself. Use the service alias, such as `db`, along with the port the database listens on.

Service containers are scoped to the job. When the job finishes, the service container created by the runner for that job is cleaned up as part of the execution lifecycle. Data inside this database is ephemeral test data, not long-term storage.

## Preparing the Java Application

This example uses a Java application with Maven and Spring Boot connecting to PostgreSQL over JDBC. The project needs:

- `pom.xml` declaring the PostgreSQL driver and required test dependencies.
- Datasource configuration reading URL, username, and password from environment variables.
- An integration test suite capable of booting the application or calling repositories/services and accessing the database.
- A schema creation mechanism, such as Flyway, Liquibase, or SQL scripts dedicated to the test environment.

Example configuration in `src/test/resources/application-ci.yml`:

```yaml
spring:
  datasource:
    url: ${SPRING_DATASOURCE_URL}
    username: ${SPRING_DATASOURCE_USERNAME}
    password: ${SPRING_DATASOURCE_PASSWORD}
  jpa:
    hibernate:
      ddl-auto: validate
```

The application reads connection settings from environment variables provided by the job. `ddl-auto: validate` only validates an existing schema; it does not create tables on its own. If the project uses Flyway or Liquibase, configure migrations to run before tests query the database.

This example assumes the project defines a `ci` profile and integration tests are configured to run during the Maven `verify` lifecycle. If your project uses a different setup, adjust the profile name and Maven goal accordingly.

## Declaring a PostgreSQL Service in `.gitlab-ci.yml`

The example below creates a dedicated database for the integration test job:

```yaml
stages:
  - test

integration_tests:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    POSTGRES_DB: orders_test
    POSTGRES_USER: ci_user
    POSTGRES_PASSWORD: ci-only-password
    SPRING_PROFILES_ACTIVE: ci
    SPRING_DATASOURCE_URL: jdbc:postgresql://db:5432/orders_test
    SPRING_DATASOURCE_USERNAME: ci_user
    SPRING_DATASOURCE_PASSWORD: ci-only-password
  script:
    - mvn --batch-mode verify
```

Explanation of key parts:

- `image` selects an environment with Maven and a JDK to compile and run tests.
- `services` starts PostgreSQL alongside the job.
- `alias: db` creates the hostname the job uses to reach PostgreSQL.
- `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD` configure database initialization in the official PostgreSQL image.
- `SPRING_DATASOURCE_URL` uses hostname `db`, port `5432`, and database name `orders_test`.
- `SPRING_PROFILES_ACTIVE: ci` tells Spring Boot to load the CI-specific configuration.
- `mvn --batch-mode verify` runs the Maven lifecycle through the `verify` phase.

The password `ci-only-password` is an illustrative value solely for the job's ephemeral database. Never reuse it in real environments. For real data or external services requiring production credentials, use CI/CD variables or a secret manager with appropriate scoping.

The PostgreSQL image initializes the database and user from the `POSTGRES_*` variables when first creating its data directory. Job variables are passed to both the service container and the job container in this setup; the `SPRING_DATASOURCE_*` variables are read by the application to connect.

## Connecting to the Service via Alias

The JDBC URL follows this format:

```text
jdbc:postgresql://<host>:<port>/<database>
```

For the service above, the value is:

```text
jdbc:postgresql://db:5432/orders_test
```

`db` is the alias configured by GitLab Runner from `services`. `5432` is the PostgreSQL port inside the job network. You do not need to publish the database port to the host machine for the job container to reach the service.

If you omit `alias`, the runner may assign a default hostname derived from the image name. To keep application configuration readable and stable, set an explicit alias and use that exact alias in the JDBC URL.

## Waiting for the Database to Be Ready

The runner has a mechanism that waits for service containers to open declared ports, but an open TCP port does not guarantee that the schema has been created or that the application can immediately run queries successfully. The database may still need time to initialize its data directory, create the user, run migrations, or seed sample data.

You can add a port check before running Maven:

```yaml
script:
  - |
    for attempt in $(seq 1 30); do
      if bash -c 'echo > /dev/tcp/db/5432' >/dev/null 2>&1; then
        echo "PostgreSQL port is reachable"
        break
      fi
      sleep 2
    done
    if ! bash -c 'echo > /dev/tcp/db/5432' >/dev/null 2>&1; then
      echo "PostgreSQL did not become reachable" >&2
      exit 1
    fi
  - mvn --batch-mode verify
```

This wait loop checks TCP connectivity to port `5432`; it does not verify username/password, database name, or schema readiness. The application must still handle transient connection errors and migrations must complete before tests execute queries.

If you use a health check or a tool like `pg_isready`, make sure that tool is installed in the job image and verify against the exact database and user you intend to use. Do not assume a Maven image comes with a PostgreSQL client preinstalled.

## Migrations and Test Data

A fresh database service normally starts with an empty schema. Before testing repositories or APIs, prepare the table layout and appropriate data.

You can use one of these approaches:

- **Flyway:** place SQL migrations in `src/main/resources/db/migration` and let the application or a Maven task apply migrations.
- **Liquibase:** declare changelogs and run updates prior to tests.
- **SQL fixtures:** execute scripts creating tables and sample data dedicated to tests.
- **Framework test fixtures:** use setup/teardown hooks to insert and clean up data before or after each test.

With Spring Boot and Flyway, the application can automatically run migrations at startup if the dependency and configuration are enabled. Confirm migrations finish before tests begin querying. If tests manage schema directly, avoid having both migrations and test fixtures create the same tables in two conflicting ways.

Test data should be small, reproducible, and free of real customer information. Tests must clean up after themselves or use transactions/namespaces so runs do not depend on execution order.

## Running Integration Tests with Maven

Unit tests typically test in-memory logic and may mock repositories. Integration tests verify multiple components working together, such as opening a JDBC connection, running migrations, persisting records, and reading them back from PostgreSQL.

If the project uses Maven Failsafe for integration tests, test classes may follow naming conventions like `*IT` and execute during the `integration-test` and `verify` phases. Configure the plugin in `pom.xml` so the Maven lifecycle actually runs those tests; merely running `mvn verify` does not automatically treat every test class as an integration test.

Example command:

```bash
mvn --batch-mode verify -Dspring.profiles.active=ci
```

If the profile is already set via `SPRING_PROFILES_ACTIVE`, you do not need to pass `-Dspring.profiles.active=ci` again. Standardize on one approach so profiles are not overridden unexpectedly.

For easier diagnostics, an integration test should exercise a realistic flow: create an entity, save it via the repository, query it back, and assert the stored values. This proves the application connected to the database service rather than merely checking that the container started.

## Separating Unit Tests and Integration Tests in a Pipeline

You can split the two test suites into separate jobs:

```yaml
stages:
  - test

unit_tests:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn --batch-mode test

integration_tests:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    POSTGRES_DB: orders_test
    POSTGRES_USER: ci_user
    POSTGRES_PASSWORD: ci-only-password
    SPRING_PROFILES_ACTIVE: ci
    SPRING_DATASOURCE_URL: jdbc:postgresql://db:5432/orders_test
    SPRING_DATASOURCE_USERNAME: ci_user
    SPRING_DATASOURCE_PASSWORD: ci-only-password
  script:
    - mvn --batch-mode verify -DskipUnitTests
```

This is an illustrative pattern for splitting jobs; `-DskipUnitTests` only works if `pom.xml` and the project's test plugins define that property. Use your project's actual property or separate Maven profiles to avoid running unit tests twice.

Unit tests do not need a database service and therefore start faster. Integration tests require PostgreSQL and verify cross-component behavior. Splitting jobs reveals the cost, status, and failure root cause of each suite clearly.

## Runners and Executors Must Support Services

GitLab service containers require an executor capable of launching containers or pods and networking the job container to service containers. Docker executor and Kubernetes executor are the standard choices when using `services`.

The Shell executor runs scripts directly on the host and does not spin up service containers from `services:` in `.gitlab-ci.yml`. If a job runs on a Shell executor, it must connect to an already-installed database or an external database reachable from the host; in that scenario, you must manage lifecycle, access control, and data cleanup separately.

| Executor | How Databases Are Used in a Job |
| --- | --- |
| Docker | Uses `services` to launch a PostgreSQL container and alias inside the job network. |
| Kubernetes | Runner creates pod/job containers and service containers per executor config. |
| Shell | Connects to a database installed on the host or an external service; `services:` does not launch a database container. |

Tags only route jobs to runners. A `docker` tag does not turn a Shell executor into a Docker executor. When a job cannot resolve hostname `db`, confirm the runner actually uses an executor that supports service containers.

## Isolating Data Between Pipelines

With the Docker executor, service containers are typically created per job, so two pipelines can run two independent PostgreSQL services concurrently. This prevents data collisions across runs.

If you use an external database or a database shared across multiple jobs, create a distinct database or schema per pipeline or job, for example keyed by `CI_PIPELINE_ID` or `CI_JOB_ID`. Clean up data after tests so one pipeline does not read another pipeline's test records.

Never point integration tests at a production database. Never use real production data or production credentials in test services. Test data must be disposable and reproducible without affecting live systems.

## Troubleshooting Common Issues

| Symptom | Possible Cause | Inspection and Resolution |
| --- | --- | --- |
| `UnknownHostException: db` | Service not declared or alias mismatches JDBC URL. | Check `services`, `alias`, and hostname in `SPRING_DATASOURCE_URL`. |
| Connection refused | Database port not open yet, service failed to start, or job uses wrong port. | Read service logs, check port `5432`, and add an appropriate wait step. |
| Authentication failed | Username/password in job differs from `POSTGRES_USER`/`POSTGRES_PASSWORD` at service init. | Align variables, check init logs, and avoid reusing stale data directories. |
| Database does not exist | Database name in JDBC URL differs from `POSTGRES_DB`. | Align database names and check service logs. |
| Relation/table does not exist | Migrations or fixtures did not run, or CI profile was not loaded. | Check migrations, setup ordering, and Spring profile configuration. |
| Tests pass locally but fail in CI | Different Java/PostgreSQL version, timezone, locale, or seed data. | Pin image/runtime, log versions, and make fixtures reproducible. |
| Job cannot see service despite `services` in YAML | Runner uses an executor without service container support or networking is misconfigured. | Check executor, runner logs, and job networking. |
| Tests interfere with each other | Data is not cleaned up or database is shared. | Use isolated databases/schemas, transactions, and post-test cleanup. |

When reading errors, categorize by layer: DNS/hostname, network/port, authentication, database/schema, migrations, or test logic. Categorizing by layer prevents wasting time editing the JDBC URL when the actual issue is that migrations haven't run.

## Practice Exercises

1. Prepare a Java/Maven application with integration tests that write and read records via PostgreSQL.
2. Declare PostgreSQL under `services`, set `alias` to `db`, and configure the JDBC URL to use that hostname.
3. Create a `ci` profile and configure the datasource to read from environment variables.
4. Add migrations or fixtures to create the schema and test data.
5. Run `mvn --batch-mode verify` on a runner that supports service containers; confirm tests connect and query successfully.
6. Experiment by changing the alias, password, or database name in a test environment to observe each failure and pinpoint the responsible layer.
7. Trigger two concurrent pipelines and verify test data is isolated; if using an external database, create a separate schema per pipeline.

Once completed, you can run test applications against a database service in GitLab CI/CD, manage connection settings, and prepare test data cleanly. Keep CI databases ephemeral, isolated, and reproducible so every pipeline yields trustworthy results.
