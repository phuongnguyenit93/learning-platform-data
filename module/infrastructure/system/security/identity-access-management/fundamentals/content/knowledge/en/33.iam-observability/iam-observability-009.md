# Provisioning backlog — Pending identity provisioning work

## 1. Backlog reflects the gap between requests and actual state

In IAM, provisioning is the process of creating accounts, updating attributes, syncing groups, or granting permissions at target systems according to approved state. Identity lifecycle flows must also execute the reverse direction: removing groups, revoking permissions, disabling, or deleting accounts when access conditions are no longer met.

**Provisioning backlog** is the set of work items accepted by the system for execution that have not yet been resolved per defined completion criteria. In this lesson, backlog includes both provisioning and revocation; dashboards must separate operation types to reflect their differing impacts.

For example, a new employee is approved for application access, but the account is not created because a connector failed. This is a delay in enabling work. An offboarded employee whose permission-removal job at an application remains unfinished creates a window where old permissions may still exist. Both items sit in the backlog, yet do not share the same priority.

Observing backlog helps IAM teams answer three questions: how many changes remain unfinished, how long have they been waiting, and which changes create the greatest impact? A single queue-depth number usually cannot answer all three.

The status names, metrics, and schemas below form an illustrative monitoring model. They are not universal standard SCIM states or mandatory field names of any IAM product.

## 2. Defining the unit of work before counting

### 2.1. One user can generate multiple work items

One HR change may require creating accounts in three applications and adding memberships to two groups. There may be five execution work items, even though only one person is involved. Conversely, one group-sync work item can affect many members.

Therefore, state the dashboard unit explicitly:

| Measurement unit | Meaning | Interpretation limitation |
|---|---|---|
| Logical work item | One specific desired change at one target system | Not equivalent to number of affected people |
| Unique identity | Number of identities with at least one pending item | Does not show how many changes one person is missing |
| Business request | One access request or lifecycle event may spawn multiple items | Can mask a single failing execution branch |
| Execution attempt | Each time a connector sends a processing request | Retries can inflate this number without new work |
| Message in queue | Transport unit of queue infrastructure | May include duplicates, in-flight messages, or off-queue items |

In the rest of this lesson, the primary unit is the **logical work item**. Each work item has a stable identifier across retries. Attempts have their own `attempt_id` for investigation, but must not turn into multiple distinct backlog items.

Work identifiers must properly distinguish tenant, identity, target system, operation, permission resource, and change version. A user–application pair alone is insufficient: one person can simultaneously need an attribute update and a specific permission removal at the same application.

### 2.2. Start and end boundaries

A useful definition starts counting execution backlog once a change is approved and durably accepted for processing. Requests still awaiting manager approval are measured by a separate approval backlog. If an organization chooses to start from when a user submits a request, label it explicitly as end-to-end process time and do not compare it directly to execution latency from the earlier definition.

A work item is considered complete only when it meets published criteria. For instance, completion criteria for group removal might be that the connector reports success and a target-state check confirms the user is no longer in the group. Verification depth must match API capabilities and risk; do not assume every connector provides the same guarantee.

Pulling a message off a queue, finishing an HTTP request, or receiving an acknowledgment does not necessarily satisfy completion criteria. With asynchronous APIs, HTTP `202 Accepted` only indicates the request was accepted for processing, not guaranteed completion. Use the result-tracking mechanism the API provides. [RFC 9110, Section 15.3.3 — 202 Accepted](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3).

For permission revocation, specify which state is verified: account disabled, group membership removed, or specific entitlement deleted. These do not by themselves prove all previously issued login sessions or tokens became invalid immediately. If policy requires session revocation, track that obligation separately and verify within the target system's capabilities.

## 3. Counting work items no longer in the main queue

### 3.1. Illustrative state model

