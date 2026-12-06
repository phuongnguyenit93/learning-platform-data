# Verifying Data Correctness, Freshness, and Accessibility

## Learning Objectives

After this lesson, learners can:

- Explain why **service resumption** does not equate to data being **accurate**, **sufficiently fresh**, and **accessible to authorized users**; separate these three property groups when verifying service recovery.
- Choose **data invariants**, sources of truth, reconciliation checkpoints, and appropriate tests across synchronous data, asynchronous pipelines, caches, replicas, read models, files, and external integrations.
- Measure freshness via **source versions/events, replication or CDC lag, watermarks, TTLs, and visibility latency**; distinguish genuinely fresh data from data merely returned fast, while avoiding clock skew and idle-event traps.
- Verify **accessibility** for authorized roles, separate false denies from expected denials, and test tenant boundaries, security policies, and end-to-end download paths.
- Build **recovery gates** covering journeys, cohorts, SLIs, business deadlines, mature observation windows, integrity, permissions, and backlog status.
- Coordinate safe verification and recovery in **Incident Command**, communicate accurately when APIs are healthy while data remains missing/wrong/stale/inaccessible, and feed lessons into runbooks, blameless postmortems, and drills.

## 1. Why Is Data a Separate Recovery Condition?

After an order service suffers an outage and restarts, the gateway returns HTTP `200 OK`, pods show `Ready`, and CPU drops. Yet:

- Customers who just paid see **"Unpaid"** because the read replica lags behind updates.
- Some orders show **CONFIRMED** even though the provider has not confirmed the final outcome, risking divergence between two systems.
- Buyers open invoices and receive `403 Forbidden` because the object storage signer or policy was not properly restored.
- A support agent accidentally views another tenant's documents if permission boundaries were relaxed to "fix 403 errors."

These four events are not the same failure type. They relate respectively to **freshness**, **correctness/semantics**, **authorized accessibility**, and **unauthorized access prevention**. High HTTP 2xx rates at the gateway cannot measure any of them.

In the **Service Recovery** chapter of **DEVOPS_INCIDENT_MANAGEMENT**, recovery verification rests on user impact, transaction integrity, safety, and stability. This lesson is not about proving "every byte in the database is 100% spotless," but about defining **which critical data conditions require trustworthy evidence** before the Incident Commander declares recovery.

> **Principle:** "Queryable" does not mean "accurate"; "accurate at the source" does not mean "users see the latest revision"; and "one person can download data" does not mean "every authorized user can access it without leaks."

### 1.1. Three Axes and Three Questions

| Axis | Core Question | Example Failure Despite HTTP 200 |
| --- | --- | --- |
| **Correctness – integrity / accuracy** | Do values, relations, states, and side effects obey the business contract? | Payment succeeded, yet order ledger misrecorded or one refund posted twice |
| **Freshness** | Does user-visible information reflect source changes within allowed lag? | Order page shows state from 7 minutes ago despite source DB updates |
| **Accessibility – valid / safe access** | Can authorized users read/use scoped data while unauthorized users stay blocked? | Valid seller hits 403, or seller B sees shop A's invoice |

The three axes are **related but non-interchangeable**. A read replica can serve **accurate historical snapshots** that still fail freshness SLAs. A 100% accurate PDF invoice is useless if its rightful owner cannot download it. A fast API returning files for the **wrong tenant** is a critical security failure.

### 1.2. Do Not Lump "Data Recovery" into "Server Up"

```mermaid
flowchart LR
    A[Users and roles] --> G[Gateway / AuthN / AuthZ]
    G --> API[Business API]
    API --> DB[(Canonical writer / ledger)]
    DB --> CDC[CDC / event stream]
    CDC --> R[(Read replica / search index)]
    API --> Q[[Async queue]]
    Q --> W[Worker / reconciliation]
    W --> DB
    API --> O[(Document object storage)]
    R --> UI[View / search / dashboard]
    O --> DL[Authorized download]
    UI --> A
    DL --> A
```

Here, the writer may recover before CDC, replicas, search indexes, workers, object storage, and download policies. **Different technical paths serve different journeys**; a healthy writer probe does not prove every node on the diagram recovered.

## 2. Understanding "Correctness": Beyond Comparing Two Tables

### 2.1. What Does Correctness Encompass?

| Aspect | Verification Question | Example |
| --- | --- | --- |
| **Integrity** | Are records missing, duplicated, key-mismatched, relation-broken, or violating constraints? | One logical order spawns two settlement rows |
| **Semantic correctness** | Do states reflect business rules and external evidence? | Provider confirms decline, yet order shows PAID |
| **State transitions** | Do state changes follow valid state machine transitions? | CANCELLED order moves to DISPATCHED without justification |
| **Idempotency** | Does one logical operation produce side effects at most once per contract? | Retry after timeout creates two charges |
| **Authorization / integrity** | Did the right authorized actor mutate the right resource with proper audit? | Seller from shop B edits shop A's order |
| **Reconciliation** | Is data reconciled across systems by source, time, and business key? | Payment provider ledger ↔ internal ledger ↔ order state |
| **Provenance** | Is it clear which source, revision/snapshot, and timestamp produced the data? | Invoice shows totals from an older order revision |

An operation **properly rejected by business rules** can be a **valid** business outcome, not a technical error. If the provider declines payment for insufficient funds, the order must end in an appropriate declined state; never change it to "PAID" just to boost success metrics.

### 2.2. Define Invariants Before Measuring

Illustrative invariants for an order system:

1. Each **logical payment intent** never produces multiple successful charges violating the idempotency contract.
2. `PAID` status requires valid provider/ledger evidence, not merely a transient HTTP response.
3. Invoice totals and currencies match the accepted transaction snapshot and rounding rules.
4. Each order belongs to its proper tenant/shop and is readable/editable only by authorized principals.
5. Once a uniquely keyed event completes, retries must not create invalid duplicate state transitions.
6. **UNKNOWN** outcomes after network timeouts must be reconciled, never coerced to `FAILED` or `SUCCEEDED`.

**The business contract determines** which invariants truly hold. "An order can never have two payment intents" could be false if users may switch payment methods; anchor rules to **logical intents and side effects** rather than overly broad assumptions.

### 2.3. Choose the Source of Truth per Question

"Source of truth" is not always a single table:

- **Payment final outcome:** may require provider confirmation and ledger per contract; application cache is insufficient.
- **Order lifecycle:** canonical order state paired with transition events/audits.
- **Invoice content:** signed issued document/snapshot and corresponding business transaction.
- **Search availability:** source catalog is canonical for products; search index is derived with an allowed lag budget.
- **User access:** identity provider, approved policies, resource ownership, and audits—not merely a `role` field in logs.

When two sources disagree, **never pick whichever reports a higher success rate**. Record source, revision, timestamp, consistency semantics, and tie-breaking rules. During incidents, keep `UNKNOWN` where appropriate until reconciled.

### 2.4. Signals That Do Not Prove Correctness

- API returns 200/202.
- A consumer ACKed the message.
- Read replica reconnected to primary.
- File CRC/checksums prove bytes did not corrupt in transit, **not** that the file belongs to the right user or business record.
- Two dashboards fed by the same pipeline agree.
- Zero duplicate errors appear in logs that are currently dropping records.
- A tiny sample reveals no invariant violations.

Conversely, a single **confirmed discrepancy** in charges, tenant isolation, or final states can keep a hard gate failing even when average success rates look high.

## 3. Understanding "Freshness": How Up-to-Date Is User-Visible Data?

### 3.1. Freshness Is Not Single-Query Latency

A query can return 200 in **40 ms** while serving a snapshot from **10 minutes ago**. Distinguish:

- **Response latency:** time taken to answer a request.
- **Data age:** timestamp/revision of the source event/snapshot represented in the response.
- **Replication / CDC lag:** how far source commits lead what consumers/read models have applied.
- **Visibility delay:** elapsed time from a successful source mutation until an authorized actor can see it.
- **Business staleness budget:** maximum lag permitted by product expectations (e.g., order status within 120 seconds).
- **Cache TTL:** upper bound a cache *may* hold stale data; alone, it does not bound freshness if invalidation, queues, or indexing add extra lag.

For example, a customer pays at 14:10 and the source confirms at 14:11, yet at 14:16 the order page still shows `PENDING`. A 50 ms query **does not pass the freshness gate**.

### 3.2. Consistency Models Shape Verification

| Property / Commitment | What to Check | Recovery Example |
| --- | --- | --- |
| **Strong / linearizable read** (if guaranteed) | Reads after committed writes reflect a consistent total order | Reading from writer / strong-consistency path shows new state |
| **Read-your-writes** | Same session/user sees their own committed mutations immediately | Buyer who just placed an order sees it even if replicas lag |
| **Monotonic reads** | User never sees state regress to an older revision across reads | Order page showing CONFIRMED does not revert to PENDING on another replica |
| **Eventual consistency** | Replicas may lag, yet converge within product limits | Search index updates shortly after source catalog |
| **Snapshot / report freshness** | Reports reflect data up to a clear cutoff timestamp | Finance sees "as of 14:00," not misrepresented as real-time |

**Do not assume every system guarantees linearizability.** Where eventual consistency applies, "accurate data" includes older revisions within the allowed budget—yet exceeding that budget is still degradation. Document each journey's exact contract.

### 3.3. Timestamp Types Must Be Distinguished

| Timestamp | Where Generated | What It Answers | Risk |
| --- | --- | --- | --- |
| `event_time` | When business event occurs/is created | Event order and semantics | Clock skew, late-arriving events |
| `source_commit_time` | When write commits at source | When source change took effect | Source clock and timezone |
| `export_time` | Exporter/CDC emits change | Where pipeline transmission delayed | Retries, buffering |
| `ingest_time` | Pipeline/index receives record | Ingest delay | Not business T0 |
| `applied_at` | Read model applies event | When replica caught up | Clock drift vs. source |
| `observed_at` | User/synthetic reads and checks | User-visible impact | Cache/CDN/permission differences |

Never subtract two timestamps from **unsynchronized hosts** and claim millisecond-accurate lag. Where possible, use **commit offsets/LSNs, sequence numbers, source watermarks, and applied watermarks within the same ordering system**; use wall-clock timestamps only when semantics and clocks are trustworthy.

### 3.4. Watermarks Beat a "Replica Connected" Snapshot

Suppose the source event stream committed up to `sequence=12,500`, while the read model applied up to `sequence=12,140`. A gap of **360 events** proves it has not caught up, though it **cannot convert directly to seconds** when event rates vary. Checking time thresholds requires matching commit/snapshot timestamps or measuring end-to-end visibility latency on concrete events.

```text
Source high watermark:  sequence 12,500
Applied watermark:      sequence 12,140
Difference:                360 events

Conclusion: read model has NOT caught up to source.
DO NOT conclude: read model is exactly 360 seconds behind.
```

If the source emits **no new events** for 10 minutes, `time() - last_applied_event_time` rises, yet that **alone does not prove the replica is broken**. Watermarked heartbeats or authorized safe synthetic write/read checks separate "no changes" from "stalled replica."

### 3.5. Verifying User-Facing Freshness

Select a source change with a **known commit/revision** in a test tenant and verify when the live user read path surfaces that revision. In production, prefer observing existing events or approved synthetics rather than writing fake customer orders.

- Same actor right after write → verifies read-your-writes if contracted.
- Different authorized actor → verifies visibility across replication/CDC/caches.
- Legacy mobile app and web → checks client caches, CDN, ETag, and session behavior.
- Search/reports → inspect index/snapshot watermarks; never treat `HTTP 200` as fresh.
- Multi-region/multi-tenant → measure lag on **affected segments**, not global averages.

**Unchanged records** still look "correct"; testing freshness requires records with recent mutations or reliable watermarks, not static records untouched for days.

## 4. Understanding "Accessibility": Success for Whom and at Which Layer?

### 4.1. Accessibility Spans Multiple Layers

An authorized user downloading an invoice traverses:

```mermaid
flowchart LR
    U[Authorized buyer] --> L[Login / session / MFA]
    L --> A[API AuthZ + tenant/resource scope]
    A --> M[Metadata / invoice link]
    M --> S[Signer / KMS / object storage]
    S --> C[CDN / HTTPS download]
    C --> V[Valid, readable PDF]
```

Failure modes include:

- `401` from invalid sessions/tokens or unrefreshed token caches.
- **False deny** `403` for a genuinely authorized actor/resource.
- Object storage signer using stale keys, pre-signed URLs expiring before download, or KMS policies blocking decryption.
- File exists, yet object ACL/tenant mapping is wrong.
- URL is reachable, yet returns the wrong file or corrupted bytes.
- File reachable only from inside the VPC, failing for external client networks/apps.
- Backend returns 200 while response latency/size breaks acceptable UX.
- **False allow:** unauthorized principal downloads someone else's document.

Separate **availability** (the path works) from **authorization correctness** (who is allowed). Never cure false denies by opening policies wide, giving admin tokens to regular accounts, or bypassing tenant isolation.

### 4.2. Positive and Negative Tests Must Run Together

| Scenario | Valid Expectation | If Failed |
| --- | --- | --- |
| Buyer-A downloads order A's invoice | Allowed, accurate content, within deadline | False deny / unavailable / wrong content |
| Buyer-B downloads order A's invoice | Denied, zero metadata/file exposure | False allow / security incident |
| Seller-ShopA views shop A orders per permissions | Accurate data and permissions | Valid access failure |
| Seller-ShopB views/edits shop A orders | Denied per policy | Tenant isolation breach |
| Finance read-only opens org A report | Readable, fresh per contract | Availability/freshness failure |
| Finance read-only edits settlement | Denied, zero side effects | Authorization breach |
| Pre-rollback old token / post-rollback new token | Follows refresh/revocation policy | Cache/claim propagation bug |

Negative checks must run solely against **authorized test accounts, test tenants, and test data**. Never enumerate real customer IDs or attempt privilege escalation to "verify quickly." If real unauthorized access is suspected, coordinate security response, preserve evidence, and contain impact.

### 4.3. Read HTTP Errors Semantically

A `403` rejecting an unauthorized user is **correct system behavior**. Conversely, a `200` returning another tenant's data is a severe failure. Therefore:

- For **positive accessibility SLI**, the denominator includes **valid intents from authorized principals**; false denies count as failures.
- For **negative security gates**, verify proper denials and **zero unauthorized mutations/reads** within test and audit scope.
- Never merge two incompatible denominators into one "access success rate" to polish dashboards.
- Never drop denied requests from authorized users out of the denominator just because they failed before the handler.

### 4.4. Permission Correctness Must Hold Across Rollbacks

Application rollbacks or database restores can mismatch role mappings and session policies across versions. Confirm **policy version/effective time**, token issuance times, cache TTLs, and paths through workers or pre-signed URLs. Never assume fresh logins succeeding guarantees pre-existing sessions work.

## 5. Turning Three Axes into Recovery Gates

### 5.1. Define Journeys, Cohorts, and Thresholds Before Checking Results

A verification contract requires:

1. **User journey:** what the user does and expected final state.
2. **Principal and permissions:** who can read/write, which tenant, how false allows/denies are handled.
3. **Logical operation:** counting unit unaffected by HTTP retries or event redeliveries.
4. **Canonical reference:** authoritative source for correctness, version/offset.
5. **Freshness contract:** allowed lag, target snapshot/replica/index, and measurement method.
6. **Accessibility contract:** authorized actor completes action via real route/device within deadline.
7. **Safety conditions:** no duplicate charges/refunds, cross-tenant leaks, audit loss, or broken state machines.
8. **Windows and confidence:** sample size, maturity window, telemetry lag, segmentation, and stability duration.
9. **Backlog:** pending/unknown/retry/DLQ, owners, and handoff rules if policy allows.

