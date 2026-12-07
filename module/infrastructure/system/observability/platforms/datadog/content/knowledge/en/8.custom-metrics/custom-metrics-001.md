# Designing a Metric from a Business or Operational Question

A custom metric is valuable when it helps answer a question and leads to a decision. "We need more payment metrics" is too broad. "Has the technical error rate of payment calls increased enough to warrant investigation?" identifies what to measure, the scope, and the potential action.

In Datadog, sending a number is only part of the design. You need to define when the number is generated, what it represents, which group it belongs to, and how it is aggregated. If these are unclear, a dashboard may look polished while each team interprets it differently.

This lesson walks through a process from question to metric contract, using payment and queue examples. The goal is to produce data that is observable and actionable, with verifiable semantics and controlled collection cost.

## 1. Start with the Decision to Support

A good question should have four parts:

```text
Subject + phenomenon + scope + decision
```

Examples:

| Initial question | Question suitable for measurement design |
| --- | --- |
| Is payment working fine? | In production, have technical errors on payment calls increased above the acceptable level to require investigation? |
| Is the queue having issues? | Are ready jobs waiting too long before being processed? |
| Are jobs running well? | Does completion throughput keep up with incoming work and keep wait time within limits? |
| Is the new version faster? | For comparable request types and load, has the duration distribution changed between the two versions? |

Then ask the people who will use the data: when the number changes, what will they do? A metric without a consumer or purpose may not need to be collected right away.

### Distinguish Questions About State, Events, and Distributions

- State: how many jobs are currently waiting?
- Event: how many jobs completed during the recent interval?
- Distribution: how long did each job have to wait?

The three questions should not share a single metric just because they all relate to a queue.

## 2. Process from Question to Metric

```mermaid
flowchart LR
    Q[Question and decision] --> S[Define scope and measurement boundaries]
    S --> T[Choose type and unit]
    T --> C[Choose tags and aggregation]
    C --> P[Choose submission path]
    P --> V[Verify with a finite scenario]
    V --> U[Dashboard, monitor, or report]
    U --> R[Review value and cost]
```

One question does not necessarily require only one metric. An error rate needs both a numerator and a denominator; queue processing capacity often needs inflow, outflow, backlog, and job age.

Conversely, a single metric can serve multiple views when its contract is clear and its grouping dimensions are appropriate.

## 3. Write the Contract Before Instrumenting

A minimal metric contract should include:

| Item | Question to answer |
| --- | --- |
| Name | Under what name is the metric queried? |
| Meaning | What is the exact quantity? |
| Observation unit | One request, one attempt, one checkout, or one job? |
| Type | Gauge, count/rate, or distribution? |
| Value unit | Job, request, byte, second, millisecond...? |
| Measurement boundary | When does it start/end or emit a value? |
| Scope | One queue, one instance, one service, or the entire system? |
| Tags | Which dimensions are needed for investigation or decision-making? |
| Missing data | When should there be no point, and when should 0 be sent? |
| Submission path | DogStatsD, API, custom check, or another appropriate mechanism? |
| Owner | Who maintains the definition and handles failures? |
| Verification | Which scenario proves the intended meaning? |

Example design document:

```yaml
metric_contract:
  name: commerce.payment.attempts
  meaning: completed_payment_attempts_by_terminal_outcome
  observation_unit: one_payment_attempt
  type: event_count
  unit: attempt
  emit_at: terminal_result_of_attempt
  owner: checkout-team
  tags:
    - service
    - env
    - outcome
    - region_when_known
  allowed_outcomes:
    - success
    - declined
    - technical_error
```

This is a conceptual contract, not a Datadog API schema. It must be translated into concrete instrumentation and collection mechanisms.

## 4. Choose the Right Observation Unit

### 4.1. Request, Attempt, and Business Outcome Are Different

A user checkout may call payment twice due to a retry. In that case, you might have:

```text
1 checkout
2 payment attempts
1 final checkout outcome
```

If the metric needs to measure communication errors to the payment service, attempts are a useful unit. If you need to know whether the user completed checkout, the final outcome is a different quantity.

Do not name a metric `checkout.completed` and increment it on every internal successful call if one checkout can trigger multiple calls. That breaks unit alignment with the question.

### 4.2. Technical Errors Differ from Business Declines

A payment declined due to business rules is not always a system error. You should separate meaningful outcome groups, for example:

| Outcome | Example meaning |
| --- | --- |
| `success` | Attempt finished successfully per the contract |
| `declined` | Rejected according to defined business rules |
| `technical_error` | Did not complete due to a technical error per system classification |

