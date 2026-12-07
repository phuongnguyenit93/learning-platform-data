# Operator Precedence, Parentheses, and Reading Long Expressions

## 1. Why Does Operator Precedence Matter in PromQL?

In the `OBSERVABILITY_METRICS_PROMETHEUS` module, PromQL is the query layer over time-series data collected by Prometheus via scraping, service discovery, and relabeling, then stored in TSDB. Queries appear in Grafana dashboards, recording rules, alerting rules, or cardinality and performance investigations. **Writing a syntactically valid expression does not guarantee it calculates the intended business metric.**

For instance, using the same three arithmetic operands, these two expressions have completely different meanings:

```promql
10 + 6 / 2
```

```promql
(10 + 6) / 2
```

The first evaluates to **13** because division runs before addition; the second evaluates to **8** because parentheses force addition first. On operational metrics, misplacing parentheses can distort HTTP error ratios, response latencies, or alert thresholds while still rendering a plausible-looking chart.

This lesson belongs to the **PromQL Basics** chapter and focuses on three skills:

1. **Recognizing precedence and associativity** of PromQL operators.
2. **Reading multi-layered expressions** combining selectors, range vectors, `rate()`, aggregations, arithmetic/comparison operators, and vector set operations.
3. **Using parentheses and test values** to prove a query's meaning, especially when combining instant vectors with differing labels.

After this lesson, you will be able to read and write queries for error ratios, request rates, and p95 histograms; explain why results turn empty or anomalous; and communicate query logic clearly for peer review before deploying alerts.

## 2. Two Kinds of Brackets—and Data Types—to Distinguish

Before discussing precedence, identify the basic syntactic building blocks:

| Syntax | Example | Role |
| --- | --- | --- |
| `{...}` | `http_requests_total{job="api",code=~"5.."}` | Selects series via **label matchers**; not grouping parentheses |
| `[...]` | `http_requests_total[5m]` | Builds a **range vector** of samples over a time window |
| `(...)` after function name | `rate(http_requests_total[5m])` | Holds function arguments; evaluated before passing to function |
| `(...)` after aggregation | `sum by (job) (rate(...))` | Wraps input expression to the aggregation |
| `(...)` around expressions | `(A + B) / C` | **Groups** subexpressions to alter or clarify evaluation order |
| `on(...)`, `ignoring(...)` | `A / on(job) B` | Picks **vector-matching labels** for binary operators; not grouping parentheses |
| `[range:step]` | `(sum(rate(...)))[30m:1m]` | **Subquery** with explicit window and resolution |

PromQL has multiple result types:

- **Scalar:** a single numeric value at evaluation time, e.g., `2` or `5 / 2`.
- **Instant vector:** a set of series, each contributing one sample at evaluation time, e.g., `up{job="api"}`.
- **Range vector:** a set of sample sequences over a time interval, e.g., `http_requests_total[5m]`; functions like `rate()` require this type.
- **String:** present in the language and suitable function arguments; cannot be used arbitrarily in arithmetic.

Most operational queries start with a range vector (5-minute counter window), convert it into an instant vector via `rate()` or `increase()`, and then group/calculate with aggregations and binary operators. A **vector is not a scalar**: when adding, dividing, or comparing two vectors, PromQL must also **match series labels**.

## 3. Binary Operator Precedence Table

According to Prometheus documentation, **binary operators** follow precedence from **highest to lowest**:

| Order | Operators | Meaning / Example |
| ---: | --- | --- |
| **1 — highest** | `^` | Exponentiation, `2 ^ 3` = 8 |
| **2** | `*`, `/`, `%`, `atan2` | Multiplication, division, modulo, trigonometric `atan2` |
| **3** | `+`, `-` | Addition and subtraction |
| **4** | `==`, `!=`, `<=`, `<`, `>=`, `>` | Comparison (filters by default; use `bool` for 0/1) |
| **5** | `and`, `unless` | Set intersection and difference on instant vectors |
| **6 — lowest** | `or` | Set union of instant vectors |

