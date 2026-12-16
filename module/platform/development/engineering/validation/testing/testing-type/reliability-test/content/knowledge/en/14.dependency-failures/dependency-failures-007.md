# Version or Configuration Changes in Supporting Services

A service often relies on components operated by other teams or external vendors: databases, caches, message brokers, identity providers, partner APIs, client libraries, DNS, proxies, KMS, and storage services. When a dependency changes version or configuration, consumers may continue starting up normally while runtime behavior has changed. An API field changing meaning, an altered default timeout, an untrusted new certificate, a disabled authentication algorithm, or an adjusted quota can all trigger cascading failures.

Reliability testing must treat dependency changes as events capable of altering contracts and failure domains. This lesson explains how to identify changes, scope compatibility, validate configurations, deploy incrementally, inject controlled faults, and prove system recovery against SLIs/SLOs and RTO/RPO. The scope belongs to the reliability testing module: focusing on dependency failures, change behavior, consistency, and post-incident recovery.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish version changes from configuration changes and identify the impacts of each.
- Inventory affected consumers, protocols, data, and features for a dependency.
- Verify compatibility across APIs, schemas, client libraries, authentication, TLS, timeouts, retries, and quotas.
- Design pre- and post-upgrade tests, including contract tests and running old/new versions side by side.
- Detect misconfigurations, inconsistent configurations across instances, and bugs caused by changed defaults.
- Execute canaries or phased rollouts with clear stop, rollback, and roll-forward criteria.
- Measure impacts on SLIs/SLOs, data correctness, and recovery evidence against RTO/RPO.

## 1. Why Can Dependency Changes Cause Incidents?

A dependency can change without requiring consumer code modifications. For instance, a vendor updates an API, a database gets upgraded, a proxy alters cipher suites, a service mesh changes retry policies, or quota settings are adjusted. Consumers keep calling the same hostname and endpoint, yet results, response times, or error handling have shifted.

Common changes:

| Change Type | Example | Potential Risks |
|---|---|---|
| Service version | Upgrading provider API from v2 to v3 | Endpoints, schemas, status codes, or semantics change |
| Database version | Major/minor upgrade, driver or engine change | Query plans, transactions, locking, data types, or replication change |
| Client library version | Upgrading HTTP SDK, database driver, or broker client | Default timeouts, retries, pooling, serialization change |
| Protocol and security | Changing TLS, ciphers, certificate chains, or token formats | Handshake failures, auth failures, or rejected connections |
| Runtime configuration | Changing endpoints, timeouts, pool sizes, quotas, or feature flags | Inconsistent instance behavior, overload, or cascading timeouts |
| Data configuration | Changing schemas, retention, partitions, or consistency modes | Inability to read old data, expired messages, or stale reads |
| Infrastructure and routing | Changing DNS, proxies, service meshes, load balancers | Traffic routed to wrong region, higher latency, or lost failover paths |

Small changes can cause widespread impact when a dependency sits on the path of multiple features. A slower API provider can fill consumer connection pools; repeated consumer retries can overload the provider further; other services sharing pools or quotas suffer too. Analyze the entire dependency path rather than inspecting only the upgraded component.

## 2. Profiling a Dependency Change

Before testing, capture before-and-after state. This profile helps reproduce results and distinguish bugs caused by versions, configurations, data, or environments.

### 2.1. Information to Collect

- Dependency name, owner, environment, region, and logical endpoints.
- Current version and target version; image digests or artifact IDs if applicable.
- Current and planned configurations, including default values.
- APIs/schemas/protocols in use and associated consumers.
- Dependent business features, criticality, and corresponding SLOs.
- Change timing, rollout method, upgrade ordering, and coexistence window.
- Rollback feasibility, roll-forward conditions, and irreversible data changes.
- Evidence from release notes, migration guides, contract tests, telemetry, and provider owners.

Never record secrets or credential values in test profiles. For tokens, certificates, or keys, store only IDs/versions and references to a securely managed secret store.

### 2.2. Scoping Consumers

