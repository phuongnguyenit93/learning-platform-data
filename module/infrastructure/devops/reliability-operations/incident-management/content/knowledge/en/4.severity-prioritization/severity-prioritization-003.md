# Assessing Impact on Availability, Latency, and Correctness

A system returning HTTP 200 does not mean users completed their task. A checkout page may load successfully yet take 20 seconds; a transaction may confirm quickly yet be recorded twice; a service may operate normally in most regions while one customer group cannot access it at all. When classifying an incident, examine three complementary impact dimensions:

- **Availability:** Can users perform the required task?
- **Latency:** Does the task complete within a timeframe that is still useful to users?
- **Correctness:** Are the results and data state accurate per business rules, consistent, and safe?

This lesson belongs to the **Severity and Prioritization** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. Its goal is to evaluate impact from technical signals through to real user experience, use evidence to propose severity, support the Incident Commander (IC) in coordinating investigation and mitigation, communicate with evidence, verify recovery, and drive improvement via blameless postmortems.

> **Practical Principle:** Measure all three dimensions at the user-journey boundary; never infer "service is healthy" from a single aggregate metric. When multiple dimensions are affected, classify according to **the most severe consequence supported by evidence**, while documenting all remaining dimensions in full.

The SEV scales and thresholds in this lesson are **illustrative examples**, not mandatory standards. Organizational policy determines classification thresholds, critical user cohorts, upgrade/downgrade authority, and notification procedures.

## 1. Defining Impact by User Journey

### 1.1. A Journey Can "Succeed" in Multiple Ways

Consider a purchase journey: user opens page → adds item to cart → confirms order → pays → receives order confirmation.

| Observation Dimension | Question in the Purchase Journey | Failure Example |
|---|---|---|
| Availability | Can eligible users create and pay for an order? | Cannot create order due to timeout or service unavailable |
| Latency | Do users complete the order within an acceptable time? | Checkout takes 25 seconds; many users abandon |
| Correctness | Do order, money, inventory, and confirmation match reality? | Customer charged twice; order placed successfully yet system records "failed" |

An API request returning `200` may satisfy protocol-level success yet **fail business-level success**. Conversely, a `4xx` caused by invalid user input may be valid handling rather than an availability incident. Therefore, before building dashboards or severity rules, explicitly document **what the user is trying to do** and **what conditions prove accurate completion**.

### 1.2. Scope, Consequence, and Duration Remain Essential Context

Severity cannot be reliably assigned from a single percentage.

1. **Scope:** Count of unique users, eligible sessions or transactions; regions, tenants, platforms, versions; error concentration.
2. **Consequence:** Critical journey blocked, slowed to unusability, wrong data, financial loss, safety, or security harm.
3. **Duration:** How long it has been ongoing, continuous vs. intermittent, and whether backlog or lingering consequences persist after error codes subside.
4. **Reversibility:** Does a safe, verified workaround exist; can wrong outcomes be fixed without introducing new impact?
5. **Confidence:** Measured directly or inferred; are any regions/channels missing data; what needs checking next?

For signs of impact to data, safety, or security, do not wait for user percentages to cross a threshold before escalating. Follow the organization's dedicated workflow and record provisional severity based on available evidence.

### 1.3. Relationship Between SLI, SLO, and Severity

- **SLI (Service Level Indicator)** is an observable measure of quality: percentage of successful operations, percentage returning within a deadline, percentage reconciling accurately.
- **SLO (Service Level Objective)** is a quality target applied to an SLI over a period: e.g., "at least 99.9% of eligible payment attempts complete accurately over 30 days".
- **Severity (SEV)** expresses the seriousness of **a specific incident's impact** on users and data; it depends on scope, consequence, duration, and exceptions.
- **Priority (P)** tells which action must be done first in the evolving situation; it can be very high when preventing error spread even if current severity is moderate.

An SLO breach or rising error budget burn rate is a strong signal to investigate, yet **does not automatically mean SEV1**. For instance, a 1% error rate can be severe in a high-volume payment flow, yet have minimal impact in a test environment without real users. Conversely, an unrecoverable data overwrite can carry high severity even when HTTP request SLIs look green.

