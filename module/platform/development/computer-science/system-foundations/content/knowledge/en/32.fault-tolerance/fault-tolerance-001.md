# Distinguishing Program Errors, Component Faults, and Observable Service Failures

## 1. Why distinguish these failure layers?

When a service returns an error or responds slowly, the first question is usually: "Where is the system breaking?" The answer does not always lie at the exact place where the user sees the problem. An API may return HTTP 503 because the database is unresponsive; the database may be slow because the disk is overloaded; the disk may be overloaded because a change in the program increased the number of writes. The symptom appears at the API, but the cause may lie deeper in the dependency chain.

In **Computer Science System Foundations**, learners need to view a system as a collection of programs, processes, threads, operating systems, hardware, networks, and dependent services. Distinguishing the following three layers helps describe problems more accurately:

- **Program error:** incorrect behavior or incorrect state arising from source code, algorithms, configuration, or how the program uses resources.
- **Component fault/error:** a system component fails to provide the behavior expected by another component, such as CPU, RAM, disk, process, network, database, or a dependent service.
- **Observable service failure:** the service fails to meet the promised requirements from the perspective of the caller or user, such as being unreachable, returning wrong data, or responding too slowly.

The three layers are causally related but not synonymous. A program error may not yet produce an observable failure if that code branch has not executed. A component may experience an incident, yet the service keeps operating if there is redundancy or a controlled degradation mechanism. Conversely, a service may fail due to multiple components encountering issues simultaneously.

## 2. Distinguishing fault, error, and failure

In reliability literature, the three English terms *fault*, *error*, and *failure* usually describe three different links in a chain. Translations and usage may vary across documents, so it is important to clarify whether we are referring to the cause, the internal state, or the external outcome.

- **Fault:** the underlying cause capable of making the system behave incorrectly. Examples: a miswritten boundary condition, a misconfiguration, a defective memory chip, or a loose network cable.
- **Error:** an internal system state that has deviated from the correct state because a fault was activated. Examples: a counter holding an unexpected negative value, corrupted data in memory, or a record that was only partially updated.
- **Failure:** a service or component exhibiting behavior that does not match the specification expected by its consumers. Examples: an API returning wrong results, rejecting valid requests, or failing to respond within the deadline.

The basic chain can be visualized as:

~~~mermaid
flowchart LR
    F["Fault<br/>Cause"] --> E["Error<br/>Incorrect state"]
    E --> P["Propagates across<br/>components"]
    P --> S["Failure<br/>Service exhibits incorrect behavior"]
~~~

Not every fault is activated; not every error propagates to the output; and not every component fault causes the service to fail. Buffer layers such as input validation, invariant checks, process isolation, data replication, and traffic rerouting can stop the causal chain from reaching users.

For example, a bug in a fee calculation function may produce a wrong intermediate value. If business validation at a later layer detects a negative value and rejects the transaction, the user might only see a safe rejection message. Without that check, the system could record an incorrect invoice and cause a data correctness failure.

## 3. Program errors

Program errors occur when the code or the way the program is built causes it to behave differently from requirements. They can be introduced during design, coding, compilation, deployment, or configuration changes.

### 3.1. Logic and algorithmic errors

The program runs normally from a technical standpoint but computes or decides incorrectly:

- Using a greater-than comparison operator instead of greater-than-or-equal, missing boundary cases.
- Sorting lexicographically as strings instead of numerically.
- Calculating the total before applying a discount, or rounding in the wrong order.
- Updating order status without checking the current status.
- Using milliseconds where the program expects seconds.

These errors are often hard to detect with simple checks because the program does not necessarily crash. It may return a success code along with incorrect data.

### 3.2. Data handling and interface errors

Errors can occur when a program misinterprets input data:

- Failing to check required fields or empty/null values.
- Failing to handle Unicode characters, time zones, or date formats.
- Decoding messages using the wrong protocol version.
- Truncating data during type conversion.
- Processing untrusted data without validation.

For example, a service that receives timestamps in UTC but misinterprets them as local time can return appointment schedules shifted by several hours. The server keeps running and connections succeed, yet the business outcome is wrong.

### 3.3. Concurrency errors

When multiple threads or processes access shared data, execution ordering can produce errors:

- **Race condition:** the outcome depends on the interleaving order of operations.
- **Data race:** multiple threads access the same memory location, with at least one write, without proper synchronization according to the language's memory model.
- **Deadlock:** threads wait for resources held by one another and thus cannot proceed.
- **Lost update:** an update from one thread is overwritten by an operation from another thread.

