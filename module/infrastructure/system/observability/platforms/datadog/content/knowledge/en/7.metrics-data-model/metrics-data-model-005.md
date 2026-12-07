# Set, timer, and mapping from StatsD/DogStatsD

You want to know how many distinct values appear within an interval and how long an operation takes. StatsD/DogStatsD provides submission types suited for these two needs: **Set** and **timer**. However, results in Datadog are usually already aggregated, no longer a list of every element or every individual measurement.

A Set can become a gauge counting distinct values within the collection scope. A timer in DogStatsD follows the histogram mechanism and can generate multiple aggregated metrics. Understanding the mapping path helps you avoid mis-summing user counts, misreading units, or averaging local percentiles.

This lesson uses illustrative windows and numbers. Aggregation configuration, output lists, and metric export behavior can vary across StatsD servers, DogStatsD, and other exporters.

## 1. Learning objectives

After this lesson, you can:

- Read Set and timer payloads in StatsD/DogStatsD.
- Explain over which scope Set counts distinct values.
- Distinguish Set elements from metric tags.
- Explain how DogStatsD timers map to histograms and derived metrics.
- Choose consistent time units and operation boundaries.
- Recognize the limitations of locally aggregated distinct counts and percentiles.
- Design a small test to verify data from client to UI.

You should already know metric names, tags, and collection windows. You do not need to send data to a real organization to complete the exercises.

## 2. StatsD and DogStatsD: shared syntax foundation, inspect extensions

A metric payload typically has the basic shape:

```text
<metric_name>:<value>|<type>
```

For example:

```text
lab.unique_members:member-a|s
lab.operation_duration_ms:120|ms
```

DogStatsD adds capabilities such as tags using supported syntax:

```text
lab.unique_members:member-a|s|#env:lab,service:type-demo
lab.operation_duration_ms:120|ms|#env:lab,service:type-demo
```

In this lesson:

- `s` indicates Set.
- `ms` indicates timer with a duration value in milliseconds.
- The `|#...` portion contains tags for the metric context in DogStatsD.

Do not assume every server calling itself StatsD processes every DogStatsD extension. An exporter may alter names, suffixes, metric types, or aggregation behavior.

Before reading results, determine whether the client is sending to the Datadog Agent's DogStatsD, another StatsD server, or an intermediary converter.

## 3. Set counts the distinct values received

A Set collects elements and produces a result for the number of distinct values within the context and processing window.

Suppose a DogStatsD instance receives:

```text
lab.unique_members:member-a|s|#env:lab
lab.unique_members:member-a|s|#env:lab
lab.unique_members:member-b|s|#env:lab
lab.unique_members:member-c|s|#env:lab
```

There are four submissions, yet only three distinct elements. Within the window and context under consideration, the distinct result is 3.

With the DogStatsD Set pipeline, the result is represented as a gauge value for the distinct count per the collection mechanism. It does not become four counter events just because there were four payloads.

### Set differs from counter

```text
Counter:
Counts the number of occurrences or increment volume.

Set:
Counts the number of distinct values observed within the scope.
```

If the same request ID is sent twice, a counter may record two submissions, while a Set may record only one ID within the same scope. The two numbers answer two different questions.

Do not use Set instead of counter merely to "deduplicate" unless you have verified that the ID genuinely represents the same event and that the deduplication scope meets the requirement.

## 4. Set elements differ from metric tags

Compare:

```text
lab.unique_members:member-a|s|#env:lab,service:type-demo
lab.unique_members:member-b|s|#env:lab,service:type-demo
```

`member-a` and `member-b` are two values fed into the same Set. The tags are identical, so they belong to the same context in the example model.

If changed to:

```text
lab.unique_members:member-a|s|#env:lab,service:type-demo,user_id:member-a
lab.unique_members:member-b|s|#env:lab,service:type-demo,user_id:member-b
```

You have split the data into two tag contexts. Each Set may see only one element, while the number of metric series grows with users.

### Two different types of cardinality

| Scope | What grows | Impact to evaluate |
| --- | --- | --- |
| Elements in a Set | Number of distinct input values | Memory or aggregation resources, traffic, and sensitive data at the receiver |
| Tag combinations | Number of contexts or metric series | Metrics usage, querying, and manageability |

