# Waiting for Service Readiness Instead of Only Container Startup

This lesson belongs to the **Images and services** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides you through designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

In GitLab CI/CD, a job can use service containers to provide PostgreSQL, MySQL, Redis, or another auxiliary service. The fact that a container has been created and is running does not mean the service inside is ready to accept requests. A database may still be initializing data, an application may be loading configuration, or a service may not have opened its port yet. If a job runs tests immediately as the service starts, the pipeline is prone to random failures.

This lesson explains readiness levels, GitLab Runner's service wait mechanism, protocol-level checks, and how to design bounded retries so a job proceeds only when the service genuinely satisfies requirements.

## 1. Distinguishing a running container from a ready service

A service typically passes through several states before it can serve a job:

1. Docker creates the container and launches the entrypoint process.
2. The process initializes configuration, data directories, schemas, or internal components.
3. The service opens a network port and begins accepting TCP connections.
4. The service accepts the protocol and processes valid requests.
5. The capabilities required by the application are ready—for example, the database has finished initialization or the API can query data.

These states are not equivalent. A container can be in the `running` state while the database is still creating its initial data. A TCP port may already be open while the application still rejects queries because migrations have not completed. An HTTP endpoint can return `503` errors while the application is still initializing its dependencies.

| Check level | What is confirmed | What is NOT guaranteed |
| --- | --- | --- |
| Container running | The container process has been launched | The service has opened a port or accepts requests |
| TCP port open | A process is accepting connections on the checked port | The protocol works properly, authentication succeeds, or data is ready |
| Protocol-level health/readiness probe | The service answers a specific check | The entire business workflow of the application functions properly |
| Functional/business check | The operation the job needs to perform succeeds | Other capabilities outside that test's scope are also ready |

Therefore, choose a check matching the condition the job is about to use. If the job is about to run SQL, connect to PostgreSQL and execute a simple query. If the job calls an HTTP API, check its readiness endpoint or perform a request that the pipeline actually needs.

## 2. How does GitLab Runner wait for services?

When a job declares `services`, GitLab Runner creates the service containers alongside the job's execution environment. The Runner checks connectivity to the ports exposed by the service image. You can specify the TCP port to check using the `HEALTHCHECK_TCP_PORT` variable in the service configuration.

Example:

```yaml
integration_test:
  image: node:22-alpine
  services:
    - name: postgres:16-alpine
      alias: db
      variables:
        HEALTHCHECK_TCP_PORT: "5432"
  script:
    - npm test
```

`HEALTHCHECK_TCP_PORT` tells the Runner which port to probe when checking the PostgreSQL service. This is a TCP check; it does not prove that the database has finished initializing, that credentials are valid, or that the schema required by tests already exists.

The Runner has a default service wait timeout. With the Docker executor, administrators can adjust this duration in `config.toml`:

```toml
[runners.docker]
  wait_for_services_timeout = 60
```

The setting above configures a 60-second service wait timeout for the Runner's Docker executor. This is a Runner-side configuration, not a job attribute in `.gitlab-ci.yml`. Increasing the timeout only gives the service more time to pass the Runner's check; it does not replace an application-level readiness check.

If the Runner cannot determine which port to check or cannot connect to the service within the allowed time, the job log may display a warning that the service did not start properly. Depending on the case, the Runner still proceeds to run the job; commands in `script` may then fail when connecting to the service. Therefore, read service startup logs and add explicit checks in the job instead of relying solely on container creation.

## 3. Using `HEALTHCHECK_TCP_PORT` for its intended purpose

`HEALTHCHECK_TCP_PORT` is a variable used by GitLab Runner to probe a service's TCP port. It is useful when an image does not expose ports in a way the Runner can auto-detect or when you want to specify the exact port to check.

```yaml
services:
  - name: redis:7-alpine
    alias: cache
    variables:
      HEALTHCHECK_TCP_PORT: "6379"
```

With this configuration, the Runner checks TCP connectivity to port `6379` of the Redis service. The job should still verify that Redis responds properly at the protocol level, such as sending `PING` and receiving `PONG`.

Do not mistake `HEALTHCHECK_TCP_PORT` for Dockerfile's `HEALTHCHECK` instruction or a functional check. It only tells the Runner which TCP port to probe. If the port opens earlier than the moment the service is ready to handle requests, the TCP check can still succeed too early.

## 4. Application-level readiness checks in `script`

After the Runner creates the service and runs its initial wait step, the job should perform an appropriate readiness check before running tests or builds that depend on the service. The check should:

- Use the hostname or alias declared in `services`.
- Test the exact port and protocol the job will use.
- Have a time limit or retry cap so the job never waits forever.
- Log clear messages if the timeout expires.
- Use test-environment credentials and never print secrets to logs.

### Example: waiting for PostgreSQL to accept queries

The following example uses a Node image for the job and PostgreSQL as a service. The job installs the PostgreSQL client, waits for `pg_isready` to succeed, and runs a test query before executing tests:

```yaml
integration_test:
  image: node:22-alpine
  services:
    - name: postgres:16-alpine
      alias: db
      variables:
        HEALTHCHECK_TCP_PORT: "5432"
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app
    POSTGRES_PASSWORD: "test-only-password"
  script:
    - apk add --no-cache postgresql-client
    - |
      attempt=0
      until pg_isready -h db -p 5432 -U "$POSTGRES_USER" -d "$POSTGRES_DB"; do
        attempt=$((attempt + 1))
        if [ "$attempt" -ge 30 ]; then
          echo "PostgreSQL was not ready after 60 seconds"
          exit 1
        fi
        sleep 2
      done
    - PGPASSWORD="$POSTGRES_PASSWORD" psql -h db -p 5432 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -c 'SELECT 1'
    - npm ci
    - npm test
```

How the job proceeds:

1. The Runner starts the PostgreSQL service with alias `db` and probes TCP port `5432` per `HEALTHCHECK_TCP_PORT`.
2. The job installs `postgresql-client` to get `pg_isready` and `psql`.
3. The loop calls `pg_isready` up to 30 times, 2 seconds apart. Once PostgreSQL accepts connections, the loop ends and the job continues.
4. `psql` runs `SELECT 1` to confirm the job can connect and execute queries with the configured credentials.
5. Only after readiness checks succeed does the job install dependencies and run tests.

The password `test-only-password` is strictly an illustrative value for a test environment. In real projects, use an appropriate CI/CD variable, restrict database permissions, and avoid logging password values. If the application needs a schema or sample data, add repeatable migration/seed steps after the database accepts queries.

## 5. Readiness check patterns by service type

Each service has a different protocol and readiness criterion. Choose a check command compatible with the job image or install the required client beforehand.

| Service | Suggested check | Expected confirmation |
| --- | --- | --- |
| PostgreSQL | `pg_isready -h db -p 5432` then run `psql ... -c 'SELECT 1'` | Server accepts connections and executes queries |
| MySQL | `mysqladmin ping -h db -P 3306` then run `SELECT 1` query | Server responds and test account can log in |
| Redis | `redis-cli -h cache -p 6379 PING` | Receives `PONG` response |
| HTTP API | `curl --fail --silent http://api:8080/readyz` | Readiness endpoint returns a success HTTP code |
| Elasticsearch | Query cluster health endpoint via HTTP | Cluster reaches the state required by the job |

A TCP check works for initial startup, while a protocol check shows the service can process requests. If a job requires a stricter condition—for instance, an Elasticsearch cluster reaching `green` status—check that exact condition rather than just an HTTP `200` status.

### Example: waiting for Redis to reply `PONG`

```yaml
redis_test:
  image: redis:7-alpine
  services:
    - name: redis:7-alpine
      alias: cache
      variables:
        HEALTHCHECK_TCP_PORT: "6379"
  script:
    - |
      attempt=0
      until [ "$(redis-cli -h cache -p 6379 ping 2>/dev/null || true)" = "PONG" ]; do
        attempt=$((attempt + 1))
        if [ "$attempt" -ge 20 ]; then
          echo "Redis did not reply PONG after 40 seconds"
          exit 1
        fi
        sleep 2
      done
    - redis-cli -h cache -p 6379 SET ci:ready yes
    - test "$(redis-cli -h cache -p 6379 GET ci:ready)" = "yes"
```

This example verifies that Redis handles the `PING` command, then performs a small write/read operation to confirm the functionality the job requires. For Redis with authentication or TLS enabled, add the appropriate client settings and secrets; do not put passwords on command lines that could be captured in logs.

## 6. Bounded retries and backoff

A wait loop should always be bounded. If you only write:

```sh
until curl http://api:8080/health; do
  sleep 1
done
```

the job can hang indefinitely if the service never becomes ready. That ties up a Runner, prolongs the pipeline, and obscures the root cause.

A sound strategy is:

1. Set a maximum total wait time based on the service's normal startup time.
2. Retry periodically or with increasing backoff to avoid flooding an overloaded service.
3. Stop immediately once the check succeeds.
4. On timeout, print a message with the service name, host, port, and failed check, then exit with a non-zero status code.
5. Keep enough service and job logs to distinguish startup errors, network errors, auth errors, and application errors.

Example HTTP wait helper with a retry cap:

```yaml
api_integration_test:
  image: alpine:3.20
  services:
    - name: registry.example.com/team/api-test:1.4
      alias: api
  script:
    - apk add --no-cache curl
    - |
      attempt=0
      max_attempts=30
      until curl --fail --silent --show-error http://api:8080/readyz >/dev/null; do
        attempt=$((attempt + 1))
        if [ "$attempt" -ge "$max_attempts" ]; then
          echo "API not ready after ${max_attempts} attempts"
          exit 1
        fi
        sleep 2
      done
    - curl --fail --show-error http://api:8080/health
```

