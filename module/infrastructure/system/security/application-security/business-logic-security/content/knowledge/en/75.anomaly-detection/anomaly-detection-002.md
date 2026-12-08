# Anomalous transaction pattern — Detecting anomalous transaction patterns

## 1. Objectives and scope

Within the **Anomaly Detection** chapter, an *anomalous transaction pattern* is a transaction pattern that differs significantly from an appropriate reference behavior or expected business relationships. The difference may lie in amount, quantity, timing, sequence of operations, involved objects, or how multiple transactions combine.

An individual refund request may be valid on its own yet belong to a sequence worth examining: multiple amounts just below an approval threshold, multiple accounts submitting requests targeting one group of payment instruments, or an operator who just received permissions making a batch of changes. Conversely, a surge in transactions driven by a promotion may be completely legitimate.

After this lesson, learners can:

- Choose the transaction unit and event data suited to the detection question.
- Classify anomalous patterns by amount, frequency, state sequence, and relationships.
- Build features, time windows, and context-aware baselines.
- Handle retries, duplicate events, late-arriving events, and shifts in normal behavior.
- Turn detections into scoped responses with authorization checks and deduplication.
- Test both logic abuse scenarios and causes of false alerts.

**An anomaly is a signal for evaluation, not proof of fraud.** An anomaly score does not automatically equal the probability of fraud.

Mandatory invariants must still be protected by the backend: proper object-level authorization, valid state, sufficient approvals, no unauthorized price modification, and no duplicate processing of the same intent. Do not wait for an anomaly detector to catch a pattern before enforcing those rules.

