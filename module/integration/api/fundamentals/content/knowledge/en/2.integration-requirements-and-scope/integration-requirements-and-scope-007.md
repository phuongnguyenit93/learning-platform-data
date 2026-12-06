# Clarifying Consistency Expectations and When Changes Become Observable

> **Chapter:** Defining Integration Requirements and Contract Scope  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

In an integration workflow, a change occurring in System A **does not mean** System B, a mobile app, or a support agent sees that change immediately. Gaps between **request intake**, **business completion**, **data synchronization**, and **observer visibility** cause subtle bugs: users update details yet still see old values; two apps return conflicting statuses; an action gets resent because the caller assumes it failed.

In `INTEGRATION_API_FUNDAMENTALS`, an API is treated as a **communication contract between systems**. Alongside request–response, data, HTTP, and error codes, the contract must specify **which changes count as committed**, **who can observe them**, **through which channel**, and **after how long**. This is the starting point for balancing consistency, reliability, performance, security, and compatibility with integration needs.

After this lesson, you will be able to:

1. Distinguish consistency, data freshness, propagation delay, and change visibility.
2. Identify authoritative systems, data readers, and the exact point at which each change becomes visible.
3. Interpret guarantees such as read-your-writes, monotonic reads, strong consistency within a scope, bounded staleness, and eventual consistency.
4. Turn vague expectations like "must update immediately" into measurable, testable API contract terms.
5. Design intermediate states, notifications, queries, recovery paths, and operational monitoring for unsynchronized windows.

## 1. A Single Change Has Multiple Timestamps

Consider an e-commerce platform integrated with a carrier. At 10:00, a courier scans a parcel as "Delivered." The carrier records the event, fires a webhook to the platform, the order service updates its copy, and finally the buyer's UI displays "Delivered."

If the buyer opens the app at 10:00:05 and still sees "In Transit," is the API broken? **Not necessarily**: you must know what the contract promised about where the new status appears, by when, and under what guarantee.

| Milestone | What Happened | Who Knows for Certain? |
| --- | --- | --- |
| **T0 – Real-world event** | Courier scans parcel; handheld device may still be offline. | Device and operator; central system may not have received it yet. |
| **T1 – Source committed** | Carrier commits status to its authoritative data store. | Carrier; a suitably designed query there can read the new record. |
| **T2 – Information transmitted** | Webhook or message is dispatched to the retail platform. | Both sides have send/receive logs; business logic may not have applied it yet. |
| **T3 – Integrator applied** | Order service validates event and updates its status copy. | Order service and channels reading that copy directly. |
| **T4 – Display channel refreshed** | Caches, read APIs, or buyer UI load the new status. | Users reading through that channel. |

To express an expectation, state both **start milestone** and **end milestone**. "Update within 30 seconds" could mean T0 to T1, T1 to T3, or T1 to T4—very different commitments. If handheld scanners stay offline for hours, optimizing webhooks cannot deliver T0 → T4 in seconds.

### 1.1. Distinguishing Key Concepts

| Concept | Question | Interpretation |
| --- | --- | --- |
| **Consistency** | When concurrent reads/writes occur, which values may the system return? | Model governing read results relative to write history within committed bounds. |
| **Visibility** | To whom and through which interface has the change appeared? | May be visible on the source API before appearing in replicas, reports, or UIs. |
| **Freshness** | How recent a source state does the presented data reflect? | A copy may reflect an earlier source state; staleness measurement must be defined. |
| **Propagation delay** | How long from source commit until the recipient observes the change? | Covers transmission, queuing, processing, replica writes, caches, and UI refresh. |
| **Durability** | After acknowledging a write, does data survive failures as promised? | Distinct from whether every read channel sees it yet. |
| **Availability** | Can a channel serve requests during errors/network partitions? | May trade off against consistency guarantees or stale-read behavior depending on design. |

**Consistency does not mean "everywhere looks identical at every instant."** A consistency model is a concrete promise about observable behavior within a defined resource, caller, session, or system scope.

## 2. Consistency Guarantees Worth Knowing

The labels below describe types of guarantees; they **do not apply blanket-wide to an entire product**. An order creation API may guarantee immediate visibility of writes at the source, while an analytics API reads from a warehouse lagging by minutes.

