# Timeouts, Retries, and Idempotent Operations

In an application running within a single process, a function call typically ends with either a **result** or an **exception** within the same execution environment. When work has to travel across a network, there are many points where it can fail: the connection cannot be established, the request is only partially sent, the server receives it but processes slowly, the transaction commits but the response is lost, or the connection closes right while the client is waiting for the result.

Therefore, the answer **“the request timed out”** does not mean **“the server has not executed it”**. If a client automatically resends a request to create an order, charge money, or enroll in a course without protective mechanisms, the user may receive two orders, be enrolled twice, or incur two charges. Conversely, if no transient errors are retried at all, the system may miss operations that would otherwise succeed once the network recovers.

The three foundational tools for addressing that situation are **timeouts/deadlines**, **retries**, and **idempotent operations**. They do not work in isolation: timeout decides when the client stops waiting, retry decides whether to send again, and idempotency decides whether executing again creates additional side effects. Real-world systems also need **transactions, locks/constraints, state management, idempotency keys, load limiting, and observability** to ensure correctness.

This lesson belongs to the **Distributed Systems** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, with the scope of building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to operating systems, networks, databases, and real-world problems. The API, Python, SQL, and message broker examples are at the design level and do not assume that a specific protocol or service provider automatically provides every guarantee.

## 1. Learning Objectives

After this lesson, the learner can:

1. Explain why in a distributed system **the server's processing state cannot be inferred from a client-side timeout alone**.
2. Distinguish **connection timeout, read/response timeout, per-attempt timeout, and end-to-end deadline**.
3. Determine when to retry network errors and HTTP 429/503, and when not to retry business logic errors.
4. Describe **exponential backoff, jitter, retry budget, Retry-After**, and attempt limits.
5. Distinguish **at-most-once, at-least-once** semantics and the **effectively-once** goal for a business side effect.
6. Explain the mathematical meaning of an idempotent operation and its scope of application in API design.
7. Distinguish a **safe method**, an **idempotent method**, and an **operation with identical response results**.
8. Design an idempotency key with clear **scope, expiration, payload fingerprint, and result storage**.
9. Analyze the flaw in the **check-then-insert** pattern, and know how to use **unique constraints + transactions**.
10. Explain the mechanism for storing **processing intent, in-progress state, final result, and response replay**.
11. Identify side effects that need to be handled via **transactional outbox/inbox** or an equivalent mechanism.
12. Distinguish a **message broker's delivery guarantee** from **once-only execution of business effects**.
13. Explain the roles of **ordering, version, compare-and-swap, optimistic concurrency, and fencing tokens**.
14. Understand the risks of **retry storm, thundering herd, cascading failure, and queue growth**.
15. Design **fault injection** tests for scenarios where a request is executed but the response is lost.
16. Establish an **end-to-end deadline** policy across a service chain rather than letting each layer retry independently without bound.
17. Measure retry rate, timeout rate, dedup hits, duplicate conflicts, and processing state in production systems.
18. Analyze real-world scenarios such as course enrollment, payments, sending notifications, and processing submissions.
19. Choose an appropriate consistency/durability level rather than claiming every system can guarantee absolute “exactly once”.
20. Self-review designs to limit **data loss, duplicated effects, and overload** when a component fails.

## 2. Which Boundaries Does a Request Cross?

An HTTP call from a client to a database may pass through:

~~~mermaid
flowchart LR
    C["Client"] --> P["Load balancer / proxy"]
    P --> S["Service"]
    S --> DB["Database"]
    S --> Q["Message queue"]
    Q --> W["Worker"]
~~~

Each arrow is a **communication or resource boundary** that can experience delay or failure. Even within a single machine, thread scheduling, connection pools, and I/O can create waiting time. Across a network, the client and server **do not share a single clock or implicitly consistent memory state**.

### 2.1. Failure Points

- The client fails to connect to the proxy.
- The proxy receives the request but fails to forward it to the server.
- The server receives the request and is waiting on the DB.
- The DB commits successfully, but the server stops before returning the response.
- The server sends the response, but the network connection drops.
- The client receives the response, but the application crashes before saving state.
- A worker processes a message and then crashes before sending an acknowledgment.

These cases can lead to **the same symptom on the client side: not receiving an answer on time**, yet the business state on the server is very different.

### 2.2. What Is Partial Failure?

**Partial failure** means that some components are working while others are down or slow. A distributed system does not necessarily fail all at once or remain healthy everywhere.

### 2.3. Do Not Treat a Network Call Like a Pure Function Call

A local function call and a call across a network differ in **latency, state observability, retries, serialization, cancellation, timeouts, and side effects**. Merely using function-like API syntax does not erase these differences.

## 3. Basic Scenario: Server Processed It, but Client Timed Out

Suppose a learner clicks the **Enroll** button:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Enrollment Service
    participant D as Database
    C->>S: POST /enrollments
    S->>D: INSERT enrollment + COMMIT
    D-->>S: COMMIT succeeded
    Note over C,S: Response lost or arrived past deadline
    C--xS: Response not received
    Note over C: Client reports timeout, state unknown
~~~

The client has no proof that the request was not processed. If it automatically resends the same action as a new independent request, the database may receive **one more operation**.

### 3.1. Four Outcomes to Distinguish

| What happens | What does the client see? | Actual server state |
| --- | --- | --- |
| Request never reached server | Timeout/connection error | No side effect yet |
| Server is still processing | Timeout | May still continue processing |
| Server committed, response lost | Timeout | Side effect already occurred |
| Response reached client on time | Success | Result has been published |

### 3.2. Timeout Is an Observation Event

A timeout says that **within the waiting budget**, the waiting party did not receive the needed result. It is **not a verdict** on the transaction outcome.

### 3.3. Check State at the Authoritative Source

When the outcome is unknown, you can query a resource by a stable identifier, for example **GET /enrollments/by-request/{id}**, or retry with the same idempotency key.

### 3.4. Do Not Blindly Tell the User to “Click Again”

The UI should record a **verifying** or **unknown** state instead of encouraging the user to submit a second unrelated transaction.

## 4. What Is a Timeout and How Does It Differ from a Final Error?

A **timeout** is a mechanism that limits the **waiting time** of an operation. When the limit is exceeded, the program receives a timeout notification or exception according to the API in use.

### 4.1. A Timeout Does Not Always Mean the Operation Was Canceled

An HTTP client stopping its wait does not automatically stop a database transaction. A remote worker may also continue processing after the client has closed the connection.

### 4.2. Timeouts Are Not Only Network Errors

They can occur because of:

- Connection queuing inside the client.
- Slow DNS.
- Slow TLS handshake.
- Waiting for a slot in a connection pool.
- Server CPU contention.
- Lock contention in the database.
- Slow queries or storage I/O.
- Packet loss and network congestion.
- Overloaded proxy.
- Slow transmission of a large response.

### 4.3. Timeout Differs from Deadline

- **Timeout:** the maximum waiting duration for a single operation, for example 500 ms.
- **Deadline:** the due time for the entire piece of work to finish, for example a timestamp measured by a monotonic clock in the managing process.

An overall request may have a 2-second deadline, while each database call has a smaller timeout.

### 4.4. Do Not Measure Long Deadlines with an Arbitrary Wall Clock

A wall clock can be adjusted by time synchronization/NTP or system settings. Within the same process, prefer a **monotonic clock** to compute elapsed time.

## 5. Types of Timeouts in an HTTP Request

| Type | Operation bounded | Points to note |
| --- | --- | --- |
| **DNS resolution timeout** | Name resolution | Not all libraries expose it separately |
| **Connect timeout** | Establishing transport connection | May exclude TLS or compute it separately |
| **TLS handshake timeout** | Security handshake | Depends on client/stack |
| **Pool acquisition timeout** | Waiting for a connection from pool | Does not necessarily match network timeout |
| **Write timeout** | Sending request data | May have sent only part of the request |
| **Read timeout** | Waiting for response bytes | Some clients measure idle time between bytes, not total response time |
| **Per-attempt timeout** | One call across multiple phases | Check what the API supports |
| **Total/end-to-end deadline** | Entire workflow, including retries | Prevents each layer from extending indefinitely |

### 5.1. Do Not Assume Every Library Interprets a Timeout Parameter the Same Way

A client configured with **timeout=1** may interpret it as a per-operation socket timeout, not a guarantee that **the entire request finishes in exactly 1 second**. You must read the specific contract.

### 5.2. Excessively Long Connect Timeouts Exhaust Pools

If thousands of requests wait simultaneously on failing connections, they can tie up tasks, threads, and connection limits, affecting even healthy downstream services.

### 5.3. Excessively Short Read Timeouts Cause False Timeouts

A normal service with a p99 of 800 ms can produce many false timeouts if every request is cut off at 200 ms. Client retries increase load and can make the system worse.

### 5.4. Excessively Long Timeouts Are Also Harmful

A request held open for many minutes can increase in-flight work, RAM usage, connection counts, and user-perceived latency. Timeouts should reflect **SLOs, latency distribution, and resources**.

## 6. Deadlines Across Multiple Services

Suppose a request requires:

~~~text
API Gateway -> Authentication -> Course Service -> Payment Service -> DB
~~~

If each hop has a 2-second timeout and calls are sequential, the total time can far exceed the 2-second budget the user expects.

### 6.1. Remaining Budget

At time t, if the deadline is D:

\[
B(t)=\max(0,D-t).
\]

Each child call should only be allowed to use **an appropriate fraction of B(t)**, after subtracting reserve overhead.

### 6.2. Example

~~~text
Total API budget:               2000 ms
Authentication completed:        150 ms
Configuration fetch:             100 ms
Remaining budget:               1750 ms
Reserve for serialize/response:  150 ms
Max budget allocable downstream: 1600 ms
~~~

### 6.3. Propagating Deadlines Across the Network

A system can pass **remaining timeout** or a deadline field agreed upon between services. If using an absolute timestamp across machines, you must handle **clock skew** and comparison semantics; do not assume all machine clocks are perfectly synchronized.

### 6.4. When the Deadline Expires

The caller can stop waiting, cancel local tasks, and return an appropriate error. **Never assume all remote child work has been rolled back**. For important side effects, state lookup/idempotency is needed.

## 7. What Is a Retry?

A **retry** is re-executing an operation after the previous attempt failed or its outcome was not confirmed.

Example:

~~~text
Attempt 1 -> transient connection error
Wait 100 ms
Attempt 2 -> received HTTP 503
Wait 300 ms
Attempt 3 -> HTTP 200
~~~

### 7.1. Why Are Retries Useful?

Many failures are transient:

- A dropped packet or connection.
- An instance that just restarted.
- A temporarily busy backend.
- A DNS/network endpoint transitioning briefly.
- A lock conflict that can succeed once another transaction finishes.

### 7.2. Retries Do Not Cure Permanent Errors

Errors such as invalid input, missing permissions, or a business-wise nonexistent resource will generally not disappear by resending the same data.

### 7.3. Retries Have Additional Cost

Each attempt can consume:

- Bandwidth and connections.
- Server CPU.
- Transactions, locks, and I/O.
- Queue memory and cache.
- Quota on external services.

Retries **have the potential to amplify load at the exact moment the system is failing**.

### 7.4. Retries Must Have Safety Conditions

Before resending, answer:

1. Could this be a transient error?
2. Is there still time budget left?
3. Can the operation be repeated safely?
4. Is the system already overloaded by retries?
5. Is there a Retry-After header or equivalent directive?

## 8. Classifying Errors to Decide on Retries

| Situation | Retryable? | Condition |
| --- | --- | --- |
| Unable to establish connection to host | Usually yes | Within budget; check errors/config |
| Connection reset mid-request | Possibly | Server effect may be unknown; must be idempotent |
| Read timeout after sending POST | With caution | Must have idempotency key/state lookup |
| HTTP 429 Too Many Requests | Yes | Respect Retry-After/quota and backoff |
| HTTP 503 Service Unavailable | Yes | Transient error; limit attempts |
| HTTP 502/504 from gateway | Possibly | Check idempotency and retry policy |
| HTTP 400 invalid validation | Usually no | Fix input data |
| HTTP 401/403 | Usually do not retry identically | Need appropriate credentials/permissions |
| HTTP 404 | Usually no | Unless the contract describes eventual creation |
| HTTP 409 Conflict | Depends on business logic | May need to read latest state; do not retry blindly |
| HTTP 412 Precondition Failed | Do not retry as-is | Refresh ETag/version and reconcile |
| Transaction aborted by serialization failure | Yes | Retry the entire transaction when DBMS/logic allows |
| Parser/configuration error | No | Change code or configuration |

### 8.1. HTTP Status Codes Are Not the Whole Truth

A 500 response can appear **after** most side effects have already occurred. Retrying a non-idempotent POST solely based on status 500 is still dangerous.

### 8.2. 409 May Require Conflict Resolution

If the learner is already enrolled, the client should display **already exists** or read the existing state instead of repeatedly sending new requests.

### 8.3. Distinguish Transport Retries from Application Retries

A proxy or HTTP client library may retry at a lower layer. The application may also retry. Without knowing what each layer is doing, the total number of executions can far exceed the plan.

## 9. Exponential Backoff

When requests fail consecutively, retrying after progressively longer wait intervals reduces the frequency of impact on the system.

One model:

\[
d_k=\min(d_{\max},d_0\,2^k),
\]

where \(k=0,1,2,\ldots\) is the number of failures before that wait interval.

Example:

~~~text
d0 = 100 ms, dmax = 1600 ms
Wait after failure 1:  100 ms
Wait after failure 2:  200 ms
Wait after failure 3:  400 ms
Wait after failure 4:  800 ms
Wait after failure 5: 1600 ms
Wait after further:   1600 ms (capped)
~~~

### 9.1. Why Not Retry Immediately?

If a service is overloaded, immediate retries add more requests before it has time to recover. Tightly spaced retries can consume CPU/queues without increasing the success rate.

### 9.2. Why Is a Cap Needed?

Uncapped exponential backoff can wait too long relative to user needs; you still need **dmax**, an attempt limit, and an overall deadline.

### 9.3. Backoff Alone Does Not Solve Thundering Herd

A thousand clients failing at the same time and all waiting exactly 100, 200, and 400 ms can **create synchronized waves of load**. **Jitter** is needed.

## 10. Jitter: Spreading Out Retry Timestamps

**Jitter** is a controlled random component in the retry wait interval.

### 10.1. Full Jitter

A commonly used formula:

\[
d_k^{\text{jitter}} \sim U(0,\min(d_{\max},d_0 2^k)).
\]

That is, choose a random wait time between 0 and the current exponential cap.

### 10.2. Equal Jitter

A variant chooses an interval from half the cap to the cap:

\[
d_k^{\text{equal}}\sim U(c_k/2,c_k),
\quad c_k=\min(d_{\max},d_0 2^k).
\]

### 10.3. Decorrelated Jitter

The wait interval can be chosen based on the previous interval, such as picking a random value between a baseline and a multiple of the previous wait, capped. The specific formula should be consistent with the implementation.

### 10.4. No Single Variant Is Universally Optimal

The choice depends on latency SLO, client cluster size, failure characteristics, and overload severity. **Full jitter** is a useful starting point, not a guarantee of the best result for every workload.

### 10.5. Jitter Is Not Free in Time

Waiting longer increases the latency of the ultimately successful request; this must fit within the deadline and user experience.

## 11. Retry Budget and Effort Limits

A good retry policy typically bounds several things simultaneously:

- **Max attempts:** total number of calls, including the initial one.
- **Overall deadline:** total time for the whole process.
- **Delay cap:** largest wait interval.
- **Service-level retry budget:** number of retry requests allowed relative to successful/original traffic.
- **Concurrency limit:** number of retries running concurrently.

### 11.1. Why Is Max Attempts Alone Not Enough?

If each call has a 30-second timeout and tries 5 times, total time can exceed 2 minutes even though the user only tolerates 3 seconds.

### 11.2. Example of a 1.5-Second Budget

~~~text
Overall deadline: 1500 ms
Attempt 1: up to 400 ms
Backoff:   120 ms
Attempt 2: up to 400 ms
Backoff:   230 ms
Attempt 3: at most 350 ms remaining
Reserve to return result: depends on configuration
~~~

In the ideal example, 400+120+400+230=1150 ms have been used, leaving 350 ms before the deadline, not counting overhead. That is why **attempt timeout must be clamped to the remaining time**.

### 11.3. System-Wide Retry Budget

Suppose original requests arrive at 1000/s, and we set a budget allowing at most 10% of original requests for retries over an appropriate window. When retries become too frequent, some retries can be dropped instead of continuously adding load.

This is a **policy example**, not a mandatory standard number.

### 11.4. When the Budget Is Exhausted

You can return a clear error, let the user query status, or enqueue the work in a controlled manner per contract. Do not hold requests indefinitely, and do not create a new unrelated execution just to “try once more”.

## 12. Retry Storms and Cascading Failures

A slow downstream service causes clients to timeout. Client retries give downstream more work, making it even slower, leading to more timeouts and retries.

~~~mermaid
flowchart TD
    SLOW["Slow downstream"] --> TIMEOUT["Timeouts increase"]
    TIMEOUT --> RETRY["Client / proxy / service retries"]
    RETRY --> LOAD["Downstream load increases"]
    LOAD --> SLOW
~~~

This is a dangerous **positive feedback loop**.

### 12.1. Multi-Layer Amplification

Suppose:

~~~text
API Gateway retries up to 3 attempts
Service A retries up to 3 attempts
Service B retries up to 3 attempts
~~~

In the worst case, one original request can result in up to **3 × 3 × 3 = 27 calls at the innermost layer**, if every layer retries independently and the call path aligns.

### 12.2. Choose One Layer to Own Retries

When possible, coordinate retries at the layer with sufficient knowledge of **deadlines, safety, and business context**, rather than letting every layer retry arbitrarily.

### 12.3. Complementary Mechanisms

- Rate limiting.
- Circuit breaker.
- Bulkheads / pool isolation.
- Bounded queues.
- Admission control.
- Backoff + jitter.
- Deadline propagation.
- Retry budget.
- Load shedding under overload.

### 12.4. Asynchrony Does Not Eliminate Overload Loops

An unbounded queue holding tasks waiting to retry can still exhaust RAM, even though the event loop is not blocked while waiting on timers.

## 13. Circuit Breakers and Bulkheads

A **circuit breaker** avoids repeatedly calling a severely failing dependency for a short period, according to defined states and policies.

~~~text
CLOSED: allow requests through
   |
   | errors/load exceed threshold
   v
OPEN: fail fast / fallback per policy
   |
   | after a trial interval
   v
HALF-OPEN: allow a few probes
   |
   +--> recovered -> CLOSED
   +--> still failing -> OPEN
~~~

### 13.1. Circuit Breakers Differ from Retries

Retries attempt an operation again. A circuit breaker can **prevent many attempts** to protect the system.

### 13.2. Bulkhead

Bulkheads partition resources by dependency or work type—for example, **a separate connection pool** for payments and one for search—to prevent slow search queries from exhausting all resources needed by payments.

### 13.3. Do Not Automatically Assume OPEN Means the Backend Is Dead

A circuit breaker relies on error/latency signals and policy, which can have false positives. It needs metrics, probes, and a recovery path.

### 13.4. Fallbacks Also Need Data Correctness

Returning stale cached data may be valid for a public course catalog, but inappropriate for deciding a payment balance when strong consistency is required.

## 14. What Is an Idempotent Operation?

In mathematics, a transformation \(f\) is called **idempotent** when:

\[
f(f(x))=f(x).
\]

For example, setting a flag to **true**:

~~~text
Initial state: false
Set true 1st time -> true
Set true 2nd time -> true
Set true 3rd time -> true
~~~

After the first time, reapplying the same assignment does not change the target state.

### 14.1. Non-Idempotent Example

Incrementing a counter:

\[
g(x)=x+1
\]

gives:

\[
g(g(x))=x+2\neq x+1=g(x).
\]

If a request to **add 10 bonus points** is executed twice, the result differs from executing it once.

### 14.2. Scope Must Be Defined

Idempotent with respect to **which state** and **which effects**?

- Setting `profile.theme = dark` twice can be idempotent on the `theme` field.
- Sending a confirmation email twice still creates two emails if sending is not deduplicated.
- Calling GET twice can write two access log lines, yet the HTTP method semantics remain safe/idempotent for the intended effect scope.

### 14.3. Idempotency Is Not Response Invariance

The first DELETE on a resource may return 204, and the second may return 404. That does not necessarily violate idempotency because the **intended effect on resource state** after repeated calls can be the same.

## 15. Idempotent, Safe, and Exactly-Once Are Different

| Property | Question | Example |
| --- | --- | --- |
| **Safe** | Does the client intentionally request an operation that does not alter business state? | Typical HTTP GET |
| **Idempotent** | Does repeating the same operation have the same intended effect as doing it once? | PUT setting resource state |
| **At-most-once** | Is the operation executed at most once within the defined scope? | Dedup rejecting duplicate requests |
| **At-least-once** | Is the operation retried/delivered to a processor until acknowledged, possibly with duplicates? | Broker redelivery per contract |
| **Effectively-once** | Despite retries/redeliveries, is the business effect protected from repeating? | Unique key + transaction + dedup |

### 15.1. Safe Implies Idempotent in Standard HTTP Semantics

A well-behaved GET does not request business state changes, so repeating it generally requests no additional side effects. However, GET results **can vary over time** as data changes.

### 15.2. Idempotent Does Not Mean Code Executes Only Once

An idempotent PUT may be processed multiple times by the server; what stays unchanged is the **intended effect** after repeating the same request.

### 15.3. At-Most-Once Can Lose Work

If a system marks an operation as “processed” before performing the side effect, and then crashes, retries may be rejected even though the side effect never happened.

### 15.4. At-Least-Once Carries Duplication Risk