A Set with many elements does not automatically create a metric tag per element if tags are kept fixed. Nevertheless, the collector must still process that input data according to its implementation.

Do not put IDs into tags just because you want to count IDs with a Set.

## 5. Local distinct counts do not automatically become system-wide distinct counts

Suppose two Agents receive data:

| Agent | Elements seen | Local distinct count |
| --- | --- | --- |
| A | `member-a`, `member-b` | 2 |
| B | `member-b`, `member-c` | 2 |

System-wide there are three distinct elements. Summing the two gauges yields 4 because `member-b` is counted in both places.

Taking the average yields 2, and taking the max also yields 2. None of those three operations recovers the true global set in the example.

### Time windows are also a boundary

One Agent sees `member-a`, `member-b` in the first window and `member-b`, `member-c` in the next window. Summing the distinct counts of the two windows yields 4, whereas the distinct count across both windows is 3.

Once only per-window counts remain, you no longer have the element sets to perform a full union.

### Choose the tool based on the question

If you need an exact distinct count or an estimate mergeable across multiple sources and time intervals, choose a data solution with corresponding capabilities. You may need event data or an aggregation structure designed to merge distincts, along with appropriate retention and permission policies.

Do not call a sum of Set gauges "system-wide daily unique users" without proving the scope and union are valid.

## 6. Completeness and privacy of Sets

A Set only knows the values that actually reach the aggregation point. If payloads are lost in transit, filtered, or sampled, the result can differ from the true distinct count.

Do not arbitrarily sample Set data and expect the distinct count to remain unchanged. Estimating distinct counts from selective data requires a suitable method and assumptions, not merely multiplying the result by a generic factor.

Elements can also be sensitive identifiers. The fact that the output metric is just a number does not mean the IDs were never sent to the collector.

Hashing an ID can change its representation, yet does not automatically reduce the number of distinct elements or eliminate all data protection requirements. If user identities are not needed, pick other input data that answers the question while limiting personal information.

## 7. Timers measure the duration of an operation

Illustrative timer payload:

```text
lab.operation_duration_ms:120|ms|#env:lab,service:type-demo,operation:checkout
```

In this context, 120 is a duration observation of 120 milliseconds. It does not mean 120 checkouts.

A timer needs clear measurement boundaries:

```text
Start:
Before the operation to be measured.

End:
When the operation has completed per definition.
```

For example, measuring the time to enqueue a job differs from measuring the time for a worker to finish processing it. Both are useful if named and interpreted properly.

### Use a suitable clock to measure elapsed time

When measuring duration within a process, prefer a monotonic clock provided by the runtime. Wall-clock time differences can be affected by clock adjustments.

Calculation model:

```text
elapsed_ms = (monotonic_end - monotonic_start) × conversion factor to milliseconds
```

The factor depends on the source API's units. Java's `System.nanoTime()` returns measurements at nanosecond scale; another API may return seconds. Do not use the same factor for every library.

## 8. Client units must be verified

The timer wire type `ms` represents milliseconds in the pipeline under consideration. However, a client library method may accept a value or duration object in its own way.

For example, one helper might measure seconds and convert to ms before sending; another function might require the caller to pass ms directly.

Before using a client:

- What unit does the input parameter have?
- Does the helper automatically convert units?
- What type does the final payload use?
- Do the metric name and metadata match the value?

Measuring an operation around 100 ms yet sending 0.1 with type `ms` will create smaller data than expected if 0.1 was unconverted seconds.

Renaming the metric or assigning a unit on a graph does not automatically fix an incorrectly submitted numeric value.

## 9. DogStatsD timers are processed as histograms

In DogStatsD, timers follow the histogram mechanism for duration observations. The collector can produce multiple aggregated metrics instead of storing every measurement as a separate event.

Suppose within a 10-second window it receives:

```text
lab.operation_duration_ms:100|ms
lab.operation_duration_ms:200|ms
lab.operation_duration_ms:300|ms
```

There are three observations, with an average of 200 ms and maximum of 300 ms.

