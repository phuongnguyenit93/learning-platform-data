# Testing and Verification

## How Pre-Deployment Testing and Post-Deployment Verification Differ

Both pre-deployment testing and post-deployment verification help reduce release risk, but they answer two different questions. Pre-deployment testing verifies whether the artifact and changes meet requirements under controlled conditions. Post-deployment verification verifies whether the version placed into the target environment actually works properly with that environment's configuration, data, dependencies, network, and traffic.

A green test suite does not prove production is healthy. Conversely, a successful production smoke test does not prove every edge case, high load, security vulnerability, or data bug has been tested. The two activities complement each other and must be placed at different points in the release lifecycle.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, testing and verification act as gates connecting build, deployment, rollout, and release. Each gate needs an objective, scope, evidence, and action when the result fails.

### 1. Two Different Questions

**Pre-deployment testing** takes place before the artifact is placed into the target environment. It typically runs against source code, packages/container images, CI environments, integration environments, or staging.

Key questions:

- Does the code compile and package cleanly?
- Is the logic correct for requirements and edge cases?
- Are services compatible across APIs, messages, and schemas?
- Does the artifact meet security and quality standards?
- Do performance, fault tolerance, and migrations meet requirements under test conditions?
- Is the built artifact the exact artifact that will be promoted to production?

**Post-deployment verification** takes place after the artifact has been installed into the target environment. It inspects the actual state of the workload and the results when the application connects to that environment's configuration, secrets, network, databases, dependent services, and traffic.

Key questions:

- Are the right artifact and configuration running?
- Have instances started and become ready to receive requests?
- Are DNS, network, identity, secrets, and dependencies working?
- Does a representative business flow complete properly?
- Are error rate, latency, saturation, and business metrics within guardrails?
- Does the new version impact stable instances or shared dependencies?

| Aspect | Pre-deployment testing | Post-deployment verification |
|---|---|---|
| Timing | Before changes are placed into the target environment | After the workload has been deployed |
| Target | Code, artifact, sample config, integrations in test/staging | Workload, actual config, endpoints, dependencies, and real traffic |
| Objective | Detect defects before causing production impact | Detect defects that only appear in the target environment |
| Data | Fixtures, synthetic data, sanitized data, or simulated environments | Real data and state; only use controlled test transactions |
| Impact | Usually limited to CI/test/staging | Can affect users and production systems |
| Evidence | Test reports, scans, benchmarks, contract results | Health, smoke/synthetic results, telemetry, business outcomes |
| Action on failure | Block artifact/release before deployment | Pause rollout, shift traffic, rollback, or investigate |

### 2. Why They Cannot Replace Each Other

Pre-deployment testing can verify that an application properly handles a simulated dataset and environment, but it cannot guarantee that production has identical DNS, IAM permissions, secrets, quotas, certificates, network routes, or dependencies. Differences in configuration, real data, load, and dependent service versions may only surface after deployment.

Post-deployment verification can confirm that certain real flows work, but running all tests in production is both costly and dangerous. Tests may write/delete data, send notifications, create payments, warm caches, or place load on dependencies. A small set of smoke tests does not replace unit, integration, security, performance, and migration tests.

For example, an integration test in CI confirms `orders-api` calls the database using a test schema. After deploying to production, the application can still fail because a secret reference points to the wrong target, the database pool lacks sufficient connections, or a network policy blocks the hostname. Conversely, a production health endpoint returning 200 does not prove shipping fee calculations handle every order type properly.

Therefore, pre-deployment checks are needed to reduce the probability of releasing defects, and post-deployment verification is needed to confirm the real system operates as expected.

### 3. What Layers Does Pre-Deployment Testing Include?

An appropriate test suite typically combines multiple layers. Layers closer to unit logic run faster and are easier to isolate; layers closer to production behavior consume more resources and are harder to diagnose.

