# Top Lists, Ranking, and Group Comparisons

A system can have hundreds of hosts, many services, and many regions. Plotting every series on one graph makes it hard for viewers to spot the group needing attention. A Top list reduces results into an ordered list, helping answer questions like which host uses the most CPU, which service generates the most errors, or which region has the largest backlog.

That order depends entirely on the ranking criterion. The group with the most errors is not necessarily the one with the highest error rate; the group with the largest p95 does not necessarily affect the most requests. A ranking table is only useful when quantity, scope, window, and time-reduction method are clearly defined.

This lesson walks through designing Top lists in Datadog and using them to compare operationally meaningful groups.

## 1. What Steps Does a Top List Perform?

A simple model:

```text
Choose metric and scope
  → group
  → compute representative value for each group in the window
  → sort
  → display N groups
```

| Component | Question |
| --- | --- |
| Metric/formula | Ranking by what quantity? |
| Filter | Which environment, service, region, or resource? |
| Group by | Does each row represent a host, service, or combination? |
| Window | Comparing over which interval? |
| Representative value | Average, sum, max, or which supported statistic? |
| Sort direction | High to low or low to high? |
| N | How many groups to display? |

Changing one component can alter the order even without any new failure in the system.

```mermaid
flowchart LR
    M[Metric or formula] --> F[Filter to right scope]
    F --> G[Meaningful grouping]
    G --> V[Reduce over window]
    V --> R[Rank]
    R --> N[Top N or Bottom N]
    N --> D[Open details for target group]
```

## 2. Top Lists and Timeseries Complement Each Other

Top lists help identify candidates to inspect. Timeseries show how those candidates evolve over time.

For example, two hosts share the same high average CPU yet behave differently:

- One host is continuously high throughout the window.
- One host has a very high short spike and returns to normal.

A single representative value cannot fully describe both shapes. After picking a group from the table, open a time-series graph keeping the same scope to investigate.

Do not treat a five-row table as the whole system. Groups not shown may still have data outside the display limit.

## 3. One Dataset Produces Different Orders

Suppose in the same window five groups are measured under the same contract:

| Group | Requests | Errors | Error rate | p95 latency |
| --- | --- | --- | --- | --- |
| A | 10,000 | 50 | 0.5% | 800 ms |
| B | 100 | 20 | 20% | 1,400 ms |
| C | 100,000 | 100 | 0.1% | 250 ms |
| D | 10 | 5 | 50% | 3,000 ms |
| E | 1,000 | 0 | 0% | 500 ms |

The data is illustrative. Percentiles must be computed from an appropriate distribution source, not by averaging local p95s.

### 3.1. Ranking by Error Count

```text
C → A → B → D → E
```

C produces the most errors by count. If the goal is finding where the most requests are affected, this is an important view.

### 3.2. Ranking by Error Rate

```text
D → B → A → C → E
```

D has the highest rate yet only 10 requests. C has the lowest rate among groups with errors yet the highest count of failed requests.

There is no contradiction: the two tables measure two different aspects of impact.

### 3.3. Ranking by p95 Latency

```text
D → B → A → E → C
```

The order changes again. You need to inspect sample count, operation type, and distribution before concluding which group has a comparable problem.

### 3.4. Designing Tables Around Decisions

| Decision to support | Potential criterion | Context to place alongside |
| --- | --- | --- |
| Find where many requests fail | Error count | Request count, error rate |
| Find group with high failure probability | Error ratio | Error count, traffic, data quality |
| Find bad latency tail | Appropriate percentile | Sample count, route, traffic, and baseline |
| Find continuously busy resource | Suitable average usage | Capacity, max, source count, and app latency |
| Find abnormal spikes | Window maximum value | Duration, timestamp, and trend |

A table can include multiple columns if visualization capabilities support it. The primary sort criterion must still be stated clearly.

## 4. Choosing Meaningful Group By

### 4.1. Host

Example infrastructure CPU metric:

```text
avg:system.cpu.user{env:prod} by {host}
```

The query creates groups by host when the data carries the corresponding context. The `avg:` prefix is space aggregation per query rules, not automatically the table's whole-window reduction choice.

Check CPU definition, normalization method, and capacity. Hosts with different hardware specs should not be compared solely by a percentage if the question is total capacity in use.

### 4.2. Service

With an application metric carrying proper service tags:

```text
sum:shop.http.requests{env:prod} by {service}.as_count()
```

The example assumes a request-counting metric under an appropriate contract, not a gauge. Use syntax accepted by the actual UI and inspect the resulting groups.

Do not group a shared host metric by service and treat it as application resources if the data lacks that relationship. A host running multiple services does not automatically reveal per-service CPU.

### 4.3. Region

Region helps compare deployment domains:

```text
sum:shop.queue.depth{env:prod,service:checkout-worker} by {region}
```

Sum is only valid if the series measure independent queues or additive sources. If multiple workers measure one shared queue, the ranking can be skewed by the number of duplicate reporters.

### 4.4. Dimension Combinations

Namespaces with the same name can exist across multiple clusters. To make each row a concrete deployment scope, you may need:

```text
... by {kube_cluster_name,kube_namespace}
```

