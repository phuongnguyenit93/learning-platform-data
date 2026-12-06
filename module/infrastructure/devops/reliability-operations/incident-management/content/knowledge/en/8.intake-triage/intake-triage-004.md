# Determining Onset Time and Affected Scope

When an alert triggers at 09:12, that **does not prove the incident started at 09:12**. Users may have been seeing errors since 09:03; an hourly batch job may have been writing bad data since the night before; an aggregated dashboard may only detect the issue once enough samples accumulate; or delayed telemetry may cause old events to appear in logs after the system has already recovered. At the same time, saying "the entire service is affected" may be overly broad: only one region, one client version, one tenant group, or one specific journey may actually be impacted.

**Determining onset time and affected scope** is the skill of reconstructing two critical boundaries of an incident: **when user impact began, and whom, which operations, which regions, and over what intervals the impact covers**. Results must be accurate enough to support triage, SEV classification, mitigation selection, communications, and duration measurement, while explicitly reflecting uncertainty and unobserved areas.

This lesson belongs to the **Intake and Triage** chapter of module `DEVOPS_INCIDENT_MANAGEMENT`. The module builds service incident management capabilities from detection, impact classification, and Incident Command organization through investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvement, and drills. This content focuses on **impact onset and impact scope during intake/triage**; it is an assessment that evolves with new evidence, not a claim that root cause has been established.

## Learning Objectives

After completing this lesson, learners can:

1. Distinguish between **impact onset, detection time, declaration time, event time, ingestion time, mitigation time, and recovery time**.
2. Estimate onset using a well-grounded interval instead of fabricating false precision.
3. Handle clock skew, sampling, telemetry delay, missing data, batch workloads, and incomplete observation sources.
4. Define scope by user journey, operation, tenant, region, client version, dependency, and data.
5. Classify **confirmed affected, likely affected, checked unaffected, and unknown/unobserved**.
6. Build timelines and impact snapshots with sources, time ranges, queries, confidence, limitations, and owners.
7. Use onset and scope as inputs to IC decisions, SEV classification, communications, and response actions.

## 1. Two Questions That Must Be Answered Separately

**Onset time** and **affected scope** are closely linked, yet cannot substitute for one another.

- *Onset:* when is the earliest evidence of impact on users or business operations? This is usually an estimate or an interval.
- *Scope:* which user groups, journeys, operations, regions, versions, dependencies, or data are affected? Which have been checked with no impact seen? Which cannot be observed yet?

Example:

> From approximately 09:02–09:05 UTC, a subset of production logical checkout operations in region A timed out after traversing Inventory. Impact is confirmed on web client v5.8 and tenants in cohort X; mobile and region B show no evidence of impact yet, though they have not been fully checked. Some payment operations are in a pending/unknown state and are being reconciled.

This description is far better than:

> Checkout broken since 09:04, affecting all users.

Because the first separates the **onset interval**, **confirmed scope**, **unknowns**, and **business consequences**. It also avoids asserting causation merely because Inventory sits on the request path.

### 1.1. Do Not Conflate Timeline Milestones

| Milestone | Meaning | Example |
|---|---|---|
| **Impact onset** | User/business impact begins | First logical checkout operation fails or data starts being written wrong |
| **Event time** | Time event occurred at source | Request times out at the service |
| **Detection time** | System or human recognizes signal | Alert fires or Support receives a report |
| **Ingestion time** | Collector/stream receives event | Logs arrive in analytics 90 seconds late |
| **Declaration time** | Incident declared/classified per policy | IC opens incident at 09:18 |
| **Mitigation applied** | Controller/command accepts change | Rollback command accepted |
| **Mitigation effective** | System behavior actually changes | New traffic leaves the faulty revision |
| **Recovery verified** | User/business outcome meets criteria | Checkout completion stabilizes across a valid window |

Alerts can detect late; events can be ingested late; mitigation commands can be accepted before traffic shifts. Using the wrong milestone as onset skews both duration and impact reporting.

## 2. Define Onset by Impact, Not by Detection

Impact onset is the **earliest evidence-defensible time** at which users or business operations began experiencing impact within the scope under review. Depending on the service, onset may be:

- The first failed request in a critical journey.
- Completion rate beginning to drop beyond a defined threshold.
- Data being written incorrectly or becoming stale past its freshness commitment.
- The first batch missing its deadline.
- Transactions abnormally entering a pending/unknown state.
- A tenant/client cohort losing access to a feature.
- Incorrect access permissions taking effect.

Onset is not necessarily when CPU rose, a deployment finished, or an alert fired. Those milestones may be **related indicators**; link them back to actual impact.

### 2.1. Onset Can Be an Interval, Not a Single Second

Suppose:

- 09:00–09:05: business completion is normal.
- 09:05–09:10: no reliable data due to collector outage.
- 09:10–09:15: 5% of logical operations fail.
- 09:17: alert fires.

You cannot conclude onset was exactly 09:10. You can record:

> Impact onset occurred **after 09:05 and no later than 09:15 UTC**, with medium confidence; telemetry is missing for the 09:05–09:10 window.

If another source shows a specific failed request at 09:08:32, the interval can be narrowed. If not, keep the uncertainty bounds.

### 2.2. Three Useful Onset Concepts

- **Earliest plausible onset:** the earliest time impact could have started given evidence and observation limits.
- **Latest confirmed onset bound:** the latest time by which impact was definitely already occurring.
- **Best estimate:** a central estimate if methodology and data support it; always keep the interval and confidence alongside it.

For example, 5-minute metrics show the 09:10–09:15 bucket is bad, the 09:00–09:05 bucket was good, and 09:05–09:10 has a telemetry gap. You can record:

