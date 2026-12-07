# and, or, and unless in Set Operations

## Lesson Objectives

This lesson belongs to the **Vector Matching** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. In Prometheus operations, we frequently answer questions about **time series presence**, such as: “which instances have both HTTP metrics and Prometheus discovery?”, “which targets have at least one of two metrics?”, or “which targets are being scraped yet fail to emit a required metric?”

To do this, PromQL provides three **logical/set operators between two instant vectors**:

- **`and`**: intersection — keeps left-hand elements that have a matching right-hand element.
- **`or`**: union — keeps all left-hand elements, adding right-hand elements that do not match any left-hand element.
- **`unless`**: set difference — keeps left-hand elements that **do not** have a matching right-hand element.

Crucially, these operators check **existence and matching label sets**, rather than treating sample values as Boolean true/false. A sample with value `0` is still a present element. Results preserve the **value and labels of the chosen element**, rather than turning them into 1/0 like standard Boolean logic.

After this lesson, you will be able to:

1. Explain the data-type rule: `and`, `or`, `unless` apply only between **two instant vectors**, never directly on scalars or range vectors.
2. Predict the output of all three operations on a hypothetical dataset, including **labels**, **sample values**, metric names, and overlapping vs. non-overlapping cases.
3. Use `on(...)` and `ignoring(...)` to choose **matching keys**, without confusing them with aggregation modifiers `by`/`without`.
4. Understand why set operators allow **many-to-many matching** without requiring `group_left`/`group_right`.
5. Distinguish “no series,” “series with value 0,” “target `up=0`,” “stale metric,” and “undiscovered source.”
6. Write real-world queries for exporters, service discovery, Kubernetes, Spring Boot, Grafana, and recording/alerting rules, especially for filtering or supplementing series.
7. Use a self-contained lab built on `vector()` and `label_replace()` to verify semantics without deploying a separate app.
8. Analyze label cardinality, zero-fallback risks, and expressions that can mislead operators.

## 1. First: These Are Set Operators, Not Numeric Boolean AND/OR

In an instant query, the selector:

```promql
up{job="checkout"}
```

can return an **instant vector** with multiple time series, each carrying one sample at evaluation time:

```text
up{job="checkout",instance="checkout-a:8081"} 1
up{job="checkout",instance="checkout-b:8081"} 0
up{job="checkout",instance="checkout-c:8081"} 1
```

Here, **all three series exist** even though one has value `0`. A value of 0 for `up` indicates that target's scrape failed; it does not remove the element from the set.

Set operators process **two sets of elements**:

```mermaid
flowchart LR
    L["Left vector<br/>label sets + samples"] --> M{"Label matching<br/>default / on / ignoring"}
    R["Right vector<br/>label sets + samples"] --> M
    M --> A["and: left elements<br/>with match"]
    M --> O["or: all left<br/>+ unmatched right"]
    M --> U["unless: left elements<br/>without match"]
```

They do not:

- Add, subtract, multiply, or divide sample values.
- Automatically drop series because a value is 0, `NaN`, or negative.
- Require identical metric types before matching (values are not used for matching).
- Synthesize time series that never existed.
- Create 1/0 groups per `job` like the `group` aggregation.

If you need to check **values** before applying a set operator, build a filtered instant vector such as `up == 1`. Comparing `== 1` is a separate step, not the intrinsic meaning of `and`.

### 1.1. Input and Output Types

Per Prometheus rules, logical/set operators require:

```text
instant-vector  and     instant-vector
instant-vector  or      instant-vector
instant-vector  unless  instant-vector
```

Valid example:

```promql
up{job="checkout"} and up{job="checkout",env="prod"}
```

**Type-invalid** examples:

```promql
up and 1
up or vector(0)[5m]
up unless rate(http_requests_total[5m])[1m]
```

`up and 1` is invalid because the right side is a scalar. `vector(0)[5m]` is not a valid range selector on an arbitrary expression; and even if a range vector is built via proper subquery syntax, set operators still do **not** accept range vectors. The third example also attaches a range selector directly to an instant-vector function without valid subquery syntax. For practice, use only **two instant vectors**.

```promql
up and vector(1)
```

is **syntactically type-valid**, since `vector(1)` returns a single-element instant vector with an empty label set, yet default matching can produce an empty output because `up` series carry `job` and `instance`. Syntactic validity does not mean series will match.

### 1.2. Instant Vectors Are Not Range Vectors

`up[5m]` returns multiple historical samples per series. Set operators cannot process that entire history directly. You can produce an instant vector from a range function:

```promql
count_over_time(up[5m]) and on(job,instance) up
```

Here `count_over_time(...)` returns an instant vector of **sample counts over 5 minutes**. `and` checks whether a matching `up` element exists by labels, rather than comparing sample counts with `up` values. Checking `count_over_time(...) > 0` would be a separate filter step.

## 2. Baseline Dataset for Comparing All Three Operators

Consider two instant vectors at the **same evaluation timestamp**. They come from different metric names and have different labels.

**Left side L — cumulative HTTP requests:**

```text
http_requests_total{job="api",instance="api-a",env="prod",method="GET"} 100
http_requests_total{job="api",instance="api-b",env="prod",method="GET"} 0
http_requests_total{job="api",instance="api-c",env="prod",method="POST"} 50
```

**Right side R — scrape status of API targets:**

```text
up{job="api",instance="api-a",env="prod"} 1
up{job="api",instance="api-b",env="prod"} 0
up{job="api",instance="api-d",env="prod"} 1
```

Reference table:

| Key `job,instance` | In L? | L value | In R? | R value |
| --- | --- | ---: | --- | ---: |
| api, api-a | Yes | 100 | Yes | 1 |
| api, api-b | Yes | 0 | Yes | 0 |
| api, api-c | Yes | 50 | No | — |
| api, api-d | No | — | Yes | 1 |

L has `method`, while R does not. Therefore, to match by target identity, we use:

```promql
... and on(job, instance) ...
... or on(job, instance) ...
... unless on(job, instance) ...
```

`on(job,instance)` specifies the **two labels used to determine a match**. It is not a rename operation and does not strip other labels from set-operator output.

### 2.1. Why Not Just Write `L and R`?

Default matching requires matching label sets under PromQL vector matching rules. Here, L elements have an extra `method` label that R lacks, so they **do not match** without narrowing the matching labels.

Choose the right “join key”: `job,instance` is reasonable if one instance within a job uniquely identifies a target. In multi-cluster systems, an `instance` like `10.1.2.3:8080` can repeat across clusters; you may then need `cluster,namespace,job,instance`.

### 2.2. Reading Set-Operator Output

Except for specific matching and exclusion cases, set operators **copy the sample from the chosen side**, including its metric name and original label set:

- `and`: keeps **L's sample**, never R's value.
- `unless`: keeps **L's sample**, creating no new value.
- `or`: keeps all of L's samples first; takes R's sample only when **there is no match in L**.

It does not average 100 and 1 into 50.5, multiply 100×1, or treat `api-b`'s `http_requests_total` (value 0) as “absent.”

## 3. `and`: Label-Based Set Intersection

Basic syntax:

```promql
<left-instant-vector> and <right-instant-vector>
```

Using the dataset above:

```promql
http_requests_total{job="api"}
and on(job,instance)
up{job="api"}
```

Conceptual result:

```text
http_requests_total{job="api",instance="api-a",env="prod",method="GET"} 100
http_requests_total{job="api",instance="api-b",env="prod",method="GET"} 0
```

Why?

1. `api-a` in L matches `api-a` in R → keeps L's sample with value **100**.
2. `api-b` in L matches `api-b` in R even though R is `up=0` → keeps L's sample with value **0**.
3. `api-c` in L has no match → drops `api-c`.
4. `api-d` is only in R → `and` produces no output from R.

**`and` checks presence, not “health.”** Therefore, the expression above asks “which HTTP metrics have a corresponding `up` series?”, not whether targets are UP or DOWN.