## 2. Designing Shared Measurement Before Evaluating the Three Dimensions

### 2.1. Defining "Eligible Events" and Denominators

Metrics should tie to a consistent unit, such as **valid payment attempts**, **eligible login sessions**, or **orders accepted for processing**. Do not mix gateway request counts, retry counts, and user counts into the same ratio.

| Definition Field | Checkout Example | Why Document Explicitly |
|---|---|---|
| Measurement unit | One checkout attempt with a unique business identifier | Retries of the same attempt do not artificially inflate the denominator |
| Eligibility | Authenticated user, valid cart, payment step submitted | Excludes requests outside the service's responsibility |
| Success | Payment accepted, order state consistent, and accurate result displayed | Prevents treating HTTP 200 as sufficient when data is wrong |
| Useful deadline | e.g., 3 seconds for interactive response | Measures slowness against user expectations |
| Slicing | Region, web/mobile, tenant, version, payment type | Detects small groups experiencing total outage |
| Window | e.g., 5-minute and 30-minute sliding windows | Balances fast detection with noise reduction |
| Data sources | Client RUM, synthetic, tracing, server, and business events | Cross-checks when one measurement source is missing |

**Do not use total requests as the denominator** when one journey generates 8 requests where 7 succeed and the final step fails. The user still failed one journey—not "7/8 success".

### 2.2. Cross-Checking Multiple Measurement Sources

| Source | Strengths | Common Limitations |
|---|---|---|
| **Real User Monitoring (RUM)** | Measures real device and network experience; captures abandonment | Telemetry may be blocked; misses users leaving immediately or offline |
| **Synthetic monitoring** | Periodically tests end-to-end journeys; detects outages before many customers hit them | Runs only configured scripts and available vantage points |
| **Gateway/server metrics** | High volume, stable, good for correlating technical changes | Misses full client-side time and business outcomes |
| **Distributed tracing** | Isolates slow/failing steps across services | Sampling, dropped spans, and missing trace context can hide a cohort |
| **Business events / reconciliation** | Verifies transactions, money, state, and consistency | May lag, lack data, or catch errors only after a batch run |
| **Customer support / user reports** | Surfaces impacts telemetry does not yet describe | Not fully representative of the user population; requires verification |

When measurement sources conflict, do not pick the "best-looking" source. Record **timestamp, collection lag, slice coverage, sample loss rate**, and who is verifying. When telemetry drops out, that is **uncertainty to manage**, not proof of "no impact".

## 3. Assessing Impact on Availability

### 3.1. Measuring Task Completion Capability

Given a set of eligible operations within the measurement window:

```text
Availability SLI (%) =
  100 × successfully completed operations
      / total eligible operations

Failure rate (%) =
  100 × operations failing to complete due to in-scope system errors
      / total eligible operations
```

In practice, `availability SLI` and `1 - failure rate` **only complement each other when statuses are exhaustively defined and non-overlapping**. Pending operations, user cancellations, ambiguous responses, or lost telemetry may require separate status buckets. Never automatically count those buckets as successes.

For example, in 10 minutes there are 20,000 eligible checkout attempts: 19,400 complete and 600 fail due to service errors:

- Availability SLI = `19,400 / 20,000 = 97%`.
- Failure rate = `600 / 20,000 = 3%`, assuming no unclassified statuses.
- To know **how many people** are affected, deduplicate retries per user; 600 failed attempts do not automatically mean 600 customers.

Also distinguish **total system unreachability** from **loss of one critical journey**. A reachable homepage does not mean checkout is available; green pod health checks do not mean the database can execute transactions.

### 3.2. Availability Measurement Traps

**HTTP status codes disagreeing with experience.** An HTTP 200 containing the message "payment failed" is a business failure. HTTP 429 from rate limiting may intentionally protect the system, yet still prevents users from completing tasks; evaluate the consequence rather than stripping it from server error charts.

**Retries masking initial failures.** If a client sends 5 times and succeeds on the last attempt, request-level success rate is lower than user-journey success rate; nevertheless, retries add delay and resource cost. Keep both metrics.