**Illustrative thresholds are not universal standards.** Business owners and ICs set them from SLOs, severity, service fault tolerance, and safety rules—never picking 99% just to "pass easily."

### 5.2. Three-Axis Recovery Gate Template

| Gate | Unit and Outcome | Illustrative Threshold | Additional Conditions |
| --- | --- | --- | --- |
| **Correctness / outcome** | Logical orders with final state verified against business source within 5 min | ≥ 99% over mature cohorts | Zero duplicate/lost side effects; unknowns reconciled |
| **Freshness** | Authorized order-state reads reflect source revision within 120s visibility budget | ≥ 99% within 120s | Sample must include **recently changed** records; watermarks checked |
| **Accessibility** | Authorized invoice download intents return the **right document** within 5s | ≥ 99% on sufficient cohort | Zero cross-tenant access; zero unauthorized exposure |
| **Stability** | Gates hold across consecutive post-recovery windows | e.g., 2 × 10-min cohorts | Every outcome matured and past ingest lag |
| **Backlog / data integrity** | Backlog/unknowns, replays, and audits safe | Per policy | Do not use DLQ to "hide" unfinished work |
| **Telemetry confidence** | Counting sources complete, fresh, and cross-checked | Per runbook | Never read no-data as zero success/failure |

If any **hard safety gate** fails, never declare full recovery even if all three percentages pass. Multi-row averages cannot offset a tenant isolation breach or duplicate charge.

### 5.3. Technical Success Differs from User Success

For example, `GET /invoice/{id}` may show 99.9% HTTP 200 while only 75% of documents are **accurate, uncorrupted, properly authorized, and downloadable within 5 seconds**. The accessibility gate must measure **accurate document + permission**, not HTTP 200 alone.

Likewise, an order API might write `CONFIRMED` even before the payment provider confirms: correctness requires **external + internal** reconciliation, not just matching a status column string.

### 5.4. Two Mature Windows and Safety Guardrails

Suppose the correctness deadline is 5 minutes. For a cohort starting **14:55–15:05**, you must wait until at least **15:10**, plus verified ingest/audit lag, before finalizing all on-time outcomes. Meanwhile, **security and duplicate side-effect guardrails require continuous monitoring**—never wait for a window to finish before reacting to active danger.

No universal window count or length fits all services. Low-traffic features or multi-hour business flows may require synthetics, explicit insufficient-data reporting, or an alternative approved verification policy.

## 6. Correctness Measurement and Uncertainty Bounds

### 6.1. Do Not Mark Unknown States as Failed

Out of 1,000 eligible logical orders matured at 5 minutes:

- 992 reconciled and **accurate on time**.
- 5 confirmed **not meeting** on-time correctness (late, contract-failed, or verified mismatch).
- 3 **UNKNOWN** due to missing final evidence for classification.

If the denominator is verified complete and the three sets are disjoint, the valid rate lies within:

```text
Lower bound = 992 / 1000       = 99.2%
Upper bound = (992 + 3) / 1000 = 99.5%

True on-time outcome rate lies in [99.2%, 99.5%].
```

This is a **logical bound interval**, **not a statistical confidence interval**. Against a 99% minimum gate, the lower bound passes the **rate gate**, yet the three UNKNOWNs still need owners and reconciliation. If any of those three UNKNOWNs suffered a timeout-after-commit, never replay blindly with a new idempotency key.

### 6.2. Wrong Data Differs from Incomplete Data

- **Verified mismatch:** provider reports one state while canonical ledger records another under contract. This is a correctness issue to triage and resolve.
- **Valid pending:** operation still in progress before its deadline. Exclude from mature set; do not mark failed prematurely.
- **Overdue pending:** past deadline with no final outcome. Counts as **not on-time** under the SLI with noted confidence, while side-effect state may be **UNKNOWN**.
- **Unknown due to missing telemetry:** insufficient source data to determine state; never infer "zero errors."
- **Known late:** valid final outcome arrived after deadline; not on-time, still assess user impact.

One incident can simultaneously lower on-time correctness SLIs and leave unreconciled data risks. Avoid lumping everything under "DB corruption"; separate outcomes, freshness, and missing evidence.

### 6.3. Keep Denominators Independent of Failures

Pulling the denominator solely from succeeded rows in a read model drops **lost-event** operations and inflates rates. Denominators must originate from a reliable logical intent recorder aligned by cohort/time and cross-checked against ingress/audits. Never count retries, duplicate webhooks, or multiple events as distinct logical orders.

If the intent source itself lost data, the bounds above **no longer hold**. Document denominator uncertainty, seek corroborating sources, and keep the gate **UNVERIFIED** instead of fabricating precision.

## 7. Axis-by-Axis Recovery Workflow Without Adding Risk

### Step 1. Identify User Impact and Critical Data List

The IC records affected journeys, regions, roles/tenants, T0, and severity per policy; classify **wrong data**, **stale data**, **inaccessible data**, and **unauthorized access**. A single customer-facing symptom may span multiple axes.

### Step 2. Map Sources, Derived Data, and Access Paths

Trace writer → binlog/WAL/CDC → consumer → read model/cache/index → API/CDN → actor. Mark payment/provider, audit, and object storage boundaries. Identify canonical sources per field, derived stores, and committed consistency models.

### Step 3. Audit Evidence Quality Before Concluding

Inspect:

- Logical operation numerators, denominators, cohorts, and timestamps.
- Event/commit/ingest/observed timestamps, clock skew, and sampling.
- Source high watermarks, applied watermarks, DLQs/retries, and ingest lag.
- Business ledgers, provider results, audit coverage, and tenant tests.
- Effective versions of configs, roles, and feature flags.

If logs/traces dropped during overload, "no mismatches observed" is not strong counter-evidence. Sources sharing a collector can fail together.

### Step 4. Form Mechanism Hypotheses and Safe Checks

Examples:

- **H1 – Writer storing wrong data:** if true, canonical state mismatches provider/audit; even caught-up read models show bad data.
- **H2 – CDC/replica lag:** canonical state is right while applied watermark trails, leaving reads stale.
- **H3 – Broken document access permissions:** objects exist accurately while signer/ACL blocks valid actors; negative tests may still block properly.
- **H4 – Telemetry-only failure:** business sources and live synthetics are healthy while metric pipelines/queries lack coverage.

Multiple hypotheses **may hold simultaneously**. Favor bounded read checks and discriminating evidence over adding production load just to test guesses.

### Step 5. Choose Mitigations and Data Protections

Options include temporarily displaying **"verifying payment status"** instead of unverified `PAID`; pausing risky writes during reconciliation; routing reads to fresher sources within capacity; or restricting file features if cross-tenant leaks threaten.

**Never** disable AuthZ, flush all caches, replay all events, uncap workers, or overwrite canonical state merely to turn dashboards green. Every intervention needs an owner, scope, benefit, side effects, guardrails, and rollback/compensation plan.

### Step 6. Restore the Pipeline in Grounded Order

Depending on architecture:

1. Verify the writer/canonical ledger is stable with **zero committed-write loss** beyond policy.
2. Check event log / CDC checkpoints and safe resume criteria.
3. Restore read models/replicas, watch watermarks/lag, and prevent reprocessing duplicate side effects.
4. Verify cache invalidation/TTLs and visibility of new revisions.
5. Fix signer/ACL/KMS/policies per least privilege; test positive/negative access with fixtures.
6. Reconcile pending payments/orders/invoices against truth sources; handle unknowns via idempotency.
7. Re-enable capabilities progressively by cohort/canary; monitor user outcomes and resources.

