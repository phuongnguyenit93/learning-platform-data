# Designing Representative Workloads for Request Size and Distribution

A load test is only valuable when the amount of work it generates closely matches how the application is actually used. Sending a huge number of identical requests can increase requests per second while still missing execution paths that consume CPU, heap, off-heap memory, threads, sockets, or connection pools. Conversely, a small proportion of large requests can dominate most of the memory and processing time even though they represent a tiny fraction of traffic.

Representative workload design must describe **which requests are sent**, **how large requests are**, **at what proportions request types appear**, and **at what cadence they arrive**. These dimensions must reflect the system's data, user behavior, dependency relationships, and load variations. The goal is to generate load that is explainable, repeatable, and suitable for validating runtime resource budgets.

## 1. Objectives of a Representative Workload

In load testing, a workload is the work model that the load generator sends to the system. A good workload answers the following questions:

- What types of operations appear in the system and what is the share of each type?
- How frequently do small, medium, large, and very large requests appear?
- How many bytes, records, or elements does a response typically contain?
- Are requests sent sequentially, concurrently, or in batches?
- Does a user perform an independent request or a stateful sequence of operations?
- How many queries, service calls, object allocations, or I/O operations does each request trigger?
- What state are caches, connection pools, thread pools, and dependencies in when the load begins?

These questions matter for runtime resource management because request size and distribution affect multiple resources simultaneously:

| Workload characteristic | Typical runtime impact |
|---|---|
| Large request body | Memory during reading, parsing, validation, and deserialization; network bandwidth |
| Large response | Heap or write buffers, serialization, sockets, and connection holding time |
| Many elements in one request | Object count, processing loops, queries, and transactions |
| Request with complex queries | CPU, connection holding time, and volume of intermediate results |
| Fan-out request to multiple dependencies | Sockets, threads, connection pools, and buffers |
| Slow or long-lived streaming request | Number of active requests, connections, and per-session retained memory |
| Skewed request distribution toward specific keys | Cache hot spots, lock contention, and uneven database load |

Payload size does not fully represent processing cost. A request of a few hundred bytes can trigger a large query, complex joins, or fan-out to multiple services. A response of several megabytes can raise memory pressure even when requests per second are low. Therefore, data size, business operation type, and execution path must all be described together.

## 2. Defining Workload Units and Dimensions

Do not lump every request into a single group. Divide the workload into classes that exhibit relatively uniform processing behavior.

A request class can be defined by:

- Route or operation: list read, search, record creation, update, upload, export.
- Business type: read, write, computation, background processing, or streaming.
- Request size: input bytes, field count, element count, or record count.
- Response size: output bytes, record count, and element count.
- Dependency path: database, cache, broker, external service, or a combination of them.
- Data state: cache hit/miss, hot/cold keys, new/old records.
- Session characteristic: independent request or one step in an operation sequence.

A workload should record at least the following information groups:

| Group | Fields to describe | Example |
|---|---|---|
| Request | Method, route, operation | GET /items, POST /orders |
| Input size | Bytes, field count, element count | 2 KB, 20 line items |
| Output size | Bytes, record count, streaming shape | 80 KB, 50 records |
| Occurrence share | Share of requests in total traffic | 55% list reads |
| Arrival rate | Requests/second and temporal distribution | 120 requests/second |
| Concurrency | Number of active requests or sessions | 80 in-flight requests |
| Dependencies | Queries, connections, downstream calls | 2 queries and 1 cache lookup |
| State | Cache, data, transaction | 90% cache hit |
| Session behavior | Operation order and think time | Open page, search, view details |

### 2.1. Measuring Multiple Size Dimensions

For each request class, consider the following quantities:

- **Request bytes**: number of body bytes received; if appropriate, record headers and body separately.
- **Response bytes**: number of bytes sent back to the client.
- **Record count**: number of records read, created, updated, or deleted.
- **Collection size**: number of elements in nested arrays or lists.
- **Query result size**: number of rows and data size returned by the database.
- **Fan-out count**: number of dependencies or subtasks triggered.
- **Processing shape**: JSON parsing, decompression, image transformation, computation, or encryption.
- **Connection holding time**: duration holding a socket, database connection, or worker thread.

A small request that queries 10,000 records must be classified differently from a small request that reads only a single record. Likewise, a 10 MB upload processed via streaming can have different memory characteristics than a 10 MB upload read entirely into the heap.

### 2.2. Choosing Classes by Behavior, Not Just by URL

