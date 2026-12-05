# Benchmarking with Representative Workloads for Reads, Writes, Logins, and Expirations

Benchmarking Spring Session needs to simulate how users actually create, use, and end sessions. A test that only sends GET requests to a single endpoint does not capture the full cost of a session: read requests may still update `lastAccessedTime`, logins must verify credentials and store `SecurityContext`, write requests may serialize large attributes, and expirations involve backend TTLs or cleanup jobs.

The goal of benchmarking is to answer: how many concurrent users can the system serve at a given read/write/login ratio, what does high-percentile latency look like, how does the session backend hold up under load, and where are the performance limits when scaling node counts or changing configuration.

## 1. Define benchmark questions before running

A useful benchmark starts with a specific hypothesis or measurement question. For example:

- With 2,000 active sessions, how many requests per second can the Redis/JDBC repository handle?
- When each session holds a `SecurityContext` and several business attributes, what are the p95/p99 latencies for lookup and save?
- How much CPU load do concurrent logins create from password hashing, and how much time does the session store take?
- When a large batch of sessions expires together, does Redis expiration or JDBC cleanup raise latency for active requests?
- Does scaling from two to four application instances improve throughput or simply overload the database/Redis?
- Which serializer, flush/save mode, or connection pool settings change session write cost?

Do not collapse every question into a single "requests per second" number. Every measurement must state the workload, data size, session count, topology, run duration, error rate, and SLA passing criteria.

## 2. Separate the operation types to measure

Have at least four distinct workload groups before combining them into a composite user flow.

| Workload | Activity | Costs to observe |
|---|---|---|
| Session read | Request carrying a cookie; repository looks up session and app reads attributes | Lookup latency, deserialization, last-access updates, any triggered writes |
| Session write | Adding/updating/removing attributes and saving the session | Serialization, bytes written, Redis commands or SQL updates, transaction latency |
| Login | Verifying credentials, creating/rotating session ID, saving `SecurityContext`, issuing cookie | Password hashing, authentication provider, session creation/save, cookie/redirect |
| Expiration | Letting sessions sit idle past timeout, verifying rejection, physical data cleanup | Expiration detection, TTL, cleanup throughput, event lag, and impact on other requests |

A "read" endpoint is not necessarily read-only for the repository. When Spring Session accesses a session, `lastAccessedTime` may be updated and metadata may need to be persisted. Exact behavior depends on repository, flush mode, save mode, and version. Therefore, measure actual backend reads and writes instead of inferring from HTTP method GET.

## 3. Build a representative user workload

Benchmarks should model a user session from login to end:

1. The user opens the application and logs in.
2. The browser retains the session ID cookie.
3. The user issues multiple requests reading profile, home page, or personal data.
4. A fraction of requests updates the cart, preferences, or session state.
5. The user either logs out or goes idle until the session expires.

Ratios across activities should come from anonymized logs/metrics or validated product assumptions. For example, if one login leads to dozens of read requests and a few write requests, the benchmark should maintain a similar ratio. Do not pick 50% logins just because it is easy to script; logins with password hashing have a very different CPU profile from session-reading requests.

Specify explicitly:

- Concurrent virtual users and existing session count.
- Ratios of new logins, authenticated sessions, reads, writes, logouts, and idle expirations.
- Think time between requests.
- Small, medium, and large session attribute sizes.
- Realistic attribute counts and data types.
- Ratio of returning active sessions to new sessions.
- Request distribution across application instances.
- Session expiration rate per minute.

Every virtual user must have its own cookie jar or cookie storage. If all virtual users share the same session ID, results are skewed by contention on a single session and do not represent thousands of users.

## 4. Prepare realistic session data

Benchmark sessions should resemble production data without ever using real user cookies, passwords, principals, or attributes.

Create synthetic dataset tiers:

| Group | Synthetic content | Purpose |
|---|---|---|
| Small | Synthetic principal ID, a few authorities, locale | Measure baseline minimum cost |
| Medium | Representative synthetic security context, cart ID, preferences, feature flags | Match typical sessions |
| Large | Many attributes or a large versioned DTO payload | Find serialization and network limits |
| Attribute-heavy | Many small keys whose total bytes may stay modest | Measure attribute-management and SQL/Redis operation overhead |

Do not store large entity graphs or unnecessary business data merely to inflate benchmark payloads. If production currently stores large objects, the benchmark should reflect that and drive decisions to shrink payloads or move data to business stores.

Measure both serialized bytes and attribute counts. Two sessions of identical total size but differing attribute counts can produce different numbers of backend operations, especially when the repository stores attributes individually.

## 5. Keep environments fixed for meaningful comparisons

A benchmark run is only comparable when key variables are recorded and held steady.

**Application:** same build, JDK, Spring Boot, Spring Session, Spring Security, serializer, timeout config, and logging. Record CPU/memory limits and instance count.

**Session store:** same Redis/JDBC engine, version, topology, persistence, eviction policy, schema/indexes, connection pool, and network path as the target environment.

**Load generator:** sufficient CPU/network so it never becomes the bottleneck. If the generator saturates, emitted request rates fall short of configuration and measured latencies skew.

**Network:** record RTT between application and Redis/database, TLS, proxies, and load balancers. Never compare a local loopback run with a multi-subnet run and attribute the difference to the serializer.

**Data:** keep active session count, payload distribution, TTL, and warm/cold state consistent across comparison runs.

Never run benchmarks alongside an uncontrolled workload on the same Redis/database. If the backend is shared, measure and record background load.

## 6. Measure repository cost and endpoint cost separately

Two complementary measurements:

- **Repository-level benchmark:** invoke create, find, save, and delete operations via the repository in a controlled test harness. This isolates the serializer, backend, and connection pool.
- **End-to-end benchmark:** send HTTP through load balancers, security filters, and the application like real users. This measures total cost including TLS, authentication, controllers, session filters, repository, and response.

A repository-level benchmark does not replace end-to-end because it skips cookies, filters, `SecurityContext`, and last-access update logic. End-to-end does not always reveal where the bottleneck sits. Use both to decompose durations.

For logins, measure separately:

1. Authentication/password verification without saving a session (in an isolated test).
2. Creating a session and saving `SecurityContext` via the repository.
3. Full real POST login through Spring Security.

Password encoders can consume heavy CPU. Measuring only end-to-end login makes it impossible to tell how much latency comes from Spring Session.

## 7. Choosing a load model: user count vs. arrival rate

Two common models answer different questions:

| Model | How load is generated | Best suited for |
|---|---|---|
| Closed workload | Maintains a fixed virtual user count; each user sends a request then waits think time | Simulating a concurrent user population with interactive behavior |
| Open workload | Issues requests at a target arrival rate without slowing down when the server responds slowly | Testing capacity to sustain a steady arrival rate and spotting queueing/saturation |

Closed workloads naturally throttle down when the server slows because each VU waits for a response before sending the next request. That can sometimes mask overload. Open workloads test the system at a target arrival rate, though they require a strong load generator and enough VUs configured to sustain that rate.

In k6, `ramping-vus` is typically used for closed workloads; `constant-arrival-rate` or `ramping-arrival-rate` is used for open workloads. Gatling and JMeter have equivalent models. Pick the model that fits the question, not just the familiar tool.

## 8. k6 example for an authenticated session flow

The following example simulates each VU logging in once, then repeating read and write requests using the cookie that VU received. k6 keeps a separate cookie jar per VU. Adjust endpoints and payloads to match your real application.

```javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE_URL = __ENV.BASE_URL || 'https://test.example.internal';
let authenticated = false;

export const options = {
  scenarios: {
    authenticated_sessions: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
        { duration: '2m', target: 50 },
        { duration: '5m', target: 200 },
        { duration: '5m', target: 200 },
        { duration: '2m', target: 0 }
      ]
    }
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    'http_req_duration{operation:read}': ['p(95)<300'],
    'http_req_duration{operation:write}': ['p(95)<500']
  }
};

export default function () {
  if (!authenticated) {
    const login = http.post(
      `${BASE_URL}/login`,
      {
        username: __ENV.TEST_USERNAME,
        password: __ENV.TEST_PASSWORD
      },
      { tags: { operation: 'login' } }
    );

    const loginOk = check(login, {
      'login accepted': (r) => r.status === 200 || r.status === 302
    });

    if (!loginOk) {
      return;
    }
    authenticated = true;
  }

  const read = http.get(`${BASE_URL}/api/session/profile`, {
    tags: { operation: 'read' }
  });
  check(read, { 'profile readable': (r) => r.status === 200 });

  const write = http.post(
    `${BASE_URL}/api/session/preferences`,
    JSON.stringify({ theme: 'dark', locale: 'en' }),
    {
      headers: { 'Content-Type': 'application/json' },
      tags: { operation: 'write' }
    }
  );
  check(write, { 'preferences saved': (r) => r.status === 200 || r.status === 204 });

  sleep(1);
}
```

The p95 thresholds in the example are illustrative values, not universal SLAs for Spring Session. Pick thresholds from product requirements and current baselines.

For Spring Security form login with CSRF, the script needs to GET the login page and extract the CSRF token and associated cookies before POSTing credentials. Test endpoints must not bypass the authentication path if the goal is measuring production login. Use a dedicated pool of test accounts; do not have hundreds of VUs update the same account or same session. Never place real credentials in source code; pass them via managed secrets/env vars and mask them from logs.

Here the `authenticated` variable holds state for the VU's lifetime. This sample script does not automatically re-authenticate after session expiration; add re-login logic if the workload needs to simulate that behavior or run a dedicated expiration scenario.

## 9. Benchmarking login workloads separately

Logins have a different profile from session-reading requests. A login may include:

- Reading and verifying credentials.
- Password hashing/verification.
- Calling a user store or identity provider.
- Session fixation protection and rotating session ID.
- Creating a session, writing `SecurityContext`, and issuing a cookie.
- Redirecting or returning the post-auth response.

Create a separate scenario stepping up login rate incrementally. Use independent test accounts to avoid lockouts and contention on a single user record. Measure login success rate, p50/p95/p99, application CPU, user-store latency, and created session counts.

Never benchmark password hashing with weak passwords or a weaker encoder than production and use the results to project production capacity. Keep the algorithm and cost factor matching production config, using synthetic credentials only.

## 10. Benchmarking read and write workloads

### Reads

To measure the read path:

1. Pre-create a sufficiently large set of sessions and distribute cookies across VUs.
2. Each VU uses its own cookie to call endpoints needing the session.
3. Keep session hit/miss ratios close to reality.
4. Record session payload size and attribute count.
5. Measure repository lookup, deserialization, and any metadata writes caused by last access.

Do not measure just a single session, because hot caches and contention on one key produce overly optimistic or unrepresentative results.

### Writes

Measure update patterns separately:

- Changing one small attribute.
- Changing multiple attributes.
- Updating a large attribute.
- Removing an attribute.
- Creating a new session and saving it the first time.

With Spring Session, save/flush configuration affects backend operation counts and write timing. Record `SaveMode`/`FlushMode` when supported by the repository and compare across isolated runs. Do not change multiple settings at once, or you will not know which factor caused the difference.

## 11. Measuring expiration and cleanup

Expiration needs at least two distinct measurements:

1. **Expiration correctness:** is a session idle past timeout rejected when the next request arrives?
2. **Physical cleanup:** how fast is expired data removed from Redis/JDBC, and how does cleanup cost affect active workloads?

With Redis, observe repository TTL/expiration and event/cleanup behavior. Redis uses both lazy and active expiration; the exact moment a key is physically deleted does not necessarily match the idle timeout deadline.

With JDBC, measure `cleanupCron`, rows deleted, query durations, lock waits, and connection pool impact. Cleanup normally runs on a schedule; sessions must be treated as logically expired even before physical rows are deleted.

