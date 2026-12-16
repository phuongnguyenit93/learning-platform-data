# Readiness, Health Checks, and Request Start Conditions

An application process may already be started yet still unready to accept test traffic. It might still be connecting to the database, running migrations, loading configuration, warming caches, or waiting for dependent services. If the test runner sends requests the moment a container enters the `running` state, results can include timeouts, connection errors, or transient responses inconsistent with actual product behavior.

**Readiness** is the state indicating that a service or environment meets all conditions required to handle the expected type of traffic. A **health check** is an inspection executed to observe part of a service's state. In test operations, the runner must combine readiness signals with data, account, and dependency preparation conditions to decide when to begin issuing business requests.

Within the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, readiness is part of preparing and operating a test run. Results can only be interpreted accurately when the team knows whether tests started against ready builds, endpoints, and dependencies. If environment preconditions are unmet, record a setup error or blocked status instead of treating every failed request as an application defect.

## 1. Distinguishing Running, Healthy, and Ready

These states are often conflated but carry distinct meanings:

- **Running:** the process or container exists. This indicates only that the process launched; it does not prove initialization is complete.
- **Healthy:** a defined health check passed according to configured criteria. Check scope may cover only the process, an HTTP endpoint, or a subset of dependencies.
- **Ready:** the service satisfies conditions to handle a specific type of request. Conditions may include valid configuration, ready dependencies, completed migrations, and capacity to serve traffic.

For example, an API container may be running while the database is still booting. `/health/live` still succeeds because the API process is not hung, whereas `/health/ready` must report unready until database connectivity and migrations finish. Until then, order creation tests must not begin.

Readiness can also vary by traffic type. A service might be ready for read queries while unready for writes because it is in recovery or data synchronization mode. If a test suite requires both reads and writes, gating conditions must reflect the exact capabilities the suite requires.

## 2. What Do Health Checks and Readiness Checks Serve?

Health checks provide automated signals telling operators and orchestration what state a service is in. Readiness checks use those signals to decide whether to route traffic to the service or permit the test runner to begin.

A typical design includes these check types:

| Check Type | Question | Examples |
|---|---|---|
| Process/liveness | Is the process alive and able to continue? | Event loop is responsive; liveness endpoint replies. |
| Readiness | Can the service handle required requests? | Database connected, migrations done, config loaded. |
| Dependency health | Are dependent services operational? | Database accepts connections, broker responds, cache reachable. |
| Environment preflight | Are test run conditions accurate? | Correct endpoint, build, account roles, tenant, and seed data. |
| Smoke test | Does a representative flow work end-to-end? | Send a read request for a test resource and verify the response. |

These checks complement one another. A health endpoint returning `200` does not prove all business logic works. Conversely, a failing smoke test is not necessarily a readiness issue; it may be a genuine functional defect occurring after the environment became ready.

## 3. Designing Health and Readiness Endpoints

Separate endpoints or probe types by purpose. Exact names vary by application, though a common pattern is:

- `/health/live`: answers whether the process is alive; should not depend on every external service.
- `/health/ready`: answers whether the current instance is ready to serve requests within its scope.
- `/health`: may act as a combined monitoring endpoint, provided its exact semantics are defined.

Example readiness response:

```json
{
  "status": "not_ready",
  "checks": {
    "database": "ready",
    "migrations": "complete",
    "message_broker": "starting",
    "application_config": "ready"
  }
}
```

Once all required conditions pass, the endpoint can return:

```json
{
  "status": "ready",
  "checks": {
    "database": "ready",
    "migrations": "complete",
    "message_broker": "ready",
    "application_config": "ready"
  }
}
```

In real implementations, return HTTP `200` when ready and `503 Service Unavailable` when unready. The body helps internal tooling pinpoint which component is still waiting. Never expose passwords, tokens, connection strings, sensitive internal hostnames, stack traces, or user data in publicly reachable health responses. If detailed diagnostics are needed, expose them only to authenticated, authorized monitoring systems.

Readiness endpoints should be:

1. **Fast and bounded:** avoid heavy queries or unbounded waits.
2. **Guided by stable criteria:** explicitly distinguish mandatory dependencies from those not blocking service capability.
3. **Reflective of real state:** never return ready simply because the HTTP port opened.
4. **Free of business side effects:** health checks must be read-only or safe checks—never creating orders, sending emails, or mutating data.
5. **Observable:** return overall status and appropriate status codes; internal logs store sanitized root causes.

Avoid depending on every external system inside liveness checks. If an external payment provider becomes temporarily unreachable, continuously restarting the entire API can worsen the outage. Decide which dependencies render an instance unable to serve requests and place that logic in readiness or dedicated health checks.

## 4. Readiness of the Full Test Environment

One ready service does not mean the entire test environment is ready. For instance, the API and database may be operational while seed data has not been created, accounts lack required roles, or mock servers have not loaded scenarios.

Before issuing business requests, the runner should check these condition groups:

| Condition Group | What to Verify |
|---|---|
| Connection target | Base URL matches profile; hostname, scheme, and port belong to selected environment. |
| Application version | Endpoint build ID or commit matches the expected build. |
| Service readiness | API and required dependencies report ready. |
| Database/schema | Reachable; target migration version complete; schema compatible. |
| Test data | Fixtures or seeds complete; required tenants and resources exist. |
| Identity and permissions | Accounts valid, able to log in, and holding roles needed for scenarios. |
| Simulated services | Mocks, sandboxes, or brokers ready with right scenarios loaded. |
| Run resources | Namespaces, queues, buckets, volumes, or locks allocated to the right run/worker. |

Include a consolidated **environment preflight** step before launching the suite. Preflight does not need to verify full business functionality; it confirms prerequisites so tests execute in the right context.

## 5. Initialization Order and Gate Conditions

An initialization workflow typically follows dependency order:

1. Select environment, build, and run configuration.
2. Start networks, databases, brokers, caches, and required dependencies.
3. Wait for dependencies to achieve health/readiness.
4. Start the application and wait for its readiness endpoint.
5. Run migrations or verify schema matches the target version.
6. Seed data, create tenants/accounts, and configure mock scenarios.
7. Verify endpoints, build ID, account roles, and run resources.
8. Run smoke tests if required by workflow.
9. Open the gate for the test runner to send business requests.

```mermaid
flowchart TD
    A[Select build, environment, and run ID] --> B[Start dependencies]
    B --> C{Dependencies healthy?}
    C -->|No| X[Collect logs and report setup error]
    C -->|Yes| D[Start application]
    D --> E{Application ready?}
    E -->|No| X
    E -->|Yes| F[Migrations, seeding, and account prep]
    F --> G{Environment preflight passed?}
    G -->|No| X
    G -->|Yes| H[Smoke check if needed]
    H --> I{Smoke passed?}
    I -->|No| Y[Classify failure and retain evidence]
    I -->|Yes| J[Open gate for test requests]
```

The gate must remain closed if any mandatory condition is unmet or times out. Never let the test runner infer readiness from an open TCP port, a running container, or an arbitrary request returning any response.

## 6. Waiting for Readiness via Timeout-Bounded Polling

Dependency startup times vary. Instead of fixed `sleep` intervals, the runner should poll a readiness signal with an overall timeout, sensible intervals, and diagnostic logging.

Python example using `requests`:

```python
import time

import requests


def wait_until_ready(url: str, timeout_seconds: int = 90) -> None:
    deadline = time.monotonic() + timeout_seconds
    delay_seconds = 1.0
    last_observation = "no response yet"

    while time.monotonic() < deadline:
        try:
            response = requests.get(url, timeout=(2, 3))
            if response.status_code == 200:
                payload = response.json()
                if payload.get("status") == "ready":
                    return
                last_observation = "endpoint reports not ready"
            elif response.status_code == 503:
                last_observation = "service unavailable while starting"
            else:
                # 404/401/403 usually indicate wrong URL or configuration,
                # so do not retry endlessly as a startup state.
                raise RuntimeError(
                    f"Unexpected readiness response: HTTP {response.status_code}"
                )
        except (requests.ConnectionError, requests.Timeout) as exc:
            last_observation = type(exc).__name__

        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(delay_seconds, remaining))
        delay_seconds = min(delay_seconds * 1.5, 5.0)

    raise TimeoutError(
        f"Service did not become ready within {timeout_seconds}s; "
        f"last observation: {last_observation}"
    )
```

