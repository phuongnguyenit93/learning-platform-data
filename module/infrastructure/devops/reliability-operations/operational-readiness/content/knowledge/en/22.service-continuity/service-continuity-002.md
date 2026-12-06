# Distinguishing Component Recovery from Business Journey Recovery

After a production incident, dashboards may turn green once databases accept connections, pods are running, queues have consumers, and APIs return HTTP 200. However, users may still be unable to complete their tasks: orders have not been confirmed as paid, inventory has not been reserved, notifications have not been sent, data across systems is out of sync, or a transaction has been recorded twice. Individual component health is a necessary signal, but it does not prove that the service has recovered for users.

Component recovery restores an individual technical system to an operating state—for example, recovering a database, starting workers, or shifting traffic to a standby region. Business journey recovery confirms that an end-to-end process depended upon by users or business systems can complete with the right outcome, in the right order, and with consistent data. A journey may span multiple services, databases, queues, providers, and asynchronous processing steps; therefore, recovery must verify both the steps and the state across the entire path.

In DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, this is a core capability of service continuity. The learning module evaluates operational readiness before production, from ownership, SLI/SLOs, and system capacity to alerting, runbooks, and incident response. Teams must demonstrate that after failover, restore, or mitigation, users can complete critical journeys and data is neither missing, duplicated, nor stuck in intermediate states. Consequently, the Operational Readiness Review (ORR) must examine recovery criteria at both the component level and the business journey level.

## 1. Two Levels of Recovery

### 1.1. Component Recovery

Component recovery focuses on a single technical unit or failure domain. Examples:

- A database primary fails over to a replica and accepts connections.
- API pods are replaced and readiness probes succeed.
- The message broker comes back online and consumers can poll messages.
- The cache cluster is rebuilt and accepts read/write commands.
- A network route or DNS record is restored.
- An external provider reports that its service is operating normally.

These checks answer the question, “is the component working?”. They do not yet answer, “is the business process completing?”. A database may accept queries while the latest data has not replicated; a queue may accept messages while consumers cannot process them due to a schema mismatch; an API may return 200 on its health endpoint while real transactions continue to fail.

### 1.2. Business Journey Recovery

Business journey recovery verifies the outcome that users or downstream systems need to achieve. For example, for an order placement journey:

1. The user submits an order request.
2. The system authenticates and accepts the request.
3. Inventory is reserved or fulfillment availability is confirmed.
4. Payment is authorized or captured according to policy.
5. The order transitions to a valid state.
6. An event is emitted to warehouse or order fulfillment systems.
7. The user receives a consistent confirmation.

The journey is considered recovered only when critical steps can complete according to business rules, or an approved degraded mode allows users to continue within known limits. If the API returns success while payment state is unknown or inventory reservation is lost, the journey is still not fully recovered.

### 1.3. Relationship Between the Two Levels

Component recovery is the foundation for business journey recovery. A journey cannot work if an essential dependency has not recovered. However, individually healthy components may still fail to coordinate due to configuration, credentials, schemas, event backlogs, transaction states, or inconsistent data.

| Perspective | Component Recovery | Business Journey Recovery |
|---|---|---|
| Evaluation unit | Host, pod, database, queue, API, region | End-to-end user or business process |
| Core question | Is the component running and receiving traffic? | Can users complete their task with the right outcome? |
| Signals | Health checks, process state, CPU, connections, replication | Journey success rate, completion time, business state, reconciliation |
| Scope | One service or failure domain | Multiple services, data stores, and dependencies |
| Outcome | Component is ready to participate | Business process is restored or in an accepted degraded mode |
| Remaining risk | Downstream interactions, backlog, data, and transaction states | Business exceptions, incomplete transactions, and user impact |

### 1.4. Do Not Equate Health Checks with Business Readiness

A liveness probe indicates the process is alive; a readiness probe indicates the instance can receive the checked traffic type; synthetic checks can verify part of a flow. No single probe automatically proves the entire business journey is working.

Health check design should avoid triggering real side effects or creating uncontrolled transactions. For critical journeys, use synthetic transactions or managed test accounts, check state across required steps, and clean up test data per procedure. Synthetic results must be distinguished from real customer transactions.

