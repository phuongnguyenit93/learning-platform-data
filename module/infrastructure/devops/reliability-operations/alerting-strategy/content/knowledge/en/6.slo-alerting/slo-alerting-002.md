# Calculating Good Event, Bad Event, and Total Eligible Event Ratios

In **DEVOPS_ALERTING_STRATEGY**, SLO-based alerting must rely on a clearly defined measurement that reflects user experience. For an event-based SLI, we count eligible events within the selected scope, classify each event as **good** or **bad**, and compute ratios from those counts.

These three quantities must be consistent:

- **Good event:** an eligible event that meets the committed quality criteria, such as a request succeeding and completing within the latency limit.
- **Bad event:** an eligible event that fails to meet those criteria, such as a failed request, timeout, or response slower than the SLO threshold.
- **Total eligible events:** the number of events within the SLI scope that can be classified according to agreed rules. Under a mutually exclusive two-outcome model, this total equals the number of good events plus the number of bad events.

A reliable SLI ratio cannot be calculated without agreeing on which events are counted, which are excluded from scope, and which conditions determine a good or bad outcome.

## 1. Choose the Event Unit Before Counting

An event is an observation unit that the SLI evaluates. Depending on the service, that unit can be:

- An HTTP or RPC request to an API.
- A payment transaction or one completion of a business workflow.
- A message processed in a queuing system.
- A batch task or a record needing timely processing.
- One execution of a critical user action.

The unit must align with what users or the business care about. If the SLI measures payment completion capability, counting every internal database call can skew the denominator: a single payment may trigger many calls while the user performs only one transaction. Conversely, if the goal is API reliability, each valid request may be an appropriate event.

Before implementing, specify:

1. **Event name:** e.g., `checkout_attempt`, `api_request`, or `message_processing`.
2. **Start and end points:** when an event is created and when its final outcome can be determined.
3. **Scope:** which service, environment, endpoint, tenant, region, or business flow is counted.
4. **Identifier key:** how an event is identified to avoid double counting during telemetry retries or retry handling.
5. **Recording timestamp:** whether event occurrence time or data ingestion time is used; a consistent rule is required for late-arriving data.

Do not change the counting unit between numerator and denominator. If the numerator counts transactions while the denominator counts API calls, the resulting ratio no longer has a clear meaning.

## 2. Identify Eligible Events and Out-of-Scope Events

An eligible event is an event within the SLI scope that represents the activity to be measured and has sufficient data to determine an outcome. For example, for a production API request SLI, a real user request to a committed endpoint may be an eligible event.

Certain events can be excluded from scope if the SLI rules explicitly state so:

- Requests from development, test, or staging environments when the SLO applies only to production.
- Internal health checks, load balancer probes, or synthetic checks if measured by a separate SLI.
- Requests outside endpoints or transaction types covered by the SLO commitment.
- Duplicate records caused by telemetry retransmission, identified by a stable event ID.
- Corrupted data lacking identifiers or valid timestamps that make event determination impossible.

Exclusions must be based on scope definitions and applied consistently. Do not exclude a request simply because it returned 5xx, timed out, hit a dependency error, or ran slowly: those may be the exact bad events the SLI needs to record. Nor should failed events be excluded after seeing the outcome, as that artificially inflates the ratio.

Distinguish **out-of-scope events** from **eligible but failed events**. For example, an internal health-check request may be out of scope; a real payment request that times out is still an eligible event and must be classified as bad.

If data lacks outcome fields or cannot be classified, count it separately as `unclassified` or `invalid_telemetry` to detect measurement bugs. Do not silently drop it from reports. Before publishing an SLI, resolve or explain the unclassified portion; otherwise, the good/bad ratio may be skewed.

## 3. Define Good and Bad Conditions

Every eligible event must be assigned exactly one outcome under a two-state model:

- `good`: fully meets quality criteria.
- `bad`: violates at least one quality criterion.

The two groups must be **mutually exclusive** and **cover all eligible events**. An event must neither be added to both good and bad simultaneously, nor vanish from both groups.

Example for an API request SLI:

| Condition of an Eligible Request | Outcome | Explanation |
|---|---|---|
| Successful response and latency within 500 ms | Good | Meets both availability and latency criteria |
| 5xx response | Bad | Service failed to process the request successfully |
| Timeout | Bad | User did not receive a result within the allowed limit |
| 200 response taking 1,200 ms | Bad | HTTP success but violates latency target |
| Error response while also exceeding latency threshold | Bad once | An event violating multiple criteria is still counted only once in the good/bad model |
| Test request excluded per SLI scope | Outside denominator | Not a production event measured by the SLO |

For a combined availability and latency SLI, you can define:

```text
good = eligible request AND successful response AND latency <= 500 ms
bad  = eligible request AND NOT good
```

Actual conditions must reflect the service contract. For instance, certain redirects might be treated as successful, while certain 4xx codes might reflect user input errors or authentication failures attributable to the service. Do not assume every 2xx code is good if the returned payload can still be wrong or the transaction unfinished.

### Handling Retries and Multi-Step Operations

Pick one counting level and maintain it consistently:

- If measuring final user experience, you can count a logical operation. A failed internal call that succeeds on retry before the user's timeout expires can count as good, provided the final operation meets SLI criteria.
- If measuring the reliability of individual API calls, each attempt is an event. Failed attempts must count as bad under that definition, even if a later attempt succeeds.
- For multi-step workflows, determine whether the SLI measures individual steps or the entire transaction. Do not mix both levels in the same ratio.

Retries must not create unintended new events or double-count a logical transaction. Use appropriate event IDs or correlation IDs to distinguish attempts from business operations.

## 4. Ratio Formulas

Notation:

- (G): number of good events.
- (B): number of bad events.
- (T): total number of eligible events.

With a fully classified two-state model:

\[
T = G + B
\]

Good event ratio:

\[
\text{Good ratio} = \frac{G}{T} \times 100\%
\]

Bad event ratio:

\[
\text{Bad ratio} = \frac{B}{T} \times 100\%
\]

Since every eligible event belongs to only one of the two groups:

\[
\text{Good ratio} + \text{Bad ratio} = 100\%
\]

If (T = 0), the ratio is undefined. Do not automatically assign a good ratio of 100%, because no events were observed to prove the service is working well. For low-traffic services, use longer windows or appropriate synthetic signals and explicitly represent the missing-data state.

## 5. Calculation Example from Transaction Data

Suppose the production checkout flow SLI counts each valid logical transaction. Within a measurement window, the system records:

| Metric | Count |
|---|---:|
| Eligible transactions completed within limits | 19,970 |
| Eligible transactions failed or timed out | 30 |
| Total eligible transactions | 20,000 |

We have:

\[
\text{Good ratio} = \frac{19.970}{20.000} \times 100\% = 99{,}85\%
\]

\[
\text{Bad ratio} = \frac{30}{20.000} \times 100\% = 0{,}15\%
\]

Verification: (99{,}85\% + 0{,}15\% = 100\%\), and (19.970 + 30 = 20.000). Both ratios are consistent with the total eligible events.

If the SLO requires a good ratio of at least 99.9% over the evaluation period, the maximum allowed bad ratio is 0.1%. The 0.15% bad result in this example exceeds the allowed error budget for the same comparison window. In practice, compare over the exact SLO period and aggregation method defined; a single short window breaching the threshold does not automatically mean the monthly SLO has failed.

## 6. Computing from Raw Data with SQL

Suppose the `request_events` table stores one row per normalized event, containing `event_id`, `service`, `environment`, `event_time`, `is_eligible`, and `outcome`. The `outcome` field only takes `good` or `bad` after applying SLI rules.

```sql
WITH scoped_events AS (
    SELECT event_id, outcome
    FROM request_events
    WHERE service = 'checkout'
      AND environment = 'production'
      AND event_time >= TIMESTAMP '2026-12-01 00:00:00'
      AND event_time <  TIMESTAMP '2026-12-02 00:00:00'
      AND is_eligible = TRUE
),
counts AS (
    SELECT
        COUNT(*) AS candidate_events,
        SUM(CASE WHEN outcome = 'good' THEN 1 ELSE 0 END) AS good_events,
        SUM(CASE WHEN outcome = 'bad' THEN 1 ELSE 0 END) AS bad_events,
        SUM(CASE WHEN outcome IS NULL
                   OR outcome NOT IN ('good', 'bad')
                 THEN 1 ELSE 0 END) AS unclassified_events
    FROM scoped_events
)
SELECT
    candidate_events,
    good_events,
    bad_events,
    unclassified_events,
    CASE
        WHEN unclassified_events = 0 AND candidate_events > 0
        THEN 100.0 * good_events / candidate_events
        ELSE NULL
    END AS good_ratio_percent,
    CASE
        WHEN unclassified_events = 0 AND candidate_events > 0
        THEN 100.0 * bad_events / candidate_events
        ELSE NULL
    END AS bad_ratio_percent
FROM counts;
```

In this query, `candidate_events` is the number of records within the scope to be measured. The query only publishes ratios when every in-scope record is classified and there is at least one event. If `unclassified_events` is greater than 0, investigate the classification rules or telemetry pipeline rather than ignoring those records.

In production environments, deduplicate by `event_id` before counting if the source can resend the same event. Ensure every event ID represents exactly one counting unit per the SLI definition.

## 7. Computing from Counter Metrics with PromQL

With Prometheus, you can emit two monotonically increasing counters: `service_sli_events_total{outcome="good"}` and `service_sli_events_total{outcome="bad"}`. Every eligible event must increment exactly one of the two counters.

Good ratio over 30 days:

```promql
100 *
sum(increase(service_sli_events_total{service="checkout", environment="production", outcome="good"}[30d]))
/
sum(increase(service_sli_events_total{service="checkout", environment="production", outcome=~"good|bad"}[30d]))
```

Bad ratio over 30 days:

```promql
100 *
sum(increase(service_sli_events_total{service="checkout", environment="production", outcome="bad"}[30d]))
/
sum(increase(service_sli_events_total{service="checkout", environment="production", outcome=~"good|bad"}[30d]))
```