| Field | Value |
|---|---|
| Earliest plausible | After 09:05 UTC |
| Latest confirmed bound | No later than 09:15 UTC |
| Best estimate | Insufficient data to provide |
| Confidence | Medium/low depending on source reliability |
| Limitation | Missing telemetry 09:05–09:10 |

Do not pick the midpoint 09:10 and record it as fact. If the organization requires a single timestamp for a dashboard, store the **estimation method and original bounds**.

## 3. Building a Timeline from Sources with Clear Time Semantics

### 3.1. Identify Which Timestamp Each Source Records

| Source | Typical Timestamps | Verification Questions |
|---|---|---|
| Edge gateway | Request arrival/response | Which clock? Were requests blocked before reaching the service? |
| Application logs | Event/exception time | Are app clocks synced? Are logs buffered or flushed late? |
| Distributed traces | Span start/end and collector time | Does sampling drop failing or passing requests? |
| Metrics | Bucket/window evaluation | Does the bucket reflect event time or scrape/ingest time? |
| Business ledger | Commit/recorded time | How does commit time differ from request time and provider event time? |
| Queue | Enqueue, delivery, ACK, completion | Do producer, broker, and worker share synchronized clocks? |
| Deployment audit | Requested/accepted/started/completed | Which milestone reflects actual serving behavior? |
| Client/RUM | Client event time | How do device clocks, offline buffering, timezones, and consent affect it? |
| Support case | Customer observed/reported time | Does the customer know an exact time or only a range? |
| Vendor status | Provider event/update time | Is this when the provider failed or when they published the notice? |

**Do not mix event time and ingestion time in a single timeline without labeling them.** A late-arriving log can describe an event that occurred earlier.

### 3.2. Standardized Timestamps

In incident records, prefer ISO 8601 with timezone, e.g., `2026-11-20T09:12:30Z`. If local timestamps appear, keep the offset:

- `2026-11-20T16:12:30+07:00`
- `2026-11-20T09:12:30Z`

Both represent the exact same instant. Never store just "9:12" or "16:12" without a timezone. For multi-region systems, use UTC as the common reference; operational schedules may still display local time.

### 3.3. Clock Skew and Unreliable Timestamps

Clock skew occurs when clocks drift across hosts, containers, clients, databases, brokers, or vendors. If an app server lags 45 seconds behind the edge, app logs can appear to happen after a downstream event even though they happened before it.

Check:

- NTP/time synchronization and clock health on involved hosts.
- Whether timestamps are generated on client or server; could users alter their clock?
- Whether timestamps use wall clock or monotonic clock.
- Whether events are buffered, retried, or replayed.
- Whether correlation IDs/trace IDs allow stitching the same operation across sources.
- Whether sequence numbers, queue offsets, or audit ordering are more reliable than timestamps.

When clock skew is unresolved, **do not order events solely by timestamp**. Record the estimated uncertainty and use causal relationships or sequence ordering to reconstruct the timeline. Where needed, state that the ordering between two events is undetermined.

## 4. Bracketing Onset by Comparing Before and After

A practical method is finding the **boundary between the last confirmed normal window and the first confirmed impacted window**.

### 4.1. Temporal Bracketing

1. Select a business SLI/telemetry signal representative of the journey.
2. Identify the nearest pre-incident window that met baseline/guardrails.
3. Identify the first window with evidence of impact.
4. Narrow the interval using higher-resolution data if available.
5. Record the onset interval, sources, resolution, and limitations.

Example:

| Window (UTC) | Logical Completion | Assessment |
|---|---:|---|
| 09:00–09:05 | 99.7% | Normal per baseline |
| 09:05–09:10 | Incomplete data | Unknown |
| 09:10–09:15 | 91.2% | Impact confirmed |
| 09:15–09:20 | 83.4% | Impact worsening |

Appropriate conclusion: onset occurred after 09:05 and no later than 09:15 within this metric's scope; cannot narrow further without another source.

### 4.2. Searching Across Resolutions

If metrics use 5-minute buckets, logs have per-event timestamps, and the ledger records commit times, combine them. However, never assume detailed logs cover 100% of traffic. You can use:

- Business ledgers to confirm side effects.
- Edge request records to locate initial requests.
- Traces to understand the path of a sample.
- Deployment/change audits to check correlation.
- Support/RUM to find when users first reported errors.

The first event visible in logs only proves **at least one observable event occurred at that time**, not necessarily the true first event.

### 4.3. Binary Search Over Time Ranges

If historical queries can be rerun by time range, you can bisect the window to locate the first bucket crossing a threshold. This method is useful only when:

- Data is complete and query semantics are stable.
- Metrics are comparable across buckets.
- There are no major shifts in sampling or traffic.
- The threshold was predefined rather than chosen after the fact to fit a desired outcome.

If data is missing in half the interval, binary search cannot fill the gap. Document the limitation and consult independent sources.

## 5. Distinguishing Symptom Onset, Business Impact Onset, and Technical Triggers

An incident can have multiple valid "start" timestamps depending on the question:

| Onset Type | Example | Answers |
|---|---|---|
| **Change onset** | Release rolled out at 09:00 | When could a change have begun having effect? |
| **Technical symptom onset** | Inventory latency rose at 09:03 | When did a technical signal appear? |
| **User impact onset** | Checkout completion dropped at 09:05 | When did users start feeling impact? |
| **Data impact onset** | Ledger began receiving duplicates at 09:07 | When was correctness affected? |
| **Detection onset** | Alert fired at 09:12 | When did systems/team notice? |

Do not substitute change onset for user impact onset in customer communications. However, both are valuable for investigation and postmortems.

### 5.1. Impact Can Begin Before Services Emit Errors

A batch job writes incorrect data while the API continues returning 200; users only see the wrong report the next morning. You may have:

- Data impact onset: when the job wrote incorrect data.
- User-visible impact onset: when the bad report was published/viewed.
- Detection: when users or quality checks caught it.

