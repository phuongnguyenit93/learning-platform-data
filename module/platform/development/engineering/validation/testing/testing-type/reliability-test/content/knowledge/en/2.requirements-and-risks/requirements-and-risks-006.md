# Recovery Time Limits and Acceptable Data Loss

When a service suffers a serious incident, two questions must be answered before designing a recovery plan: **how long can the service be down** and **how much data can be lost at most**. These two limits are expressed by RTO and RPO. They are testable business requirements as well as the foundation for selecting redundancy architectures, backup strategies, data replication mechanisms, and incident operating procedures.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, focusing on SLIs/SLOs, long-running tests, fault injection, failover, and post-incident recovery. The material helps define appropriate RTO/RPO, decompose them into technical requirements, assess risks when dependencies do not recover in time, and gather evidence showing targets are met.

## 1. RTO and RPO Answer Two Different Questions

### RTO — Recovery Time Objective

**RTO (Recovery Time Objective)** is the maximum outage duration an organization accepts before a service or business process must be restored to an agreed serving level.

RTO answers the question: *From the start of an incident, how much time at most do we have to bring the service back to a usable level?*

For example, the RTO for order intake is 60 minutes. When an incident occurs, the team must restore this function within 60 minutes, measured from the agreed incident start point and recovery criteria. Servers booting or health checks turning green alone do not prove the business function has recovered.

### RPO — Recovery Point Objective

**RPO (Recovery Point Objective)** is the maximum time interval of data an organization accepts losing when recovering from an incident. RPO is typically expressed as time backward from the incident point to the latest recoverable consistent data point.

RPO answers the question: *After recovery, how far behind the state immediately prior to the incident can data be at most?*

For example, RPO is 5 minutes. If the incident happens at 10:00, the latest restored consistent data point must be no earlier than 09:55 against the agreed reference mark. The team must verify which transactions were confirmed before 09:55 and which may require re-entry or reconciliation.

RTO measures how long the service is disrupted; RPO measures how much data may be lost. A system can restore service very quickly yet lose significant data, or preserve recent data yet take hours to bring the application back online. Therefore, both targets must be set and tested.

## 2. Distinguish Targets from Actual Results

RTO and RPO are **acceptable targets**, not figures that automatically reflect current capability. During drills, record separately:

- **Target RTO:** maximum duration approved by the business owner.
- **Actual RTO:** measured time from the incident start mark until the service meets recovery criteria.
- **Target RPO:** maximum acceptable data loss.
- **Actual RPO:** gap between the incident mark and the latest recoverable consistent data point.

A recovery plan passes when actual RTO does not exceed target RTO and actual RPO does not exceed target RPO, while data and functionality have passed verification. If either exceeds its threshold, the test fails even if the system eventually restarts successfully.

For example, target RTO is 60 minutes and target RPO is 5 minutes. A drill takes 48 minutes to reopen the business flow and restores consistent data up to 4 minutes before the incident. The result meets both targets. If the service returns after 35 minutes yet is missing 12 minutes of data, RTO passes but RPO fails.

## 3. Related Business Limits

RTO/RPO should be defined in the context of business impact. Several terms help fully describe continuity requirements:

- **MTPD (Maximum Tolerable Period of Disruption)** or **MAO (Maximum Acceptable Outage):** the maximum outage duration a business process can endure before consequences become unacceptable. An organization may choose one term matching its governance framework and must define it clearly.
- **MBCO (Minimum Business Continuity Objective):** the minimum service level required during an outage or while operating in fallback mode, such as accepting orders only while pausing analytics reports.
- **WRT (Work Recovery Time):** the time needed after technical systems recover to clear backlogs, reconcile transactions, re-enter data, or complete manual tasks. How the organization factors WRT into the overall plan must be defined clearly.

RTO must be shorter than the business process's maximum tolerable outage limit to leave buffer for verification and backlog catch-up. If RTO equals or exceeds MTPD/MAO, the recovery plan may finish technically yet arrive too late for the business.

For example, a process has an MTPD of 4 hours. The owner sets RTO to 2 hours to retain time for data checks, handling interrupted orders, and notifying stakeholders before hitting tolerance limits. This allocation is illustrative; each process must rely on a business impact analysis (BIA).

## 4. Determine RTO/RPO from Business Requirements

Do not choose RTO/RPO solely based on capabilities of existing technology. Start from processes, data, and consequences when service stops or data is lost.

### 4.1. Perform Business Impact Analysis

For each critical process, gather:

1. Users, departments, and systems depending on the process.
2. Impact of outage across different durations: a few minutes, one hour, one day, or longer.
3. Impact of lost, corrupted, exposed, or irreconcilable data.
4. Peak periods, contractual obligations, regulatory requirements, and processing deadlines.
5. Minimum functions that must run for the business to continue at an acceptable level.