| Level / Property | What Can the Caller Expect? | Usage Examples and Limits |
| --- | --- | --- |
| **Strong consistency / linearizability** within a defined object or operation scope | Each operation appears to take effect at a single point between start and completion; a read starting **after** a write finishes sees that write or a newer one, within the same guarantee scope. | Fits stock-reservation decisions to prevent overselling; can add coordination cost and affect availability during certain network faults. |
| **Read your writes** | After a session/caller writes successfully, subsequent reads within the guaranteed scope see that write or newer. | User edits address and reloads page; must specify session, caller identity, and read path. |
| **Monotonic reads** | Within a defined session scope, later reads never return an older state than earlier reads. | Switching replicas does not make a status page regress from v18 back to v16. |
| **Causal consistency** | Causally linked changes are observed in proper order; independent changes may appear in different orders. | "Order confirmed" notification should not appear ahead of the order creation it depends on within defined scope. |
| **Bounded staleness** | Read values may lag, yet within a defined bound by time or versions under specific measurement conditions. | Dashboard allowed to lag source by at most an agreed interval. |
| **Eventual consistency** | Absent new writes and assuming delivery/reconciliation operates per system assumptions, copies eventually converge. | Syncing delivery statuses via webhooks and read replicas; **does not imply a time deadline by itself**. |

These properties are not mutually exclusive checkboxes. A system can guarantee *read your writes* within a session while remaining *eventually consistent* across regions; a replica can promise bounded staleness under normal conditions and switch to explicit errors when bounds break.

### 2.1. Three Things You Must Never Infer

**(1) Receiving HTTP 2xx does not mean everywhere sees the new data.** `200 OK` or `201 Created` describes the call's contract outcome; freshness of other read APIs, caches, and third-party systems must be stated separately. `202 Accepted` typically indicates only intake for processing, not final completion.

**(2) A single database transaction does not create a cross-system transaction.** Committing in the carrier's DB does not mean the retail service applied the webhook. Cross-system outcomes require specifying transport, acknowledgments, recovery, and intermediate states.

**(3) Eventual consistency is not a promise of "done in a few seconds."** If the business needs a deadline, add a quantitative, conditional target and breach detection/handling. You cannot deduce seconds from the name of a consistency model.

## 3. Mapping Change Visibility End to End

Suppose a delivery event commits at the carrier. The retail platform uses webhooks, an order-status copy, and caching for client apps. This diagram illustrates one hypothetical design:

```mermaid
sequenceDiagram
    autonumber
    participant Carrier as Carrier
    participant Hook as Retail Platform Webhook
    participant Queue as Queue / Event Processor
    participant Order as Order Service
    participant View as Read API / Cache
    actor Customer as Buyer
    Carrier->>Carrier: Commit status DELIVERED (v17)
    Carrier->>Hook: POST shipment.delivered event (v17)
    Hook-->>Carrier: 202 Accepted - received for processing
    Hook->>Queue: Persist replayable event
    Queue->>Order: Apply event (id, version, status)
    Order->>Order: Check version and update copy
    Order-->>View: Emit cache refresh signal
    Customer->>View: GET delivery status
    View-->>Customer: DELIVERED, copy v17
```

Points to record in the contract:

- **Source of truth:** carrier owns actual delivery state; retail platform owns its display and domain copy.
- **Guarantee boundary:** webhook returning `202` confirms only a defined level of intake; updating the order is a separate downstream outcome.
- **Ordering:** `v17` is meaningful only when the carrier guarantees monotonically increasing versions per shipment; never compare versions across different shipments.
- **Read path:** cache may hold `v16` after the copy reaches `v17`; define refresh policies, tolerable lag, and behavior when cache invalidation fails.
- **Evidence:** event IDs, tracking numbers, source versions, and correlation IDs prove how far a change has progressed.

### 3.1. A Timeline That Can Mislead

The timestamps below are **purely hypothetical** to illustrate milestone differences:

| Time | Event | Status Buyer Might See |
| --- | --- | --- |
| `10:00:00` | Carrier commits `DELIVERED` at source. | Likely still `IN_TRANSIT`. |
| `10:00:02` | Webhook received and enqueued. | Likely still `IN_TRANSIT`. |
| `10:00:08` | Order service applies event and writes copy. | Direct replica read API may see `DELIVERED`. |
| `10:00:15` | App cache refreshes. | Fresh read API calls may see `DELIVERED`. |
| `10:00:45` | Open app polls or buyer refreshes manually. | Buyer sees `DELIVERED`. |