### 3.1. Filtering by Both Presence and Value

To keep only HTTP metric series of targets with **successful** scrapes:

```promql
http_requests_total{job="api"}
and on(job,instance)
(up{job="api"} == 1)
```

Comparison `up == 1` **without `bool`** acts as a filter. On our dataset, R after filtering leaves `api-a` and `api-d`. Intersecting with L leaves only `api-a`:

```text
http_requests_total{job="api",instance="api-a",env="prod",method="GET"} 100
```

To get HTTP metrics of targets with **failed** scrapes:

```promql
http_requests_total{job="api"}
and on(job,instance)
(up{job="api"} == 0)
```

Now only `api-b` remains. In reality, a DOWN target may soon have no current HTTP metrics once stale, so this example operates on an illustrative snapshot; it does not guarantee every DOWN target retains application metrics to filter.

### 3.2. Swapping `and` Operands Changes Output

```promql
up{job="api"} and on(job,instance) http_requests_total{job="api"}
```

returns the **`up` series** of `api-a` and `api-b` with values **1** and **0**, rather than `http_requests_total` with values 100 and 0.

The matched key set may be identical, but **metric name, non-key labels, and sample values all come from L**. Thus, considering **full output**, `and` cannot be treated as a commutative numeric Boolean intersection.

### 3.3. Multi-Dimensional Filtering Application

If L has many HTTP series per target (differing `route`, `status`, `method`), while R has only one `up` per target:

```promql
rate(http_requests_total{job="api"}[5m])
and on(job,instance)
(up{job="api"} == 1)
```

Every HTTP rate series belonging to an UP target is preserved, not just one series per target. **Set matching allows multiple L elements sharing the same `job,instance` key**, without `group_left`.

This expression only filters series that `rate` could already compute; it does not recover missing data or fix scrape failures. Goals like “request rate while target is UP” should account for recently DOWN targets still having historical samples for `rate`, and note that filtering by current scrape status can hide useful forensic data.

## 4. `or`: Set Union Preferring Left Elements on Match

Syntax:

```promql
<left-instant-vector> or <right-instant-vector>
```

With the Section 2 dataset:

```promql
http_requests_total{job="api"}
or on(job,instance)
up{job="api"}
```

Conceptual result:

```text
http_requests_total{job="api",instance="api-a",env="prod",method="GET"} 100
http_requests_total{job="api",instance="api-b",env="prod",method="GET"} 0
http_requests_total{job="api",instance="api-c",env="prod",method="POST"} 50
up{job="api",instance="api-d",env="prod"} 1
```

`or` includes **all elements of L**, and adds R elements **that have no match in L**. For `api-a`/`api-b`, since L already matches, **values 1/0 from `up` in R are not used**.

### 4.1. `or` Does Not Add Two Vectors

A common misconception: if L has value 100 and R has value 1 on the same key, output is 101. **False.**

- `L + on(...) R`: is vector–vector **arithmetic**, summing sample values on match; it follows one-to-one/many-to-one rules.
- `L or on(...) R`: is **set union**, preferring L's sample on match and never adding values.

To compute arithmetic values across two label-matched sets, use an appropriate arithmetic operator and verify one-to-one or many-to-one cardinality. Never use `or` as an “additive merge.”

### 4.2. Swapping Sides Changes Which Source Takes Precedence

```promql
up{job="api"}
or on(job,instance)
http_requests_total{job="api"}
```

The result preserves **all `up` series** (`api-a`, `api-b`, `api-d`), and adds `http_requests_total` for `api-c`. For shared keys `api-a`/`api-b`, it now **keeps `up`'s samples**, because `up` is on the left.

This is why `or` is **not commutative in output values/labels**, even though the set idea “keys present on either side” overlaps.

### 4.3. `or` Is Commonly Used for Key-Based Fallbacks

For example, two metrics representing the same quantity during a migration period:

```promql
new_http_requests_per_second
or on(cluster,namespace,job,instance,route)
old_http_requests_per_second
```

When labels and **units** are truly compatible, this picks the new series where available and falls back to the old series by matching key where the new series is absent. This is a **presence-based fallback**, not a fallback when the new value equals 0.

**Risk:** if the new metric emits a legitimate 0, `or` keeps the new 0 and **does not** fall back to the old value. That matches semantics. If the new metric has broken instrumentation emitting 0, `or` cannot detect the business error on its own.

### 4.4. `or` Does Not Guarantee One Output Series per `on` Key

Suppose R has multiple series with the same `instance` yet different `route` values, while L has no series for that instance. All R series **with distinct full label sets** are added to the output.

`or on(instance)` only decides **whether R matches an element of L**; it does not perform `sum by(instance)` aggregation or prune differing-route R series when L has no match.

## 5. `unless`: Keep Left Elements Without a Right Match

Syntax:

```promql
<left-instant-vector> unless <right-instant-vector>
```

On the shared dataset:

```promql
http_requests_total{job="api"}
unless on(job,instance)
up{job="api"}
```

Conceptual output:

```text
http_requests_total{job="api",instance="api-c",env="prod",method="POST"} 50
```

Explanation:

- `api-a` and `api-b` appear on both sides under the key → excluded from L.
- `api-c` exists only in L → L's sample is kept intact.
- `api-d` exists only in R → absent, since `unless` only takes elements from L.

**Key point:** `unless` **excludes based on RHS presence**, not “subtract RHS value from L value.”

### 5.1. `unless` Is Not Equivalent to `!=`

```promql
http_requests_total != up
```

is a **value comparison** between two vectors (requiring valid matching). It is not the same as:

```promql
http_requests_total unless up
```

which ignores values and checks only for matches. For `api-a`, 100 != 1 so `!=` could keep the sample, whereas `unless` drops `api-a` because a matching RHS element exists.

### 5.2. Using `unless` to Detect Missing Required Metrics

Suppose job `checkout` has `up` targets, and every instance must also publish `jvm_memory_used_bytes`:

```promql
up{job="checkout"}
unless on(job,instance)
jvm_memory_used_bytes{job="checkout",area="heap"}
```

This returns `up` series for targets **lacking** any matching heap `jvm_memory_used_bytes` series at query time. It does not explain the cause (missing instrumentation, metric not yet emitted, scrape failure, relabeling, or label mismatch).

For an alert restricted to targets scraped successfully:

```promql
(up{job="checkout"} == 1)
unless on(job,instance)
jvm_memory_used_bytes{job="checkout",area="heap"}
```

This avoids reporting a DOWN target as “missing JVM metrics” merely because scraping failed. Still maintain a separate alert for `up==0`.

### 5.3. Swapping `unless` Sides Asks a Different Question

```promql
up{job="checkout"}
unless on(job,instance)
jvm_memory_used_bytes{job="checkout"}
```

asks “which targets are known to Prometheus yet lack JVM memory metrics?”

```promql
jvm_memory_used_bytes{job="checkout"}
unless on(job,instance)
up{job="checkout"}
```

asks “which live JVM metrics lack a matching `up` target on that key?” In many setups scraped metrics have `up`, though label mismatches, recording rules, federation, or historical data can produce orphans.

**`unless` is non-commutative.** Swapping sides flips which set is retained.

## 6. Quick Comparison Table on the Same Dataset

Using L = `http_requests_total` (`api-a`, `api-b`, `api-c`); R = `up` (`api-a`, `api-b`, `api-d`). All three operations use `on(job,instance)`.

| Expression | Keys appearing in output | Source of values/labels |
| --- | --- | --- |
| `L and on(job,instance) R` | a, b | L for a and b |
| `L or on(job,instance) R` | a, b, c, d | L for a/b/c; R for d |
| `L unless on(job,instance) R` | c | L for c |
| `R and on(job,instance) L` | a, b | R for a and b |
| `R or on(job,instance) L` | a, b, c, d | R for a/b/d; L for c |
| `R unless on(job,instance) L` | d | R for d |

