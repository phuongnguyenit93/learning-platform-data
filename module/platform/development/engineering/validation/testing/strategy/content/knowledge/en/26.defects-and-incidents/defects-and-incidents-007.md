# Handling Intermittent or Production-Only Defects

Some defects occur inconsistently: the same action sometimes succeeds and sometimes fails; rerunning a test passes without any code change; or a defect appears only in production even though development and staging environments behave normally. This group of defects is hard to investigate because failure conditions may depend on timing, load, data, event ordering, configuration, versions, permissions, or interactions across multiple services.

Inconsistent defects are often called *intermittent defects* or *flaky behavior*. Defects appearing only in live environments may be *production-only defects*. The two groups can overlap: a race condition may trigger only under production load, or a config error may affect only one deployment region.

Effective handling requires teams to preserve evidence before state changes, determine scope and occurrence conditions, compare environments, form testable hypotheses, mitigate impact safely, and convert real-world conditions into regression tests. Rerunning repeatedly or adding retries can help collect more data, but does not explain root causes and can mask defects.

This lesson explains how development, testing, business, and operations collaborate to investigate hard-to-reproduce defects, handle incidents actively affecting users, and reduce recurrence.

## 1. Distinguishing Intermittent Defects and Production-Only Defects

Both defect types call for different approaches, even when sharing a root cause.

### Intermittent Defects

Intermittent defects appear across seemingly equivalent executions with differing outcomes. Examples:

- An API test passes on the first run but times out on the next.
- A save operation occasionally creates two records.
- A UI test sporadically fails to locate a button even after the page loads.
- A worker processes events late or out of order on some runs.
- A job succeeds alone but fails when run concurrently.

Causes typically involve timing, concurrency, shared data, execution order, external dependencies, or inconsistently initialized and cleaned state.

### Production-Only Defects

Production-only defects surface when the system operates with real data, load, configs, users, or external dependencies. Examples:

- A query turns slow only when a table holds millions of rows.
- Users in one region cannot log in due to different routing or identity config.
- A transaction fails when an external provider returns a response code unseen in sandbox.
- An authorization bug occurs only for a rare combination of role and resource.
- A background process handling a large backlog runs out of memory.

These bugs may reproduce reliably under specific production conditions yet remain invisible in test environments due to differences in data, load, permissions, configs, or dependency behavior.

### Quick Comparison

| Characteristic | Intermittent Defects | Production-Only Defects |
|---|---|---|
| Symptom | Outcomes vary across runs | Test environments fail to reproduce |
| Common conditions | Timing, concurrency, ordering, shared state | Real data, load, config, permissions, topology, live dependencies |
| Useful evidence | Run history, timestamps, traces, event order | Production logs, metrics, protected data, configs, and versions |
| Investigation path | Find variables differing between runs | Find meaningful differences between production and other environments |
| Pitfall | Retrying until green and concluding no bug exists | Assuming "doesn't repro in staging" means the bug doesn't exist |

Never default production-only bugs to infrastructure faults or intermittent bugs to test bugs. Both require evidence verification before concluding.

## 2. Prioritizing Impact Mitigation Before Deep Investigation

When a defect actively impacts users, transactions, or data, the team must assess urgency and stop consequences from growing. Root cause analysis is not always the first step.

### Rapid Impact Assessment

Determine:

- Which feature or user journey is affected.
- Which users, customers, regions, or tenants hit errors.
- Whether the defect causes data loss, wrong transactions, info leaks, or privilege escalation.
- Whether error frequency and trend are rising or falling.
- Whether impact can be stopped via feature flag, traffic throttling, or pausing jobs.
- What data or state must be preserved before recovery.
- Who has authority to decide rollback, disable features, or apply mitigations.

### Choosing Appropriate Mitigations

Depending on cause and risk, options include:

- Temporarily disabling a feature via feature flag.
- Stopping or throttling a faulty worker.
- Limiting traffic or user scope.
- Rolling back the application if the prior version is compatible with current schema and data.
- Switching to read-only mode or an approved manual workflow.
- Pausing one transaction type to prevent corrupting data.
- Failing over a dependency to a verified fallback.

Never arbitrarily delete data, reset environments, disable security checks, or switch to unapproved endpoints. Every mitigation needs an owner, trigger condition, scope, and verification method.

### Preserving Evidence Intact

Before restarting, rolling back, or clearing state, capture logs, traces, metrics, version info, and needed diagnostic data. Some defects can be diagnosed only while abnormal state persists. Evidence preservation must comply with security and privacy rules.

## 3. Preserving Evidence Immediately When Errors Occur