If the requirement states **"Order status API must reflect source within 30 seconds of carrier commit,"** this example passes at 15 seconds. Yet if the requirement states **"buyers with the screen open must see the new status within 30 seconds,"** this example **fails** because the UI updates at 45 seconds. The exact same pipeline yields opposite sign-off outcomes under two different commitments.

### 3.2. Observers and Read Channels Must Be Named Explicitly

"Data is updated" must bind to an **observer** and a **read path**:

| Observer | Read Channel | Expected Freshness to Clarify |
| --- | --- | --- |
| Carrier | Source API or internal workflows | Once committed, under what guarantee can source reads see it? |
| Order service | Internal copy | Is the copy applied before or after the webhook returns HTTP 2xx? |
| Customer support | Admin dashboard | Does it use caches or read replicas? When stale, does it show sync timestamps? |
| Buyer | Web/mobile UI | Updates only on manual reload, auto-polling, or push? What cadence? |
| Reporting system | Analytics warehouse | Are batch refreshes and yesterday's numbers acceptable? |

One party may need near-real-time updates to drive workflow steps; another needs only daily aggregates. Avoid forcing every channel onto the same consistency tier if the business does not require it.

## 4. Turning "Must Update Immediately" into Testable Requirements

Use this template:

> **When** [source event meets commit conditions], **then** [observer] **via** [specific channel] **must** [observe which value/status and version] **within** [time bound or read–write ordering guarantee], **subject to** [conditions and exception handling].

Example:

> When the carrier commits a final status for a shipment, the retail platform's order lookup API must reflect that status within a timeframe **confirmed by both parties**, measured from the source's committed milestone to the first successful read on the lookup API. When exceeded, the system must record sync lag and provide a reconciliation path for operations.

This template avoids sneaking ungrounded numbers into contracts. **Deadlines**, **success ratios**, **exceptions**, and **measurement conditions** must be confirmed by business owners and operations.

### 4.1. Seven Questions for Analyzing Expectations

1. **Which change?** Resource creation, attribute edit, status change, payment capture, stock hold, or reporting update?
2. **Which system commits first?** Who is the authoritative source, and what defines "committed" at source?
3. **Who must observe it?** The writer themselves, other users, partner systems, reports, or webhook subscribers?
4. **Through which read path?** Source API, replica API, read replica, cache, open UI, or reporting query?
5. **What consistency guarantee is desired?** Read-your-writes, monotonic reads, strong consistency, bounded staleness, or eventual consistency?
6. **By when?** Immediately in write response, after async completion, within an agreed bound, or at next sync cycle?
7. **What if not yet visible?** Show "processing," allow re-checking, flag staleness, reconcile, recover, or permit proceeding?

### 4.2. Consistency / Visibility Requirement Worksheet

| Field to Lock Down | Example Content for Delivery Status |
| --- | --- |
| ID and requirement source | `CONS-01`, supporting the "track active delivery" use case. |
| Object and key | One shipment identified by `shipmentId`, mapped to `orderId`. |
| Source change | Status and version committed by carrier. |
| Measurement start | Timestamps/events meaning "source committed"; clock sync approach defined. |
| Observers | Order service, customer support, and buyer, each via its own channel. |
| Measurement end | Order API returns new source version on query; UI rendering is a separate measurement. |
| Expected guarantee | Copy converges eventually; staleness policy and lag alerting finalized. |
| Deadline / attainment | **TBD**: business and operations align on thresholds, percentiles, and measurement rules. |
| Exceptions | Partner disconnects, offline scanners, missing webhooks, retroactive status corrections. |
| Recovery | Retries, lookup by ID, replay, reconciliation, alerts, and manual intervention. |
| Accountable owners | Source API owner, integration owner, UI owner, operations lead. |
| Verification test | Emit event, timestamp intake/apply/read milestones, test threshold breaches and failure modes. |

**TBD (to be determined)** is an open question with an owner—not an acceptance-ready value. Where metrics cannot yet be measured, document assumptions and design telemetry before committing to SLOs.

## 5. Different Consistency Needs Demand Different Designs

### 5.1. Account Profile Edits: Usually Need Read-Your-Writes