OWASP emphasizes keeping rules and state transition controls on the server side in business logic security design. See the [OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

## 2. Running scenario: multiple near-threshold refund requests

Suppose a platform has a manual refund workflow. Under an illustrative policy, requests of 1,000,000 VND or more require an additional approval tier.

Over a short period, the system records:

| Observation | Hypothetical value | Question to investigate |
| --- | --- | --- |
| New refund requests | 18 distinct business intents in 5 minutes | Is this an unusual increase compared to a peer group? |
| Amounts | Multiple requests of 990,000 VND | Are there signs of splitting to evade the approval tier? |
| Objects | Multiple orders and accounts within the same tenant | Is there a common actor, instrument, or refund reason? |
| Operator | One operations account | Is this an authorized batch job or abusive behavior? |
| Timing | Outside this group's normal working hours | Is there an operational schedule or valid event explaining it? |

A single signal is not enough to draw a conclusion. A price of 990,000 VND might be a common product price; an operator might be working through an assigned backlog.

Even so, the combination of novel frequency, multiple near-threshold amounts, the same operator, and unusual timing forms a profile worth examining.

First, verify that "18 requests" means 18 new intents. If it is one request retried 18 times due to network errors, the pattern reflects a retry issue or API probing rather than 18 new refunds.

In all cases, the total refunded amount per payment must still be checked atomically. If policy imposes a cumulative limit, that limit must be enforced on the execution path even before the detector generates an alert.

## 3. Pattern groups to observe

### 3.1. Amount and ratio anomalies

Signals may include:

- Amounts much higher than historical values for the same transaction type.
- Multiple amounts repeatedly just below an approval threshold.
- A sharp increase in the share of refund value for a group of orders.
- Discount levels or adjustment quantities diverging from similar products.
- The relationship between value and quantity deviating from normal behavior.

Comparisons must use the same currency or a defined conversion rule. The integer 1,000 in two different currencies does not carry the same meaning.

Invalid negative amounts, disallowed currencies, or refunding beyond the refundable balance are input and business rule violations. They must be rejected directly; logging repeated violation attempts can provide an additional investigative signal.

### 3.2. Frequency anomalies

Frequency can be measured per operator, customer account, payment, order, instrument, or related group of objects.

Distinguish between:

```text
Number of API calls
Number of new business intents
Number of execution attempts
Number of committed executions
Number of transactions confirmed successful
```

A system may record many attempts but only one execution. Conversely, an abuser may create many new intents, calling each only once. Using the wrong counting unit causes the detector to miss abuse or emit false alerts.

Low frequency per account can still add up to a large total if activity is spread across many accounts. Therefore, counting solely by user ID is often insufficient.

### 3.3. Temporal anomalies

Patterns worth examining include:

- Transactions clustered into short bursts.
- Inter-operation intervals that are nearly uniform.
- Activity occurring outside the principal's normal schedule.
- Multiple high-risk operations immediately following a permission or contact detail change.
- Activity paced slowly over many hours to evade short detection windows.

Uniform pacing can result from legitimate automation, reconciliation jobs, or application schedules. Knowing the role, job schedule, and purpose is necessary rather than treating all mechanical activity as fraud.

Time windows must use an appropriate timezone and calendar rules. "After hours" in server UTC time may be normal business hours for the tenant.

### 3.4. State sequence anomalies

A sequence can be noteworthy even when each individual step is valid:

```text
Create request -> cancel -> reopen -> change target -> resubmit for approval
Grant new permission -> perform bulk actions -> revoke permission
Claim promotion -> cancel order -> reclaim promotion via linked account
```

Conversely, a forbidden transition—such as moving directly from unapproved to disbursed—must be blocked immediately by the state machine.

Distinguish three situations:

| Observed data | Possible meaning | How to handle |
| --- | --- | --- |
| Valid but rare sequence | Novel or risky behavior | Generate a contextualized signal |
| State transition attempt rejected by server | Potential abuse attempt or client bug | Log the attempt and rejection outcome |
| Invalid state durably persisted | Enforcement bug, bypass, or corrupted data | Investigate business integrity and contain impact |

Out-of-order events can also make a sequence appear to skip steps. Cross-check state versions and timestamps before drawing conclusions.

### 3.5. Relational anomalies

A relational detector can look for:

- Multiple accounts associated with the same payment instrument.
- One operator driving actions across multiple accounts.
- Multiple value sources converging onto one destination.
- One source fanning out to many destinations in a short period.
- Creator–approver pairs occurring at unusual frequencies.

Example investigation graph within an authorized tenant scope:

```mermaid
flowchart LR
    A[Account A] --> P[Payment instrument P]
    B[Account B] --> P
    C[Account C] --> P
    O[Operator O] --> A
    O --> B
    O --> C
```

The graph shows data relationships; it does not prove A, B, and C are the same person. A business, a household, or a legitimate proxy payer can produce similar relationships.

If business rules only allow refunding to the original payment method, the detector must not allow changing the destination just to "observe further." Destination constraints must still be enforced independently.

## 4. Event contracts must reflect the business

### 4.1. HTTP events differ from business events

HTTP logs are useful for seeing attempts, errors, and retries. To know what happened in the business domain, events with clear semantics are required, such as:

```text
REFUND_REQUEST_CREATED
REFUND_APPROVED
REFUND_EXECUTION_COMMITTED
REFUND_SETTLED
REFUND_FAILED_FINAL
REFUND_RESERVATION_RELEASED
```

Do not sum the amounts across all these event types as "total refunds." The same amount can appear at multiple lifecycle stages.

A `REFUND_REQUEST_CREATED` event does not prove funds were moved. A `REFUND_EXECUTION_COMMITTED` event describes a durably recorded execution intent in the system; the external outcome may still be awaiting confirmation.

### 4.2. Minimum data

An illustrative structure:

```json
{
  "eventId": "EVT-DEMO-81",
  "schemaVersion": 1,
  "eventType": "REFUND_REQUEST_CREATED",
  "tenantId": "TENANT-DEMO-A",
  "eventTime": "2026-11-22T02:10:00Z",
  "observedAt": "2026-11-22T02:10:02Z",
  "actorId": "OPERATOR-DEMO-7",
  "subjectAccountId": "ACCOUNT-DEMO-19",
  "aggregateId": "REFUND-DEMO-92",
  "stateVersion": 1,
  "orderId": "ORDER-DEMO-4",
  "paymentId": "PAYMENT-DEMO-8",
  "amountMinor": 990000,
  "currency": "VND",
  "instrumentRef": "INSTRUMENT-DEMO-5",
  "correlationId": "CORR-DEMO-31"
}
```

Under the currency convention in this example, VND is stored as integer dong. Multi-currency systems must define the minor unit and rounding rules for each currency.

Actor identity, tenant, and object relationships must come from an authoritative server source. A producer must not emit events for a tenant outside its scope merely by altering JSON fields.

`instrumentRef` is a managed reference, not a raw card number or full account details. Even pseudonymized identifiers may still relate to personal data; appropriate access controls, purpose limitations, and retention periods are required.

### 4.3. Producing events in the same business transaction

A transactional outbox writes the business state change and the intent to publish the event in the same transaction. If request creation rolls back, a corresponding success event must not be emitted.

The outbox or broker can still redeliver messages. Consumers must deduplicate by:

- **Event ID:** receiving the same transport event again.
- **Business event identity:** the same business change emitted under multiple different event IDs.

The second identity depends on the contract of each event type. For instance, if each transition emits only one event of that type, you can use tenant, aggregate, state version, and event type. Do not apply a single generic formula when one valid version can contain multiple events of the same type.

Genuinely distinct API calls can still be counted as multiple attempts. Deduplication must match the semantics of each feature, rather than stripping every retry from observation data.

## 5. Features must have clear definitions and denominators

Every feature should have a contract specifying: entity, event types, deduplication method, window, unit, data source, and missing-data handling.

| Feature | Illustrative definition | What to avoid |
| --- | --- | --- |
| Intent frequency | Count of distinct new refund request IDs in window per actor | Re-counting each time the broker redelivers an event |
| Total proposed amount | Sum of amounts of new requests, same currency | Summing both approved and settled amounts for the same refund |
| Distinct related objects | Distinct accounts or orders per actor | Treating every distinct ID as a distinct human |
| Instrument concentration | Distinct accounts associated with the same instrument in window | Treating shared linkage as conclusive proof |
| Near-threshold share | Near-threshold requests divided by total eligible requests | Using thresholds from another currency or policy version |
| Inter-operation interval | Time distribution between distinct intents | Inferring behavior from unsorted event arrival order |
| Post-permission-change sequence | Sensitive actions within interval after permission grant event | Ignoring actual granted permissions and scope |

### 5.1. Ratios must use compatible object sets

To measure the ratio of orders with a refund request, you can define a cohort of orders paid within a given period:

```text
refundOrderRatio =
  number of orders in the cohort with at least one refund request
  as of observation time
  /
  total eligible orders in the cohort
```

The numerator is a subset of the denominator. Keep the same eligibility criteria and observation horizon when comparing two cohorts.

Having 11 orders with refund requests out of 20 orders equals 55%; having 11 orders out of 1,000 orders equals 1.1%. Same absolute count, different meaning.

Do not take refund requests for orders from months ago, divide by orders paid in the last 5 minutes, and call it the "refunded order ratio." If using such an operational ratio for operational detection, name and interpret it accurately; it is no longer a ratio of a single order cohort.

A denominator of 0 requires an unscorable status—do not replace it with 1 to produce a seemingly valid ratio. Cohorts that are too new or have too few orders also need to reflect limited support.

### 5.2. Near-threshold amounts require knowing the active policy

Suppose an additional approval tier starts at `T`. A feature may count amounts in:

```text
T - delta <= amount < T
```

`delta` is an observation band defined by design, with the same currency and unit rules. You must know whether the threshold varies by time, role, or operation type.

A product commonly priced just below the threshold can naturally generate many such requests. The feature should be combined with order counts, actors, object relationships, history, and business purpose.

If policy requires summing amounts to prevent splitting, the server must enforce the cumulative limit in the execution transaction. The detector only adds visibility into abuse patterns or workflow bugs.

### 5.3. Amounts in different states must not be summed together

Keep them separate:

```text
requestedAmount:  proposed amount
reservedAmount:   amount reserved for execution
settledAmount:    amount confirmed refunded
releasedAmount:   reserved amount released
```

One lifecycle can pass through all four values without creating four refunds. An unknown status at an external provider must still be reconciled rather than automatically treated as failed and released.

For financial totals, specify clearly whether you are measuring flow over a period or balance at a point in time. Re-summing every balance-update event yields an incorrect total even if individual events are not delivered twice.

## 6. Building an appropriate baseline

### 6.1. Comparing against peer groups

A good baseline answers: "Normal for whom, in which activity, and during which period?"

Factors to consider:

- Tenant or authorized tenant group.
- Actor role: customer, operations, admin, system job.
- Transaction type, channel, product, and currency.
- Time of day, day of week, and business calendar.
- Account age, operating scale, and relevant history.
- Confirmed campaigns or batch jobs.

Do not apply the same count threshold to a small shop and a partner processing tens of thousands of orders. Nor assume a new account has a "normal behavior of 0."

Overly granular grouping leaves groups with too few samples. A tiered baseline can be used: individual history when data is sufficient, peer group when lacking, and a bounded starter policy otherwise. Record which tier is active and its support level.

Cross-tenant analysis must only be performed through services and data with appropriate access scope. Do not grant a support agent access to another tenant's records merely because the detector needs a reference statistic.

### 6.2. Median and MAD for a univariate example

For data with extreme values, the median and median absolute deviation (MAD) can be a descriptive option less skewed than the mean and standard deviation.

A modified Z-score formula:

```text
m   = median(x)
MAD = median(|x - m|)

modifiedZ = 0.6745 × (currentValue - m) / MAD
```

NIST presents this formula and its use for flagging potential outliers. It is a statistical screening technique, not a standalone anti-fraud policy. See [NIST/SEMATECH — Detection of Outliers](https://itl.nist.gov/div898/handbook/eda/section3/eda35h.htm).

An arithmetic illustration using new request counts across eight comparable windows:

```text
History:             2, 3, 3, 4, 4, 5, 5, 6
Median:              4
Absolute deviations:
                     2, 1, 1, 0, 0, 1, 1, 2
MAD:                 1
Current:             18

modifiedZ = 0.6745 × (18 - 4) / 1 = 9.443
```

The result shows 18 is far from the small historical set under examination. It does not mean the probability of fraud is 94.43%, nor does it prove there is enough data for automated enforcement. Eight windows serve only as an arithmetic example.

NIST mentions 3.5 as a rule of thumb for flagging potential outliers in this method. Do not copy it blindly as a blocking threshold for every transaction type; evaluate it against distribution, sample size, seasonality, and response impact.

### 6.3. MAD of 0 and sparse data

If historical values are all 0 or identical, MAD can be 0. The formula above can no longer be applied directly.

The system needs an explicit response: switch to another feature, fall back to a group baseline with sufficient support, or return an insufficient-evidence status. Automatically adding a tiny epsilon can cause a small change to produce an enormous score and create false certainty.

For sparse counts, zero-inflated data, or heavily skewed distributions, appropriate methods may differ from the univariate example. Multi-feature or relational models also require separate evaluation; the output remains a degree of deviation under the model, not automatically a fraud label.

### 6.4. Preventing the baseline from learning an attack

If the baseline updates too quickly from every new transaction, a prolonged abusive sequence can gradually become "normal."

You can version references, cap update rates, isolate periods under investigation, and compare against a stable anchor. Know which data feeds updates and who is authorized to accept changes.

Conversely, freezing a baseline forever causes false alerts when business operations legitimately shift. Incorporating promotional schedules or batch jobs into context must rely on authoritative sources, scope, and expiration; a self-declared note from an actor must not become an exemption from checks.

## 7. Time windows, late events, and replay

### 7.1. Fixed and sliding windows

Fixed windows might be `[09:00, 09:05)`, followed by `[09:05, 09:10)`. They are easy to aggregate but suffer from boundary effects.

A burst of activity around 09:05 can be split across two windows, keeping each half below the observation threshold even though the total over a few seconds is very high. A sliding window with an appropriate step or statistics over recent events helps observe behavior across boundaries.

Short windows capture spikes; long windows capture slow and distributed activity. Multiple window lengths can be used, but alert volume and state cost must be managed.

Overlapping windows can contain the same event. This is not a deduplication bug: each window answers a separate question. Do not sum their results into a single transaction total.

### 7.2. Event time differs from processing time

`eventTime` describes when the business change occurred. `processingTime` describes when the processor received and processed the data.

Apache Beam explains this distinction along with watermarks and late data. A watermark is an estimate of data completeness progress, not a guarantee that every event prior to that point has arrived. See [Apache Beam Programming Guide — Watermarks and late data](https://beam.apache.org/documentation/programming-guide/#watermarks-and-late-data).

Even without using Beam, the design still needs to settle:

| Issue | Rule to establish |
| --- | --- |
| Out-of-order data | Use state version and business time to reconstruct |
| Late within allowed lateness | Update window and evidence per chosen mechanism |
| Late beyond state retention | Route to reconciliation or backfill, do not silently drop |
| Implausible future timestamp | Check source and clock skew |
| Missing or interrupted source | Mark completeness, do not conclude "no anomaly" |
| Window outcome changes | Maintain revisions and history for alerts |

Client-supplied timestamps must not dictate event placement if a client can alter them to evade windows. Distinguish between server-verified timestamps and device-reported timestamps.

### 7.3. Late data must revise evidence in a controlled way

A window may produce an initial result and later receive additional events. The alert should stay linked to the same entity, rule, and time interval rather than spawning a new ticket on every update.

If new data lowers severity or reveals a counting bug, store a revision and reason for the edit. Do not silently erase traces such that operators cannot tell what data earlier decisions relied on.

Late-arriving historical data also does not automatically grant authority to trigger financial side effects in the present. Responses must evaluate current state and permissions rather than treating a past alert as a permanent execution order.

### 7.4. Replay and backfill require a dedicated mode

When replaying history to fix features or test a new version, separate simulation results from live detection.

Replay mode can generate evidence and evaluation metrics without automatically re-sending notifications, re-locking accounts, or issuing business commands. Promoting historical findings into live action requires a separate decision with checked scope.

Deduplication retention must match the system's retry, replay, and reconciliation windows. Evicting keys prematurely while old events can still reappear will artificially inflate counters.

## 8. Example relational pattern query

Suppose the event table is normalized and deduplicated according to the business contract. An illustrative query to find instruments linked to multiple accounts within a window:

```sql
SELECT
    tenant_id,
    instrument_ref,
    COUNT(DISTINCT subject_account_id) AS account_count,
    COUNT(DISTINCT aggregate_id) AS refund_request_count
FROM normalized_business_event
WHERE event_type = 'REFUND_REQUEST_CREATED'
  AND tenant_id = :authorized_tenant_id
  AND event_time >= :window_start
  AND event_time < :window_end
  AND instrument_ref IS NOT NULL
GROUP BY tenant_id, instrument_ref
HAVING COUNT(DISTINCT subject_account_id) >= :min_accounts;
```

Parameters are controlled inputs. The query only generates investigation candidates; it does not conclude a violation.

Understand what `instrument_ref` represents: original payment instrument, permitted payout destination, or another relationship. Do not merge distinct roles into one node merely because they share a string format.

When an instrument is missing, do not collapse all null values into "one shared instrument" creating false fan-in. If tokens vary across sources, use a managed mapping mechanism; do not ad-hoc match on partial card numbers or display names.

For large systems, avoid scanning full history per request. Maintain aggregates by key, window, and version; still control cardinality and resource limits so the detector itself cannot be overloaded.

## 9. Detection pipeline and processing consistency

An illustrative flow:

```mermaid
flowchart LR
    A[Business transaction] --> B[Outbox]
    B --> C[Source and schema check]
    C --> D[Normalize and deduplicate]
    D --> E[Features by entity and window]
    F[Versioned baseline] --> G[Pattern evaluation]
    E --> G
    G --> H[Versioned alerts and evidence]
    H --> I[Response policy]
    I --> J[Authorized and idempotent action]
```

Business authorization gates, state machines, transactions, and idempotency remain on the transaction processing path. The observation pipeline adds visibility into multi-step or multi-object patterns.

### 9.1. Java pseudocode for a windowed detector

The example below only illustrates a detector counting new requests per actor in a fixed window. `run.scopeId()` separates live processing from each replay run; repositories and policy functions are pseudocode.

```java
void processCreatedRefund(
        AuthenticatedProducer producer,
        BusinessEvent event,
        ProcessingRun run) {

    producerPolicy.requireAllowedTenant(producer, event.tenantId());
    eventSchema.requireRefundRequestCreated(event);
    eventTimePolicy.requireAcceptedForRun(event, run);

    transactions.required(() -> {
        var receipt = inbox.acceptUnique(
                run.scopeId(),
                event.eventId(),
                event.businessEventKey(),
                event.businessPayloadDigest());

        if (receipt.isDuplicate()) {
            return;
        }

        var window = windows.fixedWindowFor(event.eventTime());
        var key = FeatureKey.of(
                run.scopeId(),
                event.tenantId(),
                event.actorId(),
                event.currency(),
                window);

        var bucket = features.lockOrCreate(key);
        bucket.addCreatedIntent(
                event.aggregateId(), event.amountMinor());

        var baseline = baselines.forVersion(
                run.baselineVersion(), bucket.cohort());

        var finding = detector.evaluate(
                bucket.snapshot(), baseline, run.detectorVersion());

        var update = alerts.applyEvaluation(
                key, finding, bucket.evidenceReference());

        if (run.isLive()) {
            notifications.queueIfPolicyRequires(update);
        }
    });
}
```

`acceptUnique` must detect both redelivered events and the same business change emitted under a new ID, per the example contract. If an ID is reused with different business data, that is a conflict to quarantine and investigate, not a normal retry.

The digest uses normalized business data; do not include redelivery time, which would produce a different digest on every delivery. Each detector or run has its own namespace so one detector reading an event does not cause another detector to skip it.

`applyEvaluation` may create an alert, update an existing alert, or create nothing when criteria are not met. When late data alters the conclusion, updates must preserve corresponding revisions and evidence.

### 9.2. Receipts, features, and alerts must stay coordinated

In a single-database model, marking an event processed, updating counters, and writing results must commit or roll back together.

If the inbox is marked first and updating a counter in a separate system fails, retries may be skipped while the feature remains un-updated. If the counter is incremented first and the receipt is lost, retries may increment it again.

With stream processors or distributed stores, use the platform's checkpointing, state, and output mechanisms. Do not infer end-to-end "exactly-once" guarantees merely from a broker having a deduplication option.

External notifications also need an outbox or equivalent durable mechanism. Sending an email inside a database transaction will not unsend the email if the transaction rolls back.

### 9.3. Resource limits and lock scoping

Sliding windows, graph features, and large key spaces increase state overhead. Control retention time, entity counts, edge counts, and behavior under resource exhaustion.

If approximate distinct-counting structures are used to save memory, know their error bounds and impact near thresholds. Never use an approximation in place of an exact mandatory financial limit.

Do not let one tenant generate unbounded IDs that degrade detection for other tenants. Dropped data or degraded completeness must be reflected in the output; never return "normal" simply because the detector ran out of memory.

## 10. From alerts to safe responses

### 10.1. An alert is a contextualized record

An alert should contain:

- Pattern type and reason flagged.
- Tenant, entity, time interval, and detector version.
- Observed value, reference group, and baseline support level.
- References to related transactions, relationships, and state sequences.
- Completeness, deduplication, and late-data status.
- Potential impact, handling status, and owner.
- Evaluation change history.

Do not merely log `"anomaly score = 9.443"` and expect operators to guess what it means. State which feature was scored, its unit, and its reference scope.

Monetary amounts in alerts must be labeled: proposed, reserved, or settled. A large total of flagged requests does not automatically equal financial loss.

### 10.2. Responses proportional to impact and evidence

| Condition | Potentially appropriate response | Boundaries to maintain |
| --- | --- | --- |
| Novel pattern with weak evidence | Log, increase monitoring, or open a review case | Do not conclude confirmed fraud |
| Multiple consistent signals | Manual review or request verification | Bound to the specific object and intent |
| Pending request with significant risk | Hold narrowly per policy | Clear expiration and resolution owner |
| Mandatory rule violation attempt | Reject at backend and log attempt | Do not wait for an anomaly score threshold |
| Financial impact already occurred | Reconcile, contain further impact, handle incident | Do not assume external rollback is possible |

Do not lock every account sharing an IP merely because one relationship was flagged. Narrow responses to authorized objects and actions, accounting for legitimate sharing.

If automated responses are used, clearly define service permissions, active policy, and how to pause or revoke. A detector with read/observation permissions does not implicitly hold authority to alter balances, change roles, or reverse transactions.

### 10.3. Deduplicating alerts and actions

A logical alert identity may consist of:

```text
detectorVersion + tenantId + patternType
+ subjectKey + windowStart + windowEnd
```

This is an example for a windowed detector. Graph patterns or long sequences require a suitable identity. Overlapping windows can also be linked into a single case to reduce duplicate work for handlers.

An evidence update does not necessarily trigger a new notification. Define policies for initial notifications, severity escalations, and material updates. Each notification intent uses a stable key so retries do not re-send arbitrarily.

Response actions also carry their own identity, bound to:

```text
responseIntentId
alertId and related evidenceRevision
tenantId and targetScope
actionType
policyVersion
targetPreconditions
expiresAt
```

The execution service checks permissions, scope, current state, and the action receipt. Reprocessing an alert must not automatically trigger another lock, unlock, or financial adjustment.

If financial compensation is needed, create a request through an authorized business workflow with separate approval and idempotency. Do not let an "anomaly detected" callback directly adjust funds.

### 10.4. Late alerts do not rewrite decision history

An asynchronous detector may identify a pattern after some transactions have already executed. In that case, it cannot promise to have prevented every transaction in the pattern.

Distinguish detection for investigation from synchronous pre-commit checks. If a request must be evaluated before execution, the business path needs an explicit decision gate and timeout policy rather than firing an event and proceeding unconditionally.

## 11. Investigating the 18-request example in order of evidence

### Step 1: Verify units and completeness

Cross-check the 18 distinct request IDs, event types, actor, tenant, and timestamps. Verify whether they are retries, replays, or backfill data.

If there was only one intent emitted multiple times, fix the feature and update the alert. Revision history should clearly note the cause to avoid leaving false abuse labels on customers or staff.

### Step 2: Check legitimate contextual explanations

Check backlog schedules, task assignments, payment incident records, campaigns, and typical activity levels. Explanatory information must come from verifiable sources; a statement like "I was running a batch" from the person under investigation is not sufficient to close the case.

If an authorized batch exists, still verify exact scope, individual items, approver, and cumulative limits. Batch operations are not permission to bypass rules.

### Step 3: Inspect combined patterns

In the example, 18 amounts of 990,000 VND total 17,820,000 VND in proposed value. Label that accurately as proposed total; do not yet claim it as loss or funds moved.

Check whether the orders have corresponding original prices, share the same refund basis, who created and approved them, what instruments are involved, and whether any legitimate relationship explains the concentration.

### Step 4: Check actual state before responding

Classify requests as pending, reserved, accepted by provider, settled, or unknown.

Uncommitted requests may be held according to authorization and policy. For dispatched orders, real cancellation or reconciliation mechanisms are needed; do not flip an internal status to "cancelled" and claim funds cannot move.

### Step 5: Record conclusions and improve rules

Outcomes may be legitimate behavior, data bug, business control bug, or evidenced abuse. Record the source of the conclusion, the confirming party, and unresolved limitations.

If an approval-tier bypass bug is discovered, fix the business gate. Raising the anomaly score for that behavior does not fix the bypass.

## 12. Measuring effectiveness and operating the detector

Track multiple layers:

| Group | Example metrics | Context to include |
| --- | --- | --- |
| Data quality | Duplicate, missing, schema error, and lag rates | Source, tenant, outage duration |
| Support | Share of entities with usable baselines | Reference group and version |
| Detection | Pattern count, coverage of known scenarios, latency | Detector version, window, minimum-sample conditions |
| Alerts | Cases per 1,000 new business intents | Alert grouping method and denominator |
| Handling | Review time, duplicate alerts, case backlog | Handler capacity and permissions |
| Outcomes | Evidenced findings, false alerts, legitimate user friction | Label lag and conclusion source |
| Response execution | Duplicate actions, wrong scope, unknown outcomes | Intent identity and execution evidence |

Latency can be measured from when the pattern qualifies in business data to when the alert is created. State the definition clearly and track data-source lag separately from detector processing time.

Precision computed only on investigated alerts may not represent all alerts if the team only picks the most severe cases. Unresolved alerts are also not automatically false positives. Distinguish tentative, unknown, and confirmed results.

Test new versions on contextualized data and controlled replays. Test peak seasons, sparse data, source outages, and attack histories—not just a dataset with a few obvious extreme points.

A better version must be evaluated on both detection quality and operational impact. Reducing alerts by ignoring failing data sources can make metrics look better while degrading visibility.

## 13. Logic attack test matrix

| Scenario | Test data | Expected outcome |
| --- | --- | --- |
| Redelivered event | Same ID received multiple times | Does not inflate features or duplicate notifications |
| Same change, new ID | Two event IDs for the same business change | Deduplicated per event type contract |
| Same ID, different payload | Amount or object altered | Conflict detected, not silently overwritten |
| HTTP retry | Multiple calls for the same intent | Intent counter does not rise like multiple new transactions |
| Multiple real intents | Actor creates multiple distinct request IDs | Not erroneously deduplicated as retries |
| Different lifecycle stages | Created, approved, and settled for same refund | Not summed as three refunded amounts |
| Window boundary | Activity clustered just before and after fixed boundary | Multi-window detector reflects designed coverage |
| Late-arriving event | Adds data to a window that already has an alert | Updates evidence with revision; no arbitrary actions |
| Out-of-order events | Settled arrives before earlier event in pipeline | Does not infer skipped steps from arrival order alone |
| Slow activity | Spread across many hours | Long-window or relational detector evaluated separately |
| Value splitting | Multiple amounts just below threshold | Generates signal; mandatory cumulative limit still enforced by backend |
| Legitimate shared IP | Multiple accounts via corporate network | Does not treat relationship as proof of single person |
| Null instrument | Multiple events missing instrument reference | Not merged into a fake shared target |
| Wrong tenant | Producer or viewer uses another tenant ID | Blocked by authorization, no evidence leaked |
| Different currencies | Same numeric values in different currencies | Not aggregated or compared directly across units |
| MAD equals 0 | Constant or all-zero history | Returns defined status or fallback, not infinite score |
| Sparse history | New account or group | Uses appropriate reference tier, does not pretend strong baseline |
| Legitimate promotion | Confirmed scheduled and scoped transaction surge | Evaluated in context while keeping invariants intact |
| Prolonged attack | Repeated deviation across baseline update period | Tests baseline pull-along and detection mechanism |
| Historical replay | Re-run detector on old events | Isolated namespace, does not replay live side effects |
| Failure between inbox and feature | Stop processing at commit points | No lost updates or double-counted increments |
| Alert replay | Same case reprocessed | Does not re-execute the same response intent |
| Response permission revoked | Pending action loses execution eligibility | Stopped per policy with audit |
| Cardinality spike | Many new objects or edges | Protects resources, reports degraded state accurately |

Concurrency tests must have processes concurrently updating the same key or executing the same response intent. Serial tests only cover part of the retry problem.

For monetary or authorization rules, verify the final state as well: limits not exceeded, wrong objects untouched, and no duplicate executions created. An accurate alert does not prove the business logic is safe.

## 14. Key takeaways for implementation

Anomalous transaction patterns are built from semantically accurate data, peer-appropriate comparisons, and context-aware relationships. Rare values, high frequency, or concentrated graphs are signals to investigate; corroborating evidence is required before concluding the nature of the behavior.

A reliable design preserves event provenance, counting units, baseline versions, and alert history. Responses go through object-level authorization, valid state transitions, and idempotent intent identities. Business invariants remain enforced directly on the transaction path, keeping the system safe even when detectors lag, data is missing, or a novel pattern appears.
