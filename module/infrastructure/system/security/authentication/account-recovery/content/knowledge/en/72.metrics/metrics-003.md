# Recovery failure rate — Account recovery failure rate

## 1. What question must this metric answer?

In an account recovery system, an unsuccessful attempt may happen because the user does not receive an email, enters the wrong code too many times, fails identity verification, gets blocked due to risk, or drops out mid-flow. All of those situations leave the user without regained access, but they do not share the same cause and do not lead to the same remediation action.

**Recovery failure rate** is the proportion of recovery units determined to have failed within a published population and observation window. For the number to be meaningful, you must specify the counting unit, success criteria, which outcomes count as failure, the denominator, and how unresolved attempts are handled.

For example, the statement “the failure rate is 12%” is not enough to evaluate the system. It could refer to:

- HTTP requests returning errors in the last five minutes.
- Recovery attempts ending unsuccessfully today.
- Users failing to complete recovery within a time limit.
- Notification deliveries rejected by a provider.
- Code checks rejected by a verifier.

These are five different quantities. This lesson builds measurement at the **recovery attempt** level while identifying companion metrics that explain failures across forgotten password, lost MFA, lost passkey, and lost authenticator device flows.

The operational goal is to help legitimate users regain access under safe policies. You must never optimize success rates by skipping identity checks, arbitrarily extending token lifetimes, or leaving risky sessions active.

## 2. Write the measurement contract before writing queries

A metric needs a definition shared across product, security, support, and operations teams. A minimal contract includes:

| Component | Decision required |
|---|---|
| Counting unit | Request, challenge, recovery attempt, or recovery journey? |
| Start boundary | Has the server persisted a durable attempt, or just a page open? |
| Population | All started attempts, one recovery type, or a predefined subset? |
| Success | Email sent, verified, or required security changes committed? |
| Failure | Which classes belong to terminal non-success outcomes? |
| Time basis | Grouped by start time or by completion time? |
| Observation horizon | What is the flow deadline and data ingestion latency? |
| Missing data | How are pending, late-arriving, and unknown states represented? |
| Exclusions | How are synthetic tests, replays, and out-of-scope requests identified? |
| Versioning | Which version of the definition and taxonomy applies? |

You can name the specification `recovery-attempt-outcome-v1`. This is an illustrative name, not an external standard.