**Remember three rules:**

1. Operators in **higher-precedence rows** bind first; e.g., `a + b * c` equals `a + (b * c)`.
2. Operators at the **same precedence level** are normally **left-associative**, e.g., `20 / 5 * 2` = `(20 / 5) * 2` = **8**.
3. **Exception: `^` is right-associative**, so `2 ^ 3 ^ 2` = `2 ^ (3 ^ 2)` = **512**, not `(2 ^ 3) ^ 2` = 64.

These rules apply to binary operators. **Grouping parentheses evaluate explicitly before outer operators**. Unary `-` (such as `-5`) also exists; do not equate it with binary subtraction `a - b`. When expressions combine unary signs and exponentiation, add parentheses so readers never have to guess.

### 3.1. Arithmetic Comparison Examples

| Expression | Proper Grouping | Value |
| --- | --- | ---: |
| `2 + 3 * 4` | `2 + (3 * 4)` | 14 |
| `(2 + 3) * 4` | Add first due to parentheses | 20 |
| `20 / 5 * 2` | `(20 / 5) * 2` | 8 |
| `20 / (5 * 2)` | Multiply denominator first | 2 |
| `10 - 3 - 2` | `(10 - 3) - 2` | 5 |
| `10 - (3 - 2)` | Subtract inside parentheses first | 9 |
| `2 ^ 3 ^ 2` | `2 ^ (3 ^ 2)` | 512 |
| `(2 ^ 3) ^ 2` | Left parentheses first | 64 |
| `5 + 6 / 2 > 7` | `(5 + (6 / 2)) > 7` | Comparison true |

**Scalar comparison note:** in PromQL, comparing two scalars requires `bool`, e.g., `(5 + 6 / 2) > bool 7` returns `1`. The last row of the table **illustrates mathematical meaning**, not a valid standalone scalar–scalar PromQL query to copy-paste as-is.

### 3.2. Do Not Treat the Precedence Table as a Universal Shortcut

Not every operator works on every type:

- `and`, `or`, `unless` are **set operators on instant vectors**, not scalar boolean `&&`, `||` operators as in general programming languages.
- `^`, `*`, or `/` with native histograms follow specific rules and can be invalid in some combinations; arithmetic examples here focus mainly on **float samples** and scalars.
- Modifiers `on(...)`, `ignoring(...)`, `group_left`/`group_right` attach to a **single binary operator**, not a precedence tier substituting for parentheses.

## 4. Reading Long Arithmetic Expressions Inside-Out

Consider a common dashboard query:

```promql
sum(rate(http_requests_total{job="checkout",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{job="checkout"}[5m]))
* 100
```

Read in order:

1. `http_requests_total{job="checkout",code=~"5.."}[5m]`: locate HTTP 5xx response counter series over 5 minutes.
2. `rate(...[5m])`: estimate **error requests per second** for **each series**, handling observed counter resets.
3. Numerator `sum(...)`: sum error rates across instances, methods, routes, and other labels.
4. Denominator `sum(rate(http_requests_total{job="checkout"}[5m]))`: sum **all request** rates for the same job.
5. `/` runs first yielding **error ratio** 0–1; since `/` and `*` share precedence, evaluation runs left-to-right.
6. Multiplying by `100` converts to percentage. Value 5 means **5%**, not 0.05%.

You can write this more clearly as:

```promql
(
  sum(rate(http_requests_total{job="checkout",code=~"5.."}[5m]))
  /
  sum(rate(http_requests_total{job="checkout"}[5m]))
)
* 100
```

These parentheses are syntactically optional, yet let code reviewers immediately see **"ratio first, then convert to %"**.

### 4.1. One Pair of Parentheses Changes the Meaning Drastically

**Correct:**

```promql
(
  sum(rate(http_requests_total{code=~"5.."}[5m]))
  /
  sum(rate(http_requests_total[5m]))
) * 100
```

**Wrong if aiming for percentage:**