A user updates their display name and receives `200 OK`. Immediately reopening their profile and seeing the old name makes them think the save failed.

If committing to **read your writes**, define its scope: same account, same session, or all devices? Solutions include reading from the authoritative source, minimum read versions, session tokens, or controlled UI state updates. Using *optimistic UI* alone without verifying server writes **does not prove data was saved**.

### 5.2. Stock Reservations: Must Protect Source Invariants

Suppose one unit remains in stock and two concurrent checkouts try to reserve one unit. Reading cached stock and letting each consumer decide locally causes overselling. A better requirement has the authoritative provider perform **checking and reserving as an invariant-preserving operation**, so two successful reservations never consume the same last unit.

Outcomes may arrive synchronously or asynchronously, yet the contract must separate **accepted**, **reserved**, **insufficient stock**, and **unknown due to network error**. This is a source-level business guarantee, distinct from how fresh a stock-display dashboard is.

### 5.3. Shipment Tracking: Tolerates Controlled Convergence

Delivery statuses can pass through webhooks, queues, replicas, and caches. Many journeys accept operational update lag yet refuse to let the UI fabricate "Delivered" before source confirmation. Separate **acceptable staleness** from **correctness**: lagging a few seconds while showing "last updated at…" works fine; inferring final states without evidence does not.

### 5.4. Revenue Dashboards: Prioritize Period-Consistent Snapshots

A daily revenue report may not need every transaction the instant it happens. Yet it must clearly define reporting periods, cutoff times, and late adjustments. A **consistent snapshot at a published cutoff** beats a live ticker whose underlying components drift out of sync.

| Use Case | Highest Priority | Likely Guarantee Direction |
| --- | --- | --- |
| Edit profile then reload | User trusts the change saved | Read your writes within agreed scope. |
| Reserve last stock unit | Never violate quantity rules | Decision operation with proper consistency guarantees at source. |
| Track delivery | Progress reasonably fresh and never fabricated | Eventual convergence, freshness targets, re-check path. |
| Periodic reports | Numbers aligned at one cutoff, reconcilable | Snapshots/periods, adjustment rules, refresh cadence. |

## 6. HTTP Ack, Business Outcome, and Readability Must Be Separated

A frequent cause of integration bugs is overloading **"success"** across three distinct concepts:

1. **Intake acknowledged:** server received and accepted a request for processing, e.g., returning `202 Accepted`.
2. **Business processing completed:** object state transitioned to success or failure under rules, not merely "pushed to queue."
3. **Outcome observable:** a specific read API, webhook, or UI now reflects the final state; this may lag behind step (2).

Example asynchronous shipment-creation API:

```http
POST /v1/shipment-requests HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: order-248-shipment-1

{
  "requestId": "order-248-shipment-1",
  "orderId": "order-248",
  "packageWeightGrams": 650
}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/shipment-requests/order-248-shipment-1

{
  "requestId": "order-248-shipment-1",
  "processingStatus": "PENDING",
  "statusUrl": "/v1/shipment-requests/order-248-shipment-1"
}
```

After processing, a query reveals the final result:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "requestId": "order-248-shipment-1",
  "processingStatus": "SUCCEEDED",
  "shipmentId": "ship-248",
  "completedAt": "2026-11-27T03:00:12Z"
}
```

Paths and values above are **illustrative**, not standard APIs. With `202 Accepted`, consumers need **where to query**, **terminal conditions**, **recommended polling cadence**, **how final errors surface**, and **recovery if the response is lost**. `SUCCEEDED` must clearly mean "shipment created," not merely "forwarded request downstream."

### 6.1. Include Versions or Watermarks When Reading Copies

An order API might return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "order-248",
  "shipmentId": "ship-248",
  "deliveryStatus": "IN_TRANSIT",
  "sourceVersion": 16,
  "sourceUpdatedAt": "2026-11-27T02:58:00Z",
  "lastSynchronizedAt": "2026-11-27T02:58:03Z"
}
```

These fields tell readers **which source version the copy applied and when it last synced**. Yet `lastSynchronizedAt` **does not prove** the copy is up to date if the source has unsent events; `sourceUpdatedAt` is only as trustworthy as source clocks and timestamp rules. Promising "stale by no more than N seconds" requires real lag measurement or verification—not just subtracting the last received event's timestamp from current wall-clock time.