Outputs may include suffixes such as `.avg`, `.count`, `.max`, and percentiles depending on supported configuration. The actual list must be verified on the active pipeline.

| Output | Illustrative meaning | Proper reading |
| --- | --- | --- |
| `.avg` | Average duration in the aggregation context | Not the total time of all requests |
| `.max` | Maximum aggregated duration | Not a service-wide percentile |
| `.count` | Observation count, which may be time-normalized in the DogStatsD pipeline | Not the sum of duration values |
| Percentile metric | Percentile per local observation set and configuration | Not to be arbitrarily averaged across sources |

In the example window, the count portion relates to three observations. If represented as a rate over 10 seconds, it corresponds to about 0.3 observations/second. It is neither 600 ms nor three observations per second.

### Timers do not retain per-request IDs

After aggregation, you have metrics to track behavior, yet cannot inherently retrieve a specific request execution from timer metrics. To investigate a single execution, use logs or traces per your design and retained data.

Do not add request IDs to every timer tag to compensate for this limitation; doing so can cause metric combinations to grow sharply.

## 10. Averaging local percentiles is not a global percentile

Suppose:

- Agent A receives 1,000 observations, each around 10 ms.
- Agent B receives 10 observations, each around 1,000 ms.

Local P95 may be near 10 ms on A and 1,000 ms on B. The average of the two P95s is 505 ms.

Yet across all 1,010 observations, the vast majority are around 10 ms. The P95 of the whole set in the example is near 10 ms, not 505 ms.

Once only local percentiles are kept, the information needed to merge percentiles may no longer exist. This is a data limitation, not an issue solvable by changing chart types.

### Averages may need weighting

If complete averages and corresponding counts are available over the same scope, a weighted average can be calculated:

```text
(1,000 × 10 + 10 × 1,000) / 1,010 ≈ 19.8 ms
```

A simple average of the two averages yields 505 ms, completely different from the result above.

When counts are represented as rates, bring them to the same window and read the semantics properly before using them as weights. Do not mix the count of one window with the rate of another.

### When percentiles across multiple sources are needed

Consider a collection method supporting suitable distribution aggregation, such as distribution per your active Datadog capabilities. Check percentile configuration, tag sets, and associated usage.

Switching collection types only affects data generated under the new mechanism; it does not recover all observations from previously aggregated histograms.

## 11. Time boundaries change timer meaning

Several questions are easily mixed up:

| Measurement | Boundary |
| --- | --- |
| Intake time | From entering the handler until the job is accepted |
| Processing time | From when the worker starts until processing finishes |
| Queue wait time | From enqueuing until processing begins |
| End-to-end duration | From a defined start point to the final outcome to observe |

A timer that stops on enqueue does not reflect background processing time. For asynchronous work, end the measurement at the proper point or design data for separate stages.

Elapsed time is also not CPU time. An operation waiting on network or `sleep` can take a long time while CPU remains low.

If multiple operations run in parallel or nested, summing all durations does not automatically equal the time the user waited. Traces can supplement execution structure to explain this.

### Measure both success and failure paths

If timers are only recorded after success, failed or exception-throwing requests can vanish from the duration set. When requirements call for covering both, design recording at appropriate boundaries, such as a language's completion hook or `finally` block.

Outcome tags should be a bounded set, not entire dynamic error messages. When comparing, know whether the timer set includes errors and timeouts.

## 12. Mapping through another StatsD server must be confirmed

An application may send `|ms` to a StatsD server, which then exports data to a backend. This path may have its own naming, unit, and aggregator configuration.

Do not assume metrics will have the exact same names and types as when sent directly to the Agent's DogStatsD.

Check:

```text
Client and input unit
→ Wire payload
→ Receiving server
→ Window and aggregation
→ Exporter / backend mapping
→ Metric name, type, and unit in Datadog
→ Active query
```

A metric with a `.count` suffix may represent observations per second in one pipeline, yet another pipeline may export it differently. You must read the source's data contract.

Keeping the same metric name while changing the export path is a change that requires re-evaluation, not just changing a destination address.

## 13. Small test to confirm mapping