## 2. Identifying Critical Business Journeys

### 2.1. Start from User Goals

List what users, customers, or downstream systems need to accomplish. Examples:

- Logging in and accessing authorized data.
- Creating, confirming, and tracking orders.
- Paying, refunding, or reconciling transactions.
- Sending and receiving critical messages.
- Receiving, processing, and closing support requests.
- Generating periodic reports or completing batches before cutoff.
- Synchronizing data between source and target systems.

Do not start with a server list and try to infer which business processes matter. Starting from the outcome users need to achieve identifies the exact services, data stores, queues, and providers on the critical path.

### 2.2. Define Start and End Points

Each journey needs:

- **Trigger:** action or event starting the journey.
- **Completion condition:** business state considered complete.
- **Failure condition:** error or state preventing journey completion.
- **Deadline:** latest point at which the outcome remains useful.
- **User-visible result:** what the user sees or the downstream system receives.
- **Owner:** team accountable for the end-to-end outcome.

For example, “the API returns HTTP 202” may only mean the request was accepted. The completion condition may be that the order is confirmed, payment state is clear, and the fulfillment event has been durably emitted. Do not define success at the initial step if users expect the final outcome.

### 2.3. Map Dependencies and Critical Paths

For each journey, diagram services, data stores, queues, identity, networking, and external providers. Mark:

- Synchronous components needed to return an immediate response.
- Asynchronous components needed to complete later steps.
- Authoritative data sources for each state.
- Dependencies that can fail over or be replaced.
- Points that create irreversible side effects.
- Points that can buffer, retry, replay, or reconcile.
- Shared failure domains such as regions, identity providers, networks, or control planes.

The dependency map must reflect both the data path and the control path. A service may still be running yet unable to retrieve secrets, certificates, or configuration from the control plane; the journey can still fail.

### 2.4. Classify Criticality

Not every journey requires the same level of recovery. Classify by user impact, financial, safety, legal, operational, and downstream dependencies. Example:

| Level | Characteristics | Recovery Prioritization |
|---|---|---|
| Critical | Losing the journey causes core disruption and major data/financial risk | Prioritize end-to-end recovery with clear RTO/RPO targets |
| High | Major impact, though a temporary workaround exists | Recover primary path and monitor workaround |
| Standard | Limited impact or can be deferred | Recover by dependency and capacity after critical flows |
| Best-effort | Can be delayed or skipped for a limited duration | Recover after critical paths stabilize |

Classification must be agreed upon by the service owner and business owner, not based solely on the technical importance of a single component.

## 3. Defining RTO, RPO, and Journey-Level Recovery Targets

### 3.1. RTO and RPO Do Not Apply Only to a Single Server

- **RTO (Recovery Time Objective):** target duration to recover a service or journey to a defined operating level after a disruption.
- **RPO (Recovery Point Objective):** maximum acceptable data loss, typically expressed as a data time interval.
- **MTPD/MAO:** maximum disruption duration the business can tolerate, as defined by the organization.
- **Service level objective:** quality/reliability target under operating conditions, which may include availability, latency, and completion rate.

A database having a 30-minute RTO does not mean the payment journey recovers in 30 minutes. The journey may also require API failover, credential recovery, queue replay, reconciliation, and payment provider verification. Journey-level objectives must include required steps and wait times between them.

### 3.2. Set RTO by Completion Condition

Clearly define when measurement starts and the completion condition. For instance, for an order creation journey, RTO may end when users can place new orders and orders affected during the incident have been triaged/reconciled. Measuring only until the API returns 200 ignores backlogs and incomplete transactions.

Multiple milestones can be used:

- **Technical restore time:** essential components are operational.
- **Traffic restore time:** traffic is served again at a controlled level.
- **Journey restore time:** the business journey completes with valid outcomes.
- **Backlog/data recovery time:** delayed tasks and data discrepancies are resolved or have an accepted plan.

These milestones distinguish “service reopened” from “business stabilized”.

### 3.3. RPO by Data Source and Business State

