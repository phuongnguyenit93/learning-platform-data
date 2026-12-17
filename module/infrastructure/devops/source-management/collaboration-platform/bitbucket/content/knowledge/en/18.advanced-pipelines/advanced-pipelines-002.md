# Using Service Containers for Databases and Test Dependencies

A unit test can run completely in memory, but an **integration test** often needs to connect to the real systems an application depends on: PostgreSQL/MySQL for data persistence, Redis for caching, a message broker for publishing events, or a stub API for verifying HTTP communication. If a team shares a staging database or points tests at a service running on a developer's laptop, test outcomes can become dependent on stale data, network quirks, or someone else's state. **Service containers** in **Bitbucket Pipelines Cloud** provide a way to spin up **ephemeral dependencies per build step**, making tests far more reproducible.

This lesson belongs to the **Advanced Pipelines** chapter of the **COLLABORATION_BITBUCKET** module. Learners combine service containers with Git workspaces/repositories, branches, pull requests (PRs), code reviews, merge checks, Pipelines, webhooks, self-hosted runners, and security practices to validate code changes before team integration or release.

> **Key takeaway:** Service containers are declared under `definitions: services` but **only actually start when a step specifies `services: - <name>`**. In supported Linux Docker environments, the build container and service containers of **the same step** share networking, so applications typically connect via **`127.0.0.1:<port>`**. Bitbucket **does not automatically wait for PostgreSQL/Redis/MySQL initialization to finish**; you must add a bounded readiness check before running migrations and integration tests.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Explain the differences between a **build container**, a **service container**, a **Docker-in-Docker service**, a **cache**, an **artifact**, and a staging database.
2. Correctly declare services under `definitions.services` and attach them to a step with `step.services`.
3. Connect applications to PostgreSQL, MySQL, and Redis using the host and port appropriate for the Pipelines environment.
4. Write readiness checks with **deadlines and clear error messages**, avoiding fixed `sleep` delays that blindly assume a service is ready.
5. Use **secured repository variables** for credentials, distinguishing variables injected into the service from variables available in the build container.
6. Calculate memory budgets when a step runs multiple services, understand container limits, and choose an appropriate step `size`.
7. Explain the **per-step service lifecycle** and its implications for parallel steps, migrations, fixtures, caches, and test isolation.
8. Distinguish self-hosted **Linux Docker runners** from **Linux Shell/Windows/macOS shell runners** regarding service container support.
9. Diagnose startup errors, DNS issues, connection refused errors, authentication failures, OOM kills, port collisions, and flaky tests.
10. Integrate database-backed tests with PRs, Code Insights/commit status, and merge checks without equating "connected to DB" with "code is approved."

## 2. Architecture: Build Container and Service Containers

When Pipelines runs a step that uses a database service, the platform creates a **build environment** for the `script` commands and **separate containers** for the declared services. Both components have a lifecycle tied to that step and communicate over networking configured by Bitbucket.

~~~mermaid
flowchart TD
    G["Push or Pull Request on Bitbucket"] --> P["Bitbucket Pipelines: integration-test step"]
    P --> B["Build container: Node.js / Java / Python + test runner"]
    P --> D["Service: PostgreSQL port 5432"]
    P --> R["Service: Redis port 6379"]
    P --> W["Service: API stub port 8080, if needed"]
    B -->|"127.0.0.1:5432"| D
    B -->|"127.0.0.1:6379"| R
    B -->|"127.0.0.1:8080"| W
    B --> T["Test result + logs + build status"]
    T --> M["PR review / merge checks"]
~~~

### 2.1. Concepts to Distinguish

| Concept | Role | Does data persist after the step finishes? |
| --- | --- | --- |
| **Build container** | Runs `script` commands, installs dependencies, runs migrations and test runners | Do not rely on the container filesystem to preserve data for another step |
| **Service container** | Runs PostgreSQL, Redis, MySQL, MongoDB, stub APIs, or auxiliary brokers | **No**; it is an ephemeral per-step dependency |
| **`definitions.services`** | Describes the image, memory, and variables of a reusable service | Configuration only; does not create a container yet |
| **`step.services`** | Selects which services start for the **current step** | Scoped to the step |
| **Docker service / DinD** | Enables running `docker build`, `docker run`, pipes, etc., depending on runtime | **Different** from a database service |
| **Cache** | Speeds up dependency downloads such as npm or Maven | May be reused across builds; not database state |
| **Artifact** | Passes result files between steps, such as coverage or JUnit XML | Stored per retention rules; not a long-lived DB server across steps |
| **Staging database** | Long-lived database deployed outside the pipeline | Should not be shared as a data source for untrusted PR tests |

For example, defining Redis in YAML does not mean Redis runs in every step. A lint-only step can **omit `services`**, saving resources, while only the integration test step declares PostgreSQL/Redis.

### 2.2. Service Lifecycle

~~~text
PR created/updated
   ↓
Pipelines selects integration step
   ↓
Bitbucket starts build container and service containers
   ↓
script waits for services → runs migrations/seeds → runs tests
   ↓
step ends → services from this step are no longer reachable DBs
   ↓
another step (if it needs a DB) gets its own fresh service instance
~~~

**Do not run `npm run db:migrate` in one step with a PostgreSQL service and expect the next `npm run test:integration` step to access that database if the second step omits the service.** Even when two steps reference the same service name, you must never assume data initialized in the earlier step still exists in the later step.

## 3. Prerequisites and Product Scope

### 3.1. Bitbucket Cloud and Pipelines

- A Bitbucket Cloud repository with **Bitbucket Pipelines** enabled.
- A valid `bitbucket-pipelines.yml` at the **repository root**.
- Permission to modify branches/repository files, open PRs, and view build logs according to policy.
- Build and service images must be pullable from their respective registries.
- A real test suite must exist in the project: e.g., `npm run test:integration`, Flyway, Alembic, Prisma, Maven, or Gradle.
- Safe **test data, schemas, and migrations** without relying on production data.
- Sufficient memory and a compatible runner (section 11).

This lesson assumes a **Linux Docker environment on Pipelines Cloud**. The `services` syntax here applies to **Bitbucket Pipelines Cloud**; organizations using **Bitbucket Data Center** typically run CI on Jenkins, Bamboo, or another CI platform using that platform's own service-container syntax—**do not copy Pipelines Cloud YAML verbatim to Data Center**.

### 3.2. Choosing the Right Test Level

| Test type | Needs a service container? | Example |
| --- | --- | --- |
| Pure unit test | Usually **no** | Shipping fee calculation, input validation |
| Contract/schema test | Depends on case | Validating JSON schemas without a DB |
| Integration test | Usually **yes** | Repository/DAO querying real PostgreSQL |
| Cache integration test | Yes, when Redis behavior matters | TTL, invalidation, key collisions |
| Messaging integration test | Yes, if a real broker is needed | RabbitMQ publish/consume |
| External API contract test | Can use an **HTTP stub service** | Timeouts, 429/500 errors, and provider payloads |
| Production-like end-to-end test | Can use a dedicated environment rather than cramming everything into service containers | Controlled staging deployment checks |

**Do not stuff every external dependency into services just to mimic production.** Choose services that provide meaningful test signal; mock APIs that incur usage fees, depend on flaky external networks, or involve sensitive data.

## 4. Basic Service Container Syntax

