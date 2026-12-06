# Quantifying Impact and Explicitly Recording What Remains Undetermined

## Learning Outcomes

After completing this lesson, learners can:

- Identify the time window, services, journeys, regions, cohorts, and populations needed to quantify incident impact.
- Distinguish request attempts, logical operations, transactions, unique accounts, unique people, jobs, and support cases; avoid summing or converting units improperly.
- Calculate actual impact, baseline expected impact, excess impact, and SLI degradation using consistent denominators and semantics.
- Categorize direct, indirect, delayed, correctness, security/privacy, and financial exposure impacts.
- Reconcile data across gateways, applications, queues, databases, providers, ledgers, analytics, and support without double-counting.
- Flag what is verified, estimated, undetermined, and missing data; quantify bounds and confidence rather than creating false precision.
- Build an uncertainty register with owners, verification methods, review dates, and decision impact.
- Write re-verifiable impact assessments that update when late data arrives and supply evidence for blameless postmortems in **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Why Quantify Impact After an Incident?

An incident may end operationally when error rates return to normal, yet the question "how much was affected?" remains unanswered. The gateway may record 1,000 timeouts where some requests never reached the provider, some were processed by the provider with lost responses, and some users retried multiple times. Treating 1,000 timeouts as 1,000 failed transactions or 1,000 customers will make the report inaccurate.

Impact quantification is the process of determining **what was affected, within what scope, for how long, to what extent, and what remains inconclusive**. The goal is not to produce a single number to close the incident. The goal is to supply clear evidence for:
- Evaluating impact on users and business operations.
- Scoping data/transactions requiring reconciliation or recovery.
- Prioritizing residual handling and stakeholder communications.
- Evaluating SLIs/SLOs and error budgets.
- Analyzing contributing factors in the postmortem.
- Selecting verifiable improvements rather than relying on intuition.

In the **DEVOPS_INCIDENT_MANAGEMENT** module, an impact assessment must answer six questions:

1. **When?** When did impact start and end; are there windows lacking telemetry?
2. **Where?** Which services, routes, regions, versions, tenant tiers, job classes, or dependencies?
3. **What was affected?** Which requests, operations, transactions, data, users, or processes?
4. **How much?** What counts, rates, durations, latencies, backlogs, amounts, or cohort sizes are evidenced?
5. **How certain?** Which figures are verified, estimated, bounded, or still undetermined?
6. **What remains?** Which unknowns, delayed outcomes, residuals, and owners require ongoing follow-up?

> **Principle:** Every number must have a unit, scope, time window, denominator, source, and confidence level. If unknown, explicitly state it is unknown and how it will be verified.

### 1.1. Impact Assessment Differs from Incident Severity

Severity is a response priority level per policy. Impact assessment is evidence describing actual and undetermined impact.

- An incident may have its severity upgraded when data reveals more affected cohorts.
- A high-severity incident may still involve low request counts if it affects data loss or security.
- High attempt counts do not automatically mean many unique customers.
- A small number of high-value or high-correctness-risk transactions can still create severe impact.

Do not infer severity from a single metric. Use impact assessment to inform decisions against organizational criteria.

### 1.2. Impact Assessment Is Not Root-Cause Analysis

Impact answers "what happened to users, data, and services." Root-cause analysis answers "why." Impact can be quantified before knowing the root cause.

Example:
- Fact: gateway recorded 7% payment attempts timed out/failed in region A.
- Fact: provider ledger confirmed some attempts were captured.
- Unknown: 18 attempts not yet reconciled.
- Hypothesis: DB pool contention contributed to response timeouts.

Do not let hypotheses about causes bias impact figures.

## 2. Defining Impact Scope and Time Window

### 2.1. Milestones to Separate

| Milestone | Meaning | Used For |
|---|---|---|
| T0 | Earliest time with evidence impact began | Defining impact window |
| T_detect | Time team detected/received alert | Measuring detection delay |
| T_ack | Time incident was acknowledged/coordinated | Measuring response delay |
| T_mitigate | Time mitigation action began | Logging action |
| T_effective | Time mitigation actually took effect across scope | Evaluating effectiveness |
| T_last_impact | Last timestamp an affected event was recorded | Estimating impact end |
| T_recovered | Time IC confirmed recovery criteria met | Recording recovery decision |
| T_reconcile | Time delayed outcomes were reconciled | Closing undetermined impact |

Do not equate `T_mitigate` with `T_effective`. A change triggered at 09:24 may only fully apply by 09:32. Nor equate `T_recovered` with `T_reconcile`: a service may recover at 09:45 while older transactions need reconciliation until 11:00.

### 2.2. Determining the Impact Window

The impact window begins at the earliest demonstrable event or symptom, not by default when the first alert fired.

Sources:
- Gateway/request logs.
- SLI time series and alert history.
- Application errors/traces.
- Queue lag and job states.
- Database audit/transaction records.
- Provider status/ledgers.
- Customer support signals.

If `T0` can only be bracketed, record a range:
- Earliest confirmed impact: 09:03.
- Possible onset: between 08:55 and 09:03.
- First alert: 09:08.

Do not pick 09:08 as `T0` just because an alert fired then.

Impact end also requires care. If request errors stopped at 09:32 but job backlogs drained until 10:20, the report needs two milestones: service impact ended and delayed-work recovery completed.

### 2.3. Splitting Windows by Impact Type

An incident can have multiple windows:
- **Request impact window:** from first failing request to last affected request.
- **User journey window:** period during which users could not complete a journey.
- **Data/transaction window:** set of operations needing reconciliation or repair.
- **Backlog window:** period when jobs/events were delayed and drained.
- **Security exposure window:** window when data/privileges may have been exposed or improperly accessed.
- **Recovery verification window:** post-mitigation period confirming service behavior.

Do not force everything into one single range. Each impact type may have different starts, ends, and lags.

### 2.4. Partitioning Scope

Break down impact assessment by:
- Service/component and user journey.
- API route or event/job type.
- Region/zone/cluster.
- Version/configuration/feature flag.
- Tenant tier or cohort with distinct SLAs.
- Dependency/provider.
- Priority/business class.
- Data partition or time range.

System-wide aggregates can hide a small but critical cohort. Conversely, do not extrapolate impact on one route across the entire service without evidence.

## 3. Distinguishing Counting Units to Avoid Double-Counting

### 3.1. Commonly Confused Units