If a worker finishes processing but crashes before acknowledgment, the broker may redeliver the message, causing another worker to process it again. Consumers need idempotency if business rules forbid duplication.

## 16. HTTP Method Semantics and Retries

HTTP methods carry protocol-level guarantees:

| Method | Safe? | Semantically idempotent? | Retry notes |
| --- | --- | --- | --- |
| **GET** | Yes | Yes | Bounded retry on transient errors |
| **HEAD** | Yes | Yes | Same principle as GET regarding requested side effects |
| **OPTIONS** | Yes | Yes | Do not use to cause business side effects |
| **PUT** | No | Yes | Requires adhering to representation/precondition contract |
| **DELETE** | No | Yes | Status code may differ across calls |
| **POST** | No | Not guaranteed in general | Must design idempotency for writes |
| **PATCH** | No | Not guaranteed in general | Depends on patch semantics |

### 16.1. Never Make GET Delete Data

If `GET /delete-account` actually deletes an account, that design violates safe semantics. Browsers, crawlers, or caches can hit GET without the user intending to perform a deletion.

### 16.2. PUT Does Not Resolve Conflicts Between Users

Two clients simultaneously issuing PUT with **different** representations can overwrite each other. Idempotency only speaks to **the same request**; it does not automatically prevent lost updates between different requests. Use `If-Match`/version when needed.

### 16.3. POST Can Be Made Idempotent at the Application Layer

`POST /orders` with the same idempotency key can be designed to return the result of the same operation rather than creating a new order on retry.

### 16.4. Do Not Abuse Proxy Retries

HTTP clients/proxies may retry certain requests based on configuration. Ensure **actual routes**, auth, load, semantics, and idempotency align; do not arbitrarily configure a proxy to “retry all POSTs”.

## 17. Idempotency Keys: Identifying the Same Intent

An **idempotency key** is an identifier sent by the client so the server recognizes **repeated requests aimed at performing the same business operation**.

Illustrative example (HTTP framing simplified for readability):

~~~http
POST /api/enrollments HTTP/1.1
Host: learning.example
Authorization: Bearer <token>
Idempotency-Key: e7cfa9f2-6311-40b7-88e2-9a76d2a18902
Content-Type: application/json

{"courseId":42}
~~~

### 17.1. Key Principles

- **One business intent → one key**, reused across every retry of that intent.
- **New intent → new key**.
- Clients should generate keys with appropriate randomness/uniqueness, such as UUID v4.
- The server must enforce deduplication; **merely sending a header does not create idempotency**.

### 17.2. A Key Is Not a Password

It is an operation identifier. Even if hard to guess, it **does not replace authentication or authorization**.

### 17.3. Keys Must Be Attached to the Right Scope

A composite scope can be used:

~~~text
(tenant_id, authenticated_subject, operation_type, idempotency_key)
~~~

This prevents accidental collisions across tenants or endpoints with different meanings. The exact choice depends on the API contract.

### 17.4. Avoid Reusing a Key for Different Data

If the same key is sent with a different payload, the server should reject it with a clear conflict error instead of executing a new operation or returning a wrong result.

## 18. Payload Fingerprints and Same-Operation Rules

An idempotency record may store:

| Field | Meaning |
| --- | --- |
| **scope** | Tenant/user/operation within the dedup scope |
| **key** | Identifier chosen by the client |
| **request_fingerprint** | Canonicalized description/hash of input data |
| **status** | IN_PROGRESS, SUCCEEDED, FAILED_FINAL... |
| **resource_id** | Created resource if any |
| **response_status/body** | Result to replay per contract |
| **created_at/expires_at** | Record lifecycle |
| **version/owner** | Coordination info when multiple workers exist |

### 18.1. Why Fingerprint?

If a client sends:

~~~text
Key K, courseId 42  -> already created enrollment 981
Key K, courseId 99  -> must not become enrollment 982
~~~

A fingerprint detects the same key where **the content does not represent the same intent**.

### 18.2. Do Not Hash Raw JSON Thoughtlessly

Two JSON objects with the same meaning can serialize with different field ordering or whitespace. The contract must decide:

- Whether to compare **raw bytes** or a canonicalized representation.
- Which fields belong to the operation's identity.
- How data types, numbers, Unicode, and array ordering are handled.
- Whether non-business metadata fields are ignored.

### 18.3. Hashing Does Not Replace Validation

The server must still authenticate, authorize, and validate the schema. A fingerprint does not protect against a malicious payload or a request with a guessed key.

### 18.4. Never Use the Key as an Authorization Credential

If an attacker knows a key and calls another user's endpoint, the server must still check scope/authorization. Never replay a sensitive response merely because the key matches.

## 19. Why Check-Then-Insert Still Has a Race

A naive implementation:

~~~text
if not EXISTS(idempotency_key):
    create order
    save idempotency_key
~~~

Two requests with the same key K arrive concurrently:

~~~text
Request A                       Request B
---------                       ---------
SELECT key K -> not found
                                SELECT key K -> not found
Create order #101
                                Create order #102
INSERT key K
                                INSERT key K (may fail unique check)
~~~

If **order #102 was already created or charged before inserting the key failed**, a unique constraint on the dedup table alone **does not automatically undo all side effects**.

### 19.1. TOCTOU Bug

This is a **time-of-check to time-of-use** case: state can change between the check step and the use step.

### 19.2. Protective Mechanisms

- **Unique constraint** on the key within the defined scope.
- **Transaction** encompassing both claiming ownership of the key and the atomic business changes.
- Coordinating in-flight requests so duplicates **wait, receive an in-progress status, or receive the final result**.
- If multiple services/side effects are involved, an appropriate **outbox/workflow** is needed instead of assuming a single database transaction spans the network.

### 19.3. In-Process Locks Are Not Enough

Two API instances on two machines have two separate mutexes. **Constraints must be enforced at the authoritative shared data store**, such as a DB transaction and unique constraint.

### 19.4. Pre-Checking a Cache Is an Optimization, Not the Sole Source of Truth

A Redis cache can reduce queries, but if an idempotency record in the cache is evicted or falls out of sync, duplicates can still be processed. The durability and atomicity of the decision layer must match requirements.

## 20. A State Machine for an Idempotency Record

A more complex design may require a state machine:

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> IN_PROGRESS: Create record + claim processing ownership
    IN_PROGRESS --> SUCCEEDED: Effect and result committed
    IN_PROGRESS --> FAILED_FINAL: Terminal error per contract
    IN_PROGRESS --> RECOVERY_REQUIRED: Lease expired / unknown outcome
    RECOVERY_REQUIRED --> IN_PROGRESS: Verify then reclaim ownership
    SUCCEEDED --> [*]
    FAILED_FINAL --> [*]
~~~

### 20.1. Not All States Must Be Persisted

For an operation fully contained within **a single database transaction**, the effect and result can be saved in **the same transaction**, so uncommitted duplicate requests simply wait via lock/unique mechanisms. A separate committed `IN_PROGRESS` record is not necessarily required.

### 20.2. When IN_PROGRESS Is Needed

If a task takes minutes or crosses multiple services, an in-progress status, lease/owner, and lookup endpoint may be needed.

### 20.3. Never Mark SUCCEEDED Before Committing the Effect

If you write a succeeded status before writing the enrollment/payment and then crash, retries may receive “succeeded” even though the effect never happened.

### 20.4. Never Automatically Reset After Every Timeout

A slow worker may still be running. Transitioning `IN_PROGRESS` back to `NEW` and letting another worker run without fencing/versioning can result in **two workers claiming ownership simultaneously**.

## 21. Results to Replay on Duplicate Requests

An API creating an order for the first time may return:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /orders/981

{"orderId":981,"status":"created"}
~~~

A retry with **the same key and same payload** should, per contract, be treated as the same intent—for example returning information about resource #981 rather than creating order #982.

### 21.1. Replaying the Response

Some systems store **status code + response body + metadata** to return the exact same first response on retry.

### 21.2. Not Every API Must Return the Exact Same Bytes

Some APIs return **201** on the first call and **200** with the existing resource on retry; others replay the original status/response verbatim. What matters is **publishing a clear contract** and ensuring side effects are not repeated.

### 21.3. Be Careful with Sensitive Information

Do not replay a sensitive response if the current caller no longer has permission. The idempotency record must be checked against the proper **scope and authorization**.

### 21.4. Reloading State After a Crash

If the response was committed alongside business data, a new API instance can query the DB to return the result for the same key. It does not depend on the old instance's RAM.

## 22. A Transaction Creating an Order and Saving the Result

Single-database model:

~~~text
BEGIN TRANSACTION
  Check/claim ownership of idempotency key
  Verify key does not conflict with payload
  Create order
  Save idempotency result -> order_id, response
COMMIT
~~~

### 22.1. Decision Point

Key ownership and order updates must be **atomic within the data scope**. When the transaction commits, both the order and idempotency record appear; when it rolls back, neither is confirmed as successful.

### 22.2. Unique Constraint

~~~sql
CREATE TABLE request_results (
    tenant_id BIGINT NOT NULL,
    operation TEXT NOT NULL,
    request_key TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    response_status INTEGER NOT NULL,
    response_body JSONB NOT NULL,
    PRIMARY KEY (tenant_id, operation, request_key)
);
~~~

This is an illustrative PostgreSQL dedup schema. It does not by itself provide a complete locking or workflow protocol; the application must manage transactions and business conditions.

### 22.3. A SQL Transaction Does Not Cover Email or Network Calls

A PostgreSQL transaction does not automatically span an **external payment service**, email, or message broker without additional transactional/reconciliation protocols.

### 22.4. Do Not Hold Transactions Open While Waiting on Slow External APIs

Holding DB locks for seconds while making network calls can cause contention, increase timeouts, and worsen retries. Consider **stateful workflows, outbox, external idempotency keys, and reconciliation**.

## 23. Python + SQLite Example: One Intent Creates Exactly One Order

The example below intentionally confines **side effects to a single file-backed SQLite database** so learners can observe the relationship between **keys, transactions, and response replay** without needing external services.

- An order is identified by the request key \((tenant\_id, idempotency\_key)\) within the order-creation endpoint scope.
- **BEGIN IMMEDIATE** acquires the write lock early per SQLite mechanics, so concurrent writers on the same database do not run uncoordinated order-creation branches simultaneously.
- The **PRIMARY KEY** on the result record is the data-integrity backstop.
- The order and dedup result are **committed in the same transaction**.
- The example uses **orders_demo.sqlite3** in the directory the user chooses to run from; **do not run it against a production database**.

~~~python
import hashlib
import json
import sqlite3
from pathlib import Path

DB_PATH = Path("orders_demo.sqlite3")

def connect():
    connection = sqlite3.connect(
        DB_PATH,
        timeout=5.0,
        isolation_level=None,
    )
    return connection