Below is a minimal valid `bitbucket-pipelines.yml` structure:

~~~yaml
image: node:22-bookworm

definitions:
  services:
    redis:
      image: redis:7-alpine

pipelines:
  default:
    - step:
        name: Check Redis connectivity
        services:
          - redis
        script:
          - apt-get update -qq
          - apt-get install -y --no-install-recommends redis-tools
          - redis-cli -h 127.0.0.1 -p 6379 ping
~~~

**Breakdown:**

- `image: node:22-bookworm` is the **build image**, running shell commands and `redis-cli`.
- `definitions.services.redis.image` is the **service image**, running Redis separately.
- `step.services: - redis` **activates** the service for this step.
- `redis-cli -h 127.0.0.1 -p 6379 ping` contacts Redis in the same step and returns `PONG` once ready.
- This snippet lacks a readiness retry loop; Redis might still be starting up. Later sections show the proper pattern.

**No Docker Compose `ports:` is needed**, and do not default to hostname `redis` in Linux Docker Pipelines: Atlassian documents that services and the build container communicate over **localhost/127.0.0.1**. For PostgreSQL and MySQL, using `127.0.0.1` avoids clients interpreting `localhost` as a Unix socket or attempting IPv6.

### 4.1. Configuration Components

| Where declared | Key | Effect |
| --- | --- | --- |
| Top-level | `image` | Selects the build image |
| `definitions.services.<service>` | `image` | Selects the service Docker image |
| `definitions.services.<service>` | `variables` | Injects environment variables into the service container |
| `definitions.services.<service>` | `memory` | Sets the service RAM limit in MB |
| `pipelines...step` | `services` | Selects which services start for the step |
| `pipelines...step` | `size` | Allocates total RAM/CPU budget for the step |
| `pipelines...step` | `script` | Waits for readiness, runs migrations/fixtures, and executes tests |
| `pipelines...step` | `runs-on` | Selects a self-hosted runner when needed |

**Note:** `type: docker` under `definitions.services` is for custom-named **Docker-in-Docker services** per Atlassian docs; **do not add `type: docker` to PostgreSQL or Redis** as if every service needed it.

## 5. PostgreSQL Service for Integration Tests

### 5.1. Selecting an Image and Connection Details

This example uses the PostgreSQL 16 image from Docker Hub and a test-only database:

~~~text
Docker image      : postgres:16-alpine
Database          : checkout_test
User              : ci_test
Password          : secured variable CI_DB_PASSWORD
Network host      : 127.0.0.1
Network port      : 5432
Data persistence  : do not rely on persistence across steps
~~~

These are **sample parameters**, not fixed project credentials. Choose image tags deliberately—avoid `latest` when reproducible builds matter. For strict reproducibility, consider pinning the **image digest** with a patch-update process.

### 5.2. Complete PostgreSQL Step Configuration

Suppose a Node.js project has `package-lock.json` and `db:migrate:test` and `test:integration` scripts in `package.json`:

~~~yaml
image: node:22-bookworm

definitions:
  services:
    postgres:
      image: postgres:16-alpine
      memory: 1024
      variables:
        POSTGRES_DB: checkout_test
        POSTGRES_USER: ci_test
        POSTGRES_PASSWORD: $CI_DB_PASSWORD

pipelines:
  pull-requests:
    '**':
      - step:
          name: PostgreSQL integration tests
          services:
            - postgres
          script:
            - test -n "$CI_DB_PASSWORD" || { echo "Missing test DB password"; exit 1; }
            - apt-get update -qq
            - apt-get install -y --no-install-recommends postgresql-client
            - |
              ready=0
              for attempt in $(seq 1 30); do
                if pg_isready -h 127.0.0.1 -p 5432 -U ci_test -d checkout_test >/dev/null 2>&1; then
                  ready=1
                  break
                fi
                sleep 2
              done
              if [ "$ready" != "1" ]; then
                echo "PostgreSQL not ready after 60s"
                exit 1
              fi
            - export PGHOST=127.0.0.1
            - export PGPORT=5432
            - export PGUSER=ci_test
            - export PGDATABASE=checkout_test
            - export PGPASSWORD="$CI_DB_PASSWORD"
            - psql -X -v ON_ERROR_STOP=1 -Atqc "SELECT current_database()"
            - npm ci
            - npm run db:migrate:test
            - npm run test:integration
~~~

**What happens during execution?**

1. An internal PR triggers the pipeline via `pull-requests: '**'`.
2. The step receives a Node build container and a PostgreSQL service container.
3. The PostgreSQL image initializes the database and user from `POSTGRES_*`.
4. The script verifies `CI_DB_PASSWORD` is non-empty, installs the PostgreSQL client, and **waits for the service port to respond**.
5. `PGHOST`, `PGPORT`, `PGUSER`, `PGDATABASE`, and `PGPASSWORD` allow `psql` and libpq-based PostgreSQL clients to connect.
6. `SELECT current_database()` performs a **real authenticated query check**, not just a port probe.
7. The project runs test schema migrations, followed by integration tests.
8. If any test command fails, the step is marked failed per Pipelines behavior and the status appears on the PR/build.

**Prerequisites for real execution:** the repository must define those npm scripts; application code must read the corresponding connection variables (or map them safely to `DATABASE_URL`); Pipelines must be enabled; and the secured variable `CI_DB_PASSWORD` must exist. Do not copy the template verbatim and blame the service if `npm run db:migrate:test` does not exist.

### 5.3. Why Readiness Alone Is Insufficient if the Password Is Wrong

`pg_isready` reports whether PostgreSQL **is accepting connections**, **not whether the user, password, and database match in all cases**. That is why the example runs:

~~~bash
psql -X -v ON_ERROR_STOP=1 -Atqc "SELECT current_database()"
~~~

This command must authenticate against `checkout_test` as the configured user; if the password is wrong or the database is missing, the step fails immediately. **Never print `PGPASSWORD` or a database URL containing a password to logs.**

### 5.4. Migrations, Fixtures, and Cleanup

Once the database is ready:

~~~text
1. Verify database connection
2. Apply migrations from the current repository commit
3. Seed a small, deterministic set of fixtures
4. Run integration tests
5. Export JUnit/coverage reports if configured
6. End step; no long-lived DB state needs to be retained
~~~

Avoid hardcoding `DROP DATABASE` statements targeting staging or production. CI migration scripts should **verify the target DB/test environment name** before wiping data; ideally, use an isolated database created by the service container with zero network route to real databases.

## 6. Redis Service for Caching and TTL Tests

Redis is commonly used to cache sessions, coupon codes, rate-limit counters, or pub/sub channels. While an in-memory fake may suffice for unit tests checking interfaces, integration tests covering **TTL, key expiration, atomic operations, or Redis protocol behavior** need real Redis.

### 6.1. Redis Pipeline Example

~~~yaml
image: node:22-bookworm

definitions:
  services:
    redis-cache:
      image: redis:7-alpine
      memory: 256

pipelines:
  pull-requests:
    '**':
      - step:
          name: Redis cache integration tests
          services:
            - redis-cache
          script:
            - apt-get update -qq
            - apt-get install -y --no-install-recommends redis-tools
            - |
              ready=0
              for attempt in $(seq 1 30); do
                if [ "$(redis-cli -h 127.0.0.1 -p 6379 ping 2>/dev/null)" = "PONG" ]; then
                  ready=1
                  break
                fi
                sleep 1
              done
              if [ "$ready" != "1" ]; then
                echo "Redis not ready"
                exit 1
              fi
            - export REDIS_HOST=127.0.0.1
            - export REDIS_PORT=6379
            - npm ci
            - npm run test:cache
