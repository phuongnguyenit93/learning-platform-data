# Load Testing, Finding Bottlenecks, and Explaining Changes in p50, p95, and p99

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, learners connect knowledge of CPU, memory, operating systems, networking, storage, and distributed systems to explain the performance and reliability of a complete system. In the **Integrated Practice** chapter, this lesson guides how to generate controlled load, measure latency, locate bottlenecks, and interpret changes in p50, p95, and p99 percentiles.

A single average response time is not enough to describe every user's experience. A service may respond fast for most requests yet very slowly for a small group. Conversely, median latency might rise slightly while throughput surges and error rates remain low. To evaluate a performance change, read percentiles alongside throughput, errors, resource utilization, and wait times at each tier.

This lab uses a search API example and a load generator such as k6. The illustrative numbers in the text are synthetic data to explain analysis techniques, not measurements from a specific live system.

## 1. Formulating Questions and Hypotheses Before Generating Load

A useful performance measurement must answer a concrete question. For example:

- When request rate increases from 100 to 500 requests/second, does throughput still scale or has it saturated?
- After adding a database index, how do p50, p95, and p99 change?
- When increasing worker count, does latency drop or do CPU and database connections merely overload?
- Does a new cache improve most requests or only cache-hit requests?
- When a downstream dependency slows down, how do queues and API p99 increase?

Before running, write down a testable hypothesis. For example:

> Hypothesis: adding an index for the common filter predicate will reduce database query duration. If the database is the primary bottleneck, search API p95 and p99 will drop at the same load level, throughput may increase, while application CPU and error rate will not rise significantly.

A good hypothesis specifies:

1. The change or factor being tested.
2. The component suspected of being the bottleneck.
3. The metrics expected to change.
4. Comparison conditions that must remain constant.
5. What result will falsify the hypothesis.

Do not start by raising load and changing multiple settings simultaneously. Changing multiple factors in one run makes it hard to tell which factor produced the result.

## 2. Metrics to Measure

### Latency and throughput

**Latency** is the duration a request takes from the measurement start point until a result arrives at the measurement end point. Clearly define measurement boundaries. Client-observed latency may include connection wait, network transit, gateway processing, queue wait, database queries, and response transmission.

**Throughput** is the number of work units completed per unit time, typically requests/second for APIs. Distinguish:

- **Offered load:** the rate at which the load generator attempts to send requests.
- **Accepted rate:** the rate at which the service accepts requests.
- **Completed throughput:** the rate of requests finishing with responses in the measurement window, including error responses. Also report **successful throughput** to know the rate of successful completions.

These three numbers can differ. If the load generator targets 500 requests/second yet the service completes only 350 requests/second, the remaining 150 requests/second may be queued, rejected, timed out, or never sent due to load-generator limits.

### What are p50, p95, and p99?

Suppose we collect latencies of all requests in a measurement window and sort them from lowest to highest:

- **p50 (50th percentile, median):** roughly 50% of requests have latency equal to or lower than this value.
- **p95 (95th percentile):** roughly 95% of requests have latency equal to or lower than this value; the remaining 5% are slower.
- **p99 (99th percentile):** roughly 99% of requests have latency equal to or lower than this value; the remaining 1% are slower.

For example, if p95 is 300 ms, roughly 95% of sampled requests completed in 300 ms or less. It does not mean every request completed within 300 ms.

Given \(n\) sorted latency samples \(x_1 \le x_2 \le \ldots \le x_n\), a simple nearest-rank percentile formula is:

\[
k = \lceil p \times n \rceil,\qquad P_p = x_k
\]

where \(p\) is the percentile fraction, such as 0.95 for p95. Statistical libraries may use different interpolation methods, so two tools can yield slightly different values on the same small sample set. When comparing, use the exact same tool and calculation rules.

### Why inspect multiple percentiles?

| Metric | Question it helps answer |
|---|---|
| p50 | How fast does a typical request usually respond? |
| p95 | What experience does the slower-than-typical group see? |
| p99 | Are very slow cases appearing in the distribution tail? |
| Throughput | How much work does the system complete per second? |
| Error rate | How many requests fail or are rejected? |
| Queue depth / queue age | Is work piling up and waiting long? |
| CPU, memory, I/O, network | Which resource is approaching its limit? |