Ask separately about disruption and data loss. An order might be re-accepted once service resumes, whereas a confirmed payment transaction losing its trail poses a different risk. Tolerance for data loss can differ among technical logs, regenerable analytics data, and business transaction ledgers.

### 4.2. Set Priority Tiers and Group Services

Not every function needs the same RTO/RPO. You can group by criticality, provided owners approve and criteria are explicit.

| Example tier | Functions | Possible requirements |
|---|---|---|
| Mission-critical | Authentication, payment, order persistence | Short RTO; very low or zero RPO if business cannot tolerate losing confirmed transactions |
| Important | Inventory lookup, delivery dispatch | May accept degraded mode or partial recovery; RPO depends on reconciliation capability |
| Supporting | Analytics reports, internal dashboards | Can tolerate longer RTO and rebuild data from authoritative sources |

This is only an example grouping, not a universal timing standard. One system can contain functions of varying criticality. Define clearly which functions recover first and what data level must be ready at each stage.

### 4.3. Approve Targets and Assumptions

Business owners, service owners, operations teams, and data teams must agree on targets. Specify the applicable incident scope, such as single-instance loss, single-region outage, logic bug corrupting data, or full environment loss. An RTO/RPO achieved in a single-node outage does not automatically hold in a full-region outage.

The requirements document should specify:

- Services and processes in scope.
- Measurement start milestone and RTO completion criteria.
- Reference data point and RPO measurement method.
- Minimum functions required to operate after recovery.
- Incident types, infrastructure assumptions, and dependencies.
- Who holds authority to decide switchover, recovery, and traffic reopening.

## 5. Define Measurements So They Are Testable

Without agreed timestamps and completion criteria, two teams can report two different RTO results for the same drill.

### 5.1. Measuring RTO

Let \(t_0\) be the agreed incident start time. Let \(t_r\) be the time when the service reaches an acceptable recovery level. Then:

\[
RTO_{actual} = t_r - t_0
\]

`Recovery time` must be based on business criteria, not just process state. For example, for an ordering service, mark recovery only when the API accepts valid requests, persists exactly one order, returns the right status, read-back data is consistent, and core flows meet defined latency/error thresholds.

To locate bottlenecks, break RTO into phases and record timestamps:

| Phase | Example activity |
|---|---|
| Detection | Monitoring fires alerts or users report failures |
| Assessment and decision | Confirm scope, choose failover or restore |
| Environment preparation | Provision infrastructure, access permissions, networking, and configuration |
| Data/service recovery | Promote replica, restore backup, apply logs, or deploy components |
| Verification | Check data integrity, business flows, and SLIs |
| Traffic reopening | Shift traffic partially or fully, monitor stability |

RTO should include every phase covered by the agreed recovery commitment. If a team reports RTO as just database restore duration while omitting detection, decision, verification, or traffic reopening, the figure understates how long users are actually impacted.

### 5.2. Measuring RPO

Let \(t_0\) be the incident mark and \(t_d\) be the timestamp of the latest recoverable consistent data point. Actual data loss interval can be expressed as:

\[
RPO_{actual} = t_0 - t_d
\]

You must use a **consistent**, readable, and reconcilable data point. A latest record existing in one table while missing a related record in another table is not a valid business recovery point.

For low-traffic systems, timestamp gaps can be large even when zero transactions were lost. Therefore, besides timestamps, use transaction IDs, sequence numbers, log positions, or verification markers to determine accurately whether transactions confirmed before the incident still exist.

Zero RPO means the target permits no loss of data within the defined scope. That requires proving every operation confirmed before the incident mark is restored accurately and consistently. Synchronous replication configuration alone is insufficient; verify write acknowledgments, quorum, commit semantics, and behavior under inter-node network splits.

## 6. How RTO/RPO Shape Technical Choices

Tighter targets typically demand more complex architecture and operations, yet no single technology fits every case. Teams must compare recoverability, cost, complexity, and protected failure modes.

