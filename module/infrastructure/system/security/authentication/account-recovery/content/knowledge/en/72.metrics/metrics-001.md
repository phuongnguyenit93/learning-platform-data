# Recovery initiation rate — Measuring account recovery initiation frequency

## 1. What question does this metric answer?

The recovery initiation rate indicates how frequently the account recovery flow is started within a defined scope and time period.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, an initiation may relate to a forgotten password, a lost MFA factor, a lost passkey, or a lost authenticator device. Measuring the initial step helps identify changes in demand, sign-in UX bugs, the impact of a release, and pressure on the recovery service.

However, the word “rate” can refer to two different quantities:

- Frequency: how many initiations occur per unit of time.
- Proportion: how many elements in an eligible population initiate recovery.

If left undefined, two dashboards might both read “recovery initiation rate” while one counts requests per second and the other computes a percentage of users. Those two numbers cannot be compared directly.

An increase also does not prove account takeover. It could result from an email campaign, a UI change, a sign-in outage, bots, or double-counting in instrumentation. The goal of measurement is to produce an explainable signal, not to turn a plotted line into a conclusion about identity or access rights.

After this lesson, learners will be able to:

- Choose the right event that marks a single initiation.
- Distinguish between request, initiation, recovery transaction, account, and login journey.
- Define clear numerators, denominators, windows, and units.
- Handle retries, duplicate event deliveries, late-arriving data, and lost telemetry.
- Write operational queries and analytical queries with consistent scopes.
- Interpret fluctuations without weakening recovery controls just to improve the numbers.

The events, schemas, queries, and figures in this lesson are design examples for a hypothetical system. There is no default initiation rate threshold that fits every service.

## 2. Distinguish units that are often conflated

| Unit | Meaning in this lesson | Can there be a many-to-one / repeated relationship? |
|---|---|---|
| HTTP request | A single submission to an endpoint | One initiation may receive multiple requests due to retries |
| Recovery initiation | A new intent durably recorded by the server at the entry point | One user may initiate multiple times |
| Recovery transaction | A business processing record in subsequent steps | Not every initiation creates a transaction that can proceed |
| Grant or token | A scoped authorization for a recovery action | Counting tokens is not equivalent to counting initiations |
| Login journey | A sign-in journey defined by the product | May involve multiple attempts and multiple initiations |
| Account | An account object identified by the system | Not every initiation can be linked to an existing account |
| User | The actual human subject | Cannot be reliably inferred from an IP, cookie, or a single account ID |

### 2.1. An example of miscounting

A user clicks submit, the network times out, and the app automatically retries twice. Later, the user requests a code resend within the same recovery case.

Depending on the protocol, you might observe:

~~~text
3 requests for the initial creation operation
1 new initiation
1 recovery transaction
1 resend operation within the transaction
~~~

Counting four network operations as four initiations makes the signal dependent on network quality and client retry behavior.

Conversely, if the user deliberately starts a new intent after the old case ends, the system may record a new initiation. Do not collapse all attempts in a day into one just because they share the same email address.

### 2.2. Lost passkey differs from forgotten password in later steps, not necessarily at initial counting

The entry point may be shared, while subsequent verification rules and granted permissions differ. The intake metric should preserve the recovery path type when the server has a basis for classification.

If the sender simply selects “lost MFA,” that is a self-declared request type, not proof that MFA was actually lost. Field names and dashboards must reflect this level of knowledge.

If the path type is not yet determined, use a clearly defined unknown group rather than inferring it from unverified account information.

## 3. Choose an initiation point with a clear measurement contract

### 3.1. Convention used in this lesson

This lesson selects the internal event:

~~~text
recovery.initiation.recorded
~~~

The event is emitted when:

1. The request has passed protocol validation and applicable admission checks at the entry point.
2. The server determines that this is a new intent according to idempotency rules.
3. An initiation record has been durably persisted.
4. The record has a server-managed identifier and timestamp.

This counting point may sit before account resolution. Therefore, an initiation does not assert that the account exists, that the sender is the account owner, or that recovery will be allowed.

A product may choose a different point, such as counting only when an eligible transaction is created. In that case, give it a distinct name and document the different boundary. Do not silently change the counting point between two releases.

### 3.2. What does not increment the initiation count under this convention

