# Distinguishing Infrastructure Failures from Behavioral Discrepancies Under Test

## Learning Objectives

After this lesson, learners can:

1. Distinguish test infrastructure failures, environment errors, data errors, test harness bugs, and product behavior failures.
2. Recognize when an infrastructure incident is out of test scope versus when infrastructure fault tolerance is itself a product requirement.
3. Collect evidence across test runners, services, networks, databases, logs, metrics, and traces to bound impact.
4. Execute structured triage, controlled reproduction, and assign PASS, FAIL, BLOCKED, or INCONCLUSIVE appropriately.
5. Use health checks, precondition verification, bounded retries, and flaky-test analysis without masking defects.
6. Design isolated environments, fault simulations, and risk-based resilience testing.

## 1. A Failing Test Does Not Automatically Mean a Defective Product

A pipeline runs payment API tests and reports connection errors. The tester sees red tests, yet does not yet know where the fault lies:

- The test runner lost network connectivity.
- DNS or certificates in the test environment are misconfigured.
- The payment gateway sandbox is down.
- The product's payment service failed to boot.
- The product called the wrong endpoint or sent wrong credentials.
- The product failed to handle timeouts as required.

All of these can produce the same initial symptom: the test does not finish. Yet their quality implications and remediation differ greatly.

**Test infrastructure failure** happens when the platform or dependencies needed to run a test are unavailable, unstable, or fail agreed prerequisites, preventing the test from yielding reliable evidence on product behavior.

**Product behavioral discrepancy under test** happens when the system under test fails to satisfy requirements, contracts, or expected attributes under valid conditions. Discrepancies can appear in functionality, error handling, performance, security, resilience, or reliability.

Never classify based solely on the first error message. For example, a stopped database service may be an environment incident if the test requires a ready database up front. Yet if the test verifies the product must continue serving in degraded mode when one replica drops, that exact outage is the test condition and the product's response is the subject under evaluation.

First determine: **is the incident outside the scope under test, or is the product's reaction to the incident itself the behavior to verify?**

## 2. Distinguishing Layers That Can Cause Test Failures

A red test outcome can originate from multiple layers. Accurate classification routes incidents to the right owners and prevents unfounded defect reports.

| Layer | Common Symptoms | Verification Questions |
|---|---|---|
| Test case or assertion | Wrong expected result, outdated selector, wrong test endpoint | Does the test reflect current requirements and version? |
| Test harness/runner | Runner hangs, runs out of resources, missing libraries or config | Is the execution tool functioning properly? |
| Network and name resolution | DNS error, unreachable route, packet loss, TLS handshake failure | Does connectivity from the right runner to the right target work? |
| Environment infrastructure | Container down, starved node, full volume, unready service | Did the environment meet test entry criteria? |
| Test data | Locked account, data mutated by another test, missing fixture | Do preconditions and data match design? |
| External dependencies | Vendor sandbox outage, third-party rate limit | Is the dependency in test scope and operational? |
| Deployment configuration | Wrong env var, feature flag, certificate, permission, or endpoint | Are build and config on the right version and environment? |
| Product behavior | Wrong output, handling error, crash, contract violation, or failed recovery | Did the product violate the oracle under valid conditions? |

Layers can interact simultaneously. For instance, an expired TLS certificate may be a test environment misconfiguration; or it may be a certificate lifecycle defect in the product itself if operational requirements specify auto-renewal. Determine ownership and requirement scope rather than labeling by component name alone.

## 3. Test Scope Determines Classification

You cannot declare a component always “out-of-scope infrastructure” or always “part of the product.” Boundaries are set by test objectives and quality commitments.

### 3.1. When a Dependency Is an Input Prerequisite

Suppose a test checks an order total calculation formula. The test database must be ready to read product data. If the test database stops before the test starts:

- The test never executed the calculation under verification.
- There is no evidence whether the total formula is right or wrong.
- Appropriate status is typically BLOCKED or environment not ready.
- Restore the database and rerun per procedure.

Do not log a total-calculation defect merely because the test could not read data.

### 3.2. When a Dependency Lies Inside Behavior Under Test

Suppose product requirements specify:

- If one application node is lost, new requests must route to remaining healthy nodes.
- If a database read replica is unavailable, the service must still read from a valid replica per policy.
- If the payment gateway times out, orders must never automatically be marked paid.
- When the queue temporarily stops accepting messages, the product must preserve state and reprocess after dependency recovery.