~~~

**Note:** The default Redis image may not require a password. This pattern is suitable only for **ephemeral, isolated test services inside a step**, not for production Redis exposed to the Internet. If tests require ACLs, TLS, passwords, or Redis Cluster, configure an appropriate service image/entrypoint and connection parameters.

### 6.2. Behavioral Testing Example

Suppose a test verifies automatic cache expiration:

~~~text
1. Set key coupon:PAY-241 with a 2-second TTL.
2. GET immediately after SET -> returns the cached value.
3. Wait for TTL + a safety margin, GET -> key is no longer present.
4. Verify the application falls back to the database.
~~~

**Do not write tests that depend on exact millisecond OS/CI scheduling.** Avoid overly tight sleeps and nondeterministic timing; where possible, test TTL logic with polling or fake clocks at the unit layer and verify real Redis interactions in integration tests.

## 7. Running PostgreSQL and Redis Together in One Step

A Checkout application may read orders from PostgreSQL while caching coupons in Redis. In that case, run both services **in the same step** so a single test can exercise the end-to-end application data path.

### 7.1. Multi-Service Example with an Explicit RAM Budget

~~~yaml
image: node:22-bookworm

definitions:
  services:
    db:
      image: postgres:16-alpine
      memory: 2048
      variables:
        POSTGRES_DB: checkout_test
        POSTGRES_USER: ci_test
        POSTGRES_PASSWORD: $CI_DB_PASSWORD
    cache:
      image: redis:7-alpine
      memory: 256

pipelines:
  pull-requests:
    '**':
      - step:
          name: Checkout DB + Redis integration
          size: 2x
          services:
            - db
            - cache
          script:
            - test -n "$CI_DB_PASSWORD" || { echo "Missing CI_DB_PASSWORD"; exit 1; }
            - apt-get update -qq
            - apt-get install -y --no-install-recommends postgresql-client redis-tools
            - |
              db_ready=0
              cache_ready=0
              for attempt in $(seq 1 30); do
                pg_isready -h 127.0.0.1 -p 5432 -U ci_test -d checkout_test >/dev/null 2>&1 && db_ready=1
                [ "$(redis-cli -h 127.0.0.1 -p 6379 ping 2>/dev/null)" = "PONG" ] && cache_ready=1
                [ "$db_ready" = "1" ] && [ "$cache_ready" = "1" ] && break
                sleep 2
              done
              if [ "$db_ready" != "1" ] || [ "$cache_ready" != "1" ]; then
                echo "Required service(s) unavailable"
                exit 1
              fi
            - export PGHOST=127.0.0.1
            - export PGPORT=5432
            - export PGUSER=ci_test
            - export PGDATABASE=checkout_test
            - export PGPASSWORD="$CI_DB_PASSWORD"
            - export REDIS_HOST=127.0.0.1
            - export REDIS_PORT=6379
            - psql -X -v ON_ERROR_STOP=1 -Atqc "SELECT 1"
            - npm ci
            - npm run db:migrate:test
            - npm run test:integration
~~~

**Key difference from typical Docker Compose:** the app does not connect to `db:5432` or `cache:6379`; it connects to `127.0.0.1:5432` and `127.0.0.1:6379` in Linux Docker Pipelines. **Here, `db` and `cache` are YAML service identifiers, not automatic DNS hostnames.**

**Workflow when code changes:**

1. A developer pushes a branch or updates a PR.
2. The pipeline runs the integration step with both PostgreSQL and Redis.
3. Migrations create the schema in the temporary database.
4. Tests write an order to PostgreSQL, cache coupon state in Redis, invalidate/delete it, and read again.
5. If Redis is not ready or DB auth fails, the step **fails explicitly** instead of running against stale state.
6. Reviewers inspect the build status on the **latest commit** before Approving or Merging.

### 7.2. Why Does This Example Use `size: 2x`?

A `2x` step provides **8192 MB** of total RAM per Bitbucket documentation. Here:

~~~text
Memory budget of 2x step            : 8192 MB
PostgreSQL service                  : 2048 MB
Redis service                       :  256 MB
Build container + agent overhead    : 5888 MB
---------------------------------------------
Total                                 8192 MB
~~~

This is the **maximum allocated budget**, not actual RAM consumed. While a `1x` step with 2048 MB DB + 256 MB Redis can still fit within budget, `2x` gives the build and test runner extra headroom for heavier test suites; weigh cost and plan limits accordingly.

### 7.3. Adding More Services

You can add stub APIs, message brokers, or search engines if tests genuinely require them. However:

- Pipelines enforces a **maximum of 5 service containers per step** per Atlassian docs.
- Services in a step share a **single RAM budget** with the build container.
- If two services bind **the same localhost port**, a port conflict occurs; change one service's port or split tests into separate steps.
- Simply bumping `size` does not automatically make services start faster or fix schema bugs.
- If dozens of services are needed, consider **Docker Compose/Testcontainers** or a dedicated integration environment, accounting for Docker runtime/runner requirements and added complexity.

## 8. MySQL Service: User and Socket Differences vs. PostgreSQL

Bitbucket Pipelines also supports MySQL database images. Here is an example using MySQL 8.4 (LTS) with a dedicated test-only account:

~~~yaml
image: node:22-bookworm

definitions:
  services:
    mysql:
      image: mysql:8.4
      variables:
        MYSQL_DATABASE: checkout_test
        MYSQL_USER: ci_test
        MYSQL_PASSWORD: $CI_MYSQL_PASSWORD
        MYSQL_ROOT_PASSWORD: $CI_MYSQL_ROOT_PASSWORD

pipelines:
  pull-requests:
    '**':
      - step:
          name: MySQL integration
          services:
            - mysql
          script:
            - test -n "$CI_MYSQL_PASSWORD" || { echo "Missing MySQL user password"; exit 1; }
            - test -n "$CI_MYSQL_ROOT_PASSWORD" || { echo "Missing MySQL root password"; exit 1; }
            - apt-get update -qq
            - apt-get install -y --no-install-recommends default-mysql-client
            - |
              ready=0
              for attempt in $(seq 1 40); do
                if MYSQL_PWD="$CI_MYSQL_PASSWORD" mysql --protocol=TCP -h 127.0.0.1 -P 3306 -u ci_test -D checkout_test -N -e "SELECT 1" >/dev/null 2>&1; then
                  ready=1
                  break
                fi
                sleep 2
              done
              if [ "$ready" != "1" ]; then
                echo "MySQL not ready or authentication failed"
                exit 1
              fi
            - export DB_HOST=127.0.0.1
            - export DB_PORT=3306
            - export DB_NAME=checkout_test
            - export DB_USER=ci_test
            - export DB_PASSWORD="$CI_MYSQL_PASSWORD"
            - npm ci
            - npm run db:migrate:test
            - npm run test:integration
~~~

### How Is MySQL Different?