| Behavior | How to handle |
|---|---|
| Refreshing the recovery page | Not a new initiation if no new intent is recorded |
| Retrying the same idempotent operation | Return the same appropriate public result; do not create a new initiation |
| Redelivering the same event via the broker | Do not count an additional business initiation |
| Resending a code within the same case | Record in a separate resend metric |
| Advancing to the next verification step | Record progress; do not restart the counter |
| Request rejected before the recording point | Record attempt/admission outcome separately |
| Health check or synthetic probe | Identify via trusted source and classify separately |
| Creating a new intent per product protocol | Count a new initiation, even for the same target account |

Synthetic classification must not rely on a self-declared external header. If an attacker can attach a “test” label, the filter will hide the traffic you need to observe.

### 3.3. HTTP 200 or 202 is not sufficient evidence

A public endpoint may intentionally return the same message for existing and non-existing accounts. Some business errors may also be processed asynchronously.

The [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) advises avoiding revealing account existence through messages or response timing, while controlling excessive automated requests.

Therefore, do not take all 2xx responses as the numerator for business initiations if the actual contract does not guarantee they are equivalent. Likewise, do not alter public responses just to serve a dashboard.

Internal measurement may distinguish the necessary stages under appropriate access controls. That design must not introduce an account enumeration vector through a metric API or an exposed dashboard.

### 3.4. An illustrative metric contract

~~~yaml
metricContract:
  id: recovery-initiation-v1
  countedUnit: server-recorded-new-intent
  sourceEvent: recovery.initiation.recorded
  eventTimeField: recordedAt
  uniquenessKey:
    - issuerRef
    - initiationRef
  included:
    - production-public-intake-admitted-new-intents
  excluded:
    - transport-retries-for-the-same-intent
    - resend-within-existing-transaction
    - trusted-synthetic-traffic
  accountExistenceRequired: false
  primaryUnit: initiations-per-second
  ownerRole: recovery-platform
~~~

This is a documentation example in Markdown, not lesson metadata.

An actual contract also requires identification rules, admission scope, missing-data handling, and versioning. In particular, you must know which layers such as a WAF or gateway dropped traffic before the server could record an initiation.

## 4. Three different formulas and how to set the denominator

### 4.1. Frequency over time

Let I(W) be the number of new, deduplicated initiations whose recorded timestamp falls within window W. Let duration(W) be the length of the window in seconds.

~~~text
Initiation frequency(W) = I(W) / duration(W)
Unit: initiations/second
~~~

Synthetic example: 600 initiations in 30 minutes:

~~~text
600 / 1,800 = 0.333... initiations/second
600 / 30 = 20 initiations/minute
~~~

You must state the 30-minute window explicitly. A spike of 20 initiations/minute during one minute and an average of 20/minute over half an hour have different operational meanings.

### 4.2. Share of login journeys transitioning to recovery

Let J be the set of eligible login journeys. Let H be the defined observation horizon. A journey is counted in the numerator if it has at least one validly linked initiation within H.

~~~text
Journey initiation share
  = number of journeys in J with at least one initiation within H
    / number of journeys in J
    × 100%
~~~

For example, 10,000 journeys are selected into the cohort and 420 journeys have at least one initiation during the observation horizon:

~~~text
420 / 10,000 × 100% = 4.2%
~~~

If those 420 journeys generate a total of 500 initiations, then:

~~~text
500 / 10,000 × 100 = 5 initiations per 100 journeys
~~~

The number 5 is the event density per journey, not the share of journeys with recovery. When a journey can initiate multiple times, this density can exceed 100 per 100 journeys.

### 4.3. Density over an account population

You can measure initiations per 1,000 accounts belonging to a defined population:

~~~text
Account-normalized event density
  = number of initiations associated with population P in W
    / number of accounts in P
    × 1,000
~~~

You must specify whether P is accounts eligible for recovery, active accounts under some criterion, or accounts present during the period. These choices answer different questions.

Do not put unresolved-account initiations in the numerator and call the result the rate of affected accounts. If you want an account rate, the numerator must be the number of unique accounts within that exact population that have an eligible event.

A denominator of “accounts that signed in successfully today” is especially prone to distortion when an outage prevents users from signing in. It can exclude the exact group that needs recovery.

### 4.4. Zero denominators and missing data

If the population is empty, the ratio has no meaning; display N/A or an equivalent status. Do not arbitrarily replace the denominator with 1.