`time.monotonic()` is ideal for measuring deadlines because it is unaffected by system clock adjustments. The example retries only connection errors, timeouts, and `503` responses conventionally indicating startup. Unexpected statuses such as `404` or `401` raise immediately since they usually reflect wrong endpoints or auth misconfiguration. Adapt status codes and bodies to the application's health endpoint contract.

Upon timeout, the runner should collect service logs, dependency statuses, and sanitized build/config metadata. Never indefinitely extend timeouts or retry the entire test suite to mask startup failures.

## 7. Using Health Checks in Docker Compose

Compose can wait for a service to become healthy before starting dependent services when declaring `depends_on` with `condition: service_healthy`.

Example:

```yaml
services:
  db:
    image: postgres:16.4
    environment:
      POSTGRES_DB: app_test
      POSTGRES_USER: app_test
      POSTGRES_PASSWORD: local-only-test-password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app_test -d app_test"]
      interval: 3s
      timeout: 2s
      retries: 20
      start_period: 5s

  api:
    image: example.test/app-api:test-build
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/ready')"]
      interval: 5s
      timeout: 3s
      retries: 20
      start_period: 10s
```

The password here is a dummy value for a local example database only. CI environments require appropriate credential injection. The database health check verifies PostgreSQL accepts connections; the API health check verifies the readiness endpoint. In practice, the API image must contain Python or an equivalent check tool; pick a command available inside the image.

`depends_on` orchestrates service order and state inside Compose, yet the runner still needs to wait on application and environment-level preflight conditions. It does not automatically verify seed data, account roles, or the build ID tests expect.

## 8. Readiness, Liveness, and Startup Probes in Kubernetes

Kubernetes provides three commonly used probes, each controlling different behavior:

| Probe | Purpose | On Failure |
|---|---|---|
| `startupProbe` | Gives the application ample time to boot before applying liveness/readiness checks. | Container restarts if configured failure threshold is exceeded. |
| `livenessProbe` | Detects when a container is no longer operating normally and needs a restart. | Kubelet restarts the container after exceeding the failure threshold. |
| `readinessProbe` | Determines whether a container can receive traffic from a Service. | Pod is marked not ready and removed from Service endpoints. |

Example probe configuration:

```yaml
containers:
  - name: orders-api
    image: example.test/orders-api:test-build
    ports:
      - name: http
        containerPort: 8080
    startupProbe:
      httpGet:
        path: /health/live
        port: http
      periodSeconds: 5
      failureThreshold: 30
    livenessProbe:
      httpGet:
        path: /health/live
        port: http
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /health/ready
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 2
```

This is a container configuration snippet inside a Pod spec, to be placed inside a Deployment or corresponding workload. Periods and thresholds are illustrative; tune them to actual startup and recovery characteristics. A startup probe prevents slow-booting applications from being restarted prematurely by liveness checks. A readiness probe only governs traffic routing; it does not run test suites or verify all business preconditions.

In Kubernetes test pipelines, runners should wait for Pod/Deployment rollout completion and inspect endpoints through the intended Service or route. Afterward, verify build ID, migrations, seeds, and test accounts. A ready Pod does not prove every dependency needed by a scenario works if the readiness endpoint is too narrowly scoped.

## 9. Checking Dependencies Without Causing Cascading False Failures

Applications often have many dependencies: databases, caches, message brokers, identity providers, payment sandboxes, or file services. Classify dependencies by how critical they are to the requests under test.

- **Mandatory to serve requests:** if unready, requests cannot complete properly; readiness must reflect that state.
- **Used by a single feature:** the service may still handle other requests, while tests for that feature need a dedicated gate.
- **Non-critical to the current flow:** do not mark the entire app not ready just because this dependency is disrupted.
- **Uncontrolled external services:** use sandboxes or mocks with their own health/readiness checks to avoid relying on unstable Internet networks.

For example, an order management service may need the database for every request while needing the broker only to publish asynchronous events. If the broker is unready, the team may block overall readiness or block only order-creation flows requiring synchronous event emission, per system contract. That decision must be explicit and verified in tests.