Two requests on the same route can have vastly different costs due to query parameters, page size, access permissions, or target data. Split classes whenever that difference significantly changes resource consumption.

For example, `GET /reports` might have three classes: short daily reports, multi-month reports, and full data exports. If you only collect statistics by route, the rare export class can be masked by normal read traffic.

Conversely, there is no need to create a separate class for every minor variant. Only split when there is a meaningful difference in frequency, size, processing path, or resource consumption. Keep the number of classes manageable so the model stays easy to understand and maintain.

## 3. Gathering Evidence from the Live System

A representative workload should start from operational data or validated business requirements. Avoid choosing request shares based solely on script-author guesswork.

### 3.1. Choosing Observation Windows

Collect data over a period that covers important usage patterns:

- Business hours and off-hours if behavior differs.
- Regular weekdays and days with special business cycles.
- Peak periods, shift-change hours, or batch execution windows.
- Events that generate heavy load such as imports, aggregation, or data settlement.

A window that is too short can miss rare but resource-intensive requests. A longer window reveals variation over time, though data must be grouped by hour, day, or event so load peaks are not averaged away.

### 3.2. Using Aggregated Metrics

Data sources can include access logs, application metrics, tracing, gateway statistics, database metrics, and JVM/container telemetry. Prefer data aggregated by route or business class.

Collect:

- Request counts by route, operation, and time interval.
- Histograms of body and response sizes.
- Distributions of record counts, page sizes, and element counts.
- Processing time and dependency wait time.
- Error, timeout, and retry rates.
- Concurrent requests and queue depth.
- Cache hit/miss ratio and connection pool utilization.
- Proportion of requests with upload, download, or streaming.

When using logs or traces, strip tokens, passwords, personal data, and sensitive business content. There is no need to copy real payloads into the test environment to simulate size. Synthetic data can be generated according to the measured schema and distributions.

### 3.3. Using Percentiles and Histograms Instead of a Single Average

Averages hide the tail of a distribution. Suppose most requests have a body under 2 KB, while a small group has a body of several megabytes. The average may not reveal the peak memory the system must withstand when multiple large requests overlap.

For request and response sizes, inspect:

- p50: the size at the middle of the distribution.
- p90 and p95: the region of requests larger than most traffic.
- p99: the heavy tail, often critical for memory and processing time.
- Maximum: the largest observed value, which must be verified as valid data or an anomaly.
- Bucketed histogram: count and share of requests in each size range.

Percentiles should be computed per request class. A system-wide p99 may not properly represent the upload or export class if that class is very rare.

Histograms also help reproduce frequencies. If p99 is 4 MB, that does not mean 1% of all requests should be fixed at 4 MB; inspect the actual buckets to model the tail accurately.

### 3.4. Preserving Correlations Between Attributes

Request attributes are often related to one another. For example:

- Large batches typically have many records and larger confirmation responses.
- Large result pages typically produce more database rows.
- Complex search requests can trigger more downstream calls.
- Export users typically have longer sessions and fewer requests.
- Requests with cache misses may query the database more often than cache-hit requests.

Do not sample body size, record count, dependency call count, and response size from independent distributions if they are correlated in practice. Independent sampling creates combinations that do not exist or distorts the proportion of resource-heavy requests.

Sample by class or from aggregated records where related attributes travel together. When random data generation is needed, define explicit conditions and conditional distributions, such as response size conditioned on operation and page size.

## 4. Building a Request Mix Matrix

A workload matrix is a quantitative specification of request classes. The weights of all classes within the same load group must sum to 100%.

Illustrative example for a data management API:

| Request class | Share | Input request | Output response | Processing characteristics |
|---|---:|---:|---:|---|
| Small list read | 55% | 0.2–1 KB | 2–20 KB | Reads 20 records, usually cached |
| Search/pagination | 25% | 0.5–4 KB | 20–200 KB | Reads 50–100 records, filters and sorts |
| Single create/update | 12% | 1–8 KB | 1–4 KB | Validates and writes 1–5 records |
| Batch write | 5% | 32–256 KB | 4–32 KB | Processes 100–1,000 elements |
| Export | 3% | 1–8 KB | 0.5–5 MB | Large query, streaming or file generation |

The percentages and sizes in the table are examples to illustrate how to document a workload. When applying this, replace them with observed figures or validated business assumptions.