Actual order varies and must follow runbooks. Never treat "rebuild index" or "resume CDC" finishing as proof users see accurate data.

### Step 7. Evaluate All Three Gates Across Mature Cohorts

Measure separately:

- **Correctness:** logical operations have final states matching canonical/provider/ledger and invariants.
- **Freshness:** eligible reads observe new revisions/snapshots within visibility budgets.
- **Accessibility:** authorized actors access the right resources on time while unauthorized actors stay blocked with zero side effects.

Check affected cohorts/regions/clients/tenants first, then adjacent segments to catch **spillover**. Any gate lacking evidence cannot be marked HEALTHY.

### Step 8. Reconcile Backlog and Confirm Sustainable Capacity

Track pending/unknowns, retries/DLQs, committed-but-unmaterialized events, undownloaded invoices, and financial states needing reconciliation. Assess capacity as normal load returns; clearing source lag at off-peak traffic is insufficient if pipelines fall behind again at peak.

### Step 9. Record Decisions, Communicate, and Hand Off

The IC consolidates evidence, hard gates, per-cohort states, `T_effective`, and `T_recovered`. The Communications lead states **what recovered versus what remains restricted**, never equating "API online" with "data accurate/fresh/safe." Remaining items require owners, deadlines, support paths, and reopen conditions.

```mermaid
flowchart TD
    A[Users see wrong/stale/inaccessible data] --> B[IC classifies impact, roles, cohorts]
    B --> C[Map canonical sources, replicas, CDC, cache, files, AuthZ]
    C --> D[Check evidence quality / clocks / watermarks]
    D --> E[Hypotheses & falsifiable checks]
    E --> F[Safe mitigation, preserve data]
    F --> G[Controlled pipeline repair or resume]
    G --> H[Measure correctness + freshness + authorized access]
    H --> I{Safety / tenant / payment violation?}
    I -- Yes --> S[Stop, isolate, reconcile, escalate appropriately]
    S --> E
    I -- No --> J{Gates mature and stable?}
    J -- Not yet --> K[Mark DEGRADED or UNVERIFIED, keep working]
    K --> D
    J -- Pass --> L[IC confirms recovery scope, communicates, monitors]
```

## 8. Illustrative Queries: Measuring Without Worsening the Incident

Metric/table names below are **hypothetical examples**. Real systems must verify metric types, labels, access controls, sampling, semantics, and retention. Production queries must bound scope and cost; avoid full scans, unauthorized cross-tenant queries, and PII output.

### 8.1. HTTP 5xx Is an Early Signal, Not Data Correctness

```promql
sum by (region) (
  rate(http_server_requests_total{
    service="orders-api", status_code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (region) (
    rate(http_server_requests_total{service="orders-api"}[5m])
  ),
  1e-6
)
```

A 200 API can still return stale or incorrect state. If the 5xx series **does not exist**, the expression may yield **no series**; never convert it to zero without verifying denominators, target health, and observability coverage.

### 8.2. CDC and Read Model Lag: Source, Target, Heartbeat

```promql
# Pipeline-computed lag gauge using source commit/watermark:
max by (region, projection) (
  read_model_visibility_lag_seconds{
    service="order-read-model"
  }
)
```

```promql
# Counter of rejected/failed event applications, hypothetical name:
sum by (region, projection) (
  rate(read_model_apply_failures_total[5m])
)
```

Any `visibility_lag_seconds` gauge needs an **exact definition** (which source timestamp versus which applied timestamp). If it merely computes `time() - last_seen_event_timestamp`, low-traffic periods report false lag; if the exporter dies, the gauge goes stale or disappears. Combine source heartbeats/watermarks, target health, and live visibility checks.

### 8.3. Authorized Download Success Must Match the Right Document

```promql
# Counts verified accurate document downloads, not just HTTP 200.
sum by (region, client_type) (
  increase(invoice_authorized_downloads_total{
    outcome="correct_document_within_deadline"
  }[10m])
)
```

Never divide this counter by a request counter from a **different cohort** to infer an SLI. A signed URL returning 200 with another tenant's file is a **safety incident**, not success. Measure authorized logical download intents separately; inspect expired-link retries and unknowns.

### 8.4. Illustrative SQL for Reconciling Final States

Assume an audit table has one row per **logical order**; `verified_final_within_deadline` is validated by a business reconciliation job against canonical ledger/provider contracts—**not copied from an out-of-sync read replica**:

```sql
-- PostgreSQL-like pseudocode; bound parameters only.
-- :from_utc, :to_utc, :as_of_utc, :scope_id are approved.
SELECT
    COUNT(*) AS eligible_orders,
    COUNT(*) FILTER (
      WHERE verified_final_within_deadline = TRUE
    ) AS verified_correct_on_time,
    COUNT(*) FILTER (
      WHERE reconciliation_outcome = 'UNKNOWN'
    ) AS unknown_outcomes
FROM order_reconciliation_audit
WHERE approved_scope = :scope_id
  AND started_at >= :from_utc
  AND started_at < :to_utc
  AND started_at <= :as_of_utc - INTERVAL '5 minutes';
```

Mandatory assumptions: `verified_final_within_deadline=TRUE` and `reconciliation_outcome='UNKNOWN'` are **disjoint**, one row = one logical order, audit records are complete, and the true contract deadline is 5 minutes. Operations completed late belong to **known not-on-time**, not UNKNOWN. Denominators must be **captured independently of outcomes**, or lost-event operations vanish from measurement.

Using a fixed 2-minute ingest margin is only an **illustrative buffer**. Real systems need **high watermark / audit completeness** evidence rather than assuming fixed buffers cover every late record.

### 8.5. Use Revisions/Offsets Rather Than Wall-Clock Read Times Alone

Illustrative bounded comparison pseudocode:

```text
expected_source_revision = order_event_log.latest_committed_revision(order_id)
observed_read_revision   = order_read_model.revision_returned_to_actor(order_id)

If observed < expected:
    read model had not caught up to source revision at check time.

If observed == expected:
    read surfaced that revision, yet content accuracy, permissions,
    and final business state still require verification.

If revision comparison is unavailable:
    mark insufficient evidence; use appropriate watermarks/ledgers/audits.
```

This is an explanatory model, not a production command. Test only within authorized scope; if revisions originate from multiple writers or undergo conflict resolution, comparison rules must match the actual contract.

## 9. Recovery After Failover, Replay, and Backup Restores

### 9.1. RTO/RPO Do Not Prove All Data Is Accurate

- **RTO – Recovery Time Objective:** target duration to restore defined functionality/serviceability. Not an automatic timer proving correctness.
- **RPO – Recovery Point Objective:** acceptable data-loss bound from recovery point (per design/policy), typically expressed in time. Not a default UI freshness threshold.
- **Freshness SLI:** latency from source change until users see the right revision on a specific read path.
- **Reconciliation completeness:** extent to which final states and side effects match truth sources.

A 5-minute RPO does not mean read replicas may lag 5 minutes during normal operations. Nor does restoring a backup reconcile post-checkpoint writes; check whether committed writes exist in the new canonical store or replayable logs.

### 9.2. What to Check After Failover