- Use **`127.0.0.1:3306`** to force TCP; many MySQL clients treat `localhost` as a Unix socket.
- With the MySQL Docker image, creating a test user typically requires `MYSQL_USER`, `MYSQL_PASSWORD`, and `MYSQL_DATABASE`, alongside separate root configuration.
- Database initialization at startup can lag behind TCP port availability, so readiness must **run a real authenticated query** rather than `sleep 5`.
- Do not run migrations as root if the application only needs an account scoped to the test database.
- Store password variables as secured variables; never hardcode values in YAML or print them to logs.

**Note:** `default-mysql-client` on Debian may install a MySQL/MariaDB-compatible client. Verify client/server compatibility for your project; swap the image or client tool if authentication plugins or SQL dialects differ.

## 9. Other Dependent Services: Brokers and Stub HTTP APIs

### 9.1. When You Need RabbitMQ or Kafka

An event-driven system may need real broker publish/consume testing. Example choices:

| Service | Example image | Typical port | Useful tests |
| --- | --- | --- | --- |
| RabbitMQ | `rabbitmq:3.13-alpine` | `5672` | Exchanges, queue bindings, ack/nack, retries |
| MongoDB | `mongo:7` | `27017` | Queries, indexes, document schemas |
| Redis | `redis:7-alpine` | `6379` | TTL, cache invalidation, atomic counters |
| PostgreSQL | `postgres:16-alpine` | `5432` | SQL transactions, migrations, constraints |
| MySQL | `mysql:8.4` | `3306` | SQL migrations, isolation, indexes |
| Stub HTTP server | `wiremock/wiremock:3` when image/tag is available | `8080` | API errors, latency, and contract checks |

**Each service has distinct startup and memory demands.** Kafka and search engines are much heavier than Redis; do not place them in a default `1x` step and blame OOM errors on application bugs. Also do not assume any specific Docker image/tag will be maintained forever—pin tested versions and monitor CVEs.

### 9.2. Stub API Services

In integration tests, you can replace a real payment gateway with an **HTTP stub** running in a service container. The goal is to verify that the application:

- Sends the expected request path, headers, and body.
- Handles `200` responses and business errors such as `400/409`.
- Applies bounded timeouts/retries upon `429/500`.
- Does not log payment tokens or personal data on errors.

Example service definition:

~~~yaml
definitions:
  services:
    payment-stub:
      image: wiremock/wiremock:3
      memory: 512

pipelines:
  pull-requests:
    '**':
      - step:
          name: HTTP contract tests
          services:
            - payment-stub
          script:
            - apt-get update -qq
            - apt-get install -y --no-install-recommends curl
            - |
              ready=0
              for attempt in $(seq 1 30); do
                if curl --fail --silent --show-error http://127.0.0.1:8080/__admin/ >/dev/null 2>&1; then
                  ready=1
                  break
                fi
                sleep 1
              done
              [ "$ready" = "1" ] || { echo "Stub API not ready"; exit 1; }
            - export PAYMENT_API_BASE_URL=http://127.0.0.1:8080
            - echo "Register WireMock stub mappings through API or pre-baked image"
            - echo "Run tests after mappings are configured; this is a scaffold"
~~~

This is a **configuration scaffold**, not a complete contract test: you still need stub mappings or an image pre-baked with responses, plus actual test tooling in the build image. If the WireMock image/tag is unavailable in your organization's registry, substitute an approved image. Even though the stub uses plain HTTP inside the step network, **never use unauthenticated HTTP to call production payment endpoints**.

### 9.3. Avoid Live External Network Calls When Unnecessary

Avoid calling live third-party services from PR pipelines:

- Easily hits quotas/rate limits or incurs charges.
- Test payloads may trigger real transactions, emails, or notifications.
- Results depend on external network conditions and latency.
- Secrets granted to untrusted PRs risk exposure.

Use **stubs** for contract tests, paired with a separate authorized smoke-test suite in staging when end-to-end compatibility checks are needed.

## 10. Readiness: Solving Asynchronous Startup Failures

Atlassian states there is **no built-in mechanism to wait for service startup**. Right when Pipelines starts a step, the database container may still be:

- Creating the initial database and user.
- Executing entrypoint/init scripts.
- Replaying write-ahead logs or building indexes.
- Opening the TCP socket before accepting authenticated connections.

### 10.1. Why `sleep 5` Is Unreliable

~~~bash
# Prone to flakiness:
sleep 5
npm run test:integration
~~~

Five seconds might suffice on an idle runner, yet fail when an image is pulled for the first time, migrations take longer, or CPU is contended. Conversely, if a service starts in 0.5 seconds, always sleeping 5 seconds wastes CI time.

### 10.2. Good Pattern: Check, Timeout, Fail Clearly

~~~bash
ready=0
for attempt in $(seq 1 30); do
  if pg_isready -h 127.0.0.1 -p 5432 -U ci_test -d checkout_test >/dev/null 2>&1; then
    ready=1
    break
  fi
  sleep 2
done

if [ "$ready" != "1" ]; then
  echo "PostgreSQL unavailable within 60 seconds"
  exit 1
fi

# Next, verify credentials with a real query.
psql -X -v ON_ERROR_STOP=1 -Atqc "SELECT 1"
~~~

Essential ingredients:

1. **A bounded deadline** (e.g., 30 attempts × 2 seconds) instead of waiting indefinitely.
2. **Checking what tests actually need**: authentication, database, and query execution—not just an open port.
3. **Never echoing passwords or connection strings**.
4. **Exiting nonzero** on timeout so the pipeline fails instead of producing a false green build.
5. Printing a clear "service not ready" message to distinguish infrastructure timeouts from test logic bugs.

### 10.3. TCP Open Is Only the Lowest Signal

| Readiness level | Example | Sufficient? |
| --- | --- | --- |
| Container running | Service process started | Not enough |
| TCP port open | `127.0.0.1:5432` accepting | Does not verify credentials or schema |
| Database protocol ready | `pg_isready` | Does not guarantee user/database match |
| Auth/query ready | `psql ... SELECT 1` | Confirms database queries work |
| Schema/migration ready | Migrations succeeded | Confirms test schema exists |
| Business fixture ready | Seed data loaded and verified | Confirms test context is ready |

**Readiness does not guarantee long-term health.** A service can crash mid-test; use appropriate application retries where warranted, but **do not mask test failures** with unbounded retries.

## 11. Resources: Memory, Step Size, and Service Limits

### 11.1. The RAM Budget Is Shared, Not Per-Container

Per Atlassian documentation for supported Cloud/Linux Docker environments:

- A **1x** step has **4096 MB** total RAM.
- A **2x** step has **8192 MB** total RAM.
- Larger step sizes may be available depending on plan and infrastructure; verify current limits.
- The build container requires **at least 1024 MB** for scripts and overhead.
- Each service defaults to **1024 MB** of `memory` unless customized.
- Services share the RAM budget with the build container; they do not add extra RAM on top of the step.
- Limit of **at most 5 service containers per step**.

### 11.2. Calculation Examples

| Configuration | Step RAM | Total service RAM | Remaining RAM for build |
| --- | ---: | ---: | ---: |
| 1x, default PostgreSQL only | 4096 MB | 1024 MB | 3072 MB |
| 1x, PostgreSQL 2048 + Redis 512 | 4096 MB | 2560 MB | 1536 MB |
| 2x, PostgreSQL 2048 + Redis 256 | 8192 MB | 2304 MB | 5888 MB |
| 1x, PostgreSQL 2048 + Redis 2048 | 4096 MB | 4096 MB | **0 MB: invalid** |
| 2x, PostgreSQL 4096 + Redis 1024 | 8192 MB | 5120 MB | 3072 MB |