[Google SRE: Implementing SLOs](https://sre.google/workbook/implementing-slos/) recommends expressing many SLIs as good events divided by total events, while separating what you want to measure from how it is measured. Applied to recovery, align first on what constitutes a “satisfactory recovery attempt” before choosing data sources and formulas.

### 2.1. Do not narrow the denominator after outcomes are known

If you count only attempts that passed verification, users stuck at the code-receiving step disappear from the metric. If you exclude all security-blocked attempts from a report that previously included them, the failure rate can drop while the experience stays unchanged.

A segment “with legitimate user signals” is only useful when its classification rules are published, justified, and held consistent. You cannot know for sure that every caller to a public endpoint is the account owner. Nor can you assume every rejected attempt is an attack.

Keep reporting the full population, and add clearly labeled views:

- All attempts recorded by the server.
- Flow and risk tier at start time.
- Populations with independent evidence suited to the analysis goal.
- Attempts confirmed incident-related, given enough time for conclusions to update.

If a late investigation conclusion changes a classification, store a new report version rather than silently rewriting historical numbers.

### 2.2. Some errors happen before the start boundary

A DNS, gateway, or database persistence outage can prevent users from creating an attempt at all. A metric based solely on recorded attempts will not fully see those failures.

Therefore, you need a separate SLI for recovery initiation capability using appropriate client, edge, and server telemetry. Do not add pre-start failed requests into the numerator of the attempt failure rate if they are not in its denominator.

## 3. Choose the right counting unit

### 3.1. Request does not equal attempt

One attempt may include:

1. Initiating the request.
2. Sending a challenge.
3. Resending a code.
4. Two failed code verification checks.
5. One successful check.
6. Committing the credential change.
7. Enforcing post-recovery security conditions per policy.

If this attempt ultimately meets the success criteria, the attempt outcome is success. The two failed code checks still belong in verifier metrics, but they do not turn the attempt into two failed recoveries.

Conversely, HTTP 200 or 202 from a recovery request endpoint usually reflects only protocol request handling. It does not prove the email arrived, the caller is the account owner, or recovery succeeded.

The [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) requires consistent messages and uniform response timing for existing and non-existing accounts to limit account enumeration. Thus, do not infer internal recovery outcomes solely from public responses.

### 3.2. Both attempt and journey may be needed

An **attempt** is a single try with a stable ID and server-managed lifecycle. A resent code or HTTP retry with the same semantics does not necessarily create a new attempt.

A **journey** is the broader path per product rules: a user tries email recovery, switches to a recovery code, and then needs manual support. It may span multiple attempts.

If the first attempt fails and a later attempt succeeds:

- The attempt failure rate still records the first failure.
- The journey may count as a success if it satisfies the journey completion rule.
- The journey’s recovery duration still reflects the cost of prior attempts.

Do not group journeys by raw email or IP address. Shared IPs and different browsers can cause false merges; attackers can also submit requests for the same account. Linking requires valid grounds and appropriate access controls, without creating account enumeration via public interfaces.

### 3.3. Retries and idempotency must follow stable rules

Requests resent due to connection drops should not create additional terminal outcomes for the same attempt. The server must enforce idempotency scoped by tenant, operation, and authorized identity/context; do not trust an arbitrary client-supplied attempt ID.

If the product deliberately allows starting a new attempt after an old one ends, count the two attempts separately. This rule must stay consistent over time. Do not alter ID creation just to inflate the denominator.

## 4. Success must tie to each flow’s security objective

The success boundary should be confirmed by the server-side state machine, not taken from a browser UI message.

| Flow | Example successful terminal criteria | Insufficient to conclude success |
|---|---|---|
| Forgotten password | Evidence accepted, credential updated, and post-recovery conditions completed per policy | Token was issued |
| Lost MFA | Required verification level met, authorized MFA change applied, and related session controls enforced | Staff opened a ticket |
| Lost passkey | Recovery flow and required authenticator operations completed; no extra privilege granted just from requesting | User opened registration page |
| Lost device | Approved alternative method and corresponding safeguards completed | Provider accepted SMS request |
| Suspected compromise | All control-restoration conditions prescribed by policy executed | Password alone was changed |

Not every flow requires the same set of conditions. Clearly define which actions are mandatory to close an attempt, which are tracked separately, and the system’s assurance boundaries.

If session revocation is a mandatory condition, the event “revocation request sent” does not by itself prove that condition finished. You need evidence per the actual mechanism—for instance, that the security version is enforced at authorization checks within the scope required by the specification.

For recovery under suspected compromise, OWASP notes that a new password may be insufficient if an attacker retains an active session or changed recovery factors. The success point must reflect the safeguards chosen for that scenario. See [Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise).

**Workflow completion also does not prove the requester is the legitimate account owner.** An attempt may be recorded as succeeded by the system and later confirmed as an account takeover. Post-recovery security quality metrics must be tracked separately.

## 5. Classifying terminal outcomes and reasons

You can use the following analytical outcome set. This is an illustrative schema; it does not require renaming existing business states.

| Measurement outcome | Meaning |
|---|---|
| `SUCCEEDED` | Met published success criteria |
| `FAILED_TECHNICAL` | Ended due to technical failure preventing completion |
| `FAILED_VERIFICATION` | Ended due to failing verification requirements |
| `DENIED_POLICY` | Ended because policy or risk controls denied it |
| `EXPIRED` | Attempt expired per flow definition |
| `CANCELLED` | Attempt cancelled via a recorded action |
| `FAILED_OTHER` | Known to have ended unsuccessfully, not yet classified into above groups |

From here on, this lesson defines **terminal non-success** as all outcomes in the table except `SUCCEEDED`. When a dashboard abbreviates this as “failure rate,” it must display or link to this convention.

The technical failure rate is a component metric, not equal to the total terminal non-success rate.

### 5.1. Pending and unknown are not default failure outcomes

- **Pending:** known state; the attempt does not yet have a terminal outcome at the observation point.
- **Unknown:** available data is insufficient to determine state/outcome.
- **Failed other:** known to have ended unsuccessfully, but the cause class is unclear.

`Unknown` must not automatically be converted into `failed other`. A missing terminal event does not prove business failure.

An attempt past its deadline where the scheduler has not yet run may appear as overdue pending. The system needs reconciliation to detect and process it per the state machine. Data-quality dashboards should surface that gap.

### 5.2. Step-level errors can be recoverable

A provider timeout, a duplicate callback, or one wrong OTP entry is not enough to declare the attempt failed. The attempt may retry, fail over to another provider, or use an alternative method.

Record a terminal outcome only when the attempt truly ends per the rules. Transient errors remain logged at the operation level to explain latency and retry cost.

### 5.3. Pick one primary reason by rule, keep contributing factors

An attempt may experience slow email delivery, hit an expired code, and then be cancelled. If each cause is added independently to the numerator, one attempt becomes multiple failures.

You should have:

- One terminal outcome per attempt.
- One primary reason class under a versioned taxonomy.
- A list of contributing factors in controlled analytical data.

For example, slow email arrival is a contributing factor, while the terminal outcome is `EXPIRED`. If investigation confirms a provider outage was the root cause, cause reporting can attach that conclusion. Do not count an extra failed attempt merely because more causes are discovered.

## 6. Three measurements frequently confused with one another

Let:

- `C`: set of attempts in a chosen start cohort.
- `S`: number of succeeded attempts.
- `F`: number of attempts ending in terminal non-success per the convention above.
- `P`: number of attempts still pending at snapshot.
- `U`: number of attempts with unknown state.
- `N = |C| = S + F + P + U`.

Sets must be mutually exclusive; each attempt belongs to exactly one group at the same snapshot.

### 6.1. Failure rate among resolved attempts

~~~text
Resolved failure rate = F / (S + F)
~~~

This describes terminal outcomes within the resolved portion of the cohort. The denominator excludes pending and unknown, so you must also publish:

~~~text
Resolution coverage = (S + F) / N
Pending ratio       = P / N
Unknown ratio       = U / N
~~~

A low failure rate with very low coverage may simply mean failures have not been recorded yet.

If `S + F = 0`, the result is no data to compute, typically displayed as N/A. Do not assign 0% and do not use a fake denominator of 1.

### 6.2. Technical failure rate among resolved attempts

~~~text
Technical failure share among resolved
    = F_technical / (S + F)
~~~

Whereas:

~~~text
Technical contribution among failures
    = F_technical / F
~~~

The first quantity shows how much technical errors account for across all resolved attempts. The second shows the cause breakdown among unsuccessful attempts. They do not share the same denominator.

You can also measure technical failures over the full cohort `F_technical / N`; give it a distinct name and do not compare it directly with the metrics above if coverage changes.

### 6.3. Rate of unconfirmed success by deadline

When the product cares about “did the user complete within time limit D?”, use a deadline-based metric:

~~~text
Confirmed success by deadline = S_D / N_D
No confirmed success by deadline = 1 - S_D / N_D
~~~

Where:

- `N_D` contains only attempts that have reached the observation deadline.
- `S_D` are attempts with evidence of success no later than that attempt’s own deadline.
- Data is read at a snapshot with controlled event ingestion lag.

The unconfirmed-success portion may include known failures and insufficient data. This metric alone does not let you conclude all of it is technical error or user abandonment.

An organization may stipulate that missing success evidence counts against the SLI. That is a published service measurement contract, not an inference about actual failure causes.

If an attempt succeeds after D, it can be an eventual success while still missing the before-D completion target. Keep both views to understand delay severity.

## 7. Cohorts, time windows, and late-arriving data

### 7.1. Start-time cohorts

A start-time cohort answers:

> What outcomes did attempts starting in interval [a, b) reach?

The advantage is a consistent population when evaluating a UI, policy, or provider change. The disadvantage is waiting long enough for most attempts to finish.

An attempt starting before midnight and finishing after midnight still belongs to its start-time cohort. Use a half-open interval `[a, b)` and specify the time zone to avoid boundary double-counting.

### 7.2. Completion-time windows

A completion-time window answers:

> Among recently concluded attempts, what proportion did not succeed?

This view is useful for near-real-time monitoring. However, fast successes and slow expirations can come from different cohorts. The rate can jump when a batch of old attempts expires together even after the service just recovered.

Do not divide “failed attempts ending in 5 minutes” by “attempts starting in 5 minutes.” The two sets do not correspond; the result can even exceed 100%.

### 7.3. Token expiry, attempt expiry, and measurement deadline need not match

An OTP may expire in minutes, while a manual-support journey lasts much longer. A new code may be issued within the same attempt or belong to a new attempt depending on design.

Define three separate boundaries:

1. Expiry of a challenge/token.
2. Business expiry of the attempt.
3. Completion deadline the product wants to measure.

Do not lengthen credential lifetimes just to make metrics look better. If recovery types have different deadlines, compare them per type or explicitly state any normalization method.

### 7.4. Watermarks and snapshot versioning

Events can occur on time yet arrive late in the analytics warehouse. Distinguish:

- `occurred_at`: when the state transition happened at the authoritative source.
- `ingested_at`: when the pipeline received the event.
- `snapshot_at`: when data was frozen for the report.

A watermark is the point through which the pipeline judges event data processed, with specific guarantees. It is not an absolute promise that no late data can arrive.

A cohort is mature for deadline measurement when all attempts in the reported slice have reached their deadline and the snapshot has adequate data coverage. If a source is still disrupted, report degraded data quality.

Reports can move from provisional to finalized by rule. If late events are incorporated, store the update timestamp and version. Do not pull a late completion back before the deadline based on client-reported timestamps.

## 8. Full calculation example with numerator, denominator, and missing data

Suppose a cohort has 1,000 attempts, all having reached the measurement deadline. At the snapshot, statuses are classified as follows:

| Group | Attempts |
|---|---:|
| Succeeded on time | 700 |
| Technical failure | 40 |
| Verification failed | 60 |
| Denied by policy | 100 |
| Expired | 50 |
| Recorded cancellation | 20 |
| Unsuccessful, cause unclassified | 10 |
| Pending past deadline | 15 |
| Unknown status | 5 |
| **Total** | **1,000** |

In this example, known terminal outcomes all occurred within the deadline; there are no late successes.

~~~text
S = 700
F = 40 + 60 + 100 + 50 + 20 + 10 = 280
P = 15
U = 5

Resolved failure rate = 280 / 980 ≈ 28.57%
Resolution coverage   = 980 / 1,000 = 98%
Technical share among resolved = 40 / 980 ≈ 4.08%
Technical contribution among failures = 40 / 280 ≈ 14.29%
No confirmed success by deadline = 300 / 1,000 = 30%
~~~

Do not report “30% system errors.” Inside the 300 unconfirmed successes are security denials, verification failures, expirations, cancellations, and 20 inconclusive attempts.

With 20 attempts lacking terminal outcomes, the true non-success rate of the full cohort lies between 28% and 30%, assuming known outcomes are accurate. This is a missing-data bound via extreme assignment, not a statistical confidence interval.

If those 20 attempts later show evidence of on-time success, the final rate is 28%. If all are on-time failures, the final rate is 30%. The initial 28.57% describes only the 980 resolved attempts.

A clear report should display counts, rates, coverage, snapshot, and definition rather than just a red or green percentage.

## 9. Designing events so results can be recomputed

### 9.1. Choose an authoritative source

Browser events such as “clicked finish button” are useful for UI analytics, but should not be the sole source for security outcomes. A browser can close, lose connectivity, or send forged data.

Outcome events should come from committed state transitions in the attempt management system. An illustrative event:

~~~json
{
  "event_id": "evt-demo-93",
  "schema_version": 1,
  "event_type": "RECOVERY_ATTEMPT_FINALIZED",
  "attempt_ref": "attempt-demo-17",
  "tenant_ref": "tenant-demo",
  "state_version": 8,
  "flow": "mfa_recovery",
  "started_at": "2026-11-20T01:00:00Z",
  "finalized_at": "2026-11-20T01:08:00Z",
  "outcome": "FAILED_TECHNICAL",
  "primary_reason": "credential_commit_unavailable",
  "policy_revision": "recovery-policy-demo-4",
  "metric_definition": "recovery-attempt-outcome-v1"
}
~~~

All values above are illustrative placeholder data. In a real system, references must be managed as account-linkable data even when they contain no name or email.

Exclude from measurement events:

- Raw passwords, OTPs, recovery codes, or reset tokens.
- Recovery URLs containing secrets in query parameters or fragments.
- Cookies, `Authorization` headers, or session bearer tokens.
- Identity verification documents and unnecessary support transcripts.
- Unsanitized request/response bodies.

Reasons should come from a controlled enum, not directly from free-form exception messages. A provider error string may contain user data or change constantly.

### 9.2. Business commit and event emission must coordinate

If the database updated the credential but the process crashed before incrementing a counter, the metric can miss the outcome. If the counter increments before commit and the transaction rolls back, the metric counts a success that never happened.

One design pattern is the transactional outbox:

~~~text
BEGIN

  Verify attempt, version, and authorization for state transition.
  Update attempt per state machine.
  Write terminal event to outbox in the same transaction.

COMMIT

  Publisher reads outbox and dispatches event.
  Consumer receives event, validates schema, and deduplicates.
  Projection stores one canonical outcome per attempt.
~~~

State transitions require concurrency control, such as conditional updates by version. If two requests attempt to consume the same single-use token concurrently, only the valid transition is recorded as the canonical outcome.

An outbox helps avoid a gap between commit and event emission, but delivery can still repeat. Do not call the entire pipeline “exactly once” merely because an outbox exists.

### 9.3. Distinguish event deduplication from attempt deduplication

Two common failure modes occur:

1. The same event is delivered multiple times.
2. Two distinct events describe a terminal outcome for the same attempt.

The first can be detected by event ID within the relevant producer scope. The second must be controlled by state version and attempt termination rules.

A canonical projection usually needs an identity key containing tenant and attempt, plus appropriate constraints on event ID and version. It is more than a statement counting terminal events.

If conflicting terminal outcomes are detected, send them to reconciliation and flag data quality. Do not arbitrarily pick the event with the latest client timestamp.

If business logic must correct a recorded outcome, use an audited, versioned correction mechanism. Do not decrement an already-emitted Prometheus counter to simulate rewriting history; recompute canonical reports from durable data.

### 9.4. Operational counters do not replace the outcome ledger

A consumer with durable deduplication can still crash between marking an event processed and incrementing an in-RAM counter. Depending on ordering, the counter can undercount or double-count.

Therefore, separate responsibilities:

- Reconciled projections or data warehouses serve canonical reporting and cohort recomputation.
- Counters serve rapid anomaly observation with documented bounds.
- Reconciliation compares started attempts, outcomes, and source state to detect drops or duplicates.

Do not apply warehouse exactness guarantees to every scraped application time series.

## 10. SQL query for a defined cohort

Suppose an analytics snapshot table `recovery_attempt_snapshot` has one row per key:

~~~text
(snapshot_id, metric_definition, tenant_ref, attempt_ref)
~~~

Fields used in the example:

| Field | Meaning |
|---|---|
| `started_at` | Server start timestamp |
| `measurement_deadline_at` | Measurement deadline determined by contract |
| `outcome_bucket` | A terminal outcome, `PENDING`, or `UNKNOWN` at snapshot |
| `success_by_deadline` | Evidence of on-time success; may be undetermined |
| `flow` | Recovery type per taxonomy |
| `snapshot_id` | Immutable data snapshot used for reporting |
| `metric_definition` | Metric definition version |

Crucially, the snapshot must be built from the complete list of started attempts, then joined with outcome data. If built solely from terminal events, pending attempts and attempts with lost events have no rows to count.

The measurement deadline must be determined by a versioned rule, not by taking an expiration time altered after an incident to rewrite historical targets.

The following query uses PostgreSQL syntax and assumes the table enforces valid outcome values:

~~~sql
WITH cohort AS (
    SELECT outcome_bucket, success_by_deadline
    FROM recovery_attempt_snapshot
    WHERE snapshot_id = :snapshot_id
      AND metric_definition = :metric_definition
      AND started_at >= :cohort_start
      AND started_at < :cohort_end
      AND measurement_deadline_at <= :observation_horizon
),
counts AS (
    SELECT
        COUNT(*) AS n_started,
        COUNT(*) FILTER (
            WHERE outcome_bucket = 'SUCCEEDED'
        ) AS n_success,
        COUNT(*) FILTER (
            WHERE outcome_bucket IN (
                'FAILED_TECHNICAL',
                'FAILED_VERIFICATION',
                'DENIED_POLICY',
                'EXPIRED',
                'CANCELLED',
                'FAILED_OTHER'
            )
        ) AS n_non_success,
        COUNT(*) FILTER (
            WHERE outcome_bucket = 'FAILED_TECHNICAL'
        ) AS n_technical,
        COUNT(*) FILTER (
            WHERE outcome_bucket = 'PENDING'
        ) AS n_pending,
        COUNT(*) FILTER (
            WHERE outcome_bucket = 'UNKNOWN'
        ) AS n_unknown,
        COUNT(*) FILTER (
            WHERE success_by_deadline IS TRUE
        ) AS n_success_by_deadline
    FROM cohort
)
SELECT
    n_started,
    n_success,
    n_non_success,
    n_pending,
    n_unknown,
    ROUND(
        100.0 * n_non_success
        / NULLIF(n_success + n_non_success, 0),
        2
    ) AS resolved_failure_pct,
    ROUND(
        100.0 * (n_success + n_non_success)
        / NULLIF(n_started, 0),
        2
    ) AS resolution_coverage_pct,
    ROUND(
        100.0 * n_technical
        / NULLIF(n_success + n_non_success, 0),
        2
    ) AS technical_share_of_resolved_pct,
    ROUND(
        100.0 * (n_started - n_success_by_deadline)
        / NULLIF(n_started, 0),
        2
    ) AS no_confirmed_success_by_deadline_pct
FROM counts;
~~~

Points to keep in mind when using this:

1. `observation_horizon` is the measurement cutoff under consideration; the snapshot must be captured afterward per published data latency rules.
2. Attempts that have not yet reached their deadline are filtered out. To report the whole cohort, wait long enough or present the immature portion separately.
3. `NULLIF` keeps a zero denominator as `NULL`. The UI should display N/A.
4. Outcomes in the snapshot reflect the terminal outcome known at snapshot time. An attempt may succeed late and still have `success_by_deadline = false`.
5. The numerator “no confirmed success by deadline” includes attempts lacking sufficient evidence, as defined in Section 6.
6. If filtering by tenant or flow, apply the same filter across the entire cohort before computing numerators and denominators.

This is an example query, not a description of an existing application table. Do not run SQL against production simply because the example uses familiar field names.

### 10.1. Reconcile counts before reading ratios

With the taxonomy above, verify:

~~~text
n_started
  = n_success + n_non_success + n_pending + n_unknown
~~~

If they do not match, there may be an unmapped new outcome, a row-multiplying join, or incomplete snapshot data.

If an attempt has multiple provider operations, aggregate operations before joining to the attempt fact. A direct one-to-many join can count a failed attempt multiple times even after upstream event deduplication.

## 11. Counters and PromQL for near-real-time observation

### 11.1. A terminal metric with a bounded label set

An illustrative counter can be defined as:

~~~text
recovery_attempt_completed_total{
  flow="password_reset",
  result="success",
  failure_class="none"
}
~~~

Conventions:

- Increment only when a terminal outcome is recorded.
- `result` is only `success` or `non_success`.
- `failure_class` comes from `{none, technical, verification, policy, expired, cancelled, other}`.
- `success` always pairs with `failure_class=none`.
- Each attempt contributes at most once to this metric in the measurement model, subject to the delivery/counter limitations already explained.

The `_total` suffix denotes a counter. [Prometheus: Instrumentation](https://prometheus.io/docs/practices/instrumentation/) recommends tracking both failures and corresponding attempts to calculate ratios, while staying consistent on when increments occur.

Do not use labels like account ID, email, phone number, attempt ID, token ID, session ID, or IP. Hashing IDs still produces high cardinality and remains linkable data. [Prometheus: Metric and label naming](https://prometheus.io/docs/practices/naming/) warns that every label combination creates a new time series and advises against unbounded dimensions like user IDs or emails.

`flow` and `failure_class` also require bounded enums. Do not put full exception messages or continuously incrementing policy revisions into cumulative counter labels.

### 11.2. 15-minute terminal non-success rate

~~~promql
sum by (flow) (
  increase(
    recovery_attempt_completed_total{result="non_success"}[15m]
  )
)
/
sum by (flow) (
  increase(recovery_attempt_completed_total[15m])
)
~~~

The result is in the 0–1 range; format as a percentage in the dashboard or multiply by 100 as needed.

This is a **completion-time window**, not a start-time cohort. It also does not show pending attempts or attempts that never reached attempt creation.

Applying `increase` per time series before summing handles counter resets per instance. Do not take raw differences of summed counters to infer counts across restarts.

`increase` uses scraped samples and extrapolates across the interval, so it can return fractional values. These results suit monitoring; they do not replace reconciled counts in cohort reports.

### 11.3. Isolating technical failures

~~~promql
sum by (flow) (
  increase(
    recovery_attempt_completed_total{
      result="non_success",
      failure_class="technical"
    }[15m]
  )
)
/
sum by (flow) (
  increase(recovery_attempt_completed_total[15m])
)
~~~

This is the technical failure share among finished attempts. If attack traffic drives a surge in policy denials, the denominator grows too and can mask the technical failure share.

Therefore, also read absolute error counts, volume, per-flow rates, and SLIs for specific technical operations. Do not assume this metric directly measures reliability for legitimate users.

### 11.4. No traffic differs from no telemetry

When the denominator is 0, the rate is undefined. When scrapes fail or collectors break, missing time series do not mean the system is error-free.

Track heartbeats, scrape health, and pipeline freshness. You can initialize bounded series at 0 for consistent dashboard rendering, but you must still verify that data sources are alive.

Avoid blanket use of `or vector(0)` or forcing denominators to 1. Those patterns turn missing data into a misleading “0% failure” line.

## 12. Reading funnels to locate failure points

An illustrative funnel:

~~~mermaid
flowchart LR
    A[Attempt started] --> B[Challenge available]
    B --> C[Evidence accepted]
    C --> D[Credential change committed]
    D --> E[Post-recovery security conditions met]
    E --> F[Attempt succeeded]
    A --> G[Terminal non-success]
    B --> G
    C --> G
    D --> G
    E --> G
~~~

Not every flow passes through these exact steps. For instance, a recovery code flow might not require sending a challenge via a provider. Funnels must support explicit branches or be split by flow; do not treat an inapplicable step as a failure.

Distinguish among:

| Metric | Question |
|---|---|
| Request error rate | Did the endpoint or dependency process requests per protocol? |
| Delivery failure rate | Did notification operations meet defined delivery criteria? |
| Verification rejection rate | How many evidence submissions were rejected? |
| Attempt failure rate | What terminal outcomes did recovery attempts reach? |
| Journey non-completion | Which user journeys remained incomplete within what time limit? |

For example, a user entering the wrong code three times before succeeding produces three verifier rejections yet one successful attempt. An email rejected by a provider and successfully resent may produce one failed operation without an attempt failure.

Provider accepted, provider delivered, user opened notification, and evidence verified are distinct milestones. Do not substitute one for another just to make the funnel look taller.

A step conversion rate should count unique attempts within the same cohort that reached two consecutive steps within an appropriate observation window. Counting raw events with retries skews the funnel.

## 13. Interpreting fluctuations: start with testable hypotheses

### 13.1. Provider outage

Observable signs:

- Notification operation failures increase.
- Pending attempts and pending age increase.
- Challenge resends increase.
- After some time, `EXPIRED` or `FAILED_TECHNICAL` increases.

The attempt failure rate may react more slowly than the initial outage. Waiting only for terminal rates to breach thresholds detects issues late. Also watch dependency errors and backlogs.

The right response is to identify affected providers, regions, and message types, and consider policy-approved fallbacks. Never switch to a weaker channel merely to protect a metric.

### 13.2. Anti-abuse blocking many requests

If policy denials rise while technical errors stay steady, the cause may be an attack campaign. It could also be a newly deployed rule causing false positives.

Cross-check threat signals, policy changes, support patterns, and authorized investigative data. You cannot conclude “a higher denial rate means the system is safer” from the metric alone.

A denominator inflated by bots can also make the technical error ratio appear lower. Keep absolute volumes by outcome class so ratios do not mislead you.

### 13.3. Legitimate users struggling at verification

A UX change, keyboard bug, localization issue, accessibility barrier, or delayed provider delivery can increase verification rejections.

To evaluate false blocks, you need independent evidence from verified legitimate cases. Support samples only contain users who contacted support and can be biased.

Do not attribute every `FAILED_VERIFICATION` to “user error.” The outcome describes the verification result; the root cause requires further analysis.

### 13.4. Failure rate drops unexpectedly after deployment

Do not assume this is an improvement. Possibilities include:

- Terminal events stopped being emitted.
- The mapper drops a new outcome.
- Errors shifted into `PENDING` and have not yet expired.
- The population shifted toward an easier flow.
- Client-side instrumentation was turned off.
- Security controls were bypassed.

Cross-check start volume, terminal coverage, overdue pending counts, schema errors, and post-recovery security quality. A clean chart does not substitute for checking success conditions.

## 14. Fair segmentation and comparisons

Useful analysis dimensions typically include recovery type, delivery channel, provider group, region, app version by release wave, initial risk tier, and aggregate client type.

Not every dimension belongs in Prometheus. Granular or multi-tenant analyses should run in an access-controlled analytics warehouse, limiting bucket counts and protecting tiny segments per privacy needs.

### 14.1. Do not take a simple average of rates

Suppose:

| Group | Non-success | Resolved | Rate |
|---|---:|---:|---:|
| A | 10 | 100 | 10% |
| B | 180 | 900 | 20% |

The correct overall rate is:

~~~text
(10 + 180) / (100 + 900) = 19%
~~~

Averaging the two rates to get 15% does not represent the failure probability of an attempt across the whole set above.

A per-tenant average can be a different metric if the organization intentionally wants each tenant weighted equally. In that case, give it a distinct name and purpose, and do not call it the overall attempt rate.

### 14.2. Traffic mix can reverse conclusions

Suppose low-risk and high-risk groups have these rates:

| Period | Low risk | High risk | Overall |
|---|---|---|---|
| Before | 9/900 = 1% | 20/100 = 20% | 29/1,000 = 2.9% |
| After | 0/100 = 0% | 90/900 = 10% | 90/1,000 = 9% |

Both groups improved, yet the overall rate rose because traffic shifted heavily toward the high-risk group. Inspect cohort composition and per-segment rates before concluding a deployment degraded the system.

If using a fixed-weight standardized rate, publish the weights and retain the actual rate alongside it. Never choose weights after seeing the results.

### 14.3. Small sample sizes and causality

One failure out of two attempts is 50%, which lacks the stability of 500 failures out of 1,000 attempts. Always show counts and observation windows; when estimating uncertainty, use statistical methods suited to the unit and data dependencies.

Multiple attempts by the same user or same bot campaign are not necessarily independent observations. Do not mechanically apply binomial confidence intervals and treat them as definitive proof.

Before/after deployment comparisons are also affected by providers, cohort history, traffic mix, and policy. Temporal correlation helps form hypotheses; it does not prove causality by itself.

## 15. Set targets and alerts by purpose

There is no standard failure rate threshold for every recovery system. Automated password resets and total-authenticator-loss workflows can differ substantially in risk, duration, and verification depth.

Separate at least three usage tracks:

1. **Technical reliability:** are commits, dependencies, queues, and security enforcement working as designed?
2. **Completion capability:** are user cohorts achieving recovery goals within the time limit?
3. **Security effectiveness:** is the system blocking abuse, limiting false blocks, and reducing unauthorized grants?

An attempt rightly denied by policy may miss an experience target while still being the correct result of a security operation. Do not force one ratio to represent both technical reliability and legitimate owner recovery capability.

### 15.1. Alerts need sufficient volume and data quality

An illustrative rule might require the technical error rate to stay elevated across multiple windows with sufficient attempt volume. Thresholds, hold times, and sample minimums must rely on baselines, impact, and actual traffic.

Alongside rate alerts, alert on:

- Significant increases in absolute error counts.
- Overdue pending counts or rising pending age.
- Drops in coverage and data freshness.
- A critical flow stopping start or terminal events.
- Unclassified new schemas.
- Signs of successful recovery by unauthorized actors.

Do not silence missing-telemetry alerts simply because denominator volume is too low to compute a business rate.

### 15.2. Error budgets only make sense under the same definition

If an SLO uses a defined population of technical operations with a good-ratio target `G`, then:

~~~text
Allowed bad ratio = 1 - G
Burn rate = observed bad ratio / (1 - G)
~~~

In a hypothetical example where `G = 99.5%` and the current bad ratio is 1%, the burn rate is 2. This only illustrates the formula; it is not a recommendation to set recovery SLOs at 99.5%.

Do not include all policy denials in a technical-error error budget if the SLI contract defines them as valid outcomes. Likewise, do not exclude user-impacting errors after an incident occurs just to protect the budget.

A short burn-rate window must be read alongside long windows and volume. It does not directly equal hours remaining until budget exhaustion if traffic rates and error mixes change.

## 16. Protect data and preserve explainability

Recovery metrics can become a leakage channel for account existence, MFA status, or individual recovery mechanisms.

Follow these design principles:

- Protect metric endpoints, dashboards, and event stores with appropriate access controls.
- Separate aggregated operational data from investigative data linkable to accounts.
- Retain only fields necessary for measurement and reconciliation.
- Do not expose rates or counts for an arbitrary caller-specified account.
- For small-group analysis, consider query limits and presentation rules to prevent re-identifying individuals.
- Define retention periods, data owners, and metric definition changelogs.

Do not add account IDs to metric labels for debugging convenience and assume an internal dashboard is always safe. Metrics are frequently copied, retained long-term, and accessed by many systems.

On the other hand, stripping all identifiers upfront can break deduplication and reconciliation. Keep stable references in a restricted data layer, then export aggregated rollups without those identifiers.

Random or pseudonymized identifiers still require linkage controls. They do not automatically make the entire dataset anonymous.

## 17. Illustrative scenarios for interpreting measurements correctly

### Scenario A: one request with three retries

Three HTTP retries are mapped by the server to the same attempt via idempotency. The attempt succeeds.

Outcome: one succeeded attempt; request count may exceed one. Do not increment the attempt denominator for each retry.

### Scenario B: resending OTP invalidates the old code

The user enters the old code and is rejected, then enters the new code on time and completes.

Outcome: one verifier rejection and one succeeded attempt. Invalidating the old code is expected behavior if the policy is designed that way.

### Scenario C: credential committed but mandatory security step not yet met

If attempt closure criteria require session protection mechanisms to be in effect, updating the credential alone is insufficient to emit a success event.

Outcome: the attempt is not counted as succeeded until the condition is met or it ends via a defined failure branch. Track incomplete states and handle them safely.

### Scenario D: two identical callbacks

A provider resends the same callback. The consumer receives it twice, but only one valid transition commits.

Outcome: one canonical outcome. A separate duplicate-callback counter can be incremented to monitor delivery health.

### Scenario E: completion outside the measurement deadline

The attempt meets success criteria at minute 45, whereas the completion target is 30 minutes.

Outcome: eventual successful outcome, but not on-time success. The two reports do not conflict because they answer two different questions.

### Scenario F: missing terminal event

The data warehouse knows an attempt started but lacks reliable data to determine the outcome.

Outcome: `UNKNOWN` or `PENDING` depending on known source state, accompanied by reconciliation. Do not invent a technical failure.

### Scenario G: rightly blocked by policy, user needs assistance

An attempt is denied for lacking required evidence. The user later succeeds via an authorized support path in a separate attempt.

Outcome: the first attempt failed; the second has its own outcome. The journey may succeed if linking and completion definitions are satisfied. Do not rewrite the first attempt as a success to improve numbers.

### Scenario H: recovery succeeds, then account takeover is discovered

The workflow initially passed every system check, but later investigation confirms the actor was an attacker.

Outcome: preserve workflow history and attach versioned security findings. Track confirmed unauthorized recoveries with a separate detection window and cohort. Do not assume every dashboard success means “safe recovery for the rightful owner.”

## 18. Key takeaways when applying the metric

A usable metric definition record can be summarized concisely as:

~~~text
Metric: Recovery terminal non-success rate
Definition: recovery-attempt-outcome-v1
Unit: one server-managed recovery attempt
Population: declared flow and cohort; explicit exclusions
Numerator: known terminal non-success outcomes
Denominator: known terminal outcomes
Time basis: attempt start cohort at a named snapshot
Companion measures: resolution coverage, pending, unknown, counts
Deadline measure: reported separately
Security context: breakdown by policy outcome and assurance requirements
Source: committed state transitions with reconciled projection
~~~

Before interpreting a fluctuation, verify whether you are counting requests or attempts, which attempts enter the denominator, how many are pending or unknown, whether cohorts have completed their observation window, and whether outcome definitions changed.

A useful failure rate leads to concrete action: fixing dependencies, reducing latency, improving verification steps, tuning false-positive rules, or closing data gaps. Every improvement must preserve single-use token guarantees, identity verification, anti-abuse defenses, and session controls in the recovery flow.
