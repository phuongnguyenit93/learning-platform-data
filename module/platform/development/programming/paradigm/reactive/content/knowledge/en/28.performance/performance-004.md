# Bottlenecks in Execution Threads, Connections, CPU, and Dependencies

A reactive application can use fewer threads than a synchronous application and still become slow when a critical resource saturates. Requests can wait for an idle event loop, wait for a worker thread, wait for a connection in a pool, wait for CPU processing, or wait for a dependent service to respond. Looking only at controller timing or adding threads as soon as latency climbs can mask symptoms without finding the root cause.

Diagnosing bottlenecks requires tracing the entire path of a request, from receipt to returning the response. Combine latency and throughput with active request counts, queue depth, threads/schedulers, connection pools, CPU, GC, and per-dependency metrics. The goal is to pinpoint the first resource unable to keep pace with incoming work, modify that exact layer, and measure again.

## 1. Identifying symptoms before choosing tools

Different bottlenecks can produce identical outward symptoms: rising p95/p99, request timeouts, or throughput plateauing even as offered load climbs. The table below guides initial investigation:

| Symptom | Primary suspects | Evidence to look for |
| --- | --- | --- |
| Many routes slow simultaneously | CPU, event loop, or shared infrastructure | CPU/throttling, event-loop lag, GC pauses |
| Specific requests slow right at dependency calls | External service, HTTP connection pool, or timeouts | Dependency spans, pending acquire, client latency/errors |
| Thread count spikes, many tasks queued | Blocking calls or excessive concurrency | Thread dumps, scheduler queues, blocked/waiting stacks |
| Requests wait long before queries start | Connection pool or client-side queueing | Pending acquire, acquire latency, pool active/idle |
| Low CPU, yet latency and in-flight rise | Slow I/O, exhausted pool, or waiting queues | Dependency latency, pending connections, lock waits |
| High CPU, flat throughput, rising p99 | CPU saturation, GC, or serialization | CPU profiles, allocations, GC pauses, flame graphs |
| Slow only after running for a long time | Leaks, accumulating queues, unreturned connections | Heap trends, connection usage, pending tasks, soak metrics |

These are initial hypotheses, not conclusions. Low CPU does not prove an application is healthy; high CPU does not automatically prove Java code is the culprit because containers may be throttled or other processes may be competing for CPU.

## 2. Tracing the path of a request

Before reading individual metrics, map out the stages a request traverses. A typical request might cross a gateway, WebFlux handler, service, scheduler, HTTP client, database, and another external service.

    Client
      |
      v
    Gateway / ingress
      |
      v
    WebFlux event loop
      |
      v
    Application pipeline
      |                 \
      v                  v
    R2DBC pool         HTTP client pool
      |                  |
      v                  v
    Database          Dependent service
      \                  /
       \                /
        v              v
         Response composition
                  |
                  v
                Client

Measure latency at each boundary to separate internal processing time from time waiting for resources. Distributed tracing shows stages within a single trace; aggregated metrics reveal trends across many requests. Without tracing, correlation IDs paired with start/end timestamps at adapters can still help isolate delays, though you should avoid heavy synchronous logging on the hot path.

Distinguish at least three time intervals:

- Queue/acquire time: time spent waiting for a thread, connection, or concurrency slot.
- Service time: time the resource spends actually doing the work.
- End-to-end latency: total time the caller waits for the entire request to complete.

A query taking 30 ms after waiting 700 ms for a connection is a different bottleneck from a query taking 700 ms once it holds a connection.

## 3. Distinguishing event-loop starvation from CPU saturation

WebFlux typically runs I/O on a relatively small number of event-loop threads. The event loop needs callbacks to finish quickly so it can keep serving other connections. If a callback runs synchronous JDBC, blocking HTTP calls, waits on a lock, or calls block(), that thread is held. A blocked event loop can slow down many unrelated requests at once.

Unsuitable example:

    @GetMapping("/{id}")
    Mono<Customer> find(@PathVariable String id) {
        Customer customer = jdbcRepository.findById(id); // Blocking on the event loop.
        return Mono.just(customer);
    }

If JDBC cannot yet be replaced with a reactive driver, isolate the blocking call:

    Mono<Customer> findBlocking(String id) {
        return Mono.fromCallable(() -> jdbcRepository.findById(id))
            .subscribeOn(Schedulers.boundedElastic());
    }

    @GetMapping("/{id}")
    Mono<Customer> find(@PathVariable String id) {
        return customerService.findBlocking(id);
    }