In these scenarios, inducing or simulating the incident is part of the test. If the product fails to meet committed behavior, it can be a product failure even though the trigger was an infrastructure event.

### 3.3. Scope Matrix

| Test Objective | Incident Occurring | Scope | Initial Conclusion |
|---|---|---|---|
| Verify pricing calculation | Test database stops before setup | Entry criteria unmet | BLOCKED |
| Verify recovery after database replica loss | One replica intentionally stopped | Incident is part of scenario | Evaluate product reaction; FAIL if requirement violated |
| Verify API via sandbox | Vendor sandbox experiences unplanned outage | Uncontrolled external dependency | BLOCKED or INCONCLUSIVE |
| Verify payment gateway timeout handling | Test actively injects timeout | Error condition is part of scenario | FAIL if product handles wrongly |
| Verify performance | Runner hits unplanned CPU throttling | Measurement no longer valid | Void measurement, investigate environment |
| Verify load capacity | Node CPU capped per scenario | Defined test condition | Evaluate SLO and degradation behavior |

An incident does not dictate the conclusion by itself. The test basis, entry criteria, scope, and objective govern interpretation.

## 4. Distinguishing an Unready Environment from an Unavailable Product

An unresponsive application may stem from the environment or the application itself. Observe across layers rather than relying on one signal.

### 4.1. Layered Checks

1. **Runner:** Is the test process alive? Did it hit CPU, memory, disk limits, or local timeouts?
2. **Network:** Can the runner resolve hostnames, open connections, and complete TLS?
3. **Infrastructure:** Are nodes, containers, pods, volumes, load balancers, and service discovery ready?
4. **Dependencies:** Do databases, caches, queues, and external APIs pass health checks?
5. **Application:** Is the app process running, accepting requests, and honoring contracts?
6. **Data:** Are required accounts, permissions, states, and records accurate?
7. **Results:** Does the actual result violate expected results or defined invariants?

Not every test needs to inspect every layer. Choose observation points suited to scope and risk.

### 4.2. Liveness vs. Readiness

Two common health checks:

- **Liveness:** Is the process alive and worth keeping running? Repeated liveness failures may cause the platform to restart the process.
- **Readiness:** Is the application ready to serve traffic or perform needed functions? A live process disconnected from its database may not be ready.

Health checks must match intent. If readiness checks an optional dependency unnecessary for core features, the app may be flagged unready too broadly. If a health check is too shallow, the app may report ready while unable to perform critical functions.

Passing health checks also does not prove full functional correctness. It confirms only the specific conditions inspected by the health endpoint.

### 4.3. Distinguishing Startup Failures from In-Service Failures

- **Startup failure:** the app fails to start due to missing config, failed migrations, absent secrets, or unready vital dependencies.
- **Runtime failure:** the app is running, yet a specific request or flow errors out.
- **Degradation:** the app stays up with reduced quality, such as slow responses or temporary loss of secondary features.
- **Recovery failure:** the app fails to return to expected state after a dependency or node recovers.

These states can be environment errors or product defects depending on requirements. For instance, startup depending on the database may be acceptable design; yet if requirements state the app must boot in read-only mode when the write database is unavailable, a startup failure is a product failure.

## 5. Evidence to Collect When Tests Fail

Triage aims to reconstruct what happened, where, under what conditions, and how it ties to requirements.

### 5.1. Run Identification Info

- Test case ID and run ID.
- Build, commit, or artifact version.
- Environment, namespace, worker, and node.
- Start/end timestamps and timezone.
- Relevant configurations and feature flags.
- Input data, initial state, and request IDs.

### 5.2. Test Runner Evidence

- Test name and failing step.
- Stack trace and exception type.
- Actual vs. configured timeouts.
- Redacted requests/responses.
- Retry info, iteration counts, and timestamps.
- Framework, driver, or browser versions if relevant.

### 5.3. System Evidence

- Timestamped logs with correlation IDs.
- CPU, memory, disk, network, and connection pool metrics.
- Cross-service traces.
- Container/node status and orchestration events.
- Database, queue, or external service logs.
- Health checks and readiness at incident time.

### 5.4. Separating Observations from Inferences

Examples:

| Observation | Unproven Inference |
|---|---|
| Request returned 503 | “The application definitely has a defect.” |
| Container restarted | “The source code has a memory leak.” |
| DNS query timed out from runner | “The API provider is broken.” |
| Database connection pool exhausted | “The database server crashed.” |
| Test passed on rerun | “There is no defect.” |

