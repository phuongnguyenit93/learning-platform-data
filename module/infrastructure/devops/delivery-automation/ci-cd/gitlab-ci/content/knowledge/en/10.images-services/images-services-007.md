# Service Configuration Variables, Credentials, and Test Data

In GitLab CI/CD, `services` enables jobs to use auxiliary containers such as PostgreSQL, MySQL, or Redis during builds and testing. The job runs in the container declared by `image`; each service runs in its own container and is reached over the network via a hostname or alias. For reliable testing, teams must configure service environment variables properly, supply appropriate credentials, and prepare reproducible test data.

This lesson belongs to the **Images and services** chapter of the **Designing GitLab CI/CD Pipelines with .gitlab-ci.yml** module, where learners practice jobs, stages, runners, builds, testing, packaging, and deployment. This lesson focuses on three areas tied to services: configuration variables, credentials, and test data.

## 1. Distinguishing the job image and services

`image` defines the container where the runner executes `before_script`, `script`, and `after_script`. `services` declares auxiliary containers that the job needs to connect to over the network. A service does not install extra tools into the job's container and does not replace the job's image.

For example, an application requiring PostgreSQL to run integration tests:

```yaml
test_api:
  image: node:22-alpine
  services:
    - name: postgres:16-alpine
      alias: db
  script:
    - npm ci
    - npm test
```

In this example:

- `node:22-alpine` is the job's execution environment. It needs Node.js and npm.
- `postgres:16-alpine` is the service running the database.
- `db` is the hostname the job uses to connect to PostgreSQL.
- `npm test` runs inside the job container, yet can connect to the database inside the service.

Declaring a PostgreSQL service does not make the `psql` command appear inside the Node.js container. If you want to invoke `psql`, choose a job image with the PostgreSQL client, install the client in the job image, or package the needed tools into a custom image.

Service containers are created by the runner before `before_script` and `script` run; services stop when the job finishes. Whether services can be used depends on the executor and runner configuration. Use an executor that supports service containers, such as Docker or Kubernetes, and confirm the runner can pull images, set up networking, and start services.

## 2. Connection addresses: hostname, alias, and port

The job and each service are separate containers. In the Docker executor, the job connects to a service via a hostname derived from the image name or a declared alias. Do not use `localhost` to connect to a database service, because `localhost` points to the job container itself.

Setting an explicit alias keeps configuration readable and avoids relying on default hostname generation rules:

```yaml
services:
  - name: postgres:16-alpine
    alias: db
  - name: redis:7-alpine
    alias: cache
```

The job can use:

- `db:5432` to connect to PostgreSQL.
- `cache:6379` to connect to Redis.

When multiple services use the same image or long image names, explicit aliases prevent hostname confusion. If multiple services depend on each other, configure networking so they can resolve hostnames and connect on the required ports. With the Docker executor, you can enable a dedicated network per job using the `FF_NETWORK_PER_BUILD` variable:

```yaml
variables:
  FF_NETWORK_PER_BUILD: "true"
```

A dedicated network per job allows the job's containers to communicate via aliases and limits network sharing across jobs. The exact setup should align with your executor, GitLab Runner version, and organizational network policy.

| Component | Where it runs | Example hostname/port | Role |
|---|---|---|---|
| Job container | Container declared via `image` | In Docker executor, `localhost` is the job container itself | Runs scripts, tests, and clients |
| PostgreSQL service | Auxiliary container | `db:5432` | Stores relational data for tests |
| Redis service | Auxiliary container | `cache:6379` | Provides cache or test queues |

## 3. Passing configuration variables to a service

Services often read environment variables to initialize a database, user, password, port, or operating mode. For example, the official PostgreSQL image uses variables such as:

- `POSTGRES_DB`: name of the database created at initialization.
- `POSTGRES_USER`: user created at initialization; in the official PostgreSQL image, this user has superuser privileges in the test instance.
- `POSTGRES_PASSWORD`: password for that user.
- `PGDATA`: PostgreSQL data directory.

Variables declared in `.gitlab-ci.yml` at the pipeline or job level are passed to service containers. Thus, variables used to configure a service can be declared inside the job:

```yaml
test_api:
  image: postgres:16-alpine
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    FF_NETWORK_PER_BUILD: "true"
    POSTGRES_DB: "app_test"
    POSTGRES_USER: "ci_user"
    POSTGRES_PASSWORD: "ci-only-password"
    DB_HOST: "db"
    DB_PORT: "5432"
  script:
    - echo "Running tests against database app_test"
```