| Unit | Meaning | Example |
|---|---|---|
| Request | A single API call | One HTTP POST |
| Attempt | A processing attempt; may include retries | Client resends request after timeout |
| Logical operation | One stable business intent across multiple attempts | One payment capture intent |
| Transaction | A transaction recorded per business/provider contract | One provider-confirmed capture |
| Event/message | A message emitted or delivered | One payment-status event |
| Job/task | A background unit of work | One reconciliation job |
| Unique account | One deduplicated account within scope | One customer account key |
| Unique person | One identity-verified individual | May differ from account count |
| Support case | One ticket/contact | One support inquiry |

You cannot directly convert 1,000 attempts into 1,000 transactions or 1,000 customers. One operation can have multiple attempts; one person can hold multiple accounts; one ticket can involve multiple operations.

### 3.2. Defining Identity and Deduplication Keys

Before counting unique entities, verify:
- Is the key stable across retries?
- Could multiple keys exist for the same logical operation?
- Does one key represent multiple side effects?
- Does a pseudonymous account key vary across regions/devices?
- Are there missing records or key collisions?
- Do retention limits or late-arriving events drop records?

Examples:
- `request_id`: identifies a specific request.
- `attempt_id`: identifies an execution attempt.
- `logical_operation_id`: identifies business intent.
- `provider_reference`: identifies provider-side operation.
- `pseudonymous_account_key`: deduplicates accounts within permitted scope.

Do not use raw email/phone as metric labels or publish them in broad reports. Use access-controlled pseudonymous keys and keep only necessary detail.

### 3.3. Retries and Duplicate Delivery

If a client retries three times after a timeout, the gateway may log three attempts for one logical operation. When calculating:
- Request/attempt impact: may count all three if user-facing attempts are the unit of analysis.
- Logical operation impact: deduplicate by operation ID.
- Provider side effects: count actual captures/refunds from the provider ledger.
- Unique accounts: deduplicate by valid account keys.

Reports may require multiple parallel counts, but units must be clearly labeled.

### 3.4. Avoiding Cross-System Double-Counting

An event may appear in the gateway, application logs, message broker, and provider callbacks. Do not sum records across four sources as four impacts.

Define:
- **Primary source** for each unit of measure.
- **Cross-check source** for verification.
- **Join key** and deduplication rules.
- **Coverage/lag** of each source.
- **Owner** responsible for reconciliation.

For example, use the gateway to count attempts, the provider ledger for final transaction states, and approved account mappings for unique accounts. Never add gateway timeouts and provider timeouts together if they describe the same operation.

## 4. Categorizing Impact Dimensions

### 4.1. Direct User Impact

- Service unreachable.
- Request failures or timeouts.
- Latency exceeding deadlines.
- Incomplete user journeys.
- Incorrect or stale displayed results.
- Users forced to retry or contact support.

Quantify by cohort, route, time window, attempts, and unique accounts where evidenced.

### 4.2. Indirect Operational Impact

- Growing queue/job backlogs.
- Delayed batches, reports, or settlements.
- Increased support workload.
- Operations teams forced into manual handling.
- Downstream services receiving elevated load/retries.
- Breached internal SLAs or business deadlines.

Do not mix backlog counts with user counts. Record job counts, oldest age, processing delay, and late-completed operations.

### 4.3. Data and Correctness Impact

- Data loss or uncommitted writes.
- Duplicate side effects.
- Invalid state transitions.
- Broken event ordering.
- Ledger mismatches.
- Inaccurate projections/reports.
- Stale or unreconciled data.

Correctness impact can be severe even when request error rates are low. Use operation ledgers, database audits, provider records, checksums, and reconciliation.

### 4.4. Financial Impact

Distinguish:
- **Transaction exposure:** operations/amounts currently UNKNOWN or needing verification.
- **Delayed settlement:** transactions that happened, but status/settlement arrived late.
- **Confirmed failed transaction:** provider/ledger confirmed not executed.
- **Confirmed duplicate/incorrect transaction:** verified wrong side effect.
- **Realized financial loss:** loss confirmed by finance/business per organizational methodology.
- **Potential revenue impact:** opportunities/revenue possibly affected but unconfirmed.

Never call the sum of timed-out attempt values "lost revenue." Never add amounts of retry attempts as independent transactions when they share one logical operation.

### 4.5. Security/Privacy Impact

When signs exist of:
- Wrong-tenant access.
- Unauthorized data exposure.
- Privilege escalation.
- Secret/token exposure.
- Integrity tampering.

Restrict audiences, preserve evidence, and coordinate with security/privacy/legal per process. Technical impact assessments do not independently determine legal notification duties or affected-person counts without specialist investigation.

### 4.6. Unobserved or Non-Occurring Impact

You may report:
- No impact observed in region B as of time X.
- Route Y had no traffic in the window, so it cannot be assessed.
- No mismatches found in the reconciled subset.
- Some provider outcomes remain UNKNOWN.

"Not detected" applies only within the checked sources, coverage, and timeframe. It does not mean "guaranteed zero."

## 5. Choosing Baselines and Calculating Excess Impact

### 5.1. Why Is a Baseline Needed?

Not all failures during an incident were caused by the incident. A service has a normal background failure rate. To estimate excess impact, compare actual outcomes against an appropriate baseline.

A baseline should match on:
- Same service, route, region, and operation class.
- Same hour/day or seasonality if traffic fluctuates.
- Same traffic mix and admission policy.
- Same success/failure definitions.
- Same attempt/operation counting method.
- Same telemetry pipeline and maturity.

Never use an off-peak hour as a baseline for peak hours. If the baseline itself was affected by a prolonged incident, find another healthy window and note limitations.

### 5.2. Basic Formulas

With consistent counting units:

```text
actual_failure_rate = actual_failed_units / actual_eligible_units
expected_failures = actual_eligible_units * baseline_failure_rate
excess_failures = max(0, actual_failed_units - expected_failures)
absolute_rate_change = actual_failure_rate - baseline_failure_rate
relative_rate_change = actual_failure_rate / baseline_failure_rate
```

Relative rate change is undefined when baseline is 0; do not replace it with infinity and interpret it as exact impact.

Excess failures are an estimate against a baseline, not definitive causal proof. Traffic mix, retry behavior, or other conditions may have shifted simultaneously.

### 5.3. Simple Example