Find every direct and indirect consumer. A dependency may be called by API servers, workers, schedulers, batch jobs, dashboards, operational scripts, and backup/restore workflows. Infrequently executed consumers matter too; for instance, a month-end job may not appear in a typical day's telemetry.

For each consumer, record:

- Operations or capabilities using the dependency.
- Protocols, endpoints, schemas, and access identities.
- Timeouts, retries, connection pools, and concurrency.
- Sent/received data, idempotency, and ordering requirements.
- Behavior when the dependency is slow, failing, or unreachable.
- Fallbacks, queues, caches, or degraded modes.

### 2.3. Reading Release Notes by Risk

Release notes often list many changes irrelevant to your system. Filter by the features and APIs your consumers actually use. Focus on breaking changes, deprecations, changed defaults, security policy updates, resource limits, transaction semantics changes, and retry behavior.

Do not assume semantic versioning guarantees every minor or patch upgrade is risk-free. Version conventions are only signals; actual behavior depends on products, configurations, feature flags, and consumer usage patterns. For external dependencies, verify using contract tests and vendor test environments.

## 3. Version Compatibility and Interface Contracts

### 3.1. APIs and Schemas

Inspect both structure and meaning of requests/responses. A field may keep its name and data type while changing units, value domains, defaults, or rounding rules. New status codes, error codes, or altered callback sequences can also break consumers.

Questions to answer:

- Have endpoints, methods, headers, or authentication flows changed?
- Are new fields required? Were old fields removed or redefined?
- How do old consumers handle new enum values?
- Can responses omit fields previously guaranteed?
- Have error codes and retryability changed?
- Have pagination, sorting, idempotency keys, or consistency guarantees changed?

Where old consumers and new providers coexist, ensure backward compatibility during the transition or enforce guardrails blocking unsupported combinations. For breaking changes, introduce a new API version or migrate in phases: expand provider, upgrade consumers, observe, and only then retire the old contract.

### 3.2. Databases and Drivers

Database upgrades can alter query optimizers, locking, isolation, replication lag, index behavior, or data type handling. Driver upgrades can alter default fetch sizes, connection timeouts, transaction retries, or error mappings.

Testing should cover:

- Critical queries and execution plans on representative datasets.
- Transactions, isolation levels, deadlocks, and lock waits.
- Schema migrations and read/write compatibility with older application versions.
- Replica lag, failover, and read-after-write behavior.
- Pool exhaustion, reconnects, and handling server-closed connections.
- Backups, restores, and format compatibility between old/new tools.

Do not declare an upgrade safe merely because migrations succeeded. Verify data, constraints, transactions, and business flows post-change.

### 3.3. Message Brokers and Event Schemas

Upgrading brokers or clients can alter acknowledgments, consumer group rebalances, ordering, delivery semantics, compression, retention, and TLS. Upgrading event schemas can prevent older consumers from deserializing new messages.

Test old producers against new brokers, new producers against old consumers, and pre-existing queued messages. Verify redelivery causes no duplicate side effects, offsets do not commit before processing completes, and dead-letter queues remain traceable. For incompatible schema changes, use versioned topics/events or upgrade consumers before producers per plan.

### 3.4. Client Libraries and SDKs

An SDK upgrade can change default retries, timeouts, connection pooling, DNS caching, TLS verification, or redirect handling. Review new defaults and compare against production settings. Configure critical behaviors explicitly rather than relying on defaults that shift across versions.

## 4. How Can Configuration Changes Cause Failures?

Configuration shapes runtime behavior. Two instances running the same binary with different timeouts, endpoints, or feature flags can process identical requests differently.

### 4.1. Sensitive Configuration Groups