**Formula:**

~~~text
RAM for build = Step RAM - sum(service memory allocations)

Minimum constraints:
RAM for build >= 1024 MB
Service containers <= 5
~~~

Do not treat these figures as actual performance guarantees: every service has different workload, heap, connection pool, logging, and overhead behavior. A Docker-in-Docker service added for Docker commands/pipes also consumes memory from the step's budget.

### 11.3. Defining Memory in the Right Place

~~~yaml
definitions:
  services:
    postgres:
      image: postgres:16-alpine
      memory: 2048
      variables:
        POSTGRES_PASSWORD: $CI_DB_PASSWORD
    redis:
      image: redis:7-alpine
      memory: 256

pipelines:
  custom:
    integration:
      - step:
          name: Integration
          size: 2x
          services:
            - postgres
            - redis
          script:
            - echo "Replace with DB readiness and integration tests"
~~~

Here `size: 2x` belongs on the **step**, while `memory` belongs under **service definitions**. Do not put `memory` under `step.services` expecting Bitbucket to apply it if it violates the schema.

### 11.4. Handling OOM Errors

When you see an error such as `Container 'postgres' exceeded memory limit`:

1. Check **Pipelines step and service logs**, not only the npm test output.
2. Identify which container OOM'd (PostgreSQL, Redis, Docker service, or the build container).
3. Verify the service's `memory` allocation and total budget against the step `size`.
4. Reduce parallel workers, connection pools, seed volume, and unnecessary background processes.
5. Increase memory **for the specific service** while keeping ≥1024 MB for the build container.
6. If needed, increase `size` within plan limits and cost constraints, then retest.

**Never "fix" OOM by disabling tests or turning the build falsely green.** If OOM occurs because real production data was copied into CI, replace fixtures with small, safe datasets.

## 12. Service Variables, Credentials, and Data Isolation

### 12.1. Service Variables Differ from Build Variables

In `definitions.services.db.variables`:

~~~yaml
POSTGRES_DB: checkout_test
POSTGRES_USER: ci_test
POSTGRES_PASSWORD: $CI_DB_PASSWORD
~~~

These variables are passed into the **PostgreSQL service process** to initialize the user and database. However, the application running in the **build container** also needs connection details and credentials to query the database—for example `export PGHOST=...`, `export PGUSER=...`, and `export PGPASSWORD="$CI_DB_PASSWORD"`.

**Do not assume `POSTGRES_PASSWORD` inside the service automatically appears under the same name in the shell running `npm test`.** Use a secured variable as a single source and map it intentionally.

### 12.2. Creating a Secured Variable in Bitbucket Cloud

Per Atlassian:

1. Open **Repository settings → Pipelines → Repository variables**.
2. Click **Add variable**.
3. Name it `CI_DB_PASSWORD` and enter a strong random password for the test DB.
4. Enable **Secured** (padlock icon) and click **Add**.
5. Reference it in both the service definition and the build container as shown.
6. Never commit real `CI_DB_PASSWORD` values into `bitbucket-pipelines.yml` or tracked `.env` files.

Workspace/deployment variables or external secrets managers can also be used depending on organizational policy. **Secured variables do not make a PR pipeline from untrusted contributors completely safe**; test code and scripts running in the step can still access credentials at runtime. Separate permissions, review PRs, and minimize required secrets.

### 12.3. Test Accounts and Test Data

- Use a **test user** scoped solely to the test database, never a production superuser.
- Never put production connection strings into PR pipelines.
- Never seed real customer emails, phone numbers, or orders into tests.
- Never upload private SQL dumps as default build artifacts.
- Never print DSNs containing passwords when tests fail.
- Never grant cloud deployment credentials to a database service that does not need Internet access.
- On self-hosted runners, review Docker daemon permissions, host networking, and filesystem/secret access from containers.

**When a test fails, service data disappears as soon as the step stops.** To debug, export sanitized logs, migration versions, and test artifacts—do not rely on the ephemeral database as your sole evidence store.

## 13. Self-Hosted Runners: Which Types Support Service Containers?

According to Atlassian's Bitbucket Cloud Runners comparison:

| Runner | Runtime | `definitions.services` database containers? |
| --- | --- | --- |
| **Atlassian Cloud Linux Docker** | Container runtime | **Yes** |
| **Self-hosted Linux Docker** | Docker | **Yes** |
| **Self-hosted Linux Docker ARM64** | Docker | **Yes**, depending on version/platform support |
| **Self-hosted Linux Shell** | Bash on host | **Not supported** for Pipelines service containers |
| **Self-hosted Windows** | PowerShell on host | **Not supported** for Pipelines service containers |
| **Self-hosted macOS Shell** | Shell on host | **Not supported** for Pipelines service containers |

**Do not equate "Docker is installed on Windows/Mac/Linux" with "Pipelines Shell Runner supports `services:`".** Shell runners execute scripts directly on the host, whereas service containers require Bitbucket's supported Docker runner architecture.

### 13.1. Selecting a Linux Docker Self-Hosted Runner

When tests require proximity to internal data or CPU resources, a Linux Docker runner can be used:

~~~yaml
pipelines:
  custom:
    integration-self-hosted:
      - step:
          name: Run integration on private infrastructure
          runs-on:
            - self.hosted
            - linux
          services:
            - postgres
          script:
            - echo "Use correct runner labels and full readiness/tests"

definitions:
  services:
    postgres:
      image: postgres:16-alpine
      variables:
        POSTGRES_PASSWORD: $CI_DB_PASSWORD
~~~

The `linux` label here is **an example**: replace it with the actual label assigned to your **Linux Docker runner** in your repository or workspace runner configuration. On a shell runner, service container configs are unsupported.

### 13.2. Security Boundaries for Self-Hosted Runners

- Administrators are responsible for updating the Docker engine, runner agent, OS, and images.
- Host runners can reach internal networks; never allow untrusted fork PR code to access production DBs.
- Use runner labels to separate ordinary builds, security scans, and deployments.
- Do not share a runner with privileged production workloads without isolation.
- Configure appropriate CPU/memory limits and monitor OOM, disk space, and post-run cleanup.
- On a **Linux Shell runner**, if you need a database you must manage its lifecycle outside `services`—and do not assume equivalent default isolation.

## 14. Frequently Overlooked Limitations

### 14.1. Maximum of 5 Service Containers

A step cannot exceed **5 service containers** per Bitbucket docs. If you run PostgreSQL, Redis, RabbitMQ, a stub API, and a search engine, also count any additional Docker service required by pipes or build commands.

**Do not split across multiple steps just to bypass the limit and expect them to share the same database state.** Each step has its own lifecycle. If a long-lived multi-service ecosystem is required, design a dedicated integration environment or Compose/Testcontainers on a compatible runtime.

### 14.2. No Built-In Startup Wait

Declaring:

~~~yaml
services:
  - postgres
~~~

does not guarantee a test command on the very first line can connect. Always use bounded readiness polling as shown in section 10.

### 14.3. Service Logs Are Not Retrieved via REST API Like Build Logs