**Aggregate windows hiding regional outages.** System-wide success is 99%, yet one region representing 1% of traffic is failing 100%; slicing by region and customer cohort is mandatory.

**Queues delaying impact.** An API accepts a message and returns `202 Accepted`, yet a dead consumer prevents the task from ever finishing. For asynchronous work, journey availability must evaluate **completion within the deadline**, not just queue ingestion.

**Some workarounds are unfeasible.** "Use web instead of mobile" is not a workaround if target customers lack suitable access/devices or if the web flow produces unsafe data.

### 3.3. Describing Impact to Incident Command

Instead of "service A is down on 3 nodes", write:

> "From 09:02 to 09:12 ICT, 18% of eligible login attempts failed on Android version X; estimated 1,200 unique users affected. Web appears unaffected in measured samples. Older Android versions not yet verified."

This statement links **technical signals to audience, journey, scope, timeframe, and confidence**. The IC can use it to assess provisional severity, assign owners, and shape the next update.

## 4. Assessing Impact on Latency

### 4.1. Measure How Long Users Wait, Not Just One Service's Processing Time

End-to-end latency can include DNS/connection, client time, network, gateway, service, database queries, queue wait, and UI rendering. Depending on the journey, the "end" timestamp should be when **the user sees a useful result**, not when the service sends the first byte.

| Metric | What It Shows | When Easily Misread |
|---|---|---|
| **p50 latency** | Median; typical experience of most measured operations | Hides cohorts suffering extreme slowness |
| **p95/p99 latency** | Threshold not exceeded by ~95%/99% of observations respectively | Not everyone's wait time; low sample counts can skew it |
| **Share of operations under threshold** | Percentage finishing before a useful deadline, e.g., ≤ 3 seconds | Requires separate definition of denominator and failed operations |
| **Timeout / abandonment rate** | Percentage timing out or users leaving before completion | Influenced by behavior and external factors; compare against baseline |
| **Queue wait / backlog age** | Async task progress, risk of prolonged processing delays | Fast API acceptance can still lead to very slow final processing |

For interactive tasks, an easy-to-explain latency SLI is:

```text
Latency-good fraction (%) =
  100 × operations completing within deadline D
      / completed operations with valid measured duration

Example: D = 3 seconds, with a 10-minute window.
```

The measurement above **considers only completed operations with measured duration**. Display availability and failed-operation rate **alongside** it, because excluding all timeouts from the denominator can make latency "improve" artificially during an outage. A complementary option is **good-journey fraction**: operations that are both accurate and completed before the deadline, divided by **all** eligible operations; here incomplete events count as bad. Never mix the two definitions without changing the label.

### 4.2. Why Can't p95 and p99 Stand Alone?

Same-day example:

- System A has p50 = 300 ms, p99 = 12 s: most operations are fast, 1% are extremely slow.
- System B has p50 = 4 s, p99 = 6 s: most operations are already noticeably slow.
- If 2% of requests time out with no duration recorded, a p99 dashboard covering only successful responses may still look clean.

Severity depends on **which users are slowed, the journey, the useful deadline, and the consequences**. For example, 2 extra seconds on a recommendations page likely causes less harm than 2 seconds in an authentication flow with a tight transaction timeout.

When aggregating latency, never **average per-pod p99s** to infer system-wide p99. Percentiles cannot be combined by simple averaging; merge compatible histograms/observations or use tooling that computes percentiles properly. Also check for:

- **Coordinated omission:** Measurement tooling only sends a new request after the previous completes, missing time spent stalled during overload.
- **Sampling bias:** Recording traces only for successes or sampling short requests makes tail latency look artificially low.
- **Time window:** A 24-hour average hides an 8-minute spike of 30-second p99; inspect both the incident window and its matching baseline.
- **Client vs. server:** A 200 ms server p95 alongside an 8-second user p95 can stem from network, browser, sequential calls, retries, or UI state.

### 4.3. Latency Impact Calculation Example

Out of 20,000 eligible checkout attempts, 19,400 complete. Among completed attempts, 400 take over 3 seconds and 19,000 finish in at most 3 seconds.