In this example, the job's YAML variables are provided to both the job and the service. `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD` configure PostgreSQL; `DB_HOST` and `DB_PORT` provide connection details that application scripts can use.

The illustrative password `ci-only-password` is only for a single-use database inside the job. Never use this password for shared or production environments. Values declared in `.gitlab-ci.yml` are stored with the repository and visible to anyone with read access to the source code.

### Using `services:variables` for an individual service

When you need variables scoped only to a single service, you can declare `variables` directly under that service item:

```yaml
test_api:
  image: postgres:16-alpine
  services:
    - name: postgres:16-alpine
      alias: db
      variables:
        POSTGRES_DB: "app_test"
        POSTGRES_USER: "ci_user"
        POSTGRES_PASSWORD: "ci-only-password"
  script:
    - echo "Service db initialized with database app_test"
```

Variables in `services:variables` are passed only to that specific service container; they do not automatically appear in the job container. This syntax is well suited for static service configuration and separating service initialization variables from the job environment.

Note: values in `services:variables` do not support variable references or interpolation. Do not write `POSTGRES_PASSWORD: "$TEST_DB_PASSWORD"` here expecting GitLab to substitute the variable. If you need dynamic values from CI/CD variables, use the YAML variable mapping approach described in the next section.

## 4. Supplying credentials without putting real passwords in YAML

Service credentials must have an appropriate scope and lifecycle. For an ephemeral database created per job, a non-sensitive test password can be used. For external systems or data requiring protection, store credentials in **Settings > CI/CD > Variables** or use your organization's secrets mechanism.

There is an important distinction: variables created in the GitLab UI are not passed directly to service containers by default. Service containers are not treated as trusted by default. Variables declared in `.gitlab-ci.yml` are passed to services by default.

If a service truly needs a UI-defined variable, you can map it to another variable declared in YAML:

```yaml
variables:
  POSTGRES_PASSWORD: "$TEST_DB_PASSWORD"
```

In this example, `TEST_DB_PASSWORD` is a CI/CD variable managed in the GitLab UI; `POSTGRES_PASSWORD` is a YAML variable referencing it. The mapped variable name must differ from the original variable name so GitLab can expand the reference. Verify variable expansion settings and limits for masked variables in your GitLab version. Never print values to logs to check them.

When mapping a UI variable into YAML, that value becomes available in the service environment. Do this only when the service image is trusted and genuinely requires credentials. Any code running inside the service container can read the environment variables given to it; therefore, passing secrets to a service expands the surface where secrets could be exposed.

### Principles for protecting credentials

- Never store production passwords, real tokens, or private keys in `.gitlab-ci.yml`.
- Use dedicated credentials for test databases; restrict user privileges strictly to the test database and required operations.
- Pass secrets only to services that actually need them.
- Use protected variables for pipelines and branches matching protection policies.
- Never grant production secrets to pipelines running unreviewed code or merge requests from untrusted sources.
- Never print environment variables, commands containing passwords, or secret file contents to logs.
- Delete or rotate test credentials if they are reused outside the scope of a job.

## 5. Preparing test data for a service

A new database service typically starts empty. The job must create the schema and load test data before running integration tests. A controllable approach is to store a seed script in the repository, such as `ci/seed.sql`.

```sql
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);

INSERT INTO customers (id, name)
VALUES
    (1, 'Test customer A'),
    (2, 'Test customer B')
ON CONFLICT (id)
DO UPDATE SET name = EXCLUDED.name;
```

This script creates the table if missing and inserts two test records. `ON CONFLICT` makes the seed operation repeatable without producing duplicate primary key errors. The data can be tailored to your application schema.

Once the service is ready, the job runs the seed script with `psql`:

```sh
export PGPASSWORD="$POSTGRES_PASSWORD"

psql \
  --host="$DB_HOST" \
  --port="$DB_PORT" \
  --username="$POSTGRES_USER" \
  --dbname="$POSTGRES_DB" \
  --set=ON_ERROR_STOP=1 \
  --file=ci/seed.sql
```

The `ON_ERROR_STOP=1` option tells `psql` to stop and return an error if an SQL statement fails. This prevents the job from continuing tests against partially loaded data.

Test data should be:

- Created from scratch or reset deterministically for each job.
- Free of personal data or copies of production data.
- Predictable in value so tests can assert deterministic outcomes.
- Seeded via scripts that can be code-reviewed and re-run.
- Independent of the random execution order of other tests.
- Cleaned up along with the service when the job ends.

Do not pull copies of a production database onto runners just to generate test data. Create synthetic fixtures, mock data, or anonymized datasets in accordance with organizational policy.