Total eligible events over 30 days:

```promql
sum(increase(service_sli_events_total{service="checkout", environment="production", outcome=~"good|bad"}[30d]))
```

These expressions illustrate metric structure; adjust metric names, labels, and windows to match your system. To avoid division by zero for display purposes, you can use `clamp_min(denominator, 1)`, but you must also output the total event count to distinguish zero-traffic cases. Never interpret a zero-denominator result as a 100% SLI.

When there are multiple instances or pods, sum the counts first and then divide. Do not average per-pod ratios because each pod may receive vastly different traffic volumes. Also check scraping and deduplication mechanisms so a counter is not double-counted by multiple Prometheus servers scraping the same target.

## 8. Aggregating Properly Across Multiple Groups or Time Intervals

The overall ratio must be calculated from the sum of good events and the sum of eligible events:

\[
\text{Overall Good ratio} = \frac{\sum G_i}{\sum T_i} \times 100\%
\]

Do not take a simple average of ratios across regions, pods, or endpoints if traffic volumes differ.

Example:

| Group | Good | Bad | Total | Good ratio |
|---|---:|---:|---:|---:|
| Region A | 990 | 10 | 1,000 | 99% |
| Region B | 90 | 10 | 100 | 90% |
| Total | 1,080 | 20 | 1,100 | 98.18% |

The simple average of 99% and 90% is 94.5%, which does not accurately reflect the ratio across 1,100 events. The correct result is (1.080 / 1.100 \approx 98{,}18\%\), because Region A has far more events.

The same principle applies when aggregating by minute, hour, or day: sum the counts across buckets and then compute the ratio over the total. If each group needs individual evaluation, display both the ratio and the sample count to show each group's scale.

## 9. Checking Data Quality Before Trusting the SLI

A correct formula still produces wrong results if input data is missing, duplicated, or inconsistently classified. Regularly verify:

- **Completeness:** all eligible events are recorded; no gaps from dropped logs, exporter errors, or failed scrapes.
- **Uniqueness:** an event is not counted multiple times due to telemetry retries, consumer redeliveries, or multiple collectors scraping the same source.
- **Consistency:** (T = G + B); every eligible event has exactly one outcome.
- **Validity:** timestamps, event IDs, service, environment, and classification fields conform to the schema.
- **Timeliness:** late-arriving data is handled according to clear time rules; do not finalize an SLI before the window has received complete data.
- **Representativeness:** filters do not accidentally drop a region, tenant, or error type currently impacting users.
- **Definition stability:** changes to latency thresholds, endpoint lists, or retry counting must be documented because they can shift the SLI even when service behavior has not changed.

Also track out-of-scope event counts, unclassified records, duplicate records, and data loss rates. These are measurement quality indicators; they help distinguish a degrading service from a malfunctioning telemetry pipeline.

## 10. Common Mistakes When Computing Ratios

| Mistake | Consequence | Fix |
|---|---|---|
| Counting only successful responses in the numerator while pulling the denominator from another source | Numerator and denominator differ in unit or scope | Use the same filters, unit, and time window |
| Excluding timeouts or 5xx from total events | Good ratio is artificially inflated | Keep in-scope requests and classify them as bad |
| Counting one event as both good and bad | Sum of ratios can exceed 100% | Use precedence rules or mutually exclusive `good` and `bad` conditions |
| Counting a transaction multiple times due to retries | Denominator swells, skewing the ratio | Decide clearly between counting attempts or logical operations; use IDs to deduplicate |
| Averaging per-pod or per-region ratios | Low-traffic groups get excessive weight | Sum counts first, then compute the event-weighted ratio |
| Displaying 100% good when there are zero events | Creates the illusion of a healthy service despite no data | Display `N/A` or missing data alongside a total event count of 0 |
| Ignoring unclassified events | Masks instrumentation or pipeline bugs | Count and alert on `unclassified` separately; publish ratios only when data is complete |

## 11. SLI Calculation Verification Checklist

Before using ratios to evaluate an SLO or trigger alerts, verify:

- [ ] An event unit tied to the behavior or outcome to be measured has been defined.
- [ ] Service, environment, endpoint, or business flow scope is clearly documented.
- [ ] Eligible events and reasons for excluding an event are defined.
- [ ] Good and bad are mutually exclusive and cover all eligible events.
- [ ] In-scope errors, timeouts, and slow events remain in the denominator.
- [ ] Retries, redeliveries, and duplicate telemetry are handled by clear rules.
- [ ] Numerator, denominator, and time window use the exact same data scope.
- [ ] (T = G + B) and unclassified record counts have been verified.
- [ ] The (T = 0) case is represented as insufficient data, not 100% good.
- [ ] When aggregating multiple groups, counts are summed before dividing.
- [ ] A dashboard or query exists to inspect good, bad, and total counts along with telemetry quality.

When these rules are defined and checked consistently, good, bad, and total eligible event ratios form a reliable foundation for SLIs. From there, operations teams can compare against SLOs, compute error budgets, and build alerts that accurately reflect the service quality users experience.
