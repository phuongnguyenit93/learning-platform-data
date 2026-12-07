# Filter Ordering and Per-Span Searchability

When configuring retention for Datadog APM, two decisions easily get merged into one: which filter processes a span first, and subsequently which spans become searchable objects. A system can still retain a trace to open a flame graph while lacking the exact span the on-call operator wants to use as a search condition. Conversely, an overly broad filter placed too early can render an error-prioritizing filter below it ineffective.

This lesson belongs to the Sampling and Retention chapter, focusing on designing, testing, and operating retention filters to support error and latency investigation. Examples use a payment system consisting of `checkout-api`, `payments-api`, and `inventory-api`; all service names, attributes, and rates are illustrative data.

## 1. Desired outputs before editing filters

Before picking retention rates, write down two separate sentences:

- "Which spans do I want to find using which query?"
- "If a span matches multiple filters, which filter must have precedence to decide first?"

For example, the request "keep errored checkout traces" is too broad. It can carry one of three meanings:

| Operational need | Object to find | Evidence to verify |
| --- | --- | --- |
| List errored checkout requests | Entry span of `checkout-api` with error status | Query returns the exact entry span |
| Find payment provider errors | Span with provider attribute and error status | Direct query returns the payment span |
| Find checkouts that called an errored payment even if checkout recovered | Relationship between at least two spans in the same trace | Trace query uses the right data source and relationship |

These three needs may require different indexing choices. A filter name resembling the business requirement does not prove the filter satisfies that requirement.

## 2. Distinguish datasets before reading results

Use these terms in discussions between application and platform teams:

| Term | Meaning in this lesson |
| --- | --- |
| Generated span | Instrumentation recorded an operation |
| Ingested span | Data reached Datadog's APM intake layer |
| Indexed span | Span present in the dataset retained to serve retention search |
| Span displayed in trace | Span appearing when opening trace context, such as a flame graph |
| Span query result | Spans meeting conditions in the queried data source |
| Trace query result | Traces meeting relationships among component span queries |

Retention does not recover a span that never reached Datadog. Therefore, a filter check must begin by confirming input data was ingested. If trace context broke between two services, increasing retention on the first service will not automatically reconnect parent-child relationships.

