# Recovery abandonment rate

## 1. What question does this metric answer?

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, the recovery abandonment rate helps surface access-recovery journeys that users do not continue under a chosen measurement definition. Journeys may involve a forgotten password, lost MFA factor, lost passkey, or lost authenticator device; their timelines and proof requirements differ.

An increasing rate may relate to slow SMS delivery, confusing screens, broken cross-device handoffs, unsuitable proof requirements, or overly long support queues. It can also rise because bots generate many requests, instrumentation loses events, or cohorts have not had enough time to finish.

Therefore, “100% minus the success rate” does not always mean the rate at which users voluntarily gave up. You must define the counting unit, denominator, time horizon, distinguished states, and inference certainty.

This lesson builds an illustrative measurement contract. Event names, schemas, queries, and parameters are examples for applying to a concrete system; they do not assert that a project already has those components.

### 1.1. Abandonment is a measurement conclusion, not a known intent

When no further activity appears, we do not know whether the user lost interest, never received the code, recovered through another path, or switched to a device not linked to the same journey.

Use a name like `inferred_abandoned` for cases inferred from inactivity and an observation window. Only an explicit cancel event shows an active cancellation, and even a cancel does not by itself explain motivation.

This metric should not directly drive token revocation, account locking, or evidence deletion. Security lifecycles must follow their own policies; an analytics classification is not an authorization or revocation decision.

## 2. Choose the unit: request, journey, or user

| Unit | When is it useful? | Common pitfalls |
| --- | --- | --- |
| HTTP request | Measuring load, API errors, anti-abuse | Retries and resends look like multiple users |
| Recovery request | Tracking a specific business entity | One user can create multiple requests |
| Recovery journey | Tracking a process via linking rules | Flawed linking over-merges or over-splits |
| Account or user | Evaluating subject-level experience | Hard to identify safely before verification; mixed intents |
| Step attempt | Measuring a code entry or UI action | Cannot directly serve as journey denominator |

A journey may contain multiple resends and retries. A new business request may belong to the same journey or a new journey, depending on the contract. Document the rule clearly; do not change the rule whenever a dashboard looks bad.

### 2.1. The start boundary must be a meaningful event

“Forgot password page opened,” “caller submitted an identifier,” and “server created an eligible recovery request” are three different denominators.

If you pick page views, you may count users merely reading instructions. If you pick only verified proofs, you skip all pre-proof friction and systematically make the rate look better.

An illustrative option is for the server to emit `journey_started` when accepting an initiation operation per the contract, with a journey reference that carries no access privileges. If the public endpoint hides account existence, the internal pipeline must still maintain appropriate data boundaries and viewing permissions.

Do not emit events containing `account_exists=true` in public analytics payloads or return it to the browser for easier segmentation.

### 2.2. Retries, resends, and device switching

Technical retries should preserve operation/journey identity when the contract allows. Resends do not automatically increment journey counts. Returning with a still-valid token can resume the existing journey per server records.

Cross-device linking must use a safe reference or server-verified context, not a raw recovery token as an analytics ID. Link previews and email scanners can open URLs without a user actually continuing.

If data cannot be linked reliably, record the observability gap or report at request level. Do not auto-merge simply by shared IP, hashed email address, or an ambiguous device fingerprint.

## 3. Write the metric contract before computing

A metric contract must answer the following questions.

| Component | Example content to define |
| --- | --- |
| Unit | One recovery journey per linking-rule version |
| Cohort entry | Journey starting in interval `[t0, t1)` |
| Population | Journeys admitted to measurement, and exclusion rules |
| Completion | Which committed business condition counts as recovery finished |
| Observation horizon H | Fixed observation duration per flow/policy type |
| Inactivity rule W | Period without meaningful progress per definition |
| Data cutoff T | Data cutoff timestamp used to publish snapshot |
| Late-event allowance L | Buffer for late-arriving data before stable release |
| Outcome taxonomy | Completed, inferred abandoned, denied, failed, cancelled, waiting, unknown |
| Version | Measurement, policy, and event schema versions |
| Restatement | How figures update when late data arrives or errors are fixed |
| Privacy | Allowed fields, reader scope, and data retention lifecycle |

