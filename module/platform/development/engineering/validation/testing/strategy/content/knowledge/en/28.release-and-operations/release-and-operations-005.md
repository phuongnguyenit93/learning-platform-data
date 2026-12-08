# Selecting Post-Deployment Smoke Tests and Operational Readiness Checks

## 1. Objectives and Concepts

After a version is deployed, the development team needs rapid confirmation that the service has started, can accept traffic, and still executes its most critical flows. A post-deployment smoke test is a small, representative set of checks run immediately after release to catch severe failures such as an application failing to start, misconfiguration, inability to reach the database, or users being unable to complete core tasks.

Smoke tests answer the question: **does the newly deployed version work well enough to keep serving and move into the monitoring phase?** They do not prove all functionality is correct and do not replace regression testing, performance testing, security testing, or acceptance testing.

An operational readiness check has a broader scope than a functional test. It verifies that the service meets conditions for safe operation: configurations and dependencies are accurate, observability is working, and alerts, incident response processes, backups, and recovery plans are ready. The two activities complement each other:

- Smoke tests confirm critical behaviors execute properly on the newly released version.
- Readiness checks confirm the operations team can observe, support, and recover the service when incidents occur.

A `/health` endpoint returning HTTP 200 reveals only part of technical status. It does not prove users can log in, data is written accurately, or dependent services are processing requests. Therefore, combine infrastructure checks with a handful of high-value live flows.

## 2. Selecting Smoke Tests Based on Change Impact

Never run the exact same smoke test set for every release. The test set must reflect impacted system areas, functional criticality, and consequences if defects reach users.

Before selecting checks, review the release's change scope and determine:

1. Which components changed: application code, libraries, configuration, environment variables, feature flags, data schemas, infrastructure, or external connections.
2. Which components depend on the changed area: APIs, databases, queues, caches, authentication services, or third-party providers.
3. Which business flows could be affected and which carry severe consequences if halted.
4. Which signals reliably detect failure: response codes, created data, processing state, logs, metrics, or traces.

For instance, a database connection configuration change requires verifying startup, read queries, and a safe write operation. A pricing rule change requires checking the price calculation flow and persisted results. A UI change with minimal backend impact may need page-load, login, and primary browser interaction smoke tests.

An impact table can be built before selecting tests:

| Change | Risks to Verify | Appropriate Smoke Tests |
|---|---|---|
| Configuration or secrets | Service fails to start or cannot reach dependencies | Check process state, readiness, and dependency connectivity |
| API or business logic | API contract changed or core flow returns wrong results | Call representative APIs and verify status code, structure, and output |
| Schema or data migration | Read/write failures, legacy data incompatibility | Check read queries and reversible write operations |
| Queues or background processing | Events not received or not processed | Send a safe test event and verify completion state |
| User interface | Broken pages or unusable core actions | Open page, log in with test account, and execute core flow |
| Infrastructure or routing | Service unreachable or traffic misrouted | Verify DNS/routes, TLS, and endpoints via real access paths |

## 3. Principles for Choosing a Small Yet High-Value Test Set

A useful smoke test should meet these principles:

- **Risk-prioritized:** pick flows with high criticality and high likelihood of impact from the change. Never pick tests merely because they are easy to run.
- **Representative of real behavior:** test through the same APIs, UI, or paths used by users or integrated systems.
- **Fast and stable:** short execution time, repeatable outcomes, and low reliance on random data.
- **Environment-safe:** never create real transactions, send real notifications, delete shared data, or generate heavy load without controls.
- **Diagnosable:** on failure, make clear which step failed, what was expected, and where to find logs/metrics.
- **Reasonably independent:** one failed check should not corrupt data and cause cascading failures in subsequent checks.

Do not stuff the entire regression suite into the smoke suite. Pick the smallest number of checks that still cover the release's critical risks. If the smoke suite grows too long, vital signals arrive late and teams may ignore results.

### 3.1. Check Layers to Consider

**Deployment and Process Layer**

- Release matches expected version or image.
- Instances/pods have started and reached ready state.
- No restart loops, config errors, or missing secrets.
- Readiness endpoint accurately reflects capacity to accept requests.

**Access and Communication Layer**

- Domains, routing, TLS, and access ports work.
- Valid users or clients can authenticate.
- Key APIs return expected status codes and data structures per contract.
- Basic access control checks ensure deployment did not overexpose resources.

**Core Business Layer**

- Execute a representative end-to-end journey, such as creating and looking up a test record.
- Verify business outcomes, not just HTTP 200.
- For asynchronous steps, check final state or confirm event consumption.