| Group | Examples | Consequences if Misconfigured |
|---|---|---|
| Endpoints and routing | Hostname, port, region, proxy | Calling wrong environment or unavailable region |
| Timeouts and retries | Connect/read timeout, max attempts, backoff | Long waits, retry storms, or premature aborts |
| Pools and concurrency | Connection pool, worker count, max in-flight | Resource exhaustion or dependency overload |
| Quotas and rate limits | Requests/second, burst, token bucket | Throttling or exceeding vendor caps |
| TLS and certificates | Trust store, ciphers, certificate expiry | Handshake failures or insecure connections |
| Authentication | Audience, issuer, scope, token TTL | Rejected requests or improper authorization |
| Cache and retention | TTL, eviction, queue retention | Stale data or inability to replay |
| Feature flags | Feature toggles, rollout percentage | Fraction of traffic enters unready paths |
| Consistency | Read preference, write concern, quorum | Stale reads or degraded write availability |

### 4.2. Defaults and Inherited Values

Unset options may inherit defaults from the application, SDK, container, service mesh, or vendor. When a component upgrades, defaults can change without any change in config files. Diff **effective configuration** between old and new versions, not just configuration source files.

Document the origin of every setting: code defaults, environment variables, config servers, secret stores, CLI arguments, or environment overrides. Reliability-critical parameters such as timeouts, retries, pool sizes, and consistency modes should have explicit, reviewed, and observable values.

### 4.3. Inconsistent Configuration Across Instances

During rollouts, some instances may pick up new settings while others retain old ones. With hot reloads, changes may take effect mid-request or between workflow steps. When restarts are required, some instances may not have restarted yet.

Verify:

- All instances run the expected config revision.
- Configurations are validated before accepting traffic.
- Config application timestamps are observable and traceable.
- Hot reloads apply atomically across interdependent settings.
- On invalid configs, instances fail readiness or retain the last known valid config per policy.
- Config rollbacks work cleanly without producing unintended hybrid states.

### 4.4. Secret, Token, and Certificate Rotation

Rotation can create windows where producers present new credentials before providers or consumers trust them. For certificates, check trust chains, SANs, expiration, system clocks, and cert reloading. For tokens, check issuer, audience, scope, clock skew, and lifetimes.

A safe rotation typically overlaps old and new credentials during transition: issue new credentials, update trust/consumers, gradually shift traffic, verify, and then revoke old credentials. Exact ordering depends on the auth system. Tests must prove no authentication gaps exist and revoked credentials are rejected.

## 5. Designing Pre-Upgrade Tests

### 5.1. Pre-Change Baseline

Collect metrics while the dependency runs the current version/configuration:

- Availability, request success rates, and error rates per operation.
- p50, p95, p99 latencies and connect/handshake durations.
- Timeouts, retries, circuit breakers, connection pools, and in-flight requests.
- Throughput, queue lag, consumer lag, quota usage, and throttling.
- Transaction success, duplicates, data consistency, and reconciliation mismatches.
- CPU, memory, connections, threads, and network utilization.

Record workload, dataset, measurement window, region, consumer versions, and config revisions. Baselines must cover peak hours, batch jobs, and rare flows if critical.

### 5.2. Building a Compatibility Matrix

A matrix clarifies which combinations require testing during transitions.

| Consumer | Old Dependency | New Dependency | What to Verify |
|---|---|---|---|
| Old consumer | Supported | Supported or intentionally blocked | Does the old consumer understand new responses, schemas, and errors? |
| New consumer | Supported or has fallback | Supported | Does the new consumer work with the old dependency during rollback? |
| Old worker | Supported | Per contract | Can in-flight jobs and queued messages process safely? |
| New worker | Per contract | Supported | Do retries, idempotency, and ordering preserve semantics? |

Mark each cell `supported`, `blocked by design`, or `not applicable`. For blocked cells, enforce deployment controls ensuring those combinations cannot occur in production.

### 5.3. Contract Tests and Integration Testing

Consumer-driven contract tests validate consumer assumptions on requests, responses, and events. Provider verification confirms the new version still satisfies active contracts. Supplement with integration tests for real behaviors like timeouts, auth, transactions, retries, and connection lifecycles.

Fixtures should include old data, new data, omitted fields, boundary values, and error responses. For external dependencies, use sandboxes or simulators closely matching production contracts; document gaps that cannot be simulated, such as real quotas or vendor regional outages.