def initialize():
    connection = connect()
    try:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS orders (
                order_id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_id TEXT NOT NULL,
                course_id INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS idempotency_results (
                tenant_id TEXT NOT NULL,
                request_key TEXT NOT NULL,
                fingerprint TEXT NOT NULL,
                response_status INTEGER NOT NULL,
                response_json TEXT NOT NULL,
                PRIMARY KEY (tenant_id, request_key)
            );
        """)
    finally:
        connection.close()

def create_order(tenant_id, request_key, course_id):
    if not isinstance(tenant_id, str) or not tenant_id:
        raise ValueError("invalid tenant_id")
    if not isinstance(request_key, str) or not request_key:
        raise ValueError("invalid request_key")
    if type(course_id) is not int or course_id <= 0:
        raise ValueError("course_id must be a positive integer")

    canonical = json.dumps(
        {"course_id": course_id},
        sort_keys=True,
        separators=(",", ":"),
    )
    fingerprint = hashlib.sha256(
        canonical.encode("utf-8")
    ).hexdigest()

    connection = connect()
    try:
        connection.execute("BEGIN IMMEDIATE")

        existing = connection.execute(
            """
            SELECT fingerprint, response_status, response_json
            FROM idempotency_results
            WHERE tenant_id = ? AND request_key = ?
            """,
            (tenant_id, request_key),
        ).fetchone()

        if existing is not None:
            saved_fingerprint, saved_status, saved_json = existing
            connection.execute("COMMIT")

            if saved_fingerprint != fingerprint:
                return 409, {"error": "key_reused_with_different_payload"}

            return saved_status, json.loads(saved_json)

        cursor = connection.execute(
            """
            INSERT INTO orders (tenant_id, course_id)
            VALUES (?, ?)
            """,
            (tenant_id, course_id),
        )
        response = {
            "order_id": cursor.lastrowid,
            "course_id": course_id,
            "status": "created",
        }
        response_json = json.dumps(
            response, sort_keys=True, separators=(",", ":")
        )

        connection.execute(
            """
            INSERT INTO idempotency_results (
                tenant_id, request_key,
                fingerprint, response_status, response_json
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (tenant_id, request_key, fingerprint, 201, response_json),
        )

        connection.execute("COMMIT")
        return 201, response

    except Exception:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise
    finally:
        connection.close()

if __name__ == "__main__":
    initialize()

    first = create_order("tenant-A", "request-001", 42)
    retry = create_order("tenant-A", "request-001", 42)
    conflict = create_order("tenant-A", "request-001", 99)
    next_order = create_order("tenant-A", "request-002", 42)

    print(first)
    print(retry)
    print(conflict)
    print(next_order)
~~~

### 23.1. Expected Output

~~~text
(201, {'order_id': N, 'course_id': 42, 'status': 'created'})
(201, {'order_id': N, 'course_id': 42, 'status': 'created'})
(409, {'error': 'key_reused_with_different_payload'})
(201, {'order_id': M, 'course_id': 42, 'status': 'created'})
~~~

Here **N** is the same order ID for both the first call and the retry; **M** is a new ID distinct from N. The numeric values depend on data already present in the file, so you should not assume N is always 1.

### 23.2. Why BEGIN IMMEDIATE?

SQLite limits concurrent writers via file-level locking on the database file. BEGIN IMMEDIATE requests write-transaction ownership upfront as defined by SQLite, ensuring **reading the key and creating the order** execute under writer coordination on the same database.

### 23.3. What Does the Transaction Protect?

If the application crashes **before COMMIT**, uncommitted changes roll back according to appropriate recovery semantics. If it crashes **after COMMIT but before the client receives the response**, a retry with the same key reads the stored **response_json**.

### 23.4. Why Is the Fingerprint in the Same Record?

To distinguish **a valid retry** from **a new request attempting to reuse the key while changing `course_id`**.

### 23.5. Why Does idempotency_results Have No Expiration in the Demo?

The example focuses on transactional and replay principles. Production needs retention/expiry rules and protection against key reuse after expiry; records must not be deleted arbitrarily if the business side effect could still be executed again.

### 23.6. Very Important Limitations

- This is **not a payment gateway** and does not send emails.
- There is no authentication/authorization; `tenant_id` in the demo is a parameter to illustrate scope—**never trust a raw `tenant_id` string from a production caller**.
- There is no rate limiting, HTTP layer, API-wide timeout, or detailed SQLite lock-error handling.
- A SQLite file only demonstrates behavior on supported storage environments; do not assume **a SQLite file over a network filesystem** replaces a distributed database.
- You must verify OS/filesystem/DBMS durability policies for real-world requirements.

## 24. What Happens When Duplicate Requests Arrive Simultaneously?

Two clients A and B send the same key K simultaneously.

### 24.1. If the Effect Is Inside a Single DB Transaction

The DB's locking/unique mechanism can let one request **claim ownership**, while the other **waits, hits a conflict, or reads back the result** after the first request commits.

### 24.2. Response Policies

| Record state | Possible behavior |
| --- | --- |
| Not present | Claim ownership and execute |
| In progress | Wait with a bound, return 202/409 per contract, or ask caller to poll status |
| Succeeded | Replay the result of the same operation |
| Terminal failure | Replay final error or apply published policy |
| Unknown due to worker crash | Recovery/reconciliation by lease/version |
| Duplicate key, different fingerprint | Return conflict, do not execute a new operation |

There is **no single mandatory HTTP status** for every design; the API contract must be consistent and understandable to clients.

### 24.3. Race When Checking Cache Only

Two instances can both observe a cache miss. Without a unique constraint/transaction at the authoritative layer, two orders can still be created.

### 24.4. Waiting on Locks Must Also Have a Deadline

A duplicate request might wait on the lock holder. Never let thousands of duplicate requests **hold connections or threads indefinitely**; use timeouts/admission control and the ability to look up the operation again.

## 25. Cost and Lifecycle of Idempotency Keys

Storing results for every request can create a large table.

### 25.1. Factors to Define

- TTL for each operation type.
- Cutoff after which a key cannot be reused.
- Size of the row/response to store.
- Indexes / unique indexes.
- Deletion or archival policy.
- Tenant scope.
- Possibility that an old request is still **in-flight** when the record expires.

### 25.2. Deleting Keys Too Early Can Cause Duplicates

If a client retries after 24 hours while the server deleted the record after one hour, the server may treat the request as new and create the side effect a second time.

### 25.3. Retention Must Match the Contract

For example, a system might publish: **keys are retained for 72 hours**, after which clients do not retry and instead switch to checking status by business ID. That number is only an example; choose based on business risk, legal requirements, and storage capacity.

### 25.4. Do Not Store Sensitive Responses Indefinitely

A response containing personal information may require encryption, access restrictions, and appropriate retention. You can store **resource ID + status** instead of the raw full response if the API supports reconstructing the result safely.

## 26. Business Keys and Idempotency Keys

These two identifier types have related but distinct goals.

| Key type | Meaning | Example |
| --- | --- | --- |
| **Idempotency key** | The same retried request intent | Client-generated UUID for a button click |
| **Business unique key** | A business entity that must not be duplicated | `(student_id, course_id)` active enrollment |
| **Resource ID** | Identifier of a created record | `enrollment_id=981` |
| **Message ID** | Identifier of a message/event | `event-123` |
| **Version/ETag** | Representation of version/freshness | `profile-v7` |

### 26.1. Unique Business Constraints Complement Dedup

Even if a client uses a new key due to faulty behavior, a unique constraint such as **no two active enrollments for the same student/course** can still protect the invariant.

### 26.2. Business Uniqueness Does Not Replace All Idempotency

A learner can validly pay twice for **two different orders**. If uniqueness were enforced solely per user, the system would block valid transactions. Idempotency keys distinguish **two independent intents** from **retries of one intent**.

### 26.3. Composite Identity

When multiple tenants each have `order_id=42`, business keys may need `tenant_id` in the constraint. Avoid collapsing the whole system into a single unscoped identifier string.

### 26.4. Keys Are Not Permissions

Even though resource IDs and idempotency keys are hard to guess, every query/response still requires proper authorization.

## 27. Processing Order and Idempotent Operations

Idempotency does not automatically solve the **ordering** of multiple different intents.

Suppose:

~~~text
Request A: set profile.name = "Lan"
Request B: set profile.name = "Minh"
B completes first, A's retry arrives later
~~~

Each “set name to value X” operation on its own may be idempotent, yet **A's retry can overwrite a newer change from B**.

### 27.1. Solution Requires Versioning

~~~http
PUT /api/profiles/42 HTTP/1.1
If-Match: "profile-v7"
Content-Type: application/json

{"displayName":"Lan"}
~~~

If the representation has already moved to v8, the server checks the precondition and can return **412 Precondition Failed** instead of overwriting.

### 27.2. Idempotency Is Only One Dimension of Correctness

You need to combine:

- Idempotency for the same operation.
- Concurrency control for **different operations**.
- Ordering/versioning for time-dependent updates.
- Business validation for invariants.
- Authorization for permissions.

### 27.3. Do Not Use Client Timestamps as the Sole Authoritative Order

User device clocks can drift. For data versioning, use server/DB versions or an appropriate synchronization mechanism.

## 28. Optimistic Concurrency and Compare-and-Swap

One way to protect versions under concurrent client updates is **optimistic concurrency control**.

PostgreSQL example:

~~~sql
UPDATE profiles
SET display_name = $1,
    version = version + 1
WHERE id = $2
  AND version = $3
RETURNING id, version;
~~~

If affected rows = 0, either the profile is no longer at the expected version or the ID does not exist; the API must distinguish between them.

### 28.1. Benefits

An update is applied only when **the current state matches the expected condition**. This is a form of compare-and-set at the DB level.

### 28.2. Retries Must Re-Read State

On a version mismatch, the client should not blindly keep resending the old version indefinitely. It must read the current record and decide whether to **merge, overwrite with confirmation, or report a conflict**.

### 28.3. Do Not Equate CPU CAS with DB Transactions

CPU atomic CAS operates on a memory object under a memory model; a SQL conditional UPDATE is controlled by the DBMS through transactions and locking. The idea is similarly an atomic condition, but scope and mechanisms differ.

### 28.4. Idempotency Keys Still Have Value

If a client sends a write command over the network and never sees a response, it needs to know whether the command was applied. Versioning prevents overwriting newer data, whereas idempotency identifies retries of the same operation.

## 29. Message Brokers and At-Least-Once Delivery

A worker processing a message:

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant W as Worker
    participant D as Database
    B->>W: Deliver event E
    W->>D: Write side effect + COMMIT
    D-->>W: Success
    Note over B,W: Worker crashes before ACK
    B->>W: Redeliver event E
    Note over W: Without dedup, may write again
~~~

### 29.1. Acknowledgment Is Not Equivalent to a DB Commit

ACK confirms to the broker that the worker processed the message per the broker's protocol. The DB transaction may have already committed before the ACK. Two separate systems do not automatically share **a single atomic transaction**.

### 29.2. Redelivery Is Normal Under At-Least-Once

Many queue systems prioritize avoiding message loss on worker crashes, so they may redeliver unacknowledged messages. Consumers must tolerate **duplicate delivery**.

### 29.3. Idempotent Processing

A consumer can persist the applied **message_id/event_id** and the business effect within a single transaction.

### 29.4. Be Careful with Message IDs

A redelivered message must retain **the same identity** per contract. If a producer generates a new ID on every retry of the same business event, deduplicating by `message_id` alone is no longer sufficient.

## 30. Inbox Dedup: Storing Event IDs in the Same Transaction

PostgreSQL schema example:

~~~sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

A consumer wants to apply event **E** once to local tables:

~~~text
BEGIN
  INSERT processed_events(consumer_name, event_id)
    ON CONFLICT DO NOTHING
  If INSERT produced no row:
    know event was already marked processed
  If INSERT produced a row:
    apply business changes in the same transaction
COMMIT
ACK broker after commit
~~~

### 30.1. Why Must processed_events Be in the Same Transaction as the Side Effect?

If you mark the event as processed and commit, then modify business tables afterward and crash, the message may be considered processed even though the effect never happened.

If you modify business data and commit, then mark processed afterward and crash, redelivery can repeat the effect.

**Sharing the same transaction** prevents this gap for effects within the same DB.

### 30.2. Pseudocode Can Rely on Affected Rows

~~~sql
INSERT INTO processed_events (consumer_name, event_id)
VALUES ($1, $2)
ON CONFLICT DO NOTHING
RETURNING event_id;
~~~

If no row is returned, an event with that key already exists. This branch must be handled with the right **scope and version**.

### 30.3. Does Not Cover Side Effects Outside the DB

Sending an email or calling another API does not automatically roll back with the local transaction. You also need an outbox, workflow, or downstream idempotency.

### 30.4. Inbox Record Retention Duration

If `processed_events` is purged after one day while the broker redelivers an old event after two days, the consumer could apply it again. Retention must align with the **redelivery window** and source policies.

## 31. Transactional Outbox: Keeping Events Together with Business Data

When a service must both **update the DB** and **emit an event**, a common pattern is the **transactional outbox**.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant D as Database
    participant W as Outbox worker
    participant B as Message broker
    A->>D: BEGIN, write order and outbox event
    D-->>A: COMMIT succeeded
    W->>D: Read unsent events
    W->>B: Publish event
    B-->>W: ACK
    W->>D: Mark as sent
~~~

### 31.1. What Guarantee Improves

Instead of committing the order and then calling the broker directly, the service **stores the event to be published in the same transaction as the order**. If the process crashes after commit, another worker still finds the outbox record to continue.

### 31.2. Outbox Is Not Inherently Exactly-Once

If a worker publishes the event successfully but crashes before marking it sent, it can publish again. Consumers still need dedup/idempotency.

### 31.3. Illustrative Table Structure

~~~sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at TIMESTAMPTZ
);
~~~