A journey may store data in multiple places with different semantics: transactional database, outbox, broker, cache, search index, and external systems. Identify which data is authoritative, which can be regenerated, and which requires reconciliation.

Database RPO does not automatically represent published events or side effects at external providers. If a payment provider has already captured funds while the database restores to an earlier point, the system may need reconciliation to identify transactions that occurred. Define RPO by business data and transaction state, not just a single store's snapshot.

### 3.4. Error Budgets and Degraded Operation

For some journeys, degraded mode may be acceptable within a window: for example, allowing reads while pausing writes, accepting requests into a durable queue for later processing, or using a fallback provider with limits. Degraded mode requires its own SLIs, time limits, appropriate user notifications, and criteria for returning to normal mode.

Do not count degraded mode as full recovery if core functions still cannot complete. Document which states are restored, which are restricted, and which business owner accepts the risk.

## 4. Designing Recovery Order by Dependency

### 4.1. Recover According to the Dependency Graph

Component restart order must follow dependency relationships and data states. A common order may be:

1. Restore foundational platform: network, DNS, identity, secrets, and control plane.
2. Restore data plane and authoritative data sources: storage, databases, replication.
3. Restore messaging and integrations: brokers, outbox publishers, consumer dependencies.
4. Restore foundational services and APIs by dependency.
5. Restore workers, schedulers, and batch jobs in business order.
6. Open traffic in a controlled manner and run synthetic/business validation.
7. Replay backlogs, reconcile, and resolve intermediate states.

This is a framework order; concrete architectures may differ. Some workers need to remain paused until database migrations, schema compatibility, or provider states are confirmed. Do not start all consumers immediately when the broker becomes healthy if old messages could trigger incorrect side effects.

### 4.2. Distinguish Control Plane and Data Plane

The control plane manages configuration, identity, policies, orchestration, or secret distribution; the data plane handles actual traffic and data. A system may keep its data plane running yet be unable to scale or replace instances when the control plane fails. Conversely, a healthy control plane does not prove the data plane can process requests.

Runbooks must identify which components need to recover first so other components can be managed, and how to operate safely if a control plane is not yet ready.

### 4.3. Verify Compatibility Before Reconnecting

After restore/failover, verify:

- Database, event, and consumer schemas and versions are compatible.
- Secrets, certificates, DNS, and endpoints point to the right environment/region.
- Replication lag and latest data state have been determined.
- Consumer offsets/checkpoints match data store state.
- Feature flags, routing, and configurations do not hold invalid temporary values.
- Provider idempotency references and transaction statuses can be queried.

Connecting incompatible components can corrupt data or create duplicates. Readiness needs verification steps before opening traffic.

### 4.4. Warm-Up and Traffic Ramp-Up

A healthy component may still be unable to handle full load immediately after failover. Caches may be cold, connection pools need warm-up, new replicas may lack full capacity, and autoscaling may take time. Ramp traffic gradually while monitoring latency, error rates, saturation, and business completion rates. Set stop/rollback thresholds before starting.

## 5. Recovering Data and Preserving Consistency

### 5.1. Authoritative Sources and Replicas

For each data type, identify the system of record, replicas, backups, caches, and derived stores. After restore, know which copy is authoritative and its corresponding point in time. Do not allow two regions to accept writes simultaneously unless conflict resolution mechanisms are defined.

### 5.2. Verify Replication and Failover

Before promoting a replica, determine replication lag, committed transactions not yet replicated, split-brain risk, and fencing. If partial write loss is possible, document the data window requiring reconciliation. Do not rely solely on a tool's “replica promoted” status.

### 5.3. Idempotency and Duplicate Side Effects

When replaying events or retrying tasks after a restore, the same business intent may be processed again. Consumers need stable idempotency keys, inbox/processed state, and rules for handling unknown outcomes. External side effects such as payments, emails, shipments, or provisioning must query status before resending if the previous outcome is unknown.

### 5.4. Reconciliation

Reconciliation compares state across systems to find missing, duplicated, or mismatched records. Checks may include:

- Record counts by state and time window.
- Sets of business keys at source and target.
- Monetary totals, quantities, or invariant aggregates.
- Outbox events published versus consumer applications.
- Provider transactions compared against internal states.
- Queues/DLQs and incomplete tasks.

Do not compare only total counts if records could substitute for one another. Choose appropriate keys, checksums, or invariants and maintain a process for handling mismatches.

### 5.5. Handling Intermediate States

A transaction may be in `PENDING`, `AUTHORIZED`, `CAPTURED`, `FULFILLMENT_PENDING`, or `UNKNOWN` state. After an incident, determine which states are valid and which require retry, compensation, or manual review. Do not blindly transition all pending records to success just to clean up dashboards.

## 6. Building SLIs for Business Journeys

### 6.1. Measure Completion Rate Instead of Only HTTP Success

An API may return HTTP 202 for every valid request, yet downstream workers may fail afterward. Therefore, SLIs are needed to measure the proportion of journeys completing within deadline and in a valid state.

Example:

```text
Journey completion rate =
  valid completed journeys within the time window
  -------------------------------------------------
  eligible journeys started within that window
```

Clearly define the denominator, exclude test/synthetic traffic if needed, and handle journeys that have not yet reached their deadline. Do not count legitimately in-progress journeys as failures prematurely.

### 6.2. Measure End-to-End Duration

Measure from trigger to completion condition, including queue wait, retries, and dependencies. p50/p95/p99 can be reported by journey type, while protecting cardinality and privacy when segmenting by tenant/user.

### 6.3. Measure Consistency and Backlog

Additional SLIs:

- Percentage of transactions in invalid states.
- Number of unresolved mismatches.
- Age of the oldest pending journey.
- Percentage of events applied within deadline.
- Duplicate prevention rate and unknown outcome rate.
- Backlog drain time after recovery.

Select signals that reflect business risk, not merely component uptime.

### 6.4. Assign Owners to SLIs

Each SLI needs an owner, data source, query/definition, cadence, alert thresholds, and a runbook. For cross-service journeys, designate an end-to-end owner accountable for the outcome alongside component owners who provide data and remediate their respective parts.

## 7. Recovery by State: Full, Degraded, and Partial

### 7.1. Full Recovery

Full recovery means critical journeys operate with normal semantics, SLIs meet criteria, data is consistent, and essential dependencies are ready. Remaining backlogs or exceptions must fall within defined limits or be tracked as follow-ups with owners.

### 7.2. Degraded Recovery

Degraded recovery allows a limited set of functions to operate to reduce impact. Examples:

- Allow reads only, pausing write operations.
- Accept requests into a durable queue while communicating delayed processing.
- Disable features depending on a failing provider while keeping independent features active.
- Switch to a fallback provider with restricted quotas or features.
- Defer non-essential reporting/batch jobs.

Degraded mode must be designed in advance with time limits, capacity limits, notifications, retained data rules, and exit conditions. Do not improvise a workaround with unclear semantics during an incident and default to calling it recovered.

### 7.3. Partial Recovery

Partial recovery is a state where only a subset of regions, tenants, routes, or functions operate. Clearly identify which groups are served and which are not, how to prevent misrouting, and how data is held for affected groups.

One healthy region does not mean the entire service has recovered if traffic remains throttled or cross-region data is unsynchronized. Reports must state the partial scope and the plan to recover the remainder.

### 7.4. Conditions to Return to Full Mode

Before re-enabling disabled functions, confirm dependencies have recovered stably, data is reconciled, capacity exists to handle backlogs, feature flags/configs have been reviewed, and the accountable person accepts the risk. Moving from degraded to full mode also requires monitoring and rollback capability.

## 8. End-to-End Journey Recovery Procedure

### Step 1: Declare Incident and Identify Journeys

Identify affected business journeys, severity, user impact, owners, and completion conditions. Determine which journeys take priority and whether an approved degraded mode applies.

### Step 2: Capture Initial State

Record SLIs, queue age, pending transactions, data replication state, provider status, and recent changes around incident time. Preserve evidence per runbook before taking actions that could erase traces.

### Step 3: Identify Critical Path and Dependencies