## 6. Waiting for service readiness before connecting

The Runner probes ports exposed by service images and may emit a warning if a service fails to open a port in time. However, an open port does not guarantee the database has finished initializing, creating users, or loading schemas.

Check readiness from the job using a dedicated tool, such as `pg_isready` for PostgreSQL:

```sh
attempt=0

until pg_isready --host="$DB_HOST" --port="$DB_PORT" --username="$POSTGRES_USER"; do
  attempt=$((attempt + 1))

  if [ "$attempt" -ge 30 ]; then
    echo "PostgreSQL was not ready after 30 attempts" >&2
    exit 1
  fi

  sleep 1
done

echo "PostgreSQL is ready"
```

A bounded loop prevents waiting forever if a service fails to start. If retries run out, the job exits with an error code and the logs reveal the most recent failure cause.

A fixed `sleep 10` might pass on a fast machine yet fail on a busy runner or when a database takes longer to initialize. Protocol-level readiness checks are much more reliable.

## 7. Complete example: PostgreSQL service with credentials and seed data

The following example uses the PostgreSQL image as the job environment so `psql` and `pg_isready` are available. `entrypoint: [""]` clears the image's default entrypoint in the job container so the runner can run the shell script. The PostgreSQL service still uses its default entrypoint to initialize the database.

```yaml
stages:
  - test

integration_tests:
  stage: test
  image:
    name: postgres:16-alpine
    entrypoint: [""]
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    FF_NETWORK_PER_BUILD: "true"
    DB_HOST: "db"
    DB_PORT: "5432"
    POSTGRES_DB: "app_test"
    POSTGRES_USER: "ci_user"
    POSTGRES_PASSWORD: "ci-only-password"
  script:
    - export PGPASSWORD="$POSTGRES_PASSWORD"
    - |
      attempt=0
      until pg_isready --host="$DB_HOST" --port="$DB_PORT" --username="$POSTGRES_USER"; do
        attempt=$((attempt + 1))
        if [ "$attempt" -ge 30 ]; then
          echo "PostgreSQL is not ready" >&2
          exit 1
        fi
        sleep 1
      done
    - psql --host="$DB_HOST" --port="$DB_PORT" --username="$POSTGRES_USER" --dbname="$POSTGRES_DB" --set=ON_ERROR_STOP=1 --file=ci/seed.sql
    - |
      customer_count="$(psql --host="$DB_HOST" --port="$DB_PORT" --username="$POSTGRES_USER" --dbname="$POSTGRES_DB" --tuples-only --no-align --command='SELECT COUNT(*) FROM customers;')"
      if [ "$customer_count" != "2" ]; then
        echo "Invalid test data: expected 2 customers, got $customer_count" >&2
        exit 1
      fi
    - ./ci/run-integration-tests.sh
```

In this example:

1. The Runner starts the job container and the PostgreSQL service.
2. The service receives its database configuration from YAML variables.
3. The job connects to hostname `db` on port `5432`.
4. `pg_isready` confirms PostgreSQL is accepting connections.
5. `psql` populates data from `ci/seed.sql`.
6. The job verifies the expected record count and then runs integration tests.
7. When the job ends, the runner stops the service containers created for the job.

The password in the example is solely for illustrating an ephemeral database. If using credentials from the GitLab UI, map them as described in Section 4 and carefully evaluate passing secrets into service containers.

In real projects, the job image is typically an application image containing your runtime and database client. In that case, replace `postgres:16-alpine` under `image` with an application-appropriate image, install the PostgreSQL client in that image, and keep PostgreSQL only under `services`.

## 8. Using multiple services in a single job

An integration test may require both a database and a cache. Each service should have its own alias and configuration so the application connects to the right destination:

```yaml
integration_tests:
  image: node:22-alpine
  services:
    - name: postgres:16-alpine
      alias: db
      variables:
        POSTGRES_DB: "app_test"
        POSTGRES_USER: "ci_user"
        POSTGRES_PASSWORD: "ci-only-password"
    - name: redis:7-alpine
      alias: cache
  variables:
    FF_NETWORK_PER_BUILD: "true"
    DB_HOST: "db"
    DB_PORT: "5432"
    DB_NAME: "app_test"
    DB_USER: "ci_user"
    DB_PASSWORD: "ci-only-password"
    REDIS_HOST: "cache"
    REDIS_PORT: "6379"
  script:
    - npm ci
    - npm run test:integration
```

The application can read `DB_HOST`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, and `REDIS_HOST` from job variables. Because variables in PostgreSQL's `services:variables` are supplied only to the database service, the example declares a separate set of connection details for the application. The repeated password here is solely a single-use credential for a test database. Redis uses its default configuration in this example; if a password or custom mode is required, read the chosen Redis image's documentation and declare the corresponding configuration.