### 31.4. Do Not Hold Locks in Transactions While Calling the Broker

Workers typically claim/read a small batch using appropriate concurrency mechanisms, publish externally, and then update status. **Claim timeouts, retries, leases, and competing workers** must be handled.

### 31.5. Outbox Shifts Where Backlog Lives

If the broker is down for days, the outbox can grow. Monitor **oldest event age, backlog event count, disk budget, and retry policy**.

## 32. Exactly-Once: Interpreting Strictly by Scope

The phrase **“exactly once”** often causes confusion because it can refer to different things:

- A broker processing a record within an internal transaction.
- A consumer reading a message once under a specific mechanism.
- A DB writing a row once.
- A sum of money being charged once.
- A user receiving only one email.
- An external side effect happening once across multiple services.

### 32.1. Streaming-Layer “Exactly Once” Does Not Guarantee Every External Side Effect

A streaming framework can provide **exactly-once processing** within the scope of supported brokers/state stores/transactions. However, if a handler sends an email through an external service not participating in that protocol, the email can still be sent twice on retry.

### 32.2. What Is Achievable in Practice

Using **at-least-once delivery + idempotent effects**, a system can achieve user-observable once-only behavior for **an effect with an identifying key and an authoritative state store**.

### 32.3. Assumptions Must Be Stated Explicitly

- Durable dedup state.
- Correct unique constraints/transactions.
- Same operation identity across retries.
- Sufficiently long retention.
- Controlled side effects, or downstream support for idempotency as well.
- Handling of unknown states / reconciliation.

### 32.4. Do Not Promise Absolutes in All Scenarios

If two independent systems lack a shared transaction, a process can crash in between and cannot instantaneously observe the other party's state. Designs typically require **status lookup, reconciliation, retries, and idempotency**, not just a “done” flag.

## 33. Payments: Idempotency Must Span Multiple Layers

Consider a tuition payment order flow:

~~~text
Client -> Order Service -> Payment Provider -> Database -> Email
~~~

### 33.1. A Payment Intent Has a Stable ID

Create a stable **payment_intent_id** or order ID at the authoritative source. Throughout all retry attempts calling the provider, use **the same provider idempotency key** per the provider's contract.

### 33.2. Never Change the Provider Key on Each Timeout

If the provider already charged the card on the first attempt and the response was lost, a new key can create an additional charge. Use the same key for the same intent within the window/contract guaranteed by the provider.

### 33.3. Query Provider Status

When the outcome is unknown, read the transaction/payment intent status by its stable ID. Do not assume timeout = failed and initiate another payment.

### 33.4. Webhooks Can Be Delivered Repeatedly

Payment providers may send multiple webhooks for the same event. Process events using **event_id + transaction** and valid business state transitions. Never charge or grant access a second time simply because a webhook was redelivered.

### 33.5. Post-Payment Email

Notification emails can be sent via an outbox with notification-ID-level dedup. Even if an email repeats due to a provider fault, the authoritative payment state must not change again.

## 34. Canceling Work After a Timeout Does Not Undo Side Effects

An HTTP client closing a connection can trigger a cancellation signal on the server, yet:

- Committed DB transactions do not automatically roll back.
- Messages already accepted by a broker do not vanish.
- Sent emails cannot be “recalled” by a Python exception.
- A payment provider may still continue processing.

### 34.1. Cooperative Cancellation

A coroutine can catch cancellation at an `await` point; a worker running CPU code or a non-cancellable network call may continue executing.

### 34.2. Stopping Acceptance Differs from Undoing

You can design a **cancel requested** state so workers stop executing steps that have not started yet. However, completed steps require **compensation** if business rules demand it.

### 34.3. Compensation Is Not an Atomic Rollback

Issuing a refund after a successful payment is a **new business operation** with its own state, errors, timing, and history. It is not the same as the transaction never having happened.

### 34.4. Report Status Clearly

Statuses such as **PENDING, SUCCEEDED, FAILED, CANCELLATION_REQUESTED, CANCELLED** help clients understand the outcome rather than relying on a single success/error boolean.

## 35. Sagas and Multi-Step Workflows

A workflow spanning multiple services may need a **saga**: a sequence of local transactions and compensating actions when needed.

Example:

~~~text
1. Create order
2. Reserve a seat
3. Charge payment
4. Confirm enrollment
5. Send notification
~~~

If step 3 fails, it may be necessary to **release the reserved seat**. If step 4 fails after money has been charged, retries or compensation may be needed per policy.

### 35.1. Every Step Must Be Idempotent

Retrying **reserve seat** must not increment the reserved count twice for the same reservation ID. Retrying **charge** must not charge money twice.

### 35.2. Persist Workflow State Durably

An orchestrator or collaborating services must know **which steps have completed** via durable storage, avoiding reliance on a single process's RAM.

### 35.3. Compensation Can Also Timeout

A refund operation can timeout just like the initial payment, so it also requires idempotency, retries, and reconciliation.

### 35.4. Do Not Try to Force Every Step into One Giant SQL Transaction

When external services are involved, a local database transaction cannot cover everything. A saga is a way to **manage consistency across multiple local transactions**, without promising instantaneous global atomicity.

## 36. Leases, Worker Crashes, and Fencing Tokens

A job processing system may assign work to worker A with a **lease** that expires after 30 seconds. If A pauses due to GC or host suspension, the lease can expire and worker B picks up the job.

~~~text
T0: A acquires lease version=10
T1: A pauses
T2: lease expires
T3: B acquires lease version=11
T4: B finishes processing
T5: A resumes and tries to write stale result
~~~

### 36.1. Lease Expiry Does Not Make A Vanish

A can still execute side effects even after the coordinator considers its lease expired.

### 36.2. Fencing Token

Issue a **monotonically increasing version** whenever a new owner takes over. The authoritative data store accepts writes only if the version is permitted, rejecting stale workers.

Example condition:

~~~sql
UPDATE jobs
SET result = $1,
    state = 'completed'
WHERE job_id = $2
  AND lease_version = $3
  AND state = 'running';
~~~

### 36.3. Tokens Must Be Checked by the Target System

Merely attaching a version to a message without the storage/payment provider validating it does nothing to block a stale owner.

### 36.4. Sequence Numbers Do Not Replace Idempotency

A worker can write the same event twice under a valid version; business constraints/dedup are still required for side effects that must not repeat.

## 37. Data Can Be Eventually Consistent

A successful write to service A may not immediately appear in a search index, cache, or read replica.

### 37.1. Retrying Reads Does Not Make Data Synchronize Instantly

A client issuing GET right after POST may see 404 from a read replica due to replication lag, even though the POST committed on the primary.

### 37.2. Polling with a Deadline

A client can poll status with reasonable backoff, stopping when:

- A terminal state is found.
- The deadline expires.
- An unrecoverable error is received.
- The user cancels.

### 37.3. Read-Your-Writes

If the business requirement demands users see what they just wrote, the system needs an appropriate read path guarantee: reading from primary, session consistency, version tokens, or a strategy fitting the DB/replication model.

### 37.4. Never Resend POST Just Because Replica GET Returned 404

A GET not seeing data yet does not prove the POST never happened. Always check **the authoritative source** before creating a new intent.

## 38. Clock Skew, Timestamps, and Distributed Deadlines

Machines have wall-clock differences of several milliseconds or more depending on the environment. Thus:

~~~text
Machine A reports 10:00:00.100
Machine B reports 10:00:00.080
~~~

A message from A to B can appear to “arrive before it was sent” if you only compare wall-clock timestamps.

### 38.1. Use Monotonic Time for Local Duration Measurement

In Python, **`time.monotonic()`** is more suitable for measuring elapsed durations within a process than subtracting wall-clock timestamps.

### 38.2. When Propagating Deadlines Across Services

If using an absolute timestamp, account for skew, transmit offset/remaining budget or recompute at each hop, and add appropriate reserves.

### 38.3. Timestamps Do Not Automatically Define Causal Order

To determine update ordering, you may need **versions, sequence numbers, Lamport clocks, vector clocks, or transaction ordering** depending on the system, rather than relying on clock time alone.

### 38.4. Retry Budgets Must Not Rely on “Server Clock Equals Client Clock”

When deciding how long to wait before retrying, the client manages its budget locally and respects server hints per contract; avoid uncalibrated cross-machine comparisons.

## 39. Python asyncio: Retry with Deadline and Jitter

The following example illustrates retrying **a read operation with no business side effects**. It must not be applied blindly to a payment POST.