Record observed facts first. Then state hypotheses and the evidence needed to confirm or refute them.

## 6. Structured Triage Process

When a test goes red, avoid immediately editing assertions or rerunning blindly. Follow a sequence that preserves evidence and classifies accurately.

### Step 1 — Preserve State and Evidence

- Record run ID, build, test ID, and timestamp.
- Save required logs, responses, traces, screenshots, or state.
- Record data and preconditions.
- Do not clean up data needed to reproduce a defect before capturing evidence.

### Step 2 — Pinpoint the Failure Point

Distinguish failures occurring at:

- Setup or pre-test health checks.
- Connectivity to environment or dependencies.
- Action execution.
- Assertions comparing expected vs. actual.
- Post-test cleanup.

A cleanup error after assertions already PASSed should not silently distort functional conclusions. Report test results and cleanup results separately per team convention.

### Step 3 — Verify Entry Criteria

Check build, endpoints, credentials, data, permissions, dependent services, and configuration. If an essential out-of-scope condition is unmet, the test may be BLOCKED.

### Step 4 — Cross-Check Against Test Basis

Determine expected behavior under those conditions. If requirements specify timeouts, retries, fallbacks, or degraded modes, they form part of the oracle.

### Step 5 — Controlled Reproduction

Where safe and feasible, repeat the exact test with:

- Identical build and configuration.
- Identical data or restored fixtures.
- Identical network/dependency conditions if those are the variables under test.
- One deliberate change per attempt to isolate root cause.

Never alter multiple conditions at once and infer causality from the result.

### Step 6 — Classify and Route

- Runner or test infrastructure bug: route to environment maintainer.
- Bad data or broken fixture: fix setup/data and re-evaluate the run.
- Wrong test harness or assertion: fix the test and re-verify against the test basis.
- Unavailable external dependency: wait or use approved sandbox/simulation within scope.
- Product behavioral discrepancy: log defect with evidence and reproduction conditions.
- Insufficient basis: record INCONCLUSIVE and list clarifying questions.

~~~mermaid
flowchart TD
    A["Test reports failure"] --> B["Save logs, IDs, versions, and data"]
    B --> C{"Did failure occur in setup or behavioral check?"}
    C -->|"Setup/health check"| D{"Were environment conditions met?"}
    D -->|"No"| E["BLOCKED: resolve environment or dependency"]
    D -->|"Yes"| F["Inspect runner, config, and test harness"]
    C -->|"Execution/assertion"| G{"Valid oracle and data?"}
    G -->|"No"| H["INCONCLUSIVE: clarify test basis or data"]
    G -->|"Yes"| I{"Did actual violate oracle?"}
    I -->|"No"| J["Evaluate timeout, flaky test, or cleanup error"]
    I -->|"Yes"| K["FAIL: log defect and investigate root cause"]
~~~

## 7. Retries, Reruns, and the Risk of Masking Defects

Retries help with transient errors, yet misused retries erase signals of real bugs.

### 7.1. Distinguishing Retry from Rerun

- **Retry:** repeating an operation or request within the same test, usually under a timeout/backoff policy.
- **Rerun:** re-executing the entire test or job, potentially with fresh setup and data.

Retries are appropriate when contracts permit safe repetition or idempotency keys exist. For order creation or payments, uncontrolled retries can trigger duplicate effects.

### 7.2. Bounded Retries

A retry policy should define:

- Retryable error types.
- Maximum attempt count.
- Wait interval or exponential backoff.
- Jitter if multiple workers may retry concurrently.
- Overall deadline.
- Stop condition for unrecoverable errors.
- How initial and subsequent attempts are logged.

Never retry indefinitely. Never retry every HTTP 4xx as if transient; many 4xx codes signal invalid requests or permissions.

### 7.3. Never Turn Flaky Tests into False Greens

A flaky test can produce differing results across reruns under seemingly identical conditions. Causes include:

- Race conditions.
- Shared data.
- Fixed-time sleeps instead of condition polling.
- Network or external service dependencies.
- Missing cleanup or state resets.
- Assertions relying on unguaranteed ordering.
- Product defects triggered only under certain execution schedules.

If a test FAILs then PASSes on rerun, never strip the FAIL from the report. Record both outcomes, inspect conditions, and assess test stability. A race condition defect may be hard to reproduce, and that exact instability is a critical signal.

### 7.4. Condition Polling Instead of Fixed Sleeps

In async tests, rather than sleeping 10 seconds and assuming events finished, poll for a condition with a deadline:

~~~python
deadline = now() + 30
while now() < deadline:
    order = get_order(order_id)
    if order.status == "PAID":
        break
    wait(0.5)
else:
    raise TimeoutError("Order did not reach PAID")
~~~

This is pseudocode. In practice, use clocks and waits suited to your framework. A timeout remains evidence to investigate: the environment may be slow, the event never arrived, or the product failed to process the event properly.

## 8. Environment Stability and Isolation

Test environments must be stable enough for meaningful measurements, yet still support controlled fault injection when testing resilience.

### 8.1. Controlling Versions and Configuration

Record:

- Builds of every service.
- Schema or migration versions.
- Endpoints and dependency modes (mock, sandbox, or live).
- Relevant feature flags and configs.
- Runtimes, browsers, drivers, and test tools.
- Timezone, locale, and clock if behavior-affecting.

Two runs can differ on the exact same test case if builds or configs differ. Never compare outcomes while ignoring versions.

### 8.2. Resource Isolation

- Dedicated namespaces or tenants per run.
- Owner-tagged data.
- Separate queues, topics, and buckets where possible.
- Dedicated accounts and request IDs for write tests.
- Avoid concurrent tests mutating the same fixture.
- Clean up by owner while retaining data needed for investigation.

If resources must be shared, enforce concurrency limits and locks or synchronization. Never share one account across tests if tests mutate account state.

### 8.3. Pre-Run Environment Checks

Preflight checks can verify:

- Runner has required resources and tools.
- DNS, TLS, and endpoint connectivity.
- In-scope services report readiness.
- Databases, queues, or sandboxes reachable.
- Credentials and permissions valid.
- Fixtures and initial data exist.
- Clock and timezone accurate.

Keep preflight fast and focused on essential prerequisites. Do not bloat health checks into another lengthy functional suite; if preflight fails, record exactly which condition failed.

## 9. Intentional Infrastructure Fault Testing

To assess resilience, teams can deliberately inject faults in authorized test environments. This is fault injection or resilience testing.

### 9.1. Safety and Control Principles

Before injecting faults:

1. Define objective, scope, and requirements to verify.
2. Use only approved environments and resources.
3. Define start condition, fault duration, and stop condition.
4. Prepare observability, recovery, and cleanup.
5. Guarantee zero impact on production users or data.
6. Keep an abort plan if faults exceed scope.

### 9.2. Common Fault Injection Scenarios

| Simulated Fault | Behavior to Verify |
|---|---|
| Added network latency | Timeouts, deadlines, and slow-response UX. |
| Temporary connection loss | Retries, circuit breakers, and connection recovery. |
| Database read replica unavailable | Failover read source or contract-compliant error. |
| Queue stops accepting messages | Message retention, backpressure, or designed error handling. |
| Dependent service returns 5xx | Degraded mode, fallback, or appropriate messaging. |
| Abrupt process termination | Restart, state recovery, and no duplicate effects. |
| Disk nearly full | Alerts, safe write rejection, and data preservation. |

Not every product recovers identically. Expected behavior must be defined beforehand from reliability requirements, SLOs, contracts, and risks.

### 9.3. Example: Payment Gateway Timeout

Suppose the system sends a payment request and receives no response before the deadline.

Scenario:

1. Create an order in PENDING_PAYMENT state.
2. Use a sandbox or mock capable of delaying responses.
3. Send request with defined transaction ID and idempotency key.
4. Prevent the response from arriving before the deadline.
5. Observe order status, logs, retries, and user messages.
6. Afterward, have the dependency return a result or run reconciliation per scenario.

Expectations to specify:

- Order must not be marked PAID merely because the request was sent.
- Status may become PAYMENT_UNKNOWN or pending reconciliation if defined by contract.
- Retries must not create duplicate transactions.
- Once confirmed, final state must be consistent.
- Users receive messaging that makes no false claims about payment outcome.

If the product marks PAID without confirmation, that is a behavioral discrepancy. If the sandbox suffers an unplanned outage before the scenario begins, the test may be BLOCKED.

## 10. Evaluating Outcomes and Test Statuses

Status names vary across tools, yet meanings must stay consistent.

| Status | Meaning | Example |
|---|---|---|
| PASS | Test executed under valid conditions and actual meets oracle. | Service recovers within committed time without duplicate charges. |
| FAIL | Actual violates requirements or defined properties. | Order marked PAID without payment confirmation. |
| BLOCKED | Unable to execute or evaluate because essential out-of-scope conditions were unmet. | Runner cannot reach environment before start. |
| INCONCLUSIVE | Observations exist, yet insufficient evidence to decide pass/fail. | Missing logs prevent determining whether request reached provider. |
| SKIPPED | Test omitted by decision or defined skip rule. | Test targets a platform outside the current build matrix. |