Suppose within the same route/cohort there are 10,000 eligible attempts:
- Actual failed/timeout: 700.
- Baseline failure rate: 0.5%.
- Expected failures at same denominator: 10,000 × 0.5% = 50.
- Actual failure rate: 7%.
- Excess failures over baseline: 700 − 50 = 650.
- Absolute difference: 6.5 percentage points.
- Relative rate: 7% / 0.5% = 14x baseline.

Do not say "the incident definitely caused exactly 650 errors." Better wording: "An estimated ~650 failed/timeout attempts exceeded the 0.5% baseline in this cohort and window."

### 5.4. Careful Counterfactual Comparisons

A counterfactual estimates what would have happened without the incident. Methods include:
- Same hour on comparable days.
- Unaffected control region/cohort.
- Matched traffic classes.
- Seasonality-adjusted forecast baselines.
- Historical rates and confidence intervals.

Document methods, assumptions, and errors. A control region may share dependencies and not be fully independent. A baseline drawn from already-degraded data underestimates excess impact.

## 6. Quantifying SLIs and Degradation

### 6.1. Lock SLI Definitions Before Calculating

For example, an availability/success SLI:
- Numerator: eligible operations completing successfully within deadline.
- Denominator: all eligible operations started in the cohort/window.
- Exclusions: synthetic probes, health checks, or out-of-contract operations; must be documented.
- Maturity: only finalize a cohort after deadlines and ingest lag pass.

Never change the denominator between the baseline and incident windows.

### 6.2. Percentages vs. Percentage Points

If baseline SLI is 99.8% and incident SLI is 93.0%:
- Absolute degradation = 99.8 − 93.0 = 6.8 percentage points.
- Baseline failure rate = 0.2%.
- Incident failure rate = 7.0%.
- Failure-rate multiple = 7.0 / 0.2 = 35x.

Do not call a 6.8 percentage-point drop a "6.8% drop"—they are different concepts.

### 6.3. Error Budget Burn

Error budget burn requires:
- SLO target and compliance window.
- Eligible event count.
- Error count per SLI definition.
- Window duration.
- Standardized organizational burn rate calculation.

Do not compute burn from an arbitrary error metric if it differs from the SLI contract. State whether the burn rate is an estimate or an aggregate from the SLO system.

### 6.4. Latency and Deadline Impact

For latency:
- p50/p95/p99 over the same cohort and time window.
- Request counts to judge percentile stability.
- Number of requests exceeding deadlines.
- Number of operations completing late.
- Queue/processing delays if relevant.

A high p99 does not tell how many users were affected without sample sizes/denominators. Count requests breaching deadlines and deduplicate logical operations if needed.

## 7. Estimating Unique Users and Affected Population

### 7.1. Separate Populations

Reports may include:
- Accounts with at least one affected attempt.
- Unique authenticated users with at least one failed journey.
- Affected anonymous sessions.
- Unique transactions/operations.
- Support cases.
- Potentially affected but undetermined populations.

Never add account counts to session counts or ticket counts. They are distinct populations.

### 7.2. Deduplicate and Restrict Access

Use pseudonymous keys or analytics identities per policy. Check for:
- Accounts across multiple devices/sessions.
- Individuals holding multiple accounts.
- Anonymous-to-authenticated identity merges.
- Key rotation or missing IDs.
- Duplicate events and retries.
- Retention/consent constraints.

Never put raw PII in wide reports. Provide only aggregates or access-controlled evidence links.

### 7.3. When Only Samples Exist

If unique user counts come only from samples:
- State the sampling frame and selection method.
- Record sample size, response rate, and missingness.
- State weighting/extrapolation methods.
- Provide interval estimates if the method supports them.
- Do not present point estimates as exact counts.

If the sample is unrepresentative, report only the observed sample and mark population estimate as UNKNOWN.

### 7.4. Never Infer Unique People from Attempts

One account can retry many times. One person can use multiple accounts. Thus:
- 1,260 affected attempts ≠ 1,260 accounts.
- 820 distinct account keys ≠ 820 people.
- 150 timed-out attempts ≠ 150 failed transactions.

Include units directly in metric titles and report tables.

## 8. Handling Late-Arriving Data and Unknown Outcomes

### 8.1. Event Time and Processing Time

An event has:
- Event time: when it happened.
- Ingest time: when telemetry received it.
- Processing time: when the pipeline processed it.
- Reconciliation time: when final state was confirmed.

Filtering solely by ingest time can assign late events to the wrong impact window. Use event time for business windows where semantics are reliable, while monitoring ingest lag and watermarks.

### 8.2. Outcome States

Each logical operation should be classified:
- **CONFIRMED_SUCCESS:** side effect/outcome confirmed by an authoritative source.
- **CONFIRMED_FAILURE:** authoritative source confirmed not executed or failed.
- **DELAYED:** completed, but past deadline.
- **UNKNOWN:** insufficient evidence to determine.
- **PENDING:** still within the window before outcome matures.
- **DUPLICATE/INCORRECT:** verified wrong or duplicated side effect.
- **EXCLUDED:** out of scope per documented rules.

Do not merge UNKNOWN and CONFIRMED_FAILURE. Do not treat PENDING as success merely because no failure event appeared.

### 8.3. Bounded Impact

When outcomes cannot yet be determined, use bounds:
- Minimum confirmed impact: operations definitely affected.
- Maximum plausible impact: confirmed impact + eligible unresolved cases that could be affected.
- Unknown subset: separate count and percentage.
- Assumptions: conditions defining the upper bound.

Example: 132 operations confirmed captured with delayed confirmation; 18 operations remain UNKNOWN. Report 132 delayed confirmations and 18 unresolved outcomes; do not add the 18 into failed transactions.

### 8.4. Uncertainty Register

Each unknown needs:

| Field | Content |
|---|---|
| Unknown ID | Reference ID without PII |
| Question | What remains undetermined? |
| Scope/count | Cohort and count |
| Why unknown | Missing reference, lag, coverage, conflicting sources |
| Current bound | Minimum / maximum plausible |
| Evidence needed | Provider query, ledger, audit, sample |
| Owner | Accountable person/team |
| Next review | Date/time/time zone |
| Decision impact | Does it affect severity, customer notice, or closure? |
| Final disposition | Outcome and evidence when closed |

Do not bury unknowns inside paragraphs; give them owners and review times.

### 8.5. Confidence Is Not Severity

An impact can be severe with low confidence due to missing telemetry. An impact can have high confidence while being small. Use independent confidence labels:
- **High:** authoritative source, clear coverage, stable join/dedup keys.
- **Medium:** multiple supporting sources, but lag/partial coverage remains.
- **Low:** small sample, heavy extrapolation assumptions, or unverified source.
- **Unknown:** no reliable estimation method available.