- Availability SLI = `19,400 / 20,000 = 97%`.
- Latency-good fraction **over completed operations** = `19,000 / 19,400 ≈ 97.94%`.
- Good-journey fraction **over all eligible attempts**, considering timely completion only = `19,000 / 20,000 = 95%`, **without checking correctness yet**.

Three numbers answer three different questions. Reporting only "97.94% fast enough" while ignoring 600 failed checkouts risks underestimating user impact.

For asynchronous systems, replace "≤ 3 seconds" with a business-meaningful deadline: e.g., report processing completed before partner cutoff. A task accepted into the queue before the cutoff yet processed after the cutoff is still a timeliness failure for users.

## 5. Assessing Impact on Correctness

### 5.1. Correctness Is a Condition of the Business Outcome

Correctness asks: is the outcome **accurate in content, right party, right quantity, right state, and right business timing**? Common failure modes:

- **Wrong values:** Totals, taxes, prices, inventory, reward points, or report figures miscalculated.
- **Wrong state/relations:** Payment captured yet order remains pending; cross-service data diverges beyond allowed bounds.
- **Uniqueness / idempotency failure:** Retries cause double charging, duplicate orders, or triggering the same job multiple times.
- **Wrong authorization / party:** Tenant A's data appears in Tenant B's results.
- **Wrong timing:** Data is staler than acceptable; expired reports still surface as current.
- **Integrity failure:** Records lost, overwritten, or unrecoverable with required confidence.

Correctness must be assessed using **business invariants**, cross-source reconciliation, end-to-end checks, event comparison, and customer reports; it cannot be reliably inferred from HTTP statuses, CPU, or latency.

### 5.2. Building Correctness Metrics and Knowing Measurement Limits

Payment transaction example:

```text
Verified-correct rate (%) =
  100 × checked transactions satisfying business invariants
      / checked transactions with verification results

Incorrect-observed count =
  verified transactions showing discrepancies
```

These metrics are meaningful only when **coverage** is stated: how many transactions out of all processed transactions were checked, how the sample was drawn, whether there is bias by region/channel/transaction type, and when outcomes were verified. A 1% sample is not enough to claim the remaining 99% are guaranteed correct.

Illustrative invariants:

| Journey | Invariant to Verify | Verification Method |
|---|---|---|
| Payment | Money capture and order state match; retries do not create unauthorized duplicate charges | Reconcile by business ID and idempotency key |
| Ordering / inventory | Reserved quantities, fulfilled stock, and valid orders remain consistent | Compare events, inventory, and order states |
| Data migration | Target records are complete, accurate, and untouched outside scope | Keyed counts + checksums / targeted sample checks |
| Query API | Results belong to the right tenant and obey access permissions | Authorization tests and access log audits |
| Reporting | Aggregates match source data at the defined tolerance | Reconciliation and traceable sample cross-checks |
| Async processing | Every job completes **exactly once in business effect**, or handles idempotently | Event audit + final state + duplicate checks |

Do not confuse "message delivered at least once" with "business effect applied exactly once". In distributed systems, delivery can repeat; invariants must verify final effects after retries, idempotency, and reconciliation.

### 5.3. Example: Correctness Failure Despite Good Latency and Availability

An invoicing service over 10 minutes:

- 99.98% of HTTP requests return success.
- Response p95 is under 300 ms.
- Reconciliation finds 70 invoices with wrong tax calculations, some already sent externally.

**Do not conclude the service is healthy from the first two metrics.** Ask: share of wrong invoices out of total eligible invoices, error type, whether legally fixable, who received them, what notification/reconciliation obligations arise, and whether the bug is still ongoing. Depending on harm and policy, this incident can be classified very severely despite green availability and latency.

**Correctness impact can persist after the bug is fixed.** Stopping corrupt writes is only mitigation; existing wrong data must be verified and repaired, dependent systems confirmed synchronized, and unresolved records tracked.

### 5.4. An Illustrative Verification Query

Suppose each order in a system **may have only one successful capture**, and `payment_captures` contains `order_id`, `capture_id`, `status`, `created_at`. Suspected duplicate charges can be checked with:

```sql
SELECT
    order_id,
    COUNT(DISTINCT capture_id) AS successful_captures
FROM payment_captures
WHERE status = 'succeeded'
  AND created_at >= :incident_start
  AND created_at < :incident_end
GROUP BY order_id
HAVING COUNT(DISTINCT capture_id) > 1;
```

This is an **illustrative investigation query**—do not run it directly where multiple captures per order are allowed, partial captures are valid, or the schema differs. Verify findings against the payment processor's ledger before confirming double charges or issuing refunds. The query finds **anomalies**, not automatic proof of financial impact.

## 6. Combining the Three Dimensions to Assess Severity

### 6.1. Read All Three Simultaneously, Never Average Them

| Illustrative Condition | Availability | Latency | Correctness | How to Interpret Impact |
|---|---|---|---|---|
| Gateway disconnected | Poor | Possibly unmeasured for failed requests | Unknown | Users blocked from acting; measure duration and scope |
| Database overloaded | May still appear fairly high | Spikes sharply, timeouts | May be correct if completed | Tasks slow enough to be useless despite HTTP 200 |
| Fee/tax calculation bug | Near normal | Normal | Incorrect | Financial harm risk; cannot be masked by request metrics |
| Queue backed up | Ingestion API normal | End-to-end slow or incomplete | Possibly stale | Look at final goal, not just API `202` |
| Broken access control | Normal | Normal | Severely wrong | Potential data exposure; trigger security workflow |
| Rollback restored API | Improving | Improving | Corrupt records may remain | Do not declare resolved before checking consistency |

**Never assign arbitrary weights like 40% availability + 30% latency + 30% correctness to generate a SEV.** A nice average score can hide irreversible data corruption. Classify along each impact dimension, then choose the severity reflecting the worst **evidenced** consequence, alongside actual scope and duration.

### 6.2. Reference Consequence Assessment Matrix

| Dimension | Limited Impact | Significant Impact | Exceptionally Severe Impact |
|---|---|---|---|
| **Availability** | Secondary feature failing for small group; safe workaround exists | Core journey unusable in a notable region/cohort | Essential journey down broadly or entire critical group loses access |
| **Latency** | Slightly slow, users still complete tasks | Many sessions miss useful deadline, abandon, or miss business cutoff | Latency paralyzes an essential journey broadly, causing severe harm |
| **Correctness** | Narrow, isolated, fixable discrepancy with no material consequence | Many wrong or hard-to-fix business outcomes affecting data/transactions | Risk of irreversible data loss, sensitive exposure, major financial/safety harm |

This table describes **impact**, not a rigid mapping to SEV. In practice, organizations add thresholds by **journey, user/tenant type, historical metrics, obligations, and reversibility**. If degree of harm is unclear, assign a provisional label and schedule verification; never default to a low level.

### 6.3. Evidence-Based Decision Example

A checkout service has 20,000 eligible attempts in 10 minutes. Provisional figures:

- 19,400 complete → 97% availability.
- Of 19,400 completed attempts, 400 take over 3 seconds → 97.94% completed within 3 seconds **among completions**.
- Of 1,000 reconciled transactions, 8 have wrong order statuses → 992/1,000 = 99.2% **accurate in the checked sample**; sample representativeness unknown.
- One single region has 35% failed transactions; unknown whether money is wrong.

You cannot conclude "overall quality is 98% so SEV3". The IC must:
1. Determine **checkout impact in the failing region** and whether it is an outage of a critical journey.
2. Assign verification of what the **8 wrong transactions** mean: display issue, wrong status write, or actual wrong charge/order; and whether it is ongoing.
3. Classify **provisional severity** per the highest-impact criterion in policy while prioritizing mitigation—do not wait for all measurements.
4. Record every figure with **denominator, timeframe, source, and confidence**; set a re-evaluation checkpoint once the nature of data errors is known.

A confirmed correctness failure with major harm can dictate higher severity than availability alone suggests. This is **consequence-based selection**, not adding percentages or summing severity labels.

## 7. Scenarios Where Impact Is Easily Missed

### Scenario A — Returning 200, Yet Users Fail to Complete Checkout