A timed-out test is not automatically BLOCKED. If timeout is the tested fault condition and the product violates its deadline, it can be FAIL. If timeout stems from a hung runner out of scope preventing measurement, the test may be BLOCKED or INCONCLUSIVE depending on evidence.

## 11. Complete Triage Example: Order Creation API Returns 503

### 11.1. Context

An order creation API test sends a valid request to Order Service and receives HTTP 503. The test aims to verify the product creates orders when inventory suffices.

### 11.2. Analysis Steps

| Step | Evidence to Check | Possible Interpretation |
|---|---|---|
| 1. Check runner | Do runner resources, DNS, and TLS work? | If runner cannot reach endpoint, test environment is unready. |
| 2. Check gateway | Does gateway route to Order Service? | If route is missing or upstream unhealthy, issue may be deployment/environment. |
| 3. Check Order Service | Is process running; what do readiness and logs show? | If app crashed on startup, determine config vs. startup defect. |
| 4. Check dependencies | Are Inventory Service or database ready? | If out-of-scope dependency stopped unexpectedly, may be BLOCKED. |
| 5. Check requirements | What should Order Service return on Inventory timeout? | If requirements mandate error code or degraded behavior, check against oracle. |
| 6. Reproduce | Use stable fixtures/dependencies, then deliberately simulate timeout | Determine whether product handles fault condition properly. |

### 11.3. Different Conclusions

- If the gateway misrouted due to an incomplete test deployment, test is BLOCKED; fix environment and rerun.
- If Order Service called the wrong endpoint despite valid config, likely a product FAIL.
- If Inventory Service timed out unexpectedly and the test does not cover fault tolerance, test may be BLOCKED.
- If the test deliberately simulated Inventory Service timeout and Order Service falsely created an order, test is FAIL.
- If traces and logs are missing so request reach cannot be determined, conclusion may be INCONCLUSIVE; improve observability and reproduce.

Never blame one component from a 503 code alone. Combine cross-layer evidence and test scope.

## 12. Template for Logging Environment Incidents or Test Failures

During triage, record at minimum:

| Field | Content |
|---|---|
| Test ID / Run ID | Test identifier and run identifier |
| Build/config | Product, dependency, and configuration versions |
| Environment | Environment, namespace, runner, node |
| Time | Timestamp and timezone |
| Preconditions | Initial data and state |
| Failure point | Setup, connectivity, execution, assertion, or cleanup |
| Actual result | Verbatim or redacted observed result |
| Evidence | Logs, metrics, traces, responses, screenshots, and health status |
| Scope | Whether incident is outside or inside test scope |
| Hypothesis | Causal hypothesis, kept separate from confirmed facts |
| Classification | Product failure, environment issue, test issue, dependency issue, or inconclusive |
| Next action | Owner, action items, and rerun conditions |

### 12.1. Short Example Entry

**TC-ORDER-08 — Create order when stock is sufficient**

- Run ID: RUN-4821.
- Build: Order Service build 245, Inventory Service build 118.
- Environment: integration-test, runner-03.
- Preconditions: SKU-TEST-4821 ACTIVE, stock 5, request quantity 2.
- Failure point: API request returned 503 before order assertions.
- Evidence: gateway logs show upstream reset; Inventory Service failed readiness during the same window.
- Scope: this test verifies only the standard order-creation path; inventory fault tolerance is outside this scenario.
- Conclusion: BLOCKED due to unready environment dependency; no evidence of business discrepancy in Order Service.
- Next action: restore Inventory Service, verify readiness, retain run ID, and rerun.

If another test aims to verify behavior when Inventory Service is unavailable, use a separate scenario and corresponding oracle.

