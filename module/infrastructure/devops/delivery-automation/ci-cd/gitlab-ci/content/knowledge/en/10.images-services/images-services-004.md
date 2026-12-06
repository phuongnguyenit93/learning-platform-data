# Using `services` to Provide Databases or Auxiliary Services

In a GitLab CI/CD pipeline, an application often needs external components to run tests or builds, such as PostgreSQL, MySQL, Redis, MongoDB, or a message broker. The `services` keyword allows you to declare service images launched alongside a job. The main job connects to these services over the execution environment's internal network.

Service containers help create a reproducible testing environment without having to install a database or broker directly into the application's image. Each job has its own service lifecycle; a service is started to serve the job and cleaned up when the job finishes. Therefore, services are suitable for temporary job dependencies such as integration tests, contract tests, or testing an application that requires a cache/broker.

## 1. What are `services` and how do they work?

`services` is a job-level configuration keyword. Each item in the list specifies an auxiliary container image running alongside the job's primary image.

```yaml
integration_tests:
  stage: test
  image: node:22-alpine
  services:
    - name: postgres:16-alpine
      alias: db
  script:
    - npm ci
    - npm run test:integration
```

In this example:

- `image: node:22-alpine` is the primary environment that runs the commands in `script`.
- `services` instructs the Runner to launch an additional container from the `postgres:16-alpine` image.
- `alias: db` sets the hostname so the application in the job can reach PostgreSQL on the internal network.
- `script` installs dependencies and runs integration tests, during which the application connects to the database.

A service is not an independent job and does not have its own stage, `script`, or pipeline status. It is a dependency of the job that declares it. When the job finishes, the Runner stops and cleans up the service container according to the executor's mechanism.

```mermaid
flowchart TD
    J["GitLab job"] --> R["GitLab Runner"]
    R --> B["Build container<br/>job image"]
    R --> S1["Service container<br/>PostgreSQL: alias db"]
    R --> S2["Service container<br/>Redis: alias redis"]
    B -->|db:5432| S1
    B -->|redis:6379| S2
    B --> T["Script and integration tests"]
    S1 --> T
    S2 --> T
    T --> E["Job ends: clean up services"]
```

The hostname model in the diagram illustrates Docker executor networking. With the Kubernetes executor, the build and service containers reside in the same pod and share a network namespace; jobs typically connect to services via `localhost` and the corresponding port. Use the hostname appropriate for your runner's executor.

## 2. Declaring a service and setting an alias

A minimal service can be declared with just an image name:

```yaml
services:
  - postgres:16-alpine
```

For clearer configuration, use mapping syntax with `name` and `alias`:

```yaml
services:
  - name: postgres:16-alpine
    alias: db
```

The alias is the hostname that the job uses to connect to the service over the internal network. Choose short, memorable, and stable aliases such as `db`, `redis`, `mq`, or `search`. Avoid relying on hostnames auto-generated from the image name, because image names can include registries, namespaces, or separators that make the resulting hostname hard to predict.

When declaring multiple services, each service should have its own alias:

```yaml
services:
  - name: postgres:16-alpine
    alias: db
  - name: redis:7-alpine
    alias: redis
  - name: rabbitmq:3-management
    alias: mq
```

In this example, the job can connect to PostgreSQL at `db:5432`, Redis at `redis:6379`, and RabbitMQ at `mq` on the appropriate protocol port. These ports are service ports inside the job's network; normally there is no need to expose them to the Internet or configure port mappings as you would when running an app locally.

## 3. Providing configuration for a database service

Many official database images read environment variables to initialize a database, user, or password when the container starts. For example, with PostgreSQL:

```yaml
integration_tests:
  stage: test
  image: registry.example.com/ci/node-postgres:22
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app_test_user
    POSTGRES_PASSWORD: "$CI_TEST_DB_PASSWORD"
    DB_HOST: db
    DB_PORT: "5432"
    DB_NAME: app_test
    DB_USER: app_test_user
    DB_PASSWORD: "$CI_TEST_DB_PASSWORD"
  script:
    - npm ci
    - npm run test:integration
```

The job image in the example is a custom CI image containing Node.js and the required tools. `CI_TEST_DB_PASSWORD` must be declared in GitLab CI/CD variables; do not put real passwords in `.gitlab-ci.yml` or the repository. The `POSTGRES_*` variables are used by the PostgreSQL image to initialize the database; the `DB_*` variables are the settings read by the application under test.

Each image has its own set of initialization variables. For example, MySQL typically uses `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD`, and a root password variable as required by the image. MongoDB also has its own variables to create an initial user. Read the documentation of the image you are using to determine the exact variable names, required conditions, and data initialization behavior.

### Initial data and schema

A database service only provides the database process. It does not automatically know your application's schema, migrations, or sample data. The job needs to run the appropriate preparation steps before testing:

```yaml
script:
  - npm ci
  - npm run db:migrate
  - npm run db:seed:test
  - npm run test:integration
```

Migrations and seeds should be repeatable in the test environment. Avoid using production data or production credentials for ephemeral services. When running tests in parallel, each job should have its own database/schema or data isolation so jobs do not overwrite each other.

## 4. Connecting multiple auxiliary services

An application may need a database, cache, and message broker simultaneously. Declaring all of them in `services` lets the job build a consistent integration environment:

```yaml
integration_tests:
  stage: test
  image: registry.example.com/ci/node-postgres:22
  services:
    - name: postgres:16-alpine
      alias: db
    - name: redis:7-alpine
      alias: cache
    - name: rabbitmq:3-alpine
      alias: mq
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app_test_user
    POSTGRES_PASSWORD: "$CI_TEST_DB_PASSWORD"
    DB_HOST: db
    DB_PORT: "5432"
    REDIS_HOST: cache
    REDIS_PORT: "6379"
    AMQP_HOST: mq
    AMQP_PORT: "5672"
  script:
    - npm ci
    - npm run test:integration
```

The main job connects to each service using its alias and port. If running on the Kubernetes executor, adjust the host for the pod's shared network namespace—usually `localhost`—while ensuring services use distinct ports.

Declare only the dependencies that the tests actually need. Each service increases image pull time, CPU/memory usage, and diagnostic complexity. A pure unit-test job usually does not need to start a database and broker; reserve heavy services for integration tests or contract tests.

## 5. Waiting for a service to be ready before running tests

A container being created or in the `running` state does not mean the application inside is ready to accept connections. A database might still be initializing its data directory, applying configuration, or creating users; a broker also needs time to open ports and recover state.

GitLab Runner has a mechanism that waits for services via the ports exposed by the image. This mechanism helps catch some cases where the container has not opened a port yet, but it does not replace an application-level health check. A port can open before the database finishes initializing or before the user/schema is usable.

Include a bounded wait step with a clear message if it times out. For example, if the job image includes the PostgreSQL client:

```yaml
script:
  - npm ci
  - |
    deadline=$((SECONDS + 45))
    until pg_isready -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER"; do
      if [ "$SECONDS" -ge "$deadline" ]; then
        echo "Database did not become ready within 45 seconds" >&2
        exit 1
      fi
      sleep 1
    done
  - npm run test:integration
```

This snippet assumes the shell is Bash and the CI image has `pg_isready`. If the runner uses `sh` or the image lacks the PostgreSQL client, use a wait script compatible with the available shell and tools. You can replace this with bounded retries with backoff inside the test application itself, provided the wait time is capped and an eventual connection failure still fails the job.

A good health check verifies the exact condition the tests need: the database accepts connections with the expected user, the schema is ready, or the broker can receive requests. Checking only a TCP port is sometimes insufficient.

## 6. Customizing a service's startup command

Some images allow passing startup arguments to alter process configuration. GitLab supports the `command` attribute inside a service item:

```yaml
services:
  - name: redis:7-alpine
    alias: redis
    command: ["redis-server", "--appendonly", "no"]
```

`command` changes the arguments passed to the program inside the container as supported by the image. The exact syntax and behavior depend on the image's `ENTRYPOINT`/`CMD`. Check how the official image processes arguments before using custom settings.

If deeper customization is needed—such as config files, plugins, or certificates—build a custom service image or mount configuration via a mechanism permitted by the Runner administrator. Do not rely on modifying files inside the service container from the main job, because the two containers usually do not share a filesystem unless a shared volume mount is configured.

## 7. Networking differences across executors

The hostname used to reach a service depends on the executor and network configuration:

| Executor | Common connection method | What to verify |
|---|---|---|
| Docker executor | Job connects to the service via alias, e.g., `db:5432`. | The Runner must configure networking so the job and services can resolve DNS aliases. |
| Kubernetes executor | Build and service containers in the same pod share a network namespace; usually connect via `localhost` and service port. | Services must not bind the same port; service and pod configuration must be supported by the Runner. |
| Shell executor | Does not automatically create service containers from images via `services`. | Services must already exist on the runner host or be started separately outside this keyword. |

For example, `DB_HOST: db` works with the Docker executor when the service has alias `db`. If you move the job to the Kubernetes executor, re-check the host and usually switch it to `localhost`. Do not copy connection settings verbatim across executors without checking the network topology.

## 8. Environment variables and protecting sensitive information

Job variables are typically passed into the execution environment and can be used by service containers to initialize services. While convenient for test databases, this also means the service image can read sensitive configuration data.

Good practices:

- Store passwords, tokens, and keys in CI/CD variables or an integrated secret manager.
- Use variables dedicated to test environments; do not reuse production credentials.
- Mark sensitive variables as masked and protected when appropriate for the branch/tag scope.
- Run service images only from trusted registries and publishers.
- Pin image versions or digests to prevent unexpected changes.
- Do not print the entire environment with `env`, `printenv`, or log configs containing secrets.
- Do not pass secrets to jobs or services that do not need them.