The record should preserve timestamps by impact type rather than forcing everything into a single timestamp.

### 5.2. Impact Can Precede the Latest Deployment

A new release might merely expose an older misconfiguration or pre-existing bad data. If user impact started before the release, do not conclude the release was the sole cause. Record the timestamps separately and keep investigating.

## 6. Defining Scope Across Multiple Dimensions

Impact scope is never just "what percentage of traffic." Identify **who, which functions, where, which versions, when, and what kind of outcome**.

| Dimension | Example Segments | Why It Matters |
|---|---|---|
| User/account | Anonymous, authenticated, account class | One group may be locked out while another works |
| Tenant/customer | Tenant ID/cohort/service plan | B2B impact often concentrates by tenant |
| Region/zone | Region A/B, zone 1/2 | Traffic routing and failovers are uneven |
| Client | Web, iOS, Android, SDK, app version | Bugs can affect a specific version only |
| Journey | Login, search, checkout, reporting | One service supports multiple journeys with different impact |
| Operation | Create, read, update, refund, callback | Side effects and correctness risks vary |
| Dependency | Identity, payment, DNS, queue, database | Faults propagate across services and downstream paths |
| Data class | Transaction, personal data, report, event | Permissions, retention, and consequences differ |
| Time | Peak, batch, business cutoff | Impact may only surface during certain cycles |
| Release/config | Revision, feature flag, routing policy | Identifies the affected technical cohort |

### 6.1. Start with Scope by Journey

For Checkout, for example:

- Create new order.
- Update cart.
- Confirm payment.
- View order status.
- Cancel/refund.
- Provider callbacks.

Do not say "all of Checkout is affected" if only payment confirmation and order creation are failing while viewing order status still works.

### 6.2. Separate Technical Scope from User/Business Scope

**Technical scope:** revision, pod, cluster, endpoint, queue partition, database shard.

**User/business scope:** account, tenant, user journey, operation, order, payment, report, or entitlement.

Link the two layers via request IDs, traces, tenant routing, or audits where authorized. Do not assume one failing pod means all requests to the service fail; equally, do not overlook a tenant pinned to that specific pod.

## 7. Classifying Affected, Unaffected, and Unknown Groups

One of the most common mistakes is wording unmeasured segments as "unaffected."

### 7.1. Four Scope Labels

- **Confirmed affected:** direct evidence shows the group/journey was impacted within the time range.
- **Likely affected:** strong signals or shared dependency exist, though full direct confirmation is pending.
- **Checked unaffected:** verified via an appropriate source over a defined window with no impact observed.
- **Unknown/unobserved:** no data yet, telemetry lacks coverage, access is missing, or sample size is too small.

Never use "unaffected" solely because no alert fired. **Observing no errors does not prove no errors exist.**

### 7.2. Scope Matrix

| Cohort | Journey | Status | Basis | Limitations |
|---|---|---|---|---|
| Tenant cohort X / region A / web v5.8 | Checkout create | Confirmed affected | Business SLI and Support cases | Unique user count undetermined |
| Tenant cohort X / region A / web v5.8 | Payment status | Likely affected | Pending count rose in same window | Needs ledger/provider reconciliation |
| Region B / mobile | Checkout create | Checked unaffected in window | Synthetics and business SLI | Older app versions not covered |
| Other tenants / region A | Checkout create | Unknown | Insufficient segmentation | Need per-tenant query |
| Reporting worker | Report freshness | Confirmed degraded | Oldest age exceeded baseline | Unknown whether any job hit TTL |

### 7.3. Do Not Use Small Samples to Assert Broad Scope

Three Support tickets describing the same error could come from one customer reaching out multiple times. One passing synthetic check does not prove all tenants work. Record sample size, deduplication method, sampling, and coverage.

## 8. Quantifying Affected Counts with the Right Units

Commonly confused units:

- **Request attempts:** call counts, potentially including retries.
- **Logical operations:** underlying business actions.
- **Sessions:** usage sessions, not unique users.
- **Unique users/accounts:** identities per an authorized identity source.
- **Tenants/customers:** organizations or customers.
- **Transactions/orders/jobs:** business entities.
- **Records/events:** affected data rows or events.

For example, 2,400 HTTP attempts might represent 800 logical operations if each retried three times. If 120 operations definitively failed and 50 are pending, report:

> 120/800 logical operations failed definitively; 50/800 pending/unknown at snapshot. Insufficient data to infer unique user count.

Do not report 120/2,400 and do not call 2,400 the user count.

### 8.1. Match the Denominator to the Question

| Question | Appropriate Denominator |
|---|---|
| Failure rate of checkout operations? | Logical checkout operations initiated |
| Rate of requests rejected by gateway? | Original requests received at edge |
| How many tenants are affected? | Unique tenants within the verified scope |
| How many payment transactions are pending? | Logical payment transactions without final state |
| Late report job rate? | Jobs due within the window |
| How many users cannot log in? | Unique accounts/users per identity source, if authorized |

If the data source does not support the exact denominator, note the limitation and use a proxy metric named accurately.

## 9. Defining Time Boundaries Per Cohort

Not every cohort starts experiencing impact at the same moment. For example:

- Region A fails at 09:02.
- Region B fails at 09:17 after traffic failover.
- Web clients are affected from 09:02; older mobile clients only start failing on token refresh at 09:30.
- Batch reports do not fail immediately, yet data becomes stale after the 10:00 run.

Therefore, the scope matrix may require **separate onset and recovery timestamps per cohort/journey**.