`ETag` and conditional reads/writes can manage HTTP representation versioning. However, an `ETag` is an HTTP validator for a resource representation—**it does not automatically equal** a shipment's business version or cross-system event sequence. Never conflate the two without defining a mapping.

## 7. Late, Duplicate, and Out-of-Order Events Affect Consistency

In asynchronous integrations, messaging transports commonly redeliver messages, delay delivery, or deliver events for different objects out of order. Consistency expectations must specify explicit rules for these scenarios.

### 7.1. Example: Status Regression

The carrier emits two events for the same shipment:

```json
{
  "eventId": "evt-817",
  "shipmentId": "ship-248",
  "sourceVersion": 17,
  "status": "DELIVERED",
  "occurredAt": "2026-11-27T03:01:00Z"
}
```

```json
{
  "eventId": "evt-816",
  "shipmentId": "ship-248",
  "sourceVersion": 16,
  "status": "IN_TRANSIT",
  "occurredAt": "2026-11-27T03:00:00Z"
}
```

Suppose `v17` arrives first and is applied. When `v16` arrives later, the consumer must not **overwrite** the newer state back to `IN_TRANSIT`. One viable strategy checks `(shipmentId, sourceVersion)` and applies updates only if the new version is valid under the source contract. The contract must also cover **missing intermediate versions**, history correction events, or valid provider transitions like `DELIVERED → RETURNING`. Never rely solely on string comparisons or status rankings to guess which event is newer.

### 7.2. Scenarios and Corresponding Requirements

| Scenario | Symptom | Possible Requirement |
| --- | --- | --- |
| **Duplicate event** | Same `eventId` delivered multiple times. | Consumer detects duplicates and skips repeat business side effects. |
| **Out of order** | Lower version arrives after higher version. | Per-object version/sequence rules prevent old data from overwriting unconditionally. |
| **Missing event** | Order stuck on `v14` while source reached `v17`. | Lookup, replay, or reconciliation paths exist; lag detected with clear ownership. |
| **Concurrent edits** | Multiple parties edit the same field simultaneously. | Authoritative source, conflict detection, expected versions, or merge rules defined. |
| **Consumer paused** | Queue backlog grows, copy lags. | Alert thresholds, load bounds, catch-up processing, and freshness status display. |
| **Clock skew** | Newer event carries an earlier `occurredAt` than older event. | Never treat cross-host timestamps as absolute ordering; use versions/sequences or source rules. |
| **Published status correction** | Corrections, returns, refunds occur. | Clear lifecycle model, correction reason, and audit trail; never assume terminal states never change if rules allow revisions. |

**Idempotent** consumption means reapplying the same message causes no unwanted extra side effects. It **does not automatically ensure freshness**: a consumer can deduplicate cleanly while still missing the latest event. Combine deduplication, order control, and reconciliation.

### 7.3. Distinguishing Event Time from Observation Time

In an integration event, separate:

- `occurredAt`: when the business event occurred at source, per source rules.
- `publishedAt`: when the source emitted the event, if available.
- `receivedAt`: when the receiving system ingested the event.
- `appliedAt`: when the consumer updated its business state.
- `displayedAt`: when a UI actually rendered it; may require client telemetry to measure.

Timestamps across **multiple hosts** suffer clock skew, network delays, offline devices, and measurement variance. When measuring cross-system lag, clarify clock sync, error bounds, and collection points. **Ordering per object should rely on source semantics/versions when available**, never solely on receiver timestamps.

## 8. Strategies for Meeting Visibility Requirements

No single synchronization mechanism fits every journey. Choose after defining **who needs to see what and when**, rather than starting with technology buzzwords.

| Strategy | Best When | Trade-Offs to Weigh |
| --- | --- | --- |
| **Direct read from authoritative source** | Current data or authoritative business decisions are needed. | Increases coupling to source availability, latency, rate limits, and authz. |
| **Read-your-writes routing / session token** | Same consumer that just wrote needs to read its own change in-session. | Requires session/version routing and fallback when read nodes lag. |
| **Polling API** | Consumer needs final result after `202` without push channels. | Adds call load; lag depends on poll interval; needs backoff and business timeouts. |
| **Webhooks / events** | Multiple consumers need prompt change notifications from source. | Duplicates, drops, delays, webhook security, ordering/recovery complexity. |
| **Read model / projection** | Fast reads, multi-source aggregation, high read volume needed. | Update lag; needs watermarks, lag alerts, and reconciliation source. |
| **Cache with refresh policy** | High read volume tolerating bounded staleness. | TTL alone does not guarantee source freshness; invalidation can fail. |
| **Batch queries / report snapshots** | Business needs periodic numbers rather than near-real-time. | Must publish cutoff windows, refresh times, and late-record adjustments. |