If data is absent due to a pipeline interruption, display missing data. Only display 0 when a trusted source confirms the window had the required coverage and zero initiations occurred.

For any ratio, the numerator and denominator must share the same scope, traffic exclusions, definition version, and data completeness level.

## 5. Cohorts, observation horizons, and attribution

### 5.1. Do not arbitrarily divide two same-day totals

A user may start a login journey late in the day and initiate recovery after midnight. If you divide next-day initiations by next-day journeys, the numerator and denominator may not come from the same set.

For journey initiation share, select journeys by start time and observe each journey over H. Using H = 24 hours is merely an illustrative choice and must fit product behavior.

A cohort should only have a final result when:

- Every journey in the cohort has completed the full observation horizon.
- Related initiation data has reached an acceptable level of completeness.
- The linking method between journey and initiation is defined.

An open cohort can be displayed as provisional. Do not compare it as if it had the same observation time as last week’s cohort.

### 5.2. Maintain server-verifiable links

If you want to know which login journey an initiation originated from, you need a system-controlled reference and clear linking rules.

A reference used for analytics must not itself grant recovery authorization. Knowing a journey ID must not be sufficient to change a password or register a new passkey.

Do not blindly trust a client-supplied parent journey. Validate scope, source, timing, and linkability according to the designed protocol. With tenants, do not use a local ID to join across tenants.

### 5.3. Preserve unattributed cases

Users may enter recovery via a bookmark, another app, or support staff. Those initiations have no valid parent login journey.

Keep the direct or unattributed group as defined. Do not assign them to the most recent journey from the same IP; many people may share the same network.

Linkage coverage is also a data quality attribute. If a new mobile version drops the reference, the journey initiation share may drop even though actual initiations did not decrease.

## 6. Place instrumentation at the business boundary

### 6.1. Events must be sufficient to compute without containing secrets

~~~json
{
  "schemaVersion": 1,
  "eventId": "event-example-101",
  "eventType": "recovery.initiation.recorded",
  "issuerRef": "recovery-authority-example",
  "initiationRef": "initiation-example-35",
  "recordedAt": "2026-09-18T08:15:00Z",
  "ingestedAt": "2026-09-18T08:15:02Z",
  "environment": "production",
  "tenantScopeRef": "trusted-tenant-scope-example",
  "entryChannel": "web",
  "requestedPath": "lost-mfa",
  "parentLoginJourneyRef": null,
  "trafficClass": "unclassified",
  "metricDefinitionVersion": "recovery-initiation-v1"
}
~~~

This is synthetic data. `requestedPath` represents the initial request type; `trafficClass` `unclassified` does not assert whether this is a real human or a bot.

Email addresses, phone numbers, passwords, recovery codes, tokens, TOTP seeds, or private keys are not needed to compute aggregate frequencies. If unique-account analysis is genuinely required, use a controlled source with appropriate access permissions rather than sending account IDs into every metrics system.

A hashed identifier can still be linkable data. Hashing an email address also does not by itself prevent guessing attacks over a predictable domain of values.

### 6.2. Idempotency is a protocol property, not just DISTINCT

Initiation creation rules must distinguish a retry of the same intent from a new intent. The server can use an idempotency key within a defined scope, store the result, and bind the key to the essential operation payload.

If the client changes the key on every retry, the same intent can create multiple initiations. If the key is shared too broadly, two valid intents can be merged.

Deduplicating with `DISTINCT` on `initiationRef` only removes redeliveries of the same initiation. It cannot fix a bug where the server issued two `initiationRef` values for the same operation that the protocol should have merged.

Do not use email plus an arbitrary time window as the uniqueness definition for an intent. That approach can mask repeated behavior or mistakenly merge valid activity.

### 6.3. Choose a single authoritative origin for canonical records

If the API gateway, recovery service, and worker all increment a metric named “initiations,” the total can be tripled.

Select a single authority for the initiation record. Other layers keep request, admission, or delivery metrics under different names. If multiple regions have authority to create initiations, you must define the uniqueness scope and cross-region failover mechanism.

An outbox in the same transaction as the initiation record helps ensure events only reflect committed records. Consumers still need to handle duplicate deliveries and detect backlogs. Do not assume an outbox provides exactly-once semantics for every count.

### 6.4. Observational counters and canonical figures may differ

