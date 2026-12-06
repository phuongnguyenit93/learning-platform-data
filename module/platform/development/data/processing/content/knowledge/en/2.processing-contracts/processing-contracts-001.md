# Defining the Business Question and the Meaning of the Output

## 1. Starting from the Decision to Support

In the **DATA_PROCESSING** module, a pipeline can normalize, filter, transform, group, join, and aggregate data using Java Collections or the Stream API. However, a calculation that runs without errors does not necessarily produce information that matches business needs. Without a clear definition of the business question and the meaning of the output, two pipelines using the same data can still produce two different numbers, each reasonable under its own interpretation.

For example, the request “Weekly on-time delivery rate report by region for last week” leaves many points open:

- Is “last week” determined by order creation date, delivery date, or promised delivery deadline?
- Does “orders” include canceled orders, orders in transit, and returned orders?
- Does on-time delivery mean **the delivery completion time does not exceed the promised deadline**, or merely having a “delivered” status?
- Are orders not yet delivered when the report is closed included in the denominator or excluded from statistics?
- Is an order with multiple delivery events counted once or multiple times?
- Do late-arriving updates revise previously published figures?

A **processing contract** is a verifiable specification of *which inputs are accepted, which units are counted, which rules produce the result, and how readers are allowed to interpret the result*. This contract bridges the business question with pipeline design and acceptance criteria.

A sound workflow is:

~~~mermaid
flowchart LR
    A["Business decision"] --> B["Measurement question"]
    B --> C["Scope and metric meaning definition"]
    C --> D["Input data contract"]
    D --> E["Filter, transform, join, group, aggregate"]
    E --> F["Verify and publish results"]
~~~

## 2. Turning a Vague Request into a Measurable Question

Do not start with “how should we write `groupBy`?”. First confirm what decision the report consumer will make from the result. A well-formed question clearly specifies the **subject, time frame, measure, analytical dimensions, and intended use**.

| Component to clarify | Question to discuss with business | Finalized example |
| --- | --- | --- |
| User and action | Who views the result and uses it for what? | Operations managers prioritize regions with low on-time delivery rates |
| Grain (unit of observation) | Are we counting orders, packages, or delivery attempts? | Each order ID is counted at most once |
| Population | Which records are eligible? | Orders with a delivery deadline in the week, not canceled before pickup |
| Measure | What count, sum, average, or rate is computed? | On-time delivered orders / eligible orders |
| Dimension | What attributes do we group by? | Delivery region determined at order intake |
| Time | Which timestamp, time zone, and open/closed interval? | Week from Monday 00:00 to before next Monday, `Asia/Ho_Chi_Minh` time zone, by promised deadline |
| Source of truth | Which system is authoritative for each field? | Promised deadline from commitment data; delivery completion from valid delivery events |
| Freshness and cutoff | Provisional or locked report? How are late events handled? | Weekly report closed 48 hours after week end; revisions must be versioned |
| Representation | How are units, precision, empty groups, and missing values displayed? | Percentage rounded to two decimal places; undefined when denominator is 0 |
| Trust conditions | When is the result rejected or flagged with a warning? | Missing deadline, duplicate order IDs, or missing data from the delivery system must be checked |

After alignment, turn the request into a testable statement:

> For each **region**, within the **selected week by promised delivery deadline**, calculate the **proportion of orders delivered no later than the promised deadline** out of **all eligible orders due in that week**, including orders delivered late or not yet delivered at cutoff time; exclude orders canceled before pickup. Publish alongside the numerator order count, denominator order count, and data cutoff timestamp.

Writing it this way helps reviewers catch semantic discrepancies *before* coding begins.

## 3. Defining the Result Precisely: On-Time Delivery Rate Example

### 3.1. Counting Unit and Eligibility Criteria

Suppose there are two data sources:

| Source | Essential fields | Role |
| --- | --- | --- |
| Normalized orders | `order_id`, `region`, `promised_at`, `canceled_before_pickup` | Identifies each order, region, promised deadline, and exclusion condition |
| Valid delivery events | `event_id`, `order_id`, `delivered_at`, event status | Determines delivery completion time after deduplication and correction handling |

Finalized business rules for the example:

1. **The counting key is `order_id`**: each eligible order contributes exactly one to the denominator. Status scans, re-emitted events, or multiple delivery attempts must not inflate the order count.
2. **The week interval is based on `promised_at`**: from Monday 00:00 up to **before** 00:00 of the following Monday in Vietnam time. Order creation date or delivery completion date does not decide which week an order belongs to.
3. **The promised deadline is the commitment finalized with the customer before delivery execution**. If the system allows changing commitments, the contract must specify which commitment version applies; this example uses the version confirmed at delivery intake.
4. **Exclude orders canceled before pickup**. Orders canceled after delivery has started require a separate rule approved by the business; do not apply the same exclusion rule implicitly.
5. **An order is considered delivered on time** when it has a valid delivery completion time and `delivered_at <= promised_at`. Records without delivery completion at cutoff are kept in the denominator and do not contribute to the numerator, provided the event source has been verified as complete up to cutoff.
6. **Region** is the normalized region code at order intake, preventing later administrative region changes from altering historical reports.

Do not silently turn missing fields into business values. For instance, a missing `promised_at` is an input quality error that must be flagged and handled; it is neither a “late” order nor an order to be silently dropped from the denominator. Conversely, a missing `delivered_at` **after verifying completeness of the event source** can legitimately mean “not yet delivered at cutoff”.

### 3.2. Formula, Units, and Edge Cases

For each region $r$ and week $w$:

\[
N_{r,w} = \text{count of eligible }\texttt{order\_id}\text{ values with promised deadline in week }w
\]

\[
T_{r,w} = \text{count of orders in }N_{r,w}\text{ with }\texttt{delivered\_at} \leq \texttt{promised\_at}
\]

\[
OTD_{r,w} =
\begin{cases}
100 \times T_{r,w}/N_{r,w}\ \text{(\%)}, & N_{r,w} > 0\\
\text{undefined}, & N_{r,w} = 0
\end{cases}
\]

Clearly distinguish **0%** (there were orders due, and none were delivered on time) from **undefined** (there were no eligible orders to compute a rate). Round the rate to two decimal places **after** computing from the integer counts.

An example dataset:

| `order_id` | Region | Promised deadline (VN time) | Delivered at (VN time) | Canceled before pickup? | Interpretation |
| --- | --- | --- | --- | --- | --- |
| DH01 | North | 2026-11-17 18:00 | 2026-11-17 17:45 | No | Eligible, on time |
| DH02 | North | 2026-11-18 18:00 | 2026-11-18 19:30 | No | Eligible, late |
| DH03 | North | 2026-11-20 18:00 | Not yet at cutoff | No | Eligible, not delivered |
| DH04 | South | 2026-11-21 18:00 | 2026-11-21 18:00 | No | Eligible, on time (at exact deadline) |
| DH05 | South | 2026-11-22 18:00 | — | Yes | Excluded from denominator |

The example week is the interval **[2026-11-16 00:00, 2026-11-23 00:00)** in Vietnam time. Suppose data is closed at **2026-11-25 00:00** (48 hours after week end) and the event source has been reconciled.

| Region | Eligible orders (N) | On-time orders (T) | OTD rate |
| --- | ---: | ---: | ---: |
| North | 3 | 1 | 33.33% |
| South | 1 | 1 | 100.00% |
| Overall | 4 | 2 | 50.00% |

The overall rate is calculated as **2 / 4 = 50%**, not the simple average of 33.33% and 100%. When rolling up groups, you must **sum numerators and denominators first**, then divide; averaging regional rates introduces distortion because regions have different volumes.

### 3.3. What Readers Are Permitted to Infer

The result “North achieved 33.33%” means **1 out of 3 eligible orders due in the week, belonging to North, was delivered no later than the promised deadline** according to data at cutoff time. It does **not** automatically mean that only 33.33% of completed deliveries were on time, nor does it measure the rate of orders created during the week or prove the root cause of late deliveries.

When presenting to decision-makers, always include $N$ and $T$. A 50% rate from two orders carries very different certainty and analytical priority than 50% from tens of thousands of orders. Counts of late orders, undelivered orders, and excluded data rates may be added for context, but those fields must have their own definitions and must not be inferred from OTD alone.

## 4. From Business Definition to Output Contract

An output row can be described with the following fields:

| Field | Type / meaning | Constraints |
| --- | --- | --- |
| `week_start` | Monday starting the week, in `Asia/Ho_Chi_Minh` | Uses consistent interval truncation rules |
| `week_end_exclusive` | Following Monday, excluded from the week | `week_end_exclusive > week_start` |
| `region` | Normalized region code | Must belong to the valid region code catalog |
| `eligible_orders` | Count of eligible orders | Integer ≥ 0 |
| `on_time_orders` | Count of on-time orders | `0 <= on_time_orders <= eligible_orders` |
| `on_time_rate_pct` | `100 × on_time_orders / eligible_orders`, rounded to 2 decimals | `NULL` when `eligible_orders = 0`; otherwise from 0 to 100 |
| `as_of` | Data cutoff timestamp used to compute this report version | Explicit time zone, never silently altered |
| `result_version` | Result version at the `as_of` point | Increments/changes when revised figures are published |
| `quality_status` | Data quality check status | E.g., `complete`, `provisional`, `blocked`; define each value |

The **result key** can be `(week_start, region, result_version)`. If the UI only permits one current version per week and region, the rule for selecting the latest version must be published. For a region with no orders in the week, the contract must choose one of two behaviors: emit no row, or emit a row with `eligible_orders = 0` and `on_time_rate_pct = NULL`. Never display `0%` as if there were orders and none were on time.

Invariants that should be verified automatically:

- No two output rows share the same key; no `order_id` is counted twice within a group.
- All time filters use the same time zone and **[start, end)** interval.
- `0 <= T <= N`; counts are non-negative; the rate matches the two counts within rounding tolerance.
- The sum of $N$ and $T$ across regions equals the overall $N$ and $T$ when the region catalog is exhaustive and groups are disjoint.
- Schema errors, missing deadlines, unknown region codes, and missing source data must have a documented handling policy (reject, quarantine, or mark incomplete) and never silently distort the rate.

## 5. Designing Processing Steps According to the Contract

From the definition above, the pipeline can be organized as follows:

1. **Read and normalize**: validate schema, `order_id`, region code, timestamps as `Instant`, and time zone rules; verify deadline commitments and cancellation flags.
2. **Deduplicate and resolve state**: identify events sharing the same `event_id`; determine the effective delivery completion time for each `order_id` according to business rules, including correction events.
3. **Join**: match one normalized order record with its corresponding delivery state by `order_id`. Verify a one-to-one relationship at order level after event resolution to avoid row multiplication from one-to-many joins.
4. **Filter**: select orders whose `promised_at` falls within the week interval and were not canceled before pickup. Undelivered orders must remain in the intermediate result.
5. **Transform**: compute the flag `is_on_time = (delivered_at exists and delivered_at <= promised_at)`.
6. **Group and aggregate**: group by week and region; count eligible orders and sum on-time flags.
7. **Verify and emit**: check invariants, source counts, and completeness, then emit with `as_of`, `result_version`, and `quality_status`.

### Illustration with Java Collections and Stream API

The following code computes one week from a list that is **already normalized, deduplicated, joined, and closed at the same `as_of` point**. Each `Order` represents a unique `order_id`; `region` and `promisedAt` are valid. `deliveredAt` may be `null` when not yet delivered. Cancellation and time rules match the example above.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.*;
import java.util.*;
import java.util.stream.Collectors;

public class OnTimeDelivery {
    public record Order(
            String orderId,
            String region,
            Instant promisedAt,
            Instant deliveredAt,
            boolean canceledBeforePickup) {}

    public record Kpi(
            long eligibleOrders,
            long onTimeOrders,
            BigDecimal onTimeRatePct) {}

    public static Map<String, Kpi> calculate(
            List<Order> normalizedOrders, LocalDate weekStart) {

        if (weekStart.getDayOfWeek() != DayOfWeek.MONDAY) {
            throw new IllegalArgumentException("weekStart must be Monday");
        }

        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        Instant from = weekStart.atStartOfDay(zone).toInstant();
        Instant until = weekStart.plusDays(7).atStartOfDay(zone).toInstant();

        Map<String, List<Order>> byRegion = normalizedOrders.stream()
                .filter(o -> !o.canceledBeforePickup())
                .filter(o -> !o.promisedAt().isBefore(from)
                          && o.promisedAt().isBefore(until))
                .collect(Collectors.groupingBy(
                        Order::region, TreeMap::new, Collectors.toList()));

        Map<String, Kpi> result = new LinkedHashMap<>();
        byRegion.forEach((region, orders) -> {
            long eligible = orders.size();
            long onTime = orders.stream()
                    .filter(o -> o.deliveredAt() != null
                              && !o.deliveredAt().isAfter(o.promisedAt()))
                    .count();

            BigDecimal rate = eligible == 0 ? null
                    : BigDecimal.valueOf(onTime)
                        .multiply(BigDecimal.valueOf(100))
                        .divide(BigDecimal.valueOf(eligible),
                                2, RoundingMode.HALF_UP);

            result.put(region, new Kpi(eligible, onTime, rate));
        });
        return result;
    }
}
~~~