In Trace Explorer, Live Search and Indexed Data Search use different data sources. Live Search currently allows searching ingested data in a near-real-time window; indexed data search considers only retained spans. When comparing two results, note the mode and time range. [Datadog Trace Explorer documentation](https://docs.datadoghq.com/tracing/trace_explorer/).

A search returning "no results" only says the query found no matching objects in the current data source and context. It is insufficient to conclude the request never occurred.

## 3. Earlier matching filters decide first

With retention filters applied in an ordered list, a span matching an upper filter is decided to be kept or dropped by that filter according to its rate. Custom filters lower down do not continue receiving spans already processed, even if the span was not selected to be kept by the earlier filter. Hence, a lower filter's rate is not a secondary "rescue" for portions dropped by an upper filter. [Datadog Trace Retention documentation](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/).

The semantics of an ordered custom filter list can be illustrated in pseudocode:

```text
for span in eligible_ingested_spans:
    for filter in enabled_filters_in_execution_order:
        if filter.query_matches(span):
            decision = select_with_filter_rate(span, filter.rate)
            record_decision(filter, span, decision)
            stop_evaluating_this_custom_filter_list(span)
```

This is a model explaining order, not Datadog's implementation code. Nor does it model all of Intelligent Retention, product-specific filters, or internal sampling mechanics.

Two important consequences when reading the list:

1. `match` and `retained` are two different events. A span can match a filter yet not be kept due to the rate.
2. Broad filters can shadow specific filters. A filter indexing zero additional spans does not necessarily have a broken query; target spans may have hit an earlier filter.

Do not infer that a filter with a 0% rate deletes every copy of a trace from the system. That conclusion goes beyond the behavior of a custom filter list, as other retention and data storage mechanisms exist. Rules reducing indexing also do not replace controlling sensitive data at the source.

## 4. Example of a broad filter shadowing an error filter

Suppose a team wants to keep 100% of `checkout-api` error spans in production, while keeping about 10% of the service's remaining spans. Two illustrative queries are:

```text
# Checkout errors
service:checkout-api env:prod status:error

# All checkout in production
service:checkout-api env:prod
```

If ordered as follows:

| Position | Filter | Span retention rate |
| --- | --- | --- |
| 1 | All production checkout | 10% |
| 2 | Production checkout errors | 100% |

Every production checkout span matches position 1. Errors belong to this set too, so position 2 never receives back error spans dropped at position 1. The label "keep 100% errors" stays on screen yet does not mean all incoming errors are kept by that custom filter.

An order matching the intent above is:

| Position | Filter | Span retention rate |
| --- | --- | --- |
| 1 | Production checkout errors | 100% |
| 2 | All production checkout | 10% |

In an illustrative model with 100,000 eligible spans, comprising 1,000 error spans and 99,000 non-error spans:

```text
Broad-first order:
  Expected kept error spans:     1,000 × 10% =    100
  Kept non-error spans:         99,000 × 10% =  9,900
  Expected total:                              10,000

Error-first order:
  Kept error spans:              1,000 × 100% = 1,000
  Kept non-error spans:         99,000 × 10%  = 9,900
  Expected total:                              10,900
```

This is an expected calculation for the two custom filters in the example, excluding other indexing sources. Do not treat this number as an exact count commitment for a short interval or as a billing formula. Spans within the same trace may also share a sampling decision, so one should not assume each span is always an independent random trial.

Notably, swapping order increases both error investigative capability and expected indexed volume. Order is part of the data usage policy, not a cosmetic display detail.

## 5. Design ordering from practical priorities

An easily explainable list typically places groups intended for special retention before broader groups. However, there is no mechanical rule that the longest query always goes first. You must examine intersecting sets and operational goals.

Example policy:

| Planned order | Span group | Goal |
| --- | --- | --- |
| 1 | Production checkout final errors | Sufficient samples to investigate user-impacting incidents |
| 2 | Production checkout exceeding agreed slow threshold | Investigate latency outside already-handled error group |
| 3 | Spans in critical reconciliation flow | Keep evidence for a specific process |
| 4 | Remaining production checkout | Baseline sample to compare normal behavior |

If a span is both errored and slow, it counts toward the upper branch in this list. Do not separately sum "kept error spans" and "kept slow spans" assuming the two sets are disjoint.

For each filter, document:

- Query and attributes the query depends on.
- Target span type: entry span, client span, business span, or full trace when supported mechanisms exist.
- Upper filters that might match the same span.
- Why the filter is placed at this position.
- Owner and when to review the rate again.

A small edit like adding `env:prod` to an upper filter can shift processing precedence for thousands of spans to a lower filter. Thus, when reviewing changes, read the entire execution list along with enabled/disabled states. A filter name or a standalone query screenshot is insufficient to describe the configuration.

## 6. Span search evaluates attributes on the matching object

Consider a trace emitted by the illustrative application:

```text
Trace T-42
└─ s1  checkout-api   POST /checkout
   ├─ s2  payments-api   charge
   │  └─ s3  payments-api   provider.call
   └─ s4  inventory-api  reserve
```

Attributes are deliberately attached as follows; this is a learning fixture, not an assertion that every SDK auto-generates these keys:

| Span | Relevant attributes |
| --- | --- |
| s1 | `service:checkout-api`, `env:prod`, `status:ok`, `business.flow:checkout` |
| s2 | `service:payments-api`, `env:prod`, `status:error`, `payment.provider:bank-a` |
| s3 | `service:payments-api`, `env:prod`, `status:error`, `dependency.kind:external-api` |
| s4 | `service:inventory-api`, `env:prod`, `status:ok`, `inventory.operation:reserve` |

Span query example:

```text
service:payments-api env:prod status:error @payment.provider:bank-a
```

If `s2` is searchable in the selected dataset, this is the right query to find `s2`. However, the following query does not express "checkout having payment provider `bank-a` on a child span":

```text
service:checkout-api @payment.provider:bank-a
```

In the fixture, no single span simultaneously has service `checkout-api` and attribute `payment.provider:bank-a`. Two attributes appearing in different places within the same trace does not make them attributes of the same span.

Datadog syntax uses `@` for regular span attributes; reserved attributes like `service`, `env`, `status`, and `resource_name` are written without that prefix. Check actual keys on the span before writing queries. [Query Syntax documentation](https://docs.datadoghq.com/tracing/trace_explorer/query_syntax/).

## 7. Seeing a span in a flame graph does not prove that span is searchable

Suppose `s1` is indexed by a span-level filter, while `s2`, `s3`, and `s4` are not in the indexed span set used for search. The operator finds `s1`, opens the trace, and sees the related spans in the display context. From that, one cannot infer that querying directly on an attribute present only on `s2` will return `s2`.

Datadog distinguishes full-trace display context when opening a retained span from the set of spans indexed for search. Therefore, "I saw this attribute when opening the trace" and "this attribute is on a searchable span" are two different pieces of evidence. [Documentation on display context and search](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/).

In this fixture, three checks might yield:

| Action | Expected result under fixture assumptions |
| --- | --- |
| Search `service:checkout-api` in Indexed Data | Can find `s1` |
| Open trace from `s1` | Can view collected related spans |
| Search directly `@payment.provider:bank-a` in Indexed Data | Does not find `s2` if `s2` was not indexed by any eligible source |

Indexing assumptions must be verified before using the fixture. Intelligent Retention or another filter might have indexed `s2`, causing the third query to still return results. That does not invalidate the distinction between display and searchability; it indicates an extra retention path needing explanation.

Trace context is also bounded by collected data. A span that was not instrumented, not sent to Datadog, or not linked to the right trace does not appear automatically just because the root span was retained.

## 8. Choose span-level or trace-level by investigation question

When needing to query provider errors in isolation, a filter targeting spans carrying `payment.provider` can meet the requirement. When needing to ask questions across multiple services in the same trace, look at Trace Queries capabilities and the data sources that feature supports.

Datadog currently supports span-level retention and trace-level retention. Trace-level retention can index remaining spans of selected traces; this expands querying capabilities yet also expands indexed volume. Trace Queries uses traces from Intelligent Retention and trace-level retention, rather than automatically using every span kept individually. [Trace Queries documentation](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/).

For `T-42`, a question can be designed as:

```text
Span query a:
  service:checkout-api env:prod

Span query b:
  service:payments-api env:prod status:error @payment.provider:bank-a

Traces matching:
  a && b
```

The question is: "In the same trace, are there a checkout span and an errored payment span with provider `bank-a`?" If upstream/downstream ordering is needed, use appropriate relational operators supported by the UI rather than merely checking co-occurrence.

When aggregating by `business.flow`, select the span query carrying this attribute. In the fixture, `business.flow` is on `s1` belonging to query `a`; grouping results from query `b` by that attribute will not automatically pull the value from `s1`. Explicitly state both the query selecting traces and the span group used as the aggregation target.

Do not turn on whole-trace retention for every service just to solve an attribute placed in the wrong spot. First determine whether the question needs one span or multiple spans, then pick the corresponding indexing expansion level.

## 9. Place attributes where they support the right queries

An attribute useful for search must appear on the exact span type the team intends to search. That is an instrumentation decision, not merely a retention decision.

Examples:

- `business.flow` on the entry span helps search requests by business flow.
- `payment.provider` on the span executing payment helps distinguish providers when investigating errors.
- An outcome classification attribute on the entry span helps distinguish requests that ultimately failed from requests that retried and succeeded.

Do not assume a tag placed on the root is copied to every child span, or that child span metadata automatically appears on the root. Inspect actual data after instrumentation and active processing steps.

For searchable data, verify three things:

1. Does the key exist on the target span?
2. Do the type and value match the query?
3. Is the target span indexed in the dataset you intend to use?

Creating a facet does not substitute for those three checks. Facets aid in organizing, displaying, and analyzing attributes; Datadog does not require creating a facet just to search spans by attribute or use an attribute in a retention filter. [Span Tags, Attributes, and Facets documentation](https://docs.datadoghq.com/tracing/trace_explorer/span_tags_attributes/).

Choose stable classification labels with controlled cardinality. Do not put payment payloads, card numbers, or personal data onto spans just to make queries convenient. If needing to identify a test run, use a test ID carrying no real data and limit its lifecycle.

## 10. Build a test suite around filter intersections

Evaluate ordering using concrete input cases, not just by reading filter names. The table below uses an error-first, slow-second, baseline-last policy:

| Case | Service and environment | Status | Slow? | Filter that must process first |
| --- | --- | --- | --- | --- |
| A | Production checkout | Error | Yes | Error filter |
| B | Production checkout | Error | No | Error filter |
| C | Production checkout | Success | Yes | Slow filter |
| D | Production checkout | Success | No | Baseline filter |
| E | Staging checkout | Error | Yes | Matches none of the three prod filters in fixture |
| F | Production payments | Error | Yes | Does not match checkout-only filter |

Additional cases on attributes:

| Case | Test data | What to detect |
| --- | --- | --- |
| G | `payment.provider` only on child span | Root query combined with provider matches no single span |
| H | Provider attribute missing on one retry branch | Queries and filters depending on attribute miss that branch |
| I | Span indexed individually but trace not in trace query dataset | Span search works yet multi-span questions may have no data |
| J | Span appears in Live Search but not searchable in Indexed Data | Must inspect retention after confirming ingestion |
| K | Priority filter disabled | Processing precedence passes to next enabled filter with matching query |
| L | Broad query moved to the top | Error/slow cases may be intercepted before specialized filters |

With filters retaining under 100%, one missing request does not prove the filter is broken. Use a large enough event set to observe rates, while using narrowly scoped 100% cases when deterministic path verification is required. Ingestion and other retention sources must still be checked before interpreting results.

## 11. Verifiable change workflow

### Step 1: Record configuration and search needs

Save in your existing config management process the name, filter identifier, query, rate, state, and execution order. Record two or three representative queries that incident responders genuinely need to run.

Datadog has an API for managing retention filters and a separate operation to change execution order. If automating, order must be included in managed configuration state; creating all filters does not prove they are running in the right order. [API APM Retention Filters documentation](https://docs.datadoghq.com/api/latest/apm-retention-filters/).

### Step 2: Analyze intersections

For each filter you plan to edit, list upper filters that could catch the same span. Especially examine very broad queries such as just `env:prod`, an entire service, or an unconstrained wildcard.

### Step 3: Generate new controlled data

Generate fixtures containing no real data, sufficient to distinguish error, slow, success, and attributes across different spans. Record generation timestamps along with trace IDs or test IDs for retrieval.

### Step 4: Verify intake then verify indexing

Confirm spans were ingested, check actual keys and trace structure. Then check in the Indexed Data source for the right timestamp. Do not merely open a trace from a known link and treat that as proof of a successful attribute query.

### Step 5: Reconcile processing precedence and usage

Check which filter actually indexed the data and whether increases/decreases match expected precedence shifts. A lower filter dropping to 0 after adding an upper filter is a sign needing explanation, even if total system-wide indexed volume looks normal.

### Step 6: Verify after change and prepare rollback

Use new traces generated after the activation timestamp. Do not expect changing a filter to re-index previously dropped history. Keep the prior configuration so query, rate, state, and order can be restored if investigative gaps or unexpected usage spikes appear.

## 12. Read counts in the right units and denominators

Do not use three units interchangeably: span, trace, and business request. One checkout request can generate dozens of spans; one trace can contain multiple spans matching the same query; one business flow can span multiple traces if asynchronous steps exist.

For example, a system generates 1,000 requests, each with 20 spans. A change from keeping one entry span to indexing additional spans of the trace can multiply indexed span counts severalfold even though investigable request counts did not grow proportionally.

When reporting, explicitly write:

```text
Time range: 10:00–10:30
Scope: env:prod, checkout-api
Input traffic unit: ingested spans
Retention usage unit: indexed spans
Investigation target: errored checkout requests
Query source: Indexed Data, agreed exact query
Filter config version: revision applied prior to generating test data
```

Indexed results prioritizing errors and slowness are a selectively sampled dataset for investigative purposes. Error rates on this sample do not automatically represent the error rate of all traffic. Use metrics sources with clear denominators for overall health, and use retained spans to find specific root causes.

## 13. Signals needing investigation

| Signal | Hypothesis to check | Evidence to gather |
| --- | --- | --- |
| 100% error filter yet few error spans kept by it | Broad filter above processed the spans | Order of enabled filters and intersection cases |
| Root found, child attribute search returns nothing | Child span only in display context or outside indexed set | Span ID, actual attributes, and indexing source |
| Service-only query returns results, adding attribute returns empty | Attribute not on that service's span or value differs | Per-span details of a sample trace |
| Live Search has data, history does not | Span ingested but not selected by retention | Query mode, time range, effective config at generation time |
| Added facet yet still unsearchable | Issue lies in data, query, or indexing | Key/type/value, target span, and data source |
| Changing order increased indexed volume | High-keep exception gained precedence over baseline filter | Intersecting span count and rates of both branches |
| Span search succeeds yet trace query is empty | Both queries use different datasets or relationships | Trace query source and both component span queries |
| Results differ from dashboard or monitor | Product evaluates a different span set or condition | Full query, retention source, time window |

Do not edit instrumentation, ingestion rates, and the entire retention list simultaneously without a clear hypothesis. Narrowly scoped changes help pinpoint root causes and reduce rollback effort.

## 14. Lab exercise

Use a test environment to design three filters for checkout: error, slow, and baseline sample. Choose a concrete slowness definition for the test endpoint; this is an exercise threshold, not a universal threshold for every service.

Follow this sequence:

1. Diagram the trace through checkout and payment, noting attributes on each span.
2. Write a query finding the checkout entry span and a separate query finding payment errors.
3. Tabulate spans matching one, two, or all three filters.
4. Compare two orderings: baseline-first vs. exceptions-first.
5. Predict which filter has precedence for each case before observing.
6. Generate new data, confirm ingestion, then test queries in the appropriate indexed source.
7. Open a trace from a found span and compare displayed spans with searchable spans.
8. If the account supports it, test a question across two spans with Trace Queries on the corresponding dataset.
9. Record usage changes and explain them in span units rather than just counting visible traces.

The lab record must answer: which filter decides first, which spans are truly searchable, where query attributes reside, and why indexing cost increased. When these four questions have concrete evidence, the new retention policy becomes a configuration the operations team can explain and verify.