Specific definitions must match the source. A timeout may leave the actual transaction state unknown; a separate process is needed to determine the final outcome when the system has that behavior.

Do not use HTTP status as a complete substitute for business outcomes if the two layers have different semantics.

### 4.3. A Finite Counting Example

Suppose three checkouts reached a final outcome within the same test run:

| Checkout | Attempts | Final outcome |
| --- | --- | --- |
| A | Succeeded immediately | Succeeded |
| B | Technical error, then retry succeeded | Succeeded |
| C | Business decline | Did not complete due to decline |

Under the attempt-counting contract:

```text
Total completed attempts = 4
Success attempts = 2
Technical error attempts = 1
Declined attempts = 1
```

Under checkout outcomes:

```text
Checkouts with a final outcome = 3
Successful checkouts = 2
```

The technical error rate per attempt is 1/4 = 25%. The checkout success rate in the test set is 2/3. The two ratios do not contradict each other; they use different observation units.

## 5. Choose the Metric Type Based on the Question

### 5.1. Count for Defined Events

Use a count quantity when you want to know how many times an event occurred, such as a finished attempt or a completed job.

Distinguish incremental values from cumulative totals at the source. The submission path determines how they are converted into count/rate in Datadog. Do not send a cumulative total since startup as if it were the new count for each interval unless an appropriate handling mechanism is in place.

### 5.2. Gauge for State

Use a gauge for queue depth, busy workers, or current connections. The value describes state at the time of measurement per the contract.

If the queue is empty, send 0 when the source actually measures that state. If the source cannot be read, do not pretend and send 0. You may need a separate signal for collection health.

A gauge updated via in-app increments/decrements can drift if a process stops between two points. For state that requires reliability, consider re-measuring or reconciling against the actual source instead of relying solely on in-memory updates.

### 5.3. Distribution for Duration or Size

When you need to understand differences across requests, use appropriate distribution data—for example, checkout duration or wait time before a job starts.

If you need service-wide percentiles across multiple sources, choose a mechanism that can merge distributions properly, such as a properly configured distribution. Averaging local p95 values does not produce a service-wide p95.

### 5.4. One Question May Need Multiple Types

| Question | Set of quantities that may be needed |
| --- | --- |
| Is the queue keeping up? | Inflow/outflow volume, depth gauge, age of oldest ready job |
| Are requests getting stuck? | Completion duration distribution, in-flight count, age of waiting jobs |
| Are errors impacting users? | Attempt outcomes, final outcome, traffic volume, and latency |

Pick a minimal set sufficient to test the question. Do not create many near-duplicate metrics just because they are easy to emit.

## 6. Design Measurement Boundaries and Avoid Blind Spots

### 6.1. Where Does Duration Start and End?

`checkout.duration` could measure:

- From receiving the request until just before returning the response.
- Only the processing part after being dequeued.
- The entire asynchronous journey to the final outcome.
- A single dependency call, excluding overall retries.

Each measurement can be useful, but they require distinct names and contracts. Two sources with different boundaries should not be merged into one distribution simply because both use milliseconds.

### 6.2. Measuring Only Completed Work Can Miss Stuck Work

If latency is emitted only when a request completes, hanging requests do not contribute to that distribution. A clean-looking chart does not rule out many jobs waiting indefinitely.

You can add in-flight work count or oldest job age when that addresses an important blind spot. For queues, the wait-time distribution of jobs that have started does not describe jobs that are never picked up.

### 6.3. Defining Job Age in a Queue

A metric such as `shop.queue.oldest_ready_age` should state clearly:

```text
now - ready timestamp of the oldest ready job not yet picked up
```

If a queue holds jobs scheduled for the future, do not mix them into the ready backlog if the question is about capacity to handle current work.

When there are no ready jobs, a value of 0 can be a valid state under the contract. When the queue cannot be read, missing data must be handled separately.

## 7. Numerator, Denominator, and Time Windows

### 7.1. Error Rates Require the Same Observation Set

For attempts with a terminal outcome:

```text
technical_error_ratio =
    technical_error_attempts / all_completed_attempts
```

The numerator and denominator must share the same service, environment, region if partitioned, time window, and observation unit.

If two groups have different request volumes, do not take an unweighted average of each group's error rate and call it the system-wide rate. Total errors divided by total matching attempts is usually the right basis for that question.

### 7.2. A Zero Denominator Needs a Policy

Having no attempts in an interval is different from having zero errors in a set with traffic. You need to define how dashboards and monitors handle a zero denominator, missing data, or very low traffic.

Do not automatically fill in a 0% rate so everything looks healthy. You may need to show insufficient data or track traffic and collection health separately.