Characteristics:

- Has an **overall deadline**.
- Has a **per-attempt timeout**.
- Caps the **number of attempts**.
- Retries only **selected transient errors**.
- Uses **full jitter** before the next attempt.
- Does not swallow asyncio **`CancelledError`**.
- Uses **monotonic time** via the event loop.

~~~python
import asyncio
import random

async def retry_read(
    operation,
    *,
    max_attempts=4,
    total_budget=2.0,
    attempt_timeout=0.5,
    base_delay=0.05,
    max_delay=0.4,
):
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")
    if total_budget <= 0 or attempt_timeout <= 0:
        raise ValueError("timeout must be positive")

    loop = asyncio.get_running_loop()
    deadline = loop.time() + total_budget

    for attempt in range(max_attempts):
        remaining = deadline - loop.time()
        if remaining <= 0:
            raise TimeoutError("Overall deadline exceeded")

        try:
            async with asyncio.timeout(
                min(attempt_timeout, remaining)
            ):
                return await operation()
        except (OSError, TimeoutError):
            if attempt == max_attempts - 1:
                raise

            remaining = deadline - loop.time()
            if remaining <= 0:
                raise TimeoutError("Overall deadline exceeded")

            cap = min(
                max_delay,
                base_delay * (2 ** attempt),
                remaining,
            )
            await asyncio.sleep(random.uniform(0.0, cap))

    raise AssertionError("Unreachable")

async def example():
    state = {"attempts": 0}

    async def read_only_remote_data():
        state["attempts"] += 1
        await asyncio.sleep(0.02)
        if state["attempts"] < 3:
            raise OSError("Transient connection error")
        return {"course_id": 42, "title": "CS"}

    result = await retry_read(read_only_remote_data)
    print(result)
    print("Attempts:", state["attempts"])

asyncio.run(example())
~~~

### 39.1. Expected Output

In this simulation, when the scheduler and deadline permit:

~~~text
{'course_id': 42, 'title': 'CS'}
Attempts: 3
~~~

Random wait intervals vary; do not rely on specific timing results as a guarantee.

### 39.2. Why Catch (OSError, TimeoutError)?

Only **errors considered transient in the example** are retried. When using a real HTTP client, also classify status codes and exceptions according to the library's API. Never retry every `Exception`.

### 39.3. asyncio Timeout Does Not Cancel Every Remote Effect

If an operation already sent a write command to the server before the local Task timed out, the backend may still proceed. Therefore this example is restricted to **read-only operations**; writes require an idempotency key.

### 39.4. Why Not Catch CancelledError?

A request canceled from upstream must be able to exit per policy. Catching all errors, swallowing cancellation, and retrying anyway can break deadlines/shutdown.

### 39.5. This Is Not Yet a Production HTTP Client

It lacks `Retry-After`, telemetry, circuit breakers, request hedging, per-tenant quotas, or a shared retry budget across multiple requests. The code only illustrates the core mechanism.

## 40. Retry-After and Signals from Downstream

When a service is overloaded, it may return HTTP **429** or **503** along with a `Retry-After` hint:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 2
Content-Type: application/json

{"error":"temporarily_unavailable"}
~~~

In the example, **Retry-After: 2** expresses a duration in seconds according to the header specification.

### 40.1. Two Common Formats

`Retry-After` can be **delta-seconds** or a valid **HTTP date** per specification. Clients must parse the format properly and handle abnormal values.

### 40.2. Retry-After Is Not a Guarantee of Success

The server provides a hint for when to retry; it does not guarantee that all resources will have recovered by then.

### 40.3. Combining with Deadlines

If the client has 500 ms left before its deadline but the server asks to wait 2 seconds, the client should not silently wait past the user-configured limit. It can terminate and show the status/option to retry later as a separate action.

### 40.4. Avoid All Clients Retrying Simultaneously

You can combine the `Retry-After` guidance with jitter/appropriate coordination, provided the minimum bound required by the application contract is respected.

### 40.5. A 429 Response Does Not Throttle Traffic by Itself

Clients that ignore `Retry-After` can still keep sending requests; the system needs **server-side admission control and rate limiting**, not just sending a header.

## 41. Hedged Requests: Reducing Tail Latency and Load-Amplification Risk

**Hedging** means sending an additional request to another replica if the first one is too slow, and using whichever valid response arrives first.

~~~text
T0: Send GET to replica A
T1: No response yet, send GET to replica B
T2: B returns valid result
T3: Client accepts B's result; cancels/ignores A per policy
~~~

### 41.1. Why Can It Reduce p99?

If one replica is abnormally slow while another is healthy, hedging can reduce tail latency.

### 41.2. Risks

- Increases the number of requests processed downstream.
- When the whole cluster is overloaded, hedging can worsen the overload.
- Two replicas may return different data under weak consistency.
- Canceling A does not mean A stops processing.
- For write commands, hedging can duplicate side effects.

### 41.3. When Should It Be Considered?

Typically only for **read-only/idempotent requests** with clear benefit where tail latency has been measured; you must have a **hedge budget**, concurrency limits, and a clear understanding of data consistency.

### 41.4. Hedging Is Not a Free Fallback

If a request has heavy database cost, duplicating the query can make both requests slower. Measure system-wide performance, not just one client's latency.

## 42. Timeouts Are Not a Perfect Failure Detector

Service A waits too long for service B and considers B “unresponsive”. B might have:

- Crashed.
- Paused for GC.
- Been processing very slowly.
- Been temporarily network-partitioned.
- Finished, with the response lost.

From **silence**, A cannot always determine accurately whether B is dead or merely slow in an asynchronous network model without strict latency bounds.

### 42.1. Failure Suspicion

Timeouts usually provide a **failure suspicion signal**, not proof of a remote node's internal state.

### 42.2. Heartbeats Also Have False Positives

A heartbeat failing to arrive on time can result from slow networks or scheduler pauses. Membership systems typically must accept a trade-off between **fast detection** and **false suspicion**.

### 42.3. Connection to Retries

Because execution outcomes are ambiguous, retries must use idempotency/dedup whenever the operation has side effects.

### 42.4. Connection to Leases and Fencing

If an owner is suspected of failing and replaced by a new owner, the old owner may still continue running. A **fencing token** at the authoritative data store protects against late writes from the old worker.

## 43. Backpressure Before Retrying

Suppose 500 requests/s hit a downstream service that can only process 300 requests/s. If the server queues every request and clients retry after waiting too long, incoming load can far exceed 500/s.

### 43.1. An Unbounded Queue Is Dangerous

Backlog tends to grow if arrival rate \(\lambda\) exceeds processing rate \(\mu\) over a sustained period:

\[
\Delta Q \approx (\lambda-\mu)\Delta t
\]

in a simple model with no drops and steady rates.

If \(\lambda=500/s,\mu=300/s\), the backlog can grow by about 200 items/s.

### 43.2. Combining Backpressure and Retry Budgets

- Bounded queues.
- Concurrency semaphores/pools.
- Payload size limits.
- Admission rejection before consuming excessive RAM.
- HTTP 429/503 and appropriate directives.
- Client-side backoff/jitter.
- Circuit breakers when dependencies degrade.
- Retry budgets at client, proxy, and service layers.

### 43.3. Increasing Timeouts Alone Solves Nothing

Longer timeouts can keep even more requests waiting in RAM while downstream throughput remains below the input rate.

### 43.4. Capacity Is a Physical Limit

No scheduling algorithm allows accepting infinite work in finite RAM when the arrival rate indefinitely exceeds the processing rate. You need throttling, capacity scaling, or durable buffering/rejection policies.

## 44. Consistency When Retrying Across Multiple Replicas

A system uses replicas for availability. However:

~~~text
Client -> replica A: write v10
Client -> replica B: immediate read -> may see v9
~~~

### 44.1. Reads and Writes Need a Consistency Contract

Some options:

- Read from primary after writing.
- Read-your-writes via session/version tokens.
- Quorum reads/writes suited to the replication algorithm.
- Accepting eventual consistency with polling/backoff.

### 44.2. Retrying GET Across Different Replicas

GET can be idempotent while two replicas return **different representations depending on timing and replication lag**. Idempotent does not mean responses must be identical.

### 44.3. Write Retries Must Reach the Authoritative Place

If multiple nodes accept writes independently, idempotency records and unique constraints must be coordinated under an appropriate consistency model. A key stored only in replica A's local cache may not help replica B detect duplicates.

### 44.4. Reconciliation

When data can temporarily diverge, the design needs rules for **comparing versions, reconciling, detecting duplicates, and resolving conflicts** per business logic.

## 45. Safety and Liveness: Two Distinct Goals

In distributed design:

- **Safety:** nothing bad happens—for example, never charging twice for the same payment intent.
- **Liveness:** valid work eventually makes progress or completes under suitable operating assumptions.

### 45.1. At-Most-Once Easily Trades Off Liveness

If you simply mark “key seen” and disallow retries, you avoid duplicates but risk losing work when a server crashes before the side effect.

### 45.2. At-Least-Once Easily Trades Off Safety Without Dedup

Retrying until completion reduces lost work under stable assumptions, but can apply a side effect multiple times.

### 45.3. Combining Them to Meet the Goal

- Bounded retries to improve completion chances.
- Idempotency to avoid repeated effects.
- Durable state to recover after crashes.
- Timeouts/deadlines to avoid waiting forever.
- Reconciliation to resolve ambiguous outcomes.

### 45.4. Do Not Promise Progress Under All Conditions

If the network is partitioned indefinitely or all storage fails, not every operation can be guaranteed to complete. Designs must state **failure assumptions and guarantee bounds**.

## 46. Observability: Measuring Retries and Ambiguous Outcomes

A system must track not only successful request counts, but also **an operation's journey across multiple attempts**.

| Metric | Meaning | Risk if abnormal |
| --- | --- | --- |
| **Initial request rate** | Rate of new intents | Overload from source |
| **Retry request rate** | Number of resends | Retry storm |
| **Attempts per operation** | Amplification factor | Too many retrying layers |
| **Timeout rate** | Fraction exceeding deadline | Slow backend/network failure |
| **Retry success rate** | Share of retries yielding success | Useless retries if low |
| **Idempotency dedup hit** | Rate of recognized duplicate requests | Excessive client resends |
| **Key/payload conflicts** | Key reused with different data | Client bug or abnormal behavior |
| **IN_PROGRESS age** | Time a record remains in progress | Stuck worker/broken lease |
| **Inbox duplicate rate** | Messages redelivered | ACK/broker/worker failure |
| **Outbox backlog age** | Delay in emitting events | Failing broker or insufficient workers |
| **p50/p95/p99 latency** | Attempt and operation latency | Tail latency |
| **Downstream saturation** | Connection/worker queues | Forming overload |
| **Compensation failure** | Failed compensation | Unconverged workflow |

### 46.1. Operation ID Differs from Attempt ID

An intent has a **fixed `operation_id`**, while each attempt has a **distinct `attempt_id`**. This lets logs/tracing distinguish one transaction retried three times from three independent transactions.

