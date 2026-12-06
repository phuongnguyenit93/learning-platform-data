# Fast Verification of Essential Functions with Smoke Tests

After a version is deployed, a running process or a container transitioning to a healthy state is not enough to conclude the service can serve users. The application might open its port successfully yet fail to read data, authenticate incorrectly, fail to write transactions, or fail to reach a critical dependency. **Smoke tests** quickly check a set of essential functional flows on the newly deployed version to catch critical failures before expanding the rollout or declaring the release complete.

Smoke testing is part of post-deployment verification in DEVOPS_DEPLOYMENT_FUNDAMENTALS. The test suite should be short, stable, produce unambiguous results, and perform only the operations needed to confirm core functions are working. It complements health checks and deeper test suites; it does not replace integration tests, regression tests, load testing, or comprehensive business verification.

## 1. What Question Do Smoke Tests Answer?

Smoke tests answer the question: **can the newly deployed version perform the minimum functions the service must provide?**

A smoke test suite typically confirms:

- Primary endpoints are reachable via the right network path.
- The application accepts authentication and authorization for a valid test identity.
- One or a few critical business operations work at a basic level.
- Required data can be read; safe write operations can complete if that is an essential part of the service.
- Mandatory dependencies can be used along the application's actual execution path.
- Responses match the minimum status, structure, and semantics defined in the contract.
- The version under test is genuinely the newly deployed version.

Smoke tests do not attempt to cover every logic branch, every data type, every error case, or every version combination. The scope stays small so the suite can run quickly after each deploy and deliver reliable enough signals to decide whether to continue or halt the rollout.

## 2. Distinguishing Smoke Tests from Other Checks

The following check types serve different goals and should be coordinated:

| Check type | Core question | Typical scope | Timing |
|---|---|---|---|
| Liveness check | Is the process alive and unstuck per check conditions? | Minimal internal state | Continuously during runtime |
| Readiness check | Is the instance eligible to receive new traffic? | Serving capability across mandatory dependencies | At startup and during runtime |
| Startup check | Has the application finished initialization? | Bootstrap progress | At startup |
| Smoke test | Do essential functional flows work after deployment? | A few representative requests or workflows | After deploy, before expanding rollout |
| Sanity test | Does a specific change or area work as expected? | Narrow scope tied to a change | After a change or bug fix |
| Regression test | Do existing functions still work after changes? | Broad risk-based test suite | CI, staging, or pre-release |
| Load/performance test | How does the system behave under defined load? | Throughput, latency, and saturation | Suitable test environment |

Readiness can succeed when the server and core dependencies are ready, yet a business flow still fails due to wrong mapping or missing permissions. Conversely, a smoke test failure does not necessarily mean the process must be restarted; it may require halting the rollout and investigating a functional bug. Do not use a single signal for liveness, readiness, and release decisions.

## 3. Selecting Essential Functional Flows

A good smoke test focuses on high-value user paths capable of exposing configuration or integration bugs early. Select based on business criticality, usage frequency, and the number of components traversed.

For an ordering API, flows might include:

1. Authenticate a test identity and access a protected endpoint.
2. Read the catalog or required reference resource.
3. Create a test order in an identifiable and cleanable manner.
4. Read back the newly created order to verify data was persisted.
5. Check basic status or confirm an event was emitted to a dependency if that is a core guarantee.

Not every service needs write smoke tests. For a read-only service, a representative query may suffice. For an asynchronous worker, a smoke test can push a test message onto a dedicated queue and verify the result is processed. For services with financial or external effects, a sandbox environment or controlled simulation mechanism is required instead of creating real transactions.

Choose a small number of checks that cover critical paths accurately. If the smoke test suite grows as long as a regression suite, teams will struggle to run it after every rollout and the signal quickly loses its value.

## 4. Designing Fast and Reliable Smoke Tests

Each test case should have a clear structure:

- **Precondition:** required environment, endpoint, version, and test identity.
- **Action:** request or operation performed.
- **Expected result:** status, response fields, data state, or business outcome required.
- **Timeout:** maximum duration for each request and for the entire suite.
- **Cleanup:** how created data or resources are reclaimed, if any.
- **Evidence:** recorded request ID, release ID, timestamp, and outcome.

Each test should have specific assertions. Checking only HTTP 200 is insufficient if the response carries a wrong business status or unexpectedly empty data. Conversely, avoid asserting on overly volatile internal details that make tests brittle.

Smoke tests need finite timeouts and must never wait indefinitely. If an asynchronous operation needs processing time, use polling with a deadline and sensible backoff intervals rather than tight continuous loops.

## 5. Verifying the Exact Newly Deployed Version

A smoke test can accidentally hit the stable backend or another environment if routing, DNS, or load balancers have not updated yet. In that case, the test passes without proving the new version works.

To verify the exact target:

- Record the environment ID, service, region, and endpoint tested.
- Use a release ID, build ID, or version metadata safely exposed by the application.
- When possible, call the canary endpoint or a permission-restricted test route directly.
- With traffic routing, confirm requests actually hit the target backend/version via traces or trustworthy response metadata.
- Avoid relying on client-supplied headers if the backend merely echoes those headers without proving which version is running.

Version endpoints should avoid exposing sensitive information such as internal commits, build paths, or secret configurations. Only expose a release identifier sufficient for operational verification.

## 6. Checking Across Functional Layers

Smoke tests can be organized into short layers, progressing from reachability to a representative workflow:

### Connectivity and Routing

Check DNS, TLS, gateway, hostname, and routing to the desired environment. An endpoint responding from staging does not prove the production endpoint works properly. Verify the host, certificate, and target ID match.

### Authentication and Authorization

Use a test identity with limited scope. Confirm valid tokens are accepted and can only access permitted resources. If access control is an essential part of the service, also verify that an unauthorized request is properly rejected.

### Reading Data

Query a prepared resource or synthetic data with expected values. Check that the application reads from the datastore of the right environment and returns the required structure.

### Writing Data

If write operations are a core function, create synthetic data with a unique marker, verify the persisted result, and clean it up according to policy. Use an idempotency key to avoid creating duplicate records when a test retries.

### Dependencies and Asynchronous Processing

Only check dependencies essential to the selected workflow. For example, a new order must be written to the database and emit an event. The smoke test can verify the event appears in a test channel or that downstream state completes within a deadline. Avoid waiting on the entire ecosystem if that exceeds smoke test scope.

## 7. Test Data and Avoiding Side Effects

Post-deployment smoke tests often run close to production, so data and operations must be designed safely.

Recommended principles:

- Use accounts, tenants, and synthetic data reserved exclusively for testing.
- Tag records with a test run ID or correlation ID for traceability.
- Never use real personal data or real secrets as fixtures.
- Never send real emails, SMS, payments, webhooks, or commands to external systems without a sandbox or side-effect blocking mechanism.
- Limit the number of records and resources created.
- Clean up data after verification, or use a dedicated TTL/namespace if direct cleanup is unsuitable.
- If cleanup fails, record and alert rather than silently ignoring it.

In production, synthetic transactions can be designed to avoid affecting real customers—for example, creating an order with a test tenant and a payment provider sandbox. If safe execution cannot be guaranteed, select a read flow or a check endpoint that produces no side effects.

## 8. Integrating Smoke Tests into Rollouts

Smoke tests typically run after the new version is deployed and passes readiness, but before expanding traffic or marking the release complete.

A common sequence:

1. Deploy the artifact to the target or canary pool.
2. Wait for instance startup and readiness to pass.
3. Verify the endpoint, environment, and release ID.
4. Run smoke tests from a network path and identity close to real users.
5. Collect results, traces, and related metrics.
6. If passing, allow the next rollout step or increase traffic per policy.
7. If failing, halt expansion, keep traffic on the stable version, and investigate.
8. After rollout completes, re-run an appropriate smoke test set over the main production route.