There is no universal H or W for every recovery. Self-service password flows and manual-review flows have different reasonable timelines.

Changing H, W, start boundary, or completion criteria changes the metric. Version it and annotate reports rather than letting it appear as a product improvement.

### 3.1. Completion must tie to actually restored access

HTTP 200 when sending a code is not completion. Provider `delivered` is also not completion. A frontend “success page viewed” event can be missed or reloaded multiple times.

A contract may define completion when required credential changes commit, proofs/grants are properly consumed, and mandatory session conditions are met. Another contract may measure “credential reset completed” and “access restored” separately.

Do not merge those two milestones without stating so. A user who successfully resets a password but gets stuck at MFA enrollment completed one step, yet has not achieved the journey’s access goal.

## 4. Classify outcomes to avoid blaming every failure on users

At the horizon of a measurement-eligible journey, apply a mutually exclusive outcome set per contract.

| Illustrative outcome | Meaning |
| --- | --- |
| `COMPLETED` | Completion criteria occurred within horizon |
| `INFERRED_ABANDONED` | Incomplete, no other terminal outcome, meets inactivity criteria with reliable observability |
| `POLICY_DENIED` | Journey ended via recorded policy decision |
| `TERMINAL_FAILED` | Journey ended due to technical/business terminal error per contract |
| `EXPLICIT_CANCELLED` | Explicit cancel action recorded per lifecycle |
| `WAITING_OR_ACTIVE` | Valid waiting state or progress near horizon; insufficient to infer abandonment |
| `UNKNOWN` | Missing data, conflict, or insufficient basis to classify |

This is an illustrative taxonomy. A system may subdivide outcomes further, provided total reconciliation holds and a journey is never counted in multiple buckets simultaneously.

### 4.1. Abandonment inference rules

In this example, at `deadline = started_at + H`, a journey belongs to `INFERRED_ABANDONED` only when:

1. No valid completion occurred within the horizon.
2. No confirmed denial, terminal failure, or explicit cancel occurred.
3. No mandatory wait state or pending system task recognized by the contract is active.
4. No meaningful progress occurred for at least W before the deadline.
5. Data meets published quality conditions to make the inference.

“Meaningful progress” must be defined. A page heartbeat, automatic resend, or worker retry should not by default refresh user activity.

If SMS failed to arrive due to a provider error and that wait/failure state is known, preserve the corresponding reason. If the error goes unobserved, some cases may be misinferred as abandoned; publish that limitation instead of calling it genuine user intent.

### 4.2. Terminal outcomes and conflicting events

If the same journey has both completed and cancelled events in an invalid order, do not blindly pick whichever event arrived last in the warehouse. Use authoritative source state/version and lifecycle rules.

A single rejected transition is not a final `POLICY_DENIED` if the user later completes validly within the horizon. One wrong OTP entry is also not `TERMINAL_FAILED` if retries remain.

Unresolvable conflicts should go to `UNKNOWN` for investigation. Do not place them into whichever bucket makes the rate look better.

## 5. Cohort maturity, right censoring, and wait times

A newly started journey may not have had time to finish yet. If you count it as abandoned as soon as a report runs, new cohorts will look worse than older ones.