Letters `a`, `b`, `c`, `d` abbreviate `api-a`, `api-b`, `api-c`, `api-d` above. Actual output element count can **exceed the number of keys** if a chosen side has multiple differently labeled series sharing one matching key.

### 6.1. Flowchart for All Three Operations

```mermaid
flowchart TD
    L["L: a, b, c"] --> M["Match key: job,instance"]
    R["R: a, b, d"] --> M
    M --> A["AND → a, b<br/>samples from L"]
    M --> O["OR → a, b, c from L<br/>+ d from R"]
    M --> U["UNLESS → c<br/>samples from L"]
```

### 6.2. Zero Values Do Not Decide Intersection/Union/Difference

In the dataset, `api-b` has `L=0` and `R=0`. Despite being 0:

- `and` **keeps** `api-b` because RHS has a series.
- `or` **keeps** `api-b` from L (0), not preferring R.
- `unless` **drops** `api-b` because RHS has a series.

This is a frequent bug when filtering `up` status or checking `*_info=1` metrics.

## 7. Choosing Matching Keys with `on(...)` and `ignoring(...)`

Set operators cannot combine sets accurately with the wrong matching key. Per Prometheus docs:

- `on(label1, label2, ...)`: uses only the **listed labels** for matching.
- `ignoring(label1, label2, ...)`: excludes the **listed labels** from matching, continuing to match all remaining labels.

Example:

```promql
http_requests_total
and on(job,instance)
up
```

uses only `job` and `instance` as the key, ignoring `route`, `status`, `method`, `env`, etc. during the **matching step**. Those labels still appear in the **output** because retained elements preserve their full source label set.

### 7.1. `on` Is Not Equivalent to `by`

```promql
http_requests_total and on(job,instance) up
```

keeps **each matched left-hand sample**, without collapsing them into one row per `(job,instance)`.

By contrast:

```promql
sum by (job,instance) (rate(http_requests_total[5m]))
```

is an aggregation, **merging** series across routes/statuses into one sample per key with data. `on` only selects labels **for checking matches between two vectors**, not for grouping.

For example, `api-a` has three HTTP series (two routes, two statuses):

```text
http_requests_total{job="api",instance="api-a",route="/pay",status="200"} 150
http_requests_total{job="api",instance="api-a",route="/pay",status="500"} 7
http_requests_total{job="api",instance="api-a",route="/cart",status="200"} 93
```

Right side has:

```text
up{job="api",instance="api-a"} 1
```

The query:

```promql
http_requests_total and on(job,instance) up
```

keeps **all three HTTP series**, with values **150, 7, 93**. It neither sums them into 250 nor picks one route.

### 7.2. `ignoring` Excludes Specific Labels from the Key

With two series differing only on `method`:

```text
http_requests_total{job="api",instance="a",method="GET"} 40
up{job="api",instance="a"} 1
```

assuming other labels align, you could write:

```promql
http_requests_total ignoring(method) and up
```

to avoid requiring `method` on RHS. Standard syntax places the modifier after the operator:

```promql
http_requests_total and ignoring(method) up
```

**Use the second line.** The `ignoring(method)` modifier must appear **after the `and` operator**, not between the left expression and the operator as on the first line.

Drawback of `ignoring`: if either side later gains differing labels like `cluster`, `region`, or `kubernetes_namespace`, matching can break again. `on(job,instance)` is usually more predictable once target identity is clear.

### 7.3. Overly Narrow Keys Produce Syntactically Valid Yet Wrong Results

The query:

```promql
http_requests_total
and on(job)
up
```

requires only **one** `up` series in `job="api"` to exist for **every HTTP series in that job** to match, including DOWN instances or instances removed from discovery that still have live metrics temporarily.

To match targets with identical identity, use:

```promql
http_requests_total
and on(cluster,namespace,job,instance)
up
```

provided **both sides genuinely carry** `cluster`, `namespace`, `job`, `instance`. Do not copy these four labels into every environment blindly if labels are missing or differ; inspect real data.

### 7.4. `on()` with an Empty List Is Powerful — and Risky

```promql
A and on() B
```

matches on **zero labels**. If B has at least one element, every element of A shares the empty key with B and **is kept**. If B is empty, A has no match and the output is empty.

Similarly:

```promql
A unless on() B
```

drops **all of A** whenever B has at least one sample, regardless of job/instance/cluster. This expresses a **global presence condition**, not a per-instance filter.

Use `on()` only when the intent is genuinely checking the presence/absence of **any element** of RHS globally. In multi-tenant/multi-cluster monitoring, misusing `on()` can wipe out data for every service.

### 7.5. Missing Labels and Empty-Valued Labels

During matching, missing labels or empty-valued labels can produce confusing behavior. For instance, one side lacks `namespace` while the other has `namespace=""`, or an application metric carries `service` while `up` was not relabeled similarly.

Do not rush to “fix with `on(instance)`.” First check:

```promql
count by (job,instance,namespace,service) (up)
count by (job,instance,namespace,service) (http_requests_total)
```

and inspect raw series labels in the Prometheus UI/API. If a label exists on only one side, standardize discovery/recording rules and then pick the exact matching key.

## 8. Many-to-Many Matching: Different from Arithmetic

A major advantage of **set operators**: they **can match multiple elements on both sides sharing the same matching key**. You do not need `group_left` or `group_right` when a side has multiple series.

### 8.1. Many-to-Many Example by Service

L has multiple HTTP metric series:

```text
http_requests_total{service="checkout",route="/pay",status="200"} 100
http_requests_total{service="checkout",route="/pay",status="500"} 5
http_requests_total{service="checkout",route="/cart",status="200"} 80
```

R has multiple health signals:

```text
health_check{service="checkout",check="db"} 1
health_check{service="checkout",check="queue"} 0
```

The query:

```promql
http_requests_total
and on(service)
health_check
```

keeps **all three HTTP series**, because at least one RHS series has `service="checkout"`. It does not multiply into six elements, does not require unique RHS, and **does not imply the service is healthy**: even `health_check=0` counts as present.

To keep series only for services with **at least one passing check**:

```promql
http_requests_total
and on(service)
(health_check == 1)
```

To keep a service only when **all checks pass**, aggregate/compare properly:

```promql
http_requests_total
and on(service)
(
  min by (service) (health_check) == 1
)
```

The last expression assumes `health_check` has only 0/1 samples, the expected check list is complete, and samples are fresh. It **cannot** detect a check that **should exist** yet was never instrumented. To verify check inventory, you need an expected-check list source.

### 8.2. Why Not Use `group_left`?

`group_left` and `group_right` enable **many-to-one/one-to-many matching for arithmetic, comparison, and trigonometric operators**, determining calculated values and output labels.

Set operators `and`, `or`, `unless` forbid these modifiers. They already operate under **presence-based many-to-many matching**, because they do not compute pairwise sample values.

**Invalid syntax/unsupported:**

```promql
http_requests_total
and on(service) group_left
health_check
```

**Valid:**

```promql
http_requests_total
and on(service)
health_check
```

If you need to attach `team` from `service_info` onto HTTP rates, that is **vector matching for enrichment**, not pure set intersection. Build an arithmetic join with `group_left(team)` ensuring one info series per key; another lesson covers that in depth.

### 8.3. `or` with Multiple Unmatched RHS Elements

With `or on(service)`, if L **has no series at all** for service `inventory`, while R has three `inventory` series differing by `check`, **all three RHS series** appear in the output. `or` does not merge them into one `service="inventory"` row.

To produce one representative row per service, **aggregate before or after** using `group by(service)(...)` or `count by(service)(...)` depending on the question. For recording rules or charts, note that aggregating strips target-distinguishing labels.

## 9. Precedence: `and` and `unless` Bind Tighter Than `or`

PromQL defines operator precedence. For the three operators here:

1. `and` and `unless` have the **same precedence**.
2. `or` has **lower precedence**.
3. Arithmetic/comparison operators normally evaluate **before** `and`/`unless`/`or`.
4. Operators at the same precedence (aside from language exceptions like `^`) associate **left to right**.