## 13. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Filing product defects for every red test | Creates bogus defects, skews quality metrics | Identify failure point, entry criteria, and test scope first. |
| Blaming infrastructure for every connection error | Misses product bugs in endpoints, auth, timeouts, or retries | Trace from runner through gateway to application and dependencies. |
| Retrying until test PASSes | Masks flaky tests or intermittent product bugs | Preserve all runs, cap retries, and analyze root causes. |
| Using health checks as sole evidence | Misses functional bugs or shallow readiness | Combine health, real requests, and state inspection. |
| Not recording build/config | Cannot reproduce incidents across versions | Attach versions and configs to every run. |
| Rerunning without restoring data | Next run encounters altered state | Reset fixtures or create fresh run data. |
| Using fixed sleeps for async systems | Slow or flaky tests | Poll conditions with deadlines and log timeouts. |
| Cleaning up before saving evidence | Loses investigative data | Capture evidence and retain briefly when needed. |
| Treating dependency incidents as out-of-scope in every case | Misses resilience and availability requirements | Consult test basis and specific objectives. |
| Not separating test result from cleanup result | A cleanup error hides functional results | Report the two outcomes separately per convention. |

## 14. Classification and Triage Checklist

### Before Running

- [ ] Test objective and dependency scope defined.
- [ ] Build, config, and endpoints accurate.
- [ ] Runner, network, services, and data satisfy entry criteria.
- [ ] Appropriate health/readiness checks present.
- [ ] Logs, traces, and IDs can be collected for investigation.

### When a Test Fails

- [ ] Run ID, build, timestamp, inputs, and actual result saved.
- [ ] Failure point identified: setup, connectivity, execution, assertion, or cleanup.
- [ ] Runner, network, gateway, application, dependencies, and data checked per scope.
- [ ] Determined whether the incident belongs to the scenario under test.
- [ ] Cross-checked against oracle and entry criteria.
- [ ] Observed facts separated from causal hypotheses.

### On Rerun or Completion

- [ ] Retries bounded and produce no duplicate side effects.
- [ ] Initial FAIL preserved even when rerun PASSes.
- [ ] Data and environment restored or recreated cleanly.
- [ ] PASS/FAIL/BLOCKED/INCONCLUSIVE verdicts justified.
- [ ] Defect evidence retained as needed.
- [ ] Cleanup and test outcomes recorded separately.

## 15. Practice Exercises

### Exercise 1 — Distinguishing BLOCKED and FAIL

A test checks the order total formula. The test database failed to start before the test ran. What should the conclusion be? Why?

**Self-check hint:** BLOCKED because an essential entry criterion failed; the test never exercised the total calculation logic. Restore the database and verify fixtures before rerunning.

### Exercise 2 — Infrastructure as Prerequisite vs. Subject Under Test

A test deliberately stops a database replica to verify the product still reads data from the remaining replica. If the app returns HTTP 500 despite the healthy replica, how should it be classified?

**Self-check hint:** This is a fault-tolerance test scenario. If requirements mandate failing over to the remaining replica, a 500 response is a behavioral discrepancy and likely FAIL. The replica outage is an intentionally created condition, not an automatic reason for BLOCKED.

### Exercise 3 — Handling Flaky Tests

An order creation test FAILs from timeout on the first run and PASSes on rerun. Can you delete the FAIL and close the test?

**Self-check hint:** No. Preserve both outcomes and inspect logs/traces, data, load, and dependency timings. Determine whether the timeout came from runner, environment, or product; if timeout handling is part of requirements, evaluate product behavior.

### Exercise 4 — Identifying Observation Points

The API returns 503 yet produces no application logs. Name at least four pieces of evidence to collect for isolation.

**Self-check hint:** Gateway/upstream logs; runner network/DNS/TLS; application process/readiness and startup logs; dependency status; trace/correlation IDs; node/container metrics. Without sufficient evidence, record INCONCLUSIVE and improve observability.

### Exercise 5 — Designing a Payment Timeout Test

List entry criteria, how to create a controlled timeout, and at least three expected results for a payment test.

**Self-check hint:** Use an approved sandbox/mock, an order in PENDING_PAYMENT, unique transaction ID and idempotency key; simulate response delayed past deadline. Verify order does not auto-transition to PAID without confirmation; retries create no duplicate transactions; once reconciliation completes, final state is consistent and the user receives accurate messaging.

## Key Takeaways to Apply

A red test is a signal to investigate, not a finished root-cause conclusion. Identify where the test failed, whether entry criteria were met, whether the dependency lies inside test scope, and whether the product violated its oracle. Collect layered evidence, preserve initial runs, bound retries, and separate BLOCKED and INCONCLUSIVE from FAIL.

Infrastructure and product are tightly intertwined: out-of-scope infrastructure failures can invalidate a test, yet how the product handles, degrades under, and recovers from outages is also a testable quality attribute. When scope, conditions, and expectations are explicit, teams classify incidents accurately, reproduce in a controlled way, and improve both the environment and the product.