boundedElastic is meant for bounded blocking work. It does not make JDBC non-blocking; it simply moves the wait time onto a worker thread so the event loop is not held. Limit concurrency and monitor scheduler queues/threads, because pushing too many blocking tasks into boundedElastic still creates backlogs.

CPU-bound work behaves differently. If callbacks perform heavy encryption, math, compression, or data transformations, offloading to boundedElastic is not the default solution. You can use the parallel scheduler or a dedicated bounded scheduler to isolate CPU work, yet total CPU capacity does not increase. When CPU is already saturated, adding threads usually increases context switching and cache contention.

## 4. Reading thread dumps and scheduler metrics

When latency rises, capture thread dumps during the incident window and inspect the stacks of key threads. Look for indicators:

- Event-loop threads inside JDBC drivers, synchronous socket reads, Thread.sleep, monitor entry, or blocking calls.
- Multiple workers waiting on the same lock or shared resource.
- boundedElastic showing many long-busy workers, growing queues, or rejected tasks.
- parallel workers executing long-running CPU loops instead of yielding control quickly.
- Thread counts rising steadily over time, suggesting thread leaks or undisposed schedulers.

Thread names depend on Reactor Netty and scheduler configuration. Do not search only for a fixed string; read stack traces and match against the scheduler type in use. A thread in WAITING state is not automatically a bug: idle pool workers normally wait for tasks. Examine thread counts, stacks, lifetimes, and correlation with latency.

Useful metrics include active workers, queued tasks, rejected tasks, task wait time before start, and execution time. If your Reactor/Spring version does not export scheduler metrics out of the box as needed, instrument schedulers with an appropriate Micrometer mechanism or add metrics at submit/execute boundaries. Avoid attaching high-cardinality tags like request IDs to metrics.

A test run with BlockHound can catch certain blocking calls on threads marked non-blocking in test environments. BlockHound is helpful for catching bugs early, though it does not replace profiling and does not detect all resource waits or blocking outside supported integrations.

## 5. Distinguishing CPU saturation, GC, and CPU throttling

CPU saturation typically shows as sustained high CPU usage, plateauing throughput, and rising latency as offered load keeps increasing. However, distinguish among:

- High process CPU: the application is consuming heavy CPU; locate CPU-heavy methods with a profiler.
- Container CPU throttling: the container hits its CPU quota even though overall host CPU charts may not look high.
- GC pressure: high allocation rates or insufficient heap headroom cause frequent GC runs, long pauses, or substantial CPU spent collecting.
- CPU contention: other processes on the same node reduce the CPU the application actually receives.

Common CPU consumers in reactive apps include JSON encoding/decoding, mapping large objects, complex validation, compression, TLS, regexes, payload logging, serialization, and repeated computations inside map/filter.

Use Java Flight Recorder (JFR) or async-profiler to capture CPU profiles while reproducing load. Flame graphs reveal which stacks dominate CPU; allocation profiles locate excessive object creation. If GC pauses climb, compare allocation rates, heap occupancy, GC counts, and pause durations. Never draw conclusions from a single brief CPU snapshot.

Example of separating heavy CPU transformation cleanly from I/O:

    Mono<Report> report = source
        .publishOn(Schedulers.parallel())
        .map(this::computeExpensiveReport);

This shifts work downstream of publishOn to a scheduler suited for CPU tasks. It does not magically make the computation run faster. Add a scheduler boundary only after profiling confirms CPU work is tying up the event loop or mixing incompatible workload types. Each boundary also introduces its own scheduling and queueing overhead.

## 6. Diagnosing database connection pools

A request may subscribe successfully and reach the repository yet still wait a long time before the database receives a query because it cannot acquire a connection. For R2DBC Pool, monitor metrics corresponding to:

- Acquired/allocated: connections currently allocated or in use.
- Idle: connections ready for use.
- Pending acquire: requests currently waiting for a connection.
- Acquire duration: time from request to obtaining a connection.
- Acquire timeout or pending limit exceeded: failures to obtain a connection within limits.
- Connection creation/validation: time to open or validate connections.

Exact metric names depend on the pool version and Micrometer configuration. Use the metrics actually exported by your application rather than assuming fixed names.

If active connections stay near max size, idle stays near 0, and pending acquire climbs, the pool may be the choke point. Yet increasing max size is not always right: databases have connection limits, queries might hold connections too long, or transactions might stay open across network calls. Inspect query duration, lock waits, transaction duration, and the database's ability to handle extra connections before enlarging the pool.

Common causes of prolonged connection holds:

- Slow queries or missing indexes.
- Transactions spanning too many steps.
- Calling HTTP services or awaiting events while a transaction remains open.
- Cursors/result streams not properly consumed or closed.
- Publishers never completing and retaining subscriptions/resources.
- Cancelled sources where driver/adapter cleanup fails to release connections promptly.

With streaming queries, a connection may be held for the entire duration downstream consumes data. This can be intentional; bound lifetimes, row counts, and consumer pace. Do not call collectList on large results merely for convenience if keeping everything in memory is unnecessary.

## 7. Diagnosing HTTP connection pools and WebClient

Reactor Netty-based WebClient typically uses a connection pool. When the pool hits its limit, new requests wait in pending acquire before being sent. Measuring only overall response time makes it easy to mistake connection wait time for target service latency.

Watch these signals:

| Signal | Interpretation |
| --- | --- |
| Active connections near max | Pool is using nearly all allowed connections |
| Pending acquire rising | Requests are waiting for a connection |
| Acquire timeouts rising | Unable to obtain a connection within the deadline |
| Remote response time rising, acquire time flat | Dependency may be slowing down |
| Acquire time rising, remote time flat | Pool size, connection lifecycle, or concurrency may be the issue |
| High connection churn | Connections closing/recreating often, possibly due to idle/lifetime/TLS |

Pool settings must align with target service capacity and file descriptor/network limits. Raising max connections can reduce pending acquire but pushes overload onto the dependency. Check keep-alive, connection lifetime, idle timeouts, DNS, TLS handshakes, and concurrent request counts before changing settings.

For services with low connection limits, use dedicated pools or bulkheads so one dependency cannot starve another of connections. Set pending acquire and response timeouts within the request's latency budget.

## 8. Identifying which dependency slows down requests

A request can invoke multiple dependencies sequentially or in parallel. If dependency A experiences rising p99, requests waiting on A retain in-flight state and can hold connections, scheduler slots, or concurrency slots inside the application.

Distributed tracing should create separate spans per dependency call. Compare:

- Wait time before sending the request.
- Send/receive duration in the HTTP client.
- Processing time inside the dependency when linked traces are available.
- Status codes, timeouts, connection resets, and retries.
- Request/response sizes if they affect serialization or network transfer.

If an application span shows 900 ms in the service while internal steps take only 50 ms, look for the missing wait: pool acquire, network, retry delays, or the dependency itself. If the dependency server reports 30 ms of processing while the client sees 700 ms, the wait may lie in the gateway, network, connection setup, or queues in front of the server.

Measure each dependency individually by route and operation. Never lump all external calls into a single metric because one slow service can be masked by several fast ones.

## 9. Fan-out, retries, and load amplification

A single incoming request can trigger multiple downstream calls. If each request calls 5 services, 200 requests/second can generate roughly 1,000 downstream calls/second before counting retries. When a dependency fails, retries can amplify load at the exact moment the dependency is weakest.

Example:

    Mono<OrderView> view = Mono.zip(
        customerClient.find(customerId),
        paymentClient.status(orderId),
        inventoryClient.check(orderId),
        shippingClient.estimate(orderId)
    ).map(this::toView);

Independent branches can be subscribed to concurrently. However, zip's completion time depends on the slowest branch; one failing branch can fail the entire group. As fan-out grows, the probability of at least one branch hitting high tail latency increases too.

To protect the system:

- Set per-dependency timeouts and an overall request deadline.
- Bound flatMap concurrency to match dependency capacity.
- Use bulkheads to cap concurrent requests to a dependency.
- Bound retries with backoff and jitter; retry only recoverable errors.
- Avoid retrying non-idempotent writes without an idempotency key.
- Use circuit breakers to stop sending requests when a dependency fails persistently.
- Provide semantically valid fallbacks if business logic permits partial data.

Do not place broad retries around a zip group if doing so re-invokes branches that already succeeded. Keep retries close to the recoverable dependency to minimize duplicate fan-out.

## 10. Distinguishing queueing from processing time

When arrival rate exceeds completion rate, requests accumulate in one or more queues. Queues can sit at the gateway, event loop, scheduler, flatMap, HTTP pool, database pool, or the dependent service itself. Continuously rising queue depth indicates the system is not in steady state at that load level.

Little's Law describes the steady-state relationship:

    L = λ × W

Here L is the average number of work items in the system, λ is the average throughput, and W is the average residence time. If throughput stops rising while in-flight requests grow, latency generally climbs accordingly. The formula uses steady-state averages; do not plug in p99 to calculate exact request counts.