Expiration test scenario:

- Use a short timeout in a dedicated test environment, such as 30 seconds.
- Log in and save the session.
- Send no requests refreshing last-access during the wait window.
- Wait past the idle timeout with a safety margin.
- Send a protected request and confirm the session is no longer accepted.
- Observe physical cleanup timing separately without requiring deletion at the exact timeout millisecond.

Do not use tiny timeouts inside composite benchmarks if doing so alters the workload in ways unlike production. Expiry scenarios should be isolated or driven at a predefined expiration rate.

## 12. Measuring the impact of a mass expiration wave

A system can accumulate many sessions created within a short window, such as after a marketing campaign or traffic spike. When they time out together, the backend can experience a wave of expirations/cleanup.

Experiment design:

1. Create a cohort of sessions with controlled creation times and timeouts.
2. Keep a second cohort of active sessions running as background load.
3. Let the first cohort expire within a narrow window.
4. Measure cleanup throughput, expired keys/rows, event delay, and backend resources.
5. Simultaneously measure p95/p99 read/write latency on the still-active cohort.
6. Repeat with varying session counts and expiration time spreads.

The goal is catching expiration storms, oversized cleanup queries, lock contention, or Redis CPU spikes. Do not measure only total time to delete all sessions; measure the impact on still-active users.

## 13. Warm-up, ramp-up, and steady-state duration

A benchmark run should be divided into phases:

| Phase | Goal | Action |
|---|---|---|
| Baseline | Know the idle system | Record CPU, memory, pools, Redis/DB metrics with no load |
| Warm-up | Load classes, JIT, connection pools, and needed caches | Run low load; exclude this phase from primary results |
| Ramp-up | Increase load from low to target | Step up VUs or arrival rate incrementally |
| Steady state | Measure under sustained load | Hold load long enough to expose GC, pool, cleanup, and queue behavior |
| Stress | Find limits and failure modes | Push past target load in a controlled manner |
| Recovery | Evaluate system after load drops | Drop load to low/0 and measure backlog, pool, and CPU recovery time |

Do not run for 30 seconds and draw conclusions. Some problems appear only as session population grows, Redis memory approaches `maxmemory`, connection pools stay occupied, or cron cleanup fires.

Run each configuration multiple times with identical data and conditions. Report the median across runs along with variance; if results fluctuate widely, find out why before comparing configurations.

## 14. Metrics to collect

### 14.1. From the load generator

- Throughput: requests/second and iterations/second.
- Latency: p50, p90, p95, p99, and max.
- Error rates: HTTP statuses, timeouts, connection errors, and check failures.
- Actual VU/arrival rate versus target.
- Data sent/received and DNS/TLS/connect times if supported by the tool.

Never look solely at average latency. A system with a low average yet high p99 still delivers a poor experience when many requests wait on the backend.

### 14.2. From the application

- CPU, heap, non-heap, garbage collection, and allocation rate.
- Thread counts, request queues, and connection pools.
- Authentication/password hashing duration.
- Session repository lookup/save/delete latency and error counts.
- Serialization/deserialization duration and payload bytes.
- Active/created/expired session counts if reliable metrics exist.
- Request latency by endpoint and operation tag.

### 14.3. From Redis

- `used_memory`, `maxmemory`, fragmentation, and `evicted_keys`.
- `expired_keys`, command rate, CPU, and network throughput.
- Client connections, blocked clients, and latency distribution.
- Replication lag/failover events if replicas exist.
- Slow log or latency monitor appropriate for the environment.

### 14.4. From the JDBC database

- Query latency, transaction rate, and rows affected.
- Connection pool active/idle/pending and acquisition time.
- Lock waits, deadlocks, rollbacks, and transaction log pressure.
- CPU, I/O, buffer/cache hits, and table/index sizes.
- Execution plans for lookup/cleanup queries.

Synchronize timestamps across the load generator, application, and backend to correlate spikes in time. Never write session IDs, cookies, or sensitive payloads into logs/metrics.

## 15. Measuring latency per operation

