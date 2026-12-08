# Load Testing, Capacity Growth, and Performance Regression

## Objectives and Scope

In the **Testing** chapter, this lesson covers how to evaluate a Java system using Redis as request rates, dataset sizes, and configurations change. Results must answer how well the system meets its contract, rather than merely producing a high operations/second headline number.

After this lesson, you can:

- Distinguish Redis command benchmarks from application load tests.
- Design workloads with representative command mixes, datasets, TTLs, and key distributions.
- Evaluate tail latency, errors, dropped work, and resource limits together.
- Scale cardinality/payloads to measure capacity and detect behavioral inflection points.
- Compare baselines against changes under comparable conditions.
- Set regression gates and preserve diagnostic evidence.

All numbers in this lesson are **illustrative assumptions**, not measured Redis results or general configuration recommendations. Tool examples must run only in authorized test environments with bounded load and isolated data scope.

## 1. Four Different Questions Require Four Kinds of Tests

| Test Type | Primary Question | Conclusions Not to Extrapolate |
|---|---|---|
| Redis/client benchmark | How does this setup handle a pinned command workload? | Does not represent full business API latency |
| Application load test | At the target request rate, does the system meet its SLO? | Does not prove stability at higher loads |
| Capacity/growth test | How do resources/latency change as dataset and backlog grow? | Cannot estimate exact RAM solely from payload bytes |
| Performance regression test | Does a change worsen results relative to an appropriate baseline? | Cannot blame code alone if environment conditions shifted |

You can add stress tests to find breaking points, spike tests for sudden bursts, soak tests for sustained behavior, and recovery tests as load returns to normal. Each requires explicit goals and stop conditions.

A test firing `SET` at one small key does not represent an application with large JSON payloads, wide Hashes, large Sorted Sets, pending Streams, TLS, serializers, database fallbacks, and retries.

## 2. Lock Contracts and Criteria Before Running

### 2.1. Workload Profile

```text
Business objective:
Sustained and peak request rates:
Read/write/cache-miss ratios:
Average and distribution of Redis commands per request:
Data types, payloads, and element counts per object:
Live key count and new key creation rate over time:
TTL, refresh, delete, and retention policies:
Access distribution, hot keys, and hot tenants:
Topology, persistence, replication, and data safety level:
Java client, pooling, pipelining, timeouts, retries, and concurrency:
Warm-up, measurement, ramp-up, and recovery durations:
SLOs and stop conditions:
```

The same 1,000 requests/second can put vastly different loads on Redis depending on whether each request runs 1 `GET` or 20 commands. Count at both the logical request layer and the command layer.

### 2.2. An Example of Testable Criteria

Suppose a profile-read API must support 1,000 requests/second on a pinned dataset:

| Criterion | Illustrative Hypothetical Target |
|---|---|
| End-to-end latency | p99 under 100 ms during steady measurement window |
| API error rate | Below 0.5%, classified by timeout/rejection/HTTP error |
| Dropped input work | Zero dropped iterations during target-rate test |
| Correctness | Returned profile matches requested ID |
| Queues/in-flight work | Does not grow unboundedly during steady state |
| Capacity | Headroom remains per agreed policy without breaching OS limits |
| Recovery | Returns to normal after spikes within the published window |

If p99 looks fast while a large fraction of requests fail fast with rejections, the system has failed its contract. If the load tool cannot even generate the offered rate, "achieved 1,000 requests/second" lacks evidence.

### 2.3. Useful Throughput (Goodput)

Distinguish:

```text
offered load: intended work rate
started load: work actually initiated
completed work: work finished
successful correct work: work completed with valid data within deadline
```

A system can show rising operations/second due to retries while correctly completed business requests drop. Counting commands alone hides that degradation.

## 3. Build a Representative Dataset and Access Path

### 3.1. Dimensions to Keep Explicit

| Workload Dimension | Choices to Specify |
|---|---|
| Payload | Fixed values, size distribution, Unicode, real JSON/schemas |
| Cardinality | Distinct key count; do not confuse `SET` count with live keys |
| Collection size | Hash fields, Set/ZSet members, Stream/List lengths |
| Hotness | Uniform, hot-key subset, large tenant, or single contended key |
| TTL | TTL distribution, synchronized vs. staggered expiry, read/write refreshes |
| Hit/miss | Genuine existing keys and intentional misses |
| Routing | Primary, replica, Cluster slots, and cross-slot operations |
| State | Cold cache, warm cache, populated indexes/PEL/backlogs |