| Logical state | Meaning | Still in unresolved backlog? |
|---|---|---|
| `READY` | Eligible, waiting to be processed | Yes |
| `RUNNING` | Executing or awaiting outcome verification | Yes |
| `RETRY_WAIT` | Waiting until next scheduled retry | Yes |
| `BLOCKED` | Waiting on data fix, connector permission, or dependency | Yes |
| `DEAD_LETTER` | Exhausted automatic retries, awaiting accountable handling | Yes |
| `SUCCEEDED_VERIFIED` | Reached completion criteria | No |
| `CANCELLED_VALIDATED` | Valid cancellation decision with recorded evidence | No |
| `SUPERSEDED_VALIDATED` | Validly replaced by a newer state or work item | No |

Each work item belongs to exactly one state at a given time. In this model:

```text
Unresolved backlog = READY + RUNNING + RETRY_WAIT + BLOCKED + DEAD_LETTER
```

If a product calls a state `FAILED`, determine whether the work item was truly resolved or merely stopped retrying automatically. Moving a permission-revocation request into a dead-letter queue does not make the permission at the target vanish. Thus, dashboards must maintain visibility into unresolved obligations even when the scheduler stops running them.

Do not add raw queue message totals to logical work-item totals: the two sources can reflect the same work and double-count. Queue metrics explain infrastructure; durable work-item states track business obligations.

### 3.2. Balancing inflows and outflows

Within the same scope and work-item unit:

```text
B_end = B_start + A - D - C

A: new logical work items admitted during the interval
D: work items reaching completion criteria during the interval
C: work items validly cancelled or superseded during the interval
```

Retries of the same work item only transition state within the backlog and do not increment `A`. When an old work item is superseded by a new one, explicitly record closing the old item and admitting the new one; do not delete history to shrink backlog numbers.

If the system allows reopening closed items, there must be a corresponding addition or a new work item per contract. The balance formula is meaningful only when every transition across the backlog boundary is fully recorded.

For example, starting the hour with 120 items, admitting 80 new items, completing 60, and validly superseding 10:

```text
B_end = 120 + 80 - 60 - 10 = 130 items
```

The backlog grew by 10 items. Looking only at 60 completions, an operator might think the system is working well and miss that unresolved work is accumulating. Conversely, backlog shrinking due to cancellations must be distinguished from backlog shrinking due to successful execution.

## 4. Set of metrics to observe together

### 4.1. Volume, age, and throughput

| Metric | Interpretation | Purpose |
|---|---|---|
| Unresolved backlog | Logical work items in pending states | Observes scale of unfinished work |
| Backlog by state | Separates ready, running, retry, blocked, dead-letter | Identifies where items are stuck |
| Backlog item age | Current time minus initial admission time | Detects neglected requests |
| Overdue items | Unresolved items whose deadline has passed | Prioritizes by business commitments |
| Admission rate | New logical work items per unit time | Measures incoming load |
| Completion rate | Items meeting completion criteria per unit time | Measures actual resolution capacity |
| Retry rate or count | Retries and items requiring retries | Detects recurring errors, rate limits, or overload |
| Completion latency | Completion time minus admission time | Measures duration of finished items |
| Source data freshness | Last successful read or sync timestamp of source | Detects changes not yet ingested into pipeline |

Item age must be measured from initial admission. Resetting the age clock on every retry can make a request failing for three days always look like it has only waited one minute.

Track the oldest item and age buckets, such as under 5 minutes, 5–15 minutes, 15–60 minutes, and over 60 minutes. These buckets are examples only; design them around service targets and actual operation types.

Latency of completed items and age of pending items are complementary views. Measuring only percentiles of completed items can make numbers look great while a group of hard items stays stuck. Likewise, do not treat current backlog age as if it were known completion latency.

### 4.2. Slicing by risk and target system

At minimum, separate creation, update, and revocation operations; human accounts, privileged accounts, and workload identities; and individual target systems or connectors.

A revocation backlog on a sensitive application may warrant immediate response even with a single item. Conversely, a planned onboarding wave can create a large creation backlog while staying within acceptable deadlines. Volume does not replace risk context.

In multi-tenant systems, analysis must preserve tenant boundaries and viewer permissions. Do not use email, account name, `work_id`, or tokens as high-cardinality metric labels that grow per work item. Keep item identifiers in access-controlled logs or query stores while aggregating metrics over bounded dimensions.

## 5. Illustrative data and queries

### 5.1. A work-item record