Atlassian notes that **service logs can be viewed in the Pipelines UI**, but there is no REST API endpoint to retrieve **service logs under pipeline results** per the service containers limitations documentation. Therefore, when building CI monitoring integrations, do not depend on an undocumented service-log endpoint; read build logs and export safe diagnostic evidence from the step if needed.

### 14.4. Ports and Networking

- Service containers in the same step expose ports on **localhost** in Atlassian's documented networking model.
- **No `ports:` or `links:` like Docker Compose are needed.**
- **Port `29418` cannot be used** in the service container model per Atlassian docs.
- Two services binding the same TCP port cause bind errors or misrouted connections.
- With libpq/MySQL clients, prefer `127.0.0.1` to avoid IPv6 DNS or Unix socket behavior.
- Do not assume a step's service network outlives the step or is reachable from another step.

### 14.5. Build Images and CPU Architecture

An x86_64 service image will fail on an ARM64 runner if no ARM64 manifest exists. Verify the Docker manifest/tag against the runner platform; do not blindly pass `--platform` expecting automatic QEMU emulation.

## 15. Multi-Step Configuration: Unit, Integration, and Build

A pipeline can separate **unit** and **integration** steps so only the step needing a database starts it.

~~~yaml
image: node:22-bookworm

definitions:
  services:
    postgres:
      image: postgres:16-alpine
      variables:
        POSTGRES_DB: checkout_test
        POSTGRES_USER: ci_test
        POSTGRES_PASSWORD: $CI_DB_PASSWORD

pipelines:
  pull-requests:
    '**':
      - step:
          name: Unit tests - no database
          script:
            - npm ci
            - npm run test:unit
      - step:
          name: Integration tests - PostgreSQL
          services:
            - postgres
          script:
            - echo "Insert bounded readiness, migrations and integration tests"
            - npm ci
            - npm run test:integration
      - step:
          name: Build
          script:
            - npm ci
            - npm run build
~~~

**This is a structural skeleton and does not replace the readiness/migration logic in section 5.** If `test:integration` needs schema/data, add those steps explicitly. The unit and build steps **do not launch PostgreSQL**; the integration step gets its own **dedicated** PostgreSQL instance.

### 15.1. Does Parallelism Save Resources Here?

If a pipeline has:

~~~text
parallel:
  step A: integration PostgreSQL
  step B: integration PostgreSQL
~~~

each step receives **its own service container**. Two steps never implicitly share a single database state under `definitions.services.postgres`. This improves test isolation, but **increases resource consumption and image pull overhead**. When running matrix tests, calculate budgets **per step** against workspace and runner concurrency limits.

### 15.2. Artifacts and Caches

- **Caches:** use for package managers (npm/Maven/Gradle); never cache the **PostgreSQL data directory** across PRs.
- **Artifacts:** use for `coverage/`, test reports, and sanitized logs—not a live DB service.
- **Never store passwords or private SQL dumps in artifacts** just to debug a failed test.
- **Never expect database migrations from step A to exist in step B** without re-running migrations on the new step's service instance.

## 16. Local Testing Before Pushing YAML

Pipelines services can be approximated **functionally** with Docker Compose locally, though Docker Compose **differs in networking and lifecycle** from Pipelines.

### 16.1. Local Compose for PostgreSQL and Redis

Example `compose.test.yml` in a practice workspace:

~~~yaml
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: checkout_test
      POSTGRES_USER: ci_test
      POSTGRES_PASSWORD: local-only-test
    ports:
      - "127.0.0.1:5432:5432"
  redis:
    image: redis:7-alpine
    ports:
      - "127.0.0.1:6379:6379"
~~~

Run on a workstation permitted to run Docker:

~~~bash
docker compose -f compose.test.yml up -d
docker compose -f compose.test.yml ps
docker compose -f compose.test.yml logs --tail=40 postgres redis

# After testing finishes:
docker compose -f compose.test.yml down -v
~~~

**Note:** `local-only-test` is strictly for local development and must never be reused in production. `down -v` deletes volumes created by Compose for the test environment; **do not run it casually on a Compose project holding data you want to keep**. In Compose, an app container on the same Docker network can connect to `postgres:5432`; in the Pipelines build/service model, use `127.0.0.1:5432`.

### 16.2. Similarities and Differences

| Aspect | Local Docker Compose | Bitbucket Pipelines service |
| --- | --- | --- |
| Config file | `compose.test.yml` | `bitbucket-pipelines.yml` |
| DB definition | `services.postgres` | `definitions.services.postgres` |
| Activation | `docker compose up` | `step.services: - postgres` |
| App on host | Connects to `127.0.0.1:5432` when port published | Build container connects to `127.0.0.1:5432` |
| App in Compose network | Often uses `postgres:5432` | Do not rely on service name as default DNS |
| Startup wait | Can use Compose healthchecks/`depends_on` | Must write readiness polling in `script` |
| Persistence | Can use volumes | Ephemeral per step; do not rely on DB state across steps |

Local testing validates image versions and migrations, but you still must **run actual Pipelines on a test branch/PR** to verify Bitbucket YAML syntax, runner behavior, startup timing, and networking.

## 17. Interaction with Pull Requests and Merge Checks

### 17.1. How PR Pipelines Are Triggered

~~~yaml
pipelines:
  pull-requests:
    '**':
      - step:
          name: Integration tests
          script:
            - echo "Run tests with services when configured"
~~~

Per Atlassian docs, `pull-requests` triggers on internal PRs whose source branch matches the pattern. During a PR pipeline, Bitbucket **merges the destination branch into the pipeline working directory before execution** to test changes in the target branch context. **Fork PRs do not automatically trigger** this pipeline type per docs; design a separate safe workflow for fork contributions.

PR pipelines can run **simultaneously with branch/default pipelines** if triggers overlap, creating duplicate builds; weigh build cost, which build status is required, and avoid unnecessary load on DB services.

### 17.2. Test Results and Merge Checks

A team workflow might enforce:

~~~text
Pull request → Reviewers + CI integration tests
              ↓
      PostgreSQL/Redis services
              ↓
      Test result on PR commit
              ↓
      Minimum successful builds + review checks
              ↓
      Authorized user may Merge
~~~

**A service container is not a merge check.** It only provides test dependencies. Whether a PR can merge depends on:

- Build status of the latest commit / PR pipeline.
- Approvals from qualified reviewers.
- No remaining Changes Requested or unresolved review tasks.
- Branch permissions, merge conflicts, and merge strategy.
- **Bitbucket Cloud plan:** on Free/Standard, built-in merge checks may only be **advisory**; Premium is required to enable **Prevent a merge with unresolved merge checks** for strict enforcement.

Never end a script with `echo "Tests passed"` to mask a failed test exit code. CI must report true status, and reviewers must inspect test logs when builds fail.

### 17.3. Code Insights and Webhooks

- **Code Insights** can display static analysis results and annotations beside diffs when an integration uploads a report; a service container itself does not generate Code Insights.
- **Webhooks** delivering `repo:push` or `pullrequest:created` can trigger external CI; Bitbucket Pipelines has **native triggers**, so webhooks are not required to run PostgreSQL/Redis tests.
- If a webhook also triggers the same test suite externally, **deduplicate** by repo/SHA/job type to prevent duplicate runs.
- Upon receiving a CI "build succeeded" webhook, a bot must not auto-merge based on stale events; always verify the current PR state and merge checks before writing.

## 18. Security: Service Containers Are Untrusted Dependencies