The image, endpoints, and port in the example must match the actual test service. The `/readyz` endpoint should return success only when the application is ready to serve the required work. If `/health` only reports that the process is alive (*liveness*) without checking dependencies, do not use it in place of readiness.

## 7. Distinguishing liveness, readiness, and startup probes

Common probe concepts in deployment systems also help when designing readiness for CI:

- **Liveness:** the process is alive and not deadlocked to the point of needing a restart. A passing liveness check does not necessarily mean the application can handle business requests.
- **Readiness:** the application can accept traffic or perform the work the system requires. This is the right signal for deciding whether a job can begin tests that depend on the service.
- **Startup:** the application has completed its initial startup phase. This probe is useful for slow-starting services to avoid mistaking an initializing process for an unresponsive one.

GitLab Runner's `HEALTHCHECK_TCP_PORT` does not replace these three application-level checks. It only lets the Runner probe a TCP connection on the specified port. If a service exposes its own readiness endpoint, call that endpoint in `script` before executing dependent steps.

## 8. Diagnosing when a service is not ready

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Service container runs, but TCP connection fails | Service has not opened port, wrong port, or startup process failed | Check service logs, `EXPOSE`, `HEALTHCHECK_TCP_PORT`, and actual port |
| TCP connects, but client command fails | Service is not ready at protocol level, wrong credentials, or database initialization incomplete | Test specific client command, check environment variables and init logs |
| `pg_isready` succeeds, but tests report missing table | Database accepts connections, but migrations have not run | Run migrations/seeds after readiness check and verify schema |
| Service hostname does not resolve | Wrong alias, or job and service are not on the same network | Check `services:alias`, Docker executor config, and network |
| Job hits timeout while waiting | Service starts too slowly or never becomes ready | Check service logs, Runner resources, retry limits, and init bottleneck |
| Runner warns service did not start properly, yet job starts | Check port did not respond within timeout or Runner could not detect port | Set `HEALTHCHECK_TCP_PORT`, inspect `wait_for_services_timeout`, and add a probe in `script` |

When investigating, separate container creation failures, TCP connection errors, protocol errors, authentication errors, and data errors. Each requires a different fix; simply increasing the wait time will not fix a wrong hostname, invalid credentials, or broken migrations.

## 9. Principles for reliable readiness checks

- **Check the condition actually needed:** if the job will query a database, run a query; if it needs an API, call the readiness endpoint.
- **Use time bounds:** set sensible retry counts and wait intervals; avoid infinite loops.
- **Use stable hostnames:** connect via the alias in `services`, never hardcode container IPs.
- **Do not confuse TCP with readiness:** an open port only proves a TCP connection can be established.
- **Do not mask real failures:** retry only transient errors; configuration, authentication, or syntax errors should fail loudly.
- **Separate readiness from migration:** wait for the database to be ready first, then run migrations/seeds and verify schema.
- **Manage secrets properly:** use appropriate CI/CD variables, and do not echo passwords or write secrets to artifacts.
- **Keep timeouts aligned:** the Runner's service wait timeout, script retry duration, and overall job timeout must be balanced.

## 10. Self-check scenarios

**Scenario 1:** GitLab Runner reports that the service container started and port `5432` is open. The job runs tests immediately and fails because PostgreSQL has not finished initializing. Why?

**Answer:** The Runner only verified that the TCP port accepts connections. That does not prove the database is ready to process queries. The job needs a readiness check using `pg_isready` and a test query before running tests.

**Scenario 2:** A job uses a Redis service with alias `cache`. What should `HEALTHCHECK_TCP_PORT` be set to, and which check confirms Redis handles the protocol?

**Answer:** Set `HEALTHCHECK_TCP_PORT: "6379"` for the default Redis port. Then run `redis-cli -h cache -p 6379 ping` and wait for `PONG`.

**Scenario 3:** An `until` loop waits for a service with no stopping condition. What can happen?

**Answer:** The job can wait forever, tying up a runner and prolonging the pipeline. Limit the retry count or maximum duration, log a clear message, and fail on timeout.

**Scenario 4:** `pg_isready` succeeds, yet the application reports that the `orders` table does not exist. What step is missing?

**Answer:** The database is accepting connections, but the schema is not ready. After the readiness check, run the required migrations or seed data, then verify the table before executing tests.

**Scenario 5:** A team increases `wait_for_services_timeout` from 30 to 90 seconds, yet the service still cannot process queries. Is increasing the timeout enough?

**Answer:** No. A longer timeout only gives the service more time during the Runner's TCP wait step. Inspect startup logs, configuration, credentials, and protocol-level readiness, while keeping retries inside the job bounded.

## Conclusion

A `running` container only indicates that the process has started; an open TCP port only indicates that a connection can be established. A job must wait until the service satisfies the protocol and functional conditions required by the upcoming work. Combine GitLab Runner's port wait mechanism, `HEALTHCHECK_TCP_PORT`, an appropriate timeout, and bounded readiness checks in `script`. This reduces timing-related flakiness, keeps logs diagnostic, and makes pipelines more stable.