Use the dependency map to classify components that must recover first, components that can be deferred, and components with fallbacks. Identify shared failure domains and side-effect creation points.

### Step 4: Restore Platform and Data

Restore networking, identity, secrets, control plane, storage/databases, and messaging in the tested order. Verify versions, replication, fencing, backup points, and data sources of truth.

### Step 5: Restore Services and Consumers in a Controlled Way

Start services by dependency; keep consumers or schedulers paused if needed. Verify configs, credentials, endpoints, schemas, and health before opening traffic. Ramp load gradually.

### Step 6: Validate a Representative Journey

Run a synthetic transaction or controlled test flow. Verify the trigger, each intermediate state, completion condition, and downstream data. Do not just check that endpoints return success codes.

### Step 7: Replay Backlogs and Resolve Incomplete States

Identify messages safe to replay, ordering, idempotency, and deadlines. Classify poison messages, expired tasks, and unknown outcomes. Rate-limit replay so newly recovered dependencies are not overloaded.

### Step 8: Reconcile Data and Side Effects

Compare source/target, provider records, outbox/inbox, queues, and business states. Resolve mismatches via retry, compensation, or manual review per policy.

### Step 9: Verify SLIs and Expand Traffic

Monitor journey completion rate, end-to-end latency, error rate, pending age, mismatches, and saturation. Increase traffic in stages as criteria are met.

### Step 10: Transition to Monitoring and Close

The IC/service owner confirms full or degraded recovery, records remaining items, owners, and deadlines. Communicate appropriate status and hand off long-term items to problem/post-incident tracking.

## 9. Decision Matrix When Components Are Healthy but Journeys Are Not

| Observation | Possible Meaning | Next Step |
|---|---|---|
| API health green, journey completion low | API only checks process; downstream or business state failing | Run synthetic journey and follow traces/events |
| Database healthy, pending transactions rising | Consumer, outbox, or dependency not processing | Check event lag, workers, and state transitions |
| Broker healthy, backlog not shrinking | Consumer errors, partition skew, or dependency throttling | Check consume rate, retries, DLQ, and oldest age |
| Payment provider healthy, internal payment state unknown | Side effect may have succeeded while response was lost | Query provider reference and reconcile before retrying |
| Standby region serving traffic, data discrepant | Replication lag, split-brain, or incomplete cutover | Check source of truth, fencing, and data reconciliation |
| Queue drained, users still missing results | Messages dropped, logic bug, or final step incomplete | Compare journey IDs and business invariants |
| Synthetic flow passes, customers still failing | Test path not representative; segment/tenant or data differs | Segment by route, tenant class, region, and account state |
| Components healthy, latency still high | Warm-up, cold cache, saturation, or slow dependency | Ramp traffic, check capacity and end-to-end spans |

The decision matrix prevents on-call engineers from closing an incident just because health dashboards turned green.

## 10. Example: Recovering an Ordering and Payment Journey

Suppose a region outage disrupts the Order API, database primary, and message consumers. The database fails over to a replica; new pods run; the broker accepts connections. Component dashboards all turn green, yet customers still see orders in `PENDING`, some payments have unknown outcomes, and the warehouse has not received events.

### 10.1. Identify the Journey

The critical journey includes creating the order, reserving inventory, authorizing/capturing payment, confirming the order, and emitting the fulfillment event. The completion condition is that the order is in a valid state, payment state is determined, and the fulfillment event is durably emitted. The service owner and business owner agree this journey is high priority.

### 10.2. Check Components and Data

Operations verifies that the new database primary accepts writes, checks the replication point, and evaluates the possibility of final transactions not having replicated. The outbox table is inspected alongside message broker offsets. Consumers are not fully opened yet because schemas and transaction states must be verified before replay.

### 10.3. Handle Payment Unknown Outcomes

Several payment requests timed out before the Order service recorded the outcome. Do not immediately send another charge. Query the provider using the payment attempt ID, classify as `CAPTURED`, `AUTHORIZED`, `NOT_FOUND`, or `UNKNOWN`, then update internal state or route to manual review. This prevents double charging.