### 5.4. Validating Effective Configuration

Generate a diff report comparing effective configurations between current and target states. Validate schemas, data types, bounds, required environment variables, secret permissions, certificate chains, and cross-instance consistency. Never embed secret values in reports; record only status, version IDs, and safe fingerprints if needed.

## 6. Phased Change Rollout

### 6.1. Version Pinning and Reproducible Environments

Pin versions or image digests for critical dependencies to ensure reproducible environments and identify exact running artifacts. Avoid floating tags for production dependencies without change controls. Retain lockfiles, SBOMs, or manifests to trace actual library versions.

Pinning does not replace security patching. Maintain scheduled upgrade policies, track vulnerabilities and support lifecycles, and test newer versions before broad rollout.

### 6.2. Canaries and Phased Rollouts

Route a small fraction of consumers or traffic to the new dependency. Monitor SLIs specifically for the canary cohort and compare against baselines/control clusters. Expand scope progressively when criteria hold; halt if significant regressions appear in errors, latency, throttling, or data correctness.

Canaries must exercise critical operations, not only high-volume endpoints. A dependency may handle reads smoothly yet fail write transactions, or work at low traffic yet throttle under load.

### 6.3. Parallel Runs and Shadow Traffic

Where feasible, mirror read requests or test inputs to the new dependency to compare outputs without real business effects. Never shadow side-effecting writes without isolation. Compare responses, latencies, error semantics, and computed results; mask sensitive data and stay within vendor limits.

When running two versions concurrently, explicitly designate the authoritative source. Avoid dual-writes lacking idempotency or reconciliation rules, as they cause duplicate data or diverging state.

### 6.4. Controlled Configuration Changes

Use traceable revisions for configuration and deploy by instance cohorts. Validate prior to activation; track which instances applied each revision. For timeout, retry, pool, or quota adjustments, change one related group at a time and measure before combining changes.

With hot-reloaded configurations, test successful reloads, failed reloads, and process termination mid-update. Effective values must form a coherent set; never mix half of new interdependent keys with half of old keys.

## 7. Fault Injection for Version and Configuration Changes

Fault injection validates system behavior when a new dependency or configuration behaves unexpectedly. Experiments require explicit scope, duration, stop conditions, and recovery steps.

| Scenario | Controlled Fault Injection | What to Verify |
|---|---|---|
| Breaking API change | Test provider drops field or returns new enum | Consumer handles per contract; no silent data loss |
| Slower responses | Inject delay into new provider | Timeouts/deadlines, retry budgets, breakers prevent amplification |
| Changed error semantics | Provider returns new status/error code | Retryable/non-retryable classification remains accurate |
| Changed default timeout | Apply config revision with altered timeout | Effective config detected; p99 and connection hold times stay bounded |
| Unintended retries enabled | Test SDK configured with multiple retries | No retry storms or duplicate side effects |
| Undersized connection pool | Shrink pool in test environment | Queueing and saturation trigger alerts; no infinite hangs |
| Reduced quota | Simulate rate limits/throttling | Backoff, queues, admission control, degraded modes operate properly |
| Untrusted certificate | Use invalid test cert chain | Connections fail closed, alert clearly, never disable TLS verification |
| Changed token claims | Use mismatched test issuer/audience/scope | Requests rejected cleanly; no privilege escalation |
| Missing config key | Omit required config variable | Validation blocks readiness or retains safe config per policy |
| Config drift | Assign differing revisions across instances | Drift detected; rollout halts or converges |
| Provider failover | Make primary endpoint/region unreachable | Failover to backup provider/region, measure RTO, reconcile data |
| Dependency rollback | Revert to prior version after live traffic | Consumers read current data; no lost state or irreversible migrations |
| Mid-request credential rotation | Rotate credentials while requests are in flight | In-flight and new requests authenticate cleanly; old credentials revoke on schedule |

### 7.1. Example: Identity Service Version Upgrade