| Testing layer | Scope | Examples |
|---|---|---|
| Static checks | Code and configuration without running the application | Lint, type check, static analysis, policy validation |
| Unit test | Small functions or modules | Fee calculation, input validation, state transitions |
| Component test | A single component with mocked or local dependencies | Repository adapter, worker handler |
| Integration test | Connections between real or near-real components | API with database, service with broker |
| Contract test | Agreement between provider and consumer | API schema, event/message schema |
| End-to-end test | A business flow across multiple components | Create order, pay, confirm order |
| Performance test | Response time and resources under load | Load, stress, soak, and capacity tests |
| Resilience test | Behavior when dependencies or instances fail | Timeout, retry, failover, restart |
| Security test | Vulnerabilities and security behavior | Dependency scan, SAST, DAST, authorization tests |
| Migration test | Schema compatibility and data conversion | Expand/contract, backfill, rollback compatibility |

Every repository does not need to run every type of test on every commit. Select based on risk and change: small logic fixes may only need unit and component tests; API changes need contract tests; schema changes need migration and compatibility tests; concurrency or caching changes may need performance/resilience tests.

### 4. Artifacts Must Be Tested and Promoted Consistently

A pipeline might run tests on source code and then rebuild the artifact during deployment. If the subsequent build uses different dependencies, base images, or parameters, the production artifact may not be the artifact that was tested.

To ensure consistency:

1. Build the artifact from an identified source revision.
2. Attach an immutable identifier such as an image digest or package checksum.
3. Run the required checks on that exact artifact.
4. Store test reports, scan results, provenance, and the digest.
5. Promote the same artifact through staging and production; do not rebuild solely to change environments.
6. Verify the target environment is running the exact approved digest.

Tags such as `latest` or mutable tags are insufficient to prove immutable contents. A digest identifies the exact image. If a repackaging or re-signing step exists, record the relationship between the before/after artifacts and verify the final contents.

### 5. Testing Configuration and Environment Differences

An application may be correct while its configuration is wrong. Pre-deployment testing must validate configuration against schemas and policies:

- Do required keys exist?
- Are values of the correct type and within allowed ranges?
- Are ports, hostnames, protocols, and routes consistent?
- Are resource requests/limits reasonable?
- Do health probes point to the right endpoints?
- Do config references and secret references exist in the target environment?
- Do feature flags or rollout policies have the right scope?
- Are there no plaintext secrets in manifests, logs, or artifacts?

Some values can only be fully checked in the target environment, such as actual secret read permissions or DNS resolution from the Pod's network namespace. In those cases, preflight must check capabilities and access permissions using an identity equivalent to the workload, while post-deployment verification confirms the application can actually use them.

Do not assume staging is identical to production merely because they share the same manifests. They may differ in replica counts, quotas, data, network segmentation, IAM, TLS, service versions, or traffic profiles. Document intentional differences and test the remaining risks.

### 6. Integration Tests and Contract Tests

Integration tests check how components interact with one another. For example, `orders-api` writes an order to PostgreSQL and publishes an event to a broker. Tests must verify transactions, timeouts, connection errors, retries, and final outcomes.

Contract tests focus on the agreement between consumer and provider. They help detect API or message schema changes that could break another service version, even when the new service's own tests pass.

In environments where multiple versions run concurrently, contract tests should cover all combinations still supported:

- Old consumer with new provider.
- New consumer with old provider if rollout may occur in that order.
- Messages produced by an old producer and processed by a new consumer.
- Messages produced by a new producer and processed by an old consumer during the compatibility window.

Contract tests do not prove the entire production system works, but they help catch incompatibilities early before rollout.

### 7. Testing Schemas and Migrations Before Deployment

Database changes must be tested independently from application logic:

- Migrations run cleanly on a representative schema.
- Migrations execute in the correct order and are not applied twice.
- Locks, execution duration, storage usage, and replication lag stay within expected limits.
- Backfills support checkpoints and safe re-execution.
- Both old and new data are handled by the application during the transition period.
- The old version continues to function after the expand step.
- New constraints do not reject existing data or valid writes.
- Suitable rollback/roll-forward and backup/restore plans exist.