Key names must exist on the actual metric. Do not assume every Kubernetes metric has all needed tags.

### 4.5. Excessive Detail Makes Action Harder

A table by service/region can lead directly to an owning team. A table with thousands of combinations by ephemeral identifiers can be hard to read and hard to track over time.

Choose dimensions according to the goal, then drill deeper once scope is narrowed. You do not need every tag in the group by of an overview table.

## 5. Time-Representative Value Determines Order

A Top list must reduce data within the window to a value for sorting according to widget/query capabilities.

### 5.1. Average

Suitable when looking for sustained high levels or scope averages. It can blur short spikes.

Do not assume an average is automatically weighted by capacity or traffic. An average across hosts and an average across requests are two different quantities.

### 5.2. Maximum

Helps spot peaks. A host with one extreme point can jump to the top even if normal most of the time.

Observed peaks also depend on data resolution and aggregation. The max of already-smoothed points does not reconstruct unretained source peaks.

### 5.3. Sum Over Range

Useful for properly represented event counts. With count/rate metrics, use the right conversion and window before calling the result a total.

Summing CPU or queue depth snapshots over time does not automatically give processed work. If a time-integral quantity is needed, it must have a matching contract and unit, not simply be called a count.

### 5.4. Latest Value

Can fit current state if query capabilities support it. Know how fresh that point is and how stale data is handled.

A group that stopped emitting may still have a last value in history. Do not rank it as an active healthy or busy source without checking data age.

## 6. Configuring a Top List in Datadog Step by Step

Control labels may vary by view, yet the workflow can stay as follows:

1. Select a suitable Top list or ranking table visualization.
2. Select a metric/formula whose meaning is understood.
3. Filter to the target environment and scope.
4. Choose group by establishing each row's identity.
5. Choose a supported window reduction method.
6. Choose ascending/descending sort and group count.
7. Set unit, title, and description stating the criterion.
8. Cross-check a few groups via individual queries or manual math.

Example of a clear widget title:

```text
Top 5 hosts by average CPU — production — selected window
```

A title like "Top CPU" fails to state whether it uses avg, max, last, or which window.

### Ranking Functions Where Supported

Some query contexts support ranking functions like `top`. Illustrative example:

```text
top(avg:system.cpu.user{env:prod} by {host}, 5, 'mean', 'desc')
```

The intent is to select the top five host series by the mean statistic within the function's supported scope, sorted descending. Confirm the exact syntax and ranking criteria provided by the actual editor/query type.

Do not treat the result as "the top five highest hosts at every moment in time" if the function selects the series set using a whole-window statistic. Whole-window ranking and dynamic per-bucket top are two different questions.

## 7. Ranking Ratio Formulas in the Right Order

Suppose you need top services by error rate. One design can use:

```text
a = sum:shop.http.requests{env:prod} by {service}.as_count()

b = sum:shop.http.requests{env:prod,outcome:error} by {service}.as_count()

error_percent = 100 * b / a
```

Both queries use the same request unit, same scope, and same group by. The numerator only adds the error condition.

### 7.1. Compute the Ranking Value Before Truncating Groups

If you take the top 5 services by requests as denominator and top 5 by errors as numerator, the two sets may not match. The subsequent formula may drop groups or fail to answer "top error rate across all services".

Design the candidate set and formula first, then apply the limit on the desired result as supported by the product. Verify how groups are paired and how missing sides are handled.

### 7.2. Use Ratios from Appropriate Totals

If the goal is the whole-window error rate, take total errors divided by total requests over the window under corresponding query/monitor semantics. Averaging per-minute or per-host ratios can yield different results when traffic is uneven.

If the table ranks by the average of per-bucket ratios, name that exact quantity. Do not use one label to blur two different calculations.

### 7.3. Low Traffic Needs Context

Group D in the first table has a 50% error rate yet only 10 requests. It should not be automatically ignored; workload criticality can be high. However, place error count and traffic beside the rate so viewers understand scale and volatility.

A minimum-traffic rule can be useful depending on purpose, yet must be designed deliberately. Avoid using it merely to make small groups vanish from sight.

## 8. Top N Is Not the Entire Population

### 8.1. Not Appearing Does Not Mean 0

A service might sit at 6th place in a Top 5, lack data, be excluded by filters, or lack the grouping tag. These situations differ.

When total reporting is needed, use an appropriate total query. Do not sum the displayed rows and call it the fleet total if the set was truncated.

### 8.2. Tied Groups Can Shift Positions

If two groups have identical or nearly identical values, order can shift with fresh data and the visualization's tie-breaking behavior. Do not interpret a minor rank swap as a significant health change when underlying numbers barely moved.

### 8.3. Auto-Refresh and Window Changes Alter Candidates

Top over 15 minutes can differ from top over one day. Changing the window can also change time aggregation and sample counts.

When comparing screenshots or reports, record window, filters, representative value, and N. Otherwise, two tables may be incomparable.

### 8.4. Groups Disappearing Due to Missing Data

A host that stops emitting can drop off the ranking table. This does not automatically prove it is no longer overloaded or that the workload recovered.