| Check Area | Question | Evidence |
| --- | --- | --- |
| **Writer election / fencing** | Is any old writer still accepting writes or causing split-brain? | Cluster/fencing state and consistency controls |
| **Commit durability** | Did pre-failover ACKed commits survive? | Transaction/commit logs and bounded reconciliation |
| **CDC continuity** | Are there gaps or duplicates between source WAL/LSN and consumer checkpoints? | Stream offsets, producer/applied watermarks, DLQs |
| **Read replicas** | Has each regional reader caught up with valid revisions? | Replication lag and targeted read visibility |
| **Caches / CDN** | Are stale items served beyond TTL/contract? | Cache versions, purge/invalidation audits, client checks |
| **Object storage** | Do files exist under right tenants, with valid checksums/metadata and working signers? | Verified downloads + content/ownership checks |
| **Security** | Do restored AuthZ, sessions/keys/KMS, and policies preserve least privilege? | Positive/negative synthetics and audits |
| **Payment / provider** | Have "timeout after commit" outcomes been reconciled? | Provider contracts, idempotency ledgers |
| **Observability** | Do measurement sources have full post-failover coverage? | Scrape/collector heartbeats, event counters, query freshness |

### 9.3. Why Replay or Rebuild Can Make Matters Worse

If CDC consumers redeliver events, **at-least-once delivery** can re-deliver duplicates; handlers must be idempotent or guarded by event/operation IDs. For financial side effects, never replay using a new ID just to "ensure processing." Similarly, rebuilding a search index can hammer the primary DB just as user traffic returns.

Before replaying, backfilling, or rebuilding:

1. Know exact source checkpoints and target ranges.
2. Separate **missing data** from **processed data not yet visible**.
3. Identify events with side effects, idempotency, and duplicate behavior.
4. Assess dependency capacity and set bounded batches/rate limits.
5. Assign owners, approvers, audits, guardrails, and stop conditions.
6. Monitor applied watermarks, business correctness/freshness, DLQs, and user impact step by step.

Never treat an ongoing production outage as an ad-hoc testbed. Under high uncertainty, isolating risky features and reconciling per runbook is usually safer than broad replays.

## 10. Hypothetical Case Study: API Recovers While Legacy Order States Stay Stale and Invoices Fail to Download

> **All system names, timestamps, figures, thresholds, and outcomes below are hypothetical for training.** They do not represent official SLOs, severities, or policies of any real service.

### 10.1. Architecture and Criteria

An order platform uses:

```mermaid
flowchart LR
    B[Buyer app] --> G[API gateway + AuthZ]
    G --> W[(Canonical order writer)]
    W --> C[CDC stream]
    C --> R[(Order read model / cache)]
    G --> R
    W --> L[Payment reconciliation ledger]
    G --> S[Signed invoice URL service]
    S --> O[(Invoice object storage)]
    O --> B
```

Three illustrative journeys/gates:

| Axis | Journey and Correctness Condition | Example Gate |
| --- | --- | --- |
| **Correctness** | New orders have final state reconciled consistently with payment ledger within 5 min | ≥ 99% mature logical orders over two 10-min windows |
| **Freshness** | Authorized order-state reads see data within 120s visibility budget vs. canonical change | ≥ 99% eligible reads with trusted source timestamps |
| **Accessibility** | Authorized buyer downloads **their own valid invoice** within 5s | ≥ 99% authorized download intents |
| **Safety** | Zero new duplicate charges or unauthorized invoice access; complete reconciliation | Hard gate per policy, non-negotiable |
| **Stability / coverage** | Sufficient samples by role/region and reliable telemetry | Two consecutive mature cohorts |

These levels are **illustrative only**. Correctness does not mean "every payment succeeds"; a consistently reconciled valid decline is also **accurate**. Data mismatch or access gates may impose stricter rules than SLI ratios.

### 10.2. Events and Evidence

**Hypothetical context:** A DB primary failover briefly interrupted the writer, and the CDC consumer failed to resume at the right checkpoint; the read model kept serving stale data. Simultaneously, infrastructure recovery left the object storage signer/policy missing permissions for **authorized buyers**, causing invoice false denies. Payment callbacks during the interruption left several outcomes needing reconciliation.

| Time (Hypothetical) | Event | Permissible Conclusion |
| --- | --- | --- |
| 13:40–13:50 | Canonical ledger, read model, and invoice downloads near baseline | Comparison baseline |
| 14:01 | DB primary failover begins | Candidate trigger event |
| 14:03 | New transactions begin timing out or missing final outcomes | T0 earliest user impact |
| 14:06 | CDC consumer stuck on old checkpoint; read model serves stale state | Freshness failure branch |
| 14:10 | Post-failover storage signer/policy rejects some authorized buyers | Accessibility failure branch; never relax permissions blindly |
| 14:12 | Writer and API back online, health probes green | Technical recovery, **missing all three gates** |
| 14:18 | Support and business SLIs confirm stale orders and failing invoices; IC coordinates | Remediating with two investigation tracks |
| 14:24 | CDC resumes from verified checkpoint; tracking source/applied watermarks | Intervention applied; data not yet caught up |
| 14:29 | Scoped signer/ACL fixed with positive/negative tests in test tenant | Safely recovering access |
| 14:32 | Reconciliation resolves unknown payment outcomes via ledger/provider | Recovering correctness |
| 14:34 | Applied watermark climbing, read model lag dropping | Recovering freshness |
| 14:35–14:45 | Capabilities improving, yet not all thresholds met | Partial recovery |
| 14:45–14:55 | Verify 1 window across three axes | Not yet two windows and deadlines |
| 14:55–15:05 | Verify 2 window | Must wait 5-min deadline + ingest |
| 15:12 | Both cohorts mature; audits/ACLs/watermarks verified; residual items resolved | Sufficient evidence to propose recovery |
| 15:15 | IC confirms recovered within scope and communicates | Hypothetical T_recovered |
| After 15:15 | Monitoring, handoff, and blameless postmortem | Do not assume all long-term improvements are done |

**T0 is logged at 14:03** on user impact, not 14:01 when failover started or 14:18 when the IC engaged. When computing MTTR per policy, separate technical recovery (14:12) from business/data recovery (15:15).

### 10.3. Cohort Table and Verified Calculations

Each window is 10 minutes, though **denominators reflect three distinct sets of logical intents**:

- Correctness: **1,000** logical orders started in the window, aged 5 minutes to reconcile final states.
- Freshness: **500** authorized order-state reads with reliable, comparable source event/revision timestamps; targeting recently updated entities rather than static records.
- Accessibility: **250** authorized invoice download intents evaluated for right file/tenant within 5 seconds; retries do not create new intents.

| Cohort / Window | Accurate Outcome ≤ 5 min (n=1,000) | Fresh ≤ 120s (n=500) | Right File ≤ 5s (n=250) |
| --- | ---: | ---: | ---: |
| Baseline 13:40–13:50 | 996/1,000 = **99.6%** | 498/500 = **99.6%** | 249/250 = **99.6%** |
| Incident 14:10–14:20 | 810/1,000 = **81.0%** | 315/500 = **63.0%** | 155/250 = **62.0%** |
| Partial 14:35–14:45 | 981/1,000 = **98.1%** | 455/500 = **91.0%** | 240/250 = **96.0%** |
| Verify 1, 14:45–14:55 | 996/1,000 = **99.6%** | 497/500 = **99.4%** | 249/250 = **99.6%** |
| Verify 2, 14:55–15:05 | 995/1,000 = **99.5%** | 496/500 = **99.2%** | 249/250 = **99.6%** |

Reading the results:

```text
Partial:
  Correctness  = 981 / 1000 = 98.1% < 99.0% (fails)
  Freshness    = 455 / 500  = 91.0% < 99.0% (fails)
  Accessibility= 240 / 250  = 96.0% < 99.0% (fails)

Verify 1:
  Correctness 99.6% ; Freshness 99.4% ; Accessibility 99.6%

Verify 2:
  Correctness 99.5% ; Freshness 99.2% ; Accessibility 99.6%

=> All three RATE gates pass across two mature windows.
=> Safety, reconciled data, role/tenant coverage, and stability
   must still be checked separately before declaring recovered.
```

**Do not infer from the table that 190 operations in the incident row had corrupted data:** 810 is operations verified accurate and on time; the rest could include known late, mismatches, or UNKNOWNs needing classification. Here correctness rate is the **on-time verified outcome SLI**, not "uncorrupted bytes." For invoices, 249/250 success still cannot excuse a single cross-tenant leak.

