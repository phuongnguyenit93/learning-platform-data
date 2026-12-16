# Verifying Recovery After Time or Configuration Is Fixed

Fixing a clock or configuration is only the first step of recovery. A server may display the right time while services still hold stale configuration data; a configuration update may be deployed yet not take effect on every node; queues and scheduled jobs may still hold delayed or mis-scheduled work. Therefore, you must verify infrastructure state, application behavior, data, and dependencies after remediation.

This lesson belongs to the **Time and Configuration** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. The module focuses on reliability testing through SLIs/SLOs, soak testing, fault injection, failover, and post-incident recovery. Learners must design scenarios measuring dependency errors, overload, data consistency, and recovery evidence against RTO/RPO. For this topic, the goal is to prove the system has returned to proper operation after incorrect time or configuration is corrected, while uncovering any lingering side effects.

After this lesson, learners can:

- Distinguish clock recovery, configuration recovery, and business behavior recovery.
- Identify components affected by time or configuration discrepancies.
- Design pre- and post-remediation tests, including config propagation, failover, and long-running stability checks.
- Verify scheduled jobs, expirations, leases, tokens, certificates, logs, and data post-recovery.
- Collect evidence to evaluate SLIs/SLOs, RTO, and RPO.

## 1. Why Fixing the Root Value Does Not Mean Recovery Is Complete

Time and configuration are shared inputs across many components. A small discrepancy on one node can cause different components to make conflicting decisions. For instance, a node with a fast clock may treat a token as expired while another node still accepts it. A service retaining an old timeout config may keep dropping connections prematurely even after central configuration is fixed.

Recovery must be evaluated across three layers:

| Layer | What must recover | Example evidence |
| --- | --- | --- |
| Infrastructure and runtime | Clocks, sync sources, timezones, config versions, and process state | Clock offsets, time sources, config versions and checksums, service status |
| Application behavior | Timeout rules, schedules, authentication, retries, leases, and event handling | Request outcomes, scheduler runs, correlated logs, dependency states |
| Data and business state | Records, events, pending tasks, and outcomes generated during the fault window | Data reconciliation, event IDs, task counts, transaction states |

Checking only a time-display command or a config screen is insufficient. The system may report clocks synced while an application keeps stale cache; a new config may be saved yet not loaded by running processes; or processes may load the config while data generated during the fault window remains unresolved.

Good recovery criteria must answer three questions: what time and configuration is the system currently using; have affected behaviors returned to normal; and have side effects generated during the fault window been resolved?

## 2. Identifying Impact Scope Before Verification

Before fixing or running post-fix verification, map components dependent on time and configuration. Scope extends beyond the first server where an error surfaced. Include standby nodes, workers, databases, message brokers, gateways, authentication services, schedulers, monitoring systems, and external services.

### Common Impacts of Time Skew

- **Timeouts and deadlines:** one node may time out earlier or later than others, triggering unnecessary retries or holding resources too long.
- **Tokens and certificates:** validity start and expiration timestamps of tokens, TLS certificates, or signing keys may be misjudged.
- **Leases and distributed locks:** inconsistent clocks can expire leases too early or too late, or let two owners believe they both hold ownership.
- **Schedulers and periodic jobs:** jobs may be skipped, duplicated, or run in bursts after forward or backward clock jumps.
- **TTLs and expiring data:** caches, sessions, temporary records, or time-bounded data may be evicted early or linger too long.
- **Logs and tracing:** inconsistent timestamps complicate ordering events and reconstructing incident timelines.
- **Replication and reconciliation:** timestamp-driven systems may mishandle late events or record wrong ordering.

### Common Impacts of Misconfiguration

- Inappropriate timeouts, retries, circuit breakers, or connection limits.
- Service addresses, endpoints, credentials, or connection parameters pointing to the wrong environment.
- Feature flags, routing policies, or resource limits inconsistent across nodes.
- Config fixed in the central store yet not distributed, reloaded, or applied after restart.
- Process config caches or environment variables retaining stale values.
- Part of the cluster receiving the new config while the rest remains on the previous version.

Inventory components and dependency relationships, recording which component owns the config, which consumes it, and how effective versions are observed. For time, record the time source, sync mechanism, and whether the application uses wall clock or monotonic clock per measurement type.