Measure queues at every layer, not just running request counts in the controller. If pool pending acquire climbs while scheduler queues stay low, the pool is the clearer suspect. If event-loop lag climbs and callbacks are delayed, check blocking or CPU. If client queues remain stable while remote spans grow, the dependency may be the bottleneck.

## 11. Correlating layers with metrics and tracing

A minimal metric set per service should include:

| Group | Metrics |
| --- | --- |
| Request | Rate, success/error/timeout/cancel, p50/p95/p99 |
| Concurrency | In-flight requests, active inner publishers, bulkhead usage |
| Scheduler | Active workers, queued tasks, rejected tasks, execution delay |
| Database pool | Active, idle, pending acquire, acquire latency, timeouts |
| HTTP pool | Active, idle, pending acquire, acquire timeouts |
| Dependency | Per-service latency, status/errors, retry count, circuit state |
| JVM/container | CPU, throttling, heap, allocation, GC pauses, thread count |
| Queue/buffer | Queue depth, buffer size, dropped/overflow count |

Use OpenTelemetry or equivalent tracing to connect request spans across services and dependencies. Use Micrometer to emit time-series metrics. Traces answer where a specific request waited; metrics answer whether the issue is widespread and persistent.

Tag metrics with low-cardinality dimensions such as route template, operation, dependency name, and outcome. Avoid tagging with user IDs, order IDs, or dynamic URLs. For traces and logs, follow sensitive data policies; do not record tokens, secret payloads, or unnecessary personal data.

## 12. Example timing a dependency call

You can wrap a client with a timer if the API lets you separate connection acquisition from response time. If the client does not expose an explicit acquire boundary, combine pool metrics exported by the client with HTTP spans to cross-reference.

    Mono<PartnerResponse> callPartner(String id) {
        return Mono.defer(() -> {
            Timer.Sample sample = Timer.start(meterRegistry);
            return partnerClient.fetch(id)
                .doFinally(signal -> {
                    sample.stop(partnerResponseTimer);
                    recordOutcome(signal);
                });
        });
    }

This timer measures the entire duration of the partner call publisher, which can include acquisition, network, and decoding depending on where it is instrumented. Do not label this metric as remote processing time if it does not measure processing inside the target server. Name and scope metrics accurately so dashboards do not mislead.

If step-by-step timing is needed, instrument inside adapters that observe each step or use HTTP client tracing instrumentation. Do not start a timer around publisher assembly thinking it measures execution time; place the sample inside defer so each subscription gets its own measurement.

## 13. Investigation workflow from symptom to root cause

When an endpoint is slow, proceed in order:

1. Confirm scope: which routes, regions/instances, when, and since when p95/p99 and error rates rose.
2. Check load: whether offered RPS, successful RPS, in-flight, and queue depth climbed; verify the load generator has enough capacity.
3. Inspect traces of slow requests: which span consumes the most time; are there uninstrumented gaps?
4. Check threads/schedulers: event-loop lag, blocking stacks, active workers, queues, and task rejections.
5. Check CPU/JVM: process CPU, container throttling, allocations, GC, and CPU flame graphs.
6. Check connection pools: active/idle/pending, acquire duration, timeouts, and connection lifecycle.
7. Check database: query latency, execution plans, lock waits, transaction duration, and database CPU.
8. Check dependencies: per-service p95/p99, errors, retries, timeouts, circuit breakers, and network.
9. Identify the earliest bottleneck in time and evidence, not merely whichever component shows the highest metric.
10. Change one factor with a clear hypothesis, rerun the exact same workload, and compare throughput, latency, errors, and resources.

Changing one variable at a time against a steady workload confirms whether improvement came from the expected cause or natural noise.

## 14. Example: low CPU yet slow requests

Suppose an API's p95 jumps from 120 ms to 1.4 seconds, CPU is only 25%, and database query duration is about 40 ms. Thread dumps show no blocked event loops. R2DBC metrics show active connections equal to max size, idle at 0, and pending acquire climbing.

A reasonable hypothesis is that requests wait for connections before queries begin. Next inspect transaction duration and queries/locks: if connections are held while the service calls external HTTP APIs, narrowing transaction boundaries can free the pool without enlarging max size. If queries actually run slowly, optimizing indexes/plans or reducing read volume is more effective than adding connections.

This example shows low CPU does not rule out a bottleneck. The contended resource may be connections rather than CPU.

## 15. Example: high CPU and flat throughput

Suppose offered load rises from 300 to 500 RPS, yet successful throughput inches only from 280 to 290 RPS; p99 spikes, container CPU hits quota, and GC pauses increase. CPU profiles show JSON serialization and mapping dominate execution time.