```mermaid
flowchart TD
    A[Deploy new version] --> B[Wait for readiness]
    B --> C[Verify environment and release identity]
    C --> D[Run essential smoke tests]
    D --> E{All critical checks pass?}
    E -->|Yes| F[Continue rollout or increase traffic]
    F --> G[Post-rollout monitoring]
    E -->|No| H[Stop rollout and preserve stable traffic]
    H --> I[Investigate, rollback or roll forward]
```

With a canary, smoke tests must verify the canary backend itself. When rolling out across multiple regions or clusters, smoke tests can run at each target before shifting traffic at that target. Do not run only once from a single network location if regions have differing configurations or dependencies.

## 9. Setting Timeouts, Retries, and Failure Criteria

Smoke tests must be fast yet not overly sensitive to minor fluctuations. Set timeouts based on measured normal response times and startup behavior.

Some principles:

- Each request has its own timeout, and the entire suite has an overall deadline.
- Bounded retries for transient errors, accompanied by backoff and jitter.
- Do not retry write operations without an idempotency key or a way to check the previous attempt's outcome.
- Do not retry continuously to mask configuration, permission, or contract bugs.
- Distinguish test harness errors, transient network errors, and application functional bugs.
- Record clearly which test failed, which assertion failed, and the attempt count.

Policy may require all critical checks to pass while secondary checks only raise warnings. These conditions must be defined before running, avoiding threshold adjustments after seeing an undesired outcome.

If a test fails due to test environment or test data issues, classify it and re-run after fixing. Do not automatically mark a release successful merely because the final retry turned green without preserving the initial failures.

## 10. Smoke Tests in CI, Staging, and Production

Smoke tests can run across multiple stages with varying scope:

| Stage | Objective | Examples |
|---|---|---|
| After build/package | Confirm package can boot in a test environment | Process start, version endpoint, minimal config |
| Test environment | Confirm functional paths with test dependencies | Auth, reading data, creating mock records |
| Staging | Confirm production-like config and core integrations | Representative business flows, queues, databases, routing |
| Production canary | Confirm new version works on a portion of traffic | Synthetic requests to canary, health and metric comparison |
| Post-rollout | Confirm main routes and essential functions | Streamlined smoke suite via production gateway |

Production smoke tests should be cautious with writes and limit execution frequency. Test data must stay isolated and must not pollute business metrics or customer reports.

## 11. Observing and Storing Evidence

Smoke test results must be linked to the deployment so operators can identify which release was tested, where, and how.

Deployment records should store:

- Release ID, artifact digest, environment, and target ID.
- Test suite version and test run ID.
- Test cases executed, start/end timestamps, and outcomes.
- Request/correlation IDs and associated traces.
- Expected results, actual results, and failure categories on failure.
- Retry counts and retry reasons.
- Cleanup status for test data or resources.
- Decision to continue, halt, rollback, or roll-forward.

Useful metrics include smoke test pass rate per release, suite completion time, failures per test case, cleanup failure rate, and time from deploy to result. Request rate, error rate, latency, and dependency health over the same period can also be tracked.

Do not write access tokens, secrets, personal data, or sensitive payloads to test logs. When request/response capture is needed for investigation, redact sensitive fields and apply appropriate retention limits.

## 12. Example: Smoke Test After Deploying Orders API

Suppose `orders-api` version `4.2.0` has just been deployed to staging. Readiness has succeeded. The smoke test suite might perform these steps:

1. Call the version/metadata endpoint and verify the release ID is `4.2.0`.
2. Obtain a token using a test identity scoped strictly to the test tenant.
3. Read a fixture product and verify its ID, status, and expected values.
4. Create a synthetic order with a unique idempotency key for the test run.
5. Read back the order using the returned ID and verify its initial status.
6. If the business flow requires emitting an event, verify the event with the test correlation ID appears in the test channel.
7. Delete or flag the test data per cleanup policy.