```json
{
  "work_id": "work-demo-1048",
  "request_id": "lifecycle-demo-73",
  "tenant_id": "tenant-demo",
  "subject_key": "subject-pseudo-42",
  "target_system": "finance-app",
  "operation": "remove_group_membership",
  "desired_version": 19,
  "state": "RETRY_WAIT",
  "accepted_at": "2026-10-12T02:00:00Z",
  "deadline_at": "2026-10-12T02:10:00Z",
  "attempt_count": 3,
  "next_attempt_at": "2026-10-12T02:08:00Z",
  "last_error_class": "target_rate_limit",
  "environment": "production"
}
```

`accepted_at` stays constant across retries. `desired_version` lets the item be reconciled against the desired state version; this field alone does not guarantee execution ordering. Processors still need current-version checks and proper orchestration before applying changes.

Do not store connector credentials, access tokens, passwords, or full payloads containing sensitive data in metrics or alert notifications. Detailed logs should contain only necessary data and be protected by access control, purpose limitation, and retention rules.

### 5.2. Backlog snapshot query

The following PostgreSQL query assumes table `provisioning_work` holds exactly one current-state row per `work_id`. Timestamp columns use timezone-aware types. This is a monitoring read example, not a provisioning execution command.

```sql
SELECT
    target_system,
    operation,
    COUNT(*) AS unresolved_work,
    COUNT(*) FILTER (WHERE state = 'READY') AS ready_work,
    COUNT(*) FILTER (WHERE state = 'RUNNING') AS running_work,
    COUNT(*) FILTER (WHERE state = 'RETRY_WAIT') AS retry_work,
    COUNT(*) FILTER (WHERE state = 'BLOCKED') AS blocked_work,
    COUNT(*) FILTER (WHERE state = 'DEAD_LETTER') AS dead_letter_work,
    MAX(EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - accepted_at)))
        AS oldest_age_seconds,
    COUNT(*) FILTER (
        WHERE deadline_at IS NOT NULL
          AND deadline_at < CURRENT_TIMESTAMP
    ) AS overdue_work
FROM provisioning_work
WHERE environment = 'production'
  AND state IN (
      'READY', 'RUNNING', 'RETRY_WAIT', 'BLOCKED', 'DEAD_LETTER'
  )
GROUP BY target_system, operation;
```

If the source table is an event history rather than current state, derive the latest state of each work item before counting. Counting every historical `RETRY_WAIT` event turns retry counts into pending work items.

The query above returns no rows for groups with zero pending items. The presentation layer must combine the list of monitored connectors with collection-health signals to distinguish 0 from no data. In multi-tenant systems, query filters and data permissions must also restrict results to authorized tenants.

A real product may have logs with different semantics than the model above. For instance, Microsoft Entra provisioning logs show identity, action, source system, target system, and event status. Map those fields into the organization's work-item definition rather than treating one log line as automatically equal to one pending obligation. [Microsoft Learn — User provisioning logs](https://learn.microsoft.com/en-us/entra/identity/monitoring-health/concept-provisioning-logs).

## 6. Reading an operational scenario

Continuing the example with 130 items at the end of the hour, the snapshot breaks down as:

| State | Work items |
|---|---:|
| READY | 50 |
| RUNNING | 10 |
| RETRY_WAIT | 35 |
| BLOCKED | 20 |
| DEAD_LETTER | 15 |
| Total unresolved | 130 |

Suppose this total includes 8 overdue permission-revocation items. That is a slice by operation and deadline, not 8 additional items to add to 130. Analysis should prioritize identifying the accounts, permissions, and applications affected by that overdue group.

If operations only increases executor count, the 35 items waiting to retry due to rate limits may continue getting rejected. The 20 items blocked by bad attribute mappings also will not be resolved by adding compute. Distinguish lack of throughput from data errors, permission errors, or target-system limits.

In a simplified model, if there are 130 pending items, the system completes 30 items/minute and admits 20 new items/minute, the net drain rate is 10 items/minute. Estimated drain time for the current backlog is:

```text
Drain time ≈ 130 / (30 - 20) = 13 minutes
```