**Data and Integration Layer**

- Able to read required data and write test data within safe bounds.
- Connectivity to queues, caches, or critical dependent services.
- Compatibility between application version and post-migration data structure.
- Errors from dependencies are logged and handled as designed.

Not every service requires every layer on every release. Pick layers fitting the architecture and actual changes.

## 4. Distinguishing Health, Readiness, and Smoke Tests

These check types often appear together yet serve different purposes:

| Check | Core Question | Example |
|---|---|---|
| Liveness/health | Is the process alive and unhung? | Liveness endpoint responds; process is not deadlocked |
| Readiness | Is the instance eligible to receive traffic? | Config loaded, essential connections ready, instance allowed in load balancer |
| Smoke test | Does critical service behavior work post-deployment? | Login, key API call, create then read back a test record |
| Operational readiness | Can operations monitor and handle incidents? | Dashboards, alerts, runbooks, access permissions, and rollback ready |

Do not turn liveness into a deep check against every external service. A brief dependency slowdown could trigger continuous restarts across all instances. Instead, clearly separate process liveness conditions from traffic readiness conditions, and use smoke tests to check user flows at the right level.

## 5. Operational Readiness Checks

Readiness checks should be prepared prior to release and re-evaluated whenever significant changes occur to architecture, data, or operations. The questions below help determine whether the team can release and support the new version.

| Item | Criteria to Confirm | Appropriate Evidence |
|---|---|---|
| Artifact and config | Right version, right environment, configs/secrets loaded | Version ID, deployment manifest, config check results |
| Dependencies | Essential services reachable with suitable timeouts/retries | Readiness, connection logs, safe integration checks |
| Data | Migrations completed; read/write compatibility and recovery plan exist | Migration status, query checks, backups per policy |
| Observability | Metrics, logs, and traces sufficient to recognize failures | Dashboards, sample log queries, traces of critical flows |
| Alerting | Alerts have thresholds, recipients, and handling guides | Alert configs, on-call channels, alert test results |
| Incident response | Assigned owners and up-to-date runbooks | On-call schedule, runbooks, escalation contacts |
| Recovery | Proven rollback or mitigation measures available | Prior version available, rollback procedure, data plan |
| Operational safety | Smoke tests use safe data and accounts | Test accounts, synthetic data, cleanup mechanisms |
| Capacity | Resources and limits fit expected traffic | CPU, memory, connection, queue, and service limit metrics |

Any unready item needs an owner, impact severity, and explicit decision. Acceptable gaps must be logged with mitigations and remediation deadlines. Essential conditions—such as lacking a recovery plan for an incompatible migration or inability to observe severe failures—usually must block release under organizational policy.

## 6. Post-Deployment Execution Process

A practical sequence can consist of the following steps:

1. **Record pre-release state.** Save version ID, timestamp, changed configs, instance count, and baseline metrics such as error rate, latency, traffic, and queue depth.
2. **Deploy using chosen strategy.** Use rolling, canary, or blue-green. Verify the orchestrator deployed the exact artifact and new instances reached required state.
3. **Check platform basics.** Verify liveness, readiness, routing, TLS, configuration, and essential connections.
4. **Run the smoke suite.** Run checks selected for the change scope using safe test accounts and data. Record timestamps, identifying inputs, and per-step results.
5. **Reconcile operational signals.** Inspect error rates, latency, error logs, traces, CPU/memory, and queues. Compare against baselines and defined thresholds.
6. **Make a decision.** Continue rollout, pause, reduce traffic, or roll back based on release criteria.
7. **Monitor post-decision.** Maintain observation over a window suited to risk level and traffic patterns; confirm no gradual error growth after smoke tests conclude.

Smoke tests should run over access paths matching real users or integrated systems. Calling an internal instance directly can miss failures in DNS, gateways, load balancers, certificates, or routing.

### 6.1. Example Check Sequence

Suppose an order management service just changed how order totals are calculated. A smoke test set might run as follows:

1. Confirm the new version is deployed and instances pass readiness.
2. Authenticate using a test account with appropriate permissions.
3. Submit an order preview request with known synthetic data.
4. Compare total amount, taxes, and fees against expected results from the test dataset.
5. If the environment supports it, create a test order without triggering real payments or external side effects; read back the order to verify persisted data.
6. Inspect logs and metrics for the request to confirm no unexpected errors or threshold-breaching latency.