Intermittent errors often vanish once the next request succeeds or a process restarts. Logging only "an error occurred" leaves insufficient data to find the cause.

A useful incident record should include:

- Exact timestamp and timezone.
- Correlation ID for the request, trace, or transaction.
- App version, commit, image, or build.
- Environment, deployment region, instance, pod, or worker.
- Protected user or tenant identifier.
- Operation type and before/after state.
- Sanitized request and response.
- Error code, exception, and stack trace.
- Step-by-step processing durations.
- Dependency health at error time.
- Relevant configs and feature flags.
- Load, resource, and latency indicators.
- Actions already taken to mitigate.

### Recording Meaningful Timestamps

In distributed systems, machines may experience clock skew. Record timestamps in a consistent format—usually UTC—while retaining timezone context as needed. In multi-service flows, trace IDs and span IDs are often more reliable than comparing log timestamps alone.

Do not assume two log lines written in order reflect true event order. Account for event time, receipt time, network latency, and synchronization mechanisms.

### Propagating Identifiers Across the Flow

One request may traverse gateway, order service, payment, broker, and background worker. If each component generates an unlinked ID, stitching traces becomes difficult.

Use correlation IDs or trace context to link steps. For async messages, include correlation identifiers in message metadata and preserve them across retries or dead-letter queues where appropriate.

### Never Log Secrets

Before collecting or sharing evidence, strip tokens, passwords, keys, payment details, and unnecessary personal info. Use dummy or hashed identifiers when appropriate. Only authorized personnel may access sensitive diagnostic data.

## 4. Identifying Scope and Occurrence Patterns

Instead of starting with a technical guess, describe the exact error pattern.

Dimensions to inspect:

- **Time:** when did it start—peak hours or after a scheduled job?
- **Frequency:** how many failures out of total executions?
- **Scope:** all users or one group, tenant, region, or device?
- **Version:** occurs only after a deployment or on one specific version?
- **Data:** linked to data size, state, age, or shape?
- **Load:** happens under high concurrency, large backlogs, or near resource limits?
- **Actions:** appears only when users double-click, refresh, or perform two actions close together?
- **Dependencies:** linked to external APIs, brokers, databases, or DNS?
- **Outcome:** hard error, timeout, wrong data, inconsistent state, or display glitch only?

### Using Denominators When Describing Error Rates

"Happens often" is insufficient for comparison. State failure count over total opportunities within a specific timeframe and condition set.

Example: "In 30 minutes, 18 of 2,400 order-creation requests failed; 16 were in deployment region B and all called inventory service version 7." This guides investigation far better than "sometimes fails to create orders."

Break rates down by endpoint, region, version, or tenant so system-wide averages do not hide a severely affected subgroup.

### Finding Changes Near Start Time

Cross-reference error onset against:

- App or config deployments.
- Schema migrations and data backfills.
- Feature flag changes.
- Certificate, secret, or permission updates.
- DNS, network policy, or load balancer changes.
- Provider-side changes.
- Batch, backup, or cron schedules.
- Traffic spikes or user behavior shifts.

Temporal correlation is a clue, not proof of causation. Verify whether the change created the failure-inducing condition.

## 5. Comparing Environments Systematically

When a defect occurs only in production, compare differences that can alter behavior—not merely environment names or app versions.

### Differences to Inspect

| Category | Items to Compare |
|---|---|
| Application | Build, commit, dependencies, runtime, and feature flags |
| Configuration | Env vars, timeouts, pool sizes, caches, limits |
| Infrastructure | CPU, memory, instance counts, topology, machine types |
| Data | Volume, distribution, state, age, diversity |
| Database | Version, schema, indexes, query plans, transactions |
| Network | DNS, TLS, proxies, latency, packet loss, routing |
| Permissions | Roles, policies, token scopes, tenants, service accounts |
| Dependencies | API versions, quotas, rate limits, sandbox vs. production |
| Load | Concurrency, throughput, backlog, traffic patterns |
| Operations | Schedulers, autoscaling, restarts, backups, deployment processes |

### Comparing Configs in a Testable Way

Export secret-stripped configs and compare systematically. Never copy all production secrets into staging to test. For each difference, record:

- Value in failing environment.
- Value in healthy environment.
- Reason for difference.
- Likelihood of affecting the failing path.
- How to test the hypothesis safely.

### Avoid Changing Multiple Variables Simultaneously

If you simultaneously change timeout, worker count, database version, and cache config and the bug disappears, you won't know which change worked. Prefer controlled experiments—change one factor or cohesive group at a time, log results, and keep a rollback path.