### 10.4. Replay Events and Reconcile

After verifying outbox and consumer compatibility, the team replays events in order at a controlled rate. Consumers use idempotency keys to skip already committed events. The team reconciles orders, inventory reservations, payments, and fulfillment events by order ID; mismatches are placed into an owned reconciliation queue.

### 10.5. Validate Journey and Traffic

Run a synthetic order with a test account, verify all states through fulfillment acknowledgement, and confirm no unintended real side effects occur. Then increase traffic in stages while monitoring completion rate, end-to-end latency, queue age, payment mismatches, and database saturation.

### 10.6. Decide Recovery State

If users can place new orders while a batch of older transactions still requires reconciliation, the service may be in partial/degraded recovery per policy. Declare full recovery only when completion conditions and data criteria are met; exception transactions must have owners, deadlines, and appropriate guidance for Support.

This example illustrates that component recovery has completed while business journey recovery still requires handling unknown outcomes, replay, reconciliation, and validation.

## 11. Journey-Level Observability and Alerting

### 11.1. Journey-Level Metrics

Track signals such as:

- Journey start count and completion count.
- Completion rate within deadline.
- End-to-end duration and percentiles.
- Pending journey count by age.
- Journey failure rate at each step.
- Count of transactions in unknown or invalid states.
- Mismatch count and unresolved mismatch age.
- Backlog drain rate after recovery.
- Synthetic journey success rate.

Do not put high-cardinality user IDs or transaction IDs into metric labels. Use controlled correlation references in logs/traces to investigate individual journeys.

### 11.2. Component Metrics Remain Necessary

Retain metrics for CPU, memory, connection pools, database replication, queue lag, consumer errors, and dependency latency. They help explain why journey SLIs changed. Dashboards should allow drilling down from a failing journey to related components.

### 11.3. Alert on Business Impact

Alerts can fire when journey completion rate drops, pending age exceeds deadline, mismatches rise, or a critical step stalls. Combine SLO burn-rate alerts with component alerts to identify both impact and root-cause clues.

Do not alert on every transient pending state if that is normal behavior for an asynchronous workflow. Define valid wait times, deadlines, and severities by journey type.

### 11.4. Recovery Dashboard

A recovery dashboard should show:

- Component health and dependency status.
- Journey completion rate, end-to-end latency, and pending age.
- Replication lag, data restore point, and reconciliation status.
- Queue depth, oldest message age, retries, and DLQ.
- Provider/third-party status and unknown outcomes.
- Traffic ramp, saturation, and error budget burn.
- Full/degraded/partial recovery state with owner.

## 12. Testing and Exercising End-to-End Recovery

### 12.1. Restore Testing Does Not Stop at Database Startup

After a backup restore or database failover, run queries verifying schema, data range, invariants, and transaction references. Continue verifying that the service can read/write, events can be emitted, consumers can apply them, and users complete the journey.

### 12.2. Dependency Failure Exercise

Simulate a critical dependency becoming unavailable, such as a payment provider or identity service. Verify degraded mode, timeouts, retries, circuit breakers, notifications, and conditions to return to full mode. Ensure a recovering dependency does not automatically trigger full traffic if data has not yet been reconciled.

### 12.3. Region Failover Exercise

Test DNS/traffic shifting, data replication, fencing, credentials, secrets, queue/consumer state, and standby region capacity. After failover, run synthetic business journeys and reconciliation. Measure both technical restore time and journey restore time.

### 12.4. Replay and Backlog Recovery Exercise

Generate a representative backlog, throttle consumers, restore the dependency, and replay at a defined rate. Verify ordering, idempotency, deadlines, DLQs, and downstream capacity. Measure drain time and journey completion rate after replay.

### 12.5. Partial Recovery Testing

Simulate only one region or one function recovering. Verify traffic routing, user messaging, data isolation, and how duplicate writes are prevented when the old region returns. Confirm on-call engineers can distinguish partial from full recovery on dashboards.

### 12.6. Exercise Pass Criteria

An exercise passes when:

- Components recover in order and within set targets.
- Critical journeys complete within RTO or an approved degraded mode.
- Data meets RPO and invariants are verified.
- Duplicates, missing events, and unknown outcomes are handled per policy.
- Backlogs drain within projected capacity.
- Journey-level SLIs return to target and hold throughout the verification window.
- Owners, decisions, and evidence are completely recorded.

## 13. Business Journey Recovery Runbook

The runbook should specify:

1. Affected journeys, owners, and completion conditions.
2. Severity, user impact, RTO/RPO, and approved degraded modes.
3. Dependency graph and critical path.
4. Recovery order for platform, data, messaging, services, and workers.
5. Conditions to pause/resume consumers and open traffic.
6. Checks for data source of truth, replication, and fencing.
7. Handling for unknown outcomes, duplicates, expired tasks, and DLQs.
8. Synthetic/business validation and permitted test accounts.
9. Reconciliation queries/reports, invariants, and approvers for mismatch resolution.
10. Journey SLIs, dashboards, alerts, and criteria for full/degraded/partial recovery.
11. Stop conditions, rollback, and escalation.
12. Communication to Support/stakeholders and handover of remaining exceptions.

Do not include credentials, customer data, or uncontrolled data-modification queries in runbooks. Reconciliation queries must be reviewed, scoped, and tested in a representative environment.

## 14. Evidence for Operational Readiness Review

| Item | Evidence to Prepare | Verification Method |
|---|---|---|
| Journey inventory | List of critical journeys, triggers, completion/failure conditions, and owners | Business owner confirms journeys reflect real operations |
| Dependency map | Services, data stores, queues, identity, network, and providers | Tabletop one failure domain and identify critical path |
| RTO/RPO | Targets at component and journey levels, measurement method | Exercise and measure technical/journey restore time, data points |
| Recovery sequence | Restore order, pause/resume, and traffic ramp | Execute recovery exercise with checkpoints |
| Data integrity | Source of truth, replication, backups, invariants, and reconciliation | Reconcile data after restore/failover |
| Idempotency/replay | Stable keys, inbox/outbox, replay, and DLQ policy | Replay duplicate/late events and verify side effects |
| Degraded mode | Restricted functions, time limits, capacity, and exit conditions | Exercise dependency outage and verify user journeys |
| Journey SLI | Completion rate, end-to-end latency, pending age, and mismatches | Synthetic transactions and dashboard queries |
| Runbook | Steps, stop conditions, owners, validation, and escalation | Another on-call runs tabletop without author guidance |
| Exercise results | Scenario, timeline, metrics, outcomes, and gaps | Review results with service/business/platform owners |
| Communications | User impact, status updates, and Support guidance | Exercise partial/degraded/full recovery notifications |

### 14.1. Readiness Criteria

Business journey recovery capability can be considered ready when:

- Critical journeys and completion conditions are defined.
- End-to-end owners and essential dependency owners are assigned.
- Dependency graph and recovery sequence are documented in runbooks.
- RTO/RPO are defined at appropriate levels and have been exercised.
- Authoritative data sources, replication, backups, and fencing are well understood.
- Handling exists for unknown outcomes, duplicates, replay, and reconciliation.
- Degraded/partial modes have limits and conditions to return to full mode.
- Journey SLIs measure end-to-end completion and latency, not just component health.
- Safe, reproducible synthetic/business validation exists.
- On-call knows when components have recovered yet the journey remains unmet.
- ORR evidence includes exercise results, gaps, owners, and remediation deadlines.

Evidence showing only healthy pods/databases/brokers without completing a representative journey and verifying data is insufficient to conclude business continuity is ready.

## 15. Component and Journey Recovery Checklist

### Identifying Journeys

- [ ] A prioritized list of critical business journeys exists.
- [ ] Each journey has triggers, completion conditions, and failure conditions.
- [ ] User impact, deadlines, and end-to-end owners are defined.
- [ ] Up-to-date dependency map and critical paths exist.

### Component Recovery

- [ ] Recovery order for networking, identity, data, messaging, and services is defined.
- [ ] Health/readiness checks have clear scope.
- [ ] Replication, backup points, fencing, and compatibility have been verified.
- [ ] Consumers, schedulers, and traffic open in stages.
- [ ] Stop and rollback thresholds exist for ramp-up.