If safe test transactions cannot run in production, use read-only checks or an approved test mechanism. Never use real cards, ship real goods, or trigger customer notifications merely to prove a smoke test succeeded.

## 7. Pass, Fail, and Release Decision Criteria

Criteria must be agreed upon before execution. Never invent one universal threshold for all systems; rely on SLOs, service contracts, baselines, and product release policies.

A typical criteria set includes:

- All mandatory checks for critical business flows pass.
- Error rates and latency stay within defined thresholds over the observation window.
- No new severe errors appear in logs or traces.
- Essential dependencies and queues operate within allowed bounds.
- No signs of data loss, corrupt writes, or access control violations.
- Dashboards and alerts continue receiving data post-release.

Results can be classified as:

| Result | Condition | Action |
|---|---|---|
| Pass | All mandatory gates pass; operational signals within thresholds | Proceed with rollout or transition to post-release monitoring |
| Conditional Pass | Only minor known issues remain, with mitigations and owners | Proceed only if policy permits and decision is documented |
| Fail | Critical smoke test fails, errors spike abnormally, or data/safety risk exists | Halt rollout, reduce traffic, or roll back per runbook |
| Insufficient Evidence | Check unable to run, metrics/logs missing, or inconclusive results | Hold release in paused state until evidence is obtained |

A failed check does not always mean immediate rollback. First, determine whether the failure stems from the new application, test environment, test data, or external dependencies. However, if user or data impact risk exists, trigger agreed stop/recovery mechanisms rather than continuing rollout while investigating.

With canary, compare new instances against the stable group and raise traffic percentages only when gates pass. With blue-green, test the green environment before switching primary traffic. With rolling deployments, verify each batch of instances and watch compatibility among coexisting versions.

## 8. Automation and Evidence Retention

Integrate stable smoke tests into the release pipeline to reduce manual work and ensure consistent criteria every run. A high-level pipeline can look like:

~~~text
deploy(version)
wait_until_ready(timeout)
assert_deployed_version(version)
run_required_smoke_tests()
collect_metrics_and_logs(observation_window)
if required_checks_pass and operational_signals_are_healthy:
    continue_rollout()
else:
    pause_rollout()
    notify_on_call_with_failure_evidence()
    follow_rollback_or_mitigation_runbook()
~~~

Each run should store at minimum:

- Version ID, environment, timestamp, and triggering person or pipeline.
- Test list, individual test results, duration, and sanitized failure details.
- Relevant pre- and post-deployment metrics.
- Decision to continue, pause, or roll back along with approver if applicable.

Never log tokens, passwords, secrets, personal data, or sensitive content into smoke test logs. Use traceable test identifiers that do not expose real information. Generated data must follow cleanup rules and avoid skewing business reports.

Automation needs timeouts and retry limits. Infinite retries can mask real failures or delay incident detection. When a check fails, clearly report the failed step, expected result, actual result, and links to corresponding logs/traces.

## 9. Common Mistakes

- **Checking only the health endpoint:** the process is alive while business flows may be broken. Add at least one check representing critical behavior.
- **Running too many tests:** the smoke suite turns into a regression suite and slows release decisions. Retain checks with high risk-detection value.
- **Testing only internally:** misses gateway, DNS, TLS, or routing failures. Test via real access paths where appropriate.
- **Using unstable data:** tests relying on shared data or execution timing easily flake. Prepare synthetic data and clear cleanup methods.
- **Causing real production side effects:** can trigger payments, emails, orders, or irreversible changes. Use read-only operations, dry-run modes, or controlled test accounts.
- **Lacking predefined criteria:** teams interpret results subjectively and make inconsistent decisions. Define gates, thresholds, and decision-makers before release.
- **Stopping observation after smoke tests:** bugs may surface only when traffic increases or background tasks start. Continue monitoring through the chosen observation window.
- **Failing to save evidence:** makes it hard to tell whether failures come from the version, environment, or data. Store traceable results linked to logs, metrics, and traces.

## 10. Checklist for a Release

Before deployment, identify changes, risks, mandatory tests, test data, passing thresholds, owners, and rollback plans. After deployment, verify exact version, readiness, access paths, core flows, and operational signals. Only proceed with rollout when mandatory gates pass or a policy-compliant risk acceptance decision exists. Finally, archive evidence and continue monitoring to catch late-emerging issues.

Smoke test quality is measured by its ability to quickly detect high-impact failures at low cost and test impact. A short, change-linked test set with clear criteria helps teams make consistent release decisions while giving operations confidence that the service is ready and clarity on what to observe.