An in-process counter incremented after commit can miss an initiation if the process stops between the commit and the increment. Incrementing before commit can count a write that gets rolled back.

Therefore, counters used for rapid observation must document their guarantees and limitations. When authoritative end-of-period business figures are needed for reconciliation, use canonical records or an aggregation pipeline with durable persistence, deduplication, and coverage verification.

If a counter is incremented every time a consumer receives an event, consumer retries will inflate the count. Durable deduplication and aggregate updates must be designed together; checking only an in-memory cache that can be lost on restart does not provide period-wide guarantees.

## 7. Computing frequency with Prometheus

### 7.1. Counters and labels

An illustrative counter:

~~~text
recovery_initiations_recorded_total{
  environment="production",
  entry_channel="web",
  requested_path="lost-mfa"
}
~~~

This counter only counts the public intake scope specified in the contract. Support or administrative flows may have corresponding metrics, but require separate contracts and scopes before being aggregated together.

Label values must come from a controlled set. Do not use full URLs, `initiationRef`, account IDs, emails, IPs, or idempotency keys as labels.

The [Prometheus instrumentation documentation](https://prometheus.io/docs/practices/instrumentation/) explains the cost of each label set and distinguishes a counter that accumulates events from a gauge that reflects current state. In this example, a counter is used for event counts; backlog state requires a different measurement.

You can estimate the number of combinations by multiplying the cardinality of each dimension, then accounting for `instance` and infrastructure-attached labels. This is a way to budget cost, not a reason to create every combination without a specific question to answer.

### 7.2. Initiations per second

~~~promql
sum(
  rate(
    recovery_initiations_recorded_total{
      environment="production"
    }[5m]
  )
)
~~~

The result is the average per-second rate over a 5-minute window across series that have data. To display per minute, multiply the result by 60.

The [Prometheus functions documentation](https://prometheus.io/docs/prometheus/latest/querying/functions/#rate) describes `rate` as computing the average per-second rate of increase, handling counter resets and extrapolating to the window. When aggregating multiple series, compute `rate` first and then `sum` so resets are handled per series.

Do not take the difference between two summed counter values and divide by time while ignoring restarts or disappearing series. Also, do not apply `rate` to a gauge of currently open transactions and call it an initiation rate.

### 7.3. Breakdown by channel

~~~promql
sum by (entry_channel) (
  rate(
    recovery_initiations_recorded_total{
      environment="production"
    }[5m]
  )
)
~~~

Channel values must have the same meaning across all producers. If web counts when the user clicks a button while mobile counts when the initiation is persisted, comparing by channel mixes two definitions.

When a request path type is renamed or split, maintain historical continuity rules or mark a break point. Do not treat a schema change as a shift in user behavior.

### 7.4. Estimating the count in a window

~~~promql
sum(
  increase(
    recovery_initiations_recorded_total{
      environment="production"
    }[30m]
  )
)
~~~

According to the [`increase` documentation](https://prometheus.io/docs/prometheus/latest/querying/functions/#increase), the calculation extrapolates and can therefore return non-integer values even though the counter increments by integer events.

This is an estimate from scraped data for the window, not an authoritative list of initiations for financial settlement or case-by-case reconciliation. Rounding only changes presentation; it does not recover lost events.

Scrape intervals, restarts, target termination, and collector coverage all affect how the result is read. A short window missing observation points may not yield a meaningful result.

### 7.5. An absent series differs from a zero counter

For expected label combinations, you can initialize counters to 0 and monitor targets and the pipeline. However, seeing a target alive does not prove that every business path is properly instrumented.

Do not apply a blanket default to 0 for all gaps on a chart and conclude there is no recovery demand. Dashboards must expose missing data and collection quality alerts where appropriate.

## 8. Computing from canonical records with SQL

### 8.1. Data assumptions

The PostgreSQL example below assumes:

- `recovery_initiation` has one canonical row per `(issuer_ref, initiation_ref)` key.
- `recorded_at` is the time the server recorded the initiation, of type `timestamp with time zone`.
- `intake_scope`, `entry_channel`, and the definition version are attributes fixed at initiation time.
- `is_trusted_synthetic` is determined by the system from a trusted source.
- The query reads a snapshot with a recorded scope and completeness level.

Tables and queries are illustrative and are not executed in this lesson. If the actual source consists of at-least-once delivered events, build the canonical initiation set first; do not copy the query directly onto raw logs.

### 8.2. Total count and frequency in a window

~~~sql
WITH counted AS (
    SELECT
        issuer_ref,
        initiation_ref,
        entry_channel
    FROM recovery_initiation
    WHERE environment = 'production'
      AND intake_scope = 'public-intake'
      AND metric_definition_version = 'recovery-initiation-v1'
      AND is_trusted_synthetic = FALSE
      AND recorded_at >= :window_start
      AND recorded_at <  :window_end
)
SELECT
    COUNT(*) AS initiation_count,
    COUNT(*)::numeric
        / NULLIF(
            EXTRACT(EPOCH FROM (
                CAST(:window_end AS timestamptz)
                - CAST(:window_start AS timestamptz)
            )),
            0
        ) AS initiations_per_second
FROM counted;
~~~

The two input parameters must be validated so that `window_end` is greater than `window_start`. `NULLIF` prevents division by zero in the expression, but does not replace validating an invalid input window.

Use a half-open interval: inclusive start, exclusive end. Two adjacent windows will not double-count an event falling exactly on the boundary.

For a valid window, a `COUNT` of 0 means no rows in the snapshot matched the criteria. It only supports concluding there were no initiations in scope if the snapshot is complete and from the right source.

### 8.3. Tracking the login journey cohort

Suppose `login_journey` has key `(issuer_ref, journey_ref)`. An initiation’s parent reference is stored using `parent_journey_issuer_ref` and `parent_journey_ref` after link validation.

`eligible_for_recovery` is the eligibility criterion to include the journey in analysis at its start per the contract, not a conclusion that the sender has proved account ownership.

~~~sql
WITH cohort AS (
    SELECT
        issuer_ref,
        journey_ref,
        started_at
    FROM login_journey
    WHERE environment = 'production'
      AND eligible_for_recovery = TRUE
      AND analysis_population_version = 'login-cohort-v1'
      AND is_trusted_synthetic = FALSE
      AND started_at >= :cohort_start
      AND started_at <  :cohort_end
      AND started_at + INTERVAL '24 hours' <= :observation_cutoff
),
marked AS (
    SELECT
        j.issuer_ref,
        j.journey_ref,
        EXISTS (
            SELECT 1
            FROM recovery_initiation AS i
            WHERE i.parent_journey_issuer_ref = j.issuer_ref
              AND i.parent_journey_ref = j.journey_ref
              AND i.environment = 'production'
              AND i.intake_scope = 'public-intake'
              AND i.metric_definition_version = 'recovery-initiation-v1'
              AND i.is_trusted_synthetic = FALSE
              AND i.recorded_at >= j.started_at
              AND i.recorded_at < j.started_at + INTERVAL '24 hours'
        ) AS has_initiation
    FROM cohort AS j
)
SELECT
    COUNT(*) AS eligible_journeys,
    COUNT(*) FILTER (WHERE has_initiation) AS initiated_journeys,
    100.0 * COUNT(*) FILTER (WHERE has_initiation)
        / NULLIF(COUNT(*), 0) AS initiation_share_percent
FROM marked;
~~~

`EXISTS` ensures each journey contributes at most one unit to the numerator, even if it has multiple initiations.

The `observation_cutoff` condition guarantees the observation period has elapsed, but does not by itself prove data collection is complete. You still must verify the watermark, source health, and late-event handling rules.

If enough time has not elapsed for the entire planned cohort, the query retains only the matured portion. The report must record how many journeys were kept and excluded; do not call that portion the final result for the whole period. Another option is to wait until the entire cohort matures before publishing final numbers.

Tenant isolation must be enforced by keys and parent-link validation in the real schema. If `journey_ref` is only unique per tenant, the join key must include the tenant; do not assume the example `issuer_ref` alone suffices for every system.

### 8.4. Do not take a simple average of rates

Suppose two groups have the following numbers:

| Group | Eligible journeys | Journeys with initiation | Rate |
|---|---:|---:|---:|
| A | 100 | 10 | 10% |
| B | 9,900 | 99 | 1% |

The overall rate is:

~~~text
(10 + 99) / (100 + 9,900) × 100% = 1.09%
~~~

Averaging 10% and 1% to get 5.5% is wrong for this population because the two groups have different sizes.

When aggregating, sum compatible numerators and denominators and then divide. This is only valid if the sets are non-overlapping and share the same definition.

## 9. Late-arriving data, restatements, and quality checks

### 9.1. Business time vs. ingestion time

`recordedAt` answers when the initiation was recorded at the source. `ingestedAt` answers when the analytics pipeline received the event.

If a backlog drains at 10:00, grouping by `ingestedAt` can create a spike at 10:00 even though initiations actually occurred gradually earlier. This is useful for measuring ingestion load, but it is not the same measurement of recovery demand.

For event-time data, you need an explicit policy for provisional windows, cutoffs, late arrivals, and recomputation timing. If published figures are revised, retain a revision marker and the reason.

### 9.2. Deduplicate by business identity

An event may be redelivered by a broker with the same `eventId`. In some pipelines, the same initiation may be re-emitted with a new `eventId`. Therefore, the initiation counting key must follow the contract, not just the delivery identifier.

If two records share the same initiation key but have conflicting `recordedAt` or `entryChannel` values, do not arbitrarily pick one record and treat it as clean. You need canonical source rules and conflict handling; discrepancies may reflect a producer bug.

Deduplication must also never mix data from authorities with different namespaces. Two identical `initiationRef` strings do not necessarily mean the same initiation.

### 9.3. Reconcile against the authoritative source

You can check by scope and window:

~~~text
Canonical initiations at source
  ↔ Unique initiations in analytics pipeline
  ↔ Counter estimates for rapid observation
~~~

Discrepancies must be explained by each source’s guarantees: missed scrapes, late events, faulty deduplication, differing filters, or uninstrumented business paths.

Extrapolated counters are not required to match canonical row counts down to the unit. However, if a channel disappears completely in metrics while the canonical source has initiations, that is an issue to investigate.

### 9.4. Conditions to display alongside the numbers

A readable result should include:

- Definition version and scope.
- Window, time zone, and unit.
- Data source and last updated timestamp.
- Finalized or provisional status.
- Sample size and denominator if it is a rate.
- Share of unclassified or unattributed traffic.
- Known blind spots and active pipeline incidents.

Not all metadata needs to become real-time metric labels. It can live in metric descriptions, report metadata, and drill-down views.

## 10. Interpreting fluctuations in context

### 10.1. Higher does not mean worse, lower does not mean better

| Observation | Possibilities to check | Cross-check data |
|---|---|---|
| Initiations rise after release | Sign-in bug, easier-to-find recovery, counting change | Login errors, entry points, metric version |
| Requests rise, initiations do not | Retries, admission blocks, pre-commit errors | Request outcomes, rate limits, write errors |
| Initiations drop sharply | Lower demand, broken endpoint, missing UI button, lost telemetry | Login volume, synthetics, canonical source |
| Only one channel rises | Client bug, UX change, traffic mix shift | Client version, cohort, attribution coverage |
| Unclassified group rises | New traffic or classifier losing data | Classification quality and input sources |
| Counter rises while canonical source is steady | Counting redelivered events or instrumentation change | Consumer retries, event key, release |
| Canonical source rises, sent emails do not | Non-sending path, ineligible, or downstream failure | Sending rules and provider outcomes |

Do not use initiation rate as a standalone team goal. If a team is rewarded solely for reducing initiations, they may inadvertently make recovery harder to reach.

For users who lost MFA or an authenticator device, zero initiations may signal they are stuck before the entry point. You must also monitor whether legitimate users can find and use the appropriate support path.

### 10.2. Traffic mix shifts can reverse conclusions

The aggregate figures below are hypothetical and computed under the same cohort contract:

| Period | Desktop: journeys / initiated | Desktop rate | Mobile: journeys / initiated | Mobile rate | Overall rate |
|---|---|---:|---|---:|---:|
| A | 9,000 / 90 | 1% | 1,000 / 100 | 10% | 1.9% |
| B | 1,000 / 8 | 0.8% | 9,000 / 810 | 9% | 8.18% |

On both desktop and mobile, the rate decreased. Yet the overall rate rose because most traffic shifted to mobile, which inherently has a higher rate.

The sound conclusion is to analyze mix changes and individual segments. You cannot claim a release degraded recovery based solely on the overall rate.

Even a rate drop within every segment does not by itself prove a better experience. Users may be giving up before the initiation point; related signals must be checked.

### 10.3. Compare against an appropriate baseline

A baseline can account for time of day, day of week, channel, and known changes such as campaigns or version rollouts.

Do not assume a long-term average represents every moment. Enterprise accounts have different work rhythms from consumer accounts; a coordinated device replacement wave can drive genuine demand.

When the baseline is near 0, relative percentage increases can look huge from just a few events. Always inspect absolute counts and the natural variance of the segment.

A complex alerting model cannot fix a double-counted numerator or an out-of-scope denominator.

## 11. Separating demand, retries, and signs of abuse

### 11.1. Keep the request layer to explain initiations

Suppose in a window, 920 requests enter the selected admission measurement point and are classified into mutually exclusive buckets:

| Outcome at measurement point | Requests | Increments initiation? |
|---|---:|---|
| Created and persisted new intent | 600 | Yes, each request in this group creates one initiation |
| Returned result for retry of same intent | 210 | No |
| Rate-limited before recording point | 90 | No |
| Invalid per protocol | 20 | No |
| Total | 920 | 600 initiations |

The sum of outcome groups equals total requests in the example because each request has exactly one final outcome at the measurement point. If a real pipeline also logs intermediate outcomes, do not sum them as independent groups.

Traffic blocked by a WAF before this point is not included in the 920. Report titles must state the boundary clearly to avoid calling this all external traffic.

600 initiations also does not mean 600 unique users. It may include multiple intents from one actor, requests targeting non-existent accounts, and cases lacking data for classification.

### 11.2. Bot-filtered metrics must state their limitations

You can provide both `all admitted initiations` and a subset classified as `likely legitimate` per a classifier version.

The second set is a model-based estimate, not proof of identity. If the classifier changes mid-period, the metric can shift even if behavior did not.

Keep the raw aggregate source within policy scope for reconciliation. Never silently delete “bot-looking” initiations from all reports, leaving operators blind to actual load.

An attacker can also rotate keys or devices to generate many initiations. Idempotency handles protocol retries; it does not replace abuse controls.

### 11.3. Do not raise rates by loosening authorization

Seeing many blocked requests does not justify removing rate limits or lowering verification requirements. You must inspect affected subjects, blocking mechanisms, and evidence of false positives.

Similarly, do not automatically issue more tokens, change MFA, or disable credentials just because an intake metric rose. Initiation does not prove account ownership.

Changes to single-use tokens, identity verification, and sessions must be decided according to the flow’s security design. Metrics provide evaluation signals; they do not substitute for authorization.

## 12. Actionable dashboards and alerts

### 12.1. A compact layout with sufficient context

You can organize into three tiers:

~~~text
Recorded demand
  initiations/second, window count, channel breakdown

Intake explanation
  request outcomes, retries, admission, attribution

Reliability and downstream impact
  missing data, backlog, write errors, downstream signals to cross-check
~~~

Cohort shares should live in a dedicated section showing observation horizon and maturity status. Do not place a percentage line next to a per-second frequency under a shared “rate” label.

Breakdowns with low volume or sensitive attributes require appropriate access controls and presentation. An overly granular per-account or per-tenant dashboard can leak recovery behavior.

### 12.2. Alert on investigable questions

An alert for an unusual spike should specify the scope, current value, baseline, sustained duration, and where to check data quality. When needed, add a minimum volume condition to avoid noise, documenting this as an operational choice.

An alert for an unusual drop must distinguish among:

- Inbound traffic genuinely dropped.
- Requests are arriving but failing to create initiations.
- Canonical records exist but metrics are missing.
- Both source and telemetry are insufficient to conclude.

Do not alert only on increases. An outage blocking users at the entry point can drive the plotted line very low.

### 12.3. Illustrative investigation sequence

1. Confirm the definition, unit, scope, and data health.
2. Compare requests against initiations to spot changes in admission or retries.
3. Break down by channel, requested path, and deployment changes.
4. Check whether the population or attribution changed.
5. Cross-check login errors, recovery UX, and related abuse signals.
6. Choose an action based on evidenced cause, then monitor outcomes under the same contract.

These steps are an analytical methodology, not instructions to modify production configuration. If evidence of account takeover or control bypass appears, escalate to the appropriate incident response workflow rather than just adjusting dashboards.

## 13. Using initiation rate for planning while respecting boundaries

### 13.1. Estimating resource demand

If the frequency is 20 initiations/minute and observations within the same scope show an average of 1.4 downstream tasks per initiation, you can estimate average load:

~~~text
20 × 1.4 = 28 downstream tasks/minute
~~~

This is an estimate from an observed factor, not a rule that every initiation must send an email or SMS. Ineligible paths may not generate sending tasks.

You must also account for peak load, bursts, provider retries, and concurrency limits. A half-hour average can hide a brief spike that fills a queue.

If policy or recovery path mix changes, the 1.4 factor may no longer be representative. Do not keep a factor fixed just because it is convenient for forecasting.

### 13.2. Evaluating a product change

Suppose a UI change helps users who lost their device find recovery more easily. An increased initiation rate may be the intended outcome.

To evaluate it, you need the eligible population, traffic distribution, observation horizon, and concurrent changes. Simple before/after observation does not prove causality.

Keep additional signals for legitimate and safe recovery: whether users can proceed, whether verification evidence meets requirements, and whether abuse behavior arises. There is no need to collapse everything into a single score.

Initiation is the top of the funnel. Do not use it as a proxy for completion, restored account control, or removal of unauthorized sessions.

## 14. Practice exercises

### Exercise 1: Client auto-retry

In one minute there are 100 new intents, each sent three times by the client with the same idempotency key. The service returns the cached result for the two retries.

State the number of requests and initiations under this lesson’s contract.

Hint: 300 requests and 100 initiations. A counter incremented on every request measures request traffic, not new intents.

### Exercise 2: Denominator is successful logins

After a sign-in outage, successful logins drop by half while initiations remain unchanged. A dashboard divides initiations by successful logins and reports that the rate doubled.

Analyze this conclusion.

Hint: the division may be arithmetically correct, but the denominator reacts directly to the outage. It does not prove twice as many people need recovery. Use a proper metric name, an appropriate population, and login journey data if measuring transitions to recovery.

### Exercise 3: Counter suddenly drops

An instance restart resets a counter’s value to 0. An engineer subtracts the total counter from 5 minutes ago from the current total and gets a negative number.

Propose how to compute this.

Hint: apply `rate` per counter series before aggregating, preserving the labels that identify each series. Also check for lost targets and observation limits; do not clamp negative values to 0 and treat that as sufficient.

### Exercise 4: Open cohort

Today’s cohort has 10,000 journeys, many observed for only a few minutes. Last week’s cohort had a full 24 hours.

Explain why comparing current rates can be skewed.

Hint: the time window available for an initiation to occur differs. Use matured cohorts or display provisional results at equal observation age; still check for late-arriving data.

### Exercise 5: Spike after backlog

The pipeline stops for 30 minutes and then delivers all events at 10:00. A chart using `ingestedAt` shows a spike.

Distinguish the two measurement questions.

Hint: that spike reflects collector ingestion load. To analyze demand in business time, use `recordedAt` with late-arrival and revision policies.

### Exercise 6: Missing parent reference on mobile

Canonical mobile initiations are stable, but the share of journeys with recovery drops sharply after a release. Investigation shows the parent reference is no longer sent in the protocol.

Provide a conclusion and next steps.

Hint: there is no evidence demand dropped. Fix the linking, mark the affected data range, and assess whether recomputation from valid sources is possible; do not attribute parents by IP to hide the gap.

### Exercise 7: Requesting token collection for deduplication

A proposal suggests storing plaintext recovery tokens as the `DISTINCT` key in the analytics warehouse.

Propose an alternative.

Hint: use a non-privileged initiation reference generated and managed by the server. A `DISTINCT` key for measurement does not need to be the secret that authorizes recovery completion.

## 15. Principles to maintain when using the metric

An initiation rate figure is meaningful when you know exactly what is counted, at which point, within what scope, and with what level of data completeness.

Frequency helps observe load and fluctuations in recorded demand. Cohort share helps show how a defined population transitions to recovery. Both must be read alongside telemetry quality, traffic shifts, and authentication flow evidence.

In an account recovery system, the value of measurement lies in detecting and explaining change while preserving valid recovery paths and access-protection constraints.

## References

- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): metric types and label costs.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): behavior of `rate`, `increase`, and counter reset handling.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): avoiding account enumeration and controlling automated recovery requests.