Example:

```promql
A or B and C
```

is parsed as:

```promql
A or (B and C)
```

not `(A or B) and C`.

Another expression:

```promql
A unless B or C
```

is parsed as:

```promql
(A unless B) or C
```

so `C` can still inject samples back into the output, even if you thought `C` was also being excluded.

When the intent is “keep A, excluding **both B and C**,” write:

```promql
A unless (B or C)
```

Similarly:

```promql
A and B unless C
```

evaluates left to right as:

```promql
(A and B) unless C
```

**In operational documentation, always use explicit parentheses** in compound expressions, especially when mixing set operators with comparisons and aggregations.

### 9.1. Mixing Comparison Filters with Set Operators

```promql
http_requests_total
and on(job,instance)
up == 1
```

By precedence, `up == 1` evaluates before `and`. Even so, writing:

```promql
http_requests_total
and on(job,instance)
(up == 1)
```

is easier for operators to read and clarifies the RHS filter.

With:

```promql
up{job="checkout"} == 0
or
absent(up{job="checkout"})
```

the left side returns down targets still present; the right side signals loss of the entire job. Note that **the two branches have different label sets and meanings**. Before putting this directly into an alert, review output labels and routing before treating it as one unified alert rule.

### 9.2. Simple Pattern Reference Table

| Intent | Expression |
| --- | --- |
| Keep A if B exists | `A and B` |
| Keep A if B does not exist | `A unless B` |
| Keep A, add B if missing from A | `A or B` |
| Keep A only when both B and C exist | `(A and B) and C` |
| Keep A absent from both B and C | `A unless (B or C)` |
| Combine A and B, then remove C | `(A or B) unless C` |
| Keep A if B exists, or add C | `(A and B) or C` |

These short examples assume default matching fits. In real systems, specify `on(...)`/`ignoring(...)` on **each operator**, as the matching key for `A and B` may differ from the key used with `C`.

## 10. Zero, `bool`, Staleness, and Special Values

### 10.1. “A Series with Value 0” Differs from “No Series”

If:

```text
up{job="api",instance="a"} 0
```

then:

```promql
up{job="api"} and on(job,instance) up{job="api"}
```

still returns sample 0, because both sides have an element with that key. No Boolean “0 AND 0 = 0” is evaluated: the result happens to be 0 only because **the left sample value is 0**.

Similarly:

```promql
up{job="api"} unless on(job,instance) up{job="api"}
```

returns empty because every element of L matches R, **not** sample value 0.

### 10.2. The `bool` Comparison Trap

Standard comparison:

```promql
up{job="api"} == 1
```

**filters out** `up=0` samples; remaining elements keep their original sample value (1).

`bool` comparison:

```promql
up{job="api"} == bool 1
```

retains both UP targets (value 1) and DOWN targets (value 0). Therefore:

```promql
http_requests_total
and on(job,instance)
(up == bool 1)
```

will keep HTTP series for **both UP and DOWN** targets as long as they still have `up` series. `and` inspects RHS presence, not RHS value=1.

**Correct when filtering UP targets:**

```promql
http_requests_total
and on(job,instance)
(up == 1)
```

### 10.3. `NaN` or `Inf` Is Still a Sample

If an instant vector holds float sample `NaN` or `+Inf`, set operators still decide by **label sets/presence**; they do not drop elements for having non-finite values.

To validate numeric quality, add an explicit filter matching sample type and goal rather than relying on `and`/`unless` as data-quality filters. The same applies to native histograms: set operators do not add or compare buckets.

### 10.4. Staleness and Lookback Alter Presence

A metric no longer emitted by an exporter, or a target removed from discovery, becomes **stale**. After that point, instant queries no longer return that series, even though historical samples remain in TSDB throughout retention.

Hence:

```promql
up{job="checkout"}
unless on(job,instance)
jvm_memory_used_bytes{job="checkout"}
```

can start returning a target when JVM memory metrics vanish from the instant vector. That **does not prove the JVM has zero memory**, only that Prometheus **sees no matching series at evaluation time**.

In a Grafana range query, each step evaluates presence separately. A sample can match at one step and vanish at the next; thus tables/graphs can appear and disappear rather than sloping smoothly to 0.

### 10.5. Do Not Equate “No RHS” with Healthy

`unless` only asks “is there no RHS sample matching the key?” RHS can be absent for many reasons:

- Target was never discovered by service discovery.
- Metric was never instrumented because the app has not received requests yet.
- Collector is off, exporter is down, or returns errors.
- Input selector has the wrong label name or namespace.
- Recording rule has not evaluated yet, has wrong group interval, or errored.
- Data is stale, scrape-delayed, or outside lookback.
- RBAC/network policy blocks Prometheus from scraping a source.

Therefore, alerts using `unless` should include a **target exists/UP condition** and a sensible `for` duration to reduce noise during deployments.

## 11. Distinguishing Set Operators from Arithmetic, Comparison, and Aggregation

| Goal | Right tool | Example |
| --- | --- | --- |
| Keep L only when key exists in R | `and` | `L and on(instance) R` |
| Take L, add R when key missing in L | `or` | `L or on(instance) R` |
| Keep L when key absent in R | `unless` | `L unless on(instance) R` |
| Add two values sharing a key | `+` (arithmetic) | `L + on(instance) R` |
| Keep only series with value > threshold | Comparison | `L > 10` |
| Emit 1 for each present group | `group` aggregation | `group by(job)(L)` |
| Count series per group | `count` aggregation | `count by(job)(L)` |
| Compute requests/second | `rate` then `sum` | `sum by(job)(rate(counter[5m]))` |
| Attach metadata labels to series | Arithmetic join + `group_left` as needed | `rate(metric[5m]) * on(instance) group_left(team) info` |

### 11.1. Output: Are Metric Names Preserved?

Unlike binary arithmetic which usually strips `__name__`, set operators preserve the **selected series**:

- `and` and `unless`: keep metric name, labels, and sample value from **L**.
- `or`: keeps samples from **L** and adds unmatched samples from **R**; thus output can contain **multiple distinct metric names**.

In some queries, a metric name may already have been stripped by a **sub-expression** evaluated before the set operator. Example:

```promql
rate(http_requests_total[5m])
or on(job,instance)
up
```

`rate(...)` returns an instant vector and typically retains the source metric name per function rules; however, if the left side is `sum by(job,instance)(rate(...))`, aggregation already stripped the metric name. Applying `or` preserves **whatever labels/values the left expression currently has**, without restoring the pre-aggregation metric name.

For recording rules, assign a clear `record` name whenever a consistent metric and unit are needed. **Never write a union of two differently unitized metrics directly** into an SLO recording rule.

### 11.2. Output Sample Values Do Not Indicate That a Match Condition Held

Example:

```text
L: requests_total{instance="a"} 100
R: up{instance="a"} 0
```

`L and on(instance) R` returns 100, not 0 or 1. Read `100` as L's cumulative requests, not a Boolean “true.” If you want to know which groups matched without needing source values, use `group by(instance)(L and on(instance) R)` (with proper matching) to emit 1 per present group.

### 11.3. Union Can Mix Units

```promql
process_resident_memory_bytes or up
```

can simultaneously return bytes and 0/1 states for unmatched series. The expression is syntactically valid yet **nonsensical** on a Grafana “MiB” axis, nor can it be treated as a single unified metric.

Use `or` as a fallback only when both sides measure the **same quantity, same unit, and same semantics**, or when you intentionally want a heterogeneous inventory table where each sample's source remains identifiable.

## 12. Operational Scenarios: Filtering Targets, Discovery Audits, and Required Metrics

### 12.1. Filtering Metrics to Only UP Targets

Suppose Prometheus scrapes Node Exporter across hosts, each target carrying `job`, `instance`, and `cluster`.

To keep filesystem series only for targets with `up=1`:

```promql
node_filesystem_avail_bytes{job="node-exporter"}
and on(cluster,job,instance)
(up{job="node-exporter"} == 1)
```

Each filesystem has `device`/`mountpoint`/`fstype`; `up` has one series per target. `on(cluster,job,instance)` lets all filesystem series of UP targets pass through.

**Limitation meaning:** when a target goes DOWN, the query stops showing filesystem metrics that may still exist in history. This filters by **current scrape status**, not proof that filesystems are safe. Incident-investigation dashboards often need **historical continuity**, so do not blindly add `and` filters to every panel.

### 12.2. Finding Pods in Kubernetes Inventory Without a Scrape Target

With **kube-state-metrics** and `kube_pod_labels` configured to expose `label_app`, you can select `checkout` Pods:

```promql
kube_pod_labels{
  namespace="payments",
  label_app="checkout"
}
unless on(namespace,pod)
up{job="spring-checkout",namespace="payments"}
```

This keeps **left-side Pod info series** lacking any `up` target with the same `namespace,pod`. It compares inventory against discovery:

- LHS represents Pods observed by `kube-state-metrics`.
- RHS represents targets scraped by Prometheus labeled with `namespace`/`pod`.
- `unless` returns LHS Pods with no matching target.

**Required assumptions:**

1. `kube-state-metrics` is deployed and scraped cleanly; `kube_pod_labels` actually exposes `label_app` per allowlist config.
2. Prometheus Operator/Kubernetes SD attaches `pod` and `namespace` to `up` for Spring Boot targets.
3. Inventory scope covers Pods *expected to be scraped*. A Pod that is unready, terminating, or intentionally lacks a metrics port can appear on LHS validly without RHS.
4. Additional phase/readiness/owner filters may be required to avoid false positives; exact label names depend on installation.

Do not blame Prometheus solely because the query returns results. It is a **candidate list to cross-check** against `ServiceMonitor`/`PodMonitor`, `EndpointSlices`, RBAC, and Kubernetes lifecycles.

### 12.3. Auditing Missing Metrics Only on Successfully Scraped Targets

A Java/Spring Boot service normally emits `jvm_memory_used_bytes` when Actuator/Micrometer is configured properly.

Query:

```promql
(up{job="spring-checkout"} == 1)
unless on(job,instance)
jvm_memory_used_bytes{job="spring-checkout",area="heap"}
```

Meaning: targets Prometheus scrapes successfully **yet lack a matching heap memory series**.

Possible causes:

- Missing registry/binder or metric not exported.
- Scrape path pointing to the wrong exporter/process.
- `metric_relabel_configs` accidentally dropping JVM metrics.
- `area`, `job`, or `instance` labels differ from expectations.
- Application or Micrometer upgrade renamed the metric.
- JVM memory series temporarily absent in the instant query.

If you want to inspect **all targets**, do not restrict to `up==1`, which intentionally drops DOWN targets. Monitor `up == 0` separately.

### 12.4. Detecting Stale Metrics Still Present After a Target Leaves Discovery

Suppose during a job migration, a recording rule or remote-read source still holds traffic metrics for a target while the main scraper job no longer discovers it:

```promql
legacy_service_requests_total
unless on(cluster,instance)
up{job="legacy-service"}
```

An output series indicates a traffic metric exists in queryable data without a matching `up`. It can stem from differing labels, rules evaluated from another source, or still-live historical data—not solely proof of an “orphaned” exporter.

**Do not treat `unless` as a way to scan all historical series in TSDB**; it examines only instant vector elements present at query evaluation time.

### 12.5. Distinguishing `up=0` from Absence

| Situation | `up` | Useful example query |
| --- | --- | --- |
| Target active, scrape succeeds | Sample 1 | `up == 1` |
| Target active, scrape fails | Sample 0 | `up == 0` |
| Target removed from discovery | May have no instant sample | Inventory `unless on(...) up` or `absent(up{...})` |
| Source metric missing while target UP | `up=1`, other metric empty | `(up==1) unless on(...) source_metric` |
| Metric still visible while target DOWN | Metric may linger in history window; instant metric can go stale | Inspect `up`, `timestamp`, and range data |

A target disappearing from discovery **does not necessarily produce `up=0`**, so a standalone `up == 0` alert can miss it. Likewise, `unless` **does not know the required target count** without an authoritative LHS inventory/metric.

## 13. `or` for Fallbacks: Handling Missing Data Without Fabricating Values

`or` is often used to pull a series from RHS when LHS is absent. This is useful yet makes it easy to mask “No data.”

### 13.1. Metric Rename During a Migration

An app renames a Counter from `old_checkout_requests_total` to `checkout_requests_total`. During rollout, some instances emit only the old name while others emit the new name.

Illustrative query:

```promql
rate(checkout_requests_total{service="checkout"}[5m])
or on(cluster,namespace,instance,route,status)
rate(old_checkout_requests_total{service="checkout"}[5m])
```

Provided **both metrics share identical semantics and units**, this prefers the new rate where matching series exist and supplements with the old rate where missing.

**Verify:** `cluster`, `namespace`, `instance`, `route`, `status` must have identical meanings on both sides; some setups use `code` instead of `status`, or lack `route`. `on(...)` does not rename labels. Too narrow a key drops routes; too broad a key fails fallback matching and overlaps series.

**Important:** Counter `rate` needs enough samples, so during startup a new metric may temporarily lack a rate. Falling back to the old metric while still emitted can help, or retain stale/wrong counts if the two systems measure different events. Plan to remove the fallback after migration.

### 13.2. `metric or vector(0)` Can Inject a Stray Series

Suppose:

```text
metric{instance="a"} 5
```

Query:

```promql
metric or vector(0)
```

returns both `{instance="a"} 5` and `{} 0` because `vector(0)` lacks `instance`, so it **does not match** L under default set matching.

This is not “use metric if present, else 0” **per instance**. It also plots an unlabeled ghost series in Grafana.

If L is already aggregated to a single **label-less** element:

```promql
sum(rate(http_requests_total[5m])) or vector(0)
```

then the fallback works as expected **globally**, because both sides have an empty label set when L has one element. Still distinguish “zero requests” from “missing metrics.”

### 13.3. `or on() vector(0)` Only Falls Back for the Entire Vector

Example:

```promql
metric or on() vector(0)
```

Because `on()` selects an empty matching key:

- If `metric` has **at least one element**, RHS matches and is not added; all of L is returned.
- If `metric` is **completely empty**, output returns `vector(0)` with empty labels.

This is useful for a global fallback value. It **does not** generate zeros for individual `instance`/`service` entries missing from L yet present in inventory.

Never use it to claim every instance actually measured zero.

### 13.4. Per-Service Fallback Requires a Baseline Set of Services

Suppose you want to plot **requests/s per service** and show zero only for services with at least one UP scrape target yet lacking an HTTP Counter rate:

```promql
sum by (service) (
  rate(checkout_http_requests_total[5m])
)
or on(service)
(
  0 * (
    sum by (service) (up{job="checkout"} ) > 0
  )
)
```

Explanation:

1. LHS computes requests/s by `service`.
2. RHS takes target `up`, sums by `service`, and keeps only groups **having at least one UP target** via `>0` without `bool`.
3. Multiplying by 0 creates **one zero sample** per RHS service.
4. `or on(service)` adds zero only for services **lacking a rate series** on LHS.

This is a conditional pattern, not a universal formula. It is valid only if **absent request rate while targets are UP means “no events yet”** by instrumentation design. If the metric is absent due to a bug/meter filter/dropped labels, the fallback masks the failure. Monitor metric presence separately.

Also, if LHS lacks `service` while RHS has it, the formula cannot repair the missing label. Standardize target labels first.

### 13.5. True Zero Differs from Absence

- LHS has sample `0` → `or` **keeps L's zero** on match. It does not replace zero with RHS.
- LHS has no sample → RHS can fill in if unmatched by any other L element on the chosen key.
- LHS has `NaN` or `Inf` → still a present element; `or` does not replace it.
- LHS has a native histogram sample → still present; RHS is not chosen for having a “better sample type.”