Document the rationale for confidence. Never claim "high confidence" just because there are many decimal places.

## 9. Selecting and Reconciling Data Sources

### 9.1. Source of Truth by Impact Type

| Impact | Typical Primary Source | Cross-Check |
|---|---|---|
| Request attempts | Gateway/access logs or request counters | Application traces |
| Logical operations | Operation ledger | Event store/job database |
| Payment capture/refund | Provider ledger/settlement | Local payment ledger |
| Unique accounts | Approved identity/analytics mapping | Support/CRM aggregates |
| Queue/backlog | Broker/job state | Consumer metrics |
| Data correctness | Database audit/reconciliation | Checksums/projection validation |
| Latency/availability | SLI telemetry | Synthetic probes/traces |
| Support impact | Support case system | Customer feedback aggregates |
| Security/privacy | Security audit/evidence system | Access logs/forensic reviews |

Primary sources depend on system contracts. State which source is used and why it is authoritative for that unit.

### 9.2. Checking Coverage and Freshness

For each source:
- Coverage by region/route/tenant/time.
- Missing partitions or exporter outages.
- Scrape/ingest lag.
- Counter resets and duplicate events.
- Sampling rates.
- Retention windows.
- Schema/version changes.
- Access restrictions.

A query returning 0 could mean zero events or lost metrics. Check heartbeats/coverage before concluding.

### 9.3. Join Keys and Reconciliation

When joining sources:
1. Pick a stable key: logical operation ID, provider reference, or event ID.
2. Determine cardinality: one-to-one, one-to-many, or many-to-one.
3. Deduplicate per semantics.
4. Handle late arrivals and retries.
5. Keep unmatched records separate.
6. Record matched, unmatched, and conflicting counts.
7. Preserve query/version and snapshot time for reproducibility.

Never join purely on close timestamps without reliable correlation keys.

### 9.4. Avoid Queries That Cause Further Incidents

During an active incident:
- Prefer existing dashboards, replicas, or warehouses.
- Use explicit time ranges and limits.
- Avoid full table scans or heavy joins on primary DBs.
- Do not export wide payloads/PII.
- Use read-only access and audits.
- Ask data/platform owners for help if queries are resource-intensive.

Impact assessment must never add load to a degraded service.

## 10. Quantifying Financial Impact Responsibly

### 10.1. Separate Amounts by Status

A financial summary can separate:
- Confirmed successful amount.
- Confirmed failed/rejected amount.
- Delayed settlement amount.
- Unknown amount under reconciliation.
- Confirmed duplicate/incorrect amount.
- Potential revenue exposure.
- Finance-confirmed realized loss.

Do not sum amounts of duplicate retry attempts for the same operation. Do not label UNKNOWN amounts as losses.

### 10.2. Calculating Exposure

If each logical operation has an amount and currency:
- Deduplicate by operation ID.
- Determine final state from provider/ledger.
- Keep original currencies; never sum differing currencies without an FX method/timestamp.
- Separate gross amount, net amount, fees, and refunds.
- Record snapshot time and unresolved amount.

Without a final state, report amount at risk/under reconciliation, not confirmed loss.

### 10.3. Distinguish Revenue, Cash Movement, and Customer Impact

An incomplete order is not automatically revenue loss. A delayed capture affects UX, yet ultimately succeeds. A refund is cash movement, not necessarily a loss equal to the full amount.

Finance/business owners must confirm financial classifications. Technical impact assessments provide operation counts, statuses, and evidence; they do not make independent accounting determinations.

## 11. Impact Assessment Workflow

### Step 1. Lock Questions and Scope

IC and impact owner define:
- Incident ID.
- Service/journey.
- Impact window.
- Regions/routes/cohorts.
- Counting units to report.
- Decisions the numbers will inform.

### Step 2. Choose Sources of Truth

Assign primary sources for attempts, operations, transactions, users, jobs, data, and financial impact. Note coverage, lag, and owners.

### Step 3. Snapshot Data

Save:
- Queries/versions.
- Time ranges and time zones.
- Event-time/ingest-time semantics.
- Snapshot timestamp/watermark.
- Filters/exclusions.
- Counts and checksums if appropriate.

Do not rerun dynamic queries later and treat the new numbers as the same snapshot.

### Step 4. Normalize Identities and Deduplicate

Separate attempts, logical operations, transactions, and unique accounts. Handle retries, duplicate deliveries, and unmatched records.

### Step 5. Compute Actuals and Baselines

Compute actual counts/rates, baseline expected counts, excess estimates, SLI changes, duration, latency/deadlines, and backlogs. Keep denominators and cohorts comparable.

### Step 6. Reconcile Outcomes

Tag CONFIRMED_SUCCESS/FAILURE, DELAYED, UNKNOWN, PENDING, DUPLICATE/INCORRECT. For external side effects, use authoritative providers/ledgers.

### Step 7. Assess Bounds and Confidence

Separate minimum confirmed impact, unresolved subset, and maximum plausible impact. Document assumptions and confidence for each metric.

### Step 8. Populate Uncertainty Register

Each unknown gets an owner, needed evidence, next review, and decision impact.

### Step 9. Review with Business/Security/Finance

Confirm business correctness, financial classification, and security/privacy scope with appropriate owners.

### Step 10. Publish Report and Update

Report version, snapshot time, impact summary, knowns/unknowns, residuals, and next update time. Late data must generate a timestamped revision with deltas rather than silent edits.

```mermaid
flowchart TD
    A[Lock incident scope and impact window] --> B[Choose units: attempts, operations, transactions, accounts]
    B --> C[Select primary sources and snapshot]
    C --> D[Check coverage, freshness and join keys]
    D --> E{Evidence sufficient?}
    E -- No --> F[Record missing data and uncertainty bounds]
    F --> G[Assign owner and next review]
    E -- Yes --> H[Deduplicate and reconcile outcomes]
    H --> I[Calculate actual, baseline and excess impact]
    I --> J[Review with business, data, finance or security owners]
    J --> K[Publish versioned impact assessment]
    G --> K
    K --> L[Late data or new evidence?]
    L -- Yes --> M[Create revision and explain delta]
    M --> K
    L -- No --> N[Handoff residuals and close assessment]
```