## 6. Creating Realistic Reproduction Conditions

Production cannot always be replicated verbatim. The goal is recreating failure-relevant factors in a safe environment.

### Using Representative Data

Test data should reflect characteristics capable of triggering the defect:

- Large records or dense relationships.
- Historical data across multiple versions.
- Null, missing, or unnormalized fields.
- Boundary values, Unicode strings, or time formats.
- Skewed distributions, rare data cohorts.
- Transitional states or records undergoing updates.
- Data created concurrently by multiple processes.

Never copy raw production data without authorization and protection. Use synthetic data, anonymized data, or minimal approved extracts.

### Generating Appropriate Load

If the defect appears only under high load, recreate concurrency, throughput, request sizes, and dependency error rates. Increase test load in a controlled manner with resource caps and zero impact on live services.

### Simulating Dependency Conditions

Use service virtualization or fault injection to simulate:

- Slow responses.
- Timeouts and dropped connections.
- 429 or 5xx responses.
- Duplicate or out-of-order messages.
- Incomplete payloads from dependencies.
- Broker pauses or growing backlogs.
- Database connection refusals or long locks.

Simulation isolates application logic. When verifying real provider or infrastructure behavior, integration tests in suitable environments remain necessary.

### Recreating Exact Versions and Configurations

If a defect appears only after a release, pinpoint the exact image, commit, migration, and relevant config. Avoid referring to "latest" as a version identifier since contents shift between runs.

## 7. Investigating Time-Dependent Defects

Timing is a common source of defects that appear on only some runs.

Common issues:

- Token or session expiration.
- Jobs running exactly across day or month rollovers.
- Timezone mismatches between app and database.
- Clock skew between hosts.
- Overly short or inconsistent timeouts.
- Cache expiring right when a request arrives.
- Race conditions between scheduled tasks and requests.
- Tests assuming fixed processing durations.

### Checking Time and Timezones

Verify the app, database, workers, and external services share consistent time conventions. Store instants in UTC where appropriate and convert to user timezones in the presentation layer.

Pay attention to boundary times: midnight, month-end, leap years, DST transitions in applicable regions, and exact expiration instants.

### Injecting Controllable Time Sources

In application code, use abstractions like `Clock` instead of calling the system clock directly everywhere. This makes expiration and boundary tests deterministic.

Java example:

~~~java
class SessionPolicy {
    private final Clock clock;

    SessionPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !Instant.now(clock).isBefore(expiresAt);
    }
}
~~~

Tests can use a fixed clock:

~~~java
@Test
void expiresSessionAtTheConfiguredInstant() {
    Clock clock = Clock.fixed(
        Instant.parse("2026-11-16T08:00:00Z"),
        ZoneOffset.UTC
    );
    SessionPolicy policy = new SessionPolicy(clock);

    assertTrue(policy.isExpired(
        Instant.parse("2026-11-16T08:00:00Z")
    ));
}
~~~

Test before, right at, and after expiration to verify boundary rules.

### Distinguishing Per-Hop Timeouts from End-to-End Deadlines

One request can cross multiple services. If each hop sets a timeout exceeding the remaining time budget, total time can blow past the user's deadline. Propagate deadlines or remaining time budgets across hops when supported by the architecture.

## 8. Investigating Race Conditions and Concurrency Bugs

Race conditions happen when outcomes depend on the order or timing of concurrent operations. Such bugs rarely show up in single-threaded test runs.

Examples:

- Two requests read inventory count before either deducts stock.
- Two workers process the same message simultaneously.
- One process deletes cache while another writes to it.
- One request reads stale state while another transaction updates it.
- Two tests edit a shared account or record concurrently.

### Recognizing Signs

- Error rate rises as concurrent workers or requests increase.
- Log ordering shifts across runs.
- Duplicate, missing, or invalidly transitioned records appear.
- Passes alone, fails in parallel.
- Errors drop when adding delays or slowing execution.
- Deadlocks, lock timeouts, or optimistic locking conflicts occur.

### Investigation Approach

1. Identify resources or state accessed by multiple processes.
2. Gather traces and timestamps for each operation.
3. Record involved locks, transactions, versions, or sequences.
4. Build tests using synchronization barriers to induce controlled contention.
5. Ramp concurrency gradually while keeping data isolated per run.
6. Assert invariants after all operations finish.
7. Repeat with varying schedules and save seeds or execution plans if tools support it.

Never add sleeps to "fix" a race condition. Delays make bugs appear less often without guaranteeing ordering or atomicity.

### Verifying Atomicity and Idempotency