### 46.2. Tracing Across Services

Trace context can be propagated to observe the request chain, while the **idempotency key** retains its distinct business role. Do not equate trace ID with idempotency key if their scopes/lifecycles differ.

### 46.3. Do Not Log Sensitive Information

An idempotency key is not a credential by itself, yet it can relate to a transaction; tokens, card numbers, payment payloads, and personal data must be masked or omitted from logs per policy.

### 46.4. Track Unknown States

An operation in **UNKNOWN/RECONCILIATION_REQUIRED** needs metrics and operational procedures, not just logging it and hoping it resolves on its own.

## 47. Fault Injection: Testing the Hardest Moments

The most dangerous bugs usually hide at **commit and acknowledgment boundaries**.

### 47.1. Failure Matrix

| Injected failure point | What to verify |
| --- | --- |
| Before request reaches server | Valid retry produces one effect |
| After server receives, before transaction | Retry does not corrupt state |
| Mid-transaction before commit | Proper recovery/rollback |
| After commit, before HTTP response | Retry returns old result, creates no new effect |
| After DB commit, before event publish | Outbox allows continuation |
| After event publish, before mark sent | Consumer deduplicates duplicate event |
| After consumer commit, before broker ACK | Inbox prevents applying effect twice |
| Between lease expiry and old owner recovery | Fencing blocks stale writes |
| When key expires past retention yet old request arrives | Clear expiry policy and business protection |
| When downstream is overloaded | Retry budget/backpressure prevents OOM |

### 47.2. Tests Must Check Invariants

Do not only assert “client received 201”; verify:

~~~text
Number of orders created for same key = 1
Active seat reservation count matches business invariant
Number of successful charges for same payment intent = 1
Outbox/inbox state is consistent with business effects
No stale worker overwrote a newer result version
~~~

### 47.3. One Passing Test Run Is Not Enough

Execution schedules, timing, replication lag, and networks have many interleavings. Combine targeted tests, stress tests, concurrency tests, fault injection, and proven transactional designs.

### 47.4. Do Not Inject Failures Arbitrarily on Live Production Data

Crash/network partition or commit-failure tests can cause real side effects. Use staging, provider sandboxes, synthetic data, and proper isolation.

## 48. Distinguishing Client-Observed Errors from Business State

A system may have two state layers:

**Communication state:**

~~~text
RESPONSE_RECEIVED
TIMEOUT
CONNECTION_FAILED
CANCELLED_LOCALLY
~~~

**Operation state:**

~~~text
NOT_FOUND
ACCEPTED
RUNNING
SUCCEEDED
FAILED_FINAL
NEEDS_RECONCILIATION
~~~

### 48.1. Why Not Use a Single Success Boolean?

A client timeout when the operation already SUCCEEDED is a real occurrence. Storing **`success=false`** solely because of a timeout can display inaccurate data.

### 48.2. Status Lookup Endpoint

Example:

~~~http
GET /api/operations/op-123 HTTP/1.1
Authorization: Bearer <token>
Accept: application/json

~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"operationId":"op-123","state":"SUCCEEDED","resourceId":"order-981"}
~~~

### 48.3. Permission Checks

Never allow user A to look up status or receive responses belonging to user B merely by knowing the operation ID.

### 48.4. When an Operation Does Not Exist

**404** may mean the request was never recorded or simply does not belong to the user's scope, depending on the API. It is not by itself proof that **every side effect at an external provider never occurred**.

## 49. Designing Retries by Operation Type

| Operation | Handling on timeout | Primary protection mechanism |
| --- | --- | --- |
| GET course catalog | Bounded retry on transient error | Safe/idempotent, cache, deadline |
| GET private profile | Bounded retry; always authenticate | Authorization, deadline |
| PUT set configuration | Can retry with same payload | Idempotent semantics + `If-Match` under concurrency |
| DELETE a session | Can retry per contract | Resource identity, auth, response semantics |
| POST create order | Do not auto-create another intent | Idempotency key + durable result |
| POST charge payment | Verify when unknown | Payment intent/provider key/reconciliation |
| PATCH increment points +10 | Do not retry blindly | Operation ID + atomic dedup/transaction |
| Worker sending email | Retry by notification ID | Outbox, dedup if provider supports |
| Worker processing message | ACK after durable effect | Inbox dedup + transaction |
| Update remaining seats | Use conditional update/constraint | Atomicity at authoritative DB |
| Side-effect-free compute task | Retry with checkpoints if sensible | Bounded queue, version, resource budget |

### 49.1. Define Idempotency Scope

For example, `POST /calculate-sum` that writes nothing to the DB can be safely repeated mathematically, though it still consumes CPU. POST does not inherently guarantee idempotency in HTTP semantics; **a specific API** can be designed to be idempotent.

### 49.2. Do Not Equate Idempotency with Consistency

Repeating the same order key once or multiple times may yield one order, yet another user can still compete for the remaining seat. You need business constraints and concurrency control.

### 49.3. Combine with Load Modeling

Data-correct retries without an attempt limit can crash the system. Correctness and operability must be designed together.

## 50. Case Study: Course Enrollment in a Multi-Service System

A learning platform has the following components:

~~~mermaid
flowchart TD
    WEB["Web/mobile client"] --> API["Enrollment API"]
    API --> DB["Enrollment DB"]
    DB --> OUTBOX["Outbox table"]
    OUTBOX --> BROKER["Message broker"]
    BROKER --> PAYMENT["Payment worker"]
    BROKER --> NOTIFY["Notification worker"]
    PAYMENT --> PROVIDER["Payment provider"]
    NOTIFY --> EMAIL["Email service"]
    API --> STATUS["GET operation status"]
~~~

### 50.1. Learner Submits a Request

The client generates a stable **`client_request_id`** and calls `POST /enrollments` with user identity, `courseId`, and idempotency key.

### 50.2. API Validates and Records Intent

Inside a single DB transaction:

1. Authenticate/authorize the learner.
2. Validate payload and authoritative course information.
3. Recognize the key if the request was already processed.
4. Enforce seat/non-duplication constraints if business rules require.
5. Create the enrollment in `PENDING`/`RESERVED` status.
6. Write an outbox event with a stable ID.
7. Save the idempotency result and COMMIT.

### 50.3. What Does the API Return?

If the enrollment has met creation requirements, it may return **201 Created**. If a payment/grading workflow has not finished yet, it may return **202 Accepted** with an operation ID and tracking endpoint. The choice depends on the **business contract**, not a rule that anything async must return 202.

### 50.4. When the Client Times Out After Commit

Retrying with **the same key** receives the stored resource/operation back. No second enrollment is created.

### 50.5. Payment Worker Processes the Event

The worker receives the event and uses a provider idempotency key tied to the enrollment/payment intent; the processing outcome can be recorded in a DB transaction and emit follow-up events via the outbox.

### 50.6. When the Broker Redelivers the Event

Inbox dedup prevents the worker from reapplying local business effects; the provider key prevents duplicate charges within the scope supported by the provider.

### 50.7. When State Is Unknown

The API displays **PENDING/VERIFYING**, and a worker/reconciliation job queries the payment provider by its stable ID. Never automatically create a new payment request.

### 50.8. When Notification Delivery Fails

The notification outbox allows independent retries, while an enrolled/paid learner is not canceled just because an email has not arrived yet, unless business rules specify otherwise.

### 50.9. Load Constraints

- Bounded ingress/queues.
- Bounded DB connection pools.
- Max attempts and retry budget.
- Backoff/jitter for the provider.
- Cap on in-flight payment calls.
- Metrics for PENDING age, outbox backlog, and reconciliation errors.

### 50.10. Case Study Takeaway

Preventing duplicates is not just an API header. It is **end-to-end identity and durable state** across every retryable boundary.

## 51. Common Misconceptions

| Misconception | Problem | Accurate understanding |
| --- | --- | --- |
| “Timeout means the server didn't run it” | Response may be lost after commit | Operation state is unknown |
| “Retries always improve reliability” | Can amplify load and repeat effects | Error classification + budget + idempotency |
| “Sleep 1 second and retry is enough” | Thundering herd and deadlines | Backoff + jitter + caps |
| “Setting timeout=1 guarantees the call finishes in 1s” | Libraries have multiple timeout types | Read the contract; use an overall deadline |
| “Retry every HTTP 500” | Side effects may already be committed | Check operation semantics |
| “POST can never be retried” | Can use an idempotency key | Design and publish the contract |
| “PUT is idempotent so updates aren't lost” | Two different payloads can race | Use `If-Match`/version |
| “Idempotent means byte-identical responses” | Effect is the primary scope | Response follows contract |
| “Idempotency key is an auth secret” | Keys can be guessed/leaked | Auth + scope + authorization |
| “Changing the key per attempt is safer” | Creates a new intent | Keep the key for the same operation |
| “Checking key before insert is enough” | TOCTOU race | Unique constraint + transaction |
| “Unique dedup row protects external APIs” | External side effects sit outside the transaction | Outbox/provider idempotency |
| “Broker ACK means DB committed” | Two separate transactions | ACK after durable effect |
| “At-least-once means once” | Messages can be redelivered | Inbox/dedup |
| “Outbox never publishes duplicates” | Crash after publish before mark-sent | Consumers must be idempotent |
| “Exactly-once framework covers email too” | External effects are out of scope | Check the scope of guarantees |
| “Lease expiry stops the old worker” | Worker may only be paused | Fencing token at target |
| “Two different idempotent requests won't conflict” | Idempotency applies to the same request | OCC/transactions/ordering |
| “GET 404 on replica means POST didn't commit” | Replication lag | Check authoritative state |
| “Passing absolute deadlines across machines is always exact” | Clock skew | Remaining budget/adjustments |
| “Just raising timeouts fixes overload” | Backlog and in-flight work grow | Backpressure/admission control |
| “Happy-path tests suffice for payments” | Bugs occur at commit/ack boundaries | Fault injection + reconciliation |
| “Having an ID means every service dedups automatically” | Needs implementation at each layer | Preserve identity and validate |
| “Transaction succeeded = email sent” | Different boundaries | Outbox/retries and observability |

## 52. Practice Exercises

### Exercise 1 — Timeout with Unknown Outcome

A client sends a POST to create an order and times out after two seconds. State three possible server states that the client cannot distinguish from the timeout alone.

### Exercise 2 — Timeout Types

Distinguish **connect timeout**, **read timeout**, and **end-to-end deadline**. Why does setting 1 second for a socket read not always guarantee the entire request finishes within one second?

### Exercise 3 — Overall Deadline

A request has a 1.5-second deadline; the first attempt took 600 ms and waited 200 ms for backoff. Ignoring overhead, how much budget remains for the next attempt?

### Exercise 4 — Exponential Backoff

With \(d_0=100\) ms and a cap of 800 ms, give the sequence of backoff caps for the first five wait intervals.

### Exercise 5 — Jitter

Why can 1000 clients all waiting exactly 1 second be dangerous? What does full jitter change?

### Exercise 6 — Retry Amplification