Avoid using `or` as a data-quality repair tool. Handle `NaN` or invalid histograms with dedicated checks and inspect warnings.

## 14. Alerts and Recording Rules: Preserving Branch Semantics

### 14.1. Exporter DOWN and Missing Required Metric Are Two Separate Alerts

Scrape failure alert:

```yaml
groups:
  - name: checkout-observability
    interval: 30s
    rules:
      - alert: CheckoutExporterScrapeFailed
        expr: up{job="spring-checkout"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Scrape failed: {{ $labels.instance }}"

      - alert: CheckoutJvmMetricsMissing
        expr: |
          (up{job="spring-checkout"} == 1)
          unless on(job,instance)
          jvm_memory_used_bytes{job="spring-checkout",area="heap"}
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Scraping {{ $labels.instance }} succeeds but JVM heap metrics are missing"
```

- The first rule checks targets **having `up`** whose scrapes fail.
- The second checks an expected metric only when the target is UP; adjust for Boot/Micrometer versions and metric emission behavior.
- Neither rule detects a target **that vanished completely from service discovery** without an external inventory source.

A third alert for a job that must have at least one target:

```yaml
- alert: CheckoutTargetsAbsent
  expr: absent(up{job="spring-checkout"})
  for: 2m
  labels:
    severity: critical
  annotations:
    summary: "No spring-checkout targets remain in Prometheus"
```

This is a **single-alert fragment** to place under `rules:` in an appropriate group, not a standalone YAML file. `absent` detects only loss of **all** targets matching the selector; it does not detect missing one out of N replicas.

### 14.2. When to Combine Conditions with `and`?

To alert only when business errors spike **and** source health is good:

```promql
(
  rate(checkout_business_errors_total{job="checkout"}[5m]) > 1
)
and on(job,instance)
(up{job="checkout"} == 1)
```

Meaning: keeps **left-hand error-rate series** exceeding 1 error/s whenever `up=1` exists for that target. Because the error-rate condition filters first, `and` operates on that filtered set L.

If an instance has multiple labels like `error_type`, `route`, multiple error elements can match one `up`. No `group_left` is needed. If the business rule targets **total service errors**, aggregate `sum by(service)(rate(...))` first and match against a health condition aggregated on the same `service` key.

### 14.3. `unless` Alerts Need a Reasonable Wait Time

During rollouts, a target may become `up=1` before emitting a metric created only on first event. An instantaneous `unless` alert causes false positives.

When defining required metrics:
- Prefer metrics **always emitted** (e.g., process/Actuator info) over Counters emitted only after the first request, where possible.
- Set `for` long enough for exporter/framework startup.
- Separate “target unscrapeable” from “required metric absent.”
- Cross-check inventory/labels when targets leave discovery.

### 14.4. Recording Rules Combining Unions Need Clear Units

A migration might define:

```yaml
groups:
  - name: checkout-migration
    interval: 30s
    rules:
      - record: checkout:requests_per_second:rate5m
        expr: |
          sum by (cluster,service) (
            rate(checkout_requests_total[5m])
            or on(cluster,service,instance,route,status)
            rate(old_checkout_requests_total[5m])
          )
```

This is an **illustrative pattern**, valid only when both Counters measure the same event type with compatible labels and units, and `sum` does not double-count due to overly narrow/broad matching. During dual-publishing, verify via per-instance queries that the union picks only one source per logical series.

Recording rules write new time series into TSDB: avoid using `or` to mix unrelated metrics, because once written under a new name, it becomes hard to tell a sample's true source without distinguishing labels.

### 14.5. Presentation in Grafana

`and`, `or`, or `unless` is re-evaluated at **every evaluation step** of a range query. When a series turns stale or a comparison switches state, elements appear and vanish over time.

This renders as **gaps**, not necessarily lines dropping to zero. Do not configure panel transformations to fill 0 when a target is removed or lacks metrics: viewers must know “no data” differs from “measured 0.”

When using `or` for migrations, configure clear names and legends. Be careful because outputs can carry metric names/labels from two distinct sources, causing confusion when panels automatically use `__name__` in legends.

## 15. Native Histograms and Floats: Set Operators Do Not Compare Values

Prometheus supports **float samples** and **native histogram samples** in instant vectors. Set operators `and`, `or`, `unless` operate on **presence and label matching**, so they support both sample types under the exact same rules.

Conceptual example:

```text
L:
http_request_duration_seconds{job="api",instance="a"} native_histogram(...)
http_request_duration_seconds{job="api",instance="b"} native_histogram(...)

R:
up{job="api",instance="a"} 0
up{job="api",instance="c"} 1
```

Query:

```promql
http_request_duration_seconds
and on(job,instance)
up
```

returns **instance a's histogram**, even though `up=0`. It does not reduce to float, extract `histogram_count`, or check histogram bucket schemas against RHS; it simply **filters matching L series**.

```promql
http_request_duration_seconds
unless on(job,instance)
up
```

returns instance b's histogram because no RHS matches.

```promql
http_request_duration_seconds
or on(job,instance)
up
```

keeps both L histograms and adds instance c's float `up` sample. **Output can mix histogram and float samples.** That is valid for set operators, though unsuitable for direct plotting as a single uniform-unit metric.

### 15.1. Do Not Compute Observation Counts with `and`

`histogram_count(rate(http_request_duration_seconds[5m]))` extracts observation rates from a native histogram counter. `and` does not replace this function.

If the goal is finding histograms of UP targets:

```promql
rate(http_request_duration_seconds[5m])
and on(job,instance)
(up == 1)
```

that only **filters histogram rate samples** to UP targets, not a quantile calculation. Use `histogram_quantile` or relevant histogram functions to answer latency questions.

### 15.2. Classic Histograms Are Multiple Float Series

Classic histograms expose float series `*_bucket{le="..."}`, `*_sum`, `*_count`. Using:

```promql
rate(http_request_duration_seconds_bucket[5m])
and on(job,instance)
(up == 1)
```

keeps all `le` bucket series for UP targets. The `le` label is not lost due to `on(job,instance)` — it is merely ignored **during matching**, not stripped from the output.

This is another example showing `on` **is not aggregation** and set operators do not merge histograms.

## 16. Self-Contained Lab: Verifying Set Operations with `vector()` and `label_replace()`

This lab requires only a Prometheus capable of running instant queries; **no exporter, application build, or custom data metrics are needed**. We use `vector(n)` to create a single-element instant vector, then `label_replace()` to attach an `instance` label.

**Technical note:** In the expressions below, `vector(n)` has an empty label set; `label_replace(..., "instance", "api-a", "__name__", ".*")` reads the absent `__name__` source label (empty string), matches regex `.*`, and sets `instance="api-a"`. This data is **generated at query time**, not written to TSDB. If using external tools, run **each full expression intact** rather than treating `L` and `R` as built-in PromQL variables.

### 16.1. Build Vector L Containing a, b, c

Run:

```promql
label_replace(vector(100), "instance", "api-a", "__name__", ".*")
or
label_replace(vector(0), "instance", "api-b", "__name__", ".*")
or
label_replace(vector(50), "instance", "api-c", "__name__", ".*")
```

Expected output:

```text
{instance="api-a"} 100
{instance="api-b"} 0
{instance="api-c"} 50
```

Notice `api-b`'s value 0 **remains present** in the output. `or` combines elements with distinct labels and does not filter out 0 values.

### 16.2. Build Vector R Containing a, b, d

Run:

```promql
label_replace(vector(1), "instance", "api-a", "__name__", ".*")
or
label_replace(vector(0), "instance", "api-b", "__name__", ".*")
or
label_replace(vector(1), "instance", "api-d", "__name__", ".*")
```

Expected output:

```text
{instance="api-a"} 1
{instance="api-b"} 0
{instance="api-d"} 1
```