Do not infer resource consumption directly from request share. In this example, export accounts for only 3% of requests but may consume most of the bandwidth, CPU time, or temporary memory. Batch accounts for only 5% but may create more objects and transactions than the small-read group.

### 4.1. Distinguishing Request Share from Resource Contribution

Track at least two perspectives:

- **Request share**: what percentage of total requests each class represents.
- **Resource contribution**: how much CPU time, allocation bytes, response bytes, connection hold time, or dependency call count each class contributes.

For example, a class accounting for 10% of requests that consumes 40% of CPU may be a candidate for optimization or dedicated load limiting. A class with few requests that holds connections for a long time can exhaust the pool as concurrency rises.

Do not use request share to determine CPU or memory budgets per class. Measure per-class consumption in tagged tests and verify in an environment close to deployment.

### 4.2. Size Distribution Within Each Class

A single request class can still span multiple sizes. For example, the batch write class may have the distribution:

| Body size | Share within batch write class |
|---|---:|
| 32–64 KB | 60% |
| Above 64–128 KB | 30% |
| Above 128–256 KB | 10% |

The shares in the table are conditional percentages within the batch write class, not percentages of total traffic. If the batch write class is 5% of total requests, the 128–256 KB body group represents 0.5% of total requests.

This representation captures both business class proportions and size tails. The same approach applies to page size, record count, response size, and streaming duration.

## 5. Modeling Request Cadence and Concurrency

Request size describes the work of a single operation. Request cadence describes how much work arrives over a period of time. Both are needed to create realistic resource pressure.

### 5.1. Arrival Rate and In-Flight Requests

Distinguish between:

- **Arrival rate**: number of requests started per unit time, e.g., requests/second.
- **Concurrency**: number of requests currently being processed or holding resources at the same point in time.
- **Throughput**: number of requests completed per unit time.
- **Latency**: elapsed time from when a request starts until it completes.

In steady state, Little's Law gives the average relationship:

\[
L = \lambda W
\]

Where:

- \(L\) is the average number of requests in the system.
- \(\lambda\) is the request arrival rate, in requests/second.
- \(W\) is the average residence time, in seconds.

For example, with 100 requests/second and an average processing time of 0.25 seconds, the average number of active requests is approximately 25. If processing time increases to 2 seconds while arrival rate stays constant, the average number of active requests can rise to around 200. This increases live objects, open sockets, and thread or connection demand.

This is an average relationship under appropriate conditions, not a formula that replaces measurement under fluctuating load or an unstable system.

### 5.2. Choosing an Open Workload or Closed Workload Model

| Model | Load generation mechanism | Suitable when |
|---|---|---|
| Open model | Requests start at a predetermined arrival rate, largely independent of response time | Simulating incoming traffic from gateways, clients, or other systems |
| Closed model | A fixed set of users/workers repeat operations; each iteration usually waits for a response before continuing | Simulating concurrent user sessions and behavior with think time |

With an open model, when the server slows down, the load generator continues trying to maintain the configured arrival rate. Pending requests and concurrency rise, clearly exposing pressure on queues and resources.

With a closed model, when the server slows down, each user spends more time waiting for responses, so the rate of issuing new requests typically drops. This model fits interactive user sessions but may fail to accurately represent an independent arrival stream from external systems.

Choose the model based on the real load source. An API system receiving events from a broker may require an open model. A session-based interactive web application may require a closed model or a hybrid model. Do not use a single model for every flow if real-world behavior differs.

### 5.3. Simulating Bursts and Cycles

Real traffic is rarely completely uniform. A workload may include:

- Ramp-ups during peak business hours.
- Bursts when many clients send simultaneously after an event.
- Per-minute or hourly batch cycles.
- Coordinated retry waves when a dependency recovers.
- A few long sessions interleaved with many short requests.

Record burst duration, interval between bursts, and time to return to baseline. A test that only uses a constant rate may fail to expose queueing, pool exhaustion, or GC pressure that occur during rapid load increases.

### 5.4. Distinguishing Ramp-Up, Steady State, and Peak

A scenario can consist of:

1. Ramp-up to gradually increase the arrival rate.
2. Warm-up so the JVM, JIT, and caches reach the target test state.
3. Steady state to measure performance at the target load.
4. Peak or burst to test traffic spikes.
5. Ramp-down to observe resource release and queue drain.

Do not include warm-up time in steady-state results if the objective is to measure steady state. However, if the objective is to measure startup time or cold cache behavior, keep that phase as a separate scenario.