### Journey and Data Recovery

- [ ] Synthetic/business validation exists for critical journeys.
- [ ] Journey SLIs measure completion rate and end-to-end latency.
- [ ] Pending, unknown outcomes, and intermediate states are classified.
- [ ] Replay includes idempotency, ordering, and rate limits.
- [ ] Reconciliation checks keys, counts, aggregates, and invariants.
- [ ] External side effects are verified before retrying.

### Degraded Mode and Handover

- [ ] Degraded/partial modes have scope, time limits, and notifications.
- [ ] Conditions exist to return to full mode.
- [ ] Remaining backlogs and mismatches have owners, deadlines, and dashboards.
- [ ] Stakeholders/Support receive accurate recovery status.
- [ ] Incident records include evidence and decisions.

### ORR and Exercises

- [ ] Component-level restore/failover has been exercised.
- [ ] At least one end-to-end business journey has been exercised.
- [ ] Technical restore time and journey restore time have been measured.
- [ ] RPO and reconciliation have been verified.
- [ ] Replay/backlog and degraded recovery have been exercised.
- [ ] Findings have owners and remediation deadlines.

## 16. Common Mistakes

**Closing incidents when health checks turn green.** Components may be running while journeys remain incomplete. Verify completion conditions and business SLIs.

**Defining success by HTTP 200/202.** The API may only be accepting requests. Track final states and asynchronous tasks.

**Testing only database restores.** Journeys also depend on queues, services, credentials, providers, and reconciliation. Test end-to-end after restore.

**Opening all consumers as soon as the broker is healthy.** Old messages can cause duplicate side effects or out-of-order application. Verify schemas, idempotency, ordering, and data state before replay.

**Believing failover loses zero data.** Replicas can lag or miss final uncommitted/unreplicated transactions. Identify data points and reconciliation requirements.

**Treating queue drain as business completion.** Consumers may ack messages while business logic fails or downstream state remains un-updated. Verify end-to-end outcomes.

**Not checking provider unknown outcomes.** Timeouts do not prove side effects failed to happen. Query provider references before retrying.

**Having no defined degraded mode.** Ad-hoc workarounds can create corrupt data or wrong user expectations. Prepare modes, limits, and exit conditions in advance.

**Measuring only component RTO.** Journey recovery time can be longer due to replay, reconciliation, and validation. Measure both.

**Not assigning owners to remaining mismatches.** The service may reopen while exception transactions are forgotten. Every mismatch needs an owner, deadline, and closure criteria.

## 17. Sustaining Recovery Capability Across the Service Lifecycle

Business journeys and dependencies evolve as features, regions, providers, queues, authentication steps, or fulfillment workflows are added. Each change can alter the critical path, RTO/RPO, authoritative data sources, and failure handling. Service owners must update the journey inventory and dependency map alongside architecture and runbooks.

Periodically measure journey completion rate, end-to-end latency, pending age, reconciliation mismatches, and backlog drain time. After every incident, compare technical restore time with journey restore time to identify where time was spent in data recovery, replay, provider verification, or business validation. Update targets and capacity based on real evidence.

Exercises should not stop at component failover. Exercise a user completing a representative journey after restore, a transaction with an unknown outcome, a queue backlog requiring replay, and a partial/degraded state. Store evidence, decisions, reconciliation data, and action items. When architecture or dependencies change, re-run relevant exercises before treating old procedures as valid.

The service owner is accountable for end-to-end outcomes; component owners restore and verify individual systems; the data owner defines sources of truth and reconciliation; the platform/operations owner coordinates recovery order and capacity; the business owner accepts degraded modes and business exceptions; the incident commander coordinates decisions and communications. These roles must have clear points of contact in the handover record.

Successful recovery does not merely mean technical components are running. It means users or downstream systems can complete their journeys with accurate results, verified data, and accountable owners for any remaining exceptions. When an ORR evaluates both component recovery and business journey recovery, the organization has stronger grounds to make safe deployment, failover, and service handover decisions.