For retryable operations, check whether duplicate requests create a second side effect. Use idempotency keys, unique constraints, or proper transaction controls. Tests must send concurrent and repeated requests, then verify only valid business outcomes exist.

## 9. Investigating Asynchronous and Eventual Consistency Defects

In message-broker or event-driven architectures, data may not be consistent immediately after a request finishes. A test checking too early may report failure when the system is working as designed; conversely, abnormal lag may hide a real problem.

Distinguish:

- Normal contract latency.
- Delayed messages or growing backlog.
- Duplicate message delivery.
- Out-of-order message arrival.
- Consumer crashes or restarts.
- Messages routed to dead-letter queues.
- Partial state updates across multiple services.

### Using Condition Waits Instead of Fixed Sleeps

Instead of waiting an arbitrary number of seconds before reading state, tests should poll for the expected condition with an appropriate deadline and interval.

Java example:

~~~java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        Order order = orderRepository.findById(orderId).orElseThrow();
        assertEquals(OrderStatus.CONFIRMED, order.status());
    });
~~~

This uses a condition-waiting library. In practice, configure timeouts based on system contracts and preserve diagnostics on timeout. Avoid inflating timeouts so high that they hide backlogs or consumer errors.

### Verifying Eventual Correctness

Once the flow completes, verify invariants: no duplicate processing, valid final state, consistent related data, and error messages handled per policy. Verifying only that a message was published does not prove the consumer processed it successfully.

## 10. Investigating Data-Dependent Defects

Production-only bugs often surface when live data differs in scale or shape from test fixtures.

Common causes:

- Data volumes vastly larger than test environments.
- Skewed data distributions slowing specific queries.
- Unexpected null records or legacy values.
- Missing or duplicate data relationships.
- Historical data violating new rules.
- One tenant holding far more records than average.
- Special characters or Unicode breaking parsing.
- Unhandled transitional data states.

### Capturing Characteristics Instead of Copying Full Data

Record sizes, distributions, relationship counts, null rates, boundary values, and states. Generate synthetic datasets sharing those required traits for reproduction.

If production sampling is required, enforce access controls, anonymization, data minimization, and retention limits per policy. Never paste sensitive data into tickets, chat, or unprotected logs.

### Inspecting Queries and Execution Plans

For performance bugs, compare query plans, indexes, cardinality, locks, and rows scanned. A query running fast over hundreds of rows in staging does not prove acceptable performance on production data.

### Checking Historical Data

After migrations or rule changes, older data may remain unnormalized. Determine whether the new app handles both old and new data, and whether backfill steps or exception handlers are missing.

## 11. Investigating Configuration, Permission, and Topology Defects

Production configuration can differ from staging due to security, scale, regions, or providers. One bad value or missing permission may affect only certain requests.

### Configuration

Compare:

- Timeouts and retries.
- Connection pools and worker counts.
- Cache TTLs and memory limits.
- Feature flags.
- Endpoints and regions.
- Logging levels.
- Payload limits.
- Serializer and parser configs.
- Runtime options and library versions.

Inspect the effective configuration actually loaded by the running process—not merely config files stored in the repository. Secrets may be rotated or injected at deploy time.

### Permissions and Identities

Inspect:

- User roles and permissions.
- Token scopes and audiences.
- Service accounts.
- Tenant- or region-specific policies.
- Access to databases, buckets, queues, or secrets.
- Certificate expirations and key rotation states.

Do not widen permissions just to confirm a hypothesis. Run tests using least-privilege test accounts in appropriate environments.

### Topology and Routing

Check instance counts, load balancers, sticky sessions, DNS, proxies, network policies, TLS termination, and deployment regions. A defect occurring on just one instance may stem from inconsistent configuration or local caches.

## 12. Investigating External Dependency Defects

Sandboxes rarely mirror full production behavior. Providers may differ in config, data, quotas, API versions, or protection mechanisms.

Collect:

- Endpoint and API version.
- Provider-returned request ID.
- Status code and sanitized response.
- Call timestamp and latency.
- Quota or rate-limit status.
- Auth and certificate config.
- Recent provider changes.
- Retry and callback behavior.
- Provider-side outage timelines.

### Separating Your Fault from Provider Fault

A 5xx response does not automatically prove the provider is at fault. Your request may be invalid or exceed limits. Inspect the sent request, response, request ID, and contract. When contacting the provider, share only minimum approved data.

### Never Retry Blindly

Retrying a non-idempotent operation after a timeout can create duplicate transactions if the provider processed the request but the response was lost. Before retrying, know the idempotency contract and status-lookup APIs. For uncertain outcomes, reconcile before resending.