The Gateway retries up to three attempts, service A retries up to two attempts, and service B retries up to four attempts. In the worst case assuming all layers retry independently, how many calls can reach the deepest layer from one original request?

### Exercise 7 — Mathematics of Idempotency

Prove by example that **set(flag,true)** is idempotent and **increment(counter)** is not idempotent.

### Exercise 8 — Safe and Idempotent

How do GET, PUT, and POST differ in terms of safe/idempotent in HTTP? Why can two DELETE responses differ while the operation remains idempotent?

### Exercise 9 — Reusing a Key with the Wrong Payload

A client sends key K with `courseId` 42 and then sends key K again with `courseId` 99. What should the server do? Why is a fingerprint needed?

### Exercise 10 — Race in Check-Then-Insert

Two concurrent requests with key K both read that no record exists, and then both create an order. Why does simply doing “SELECT first then INSERT” fail to prevent duplicates?

### Exercise 11 — Transactions and Crashes

A transaction writes an order and an idempotency result together. The server crashes right after COMMIT, before returning the response. What behavior should a retry with the same key have?

### Exercise 12 — Retention

The server deletes idempotency keys after one hour, but the client still retries after three hours. What is the risk and what mitigations exist?

### Exercise 13 — Inbox Dedup

A consumer committed DB changes but crashed before ACKing the broker. When the broker redelivers, how do we avoid reapplying the effect?

### Exercise 14 — Outbox

Why is writing an event to the outbox in the same transaction as the order better than committing the order and publishing directly? Does an outbox guarantee that duplicates are never published?

### Exercise 15 — Exactly-Once

A streaming framework guarantees exactly-once in internal state, but the handler calls an email API. Can we claim the email is sent exactly once?

### Exercise 16 — Leases and Stale Workers

Worker A holds lease v10 and pauses, worker B gets v11 and finishes writing, and A wakes up to write its result. What mechanism stops A from corrupting B's result?

### Exercise 17 — Replica Lag

A client succeeds with POST on the primary, then immediately gets 404 on a GET from a read replica. Should it send a new POST with a different key? Explain.

### Exercise 18 — Retry Storm

A dependency processes 300 requests/s but receives 500 requests/s. Clients timeout and retry immediately. Name three mechanisms to curb the overload loop.

### Exercise 19 — Payment Timeout

A payment provider may have already charged the card even though the client never received a response. What identifiers and verification steps are needed before retrying?

### Exercise 20 — End-to-End Design

A learning platform receives enrollment requests, processes payments via a provider, and sends emails. Propose timeout/retry, idempotency, transaction, outbox/inbox, user-facing status mechanisms, and at least four monitoring metrics.

## 53. Solution Hints

**Exercise 1.** The request may not have reached the server yet; the server may still be processing; the server may have COMMITted but the response was lost. A timeout does not distinguish these three states.

**Exercise 2.** Connect timeout bounds establishing the connection, read timeout bounds waiting to receive data per the API, and overall deadline bounds the entire workflow including stages/retries. Some libraries use a per-read timeout rather than total end-to-end time.

**Exercise 3.** \(1500-600-200=700\) ms remaining, before overhead and reserves. The next attempt timeout should not exceed the remaining budget.

**Exercise 4.** Wait caps: **100, 200, 400, 800, 800 ms** following \(d_k=\min(800,100\cdot2^k)\).

**Exercise 5.** Clients resending simultaneously create a **thundering herd**, hitting the backend with a new burst. Full jitter spreads the wait randomly across \([0,c_k]\), desynchronizing retry timestamps.

**Exercise 6.** Up to \(3\times2\times4=\mathbf{24}\) attempts can hit the deepest layer in the assumed worst-case model.

**Exercise 7.** Setting true twice yields true, matching doing it once. Incrementing \(x\mapsto x+1\) twice yields \(x+2\), differing from once \(x+1\).

**Exercise 8.** GET is safe and idempotent; PUT is not safe but is idempotent per method semantics; POST is not generally guaranteed idempotent. DELETE returning 204 first and 404 later can still preserve the effect “resource no longer exists” across calls.

**Exercise 9.** Return a conflict error per contract without creating a new enrollment. The fingerprint binds the key to a canonicalized payload/operation to detect improper reuse.

**Exercise 10.** There is a TOCTOU window: both see the key absent before either writes. A unique constraint and a transaction/business operation sharing an atomic scope are required.

**Exercise 11.** Since the order and result have already COMMITted, retrying with the same key must read back the saved result—e.g., returning the existing resource ID—**and not create a second order**.

**Exercise 12.** Early key deletion causes late retries to be treated as new operations, risking duplicates. Choose appropriate retention, bound client retries, and use business unique keys or authoritative operation IDs for long-term verification.

**Exercise 13.** Use `processed_events`/inbox with a unique `event_id` and apply the business effect in **the same DB transaction**. On redelivery, the key already exists so the local effect is skipped, followed by ACK per policy.

**Exercise 14.** Writing the outbox in the same transaction guarantees that when the order COMMITs, the event to publish exists for workers to continue. An outbox can publish duplicates if a crash happens after publishing and before marking sent, so consumers still need idempotency.

**Exercise 15.** No. The exactly-once guarantee only covers state/brokers/transactions supported by the framework; an external email API has its own side effects. You need a notification ID/provider-side idempotency or reconciliation.

**Exercise 16.** Use an **increasing fencing token/`lease_version`**, where the authoritative store accepts updates only when the version matches the current owner and valid state. Lease expiry alone does not stop A.

**Exercise 17.** No. The read replica may not have received the write yet due to replication lag. Query the primary/authoritative operation status or use read-your-writes; do not create a new intent merely because a replica has not seen it yet.

**Exercise 18.** Bounded queues/admission control; backoff with jitter and retry budgets; circuit breakers or rate limiting/concurrency caps. Capacity must be increased or load reduced if the 500 > 300 gap persists.

**Exercise 19.** Use a stable payment intent/order ID and **the same provider idempotency key** per contract; query provider status, reconcile against the local DB/webhooks, and only then decide on retry. Never use a new key for the same intent.

**Exercise 20.** The client creates an idempotency key for an enrollment attempt and calls the API with an overall deadline and bounded retries. The API uses a transaction/unique constraint to record the enrollment, idempotency result, and outbox. The payment worker uses inbox dedup/provider payment key, persists outcomes via DB transaction/outbox; the notification worker uses a notification ID and controlled retries. The client sees PENDING/VERIFYING/SUCCEEDED/FAILED or polls operation status after timeouts. Monitor timeout rate, attempts per operation, idempotency dedup hits, inbox duplicates, outbox age, payment reconciliation failures, p95/p99 latency, and saturation.

## 54. Practical Checklist

### Understanding the Failure Model

- [ ] Do you distinguish client-observed results from server-executed state?
- [ ] Do you account for the server committing successfully while the response is lost?
- [ ] Do you distinguish a timeout from cancellation or rollback?
- [ ] Do you recognize requests may pass through proxies, services, DBs, and brokers?
- [ ] Have you modeled worker crashes before and after ACK?

### Deadlines and Retries

- [ ] Is there an overall deadline, not just per-network-read timeouts?
- [ ] Does each attempt have a timeout capped by remaining budget?
- [ ] Is there an explicit list of retryable vs. non-retryable errors?
- [ ] Are there max attempts and a retry budget?
- [ ] Are backoff and jitter implemented?
- [ ] Is `Retry-After` respected when appropriate?
- [ ] Do you avoid uncoordinated retries across multiple layers?
- [ ] Is there a cap on concurrent in-flight retry requests?
- [ ] Do you avoid swallowing cancellation and retrying after a request is canceled?

### Idempotency

- [ ] Does one business intent use one stable key?
- [ ] Does a new intent get a new key?
- [ ] Does the key have an appropriate tenant/user/operation scope?
- [ ] Is the payload validated and fingerprinted per contract?
- [ ] Is a clear error returned when a key is reused with a different payload?
- [ ] Are unique constraints and transactions used to prevent races?
- [ ] Are results/resource IDs stored durably enough to replay on retry?
- [ ] Is there a strategy for handling concurrent requests with the same key?
- [ ] Is there sensible retention/expiry?
- [ ] Is authorization enforced even when replaying responses?
- [ ] Do business constraints complement deduplication?

### Message Brokers and Workflows

- [ ] Is the message ACKed after durable effects per protocol?
- [ ] Are inbox dedup and local effects in the same transaction whenever possible?
- [ ] Is the outbox record in the same transaction as the business change?
- [ ] Can consumers handle duplicate and late-arriving events?
- [ ] Are worker leases and stale writes/fencing controlled?
- [ ] Do external APIs have their own idempotency keys or a reconciliation path?
- [ ] Is there a compensation procedure if needed?
- [ ] Is at-least-once delivery distinguished from exactly-once effects?

### Operations and Testing

- [ ] Is there admission control/queue limits when downstream degrades?
- [ ] Are circuit breakers/bulkheads in place where appropriate?
- [ ] Are there metrics for timeouts, retries, dedup, reconciliation, and backlog age?
- [ ] Are there operation IDs and attempt IDs for tracing?
- [ ] Are there tests for crashes after commit and before response?
- [ ] Are there tests for publishing before ACK/mark sent?
- [ ] Are there tests for two requests with the same key arriving concurrently?
- [ ] Are there tests for duplicate keys with different payloads?
- [ ] Are there tests for a worker whose lease expired coming back?
- [ ] Are there tests for replication lag and retry storms?
- [ ] Is there a recovery plan for operations with unknown outcomes?

## 55. Summary

A **timeout** does not mean the server has not processed the request; it only says the waiting side did not receive a result within the allotted time budget. **Retries** help overcome transient failures but can amplify load, increase latency, and repeat side effects. **Idempotency** allows the same intent to be resent without altering business effects in unintended ways.

A safe retry policy requires an **overall deadline, attempt limits, error classification, exponential backoff, jitter, and a retry budget**. A write API requires an **idempotency key with valid scope/payload, durable state, unique constraints, and transactions**; if side effects extend outside the same database, it also requires **outbox/inbox, provider idempotency, workflows, and reconciliation**.

The semantics **at-most-once**, **at-least-once**, and **effectively-once** must be understood within their concrete scopes. A broker can redeliver a message; a worker can crash before ACK; a payment can succeed even if the response is lost; and an expired lease does not stop an old worker from running. Correctness requires combining **operation identity, transactions, versions/fencing, state synchronization, and fault testing at hard-to-observe boundaries**.

In applications requiring durability, the operating system, network, and database all participate in the execution path. Yet each layer has its own contract: an HTTP timeout does not roll back a transaction, a DB commit does not guarantee an email was sent, and an idempotency key does not enforce deduplication by itself unless the server implements the corresponding state storage mechanism.

The question to always ask is: **“If the request is executed but the answer is lost, who will know the true state, how will retries be recognized, which effects could be duplicated, and by what mechanism will the system recover without creating extra side effects?”** Clearly answering those questions is the foundation for building reliable distributed systems when networks are slow, servers fail, and work is resent.