| Cohort | Impact Onset | Recovery Verified | Impact Type |
|---|---|---|---|
| Region A / web v5.8 / checkout | 09:02–09:05 UTC | 09:24–09:27 UTC | Timeouts, pending |
| Region B / traffic failover | 09:17–09:19 UTC | 09:40–09:45 UTC | Latency, rejections |
| Mobile v5.4 / token refresh | 09:28–09:32 UTC | Not yet confirmed | Authentication |
| Reporting jobs due 10:00 | 10:00 UTC or earlier per freshness contract | Not yet confirmed | Stale data |

Timestamps in this table are examples. Do not collapse cohorts with distinct onsets into one shared interval. One incident can have a single ID yet multiple **impact intervals**.

## 10. Defining Scope by Change and Technical Cohort

Deployments, feature flags, routing, schemas, or policies can create technical cohorts:

- A subset of traffic is routed to a new revision.
- Only tenants with a feature flag enabled hit the faulty code path.
- Certain app versions send requests with an older schema.
- One shard/database region has different data or connections.
- One queue partition is backlogged.

### 10.1. Creating a Change × Cohort Matrix

| Cohort | Revision/Config | Journey | Impact Evidence | Conclusion |
|---|---|---|---|---|
| Region A / web v5.8 | Checkout v2, flag ON | Create order | Timeouts and completion drop | Confirmed affected |
| Region A / mobile v5.4 | Checkout v1, flag OFF | Create order | SLI stable in observed sample | Checked unaffected in window |
| Region B / web v5.8 | Checkout v2, flag ON but low traffic | Create order | Small sample | Unknown |
| Region A / report worker | Concurrency reduced | Report freshness | Oldest age increased | Confirmed degraded |

### 10.2. Correlation Is Not Causation

If impact appears after a deployment, you may record **temporally associated with change**. Writing caused-by requires additional evidence: code path, traces, reproduction, rollback/canary comparison, audits, and ruling out competing hypotheses. This lesson defines onset and scope, rather than concluding root cause solely from timelines.

## 11. Scope by Dependency and Blast Radius

One dependency can affect multiple journeys; one failing service may degrade only a single downstream branch.

```mermaid
flowchart LR
    U["Client / user"] --> E["Edge"]
    E --> A["Authentication"]
    E --> C["Checkout"]
    C --> I["Inventory"]
    C --> P["Payment"]
    C --> O["Order DB"]
    C --> Q["Queue"]
    Q --> R["Reporting"]
    Q --> N["Notification"]
```

When Inventory is slow:

- Checkout may time out if the dependency sits on its critical path.
- Recommendations may degrade yet have a fallback.
- Reporting might not be affected directly.
- Payment might have committed while the response timed out at the caller layer.

Assess **each journey and side effect individually**, rather than declaring all downstream systems affected just because a dependency is red.

### 11.1. Dependency Maps Need Data-Flow Dimensions

Beyond synchronous request paths, inspect:

- Event/queue flows.
- Replication and CDC.
- Cache invalidation.
- Scheduled jobs.
- Webhooks/callbacks.
- Shared databases/connection pools.
- Identity, secrets, certificates, and DNS.

A fault may not travel along the synchronous request path and instead surface in data or jobs hours later.

### 11.2. Checking Indirect Impact

For example, the API recovers after rollback, yet workers remain paused:

- New requests complete.
- Previously enqueued events remain unprocessed.
- Queue oldest age rises.
- Some messages approach TTL expiry.
- Reports or notifications are delayed.

Incident scope must record **direct impact and background impact** separately; do not declare the whole system recovered simply because endpoints are green.

## 12. Confidence, Missing Data, and Observation Limits

### 12.1. Reasons Scope Coverage Can Be Incomplete

- Clients are offline or do not send telemetry.
- Collectors lost connectivity, filled buffers, or dropped data.
- Log sampling omits requests.
- Traces retain only a fraction of traffic.
- Metric labels lack tenant/client dimensions.
- Privacy/consent restricts collecting certain fields.
- Vendors report only aggregate summaries.
- Data sources arrive late or are replayed.
- Default dashboard filters exclude regions/tenants.
- Queries changed between snapshots.

### 12.2. State Limitations Specifically

Do not write vaguely "data may be incomplete." Write:

> Client telemetry does not cover offline sessions or app versions below 5.2. Legacy mobile scope is currently UNKNOWN. Edge metrics measure only requests reaching the gateway, not actions blocked client-side. The payment ledger snapshot was captured at 09:40 UTC; late callbacks may change pending counts.

### 12.3. Confidence Does Not Replace Sources

High/Medium/Low labels help readers, yet must be accompanied by:

- Which sources support it?
- What were the time range and sampling?
- Is there independent verification?
- Which cohorts remain unobserved?
- What would change the conclusion?

Do not use "High confidence" to mask an unknown denominator.

## 13. Building an Impact Timeline and Scope Snapshot

### 13.1. Event Timeline

| Time (UTC) | Event | Source | Confidence | Meaning |
|---|---|---|---|---|
| 09:00:00 | Revision v2 rollout began | Deployment audit | Confirmed | Change start, not yet impact |
| 09:02–09:05 | Checkout completion began dropping | Business SLI | Estimated interval | Impact onset |
| 09:07:12 | First trace showing Inventory timeout | Trace store | Confirmed observation | At least one failing request observed |
| 09:12:00 | Alert fired | Alert event | Confirmed | Detection |
| 09:18:00 | IC declared incident | Incident record | Confirmed | Declaration |
| 09:24:00 | Rollback accepted by controller | Change audit | Confirmed | Applied request |
| 09:27–09:30 | Traffic returned to revision v1 | Routing metrics | Confirmed window | Mitigation effective |
| 09:36–09:41 | Business completion recovered | Business SLI | Confirmed window | Recovery evidence |

### 13.2. Impact Scope Snapshot