### 18.1. Separating CI Tests from Production

- Never connect a PR pipeline to a **production database**, even if a self-hosted runner has network reachability.
- Use **test-only credentials** for service databases; never share passwords with production.
- Never allow service images to be pulled from unreviewed untrusted registries; an image could inspect environment variables or make outbound connections.
- Monitor image vulnerabilities/CVEs, pin versions or digests, and update on a governance schedule.
- Restrict outbound Internet and internal network egress from runners when required by security policy.
- Never pass cloud deployment tokens, Jira admin tokens, or webhook secrets to a step that only needs to read a test database.

### 18.2. Secured Variables Are Not the Only Safeguard

Atlassian **masks secured variables in logs** where possible, yet code/scripts inside the build container can still access those values at runtime. Therefore:

- Review changes to `bitbucket-pipelines.yml`, test scripts, and dependency install hooks.
- Handle fork/external PRs under strict secret-isolation policies.
- Separate tokens for uploading artifacts, reporting Code Insights, and deploying; never share admin privileges.
- Never run `env` or `set -x` in steps containing sensitive credentials.
- Never post DSNs or passwords as automated PR comments.

### 18.3. Do Not Disable TLS Globally for Convenience

The fact that a PostgreSQL service inside a test step uses unencrypted localhost TCP **does not justify** disabling TLS verification when connecting to registries, artifact stores, or external APIs. On self-hosted runners, properly install internal CA certificates if your organization uses private CAs.

### 18.4. Fixture Data Hygiene

Migrations and seeds should:

1. Create **minimal, representative** fake data.
2. Reset state between tests when needed.
3. Use controlled random/test namespaces to minimize collisions.
4. Never include real customer records or unsanitized payment data.
5. Never run destructive commands against databases outside the test service container.
6. Never include raw SQL dumps containing credentials in artifacts.

## 19. Service Container Troubleshooting Table

| Symptom | Possible cause | Investigation and fix |
| --- | --- | --- |
| `Connection refused 127.0.0.1:5432` | PostgreSQL not started yet or service not attached to step | Check `step.services`, inspect logs, add bounded readiness retry |
| `could not translate host name "postgres"` | Used service name as a Docker Compose hostname | Switch to `PGHOST=127.0.0.1` in Linux Docker Pipelines |
| MySQL reports missing socket | Client interprets `localhost` as a Unix socket | Use `127.0.0.1` to force TCP |
| `password authentication failed` | Build password differs from service or wrong user | Check secured vars and `POSTGRES_USER`, run a real test query |
| `database ... does not exist` | `POSTGRES_DB` not created, typo, or still initializing | Check init logs, DB name, readiness/migration |
| Tests hit intermittent connection timeouts | Startup race or overloaded runner | Add bounded retries, tune RAM/CPU, measure latency |
| Redis returns `NOAUTH` | Redis auth enabled but app does not send credentials | Align test auth config; do not weaken production security |
| Redis returns PONG yet tests fail | Service is up, test fixture or logic is broken | Inspect keys, TTL, namespaces, and test assertions |
| `Cannot resolve service host mysql` | Assumed service name is a DNS hostname | Connect to `127.0.0.1:3306` |
| `Container 'postgres' exceeded memory limit` | Service `memory` too low | Increase that service's memory and overall step budget |
| Build container OOMs | Too much RAM allocated to services | Keep ≥1024 MB for build, reduce services, or raise step `size` |
| Service limit exceeded | More than 5 containers in one step | Split suites, reduce dependencies, or reorganize |
| Port already allocated | Two services bind the same TCP port | Configure distinct ports or split into separate steps |
| MongoDB fails on `localhost` with IPv6 error | Client connects to `::1` while service listens on IPv4 | Use `127.0.0.1` where appropriate |
| Service logs not found via REST API | Atlassian does not expose service logs API as assumed | View in Pipelines UI; export safe logs from build if needed |
| Second step cannot see data from first step | Services are scoped per step and do not persist state | Re-run migrations/seeds inside the step using the service |
| Parallel tests interfere with each other | Tests in the same step share DB/schema/keyspace | Use isolated schemas, transactions, or namespaces |
| PR tests run twice | Overlapping `pull-requests` and `default/branches` triggers | Tune triggers or accept intentionally |
| Pipeline does not run for fork PR | Bitbucket PR trigger restrictions | Design a separate safe validation flow for forks |
| `Docker feature is not supported on this runner` | Running on Linux Shell/Windows/macOS shell runner | Switch to Cloud/Linux Docker runner or provide dependencies externally |
| Linux Docker ARM runner fails to pull image | Image lacks ARM64 manifest | Use a multi-arch image or compatible runner type |
| `npm run test:integration` not found | Script missing in `package.json` | Define the test script properly; do not blame the service |
| 401/403 pulling private service image | Missing or invalid registry credentials | Configure registry auth with least privilege |
| Incompatible DB schema | Migrations skipped or out of order | Run migrations from the tested commit and fail on error |
| CI stays green despite SQL test failure | Script swallows exit code or uses `|| true` | Return nonzero exit status on test failure |

### Effective Debugging Order

1. **Runner type:** Cloud/Linux Docker or shell runner?
2. **YAML:** Is the service defined with the exact name and attached to the right step?
3. **Container:** Did the image pull/start cleanly; are there init errors in logs?
4. **Network:** Host `127.0.0.1`, right port, no port collisions?
5. **Readiness:** Bounded polling checking protocol/query?
6. **Auth:** Secured variable present; do service and test use matching credentials?
7. **Schema/data:** Are migrations, seeds, and fixtures valid?
8. **Resources:** Do service memories + build fit inside the step's RAM budget?
9. **CI result:** Did the real tests execute and return an accurate exit code?
10. **PR policy:** Is build status reported on the latest commit and are merge checks enforced per plan?

## 20. Hands-On Exercise: Orders and Coupon Cache

**Simulated scenario:** team `commerce` maintains repository `checkout-api`. PR `PAY-241` modifies expired-coupon handling and must verify:

- PostgreSQL stores orders and coupons.
- Redis caches coupon status.
- The API rejects expired coupons even when stale data sits in cache.
- CI blocks merging code when tests fail.

### 20.1. Preparation

1. In a test repository, confirm Pipelines is enabled.
2. Create a test-only secured variable `CI_DB_PASSWORD`.
3. Select approved Node.js build and PostgreSQL/Redis image versions.
4. Add test migrations/schemas and scripts (e.g., `db:migrate:test`, `test:integration`).
5. Create branch `feature/PAY-241-coupon-expiry` and open a PR to `main`.
6. Never connect tests to production data or commit real tokens to the branch.

### 20.2. Step-by-Step Implementation

1. Use the multi-service configuration from section 7, paying attention to `size: 2x` and the memory budget.
2. Ensure the script includes readiness checks for both PostgreSQL and Redis.
3. Run `SELECT 1` using the actual test DB credentials.
4. Run migrations and seed two coupons: one valid, one expired.
5. Run tests verifying the expired coupon is rejected, followed by cache invalidation tests.
6. Record the commit SHA, build result, and minimal shareable logs.
7. Introduce an intentional test failure in the sandbox; confirm the pipeline turns **red** and the PR shows a failed build.
8. Fix the code, push a new commit, and confirm the **build on the new commit** turns green.
9. Reviewers inspect the diff and CI status before Approving; merge checks and merge permissions apply according to plan.