Both lab vectors L and R lack metric names, `job`, or `env`. We use `on(instance)` as the key, mirroring `on(job,instance)` in the production example at the start of the lesson.

### 16.3. Practice `and`: Intersect L with R

Run as **one complete expression**:

```promql
(
  label_replace(vector(100), "instance", "api-a", "__name__", ".*")
  or label_replace(vector(0), "instance", "api-b", "__name__", ".*")
  or label_replace(vector(50), "instance", "api-c", "__name__", ".*")
)
and on(instance)
(
  label_replace(vector(1), "instance", "api-a", "__name__", ".*")
  or label_replace(vector(0), "instance", "api-b", "__name__", ".*")
  or label_replace(vector(1), "instance", "api-d", "__name__", ".*")
)
```

Expected:

```text
{instance="api-a"} 100
{instance="api-b"} 0
```

**Self-check:** `api-b` is not dropped even though both L and R have value 0; `api-c` is dropped due to missing RHS; `api-d` is not added because `and` keeps L samples.

### 16.4. Practice `or`: Union of Two Vectors

```promql
(
  label_replace(vector(100), "instance", "api-a", "__name__", ".*")
  or label_replace(vector(0), "instance", "api-b", "__name__", ".*")
  or label_replace(vector(50), "instance", "api-c", "__name__", ".*")
)
or on(instance)
(
  label_replace(vector(1), "instance", "api-a", "__name__", ".*")
  or label_replace(vector(0), "instance", "api-b", "__name__", ".*")
  or label_replace(vector(1), "instance", "api-d", "__name__", ".*")
)
```

Expected:

```text
{instance="api-a"} 100
{instance="api-b"} 0
{instance="api-c"} 50
{instance="api-d"} 1
```

**Observation:** RHS `api-a` has value 1 yet is ignored because LHS already has `api-a=100`. RHS `api-b=0` is also ignored because LHS already has `api-b=0`. RHS `api-d` is added.

Try **swapping the left and right parentheses** and predict the output beforehand: `api-a` will now have sample 1 and `api-b` stays 0 from R; `api-c` is added from L.

### 16.5. Practice `unless`: L Minus R

```promql
(
  label_replace(vector(100), "instance", "api-a", "__name__", ".*")
  or label_replace(vector(0), "instance", "api-b", "__name__", ".*")
  or label_replace(vector(50), "instance", "api-c", "__name__", ".*")
)
unless on(instance)
(
  label_replace(vector(1), "instance", "api-a", "__name__", ".*")
  or label_replace(vector(0), "instance", "api-b", "__name__", ".*")
  or label_replace(vector(1), "instance", "api-d", "__name__", ".*")
)
```

Expected:

```text
{instance="api-c"} 50
```

This command demonstrates that `unless` excludes L series by **presence** of RHS, not by subtracting sample values.

### 16.6. Testing the Impact of Value 0 and Fallbacks

Try:

```promql
label_replace(vector(5), "instance", "api-a", "__name__", ".*")
or vector(0)
```

Because the left element carries `instance="api-a"` while `vector(0)` has no labels, they do not match by default. Result has **two elements**:

```text
{instance="api-a"} 5
{} 0
```

Next:

```promql
label_replace(vector(5), "instance", "api-a", "__name__", ".*")
or on() vector(0)
```

With `on()` matching on an empty key, RHS is dropped since L is non-empty; only `{instance="api-a"} 5` remains. Explain in your own words why the second form **does not fill zero specifically for `api-b`** missing from L.

### 16.7. API Check for Results and Element Count

If Prometheus is running at `http://127.0.0.1:9090`:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=label_replace(vector(5), "instance", "api-a", "__name__", ".*") or vector(0)'
```

In the JSON response, inspect `status`, `data.resultType`, `data.result[].metric`, and `data.result[].value`. Expect `resultType="vector"` and two result entries, one with `instance="api-a"` and one with empty metric labels.

To test longer expressions, use the Prometheus expression browser or Grafana Explore. The lab requires no automated scripts and leaves lesson YAML files untouched.

### 16.8. Applying to Real Targets When Available

If Prometheus is already scraping targets:

```promql
up

up == 1

up == 0

up and on(job,instance) (up == 1)