## 6. Simulating User Journeys and Operation Sequences

If requests are related to each other, sampling individual requests independently can distort the workload.

For example, a session may include:

1. Opening the overview page.
2. Searching with filters.
3. Opening a record's details.
4. Updating a field.
5. Downloading a report.

Each step has its own occurrence probability and think time. A user may search multiple times before opening details; only a subset of sessions triggers updates or exports.

For session-based workloads, describe:

- Share of sessions by user type or behavior.
- Average step count and step-count distribution.
- Transition probabilities from one step to the next.
- Think time between steps.
- Rate of early session termination or abandonment.
- Concurrent sessions and concurrent requests within each session.

Do not insert arbitrary think time into every request. Think time belongs to user behavior; service time belongs to application processing. Separate these two to calculate server-side arrival rate and concurrency accurately.

For asynchronous operations, the model must include waiting for results, polling, or receiving callbacks if those steps generate significant load. If the initial request simply creates a job and returns quickly, measure background worker load and pending job counts separately.

## 7. Preparing Representative Test Data

Identical payload sizes can still produce different costs if the data has different distributions or structures.

The test dataset should account for:

- Total record count and record count per partition.
- Cardinality of keys and filter fields.
- Ratio of hot keys versus rarely accessed keys.
- Proportion of new, old, soft-deleted, or deeply nested relational records.
- Sizes of text fields, JSON, blobs, and binary data.
- Distribution of null values, long strings, empty lists, and large lists.
- Degree of duplicates and write contention.
- Dataset size larger than cache if the scenario needs to simulate cache misses.

A dataset that is too small can fit entirely in cache and mask database read costs. A dataset with uniformly distributed keys when production has hot keys can miss contention. Conversely, uncontrolled random data generation can break business consistency and make queries unrealistic.

### 7.1. Controlling Cache State

Explicitly specify which state the test requires:

- **Warm cache**: cache has been preloaded or has completed a warm-up phase.
- **Cold cache**: cache is empty or lacks frequently accessed keys.
- **Mixed cache**: hit/miss ratio close to live operations.
- **Cache churn**: data changes continuously, forcing the cache to evict entries.

Do not blend warm-cache and cold-cache results into a single average if the goal is to verify resource budgets. Report each state separately because cache misses can increase queries, connections, and CPU usage.

### 7.2. Write Data Must Reflect Contention and Lifecycle

For write requests, decide whether data is created fresh each time or reused. If every request updates the same key, lock contention may be higher than production. If every request uses a new key, the test may miss contention and rapidly bloat data volume.

Generate data according to reproducible rules with the ability to reset or partition between runs. Set volume limits so long-running tests do not exhaust disk space or unexpectedly alter database behavior.

## 8. Linking Workload to Runtime Resource Budgets

Workloads are designed to examine system behavior under load. Therefore, beyond request rate and latency, observe the relevant resources.

| Resource | Workload attributes to watch | Metrics to observe |
|---|---|---|
| CPU | Operation type, data size, serialization, compression | CPU usage, CPU time by request class |
| Heap | Object count, collection sizes, parsing, and response buffering | Heap used, allocation rate, GC pause |
| Off-heap/native | Network buffers, direct buffers, compression, and native libraries | Direct memory, RSS, native memory |
| Thread | Blocking requests, fan-out, background tasks, and wait times | Active threads, queue length, blocked/waiting |
| Socket/file descriptor | Connection count, streaming, retries, and connection holding time | Open FDs, active sockets, connection states |
| Connection pool | Query count, transaction time, concurrency, and timeouts | Active/idle/pending, acquire latency |
| Network | Request/response bytes, bursts, and streaming | Bytes/s, packet rate, retransmission |
| Buffer/cache | Working set, hit/miss, churn, and entry size | Cache size, eviction, hit ratio |

If the goal is to verify the CPU budget, the workload must preserve the right processing types and share of CPU-intensive requests. If the goal is heap, it must preserve size distributions and simultaneously live objects. If the goal is the connection pool, it must simulate connection holding times and concurrency, not just incoming request counts.

Do not conclude the system meets its budget solely from average CPU or post-GC heap. Record peaks, percentiles, allocation rates, GC behavior, and active request counts to see resource pressure during burst intervals.

## 9. Example Workload Configuration in k6

The example below illustrates an open workload with a fixed arrival rate and a weighted request mix. The endpoints, shares, and sizes are sample values only. Replace them with your system's verified routes, schemas, and distributions.

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