Suppose an Identity Provider upgrades and renames an access token claim. Old consumers read `tenant`, while the new version emits `tenant_id`.

1. Capture baselines for auth success rate, token validation latency, 401/403 rates, and per-consumer request rates.
2. Obtain sample tokens from current and new provider versions in test environments; verify schemas and semantics.
3. Run contract tests against old and updated consumers. Check missing claims, wrong audiences, expired tokens, and clock skew.
4. Deploy consumers capable of reading both claims in explicit priority order before switching the provider to emit the new claim.
5. Canary a consumer cohort; monitor 401/403s, latency, and token version distributions.
6. Inject invalid tokens and slow down the introspection endpoint; verify fail-closed behavior, timeouts, and circuit breakers.
7. If errors cross thresholds, halt rollout and revert provider/consumers per the compatibility matrix. Never disable signature validation to lower error rates.
8. Once all consumers migrate, retire old claim support per published schedule and verify no legacy tokens/consumers remain.

Pass criteria: old/new consumers operate across the defined compatibility window; invalid tokens are rejected; valid requests suffer no regressions beyond baseline; no over-privileged access occurs; and rollback paths are verified.

### 7.2. Example: Changing SDK Timeouts and Retries

A newer SDK lowers its default timeout from 5 seconds to 2 seconds and automatically retries twice. If the application also performs one retry, total call counts may jump far higher than intended. In a test environment, run a variable-latency provider and count actual requests reaching the provider.

Verify end-to-end deadlines, total retries across layers, write idempotency, connection pools, and provider throttling rates. If the new SDK blocks required retry control, configure overrides explicitly or hold the prior version until a safe path exists. Evaluate actual runtime behavior rather than relying solely on timeout figures written in config files.

## 8. Rollback, Roll-Forward, and Generated Data

Rolling back a dependency is not always straightforward. The new version may have written new schema records, emitted new events, updated caches, or minted tokens unreadable by the old version. New configurations may have altered timeouts and left more requests in undetermined states.

### 8.1. Rollback Conditions

Before rollout, verify:

- Whether the prior version/config remains supported and artifacts exist.
- Whether the new provider writes irreversible data or side effects.
- Whether old consumers can read data and events created by the new version.
- Whether old secrets/certificates remain valid across the rollback window.
- Whether schema migrations are reversible or require roll-forward.
- How queues, caches, tokens, and sessions behave upon rollback.

If rollback is unsafe, define a roll-forward or degraded-mode plan—such as keeping the new provider while disabling a faulty feature flag, routing writes to a queue, or restricting capabilities until a compatible patch deploys.

### 8.2. Requests with Undetermined Outcomes

When timeouts occur, the provider may have committed operations while responses were dropped. Never default to treating timeouts as failures. For writes, use idempotency keys or status queries by correlation ID before resending. Reconcile confirmed, pending, and undetermined transactions.

### 8.3. Restoring Configuration

Archive the pre-change config revision and establish procedures to revert every instance to a valid revision. Post-rollback, confirm instance convergence, recreate connection pools if needed, verify secret/certificate validity, and restore interdependent parameters together.

Do not immediately delete new configurations once some instances have applied them. Retain revision history and application logs to identify which instances ran which values during incidents.

## 9. Measuring SLIs/SLOs During Changes

Aggregate metrics can mask failures restricted to a new version or config revision. Tag telemetry with `dependency_name`, `dependency_version`, `config_revision`, `consumer_version`, `operation`, and `region` where appropriate. Avoid placing tokens, user IDs, or sensitive data into metric labels.

Useful SLIs:

- Request success rate by dependency version and operation.
- p50/p95/p99 latency and connect/handshake durations.
- Timeout, retry, breaker-open, connection-reset, and throttling rates.
- Auth failure counts, certificate errors, and deserialization errors.
- Connection pool utilization, in-flight requests, queue depth, and consumer lag.
- Transaction success rate, duplicate side effects, and reconciliation mismatches.
- Percentage of instances running the target config revision and convergence duration.
- Time to detect, halt rollout, rollback/roll-forward, and recover.