This estimate is meaningful only when processing capacity and arrival rate remain relatively steady, items have similar characteristics, and no group is blocked. It cannot promise recovery times for dead-letter items or a broken connector. When completion rate does not exceed admission rate, there is no finite drain time under this model.

## 7. Alerting and investigation

### 7.1. Impact-based alert design

An alert suite can include:

- Critical permission-revocation items past deadline per application policy.
- Oldest item age exceeding allowed duration for its operation group.
- Backlog growing continuously while completion rate trails admission rate.
- Pending items exist with zero completion progress over a defined monitoring interval.
- Blocked or dead-letter counts exceeding levels requiring intervention.
- HR source, directory, or connector no longer syncing successfully even if backlog displays low.

Conditions must link to owners, target systems, impact, and access-controlled investigation paths. Do not set a single generic threshold for all applications and treat counts below it as safe. Batch onboarding events can be annotated on dashboards, yet should not suppress alerts about overdue permission revocations.

### 7.2. Linking signals to hypotheses

| Observation | Hypothesis to check | Investigation direction |
|---|---|---|
| READY grows, little executor activity | Consumer stopped or insufficient processing capacity | Heartbeats, consumer config, leases, and schedules |
| RETRY_WAIT grows with rate-limit errors | Sending faster than target capacity or quota | Send rate, per-tenant limits, retry schedule, and backoff |
| BLOCKED grows after mapping change | Input data violates target contract | Mapping version, required attributes, and validation errors |
| Connector auth errors across many items | Expired credentials or changed integration permissions | Credential status and least-privilege permissions required for operation |
| Backlog at 0 yet new hires lack accounts | Source pipeline not detecting or ingesting changes | Watermarks, last source read, scope filters, and reconciliation |
| Only one target system shows rising backlog age | That system's connector or API has an issue | Target health, correlation logs, and job state |

These patterns guide investigation; they do not prove root cause automatically. Some platforms also actively throttle processing when an integration is unhealthy. Microsoft Entra, for instance, has a quarantine status for provisioning jobs when calls to the target system fail repeatedly; this is a signal to watch alongside backlog volume. [Microsoft Learn — Application provisioning in quarantine status](https://learn.microsoft.com/en-us/entra/identity/app-provisioning/application-provisioning-quarantine-status).

### 7.3. Recovering while preserving access decisions

Before replaying work items, confirm the root cause is fixed and the desired state is still valid. An access-grant item from yesterday may be obsolete after an offboarding event today. Blindly re-executing it can re-grant revoked access.

For timeouts, target state may be uncertain: the request succeeded and the response was lost, or the request never applied. Reconcile state or use API-supported idempotency mechanisms to avoid creating duplicate accounts or permission bindings. Do not assume an arbitrary idempotency key will be understood and enforced by every target API.

A sound recovery sequence is to identify affected items, verify current requirements, fix connector or data bugs, replay in bounded batches, and verify target state. For urgent revocations, manual action or temporary controls must follow approved procedures and still be reconciled back to the IAM system.

Do not purge queues or bulk-mark items successful just to shrink the backlog. When cancelling or superseding items, record the reason, deciding party or rule, and link to the current change. Items exhausting retries must still have an accountable owner for resolution.

## 8. Self-check questions

**The main queue has only 5 messages left, but 40 items sit in dead-letter. Is the backlog 5?**

Not under this lesson's definition. Count unresolved logical work items across all relevant states, deduplicated across sources, including in-flight and blocked items. The main queue reflects only part of the execution flow.

**Does one item retried 12 times create 12 new work items?**

No. That is one work item with multiple attempts. Attempt counts explain load and errors, while backlog still counts one unresolved obligation.

**Is backlog dropping from 1,000 to 0 enough to claim permissions are accurate across all apps?**

No. You must know whether the backlog dropped due to verified completions or due to cancellations, superseding, or data loss. Also check that the source pipeline is ingesting all changes and reconcile actual state at target systems.

**Why can one overdue revocation item matter more than hundreds of creation items?**

Because priority also depends on standing access, application sensitivity, and the impact of delayed revocation. Observing provisioning backlog must combine counts, age, deadlines, and risk so IAM teams bring actual state into alignment with current access decisions.