## 12. Hypothetical Case Study: Quantifying Payment Impact Without Miscounting

> **Service names, figures, timestamps, and statuses in this case are hypothetical for training.** Do not use them as severity policy, financial statements, or production thresholds.

### 12.1. Context and Timeline

Payment API in region A timed out as DB pool contention increased.

- `T0`: 09:00 ICT, earliest confirmed event in gateway logs.
- `T_detect`: 09:08 ICT, alert fired.
- `T_ack`: 09:12 ICT, IC assumed coordination.
- `T_mitigate`: 09:24 ICT, started reducing worker concurrency.
- `T_effective`: 09:32 ICT, worker state converged across scope.
- `T_last_impact`: 09:31 ICT, last affected request recorded in impact cohort.
- `T_recovered`: 09:45 ICT, IC confirmed request-level service criteria met in scope.
- `T_reconcile`: 11:00 ICT, initial provider reconciliation finished; an UNKNOWN subset remains.

The request impact window is 09:00–09:32 (32 minutes). 09:32–09:45 is the recovery verification window and is not added to impact duration if no affected events occurred.

### 12.2. Gateway Attempts

Over the 32-minute impact window, the gateway recorded:
- Eligible payment API attempts: 18,000.
- Failed/timeout attempts: 1,260.
- On-time successful responses: 16,740.
- Baseline failure rate from comparable windows: 0.2%.
- Expected failures at same denominator: 18,000 × 0.2% = 36.

Calculations:

```text
Actual failure rate = 1,260 / 18,000 = 7.0%
Request-level success rate = 16,740 / 18,000 = 93.0%
Expected failures at baseline = 18,000 * 0.2% = 36
Excess failed/timeout attempts = 1,260 - 36 = 1,224
Absolute failure-rate increase = 7.0% - 0.2% = 6.8 percentage points
Failure-rate multiple = 7.0% / 0.2% = 35x
```

Interpretation: the gateway recorded 1,260 failed/timeout attempts during the impact window; an estimated ~1,224 attempts exceeded the 0.2% baseline. This is a baseline-based estimate, not causal proof for each individual request.

### 12.3. Unique Accounts and Logical Outcomes

After deduplicating by pseudonymous account key within permitted scope:
- 820 unique customer accounts had at least one affected attempt.
- 1,260 affected attempts do not equal 1,260 accounts.
- We cannot infer unique people from account count.

Among the 1,260 failed/timeout attempts, reconciliation classified:
- 1,110 attempts confirmed by provider as not captured or rejected before side effects.
- 132 attempts timed out at client/gateway, yet provider ledger confirmed capture; local confirmation was delayed.
- 18 attempts lacked a confirmed final provider outcome as of 11:00 ICT.

Total check:

```text
1,110 CONFIRMED_NOT_CAPTURED
+ 132 CONFIRMED_CAPTURED_WITH_DELAYED_CONFIRMATION
+ 18 UNKNOWN
= 1,260 affected attempts
```

Breakdown within the failed/timeout set:
- Confirmed not captured: 1,110 / 1,260 = 88.10%.
- Confirmed captured with delayed confirmation: 132 / 1,260 = 10.48%.
- Unknown: 18 / 1,260 = 1.43%.

Among 150 timed-out attempts needing provider reconciliation, 132 matched captures and 18 remain unresolved. Do not call all 150 failed payments.

### 12.4. Correctness and Financial Impact

Among the 132 verified captures:
- Provider references match logical operations.
- Local payment state was updated post-reconciliation.
- No duplicate captures were found in the 132 reconciled operations subset.

For the 18 UNKNOWN:
- Cannot yet conclude whether the provider captured.
- Cannot yet conclude whether duplicates occurred.
- Corresponding amounts remain in under-reconciliation status, not counted as realized loss.
- Payment owner continues querying/reviewing provider settlement and notes next review time.

For the 1,110 confirmed not captured:
- Users may have retried afterward.
- Do not automatically treat all as lost orders or lost revenue.
- Join with order lifecycle to determine abandoned, retried-succeeded, or expired orders.

### 12.5. Impact Assessment Table as of 11:00 ICT

| Impact Dimension | Result | Confidence / Limitations |
|---|---|---|
| Request attempts | 18,000 eligible; 1,260 failed/timeout | High, gateway coverage in scope |
| Request-level success | 93.0% in impact window | High, same semantics |
| Excess failed/timeout | Estimated 1,224 vs. 0.2% baseline | Medium, relies on baseline comparability |
| Unique accounts | 820 accounts with at least one affected attempt | High for account key; not unique people |
| Confirmed not captured | 1,110 attempts | High, provider/application evidence |
| Captured with delayed confirmation | 132 attempts | High, provider ledger match |
| Unknown final outcome | 18 attempts | High on UNKNOWN count; outcome unknown |
| Duplicate captures | None found in 132 matched operations | Limited to reconciled subset only |
| Realized financial loss | Undetermined | Finance/business review required |
| Impact duration | 32-minute request impact window | High per gateway timestamps; possible earlier onset pre-T0 needs check |
| Detection delay | 8 minutes from T0 to T_detect | High per timeline |
| Mitigation effective | 09:32 ICT | Worker state verified |
| Request service recovered | 09:45 ICT | Does not close UNKNOWN reconciliation |

### 12.6. Case Uncertainty Register

| Unknown | Count / Scope | Owner | Next Evidence | Impact |
|---|---|---|---|---|
| Final provider outcome | 18 attempts | Payment Operations | Provider settlement/reference lookup | Payment correctness not yet closed |
| Unique people | Undetermined from account keys | Data/Privacy owner | Policy-compliant identity mapping | Do not publish people count |
| Lost orders/revenue | Undetermined | Business/Finance | Order lifecycle and finance review | Do not report realized loss |
| Possible earlier onset | Pre-09:00 not excluded | SRE/Observability | Historical gateway/trace coverage | Could adjust duration |
| Region B no-impact | Insufficient evidence for all cohorts | Regional service owner | Region-specific telemetry | State only that same pattern was unobserved |

### 12.7. Properly Scoped Conclusion

A report might read:

"During the 09:00–09:32 ICT impact window in payment API region A, the gateway recorded 1,260 of 18,000 attempts failed/timed out (7.0%), compared to a 0.2% baseline failure rate; an estimated 1,224 attempts exceeded baseline. There were 820 unique customer accounts with at least one affected attempt. Provider reconciliation confirmed 1,110 attempts not captured and 132 captures with delayed confirmation; 18 outcomes remain UNKNOWN as of 11:00 ICT. No duplicates were found in the 132 reconciled operations. Unique people and realized revenue loss are undetermined. Request-level service was confirmed recovered by IC at 09:45; payment reconciliation continues with an assigned owner."