### 7.3. Started and Completed in the Same Minute Do Not Automatically Form Cohort Conversion

Suppose a checkout starts at 11:59:59 and finishes at 12:00:05. It falls into different minutes when counting started versus completed.

Dividing completed in a minute by started in the same minute may reflect the system's inflow/outflow rate, but it is not automatically the completion rate of the exact checkout group that started in that minute. When there is a backlog or long processing time, interval ratios can exceed 100% or fluctuate sharply without any counting bug.

If the question requires conversion for a specific cohort, you must use sources and methods that preserve item relationships within the cohort. Time-aggregated metrics may not be enough to reconstruct that relationship.

## 8. Choose Tags from Analysis Needs

A tag should have a reason: it is needed to scope, group, or identify ownership.

| Tag | Potential purpose | Notes |
| --- | --- | --- |
| `service` | Application identity | Keep consistent across signals |
| `env` | Separate lab/test/prod | Use a standard set of values |
| `outcome` | Distinguish outcomes | Finite set, clearly defined |
| `region` | Compare deployment locations | Assign only when source relationship is grounded |
| `queue` | Identify queue | Manage catalog and lifecycle |
| `route` or equivalent dimension | Compare endpoint types | Normalize routes, avoid per-resource URLs |
| `version` | Evaluate release changes | Weigh necessity and reasonable scope |

### 8.1. Choose Stable Error Classes

Do not put an entire exception message into a tag. A message can contain IDs, input data, or continuously changing text.

You can use a `reason_class` with a finite list if it aids investigation. Unclassified errors need a clear policy and detailed source context in logs/traces for deeper inspection.

### 8.2. Keep Granular Identifiers in the Right Signals

Request IDs, trace IDs, customer IDs, and order codes usually do not belong in metric tags. They can create high cardinality or carry unnecessary data.

Metrics measure scale; logs and traces retain the details of an individual execution by design. Shared `service`/`env`/`version` dimensions help pivot across layers without turning every ID into a metric series.

### 8.3. Estimate Realistic Combinations

Do not just count the number of keys. Look at how many values each key has and which combinations actually occur. A dimension with a new value per request can dominate series count even when only a single tag is added.

Dependent dimensions do not need to be multiplied mechanically as if every combination existed. Use an initial estimate and then verify against actual usage data after rollout.

## 9. Choose a Submission Path and Understand Reliability

| Path | What to verify |
| --- | --- |
| DogStatsD to Agent | Receiver address, data type, batching, flush, and transport delivery guarantees |
| Direct API | Authentication, schema, timestamp, limits, batch/retry, and duplicates |
| Custom Agent check | State source, collection schedule, timeout, schema errors, and collection signals |
| Metrics derived from logs/traces where supported | Whether the source set is complete, any filtering/sampling, and selection/aggregation definitions |

A metric derived from error logs does not automatically represent total failed requests if logs can emit multiple lines per request or are filtered. A trace set biased toward keeping errors or slow requests should also not be treated as a representative sample without understanding the source mechanism.

### 9.1. Boundaries with Durable Transactions

If a metric is emitted before a transaction commits, a rollback can leave behind a count that does not match the real outcome. If it is emitted after commit, the process may stop before sending.

This is a boundary issue between business outcomes and telemetry. Choose an appropriate level of accuracy and a reconciliation mechanism. If durable event emission or idempotency handling is needed, solve it in the source architecture; a metrics pipeline does not automatically provide exactly-once guarantees for every transaction.

### 9.2. Timestamps Must Follow the Same Contract

One source may measure at event time, while another sends at the time the collector reads it. If data arrives late, queries may not match expectations.

Define timestamps and ingestion path limits. Clocks, timestamp units, and query windows are part of metric verification.

## 10. Design Queries Up Front to Test the Contract

Suppose `commerce.payment.attempts` is emitted using an appropriate count type with defined outcomes. You may want to view total attempts in scope:

```text
sum:commerce.payment.attempts{env:prod,service:checkout-api}.as_count()
```

If the metric goes through the corresponding count/rate mechanism, the count representation lets you view volume per interval. Use the actual data type—do not apply this mechanically to a gauge.

The technical error numerator filters further:

```text
sum:commerce.payment.attempts{env:prod,service:checkout-api,outcome:technical_error}.as_count()
```

The ratio is then computed from the two matching quantities according to the window and formula mechanism used. Designing queries up front helps catch missing tags, conflicting outcomes, or metrics missing the required denominator.

For a queue gauge:

```text
avg:shop.queue.depth{env:prod,service:checkout-worker} by {queue}
```