Over 15 minutes, HTTP 5xx stays at 0.1%; checkout page p95 rises from 700 ms to 11 seconds, and abandonment rises from 3% to 24% across eligible sessions.

- **Technical availability:** No sign of broad outage from HTTP status alone.
- **Latency / experience:** Signs of severe degradation that may render the journey practically uncompletable.
- **Correctness:** No evidence of wrong outcomes yet, but check for duplicate orders from user retries.
- **Actions:** Compare RUM by region/channel, trace slow components, shed load or roll back safely; evaluate severity by actually affected sessions.
- **Recovery criteria:** End-to-end latency, checkout completion, and abandonment return to expected levels; verify no duplicate transactions.

### Scenario B — Narrow Tenant Outage That Is Severe for That Group

System-wide availability is 99.3%, yet one tenant that must submit a report in the next 20 minutes is experiencing 100% failures on report exports.

- **Availability:** Concentrated failure—do not hide behind aggregate rate.
- **Latency:** If long retries occur, measure ability to finish before deadline.
- **Correctness:** Ensure retries do not produce duplicate reports or incomplete data.
- **Actions:** Slice by tenant, verify deadline obligations, test safe workaround, assign severity per regional/customer consequence criteria and action priority by deadline.

### Scenario C — Duplicate Writes Despite Fast, Successful Requests

After a retry mechanism change, 25 orders show two successful payment capture records. API p99 is 450 ms, with virtually no HTTP errors.

- **Correctness:** Suspected duplicate writes can cause financial harm and require reconciliation.
- **Availability / latency:** May look normal yet do not represent the harm.
- **Actions:** Block the duplicate write path, preserve logs/evidence, reconcile with the payment source, coordinate with business; evaluate severity by monetary amount, customers, reversibility, and notification obligations.
- **Recovery criteria:** No new duplicate writes occur; every affected transaction is verified and handled per procedure.

### Scenario D — Queue Ingestion API Healthy, Work Never Finishes

The gateway returns `202 Accepted` in 120 ms, yet consumers stopped processing and 70,000 events are waiting; max backlog age exceeds 50 minutes versus a 5-minute processing target.

- **Availability at ingestion boundary:** Looks normal.
- **End-to-end latency:** Breached; for time-bound reports, also a functional failure.
- **Correctness:** Unknown whether replayed events are idempotent and outcomes preserve ordering.
- **Actions:** Measure backlog age, throughput, and replay safety; check for duplicate/lost events before scaling workers or replaying.
- **Recovery criteria:** Backlog drains to acceptable threshold, no events lost/duplicated, and business outcomes accurate.

### Scenario E — Rollback Finished, Yet Wrong Outcomes Persist

A pricing bug ran for 12 minutes; rollback stopped wrong pricing, yet 430 orders placed during that window need reconciliation.

- **Availability:** Back to baseline.
- **Latency:** Normal after rollback.
- **Correctness:** Residual consequences remain; no proof yet that all 430 orders are accurate or corrected.
- **Actions:** Compile affected transaction list, preserve change records, check completeness, prepare an approved fix plan, and update customers per policy.
- **Recovery criteria:** Both stopping the faulty source **and** completing required verification and residual remediation; if policy allows closing an incident before all remediation finishes, clearly log remaining tasks and open risks.

### Scenario F — Lost Measurement Data Makes the Dashboard Look "Good"

One region's metric exporter disconnected; the system-wide dashboard suddenly jumped from 98% to 99.9% availability while customer support still receives access failure reports from that region.

- **Availability:** Pretty numbers may result from losing visibility into the failing region.
- **Latency / correctness:** Insufficient data—do not record as normal.
- **Actions:** Check freshness, sample counts, regional volume, synthetic tests, and business events; record low confidence.
- **Decision:** Provisional severity based on available impact evidence; assign someone to restore telemetry without delaying mitigation.

## 8. Triage Workflow and Incident Command

### 8.1. Three-Dimensional Assessment Cycle