This paragraph states figures, units, scope, time window, baseline, outcomes, and unknowns. It avoids claiming 1,260 customers, 1,260 lost-money transactions, or system-wide outage.

## 13. Illustrative Queries and Calculations

Queries are pseudocode. Verify schemas, semantics, permissions, retention, and query cost before running. Never run full scans against a degraded primary database.

### 13.1. Gateway Attempts in Impact Window

```sql
-- PostgreSQL-like pseudocode; use a bounded partition/time range.
SELECT
    region,
    route,
    COUNT(*) AS attempts,
    COUNT(*) FILTER (
        WHERE outcome IN ('FAILED', 'TIMEOUT')
    ) AS failed_or_timeout_attempts
FROM gateway_request_facts
WHERE event_time >= :impact_start
  AND event_time < :impact_end
  AND service = :service
  AND route = :route
  AND is_eligible = TRUE
GROUP BY region, route;
```

This query counts attempts. Do not interpret it as unique customers or logical operations.

### 13.2. Unique Account Keys in Affected Cohort

```sql
-- Pseudonymous key only; access-controlled analytical dataset.
SELECT
    COUNT(DISTINCT pseudonymous_account_key) AS affected_accounts
FROM gateway_request_facts
WHERE event_time >= :impact_start
  AND event_time < :impact_end
  AND service = :service
  AND outcome IN ('FAILED', 'TIMEOUT')
  AND pseudonymous_account_key IS NOT NULL;
```

Record the count of records lacking account keys and coverage. `DISTINCT` account keys do not equal unique people.

### 13.3. Logical Operation Outcomes

```sql
SELECT
    final_disposition,
    COUNT(DISTINCT logical_operation_id) AS logical_operations
FROM payment_reconciliation_snapshot
WHERE snapshot_at = :snapshot_at
  AND impact_window_id = :window_id
GROUP BY final_disposition;
```

Use a fixed snapshot and final dispositions from authoritative sources. Never sum gateway attempts with ledger operations.

### 13.4. Excess Impact Calculation

```text
eligible_units = 18000
actual_failed = 1260
baseline_failure_rate = 0.002
expected_failed = eligible_units * baseline_failure_rate
excess_failed = max(0, actual_failed - expected_failed)
```

### 13.5. PromQL Request Failure Ratio

```promql
sum by (service, region, route) (
  increase(payment_attempts_failed_or_timeout_total[32m])
)
/
clamp_min(
  sum by (service, region, route) (
    increase(payment_attempts_total[32m])
  ),
  1
)
```

Both counters must share cohort, semantics, retention, and time window. Counter resets, missing series, and scrape lag must be checked.

### 13.6. PromQL Duration/Latency Context

```promql
histogram_quantile(
  0.99,
  sum by (le, service, region, route) (
    rate(payment_request_duration_seconds_bucket[5m])
  )
)
```

Read alongside request counts and SLIs. p99 alone does not tell how many people or operations were affected.

### 13.7. Unknown Outcomes

```sql
SELECT
    COUNT(*) AS unknown_operations,
    MIN(last_checked_at) AS oldest_check,
    MAX(last_checked_at) AS latest_check
FROM payment_operation_ledger
WHERE impact_window_id = :window_id
  AND final_disposition = 'UNKNOWN';
```

Use to track reconciliation backlogs; do not turn UNKNOWN into failure when past deadlines without evidence.

## 14. Impact Assessment Report Templates

### 14.1. Markdown Template

```text
Incident ID / service / severity:
Report version / snapshot time / owner:

IMPACT WINDOW
- Earliest confirmed onset:
- Possible earlier onset:
- Last confirmed impact:
- Service recovery time:
- Reconciliation completion time:

SCOPE
- Services / journeys / routes:
- Regions / versions / cohorts:
- Included / excluded populations:
- Coverage gaps:

DIRECT IMPACT
- Eligible requests / attempts:
- Failed / timeout / delayed:
- Logical operations:
- Unique accounts / sessions (identity basis):
- SLI actual vs baseline:
- Excess impact estimate:

BUSINESS / DATA IMPACT
- Confirmed successes / failures:
- Delayed outcomes:
- Unknown / pending:
- Data correctness / duplicate / mismatch:
- Backlog and deadline impact:

FINANCIAL / SECURITY
- Confirmed amount by disposition/currency:
- Amount under reconciliation:
- Realized loss (finance-confirmed only):
- Security/privacy scope and owner:

METHODOLOGY
- Primary sources and cross-checks:
- Join/dedup keys:
- Baseline/counterfactual:
- Query/version and exclusions:
- Confidence and assumptions:

UNCERTAINTY REGISTER
- Unknown / count / bounds:
- Owner / evidence needed:
- Next review timestamp:
- Decision or notification impact:

CONCLUSION
- Confirmed impact:
- Estimated impact:
- Not yet determinable:
- Residual owners and deadlines:
```

### 14.2. Uncertainty Register Template

```text
Unknown ID:
Question:
Affected scope / count / unit:
Why unknown:
Minimum confirmed impact:
Maximum plausible impact:
Confidence and assumptions:
Evidence needed / source owner:
Next review date-time-timezone:
Decision affected:
Final disposition / evidence:
```

### 14.3. YAML Template for Impact Snapshot

Training template, not a production schema:

```yaml
incident_id: "INC-EXAMPLE"
purpose: "TRAINING_ONLY"
snapshot:
  version: 1
  captured_at: "2026-04-12T11:00:00+07:00"
  event_time_start: "2026-04-12T09:00:00+07:00"
  event_time_end: "2026-04-12T09:32:00+07:00"
scope:
  service: "payment-api"
  region: "region-a"
  route: "payment-authorization"
  cohort: "eligible-payment-attempts"
units:
  request_attempts: 18000
  failed_or_timeout_attempts: 1260
  unique_accounts: 820
  confirmed_not_captured: 1110
  captured_with_delayed_confirmation: 132
  unknown_outcomes: 18
baseline:
  failure_rate: 0.002
  expected_failures: 36
  excess_failed_attempts_estimate: 1224
sources:
  attempts: "gateway request facts"
  final_payment_state: "provider ledger + local operation ledger"
  account_dedup: "approved pseudonymous identity mapping"
uncertainty:
  - id: "U-01"
    question: "Final provider outcome for unresolved attempts"
    count: 18
    unit: "attempts"
    owner: "Payment Operations"
    next_review: "2026-04-12T12:00:00+07:00"
confidence:
  attempts: "high"
  excess_estimate: "medium"
  unique_people: "unknown"
  realized_financial_loss: "unknown"
```