### 10.4. Mechanism Evidence per Axis

**Correctness:**

- Compare logical order business ledger against provider callbacks/status per contract and source audit—never use cache state as canonical.
- In this example, **18 legacy payment outcomes** from the outage needed reconciliation; by 15:12, all 18 had verified outcomes and zero new duplicate charges appeared within checked scope.
- Late-completing orders stay marked late in the on-time SLI rather than being reclassified as on-time.

**Freshness:**

- Source watermark advanced while the read model's applied watermark stalled from 14:06; after 14:24 applied watermark climbed and Verify windows passed visibility thresholds.
- Measure both source revision stamps and user-facing outcomes; seeing the consumer "RUNNING" is not enough.
- Inspect client caches/CDNs if apps still show old revisions after read models catch up.

**Accessibility:**

- Test authorized buyers downloading the right invoice along the real path; test a buyer from another test tenant getting **denied** without receiving content.
- Fix signer/ACL within least-privilege scope and log policy effective time. Never enable public-read to clear 403s.
- Audit detected no new cross-tenant access within checked scope and windows; this **does not absolutely prove** zero bugs outside scope.

### 10.5. Three-Axis Matrix Over Time

| Axis / State | 14:12 API Up | 14:52 Partial (cohort 14:35–14:45) | 15:12 Verified |
| --- | --- | --- | --- |
| Canonical writer / API | UP | UP | UP |
| Order correctness / outcome | UNVERIFIED / DEGRADED | 98.1%, fails | Passed two cohorts and audit |
| Read-model freshness | STALE | 91.0%, fails | Passed two cohorts, watermarks aligned |
| Authorized invoice access | FALSE DENY | 96.0%, fails | Passed two cohorts and negative tests |
| Unauthorized access | Insufficient evidence | Testing safety policy | Zero false allows observed in approved scope |
| Legacy payment unknowns | Unreconciled | In progress | 18/18 reconciled, zero UNKNOWNs left in group |
| Full data recovery | **No** | **No** | Grounds for IC to evaluate recovery |

The "14:52 partial" row evaluates the **14:35–14:45 window** after the last logical orders in that window aged 5 minutes (14:50) plus an assumed 2-minute audit ingest delay. Thus **14:52 is a retrospective cohort evaluation timestamp**, not numbers already visible at 14:40. In real incidents, record evaluation times **after cohort maturity plus ingest lag**, using only leading signals and already-mature operations for earlier updates.

### 10.6. Updates Matched to Verification Level

**14:14 – API technically restored, data insufficiently verified:**

> Order APIs are accepting requests again following infrastructure changes. However, some order statuses may display with delays, invoice downloads are failing for some authorized users, and the team is reconciling payment outcomes from the outage window. We have not confirmed full data recovery.

**14:38 – Recovering:**

> Order state synchronization has resumed and data lag is decreasing; invoice download policies have been adjusted within authorized scope. Some older transactions still require reconciliation, and user metrics have not yet cleared full verification windows. The team continues monitoring access permissions, freshness, and data accuracy.

**15:15 – Recovered per case policy:**

> Order status reconciliation, fresh data display, and authorized invoice download journeys have met service criteria across verified windows. Previously unknown transactions within the affected scope have been reconciled, and planned access safety checks found no new issues. The Incident Commander confirms recovery within the declared scope and maintains enhanced monitoring.

Never include payment details, order IDs, customer documents, tokens, or sensitive security configs in public updates.

## 11. Subtle Traps Across the Three Checks

### 11.1. Record Accurate in Content Yet Wrong in Time

An order status page might display a state that **was accurate at T−10 minutes**. If the product commits to freshness within 2 minutes, that breaches the freshness gate even without parse errors or double charges. Classify it clearly as **stale data** rather than blaming the canonical database.

### 11.2. Very Fresh Data That Is Wrong

A read model can keep up with the source every second while the source writes broken logic—such as settling wrong amounts or applying faulty tenant mappings. Good freshness does not prove correctness; verify invariants and reconcile against trusted business sources.

### 11.3. Accurate and Fresh Data That Users Cannot Read

An expired signed URL, broken KMS policy, or stale session role claim can cause false denies. Measure **end-to-end authorized user access**, not just DB read success. Never make private documents public to work around errors.

### 11.4. Easy-to-Access Data Served to the Wrong Person

A 200 response delivering accurate PDF bytes to the **wrong tenant** is a severe breach. It is not a minor drop offset by 99.9% accessibility. Keep hard security gates separate from authorized access rates.

### 11.5. Replicas Catch Up Only to Fall Behind Again at Peak

Once consumers resume, applied watermarks catch up during low traffic. If event processing throughput is lower than peak arrival rates, freshness degrades again. Recovery must evaluate **headroom and stability**, not just the moment lag hits 0.

### 11.6. Index Rebuilds Cause Temporary Incompleteness

During rebuilds, newly updated products may lack index entries, returning empty search results despite existing in the source. A 200 search returning empty results is not a valid user outcome. Check coverage and permissions rather than treating search 200s as full recovery.

### 11.7. Unknown Outcomes After Timeouts

A payment timeout may have committed at the provider. Retrying with a new key risks charging twice. Keeping UNKNOWN with an owner and safe reconciliation beats "filling in 100% data."

### 11.8. False Freshness from Clock Skew or Idle Events

If the source writes skewed event times, timestamp-based lag can appear negative or abnormally huge. When zero new events arrive, age since last event rises even while the replica is healthy. Use revisions/offsets, watermarks, heartbeats, and source-anchored visibility checks.

### 11.9. Measurement Sources Failing Alongside the Service

When collectors drop logs under overload, "zero permission/mismatch errors found" carries weak disconfirming weight. Check dropped records, ingest lag, business ledgers, provider audits, and independent scoped checks.

### 11.10. Global Averages Hiding Small High-Risk Cohorts

If heavy catalog reads in region B succeed while region A payers see stale data, overall data read rates may look near 100%. Scope gates to **actually impacted groups**, not only global totals.

## 12. Runbook Template: Post-Incident Data Verification Contract

This YAML is **training material**, not a production configuration:

```yaml
service: order-platform
purpose: "TRAINING_ONLY"
incident_scope:
  region: "region-A"
  journeys:
    - order_final_state
    - order_status_read
    - invoice_download
  roles:
    - "buyer"
    - "support_scoped"
measurement:
  unit: "logical operation / authorized read intent"
  source_of_truth: "canonical ledger + approved provider audit"
  time_source: "event/commit UTC; ingestion lag tracked separately"
  require_mature_outcomes: true
  denominator: "verified independent eligible intents by cohort"
  unknown_outcomes: "separate; never auto-success"
gates:
  correctness:
    min_verified_on_time: "99.0%"
    deadline: "5 minutes"
    invariants:
      - "no new duplicate charge"
      - "ledger/provider reconciliation complete in scope"
  freshness:
    min_within_budget: "99.0%"
    visibility_budget: "120 seconds"
    evidence: "source/applied watermark + updated-entity reads"
  accessibility:
    min_authorized_success: "99.0%"
    deadline: "5 seconds"
    positive_test: "correct invoice to authorized buyer"
    negative_test: "cross-tenant access denied without side effect"
  stability:
    windows: "2 consecutive mature 10-minute cohorts"
    traffic: "representative and capacity safe"
  observability:
    condition: "fresh, complete evidence or approved alternate"
  residual:
    condition: "pending, DLQ and unknown reconciled or owned by policy"
safety:
  do_not_bypass_authz: true
  no_unbounded_replay: true
  payment_idempotency_required: true
decision:
  approver: "Incident Commander under local policy"
  if_fail: "DEGRADED/UNVERIFIED/UNSAFE, continue mitigation"
  if_pass: "recovered in declared scope + enhanced monitoring"
```