```mermaid
flowchart TD
    A["Detect signal or user report"] --> B["Identify journey and eligible user cohort"]
    B --> C["Measure availability, latency, correctness, and confidence"]
    C --> D{"Signs of data loss, exposure, or safety risk?"}
    D -->|"Yes / suspected"| E["Escalate per dedicated workflow; record provisional severity"]
    D -->|"None observed"| F["Evaluate scope, consequence, duration, and workarounds"]
    F --> G["Choose justified SEV; set mitigation action priority"]
    E --> G
    G --> H["IC assigns technical, business, and comms roles"]
    H --> I["Mitigate, re-measure all three dimensions"]
    I --> J{"Recovery criteria and residual check met?"}
    J -->|"No"| C
    J -->|"Yes"| K["Verify recovery, preserve peak severity, hand off to postmortem"]
```

**Step 1 — Declare scope:** Specify journey, measurement unit, region/channel/tenant, start time, and initial evidence. Avoid "system is slow" without a subject.

**Step 2 — Assess three dimensions:** Mark each dimension `healthy/degraded/unknown` with numbers, source, and confidence. For example: "availability 92% on web checkout, latency p95 9 s on successful requests, correctness not yet checked."

**Step 3 — Determine consequences and classify:** Ask "what can't users do, how long must they wait, what harmful outcomes exist, are they reversible?" Set **provisional severity** per policy; simultaneously pick **action priority** by cost of delay, without automatically equating the two labels.

**Step 4 — Organize Incident Command:** IC confirms declaration level, assigns service restoration, data consequence assessment, metric tracking, timeline scribing, and communications. If correctness involves money or sensitive data, bring in the corresponding business/security owners.

**Step 5 — Verified mitigation:** Consider rollback, traffic isolation, disabling write paths, load shedding, or failover matching the runbook. After each action, re-measure all three dimensions; a pod returning to ready does not prove accurate business outcomes.

**Step 6 — Verify recovery and update:** Use agreed conditions, check backlog/residual impact, record recovery timestamp and peak severity. Route long-term fixes to remediation items with owners, due dates, and acceptance criteria.

### 8.2. Distinguishing Current Severity, Peak Severity, and Priority

An incident may be **SEV1 at its peak**, then after rollback availability and latency recover. Historical records must still keep the peak impact. Post-incident work can carry a different priority if no urgent risk remains, yet the historical incident record is not erased.

If correctness still risks data loss, **harm-prevention priority** may remain very high even after availability recovers. Whether an open incident's severity stays fixed or lowers depends on policy; transparently record current impact status and residual risk.

## 9. Documentation and Stakeholder Update Templates

### 9.1. Structured Internal Record

The example below is a **documentation template**, not a mandatory schema for an incident management tool:

```yaml
incident_id: INC-EXAMPLE-003
service: checkout
state: mitigating
severity_current: SEV2
severity_peak: SEV2
severity_confidence: medium
user_journey: "Complete payment"
affected_scope:
  region: "APAC-2"
  eligible_attempts: 20000
  observed_window: "10 minutes"
availability:
  succeeded: 19400
  eligible: 20000
  sli_percent: 97.0
latency:
  threshold_seconds: 3
  fast_completed: 19000
  completed_with_duration: 19400
  fast_completed_percent: 97.94
correctness:
  checked: 1000
  verified_correct: 992
  coverage_note: "Reconciliation sample may not represent all transactions"
impact_summary: "Checkout failing/slow; verifying wrong order statuses"
priority_next_action: "Prevent new discrepancies and restore checkout"
next_review: "After reconciliation and mitigation effectiveness check"
```

When logging ratios to timelines, preserve **numerator, denominator, window, slicing, and definition**, because storing only "97%" is hard to audit later. The value `97.94` represents only completed operations with duration; it does not represent 100% of attempts.

### 9.2. Incident Command Update Example

> **09:18 ICT — APAC-2 Checkout Mitigating**
>
> - **Confirmed impact:** 600/20,000 eligible checkout attempts failed to complete over 10 minutes; 400/19,400 completed attempts took over 3 seconds.
> - **Correctness risk:** 8/1,000 sampled transactions showed wrong order statuses; verifying sample representativeness, root cause, and financial impact.
> - **Provisional severity:** SEV2 per hypothetical internal checkout criteria; IC will re-evaluate once reconciliation results arrive.
> - **Actions:** On-call performing controlled rollback; payment owner verifying transactions; comms lead preparing update.
> - **Unknowns:** Unique user count, full scope of discrepancies, and mobile channel backlog.
> - **Next checkpoint:** After rollback verification and initial reconciliation results.