### 8.1. Disconnect Scenarios: What Should Be Displayed?

Suppose the retail platform loses connectivity to the carrier. Three distinct UX choices exist, each requiring sign-off:

1. **Show last known status** with "updated at…" and a warning that data may be stale.
2. **Show updating / unknown** if stale data could mislead users into wrong actions.
3. **Temporarily block sensitive actions** when live source verification is mandatory before proceeding.

For example, showing delivery progress may tolerate stale data; auto-issuing refunds or canceling deliveries from an expired replica can cause major business damage. **Consistency levels should derive from decision risk**, not just desires for faster APIs.

### 8.2. Event-Based Sync Must Be Recoverable

Event-driven designs commonly need:

- Reliable change recording and event emission at source; consider outbox or suitable emission patterns to avoid "DB committed but event never published."
- Safe consumer ingestion handling duplicates with event/object IDs for traceability.
- Valid ordering, versioning, and state-transition rules scoped to business semantics.
- Source status lookup, replay, or reconciliation paths when events are dropped.
- Alerts on backlogs, lag, dead-lettered events, and threshold breaches.

Outboxes, queues, and event brokers are **technical mechanisms**, not business goals. What contracts lock down are visibility outcomes, reliability, and recovery; implementation tech must prove it meets those commitments.

## 9. Setting Measurable Targets and Acceptance Criteria

"Data must be fresh" is untestable. One usable definition is **visibility latency** for an update:

\[
L_{visibility}=T_{first\ visible\ read}-T_{source\ committed}
\]

Where `T_source committed` is the agreed source commit timestamp, and `T_first visible read` is when the first read on the **measured channel** returns the expected state/version. This formula requires capturing both timestamps and accounting for clock skew. Tracking `receivedAt` vs. `appliedAt` on a **single process/monotonic clock** measures internal processing lag accurately, yet **cannot substitute** for end-to-end source-to-user measurement.

### 9.1. Lock Down Measurement Units and Percentiles

| Attribute | Question to Decide |
| --- | --- |
| Start point | Real-world event, source commit, or consumer receipt? |
| End point | Replica read API, open UI, or next page reload? |
| Scope | All transactions, or a specific region, customer tier, or event type? |
| Metric | Max duration, percentage within bound, `p95`/`p99`, age at read time? |
| Conditions | Provider healthy, device online, authorized, valid data? |
| Exceptions and breaches | When exceeded, who detects, alerts, and resolves? |
| Evaluation window | Daily/weekly/monthly, operating hours vs. peaks? |

An example **purely to illustrate structure**, not a recommended SLO: "Among valid status events committed and dispatched per contract under normal connectivity, **99%** must be observable at the new version via the order API within **60 seconds** of source commit; measured over a **7-day** window. Breaching events are logged and reconciled." In real deployments, derive 99%, 60 seconds, and 7 days from needs, baselines, partner capacity, and operating cost—never use sample numbers as default promises.

`p95` latency **does not mean every request meets the bound**; a small fraction can still stall far longer. Therefore, high-consequence workflows also need stuck-item detection, wait limits, and recovery paths rather than reporting only a flattering percentile.

### 9.2. Given–When–Then Acceptance Criteria

**AC-01 — Read Your Own Edit Within Guaranteed Scope**

```gherkin
Given an authorized user edits their address and the system confirms write success
When that same user queries their profile again through a read-your-writes channel
Then the API returns the newly written address or a valid newer version
And does not return stale data merely due to routing to a lagging read replica
```

**AC-02 — Observe Shipment Update Within Milestone**

```gherkin
Given the source has committed status DELIVERED for shipment ship-248 at version 17
And requirements finalized propagation bounds, observation set, and measurement method
When the event traverses the integration under agreed operating conditions
Then the order read API returns the status matching the source version
And telemetry records whether the agreed bound was met
And if breached, the delayed event triggers an alert and enters reconciliation
```