Thresholds like 99%, 120 seconds, 5 seconds, and two windows are examples only. Real runbooks must name **SLI definitions, data owners, business owners, security owners, per-journey thresholds, and hard-gate breach protocols**.

### 12.1. Pre-Decision Evidence Table for the IC

| Gate | Evidence to Record | Status Logged |
| --- | --- | --- |
| Correctness | Logical cohorts, reconciliation audit, invariant checks, unknowns | PASS / FAIL / UNVERIFIED |
| Freshness | Source/applied watermarks, updated-entity visibility, TTL/cache | PASS / FAIL / UNVERIFIED |
| Authorized access | Positive role/tenant checks, real-user download success, client coverage | PASS / FAIL / UNVERIFIED |
| Unauthorized access | Negative checks, audits, zero side effects | PASS / FAIL / UNVERIFIED |
| Pending & data integrity | Legacy operations, idempotency, DLQs, owners | PASS / FAIL / OWNED FOLLOW-UP per policy |
| Stability / telemetry | Mature windows, headroom, collector/ingest health | PASS / FAIL / UNVERIFIED |
| IC decision | `T_effective`, `T_recovered`, approver, scope, communications | APPROVED / NOT APPROVED |

**Never substitute "UNVERIFIED" for "PASS."** When evidence is missing without a trusted alternate check, full recovery decisions must wait or transparently narrow the **declared scope** per policy.

## 13. Incident Command: Roles, Decisions, and Communication

| Role | Responsibility in Data Recovery |
| --- | --- |
| **Incident Commander (IC)** | Locks scope/severity, authorizes guarded changes, grades confidence, confirms gates and recovery milestone |
| **Business / Data owner** | Defines invariants, final outcomes, freshness budgets, and reconciliation rules |
| **Database / Storage SME** | Checks writer, commit durability, replica/CDC offsets, object integrity, recovery paths |
| **Payment / Integration SME** | Reconciles external outcomes, idempotency, and safe callbacks/retries |
| **Identity / Security SME** | Verifies AuthN/AuthZ, tenant isolation, signer/KMS/ACL, negative tests, and audits |
| **SRE / Observability** | Tracks business SLIs, latency, lag/watermarks, missing data, alerts, and affected cohorts |
| **Operations / Remediation lead** | Executes resume/backfill/flag/ACL fixes within authority, guardrails, and rollback |
| **Communications lead** | Accurately communicates journey states, remaining restrictions, and user guidance |
| **Scribe / Timeline owner** | Logs T0, `T_apply`, `T_effective`, gate outcomes, residual owners, and decisions |

### 13.1. Separate Four Milestones in Reporting

- **T0:** users begin experiencing wrong, stale, or inaccessible data.
- **T_technical_up:** API, writer, or infrastructure resumes serving.
- **T_data_verified:** all required correctness, freshness, access, and safety evidence is complete.
- **T_recovered / T_close:** IC confirms per policy and hands off/closes incident.

Never use "DB failover complete" as `T_recovered` if read replicas, invoice signers, and pending payments remain unrecovered. If only one journey recovered, record **partial recovery**.

### 13.2. When One Axis Passes While Another Fails

| Situation | Honest Message |
| --- | --- |
| Writer/API up, CDC still lagging | "Order intake is restored; some order details display with delays." |
| Read model fresh, ledger unreconciled | "Updated details are displaying, though some transaction outcomes remain under verification." |
| Data accurate/fresh, invoice download false deny | "Order statuses are restored; document downloads remain restricted for a subset of users." |
| High SLI, yet cross-tenant access found | "The team is addressing a data access risk under security protocols; safe recovery is not confirmed." |
| All rates pass, owned unknowns remain | "Service criteria are met within scope; remaining items needing reconciliation are managed under policy." |

Never declare "no data was lost" solely from finding zero error logs; ruling out data loss requires evidence of commit durability, backfill/reconciliation, and inspection scope.

## 14. Blameless Postmortems and Preventive Improvements

Postmortems must explain **why APIs looked green before data was trustworthy**, rather than stopping at "on-call forgot to check the replica." Useful questions:

1. Why did failover restore the writer without safely resuming CDC from its checkpoint?
2. Why did alerts track only `up`/5xx instead of source/applied watermarks and user-visible freshness?
3. Why did storage signer permissions drift during infrastructure recovery?
4. Why did business outcomes and payment statuses lack timely reconciliation sources?
5. Did tooling conflate `200 OK` with accurate/fresh data outcomes?
6. Why did post-timeout unknown outcomes lack an owner and residual queue?
7. Did telemetry drops cause recovery to be declared earlier than reality?
8. How can runbooks, permissions, synthetics, and canaries catch similar defects earlier?

### 14.1. Data Recovery Postmortem Template

```text
Incident / user journey / severity:
Affected roles, tenants, regions, client versions:
T0 / T_detect / T_technical_up / T_data_verified / T_recovered:
Canonical sources, read models, CDC, and relevant checkpoints:
Invariants, payment/ledger reconciliation, unknown outcomes:
Freshness contracts, source/applied watermarks, cache/TTL:
Authorization/tenant tests, file access, signer/ACL versions:
Business SLI numerator, denominator, maturity, and sampling:
Decisions, guardrails, T_apply / T_effective, rollback options:
Residual operations / DLQ, owners, communications:
Uncertainty and alternative hypotheses:
Action items, owners, validation, and game days:
```

### 14.2. Verifiable Improvement Actions

| Gap | Action | Validation Method |
| --- | --- | --- |
| Writer healthy while read model stale | Alert on CDC high/applied watermarks and user-visible freshness SLI | Drill stopping consumer while API remains green |
| Missed commits on failover | Commit durability/reconciliation runbook and checkpoint verification | Staging failover simulation reconciling event offsets |
| Payment timeout after commit | Provider/ledger idempotency and unknown handling | Timeout-after-commit test verifying zero duplicate charges |
| Bad signed URL/ACL after rollback | Config contract tests + positive/negative tenant checks | Test valid buyer downloads while cross-tenant buyer is blocked |
| Using 5xx alone for recovery | Add correctness/freshness/access gates to incident dashboards | Game day: API 200 while read model stale |
| Stale cache/CDN | Revision-aware invalidation, explicit TTL/staleness budgets | Mutate test record and measure per-client visibility |
| Logs/traces lost under overload | Collector/ingest coverage alerts + independent business audit | Partial telemetry loss drill still detects user impact |
| Backfill overloads DB | Bounded replays, rate limits, capacity guardrails, owners | Staging load test measuring retries/DLQ and output |
| Conflated recovery milestones | Timelines tracking `T_technical_up` and `T_data_verified` | Review real incidents against public communications |

### 14.3. Game Day: "API Green, Data Not Yet Right"

A drill run **strictly in sandbox/staging or explicitly authorized scopes**:

1. Restore gateway and DB writer after a simulated failover.
2. Pause the CDC consumer so read models serve 200 with stale revisions.
3. Have a test buyer open an invoice with broken signer ACLs, triggering a false deny while cross-tenant negative tests stay blocked.
4. Create several mock logical payment operations with timeout-after-commit (no real funds).
5. Require the team to separate correctness, freshness, and access, and define gates and verification sources.
6. Have the team resume CDC from verified checkpoints, watch watermarks, and avoid duplicate side effects.
7. Restore signer/ACL under least privilege and test bidirectional permissions with fixtures.
8. Reconcile unknown payments in the test ledger, confirming zero duplicates.
9. Declare recovery only after two mature outcome windows and all hard security/data gates pass.
10. Draft status updates and a blameless postmortem with action owners.

Never inject production faults, scan real customer data, bypass AuthZ, or replay payments outside authorized procedures.