| Scope Dimension | Confirmed Affected | Checked Unaffected | Unknown |
|---|---|---|---|
| Region | A | — | B has low sample volume |
| Client | Web v5.8 | Mobile v5.4 in checked window | Legacy/offline mobile |
| Tenant | Cohort X | Cohort Y within measured scope | Unqueried tenants |
| Journey | Create order, payment status | Order history read | Refund/cancel |
| Data | 70 operations pending at snapshot | No complete conclusion yet | Late callbacks |

### 13.3. Every Snapshot Needs an As-Of Timestamp

Each snapshot requires:

- Incident ID and version.
- Capture timestamp and timezone.
- Analyzed time range.
- Sources, query/version, sampling.
- Operation definition and denominator.
- Confirmed/likely/unaffected/unknown scope.
- Onset interval and confidence.
- Preparer and verifier.
- Next update time and trigger.

Do not edit v1 into v2 when new callbacks arrive. Create a new version so readers can see how figures evolved.

## 14. Practical Workflow for Determining Onset and Scope

```mermaid
flowchart TD
    A["Receive incident signal"] --> B["Lock in service, journey, and impact to verify"]
    B --> C["Identify sources with event time and ingestion time"]
    C --> D["Find last normal window and first impacted window"]
    D --> E["Estimate onset interval and clock uncertainty"]
    E --> F["Segment by region, tenant, client, operation"]
    F --> G["Label affected / likely / checked unaffected / unknown"]
    G --> H["Cross-check dependencies, business data, and side effects"]
    H --> I["Create timeline + scope snapshot with provenance"]
    I --> J["Provide impact/SEV inputs to IC"]
    J --> K["Assign owners for unknowns and next update"]
    K --> L["Create new version as new evidence arrives"]
```

### Step 1 — Lock In the Measurement Question

Do not start by querying "all logs." Define the journey, operation, impact type, and decision to support. For example: determine whether new logins are failing in region A or only token refreshes.

### Step 2 — Choose Sources and Understand Timestamps

Note which sources provide event time, ingestion time, bucket size, clock sync, and sampling. Choose business SLIs as the primary impact source when they accurately reflect user outcomes.

### Step 3 — Bracket the Onset Interval

Find the last confirmed normal window and the first impacted window. When data is missing, keep the bounds wide; use independent sources to narrow them.

### Step 4 — Segment Scope

Query along dimensions that could shift priorities or mitigations: region, tenant, client version, operation, dependency. Record confirmed/unknown rather than assuming.

### Step 5 — Verify Business Outcomes and Data

Cross-check ledgers, orders, payments, queues, report freshness, and side effects. Separate completed/failed/pending/duplicate.

### Step 6 — Record Confidence and Limitations

State sampling, telemetry gaps, clock skew, query version, and unobserved scope. Never give a single number when data only supports an interval.

### Step 7 — Hand Off Information to the IC

Summarize onset interval, scope, user/business consequences, special risks, unknowns, owners, and next update time.

## 15. Coordinating with Incident Command and Owners

| Role | Responsibility for Onset/Scope |
|---|---|
| **Incident Commander** | Uses assessment to classify SEV, set priorities, and mobilize responders |
| **Scribe/Incident Recorder** | Records timeline, sources, timestamps, confidence, and versions |
| **SRE/Observability** | Explains metrics, queries, sampling, scrape/ingest, and telemetry gaps |
| **Service Technical Lead** | Identifies routes, revisions, dependencies, and technical cohorts |
| **Product/Business Owner** | Identifies journeys, tenants, business outcomes, and deadlines |
| **Data/Payment Owner** | Verifies transactions, ledgers, events, queues, and data correctness |
| **Support/Comms** | Collects reports, customer cohorts, observed times, and communications |
| **Security/Privacy** | Identifies sensitive scope, access exposure, and specialized processes |

### 15.1. One Owner per Unknown Question

Example:

| Unknown | Owner | Evidence Required | Update Milestone |
|---|---|---|---|
| Which tenants in region A are affected? | Service/Data analyst | Per-tenant logical operation query | Per IC cadence |
| Is Mobile v5.2 failing? | Mobile owner | RUM and synthetics by version | Once sufficient sample queried |
| Did pending payments commit? | Payment owner | Ledger/provider reconciliation | Based on risk level |
| Did batch reports lose jobs? | Reporting owner | Accepted/completed/DLQ/TTL | Before queue nears retention limit |

Never leave "scope TBD" unowned. If something cannot be verified yet, record why and the impact of not knowing.

### 15.2. Impact Update for the IC

A brief update can include:

> **As of:** [timestamp/timezone]. **Onset:** [interval and confidence]. **Confirmed scope:** [journey/cohort/region]. **Likely/unknown:** [unverified groups]. **Magnitude:** [numerator/denominator/unit/time window]. **Business consequence:** [transactions/data/deadlines]. **Evidence:** [IDs/queries]. **Current mitigation:** [applied/effective]. **Owners:** [unknowns]. **Next update:** [time/trigger].

## 16. Responsible Scope Communications

Communications must reflect verified facts and avoid overstating scope.

### 16.1. Internal Notification

> "Since approximately [onset interval] UTC, [journey] has been degraded across [confirmed scope]. Confirmed [count of logical operations/tenants/regions] within [time range]. [Groups] are not yet fully observed. [Business consequence] is being verified by [owner]. Primary sources: [evidence IDs]. Next update: [time/trigger]."

### 16.2. Customer-Facing Notification

> "A subset of users in [verified scope, if authorized to disclose] may experience difficulty with [journey] starting around [time]. We are verifying scope and restoring service. If your [order/transaction] status is unclear, please check via [official channel] before retrying. We will update once verified information is available."

### 16.3. Avoid Overstating Scope

