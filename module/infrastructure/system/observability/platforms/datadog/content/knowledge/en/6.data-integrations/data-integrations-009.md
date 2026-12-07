# Controlling Collection Interval, Timeout, and Instance Count

A slowly collecting integration does not necessarily need to run more frequently. If the source is overloaded or each read takes a long time, shortening the collection interval can worsen the situation. Conversely, an overly short timeout can drop many valid collections and create data gaps.

Three factors must be designed together: **collection interval**, **timeout budget**, and **actual running instance count**. They affect data freshness, source load, Agent resources, and Datadog usage.

This lesson walks through estimating, choosing configuration, and verifying. The formulas are approximate models for planning; exact scheduling, retries, timeouts, and read counts depend on the integration, version, and deployment environment.

## 1. Learning objectives

After this lesson, you can:

- Explain the difference between configured collection interval and actual data cadence.
- Distinguish per-operation timeouts from total duration of a check run.
- Estimate load when changing collection interval or instance count.
- Spot overlapping configurations causing the same source to be read multiple times.
- Balance freshness, detection capability, and source impact.
- Verify changes via Agent status, fresh data, and source resources.
- Choose remediation steps when a check is slow instead of arbitrarily raising frequency or permissions.

You should know an integration can have multiple instances and each instance reads a source or data scope.

## 2. Three parameters answer three questions

| Factor | Question | Primary impact |
| --- | --- | --- |
| Collection interval | How often is collection expected to start or repeat per the check mechanism? | Freshness, read count, and data volume |
| Timeout | How long is an operation allowed to wait as defined by the integration? | Ability to exit when source is slow and risk of dropping valid reads |
| Instance count | How many source configurations are actually executed? | Total load, concurrency level, and data scope |

The three factors cannot compensate arbitrarily. More instances do not make a source respond faster. Long timeouts do not guarantee a read succeeds. Short intervals do not create new information if the source updates slowly.

Define the operational question first: how fresh must data be, what load level is acceptable, and what does the operations team do when data is missing?

## 3. Configured collection interval differs from actual cadence

For many Agent checks, `min_collection_interval` is an option used to adjust collection interval via supported mechanisms.

Example snippet of an HTTP check config:

```yaml
init_config: {}

instances:
  - name: checkout-health-staging
    url: https://checkout.staging.example/health
    timeout: 3
    min_collection_interval: 30
    tags:
      - env:staging
      - service:checkout-api
      - purpose:availability-check
```

The domain in the example is illustrative. Configuration must sit in the appropriate HTTP check integration; authentication, TLS, and other options must match the real source.

`30` and `3` are illustrative values in the units used by those options, not universal recommendations for every service.

### Why can actual cadence differ?

- The check itself takes time to execute.
- The component running checks also serves other tasks.
- The environment is under CPU, memory, or network pressure.
- Connection setup, retries, or backoff occur.
- Configuration was not picked up or was overridden.
- Instances are discovered or distributed via another mechanism.

Do not read `min_collection_interval: 30` and treat it as a guarantee that a new sample appears in Datadog every 30 seconds on the dot. Measure actual execution interval and when fresh data truly arrives.

### Do not infer a single scheduling model

Schedulers may run on target ticks, at an interval after completion, or skip when a previous run has not finished. Do not apply one theoretical model to every Agent check.

When a check runs slowly, inspect actual behavior of the version and integration. The goal is knowing the achieved collection cadence and why it is slow, not just editing a number in YAML.

## 4. When the source updates slower, fast polling may not help

Suppose a source only updates statistics once per minute. Reading every five seconds may return the same snapshot repeatedly. You increase collection requests without necessarily increasing information freshness.

At the same time, distinguish:

```text
Time the Agent reads data.
Time the source value was actually updated.
Time data becomes queryable in Datadog.
```

A metric sample with a fresh timestamp does not always prove the source content just changed. If the source exposes an update timestamp or data age, that can be an important freshness signal.

### Low frequency can miss brief fluctuations

With a point-in-time gauge, a brief spike occurring between two reads may go unobserved. If you need to know about such fluctuations, consider whether the source holds counters, distributions, or interval statistics.

You cannot fully reconstruct a brief peak solely from sparse gauge samples that missed it. Increasing frequency must be grounded in goals and source limits.

## 5. Timeouts must be read at the right scope

An integration may have timeouts for connecting, reading responses, querying, individual operations, or an overall budget. Names and calculations depend on the integration.

Do not assume a `timeout` field always caps the entire check run.

Example hypothetical sequential check:

```text
Connect to source
→ read status A
→ read status B
→ read status C
→ process results
```

If each read has its own timeout, the entire run can take longer than a single timeout value. DNS, connection setup, retries, or processing time may have separate budgets.

### Overly short timeout

- Drops valid reads when the source experiences higher-than-expected normal latency.
- Creates errors or gaps that do not reflect the source actually being down.
- May trigger retries and add further load depending on the mechanism used.

### Overly long timeout

