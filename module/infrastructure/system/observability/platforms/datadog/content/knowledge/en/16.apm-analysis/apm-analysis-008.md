# Finding Traces by Relationships Across Multiple Spans

In APM investigations, many questions do not sit on a single span:

> Which checkout endpoints had a failing payment call downstream?

The checkout span holds the endpoint and request context. The payment span holds the outcome of the dependency call. To find the right set of traces, you need to combine conditions across spans and the relationships between them.

This lesson guides you on using **Trace Queries** in Datadog to express co-occurrence, upstream/downstream relationships, direct parents, and absence conditions. Service names, trace trees, and results below are illustrative data to test logic, not data queried from a real account.

## 1. Distinguish two query levels

| Level | Unit evaluated | Example |
|---|---|---|
| Span query | One span | Span belonging to service payment and having an error |
| Trace query | Multiple spans in a trace's structure | Checkout is upstream of failing payment |
| Trace-level filter | Attribute of the selected trace | End-to-end duration exceeds a threshold |

In a span query, combined conditions apply to the single span being evaluated. With Trace Queries, you define labeled span queries and combine them with relationships. [Span Query Syntax documentation](https://docs.datadoghq.com/tracing/trace_explorer/query_syntax/), [Trace Queries documentation](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/)

### A common mistake

```text
service:checkout-api service:payment status:error
```

The string above does not mean "a checkout span and a payment error span in the same trace." It places both service conditions into the same span query.

Unless one span simultaneously carries both service values as required, the query returns no results even when traces genuinely pass through both services.

You must separate them:

```text
a: env:lab service:checkout-api
b: env:lab service:payment status:error
```

Then express the relationship in the trace query section.

## 2. Define the question before choosing operators

These questions differ:

1. Traces having both checkout and a failing payment.
2. Checkout is upstream of a failing payment.
3. A checkout span is the direct parent of a failing payment.
4. Traces having checkout and no failing payment.
5. Traces having checkout and a non-failing payment span.

Do not pick an operator just because it returns fewer rows. Pick it according to the relationship to verify.

An initial specification:

```text
Scope: lab environment, incident timeframe
Span a: entry span of POST /checkout
Span b: payment operation recorded with error
Relationship: a is upstream of b in the same trace tree
Goal: select traces to inspect and check impact
```

This specification does not yet claim the payment error caused checkout to fail. It only defines the related set to investigate.

## 3. Build clear span queries

Example in the editor:

```text
a:
env:lab service:checkout-api resource_name:"POST /checkout"

b:
env:lab service:payment status:error

c:
env:lab service:inventory

d:
env:lab service:payment -status:error
```

Labels `a`, `b`, `c`, `d` represent the sets of spans matching each query. They are neither service names nor Span IDs.

Reserved attributes such as `service`, `env`, `resource_name`, and `status` do not need an `@` prefix. Standard application attributes use the corresponding syntax, such as `@merchant.tier`. [Query Syntax documentation](https://docs.datadoghq.com/tracing/trace_explorer/query_syntax/)

### Test component queries first

Before combining:

- Does `a` actually select the intended entry span?
- Does `resource_name` match the exact name in the data?
- Is `b` selecting server operations, client operations, or both?
- What does `status:error` mean in the integration being used?
- Are both sides in the same environment under test?
- Which span carries the version field or tags?

A mismatched component query makes the relationship appear nonexistent.

### Do not rely on assumed service names

Database spans may carry service names per SDK conventions and service overrides. A dependency might also only be observed from the client side, without a separate server span.

Read actual spans first, then select attributes describing the right operation. Do not use service names from an architecture diagram in place of names actually sent to APM without checking.

## 4. Basic relationship operators

In the **Traces matching** section, use span query labels:

| Expression | Question |
|---|---|
| `a && b` | Are there a span matching `a` and a span matching `b` in the trace? |
| `a || b` | Is there at least one of the two sets? |
| `a -> b` | Is span `a` upstream of span `b`? |
| `a => b` | Is span `a` the direct parent of span `b`? |
| `a && NOT(b)` | Is there `a` and no span matching `b` in the trace? |

These are Trace Queries operators, distinct from Boolean logic placed inside a single span query. [Trace Queries documentation](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/#trace-query-operators)

### Co-occurrence does not mean upstream

```text
gateway
├── checkout-api
└── payment: error
```

Checkout and payment are in the same trace, yet sit on two sibling branches under gateway. Checkout does not thereby become an ancestor of payment.

### Upstream does not require direct parent

```text
checkout entry
└── checkout client call
    └── payment server: error
```

The checkout entry sits above payment in the tree, but with an intermediate span.

### Direct parent is a span-to-span relationship

Even when an architecture diagram says "checkout calls payment directly," the SDK may emit a client span sitting between the entry span and the server span.

If `a` selects only the entry span, `a => b` may not match. That does not prove the two services do not communicate. Read parent IDs and instrumentation structure before concluding.

## 5. Sample trace set to evaluate results

Assume all spans below belong to `env:lab` and lie within query-eligible data sources. In each tree, letters `a`, `b`, `c`, `d` correspond to the queries in section 3.

### T1 — payment is one edge deeper

```text
a: checkout-api POST /checkout
└── checkout-api client_call authorize
    └── b: payment error
```

The `client_call` span does not match `a` because its resource differs from `POST /checkout`.

### T2 — payment is a direct child

```text
a: checkout-api POST /checkout
└── b: payment error
```

This is a hypothetical structure of one instrumentation approach, not a requirement that every system have exactly two spans.

### T3 — same trace, different branch

```text
gateway root
├── a: checkout-api POST /checkout
└── b: payment error
```

### T4 — non-failing payment present

```text
a: checkout-api POST /checkout
└── d: payment without error
```

### T5 — multiple attempts and an inventory branch

```text
a: checkout-api POST /checkout
├── b1: payment error
├── b2: payment error
├── d: payment without error
└── c: inventory
```

`b1` and `b2` both belong to set `b`. Two error spans do not prove retries on their own; in this exercise's scenario, they are assumed to be two attempts before a successful one.

### Expected outcomes across the sample structure

| Trace | `a && b` | `a -> b` | `a => b` | `a && NOT(b)` | `a && d` |
|---|---|---|---|---|---|
| T1 | Yes | Yes | No | No | No |
| T2 | Yes | Yes | Yes | No | No |
| T3 | Yes | No | No | No | No |
| T4 | No | No | No | Yes | Yes |
| T5 | Yes | Yes | Yes | No | Yes |

The table lets you check whether you are writing the right question before running against large datasets.

T3 serves as a control for the difference between co-occurrence and tree relationships. T1 serves as a control for upstream vs. direct parent.

## 6. Distinguish span-level negation from trace-level negation

Query `d`:

```text
env:lab service:payment -status:error
```

finds payment spans not matching error. In T5, there is such a span, so `a && d` matches.

Expression:

```text
a && NOT(b)
```

requires the trace to contain no span matching `b`. T5 has two payment errors, so it is excluded.

Two questions:

```text
Is there at least one non-failing payment?
```

and:

```text
Are there no failing payments in the trace?
```

are not equivalent.

### Having a successful span does not mean zero errors

A workflow can retry and succeed after an error. Selecting only the final non-error span can miss the cost and failures of prior attempts.

Conversely, having an error span does not prove the final business outcome failed. After querying to select traces, still inspect the root outcome, logs, and related operations.

### NOT is a conclusion within observed data

`NOT(b)` means no span matching `b` exists in the traces evaluated by the system. It does not guarantee the payment operation never happened outside the observed system.

If instrumentation is missing, propagation broke, or data was not retained, negation queries can reflect data limits rather than actual execution paths.

This is why "service X was not called" queries require more cautious verification than queries finding a specific span.

## 7. Combine multiple conditions with clear scope

Example:

```text
(a -> b) && c
```

Intended reading:

- `a` is upstream of `b`.
- The same trace has a span matching `c`.

It does not automatically require `c` to sit beneath `a` or in the same specific branch as `b`.

If the question requires a relationship with inventory, add or construct the appropriate relationship and verify against sample trees. Do not use co-occurrence in place of a causal edge.

### Use parentheses to make questions readable

Example:

```text
a && (b || c)
```

has a different intent from:

```text
(a && b) || c
```

The second expression can accept a trace containing only `c` via the OR branch. When handing off, parentheses help readers understand intent instead of relying on memorized precedence.

If the UI reports syntax does not support a structure you want, fall back to smaller documented relationships and verify step by step. Do not invent an undefined "same branch" or "earlier in time" operator.

### One label can match multiple spans

`a` is not a pointer to a unique Span ID. In a trace with multiple spans satisfying `a`, verify which spans actually satisfy the relationship.

If you need to bind tightly to one operation, narrow the query with resource, operation name, or meaningful attributes. Do not assume every appearance of the same service is the same operation.

For complex multi-label logic, open a few control traces to inspect structure rather than merely watching result counts drop.

## 8. Add trace-level conditions in the right place

The Where section supports conditions like:

```text
trace_duration:>5s
span_count(b):>1
total_span_count:>100
```

These conditions correspond to end-to-end duration, count of spans matching query `b`, and total span count. [Trace Queries documentation](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/#trace-level-filters)

An exercise query:

```text
a:
env:lab service:checkout-api resource_name:"POST /checkout"

b:
env:lab service:payment status:error

Traces matching:
a -> b

Where:
span_count(b):>1
```

In the sample set, T5 has two spans matching `b`; T1 and T2 each have only one.

Do not read `span_count(b)` as the number of traces. Do not read it as how many times all requests called payment, because `b` only selects payment errors as currently defined.

### Span duration differs from trace duration

Placing duration inside span query `a` evaluates span `a`.

Using `trace_duration` in Where asks about the end-to-end span of the trace. The two quantities can differ when asynchronous work continues after the entry operation.

Datadog presents Trace Queries as a way to query end-to-end duration, especially for asynchronous flows. [Datadog's Trace Queries blog example](https://www.datadoghq.com/blog/trace-queries/)

Hypothetical example:

```text
HTTP entry: 0–200 ms
Background work in same trace: 1000–6000 ms
```

Entry duration is 200 ms, while the trace span can stretch to 6 seconds. Do not swap one value for the other when framing questions.

## 9. Find high call counts without jumping to N+1

Define an additional query `e` for a confirmed database operation group in the data:

```text
e:
env:lab service:orders-db
```

The name `orders-db` is only an example. In a real system, pick the fields matching the exact database spans to count.

Intent:

```text
Traces matching:
a -> e

Where:
span_count(e):>10
```

The query selects candidates with more than 10 database spans per defined scope. It does not yet prove:

- All calls are the same query.
- They run sequentially.
- Call count grows with input item count.
- The calls are unnecessary.
- This is the primary cause of latency.

After finding them, use span list, tree, and waterfall to inspect resources, counts, and overlaps. Trace View provides views to read spans and metadata. [Trace View documentation](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/)

A bounded conclusion:

> Found a group of traces with more than 10 database spans matching `e` downstream of checkout. Need to inspect repeated queries and relationship to input size.

Do not call every trace with many spans N+1 solely from a count threshold.

## 10. Select aggregation data from the right span query

A selected trace has multiple places holding attributes.

Example:

```text
a: checkout entry has merchant.tier=enterprise
b: payment error has error.type=GatewayTimeout
```

To group by `merchant.tier`, select the span source corresponding to `a` in the analytics section. If you pick `b` and `b` lacks that attribute, grouped results may be incomplete or fail to answer the question.

Trace Queries analytics requires selecting which span query serves as the aggregation source. [Trace Queries documentation](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/#analytics)

### Span count differs from trace count

In the sample set:

```text
a && b matches: T1, T2, T3, T5
Number of traces: 4

Number of b spans in those traces:
T1: 1
T2: 1
T3: 1
T5: 2
Total: 5
```

If a chart counts spans from `b`, 5 is not 4.

If each sample trace has exactly one `a`, Count from `a` happens to equal the number of traces in that set. In real data, verify that assumption before calling a span Count the number of requests.

Chart titles should state units:

- "Count of payment error spans in matching traces."
- "Count of checkout entry spans in candidate group."
- "End-to-end trace duration per selected calculation."

Do not call every count "affected request volume" without confirming the unit of observation.

## 11. Understand data sources and representativeness

Trace Queries runs over trace data indexed by intelligent retention and applicable trace-level retention filters. The fact that a span can be found in another search mode does not prove the full trace is evaluated the same way in Trace Queries. [Trace Queries documentation](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/#how-trace-queries-source-data)

Retention filters can keep spans or traces per configuration. If the goal is investigating cross-span relationships, verify the required retention type rather than just increasing saved error spans. [Trace Retention documentation](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/)

### Do not extrapolate sample percentages to total traffic rates

Suppose the list displays four traces and all four have a payment error. That may be because the query required a payment error upfront.

Do not conclude the service-wide payment error rate is 100%.

Similarly, if the retained dataset prioritizes error traces or latency diversity, visible Counts must be interpreted within that data source.

A report should state:

```text
Across eligible traces in the selected time range,
the query found samples with this relationship.
```

To compute full-traffic SLIs, you need data and denominators suited to that goal.

### Empty queries do not prove a relationship does not exist

Possible reasons:

- Wrong span query.
- Wrong arrow direction.
- Requiring direct parent when an intermediate span exists.
- Wrong time range or environment.
- Context split into another trace.
- Instrumentation did not emit the target operation.
- Ingest or retention policies lack matching data.

Rule out each testable hypothesis before claiming "checkout does not call payment."

## 12. Controlled investigation workflow

A practical sequence:

1. Write the question in natural language.
2. Select time and environment.
3. Confirm `a` returns the right span type.
4. Confirm `b` returns the right span type.
5. Start with `a && b` to check co-occurrence.
6. Use `a -> b` to check structural direction.
7. Use `a => b` only when direct parent is needed.
8. Open a matching trace and a known non-matching trace.
9. Add Where when filtering counts or duration.
10. Choose the span analytics source carrying the right attribute.
11. Document data sources and conclusion limits.

Do not change service name, resource, relationship, timeframe, and count conditions all at once when a query is empty. Each change should test one specific hypothesis.

### Controls from the sample set

| Purpose | Control trace |
|---|---|
| Distinguish same trace from upstream | T3 |
| Distinguish upstream from direct parent | T1 |
| Verify direct parent | T2 |
| Verify `NOT(b)` | T4 |
| Distinguish non-error from zero errors | T5 |
| Verify `span_count(b)>1` | T5 |

Controls clarify semantics better than just seeing result counts that "look reasonable."

## 13. From observed relationship to causal hypothesis

Query:

```text
a -> b
```

can select traces with a payment error downstream of checkout. It does not prove payment is the sole cause making checkout fail.

Inspect:

```text
Outcome of checkout
Whether the payment error was handled
Whether retries or fallbacks occurred
Timestamps and durations of operations
Error logs
Other dependencies
Related versions or changes
```

For example, T5 has payment errors followed by a non-error payment span. Checkout may ultimately succeed after retries. The query remains useful because it finds the errors and wait cost, yet the report name must reflect what was observed.

### Tree relationships are not arbitrary time comparisons

`a -> b` denotes upstream in the trace structure, not merely "`a` started before `b`."

Two siblings can start in clear order without satisfying ancestor-descendant. Conversely, an async child may start late after its parent has finished under the instrumentation model.

If the question is "which operation happened first on the timeline?", use timestamps and trace view. Do not use relationship arrows as an undefined temporal operator.

### Span links require a separate reading path

Workflows may intentionally use span links across traces. Do not assume parent-child operators within one trace traverse every link across other traces.

Confirm the propagation model and how the UI supports existing relationships before using an empty result to say a worker is unrelated.

## 14. Hand-off-ready query record

Save enough detail:

```text
Question:
Which checkouts have a downstream payment error?

Scope:
env lab, absolute time range

Span query a:
env:lab service:checkout-api resource_name:"POST /checkout"

Span query b:
env:lab service:payment status:error

Traces matching:
a -> b

Where:
Record actual conditions if any

Analytics:
Unit and source span query

Verification:
Example Trace ID, span tree, relevant parent/spans

Limitations:
Retention source, instrumentation, propagation, and read permissions

Conclusion:
Observed relationship and what still needs verification
```

A link or screenshot must accompany the question description. When someone opens it later, relative time ranges and retained data may have changed.

Name queries by condition, such as "Checkout upstream of payment error in lab." Avoid causal names like "Payment causes all checkout failures" when the query does not prove it.

## 15. Exercises and self-check questions

### A — co-occurrence

A gateway trace has `a` and `b` as two children. `a && b` matches, yet `a -> b` does not. Is there a contradiction?

No. The two expressions ask about two different relationships.

### B — intermediate span

Checkout entry calls a client span before reaching payment server. Why might `a => b` miss it if `a` selects only entry?

Because `b`'s direct parent is the client span, not the entry span selected by `a`.

### C — successful retry

T5 has two payment errors and one non-error payment. Does `a && d` match? Does `a && NOT(b)` match?

The first expression does; the second does not. Having one non-error attempt does not eliminate the presence of failing ones.

### D — counts

Four traces match, yet there are five `b` spans. What is Count from `b`?

It is the number of spans matching `b` in the aggregated set, not automatically the number of traces.

### E — timing

Entry span is 200 ms, yet a background operation in the same trace finishes at the 6-second mark. Does using entry duration instead of `trace_duration` answer the same question?

No. One inspects the entry span; the other inspects the end-to-end trace span per observed data.

### F — grouping attribute

`merchant.tier` exists only on `a`. To group customers for traces with payment errors, which span source should you select?

Select `a` to enable aggregation on that attribute; still check the Count unit and the assumption about entry spans per trace.

### Self-check

1. At what condition level do span queries and trace queries differ?
2. Why does putting two services in one span query not express two spans?
3. How does `a && b` differ from `a -> b`?
4. How does direct parent differ from multi-hop upstream?
5. Why can relationships between services differ from relationships between two specific spans?
6. Within what scope does `-status:error` differ from `NOT(b)`?
7. What does `span_count(b)` count?
8. How does `trace_duration` differ from root duration?
9. When aggregating, why must you select the right source span query?
10. How should an empty trace query be checked against data sources and propagation?

You have mastered this topic when you can write separate conditions for each span type, choose the relationship matching your question, and verify a concrete trace before interpreting the entire result set.