## 3. Distinguishing Wall Clock Time from Interval Duration

Two clock types serve distinct roles:

- **Wall clock** represents calendar date and time. It is suited for timestamps aligned with calendars, deadlines, certificates, and reports.
- **Monotonic clock** advances along a single forward axis to measure elapsed intervals. It is suited for deadlines, timeouts, and latency measurements because it is not reversed when the calendar clock is adjusted.

Do not compute durations by subtracting two wall-clock timestamps if the clock may synchronize or adjust mid-measurement. A backward step can produce negative durations; a forward step can inflate durations. For execution durations within a process, use the platform's monotonic clock API.

Wall-clock timestamps remain necessary for logs and cross-system correlation, yet should not be treated as absolute proof of causal order. When establishing event ordering, pair timestamps with sequence numbers, event IDs, trace spans, log offsets, or proper ordering mechanisms. Two events with close or equal timestamps did not necessarily occur concurrently.

### Timezones and Calendar Changes

Store event timestamps in UTC or a representation with an explicit offset; convert to local timezones only at the presentation layer or when applying local-calendar business rules. Timezone names should use standard region identifiers like Asia/Ho_Chi_Minh rather than storing only a fixed offset, because calendar rules can vary by region and over time.

When testing timezone changes or DST rule updates, examine two cases:

- A local hour may not exist when clocks spring forward.
- A local hour may occur twice when clocks fall back.

Applications need explicit rules for missing or repeated times, especially for billing schedules, reservations, and periodic jobs. Never assume every day has the same number of hours or every local time maps to a unique UTC instant.

## 4. Verification Process After Fixing Time

Time synchronization relies on a trusted time source and controlled adjustment mechanisms. Verify clocks across all relevant nodes, not just the coordinator host or a single active node.

A process can run as follows:

1. **Record pre-fix state:** capture observation timestamp, offset from reference source, sync source, sync status, and affected nodes.
2. **Verify authoritative source:** confirm approved time sources, network paths to them, and sync configs on every node.
3. **Apply controlled adjustment:** choose an adjustment method fitting the offset magnitude and OS behavior. Abruptly stepping clocks forward or backward can impact running leases, schedulers, logs, and applications.
4. **Verify sync across all nodes:** inspect offsets, source state, stability, and ongoing sync capability. Do not rely solely on a single `"synchronized"` line.
5. **Check applications:** verify timeouts, tokens, certificates, leases, schedulers, TTLs, and logs behave properly post-adjustment.
6. **Reconcile work from the fault window:** find skipped, duplicated, falsely expired, or stalled tasks; resolve per idempotency and business rules.
7. **Run extended observation:** monitor offsets, sync errors, latency, retries, and business metrics across multiple schedule cycles.

Acceptable skew thresholds depend on the system. A logging app may tolerate larger skew than a lease coordinator or time-sensitive transaction processor. Define criteria prior to testing based on business needs and SLAs. Never pick one generic number for every system.

### Behavior Verification After Clocks Are Fixed

| Component | How to check | Results to verify |
| --- | --- | --- |
| Timeouts and deadlines | Send requests with known processing durations; measure with monotonic clock | Timeouts occur within design bounds, unaffected by wall clock steps |
| Tokens and certificates | Test tokens before/after validity and certificates near expiration | Not-before/expiry rules apply consistently across nodes |
| Leases and locks | Acquire, renew, expire, and reclaim leases in test environment | Never confirm two owners concurrently within the same validity span |
| Schedulers | Check jobs before, during, and after affected schedule milestones | No missed or duplicate runs outside defined policy |
| TTLs and caches | Create short-lived data, observe expiration and refresh | Expiry matches policy without deleting valid data prematurely |
| Logs and tracing | Send a request flow across multiple services | Events correlate via trace ID and order via supplementary metadata |
| Replication and events | Emit events with known timestamps and sequence numbers | No drops, duplicates, or contract-violating reordering |

## 5. Verification Process After Fixing Configuration

Configuration recovery must prove that the intended values have become the effective values across every involved component. A workflow may include:

1. **Lock authoritative version:** identify the approved config revision, change ID, owner, and parameters to restore.
2. **Save pre-change evidence:** capture version, config checksum or fingerprint, effective values, and rollout scope.
3. **Roll out narrowly first:** apply to one node or canary group if architecture allows; verify behavior before expanding.
4. **Verify propagation:** inspect every node, worker, and process. Compare desired state against effective state, version, and checksum.
5. **Verify config loading:** confirm applications reloaded or restarted cleanly; if restarted, verify health checks and traffic readiness.
6. **Check caches and dependencies:** ensure config caches, secrets, service discovery, gateways, and downstream dependencies do not retain stale values.
7. **Test runtime behavior:** execute representative requests across critical flows and verify fixed timeouts, retries, routing, load limits, or policies.
8. **Observe convergence:** monitor until the entire cluster runs the same version and metrics stabilize.

Never rely solely on a deployment tool reporting `"deploy succeeded"`. A change may write successfully to a config store yet fail to reload into processes; some nodes may be disconnected and miss the update. Systems should expose ways to query active config versions from individual nodes or node-tagged telemetry.

### Configuration Consistency Checks

| Property | How to verify | Pass indicator |
| --- | --- | --- |
| Desired version | Cross-check approved version or revision ID | All target components reference the right revision |
| Config contents | Compare checksums or effective parameter sets | No discrepancies outside approved exceptions |
| Load status | Check load timestamp, parse outcome, and reload status | No parse errors or processes running stale configs |
| Rollout coverage | Cross-check node/worker list against cluster inventory | Zero target nodes missed |
| Config dependencies | Check related secrets, endpoints, feature flags, and caches | Dependencies reflect compatible versions together |
| Runtime behavior | Invoke representative business journeys | Outcomes match new policy |

When configs contain secrets or sensitive values, evidence should store versions, checksums, and apply status rather than copying secret values into logs or test reports.

## 6. Recovering Backlog and Residual Impact from the Fault Window

Once time or configuration is correct, the system may still hold unprocessed or misprocessed work. This is easy to miss if checking only health checks.

Examples:

- A scheduler failed to run during an interval and left overdue tasks behind.
- A scheduler caught up after a forward clock jump and triggered multiple executions.
- A worker on old configuration dispatched messages under a different retry policy.
- Tokens or sessions were prematurely marked expired, forcing users to re-authenticate.
- Caches or TTLs were evicted erroneously, flooding the database post-fix.
- Some nodes used an old endpoint and wrote data to a non-authoritative system.

Before replaying or compensating, classify the impact:

1. **Unstarted work:** can be re-queued if still valid.
2. **Started but incomplete work:** query current state before retrying to avoid duplicate side effects.
3. **Completed work missing acknowledgement:** reconcile target data or operation IDs prior to replay.
4. **Expired work:** apply business rules to cancel, skip, or compensate.
5. **Incorrectly written data:** identify the authoritative data source, plan remediation, and retain audit trails.

Replay or compensation operations must use idempotency keys, event IDs, or proper deduplication. Never purge queues, reset offsets, or blindly rerun everything just to turn dashboards green. Record counts of replayed, skipped, compensated, and remaining tasks.

For multi-service workflows, check step-by-step state and compensation actions. If one step completed while the next never ran, resume from the recorded safe checkpoint. If continuation is impossible, run designed compensations and verify final state across all involved systems.

## 7. Designing Fault Injection for Time and Configuration

Recovery tests should reproduce faults in controlled environments. Each experiment needs defined blast radius, stop conditions, test data, success criteria, and environment restoration. Never inject broad clock or config faults into production without formal approval and blast-radius guardrails.