| Poor Phrasing | Why It Is Wrong | Better Phrasing |
|---|---|---|
| "All customers are affected." | Not all cohorts checked | "Impact confirmed in region A; remaining scope is being verified." |
| "Only web is affected." | Mobile lacks telemetry | "Web confirmed; mobile currently lacks sufficient data to conclude." |
| "Fault started at 09:12." | That is detection time | "Alert fired at 09:12; impact onset estimated between 09:02–09:05." |
| "No transactions were lost." | Ledger not yet reconciled | "Some transactions are pending/unknown and are being checked." |
| "Region B is safe." | Only no alerts seen | "No signals observed in current sources; region B not yet fully verified." |

## 17. Example Queries for Determining Onset and Scope

The following examples are **illustrative**. Metric names, labels, schemas, and semantics must be replaced with verified real values. Never run queries simply because example names look plausible.

### 17.1. PromQL: Error Rate by Region and Revision

```promql
# Illustrative example: error rate across total requests reaching the service.
# Does not measure client requests blocked before edge and does not infer unique users.
sum by (region, revision) (
  rate(http_requests_total{
    environment="production",
    service="checkout",
    `outcome`="error"
  }[5m])
)
/
sum by (region, revision) (
  rate(http_requests_total{
    environment="production",
    service="checkout"
  }[5m])
)
```

When using this query:

- Verify whether the `outcome` label has a consistent definition.
- Check whether very low traffic causes sharp ratio swings.
- Distinguish request attempts from logical operations.
- Cross-check business completion and edge rejections.
- Keep the absolute time range and query revision in the evidence manifest.

### 17.2. SQL: Scope by Tenant and Time Window

```sql
-- Pseudocode: normalized and deduplicated logical operations.
-- Replace table, columns, timezone, and states with actual schema.
SELECT
    region,
    tenant_cohort,
    client_version,
    journey,
    COUNT(*) AS logical_operations,
    SUM(CASE WHEN final_state = 'completed' THEN 1 ELSE 0 END) AS completed,
    SUM(CASE WHEN final_state = 'failed' THEN 1 ELSE 0 END) AS failed,
    SUM(CASE WHEN final_state = 'pending' THEN 1 ELSE 0 END) AS pending
FROM normalized_operations
WHERE event_time >= TIMESTAMP '2026-11-20 09:00:00 UTC'
  AND event_time <  TIMESTAMP '2026-11-20 10:00:00 UTC'
  AND environment = 'production'
GROUP BY region, tenant_cohort, client_version, journey
ORDER BY failed DESC;
```

**Do not use a raw attempts table instead of normalized operations** if one operation generates multiple retries. If `event_time` uses client clocks, check for clock skew; if it uses ingestion time, the query may misplace onset.

### 17.3. Finding the Last Normal Window and First Abnormal Window

```sql
-- Pseudocode: pre-aggregated buckets from business SLI.
SELECT
    bucket_start_utc,
    region,
    tenant_cohort,
    completed_operations,
    started_operations,
    failed_operations,
    pending_operations,
    CASE
      WHEN started_operations = 0 THEN NULL
      ELSE 1.0 * completed_operations / started_operations
    END AS completion_ratio
FROM business_impact_5m
WHERE bucket_start_utc >= TIMESTAMP '2026-11-20 08:30:00 UTC'
  AND bucket_start_utc <  TIMESTAMP '2026-11-20 10:00:00 UTC'
ORDER BY bucket_start_utc, region, tenant_cohort;
```

This query supports temporal bracketing if buckets are complete, definitions are stable, and baselines are appropriate. A bucket with missing data must be distinguished from a bucket with 0 operations.

## 18. Pseudocode for Building an Onset Interval from Observations

The Python below illustrates recording an **interval** between the last normal observation and the first confirmed impact. It is neither a statistical algorithm nor an automated decision-maker.

```python
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Observation:
    at: datetime
    state: str       # "normal", "impacted", or "unknown"
    source: str
    confidence: str


def estimate_onset_interval(observations):
    ordered = sorted(observations, key=lambda item: item.at)
    last_normal = None
    first_impacted = None

    for item in ordered:
        if item.state == "normal":
            last_normal = item
        elif item.state == "impacted":
            first_impacted = item
            break

    if first_impacted is None:
        return {
            "status": "NO_CONFIRMED_IMPACT",
            "reason": "No impacted observation in supplied evidence",
        }

    if last_normal is None:
        return {
            "status": "LEFT_BOUND_UNKNOWN",
            "latest_confirmed_bound": first_impacted.at.isoformat(),
            "first_impact_source": first_impacted.source,
        }

    return {
        "status": "BOUNDED_INTERVAL",
        "earliest_after": last_normal.at.isoformat(),
        "latest_by": first_impacted.at.isoformat(),
        "normal_source": last_normal.source,
        "impact_source": first_impacted.source,
        "confidence": "Review source quality and missing windows",
    }


# All timestamps in the example must include timezone.
observations = [
    Observation(datetime.fromisoformat("2026-11-20T09:00:00+00:00"),
                "normal", "business-sli", "high"),
    Observation(datetime.fromisoformat("2026-11-20T09:05:00+00:00"),
                "unknown", "metrics-gap", "low"),
    Observation(datetime.fromisoformat("2026-11-20T09:10:00+00:00"),
                "impacted", "business-sli", "high"),
]
print(estimate_onset_interval(observations))
```

### Limitations to Understand

- The code only finds the last normal and first impacted observation in the supplied list; it does not know about missing sources before or after.
- One normal observation does not represent all tenants/regions.
- If timestamps suffer from clock skew, sorting can be wrong.
- If the impacted state is merely a technical alert, it does not prove user impact.
- Having no impact observation does not guarantee there is no incident.

## 19. Impact Onset and Scope Snapshot YAML Template

The template below is an **illustrative recording framework**, not a production schema. Fields and enums must map to real tools; numbers are examples only.