If the order creation step times out, the test harness must not immediately fire a new request with a different key. It must look up by idempotency key or check the operation state before retrying to avoid creating duplicate orders.

If all critical checks pass, the pipeline can allow the rollout to proceed. If the version endpoint returns the old version, the test must report a routing error even though business operations might still succeed against stable. If the database write fails, the rollout must halt to investigate configuration, permissions, or dependencies.

## 13. Handling Smoke Test Failures

When a critical smoke test fails, the pipeline must halt promotion or traffic increases. The next step depends on the failure type:

- **Wrong target or version:** stop immediately, verify routing and deployment identity before re-running.
- **Startup/readiness incomplete:** wait within the defined deadline; if exceeded, investigate startup instead of looping tests indefinitely.
- **Authentication/authorization failure:** inspect identity, scopes, and secret references; do not broaden permissions just to make tests green.
- **Dependency unavailable:** check DNS, TLS, credentials, connection quotas, and dependency health.
- **Wrong business assertion:** preserve evidence, halt rollout, and investigate code, data, or configuration.
- **Test harness/data error:** classify as a test error, fix harness or fixtures, and re-run in a controlled manner.
- **Cleanup failure:** record remaining resources, clean up per procedure, and avoid marking the suite cleanly finished if side effects remain.

Not every smoke test failure requires an immediate rollback. If a canary is not yet receiving user traffic and the bug can be fixed via safe configuration, a roll-forward may be appropriate. If the new version has already affected users or data and fails guardrails, stop expansion and choose rollback/roll-forward based on data state and compatibility.

## 14. Common Mistakes When Designing Smoke Tests

**Checking only the process or HTTP 200:** the test verifies neither business logic nor data. Add assertions for an essential flow.

**Testing the wrong version:** requests hit stable instead of canary. Verify release identity and backend through trustworthy telemetry.

**Suite too large:** suite becomes slow and hard to distinguish from regression. Keep critical paths and move deep checks to appropriate stages.

**Using real production data:** tests create side effects on customers or reports. Use synthetic identities, tenants, and sandboxes.

**Retrying non-idempotent write operations:** creates duplicate data after timeouts. Use idempotency keys and check previous attempt results.

**Not cleaning up test data:** data accumulates and pollutes operations. Implement cleanup, TTLs, or dedicated namespaces.

**Unbounded timeouts:** pipelines hang and delay rollouts. Set per-request timeouts and suite deadlines.

**Failing to distinguish test errors from application bugs:** a harness outage misjudges a release or masks an app bug. Categorize causes clearly.

**Running from only one location:** misses DNS, routing, or dependency errors in other regions. Run at critical targets per the rollout plan.

## 15. Checklist Before Making Smoke Tests a Release Gate

Before automating smoke tests, confirm:

- Critical user journeys and essential functions are clearly selected.
- Test suite is short, has specific assertions, and does not duplicate the regression suite.
- Tests verify the exact environment, target, and newly deployed release ID.
- Readiness passes before running smoke tests.
- Test identity has least-privilege permissions and test data is isolated.
- Write operations have idempotency keys, bounded side effects, and cleanup.
- No real transactions, notifications, or webhooks are sent outside policy.
- Every request and the full suite have finite timeouts.
- Retries are bounded with backoff and do not duplicate side effects.
- Critical failures block rollout or traffic increases per policy.
- Results are linked to release ID, artifact digest, and target.
- Logs/traces redact secrets and sensitive data.
- Procedures exist for failure triage, rollout halt, and recovery.
- Smoke tests run across required targets/regions per the rollout plan.

Smoke tests quickly verify that the newly deployed version actually performs its core functions. When a test suite focuses on critical paths, uses safe data, verifies the exact release, and enforces clear timeouts and assertions, its results become a reliable decision gate before expanding traffic or completing a release.