## 15. Communicating Impact Without Creating False Conclusions

### 15.1. Short Update Template

> Within the verified impact window, the gateway recorded `<count>/<denominator>` failed/timed-out attempts in `<scope>`. Deduplicated unique accounts total `<count>` based on `<identity basis>`. Provider/ledger confirmed `<count>` outcomes; `<count>` remain UNKNOWN and are under reconciliation. Estimated excess impact against baseline is `<count/range>` per `<method>`. `<unknown>` cannot yet be determined. The owner will provide the next update at `<timestamp/timezone>`.

### 15.2. Using Language Matching Confidence

- **Confirmed:** backed by an authoritative source and clear scope.
- **Estimated:** backed by a documented method and assumptions.
- **At least:** verified lower bound; total may be higher.
- **Up to / at most:** upper bound including eligible unresolved cases.
- **Undetermined:** no sufficiently reliable method/evidence yet.
- **Not observed in scope:** checked a specific scope, not asserting system-wide zero.

Avoid "exact," "all," "nobody," or "total revenue lost" unless evidence supports them.

### 15.3. When Numbers Change

When late data or reconciliation changes results:
1. Create a new report version.
2. Record snapshot time and event-time range.
3. State which metrics changed, old/new values, and why.
4. Update the uncertainty register.
5. Note impacts on severity, customer communications, or remediation.
6. Retain prior versions for audit; never overwrite history.

## 16. Blameless Postmortem and Improvement

### 16.1. Retrospective Questions

- Was the impact window determined from event evidence or alert time alone?
- Were `T_effective`, `T_recovered`, and `T_reconcile` separated?
- Were attempts, logical operations, transactions, and unique accounts confused?
- Did retries/dedup cause double-counting?
- Was the baseline comparable on route, hour, cohort, and traffic mix?
- Were SLI denominators and outcome maturity right?
- Did provider/ledger reconciliation cover the full scope?
- Did late-arriving events alter results?
- Did unknowns have owners, bounds, and next reviews?
- Was "unaffected" concluded from sources lacking coverage?
- Was financial exposure mislabeled as realized loss?
- Was security/privacy scope assessed by appropriate owners?
- Does the report include query versions, snapshots, and assumptions for reproducibility?
- Which figures influenced severity/decisions yet later needed revision?

Do not conclude "not enough dashboards" as the sole cause. Identify which identities, data contracts, observability coverage, retention, ownership, and reconciliation processes prevented quantifying impact.

### 16.2. Verifiable Improvement Actions

| Finding | Improvement | Verification Method |
|---|---|---|
| Attempts reported as customers | Metric naming and unit glossary | Tabletop with multiple retries |
| Missing stable operation ID | Propagate logical operation ID | Fault injection and dedup test |
| Provider outcomes arrive late | Reconciliation workflow and owner | Simulate lost responses |
| Incomparable baseline | Baseline cohort registry | Replay historical same-time-of-day |
| Event time / ingest time confused | Store both timestamps and watermarks | Late-event test |
| Unowned unknowns | Mandatory uncertainty register | Audit post-game-day report |
| Financial exposure called loss | Finance classification review | Pending-settlement tabletop |
| Non-reproducible queries | Version queries, snapshots, and filters | Re-run snapshot comparison |
| PII in broad reports | Aggregated/pseudonymized reporting | Privacy review |
| Coverage gaps read as zero | Coverage/freshness status | Disable-exporter test |

### 16.3. Impact Quantification Game Day

In staging/tabletop:
1. Create an incident with retries, duplicate deliveries, and late events.
2. Supply gateway attempts, application logs, and a provider ledger with differing states.
3. Ask the team to lock the impact window and separate `T0`/`T_detect`/`T_effective`.
4. Generate multiple attempts per logical operation.
5. Require separate counts for attempts, operations, and unique accounts.
6. Hide a portion of provider outcomes to create UNKNOWNs.
7. Include baseline traffic at the same hour with a different traffic mix; ask them to pick a valid baseline.
8. Inject data mismatches and delayed settlements.
9. Require an uncertainty register, bounds, and owners.
10. Send late-arriving data; require a report revision.
11. Review privacy and financial wording.
12. Write a postmortem on data quality and decisions.

Never use sensitive production data or trigger real financial side effects in a game day without authorization and an approved environment.

## 17. Impact Assessment Checklist

- [ ] Incident ID, service, route, region, and cohort are defined.
- [ ] Impact window is based on event evidence; possible earlier onset is noted.
- [ ] `T_detect`, `T_effective`, `T_recovered`, and `T_reconcile` are separated.
- [ ] Requests, attempts, operations, transactions, accounts, and people are not confused.
- [ ] Retries/duplicate deliveries have deduplication rules.
- [ ] Every metric has unit, scope, time range, numerator, and denominator.
- [ ] Baseline matches semantics, cohort, hour, and traffic mix.
- [ ] Actual, expected, excess, and uncertainty are separated.
- [ ] Direct, indirect, delayed, correctness, financial, and security impacts are considered.
- [ ] Sources of truth and cross-check sources are recorded.
- [ ] Coverage, freshness, sampling, retention, and late data are checked.
- [ ] Unmatched/conflicting records are kept separate.
- [ ] CONFIRMED, DELAYED, UNKNOWN, and PENDING are not merged.
- [ ] Bounds/minimum/maximum and confidence have explanations.
- [ ] Financial exposure is not called realized loss.
- [ ] Unique accounts are not interpreted as unique people.
- [ ] Unknowns have owners, evidence needed, and next review times.
- [ ] Snapshots, query versions, and exclusions are reproducible.
- [ ] Privacy/security access is controlled.
- [ ] Report revisions preserve history and state deltas.
- [ ] Residuals are handed off with owners and deadlines.

## 18. Self-Check Exercises and Guided Answers

**Exercise 1 – Attempts vs. customers.** Gateway records 1,000 attempts, but no identity mapping exists yet. Can you report 1,000 customers?