| Scenario | Controlled fault setup | Post-fix verification | Evidence |
| --- | --- | --- | --- |
| One node clock skewed vs. cluster | Create bounded offset in test environment | Node converges within threshold; leases and auth work consistently | Per-node offsets, sync logs, lease and request outcomes |
| Time source temporarily unreachable | Block connectivity to time source for test window | Alerts fire; upon reconnect, clocks sync stably | Source status, unsynced duration, and recovery time |
| Clock jumps forward or backward | Simulate time adjustments in sandbox | Timeouts stay monotonic; schedulers and TTLs follow policy | Measured latencies, job runs, event IDs, and expiry records |
| Timezone or calendar rule change | Use test schedule data with missing or repeated hours | Scheduled tasks are neither lost nor duplicated outside rules | UTC schedule, applied timezone, and execution counts |
| Partial cluster config rollout | Intentionally keep one node on old revision | System detects version skew and does not report recovery complete | Per-node revision/checksum, alerts, and convergence status |
| App fails to reload config | Force reload failure in test environment | Error detected; process does not silently stick to old config | Reload logs, effective config, and health checks |
| Stale config cache | Hold cache at prior version for a test window | Cache refreshes or invalidates per policy | Cache revision, refresh timestamp, and request outcomes |
| Failover during rollout | Switch node roles mid-rollout | New active node runs compatible config with consistent data | Failover history, effective revisions, and data reconciliation |
| Scheduler interrupted then restored | Stop worker across several schedule ticks | Backlog catches up controllably with zero duplicate effects | Due jobs, replayed jobs, duplicate jobs, and final state |
| Config change causing overload | Lower resource caps or tighten timeouts in sandbox | Rollback or fix restores load and latency | CPU, queue depth, latency, error rate, and convergence time |

### Execution Sequence for a Test

1. Record baseline: config version, clock offsets, service health, load, queues, and business data.
2. Inject a scoped fault and tag traces/logs with a test identifier.
3. Confirm the fault produced the expected impact; if not, mark the test invalid instead of concluding fault tolerance.
4. Remediate time or configuration following the runbook.
5. Check technical status across all nodes and dependent components.
6. Run business probes, reconcile data, and check residual backlog.
7. Execute failover if required by the scenario, then verify the new active node also uses valid state.
8. Run a soak test long enough to cover multiple scheduler, sync, cache refresh, and queue cycles.
9. Archive evidence, compare against baseline, and score pass/fail against preset criteria.

## 8. SLIs/SLOs and Recovery Acceptance Criteria

A system may turn healthy again while still suffering elevated latency, large queue backlogs, or unreconciled data. Combine infrastructure indicators with business indicators.

| SLI | How to measure | Post-fix observation target |
| --- | --- | --- |
| Clock skew | Offset between each node and reference source | All nodes stay within threshold and remain stable |
| Time source availability | Percentage of time sync source is reachable | No lingering source-loss alerts |
| Config convergence | Time from publish until all nodes run target revision | Cluster converges within published target |
| Config load error rate | Failed reload/parse attempts over total applies | Zero unresolved errors remaining |
| Scheduler lag | Delay between due time and actual start/completion | Backlog clears per policy |
| Duplicate or missed job rate | Duplicate/missed jobs over total due jobs | Within business limits |
| Request success and latency | Success rate, p95/p99 latency by business flow | Returns to SLO within observation window |
| Retry and timeout rate | Retries/timeouts over total requests | No retry storms or abnormal timeouts |
| Data discrepancy | Difference between source and target after reconciliation | Zero discrepancies outside accepted exceptions |

SLOs must clearly specify measurement subject, time window, denominator, threshold, and valid cancellation exclusions. For example, a service may require all nodes to converge on the same config revision within an agreed duration while valid requests return to latency and success-rate SLOs post-fix. Specific thresholds must come from service requirements and baselines, never treating illustrative numbers as universal defaults.

Acceptance criteria should span multiple levels:

- **Technical:** clocks and configs across all nodes reach desired state; no unexplained drift.
- **Functional:** critical business flows operate properly under corrected time and config.
- **Data:** zero lost or duplicated transactions outside rules; residual work processed or classified.
- **Operational:** alerts, dashboards, runbooks, and rollbacks function; on-call can detect recurrences.
- **Stability:** metrics stay within limits across an adequate soak window and relevant calendar cycles.

## 9. Verifying RTO, RPO, and Recovery Evidence

RTO is the target time to restore service to an acceptable operating level. RPO is the target bound on acceptable data loss during recovery. When faulty time or configuration causes an incident, measure technical fix time separately from the time to resolve all business impacts.

A test timeline should record:

- Time discrepancy or faulty config was detected.
- Time mitigation began.
- Time the fix was applied.
- Time all nodes converged to valid state.
- Time business flows returned to SLO.
- Time backlogs, transactions, and data finished reconciling.