## 13. Analyzing Logs, Metrics, and Distributed Traces

All three telemetry pillars complement one another.

- **Logs:** describe events, errors, and context at a point in time.
- **Metrics:** show trends and distributions over time, e.g., error rate, latency percentiles, backlog, and resource utilization.
- **Traces:** stitch steps of one request across multiple services.

### Starting from Measurable Symptoms

For example, if users report occasional order-save failures, check endpoint error-rate metrics grouped by version and region, then pick a failing trace to see which span shows abnormal latency or error.

### Correlating Rather Than Keyword Searching

One exception message can stem from many causes. Combine:

- Trace ID.
- Request ID.
- Protected user/tenant ID.
- Version and instance.
- Timestamp.
- Operation type.
- Error code.
- Dependency status.

### Auditing Observability Quality

If logs lack IDs, metrics lack regional breakdowns, or traces break across message brokers, log that gap to fix. Difficult investigations often signal insufficient system observability.

Never crank up logging infinitely in production. Excessive logs raise costs, leak data, and add load. Add structured fields, controlled sampling, and time-boxed verbose logging.

## 14. Building Hypotheses and Testing in Control

Strong investigations do not start with random tweaks. Turn symptoms into testable hypotheses.

Example:

- Hypothesis: defect occurs on one instance due to differing cache configuration.
- Needed evidence: error rate by instance, secret-free config hashes, traces, and cache state.
- Test: compare failing instance against healthy instances over the same window.
- Expected if true: errors cluster on the instance with differing config.
- Falsifying evidence: errors distribute evenly across all instances.

### Using a Hypothesis Table

| Hypothesis | Supporting Evidence | Refuting Evidence | Next Check |
|---|---|---|---|
| Connection pool exhausted | Timeouts rise under high load | Pool still has idle connections | Compare wait times and connection counts |
| Race condition | Errors rise with concurrent requests | No competing writes | Build controlled concurrency test |
| Anomalous historical data | Only one cohort of records fails | New records also fail | Build fixture with matching traits |
| Slow external dependency | External call spans dominate latency | Failing requests never call that service | Compare traces and request IDs |
| Instance config drift | Errors cluster on one instance | All instances share identical config | Compare loaded configurations |

Record results that refute hypotheses as well. That stops teams from revisiting dead ends and counters confirmation bias.

### Varying One Factor Under Control

When reproducible, hold data, version, and load fixed while changing one relevant variable. In distributed systems, you may test cohesive groups like network config or execution schedules, recording every change clearly.

Never experiment directly on production without approved scope, authorization, monitoring, and a kill switch.

## 15. Using Canaries, Feature Flags, and Safe Replay

Some bugs are observable only in production. Verifying a fix may require limited rollout while controlling risk.

### Canary or Percentage Rollout

Deploy to a subset of instances or small traffic share. Compare before/after metrics across matching conditions. Ensure stop thresholds, active monitors, and rollback capability.

Avoid comparing groups with vastly different traffic or data profiles without adjustment. A canary lacking sufficient sample size or observation time can yield false conclusions.

### Feature Flags

Use flags to restrict users or turn off new behavior. Verify flags apply consistently across backend, workers, and alternate entry points. Flags must not become permanent hiding spots for bugs; assign an owner and removal date.

### Replaying Requests or Events

Replaying can reproduce bugs from captured requests or messages. Before replaying:

- Strip or substitute sensitive data.
- Determine whether operations have side effects.
- Use isolated environments or read-only mode when suitable.
- Ensure idempotency or use data copies.
- Rate-limit and scope the replay.
- Record source, timestamp, and version.
- Never replay live financial transactions or real notifications outside approved workflows.

Uncontrolled replay can generate duplicate charges, send real emails, or corrupt data.

## 16. Handling Flaky Tests and Distinguishing Product Bugs

An unstable test may expose a real system bug or a flaw in the test itself. Classify it instead of assuming it's flaky and disabling it.

### Test-Side Causes

- Shared data across tests.
- Uncleaned state.
- Fixed sleep waits.
- Brittle UI locators.
- Order dependency.
- Non-deterministic mocks or stubs.
- Real system clock or unseeded randomness.
- Assertions firing too early.
- Contention over shared resources.

### Product- or Environment-Side Causes

- Race conditions in code.
- Timeouts from performance degradation.
- Deadlocks or lock contention.
- Flaky external dependencies.
- Non-uniform instance configurations.
- Broken retry or duplicate-message handling.
- Resource limits or quotas.
- Inconsistent data.