You may need a collection health or silent-source view alongside resource utilization tables.

## 9. Comparing Against Baseline and Rank Changes

Rank is a relative position. A group can drop in rank because another group got worse, while it did not improve itself.

Inspect absolute values and amounts of change:

```text
absolute_change = current_value - baseline_value

relative_change_percent =
    100 × (current_value - baseline_value) / baseline_value
```

The percentage formula needs a policy when baseline is 0 or data is missing.

### 9.1. Compare Equivalent Conditions

- Same request type or workload.
- Same service/environment scope.
- Traffic and capacity comparable enough to interpret.
- Same unit and metric type.
- Group tags/identities unchanged outside planned changes.
- Same time-reduction method.

A region whose error count rose after receiving double the traffic must be viewed alongside error rate. A host with lower CPU after scaling out does not automatically prove each request is processed more efficiently.

### 9.2. Versions and Deployment Cohorts

Comparing a new version against an old one can help, yet a new group with little traffic or still warming up behaves differently. Do not pick the top version by latency and immediately conclude new code has a bug without checking sample count and conditions.

Deploy events, config changes, or autoscaling help explain why group composition shifted.

## 10. Comparing Groups with Shared Meaning

### 10.1. Units and Metric Types

Do not place multiple quantities with different units into one single ranking without a meaningful common criterion. 800 ms, 20%, and 100 requests cannot be compared by raw numeric value alone.

You can build separate columns to support decisions. An arbitrary composite score must be defined and validated if truly used.

### 10.2. Distribution and Sample Count

The p95 of a heavy route should not necessarily be compared directly to a light route. A batch service and an instant-response service have different targets.

To find service-level violations, you may need to compare against separate targets rather than ranking raw latency. Any normalization method must be documented clearly, avoiding hard-to-explain numbers.

### 10.3. Is the Observation Source Representative?

A table based on metrics from selected spans/logs may rank the ingested subset rather than all traffic. Error- or slow-biased sampling can alter rank order.

Confirm the metric source and its limits before using the table as overall evidence.

## 11. Cardinality and Query Efficiency

Grouping by many dimensions can generate very many candidate groups even when displaying only Top 10. Display limits do not automatically reduce the number of emitted series or recorded usage.

Pick dimensions that are stable and actionable. Request IDs, full URLs with unique IDs, or random values are unsuitable for most metric overview tables.

To reduce complexity:

- Filter to the right service/environment before grouping deeply.
- Use region or cluster to narrow down.
- Group only by dimensions needed for the question.
- Check actual group count and query/display limits.
- Manage cardinality at the source or appropriate pipeline when that is a data requirement.

Do not delete source tags just to have fewer table rows if those tags are needed for other investigations. You can change the view while keeping source context.

## 12. Example Using Top List in an Investigation

Suppose service-wide error rate rises.

1. Open a table by region with error count, traffic, and right-denominator ratio.
2. Identify the region with notable impact scale or rate.
3. Keep the region filter and inspect relevant deployment groups or services.
4. Pick the top group by the appropriate criterion, and open timeseries to see when it started.
5. Check missing data, source count, and deploy/scale changes.
6. Pivot to traces and logs for the exact scope to find the failure mechanism.

Top list helps select where to investigate; it is not self-contained proof of root cause. A top-ranked group may simply be the one suffering from a shared dependency.

After remediation, compare using the same criterion and an appropriate window. A group dropping in rank while error count stays unchanged is not enough to confirm recovery.

## 13. Common Mistakes

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| Omitting time criterion | Viewers read avg as max or vice versa | Clear widget title and description |
| Looking only at error rate | Ignores scale or low traffic | Place count and traffic alongside rate |
| Looking only at error count | Misses small group with terrible rate | Add rate view aligned with goal |
| Taking top numerator and denominator separately before formula | Group sets do not correspond | Compute formula across right scope then rank |
| Treating absence from Top N as value 0 | Overlooks groups or missing data | Check full set and source health |
| Using rank to confirm recovery | Relative order hides absolute values | Compare value, baseline, and traffic |
| Comparing metrics with different units | Meaningless ranking | Separate criteria or contractually normalize |
| Grouping by tag invalid for the source | Empty table or wrong attribution | Confirm metadata and measurement scope |
| Increasing N to fix every problem | Hard-to-read table without clear question | Narrow scope and pick actionable group level |

## 14. Practice Exercise: Building Three Ranking Tables

Use the illustrative dataset or an authorized lab source:

1. Build tables by error count, error rate, and p95 with the same groups/scope.
2. Record the rankings and explain why the three tables differ.
3. Pick one primary criterion matching the decision to support.
4. Add suitable count/traffic or capacity context.
5. Check time-reduction method and display units.
6. Change the window and explain how ranks can shift.
7. Open timeseries for one group and note what the table could not show.
8. Check groups missing data or outside limits.
9. If using a formula, verify both sides share scope/group.
10. Describe a scenario where rank changes without absolute improvement.

The lesson is complete when every row in the Top list has a clear identity and its position is explained by a concrete criterion. When ranking tables are used alongside traffic, time, and detailed data, Datadog helps focus investigation on the right spot while preserving system-wide context.