```yaml
incident:
  id: "INC-EXAMPLE-TRIAGE-004"
  service: "checkout-platform"
  module: "DEVOPS_INCIDENT_MANAGEMENT"
  chapter: "Intake and Triage"
  assessment_version: 1
  assessed_at: "2026-11-20T09:40:00Z"
  prepared_by: "Impact/Scribe Owner"
  reviewed_by: "Incident Commander per policy"

impact_definition:
  primary_journey: "Checkout / create order"
  business_outcome: "Accurate, reconcilable logical order and payment state"
  impact_type:
    - "AVAILABILITY"
    - "LATENCY"
    - "TRANSACTION_STATE_UNKNOWN"

onset:
  impact_interval:
    earliest_plausible: "2026-11-20T09:02:00Z"
    latest_confirmed_bound: "2026-11-20T09:05:00Z"
    best_estimate: "PENDING_IF_NOT_SUPPORTED"
    confidence: "MEDIUM"
    method: "Temporal bracketing from business SLI buckets"
  related_timestamps:
    change_started_at: "2026-11-20T09:00:00Z"
    first_technical_symptom: "2026-11-20T09:07:12Z"
    detected_at: "2026-11-20T09:12:00Z"
    declared_at: "2026-11-20T09:18:00Z"
  clock_quality:
    reference_timezone: "UTC"
    known_skew: "PENDING_VALIDATION"
    event_time_vs_ingestion_time: "Recorded separately"
    limitations:
      - "Telemetry gap in one source may widen onset interval"

scope:
  environment: "production"
  affected:
    - dimension: "region"
      value: "region-a"
      journey: "checkout-create"
      status: "CONFIRMED_AFFECTED"
      evidence: ["EVD-BIZ-01", "EVD-EDGE-01"]
    - dimension: "client"
      value: "web-v5.8"
      journey: "checkout-create"
      status: "CONFIRMED_AFFECTED"
      evidence: ["EVD-RUM-01"]
  likely_affected:
    - dimension: "operation"
      value: "payment-status"
      reason: "Pending count rose in same window"
      evidence: ["EVD-PAY-01"]
  checked_unaffected:
    - dimension: "client"
      value: "mobile-v5.4"
      window: "2026-11-20T09:00:00Z..09:40:00Z"
      method: "Business SLI and synthetic"
      limitations: "Older mobile versions not covered"
  unknown:
    - dimension: "tenant"
      value: "Remaining tenants in region-a"
      reason: "Tenant-level query not yet complete"
    - dimension: "client"
      value: "Offline/older clients"
      reason: "No reliable telemetry"

measurements:
  unit: "logical checkout operations"
  time_window: "2026-11-20T09:10:00Z..09:15:00Z"
  started: 1000
  completed: 750
  failed_definitive: 180
  pending_unknown: 70
  sampling: "No sampling if confirmed; otherwise record actual rate"
  query_reference: "Saved query ID and revision"
  baseline_reference: "Approved business SLI baseline"
  limitations:
    - "Not equivalent to unique users"
    - "Does not include client attempts that never reached edge"

evidence:
  - id: "EVD-BIZ-01"
    source: "Business operation ledger"
    event_time_field: "created_at/committed_at as defined by source"
    ingestion_time_field: "collector_received_at"
    query_version: "Actual query revision"
    time_range: "Absolute UTC range"
    classification: "Restricted business"
  - id: "EVD-EDGE-01"
    source: "Edge gateway metrics"
    event_time_field: "request_received_at"
    time_range: "Absolute UTC range"
    classification: "Internal"
  - id: "EVD-RUM-01"
    source: "Client telemetry"
    sampling: "Actual sampling rate"
    client_versions: ["web-v5.8"]
    limitations:
      - "Offline clients not represented"

dependencies:
  checked:
    - "Inventory latency"
    - "Payment provider status"
    - "Order database"
    - "Queue/reporting"
  unknown:
    - "Delayed callback impact"

assessment:
  facts:
    - "Business completion ratio dropped in region-a"
  estimates:
    - "Impact onset bounded by the interval above"
  hypotheses:
    - "Checkout retry amplification may be contributing"
  next_update:
    owner: "Impact/Scribe Owner"
    at: "Next IC update time"
    trigger: "Tenant query or payment reconciliation result"

audit:
  snapshot_version: 1
  previous_version: null
  approved_by: "IC according to policy"
  approval_at: "PENDING"
```

Do not populate `best_estimate` without a well-founded method. `checked_unaffected` must include a time window and source, never relying solely on the absence of alerts.

## 20. When Should Onset and Scope Be Updated?

An impact assessment is a living, versioned record, yet history must be preserved.

### Update Triggers

- Late business ledger/callback records change operation states.
- A new tenant/region/client is confirmed affected.
- A new query discovers a previously missed cohort.
- Clock skew or wrong timestamp semantics are discovered.
- One cohort recovers earlier or later than the broader scope.
- A dependency/downstream system begins showing delayed impact.
- Security/Data owners confirm a scope different from initial assumptions.
- Mitigation shifts traffic paths, altering denominators or observed scope.

### Versioning

Example:

| Version | Snapshot Time | Change | Reason |
|---|---|---|---|
| v1 | 09:15 UTC | Region A/web confirmed; payment pending | Initial triage |
| v2 | 09:40 UTC | Added tenant cohort X; onset interval narrowed | Tenant query and ledger |
| v3 | 10:20 UTC | Payment pending classified; legacy mobile still unknown | Provider reconciliation |

Each version records author, reviewer, evidence, queries, and what changed. Never rewrite v1 into v3 as if the team knew everything from the start.

## 21. Comprehensive Practice Scenarios

### Scenario A — Alert Fires Later Than Impact

Business completion dropped at 09:04, yet the alert only fired at 09:16. The first app log has timestamp 09:09; ingestion arrived at 09:14.