When communicating externally, use user-journey language: "some customers may experience slow or incomplete payments", along with verified scope, active measures, and the next update time. Never declare "fully recovered" while correctness outcomes or pending transactions remain unverified.

## 10. Per-Dimension Recovery Verification Criteria

An incident closure checklist must avoid treating "no more 5xx" as sufficient:

| Dimension | Verifiable Condition | Evidence to Preserve |
|---|---|---|
| **Availability** | Critical journey works again across affected groups; failure rate returns to target or approved baseline | Sliced SLI by region/tenant, end-to-end synthetics, and business confirmation |
| **Latency** | Client and end-to-end completion times return within threshold; no unacceptable timeouts or queue age | RUM, p95/p99, good fraction, backlog age, and observation duration |
| **Correctness** | No new discrepancies; data/transactions in affected window verified or covered by approved remediation plan | Reconciliation results, invariant checks, residual list with owner |
| **Stability** | No recurrence over the runbook observation window; no abnormal load placed on fallback path | Dashboards, rollout history, capacity signals, and error budget |
| **Communication** | Stakeholders received accurate impact, confidence level, and final status | Update timeline, decision owners, and incident closure notice |

The objective is confirming **users and data** have returned to an acceptable state—not just "green" health checks. If the organization permits closing an incident while long-term remediation remains, clearly separate **service restored** from **follow-up consequences**, with owners and tracking dates.

## 11. Blameless Postmortems and Drills

After the incident stabilizes, the postmortem should ask what prevented the team from seeing the impact sooner:

- Did we only measure request status without measuring **journey success**?
- Were timeouts excluded from latency samples, making p99 look artificially clean?
- Did missing regional/tenant slicing dilute a concentrated outage?
- Did missing correctness checks cause wrong invoices/orders to be noticed only after customer complaints?
- Did the incident record capture denominators, sources, timestamps, confidence, and reasons for severity changes?
- Does the runbook specify criteria to verify **data and backlog** are handled safely after rollback?

Turn conclusions into concrete tasks: add business SLIs, attach correlation IDs, strengthen idempotency, automate reconciliation, monitor telemetry freshness, write escalation rules, and drill "HTTP 200 with wrong results". Assign owners, deadlines, and acceptance criteria.

To run a drill, give the team three hypothetical dashboards: (1) sudden 5xx spike, (2) normal 5xx yet rising tail latency and abandonment, (3) normal latencies yet reconciliation catches duplicate writes. Have each person evaluate impact across **all three dimensions**, note uncertainties, propose severity and urgent actions, and justify with data. Differences among assessments reveal where policy and runbooks need clarification.

## 12. Checklist When Triaging a New Incident

- [ ] Identified the **user journey** and conditions for successful, accurate, timely completion.
- [ ] Recorded **proper numerator/denominator**, time window, baseline, measurement source, and confidence.
- [ ] Sliced by **region, channel, tenant, or critical cohort** to avoid masking concentrated impact.
- [ ] Collected evidence of **journey availability**, not just healthy pods or HTTP status codes.
- [ ] Collected evidence of **end-to-end latency, tail latency, timeouts, and backlog**, not just server p50.
- [ ] Checked **correctness/invariants, reconciliation, corrupt/lost/duplicate data, and verification coverage**.
- [ ] Evaluated **scope, duration, reversibility, and special consequences** to propose justified severity.
- [ ] IC assigned **mitigation executor, outcome verifier, communications lead**, and review checkpoint.
- [ ] Recovery criteria cover **all three dimensions and residual consequences**, with evidence and owners.

**Key takeaway:** Availability answers *can it be done*; latency answers *is it fast enough*; correctness answers *is it accurate and safe*. A green dimension cannot negate another dimension causing harm. Evaluate impact by user journey and scope, preserve evidence and uncertainty, and use those findings to classify incidents, coordinate Incident Command, and verify recovery responsibly.