**AC-03 — Receive Older Event After Newer Event**

```gherkin
Given the order copy of shipment ship-248 has already applied source version 17
When a valid but older event with version 16 arrives afterward
Then the copy is not rolled back to version 16
And the system logs the skip or handles it per agreed rules
```

**AC-04 — Do Not Report Completion When Only Accepted**

```gherkin
Given shipment creation requests are processed asynchronously
When the API returns 202 Accepted with status PENDING
Then the consumer displays a processing state
And displays the created shipment only after receiving or querying a SUCCEEDED result
And handles FAILED outcomes or wait timeouts properly
```

**AC-05 — Lost Webhook and State Recovery**

```gherkin
Given the source advanced the shipment to version 18
And the receiving system missed the version 18 event
When the reconciliation job detects the copy is still at version 17
Then the system executes the agreed recovery procedure
And the copy eventually reflects the valid source version
And evidence exists showing detection and successful application timestamps
```

### 9.3. Testing Timing and Ordering Needs Suitable Observability

A test can emit a source event, record ID/version, repeatedly query the target read channel, and measure lag until the new version appears. For open UIs, test polling/push mechanics and UI render times—not just API responses.

Test high load, network partitions, queue backlogs, stale caches, duplicate/out-of-order events, consumer restarts, and source corrections. When evaluating metrics, separate **unmeasurable** from **passed**: events missing correlation timestamps must not be quietly dropped from samples to inflate pass rates.

## 10. Monitoring to Prove the Contract Holds

Consistency cannot be verified once in staging and forgotten. Integrations need continuous visibility into contractual promises:

| Signal | Meaning | Usage Notes |
| --- | --- | --- |
| `sourceVersion` vs. `appliedVersion` per object | Shows which source version the copy currently holds. | Compare only when the provider maintains stable per-object versioning. |
| Lag from receipt to application | Detects slow consumers or clogged queues. | Measures only post-receipt stages; does not prove end-to-end latency. |
| Backlog and oldest message age | Reveals unprocessed updates. | Track retries and dead-lettered events too. |
| Events skipped as duplicate/stale | Indicates redelivery and reordering rates. | Spikes warrant investigation rather than silent assumptions. |
| Reconciliation mismatch rate | Exposes divergence between source and copy. | Requires an authoritative source lookup path. |
| UI render lag | Measures when users actually see changes. | Needs client telemetry and aligned clocks; respect privacy. |
| SLO breach rate and recovery time | Tracks commitment health and remediation speed. | Use exact agreed samples, milestones, and conditions. |

For personal data, avoid logging sensitive payloads merely to measure sync. Use **correlation IDs, appropriately protected object IDs, versions, and timestamps**, with strict access control on troubleshooting tools.

### 10.1. Assigning Accountability for Discrepancies

If the carrier committed an event without sending the webhook, who detects and replays it? If the webhook arrived yet the order service has not applied it, who clears the backlog? If the order API has fresh data yet the UI holds stale cache, which team fixes refresh? Ownership matrices must cover **every milestone on the visibility journey**, rather than a vague "API team owns it."

Parties must agree on investigative data access, retention windows, support contacts, incident severity tiers, and communication channels whenever freshness expectations fail.

## 11. Common Misconceptions

| Misconception | Consequence | Clarification |
| --- | --- | --- |
| "API returned 200 so everywhere is updated." | Users see stale data and resubmit operations. | Separate write response, replicas, and observer channels. |
| "Webhook returned 2xx so consumer finished processing." | Provider assumes data was applied. | Specify what 2xx confirms; often it means only queued. |
| "Eventual consistency means a few seconds." | Vague commitment, impossible to sign off. | Set explicit latency SLOs and measurement assumptions. |
| "Timestamps tell us which event is newest." | Clock skew or late delivery causes state regressions. | Use versions/sequences and source rules within proper scope. |
| "Retries make data consistent." | Repeated ops cause duplicate side effects. | Design idempotency, result lookups, deduplication, and reconciliation. |
| "A 30s cache TTL caps staleness at 30s." | Source may have lagged earlier, or caches may stack. | Define the full propagation path and freshness measurement. |
| "Reading from a fast replica is enough." | Reads right after writes see stale data. | Require read-your-writes where needed; pick suitable read paths. |
| "Every API must be strongly consistent." | Unnecessary complexity or reduced availability. | Match guarantees to business decision risk and object scope. |
| "UI updated so server saved it." | Optimistic UI state gets mistaken for committed truth. | Separate temporary client state from source-confirmed state. |
| "Measuring p95 is enough." | Misses items stuck indefinitely. | Monitor breach rates, stuck items, and recovery paths too. |