const baseUrl = __ENV.BASE_URL;

export const options = {
  scenarios: {
    representative: {
      executor: 'constant-arrival-rate',
      rate: 120,
      timeUnit: '1s',
      duration: '10m',
      preAllocatedVUs: 80,
      maxVUs: 400,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    // Replace illustrative thresholds with the system's SLOs.
    http_req_duration: ['p(95)<500', 'p(99)<1500'],
  },
};

const profiles = [
  {
    weight: 55,
    name: 'read-small',
    method: 'GET',
    path: '/api/items?limit=20',
  },
  {
    weight: 25,
    name: 'search-page',
    method: 'GET',
    path: '/api/items/search?page=1&pageSize=100',
  },
  {
    weight: 12,
    name: 'write-small',
    method: 'POST',
    path: '/api/items',
    payloadBuckets: [
      { bytes: 512, weight: 70 },
      { bytes: 2048, weight: 25 },
      { bytes: 8192, weight: 5 },
    ],
  },
  {
    weight: 5,
    name: 'write-batch',
    method: 'POST',
    path: '/api/items/batch',
    payloadBuckets: [
      { bytes: 32768, weight: 60 },
      { bytes: 131072, weight: 30 },
      { bytes: 262144, weight: 10 },
    ],
  },
  {
    weight: 3,
    name: 'export',
    method: 'GET',
    path: '/api/reports/export',
  },
];

function weightedChoice(items) {
  const totalWeight = items.reduce((sum, item) => sum + item.weight, 0);
  let value = Math.random() * totalWeight;

  for (const item of items) {
    value -= item.weight;
    if (value < 0) {
      return item;
    }
  }

  return items[items.length - 1];
}

// Generate an ASCII body close to the target byte size.
// Replace this schema with a valid payload for the real endpoint.
function bodyOfSize(targetBytes) {
  const prefix = '{"value":"';
  const suffix = '"}';
  const fillLength = Math.max(
    0,
    targetBytes - prefix.length - suffix.length
  );

  return prefix + 'x'.repeat(fillLength) + suffix;
}

export default function () {
  const profile = weightedChoice(profiles);
  const tags = { workload: profile.name };
  let response;

  if (profile.method === 'GET') {
    response = http.get(baseUrl + profile.path, { tags });
  } else {
    const sizeBucket = weightedChoice(profile.payloadBuckets);
    const body = bodyOfSize(sizeBucket.bytes);

    response = http.post(
      baseUrl + profile.path,
      body,
      {
        headers: { 'Content-Type': 'application/json' },
        tags,
      }
    );
  }

  check(response, {
    'response status is successful': (r) =>
      r.status >= 200 && r.status < 400,
  });
}
~~~

In this example:

- The weights of the five classes sum to 100%.
- Write requests have their own size distribution within each class.
- The `constant-arrival-rate` scenario attempts to start 120 iterations per second, with each iteration issuing one request.
- The `workload` tag has bounded cardinality for per-class result analysis.
- Latency thresholds only illustrate declaration syntax; replace them with actual SLOs.

The body generator uses ASCII characters so string size is easy to estimate. For UTF-8 payloads, nested JSON, binary fields, or multipart bodies, measure actual serialized byte counts. The payloads in the example must also be replaced with valid endpoint schemas, especially for batch write APIs.

An independent weighted request script models a statistical request mix. It does not guarantee operation ordering within a session. If the application depends on user journeys, write session-oriented scripts and model step transition probabilities, think time, and data state.

With `constant-arrival-rate`, monitor dropped iterations. If the load generator fails to launch enough iterations due to insufficient VUs or generator overload, actual load is lower than configured and results cannot be used to conclude the target system meets its budget.

## 10. Verifying Whether the Workload Is Representative

Before using results to validate resource budgets, check both the model and the actual generated load.

### 10.1. Checking Distributions

Compare the planned workload against the generated workload:

- Request share by class.
- Request bytes and response bytes histograms.
- Page size, record count, and batch size distributions.
- Cache hit/miss ratio and data state.
- Proportion of requests with fan-out or large queries.
- Success, error, and retry rates.

Do not check only total request count. A test running at exactly 120 requests/second that omits all batch and export requests is still unrepresentative if those classes exist in production.

### 10.2. Checking Arrival Rate and Actual Load

Record:

- Configured arrival rate.
- Achieved request start rate.
- Completed throughput.
- Dropped iterations or unsent requests.
- Concurrency over time.
- p50/p95/p99 latency.
- Error rate and timeouts.

If the achieved rate is below target, determine whether the cause lies in the generator, the network between generator and system, or the target system itself. Do not mechanically raise load thresholds when the generator lacks capacity.

### 10.3. Checking Generator Load

The load generator also has CPU, memory, socket, and network limits. When the generator becomes saturated, it can become the bottleneck and skew server measurements.

Monitor generator CPU, memory, network, VU count, dropped iterations, and file descriptor limits. For high loads, distribute generators across multiple machines or increase generator resources. Confirm the generator still has sufficient headroom to sustain the configured rate.

### 10.4. Tagging for Per-Class Analysis

Use low-cardinality tags such as operation, workload class, or size bucket. This enables comparing latency, error rate, and resource consumption across classes.

Do not put user IDs, request IDs, emails, or arbitrary values into metric labels. Those values inflate cardinality and can place unnecessary pressure on the observability system itself. Use traces or controlled logs to investigate a specific request.

## 11. Test Scenario Suite Derived from the Base Workload

Once you have a representative workload, the same model can be used to construct different scenarios:

| Scenario | Execution style | Question to answer |
|---|---|---|
| Baseline | Low load, standard request distribution | Does the system have a stable baseline state? |
| Nominal | Typical rate and mix | Are budgets met under normal conditions? |
| Peak | High rate matching observed peaks | Do pools, threads, and heap have enough headroom? |
| Burst | Rapid increase over a short duration | How do queues, timeouts, and recovery behave? |
| Stress | Controlled increase beyond target level | What are the saturation point and degradation mode? |
| Soak | Sustained steady load over a long period | Are there signs of leaks, cache growth, or gradual degradation? |
| Recovery | Load reduction after peak/burst | Do resources and queues return to baseline? |

Keep request mix and size distribution fixed when you want to isolate the impact of arrival rate. When testing a specific request class, adjust the mix deliberately and explicitly document that change in the report.

Do not mix multiple changes simultaneously if the goal is root-cause identification. For instance, increasing arrival rate, batch size, and export share all at once makes it hard to tell which factor pushed the heap or connection pool over budget.

## 12. Common Pitfalls

- **Sending only one request type:** misses execution paths with different sizes, dependencies, and resource costs.
- **Using average sizes:** fails to capture distribution tails and very large requests.
- **Using large payloads for all requests:** distorts realistic proportions and can produce an overly heavy yet unrepresentative workload.
- **Simulating only request bytes:** ignores response size, record count, fan-out, and connection holding time.
- **Sampling attributes independently:** generates size and behavior combinations unlike real traffic.
- **Using only a closed model for open load sources:** request rate can drop when the server slows down, masking queues and real pressure.
- **Ignoring think time or sessions:** produces denser request sequences or behavior completely different from real users.
- **Using overly small datasets:** caches and databases behave more favorably than production.
- **Using a single key for all write operations:** creates artificial contention and distorts results.
- **Failing to check the generator:** draws wrong conclusions because the load generator could not emit enough traffic.
- **Using high-cardinality metric labels:** puts pressure on the observability stack and complicates analysis.
- **Looking only at total throughput:** misses slow, failing, or abnormally resource-consuming request classes.

## 13. Repeatable Workload Design Process

When creating or updating a workload, follow this sequence:

1. Define the test objective and the resource budgets to verify.
2. List the meaningful operations and user journeys.
3. Choose representative data windows, including regular and peak hours.
4. Aggregate request mix, size histograms, and percentiles per class.
5. Capture response size, record count, fan-out, and resource holding times.
6. Preserve key correlations between size, operation type, and dependency path.
7. Build the test dataset with appropriate cardinality, hot keys, and cache state.
8. Select an open model, closed model, or session scenario matching the real load source.
9. Define ramp-up, steady state, peak, burst, and soak duration if needed.
10. Verify the generator can produce sufficient load and monitor the achieved rate.
11. Compare the generated request distribution against the planned model.
12. Save the workload version, configuration data, random seed, run timestamps, and environment for reproducibility.

A good workload does more than produce the right number of requests per second. It reproduces the operation proportions, size tails, cadence, data, and dependency states that affect runtime resources. When this model is explicitly documented and verified after each run, load test results can explain why CPU, heap, threads, sockets, or connection pools grow, while validating budgets under meaningful operating conditions.