### 20.3. Completion Criteria

| Criterion | Evidence |
| --- | --- |
| Services attached to the right step | `services: - db - cache` in YAML list syntax |
| PostgreSQL ready | `pg_isready` and `SELECT 1` succeed |
| Redis ready | `redis-cli ping` returns `PONG` |
| DB migrations run | Schema from the current commit exists |
| Meaningful tests | Includes negative test case for expired coupon |
| Test failure fails pipeline | Not masked by `|| true` |
| PR update reruns CI | Build status reflects the new commit SHA |
| Merge remains safe | Reviewers, tasks, builds, and branch restrictions intact |
| Security | No passwords logged, no production data used |

## 21. Self-Check Questions

1. **Does declaring a service under `definitions.services` start it in every step?** No; you must also add `step.services`.
2. **Which hostname is typically used to reach a PostgreSQL service in Pipelines?** `127.0.0.1` on port `5432` in Linux Docker Pipelines.
3. **Why should MySQL connect via `127.0.0.1` instead of `localhost`?** Some MySQL clients treat `localhost` as a Unix socket.
4. **Does Bitbucket automatically wait for a DB to finish starting?** No; you must add a bounded readiness check.
5. **Does a successful `pg_isready` prove the password and schema are valid?** Not yet; verify with a real query and migrations.
6. **How much total RAM does a `1x` step have according to docs?** 4096 MB.
7. **How much RAM is allocated to a service by default?** 1024 MB if not customized.
8. **What is the minimum RAM that must remain for the build container?** 1024 MB.
9. **What is the maximum number of service containers per step?** Five per Atlassian documentation.
10. **Does a service started in an earlier step retain its data for the next step?** You must not rely on that; each step has its own service lifecycle.
11. **Is a default passwordless Redis test image safe to expose publicly?** No. The pattern is strictly for isolated test networks.
12. **Does a Linux Shell runner support `services:` like a Linux Docker runner?** No.
13. **Can a PR pipeline run alongside a branch pipeline?** Yes, if triggers overlap.
14. **Do fork PRs automatically trigger PR pipelines per Atlassian docs?** No.
15. **Does a passing service-container test mean a PR is approved?** No; it is only a test dependency.
16. **Why shouldn't you cache the PostgreSQL data directory?** It makes tests depend on stale data and fails to guarantee clean DB state.
17. **If a service OOMs, should you blindly increase `size` without checking `memory`?** No; tune the service `memory` and step budget appropriately.
18. **Why use secured variables?** To keep credentials out of YAML/repos and reduce log leaks, while still protecting runtime execution.
19. **Is a Docker service (`docker`) the same as a PostgreSQL service?** No; Docker-in-Docker supports Docker commands and pipes.
20. **Does a green build automatically block merging on every plan?** No; merge checks and enforcement depend on plan and repository configuration.

## 22. Team Deployment Checklist

**Configuration**

- [ ] `bitbucket-pipelines.yml` exists at the repository root with valid syntax.
- [ ] Services are properly declared under `definitions.services`.
- [ ] Only steps requiring dependencies specify `step.services`.
- [ ] Service images are pinned to versions/digests per policy.
- [ ] Host/port use `127.0.0.1:<port>`, not default Docker Compose hostnames.
- [ ] No more than five service containers per step and no port collisions.

**Readiness and Data**

- [ ] PostgreSQL/MySQL/Redis have bounded readiness checks.
- [ ] Authentication and query test succeed before running migrations.
- [ ] Migrations and fixtures come from the commit under test.
- [ ] No shared production or staging DB is used as a PR data source.
- [ ] Parallel tests inside the same step isolate schemas or namespaces.
- [ ] No unsupported expectation of DB state persisting across steps.

**Resources and Environment**

- [ ] Total RAM of build + services fits inside the step `size`.
- [ ] Build container retains at least 1024 MB and adequate headroom.
- [ ] Cloud/Linux Docker vs. shell runner compatibility verified.
- [ ] Image supports the runner's CPU architecture.
- [ ] Verified on a real PR, not only local Docker Compose.

**CI/CD and Security**

- [ ] Secured variables and scopes are minimized with no hardcoded passwords.
- [ ] No DSNs, tokens, or sensitive SQL dumps are logged.
- [ ] Pipeline executes real tests and fails accurately when tests fail.
- [ ] New PR commits get fresh build statuses; reviewers do not rely on stale results.
- [ ] Merge checks, branch restrictions, and merge permissions match the plan.
- [ ] Production deployments require separate conditions and authorized approvers.
- [ ] Logs/artifacts are sanitized and adhere to retention policies.

## 23. Summary and References

**Service containers bring real dependencies into integration tests without relying on shared databases.** A solid design requires:

1. **Correct syntax:** declare under `definitions.services`, activate under `step.services`.
2. **Correct networking:** build and services in the same step communicate over `127.0.0.1` and service ports; do not copy Docker Compose networking blindly.
3. **Proper readiness:** wait with bounded timeouts and verify login, queries, and migrations before running tests.
4. **Proper resources:** at most 5 services, with total service + build memory fitting inside the step budget.
5. **Proper runtime:** supported on Cloud and Linux Docker runners; Shell runners do not provide the same mechanism.
6. **Proper security:** secrets in secured variables, trusted images, and synthetic test data.
7. **Proper team workflow:** integration test results inform PR code reviews and merge checks without replacing approvals or merge controls.

**Official references verified:**

1. [Atlassian — Databases and service containers](https://support.atlassian.com/bitbucket-cloud/docs/databases-and-service-containers/) — lifecycle, local networking, PostgreSQL/MySQL/Redis/MongoDB, 5-service limit, service memory, readiness, and logs.
2. [Atlassian — Cache, service container, step config, and export pipelines definitions](https://support.atlassian.com/bitbucket-cloud/docs/cache-and-service-container-definitions/) — `definitions.services`, `image`, `variables`, and `memory` schema.
3. [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/) — `step.services`, `size`, resources, and artifacts.
4. [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/) — `pull-requests`, branch/default overlap, and fork behavior.
5. [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — repository variables, secured variables, and scoping.
6. [Atlassian — Bitbucket Runners Comparison](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-runners-comparison/) — which runner types support service containers.
7. [Atlassian — Set up runners for Linux Docker](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-runners-for-linux/) — self-hosted runner architecture and Docker host permissions.
8. [Atlassian — Set up runners for Linux Shell](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-runners-for-linux-shell/) — shell runner limitations.
9. [Atlassian — Configure runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/) — `runs-on`, labels, and custom Docker services.
10. [Atlassian — Run Docker commands in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/run-docker-commands-in-bitbucket-pipelines/) — distinguishing Docker-in-Docker services from database services.
11. [Atlassian — Enable and use Runtime v3](https://support.atlassian.com/bitbucket-cloud/docs/enable-and-use-runtime-v3/) — Docker runtime, CLI, and build image changes.
12. [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — build status/PR review checks and Premium enforcement requirements.
13. [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/) — full YAML configuration reference.

*Version note:* Content was compiled against Bitbucket Cloud documentation reviewed in **December 2026**. Image versions, runner support, step sizes, plan limits, and container execution behavior may change. Always review current documentation and test on a **sandbox repository/PR** before updating production pipelines; never use these tests to connect to or wipe real databases.