p50 alone can hide issues in the distribution tail. If 99 requests are fast while one request is very slow, the median can still look good. Conversely, p99 alone is also insufficient: if a system accepts very few requests or rejects most load, p99 of completed requests might look fine even though the service is failing.

### Reading the width of the distribution tail

You can compare tail gaps:

\[
\text{Tail gap}_{95} = p95 - p50
\]

\[
\text{Tail gap}_{99} = p99 - p50
\]

A wide gap shows that typical requests and slow requests experience very different latencies. You can also check the ratio \(p99/p50\), while always examining absolute values too. For example, a \(p99/p50\) ratio of 5 can mean 50 ms vs. 250 ms, or 500 ms vs. 2,500 ms; operational impact is vastly different.

Percentiles describe position in a distribution; they do not reveal causes. To find causes, correlate when latency rises with metrics and traces at each tier.

## 3. Preparing a Repeatable Load Test

A sound test holds constant all conditions outside the hypothesis under test:

- Application version, configuration, instance count, and machine resources.
- Test dataset, request sizes, read/write ratio, and parameter distributions.
- Network placement of the load generator and measurement endpoints.
- Cache, connection pool, timeout, and retry settings.
- Warm-up duration and formal measurement duration.
- Percentile, throughput, and error rate formulas.

Record run timestamps, commit or deployed version, load configuration, sample counts, and dependency states. If two measurements run under different setups, results cannot be compared directly without explaining those differences.

### Closed-loop vs. open-loop load

There are two common ways to generate load:

**Closed-loop:** each virtual user sends one request, waits for a response, and only then sends the next request. When the system slows down, request generation rate drops automatically. This suits cases where real users truly wait for results before acting again, yet it can mask latency under load because the generator sends fewer requests right when the system slows down.

**Open-loop:** the load generator schedules requests at a configured arrival rate, largely independent of prior response times. This suits testing a system that must ingest a fixed event or request rate. When the service slows down, the generator keeps pushing at the target arrival rate, exposing queues and saturation.

A generator throttling its own request rate when the system slows down can cause **coordinated omission**: intervals where requests should have been issued never happen and are absent from latency samples, underestimating tail latency. Open-loop mitigates this when simulating a fixed arrival rate. However, monitor whether the load generator itself has enough capacity to sustain the schedule.

### Types of load scenarios

| Scenario | Purpose | Example |
|---|---|---|
| Smoke test | Verify basic flows work | A few virtual users briefly |
| Ramp-up | Gradually raise load to find saturation onset | 50, 100, 200, 400 req/sec |
| Steady-state | Measure under sustained stable load | Hold 200 req/sec for 5 minutes |
| Spike test | Test response to sudden load bursts | Jump from 100 to 800 req/sec briefly |
| Stress test | Find limits and degradation behavior | Increase load until throughput saturates or errors spike |
| Soak test | Detect issues accumulating over time | Hold steady load for 1–4 hours |

You do not always need to run every scenario. Pick scenarios matching the question, environment constraints, and acceptable impact.

## 4. Load Generation Example with k6

k6 is a load testing tool that scripts scenarios in JavaScript. The example below creates open-loop load targeting 100 iterations per second for 5 minutes. Each iteration sends one search request.

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

const baseUrl = __ENV.BASE_URL;