## 15. On-Call Checklist Before Confirming Data Recovery

- [ ] Defined **affected journeys and users**, not just HTTP/API health.
- [ ] Separated **correctness, freshness, and accessibility** and tracked each axis.
- [ ] Identified clear sources of truth/ledgers/contracts per critical data field.
- [ ] Verified state machines, idempotency, duplicates, loss, tenant ownership, and audits.
- [ ] Kept unclear payment/provider outcomes UNKNOWN with safe reconciliation.
- [ ] Established baselines and independent sources comparing canonical vs. derived data.
- [ ] Numerators/denominators measure **logical operations** or authorized read intents as defined.
- [ ] Cohorts are past deadlines, source vs. ingest times distinguished, telemetry trustworthy.
- [ ] Used revisions/commit offsets/watermarks or live visibility checks to measure freshness.
- [ ] Verified CDC/replicas/caches/CDN/indexes no longer serve data exceeding staleness budgets.
- [ ] Fast queries / 200s are not substituted for freshness or correctness.
- [ ] Authorized actors read/download the right data on time via real access paths.
- [ ] Unauthorized actors stay blocked; zero false allows or tenant leaks in verified scope.
- [ ] Zero unapproved AuthZ/KMS/ACL relaxations introduced to cure false denies.
- [ ] Backlogs (ready/in-flight/retry/DLQ) and payment unknowns resolved or owned per policy.
- [ ] Cohort/region/role gates passed across sufficient stability windows and representative load.
- [ ] Evaluated cache TTLs, pre-existing sessions/tokens, signer lifetimes, and safe rollback.
- [ ] Confirmed capacity headroom for replays/backfills and source stores as load returns.
- [ ] IC recorded T0, `T_technical_up`, `T_data_verified`, `T_recovered`, and verification sources.
- [ ] Communications lead accurately stated **recovered parts and remaining limits** without overclaiming.
- [ ] Gaps converted into runbooks, dashboards, tests, and blameless postmortems.

## 16. Self-Check Exercises and Hints

**Exercise 1 – API is up.** DB writer and `/health` are green, yet the app shows order statuses from 7 minutes ago. Can data recovery be declared?

**Hint:** No, if the visibility budget is under 7 minutes. Inspect read models, CDC high/applied watermarks, caches, and client paths. Separate technical up from the freshness gate.

**Exercise 2 – Correct or fresh?** The search index keeps up with source every second, yet source wrote the wrong tenant ID onto invoices. Which gate fails?

**Hint:** Correctness and hard security/data integrity fail. Good freshness does not prove data accuracy or proper access control.

**Exercise 3 – Fresh or accessible?** The invoice PDF is accurate and fresh in object storage, yet valid buyers receive 403. What needs checking?

**Hint:** Accessibility / false deny: signer, KMS/ACL, tokens/sessions, URL expiry, tenant-resource scope, and live download path. Never open policies to public access.

**Exercise 4 – Unauthorized access.** Buyer B downloads Buyer A's invoice because signed URLs permit cross-tenant reads. If 99.9% of downloads work properly, can it be declared recovered?

**Hint:** No. This is a false allow failing the hard security gate. Contain safely per policy and audit rather than offsetting with high rates.

**Exercise 5 – Event count vs. time.** Source offset is 12,500; applied is 12,140. How far behind is the read model?

**Hint:** Behind the source by 360 events in that sequence; **seconds** cannot be known yet. Use valid event-time/watermarks or visibility tests to convert.

**Exercise 6 – No new events.** `time()-last_event_timestamp` reads 600 seconds when the system had zero mutations for 10 minutes. Is the replica definitely broken?

**Hint:** No. There may simply be no new events. Use heartbeats, source high watermarks, applied offsets, and authorized synthetic visibility checks.

**Exercise 7 – Logical interval.** Out of 1,000 logical orders, 992 are verified-correct-on-time, 5 are known not-on-time, and 3 are unknown. Determine the rate bounds.

**Hint:** Lower = 99.2%; upper = 99.5%. A 99.0% rate gate passes on the lower bound, yet unknowns still require reconciliation and safety gates.

**Exercise 8 – Reading the three-axis table.** Partial phase shows correctness 981/1000, freshness 455/500, and accessibility 240/250. Against 99% thresholds on all three, can recovery be declared?

**Hint:** No. Rates are 98.1%, 91.0%, and 96.0%—all below 99%, aside from data safety and stability window checks.

**Exercise 9 – Mature windows.** Verify 1 and 2 pass all three rates, with the final window ending at 15:05, a 5-minute correctness deadline, and ~2-minute ingest lag. When can full outcomes be finalized?

**Hint:** Around 15:12 once ingest and audit lag are verified per assumptions. Never declare recovered at 15:05; keep continuous watch on hard guardrails.

**Exercise 10 – Timeout after commit.** The provider may have charged while the app timed out; on-call plans to retry with a new key to make the order succeed. Is this safe?

**Hint:** No. Unknown outcomes require checking provider/ledger and idempotency; a new key risks double-charging. Never coerce unknowns into success/fail.

**Exercise 11 – Index rebuild.** A rebuild finishes and search queries return 200, yet many products in the new cohort are missing. Conclusion?

**Hint:** Fails completeness/correctness or freshness per contract. Check applied watermarks, index coverage, product visibility, and source stores—not HTTP 200 alone.

**Exercise 12 – Ready queue = 0.** After backfill, the ready queue is empty while DLQ has 200 events and 30 invoice statuses remain unverified. Can data be declared accurate?

**Hint:** Not from ready queue alone. Triage DLQ, in-flight, reconciliation audits, and logical statuses; never blind-replay.

**Exercise 13 – RTO and RPO.** RTO is 30 minutes and RPO is 5 minutes. Does that mean the UI may show 5-minute-old data in normal operation?

**Hint:** No. RPO bounds acceptable data loss at a recovery point, and RTO bounds recovery duration by definition; freshness needs its own contract/SLI.

**Exercise 14 – Permissions and downloads.** A signed URL returns 200 to an authorized buyer, yet delivers another customer's order file. Did accessibility succeed?

**Hint:** No. Accurate bytes/tenant/resource is part of success; this is a correctness/authorization failure, potentially worse than a false deny.

**Exercise 15 – Missing data.** A dashboard reports 0 mismatches while the collector stopped ingesting for 10 minutes. Is this strong evidence against data errors?

**Hint:** No. No-data is not zero; check collectors/heartbeats, sampling, and independent audit/ledger sources—never pass without coverage.

**Exercise 16 – Status update.** Rewrite "Service is completely back to normal" when API and writer are healthy while read model lags and invoice downloads return 403 for some buyers.

**Hint:** "Order APIs and canonical writes are back online. However, some order statuses display with delays and a subset of users cannot download invoices yet. The team is restoring data synchronization and access policies while reconciling transactions with missing outcomes; full recovery is not yet confirmed."

**Exercise 17 – Postmortem.** Following an incident with green APIs, stale replicas, and broken signers, propose two measurable action items.

**Hint:** Add a user-visible freshness SLI with source/applied watermark alerts and consumer restart/failover tests; add signer/ACL contract tests covering positive/negative tenant cases post-rollout/rollback, with owners and game day criteria.

---

**Key Takeaway:** **Verifying data correctness, freshness, and accessibility** addresses three distinct pillars of **service recovery**. Live APIs, functioning writers, and green 5xx dashboards can still coexist with **wrong states, stale reads, or broken/unsafe permissions**. Validate invariants and reconcile against truth sources, measure visibility via revisions/watermarks, test positive/negative access on authorized test fixtures, evaluate business SLIs on mature cohorts, and enforce hard safety gates. The Incident Commander confirms recovery strictly within **proven scope**, hands off backlogs safely, and uses blameless postmortems to strengthen runbooks, alerts, and drills.