Do not stop the RTO clock just because the service passes a health check if users still cannot complete business operations. Teams must agree on what "service restored" means per SLO—for example, critical requests succeed, latency meets thresholds, and required data is accessible.

For RPO, identify which changes were durably confirmed before and during the incident, then compare against data after failover or restore. Timestamps alone may not suffice to prove data loss when the clock itself was under test. Use transaction IDs, sequence numbers, log offsets, event IDs, or reliable commit markers for reconciliation.

### Minimum Evidence Package

| Evidence | Contents to archive |
| --- | --- |
| Incident and test IDs | Scope, timestamps, owner, and scenario |
| Time state | Per-node offsets, sync sources, pre/post-fix status |
| Config state | Revisions, checksums, desired/effective state, and unconverged nodes |
| Logs and traces | Trace IDs, event IDs, sequence numbers, errors, and processing timestamps |
| Business data | Counts of records, transactions, jobs, and events pre/post-reconciliation |
| Operational metrics | Latency, error rate, retries, queue depth, scheduler lag, and alerts |
| Recovery timeline | Milestones for detection, fix, convergence, SLO return, and reconciliation completion |
| Criteria outcomes | PASS/FAIL per condition, exceptions, and remaining work |

The package must enable someone else to reconstruct the recovery process and verify conclusions. Avoid saving only dashboard screenshots without time ranges, filters, node IDs, or underlying data queries.

## 10. Common Mistakes When Confirming Recovery

- **Checking time on only one machine:** other nodes may remain skewed. Collect offsets and sync status across the full scope.
- **Using wall clocks to measure timeouts:** clock adjustments distort measurements. Use monotonic clocks for durations.
- **Equating deploy success with effective config:** processes may not have reloaded or caches may remain stale. Read effective state from each component.
- **Ignoring residual backlog:** health checks are green yet schedulers and queues retain backlogs. Reconcile jobs and events by ID.
- **Replaying all tasks without checking state:** side effects can duplicate. Use idempotency and verify state before replay.
- **Measuring only technical fix time:** business flows may still fail or data remain unconverged. Measure until SLO and reconciliation criteria pass.
- **Skipping soak tests:** bugs surface only at midnight rollovers, token refreshes, or the next scheduler tick. Observe long enough to cover relevant cycles.
- **Skipping post-fix failover tests:** standby nodes may retain stale configs. Verify state on the newly promoted node.
- **Recording secrets in evidence:** reports risk exposing credentials. Record revisions, checksums, and apply statuses instead.

## 11. Practice Exercise

An order-processing cluster has five nodes. One node's clock runs ahead of the rest; afterward, operations updates timeout settings and scheduler intervals. The new config has been published, yet one worker still reports the old revision. During the fault window, some due jobs were missed and some client requests timed out.

Draft a recovery verification plan and answer:

1. What evidence is needed to confirm all five nodes synchronized time within the service threshold?
2. How do you distinguish configuration saved in the central store from the configuration actively used by workers?
3. Which tasks and timed-out requests must be inspected before replay to prevent duplicate orders or side effects?
4. Which business flows must be tested after fixing timeouts and the scheduler? State at least one test for delayed jobs and one test for timed-out requests.
5. Which milestones must be recorded to prove RTO was met? Which identifiers verify RPO and data integrity when one node's timestamps are untrusted?
6. Which cycles should the soak test cover to catch bugs that trigger only at day boundaries, token refreshes, or scheduler runs?

A sound plan must establish criteria upfront, verify every node, confirm effective configuration, drain backlogs controllably, reconcile data, and archive the recovery timeline. If one worker has not converged or business impacts remain unresolved, recovery status must stay marked incomplete.

## Conclusion

Verifying recovery after fixing time or configuration requires checking technical state, application behavior, and data integrity together. Clocks must synchronize within appropriate bounds; configurations must converge and actually take effect across all components; schedulers, timeouts, tokens, leases, caches, and dependencies must behave correctly. Residual work must be inspected, replayed, or compensated idempotently. Finally, soak tests, failovers, SLIs/SLOs, and transaction/event evidence must prove the system returned to acceptable service levels within RTO/RPO targets.