| Option | Effect on RTO | Effect on RPO | Risks to test |
|---|---|---|---|
| Periodic backup and restore | Can be long due to provisioning, restoration, and verification | Depends on backup interval, retained logs, and backup completion time | Corrupted backups, slow restores, missing logs, inability to restore config or keys |
| Point-in-time recovery | Duration depends on replaying data up to the target mark | Can shrink data loss if logs are continuous and complete | Missing logs, out-of-order logs, inconsistent recovery point |
| Asynchronous replication | Can fail over to replica quickly | May lose un-replicated recent data | Replica lag, loss of latest transactions, corrupted data replicated |
| Synchronous/quorum replication | Can switch quickly if election works | Can reduce or eliminate loss of committed data per system guarantees | Quorum loss, increased write latency, split-brain, or misunderstood commit acknowledgments |
| Standby or warm backup region | Usually shortens provisioning and startup time | Depends on data sync mechanism to standby region | Config drift, expired credentials, insufficient capacity, correlated fault hitting both regions |
| Manual recovery via runbook | Heavily depends on human speed and decision time | Depends on backup/replica and operator actions | Outdated docs, missing permissions, operator mistakes, single-person dependency |

Never infer RPO solely from backup frequency. If backups start every 15 minutes yet take 8 minutes to run, get delayed, or fail to finish, actual data loss can exceed 15 minutes. Measure the latest point in time truly recoverable, including transaction logs and consistent state.

Nor does replication replace backups. If a user accidentally deletes data or a logic bug writes bad data, that change can replicate nearly instantaneously. Recovering to a point prior to the bug may require immutable backups, point-in-time recovery, or copies isolated from the fault domain.

## 7. RTO/RPO Constraints Across Dependent Services

A service may fail to recover if a critical dependency recovers more slowly or related systems' data is out of sync. Map dependencies by business flow and distinguish mandatory dependencies from ones that can be temporarily bypassed.

For example, the ordering flow depends on authentication, the order database, payment, and the message broker. If the ordering flow RTO is 60 minutes while the database needs 90 minutes to restore, the end-to-end target is infeasible under the current plan. If analytics reporting needs 4 hours to recover yet sits off the order-processing critical path, it can recover later.

When multiple components must recover sequentially, total time on the critical path can dominate RTO. When steps run in parallel, do not mechanically sum all durations; measure actual execution timelines and dependency constraints. For cross-service related data, define a consistent recovery point or reconciliation workflow to avoid a half-old, half-new state.

Define clearly:

- Which components must recover first for the business flow to run.
- Which dependencies can use caches, queues, or degraded mode while waiting.
- Which data must share a consistent timestamp and which can be regenerated.
- How synchronization, message replay, and transaction reconciliation run when dependencies return.
- Behavior when only part of the system recovers or the standby region is also affected.

## 8. Design Tests to Verify RTO and RPO

RTO/RPO must be proven through drills with concrete data and timestamps. One test run only validates the tested scenario and configuration; state the scope clearly to avoid overgeneralizing conclusions.

### 8.1. Preparation

1. Select the business process and the owner approving RTO/RPO targets.
2. Select incident scenarios: node loss, region loss, storage corruption, configuration error, accidental deletion, or logic corruption.
3. Prepare verification data with clear identifiers and write timestamps; store the list of pre-incident confirmed transactions in an independent reference source.
4. Define \(t_0\), recovery criteria \(t_r\), how to find data point \(t_d\), and who records each milestone.
5. Verify runbooks, access permissions, backups, transaction logs, encryption keys, DNS, certificates, and recovery environment capacity.
6. Specify stop conditions, blast radius limits, and how to return the system to a stable state.

### 8.2. Execution and Measurement

During the drill, record events against synchronized clocks and keep correlatable logs. Measure detection, decision, preparation, restore/failover, verification, and traffic-reopening durations. For RPO, inspect the recovery point along with the last transaction confirmed before the incident; compare the expected list against actual data.

Testable situations may include:

- **Single-node loss:** verify failover, switchover time, in-flight transactions, and post-switchover write capability.
- **Lost connectivity to dependency:** check timeouts, retries, circuit breakers, queues, and recovery behavior when connectivity returns.
- **Loss of a deployment region:** recover in the standby region; check configuration, capacity, data, and routing.
- **Accidental deletion or data logic corruption:** recover to a point prior to the faulty operation; verify bad data does not continue propagating via replication.
- **Restore from backup:** restore into an isolated environment, apply logs if applicable, verify integrity, and rerun business flows.

### 8.3. Post-Recovery Verification

Conclude pass only when:

- Minimum functions per MBCO operate and key flows complete accurately.
- Actual RTO stays within the approved limit.
- Recovered data point is consistent and actual RPO does not exceed the target.
- No confirmed transactions are lost, duplicated, or left in an invalid state beyond defined bounds.
- Queues, replica lag, retries, and backlogs are handled per policy; the system does not degrade further after reopening traffic.
- Evidence including logs, metrics, traces, transaction lists, and timestamps is saved.

A process may pass RTO yet miss RPO, or vice versa. Report each objective separately and state root causes, such as long environment provisioning, overly old backups, missing transaction logs, replica lag, or lengthy manual verification steps.