Enlarging boundedElastic or connection pools will not fix the root cause. Examine payload sizes, serialization frequency, object allocations, codec settings, and whether fewer fields can be transmitted. If the container is being throttled, revisit CPU quotas and allocation after optimizing code. Rerun the same workload to verify CPU/request drops and tail latency improves.

## 16. Example: one slow dependency stalls the whole request

Suppose a request calls customer, payment, and shipping via zip. Customer and payment finish in 50 ms, while shipping takes 1.2 seconds. Because zip waits for all branches, the response also takes roughly 1.2 seconds plus overhead. If many concurrent requests await shipping, in-flight state climbs and the HTTP client connection pool can fill up.

Measure shipping's dedicated span, pool acquire latency, and errors/timeouts. Then apply an appropriate timeout, bound concurrency to shipping, and apply a fallback only if business rules permit. A circuit breaker can stop sending load to a failing dependency. Never return a fake success fallback if shipping data is mandatory for business correctness.

## 17. Mitigations by bottleneck type

| Confirmed bottleneck | Mitigations to try | What to re-measure |
| --- | --- | --- |
| Blocking on event loop | Replace with reactive API or isolate blocking in boundedElastic | Event-loop lag, scheduler queues, latency |
| CPU-bound callbacks | Profile and optimize algorithms/serialization; separate CPU scheduler when appropriate | CPU/request, throughput, p99 |
| High DB pool pending | Shorten transactions, optimize queries, fix leaks; consider pool size after DB assessment | Acquire latency, pending, queries/locks |
| High HTTP pool pending | Limit concurrency, tune connection lifecycle, isolate pools per dependency | Acquire time, remote time, active/pending |
| Slow dependency | Timeouts, bulkheads, circuit breakers, controlled retries, valid fallbacks | Dependency p95/p99, errors, retries, queues |
| Continuously growing queues | Reduce arrivals/concurrency, backpressure/buffer policies, add capacity at the right layer | Queue depth, dropped work, throughput |
| High GC/allocation | Reduce allocations, payloads, buffers, and intermediate objects | Allocation rate, GC pauses, heap trend |

Do not apply all mitigations simultaneously. Every change needs a hypothesis, expected metrics, and rollback criteria. For example, increasing pool size only makes sense if the database can accept more connections and pending acquire is truly the bottleneck; if the database is already saturated, enlarging the pool can make queries even slower.

## 18. Actions likely to make things worse

- Adding threads when CPU is already saturated: increases context switching and CPU contention.
- Enlarging connection pools without checking database limits: shifts the queue into the database and increases contention.
- Unbounded or synchronized retries: amplifies load right as a dependency weakens.
- Using unbounded buffers: turns overload into heap growth and GC pressure.
- Moving everything onto boundedElastic: hides blocking and creates a large, hard-to-control queue.
- Setting timeouts too short: triggers false failures and needless retries; setting them too long ties up resources.
- Aggregating all dependency metrics together: hides the slowest service.
- Watching only average latency: misses the tail latency users actually feel.
- Optimizing code before profiling: risks tuning something that is not the bottleneck.
- Measuring while the load generator is overloaded: draws false conclusions about server capacity.

## 19. Checklist for concluding a bottleneck

Before reporting a root cause, verify you can answer:

- At which stage is the request slow, and which metrics prove it?
- Is the time spent in queue/acquire, service time, or network/dependency wait?
- Is the event loop blocked or does a scheduler have a backlog?
- Is CPU genuinely busy, throttled, or waiting on I/O?
- Does the connection pool show pending acquire; do the database/HTTP clients still have headroom?
- Which dependency shows simultaneously rising latency/errors/retries?
- Has throughput plateaued while in-flight/queues keep climbing?
- Was the change verified under the same workload, and did it improve p95/p99 and error rates?

## 20. Applying this to operating Reactor applications

A reactive application does not eliminate resource limits; it makes clearer how work is coordinated via subscriptions, schedulers, and demand. Event loops can be blocked, boundedElastic queues can fill, CPU can saturate, connection pools can run out of slots, and dependent services can become the slowest link. Consequently, diagnosis must follow the request and correlate layers rather than blaming everything on thread counts.

Use tracing to find where waits occur, metrics to spot trends, thread dumps/profilers to inspect execution, pool metrics to observe acquire times, and dependency metrics to measure external segments. Once a bottleneck is confirmed, adjust the exact resource or execution boundary involved, then re-run an equivalent workload. Evidence-based tuning keeps throughput steady, bounds tail latency, and avoids shifting overload from one tier to another in the Java reactive ecosystem.