```promql
sum(rate(http_requests_total{code=~"5.."}[5m]))
/
(
  sum(rate(http_requests_total[5m]))
  * 100
)
```

Suppose error rate is **5 requests/second** and total is **100 requests/second**:

| Calculation | Result | Interpretation |
| --- | ---: | --- |
| `(5 / 100) * 100` | 5 | **5%** correct |
| `5 / (100 * 100)` | 0.0005 | Not the intended percentage |

Using small numbers, test via standalone scalar queries:

```promql
(5 / 100) * 100
```

```promql
5 / (100 * 100)
```

Producing a valid numeric output does not prove business logic is valid.

### 4.2. How to Write an Alert for "Above 5%"

An alert expression usually compares the **0–1** error ratio against threshold **0.05**:

```promql
(
  sum(rate(http_requests_total{job="checkout",code=~"5.."}[5m]))
  /
  sum(rate(http_requests_total{job="checkout"}[5m]))
) > 0.05
```

Comparison has **lower** precedence than division, so outer parentheses are optional, yet keeping them clarifies that the threshold applies **to the whole ratio**, not one side alone. The ratio is meaningful only when both sides have consistent data and a valid denominator; a zero denominator or missing series cannot automatically be read as "0% errors".

## 5. Difference Between `a + b / 2` and `(a + b) / 2`

A common dashboard mistake:

```promql
avg_over_time(cpu_usage_ratio{instance="a"}[5m])
+
avg_over_time(cpu_usage_ratio{instance="b"}[5m])
/ 2
```

Do not assume this means "average of two instances"! By operator precedence, it parses as:

```text
a + (b / 2)
```

not `(a + b) / 2`. Worse, because `a` and `b` are **instant vectors with distinct `instance` labels**, vector–vector addition **has no label-matching pairs** and returns an empty vector. To average across two instances, the accurate and concise query is usually:

```promql
avg(
  avg_over_time(cpu_usage_ratio{instance=~"a|b"}[5m])
)
```

`avg()` here computes the mean of the **two time-averaged series currently present**, not a weighted average by requests or resource capacity. When one instance lacks samples, the number of series entering `avg()` changes. If that metric does not exist in your environment, substitute your real metric name.

### 5.1. Sanity-Checking Operators and Labels

Suppose at the same timestamp:

```text
cpu_usage_ratio{instance="a"} 0.20
cpu_usage_ratio{instance="b"} 0.80
```

The average of both instances is `(0.20 + 0.80) / 2 = 0.50`. Meanwhile, `0.20 + 0.80 / 2 = 0.60`, wrong due to missing parentheses. Vector addition like:

```promql
cpu_usage_ratio{instance="a"} + cpu_usage_ratio{instance="b"}
```

does not automatically sum 0.20 and 0.80: **the two label sets differ**, so default matching finds no pairs. This highlights the difference between operating on two scalars vs. two instant vectors.

## 6. Comparisons: **Filter** by Default, Not Returning 0/1

For instant vectors with float samples, comparison operators filter out series failing the condition and keep passing ones. `bool` switches this behavior to return 0/1 for comparable pairs.

Suppose:

```text
up{job="api",instance="a"} 1
up{job="api",instance="b"} 0
up{job="api",instance="c"} 1
```

**Filter failing targets:**

```promql
up{job="api"} == 0
```

Returns only `instance="b"` with **its original value 0**. To produce a 0/1 flag vector:

```promql
up{job="api"} == bool 0
```

Here `a` and `c` get 0, while `b` gets 1. However, **a target missing from the start does not become 0**; `bool` never invents targets not discovered by service discovery.

**Note:** for scalar–scalar comparisons, PromQL requires `bool`:

```promql
5 > bool 3
```

returns scalar `1`. Conversely, `5 > 3` is not valid PromQL scalar comparison syntax.

### 6.1. Comparison and Arithmetic Are Different Kinds of Operations

Consider:

```promql
rate(http_requests_total{job="api"}[5m]) * 60 > 100
```

It groups as:

```text
(rate(...) * 60) > 100
```

This filters series exceeding **100 requests/minute**. Conversely:

```promql
rate(http_requests_total{job="api"}[5m]) * (60 > bool 100)
```

evaluates the parenthesized part to **scalar 0**, then multiplies the entire vector by 0; it is no longer a traffic filter. Parentheses can alter **the result type** of a subexpression, not just arithmetic order.

## 7. `and`, `unless`, `or`: Vector Set Operators

These three operators **do not replace** numeric boolean `AND`/`OR` as in SQL or JavaScript. They perform set operations based on **presence/absence of elements with matching label sets**:

- `A and B`: keeps elements from `A` that have a matching element in `B`.
- `A unless B`: keeps elements from `A` that have **no** matching element in `B`.
- `A or B`: keeps elements from `A` and adds elements from `B` with no matching element in `A`.

The **original left-side value** is preserved by `and` and `unless`; `or` never sums matching values. To control which labels participate in matching, use `on(...)` or `ignoring(...)`.

### 7.1. Precedence Between Set and Comparison Operators

By the precedence table, **comparison binds tighter than `and`/`unless`**, and **`and`/`unless` bind tighter than `or`**.

Example:

```promql
up{job="api"} == 0 and on(instance) maintenance_mode == 0
or on(instance) custom_alert_condition
```

Groups as:

```promql
(
  (up{job="api"} == 0)
  and on(instance)
  (maintenance_mode == 0)
)
or on(instance)
custom_alert_condition
```

Here `maintenance_mode == 0` **filters** series whose value is 0. Next, `and` matches on `instance` and retains DOWN series on instances with `maintenance_mode` equal to 0. Finally, `or` appends `custom_alert_condition` elements not already covered on the left.

**Read carefully:** `maintenance_mode` and `custom_alert_condition` are illustrative metric names, not built-in Prometheus metrics. If an element on the right branch has value 0 yet **is present**, set operators still count it as present. To select only an active state, add an explicit filtering comparison like `custom_alert_condition == 1`.

### 7.2. Moving Parentheses Changes the Result Set

Suppose `A`, `B`, `C` are instant vectors; compare:

```promql
A or B and C
```

Equivalent to:

```promql
A or (B and C)
```

**Not** equivalent to:

```promql
(A or B) and C
```

If an element appears in `A` yet not in `C`, the first query keeps it (because `A` is a branch of `or`); the second drops it because `(A or B)` must also match `C`. When building compound alert conditions, always wrap branches in explicit parentheses rather than relying on memorized precedence.

### 7.3. `and` and `unless` Share the Same Precedence Tier

Equal-tier operators normally associate left-to-right:

```promql
A and B unless C
```

groups as:

```promql
(A and B) unless C
```

If you intend to exclude `C` from `B` before intersecting with `A`, write:

```promql
A and (B unless C)
```

## 8. Label-Matching Rules When Operands Are Instant Vectors

A bug often blamed on "wrong operator precedence" is actually **vector matching**. Example:

```text
http_requests_total{job="api",instance="a",code="200"} ...
http_requests_total{job="api",instance="a",code="500"} ...
```

After `rate()`, the two sides may carry differing labels. Binary `+` or `/` between vectors must pair matching elements; unmatched pairs yield no output. Parentheses alter grouping order only—they **never resolve label-set mismatches**.

### 8.1. Aggregate Before Dividing

For a service-wide error ratio:

```promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
```

Both sides become instant vectors keyed by `service`, matching per service when input labels are consistent. Missing error series for a service leaves that numerator element **absent**; division does not synthesize 0. If `service` is inconsistent across instances, fix instrumentation/relabeling first.

For a single service needing an overall scalar-like ratio:

```promql
sum(rate(http_requests_total{service="checkout",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
```

Both sides are single-element instant vectors after `sum` (with no labels), **not scalar literals**; dividing them pairs their empty label sets and produces the ratio.

### 8.2. `on(...)` and `ignoring(...)` Attach to the Adjacent Binary Operator