- Holds collection resources for a long time when the source is unresponsive.
- Makes other tasks wait in an environment with execution limits.
- Delays recognizing that a collection attempt failed.

Pick timeouts from operation characteristics, representative latency, and freshness budgets. Do not use one value for every service simply because it is familiar.

### Timing out does not always mean source work stopped

The collector may stop waiting while the source side continues processing. This depends on the protocol and source cancellation mechanics.

If more requests or retries run immediately afterward, new load can pile onto old work. When investigating a slow source, understand both client and server sides instead of treating timeout as guaranteed cancellation.

## 6. Single check duration and collection interval

Notation for planning:

```text
I: target collection interval, in seconds.
D: execution duration of one check run, in seconds.
N: number of instances running under the same assumptions.
```

If `D` approaches or exceeds `I`, the target cadence risks slipping under deployment conditions. Exact behavior depends on the scheduler and execution limits.

Setting timeout smaller than `I` is not enough to guarantee `D < I`, because a check can run multiple operations or spend time outside what the timeout covers.

### Freshness budget has multiple parts

A simple model:

```text
Time from event to observable result
≈ wait time until next collection
+ check execution duration
+ forwarding and processing time
+ time until evaluation or query can see the data.
```

Under ideal conditions, waiting for the next collection varies depending on where the event falls in the cycle. When errors, backlogs, or delayed schedules occur, this simple model needs adjustment.

Reducing one part does not guarantee the total drops proportionally. For instance, polling faster in a way that slows down the source can result in final data arriving no fresher.

## 7. Estimating load from instance count

Suppose each instance executes an average of `k` source operations per run. If the target cadence is achieved and retries are not yet counted:

```text
Average source operations per second ≈ N × k / I
```

For example, 12 instances, 4 operations each, 30-second interval:

```text
12 × 4 / 30 = 1.6 operations/second
```

If the interval is reduced to 15 seconds:

```text
12 × 4 / 15 = 3.2 operations/second
```

If simultaneously scaled to 24 instances:

```text
24 × 4 / 15 = 6.4 operations/second
```

In this model, doubling instance count while halving collection interval quadruples average load.

### What the formula does not capture

- Cost varies per operation.
- Instances may run concurrently, creating load bursts.
- Retries increase attempt counts.
- A check may have conditional operations or vary with data size.
- The source has connection or concurrency limits.
- The Agent may fail to hit the target cadence when tasks are slow.

Use the formula to gauge scale of change, then measure actual data. Do not use average numbers to conclude the source can definitely handle peak load.

## 8. Estimating parallel execution demand

An approximate model for average concurrent work required is:

```text
Average execution demand ≈ N × D / I
```

For example, 12 instances, each taking ~2 seconds with a 30-second target interval:

```text
12 × 2 / 30 = 0.8 average concurrent tasks
```

If each run stretches to 20 seconds:

```text
12 × 20 / 30 = 8 average concurrent tasks
```

This is an execution-capacity model, not a description of the Agent's default worker count. If execution capacity cannot meet demand, actual cadence may stretch or exhibit other scheduler-dependent behavior.

### Increasing parallelism can shift the bottleneck to the source

Adding check execution capacity can help when the collector is the bottleneck. However, if the source is already slow from too many connections or queries, increasing parallelism can degrade the source further.

Before increasing runners or splitting workloads, determine how much time lies in collector CPU, network wait, authentication, or source processing. Choose actions based on evidence.

## 9. Count actual instances, not just lines in one file

Instances can come from static configs, discovery, or distribution mechanisms. The same source may accidentally be collected in multiple places.

For example:

```text
Manual file on Agent A → reads cluster X status.
Discovery on Agent A → also reads cluster X status.
Agent B and Agent C → continue reading the same cluster X status.
```

If the goal needs only one cluster-wide read, this may be duplicate collection. If each Agent reads statistics specific to the node it owns, multiple instances may be by design.

Identify **the object being measured**, not just the collector's hostname.

### Signs to check for duplicate collection

- Multiple instances share the same endpoint and data scope.
- The same source appears from both static files and discovery.
- All nodes read an endpoint returning cluster-wide data.
- Increasing Agent count raises source utilization even though measured targets stay constant.

Adding a `collector_id` tag helps show where collection occurred but does not automatically deduplicate data. It can also create additional metric combinations.

### Impact on aggregation

Duplicate data can distort sums or rates depending on metric type and pipeline. For some gauges, averaging can mask duplicate collection while still leaving the source load intact.

Do not assert that every stream has automatic deduplication. Verify metric semantics and the integration's execution model.

## 10. Choosing configuration via an evidence-based workflow

### Step 1: define the need

Write clearly whether data serves trend dashboards, investigations, or fast-reacting alerts. Required freshness levels can differ.

### Step 2: understand the source

Identify update speed, read cost, connection limits, and operations the integration performs. Check minimum permissions and representative latency.

### Step 3: choose collection scope

Enable only needed data. Cutting unnecessary operations can help more than raising timeouts on an over-reading check.

### Step 4: choose interval and timeout