For example, two threads both read inventory count as 5, each subtracts 4, and writes back 1. Both requests may be confirmed even though the total quantity ordered is 8. This is an error in update coordination logic; it can become a data integrity error in the storage component and ultimately a business failure.

### 3.4. Resource and lifecycle errors

A program can also use resources improperly:

- Leaking memory or file descriptors.
- Failing to close connections when finished.
- Spawning too many threads or processes.
- Holding locks for too long.
- Leaving queue sizes unbounded.
- Retrying indefinitely when a dependent service has stopped operating.

These errors may not manifest immediately. A program with a memory leak can run fine for hours and then be terminated by the operating system when it exceeds the RAM limit. This is an example of a program error causing an incident at the process component level and leading to service disruption.

### 3.5. Configuration and deployment errors

A correct program can still behave incorrectly if configuration or the environment is unsuitable:

- Connecting to the wrong database.
- Using the wrong keys, certificates, or access permissions.
- Setting timeouts too short or too long.
- Declaring memory limits smaller than actual needs.
- Deploying a version incompatible with the schema or protocol.
- Missing environment variables or relying on unsafe default values.

When investigating, it is necessary to distinguish bugs in code from errors arising from deployment configuration. Both can make the application behave incorrectly, but the fixes and responsible teams may differ.

## 4. System component faults

A **component** is a part with relatively clear boundaries and responsibilities within a system. A component can be hardware, a process, a virtual machine, a container, a network service, a database, or an external service.

Component faults are often classified by how the component manifests:

| Fault type | Manifestation | Example |
|---|---|---|
| Crash / stop | Component stops running or stops responding | DB process stops, server reboots |
| Omission | Fails to send or receive required messages | Packet loss, worker fails to process task |
| Timing | Responds too early, too late, or exceeds deadline | DB query takes 10 seconds while API waits only 2 seconds |
| Response | Responds, but with invalid value or state | Service returns wrong error code or inconsistent data |
| Byzantine / arbitrary behavior | Component may emit inconsistent or arbitrary responses | A compromised node emits conflicting data |

Byzantine faults are typically discussed in distributed systems with special threat models; most conventional application systems focus on crash, omission, timing, and response faults.

### 4.1. Hardware and machine resources

- **CPU:** overload, high temperature, hardware defects, or CPU contention preventing tasks from running on time.
- **RAM:** out-of-memory conditions, bit errors, allocation pressure, or continuous OS page reclamation.
- **Storage:** full disk, high I/O latency, read/write errors, or device switching to read-only state.
- **Power and thermal:** power loss, overheating, or unstable power causing servers to shut down or reboot.

### 4.2. Operating system and runtime environment

The operating system manages processes, threads, virtual memory, files, sockets, and permissions. A process can be terminated by the OOM killer when the machine runs out of memory; a container can be throttled on CPU or RAM; a filesystem can run out of inodes even while byte capacity remains.

These events are manifestations at the component or environment layer. The deeper cause may be a program bug, a traffic spike, misconfigured limits, or hardware failure.

### 4.3. Network and dependent services

The network can cause packet loss, high latency, network partitions, or DNS resolution failures. A dependent service can stop, rate-limit, reject authentication, or change its protocol.

In distributed systems, sending a request does not mean the receiver has successfully processed it. If the connection drops after the request is processed but before the response reaches the sender, the caller cannot rely solely on timeout to know whether the operation completed. For operations with data side effects, it is necessary to design request identifier keys, idempotency, or status lookup mechanisms to avoid duplicate execution.

## 5. Observable service failures

From the user's perspective, what matters is whether the service fulfills its contract. A service can be considered failed when it violates one or more requirements regarding availability, response time, correctness, or data freshness.

Common manifestations:

- **Unavailability:** unable to establish a connection, no response received, or failure rate exceeds threshold.
- **High latency:** responses arrive past the deadline acceptable to the user or calling system.
- **Incorrect response:** returning wrong data, wrong state, or executing an operation multiple times.
- **Stale data:** returning a copy that does not reflect already-confirmed updates.
- **Degraded service:** one feature does not work, while the rest remains responsive.
- **Data loss or lost updates:** an operation was confirmed, yet its result no longer exists afterward, violating the service's durability commitment.

For example, an API returning HTTP 200 with the wrong account balance is still a correctness failure. An API returning HTTP 503 for a few seconds can be an availability failure. An API returning the right result after 30 seconds can be a latency failure if the contract requires a response within 2 seconds.

### 5.1. Service indicators

To evaluate failures from the user's perspective, Service Level Indicators (SLIs) must be defined:

| Indicator | Interpretation | Measurement example |
|---|---|---|
| Availability | Fraction of valid requests served successfully | Successful requests / total valid requests |
| Latency | Time to complete a request | p50, p95, p99 of response time |
| Error rate | Fraction of requests resulting in error as defined by the service | Errored requests / total requests |
| Correctness | Whether results satisfy business rules | Comparison against invariants, reconciliation checks |
| Freshness | Whether data is recent enough compared to the source of truth | Sync lag or replica age |
| Throughput | Amount of work processed per unit of time | Requests/second or tasks/minute |

Not every HTTP 4xx status code is a service error. For instance, a malformed request or an unauthorized user may be a valid outcome under the contract. Conversely, if the system returns 200 with wrong data, counting only success status codes will miss failures. Therefore, SLIs must reflect the actual semantics of requests.

### 5.2. Health checks and user experience

Internal health checks usually answer whether a process is running or able to accept work. They are useful for container orchestrators and monitoring systems, but they do not prove the entire service is functioning properly.

For example, an API may pass its health check because the process is still alive, while every search query times out due to an overloaded DB. Conversely, an auxiliary dependency such as an email-sending service may be temporarily unavailable while the profile-reading API works normally.

We should distinguish:

- **Liveness:** is the process still alive and able to keep running, or does it need to be restarted?
- **Readiness:** is the component ready to receive traffic or work?
- **Dependency health:** are critical dependent services responding?
- **User-facing SLI:** are users actually receiving correct results on time?

Health checks should be designed to drive appropriate actions. If every dependency error fails liveness, the system may restart healthy processes en masse, making the incident worse.

## 6. How can an error traverse multiple layers?

### 6.1. Example: database connection leak

1. A code branch opens a DB connection but forgets to return it to the connection pool.
2. The number of in-use connections grows until the pool is exhausted.
3. New requests must wait for a connection or time out.
4. The API returns 500/503 or responds too slowly.
5. Users cannot complete transactions.

| Layer | Observation |
|---|---|
| Program | Resource lifecycle error: failing to close/return connection |
| Component | Connection pool runs out of available connections |
| Service | Timeout rate increases, p95/p99 latency spikes, transactions fail |

Looking only at the API dashboard, the operations team may see 503 errors without yet knowing connections are leaking. Logs, pool metrics, and traces must be combined to locate the cause.

### 6.2. Example: slow storage

1. The storage device experiences high write latency or a growing I/O queue.
2. The DBMS waits longer to write data pages or logs.
3. Queries hold resources longer, and the connection queue grows.
4. The service calling the DB becomes slow and may time out.
5. Users see slow page loads or failed operations.

Here, a storage component fault may be the initial trigger. Both the DBMS and the API may be operating according to design yet still exhibit service failures due to a slow dependency.

### 6.3. Example: miscalculation in the program

1. A function applies the wrong currency rounding rule.
2. Internal calculation results deviate from the true value.
3. Wrong data is written to the DB because there are no additional business checks.
4. The API returns HTTP 200 with an incorrect invoice.
5. The user sees a protocol-level success that is wrong at the business level.

This case shows that checking availability and error rate via status codes is insufficient. The system also needs data correctness checks, reconciliation, and business invariants.

## 7. A faulty component does not necessarily cause a service failure

Systems can limit error propagation by establishing boundaries and recovery mechanisms:

- **Redundancy:** having multiple replicas or nodes capable of performing the same function. When one node fails, the system switches to another if data and state permit.
- **Failover:** shifting requests to a standby component. State, consistency, and failover duration must be controlled.
- **Timeout:** bounding wait time so a request does not hold resources indefinitely.
- **Bounded retry:** retrying transient errors with backoff and jitter; only retry when the operation is known to be safe to repeat or deduplication exists.
- **Circuit breaker:** temporarily stopping requests to a failing dependency to avoid overloading it further.
- **Bulkhead:** isolating separate resource limits for each workload group so an incident in one group does not exhaust resources of another.
- **Graceful degradation:** reducing non-essential functionality while preserving core functionality.
- **Queue and load shedding:** absorbing load within limits or rejecting excess work early to protect the rest of the system.

These mechanisms do not eliminate the initial fault. They help isolate, reduce impact, or recover so the service continues fulfilling part or all of the requests.

For example, if a product recommendation service fails, an online store can temporarily hide recommendations while still allowing search, viewing the cart, and checkout. This is controlled degradation; users can still complete critical tasks.

## 8. Observability and incident isolation

A well-observable system provides data to understand what is happening internally from what can be measured externally. Three common data categories:

- **Metrics:** time-series measurements such as request rate, error rate, latency, CPU, RAM, connection counts, queues, and I/O latency.
- **Logs:** contextual events such as request ID, error code, component, operation, timestamp, and outcome.
- **Traces (distributed traces):** the path of a request across multiple services, showing duration and errors in each span.

A practical isolation workflow:

1. Confirm user-facing impact: which feature is failing, which region is affected, when it started, and its severity.
2. Identify the violated SLI: availability, latency, correctness, or freshness.
3. Find the incident start time and correlate it with deployments, configuration changes, traffic increases, or infrastructure events.
4. Use traces to identify which component consumes the most time or returns errors; use logs for context; use metrics to check trends and saturation.
5. Distinguish the initial trigger from downstream effects. For example, API timeouts may be an effect of a slow DB; merely increasing the timeout might only make queues longer.
6. Apply safe mitigation, then fix the root cause and verify SLI recovery.
7. Record the timeline, root cause, contributing factors, and actions to prevent recurrence.

Clocks across machines must be synchronized or timestamps stored with explicit time zones. If clocks drift, the ordering of logs and traces can mislead causal analysis.

## 9. Distinguishing symptoms, root causes, and contributing factors

When reporting an incident, do not stop at "the API returned 503." That is a symptom. We need to find out why the API returned 503 and what allowed that condition to occur.

| Concept | Question | Example |
|---|---|---|
| Symptom | What do users or monitoring observe? | 12% of payment requests return 503 |
| Direct trigger | What caused the operation to fail right at that moment? | DB connection pool has no free connections |
| Root cause | Why did the direct condition occur? | Error-handling branch fails to return connections to the pool |
| Contributing factor | What made the incident more likely or more severe? | No time limit set on an auxiliary query |
| Detection gap | Why wasn't it detected early? | Waiting connection count and connection age were not monitored |

A root cause is not necessarily a single line of code. It can be an architectural decision, deployment process, missing resource limit, missing validation, or a combination of multiple factors.

## 10. Quick triage table

When receiving an incident report, the following table can guide initial questions:

| Sign | Layer to check first | Guiding questions |
|---|---|---|
| Only a specific input produces wrong output | Program | Are there boundary bugs, type conversion issues, or missing data validation? |
| A process continuously grows in RAM | Program / runtime | Is there a leak, an unbounded cache, or a growing queue? |
| Multiple services time out to the same DB | Dependent component | Are the DB, network, or connection pools overloaded? |
| One node fails while another still serves | Component | Are redundancy and state synchronization working? |
| API returns 200 but wrong data | Service / correctness | Are there invariant checks and business reconciliation? |
| Health check is green yet users cannot complete tasks | Service | Does the health check reflect the actual request path? |
| p99 latency spikes while p50 is stable | Component / load / queue | Is there a subset of slow requests, contention, or tail latency? |

This is a triage guide, not an automatic conclusion. One symptom can have multiple causes; evidence from logs, metrics, traces, configurations, and reproduction tests is required.

## 11. From fault classification to fault-tolerant design

Proper classification helps select appropriate measures:

- If it is a logic error, use unit tests, property-based tests, code reviews, and invariant checks.
- If it is a concurrency error, use locks, atomic operations, transactions, or appropriate thread-safe data structures.
- If it is a resource error, use limits, proper lifecycle cleanup, backpressure, and usage monitoring.
- If it is a transient component fault, use timeouts, bounded retries, circuit breakers, or failover.
- If it is a service correctness error, use output validation, reconciliation, and business-rule testing.
- If it is an availability or latency issue, consider redundancy, load partitioning, feature degradation, and optimizing measured bottlenecks.

Fault-injection testing can actively create scenarios such as disconnecting networks, stopping processes, injecting latency, or filling a test disk area to observe how the system reacts. It should only be run in controlled environments and scopes, with clear abort and recovery plans. The goal is to validate assumptions about detection, isolation, and recovery.

## 12. Key takeaways

- Program errors originate from code, algorithms, data processing, concurrency, resources, or configuration.
- Component faults are incorrect behavior or unavailability in a part such as a process, OS, hardware, network, database, or dependent service.
- Service failures are what users or callers actually observe: unavailability, slowness, wrong results, stale data, or lost updates.
- A fault can create an internal error; an error can propagate and become a failure, though isolation and recovery mechanisms can interrupt this chain.
- Services should be measured with meaningful SLIs, combining metrics, logs, and traces to distinguish symptoms from causes.
- Fault-tolerant design encompasses detection, isolation, blast-radius limiting, recovery, and verifying that the service has returned to its contract.