SLOs must reflect business functions and dependency criticality. For example, upgrading an identity service must maintain auth success SLOs; upgrading a broker must prevent message loss and return queue lag within limits. Define measurement windows, populations, exclusions, and baselines before starting.

In canaries, compare the new cohort against the old cohort. Halt rollout if the new cohort breaches its error budget or violates invariants—even if global error rates stay within SLO because most traffic has not shifted yet.

## 10. RTO, RPO, and Recovery Evidence

RTO is the duration from initiating recovery until the service returns to defined operational levels. For dependency changes, measure separately time to detect, halt rollout, shift traffic, restore version/config, re-establish connections, drain queues, and verify business flows.

RPO measures acceptable data loss. When dependencies change schemas or semantics, verify last confirmed transactions, emitted events, queued messages, undetermined operations, and post-rollback reconciliation capability. If a provider committed side effects without returning a response to the consumer, establish actual state before retrying.

Evidence to retain:

- Versions, artifact/image digests, and config revisions before/during/after the change.
- Contract tests, integration tests, and provider verification results.
- Baselines and telemetry segmented by cohort/version/config revision.
- Rollout logs, traffic-shift timestamps, stop conditions, and owner decisions.
- Request IDs/correlation IDs, idempotency keys, and states of undetermined transactions.
- Data, message, cache, and session reconciliation results.
- Recovery start/end timestamps, actual RTO/RPO, and approved exceptions.
- Proof that old secrets/certificates were revoked on time while new credentials function.

A test passes when the new dependency satisfies contracts, consumers stay within SLOs, data is neither lost nor duplicated beyond limits, and recovery procedures meet RTO/RPO. If manual intervention is required, include that time in RTO and retain audit trails.

## 11. Common Mistakes

- **Checking only version numbers:** overlooking configuration defaults that shift between releases.
- **Diffing only config files:** ignoring effective configs shaped by layered inheritance.
- **Upgrading providers before consumers are compatible:** creating windows where new APIs/schemas break old consumers.
- **Enabling retries at multiple layers:** total attempts blow past budgets and trigger cascading overload.
- **Not pinning artifacts:** making errors hard to reproduce or exact versions difficult to restore.
- **Not tracking config revisions per instance:** configuration drift occurs unseen in aggregate metrics.
- **Rotating certificates/secrets without overlap:** subsets of clients lose authentication.
- **Rolling back binaries while keeping new data:** older code cannot parse newly written schemas or events.
- **Evaluating canaries via global error rates:** cohort-specific failures get drowned out.
- **Declaring success when only connectivity recovers:** data and transactions remain unreconciled.

## 12. Comprehensive Practice Workflow

Before changing:

1. Identify dependencies, consumers, operations, owners, and failure domains.
2. Record current/target versions/configs, release notes, and effective configurations.
3. Define contracts, compatibility matrices, data, and potential side effects.
4. Measure baselines and establish SLIs/SLOs, stop conditions, and RTO/RPO.
5. Prepare rollback artifacts/configs, runbooks, and roll-forward options.

During change:

1. Run contract/integration tests covering old data, new data, and edge cases.
2. Canary by cohort or instance; monitor telemetry by version/config revision.
3. Modify one related configuration group at a time and verify effective configs.
4. Halt rollout on threshold breaches or invariant violations; record decisions and evidence.

After change:

1. Verify all consumers, workers, and instances run approved versions/configs.
2. Reconcile transactions, events, queues, and undetermined outcomes.
3. Test failover or recovery within defined scope; measure actual RTO/RPO.
4. Revoke legacy credentials once confirmed unused by any consumer.
5. Update runbooks, dependency maps, dashboards, and change logs.

A dependency is upgraded safely when teams understand contracts and effective configurations, know which consumers are impacted, can halt or revert deployments, and hold evidence that both services and data remain accurate post-change. Version and configuration testing must validate actual runtime behavior, not merely successful installation status.