For large tables, testing on a small database can underestimate duration and lock impact. Use a dataset close to production size/distribution or run a separate benchmark. Do not execute destructive migrations on real data just to test rollback capability.

Post-deployment verification still needs to check schema version, migration state, and real data after the migration runs. Passing migration tests in CI does not prove every production record has been backfilled accurately.

### 8. Performance, Load, and Resilience Testing

Performance tests help find limits before release:

- **Load test:** tests the system at expected load levels.
- **Stress test:** increases load beyond normal levels to find saturation points and behavior under overload.
- **Spike test:** increases/decreases load abruptly to observe adaptability.
- **Soak test:** sustains load over a long duration to detect memory leaks, connection leaks, or gradual degradation.
- **Capacity test:** determines the capacity and resources required for load targets.

Resilience tests check behavior when a component fails: slow database, disconnected broker, restarted Pod, DNS failure, or an unavailable zone. The goal is to confirm timeouts, retries, circuit breakers, queues, and failover do not amplify the incident.

Benchmark results depend on environment, dataset, request mix, cache warm-up, and resources. Do not compare two versions using runs conducted under different conditions. Save baselines, test configurations, artifact digests, and latency distributions so results are reproducible.

### 9. Pre-Deployment Security Testing

Security testing should be placed in the pipeline at appropriate points:

- SAST and static analysis on source code.
- Dependency/container scans.
- Secret scanning on repositories and artifacts.
- IaC/manifest policy scans.
- DAST or API security tests in appropriate environments.
- Authentication and authorization tests.
- Checks on TLS configuration, certificates, headers, and network policies.
- Checks on provenance, signatures, and artifact integrity.

Scan results must be evaluated by severity, exploitability, exposure, and organizational policy. Any finding accepted as an exception needs an owner, rationale, scope, mitigations, and review expiration date.

Post-deployment verification complements this by verifying actual configuration and permissions: the workload uses the right identity, endpoints are not accidentally public, secret references are valid, and network policies are enforced. Do not perform DAST or security probes that generate load/side effects in production without proper scope and authorization.

### 10. What Is the Role of Staging and Test Environments?

Staging is a production-like environment for checking integrations, configurations, rollouts, and business flows before release. It is useful, though not a perfect replica of production.

Staging should reflect key attributes:

- Versions of runtime, orchestrator, and dependent services.
- Manifests, network policies, identity, and secret provisioning mechanisms.
- Schema and migration sequences.
- TLS, DNS, and routing configurations.
- Observability stack and health checks.
- Rollout, autoscaling, and rollback mechanisms.

Differences such as real data, load scale, quotas, regions, or production permissions might not be replicated. Document risks that cannot be fully tested in staging and compensate with safe preflight checks or post-deployment verification.

### 11. What Layers Does Post-Deployment Verification Include?

After deployment, do not look solely at job status. Check from the workload up to user outcomes:

1. **Deployment state:** right artifact digest, config version, replica count, and rollout revision.
2. **Startup:** process starts, loads configuration, and completes initialization.
3. **Readiness:** instances are genuinely able to receive requests.
4. **Connectivity:** DNS, network, TLS, identity, secrets, and dependencies are reachable.
5. **Smoke test:** basic flows work on the new endpoint.
6. **Synthetic transaction:** a controlled simulated transaction traverses critical components.
7. **Telemetry:** metrics, logs, and traces emit data tagged with the release.
8. **Business verification:** business outcomes and data are correct.
9. **Traffic/rollout:** actual routing ratios match the plan and no unexpected old backends remain.
10. **Stability window:** the system maintains SLOs/guardrails across the observation window.

These layers can be executed in multiple rounds. Before shifting traffic, startup, readiness, and smoke tests can run via an internal route. After shifting a portion of traffic, metrics and business outcomes must be observed before increasing further.

### 12. Deployment Success Does Not Mean Release Success

A tool may report deployment success once resources have been updated. However, the application might not be Ready yet, routes might not have shifted, requests might fail, or business logic might return wrong results.

Distinguish the states:

- **Apply success:** the target system accepted the configuration/workload change.
- **Deployment success:** new instances have been created and met deployment conditions.
- **Traffic success:** routing shifted to the right endpoints as planned.
- **Release success:** users and business flows receive proper behavior, and guardrails pass.

Pipelines should use distinct states or equivalent gates. Do not mark a release complete simply because the apply command exited with code 0.

### 13. Health Checks, Smoke Tests, and Synthetic Transactions

These three check types are frequently confused:

**Health checks** provide status signals of an instance or application. A startup probe confirms initialization completed; liveness confirms the process is making progress; readiness indicates it can receive new traffic. Health checks are typically lightweight, run frequently, and should not execute heavy business transactions.

**Smoke tests** are a short set of checks confirming essential functions after deployment. For example: main endpoints return valid responses, authentication works, the service reads configuration, and a basic API performs properly.

**Synthetic transactions** simulate a user journey or business transaction across multiple components. For instance, creating a test order, confirming its status, and checking that an event is emitted. They provide deeper evidence than smoke tests but may cause side effects, requiring dedicated data, accounts, and cleanup.

| Check | Scope | Frequency | Side effects |
|---|---|---|---|
| Health probe | Instance/process state | Frequent | Should be very low |
| Smoke test | Basic functions | After deploy and as needed | Possible; must be bounded |
| Synthetic transaction | Multi-component business flow | After deploy or periodic | May create data/transactions |

Do not use the readiness endpoint to execute a payment transaction or check unnecessary dependencies. Health probes should reflect serving capability per the defined contract; smoke/synthetic tests handle deeper behavior verification.

### 14. Designing Safe Smoke Tests in Production

Production smoke tests must be small, deterministic, and repeatable without causing unintended impact.

Principles:

- Prefer read-only endpoints or flows whenever possible.
- Use dedicated test accounts and test data.
- Tag requests with a correlation ID or test identity.
- If data must be created, use a test namespace/tenant and explicit cleanup.
- Do not send external emails, SMS, payments, or webhooks unless isolated.
- Use timeouts and cap the number of runs.
- Do not include secrets or personal data in test reports.
- Verify responses and expected side effects, not just status codes.
- Ensure synthetic data is not mistaken for real transactions in reporting.

A smoke test returning HTTP 200 whose response contains wrong data must still count as a failure. Checks must verify content or minimal invariants suited to the objective.

### 15. Verifying Actual Configuration, Identity, and Dependencies

After deployment, verify the application actually uses the right configuration:

- Config version or checksum matches the release.
- Secret references resolve and the workload receives the expected version.
- Workload identity has the right subject/audience and least-privilege permissions.
- Database connections use the right endpoint, TLS, and credentials.
- DNS resolves from the workload's network context.
- Service-to-service authentication and authorization work.
- Certificates are unexpired and the trust chain is valid.
- Resource limits, quotas, and autoscaling do not cause abnormal throttling.

Do not log secret values to prove they were loaded. Verify secret versions, references, connection states, or a safe fingerprint provided by the management system.

Dependency health must be interpreted according to criticality. If an optional service is unavailable while core functions still operate, the application can report degraded rather than not-ready. This rule must align with the service contract.

### 16. Observing Post-Deployment Metrics

Post-deployment metrics need a release/version dimension to compare the new version against the baseline:

| Group | Suggested metrics | Purpose |
|---|---|---|
| Availability | Request success, 5xx, timeouts, resets | Detect serving errors |
| Latency | p50, p95, p99 per route | Detect slowdowns, especially in the tail |
| Saturation | CPU, memory, queues, worker pools, connection pools | Detect saturation |
| Dependency | Database errors, broker lag, cache misses, upstream latency | Detect cascading impacts |
| Runtime | Restarts, OOMs, throttling, GC pauses | Detect process/resource errors |
| Business | Order success, payment success, task completion, data mismatches | Verify business behavior |
| Rollout | Ready replicas, traffic share, version distribution | Confirm actual rollout state |

Compare by route, region, replica, tenant/cohort, and release as needed. Service-wide aggregated metrics can hide a small group of failing users or an overloaded replica.