*Suggestion:* Onset is not 09:16. Use business SLI as impact evidence; record event time and ingestion time separately; bracket the interval using the last normal bucket and first abnormal bucket.

### Scenario B — Skewed Client Clock

A mobile device submits an error report timestamped 08:30, while the server receives it at 09:20 and the device clock is off by nearly an hour.

*Suggestion:* Do not use client wall clock as an exact onset. Record observed/received time and clock limitations; look for server request/trace correlation or event sequences.

### Scenario C — One Tenant Affected, Global Metrics Green

One tenant suffers 95% failed operations, yet accounts for only 0.2% of total system traffic.

*Suggestion:* Segment by tenant and critical journey; global averages are unrepresentative. Record tenant scope and business criticality.

### Scenario D — Partial Region Lacks Telemetry

Region B has no alerts because collectors lost connectivity. Region A has confirmed impact.

*Suggestion:* Region B is UNKNOWN, not unaffected. Engage the regional owner and check independent sources/synthetics/business data.

### Scenario E — Retries Inflate Counts

2,400 attempts correspond to 800 logical operations. There are 120 definitively failed and 50 pending.

*Suggestion:* Report in logical operations; keep pending separate, and never call attempts users.

### Scenario F — Batch Impact Surfaces Late

A job wrote bad data at 23:00; an erroneous report was generated at 00:30 and opened by customers at 08:00.

*Suggestion:* Record data impact onset, publication/user-visible onset, and detection separately. Scope by batch, report, tenant, and recipients.

### Scenario G — Traffic Shift Creates a False Green

After draining traffic away from region A, region A's error rate drops to 0, yet region A users are being rejected.

*Suggestion:* Measure original demand and edge rejections, not only requests reaching the application. Record degraded/blocked scope.

### Scenario H — Sampling Misses Rare Errors

1% trace sampling shows zero errors across 100 retained traces, yet the ledger reveals duplicate transactions.

*Suggestion:* Trace sampling cannot cover rare side effects. Business ledgers/audits take precedence; note sampling and do not conclude unaffected.

### Scenario I — Recovery Varies by Cohort

Web recovered at 09:30; legacy mobile recovered only after token refresh at 10:15.

*Suggestion:* Record impact intervals and recovery separately per client version. Do not use web's milestone as full-service recovery.

### Scenario J — Delayed Dependency Impact Downstream

The payment provider stabilized, yet the callback queue remains backlogged and order statuses have not updated.

*Suggestion:* Scope includes background impact after provider recovery; check accepted/delivered/processed counts, oldest age, and user-visible state.

### Scenario K — Two Sources Conflict

Edge logs request timeout at 09:12:10, while app logs handler start at 09:11:40; clocks may be skewed.

*Suggestion:* Record clock uncertainty, correlation IDs, and event ordering; do not pick a timestamp by gut feel.

### Scenario L — Onset Only Known to Precede Alert

Alert at 09:15, dashboard retention starts only at 09:00, and 09:00–09:10 data was rolled up and lost.

*Suggestion:* Onset may be "no later than 09:15; earliest plausible before 09:00 cannot be ruled out." Document retention limits and check other sources.

## 22. Checklist for Determining Onset and Impact Scope

**Onset and Timeline**

- [ ] Impact onset, event, detection, ingestion, declaration, mitigation, and recovery are distinguished.
- [ ] Onset is tied to business/user impact, not merely CPU, deployment, or alert firing.
- [ ] Last normal and first impacted windows are identified where sources allow.
- [ ] Onset interval, best estimate, and confidence are separated clearly.
- [ ] Timestamps include timezones; clock skew, buffering, replay, and ingestion delay are accounted for.
- [ ] Distinct impact types (user-visible, data, batch, security) have separate timestamps where needed.

**Scope**

- [ ] Journey, operation, service, and environment are identified.
- [ ] Region, tenant, client/version, dependency, and time are segmented as needed.
- [ ] Technical scope and user/business scope are separated.
- [ ] Labels distinguish confirmed affected, likely affected, checked unaffected, and unknown.
- [ ] User counts are never inferred from request attempts; denominators and units are explicit.
- [ ] Cohorts with differing onset/recovery times are tracked separately.
- [ ] Indirect impact, queues, callbacks, batches, and data side effects are examined.

**Evidence and Confidence**

- [ ] Sources, query/version, time ranges, event-time/ingestion-time, and sampling are recorded.
- [ ] Appropriate business evidence or independent sources are included.
- [ ] Missing telemetry, clock uncertainty, retention, and unobserved scope are stated specifically.
- [ ] Impact snapshot includes as-of, version, preparer/reviewer, and next update.
- [ ] "No alerts" is never used as proof that a cohort is unaffected.

**Coordination and Communications**

- [ ] IC receives onset interval, scope, business consequences, confidence, and unknowns.
- [ ] Each critical unknown has an owner and update milestone.
- [ ] SEV is decided per policy, not derived from an arbitrary score.
- [ ] Communications do not overstate scope or assert unproven root causes.
- [ ] New snapshots are created as evidence evolves; old history is preserved.

## Key Takeaways

**Onset is not when the alert rings; scope is not the entire system simply because one service emits errors.** Identify user/business impact first, separate event time from ingestion/detection time, bracket onset into a grounded interval, and break scope down across journeys, tenants, regions, clients, operations, and dependencies.

A strong impact assessment clearly shows **what is confirmed, what is likely, what was checked with nothing seen, and what remains unknown**. Record sources, denominators, timezones, sampling, clock uncertainty, and who owns verifying the remaining gaps. As new evidence emerges, update versioned snapshots rather than rewriting history. That enables the Incident Commander to classify and coordinate effectively, engineering to mitigate the right cohorts, communications to stay truthful, and postmortems to rely on trustworthy data.
