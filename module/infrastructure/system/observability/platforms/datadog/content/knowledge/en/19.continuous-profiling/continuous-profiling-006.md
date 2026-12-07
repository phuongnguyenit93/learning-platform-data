# Reading Flame Graphs and Comparing Profiles Over Time

A flame graph helps find code paths that consume significant resources in a profiling dataset. However, a wide frame does not automatically mean a function itself uses a lot of CPU, a frame on the right does not mean it ran later, and red in a comparison view is not enough to conclude a release caused a regression.

This lesson belongs to the **Continuous Profiling** chapter of the Datadog module. You will read a profile using the right metric, separate a function's own cost from its callees' cost, and compare two intervals with clear conditions and denominators.

The ultimate goal is to form an evidence-backed optimization hypothesis: which code changed, by how much, under what workload, and what needs to be verified next.

## 1. Identify What Profile You Are Viewing Before Looking at the Chart

Before each reading, note four pieces of information:

| Information | Examples |
| --- | --- |
| Scope | Service, env, version, host/process, or endpoint |
| Time range | Single profile or set of profiles over a window |
| Metric | CPU time, allocated bytes, allocations, wall time… |
| Unit | CPU seconds, bytes, object count, or corresponding unit |

Datadog lets you search profiles by facets such as service, environment, version, host, and runtime. Available profile types depend on the language. [Source: Profile Visualizations](https://docs.datadoghq.com/profiler/profile_visualizations/).

A wide allocations flame graph does not prove the same code path uses a lot of CPU. A CPU profile does not describe all request wait time. Profile Types documentation distinguishes these metrics, including allocations vs. live heap and CPU vs. wall time. [Source: Profile Types](https://docs.datadoghq.com/profiler/profile_types/).

A good opening description before investigating is:

> Viewing CPU profile of `orders-api`, env `lab`, version `v2`, in a steady window after warm-up.

Saying “this function is the widest” is meaningful only when readers know widest by which metric and dataset.

## 2. Geometry of a Flame Graph

A frame represents a unit of code at the selected display level, such as a method or line. Width represents the frame's contribution to the selected profiling metric; child frames represent code called by the parent frame. [Source: Profiling Flame Graph Widget](https://docs.datadoghq.com/dashboards/widgets/profiling_flame_graph/).

In Datadog's layout, call chains can be read from parent rows down to called code rows:

```text
handleOrder
  |
  +--> parseInput
  |      |
  |      +--> normalize
  |
  +--> encodeResponse
  |
  +--> writeResult
```

The diagram above shows only call relationships, not proportions via width.

Misreadings to avoid:

- Horizontal position is not a timeline axis for an individual request.
- Vertical height is not latency or severity.
- A function appearing in multiple places may be called via different call paths.
- A very wide frame at the framework layer may simply enclose many child operations.

Flame graphs merge stacks with related structure to show distribution; horizontal order does not indicate whether a specific call happened earlier or later. [Source: Brendan Gregg — Flame Graphs](https://www.brendangregg.com/flamegraphs.html).

When you need to know when a CPU spike happened or which threads overlapped, use time-axis data such as a timeline rather than inferring from horizontal position in a flame graph.

## 3. Total Cost and Self Cost Answer Different Questions

Consider a model of 200 normalized CPU sample units:

| Frame | Total/inclusive | Self/exclusive | Main child paths |
| --- | ---: | ---: | --- |
| `handleOrder` | 200 | 20 | `parseInput`, `encodeResponse`, `writeResult` |
| `parseInput` | 80 | 30 | `normalize` |
| `normalize` | 50 | 50 | None in model |
| `encodeResponse` | 60 | 60 | None in model |
| `writeResult` | 40 | 40 | None in model |

In this model:

```text
handleOrder total
= handleOrder self + parseInput total
  + encodeResponse total + writeResult total
= 20 + 80 + 60 + 40
= 200

parseInput total
= parseInput self + normalize total
= 30 + 50
= 80
```

`handleOrder` is widest because it encompasses all of the work. If the goal is reducing CPU executed directly inside a single function, `encodeResponse` with self cost 60 is worth examining before `handleOrder` with self cost 20.

If the goal is changing an entire processing path, `parseInput` with inclusive cost 80 remains a meaningful candidate, though note that 50 units sit inside `normalize`.

Do not add a parent's inclusive cost to a child's inclusive cost and call it total CPU:

```text
200 + 80 + 50
```

That addition double-counts the same samples multiple times.

Datadog provides a method top list using self time in the CPU view. Thus, the widest frame in the graph and the top method in the self-time list can be two different yet both valid results. [Source: Flame graph and self time](https://docs.datadoghq.com/profiler/profile_visualizations/#flame-graph).

Sample units in the example are also not the number of times a function was called. A slow function can accumulate many samples even with fewer calls than a very fast function.

## 4. Read a Branch Outside-In, Then Verify with Tooltips

A single-profile reading workflow:

1. Confirm scope, profile type, and unit.
2. Locate branches accounting for a large share of the metric.
3. Follow parent frames to understand the call path.
4. Check which frames have large self cost.
5. Hover to record displayed values and percentages.
6. Reset focus when comparing back against the whole profile.

Example hypothetical path:

```text
HTTP handler
  -> OrderController.lookup
     -> ResponseAssembler.build
        -> DateFormatter.format
```

Seeing `DateFormatter.format` is a clue, not a conclusion to replace the date formatting library. Verify how many times logic invokes it, what differs in the input data, and whether cost sits in the method itself or a child call.

When zooming or focusing on a branch, check the denominator of the displayed percentages. A 70% share inside a focused branch may not be 70% of the entire service.

Likewise, do not treat colors in a standard flame graph as the same convention as colors in the comparison view. Check the legend and color/sort options currently active.

## 5. Pick Complementary Views When the Graph Is Not Enough

| Need | Suitable complementary view |
| --- | --- |
| Identify which call paths have large cost | Flame graph |
| Find methods with high self cost | Method top list/table |
| Aggregate a method called from many places | Call graph or suitable table |
| Inspect spikes and thread activity over time | Timeline |
| Connect code to slow requests | Trace–profile integration if supported |

Datadog's call graph represents each method as a node along with call relationships; timeline helps observe work distribution over time for a process/profile. [Source: profiler visualizations](https://docs.datadoghq.com/profiler/profile_visualizations/).

For instance, a small branch in a five-minute aggregated profile can still cause brief spikes impacting tail latency. An aggregated flame graph highlights cumulative totals; timeline or specific traces help inspect spikes.

Conversely, a method with high inclusive cost from sitting on multiple call paths is not necessarily where code needs fixing. A self-cost top list helps locate where the resource in question is actually consumed.

Combine views to test the same hypothesis. You do not need to open every visualization once the profile and supporting evidence clearly point to the next step.

## 6. Comparing Two Periods Starts with a Question

Helpful questions:

- Did release `v2` increase CPU per checkout request?
- Did the formatter change reduce allocations under the same workload?
- Did a latency increase coincide with a new code path or only a traffic shift?
- In which branch does the canary profile differ from the baseline group?

Datadog supports comparing two profiles or two sets of profiles across time/tags; results are most meaningful when workloads are similar. [Source: Compare Profiles](https://docs.datadoghq.com/profiler/compare_profiles/).

Before opening a comparison, fill out this table:

| Attribute | A — baseline | B — target |
| --- | --- | --- |
| Service/env | Fill actual | Fill actual |
| Version | Fill actual | Fill actual |
| Time window | Fill actual | Fill actual |
| Profile type/unit | Fill actual | Fill actual |
| Process/instance count | Fill actual | Fill actual |
| Traffic and request mix | Fill actual | Fill actual |
| Runtime/SDK/engine | Fill actual | Fill actual |
| Warm-up/background jobs | Fill actual | Fill actual |

Equal durations are not enough if one window processed twice as many requests or ran more background jobs. Two versions might also run on different instance sizes.

## 7. Understand A–B Direction and the Comparison Legend

In a comparison, clearly establish A as baseline and B as target. Datadog currently uses this color legend:

| Color in comparison | Meaning across sets A–B |
| --- | --- |
| Red | Method used more in B |
| Green | Method used less in B |
| Purple | Method only present in A |
| Blue | Method only present in B |

Opening comparison from a single profile sets the viewed profile as B; baseline A can be a time/tag-filtered set or a specific profile. Read tooltips and the selected metric to understand differences. [Source: comparison view and colors](https://docs.datadoghq.com/profiler/compare_profiles/#accessing-the-comparison-view).

Red is a signal to investigate, not a “bad code” badge. If B handled more work, higher total cost may be expected.

Similarly, blue simply indicates the frame appeared in B within the compared dataset. It may be new code, a renamed method, inlining/symbolization changes, or a rare branch that happened not to be sampled in A.

Swapping A and B reverses the direction of change. Label baseline and target explicitly in reports so readers do not have to guess from a colored screenshot.

## 8. Distinguish Absolute Values from Relative Shares

Consider a hypothetical model:

| Metric | A | B |
| --- | ---: | ---: |
| Total CPU of compared set | 100 s | 200 s |
| CPU of method M | 30 s | 40 s |
| Share of M | 30% | 20% |
| Requests in same workload set | 10,000 | 20,000 |

Three different observations can be written:

```text
Absolute CPU of M:
40 - 30 = +10 s, up roughly 33.3%

Share of M:
20% - 30% = -10 percentage points

CPU of M per request in the model:
A: 30 s / 10,000 = 3 ms/request
B: 40 s / 20,000 = 2 ms/request
```

M occupies a smaller share, consumes more total CPU, yet uses less CPU per request in the model. All three statements are consistent.

Conversely:

| Metric | A | B |
| --- | ---: | ---: |
| Total CPU | 100 s | 80 s |
| CPU of M | 20 s | 24 s |
| Share of M | 20% | 30% |

Here total CPU decreased while M rose in both absolute value and share. Looking only at a normalized percentage chart or only at service totals can miss part of the story.

When the UI applies normalization or percentages, record the denominator and retain original figures from tooltips/tables as needed. Do not assume two equally wide frames mean equal CPU seconds when profile totals differ.

## 9. Conditional Normalization by Workload

Metrics computable for a controlled set:

```text
CPU per request
= total CPU of selected process set / corresponding request count

Allocated bytes per request
= total allocated bytes of matching set / request count

CPU per second of window
= total CPU / observation duration
```

These formulas are useful only when numerator and denominator share the same scope, time range, and matching coverage.

For example, a profile from a single pod divided by cluster-wide request count yields an invalid number. A service-wide profile containing background jobs divided by HTTP requests alone must also be interpreted carefully.

Factors to control:

| Factor | How to clarify the comparison |
| --- | --- |
| Different request mix | Compare by similar endpoint/work type |
| Different traffic | Keep raw numbers and per-work-unit metrics |
| Autoscaling | Record process/instance coverage of both sets |
| Background jobs | Separate scope or note corresponding background activity |
| Warm-up/GC | Choose steady windows and inspect runtime activity |
| SDK/engine changes | Assess collection impact before attributing to code |

Do not use request counts derived from sampled spans without verifying what they represent. Denominators should come from an appropriate counter or a known lab workload.

A CPU/request ratio here is a resource normalization metric, not the latency of a single request. Multiple threads can burn CPU concurrently; requests can also wait on non-CPU I/O.

## 10. Case Study: Formatter Cost Increases After Release

Suppose the orders team checks two five-minute post-warm-up windows. Both sets cover the same service, instance count, and 10,000 requests with similar request mix. Background jobs are controlled in the model.

Estimated CPU figures for illustration:

| Work category | A — v1 | B — v2 | Change |
| --- | ---: | ---: | ---: |
| Serialize/format self CPU | 30 s | 60 s | +30 s |
| Cache-related self CPU | 48 s | 36 s | -12 s |
| Remaining self CPU | 42 s | 54 s | +12 s |
| Total | 120 s | 150 s | +30 s |

Total CPU/request in the model:

```text
A: 120 s / 10,000 = 12 ms CPU/request
B: 150 s / 10,000 = 15 ms CPU/request

Difference: +3 ms CPU/request, a 25% increase
```

Serialize/format rose from 25% to 40% of total CPU. Caching dropped in both absolute value and share; those savings did not offset the increase in the formatter and other work.

From this, the team can form a hypothesis:

> `v2` changed formatting behavior or formatting frequency in the serialization path, increasing CPU on the same workload.

This is not yet complete causal proof. Next steps can include:

- Focus on the exact call path passing through the formatter.
- Inspect self cost and child calls.
- Review code diffs and input data.
- Inspect the allocation profile for the same set.
- Run a narrow test change under a similar workload.

If p95 also increased simultaneously, record that as corroborating evidence. Do not infer p95 from total CPU/request or equate CPU percentage increase with latency percentage increase.

## 11. Finding New Code, Disappearing Code, and Changed Call Paths

In a comparison, a frame present only in B may point to a new execution path:

```text
A:
buildResponse -> cachedFormatter

B:
buildResponse -> newFormatter -> parsePattern -> allocateBuffer
```

What to verify is whether the new branch genuinely performs extra work or merely changed representation.

Possible reasons for shape changes:

| Cause | Evidence to cross-check |
| --- | --- |
| Refactoring/renaming | Commits and symbol names |
| Added business branch | Request mix or feature flags |
| Different JIT/inlining/runtime | Runtime/engine and collection settings |
| Missing symbols/truncated stacks | Incomplete or unreadable frames |
| Low sampling | Small branches appearing/disappearing unstably |
| Different scope | Inconsistent endpoint/process/time windows |

Do not declare a disappeared frame “optimized to zero” if set B was too small or never exercised that path.

Likewise, do not treat a very deep frame as automatically indicating a recursion bug. Read actual frame names and call paths; depth is structural information, not cost magnitude.

## 12. Connect Aggregated Profiles with Traces and Timelines

A service-level flame graph can blend work from many requests, threads, and jobs. When you need to explain one slow request, narrow down using trace–profile integration or timeline if supported by the runtime.

Datadog exposes different scopes when opening profiling from a trace, such as span with children, span alone, span time range, and full profile. They do not represent the same dataset. [Source: Investigate Slow Traces or Endpoints](https://docs.datadoghq.com/profiler/connect_traces_and_profiles/).

An investigation flow:

1. Use metrics to locate the problematic time window.
2. Use comparison to find call paths with increased cost.
3. Pick a slow trace matching the endpoint/version.
4. Check which profile scope applies to that trace.
5. Use timeline to inspect waiting, CPU, or runtime activity over time.
6. Return to aggregated profiles to assess how widespread the hypothesis is.

A function taking substantial CPU in a full-process profile may belong to a background job outside the open request. Conversely, a rare yet very slow request may not dominate the service-wide CPU profile.

Do not use a single trace to represent all traffic; nor should you use an aggregated profile to assign every hotspot to one specific request.

## 13. Performing Comparisons in Datadog

Control names and positions can change across UI updates, yet the values to set remain scope A, scope B, and metric.

A practical workflow:

1. Open APM > Profiles and select service and environment.
2. Pick the profile type matching your question.
3. Find baseline window A and target window B.
4. Use Comparison or Compare/Compare To to open the comparison.
5. Re-verify version, tags, timestamps, and metric on both sides.
6. Read the legend and hover frames with large changes.
7. Record raw values, shares, and necessary workload conditions.

Datadog supports entering comparison from the Comparison page, from a single profile, or from an aggregated profile in the Explorer. [Source: Compare Profiles](https://docs.datadoghq.com/profiler/compare_profiles/).

A comparison does not need bright contrasting colors to be valuable. If two sets look similar, that is still useful evidence supporting the hypothesis that a code change caused no major difference in that metric under the tested workload.

When saving findings, keep query/profile links and metric tables. Profiling data has a retention period; a link alone does not guarantee the baseline stays available indefinitely. If long-term evidence is needed, use export/retention options permitted by your organization. [Source: Continuous Profiler](https://docs.datadoghq.com/profiler/).

## 14. Lab Exercise: Read One Profile, Then Compare Two Windows

Prepare a lab service with Continuous Profiler enabled and a repeatable workload. You do not need to alter the entire application; pick one processing path clear enough to recognize in stacks.

### Step 1 — State Question and Metric

For example: “Does variant B reduce allocated bytes in serialization for the same number of requests?” Specify allocations vs. allocated bytes clearly; do not treat the two names as the same metric.

### Step 2 — Collect Baseline

Run the workload after warm-up, recording version, request count, request mix, instance count, and time range. Locate a profile with matching data.

Inspect one wide branch and record total/self cost of at least three frames. Explain what belongs to parent code and what sits in callees.

### Step 3 — Collect Target

Change one intentional factor, such as formatter reuse or configuration in the lab. Re-run a similar workload and note any factors that still differ.

If workloads cannot be made identical, document that limitation and prepare denominators for analysis; do not pretend the two sets are equivalent.

### Step 4 — Open Comparison and Read the Right Direction

Set A as baseline and B as target. Confirm metric and legend. Select three areas:

- One area increasing in B.
- One area decreasing in B.
- One area appearing on only one side, if present.

If one category is absent, mark it as not observed; do not invent findings just to fill a table.

### Step 5 — Compute Supporting Figures

Use raw values and recorded workloads to compute appropriate deltas. State clearly that these are estimates from profiling and note which denominator was used.

Do not sum inclusive costs across parent-child levels. Do not mix CPU seconds with latency milliseconds.

### Step 6 — Write Conclusion and Next Verification

Result template:

```text
Question:
Baseline A:
Target B:
Profile type and unit:
Scope/filters:
Workload and coverage:

Changed call path:
A / B values:
Absolute delta:
Relative delta:
Share in each set:
Per-work-unit metric if available:

Evidence from traces/timeline/metrics:
Hypothesis:
Limitations:
Next verification step:
```

A solid conclusion might be: “formatter branch allocations dropped under the lab workload; insufficient evidence yet to conclude production latency decreased.” Confidence must match the scope of evidence.

## 15. Common Reading Mistakes and Corrections

| Hasty conclusion | What to verify |
| --- | --- |
| Frame on the right ran later | Flame graphs are not timelines |
| Parent frame is wide so that method uses the most CPU itself | Compare total vs. self cost |
| Percentage dropped means absolute CPU dropped | Also check total CPU and raw values |
| Total CPU rose means per-request efficiency fell | Check request count and mix |
| Frame only in B is definitely a new bug | Cross-check code, symbols, sampling, and scope |
| Two five-minute windows make a fair comparison | Check workload, instances, and background jobs |
| CPU profiles explain all latency | Check waiting data and traces/timeline |
| High allocations prove a memory leak | Check live heap/retention and other evidence |
| A small sample disappearing means it was optimized | Check coverage and stability |
| Every log/trace in the same hour belongs to the hotspot | Confirm process, endpoint, and context |

A good-looking flame graph does not substitute for a well-formed question. Always state metric, scope, and conditions before judging size or color.

## 16. Self-Assessment

Explain in your own words:

1. Why can a controller's inclusive cost be large while its self cost is small?
2. Why can a method's CPU increase while its percentage share drops?
3. When should you use CPU/request, and what conditions make that division invalid?
4. What changes can cause a frame to appear only in B?
5. When do you need a timeline or trace instead of an aggregated profile?
6. What additional evidence does a profiling finding need before attributing a regression to a release?

You have mastered reading and comparing profiles when you can connect graph shapes to numbers, workloads, and testable hypotheses. Continuous Profiler then helps pinpoint where to investigate and measure the effect of code changes over time on solid ground.