`avg` is only an illustrative choice. If multiple sources measure the same queue or independent queues, you must choose an aggregation aligned with the actual sources to avoid double counting or losing scale.

## 11. Verify with a Small Scenario

A good test has finite inputs and clear expectations, like the three checkouts A/B/C above.

| Scenario | Expected data meaning |
| --- | --- |
| One successful attempt | Counts one `success` attempt outcome |
| Technical error then successful retry | Two attempts, one successful checkout outcome |
| Business decline | `declined` outcome, not folded into technical errors |
| Queue has 0 jobs | Gauge 0 if source measures validly |
| Unable to read queue | Do not emit a fake gauge 0 |
| Stuck request | No completion latency yet; state signals reflect it if designed |
| Process restart | Handle resets/lifecycle correctly per metric type and source |

These expectations describe the logical contract. In end-to-end verification, also confirm whether buffering, transport, sampling, and actual retained data affect results.

### How to Record Results

1. Record the time, `service`/`env`/`version`, and test change.
2. Confirm the source logic emits the right event or state.
3. Check the Agent/collector or appropriate API response.
4. Locate the new data in Datadog.
5. Reconcile name, tags, unit, type, and aggregation.
6. Note any mismatch at the last boundary with confirmed evidence.

Do not increase test volume indefinitely just hoping to see data. A small run with an identifying marker and a clear contract makes diagnosis much better.

## 12. Turn Metrics into Operational Objects

### Dashboard

Name widgets by quantity and unit. Show rates alongside appropriate traffic; latency alongside sample count or traffic; and queue depth alongside job age when that is the question being answered.

### Monitor

Define the impact threshold requiring action, evaluation window, threshold, grouping scope, and missing-data handling. Do not use thresholds from aggregated lab values as production thresholds.

### Notifications and Ownership

Notifications should state the service, environment, condition, and where to start investigating. Team tags help with metadata but do not guarantee routing on their own; configure routing alongside a destination test.

### Reports

If a metric is used for reporting, document accuracy limits, period definitions, and cohorts. Do not turn an operational chart into a source of transaction figures simply by renaming the report.

## 13. Lifecycle and Cost of a Custom Metric

After deployment, check whether the metric is used and still answers the right question. Inspect series count, tags, volume, and unusual changes.

A single metric name can have many contexts; histograms can emit multiple statistics; distributions have their own aggregation/percentile configurations and usage behavior. Cost accounting should be verified in the actual account.

When changing meaning, units, or types incompatibly, consider a new name and a migration plan for dependents. Do not let the same name carry two meanings in a way that readers of historical data cannot recognize.

When a metric no longer has a source or consumer, review the collector, monitors, and documentation. A repeatedly failing source or a metric no one understands is a sign for lifecycle cleanup, not data to keep forever.

## 14. Common Design Mistakes

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| Starting with a metric name before the question | Data exists with no clear use | Write down the decision and scope to support |
| Mixing attempts with business outcomes | Misleading rates and counts | Separate observation units and measurement boundaries |
| Treating every decline as a system error | Alerts do not reflect real issues | Classify outcomes by business vs. technical |
| Measuring only completed work | Stuck work goes unseen | Add state/job-age signals when needed |
| Using same-minute completed/started as cohort conversion | Ratios skew due to latency and backlog | Pick a method suited to cohort questions |
| Filling missing source reads with 0 | Creates false healthy signals | Separate measured values from collection errors |
| Precomputing per-host rates then averaging | Ignores differing traffic volumes | Keep numerator/denominator and aggregate properly |
| Attaching per-request IDs to tags | Sharp rise in cardinality and granular data | Keep stable dimensions; use logs/traces for detail |
| Having no owner | Definitions and dependents drift over time | Maintain a contract and change process |

## 15. Design Exercise from a Question

Choose a real question or an approved synthetic scenario:

1. Write the subject, phenomenon, scope, and decision.
2. Define the observation unit and start/end boundaries.
3. Choose a small set of metrics sufficient to answer the question.
4. Write the contract for name, meaning, type, unit, and source.
5. Identify required tags and their value sets.
6. Check numerator/denominator or aggregation if applicable.
7. State how retries, missing data, and unfinished work are handled.
8. Select the submission path and its reliability limits.
9. Design a finite test run with concrete count/value expectations.
10. Sketch the dashboard or monitor and assign an owner.
11. Assess cardinality and how usage will be tracked post-rollout.
12. Record one question the metric set cannot answer yet, along with the additional signal needed.

A design meets the standard when someone else can read the contract and produce the exact same data meaning. When the question, measurement point, context, and aggregation align, custom metrics in Datadog become a decision-support tool rather than just numbers emitted by an application.