Masking hides values in logs according to GitLab's rules, but it does not prevent processes inside the container from reading environment variables. An untrusted service image can exfiltrate data. Treat a service container as part of the workload that receives the permissions and data supplied by the job.

## 9. Data lifecycle and isolation between jobs

Service containers are typically created fresh for each job and cleaned up when the job finishes. A database data directory, Redis state, or queue inside an ephemeral service does not automatically persist for jobs in later stages to use.

If two jobs need the same kind of database, each job should start its own service and create its own test data. Do not use a previous job's service as a shared server for the pipeline. If you need to persist outputs between jobs, use artifacts, cache, or an externally managed storage system.

For parallel tests, avoid sharing the same database/schema where data can be overwritten. You can create a database per job ID, use separate namespaces/schemas, or reset data before each test run. Test fixtures should be reproducible so re-running a job does not depend on leftover state.

## 10. Common errors when using services

| Symptom | Possible cause | Resolution |
|---|---|---|
| `connection refused` | Service is not ready yet or application uses the wrong port. | Add a wait step with a timeout; verify the port the service listens on. |
| `getaddrinfo ENOTFOUND db` | Wrong alias, or executor/network does not resolve that hostname. | Check `alias`, Docker executor networking, or use `localhost` with the Kubernetes executor. |
| `ImagePullBackOff` or service image pull failure | Wrong name/tag, private registry missing credentials, or registry unreachable. | Check the image reference, pull credentials, and registry access permissions. |
| Database starts but tests report authentication failed | User/password or database name does not match the image's initialization variables. | Check environment variables and how the official image initializes users/databases. |
| Flaky tests | Job starts before service is ready or tests depend on leftover data. | Use readiness checks, data seeding/resetting, and explicit timeouts. |
| Service runs out of memory or is killed | Insufficient runner/node resources or overly heavy service configuration. | Monitor logs and metrics; use an appropriate image, limit concurrency, or adjust runner resources. |
| Job cannot see service config files | The two containers do not share a filesystem. | Pass configuration via variables, a custom image, or a supported volume mount. |
| Service works on Docker but fails on Kubernetes | Differences in hostname/network namespace. | Check the executor and use the right host/port for that environment. |

When investigating, check service container logs if the Runner provides them, job logs, pod/container status, and when the service opened its port. A connection error can stem from DNS, port, readiness, authentication, or network policy; classify it before modifying scripts.

## 11. Complete example: integration tests with PostgreSQL and Redis

The following example illustrates a job that requires a database and cache for integration testing:

```yaml
stages:
  - verify

integration_tests:
  stage: verify
  image: registry.example.com/ci/node-postgres:22
  services:
    - name: postgres:16-alpine
      alias: db
    - name: redis:7-alpine
      alias: redis
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app_test_user
    POSTGRES_PASSWORD: "$CI_TEST_DB_PASSWORD"
    DB_HOST: db
    DB_PORT: "5432"
    DB_NAME: app_test
    DB_USER: app_test_user
    DB_PASSWORD: "$CI_TEST_DB_PASSWORD"
    REDIS_HOST: redis
    REDIS_PORT: "6379"
  script:
    - npm ci
    - npm run db:migrate
    - npm run db:seed:test
    - npm run test:integration
```

This example assumes the repository defines the corresponding npm scripts, the CI image contains Node.js and the PostgreSQL client, the runner uses the Docker executor with working DNS aliases, and the `CI_TEST_DB_PASSWORD` variable is configured in GitLab. If using the Kubernetes executor, adjust `DB_HOST` and `REDIS_HOST` for the pod's network namespace. In a real pipeline, add steps to wait for the database and Redis to become ready before running migrations and tests.

Execution flow:

1. The Runner creates the job environment from the CI image and launches PostgreSQL and Redis.
2. The job uses aliases `db` and `redis` to connect to the two services.
3. The `POSTGRES_*` variables initialize the database; `DB_*` and `REDIS_*` configure the application.
4. The job installs dependencies, runs migrations, seeds test data, and runs integration tests.
5. When the job ends, the Runner stops the service containers; other jobs will create their own environments when needed.

## 12. Takeaways

`services` adds databases, caches, or brokers to a job using containers running alongside the execution environment. Declare images explicitly, set stable aliases, configure environment variables according to the service's documentation, and wait for readiness before running tests. The connection host depends on the executor: Docker typically uses DNS aliases, Kubernetes typically uses `localhost`, and the Shell executor does not automatically create service containers from images. Service data has a per-job lifecycle, so each job needs to prepare its own test data. Protecting secrets, trusting images, and monitoring service logs keep integration pipelines stable, secure, and easy to troubleshoot.