When using multiple services, make clear which service needs which variables. Do not put every credential into global variables if only one service needs them. Small configurations with explicit aliases and clear responsibilities make connection troubleshooting easier.

## 9. Diagnosing service configuration errors

| Symptom | Possible cause | What to check |
|---|---|---|
| `could not translate host name` | Wrong alias or service is not on the job network | Check `alias`, executor, and network configuration |
| `connection refused` | Service is not ready yet or wrong port | Use a readiness tool, check the port, and inspect service logs |
| `password authentication failed` | User/password mismatch between job and service | Check variable names, mapped values, and image settings |
| `database does not exist` | Wrong database name or service failed to initialize the expected database | Check `POSTGRES_DB` and initialization logs |
| `psql` command not found | Job image lacks the PostgreSQL client | Use an image with the client or install it in the job image |
| Tests run before seeding finishes | Missing readiness step or seed not awaited | Run seeding sequentially with `ON_ERROR_STOP=1` |
| UI secret does not appear in service | UI variables are not passed to services by default | Map to another YAML variable if the service truly needs it and is trusted |

When enabling `CI_DEBUG_SERVICES` to collect service logs, service logs are interleaved into the job trace alongside job logs. This mechanism can expose even masked variables if the service prints them to logs, so enable it only during active troubleshooting in a test environment and ensure the service does not log passwords, tokens, or sensitive data.

## 10. Hands-on exercise: testing an application with a database service

Perform this exercise in a test project or a separate branch. Do not use production data and do not grant jobs production access.

**Step 1 — Declare a PostgreSQL service.**

Add the `postgres:16-alpine` service with alias `db`. Declare a job-specific database, user, and password.

**Step 2 — Verify connectivity.**

From the job container, run `pg_isready` against host `db` and port `5432`. Try changing the alias to an incorrect one to observe the hostname resolution error, then restore it.

**Step 3 — Load test data.**

Create `ci/seed.sql` to create a table and insert a few mock records. Run it with `psql` and `ON_ERROR_STOP=1`.

**Step 4 — Validate data.**

Query the record count and compare it with the expected value. Deliberately introduce an error into an SQL statement to verify that the job stops before running tests.

**Step 5 — Add credentials from the GitLab UI.**

Create a test variable in Settings > CI/CD > Variables. Do not use real passwords or production variables. Observe that the UI variable does not automatically appear in the service; then map it to a different YAML variable per GitLab documentation and confirm the service can use it without printing its value to logs.

**Step 6 — Add a second service.**

Declare Redis with alias `cache` and configure the application to connect to both hostnames. Confirm tests use both the database and cache properly.

**Step 7 — Verify reproducibility.**

Run the pipeline multiple times and confirm each run gets a fresh service environment and seed data yields consistent results independent of previous runs.

Upon completion, learners should be able to explain:

1. Why must the job use the `db` alias instead of `localhost`?
2. How do variables declared in YAML differ from variables created in the GitLab UI when passed to services?
3. Can `services:variables` reference other variables?
4. Why should production credentials never be passed to services in untrusted merge requests?
5. Why are readiness checks and seed scripts needed before running integration tests?
6. Why should test data be recreated deterministically on every run?

## 11. Design principles

Services are part of the test environment, so their configuration must be reproducible and least-privilege. Pin image versions instead of using `latest`, choose clear aliases, scope variables properly, use dedicated credentials, and prepare repeatable test data.

Grant services only the variables and permissions they need. In particular, remember that service containers can read any YAML variables passed to them. Do not pass sensitive secrets to untrusted service images, do not use production data as fixtures, and never allow test jobs access to release environments.

## 12. Conclusion

In GitLab CI/CD, `image` provides the execution environment for a job, while `services` starts auxiliary containers such as databases and caches. Jobs connect to services by hostname or alias, using environment variables to configure both services and application scripts.

Variables declared in YAML are passed to services; UI-defined variables are not passed by default because service containers are untrusted. When a service needs a secret, map it intentionally and supply it only to trusted services. Combining readiness checks, reproducible seed data, and test-only credentials keeps integration tests stable, easy to diagnose, and secure.

## References

- [GitLab Docs: Services](https://docs.gitlab.com/ci/services/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Use CI/CD variables in job scripts](https://docs.gitlab.com/ci/variables/job_scripts/)
- [GitLab Docs: CI/CD variables](https://docs.gitlab.com/ci/variables/)