For latency, use proper histograms and percentiles. Do not average per-replica p95 values to derive service-wide p95; aggregate observations/histograms properly. Also consider request mix to avoid misattributing workload differences to a version defect.

### 17. Logs and Traces in Post-Deployment Verification

Metrics show trends; logs and traces help pinpoint root causes.

Release verification should be able to correlate:

- Release ID and artifact digest.
- Service, environment, region, and replica.
- Route/operation and status.
- Correlation ID or trace ID.
- Dependency spans and upstream errors.
- Non-sensitive config version or migration version.
- Timestamps for rollout start, traffic shift, and error onset.

Do not log tokens, passwords, authentication cookies, or sensitive payloads. When running smoke/synthetic tests, attach a test identity to distinguish test requests from user traffic and avoid skewing business metrics.

### 18. Progressive Rollout: Verify Before Every Traffic Increase

With controlled canary or rolling rollouts, post-deployment verification must run in stages:

1. Deploy the canary without receiving production traffic yet.
2. Verify artifact, startup, readiness, and configuration.
3. Run smoke tests through a test route.
4. Shift a small percentage of traffic.
5. Observe health, error rate, latency, saturation, and business metrics.
6. Wait for sufficient duration and sample size.
7. Promote to the next percentage when guardrails pass.
8. Pause or abort upon critical errors, missing data, or threshold breaches.
9. After reaching 100%, continue monitoring during the stability window.

Replica share does not necessarily equal traffic share. Measure actual traffic per version. If a canary has only one replica, it can saturate even at a small traffic percentage; monitor capacity and distribution across zones.

### 19. PASS, FAIL, and UNKNOWN Decisions

Verification results need clear semantics:

| Status | Meaning | Action |
|---|---|---|
| PASS | Required conditions have evidence and succeed | Allow advancing to the next stage |
| FAIL | A required check fails or a critical error is confirmed | Stop increasing traffic, investigate, rollback/roll-forward per plan |
| UNKNOWN/HOLD | Missing telemetry, insufficient samples, or status undetermined | Hold rollout steady, gather more evidence |
| WAIVED | Exception approved by an authorized person per policy | Continue only within the documented scope and expiration |

Missing data does not mean no errors. If a metric collector stops working, smoke tests are unreachable, or release labels are missing, the result must be UNKNOWN/HOLD instead of PASS.

A correctness, authorization, or data corruption error may be enough to abort even when total HTTP error rate is low. Conversely, a brief CPU spike alert may warrant investigation before rolling back. Actions must be driven by severity, guardrails, and runbooks, not solely dashboard colors.

### 20. Handling Post-Deployment Verification Failures

When a post-deployment check fails:

1. Stop automatically increasing traffic or advancing the rollout.
2. Identify scope: release, region, replica, route, tenant, and dependency.
3. Check actual artifact digest, config version, and rollout status.
4. Correlate error onset with configuration changes, migrations, and traffic shifts.
5. Determine whether the error impacts users, data, or shared dependencies.
6. Choose an action: hold to investigate, shift traffic back to stable, rollback artifact, or roll-forward.
7. Handle side effects and data generated while the new version received traffic.
8. Re-run controlled checks after remediation.
9. Record evidence, decisions, and accountable owners.

Rolling back an application does not automatically revert schemas or written transactions. If the new version wrote data in a new format, verify whether the old version can read it or whether a compensating migration is needed. For data corruption, prioritize stopping further divergence before deciding on recovery.

### 21. Example: Testing and Verifying an orders-api Release

Suppose `orders-api 6.1.0` changes fee calculation logic and adds a field to the response.

**Pre-deployment**

1. Unit tests check fee tiers, free shipping, and boundary values.
2. Component/integration tests verify database queries and dependent APIs.
3. Contract tests verify old consumers can handle the new response.
4. Migration tests confirm the schema is expanded and the previous version still works.
5. Security scans check dependencies, images, and secrets.
6. Performance tests compare latency and database pool usage under a representative request mix.
7. The artifact is pinned by digest and test reports are bound to that digest.