**Guidance:** No. Report only 1,000 attempts. Unique accounts/people are UNKNOWN until an appropriate dedup method exists.

**Exercise 2 – Baseline expected failures.** There are 10,000 attempts and a 0.5% baseline failure rate. What are expected failures?

**Guidance:** 10,000 × 0.005 = **50 attempts**.

**Exercise 3 – Excess impact.** Actual failures are 700; expected failures are 50. Excess estimate?

**Guidance:** 700 − 50 = **650 attempts**, estimated against baseline rather than causal proof per request.

**Exercise 4 – Percentage points.** Baseline SLI is 99.8%, incident SLI is 93.0%. What is the degradation in percentage points?

**Guidance:** 99.8 − 93.0 = **6.8 percentage points**.

**Exercise 5 – Failure-rate multiple.** Baseline failure rate is 0.2%, incident is 7%. What is the increase multiple?

**Guidance:** 7 / 0.2 = **35x**.

**Exercise 6 – Timeout after side effect.** There are 150 timeouts; provider ledger confirms 132 captures, 18 unclear. Can you report 150 failed payments?

**Guidance:** No. Report 132 captured with delayed confirmation and 18 UNKNOWN; do not infer outcomes from timeouts.

**Exercise 7 – Dedup.** One logical operation has four retry attempts. How do you count request impact vs. operation impact?

**Guidance:** It is four attempts, yet one logical operation. Report the two units separately.

**Exercise 8 – Unique accounts.** 1,260 affected attempts deduplicate to 820 account keys. Can you say 820 people?

**Guidance:** Say only 820 unique accounts per pseudonymous key. Never equate accounts with people.

**Exercise 9 – Impact window.** Alert fired at 09:08, while gateway recorded the first event at 09:00. When is T0?

**Guidance:** 09:00 per evidence; `T_detect` is 09:08. Note possible earlier onset if pre-09:00 coverage is incomplete.

**Exercise 10 – Mitigation time.** Mitigation command ran at 09:24; workers converged at 09:32. When was it effective?

**Guidance:** 09:32. `T_apply` and `T_effective` must be separated.

**Exercise 11 – Service recovery vs. reconciliation.** Service recovered at 09:45, yet 18 outcomes remain UNKNOWN at 11:00. What should the incident report say?

**Guidance:** Request-level service recovered at 09:45; reconciliation residual has 18 UNKNOWN as of 11:00 with an owner and next review.

**Exercise 12 – No data.** A query returns zero records because the exporter stopped sending. Can you conclude zero impact?

**Guidance:** No. Check coverage, heartbeats, and freshness; state is MISSING, not zero.

**Exercise 13 – Late events.** An event occurred at 09:10, yet ingested at 10:00. Which timestamp assigns it to the impact window?

**Guidance:** Event time if semantics are reliable; record ingest lag and watermark to explain when the data surfaced.

**Exercise 14 – Duplicate sources.** The same timeout appears in gateway, app logs, and broker. Do you add three records as three affected requests?

**Guidance:** No. Join/dedup using request/operation identity; pick one source of truth per unit.

**Exercise 15 – Financial exposure.** 18 UNKNOWN payment operations total 5,000 currency units. Can you report realized loss of 5,000?

**Guidance:** No. Report amount under reconciliation/exposure; only the finance owner confirms realized loss post-reconciliation.

**Exercise 16 – Incomparable baseline.** Is comparing a peak incident to an overnight baseline valid?

**Guidance:** No. Choose the same hour, traffic mix, route, and region, or use a counterfactual with explicit methodology and caveats.

**Exercise 17 – Unique users from sample.** A sample has 100 accounts, and you want to extrapolate to the population, but the sample only includes support-ticket submitters. Can you extrapolate?

**Guidance:** No, unless sample selection bias is addressed. Report the observed sample and mark population estimate UNKNOWN, or use a representative method.

**Exercise 18 – Unknown bounds.** There are 132 confirmed captures and 18 UNKNOWN. Can you state confirmed captures are 132 and up to 150 within the timeout set?

**Guidance:** You can state bounds for captures in the 150-attempt set are at least 132 and at most 150 if all 18 UNKNOWN could have captured; note the assumption, and do not present the upper bound as actual.

**Exercise 19 – SLI denominator.** 16,740 successful responses out of 18,000 attempts. Request-level success rate?

**Guidance:** 16,740 / 18,000 = **93.0%**.

**Exercise 20 – Financial currency.** Amounts exist in USD and VND. Can they be summed directly?

**Guidance:** No. Keep separate by currency or use an FX method, timestamp, and owner-approved rate.

**Exercise 21 – Data correctness.** Error rate is low, yet ledger mismatches rise. Can you conclude impact is small?

**Guidance:** No. Correctness impact is independent of availability; scope affected operations/data and prioritize reconciliation.

**Exercise 22 – Report revision.** Late data reduces 18 UNKNOWN to 5. How to update?

**Guidance:** Create a new version, record snapshot time, 13 dispositioned records, 5 remaining UNKNOWN, evidence, and impact on conclusions; keep the old report.

**Exercise 23 – Confidence.** The count 1,260 has complete gateway data; excess 1,224 depends on a baseline. Do both have the same confidence?

**Guidance:** No. Actual gateway count can have high confidence; excess estimate has lower confidence due to baseline assumptions.

**Exercise 24 – Writing an impact summary.** Summarize the payment case in 2–3 sentences without turning attempts into customers.

**Guidance:** "During the 09:00–09:32 ICT impact window in payment API region A, the gateway recorded 1,260/18,000 failed/timed-out attempts (7.0%), an estimated 1,224 above the 0.2% baseline. There were 820 unique accounts with at least one affected attempt; provider reconciliation confirmed 1,110 attempts not captured, 132 captures with delayed confirmation, and 18 outcomes still UNKNOWN as of 11:00. Request service was confirmed recovered at 09:45, while payment reconciliation continues with a dedicated owner."

---

**Key Takeaways:** **Quantifying impact and explicitly recording what remains undetermined** requires preserving exact units, scope, time windows, denominators, and sources. Separate attempts from operations, transactions, and unique accounts; actual impact from excess estimates; service recovery from reconciliation completion; and financial exposure from realized loss. Record CONFIRMED, DELAYED, UNKNOWN, and PENDING separately, establish bounds where possible, and assign each unknown to an owner with needed evidence and a review time. A good report never papers over data gaps: it states clearly what is known, what is estimated, what is unknown, and how verification continues.