Use a dedicated lab metric name and a fixed tag set. Do not test changing the type of a production metric used by monitors.

### Testing Set

In a controlled collection interval, send elements:

```text
member-a, member-a, member-b
```

Conceptual expectation: three payloads, two distinct elements in the same context and window. Check the gauge output along with actual processing boundaries.

### Testing timer

Send three known observations:

```text
100 ms, 200 ms, 300 ms
```

Conceptual expectation: three observations, average 200 ms, max 300 ms in the same aggregation set. The count portion must be read according to unit and window.

### Record evidence

- Send time and timezone.
- Receiving Agent or server.
- Relevant aggregation configuration.
- Input and output metric names.
- Type in Datadog and unit.
- Query, rollup, and tag set.

Payloads can land across flush boundaries, so results may be split across multiple windows. If so, explain via timing and processing mechanism before concluding the type is wrong.

Do not increase load or loop indefinitely. A small set with clear timestamps is usually more useful than large volumes of hard-to-control data.

## 14. Cardinality, cost, and sensitive data

Set and timer have different types of cost at each stage:

- Set must process distinct elements within the aggregation scope.
- Timer/histogram can generate multiple derived metrics.
- Every additional tag combination can increase the number of metric contexts.
- Logs or traces holding individual details have their own usage and retention periods.

Do not infer cost solely from the number of metric names in source code. Inspect output data, metric types, tags, and the product's usage model.

Avoid placing user IDs, session IDs, or request IDs in default tags of every timer. For Set, having IDs in the value rather than tags still requires evaluating the data transmitted to the receiver.

Values in this lesson are dummy data. Do not use tokens, emails, or sensitive information as lab elements.

## 15. Common interpretation mistakes table

| Statement | Why is it not quite right? | How to verify |
| --- | --- | --- |
| Set counts payloads | Set counts distinct elements in scope | Send duplicate elements and compare |
| Summing Sets across Agents is global distinct | One element can appear in multiple places | Inspect sets and merging model |
| Set does not affect cardinality | Tags and elements are two different scopes | Check both aggregation resources and tag combination count |
| Timer 120 means 120 requests | 120 is a duration value | Inspect `ms` type and unit |
| Timer `.count` is total duration | It relates to observation count per mapping | Read metadata and query |
| Averaging per-Agent P95 is service P95 | Percentiles do not merge that way | Use appropriate distribution data |
| Renaming to `_ms` changes the unit | Numeric values were not converted | Check client and payload |
| Logs share service name so request can be found from timer | Timer does not retain individual execution identity | Design logs/traces and proper correlation |

## 16. Thought-practice exercise

Two Agents receive data across two windows:

```text
Window 1:
Agent A: user-a, user-b
Agent B: user-b, user-c

Window 2:
Agent A: user-a
Agent B: user-c, user-d
```

Answer the following:

1. What is the local distinct count at each Agent and window?
2. What is the distinct count of the entire element set?
3. Why does merely summing local gauges fail to recover that distinct count?
4. What changes if each user ID is added as a Set tag?

Next, a client measures 0.2 seconds yet sends the timer payload `0.2|ms`:

5. What is the unit discrepancy?
6. What value should the payload represent if using ms?
7. Which derived metrics should be inspected and how should the count portion be read?
8. If timers are recorded only for successful requests, what limitation does the dataset have?

An answer is satisfactory when it distinguishes distinct scope, values vs. tags, wire units, and observation counts vs. total duration.

## 17. Self-check

1. What two different questions do Set and counter answer?
2. Why does a Set outputting a single number not mean the collector never received IDs?
3. How are local distinct counts bounded by Agent, tags, and windows?
4. How does a DogStatsD timer relate to a histogram?
5. Why can a timer appear as multiple metrics in the UI?
6. At what step can a client helper cause you to confuse units?
7. Why is an average of P95s not the P95 of the entire set?
8. How should asynchronous measurement boundaries be designed?
9. When migrating from another StatsD server to DogStatsD, which mapping layers must be re-verified?

Answer using a concrete input set, aggregation scope, and expected output data. This approach makes Sets and timers meaningful measurement tools rather than mere symbols in a payload.