export const options = {
  scenarios: {
    steady_search: {
      executor: 'constant-arrival-rate',
      rate: 100,
      timeUnit: '1s',
      duration: '5m',
      preAllocatedVUs: 50,
      maxVUs: 200,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<300', 'p(99)<800'],
    dropped_iterations: ['count==0'],
  },
};

export default function () {
  const response = http.get(baseUrl + '/api/search?q=systems');

  check(response, {
    'HTTP status is 200': (r) => r.status === 200,
  });
}
~~~

In this example:

- **`constant-arrival-rate`** schedules iteration starts by wall time rather than waiting for the previous iteration to finish.
- **`rate: 100`** with **`timeUnit: '1s'`** targets 100 iterations per second. Since each iteration sends one request, target request rate is also 100/sec.
- **`preAllocatedVUs`** is the pre-allocated virtual user pool; **`maxVUs`** caps the maximum virtual users k6 can spin up to maintain the target rate.
- **`http_req_duration`** measures client-side time spent sending, waiting for response, and receiving data per k6's metric definition.
- **`http_req_failed`** tracks the rate of failed requests per k6 rules.
- **`dropped_iterations`** counts scheduled iterations that could not start. If this metric rises, the generator may not sustain the requested rate; do not interpret results as if the service received full target load.
- **`thresholds`** are automated pass/fail gates. Values 300 ms and 800 ms are illustrative; replace them with your service's actual SLOs or goals.

Run the script in an authorized test environment by pointing **BASE_URL** to the test service and invoking k6 on the script file. Never aim stress or spike loads at shared or production services without proper plans, guardrails, and operational approval.

A realistic scenario should include varied request types and data distributions matching actual usage. Sending the exact same URL with identical parameters every time can yield constant cache hits unrepresentative of real queries. Check cache hit/miss ratios, payload sizes, and read/write mixes.

## 5. Procedure for Executing an Experiment

A measurement run can be structured into these steps:

1. **Define goal and SLOs.** Choose endpoint, load level, target p95/p99, throughput, and allowable error rate.
2. **Verify environment.** Confirm versions, instance counts, resources, datasets, connectivity, and the load generator.
3. **Run smoke test.** Check valid requests, authentication, responses, and output data.
4. **Warm-up.** Bring the app, JIT, caches, connection pools, and dependencies into steady state. Do not mix warm-up into the formal measurement window.
5. **Measure baseline.** Run the defined load and record latency, throughput, errors, queues, and resources.
6. **Increase load systematically.** Step up in increments, holding each step long enough to observe steady state or degradation onset.
7. **Identify bottlenecks.** Correlate when p95/p99 spikes with CPU, memory, I/O, network, database, pools, and queues.
8. **Change one factor.** Apply a single optimization or configuration change, keeping all else identical to baseline.
9. **Re-run the same scenario.** Compare before and after at identical load, dataset, and duration.
10. **Repeat.** Run multiple trials to avoid concluding from a lucky/unlucky run; record inter-run variance too.

Where possible, alternate baseline and modified runs under the same conditions rather than measuring baseline today and the modified version at another time with completely different background load.

## 6. Finding Bottlenecks Using Metrics

A **bottleneck** is a resource or component limiting throughput or driving up latency. High CPU is one indicator, not the sole bottleneck. A service with low CPU usage can still be slow waiting on databases, locks, connections, or the network.

| Area | Metrics to observe | Signs potentially indicating a bottleneck |
|---|---|---|
| CPU | CPU utilization, run queue, throttling, context switches | CPU near saturation, growing run queue, container throttling |
| Memory | RSS, heap, allocation rate, GC pauses, page faults | Long GC pauses, heavy allocation, swapping, or memory pressure |
| Disk & storage | IOPS, throughput, latency, queue depth | Rising I/O latency, long device queues, saturated random read/write |
| Network | Throughput, RTT, retransmissions, packet loss, connection count | Rising RTT or retransmissions, bandwidth or connection cap reached |
| Database | Query latency, active sessions, lock waits, pool waits, slow queries | Slow queries, lock contention, exhausted pool, or high DB CPU |
| Application queues | Queue depth, queue age, enqueue/dequeue rates | Enqueue rate exceeds dequeue rate, rising task age |
| Runtime/workers | Busy workers, event-loop lag, thread pool waits | Workers out of slots, blocked event loop, tasks queued on threads |
| Dependencies | Per-dependency latency and error rate | A dependency's p95/p99 rises prior to the calling API's |

### Distinguishing utilization and saturation

- **Utilization:** what percentage of time or capacity a resource is busy over an interval.
- **Saturation:** how much work is queued waiting because the resource cannot keep up with demand.
- **Errors:** work failing or being rejected.

For example, 70% CPU is not automatically a problem. Yet if the run queue climbs steadily, p99 rises, and throughput stops growing as requests increase, CPU may be bottlenecking. Likewise, a connection pool might hit 100% only in brief bursts, yet wait time to acquire a connection spikes, raising API latency even with low CPU.

Never look solely at an aggregate average chart. Inspect distributions across instances, endpoints, and time to find where degradation begins.

### Observation tools by layer

On Linux, common tools in appropriate environments:

- **`top` or `htop`:** overview of processes, CPU, and memory.
- **`pidstat`:** per-process CPU, I/O, and activity.
- **`vmstat`:** run queue, memory, swap, and system activity.
- **`iostat`:** storage device load and latency.
- **`ss`:** sockets and connection states.
- **`sar`:** time-series resource metrics if configured.
- **`perf`:** profiles where CPU spends cycles inside programs.
- **Database tools:** inspect slow queries, execution plans, locks, and connections.
- **Distributed tracing:** decomposes request time across gateway, services, databases, and dependencies.

Each tool provides evidence at one layer. For instance, `top` shows high CPU but does not directly tell you which SQL query causes wait time. Combine metrics, logs, and traces sharing the same time window or correlation ID.

## 7. Interpreting Changes in p50, p95, and p99

Consider a synthetic dataset at the same load level:

| Metric | Baseline | After change |
|---|---:|---:|
| Completed throughput | 480 req/s | 650 req/s |
| p50 | 72 ms | 68 ms |
| p95 | 210 ms | 340 ms |
| p99 | 520 ms | 1,100 ms |
| Error rate | 0.2% | 1.8% |
| Dropped iterations | 0 | 0 |

In this example, throughput rises and p50 drops slightly, yet p95, p99, and error rate worsen sharply. You cannot declare the change a success just because the system processes more requests. Most requests may be faster while requests in the tail wait much longer or fail.

Check further:

- Did queue age and queue depth grow at a specific tier?
- Did CPU saturate or throttle?
- Did connection pools or thread pools exhaust?
- Did a rare query group trigger large scans?
- Are there lock contention, GC pauses, or dependency retries?
- Did the request mix shift between the two runs?

If queue wait rises alongside p95/p99, the system may be accepting work faster than it can process it. If database query duration rises alongside p99 and lock waits, the bottleneck may lie in the database. If CPU hits saturation, run queues grow, and throughput plateaus, examine algorithms, worker counts, and per-request cost.

### Common patterns

| Pattern | Initial hypothesis | Evidence to verify |
|---|---|---|
| p50, p95, p99 all rise together | Most requests slowed down; shared bottleneck or higher per-request cost | CPU, dependency latency, network RTT, query time, queues |
| p50 nearly flat, p95 and p99 rise | Issue concentrated in slower requests or tail | Lock waits, cache misses, GC pauses, hot keys, large requests, queue age |
| p50 drops yet p95/p99 rise | One subset improved while another degraded; bimodal split | Cache hit/miss, rare queries, request mix, pool contention |
| p50 rises, p95/p99 rise less | Typical requests slowed down without proportionate tail expansion | New fixed overhead, middleware, serialization, network |
| p99 drops sharply yet throughput also drops | System may be accepting or completing fewer hard requests | Rejections, timeouts, dropped iterations, shifted request mix |
| Throughput rises, p50/p95/p99 flat or lower, errors flat | Processing capacity likely improved within tested load range | Verify across trials, remaining headroom, and SLOs |

Patterns are investigation leads, not conclusive proof. A rising p99 can have multiple causes; always correlate traces and metrics from the same timestamp.

### Example: p50 drops yet p99 rises

Suppose a team adds caching to a search API. Cache-hit requests respond faster, pulling p50 down. However, cache misses must query the database; as load increases, those queries contend for connection pools and locks. Thus p95 and p99 can increase even though p50 improved.

How to verify:

1. Split metrics by cache hit vs. cache miss.
2. Measure connection-acquisition wait time and query execution time.
3. Inspect database dependency p95/p99.
4. Check whether the cache-miss ratio changed between runs.
5. Re-test with identical dataset distributions and load levels.

Looking only at p50 might mislead the team into thinking caching improved the whole service even while cache-miss requests deliver a terrible experience.

### Never add or average percentiles across tiers

Suppose a request passes through a gateway, service, and database. You cannot sum gateway p95 + service p95 + database p95 and call it end-to-end p95. Per-tier percentiles may come from different requests and do not occupy the same position in the end-to-end distribution.

Likewise, never average p95 values across multiple instances to get a cluster-wide p95. Aggregate histograms or raw sample data using distribution-preserving methods. To see which span makes a specific request slow, use distributed tracing to inspect that request's spans.

## 8. Reading Traces to Pinpoint the Slow Tier

A trace breaks down a single request into timed spans. For example:

~~~text
API request                         900 ms
|-- Gateway                         15 ms
|-- Application service            760 ms
|   |-- Validate request             5 ms
|   |-- Wait for DB connection      310 ms
|   |-- SQL query                   420 ms
|   |-- Serialize response           8 ms
|-- Network / response              125 ms
~~~

Numbers here are illustrative. They show connection wait time and query execution consume most of the service's time. If app CPU is low while connection wait is high, adding more workers could worsen the problem as more workers contend for a finite pool.

A systematic trace-reading approach:

1. Pick a request near p95 or p99 from the same endpoint and measurement window.
2. Identify the span taking the largest share of time.
3. Separate active execution time from waiting time.
4. Follow that span down to its underlying dependency or resource.
5. Compare against a request near p50 to spot what differed.
6. Correlate with aggregate metrics before forming a hypothesis.

Sampled traces may miss requests, especially under overload. Configure appropriate sampling rates or use tail-based sampling if supported by your platform and resource budget.

## 9. Common Performance Measurement Mistakes

- **Skipping warm-up:** initial runs include runtime initialization, JIT compilation, cold caches, or connection opening, misrepresenting steady state.
- **Letting the load generator bottleneck:** the generator's CPU or network saturates, dropping iterations, while the analyst blames the server.
- **Measuring only successful requests:** timeouts and errors drop out of latency distributions, making success-only p95/p99 look artificially good. Always report error rates and timeouts separately.
- **Using too few samples:** with 100 requests, p99 is nearly the single slowest sample. Gather enough samples and multiple trials for meaningful tail estimates.
- **Mixing request types:** one run has more cache hits, another has heavier queries. Overall distribution shifts due to request mix, not code.
- **Changing multiple factors at once:** makes attributing which change caused the outcome impossible.
- **Comparing mismatched measurement windows:** one run coincides with background load, GC, or backups while the other does not.
- **Averaging p95s:** percentiles cannot be aggregated by simple arithmetic averaging.
- **Ignoring queue wait:** measuring only inside handler execution misses most of the time users actually wait.
- **Ignoring timeouts and dropped requests:** a system rejecting or dropping work can make remaining latencies look falsely fast.
- **Failing to document configuration:** missing versions, instance counts, resources, and datasets makes tests irreproducible.

### Sample size and p99 reliability

p99 characterizes the slowest 1% of requests. With only 1,000 samples, the top 1% is roughly 10 requests. A few outlier requests can swing the value significantly. With 10,000 samples, the top 1% holds roughly 100 requests, though confidence still depends on distribution shape and load stability.

To evaluate tail latency properly:

- Collect enough samples within the measurement window.
- Repeat trials.
- Inspect histograms or full distributions, not just a single p99 number.
- Report sample count, measurement duration, and request mix.
- Use identical percentile computation methods when comparing.

## 10. End-to-End Bottleneck-Finding Workflow

Use the following workflow when an API slows down under load:

~~~mermaid
flowchart TD
    A["Define endpoint, SLOs, and load level"] --> B["Smoke test and warm-up"]
    B --> C["Measure baseline: p50 p95 p99, throughput, errors"]
    C --> D["Increase load in steps"]
    D --> E{"Tail latency or errors rising?"}
    E -->|No| F["Advance toward target load"]
    F --> D
    E -->|Yes| G["Correlate CPU, memory, I/O, network, queues, DB"]
    G --> H["Use traces to locate slow spans"]
    H --> I["Form hypothesis on bottleneck"]
    I --> J["Change a single factor"]
    J --> K["Re-run same load and data"]
    K --> L{"SLOs, throughput, and errors improved?"}
    L -->|Yes| M["Document results and limits"]
    L -->|No| N["Reject or refine hypothesis"]
    N --> G
~~~

Once a bottleneck is found, distinguish direct symptoms from root causes. For example:

- Direct symptom: requests wait 300 ms to acquire a database connection.
- Deeper cause: each request holds a connection too long because a query lacks an index.
- Test change: add the appropriate index and re-measure.
- Expected evidence: query latency and pool wait decrease; API p95/p99 drop at the same load.

Do not immediately enlarge pool sizes upon seeing high pool wait without checking the database. If the database is already saturated, a larger pool lets more queries run concurrently and heightens contention.

## 11. Integrated Practice Exercise

### Scenario

A product search API has p50 around 80 ms, p95 around 250 ms, and p99 around 700 ms at normal load. When request rate increases, p50 rises only slightly while p99 climbs above 2 seconds. The team wants to locate the cause and evaluate an optimization.

These values are synthetic numbers for analysis practice.

### Tasks

1. Create a load script at a low rate to confirm the API works and the load generator is unconstrained.
2. Ramp up load in steps, recording offered rate, completed throughput, p50, p95, p99, error rate, and dropped iterations.
3. Once p99 starts climbing rapidly, record CPU, run queue, memory/GC, database query latency, pool wait, and queue age.
4. Use traces to compare spans of a request near p50 and a request near p99.
5. Propose at least two distinct hypotheses—such as lock contention and database connection pool wait.
6. Change only one factor per trial and re-run the exact same scenario.
7. Write a conclusion stating which metrics improved, which worsened, which evidence supports the hypothesis, and measurement limitations.

### Results recording sheet template

| Version / load | Offered rate | Completed throughput | p50 | p95 | p99 | Error rate | Queue age |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline / low | 100 req/s | 100 req/s | ... | ... | ... | ... | ... |
| Baseline / medium | 250 req/s | ... | ... | ... | ... | ... | ... |
| Baseline / high | 400 req/s | ... | ... | ... | ... | ... | ... |
| After optimization / same load | 400 req/s | ... | ... | ... | ... | ... | ... |

Additional columns can track CPU, database pool wait, query latency, cache hit ratio, or in-flight request count. Do not fill in guessed numbers; record real outputs from your test environment.

### Analysis questions

- At what load level does throughput stop scaling proportionally with offered rate?
- At what load level do p50, p95, and p99 begin diverging?
- Which component shows saturation signs before the API slows down?
- Which span is longer in the p99 request compared to the p50 request?
- After optimization, did p99 drop because processing sped up or because the system accepted fewer requests?
- Do error rate, dropped iterations, and throughput confirm the change genuinely improved the system?
- Are results repeatable across additional trials?
- How much headroom remains before violating SLOs?

## 12. Writing an Evidence-Based Performance Conclusion

A concise, verifiable report should include:

- **Question:** problem or hypothesis tested.
- **Test conditions:** version, resources, dataset, request mix, load level, and duration.
- **Results:** p50, p95, p99, throughput, error rate, dropped requests, and sample counts.
- **Bottleneck:** identified component with supporting metrics or traces.
- **Change:** exact single factor changed.
- **Comparison:** absolute and relative improvements or regressions.
- **Limitations:** untested conditions, variance, and remaining assumptions.

Example conclusion:

> At the target load of 300 requests/second, the new version reduced p95 from 420 ms to 260 ms and p99 from 1,200 ms to 640 ms. Completed throughput held near 300 requests/second, error rate did not rise, and there were zero dropped iterations. Traces showed database query time dropped after adding an index for the primary filter; pool wait also decreased. Results were repeated across three runs with identical data. The tests did not yet cover spike loads or larger datasets, so maximum system capacity cannot be concluded yet.

A sound conclusion ties changes to evidence and test conditions. If p50 drops while p99 rises, report both and identify which request subset or resource warrants further investigation. Never use a single percentile alone to claim a system got faster.

## 13. Practice Principles

- Define questions, hypotheses, and SLOs before generating load.
- Keep environment, dataset, and request mix constant when comparing.
- Track offered load, completed throughput, errors, and dropped requests alongside latency.
- Read p50, p95, and p99 as three parts of the same distribution.
- Use histograms and traces to diagnose causes of tail latency.
- Check CPU, memory, I/O, networking, pools, and queues rather than CPU alone.
- Change one factor at a time and repeat measurements.
- Verify capacity of the load generator itself.
- Report sample counts, measurement windows, and conclusion boundaries.

Load testing reveals how a system behaves as demand grows. p50 captures typical experience, p95 and p99 expose the slow tail, while throughput and error rates show how much real work the system completes. Combining these indicators with resource metrics and per-request traces pinpoints bottlenecks, validates optimizations, and explains performance shifts with repeatable evidence.