## 12. Practice Exercise: Syncing Certificate Issuance Status

An online learning platform emits `CourseCompleted` when a learner finishes a course. A certificate service accepts it to generate a certificate; once done, it notifies the platform and the learner sees a PDF download button. PDF generation takes time; webhooks sometimes duplicate, lag, or drop. Support staff must accurately look up whether a certificate was issued.

**Tasks:**

1. Identify the authoritative source for **course completion**, the authoritative source for **issued certificates**, and the observers of each state.
2. Draw a timeline with milestones: course completion, request created, certificate service intake, certificate issued, learning platform synced, download button visible.
3. Choose suitable guarantees for: (a) learner who just finished sees processing status; (b) certificate service never issues two certificates for one attempt; (c) monthly reports update periodically.
4. Write two measurable visibility requirements using owner-confirmed placeholders for unknown numbers.
5. Write three acceptance criteria: duplicate triggers, out-of-order webhooks, and UI still open when issued.
6. List monitoring signals to catch cases where a certificate is issued at source yet the learner still sees no download button.

### 12.1. Reference Answers

| Element | Acceptable Analysis |
| --- | --- |
| Source for course completion | Learning system per course grading rules; confirms learner met completion rules. |
| Source for certificates | Certificate service owns issuance decisions, IDs, and PDF files. |
| Intermediate states | `REQUESTED`, `PROCESSING`, `ISSUED`, `FAILED` as illustrative model; define exact transition points. |
| Duplicate prevention | Unique key `(learnerId, courseId, completionAttemptId)` **if business rules confirm** one certificate per attempt. |
| Syncing back to learning app | Webhooks or certificate API queries with event IDs/versions and reconciliation. |
| UI observation | Display download button only with `ISSUED` proof and valid URL; show processing state meanwhile. |
| Lag tracking | Source issuance → learning API update, and learning API update → UI render are two distinct metrics. |

A sample requirement: "After the certificate service commits `ISSUED`, the learning API reflects that status within **[threshold T confirmed by business owner]**, at **[attainment rate P]**, via **[specific read channel]**. Until received, the API returns `PROCESSING`; beyond the limit, events enter reconciliation." Placeholders must be replaced with real numbers, measurement rules, and approvers before sign-off.

## 13. Checklist Before Finalizing Scope and Contracts

- [ ] Clearly identified who owns business truth and which systems hold copies only.
- [ ] Each mutation defines "accepted," "business-completed," and "readable/visible" where those milestones differ.
- [ ] Observers, resources, read paths, and session/object scopes are named for every consistency guarantee.
- [ ] Strong consistency is not confused with sync latency, nor eventual consistency with a time deadline.
- [ ] Cases needing read-your-writes, monotonic reads, invariant protection, periodic snapshots, or tolerable staleness are identified.
- [ ] Visibility commitments state start/end milestones, sample sets, measurement methods, and confirmed thresholds.
- [ ] HTTP responses, business processing states, and read-API/UI views keep separate semantics.
- [ ] Event IDs, correlation keys, and per-object version/order rules exist where needed.
- [ ] Duplicate requests, delayed/duplicate messages, dropped events, conflicts, stale caches, and transient outages are handled.
- [ ] Final outcomes can be re-read/reconciled; clear rules exist for errors vs. warning-flagged stale displays.
- [ ] Security, read permissions, and logging avoid exposing unnecessary data.
- [ ] Cross-system tests and monitoring signals detect threshold breaches or data divergence.
- [ ] Unconfirmed timestamps, metrics, and exceptions are logged as open questions with assigned owners.

**Takeaway:** A reliable API contract must state **where a change takes effect, who may observe it, via which channel, under what guarantee scope, and at what point in time**. Only once those are clear does the design team have solid grounds for picking request–response vs. events, sync methods, HTTP statuses, errors, retries, versioning, and balancing security, reliability, performance, and compatibility for the integration need.