### Handling Workflow

1. Preserve the first failure and full environment metadata.
2. Rerun in control to gauge frequency without overwriting initial results.
3. Run isolated vs. parallel to compare.
4. Inspect data, timing, ordering, and dependencies.
5. Determine whether the test is exposing a real product defect.
6. Fix the root cause.
7. Loop under representative conditions to confirm stability.
8. Unquarantine and update reports.

If a test must be quarantined, assign an owner, reason, deadline, and recovery plan. Never ignore a test merely because it annoys the pipeline.

## 17. Reproducing Defects with Targeted Tests

Once a hypothesis holds, craft the smallest test reproducing the failure conditions—unit, integration, contract, load, concurrency, or E2E depending on root cause.

### Building Regression Tests from Discovered Conditions

A strong regression test should:

- Recreate the truly relevant condition.
- Assert observable behavior or key invariants.
- Use independent, reproducible data.
- Avoid real-time dependencies when controllable.
- Have sensible timeouts and informative failure messages.
- Run reliably in the target pipeline.
- Avoid coupling to fragile implementation details.

### Selecting the Right Layer

If the bug is a race condition in quantity-update logic, concurrent unit or integration tests fit. If caused by production DNS config, unit tests are insufficient; infrastructure checks or smoke tests in equivalent environments are needed. If caused by provider contract mismatch, contract and real integration tests apply.

No need for an E2E test per bug. Pick the layer reproducing the cause with appropriate cost and stability.

### Stating Limitations

If production cannot be replicated fully, state which conditions were simulated and which were not. An approximate test still adds value, so long as it is not misrepresented as full incident reproduction.

## 18. Example: Defect Occurring Only Under High Load

Suppose the order creation API works fine in staging, yet production occasionally records negative inventory during peak hours.

### Initial Evidence

- Failures cluster around high-demand SKUs.
- Error rate rises as concurrent requests increase.
- Logs show two requests reading identical inventory before writing.
- Sequential staging runs fail to reproduce.

### Hypothesis

Two requests read the same stale inventory count and both deduct stock without synchronization or conditional updates.

### Verification Approach

- Seed a record with low inventory count.
- Use a barrier so both requests read state before updating.
- Dispatch two concurrent requests.
- Assert inventory never turns negative and two orders do not exceed available stock.
- Repeat across varied execution schedules and concurrency levels.

### Remediation and Regression

Apply atomic updates, optimistic locking, transactions, or business-appropriate reservation mechanisms. Post-fix, concurrency tests must verify invariants and business outcomes, backed by integration tests against a real database.

In production, identify and reconcile already affected records rather than merely assuming the fix prevented new errors.

## 19. Example: Defect Occurring Only with Historical Customer Data

Suppose a new release adds a `normalized_email` field. Most new users work fine, yet some older accounts cannot log in.

### Evidence

- Failures cluster on accounts created years ago.
- New records populate `normalized_email`; some old records hold null.
- Logs show login queries filtering on the new field while backfill migration missed records.
- Staging contained only fresh seed data, so it didn't reproduce.

### Investigation

- Segment records by creation date and migration status.
- Build synthetic fixtures matching the legacy schema shape.
- Check whether the new app handles nulls or falls back properly.
- Check backfill progress and missed records.
- Reconcile data after transformation.

### Remediation

Deploy backward-compatible read logic during transition, continue batched backfill, and track unmigrated records. Add tests covering historical data and migrations to guard future schema changes.

Do not just update fixtures so every record gets the new field; that masks legacy-compatibility defects.

## 20. Example: Intermittent Failure from an External Provider

Suppose some payment transactions time out. Users retry and occasionally get charged twice.

### What to Determine

- Did the provider receive and process the request before timeout?
- Did the request carry an idempotency key?
- Did retries reuse the exact same key and payload?
- Can transaction status be queried by reference ID?
- Do webhooks arrive late or in duplicate?
- Does the system distinguish failed status from unknown status?

### Handling Plan

Never resend blindly. When status is unknown, query the provider or wait for callbacks per contract. Use consistent idempotency keys and reconcile potentially duplicated transactions.

### Regression Testing

Simulate the provider completing the transaction while the response drops, followed by an application retry. Verify only one business transaction exists and final status syncs. Real integration tests must verify the provider's idempotency and webhook contracts.

## 21. Managing Data and Privacy During Production Investigations

Investigating production bugs may require real data, which does not mean every team member needs direct access to it.

Principles:

- Collect only data needed to test hypotheses.
- Use synthetic or anonymized data whenever possible.
- Restrict access scope and duration.
- Keep sensitive info out of tickets and informal chat channels.
- Log sources and handling of extracted data.
- Purge temporary data once investigation ends.
- Follow security incident procedures if data exposure is suspected.

If the defect involves unauthorized access, never investigate by widening privileges or copying extra data. Coordinate with security and data owners.

## 22. Collaborating Across Development, Testing, Business, and Operations

Intermittent or production-only bugs frequently cross team boundaries. Clarify who supplies evidence, investigates, mitigates, and decides.

| Role | Primary Contribution |
|---|---|
| Operations/SRE | Incident detection, metrics, logs, traces, infra state, coordination, recovery |
| Development | Code analysis, design, concurrency, app config, bug fixes, patches |
| Testing | Controlled reproduction, flaky test triage, regression design, fix verification |
| Business/Product Owner | User impact assessment, priority, alternative workflows, authorized risk acceptance |
| Security/Data/Specialists | Specialist risk assessment and handling guidance when data or access is affected |

### Single Coordination Point

For active production incidents, designate an incident commander or coordinator. They maintain update cadence, assign actions, and ensure decisions are recorded. The coordinator does not have to be the deepest expert in every component.

### Distinguishing Technical Investigation from Business Decisions

Developers conclude technical causes; QA concludes test evidence; operations concludes service health. Yet accepting risks affecting users or transactions requires authorized business and specialist roles.

## 23. Managing Hard-to-Reproduce Defects in the Backlog

Never close a hard-to-reproduce bug merely because the team cannot trigger it in development.

Tickets must capture:

- Symptoms and impact.
- Observed frequency or counts.
- Version, region, and conditions.
- Protected request/trace IDs.
- Logs, metrics, and evidence.
- Hypotheses tested.
- Supporting or refuting results.
- Active mitigations.
- Residual risk.
- Investigation owner.
- Conditions to close or lower priority.

### Suitable Statuses

Statuses may include:

- Newly logged.
- Verifying.
- Investigating.
- Root cause identified.
- Fixing.
- Awaiting verification.
- Mitigated, residual risk.
- Closed.
- Cannot reproduce, monitoring.

"Cannot reproduce" reflects investigation status at that moment—not proof the bug doesn't exist. If impact is high, maintain monitoring and clear reopen triggers.

## 24. Verifying Fixes and Preventing Recurrence

After a fix lands, check both the original reproduction case and potentially affected paths.

### Verifying the Fix

- Reproduce the bug on the old version or stored conditions when suitable.
- Run new tests proving the bug is prevented.
- Run regression on related flows.
- Check impacted data and states.
- Check performance and resources if synchronization or queries changed.
- Check logs, metrics, and alerts.
- Verify rollout and rollback if the change carries risk.

### Avoiding Fragile Tests

Regression tests should assert invariants and observable behavior. Never hardcode exact log order or processing durations unless mandated by contract. For concurrent tests, use explicit synchronization mechanisms instead of sleeps.

### Post-Deployment Monitoring

A passing test in staging does not prove a production defect is gone. Monitor live metrics and events for an adequate window, compare before/after rates, check affected user cohorts, and confirm zero side effects.

## 25. Post-Incident Review and Knowledge Sharing

Once contained and fixed, hold a review focused on systems and processes.

Questions:

- What happened and who was affected?
- What was the exact trigger condition?
- Why didn't the defect appear in test environments?
- Which evidence helped uncover the cause?
- Which evidence was missing?
- Did mitigations work effectively?
- Are there data or transactions requiring reconciliation?
- Which tests must be added or updated?
- Do configs, data, observability, or deployment workflows need improvement?
- Who owns each action and deadline?

### Avoid Turning Postmortems into Blame Games

The goal is understanding the conditions and decisions leading to the incident. If members fear punishment for reporting bugs or voicing wrong hypotheses, the team loses vital information.

Post-incident actions must be specific, with owners, deadlines, and completion evidence. Avoid vague items like "improve monitoring" without naming the metric, alert, or flow to add.

## 26. Common Mistakes

- **Rerunning until green:** masks intermittent bugs and erases initial failures.
- **Blaming the environment without evidence:** risks missing real product bugs.
- **Changing multiple configs at once:** obscures which variable caused the bug.
- **Losing traces and correlation IDs:** breaks stitching across distributed steps.
- **Using sleep to fix race conditions:** lowers occurrence without guaranteeing correctness.
- **Raising timeouts indefinitely:** hides backlogs and degrades performance.
- **Using only fresh data in staging:** misses legacy-data defects.
- **Copying production data without controls:** creates privacy and security risks.
- **Retrying non-idempotent operations:** produces duplicate transactions or side effects.
- **Disabling flaky tests indefinitely:** erodes test suite trustworthiness.
- **Closing non-reproducible bugs:** confuses missing evidence with non-existence.
- **Fixing code without reconciling data:** old damage persists after new errors stop.
- **Skipping post-release monitoring:** leaves real-world fix efficacy unverified.
- **Lacking a coordinator:** duplicates investigation and stalls decisions.