Avoid designing a health endpoint that deeply probes every dependency in a way that creates heavy load or circular dependencies. Health checks must remain lightweight enough for frequent polling without destabilizing the system during incidents.

## 10. Preconditions Before Sending Test Requests

Before clients send business requests, the runner must confirm at minimum:

1. **Accurate endpoint:** URL comes from an approved profile; scheme, hostname, and port match the environment.
2. **Correct build:** response metadata or version endpoint confirms the expected commit/build is deployed.
3. **Service ready:** readiness endpoint reports ready within timeout.
4. **Required dependencies ready:** database, broker, cache, mock, or sandbox needed by scenarios are ready.
5. **Correct schema and migrations:** no mandatory migrations remain pending and schema is compatible.
6. **Data ready:** fixtures seeded, test tenants and resources exist, namespace belongs to the right run.
7. **Correct accounts:** identities are valid and roles/permissions fit scenarios.
8. **Valid execution limits:** timeouts, concurrency, rate limits, and quotas fit environment capacity.

For tests creating or modifying data, verify namespace and data ownership before sending requests. If endpoints or accounts mismatch, halt preflight; never send a write request "just to see if it works."

## 11. Post-Readiness Smoke Tests

A smoke test is a fast check of core flows verifying the environment is not only technically ready but capable of performing representative behavior. Smoke tests typically run after readiness and preflight succeed, prior to large regression suites.

Safe smoke tests can:

- Call an endpoint reading application version or status.
- Log in with a limited-privilege test account.
- Read a run-scoped seeded resource.
- Perform a write action in the test namespace and then delete or revert that resource.

Smoke tests must have deterministic data and cleanup. Avoid actions that send real emails, trigger real transactions, or affect shared data without approval. If a smoke test fails after readiness succeeds, investigate whether the cause is a functional bug, data configuration, account permissions, or a specific dependency.

Never replace full readiness with smoke tests. If the API cannot boot or the database rejects connections, smoke tests just generate noisy secondary failures that obscure reports.

## 12. Classifying Readiness Errors and Test Outcomes

When requests fail, determine whether tests were actually permitted to begin. Accurate classification avoids filing false defects and prevents missing real product bugs.

| Observation | Initial Classification | Action |
|---|---|---|
| DNS unresolved or connection refused before readiness | Setup/environment failure | Inspect endpoints, networking, containers, and service startup. |
| Readiness returns `503` during startup window | Not yet ready | Continue polling within timeout; capture logs on expiration. |
| Unexpected `404` or `401` on readiness | Wrong endpoint or auth/config | Stop early and check routes, ingress, auth policies. |
| Readiness fails because database is disconnected | Dependency unavailable | Inspect database, credentials, network, and migrations. |
| Readiness passes but smoke test gives wrong result | Potential functional or data error | Save requests/responses, build, seed, and analyze root cause. |
| Test assertion fails after all preconditions pass | Test failure needing analysis | Verify actual/expected and triage defect, data, or automation. |
| Readiness times out due to slow app startup | Startup/performance or environment | Compare startup times, resources, and logs; do not extend timeouts endlessly. |

If a test run fails preflight, reports should mark setup failure or blocked per convention. Never count unexecuted cases as passed or failed. If only one specialized dependency is unready, mark blocked solely for tests depending on it when other tests are demonstrably independent.

## 13. Recording Readiness Evidence

Readiness is an input precondition to test outcomes and must be saved in run metadata. A useful record may include:

```yaml
run_id: "ci-8421-job-3"
environment: "staging"
application_build: "build-2026.12.11.109"
commit: "a13b7c2"
readiness:
  endpoint: "/health/ready"
  first_checked_at: "2026-12-11T09:00:00+07:00"
  ready_at: "2026-12-11T09:00:18+07:00"
  attempts: 5
  status: "ready"
preflight:
  database_migration: "complete"
  seed_data: "complete"
  account_profile: "order_operator"
  smoke_test: "passed"
```

This is an illustrative example. Never record credentials, tokens, cookies, or connection strings in metadata. If health endpoints return internal dependency details, store sanitized versions and restrict artifact access. On setup failure, keep polling counts, HTTP status codes, response times, startup logs, and dependency statuses for diagnosis.