In statistics, right censoring describes when observation ends before a subsequent event’s time is known. This lesson applies that concept to avoid treating “not observed long enough” as “never completed.” [NIST/SEMATECH e-Handbook — Censoring](https://www.itl.nist.gov/div898/handbook/apr/section1/apr131.htm).

### 5.1. A fixed maturity rule

For each journey j:

```text
deadline(j) = started_at(j) + H(j)

mature_at(j) = deadline(j) + L(j)

A journey is mature enough for a stable snapshot when:
    mature_at(j) <= data_cutoff
```

H and L must be chosen per contract/version. Maturity only states that the observation window and expected ingestion buffer have elapsed; it does not prove the pipeline lost no data.

For immature journeys, mark them as lacking sufficient measurement time. Do not mix them into the stable rate’s denominator and attribute missing completions to abandonment.

### 5.2. Security and support waits are not inactivity

An anti-fraud hold or manual review wait may exceed the self-service flow’s H. You need an appropriate horizon or a separate waiting outcome, clearly reported.

Do not strip mandatory waits from telemetry just to make dashboards look prettier. Likewise, do not automatically pause the clock whenever the system waits if the metric is defined in wall-clock time experienced by users.

You can measure wall-clock time and actionable time separately. If using the second clock, state which states are excluded, the state source, and how you prevent the system from labeling every failure as “waiting.”

### 5.3. Inferred abandoned and then returned

If a user returns and completes before the deadline, the snapshot’s terminal outcome at horizon must reflect contract completion rather than keeping a temporary inactivity label.

If completed after H, report long-horizon completion or a different horizon. It does not alter the fact of “not completed within H,” yet shows that `INFERRED_ABANDONED` at H does not mean permanent user departure.

Do not lock business journeys solely to preserve an analytics label. Keep real workflows and measurement snapshots as separate layers.

### 5.4. Advanced time-to-event analysis

Time-to-event methods can be used when observation times are uneven, provided target events and censoring assumptions are properly defined.

If completion, policy denial, and terminal failure are competing outcomes, do not automatically treat all other outcomes as independent censoring and interpret `1 - survival` as abandonment probability. Inactivity-inferred abandonment also faces event-time assignment issues.

Statistical methods cannot repair an ambiguous taxonomy or systematic missing data. Start with stable cohorts, clear outcomes, and solid telemetry quality before adopting complex models.

## 6. Checkable formulas and examples

Let:

```text
D = number of mature journeys in the published cohort and population
A = number of journeys in INFERRED_ABANDONED at horizon

abandonment_rate = A / D, when D > 0

If D = 0:
    the result is undefined / no eligible data;
    do not assign 0%.
```

An illustrative cohort of 1,000 mature journeys:

| Outcome | Journeys |
| --- | ---: |
| `COMPLETED` | 620 |
| `INFERRED_ABANDONED` | 180 |
| `POLICY_DENIED` | 70 |
| `TERMINAL_FAILED` | 40 |
| `EXPLICIT_CANCELLED` | 30 |
| `WAITING_OR_ACTIVE` | 40 |
| `UNKNOWN` | 20 |
| Total | 1,000 |

Results:

```text
Inferred abandonment per contract: 180 / 1000 = 18%
Not completed at horizon:          380 / 1000 = 38%
Unknown:                            20 / 1000 = 2%
Waiting or active:                  40 / 1000 = 4%
```

38% is not the same metric as 18%. It includes policy denials, terminal failures, explicit cancellations, waiting, and unknown.

If you want to compute “user exit” including explicit cancellations, define a separate name and formula; in the example, `(180 + 30) / 1000 = 21%`. Do not silently alter the definition of abandonment.

### 6.1. Do not exclude unknown without reporting it

If computed over journeys with known outcomes, the denominator is `1000 - 20 = 980`, giving `180 / 980 ≈ 18.37%`. That is a different ratio; you must state the population and the excluded share.

If only the 20 `UNKNOWN` cases could be reclassified while other outcomes are accurately determined at horizon, the A/D rate in the example lies between 18% and 20% depending on those 20 cases. This range is a bound under the hypothetical taxonomy, not a statistical confidence interval.

If telemetry is also dropping started journeys or completions outside `UNKNOWN`, that bound no longer holds. Check coverage instead of using math to hide missing data.

## 7. Step-level funnels and full-journey abandonment

An illustrative funnel for a forgotten-password flow:

```text
Journey started
  -> Challenge ready
  -> User reached proof step
  -> Proof verified
  -> Credential change committed
  -> Access restored per contract
```

Lost MFA/passkey flows may pass through different proofs and new enrollments. Do not force every path into one identical required sequence and treat unused branches as drop-off.

Google Analytics distinguishes open funnels that allow entry at multiple steps from closed funnels starting at the first step. That distinction illustrates why funnel entry points must be explicit when comparing figures. [Google Analytics Help — Open and closed funnels](https://support.google.com/analytics/answer/13012015?hl=en).

### 7.1. Drop-off at one step is not automatically user abandonment

At a given step, users who do not proceed to the next step may have chosen another branch, been blocked, be waiting, or completed via a support path.

A step drop-off rate needs a denominator of eligible journeys that entered that step and rules for valid next steps. It does not share the full-journey denominator.

If a funnel branches, summing counts across all branches can double-count journeys. Use journey sets or clearly identified transitions rather than summing endpoint counters directly.

### 7.2. Do not treat page views as proof

Email scanners can open links. A browser can log page viewed while the request fails before the backend creates a challenge. A success screen can be reloaded multiple times.

Those events are helpful for UX when interpreted properly, but completion and privilege-granting milestones should come from committed server data. Avoid emitting marketing/analytics events as canonical sources for security decisions.

## 8. Event contracts for accurate journey measurement

An illustrative internal analytics envelope:

```json
{
  "eventId": "evt-test-001",
  "journeyRef": "journey-test-001",
  "eventType": "recovery_proof_verified",
  "occurredAt": "2026-11-24T00:00:00Z",
  "ingestedAt": "2026-11-24T00:00:02Z",
  "journeyType": "password_recovery",
  "measurementVersion": "abandonment-test-v1",
  "policyVersion": "recovery-policy-test-v1",
  "aggregateVersion": 4,
  "source": "recovery-service"
}
```

This is synthetic example data. Do not include email addresses, phone numbers, raw tokens, OTPs, TOTP seeds, session cookies, or identity photos in the envelope to compute rates.

`journeyRef` must not carry recovery authorization. Even as a pseudonymous reference, it remains linkable to a user inside the system and requires appropriate access scopes and retention.

### 8.1. Events and authoritative sources

| Illustrative event | Source required to confirm | Role in measurement |
| --- | --- | --- |
| `journey_started` | Server accepting start per contract | Cohort and denominator |
| `recovery_step_reached` | UI/server depending on step, source explicit | Funnel diagnostics |
| `recovery_wait_entered/exited` | Trusted state machine or job | Distinguish waiting from inactivity |
| `recovery_proof_rejected` | Validator | Diagnose bad attempts; not terminal by default |
| `recovery_proof_verified` | Validator/authoritative transaction | Proof milestone; not complete by default |
| `recovery_completed` | Source committing required effects | Completion per contract |
| `recovery_cancelled` | Valid transition from cancel action | Explicit cancel |
| `recovery_terminal_failed` | Terminal state source | Separate technical/business failure |
| `recovery_policy_denied` | Terminal policy decision | Separate denied from abandonment |
| `measurement_quality_flag` | Data reconciliation pipeline | Unknown and observability limits |

Never let the client self-report `recovery_completed` and use that event as the sole source for outcome. A `verified=true` payload is likewise not proof of actual verification.

### 8.2. Event time, ingest time, and late-arriving data

Cohorts typically rely on business start time; in-horizon outcomes rely on trusted event time. Ingest time shows when the pipeline observed the data.

If a completion occurred before the deadline but reached the warehouse after snapshot publication, restatement may be needed. Store snapshot version, cutoff, and source revision so readers know figures were updated.

If completion actually occurred after the deadline, that is an outcome at a longer horizon, not late ingestion of an in-horizon completion. These two cases require separate tests.

Never unconditionally trust client timestamps. Clock skew, offline events, and invalid data require reconciliation rules or quality flags.

### 8.3. Duplicates and event ordering

Deduplicate events by defined identity and scope. The same completion redelivered by a broker must not increment the completion numerator or journey count.

Out-of-order events must be reconstructed using trusted versions/lifecycles. Sorting solely by warehouse ingest time lets a stale callback roll a journey state “backward.”

You must also handle same event ID with different payloads, multiple event IDs for the same transition, and replayed starts. Do not assume unique event IDs alone guarantee exactly one journey record.

## 9. Cohort calculation with reconcilable snapshots

One organization pattern is creating one measurement row per journey per snapshot, unique on `(snapshot_id, journey_ref)`.

Illustrative fields:

```text
snapshot_id
journey_ref
journey_type
started_at
deadline_at
mature_at
measurement_version
policy_version
population_version
outcome
quality_reason
source_revision
```

Outcomes are pre-classified per contract, rather than having the final query treat every row missing `completed` as abandonment.

### 9.1. Illustrative aggregation query

SQL example using PostgreSQL aggregation syntax:

```sql
SELECT
    journey_type,
    measurement_version,
    policy_version,
    population_version,
    COUNT(*) AS mature_journeys,
    COUNT(*) FILTER (
        WHERE outcome = 'INFERRED_ABANDONED'
    ) AS inferred_abandoned,
    COUNT(*) FILTER (
        WHERE outcome = 'UNKNOWN'
    ) AS unknown_journeys,
    100.0 * COUNT(*) FILTER (
        WHERE outcome = 'INFERRED_ABANDONED'
    ) / NULLIF(COUNT(*), 0) AS inferred_abandonment_percent
FROM recovery_journey_measurements
WHERE snapshot_id = :snapshot_id
  AND started_at >= :cohort_start
  AND started_at < :cohort_end
  AND mature_at <= :data_cutoff
GROUP BY
    journey_type,
    measurement_version,
    policy_version,
    population_version;
```

The query assumes the table holds one valid outcome per journey and snapshot. If an upstream join duplicates rows, `COUNT(*)` will be wrong; uniqueness and reconciliation checks are contract requirements.

A group with zero rows will not appear automatically as 0%. Dashboards can fill empty groups but must preserve an insufficient-data state rather than fabricating a success rate.

### 9.2. Why dividing same-hour counters easily goes wrong

```text
completed recorded in hour 10
------------------------------
started recorded in hour 10
```

The numerator may include journeys started at hour 8; the denominator includes journeys that will complete after hour 10. The ratio can exceed 100% or swing wildly even while cohort behavior stays constant.

Those counters are useful for throughput or operations, not for cohort conversion/abandonment rates. Outcomes must be joined back to the exact starting journey set.

### 9.3. Snapshots and restatement

When correcting late data, do not add new snapshots on top of old figures. Each snapshot must replace or be selected by explicit revision.

Do not merely emit an “abandoned incremented by one” counter if the label can be retracted before the snapshot stabilizes. Counters cannot directly express reducing classified cases after restatement; you need a snapshot table or appropriate reconciliation mechanism.

Historical reports should indicate which revision they use. If last week’s numbers changed because telemetry was backfilled, label it as a data correction, not a sudden user improvement.

## 10. Java example: computing the rate from a valid partition

The snippet below illustrates Java 17+ for the final calculation after journeys have been classified. It does not determine H/W, join events, or infer user intent.

```java
import java.util.Map;
import java.util.Objects;
import java.util.OptionalDouble;

public final class RecoveryAbandonmentMetric {
    public enum Outcome {
        COMPLETED,
        INFERRED_ABANDONED,
        POLICY_DENIED,
        TERMINAL_FAILED,
        EXPLICIT_CANCELLED,
        WAITING_OR_ACTIVE,
        UNKNOWN
    }

    private RecoveryAbandonmentMetric() {}

    public static OptionalDouble ratio(Map<Outcome, Long> counts) {
        Objects.requireNonNull(counts, "counts");
        long total = 0;

        for (Outcome outcome : Outcome.values()) {
            Long count = counts.get(outcome);
            if (count == null || count < 0) {
                throw new IllegalArgumentException(
                        "Every outcome must have a non-negative count");
            }
            total = Math.addExact(total, count);
        }

        if (total == 0) {
            return OptionalDouble.empty();
        }

        long abandoned = counts.get(Outcome.INFERRED_ABANDONED);
        return OptionalDouble.of(abandoned / (double) total);
    }
}
```

Example input:

```java
Map<RecoveryAbandonmentMetric.Outcome, Long> counts = Map.of(
    RecoveryAbandonmentMetric.Outcome.COMPLETED, 620L,
    RecoveryAbandonmentMetric.Outcome.INFERRED_ABANDONED, 180L,
    RecoveryAbandonmentMetric.Outcome.POLICY_DENIED, 70L,
    RecoveryAbandonmentMetric.Outcome.TERMINAL_FAILED, 40L,
    RecoveryAbandonmentMetric.Outcome.EXPLICIT_CANCELLED, 30L,
    RecoveryAbandonmentMetric.Outcome.WAITING_OR_ACTIVE, 40L,
    RecoveryAbandonmentMetric.Outcome.UNKNOWN, 20L
);

double ratio = RecoveryAbandonmentMetric.ratio(counts).orElseThrow();
// ratio is approximately 0.18; the presentation layer can format it as 18%.
```

The function requires all outcomes rather than defaulting missing buckets to 0. This does not prove upstream data completeness, but prevents silently omitting a category from the denominator.

Meaningful test cases for the function include all-zero inputs returning empty, negative counts rejected, missing outcomes rejected, and a complete example returning the right ratio. Separate pipeline tests are needed to prove each journey is classified once and placed in the right cohort.

If operating on concurrently changing data, pass an immutable snapshot or consistent copy. Reading live counts sequentially does not guarantee a consistent point-in-time partition.

## 11. Segment to understand causes instead of looking only at totals

Useful dimensions may include recovery type, proof method, self-service/assisted path, policy version, device group, language, provider route, and accessibility cohorts collected appropriately.

Do not put every dimension into every chart. Each segment needs enough sample size, identical definitions, and identical maturity.

### 11.1. Overall rate rises even as every segment improves

Example of two versions with different journey mixes:

| Period | Fast group | Fast-group abandoned | Slow group | Slow-group abandoned | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Before | 800 | 80 = 10% | 200 | 80 = 40% | 160/1000 = 16% |
| After | 200 | 16 = 8% | 800 | 280 = 35% | 296/1000 = 29.6% |

Each group lowered its rate, yet the overall rate rose because the slow group’s share grew larger. This is an arithmetic illustration showing how mix shifts can make the aggregate conclusion differ from per-group conclusions.

Using fixed weights of 80% fast group and 20% slow group from the prior period:

```text
Standardized rate under old mix
= 0.8 × 8% + 0.2 × 35%
= 13.4%
```

13.4% is a standardization under a published weighting scheme; it does not replace the actual 29.6% rate and does not by itself prove causality from a product change. Report mix, sample counts, and standardization method whenever used.

### 11.2. Bot populations and unidentified users

A recovery flow may receive many automated requests or requests unrelated to any real account. You cannot know every journey is a legitimate user simply because it started or completed.

You can report an in-scope all-traffic view and a versioned automation-filtered view. Retain the excluded count and the undetermined portion.

Never define “legitimate user” as completed journeys and compute abandonment over that set. Likewise, never exclude all denied journeys and claim legitimate user experience was fully measured; false positives may sit inside the denied group.

### 11.3. Do not compare different policies as the same problem

Losing all factors or recovering a privileged account may require stronger proofs and longer waits. A higher abandonment rate does not automatically prove one team built worse UX.

Align on horizon, start boundary, outcomes, and assurance level. If they cannot be normalized cleanly, report separately and explain limitations rather than ranking with a single number.

## 12. Actionable dashboards and alerts

A minimal dashboard should display:

| Information group | Contents |
| --- | --- |
| Contract | Unit, cohort, H/W/L, population, and measurement version |
| Size | Mature journeys and immature journeys |
| Outcome mix | Completed, inferred abandonment, and separate outcomes |
| Quality | Unknown, event lag, start/completion coverage |
| Funnel | Drop-off points by branch and time to milestone |
| Segments | Stable groups with sufficient data |
| Operations | Provider latency, queue age, API errors, review backlog |
| Security | Policy denials, proof abuse, and appropriate guardrails |
| History | Incidents, rollouts, policy/measurement changes, and restatements |

Display cohort intervals with time zone. If ops views by `Asia/Saigon` while the pipeline cuts days in UTC, define exact start/end boundaries so you do not compare two days holding different journey sets.

### 12.1. Mature cohorts have natural latency

A rate needing a sufficiently long horizon is not an instant metric. Do not make it “real time” by marking every incomplete new journey as abandoned.

For rapid incident detection, track leading signals such as SMS/email submit latency, queue age, abnormal proof-step errors, frontend errors, and ingestion lag. Then confirm impact with matured cohorts.

Never present an early estimate as a final number without stating the model, uncertainty, and data conditions.

### 12.2. Monitoring and analytics warehouses serve different roles

Prometheus recommends avoiding high-cardinality labels such as user IDs or emails; every label combination creates an additional time series. [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/).

Do not use journey IDs, token fingerprints, recipients, or per-cohort timestamps as unbounded labels. Detailed per-journey data belongs in an analytics system with proper permissions and lifecycle rules.

You can export controlled-dimension aggregates/snapshots for monitoring along with cutoff time and freshness status. A gauge metric for the latest snapshot must update with the proper version rather than incrementing like a new event batch.

### 12.3. Alert thresholds and low volume

Going from 0/2 to 1/2 jumps the rate to 50%, yet only one journey changed. Always show the denominator and enforce low-volume handling rules.

Thresholds should rely on an appropriate baseline, sufficient observation time, and segment impact; do not adopt a generic 5% or 10% industry rule of thumb.

To conclude a change is statistically significant, apply methods appropriate to the randomization unit, within-subject correlation across journeys, and multiple segment comparisons. A single point ratio is insufficient for that conclusion.

## 13. Reducing abandonment while preserving safety conditions

Improvements typically worth evaluating include clearer instructions, removing unnecessary input steps, proper cross-device handoffs, wait-time notifications, accessibility support, and fixing delivery errors.

OWASP recommends consistent password-reset responses to reduce enumeration and protecting against excessive automated requests. When optimizing funnels, those controls must still be maintained. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Never drop proof checks, make tokens multi-use, or issue full sessions early just to raise completion. An attacker’s completed journey can also make a conversion metric look better.

### 13.1. Metric pairs and guardrails

| Experience goal | Companion metrics to watch |
| --- | --- |
| Reduce SMS/email wait | Delivery latency, duplicate sends, cost, and spam |
| Reduce code-entry friction | Proof failures, retry budgets, and rate-limit outcomes |
| Shorten MFA recovery | False accepts, unauthorized factor changes, and assurance level |
| Reduce user-submitted docs | Proof sufficiency, disputes, and supportability |
| Reduce manual reviews | False positives/negatives and decision quality |
| Increase cross-device completion | Binding, replay, session handoff, and privacy |
| Reduce accessibility abandonment | Completion, interaction errors, and equivalent verification controls |

Some fraud or account takeover labels only arrive after investigation and may be incomplete. Report lag, coverage, and confirmation rules; do not treat “no fraud reports yet” as proof of zero false accepts.

### 13.2. Experiments must keep the contract stable

When testing two UIs, keep start, completion, horizon, and outcome definitions fixed so they remain comparable. Record experiment assignment without secrets and without letting callers pick weaker policies.

Do not segment by a post-intervention outcome, such as comparing only users who passed proof. That can exclude the exact users hindered by a new UI before proof.

An improvement may lower abandonment via a more effective support path. In that case, report handoffs and full-journey completion rather than assuming users leaving self-service failed if they legitimately continued in another channel.

## 14. Measurement data test matrix

| ID | Scenario | Pass criteria |
| --- | --- | --- |
| RAR-01 | Denominator has zero journeys | Return no data/undefined; do not report 0% |
| RAR-02 | New cohort before H+L | Excluded from stable rate |
| RAR-03 | Resends and retries in same journey | Do not inflate denominator beyond contract |
| RAR-04 | Duplicate start/completion event | One journey, one logical milestone |
| RAR-05 | Completion within H but ingested late | Restated per event time and revision |
| RAR-06 | Completion after H | Not faked as within H; long-horizon view exists |
| RAR-07 | Valid manual/security wait | Not auto-inferred as abandonment |
| RAR-08 | One wrong code then success | Not mislabeled as terminal failure |
| RAR-09 | Terminal policy denial | Own outcome; not called user abandonment |
| RAR-10 | Insufficient or conflicting telemetry | Explicit `UNKNOWN` and quality reason |
| RAR-11 | Cross-device switch with safe link | Continues right journey per contract |
| RAR-12 | Link scanner opens email URL | Not treated as user proof/completion |
| RAR-13 | Conflicting completed and cancelled | Use authoritative state/version or mark `UNKNOWN` |
| RAR-14 | New snapshot replaces old figures | No double-counting across revisions |
| RAR-15 | Outcome partition | Category sum equals D; no multi-bucket journeys |
| RAR-16 | Journey mix shifts | Report mix and per-segment rates |
| RAR-17 | Automation filter changes version | Distinguish population shift from behavior gain |
| RAR-18 | Monitoring export | No labels or payloads with unnecessary secrets/PII |
| RAR-19 | Handoff to support then complete | Counted per published journey milestones and rules |
| RAR-20 | Measurement code changes H/W/completion | Version and comparability notes updated |

Tests should use event fixtures with both `occurredAt` and `ingestedAt`, multiple versions, and boundary timelines. Assert directly against expected journey outcomes, not just a chart snapshot.

Real production data is not needed to test cohort logic. Use synthetic data and isolated namespaces; testing is never a reason to copy tokens or user records into development environments.

## 15. Interpreting a report and deciding next steps

An illustrative report structure:

```text
METRIC: inferred recovery abandonment at horizon
UNIT: journey
COHORT: [cohort_start, cohort_end), timezone explicitly stated
DATA_CUTOFF: fixed snapshot cutoff
CONTRACT: measurement/population/policy versions
HORIZON: per journey type, frozen by contract
MATURE_STARTS: D
INFERRED_ABANDONED: A
RATE: A / D if D > 0
OTHER_OUTCOMES: complete partition, including unknown and waiting
QUALITY: ingestion lag, coverage and restatement status
SEGMENTS: sample counts and consistent definitions
GUARDRAILS: security and reliability observations with limitations
NEXT_ACTION: hypothesis, owner and evidence needed
```

Do not stamp PASS or jump to root causes from a query alone. A finding should connect signals to a testable hypothesis.

For example: “SMS route B shows rising pre-proof inactivity alongside rising queue age; insufficient data yet to separate provider failures from unclear user instructions.” The next step is cross-checking delivery and UX for that group.

An overreaching interpretation would be “users do not want MFA verification so we should drop the MFA step.” Observational metrics neither prove motivation nor authorize lowering assurance levels.

### 15.1. Prioritizing actions from results

If `UNKNOWN` rises, check the pipeline before concluding UX degraded. If `WAITING_OR_ACTIVE` rises alongside review backlogs, address operational capacity and wait messaging. If abandonment rises at an input step while delivery stays steady, examine instructions, interaction bugs, and proof method availability.

When `POLICY_DENIED` rises, it may be blocking an abuse campaign or generating false positives; separate evidence is needed to tell them apart. Do not treat every denial as a security win, nor every denial as a product bug.

After changes, compare mature cohorts under the same contract while maintaining guardrails. If the contract must change, publish a new series and its comparability boundaries.

## 16. Case-study exercises

**Exercise A — The 1-minus-success formula.** A cohort has 620 completed and 380 incomplete journeys, of which only 180 meet inactivity criteria. Build the remaining outcome table and explain why 38% is not equivalent to 18% inferred abandonment.

**Exercise B — Immature cohorts.** A manual-review flow requires a longer horizon than password reset. Design maturity and dashboard presentation so new cohorts are not prematurely marked abandoned while user wait times remain visible.

**Exercise C — Late-arriving events.** One completion occurred before the deadline yet was ingested after cutoff; another completion actually occurred after the deadline. Identify which snapshot needs restatement and which horizon view reflects each case.

**Exercise D — Retries inflating the denominator.** A user resends three times and switches from mobile to desktop. Lock down the unit and linking rules, and specify which data is permissible without sending recovery tokens into analytics.

**Exercise E — Aggregate worsens while segments improve.** Use the fast/slow group table to compute overall and fixed-weight standardized rates. State the limits of attributing causality from those two calculations.

**Exercise F — Optimizing the wrong thing.** A change raises completion by allowing an enrollment session to call sensitive APIs before proof finishes. Propose guardrails and evidence to detect when an experience metric improves by opening an improper authorization path.

A recovery abandonment rate is valuable when tied to a defined journey set and observation horizon, when system outcomes are separated from behavioral inference, and when it is read alongside quality, availability, and security data.