## 27. Checklist for Investigating Intermittent or Production-Only Defects

### On Intake

- [ ] Describe symptoms and user impact.
- [ ] Record timestamp, version, region, and correlation IDs.
- [ ] Save protected logs, metrics, traces, and evidence.
- [ ] Determine scope, frequency, and trend.
- [ ] Check for data, financial, security, or safety risks.
- [ ] Designate coordinator and investigation owner.

### During Investigation

- [ ] Compare environments, configs, and versions.
- [ ] Inspect data, load, timing, and permissions.
- [ ] Inspect concurrency, retries, and event ordering.
- [ ] Check external dependencies and service health.
- [ ] State hypotheses and falsifiable checks.
- [ ] Experiment in safe, controlled environments.
- [ ] Record results refuting hypotheses.

### During Remediation

- [ ] Active mitigation has a clear owner.
- [ ] Already impacted data or transactions are identified.
- [ ] Regression test reproduces failure conditions.
- [ ] Related checks and side-effect checks run.
- [ ] Rollout, rollback, or roll-forward plan exists.
- [ ] Metrics and alerts verify post-release behavior.

### On Closure

- [ ] Root cause or investigation limits are clearly documented.
- [ ] Fix is verified.
- [ ] Impacted data and states are handled.
- [ ] Post-deployment monitoring meets criteria.
- [ ] Preventive actions have owners and deadlines.
- [ ] Lessons are shared and tests/docs updated.

## 28. Hard-to-Reproduce Defect Investigation Report Template

~~~text
DEFECT / INCIDENT ID:
TITLE:
IMPACT LEVEL:
STATUS:

SYMPTOM:
EXPECTED RESULT:
ACTUAL RESULT:
TIMESTAMP / TIMEZONE:
FREQUENCY / DENOMINATOR:
AFFECTED USERS / TENANTS / REGIONS:

APPLICATION VERSION:
SCHEMA / DATA:
RELEVANT CONFIGURATION:
INSTANCE / WORKER:
DEPENDENCIES:
TRACE ID / REQUEST ID:

EVIDENCE:
- Logs:
- Metrics:
- Traces:
- Protected data:
- Changes near occurrence time:

HYPOTHESES:
1. Hypothesis:
   Supporting evidence:
   Refuting evidence:
   Next check:

2. Hypothesis:
   Supporting evidence:
   Refuting evidence:
   Next check:

MITIGATION MEASURES:
IDENTIFIED ROOT CAUSE:
FIX:
REGRESSION TESTS:
POST-DEPLOYMENT RESULTS:
DATA TO RECONCILE:
OWNER:
PREVENTIVE ACTIONS:
DEADLINE:
~~~

## 29. Reproduction and Hypothesis Verification Plan Template

~~~text
OBJECTIVE:
OBSERVED FAILURE CONDITIONS:
SAFE ENVIRONMENT SCOPE:

TARGET VERSION:
REPRESENTATIVE DATA:
CONFIGURATION:
LOAD / CONCURRENCY LEVEL:
TIMING / ORDERING:
SIMULATED DEPENDENCIES:

HYPOTHESIS:
EXPECTED RESULT IF TRUE:
REFUTING RESULT:
VARIABLES TO CHANGE:
VARIABLES HELD FIXED:

EXECUTION METHOD:
ATTEMPT COUNT / STOP CONDITION:
LOGS / METRICS / TRACES:
RESULT:
CONCLUSION:
LIMITATIONS:
NEXT STEP:
~~~

## Conclusion

Intermittent and production-only defects must be investigated using evidence, conditions, and testable differences. Teams must prioritize impact mitigation, preserve logs and traces, scope impact, compare environments, inspect timing, concurrency, data, configs, and dependencies, and build controlled hypotheses.

Once the cause is confirmed, remediate both behavior and affected data, build regression tests at the right layer, monitor the fix under live conditions, and track preventive actions. Detecting a defect is not the same as reproducing it, and failing to reproduce does not prove it vanished. Close an investigation only when evidence, remaining limits, accountability, and follow-up plans are clearly recorded.