Suppose one side has `service` and `code`, while the other has only `service`. Division can use `ignoring(code)` or `on(service)` to specify matching labels:

```promql
sum by (service, code) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
on(service) group_left
sum by (service) (
  rate(http_requests_total[5m])
)
```

This is a **many-to-one** match: multiple left-side series (distinguished by `code`) divide by one right-side service total. `group_left` preserves the many-side series from the left. If you do not need breakdown by `code`, aggregating both numerator and denominator by `service` before dividing is simpler and less error-prone.

**Do not treat `group_left` as parentheses or an aggregation.** It only adjusts vector matching; "many-to-many matching not allowed" errors call for checking labels and cardinality rather than throwing in modifiers/parentheses blindly.

### 8.3. `rate()` Before `sum()` for Counters

Key rule:

```promql
sum by (job) (rate(http_requests_total[5m]))
```

Computes per-series counter rates first and then sums, allowing `rate()` to detect process resets accurately.

Never try "summing raw counters across instances first and taking rate afterward":

```text
rate(sum by (job) (http_requests_total)[5m])   // INVALID syntax
```

Beyond being invalid range-selector syntax after an aggregation, summing raw counters before computing rates risks masking individual instance resets. A subquery `(...)[5m:1m]` is syntactically valid, yet **valid syntax does not turn semantically wrong evaluation order into a right one**.

## 9. How to Read and Format a Very Long Expression

When a query spans several lines, read it as a **structural tree**, not character by character left-to-right. Suppose an alert must trigger when a service's HTTP 5xx rate exceeds 5% **and** total request rate is at least 10 requests/second:

```promql
(
  (
    sum by (service) (
      rate(http_requests_total{service="checkout",code=~"5.."}[5m])
    )
    /
    sum by (service) (
      rate(http_requests_total{service="checkout"}[5m])
    )
  ) > 0.05
)
and on(service)
(
  sum by (service) (
    rate(http_requests_total{service="checkout"}[5m])
  ) >= 10
)
```

Layer by layer:

1. **Selector:** `http_requests_total{service="checkout",code=~"5.."}` selects 5xx errors; the other selector picks total traffic.
2. **Range:** `[5m]` builds 5-minute range vectors.
3. **Function:** `rate()` computes per-series counter rates.
4. **Aggregation:** `sum by (service)` totals error rate and total traffic per service.
5. **Arithmetic:** `/` computes error ratio (0–1).
6. **Comparison:** `> 0.05` filters services over 5%, and `>= 10` filters services with at least 10 requests/second.
7. **Set intersection:** `and on(service)` keeps only services present in **both branches**.

```mermaid
flowchart TD
    A[HTTP 5xx counter / 5m] --> R1[rate per series]
    B[All HTTP counter / 5m] --> R2[rate per series]
    R1 --> S1[sum by service]
    R2 --> S2[sum by service]
    S1 --> DIV[error_rate = errors / total]
    S2 --> T[total >= 10]
    DIV --> C[error_rate > 0.05]
    C --> AND[and on service]
    T --> AND
    AND --> OUT[Services satisfying both conditions]
```

### 9.1. Rule Configuration and Time Behavior