## 9. Example: Setting RTO/RPO for an Ordering Service

Suppose an e-commerce platform has an ordering flow depending on authentication, order database, payment, and broker. Following business impact analysis, owners set hypothetical targets:

| Attribute | Illustrative target | Verification criteria |
|---|---|---|
| Order-intake flow RTO | 60 minutes | Order API works, orders persist accurately, and core flows meet SLI thresholds |
| Order data RPO | 5 minutes | Consistent recovery point no more than 5 minutes before incident; reconcile confirmed transactions |
| MBCO during recovery | Basic order intake and status lookup only | Recommendations and reports may pause |

Numbers merely illustrate requirement phrasing. Actual targets must rest on BIA and process owner approval.

In a database-node-loss drill, the incident starts at 10:00. The team detects it at 10:03, decides failover at 10:08, replica becomes ready at 10:15, verifies data and order-creation flow until 10:24, and reopens traffic at 10:27. Assuming recovery criteria include reopening traffic and completing checks, actual RTO is 27 minutes, under the 60-minute target.

Transaction reconciliation shows the latest recoverable consistent data point is 09:58. Actual RPO is 2 minutes, under the 5-minute target. However, if a transaction returned success at 09:59 yet is missing from post-failover data, the team must still investigate write confirmation semantics and business remediation; timestamps alone must not be used to ignore a lost confirmed transaction.

In another drill, the service resumes after 20 minutes yet recovered data reaches only 09:45. With an incident at 10:00, actual RPO is 15 minutes. This result passes the 60-minute RTO yet fails the 5-minute RPO. Replication strategy or transaction logging must be improved and the drill repeated for verification.

## 10. Report Requirements, Risks, and Evidence

A testable RTO/RPO requirement should have a clear structure:

| Field | Content to record |
|---|---|
| Process/service | Business flow name, owner, and functional scope |
| Incident scenario | Affected node, region, data, config, or dependency |
| Target RTO | Maximum duration, start milestone, and completion criteria |
| Target RPO | Maximum acceptable data loss, reconciliation source, and measurement method |
| Minimum service level | Functions that must run during recovery |
| Dependencies | Mandatory components, recovery order, and degradation capability |
| Recovery plan | Failover, restore, point-in-time recovery, or manual steps |
| Risks | Replica lag, corrupted backups, common-cause failures, missing permissions, insufficient capacity, wrong data |
| Evidence | Timestamps, logs, metrics, traces, reconciliation data, and business check results |

When reporting outcomes, state both target and actual measurements. For example: “Target RTO 60 minutes; actual RTO 27 minutes, measured from node loss until the order-creation flow reopened after verification. Target RPO 5 minutes; actual RPO 2 minutes, verified via transaction markers and reconciliation of confirmed orders.” If reconciliation data is missing or timestamps cannot be synchronized, mark the result as insufficient evidence rather than declaring a pass.

## 11. Common Mistakes

- **Setting RTO based on technology capability:** RTO must derive from business impact and be approved by owners.
- **Treating RTO as server boot time:** the service must pass business criteria and defined SLIs to count as recovered.
- **Treating backup schedule as RPO:** RPO is proven by the actually recoverable data point, not backup start cadence.
- **Assuming replication protects against all data loss:** logic bugs or accidental deletions can replicate; a plan to recover prior to the fault is needed.
- **Testing only failover:** failover does not substitute for testing backup restores, point-in-time recovery, or full-region loss.
- **Measuring only RTO or only RPO:** the two objectives are independent; evidence is required for each.
- **Omitting verification and traffic-reopening time:** results will fail to reflect when users can genuinely use the service.
- **Skipping cross-service consistency checks:** a restored database does not imply transactions across orders, payments, and brokers are aligned.
- **Using one drill result to generalize across all incidents:** limit conclusions to the tested scenario, environment, configuration, and data.

## 12. Test Completion Criteria

Before closing a drill, the team must confirm:

1. Target RTO/RPO have approved owners, scope, and measurement methods.
2. Incident mark, recovery mark, and consistent data point are recorded with reconcilable evidence.
3. Actual RTO and actual RPO are calculated separately and do not exceed respective targets.
4. Core business flows and minimum service levels work properly after recovery.
5. Data has been reconciled, including confirmed transactions, in-flight messages, and cross-service states.
6. Runbooks, dependencies, access permissions, configurations, and limitations discovered during the drill are updated for the next test.

RTO and RPO turn business continuity requirements into measurable, verifiable boundaries. When derived from business impact, backed by clear measurement milestones, mindful of dependencies, and tested across both failover and data recovery, teams learn how quickly the system recovers, how intact data remains, and which risks remain uncontrolled.