Do not lump login, read, write, and expiry into one histogram. Attach a tag or separate metric to each operation:

| Operation | Start/end boundaries to measure |
|---|---|
| Login | From sending credentials to authentication response completion |
| Session read | From request entry to repository session restoration; optionally measure backend lookup separately |
| Session write | From update start to repository save confirmation |
| Expiration detection | From post-idle-timeout request to rejected-session response |
| Physical cleanup | Duration of one cleanup cycle and sessions deleted |
| Logout | From logout request to repository invalidation confirmation and response completion |

End-to-end latency and repository-only latency are not the same. For instance, login may be slow due to the password encoder, user database, or external identity provider. Use tracing or instrumentation to isolate spans, while avoiding adding heavy instrumentation exclusively in one benchmark configuration.

## 16. Comparing Redis and JDBC fairly

When comparing Redis against JDBC, keep identical:

- Application build and session attributes.
- Active session count and request count.
- Cookie, timeout, and serializer/converter semantics.
- Application instance count and CPU/memory limits.
- Network topology and distance to the backend as closely as possible.
- Explicitly documented persistence/replication/HA requirements.
- Load generator and warm-up/steady-state durations.

Never compare single-node Redis without persistence against an HA JDBC cluster and look only at latency. Those two setups offer different durability guarantees and costs. Reports must separate raw performance from the durability/availability guarantees provided.

JDBC typically exhibits transaction and index/query behavior; Redis exhibits command latency and memory/eviction behavior. Internal metrics differ, yet user-facing criteria such as throughput, p95/p99, error rates, and session survival across failures remain comparable.

## 17. Configuration factors to vary deliberately

Change only one factor group per run:

- Session payload size and attribute count.
- Active session count and new session creation rate.
- Read/write/login/logout ratios.
- Idle timeout and session expiration rate.
- Redis serializer or JDBC conversion strategy.
- Spring Session `FlushMode`/`SaveMode` where supported by the repository.
- Redis `maxmemory`/eviction policy or JDBC indexes/cleanup schedule.
- Application instance count.
- Redis connection/client pool or JDBC connection pool.
- Compression/encryption if enabled in production.

Record exact configurations and versions. Never change serializer, pool size, and node count simultaneously and credit all improvement to one change.

## 18. Identifying bottlenecks from results

| Symptom | Possible bottleneck | Verification step |
|---|---|---|
| App CPU high, Redis/DB idle | Password hashing, serialization, GC, or business logic | Profile CPU, allocations, and separate login/session spans |
| Redis CPU/latency high | Command rate, large payloads, network, or shared Redis workload | Inspect command stats, slow log, payload bytes, and network |
| JDBC pool pending rises | Small pool, slow queries, or insufficient DB connections | Check acquisition time, query plans, and DB max connections |
| p99 rises while p50 is steady | Queueing, lock waits, GC pauses, or backend tail latency | Cross-reference traces, GC logs, DB locks, and Redis latency |
| Login much slower than reads | Password hashing or identity provider | Measure authentication separately while keeping production cost factor |
| Read path still generates many writes | Last-access updates, flush mode, or save policy | Inspect repository operations and SQL/Redis command traces |
| Expiry slows active requests | Cleanup/expiration storm, locks, or CPU contention | Isolate expiry cohort and measure cleanup impact |
| Throughput stops scaling when adding nodes | Backend store saturated or load generator capped | Compare app CPU, backend capacity, and generator utilization |
| Session misses spike under high load | Backend timeouts, evictions, serialization errors, or cookie issues | Separate lookup misses from backend errors and deserialization failures |

Never raise pool size mechanically. A larger pool can overload the database as total connections across all instances climb. Similarly, adding application nodes can increase pressure on Redis/JDBC instead of improving throughput.

## 19. Producing repeatable benchmark reports

Every report should record:

| Section | Information to record |
|---|---|
| Build | Commit/build ID, JDK, Spring Boot, Spring Session, Spring Security |
| Topology | App node count, load balancer, Redis/JDBC topology, network placement |
| Session | Active sessions, payload size distribution, attributes, idle timeout |
| Workload | Read/write/login/logout/expiry ratios, think time, VUs or arrival rate |
| Test phases | Warm-up, ramp-up, steady-state, stress, recovery durations |
| Results | Throughput, p50/p95/p99, error rates, resource utilization |
| Backend | Redis memory/evictions/latency or JDBC pool/query/lock metrics |
| SLA | Acceptance thresholds and pass/fail per operation |
| Notes | Anomalies, background load, environment changes, measurement caveats |

Example results table (illustrative synthetic figures, not an actual Spring Session benchmark):

| Configuration | Read p95 | Write p95 | Login p95 | Errors | Conclusion |
|---|---:|---:|---:|---:|---|
| A: 2 app nodes, small Redis | 35 ms | 62 ms | 240 ms | 0.1% | Meets baseline load |
| B: 2 app nodes, scaled Redis capacity | 31 ms | 48 ms | 235 ms | 0.05% | Writes improve; login largely unchanged |
| C: 4 app nodes, Redis unchanged | 54 ms | 91 ms | 260 ms | 1.8% | Backend becomes the bottleneck |

Never treat these illustrative numbers as performance guarantees. Real reports must attach scripts, synthetic test data generators, configs, timestamps, and raw outputs so others can reproduce the run.

## 20. End-to-end benchmarking workflow

1. Define SLAs, measurement questions, and a representative workload.
2. Generate synthetic user/session data matching production sizes.
3. Pin build, topology, serializer, timeouts, and backend configuration.
4. Verify the load generator has sufficient capacity and separate cookie jars per VU.
5. Run an idle baseline and warm-up.
6. Measure read, write, login, and expiry independently.
7. Run the composite workload at defined ratios.
8. Step up load incrementally and hold steady state long enough.
9. Collect metrics from generator, application, and Redis/JDBC simultaneously.
10. Run controlled stress/recovery to find limits and recovery times.
11. Repeat runs to verify result stability.
12. Vary one configuration variable at a time and archive repeatable reports.

## 21. Mistakes that invalidate benchmarks

- Sharing one session ID across all VUs, creating artificial contention unlike real users.
- Measuring only GET requests and calling it read-only even when the repository updates last access.
- Using an in-memory repository to project production Redis/JDBC capacity.
- Skipping password hashing or using a weaker encoder than production in login tests.
- Measuring only average latency while ignoring p95/p99 and error rates.
- Running too briefly, without warm-up, or without waiting for cleanup/expiration cycles.
- Letting the load generator hit CPU/network saturation unnoticed.
- Comparing backends with differing topology, persistence, or HA without stating it explicitly.
- Using session payloads far smaller or larger than production.
- Ignoring session expiry and cleanup so benchmarks miss long-term churn.
- Changing multiple configuration settings simultaneously, making attribution impossible.
- Using real user data or cookies in tests.

## 22. Key principles to remember

- Measure reads, writes, logins, logouts, and expirations individually before combining them into a composite workload.
- Session-reading requests may still write metadata due to `lastAccessedTime` updates; measure actual backend operations.
- Every virtual user must have its own session/cookie and synthetic payloads close to production.
- Measure at the repository level to isolate storage and end-to-end to see filters, security, cookies, and application overhead.
- Logins must retain production-equivalent password encoders and authentication paths; separate password hashing cost from session saves during analysis.
- Test both expiration correctness and physical cleanup; do not require cleanup to happen at the exact TTL millisecond.
- Choose closed vs. open workloads based on the measurement question; verify actual achieved request rate.
- Collect p50/p95/p99, throughput, error rates, CPU/GC, pools, Redis/JDBC metrics, and payload sizes.
- Hold environment, data, and topology constant; run warm-up, ramp-up, steady-state, stress, and recovery phases.
- Vary one variable at a time, repeat runs, and archive scripts/configs/raw outputs.
- Never extrapolate multi-node Redis/JDBC production capacity from a single-node or in-memory benchmark.