Record polling start time, ready time, and total wait duration. These metrics uncover gradually slowing startups, flaky dependencies, or resource-starved CI environments.

## 14. End-to-End Example: Running Order Creation Tests

Suppose a pipeline tests an order-creation API. The application depends on PostgreSQL, Redis, and a payment sandbox. Tests require an `order_operator` account and a dedicated tenant.

1. **Create run:** pipeline resolves commit, image digest, environment, and run ID.
2. **Launch dependencies:** PostgreSQL and Redis spin up inside the run's namespace; payment sandbox mock launches with the defined scenario.
3. **Wait on dependencies:** runner polls database, Redis, and mock health until ready or timed out.
4. **Start application:** API starts; boot completes and `/health/ready` reports ready once database connects, migrations finish, and config loads.
5. **Preflight:** runner verifies build ID, hostname, tenant, account role, and seeded product data.
6. **Smoke test:** calls status read endpoint and confirms operator account accesses required test resources.
7. **Open gate:** runner starts sending order creation requests; responses and assertions record into test results.
8. **Collect evidence:** stores readiness timing, preflight status, masked requests/responses, logs, and run metadata.
9. **Cleanup:** deletes orders and resources created by the run; collects logs before tearing down the environment.

If Redis fails to become ready after timeout, the runner sends no order creation requests and reports a dependency setup failure. If readiness passes yet the API errors on valid order data, that outcome warrants analysis as a functional or data defect. This distinction prevents misattribution and keeps reports accurately reflecting the testing that truly occurred.

## 15. Common Pitfalls

- **Treating `running` containers as ready:** processes may still be loading config or dependencies.
- **Using one endpoint for both liveness and readiness without clear semantics:** orchestration may restart the app over a transient dependency, or route traffic before the app can serve.
- **Putting every dependency into liveness:** an external outage triggers cascading restarts.
- **Checking only TCP ports:** an open port does not prove migrations finished or requests can be handled.
- **Using fixed `sleep`:** fluctuating startup times cause flaky tests or unnecessarily slow pipelines.
- **Infinite polling:** runners hang and tie up resources when dependencies never recover.
- **Retrying all status codes identically:** `404` or `401` config errors should fail fast rather than wait like `503` startup states.
- **Skipping build and endpoint checks:** tests can hit the wrong version or environment even when health checks pass.
- **Ignoring migrations and seeding:** services are technically ready while test data does not yet exist.
- **Replacing readiness with smoke tests:** generates noisy secondary failures when the system is unready.
- **Lumping setup failures into test failures:** distorts pass/fail rates and spawns invalid defects.
- **Not recording readiness timings:** teams miss slow startup regressions or run-to-run variability.

## 16. Pre-Request Checklist

**Endpoints and versions**

- [ ] Environment and base URL match an approved profile.
- [ ] Hostname, scheme, port, and TLS are valid.
- [ ] Build ID or commit matches the version under test.

**Services and dependencies**

- [ ] Containers/processes are running and health checks pass.
- [ ] Readiness endpoint reports ready within a bounded timeout.
- [ ] Required database, broker, cache, mock, or sandbox are ready.
- [ ] Migrations/schema match the target version.

**Data and identities**

- [ ] Seeds/fixtures completed and data belongs to the run's namespace.
- [ ] Test accounts are valid and hold the right roles.
- [ ] Tenants, queues, buckets, and supporting resources are provisioned.
- [ ] Cleanup is defined for test-created data.

**Gate and evidence**

- [ ] Smoke tests pass if required by workflow.
- [ ] Runner opens the gate only after all mandatory preconditions pass.
- [ ] Readiness attempts, wait durations, build, and config revision are recorded.
- [ ] Logs and reports contain no secrets or sensitive data.
- [ ] On timeout, run is classified setup failure/blocked with diagnostic evidence retained.

Readiness and health checks establish an explicit control gate between environment initialization and test execution. When runners verify endpoints, builds, dependencies, migrations, data, and accounts prior to sending requests, failure results carry reliable context. Combining bounded polling, separating liveness from readiness, positioning smoke tests properly, and archiving preflight evidence keeps CI/CD test runs stable, reproducible, and traceable.