up unless on(job,instance) (up == 1)
```

In this example:

- `up and on(job,instance) (up == 1)` keeps UP targets with value 1 from L.
- `up unless on(job,instance) (up == 1)` keeps **non-UP** targets among targets having `up`, typically DOWN targets with value 0.
- Neither expression detects targets **already removed from discovery**, because those targets are absent from L.

Try replacing `(up == 1)` with `(up == bool 1)` and explain why the output changes: RHS now retains DOWN series with value 0, so `unless` excludes DOWN targets as well.

## 17. Scenario Exercises and Answers

### Exercise 1 — Whose Value Does Intersection Keep?

Suppose:

```text
A: {instance="a"} 100, {instance="b"} 0, {instance="c"} 12
B: {instance="a"} 0,   {instance="b"} 1, {instance="d"} 1
```

**Question:** What does `A and on(instance) B` return?

**Answer:** `a=100`, `b=0`, taking values from **A**, because `a`/`b` match. `c` is dropped and `d` is not added.

### Exercise 2 — Swapping Sides of `or`

With the same A/B, how does `B or on(instance) A` differ from `A or on(instance) B`?

**Answer:** Both contain keys a, b, c, d, but `A or B` prefers A's samples for a/b, whereas `B or A` prefers B's samples for a/b. Output labels on colliding keys also come from the preferred side.

### Exercise 3 — Difference Is Not Subtraction

**Question:** Does `A unless on(instance) B` compute `100-0` for a and `0-1` for b?

**Answer:** No. It returns only **c=12** because `c` has no match in B. Samples a/b are dropped completely.

### Exercise 4 — Filtering UP Targets with `bool`

Two targets have `up{instance="a"}=1` and `up{instance="b"}=0`. Compare:

```promql
http_requests_total and on(instance) (up == 1)
http_requests_total and on(instance) (up == bool 1)
```

**Answer:** The first line keeps only `a`'s HTTP series if present. The second line keeps HTTP series for **both a and b**, because `bool` creates an RHS element for `b` with value 0 that `and` still treats as a match.

### Exercise 5 — Overly Broad `on(job)`

Two instances a/b belong to `job="api"`. `up` is 1 for a and 0 for b. Using:

```promql
http_requests_total and on(job) (up == 1)
```

will `b`'s HTTP series be kept?

**Answer:** Yes. RHS has a sample from `a` with `job="api"`; every HTTP series in that job matches on the `job` key despite differing instances. Use `on(job,instance)` for per-target filtering, or add `cluster`/`namespace` if needed.

### Exercise 6 — Should `group_left` Accompany a Set Operator?

```promql
http_requests_total and on(service) group_left health_check
```

**Answer:** Invalid. Set operators natively support presence-based many-to-many matching and do not use `group_left`/`group_right`. Remove the group modifier when filtering by matching series presence/absence.

### Exercise 7 — Operator Precedence

```promql
A or B unless C
```

How is this parsed?

**Answer:** `A or (B unless C)` because `unless` binds tighter than `or`. To take the union of A and B and then exclude C, write `(A or B) unless C`.

### Exercise 8 — Alerting on Missing Required Metric

You want to detect `checkout` instances **scraped successfully** yet missing JVM heap memory metrics. Write the PromQL.

**Reference answer:**

```promql
(up{job="spring-checkout"} == 1)
unless on(job,instance)
jvm_memory_used_bytes{job="spring-checkout",area="heap"}
```

Confirm real labels and metrics exist in your data, and keep a separate `up==0` alert. Avoid `up unless jvm_metric` with wrong keys and assuming every missing match is an instrumentation bug.

### Exercise 9 — Zero Fallback Does Not Appear per Instance

```promql
metric{service="api"} or vector(0)
```

**Question:** Why might Grafana show a `{} 0` series even when L has data?

**Answer:** L has labels while `vector(0)` does not, so they do not match by default. `or` appends RHS. Use `or on() vector(0)` when intending a **whole-vector** fallback only if L is empty; per-service fallback requires an appropriate per-service RHS inventory.

### Exercise 10 — Distinguishing Replication from Union

L has three routes for service `checkout` and RHS has two `health_check` series differing by `check` for the same service. How many elements does `L and on(service) R` return?

**Answer:** Keeps **three** L elements if R has at least one sample for `checkout`, not 3×2=6. `and` filters by existence of a match without generating a Cartesian product.

### Exercise 11 — Native Histogram and a `up=0` Sample

LHS has a native histogram for instance `a`; RHS has `up{instance="a"}=0`. How does `L and on(instance) R` behave?

**Answer:** Keeps **L's native histogram** if labels match, despite RHS value 0; it does not convert to float or compute buckets. `unless` would drop that histogram because a match exists.

### Exercise 12 — Missing Target Differs from DOWN Target

A service expects three replicas, yet Prometheus has only two `up` series, both equal to 1. Can `up==0` or `count(up)==2` reliably detect the deleted third replica?

**Answer:** `up==0` misses it because both existing targets are UP and the third lacks a series. `count(up)==2` is only alert-worthy when **expected replicas = 3** is known with exact selectors; compare against deployment/inventory to avoid false positives on intentional scale-downs.

## 18. Troubleshooting and Operational Checklist

### 18.1. Common Error Table

| Symptom | Cause | Fix |
| --- | --- | --- |
| `A and B` returns empty while both sides have data | Labels do not match; one side has extra `route`/`status`/`method` | Inspect raw label sets; use `on` or `ignoring` with proper key |
| `A and on(job) B` keeps too much | Key too broad, matches all instances in the job | Use `on(job,instance)` or add `cluster,namespace` |
| `A unless B` drops everything even though B has value 0 | Set operator checks presence, not value | Filter B before `unless`, e.g., `B == 1` if appropriate |
| `A and (up == bool 1)` keeps DOWN targets | `bool` keeps 0-valued samples on RHS | Remove `bool` when filtering for UP targets |
| `A or B` “does not replace value 0 with B” | LHS has sample 0 so it matched | Expected `or` semantics; fix source if zero is wrong |
| `A or vector(0)` adds unlabeled line | RHS has no labels, LHS does | Use `or on() vector(0)` for global fallback; not a per-target fallback |
| `A or on(service) B` adds multiple rows for a new service | RHS has multiple series per service with no LHS match | Aggregate RHS on matching key if one row/service is desired |
| `A unless B or C` still includes C | `unless` binds before `or` | Write `A unless (B or C)` to exclude both B and C |
| `A and ... group_left B` throws parser error | Group modifiers do not apply to set operators | Remove group modifier; or switch to an arithmetic join |
| Both sides have metrics yet fail to match | Wrong or missing `namespace`/`cluster`/`instance` labels | Check label sets, target relabeling, keep identity consistent |
| `unless` reports missing metrics during rollouts | Metric created lazily, target just came UP, or labels changed | Add `for`, check exporter and metric presence |
| Set expression loses series after scale-down | Target stale/removed from discovery | Compare targets API, Kubernetes inventory, and timestamps |
| `or` after migration double-counts traffic | Two metric sets have mismatched keys/labels and both enter union | Verify per-series identity, compare metric names/labels and sums |
| Union mixes bytes with `up` | Sides differ in semantics and units | Never treat them as a single unified metric |
| Native histogram still appears when RHS value is 0 | Set operators ignore sample values | To filter by health, use `up == 1` without `bool` |
| Alert misses deleted Pod | No left-hand inventory, checking only `up==0` | Use inventory source and `unless on(namespace,pod) up` properly |
| Query using range vector throws type error | Set operators require instant vectors on both sides | Wrap with `rate`/`last_over_time` or appropriate range function |
| `and` output has multiple routes per instance | Set operators do not aggregate | Add `sum by(...)`/`group by(...)` after filtering if needed |

### 18.2. Ordered Investigation Runbook

1. **Read both inputs separately:** run LHS and RHS as independent instant queries at the same evaluation timestamp; inspect series count, names, labels, and sample values.
2. **Choose the key:** write down explicitly why `job,instance` or `cluster,namespace,pod` is needed; avoid `on(job)` when per-instance scope is required.
3. **Inspect sample presence:** value `0` is still an element; `NaN`/histograms are not dropped automatically either.
4. **Check `bool` modifiers:** if RHS comes from a `bool` comparison, all elements remain and can make `and`/`unless` behave unexpectedly.
5. **Inspect output:** `and/unless` keep L's samples, `or` takes all of L and adds unmatched RHS. Do not expect 0/1 Boolean values.
6. **Distinguish missing metric from missing target:** check `up`, `/api/v1/targets?state=any`, Service Discovery, target relabeling, exporter logs, and namespace labels.
7. **Check precedence:** use explicit parentheses whenever `and`, `unless`, and `or` appear in the same query; remember `and/unless` bind tighter than `or`.
8. **Review label cardinality:** overly broad matching retains many series; unions across differing label schemas can produce more series than expected.
9. **Check staleness/query steps:** each step is a fresh set operation; series vanish upon staleness without dropping to 0.
10. **Verify business semantics:** zero fallbacks, required metrics, expected target counts, and rollout grace periods must be defined by policy, not guessed from raw presence alone.

### 18.3. Checklist Before Adding to Recording/Alerting Rules

- [ ] Both sides of `and`/`or`/`unless` are **instant vectors**.
- [ ] Confirmed intent: intersection, left-biased union, or unmatched-left difference.
- [ ] Did not confuse sample value 0 with an absent series.
- [ ] For `and` and `unless`, know output retains LHS values and labels.
- [ ] For `or`, understand RHS samples are added only when unmatched by LHS.
- [ ] Tested swapping operands to observe how meaning and value source change.
- [ ] Matching key `on(...)` or `ignoring(...)` is complete, avoiding cross-job/cluster/namespace collisions.
- [ ] No `group_left`/`group_right` used with set operators.
- [ ] Checked many-to-many cases and output series counts.
- [ ] Parenthesized compound expressions mixing `and`/`unless` with `or` instead of guessing precedence.
- [ ] If RHS is `up==1`, omitted `bool` when wanting to filter out down targets.
- [ ] Did not substitute `unless` for `!=` or treat it as arithmetic subtraction.
- [ ] Did not use `or` to mix differently unitized/semantic metrics when the result is read as one metric.
- [ ] For zero fallbacks, verified whether missing means zero or unknown.
- [ ] For “missing required metric” alerts, monitored target down separately and chose an appropriate `for` duration.
- [ ] For missing-target alerts, used expected inventory rather than `up==0` alone.
- [ ] For Kubernetes, verified `namespace`/`pod` labels and `kube-state-metrics` before running `unless` against inventory.
- [ ] For native histograms, understood set operators preserve the selected side's sample type.
- [ ] Verified outputs at the exact same timestamp and inspected raw queries via HTTP API when needed.
- [ ] Confirmed recording rules do not cause unexpected series churn/cardinality.
- [ ] Grafana does not turn “No data” into zero in a way that masks scrape failures.

## References

- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `and`, `or`, `unless`, vector matching, `on`/`ignoring`, many-to-many, and precedence.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, sample types, staleness, and evaluation timestamps.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `vector()`, `label_replace()`, `rate()`, `absent()`, and `timestamp()`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/api/v1/targets`, and result structure.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): writing result series and new metric names.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): conditional expressions and `for`.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): target labels, service discovery, and relabeling.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): designing stable labels, preventing cardinality explosions.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `ServiceMonitor` and `PodMonitor` selectors/metadata.
- [Kubernetes — Service networking](https://kubernetes.io/docs/concepts/services-networking/service/): Services, EndpointSlices, and target discovery.