**Post-deployment**

1. Verify production is running the exact `6.1.0` digest.
2. Wait for startup/readiness and verify secret/config versions.
3. Smoke test the order lookup endpoint and create a test order in a test tenant.
4. Verify database writes, event publication, and response fields.
5. Shift 5% canary traffic and measure error rate, p95, database pool wait, and order success.
6. Verify calculated fees against business invariants, not just HTTP status.
7. If sample size is sufficient and guardrails pass, increase traffic percentage per plan.
8. After reaching 100%, monitor the stability window and confirm no consumer errors.

If the canary returns 200 but a subset of orders has incorrect fees, post-deployment verification must FAIL. Shifting traffic back to the previous version stops new errors, though the team must still review orders already created and perform business adjustments if necessary.

### 22. Common Misconceptions

**Assuming green tests mean production will work.** Tests cannot cover every actual configuration, dataset, permission, and dependency. Post-deployment verification is required.

**Assuming production smoke tests replace unit/integration tests.** Smoke tests only check a short set of flows. Logic bugs and edge cases must be caught before deployment.

**Checking only HTTP status.** A 2xx response can contain wrong results or unintended side effects. Check contents and business invariants.

**Treating readiness as business testing.** Readiness only reflects request-receiving capability per the health contract; it does not prove every business flow is correct.

**Looking only at deployment job status.** Apply success does not prove traffic has shifted or the release meets SLOs. Check actual state and user impact.

**Assuming staging matches production.** Scale, data, quotas, IAM, networking, and traffic can differ. Document remaining risks and verify after deployment.

**Promoting when telemetry is missing.** UNKNOWN is not PASS. Keep the rollout in HOLD until sufficient evidence is available.

**Not distinguishing test traffic from real traffic.** Synthetic transactions can skew business metrics unless tagged and filtered properly.

**Rolling back immediately on a noisy metric.** A single alert may not indicate a release failure. Combine severity, multiple signals, and runbooks; critical data/security errors require immediate response.

### 23. Pre-Deployment and Post-Deployment Checklist

**Pre-deployment**

- [ ] Artifact is identified by digest/checksum and matches the tested build.
- [ ] Appropriate unit, component, integration, and contract tests passed.
- [ ] Migration/schema compatibility has been checked.
- [ ] Security, dependency, secret, and manifest policy checks passed.
- [ ] Performance/resilience tests were run when changes carry corresponding risks.
- [ ] Configuration, identity, secret references, and dependencies were verified.
- [ ] Test data contains no unauthorized sensitive production data.
- [ ] Test reports and release evidence are attached to the artifact.

**Post-deployment**

- [ ] Target environment is running the right artifact digest and config version.
- [ ] Startup and readiness pass; no abnormal restart loops.
- [ ] DNS, network, TLS, identity, secrets, and dependencies operate properly.
- [ ] Smoke tests check responses and basic behavior.
- [ ] Synthetic transactions are controlled and side effects are managed.
- [ ] Metrics/logs/traces carry release labels and complete data.
- [ ] Error rate, latency, saturation, and business metrics are within guardrails.
- [ ] Actual traffic share matches plan; stable/canary are differentiated.
- [ ] Sufficient samples and observation windows precede each promotion.
- [ ] Clear pause/abort/rollback actions exist when verification fails.
- [ ] Data and side effects generated during rollout have been reviewed.
- [ ] Stability window after 100% traffic passed before closing the release.

### Conclusion

Pre-deployment testing verifies code, artifacts, contracts, configurations, and risks in a controlled environment; post-deployment verification verifies the real workload, actual configuration, dependencies, traffic, and business outcomes in the target environment. One activity does not replace the other. Bind test reports to immutable artifacts, use staging to narrow differences, verify from readiness through smoke/synthetic transactions and telemetry after deployment, and promote only with sufficient evidence. When missing-data states are held as UNKNOWN/HOLD and procedures exist for verification failures, teams can catch production defects early and limit release blast radius.