Writing one million times to one thousand keys does not create a one-million-key dataset. To test capacity growth, the key generator must produce the right cardinality.

### 3.2. GET/SET Ratio Does Not Automatically Equal Cache Hit Rate

A 90% `GET` / 10% `SET` command mix does not prove a 90% cache hit rate. `GET` calls might target unseeded keys, expired keys, or lagging replicas.

Measure hit/miss rates per application semantics. Redis `keyspace_hits`/`keyspace_misses` counters reflect server-side key lookups and do not necessarily match cache-hit requests in a service issuing multiple commands per request. See [INFO](https://redis.io/docs/latest/commands/info/).

When a cache miss triggers a database call, measure database load and fan-out requests too. A Redis-only benchmark omits that cost entirely.

### 3.3. Warm-Up Differs from Measurement

Java applications need time for JIT compilation, connections, TLS handshakes, pools, serializers, and caches. Datasets may also need seeding and warming per contract.

Separate phases:

```mermaid
flowchart LR
    A[Verify environment] --> B[Seed dataset]
    B --> C[Warm-up]
    C --> D[Measure at target load]
    D --> E[Scale load or data]
    E --> F[Return load to normal]
    F --> G[Measure recovery and reconcile]
    G --> H[Stop load generator and clean up]
```

Never mix warm-up metrics into a steady-state baseline when comparing steady states. If cold-start behavior is the target, keep it as a separate test with reproducible initial conditions.

### 3.4. Data Isolation and Blast Radius

Use a dedicated test Redis, per-run namespaces, and key strategies wired through clients/services. However, namespaces do not isolate CPU, RAM, disk, or replication; load tests can still slow down other workloads on the same server.

Never run stress tests against a shared Redis merely because keys carry a `test:` prefix. Where shared infrastructure is unavoidable, enforce limits and coordinate according to environment usage rules.

## 4. Load Generation Models: Closed vs. Open

### 4.1. Closed Model

A fixed pool of users/workers sends a new request only after the previous one completes. When the system slows down, each worker sends fewer requests, causing the input rate to drop.

This fits certain user loops that wait between steps, but it fails to test how the system behaves when incoming traffic keeps arriving independently while the service slows down.

### 4.2. Open Model

Requests or iterations start on an arrival-rate schedule largely independent of prior completion times. When the service slows down, more workers/in-flight slots are needed to sustain the arrival rate.

If the generator runs out of workers or resources, some iterations never start. Report dropped iterations explicitly rather than treating them as successful zero-latency requests.

Models and corresponding executors are documented in [k6 open/closed models](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/) and [constant arrival rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/).

### 4.3. Unobserved Work Can Make Latency Look Good

If new requests wait for old ones to finish, requests that would have arrived during a stall have no measured latency samples. This bias is commonly associated with coordinated omission.

An open model does not automatically fix all measurement pitfalls. You still need to track scheduled/started/completed work, dropped iterations, generator queues, and how histograms treat timeouts. Pretty latency charts mean little if offered work dropped sharply.

## 5. Use Tools at the Right Layer

### 5.1. redis-benchmark for Baseline Micro-Measurements

Illustrative command targeting a dedicated test endpoint:

```text
redis-benchmark -h redis-bench.test -p 6379 -t set,get -n 200000 -c 32 -P 1 -d 256 -r 100000 --csv
```

Basic meaning of these flags:

- Runs only the selected `SET` and `GET` tests.
- Uses fixed request count, connection count, and payload size.
- `-P 1` keeps pipeline depth at one request in this setup.
- `-r` defines the random keyspace range.
- Outputs CSV to save alongside the configuration.

The hostname is an example; configure the real endpoint, ACLs/TLS, and matching tool version before running. The tool generates/writes keys under its own patterns, so never point it at a database holding data you need to keep.

Selected `SET` and `GET` runs should not be interpreted as a proportional mixed business workload. Nor does a keyspace range guarantee every `GET` key already exists. See [Redis benchmark guide](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/benchmarks/).

### 5.2. Pipelining Must Match What You Intend to Measure

Increasing `-P` raises throughput by keeping more commands in flight simultaneously. However, connection behavior, batching, and per-request wait profiles change as well.

Never compare a `P=1` baseline against a `P=32` candidate and credit the difference to a Redis version upgrade. Never use deeply pipelined throughput to promise latency for synchronous one-command-at-a-time application requests.

### 5.3. memtier_benchmark for Flexible Workloads

`memtier_benchmark` offers controls for read/write ratios, key patterns, expirations, multi-client/thread setups, and Cluster support depending on version. It is useful when modeling richer Redis workloads than simple benchmarks allow. See [memtier_benchmark](https://github.com/redis/memtier_benchmark).

Record all flags and understand their scopes. For example, a per-client rate limit differs from an aggregate process rate limit. Connections in Cluster can also multiply per node; do not assume client count equals total sockets in every mode.

### 5.4. Java Application Scenarios

To measure the real API, drive load through the HTTP/RPC/service path, keeping serializers, cache policies, pools, TLS, and downstream dependencies intact. If the goal is purely Java serialization CPU cost, use an appropriate microbenchmark and treat it strictly as a component measurement.

A hand-written Java loop running synchronous `GET` calls can do a quick sanity check, yet it lacks arrival-rate modeling, proper histograms, warm-up separation, timeout accounting, and generator-bottleneck protection. Never treat a `currentTimeMillis` loop as a complete performance suite.

## 6. k6 Example Testing a Redis-Backed API

Assume the environment is seeded with 10,000 profiles with IDs `<RUN_TOKEN>-user-<0..9999>` and exposes `/api/profiles/{id}`. This is an illustrative API contract; adapt it to your real application. Redis is accessed through the Java service itself.

```javascript
import http from 'k6/http';
import { check } from 'k6';

const baseUrl = __ENV.BASE_URL;
const runToken = __ENV.RUN_TOKEN;

if (!baseUrl || !runToken) {
  throw new Error('BASE_URL and RUN_TOKEN are required for the test environment');
}

export const options = {
  scenarios: {
    profile_reads: {
      executor: 'constant-arrival-rate',
      rate: 100,
      timeUnit: '1s',
      duration: '2m',
      preAllocatedVUs: 20,
      maxVUs: 100,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.005'],
    http_req_duration: ['p(99)<100'],
    checks: ['rate>0.999'],
    dropped_iterations: ['count==0'],
  },
};

export default function () {
  const index = (__VU * 997 + __ITER) % 10000;
  const profileId = `${runToken}-user-${index}`;
  const response = http.get(
    `${baseUrl}/api/profiles/${encodeURIComponent(profileId)}`,
    { timeout: '2s', tags: { name: 'profile-read' } }
  );

  let body = null;
  try {
    body = response.json();
  } catch (_) {
    // Assertions below record invalid payloads.
  }

  check(response, {
    'status is 200': (r) => r.status === 200,
    'profile matches request': () => body !== null && body.id === profileId,
  });
}
```

Choices to understand:

- One iteration sends one request here, so an arrival rate of 100 iterations/second corresponds to that request rate when the tool keeps up.
- The ID formula is just a reproducible spread, not a proven uniform or hot-key distribution generator.
- Fixed `name` tags group requests cleanly; still control tag/URL cardinality in your observability backend.
- Both status and ID are checked so fast responses returning wrong data do not count as successes.
- The 100 ms, 0.5%, VU counts, and 2-minute duration are purely illustrative mechanics rather than real SLOs or capacity numbers.

`checks` and HTTP errors are distinct metrics; failing a check does not automatically fail the run unless a threshold covers it. See [k6 thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/).

If `dropped_iterations` is non-zero, examine VU limits, generator capacity, and system stalls before claiming the system sustained offered load. See [k6 dropped iterations](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/dropped-iterations/).

## 7. Metrics Must Be Read Together

### 7.1. Latency Spans Multiple Layers

```text
generator wait
+ network to application
+ executor/pool wait
+ Java logic/serialization
+ Redis client wait
+ network and Redis execution
+ decode/callback
+ response construction
```

Server latency of a `GET` differs from Lettuce caller latency and from end-to-end HTTP latency. Never subtract two independent percentiles and treat the difference as a single component's latency.

### 7.2. Look at Distributions, Not Just Averages

| Metric | What It Reveals |
|---|---|
| p50 | Typical behavior in the measured sample |
| p95/p99/p99.9 | Tail latency given sufficient samples and histogram precision |
| Error/timeout/rejection | Work failing to meet contract |
| In-flight/queue depth | Load accumulating while awaiting processing |
| Arrival/completion rate | Whether target throughput is maintained and keeping pace |
| Goodput | Useful work completed accurately and within deadline |

Never compute overall p99 by averaging p99 values across instances or minutes. Merge raw histograms properly or report each scope separately. Also ensure adequate sample size for high percentiles: in tiny runs, p99.9 can reflect a single outlier.

If latency metrics cover only successful requests, report timed-out/failed requests and their deadlines separately. Never let failures vanish from service-quality conclusions.

### 7.3. Both Redis and the JVM

Collect over time at an appropriate sampling interval:

```text
Redis:
  CPU, memory, RSS, keyspace, eviction/expiration
  clients, commandstats, replication, persistence
  per-command latency when supported/configured

Java:
  request latency/errors, command latency
  heap, GC pauses, executor/pool waits, event-loop delay
  connections/reconnects, in-flight count, queue rejections, retries

Infrastructure/generator:
  CPU, network, disk, container limits, throttling
  scheduled/started/dropped work and generator resources
```

Start with status reads on authorized endpoints:

```text
INFO memory
INFO clients
INFO stats
INFO commandstats
INFO replication
INFO persistence
```

Fields vary by version; take deltas for cumulative counters over the measurement window and watch for resets/restarts. See [INFO](https://redis.io/docs/latest/commands/info/).

### 7.4. Slow Log Does Not Replace End-to-End Latency

`SLOWLOG GET` helps diagnose commands executing slowly on the server. It does not cover network transit, pool waits, or Java callbacks. An empty slow log does not prove callers are fast.

Configure thresholds and retention purposefully and protect sensitive contents that may appear in logged commands. See [SLOWLOG GET](https://redis.io/docs/latest/commands/slowlog-get/).

## 8. Capacity Growth: Measure Multiple Points Instead of Guessing from Payloads

### 8.1. Two Distinct Growth Directions

- Growing **object/key count**: more profiles, sessions, markers, or Stream partitions.
- Growing **single-object size**: wider Hashes, larger ZSets, longer Lists/Streams, or bigger payloads.

These two axes trigger different bottlenecks. One huge key can make read/delete commands expensive even at low key counts. Many small keys create per-key metadata overhead and expiration pressure unlike a few large keys.

### 8.2. Estimating Slope from Measurements

Assuming the same workload and data layout:

```text
M0 = memory before seeding
M1 = memory after N1 objects
M2 = memory after N2 objects

local average increment near the measured range:
bytes_per_object ≈ (M2 - M1) / (N2 - N1)
```

This is a local empirical approximation, not an exact universal formula across all cardinalities. Object encodings, allocators, fragmentation, metadata, TTLs, and auxiliary structures can shift the slope.

Measure at multiple points and sample representative key shapes with `MEMORY USAGE`. That command estimates per-key memory via sampling rather than reporting total server RAM. See [MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/).

### 8.3. Retention Sizing Example

Suppose a system creates 1,000 markers/second, each living one hour with no renewal at a steady rate:

```text
approximate live markers near steady state ≈ 1,000 × 3,600
                                           = 3,600,000 markers
```

Using a hypothetical local measurement of 300 bytes/marker covering measured overhead:

```text
3,600,000 × 300 = 1,080,000,000 bytes
```

That is not yet the final RAM budget. Add/measure excluded overheads, peak headroom, replicas, buffers, and persistence overhead. If retries extend TTLs or markers fail to expire/delete as expected, the live-count formula changes.

### 8.4. used_memory, RSS, and maxmemory Are Not Identical

Memory Redis reports for data/allocator, process resident set size (RSS), and the `maxmemory` threshold are distinct quantities. Account for container/OS limits, replication/AOF buffers, and peak overhead.

Never set `maxmemory` equal to total available host RAM and assume staying below `maxmemory` is safe. Never assert RSS drops immediately after bulk key deletions or `UNLINK`; memory reclamation and returning pages to the OS follow separate mechanics.

Evaluate encoding and memory optimizations per data type and Redis version; see [Redis memory optimization](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/).

## 9. Hitting Memory Limits Changes the Workload

Under eviction policies, growing datasets cause keys to be evicted. Cache hits fall and database fallbacks rise; the workload no longer resembles the earlier phase even at the same offered HTTP rate.

Under `noeviction`, commands needing extra memory fail instead of silently sustaining write throughput. Count errors and business impacts explicitly. See [Redis eviction policies](https://redis.io/docs/latest/develop/reference/eviction/).

Tests should separate:

```text
before eviction begins
steady eviction mode per policy
write-rejection state
after load reduction or data cleanup
```

A report listing only operations/second can miss dramatic shifts in hit rates, write success, or database load.

If Redis serves queues/Streams where dropping tasks is forbidden, key eviction is not merely a hit-rate dip. Define explicit correctness criteria for backlogs and retention.

## 10. Persistence, Replication, and Topology Must Match Commitments

### 10.1. Do Not Compare Different Data-Safety Tiers

A setup with persistence off, no replicas, and plaintext will often run faster than one with AOF, replicas, and TLS—yet they represent completely different infrastructure contracts.

Record RDB/AOF settings, replication, storage, and background tasks. Longer runs may need to cover snapshots/rewrites or routine operational events. See [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).

### 10.2. Adding Shards Does Not Split a Single Hot Key

Under Cluster, a single key resides on a single shard. Adding consumers, connections, or shards does not automatically partition a hot Hash/ZSet/Stream across multiple shards.

Measure distribution per shard and per key/tenant. Cluster-wide average CPU can stay low while one shard is saturated. Keep production-style hash tags during load tests.

### 10.3. Replica Reads Have Different Semantics

Reading from replicas can shift latency and throughput, yet it also changes freshness. Never measure higher speed while skipping version or read-your-writes checks if the application requires them.

Under heavy load, replication lag or primary fallbacks can alter behavior further. Capacity tests must hold both data contracts and speed metrics intact.

## 11. Controlled Ramp-Up and Recovery Verification

A hypothetical phased run:

| Phase | Load | Objective |
|---|---|---|
| Low baseline | 100 req/s | Verify measurement pipeline and correctness |
| Target | 1,000 req/s | Evaluate agreed SLOs |
| Step-ups | 1,250, 1,500, 2,000... | Locate where latency/queues degrade |
| Hold | Sustain a target level long enough | Check stability vs. steadily growing queues/heap |
| Return to normal | 1,000 then 100 | Measure backlog drain and recovery duration |

Counts and durations must come from your objectives, not copied as a universal formula. Each step must last long enough for relevant metrics to settle; overly brief steps only measure temporary buffering.

Stop conditions may include error rates exceeding policy, queues crossing limits, data loss, unsafe peak memory, or collateral impact beyond test scope. Stopping load differs from killing Redis: plan clean termination and post-run reconciliation.

### Backlog and Catch-Up Time

Assume a backlog of 1,800,000 jobs, producers continuing at 500/s, and workers sustaining 1,500/s:

```text
catch-up time ≈ backlog / (processing rate - arrival rate)
              = 1,800,000 / 1,000
              = 1,800 seconds
```

This assumes steady rates. If processing rate does not exceed arrival rate, the backlog never drains. Short peak throughput in a microbenchmark is not proof of sustainable drain rate.

## 12. Performance Regression Testing Requires Matched Conditions

### 12.1. Baselines Must Have Identity

Store alongside results:

```text
application commit and configuration
Redis/client/JDK/framework/tool versions
image/digest and CPU/RAM/disk/network specs
persistence, replicas, TLS, topology
workload, key distribution, seed, payloads, and TTLs
warm-up, measurement window, arrival model, and generator limits
raw histograms/metrics or appropriate exports
error, correctness, queue, and memory stats
```

Never compare a 10-million-key candidate against a 1-million-key baseline and blame a single code line for the regression. Use dedicated growth tests for scale changes, while keeping regression suites on a fixed dataset.

### 12.2. Combine Absolute and Relative Thresholds

Hypothetical example, not measured results:

| Metric at Same Load | Baseline | Candidate | Delta |
|---|---:|---:|---:|
| API p99 | 28 ms | 42 ms | +50% |
| Error rate | 0.05% | 0.06% | +0.01 percentage points |
| Memory at same dataset | 1.00 GB | 1.18 GB | +18% |

The candidate may still sit under a 100 ms p99 SLO, yet a 50% jump signals a regression if the regression budget is tighter. Conversely, a relative improvement from 200 ms to 150 ms still fails a 100 ms SLO.

Formula comparing a metric where higher is worse:

```text
relative_change = (candidate - baseline) / baseline
```

For error rates near zero, report both percentage-point differences and raw failed request counts; relative percentages alone can mislead.

### 12.3. Noise and Statistical Confidence

Run enough iterations for the decision and inspect variance. When suspecting environmental drift, interleave baseline and candidate runs or include a control rather than comparing a quiet morning baseline against a busy CI afternoon candidate.

Never pit the candidate's best run against the baseline's worst run. Nor draw sweeping statistical conclusions from one p99 in a brief run. Preserve raw data and state the bounds of the evidence.

Shared CI runners can suit smoke performance checks or catching large regressions; strict capacity decisions generally demand stable dedicated environments. Gate strictness must match measurement quality.

### 12.4. Do Not Fix Failing Gates by Loosening Thresholds Before Understanding Root Cause

When a gate fails, check sequentially whether the workload shifted, whether the generator kept up, which layer's latency rose, whether the command mix changed, whether GC/pools degraded, and whether data/TTLs/eviction stayed equivalent.

If an intentional change trades speed for stronger durability or correctness, that trade-off can be accepted—but document the decision and establish a new baseline explicitly. Never update baselines merely to turn dashboards green again.

## 13. Investigation Sequence When Slowdowns Appear

| Observation | Where to Check |
|---|---|
| HTTP p99 rises while Redis command execution stays low | Pool/executor/network/serialization, client queues, and other dependencies |
| Redis CPU/shard high, one command surges | Command complexity, large keys, scripts, command amplification |
| Latency rises with larger payloads | Network, encode/decode, buffers, and GC |
| Memory grows alongside TTL refreshes | True cardinality, lifetimes, indexes/markers, and retention |
| Hit rate drops near `maxmemory` | Eviction, key distribution, TTLs, and database fallbacks |
| Degrades only during persistence activity | Disk, fork/COW, write rate, and RAM headroom |
| Generator fails to reach target rate | Generator CPU, VUs/clients, dropped work, and network |
| Slow recovery after spikes | Queues, retry storms, backlogs, and downstream capacity |

The [Redis latency diagnosis](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/) guide covers server- and infrastructure-level causes. Pair it with Java and generator metrics instead of blaming one component from a single dashboard.

Change one meaningful variable group at a time during investigations, holding others steady or noting any changes that could not be isolated. Changing pools, pipelining, payloads, and AOF all at once obscures which change drove the result.

## 14. Reporting and Practice Exercises

A concise report should still permit full verification of conclusions:

```text
Question and contract:
Environment/versions/configuration:
Dataset and workload:
Load model and actual offered/started/completed rates:
Latency, errors, correctness, and dropped work:
Queues, CPU, memory, persistence/replication:
Inflection points and post-load recovery behavior:
Baseline comparison, variance, and measurement limits:
Conclusions with applicability conditions:
Result artifacts and reproduction metadata:
```

Practice exercises in an isolated environment:

1. Pick a Redis-backed Java API and publish its command mix and hypothetical SLOs.
2. Seed a small dataset with clear key counts, payloads, and TTLs; verify correctness before raising load.
3. Compare a component Redis benchmark against API latency; explain everything the benchmark omits.
4. Run the same workload across stepped load levels, recording offered/started/completed/correct work.
5. Scale object count separately, then object size separately; record multiple memory and latency points.
6. Test uniform key distribution versus a hot-key set; inspect per-shard metrics if using Cluster.
7. Return load to normal, measure recovery duration, and reconcile data.
8. Introduce one controlled change, compare against the baseline under matching conditions, and apply both absolute and relative thresholds.
9. Stop load generators, clean up owned namespaces or tear down test environments, and retain result artifacts per policy.

Results must show the proven load and capacity along with their conditions and bounds. A single throughput figure never substitutes for proof that data stayed accurate, deadlines held, and the system recovered when load shifted.