Use integration requirements, measured baseline, and freshness budget. Record clearly what the timeout covers.

### Step 5: inventory instances

Confirm every instance has a clear source and role. Inspect static configs, discovery, and assigned execution locations.

### Step 6: apply in a small scope

Test on one representative source within authorized permissions. Measure check duration, errors, Agent resources, source load, and when fresh data appears.

### Step 7: expand and monitor

Once criteria are met, expand in a controlled way. Continue comparing against initial assumptions and keep a rollback plan if the source is impacted.

## 11. Verifying effective configuration and execution

On a suitable Linux deployment, you can run:

```bash
sudo datadog-agent configcheck
sudo datadog-agent status
```

Invocation and output depend on environment. Do not share raw output before checking for secrets or sensitive metadata.

Cross-check:

| Evidence group | What to inspect |
| --- | --- |
| Configuration | Exact instances, accepted values, and no redundant source declarations |
| Execution | Run timestamps, last success, errors, and execution duration if available |
| Forwarding | Delivery errors, queued data, or pipeline slowness signs |
| Source | Connection counts, load, latency, and corresponding errors |
| Datadog | Fresh data in the right organization, time range, and tags |

If status output lacks sufficient timing fields, use logs or diagnostic tools matching your version. Do not infer check duration from a number with unclear semantics.

Total run counts since startup do not substitute for measuring current cadence. A recently restarted Agent also cannot have its cumulative counter compared directly with an Agent running for many days.

## 12. Alerts must fit the data cadence

Evaluating a monitor frequently does not make the source emit data more frequently. If the collection interval is longer than the evaluation window without appropriate handling, you can encounter missing-sample results or noisy fluctuations.

When designing alerts, verify:

- Actual data cadence and typical latency.
- Evaluation window, aggregation method, and suitable sample count.
- No-data handling of the monitor type used.
- Difference between a source having no events and a pipeline no longer sending.
- Action the on-call responder should take.

Do not lengthen windows just to hide a frequently failing pipeline. Also do not shorten collection intervals merely to satisfy a poorly designed alert configuration.

## 13. Two change scenarios requiring different evaluations

### Scenario A: data not fresh enough yet check is fast

The check finishes quickly, source load is low, and source data updates more frequently than the current read cadence. If operations require fresher data, shortening the interval can be reasonable after estimating increased usage.

Confirm fresh data actually arrives sooner and the source incurs no significant impact. Also check data costs and additional metrics generated per integration type.

### Scenario B: check is already near its time budget

The check is frequently slow or timing out, and the source has connection pressure. Shortening the interval can raise read attempts or execution demand without solving the root cause.

Prioritize checking expensive operations, unnecessary data, network errors, source limits, and duplicate instances. Only raise timeouts when you understand why the source needs that time and the impact on freshness and resources.

Both scenarios show "slow data", yet remediation differs because the bottleneck evidence differs.

## 14. Collection budget template

```text
Integration / source / environment:
Operational question:
Required freshness:

Actual instance count:
Object each instance measures:
Estimated source operations per run:
Target collection interval:
Representative and slow execution duration:
Timeout and the scope it covers:
Retry / backoff if any:

Average load and burst risk:
Source limits or constraints:
Evidence of no duplicate collection:

Test scope:
Pass criteria:
Rollback trigger:
Owner:
```

This template is not a Datadog configuration schema. It records assumptions so others can review and verify them.

## 15. Reasoning practice exercise

An integration has 20 instances, each performing 3 operations, with a 30-second target interval. When the source is slow, each instance holds resources for about 15 seconds. The team plans to reduce the interval to 10 seconds and increase instances to 40 to "collect faster".

Answer:

1. Under the simple no-retry model, what is the initial average operation load?
2. With the planned configuration, by what factor does average load change?
3. How does average concurrent execution demand under `N × D / I` change if per-run duration remains 15 seconds?
4. Which assumptions prevent those numbers from being guaranteed real-world outcomes?
5. Why check for source duplication before adding instances?
6. What evidence is needed to determine whether the source or collector is the bottleneck?
7. What small change would you test first, and with which metrics would you verify it?

Your solution meets requirements when it recognizes the planned change multiplies load severalfold, does not treat instance count as a way to make a source respond faster, and states pre-rollout verification criteria.

## 16. Self-check

1. How does `min_collection_interval` differ from the actual cadence at which data appears?
2. Why might a single operation's timeout not cap the entire check run?
3. Is setting timeout smaller than the collection interval enough to guarantee the check finishes within the interval?
4. Why can polling faster than the source update rate fail to increase freshness?
5. What is `N × k / I` useful for, and which factors does it omit?
6. What impact can increasing parallelism have if the source is the bottleneck?
7. How do you distinguish necessary multiple instances from duplicate collection?
8. Why might dropping a wait on the client fail to stop work on the server?
9. After a change, what should be inspected beyond checking that the Agent is still running?

Answer using data needs, time budgets, actual source counts, and measured evidence. Controlling these three factors keeps Datadog data fresh enough for operations while holding collection load and costs within the designed bounds.