**Scope boundary of the code example:** The method only computes over a properly prepared snapshot. Deduplication by `event_id`, selecting valid delivery completions, verifying no duplicate `order_id`s, handling missing `promisedAt` or `region`, joining, and version management must all be completed **before calling it**. The method returns regions with at least one eligible order; if the product requires all regions including empty groups, join with the region catalog and set the rate of empty groups to `NULL`.

A common mistake is writing directly “count successful delivery events in the week / count delivery events in the week”. That calculation measures **delivery events**, by **delivery occurrence time**, and typically drops undelivered orders; therefore it does not satisfy the **orders due** rate contract in this example.

## 6. When Implementing with Batch, Streaming, or Distributed Processing

**Batch** fits closed weekly reports: read inputs from the same `as_of` cutoff, process, validate, and emit a single version. Store report period parameters and source versions to reproduce results on rerun. If late events change the data, publish a traceable revision rather than silently overwriting old numbers.

**Streaming** fits intra-week monitoring, though the metric will change as new delivery events arrive. State must be maintained per `order_id` (promised deadline, cancellation status, valid delivery event), distinguishing **event time** and **processing time**, windowing by `promised_at`, and defining how long late events are accepted. While a window is not yet closed, label it **provisional**; a watermark or 48-hour delay is a closing policy, not absolute proof that the source is completely exhaustive. Events arriving after cutoff revise results according to the published correction policy.

**Distributed processing** must preserve the semantic of counting each `order_id` exactly once despite data partitioning and retries. You can partition event state by `order_id` first, then aggregate by `(week, region)`. When sinks slow down, apply backpressure and bound state memory; on failures or reprocessing, use checkpoints, event keys, and idempotent sinks to prevent double counting. Never solve these operational concerns by altering the business formula.

Across all three execution models, the same snapshot and the same rule set must yield the **same $N$, $T$, and rate**. Differences in freshness, provisional status, or revisions must be captured in output metadata.

## 7. Testing Semantic Correctness Before Acceptance

The test suite must verify more than whether the function runs; each test case should map to a business rule:

| Scenario | Expected result |
| --- | --- |
| `promised_at` equals week start | Included in that week |
| `promised_at` equals next week start | Not in previous week; belongs to next week |
| `delivered_at` equals `promised_at` | On time |
| `delivered_at` one second after `promised_at` | Late |
| Order undelivered at `as_of`, source confirmed complete | In denominator, not in numerator |
| Order canceled before pickup | Excluded from both numerator and denominator |
| One delivery event re-emitted multiple times | Only one order counted |
| Join produces two records for the same `order_id` | Error raised or re-normalized; never counted twice |
| Missing `promised_at` or invalid region | Routed to error handling per policy; never silently dropped |
| A region has zero eligible orders | No row emitted or `NULL` rate returned per chosen contract |
| Late delivery event arrives after publication | Handled per policy by publishing a revised version |
| Rolling up two regions of different sizes | Sum $N$ and $T$ before calculating overall rate |

**Self-check exercise:** Region A has 2 orders due, both delivered on time; Region B has 8 orders due, 1 delivered on time. What is the overall rate? By the contract, $N = 2 + 8 = 10$ and $T = 2 + 1 = 3$, so the overall rate is **30.00%**. The simple average of 100% and 12.50% is 56.25%, which does not reflect the 10 orders measured.

Before moving to technical design, the business owner and data team should jointly confirm:

- The consumer and the supported decision are clear.
- The counting unit, population, time boundary, and data sources are verifiable.
- The formula, exclusion rules, handling of missing/duplicate/late data, and zero-denominator case are agreed upon.
- The output schema conveys **value, meaning, scope, cutoff time, version, and quality**.
- The example test suite includes valid, invalid, boundary, and error records with concrete expected outcomes.

Once these points are locked in, implementation choices—such as Stream filtering, joins, `groupBy`, window design, state management, or pipeline verification—all have a clear benchmark to validate against: **the returned result must accurately answer the agreed business question**.