An example alerting rule (YAML placed in the corresponding rule file):

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutElevatedErrorRate
        expr: |
          (
            (
              sum by (service) (
                rate(http_requests_total{service="checkout",code=~"5.."}[5m])
              )
              /
              sum by (service) (
                rate(http_requests_total{service="checkout"}[5m])
              )
            ) > 0.05
          )
          and on(service)
          (
            sum by (service) (
              rate(http_requests_total{service="checkout"}[5m])
            ) >= 10
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Checkout has high HTTP 5xx error rate"
```

`for: 10m` specifies how long the alert condition must stay active to transition to firing; it does not replace the `[5m]` PromQL range. Rule evaluation cadence follows `evaluation_interval`/rule group, not target scrape interval.

**Limitation:** This example assumes metrics carry `service`/`code` and traffic filtering is sufficient for the SLI. With zero requests, missing error series, or missed scrapes, the expression may be empty/undefined. Detecting **missing data or vanished targets** requires dedicated scrape/discovery alerts and explicit "no data" semantics; never automatically treat absence as 0.

### 9.2. Formatting Rules for Easy Review

- Indent each nested layer (`sum by(...)`, `rate(...)`, `histogram_quantile(...)`) consistently.
- Place **numerator and denominator in separate blocks**; wrap the entire fraction in parentheses if further operations follow.
- Wrap **both condition branches** in parentheses when combining with `and`/`unless`/`or`.
- State units and thresholds near the expression or in comments: ratio 0.05 means 5%; 10 requests/second differs from 10 requests/minute.
- When using `on(...)`/`group_left`, briefly document **which labels match** and why cardinality on both sides is safe.

## 10. p95 Histogram Example: Nested Parentheses Whose Order Cannot Change Arbitrarily

For a **classic histogram**, an expression for HTTP latency p95 by service:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Read inside-out:

1. `http_request_duration_seconds_bucket[5m]` is the range vector of bucket counters.
2. `rate(...[5m])` computes each bucket's rate per instance/label combination.
3. `sum by (service, le)` sums bucket rates while keeping **`service` and bucket boundary `le`**.
4. `histogram_quantile(0.95, ...)` interpolates the estimated 95th percentile from aggregated buckets.

**Common mistake:**

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

This drops `le` needed by classic histograms, removing the bucket structure required to compute quantiles. This is **not** an arithmetic precedence mistake, but a missing grouping label in aggregation. Tidy parentheses cannot compensate for dropping a required label.

Another distinction: native histograms have their own representation and aggregation syntax and may not expose `_bucket` series at all. Confirm the ingested metric type before copying queries across environments.

## 11. Brackets in Range Selectors, Subqueries, `offset`, and `@`

Time modifiers also appear in long queries and are not ordinary arithmetic grouping brackets.

**Range selector:**

```promql
rate(http_requests_total{job="api"}[5m])
```

`[5m]` attaches to **vector selector** `http_requests_total{job="api"}`, not to `rate()`'s output. `rate(...)`'s parentheses enclose its range-vector argument and return an instant vector.

**Subquery:** evaluates an instant-vector expression repeatedly over an interval:

```promql
max_over_time(
  (
    sum by (job) (
      rate(http_requests_total{job="api"}[5m])
    )
  )[30m:1m]
)
```

The parenthesized expression re-evaluates every `1m` across a `30m` window; `max_over_time` takes the maximum intermediate value. This differs from taking a range selector directly on the base metric.

**Offset** shifts sample lookup backward in time:

```promql
rate(http_requests_total{job="api"}[5m] offset 1h)
```

This takes a **5-minute range 1 hour before the evaluation timestamp**, not `rate(...)` scaled afterward. Example comparing current traffic against 1 hour ago:

```promql
sum(rate(http_requests_total{job="api"}[5m]))
/
sum(rate(http_requests_total{job="api"}[5m] offset 1h))
```

The **`@` modifier** pins evaluation time for a selector/subquery in supported Prometheus versions. It is neither multiplication nor grouping syntax. When using `@ start()`/`@ end()` in range queries, inspect time semantics and query steps carefully; while learning basic precedence, isolate time modifiers in separate checks.

Some modern Prometheus releases support **duration arithmetic**, e.g., `[5m * 2]` or `offset (1h / 2)`. These are operations on **durations** with version-specific syntax support. On older versions, write plain duration literals like `[10m]` or `offset 30m` for compatibility.

## 12. When Empty Results Have Nothing to Do with Parentheses

A PromQL expression accepted by the parser can still return empty due to:

| Symptom | Common Cause | How to Tell |
| --- | --- | --- |
| `sum(rate(...))` empty | Selector matches no series; new counter lacks samples | Query raw metric, check Targets and window |
| `A / B` empty | Two instant vectors lack matching labels | Query `A` and `B` separately, compare labels; check `on/ignoring` |
| `A > threshold` empty | All values fail the condition | Remove comparison to see real numbers |
| `A and B` empty | No matching labels or branch `B` filtered everything | Check each branch and matching keys |
| Ratio returns `NaN`/`+Inf` | Division by 0 or special float values | Inspect denominator, define "no traffic" |
| Query too slow | High cardinality, long range, or dense subquery | Check series count, duration, selector scope, consider recording rules |
| p95 missing or wrong | Dropped `le`, missing buckets, wrong histogram type | Check raw bucket series and grouping labels |
| Alert stays silent despite true point-in-time value | `for`, evaluation interval, intermittent data | Check alert state and rule evaluation history |

Another frequent mistake: running `sum(rate(...))` and assuming all service instances are healthy. An instance dropped from discovery may lack `up`, while surviving instances keep producing results. Monitor expected target counts and discovery state separately.

## 13. 6-Step Method to Read and Debug Complex Queries

1. **Mark outer branch splits.** Locate top-level `or` or `and`, or `/` between numerator and denominator. Use parentheses and indentation to clarify nesting.
2. **Inspect every selector and window.** Do metric names, `job`, `service`, label regexes, `[5m]`, `offset`, or subqueries match real data?
3. **Check data types.** Which functions take range vectors vs. return instant vectors? Did you compare two scalars without `bool`?
4. **Evaluate inner layers first.** Run `rate(...)`, `sum by(...)`, then numerator/denominator individually; cross-check against simple counts.
5. **Verify vector matching.** Do both vectors share matching labels? Are `on(...)` or `group_left` truly needed? Never add modifiers just to "silence errors" without understanding cardinality.
6. **Verify output semantics.** Is the result req/s, 0–1 ratio, %, seconds, or bytes? Does it behave cleanly on missing data, counter resets, or zero traffic?

Only after the expression is verified should you promote it into a recording rule or alert. Recording rules reduce repeated query cost, yet cannot fix faulty math or labels lost at ingestion.

## 14. Hands-On Self-Check Exercises

### 14.1. Exercise A — Evaluating Scalar Expressions

Without a calculator first, find the result and implicit grouping:

1. `3 + 4 * 2 ^ 3`.
2. `(3 + 4) * 2 ^ 3`.
3. `18 / 3 * 2`.
4. `18 / (3 * 2)`.
5. `2 ^ 3 ^ 2`.
6. `(2 ^ 3) ^ 2`.

**Answers:**

| # | Grouping | Result |
| ---: | --- | ---: |
| 1 | `3 + (4 * (2 ^ 3))` | **35** |
| 2 | `(3 + 4) * (2 ^ 3)` | **56** |
| 3 | `(18 / 3) * 2` | **12** |
| 4 | `18 / (3 * 2)` | **3** |
| 5 | `2 ^ (3 ^ 2)` | **512** |
| 6 | `(2 ^ 3) ^ 2` | **64** |

### 14.2. Exercise B — Fixing a Ratio Formula

Given:

```promql
sum(rate(http_requests_total{job="payments",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{job="payments"}[5m])) * 100
```

1. Does `* 100` apply to the ratio or the denominator?
2. Add parentheses to eliminate ambiguity.
3. Rewrite the expression as an alert when error ratio exceeds 2.5%, without multiplying by 100.

**Answer:** division and multiplication share precedence and associate left-to-right, so `* 100` applies **after division**. Write:

```promql
(
  sum(rate(http_requests_total{job="payments",code=~"5.."}[5m]))
  /
  sum(rate(http_requests_total{job="payments"}[5m]))
) * 100
```

Alert for ratio > 2.5%:

```promql
(
  sum(rate(http_requests_total{job="payments",code=~"5.."}[5m]))
  /
  sum(rate(http_requests_total{job="payments"}[5m]))
) > 0.025
```

### 14.3. Exercise C — Determining `and`/`or` Precedence

Suppose `A`, `B`, and `C` are instant vectors with matching-compatible labels:

```promql
A or B and C
```

1. What is the implicit grouping?
2. How should you write it if you want to keep elements of `A or B` that also have a matching element in `C`?

**Answer:** `A or (B and C)`. To filter both branches by `C`, write `(A or B) and C`.

### 14.4. Exercise D — Fixing Label-Mismatched Vectors

Given:

```text
api_errors_per_second{service="checkout",code="500"} 4
api_errors_per_second{service="checkout",code="503"} 1
api_requests_per_second{service="checkout"} 100
```

Write expressions for overall error ratio of `checkout` and per-`code` error ratio.

**Answer for overall ratio:**

```promql
sum by (service) (api_errors_per_second{service="checkout"})
/
sum by (service) (api_requests_per_second{service="checkout"})
```

Result: `(4 + 1) / 100 = 0.05`, or **5%**.

**Answer for per-code ratio (many-to-one):**

```promql
api_errors_per_second{service="checkout"}
/
on(service) group_left
api_requests_per_second{service="checkout"}
```

Results: code `500` is **0.04** (4%), code `503` is **0.01** (1%). In practice, verify all other labels and uniqueness on each side before using this join.

### 14.5. Exercise E — Writing a Readable Query

Given the requirement "alert when error rate exceeds 20 requests/second **or** error ratio exceeds 10% with at least 100 requests/second", build both branches with clear parentheses.

Illustrative answer:

```promql
(
  sum by (service) (
    rate(http_requests_total{service="checkout",code=~"5.."}[5m])
  ) > 20
)
or on(service)
(
  (
    (
      sum by (service) (
        rate(http_requests_total{service="checkout",code=~"5.."}[5m])
      )
      /
      sum by (service) (
        rate(http_requests_total{service="checkout"}[5m])
      )
    ) > 0.10
  )
  and on(service)
  (
    sum by (service) (
      rate(http_requests_total{service="checkout"}[5m])
    ) >= 100
  )
)
```

The left branch enforces **20 errors/second**. The right branch requires both ratio **> 10%** and total traffic **≥ 100 requests/second**. `or` sits at the top level because **either** condition suffices. Replacing `or` with `and` would make the alert dramatically stricter; removing parentheses could let precedence bind the traffic guard to the wrong branch unintentionally.

## 15. Conclusion and Checklist

Before putting a long PromQL query into a dashboard or alerting rule, verify:

| Check Question | What to Confirm |
| --- | --- |
| Which operator runs first? | `^` → `* / % atan2` → `+ -` → comparisons → `and/unless` → `or` |
| How do equal-precedence operators associate? | Left-to-right; **except `^` right-to-left** |
| Do parentheses convey intent? | Numerator/denominator, condition branches, unit scaling, and filters |
| What are the intermediate types? | Scalar, instant vector, or range vector; required function inputs |
| Do vectors match labels cleanly? | Matching `service/instance/code`; proper `on/ignoring/group_left` |
| Are counters handled safely? | `rate` before `sum`, avoiding masked per-instance resets |
| Are comparisons used accurately? | Filter by default; `bool` yields 0/1 for matched elements |
| Are ratios and units accurate? | 0.05 vs. 5%; requests/second vs. requests/minute |
| What happens on missing data? | Empty vector, no-data, zero traffic, counter resets, and vanished targets checked |

**Precedence decides how PromQL groups operations; data types and vector matching decide which series those operations produce results for.** Read long expressions along selector → range → function → aggregation → arithmetic → comparison → set operations, checking labels and units at every step. Use parentheses to communicate business intent clearly, even when the parser does not strictly require them.

### References

- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): precedence, associativity, `bool` comparisons, set operators, and vector matching.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, subqueries, `offset`, `@`, duration expressions, and basic syntax.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `increase()`, `histogram_quantile()`, and time-series functions.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): splitting complex expressions into periodically evaluated series.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): applying PromQL expressions to alerts and the `for` clause.
