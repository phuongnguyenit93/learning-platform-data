# Timeouts, Retries, and Unknown Outcomes Under Network Failures

A learner clicks **Submit**. The browser sends the request to the server. A few seconds later, the screen says: “Request timed out, please try again.” The learner clicks again, and the system records **two submissions**, even though the learner only meant to submit once. In another scenario, a payment app displays “No response,” yet the money **was already transferred**. Those outcomes are not necessarily caused by broken TCP or faulty arithmetic. The root issue is that **a sender cannot know for certain what happened on the receiver merely because no response arrived**.

Three central questions of this lesson:

1. What does a **timeout** prove, and what does it *not* prove?
2. Does **retrying** a request recover safely, or does it trigger a second side effect?
3. When an outcome is genuinely **unknown**, how do we design protocols, data states, and reconciliation so the system stays correct?

This topic connects **networks and the Internet** directly to **algorithmic logic, program state, concurrency, databases, transactions, and distributed systems**. In **COMPUTER_SCIENCE_FUNDAMENTALS**, we do not merely ask “can packets travel?”, we also ask: “**which business invariants must hold even when packets or responses are lost?**”

One theme runs through the entire lesson:

> **Receiving no response does not mean the operation did not execute. Separate client-observed failures from authoritative server state.**

Examples use Python 3 alongside HTTP and SQL sketches. Whenever code is an **illustrative model** rather than production implementation, the text states so explicitly. URLs like `https://learn.example.org` are illustrative domain names only.

After this lesson, you will be able to:

- Distinguish **lost request**, **lost response**, **slow server**, **server crash**, and **client-side deadline expiration**.
- Trace states **not sent / pending / confirmed / rejected / unknown**.
- Understand the exact guarantees of **TCP ACK, HTTP responses, database transaction commits, and message broker acknowledgments**.
- Choose bounded **timeouts, deadlines, exponential backoff, jitter, and retry budgets**.
- Distinguish **safe/idempotent HTTP methods** from **application-enforced idempotency semantics**.
- Design protocols using **request IDs, idempotency keys, unique constraints, and reconciliation queries**.
- Spot bugs such as **double charge, lost update, duplicate job, retry storm, stale status**, and **improper synchronization scope**.
- Design fault-injection tests that **deliberately drop responses after commit** and assert final invariants.

## 1. A Request Crosses Multiple Layers

Suppose a client sends an HTTP request to mark lesson progress:

~~~http
POST /api/lessons/CS-101/complete HTTP/1.1
Host: learn.example.org
Content-Type: application/json

{"learner_id":"L-42","attempt_id":"A-317"}
~~~

When running over HTTPS with HTTP/1.1 or HTTP/2 on TCP, the conceptual path is:

~~~text
Client application
     |
     | create HTTP request
     v
HTTP client / TLS / TCP
     |
     | bytes, TCP segments, IP packets, link frames
     v
Network / routers / proxies
     |
     v
Server TCP/TLS/HTTP stack
     |
     | parse, authenticate, invoke handler
     v
Application logic
     |
     | check permissions, record result
     v
Database transaction
     |
     | commit / abort
     v
HTTP response
     |
     | travel back across the network
     v
Client reads response
~~~

### 1.1. Each Layer Has Its Own “Success” Milestone

| Milestone | What can be concluded | What does **not** follow automatically |
| --- | --- | --- |
| Send call returns | Some bytes were accepted by the local API per contract | Server received and processed them |
| TCP peer sends ACK | Bytes were acknowledged at TCP layer per protocol rules | Handler committed to the database |
| TLS decryption succeeds | Data is valid on the protected channel | Learner is authorized |
| HTTP handler starts | Request reached application logic | Processing completed |
| DB returns commit success to server | Transaction reached commit durability per DBMS guarantees | Client received the response |
| Client receives HTTP response | Client holds evidence of the app response | External side effects finished unless promised by API |

**TCP reliability** and **business correctness** are separate contracts. TCP retransmits segments to preserve a byte stream; it cannot ensure a financial transfer executes exactly once at the application level.

### 1.2. Data Loss Can Happen in Either Direction

~~~text
REQUEST:
Client  -------------------------------> Server

RESPONSE:
Client  <------------------------------- Server
~~~

When no response arrives, the client does not know whether the **request arrow broke** or the **response arrow broke**. Even if both paths work, the server might be **waiting on a lock or DB query** past the client's deadline.

### 1.3. Not All Apps Use the Same Stack

HTTP/3 commonly runs over QUIC on UDP rather than TCP like HTTP/1.1. RPC frameworks, queues, and WebSockets have their own framing and states. Yet the core problem of **unconfirmed side effects** remains identical.

### 1.4. Local Failures vs. Remote Failures

An error thrown before a single byte leaves the client differs from an error occurring after **some or all bytes have entered the network stack**. In many high-level APIs, however, the client **lacks conclusive proof** of how far the request traveled. Never infer “the send call threw an exception, so the remote handler never ran.”

## 2. Classifying Network and Execution Failures

To recover safely, separate **what actually happened** from **what the observer knows**.

### 2.1. Request Never Reached the Server

~~~text
Client ---- request ---- X             Server
          packet lost
~~~

The server never saw the request. If you could prove this happened, retrying would be the first execution. Usually, however, the client **cannot reliably tell this apart** from losing the response after execution.

### 2.2. Server Received Request and Is Still Running Slowly

~~~text
Client ---- request -----------------> Server
       (timeout)                        |
       client stops waiting             |
                                        +-- waiting on lock/DB
                                        +-- still executing
~~~

A client timeout does not automatically abort the server handler. The server may keep running to completion.

### 2.3. Server Committed, Then Response Was Lost

~~~text
Client ---- request -----------------> Server
                                       |
                                       v
                                    DB COMMIT
                                       |
Client <---------- X ---- response ----+
        response lost
~~~

This is the most dangerous scenario for a **non-idempotent** write. The client sees a timeout while server state has already changed.

### 2.4. Server Crashed Before Commit

The server may accept the request and begin work, then crash **before commit**. If no durable update happened, retrying may be needed. Yet a client experiencing only a timeout cannot safely assume a crash happened prior to commit.

### 2.5. Server Crashed After Commit, Before Sending Response

The server may commit and crash while building or writing the response. Upon restart, the database row persists even though the client never received confirmation. **Process restarts** do not retroactively roll back already committed work.

### 2.6. Proxy Timed Out While Backend Kept Running

~~~text
Client ------> Reverse proxy ------> Backend
                  |
                  +-- waited past limit
                  |
Client <----- HTTP 504
                                    Backend may still be
                                    processing or committing
~~~

An HTTP `504 Gateway Timeout` generally indicates the gateway/proxy **did not receive a timely upstream response** per its configuration. It does not prove the backend avoided side effects.

### 2.7. Definite HTTP Errors Still Require Reading the Contract

A `400 Bad Request` from an authoritative server can signify rejection **before any write** per API design. Conversely, seeing a `500` does not guarantee “nothing changed,” since an exception can fire **after** a side effect or while serializing the response.

**Classify errors by the application contract**, not blindly by HTTP status code ranges.

## 3. A Timeout Is the Waiter's Observation, Not a Verdict on the Peer

A **timeout** occurs when one entity has **waited past a configured limit** for an expected event. It expresses:

> “I did not observe completion within my allotted window.”

It does **not** express:

> “The remote side definitely never received the request and will never execute it.”

### 3.1. Same Input History, Two Different Realities

Suppose the client waits at most 2 seconds.

~~~text
Scenario A:
  t=0     send request
  t=0.1   request lost
  t=2.0   client times out
  server  never received it

Scenario B:
  t=0     send request
  t=0.1   server receives it
  t=0.5   server commits
  t=0.6   response lost
  t=2.0   client times out
  server  completed
~~~

From a client observing only “no response after 2 seconds,” **these two timelines are indistinguishable** from a timeout alone.

### 3.2. Giving Up Locally Does Not Rewrite the Past

The client choosing to **stop waiting** does not revert committed database transactions to uncommitted state.

### 3.3. Reducing Ambiguity with Protocol Evidence

Protocols can supply additional signals:

- Stable request IDs.
- Explicit “accepted” receipts.
- Status lookup endpoints.
- Durable records.
- Idempotent retries.

These signals **reduce uncertainty**; raw timeouts **never supply them**.

### 3.4. A Distributed Systems Insight

When network delays lack strict upper bounds, seeing no reply at time \(t\) can mean either **the peer failed** or **messages are merely delayed**. A timeout is an **operational suspicion and decision trigger**, not logical proof that remote processing stopped.

## 4. Timeout Types Often Lumped Under One Name

An HTTP client may enforce separate limits across stages.

| Type | Phase measured/bounded | Example |
| --- | --- | --- |
| DNS resolution timeout | Waiting for name resolution | Resolver fails to answer in time |
| Connect timeout | Establishing transport connection | Cannot connect to IP:port within limit |
| TLS handshake timeout | Completing security negotiation | Slow network or server during handshake |
| Write/send timeout | Writing bytes to local API | Socket cannot accept more data in time |
| Read/response timeout | Waiting for peer bytes/response | Backend stalls before headers/body |
| Idle timeout | Inactivity window | Idle keep-alive connection closed |
| Request timeout | Per-request limit in client/gateway | Bounds part or all of one request |
| Overall deadline | End-to-end cap for a logical action | Caps total time across retries |
| Server processing timeout | Server-side handler cap | Internal execution limit hit |
| Database statement/lock timeout | SQL or lock-wait limit | Contended transaction aborted |

Exact library parameter names vary widely. Some clients define **read timeout as maximum idle gap between bytes** rather than total body download time; others define a **total timeout**. Never read `timeout=5` and assume it always covers **DNS + connect + TLS + reading the full body** in every library.

### 4.1. Connect Timeout

Failures during TCP connection setup can happen before the client writes an HTTP request. On a **fresh TCP connection** where the API guarantees no application bytes left, side-effect risk is clear. With connection pooling, proxies, automatic client retries, or reused sockets, verify **the exact guarantees of your library**.

### 4.2. Write Timeout

Sending large request bodies can span multiple writes. A mid-stream write timeout does not prove the remote side saw zero **prefix bytes**. If the server streams incoming payloads, processing may already have begun; systems must define when a **complete request is accepted** and when side effects start.

### 4.3. Read Timeout

A read timeout occurring **after the client sent the request** creates an **unknown side-effect** outcome—especially hazardous for placing orders, transferring money, and submitting exams.

### 4.4. Idle Timeout

A keep-alive connection closed due to idleness **does not imply an active in-flight request failed**. With connection pools, distinguish whether an error happened **before or after dispatching a new request**.

### 4.5. Proxy and Server Timeouts Can Differ

~~~text
Client deadline:     5 seconds
Proxy upstream:      3 seconds
Server handler:     10 seconds
DB statement:        8 seconds
~~~

These numbers are illustrative. If the proxy returns `504` at second 3, the server can keep running up to second 10 unless there is **cancellation propagation** that the server honors.

### 4.6. Timeouts vs. Deadlines

- **Timeout:** a relative duration for one phase or wait, e.g., “wait up to 2 seconds from now.”
- **Deadline:** an absolute completion cutoff for a logical action, e.g., “finish before monotonic timestamp T.”

Across retries, an **overall deadline** prevents each attempt from grabbing a fresh budget and stretching total wait times excessively.

## 5. Request States: You Need `UNKNOWN`

Many programs fail because they model only two states:

~~~text
SUCCESS
FAILED
~~~

Under network errors, however, the client may not know whether the remote side executed. A sounder state model:

~~~text
         +-----------+
         | NOT_SENT  |
         +-----+-----+
               |
               | begin sending
               v
         +-----------+
         |  PENDING  |
         +-----+-----+
               |
       +-------+----------+----------------+
       |                  |                |
  confirmed response  explicit reject  timeout / connection lost
       |                  |                |
       v                  v                v
  +-----------+     +------------+    +-----------+
  | CONFIRMED |     | REJECTED   |    |  UNKNOWN  |
  +-----------+     +------------+    +-----+-----+
                                          |
                                 lookup / safe retry
                                          |
                                          v
                                determine true state
~~~

### 5.1. `UNKNOWN` Is Not `FAILED`

`UNKNOWN` means **we lack conclusive evidence of the final outcome**. UI should not tell users “you haven't submitted yet” when the server may already have committed.

### 5.2. `UNKNOWN` Is Not `SUCCESS` Either

Never report “payment succeeded” merely because the request left the client. Wait for **authoritative confirmation** from the service or transaction state.

### 5.3. Server Truth Can Be Clearer Than Client Knowledge

~~~text
Client state: UNKNOWN
Server state: COMMITTED
Database state: row already exists
~~~

There is no contradiction among these three lines. `UNKNOWN` describes **what the client knows**, not **the single underlying truth of the system**.

### 5.4. Model States vs. HTTP Codes

A `202 Accepted` response normally states the request was accepted **for processing**, not that work finished. The API might return `202` with an `operation_id` and status endpoint like `GET /operations/{id}`.

Do not conflate `202` with `CONFIRMED_COMMITTED` if business execution is still asynchronous.

### 5.5. Local Cancellation Can Still Leave `UNKNOWN`

Even if the client closes the socket or cancels an async task, the server may still finish. A local `CANCELLED_LOCALLY` state can still map to business outcome **UNKNOWN** until reconciled.

## 6. Matrix of Server Reality vs. Client Observation

Suppose the operation is “create a submission.” Consider each case:

| Server reality | What the client sees | Safe conclusion |
| --- | --- | --- |
| Never received request | Timeout | Safe to resend with the same ID |
| Received, not yet committed | Timeout | **UNKNOWN**; may still commit later |
| Committed successfully | Valid confirmation response | Per contract, completion is evidenced |
| Committed successfully | Response lost, timeout | **UNKNOWN** at client |
| Transaction rolled back | Explicit contract failure response | Evidence that this attempt failed |
| Server crashed before commit | Connection reset | Depends on evidence/transactions; don't overclaim globally |
| Server crashed after commit | Connection reset | **UNKNOWN** at client |
| Proxy returns `504` | HTTP error response | Upstream may still have caused side effects |

### 6.1. “Attempt Failed” and “Operation Failed” Are Distinct Claims

A **network/delivery attempt** can fail while the **business operation** succeeded. If a retry constructs a brand-new operation instead of re-identifying the original one, the client can accidentally **execute the work twice**.

### 6.2. The Right Unit to Identify Is the Logical Operation

Example:

~~~text
Logical operation: "submit attempt A-317"
    |
    +-- Network attempt #1: timeout
    |
    +-- Network attempt #2: timeout
    |
    +-- Network attempt #3: receives result
~~~

All three network attempts represent **three transmissions of one logical operation**, not three separate submissions, provided protocols and idempotency work properly.

### 6.3. Never Infer Outcomes from Elapsed Silence

Even 30 seconds without a response does not prove “it never committed.” Elapsed time may shift operational probabilities, yet correctness demands querying an authoritative state source.

## 7. What Is Retrying and When Should You Retry?

**Retrying** re-attempts an action after a previous attempt failed to yield a usable outcome. Retries boost availability when failures are **transient**:

- Dropped packets or reset connections.
- Temporary server/queue overload.
- Transient DNS or connection glitches.
- Transaction serialization conflicts permitted to rerun under contract.

Retries cannot fix **permanent configuration or logic errors**:

- Malformed request schema.
- Insufficient permissions.
- Nonexistent target resource.
- Invalid signature or revoked token (unless refreshable per auth flow).
- Business constraint violations without retry semantics.

### 7.1. Retries Create Concurrent Execution Schedules

~~~text
Request #1: client sends --------> server processes
Client waits ---> timeout
Request #2: client sends --------> server processes again?
~~~

If attempt #1 has not stopped, attempt #2 can **overlap concurrently** with attempt #1. This creates a **concurrency race**, not clean sequential execution after the first try finished.

### 7.2. Two Different Kinds of “Retransmission”

- **TCP retransmission:** TCP recovers unacknowledged bytes within the same byte stream per TCP rules.
- **Application retry:** application code or an HTTP client initiates a **new request**, possibly over a different connection.

Proper TCP retransmission does not invoke HTTP handlers twice because TCP deduplicates bytes within the stream. By contrast, **application retries** can cause two valid HTTP requests to **both run**, unless application deduplication prevents it.

### 7.3. Retrying Is Not “Resend POST on Every Timeout”

Before retrying, ask:

1. Could this error be transient?
2. Is the action **idempotent** or protected by deduplication?
3. Do we still have **time budget and attempt quota**?
4. Did the server ask us to wait via `Retry-After` or signal overload?
5. If the first attempt already committed, what happens if we resend?

### 7.4. Don't Mask Configuration Bugs with Infinite Retries

An unauthorized token will not magically gain permissions on the 1,000th try. Endless retries waste load, burn quota, and obscure root causes.

## 8. Idempotency: Retrying Without Multiplying Effects

An operation \(f\) is **idempotent with respect to observed state** when applying it multiple times produces the same net effect as applying it once:

\[
f(f(S))=f(S).
\]

### 8.1. An Idempotent Example

~~~text
set lesson.completed = true
set lesson.completed = true
=> completed stays true
~~~

If the contract cares only about the final Boolean flag, repeating the assignment on the same resource does not make it “completed twice.”

### 8.2. A Non-Idempotent Example

~~~text
lessons_completed += 1
lessons_completed += 1
=> counter increments twice
~~~

If the learner finished just one lesson, retrying corrupts the counter.

### 8.3. Idempotency Must Define Its Scope

Setting `completed=true` might be idempotent for **that Boolean column**, yet if the handler also:

- Sends an email.
- Awards bonus points.
- Appends a history event.
- Fires a webhook.

then the **overall business side effects** are not idempotent. Never inspect only a single database column when judging idempotency.

### 8.4. Idempotency Does Not Mean “Code Executes Only Once”

A server may **receive the same request repeatedly** and even run parsing/auth multiple times, while guaranteeing meaningful side effects apply **according to contract**. Business-level “exactly once” usually comes from identification and deduplication, not from a magical network that never duplicates messages.

### 8.5. Idempotency Differs from Commutativity

Two individually idempotent operations need not **commute**:

~~~text
set status = "OPEN"
set status = "CLOSED"
~~~

Repeating either alone is safe, yet swapping their order changes the **final state**. When multiple writers modify state, you also need **ordering, versioning, or concurrency control**.

## 9. HTTP Methods and Retryability

HTTP defines method semantics around **safe** and **idempotent**. Distinguish protocol definitions from how a given API happens to be implemented.

| Method | Safe under standard HTTP semantics? | Idempotent under method semantics? | Retry note |
| --- | --- | --- | --- |
| `GET` | Yes | Yes | Never design GET to trigger state-changing business side effects |
| `HEAD` | Yes | Yes | Like GET without response body per HTTP rules |
| `OPTIONS` | Yes | Yes | Queries communication options depending on context |
| `PUT` | No | Yes | Sets/replaces resource state per contract; secondary effects still matter |
| `DELETE` | No | Yes | Deleting same resource repeatedly reaches same desired end state; statuses may differ |
| `POST` | Not by default | Not by default | Usually needs operation ID / idempotency key when side effects exist |
| `PATCH` | Not by default | Not by default | Can be idempotent only if patch format/operation is designed that way |

### 9.1. Safe Does Not Mean “Zero Physical Effects”

A `GET` can still write access logs, increment metrics, or populate caches, because those are **not client-requested business state changes** under safe semantics. Never build `GET /transfer?amount=100` to move money and claim “GET is safe so retries are harmless.”

### 9.2. Idempotent Methods Need Not Return Identical Statuses

For instance, the first `DELETE /files/42` might return `204`, while a second returns `404` per API design. If the resource ends up **absent**, deletion remains idempotent even though response codes differ.

### 9.3. `POST` Can Be Engineered to Be Idempotent

~~~http
POST /submissions HTTP/1.1
Host: learn.example.org
Idempotency-Key: op-A-317
Content-Type: application/json

{"attempt_id":"A-317","answers":["A","C"]}
~~~

The header and value show an **API contract example**—no HTTP server automatically deduplicates merely because that header appears. The server must **persist records, verify payloads, coordinate concurrency, and replay outcomes** by design.

### 9.4. `PATCH` Depends on the Update Operation

Two flavors:

~~~text
PATCH: set completed = true         (can be idempotent)
PATCH: increment completed_count    (not idempotent)
~~~

Never decide retryability solely from the word `PATCH`.

### 9.5. “Retryable” Also Depends on Error Type and Deadlines

`GET` is idempotent, yet retrying 100 times against an overloaded server is **bad operational behavior**. Conversely, `POST` can be safely retried when the API enforces an idempotency key and budget remains. **Idempotency enables correctness, not the whole retry policy.**

## 10. Idempotency Keys and Operation Identity

An **idempotency key** is an identifier supplied by client/protocol meaning: “All these transmissions belong to **the same logical action**.”

~~~text
Logical operation: submit attempt A-317
  Idempotency-Key: k-317
      |
      +---- HTTP attempt #1 -> timeout
      |
      +---- HTTP attempt #2 -> same key, same meaning
      |
      +---- HTTP attempt #3 -> same key, same meaning
~~~

The server must recognize all three transmissions as **one intended request**, not three separate submissions.

### 10.1. Mint Keys at the Right Moment

Generate the key **once when the user initiates the logical operation**, and hold it steady across retries. Never mint a fresh UUID **on each retry** if deduplication is the goal:

~~~python
import uuid

# One ID per logical operation, constant across retries.
operation_id = str(uuid.uuid4())

for attempt_number in range(1, 4):
    # Real HTTP code attaches the same operation_id to every attempt.
    print(attempt_number, operation_id)
~~~

This snippet illustrates ID creation only; it **does not send HTTP requests**. Real clients should persist the key across page reloads or crashes if recovery is needed.

### 10.2. Identifiers Are Not Secrets

A random UUID has negligible collision probability when generated properly, yet it is **not authentication or authorization**. The server must still verify caller identity, submission rights, and permission to read `operation_id`.

Never treat “knowing an operation ID” as proof the caller may view private results.

### 10.3. Key Scope

Keys can be scoped by:

\[
(\text{tenant},\text{user},\text{operation type},\text{key})
\]

or another API-defined boundary.

Storing bare keys globally without tenant/user scope risks collisions between callers or leaking another user’s response.

### 10.4. Same Key with Different Payloads

Example:

~~~text
POST #1:
  key = k-317
  answers = ["A", "C"]

POST #2:
  key = k-317
  answers = ["B", "D"]
~~~

The server must neither silently execute the second payload as a new operation **nor** blindly return the old cached response while ignoring the mismatch. A common policy:

1. Compute a **fingerprint of the meaningful payload** and endpoint context.
2. If the key is unseen, record the operation.
3. If the key exists and the fingerprint matches, return/query the same operation’s outcome.
4. If the key exists with a different fingerprint, return a **conflict** per contract, e.g., HTTP `409 Conflict`.

No universal JSON canonicalization fits every API; define explicitly **which fields matter, their types, and normalization rules**.

### 10.5. In-Memory Response Caches Cannot Replace Durable State

A server can store **HTTP status, response body, and operation state** for replay. Yet caching only in one worker’s RAM fails when a retry lands on a **different worker**. Important operations need authoritative shared durable storage with proper synchronization.

### 10.6. Key Lifecycle and Retention Window

Keys cannot accumulate forever without capacity planning. APIs should publish:

- How long keys are retained.
- Whether retries after expiration remain protected from duplicate effects.
- How long clients should preserve operation IDs.
- Whether long-lived reconciliation endpoints exist by business ID.

If a key expires while a client still retries or old messages redeliver, deduplication **breaks down**. Financial or grading workflows typically rely on **durable business identifiers** and constraints beyond temporary cache TTLs.

## 11. Server-Side Operation State Machine

Deduplication protocols require defining **server-side states**, not just accepting a header.

~~~text
                  +----------+
                  | ABSENT   |
                  +----+-----+
                       |
                       | accept key & create valid record
                       v
                  +----------+
                  | PENDING  |
                  +----+-----+
                       |
            +----------+-----------+
            |                      |
            v                      v
      +-----------+          +-----------+
      | COMPLETED |          | REJECTED  |
      +-----------+          +-----------+

On retryable failures:
  PENDING -> PENDING (reassign worker/lease)
Or:
  PENDING -> FAILED_RETRYABLE -> PENDING
~~~

### 11.1. `ABSENT`

No record exists for the key **within lookup scope**. Absence does not universally prove the operation never existed: the key might have **expired per retention**, or a replica might lag behind. Critical paths must specify authoritative lookup sources and retention windows.

### 11.2. `PENDING`

The server has recorded the operation and may be executing it. A retry with the same key must not create a second business record. The server may:

- Return an “in progress” response such as `202`.
- Wait briefly within bounds for the prior run to finish.
- Direct clients to poll `GET /operations/{id}`.

Which option applies is an **application contract**, not built-in HTTP behavior.

### 11.3. `COMPLETED`

The operation reached the **API-defined completion milestone**—for instance, saving a submission durably in the DB. Retries with the same key should return the **same meaningful result** without repeating side effects.

If state can evolve later through subsequent edits, separate the **initial submission receipt** from **current entity state**.

### 11.4. `REJECTED`

Requests can fail permanently due to missing permissions, rule violations, or bad payloads. Decide explicitly whether rejections are **recorded under the key** or exempt from caching, as that governs whether users can fix inputs and retry.

### 11.5. `FAILED_RETRYABLE`

An operation may hit a transient processing error and allow retrying. Yet if an **external step might already have run**, you cannot simply flip back to `PENDING` and re-run everything blindly without risking duplicate effects.

### 11.6. Stuck `PENDING` States

If a worker crashes right after recording `PENDING`, the row could remain stuck forever unless recovery exists. Pick suitable mechanisms:

- Bounded leases and work reclamation.
- Authoritative queue/job status queries.
- Version-checked state transitions.
- Background reconciliation of aged `PENDING` operations.

Never treat `status = "PENDING"` as proof a live worker is actively running.

## 12. Deduplication Must Hold Under Concurrent Requests

A classic bug:

~~~python
# UNSAFE pseudocode under concurrent workers.
if not repository.exists(idempotency_key):
    perform_side_effect()
    repository.save_result(idempotency_key)
~~~

Two workers can **both observe the key missing**, then both run side effects before either saves the result.

### 12.1. Interleaving That Triggers Duplicates

~~~text
Worker A                     Worker B
--------                     --------
SELECT key -> absent
                             SELECT key -> absent
perform side effect A
                             perform side effect B
INSERT key
                             INSERT key -> conflict
~~~

Catching duplicates via a constraint **after the side effect** fails when side effects already executed before insertion.

### 12.2. Unique Constraints in Authoritative Storage

A conceptual table:

~~~sql
CREATE TABLE operations (
    tenant_id        VARCHAR(100) NOT NULL,
    operation_key    VARCHAR(100) NOT NULL,
    payload_hash     VARCHAR(128) NOT NULL,
    state            VARCHAR(40) NOT NULL,
    result_reference VARCHAR(100),
    PRIMARY KEY (tenant_id, operation_key)
);
~~~

This **illustrative schema** omits timestamps, locks/leases, security columns, and TTL rules. The unique constraint guarantees within transactions that **two rows sharing the same composite key cannot both commit** per DBMS rules.

### 12.3. Synchronized Record Claiming

Execution protocol:

1. Authenticate, authorize, and validate basic payload structure.
2. Attempt to create the operation row under the unique key **via an atomic DBMS transaction/primitive**.
3. Only the winning claim coordinates execution per policy.
4. If the key already exists, check fingerprint and status **without triggering new side effects**.
5. Recover cleanly if crashes/timeouts happen mid-flight.

**Contention must be resolved by the DBMS**, not assumed away because requests hit the same local process.

### 12.4. Distinguish “Claimed” from “Completed”

Inserting a `PENDING` row merely establishes that one worker/transaction **claimed the logical operation**. It does not prove business work committed. Never return “submission complete” solely upon inserting `PENDING`.

### 12.5. Transacting Alongside Business Data

When side effects modify the same database, a strong pattern commits:

- **Business records**.
- **Operation state**.
- **Receipt/response metadata**.

**within the same appropriate transaction**, preventing partial commits where one record persists while the other disappears.

### 12.6. SQL Sketch

~~~sql
-- Transaction PSEUDOCODE, not verbatim runnable SQL
-- across every DBMS dialect.
BEGIN;

-- Claim operation under unique constraint. If already present:
-- read state/fingerprint and handle replay or conflict.

-- Once claim ownership is established:
INSERT INTO submissions (attempt_id, learner_id, state)
VALUES (:attempt_id, :learner_id, 'SUBMITTED');

UPDATE operations
SET state = 'COMPLETED',
    result_reference = :attempt_id
WHERE tenant_id = :tenant_id
  AND operation_key = :operation_key;

COMMIT;
~~~

Real systems also handle **duplicate attempt IDs, isolation levels, aborts, authorization, constraints, and claim-vs.-completion races**. The sketch purely expresses **atomic commit inside one database**.

### 12.7. What If Side Effects Happen in Another Service?

A local database transaction cannot cover:

- Calling an external email provider.
- Charging an external payment gateway.
- Publishing events to a standalone broker.

Here you need **destination idempotency**, outbox/inbox tables, recovery state machines, or coordination protocols. Never claim “we wrapped it in `BEGIN/COMMIT` so external calls across the network are exactly once.”

### 12.8. When Clients Mint Different Keys for the Same Attempt

If clicking twice generates two distinct keys carrying the same `attempt_id`, you still need a **unique constraint on attempt ID** or equivalent business rule. Idempotency keys identify **individual requests**, not every domain invariant.

## 13. Authoritative Results and Reconciliation APIs

When the client is in `UNKNOWN`, the cleanest resolution is often **querying an authoritative status endpoint**.

### 13.1. A Two-Step API Pattern

~~~http
POST /submissions HTTP/1.1
Host: learn.example.org
Idempotency-Key: op-A-317
Content-Type: application/json

{"attempt_id":"A-317","answers":["A","C"]}
~~~

Followed by reconciliation:

~~~http
GET /operations/op-A-317 HTTP/1.1
Host: learn.example.org
Accept: application/json
~~~

Illustrative response:

~~~json
{
  "operation_id": "op-A-317",
  "state": "COMPLETED",
  "result": {
    "attempt_id": "A-317",
    "submission_state": "SUBMITTED"
  }
}
~~~

This is an **illustrative contract**. Clients must be authenticated, servers must verify authorization on the operation, protect private fields, and set explicit TTLs and cache headers.

### 13.2. `PENDING` Does Not Mean `FAILED`

~~~json
{
  "operation_id": "op-A-317",
  "state": "PENDING",
  "retry_after_seconds": 2
}
~~~

Clients may **poll** within sensible limits. Aggressive polling adds unnecessary load; push/event channels can complement polling where appropriate.

### 13.3. Read Replicas Can Serve Stale State

If status lookups hit a **lagging read replica**, the replica may not reflect a newly committed row on the primary. Getting “not found” or `PENDING` from a lagging replica does not prove the commit failed.

For critical lookups, define clearly:

- What consistency level does the status endpoint provide?
- Is read-your-writes/session consistency supported?
- When is a state considered **final and authoritative**?
- How are replica-lag edge cases handled?

### 13.4. Never Reconcile with Arbitrary Reusable Request IDs

Keys must bind to **user/tenant, operation type, and meaningful payload**. If two distinct requests share one ID, reject conflicts cleanly rather than surfacing another caller’s record.

### 13.5. Keep Business Receipts Longer Than Retry Keys When Needed

Idempotency caches often expire after hours or days, whereas users query **actual submissions** months later. Separate:

- Idempotency keys for **deduplicating retries within a defined window**.
- `attempt_id`/business IDs for **long-term durable status**.

These related identifiers serve distinct lifecycles.

### 13.6. Reconciling Without a Status API

If an external vendor offers neither status queries nor idempotency, systems may have to:

- Check out-of-band statements or receipts.
- Wait for batch settlement files.
- Trigger manual reconciliation workflows.

You cannot manufacture proof of non-execution from a timeout **simply by adding more client retry loops**.

## 14. Classifying Errors to Decide Whether to Retry

Retry policies depend on **error nature plus operation semantics**, never status codes alone.

| Scenario | Potentially retryable? | Condition |
| --- | --- | --- |
| Transient DNS error | Maybe | Valid hostname/config, deadline remains |
| TCP connect timeout | Maybe | Request not sent, or operation is idempotent |
| Read timeout after writing POST | Not blindly | Requires idempotency / reconciliation |
| HTTP `408 Request Timeout` | Maybe | Check API contract and operation safety |
| HTTP `429 Too Many Requests` | Maybe | Honor `Retry-After`, quotas, backoff |
| HTTP `502/503/504` | Maybe | Safe only if operation tolerates re-execution; upstream may have processed it |
| HTTP `400` bad payload | Usually no | Fix payload first |
| HTTP `401/403` | Usually no | Fix auth/permissions rather than spamming |
| HTTP `404` | Depends on API | Do not assume transient |
| Transaction serialization failure | Often yes | Retry the **entire transaction** cleanly |
| Unique constraint violation | Depends on semantics | Often indicates prior duplicate succeeded; query state |
| Client passed overall deadline | No | Return appropriate state, reconcile if unknown |

### 14.1. HTTP Error Codes Do Not Undo Side Effects

Even when a proxy returns `503` or `504`, the upstream may have succeeded. Side-effecting actions remain safe to retry only under an **explicit deduplication contract**.

### 14.2. `Retry-After` as Coordination Signaling

HTTP defines `Retry-After` in scenarios like rate limits or unavailability as either:

- Seconds to wait, or
- An HTTP-date timestamp per specification.

Parse both forms safely, cap waits reasonably against the overall deadline, and reject negative or absurdly huge intervals so clients do not stall unpredictably.

### 14.3. Never Retry Bad Data

If `POST /submissions` returns “attempt permanently closed,” retrying automatically 10 times is pointless. Input/business rejections are not transient network faults.

### 14.4. Authentication Retries Must Avoid Loops

An HTTP client may refresh an expired token once per auth policy and resend. Yet when the server denies **business authorization**, looping token refreshes wastes load and risks security exposure.

### 14.5. Classify Errors by Outcome Certainty

Systems benefit from internal labels such as:

~~~text
DEFINITIVELY_NOT_APPLIED
APPLIED_AND_CONFIRMED
POSSIBLY_APPLIED
RETRYABLE_AFTER_BACKOFF
PERMANENT_REJECTION
~~~

These are **logical classifications** that can combine—for example, `POSSIBLY_APPLIED` requires idempotency before retry. They are not built-in TCP or HTTP status codes.

## 15. Exponential Backoff and Jitter

If many clients time out and retry **immediately**, an overloaded server gets hammered harder. **Backoff** reduces retry frequency; **jitter** desynchronizes retry timestamps.

### 15.1. Exponential Backoff

A basic formula:

\[
d_n=\min(d_{\max},d_0\,2^{n-1}),
\]

where:

- \(d_0\): base delay.
- \(d_{\max}\): delay cap.
- \(n\): retry attempt index, starting at 1.

Example with \(d_0=0.2\) s and cap 2 s:

| Retry # | Formula delay |
| ---: | ---: |
| 1 | 0.2 s |
| 2 | 0.4 s |
| 3 | 0.8 s |
| 4 | 1.6 s |
| 5 | 2.0 s |
| 6 | 2.0 s |

### 15.2. Why Jitter Matters

If 10,000 clients fail at 12:00 and all wait exactly 1 second, they all fire simultaneously at 12:00:01 in a **synchronized spike**.

One **full jitter** variant:

\[
d_n\sim\operatorname{Uniform}(0,\min(d_{\max},d_0\,2^{n-1})).
\]

Each retry picks a random delay between 0 and the exponential cap. Other variants like equal or decorrelated jitter offer different trade-offs; no single formula wins every workload.

### 15.3. Python Schedule-Calculation Snippet

~~~python
import random


def full_jitter_delay(
    retry_number: int,
    base_seconds: float = 0.2,
    cap_seconds: float = 2.0,
    rng: random.Random | None = None,
) -> float:
    if retry_number < 1:
        raise ValueError("retry_number must be >= 1")
    if base_seconds <= 0 or cap_seconds <= 0:
        raise ValueError("delays must be positive")

    source = rng if rng is not None else random.Random()
    upper = min(cap_seconds, base_seconds * (2 ** (retry_number - 1)))
    return source.uniform(0.0, upper)


fixed_rng = random.Random(42)
delays = [
    full_jitter_delay(n, rng=fixed_rng)
    for n in range(1, 6)
]
assert all(0 <= d <= 2.0 for d in delays)
~~~

This snippet sends nothing over a network and models only **delay calculation**, not a full retry framework. In real apps, bound retry counts early so huge exponents are avoided.

### 15.4. Max Attempts and Max Elapsed Time

A complete policy bounds:

- Maximum total attempts.
- Overall deadline / max elapsed duration.
- Sensible per-attempt timeouts.
- Retryable error classification.
- Backoff with jitter.
- Idempotency guarantees.

Never put an unbounded `while True` retry loop behind user-facing calls.

### 15.5. Backoff Does Not Replace Idempotency

Waiting 2 seconds before retrying reduces load, yet **never guarantees the previous try failed to commit**. Correctness under duplicate delivery belongs to **API/DB/business protocols**.

## 16. Overall Deadlines, Time Budgets, and Monotonic Clocks

Retries must still honor the **overall deadline of the logical operation**. Giving 5 retries 5 seconds each breaches an 8-second UX latency goal.

### 16.1. Budget Allocation Rule

Let:

\[
D=8\ \text{seconds}
\]

be the total budget. At retry \(i\), remaining time is:

\[
R_i=D-(t_i-t_0).
\]

Per-attempt timeout must not exceed \(R_i\), leaving room for cleanup or serialization if needed.

### 16.2. Monotonic Clocks

Measure elapsed durations with a **monotonic clock**, such as Python’s `time.monotonic()`, rather than wall-clock timestamps that NTP or manual adjustments can jump backward or forward.

~~~python
import time

started = time.monotonic()
deadline = started + 8.0

remaining = max(0.0, deadline - time.monotonic())
assert remaining >= 0.0
~~~

Never ship raw **absolute monotonic timestamps** from machine A to machine B expecting a shared epoch; monotonic clocks measure **elapsed intervals within one clock domain** and differ across hosts.

### 16.3. Deadline Propagation

If an API server receives a request with an 8-second budget and fans out to three downstream calls each hardcoded to 8 seconds, end-to-end duration can stretch unexpectedly.

Propagate **remaining time budgets or properly translated deadlines** downstream:

~~~text
Client total deadline: 8 s
  |
  +-- Gateway consumed 0.3 s
  |
  +-- API consumed 0.5 s
  |
  +-- Downstream DB/API receives remaining budget
  |
  +-- Response must still fit overall budget
~~~

Distributed propagation must consider **clock skew**, transport latency, and RPC deadline conventions. Never assume `time.monotonic()` values match across hosts.

### 16.4. Deadlines Do Not Guarantee Immediate Server Cancellation

Client deadline expiration makes the client stop waiting, while downstream handlers may **already be inside transactions**. Reducing wasted work takes **cancellation propagation** honored by downstream code; preserving correctness still takes **idempotency and reconciliation**.

### 16.5. Retrying Inside Remaining Budget

If only 80 ms remain while minimum useful work or backoff needs 200 ms, **skip retrying**. Waiting only to blow past the deadline wastes resources and slows failure reporting.

### 16.6. Avoid Excessively Tight Timeouts

Timeouts barely above normal p99 latency cause **false timeouts**, retrying healthy-but-slightly-slow requests. Base timeouts on **observed latency distributions**, percentiles, network variance, and load spikes.

No magic 1-, 3-, or 5-second timeout fits all services.

## 17. A Bounded Retry Loop: Python Model

The following code outlines a **bounded retry loop for an operation verified safe to retry**. It does not imply arbitrary HTTP POSTs are safe; `operation` must uphold the right contract.

~~~python
import random
import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


class TransientTransportError(Exception):
    """Illustrative exception classified as transient."""


def call_with_retry(
    operation: Callable[[float], T],
    *,
    total_deadline_seconds: float = 8.0,
    per_attempt_cap_seconds: float = 2.0,
    max_attempts: int = 4,
    base_backoff_seconds: float = 0.2,
    max_backoff_seconds: float = 1.6,
) -> T:
    """Use only for operations safe to repeat."""
    if (
        total_deadline_seconds <= 0
        or per_attempt_cap_seconds <= 0
        or max_attempts < 1
        or base_backoff_seconds <= 0
        or max_backoff_seconds <= 0
    ):
        raise ValueError("Invalid retry parameters")

    deadline = time.monotonic() + total_deadline_seconds
    rng = random.Random()

    for attempt in range(1, max_attempts + 1):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Overall deadline exceeded")

        request_timeout = min(per_attempt_cap_seconds, remaining)

        try:
            return operation(request_timeout)
        except TransientTransportError:
            if attempt == max_attempts:
                raise

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Overall deadline expired")

            # Full jitter; exponent bounded since max_attempts is finite.
            upper = min(
                max_backoff_seconds,
                base_backoff_seconds * (2 ** (attempt - 1)),
            )
            delay = rng.uniform(0.0, upper)

            if delay >= remaining:
                raise TimeoutError("Insufficient time remaining to retry")
            time.sleep(delay)

    raise AssertionError("Unreachable path")
~~~

### 17.1. Why Does `operation` Receive a Timeout?

Per-attempt timeouts shrink as remaining deadline drops. If the callback ignores `timeout` and **blocks forever**, the outer loop **cannot abort it mid-call** just by checking the deadline after the callback returns.

Production HTTP clients and DB drivers must enforce real **timeouts and cancellation**. When configuring connect/read/write timeouts, verify exact parameter semantics.

### 17.2. Catch Only Explicitly Classified Errors

Here only `TransientTransportError` is caught. Avoid this anti-pattern:

~~~python
# Anti-pattern: catching every exception and retrying blindly.
try:
    perform_business_operation()
except Exception:
    retry_without_limit()
~~~

Programming bugs (`TypeError`, invariant errors), auth failures, and business rejections must never trigger retry loops.

### 17.3. Conceptual Model, Not an HTTP Library

`TransientTransportError` is **defined purely for the example**. Real code maps concrete library exceptions/statuses onto retryability classifications—never assume every `TimeoutError` allows resending `POST`.

### 17.4. Testing Against a Side-Effect-Free Operation

~~~python
attempts = 0


def simulated_read(timeout_seconds: float) -> str:
    global attempts
    assert timeout_seconds > 0
    attempts += 1
    if attempts < 3:
        raise TransientTransportError("Simulated transient failure")
    return "lesson-ready"


assert call_with_retry(simulated_read) == "lesson-ready"
assert attempts == 3
~~~

This is a **simulation** with zero network traffic. Because it uses real randomness and real `sleep`, avoid asserting exact millisecond timings against it. In testing sections below, we inject clocks/sleep for deterministic runs.

### 17.5. When a Callback Fails After Side Effects

If `operation` charges a card, executes the charge, and then fails due to **response loss**, a retry wrapper alone **cannot undo or heal that**. The operation itself must carry a **stable ID and idempotent protocol**, or switch to **reconciliation instead of retrying blindly**.

### 17.6. Loop Deadlines Are Not Hard Real-Time Guarantees

OS scheduling pauses can delay timers and `sleep`. Hard real-time deadlines require OS/runtime/I/O guarantees beyond a Python loop; the loop simply bounds **retry decisions**.

## 18. Retry Storms and Load Amplification

Retries generate **new load**. Against an already overloaded server, uncontrolled retries trigger a **positive feedback loop**:

~~~text
Server slows down
   |
   v
Clients time out
   |
   v
Clients retry en masse
   |
   v
Request volume jumps
   |
   v
Server slows further
   |
   +-------------------------> repeats
~~~

### 18.1. Illustrative Load Calculation

Suppose 1,000 new logical operations arrive per second. If each operation averages \(r=1.5\) extra retries, total attempt rate becomes:

\[
\lambda_{\mathrm{attempts}}
=\lambda_{\mathrm{operations}}(1+r)
=1000(1+1.5)=2500\ \text{attempts/s}.
\]

This average uses a **hypothetical measured/estimated r**, not a claim every call retries 1.5 times. It highlights that **logical operation throughput** and **raw attempt rate** are distinct metrics.

### 18.2. Up to N Attempts per Request

One logical operation can generate **at most \(N\) attempts** under one layer's cap. Stacked retries across layers multiply that figure sharply.

### 18.3. Queues Amplify Too

Even when unique constraints prevent duplicate DB writes, the server still pays for:

- TLS/HTTP parsing.
- Auth and input validation.
- Idempotency key lookups.
- DB/cache queries.
- Response serialization.

Thus idempotency protects **correctness**, not **capacity** under floods of duplicate retries.

### 18.4. Backpressure

Busy systems need explicit rules on when to:

- Accept more work.
- Enqueue work.
- Reject early or make callers wait.
- Bound concurrency.

Unbounded queues accumulate memory and balloon latency. **Backpressure** keeps producers from outpacing sustainable consumer capacity.

### 18.5. Retry Budgets

Alongside per-operation `max_attempts`, systems can enforce a **global retry budget**, capping retries as a fraction of total traffic or concurrent pending retries.

This **load-protection policy** keeps failing call groups from starving healthy new requests.

## 19. Multi-Layer Retries: Multiplicative Amplification

A microservice request may traverse:

~~~text
Browser -> API gateway -> Service A -> Service B -> Database
~~~

Every hop might have automatic retries enabled.

### 19.1. Three Layers Each Retrying Up to 3 Times

If **all three layers retry independently** and each upper attempt exhausts retries below, structural worst-case depth reaches:

\[
3\cdot3\cdot3=27
\]

calls at the deepest layer for **one logical operation**.

This serves as an **illustrative bound under three nested retry loops**; actual counts vary with failure points, caches, circuit breakers, and budgets.

### 19.2. Place Retries at the Right Layer

Design principle: limit retries to layers having:

- **Context on operation idempotency**.
- **Overall deadline awareness**.
- **Attempt budgets**.
- **Reconciliation ability**.

A gateway might conditionally retry safe read connections, while payment steps belong in the layer owning **business IDs**.

### 19.3. Hidden Retries in Client Libraries

HTTP libraries, proxies, service meshes, and SDKs frequently have default retry policies. Check explicitly:

- Does the stack auto-retry transport failures?
- Does it retry `POST`?
- Does it preserve `Idempotency-Key` headers?
- Could it start a second request after the first reached upstream?
- Do its retries share the caller's deadline?

Never assume your own `for` loop tells the full story of attempt counts.

### 19.4. Database Driver Retries

Database serialization failures can permit retrying an **entire transaction**. Yet if code inside that transaction called external APIs, driver retries can **fire external side effects twice**.

Separate durable state, outbox events, and idempotency instead of nesting external I/O inside auto-retried DB callbacks.

## 20. Circuit Breakers, Bulkheads, and Load Control

When a dependency keeps failing, endless retries drain resources across the whole application.

### 20.1. Circuit Breaker

A **circuit breaker** often uses three states:

~~~text
CLOSED
  | permit calls, monitor errors
  v
OPEN
  | fail fast or return controlled fallback
  v
HALF_OPEN
  | allow limited probe requests
  +---- sufficient successes -> CLOSED
  +---- failures -> OPEN
~~~

These state names describe **call-path control**, not TCP connection states.

### 20.2. Circuit Breakers Do Not Determine Business Outcomes

While OPEN, a breaker stops pounding a broken dependency. Returning fast errors, however, **tells nothing about prior already-sent requests**. Their `UNKNOWN` status still needs reconciliation.

### 20.3. Bulkheads

A **bulkhead** caps resources per workload class so failure in one dependency cannot monopolize all threads or connections.

If grading endpoints stall on the database, limiting connections/threads assigned to grading preserves capacity for **score-lookup APIs**, per architecture.

### 20.4. Load Shedding

When saturated, services can **reject excess new work early and clearly** instead of accepting everything only to time out late. Return proper status/retry contracts without corrupting committed work.

### 20.5. How Backoff and Breakers Complement Each Other

- Backoff slows individual client retry rates.
- Retry budgets bound aggregate retry traffic.
- Circuit breakers cut traffic to failing dependencies.
- Bulkheads limit failure blast radius.
- Backpressure caps queued work.

None of these replaces **transactions or idempotency**.

## 21. Hedged Requests: Sending Duplicate Copies Before Timeout

To cut **tail latency**, clients sometimes fire a **backup copy** of a request to another replica if the first is slow. This is **hedging**.

~~~text
t=0       send read request to Replica A
t=100ms   A hasn't replied -> send same read to Replica B
t=140ms   B replies -> client uses B's response
t=180ms   A replies late -> discard A's response
~~~

### 21.1. Why It Helps

If one replica hits a temporary latency spike while another sits idle, hedging can slash tail latency for **read-only operations**.

### 21.2. Why It Is Risky

Hedging **multiplies load**, can observe divergent data across **stale replicas**, and if applied to non-idempotent writes, runs side effects **twice even when no timeouts occurred**.

### 21.3. Use Only Under Explicit Contracts

Verify:

- Is the operation genuinely **safe/idempotent**?
- What replica consistency model applies?
- If responses differ, how are ties resolved?
- How is the slower duplicate canceled or cleaned up?
- Are hedging budgets and telemetry enforced?

### 21.4. Canceling the Losing Copy Does Not Roll Back

Sending a cancellation to A after B finishes does not stop A if A already processed or committed. For writes, cancellation **is not deduplication**.

## 22. Queues, Acknowledgments, and Redelivery

Asynchronous architectures accept HTTP requests, push jobs onto queues, and let workers process them.

~~~text
Client ----> API ----> Queue ----> Worker ----> Database
                         ^          |
                         |          |
                       ACK / redelivery
~~~

### 22.1. Queue Acknowledgments

A **consumer ack to a message broker** states the worker accepted/finished the message under queue semantics—unlike a TCP ACK. Under redelivery models, if a worker crashes before acking, the broker **redelivers** the message.

### 22.2. Crash After Commit, Before Ack

~~~text
Worker A receives job J
    |
    v
Commits result of J to DB
    |
    X crashes before queue ack

Broker redelivers job J
    |
    v
Worker B receives job J
~~~

If Worker B treats every delivery as brand-new work, the business action executes twice.

### 22.3. At-Most-Once, At-Least-Once, Exactly-Once

Common delivery classifications:

- **At-most-once delivery:** within protocol scope, avoids duplicates, though messages can drop.
- **At-least-once delivery:** retries delivery under protocol guarantees so messages are rarely lost, yet **duplicates can arrive**.
- **Exactly-once:** always state **exact scope and assumptions**: once in an internal broker log, within one transaction, or once across end-to-end business effects?

Never conclude from “our broker supports exactly-once” that “external emails are sent once,” unless transactional boundaries and idempotency cover those external calls.

### 22.4. Never Ack Too Early

If a worker **acks before committing work** and then crashes, the broker assumes completion while results were never saved—causing **lost work**.

### 22.5. Late Acks Require Deduplication

If workers commit first and crash before acking, brokers redeliver. You need **deduplication by business ID** alongside solid transaction rules.

### 22.6. Queue Retries Need Backoff Too

If bad payloads fail deterministically and brokers redeliver immediately, you get a **poison-message loop**. Use:

- Classification of retryable vs. permanent errors.
- Delayed backoff.
- Max delivery attempts.
- Dead-letter queues / quarantine policies.
- Controlled replay tooling after fixes.

### 22.7. Queues Do Not Guarantee Global Ordering Automatically

Across multiple partitions or workers, job completion order can diverge from enqueue order. When order matters, define **partition keys, sequence numbers, versions, or ordering rules**.

## 23. Transactional Outbox and Inbox: Bridging DB and Broker

A classic failure is the **dual-write bug**:

~~~text
1. Write result to database
2. Publish ResultsCommitted event to broker
~~~

Crashing between steps 1 and 2 leaves the DB updated with **no event emitted**. Publishing before committing risks consumers reacting to an event whose transaction **never existed or rolled back**.

### 23.1. Transactional Outbox

A standard design:

~~~text
Inside the same DB transaction:
  - store business result
  - insert a row into the outbox table
COMMIT
    |
    v
Outbox publisher reads rows and sends events to broker
    |
    v
Mark event published per publisher state
~~~

If the publisher crashes after publishing to the broker but before marking the row sent, the event publishes again. Thus **outbox eliminates lost events in dual writes**, yet still demands **idempotent consumers**.

### 23.2. Table Sketch

~~~sql
CREATE TABLE outbox_events (
    event_id VARCHAR(100) PRIMARY KEY,
    event_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(100) NOT NULL,
    payload_text TEXT NOT NULL,
    delivery_state VARCHAR(40) NOT NULL
);
~~~

This schema is illustrative; production tables need indexes, ordering keys, retry tracking, dead-letter handling, retention, permissions, and schema versioning.

### 23.3. Transactional Inbox / Deduplication

Consumers can record processed `event_id` values in the **same transaction** as local business updates:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

If already seen, skip duplicate side effects; otherwise record the event ID and update state inside **the same transaction**.

### 23.4. Never Mark Processed Before Updating Business State

Anti-pattern:

~~~text
INSERT processed_events(event_id)
COMMIT
crash
UPDATE business_state never ran
~~~

Redelivery sees the marker and **skips**, losing business updates silently. Keep marker insertion and state update atomic when backed by the same DB.

### 23.5. Outbox Still Allows Duplicate Sends

A publisher can crash after the broker accepted a message yet before the DB recorded delivery completion. Restarting replays the same event. Keep **stable event IDs** and deduplicate on consumers.

## 24. Sagas and Side Effects Across Multiple Systems

Suppose paid course enrollment involves:

1. Reserving a class seat.
2. Charging via a payment provider.
3. Sending confirmation.

These steps may span **three separate systems with independent transactions**.

### 24.1. A Single DB Transaction Does Not Span the World

Opening a local DB transaction and calling a payment API does not allow your database to **roll back an external third-party charge** if the connection drops.

A payment timeout can leave:

~~~text
Payment provider: card charged
Application:      UNKNOWN
~~~

Retrying payment with a **brand-new ID** risks charging twice.

### 24.2. Sagas

A **Saga** coordinates local transactions and compensating recovery actions per policy:

~~~text
Reserve seat
    |
    v
Charge payment
    |
    +-- success --> Confirm enrollment
    |
    +-- definite failure --> Release seat
    |
    +-- outcome unknown --> Reconcile payment
                              |
                              +-- charged --> Confirm
                              +-- not charged --> Retry safely / Cancel
~~~

This shows **business state transitions**, not a mandate to adopt a specific Saga framework.

### 24.3. Compensation Is Not Clean Rollback

Issuing a refund after charging is **a separate forward transaction** that can:

- Take hours or days.
- Fail independently.
- Incur fees.
- Appear on transaction statements.

It does not erase history like rolling back an uncommitted local database transaction.

### 24.4. Step IDs and Per-Service Idempotency

A saga can derive stable keys:

~~~text
workflow_id = WF-17
reserve_id  = WF-17:reserve
charge_id   = WF-17:charge
refund_id   = WF-17:refund
~~~

Each step carries a **stable ID and independent state**. If the coordinator crashes and restarts, it inspects which steps finished or stay unknown.

### 24.5. Fencing Tokens and Leases

When a lease assigns work to a single worker, an old worker can **pause past lease expiration**, a new worker acquires a fresh lease, and the stale worker suddenly wakes up and writes. Lease expiration alone does not stop stale writers.

A monotonically increasing **fencing token** checked by the target resource rejects stale writers with older tokens. Never rely on timed leases alone if storage does not enforce version fencing.

### 24.6. Aim to Converge on a Valid State

During network trouble, workflows may pause in:

~~~text
PENDING_PAYMENT_RECONCILIATION
~~~

That intermediate state is healthy when bounded by **deadlines, ownership, and reconciliation**. Far worse is reporting false success or blindly double-charging.

## 25. Consistency and Delayed Observability

Even with a reconciliation API, lookups do not always see the **latest committed state** immediately when caches or replication are involved.

### 25.1. Primary and Read Replicas

~~~text
Client POST
    |
    v
Primary DB: COMMIT operation k-317
    |
    | replication lag
    v
Replica DB: operation k-317 not yet visible
    |
    v
Client GET /operations/k-317 -> temporary NOT_FOUND
~~~

If `GET` reads a lagging replica, the client sees **not found** even though the primary committed. A `404` from an under-specified status endpoint does not prove “the operation never existed.”

### 25.2. Read-Your-Writes

A **read-your-writes** guarantee lets a session read changes it just wrote. After a timeout, however, the client does not even know whether it wrote anything—meaning the reconciliation API itself must query an **authoritative source**.

Options:

- Read critical operation statuses from the primary.
- Pass version tokens to wait for replica catch-up.
- Expose explicit `PENDING/UNKNOWN` rather than premature “missing.”
- Return freshness/version markers where useful.

### 25.3. Eventual Consistency Gives No Universal Timer

**Eventual consistency** generally means replicas converge once updates stop and delivery assumptions hold. It **provides no built-in guarantee** that “within 2 seconds every replica reflects writes” unless explicitly engineered and promised.

### 25.4. Consult Authoritative Sources for Critical Decisions

For “did the charge go through?”, a cached dashboard can lag. Trust:

- The payment provider's authoritative ledger/transactions.
- Transaction lookups keyed by stable merchant/idempotency ID.
- Authoritative DB commit state.
- Defined reconciliation procedures.

**Never trigger a second charge simply because a cache still displays `PENDING`.**

### 25.5. Silence Is Never Proof

Extended silence from network delays or partitions keeps updates from arriving. Knowing an operation can no longer finish requires **authoritative state transitions/contracts**, never guessing “we waited long enough so it didn't happen.”

## 26. Network Partitions and Limits of Failure Detection

A **network partition** happens when subsets of components cannot communicate reliably for some interval, even though individual nodes remain alive.

~~~text
Region A                     Region B
Client + API                  Database leader
     |                             |
     +------------ X --------------+
             unreachable
~~~

### 26.1. Missing Responses Are Incomplete Observations

A service sees no reply because:

- The peer crashed.
- Packets dropped.
- Links partitioned.
- The peer paused on GC, paging, or locks.
- Responses were dropped or filtered.

In networks without hard latency bounds, **no finite timeout algorithm can distinguish “very slow” from “dead” in all cases**.

### 26.2. Failure Detectors Signal Suspicion

Health checks mark a peer **unhealthy** after consecutive timeouts. That helps steer new traffic away from troubled endpoints, yet never proves the peer **stopped executing prior side effects**.

### 26.3. Split Brain: Two Workers Believing They Own Work

If partitions split coordinators and both sides elect themselves leader, **split brain** occurs. Resources needing mutual exclusion require **authoritative ownership resolution** via consensus or fencing mechanisms.

Never rely solely on in-memory `is_leader=True` Booleans on two separate nodes to guarantee single-writer safety.

### 26.4. Prefer Preserving Invariants Over Blind Writes

When write authority cannot be confirmed, sound designs **reject or defer** writes rather than committing blindly. This trades **availability under partition** for **consistency**, depending on domain needs.

Cached lesson text tolerates staleness far better than **money transfers or final bookings**.

### 26.5. Scope Every “Exactly Once” Claim

Business outcomes can achieve “once” **by effect** via transactions and deduplication despite repeated deliveries. Never exaggerate that into:

> “Even under unbounded partitions, everyone learns the result instantaneously without ever waiting.”

**Knowing an outcome remotely right away** and **protecting side effects against duplication** are distinct properties.

## 27. Cancellation, Disconnects, and Still-Running Side Effects

Users close tabs, clients time out, or reverse proxies drop requests. Those actions affect the **waiting side**, without automatically rolling back the **receiving side**.

### 27.1. Cancellation Timeline

~~~text
t0  Client sends POST submit
t1  Server receives, starts transaction
t2  Client times out and closes connection
t3  Server commits transaction
t4  Server tries writing response to closed socket
~~~

Outcome: **client lacks confirmation while server state already committed**.

### 27.2. Cancellation Propagation

RPC frameworks can forward cancellation flags downstream, yet handlers must **poll cancellation explicitly at safe points**. External DB/provider calls may still:

- Finish before cancellation checks run.
- Lack cancellation support.
- Cancel only the local wait after triggering external side effects.

### 27.3. Two Kinds of Cancellation

- **Cancel waiting:** caller stops waiting for a response.
- **Cancel business operation:** explicit domain command to abort pending work or compensate completed results.

Calling `task.cancel()` in a Python client does not mean “refund issued.”

### 27.4. Business Cancellation Is Usually a New Command

Example:

~~~text
POST /enrollments/{id}/cancel
~~~

The server inspects state:

~~~text
RESERVED -> CANCELLED          (if unpaid)
CONFIRMED -> REFUND_PENDING    (if refund required)
REFUND_PENDING -> REFUNDED     (after provider confirmation)
~~~

Cancellation transitions themselves may need idempotency keys and reconciliation if they time out.

### 27.5. Avoid Forever-Orphaned Jobs

Workers grabbing jobs can crash or lose leases. Systems require:

- Processing deadlines.
- Heartbeats/leases with sensible expiry.
- Controlled re-claiming by healthy workers.
- Deduplication upon re-execution.
- Durable state tracking.

The goal is not “never retry,” but **retrying with clear ownership and correctness guarantees**.

## 28. Observability, Measurement, and Root-Causing Timeouts

Too many systems log merely:

~~~text
request failed: timeout
~~~

Such logs hide **which layer stalled, which operation it was, whether it committed, and how many retries ran**.

### 28.1. Identifiers Worth Separating

| ID | Meaning | Lifetime |
| --- | --- | --- |
| `operation_id` | Logical business operation | Stable across all retries |
| `attempt_id` | Domain execution attempt, if applicable | Model-defined |
| `network_attempt_id` | Single HTTP/RPC transmission | Fresh per send |
| `request_id` | Per-HTTP-request diagnostic ID | Often differs per retry |
| `trace_id` | Links distributed tracing spans | Tracing-system defined |
| `job_id/event_id` | Queued job or event message | Typically stable across redeliveries |

Never collapse all of these into one ambiguous `id` field.

### 28.2. Correlated Structured Logs

~~~json
{
  "event": "operation_commit_completed",
  "operation_id": "op-A-317",
  "network_attempt_id": "req-984",
  "phase": "database",
  "state": "COMPLETED",
  "retry_number": 1
}
~~~

Illustrative example only. Never log access tokens, passwords, private answers, or full payment data while tracing timeouts.

### 28.3. Milestones Worth Recording

A request trace can capture:

~~~text
t0  request accepted by gateway
t1  handler started
t2  DB transaction started
t3  DB transaction committed
t4  response created
t5  response write attempted
t6  client observed response / client timeout
~~~

Timestamps across **different hosts** cannot be compared raw due to clock skew; correlate using trace spans, causal ordering, and logical IDs. Timestamps alone do not prove the **server failed to commit**.

### 28.4. Helpful Metrics

- Timeout rates broken down by **phase** (connect/TLS/read/DB).
- Latency p50/p95/p99 per endpoint and dependency.
- Counts of **logical operations** vs. **network attempts**.
- Retry rates, retry budget usage, and redelivery counts.
- Operations stuck in `UNKNOWN` or overdue `PENDING`.
- Idempotency key hit/duplicate rates.
- Queue depth, redeliveries, and dead-letter rates.
- Transaction conflicts/aborts.
- Reconciliation counts and time to final resolution.

### 28.5. One Metric Is Never Enough

Low server CPU alongside frequent timeouts can indicate:

- Network stalls.
- Database lock contention.
- Queue backlogs.
- Slow downstream dependencies.
- Connection pool exhaustion.

Inspect **end-to-end latency and per-layer queues**, not just CPU.

### 28.6. Separate Fast Failures from Slow Stalls

`connection refused`, `TLS handshake failure`, and `read timeout` happen in different phases. Collapsing all exceptions into `NETWORK_ERROR` degrades retry decisions and debugging.

Capture a **non-sensitive error category** alongside a queryable **operation ID**.

## 29. Testing Network Failures with Deliberate Fault Schedules

The hardest bugs live in the **window between side effects and acknowledgments**. Rather than repeating happy-path HTTP calls, **inject faults deliberately**.

### 29.1. Fault Injection Matrix

| Fault point | Expected behavior | Invariant to assert |
| --- | --- | --- |
| Before sending request | No side effect from this call | Zero new state created |
| Sent, never reached server | Retry uses same logical operation ID | No duplicate side effect |
| Received, before transaction | Retry/recovery proceeds cleanly | Never falsely marked COMPLETED |
| Inside transaction pre-commit | Rolls back per DB contract | No partial uncommitted rows |
| Post-commit, pre-response | Client sees UNKNOWN | Retry/reconcile returns one outcome |
| Post-event-publish, pre-outbox mark | Event may re-publish | Consumer deduplicates |
| Post-DB-commit, pre-queue-ack | Job redelivers | No duplicate grading/charging |
| During proxy timeout | Backend may keep running | `504` never assumed uncommitted |
| Worker crash between PENDING & COMPLETED | Recovery picks up work | Never stuck forever under recovery assumptions |

### 29.2. Simulating Unknown Outcomes in Pure Python

Let us build an **in-memory server** strictly to illustrate logic. It **does not replace a database with unique constraints/transactions** and is unsafe across multiple processes.

~~~python
class ResponseLost(Exception):
    """Client lost the response even though server may have processed it."""


class InMemorySubmissionServer:
    def __init__(self) -> None:
        self.results: dict[str, str] = {}

    def submit(
        self,
        operation_id: str,
        attempt_id: str,
        *,
        drop_response: bool = False,
    ) -> str:
        if operation_id in self.results:
            stored_attempt = self.results[operation_id]
            if stored_attempt != attempt_id:
                raise ValueError("Same key with different attempt")
            return "COMPLETED"

        # Simulate commit: record state in RAM.
        self.results[operation_id] = attempt_id

        if drop_response:
            raise ResponseLost("Response lost after write")
        return "COMPLETED"

    def query(self, operation_id: str) -> str:
        return (
            "COMPLETED"
            if operation_id in self.results
            else "NOT_FOUND"
        )


server = InMemorySubmissionServer()

try:
    server.submit("op-1", "attempt-1", drop_response=True)
except ResponseLost:
    pass

# Client lacks response, yet server already committed.
assert server.query("op-1") == "COMPLETED"

# Resending same operation creates no second entry.
assert server.submit("op-1", "attempt-1") == "COMPLETED"
assert len(server.results) == 1
~~~

**Limitations:** Dictionaries lack durability, authentication, locking, and multi-process safety. The sole goal is demonstrating that **losing a response never erases committed side effects**.

### 29.3. Testing Concurrent Requests

In production-like tests, fire two concurrent workers sending `POST` with the **exact same key**. Verify:

- Unique constraints trigger properly.
- Only one commit applies business changes.
- The second caller sees `PENDING` or the committed outcome per contract.
- Zero race between marking claimed and executing side effects.

Sequential tests firing request #2 only **after request #1 finishes** never exercise the concurrency race window.

### 29.4. Testing Timeouts and Deadlines

Verify:

- Retries stop at `max_attempts`.
- Retries stop once deadline expires.
- Delays follow backoff/jitter limits.
- Only retryable errors retry.
- Idempotency keys stay constant.
- Payloads never mutate silently between retries.

Using real `sleep` and asserting exact millisecond durations yields **flaky tests** under OS scheduling jitter.

### 29.5. Injecting Clocks and Sleep for Deterministic Tests

Inject time dependencies cleanly:

~~~python
class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleep_calls: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        if seconds < 0:
            raise ValueError("Cannot sleep negative duration")
        self.sleep_calls.append(seconds)
        self.now += seconds


clock = FakeClock()
deadline = clock.monotonic() + 5.0

clock.sleep(0.5)
assert clock.monotonic() == 0.5
assert deadline - clock.monotonic() == 4.5
assert clock.sleep_calls == [0.5]
~~~

This demonstrates a **fake clock** for deterministic deadline/backoff verification without waiting on wall time.

### 29.6. Testing Eventual Consistency

When primary commits before replicas catch up, verify:

- Replica “not found” results are not misclassified as “never occurred.”
- Clients poll/reconcile per contract.
- Statuses converge once replication catches up in test conditions.

### 29.7. Testing Cancellation

Inject cancellation:

1. Before send.
2. After send, before commit.
3. After commit, before response.

Inspect **server state** afterward rather than checking only that the client task stopped.

### 29.8. Testing Does Not Replace Sound Design

Running 100,000 happy-path requests does not prove race-freedom. Design **transactions, unique constraints, idempotency, deadlines, and durable states first**, then confirm implementation with fault injection.

## 30. Case Study: Online Exam Submission Over Unreliable Networks

An online learning platform comprises:

- Learner web client.
- Submission API.
- Database storing `attempt` and scores.
- Grading queue/workers where needed.

Business requirement: **A submission identified by `attempt_id` must converge to a consistent outcome; clients must never create duplicate submissions just because a prior request timed out.**

### 30.1. Define the Contract Before Coding

Suppose:

~~~text
POST /api/submissions
  request:
    attempt_id
    answers
    Idempotency-Key

  response:
    201 Created: submission committed, result_ref
    202 Accepted: accepted, still processing
    409 Conflict: same key with different payload / defined conflict
    other 4xx: input/permission error per contract
    5xx: server failure, outcome may require reconciliation
~~~

This is an **illustrative contract**. Exact HTTP codes must be documented and enforced consistently; not every API picks these exact numbers.

### 30.2. Business IDs vs. Transport Keys

~~~text
learner_id       = L-42
attempt_id       = A-317
operation_id     = OP-9e71
idempotency_key  = OP-9e71
network_attempts = req-1, req-2, req-3 ...
~~~

- `attempt_id` identifies the **exam attempt** in the learning domain.
- `operation_id` identifies **this submission intent**.
- `network_attempts` track individual transmissions.

If a learner edits answers and starts a fresh allowed submission, the API defines versioning or a new attempt. Never reuse an old key with altered payloads expecting the server to guess intent.

### 30.3. Server State Machine

~~~text
NOT_RECEIVED
     |
     v
RECEIVED / VALIDATED
     |
     v
STORED / QUEUED
     |
     v
GRADING
     |
     +----> COMPLETED
     |
     +----> FAILED_RETRYABLE -> QUEUED
     |
     +----> FAILED_FINAL
~~~

If `POST` guarantees only **acceptance and durable storage** rather than full grading, confirmed client state matches **STORED/QUEUED**, not **COMPLETED**.

### 30.4. Timeline: Response Lost After Commit

| Simulated time | Component | Event |
| --- | --- | --- |
| 0 ms | Client | Generates `OP-9e71`, sends POST |
| 80 ms | API | Authenticates, checks unique key |
| 130 ms | DB | Commits submission `A-317` |
| 160 ms | API | Builds `201` response |
| 170 ms | Network | Response dropped |
| 2000 ms | Client | Times out, marks `UNKNOWN` |
| 2200 ms | Client | Sends GET status for `OP-9e71` |
| 2300 ms | API | Returns `STORED`/`COMPLETED` per contract |
| 2350 ms | Client | Displays “Submission received” |

Times are **illustrative**, not benchmarks. Key insight: **commit occurred at 130 ms**, yet the client only learns for sure **after reconciliation**.

### 30.5. What If Status `GET` Also Times Out?

The client remains `UNKNOWN`. It can:

- Retry GET within backoff/limit caps.
- Show “Verifying submission status.”
- Persist operation reference for reconciliation after page reload.
- Prevent users from spawning redundant new submissions.

Never upgrade flaky networking into “succeeded!” without confirmation.

### 30.6. What If the Record Is `PENDING`?

The API may reply:

~~~json
{
  "operation_id": "OP-9e71",
  "state": "PENDING",
  "status_url": "/api/operations/OP-9e71",
  "suggested_poll_after_seconds": 2
}
~~~

The client polls per policy instead of creating another `attempt_id`. On the server, **aged-PENDING detection, leases, and recovery** clear stuck entries.

### 30.7. Retrying Before the First Request Finishes

~~~text
Request 1 (OP-9e71) ---------> API Worker A (PENDING)
Request 2 (OP-9e71) ---------> API Worker B
~~~

Worker B must not rely on **local in-RAM dictionaries** for deduplication. It queries the **shared authoritative store protected by unique constraints/concurrency control**, detects the active operation, and responds accordingly.

### 30.8. Two Distinct Operation IDs for One Attempt ID

Double-clicking might yield two keys:

~~~text
OP-9e71 -> attempt A-317
OP-8820 -> attempt A-317
~~~

Unique constraints on `attempt_id` and domain rules must enforce “one final submission per attempt.” **Idempotency keys do not replace business invariants.**

### 30.9. Score Persistence Transactions

When graded synchronously in the API:

~~~text
BEGIN TRANSACTION
  validate attempt and state
  enforce uniqueness/version
  write score
  update operation record
COMMIT
~~~

When graded asynchronously via queue:

~~~text
API transaction:
  save submission and outbox event
  COMMIT

Publisher:
  deliver event (may duplicate)

Worker transaction:
  dedupe event / update score / mark result
  COMMIT
  ack message per contract
~~~

This keeps work recoverable across crashes **without pretending multiple independent components share one global transaction**.

### 30.10. Persisting Client References Safely

If the page reloads after a timeout, the client still needs the pending operation ID. Store a **non-sensitive operation reference per security policy** or fetch pending state by learner session from the server.

Avoid dumping sensitive secrets carelessly into `localStorage`, and never make bare operation IDs sufficient to access other users’ submissions.

### 30.11. What Should the UI Say?

| Evidence available to client | Appropriate wording |
| --- | --- |
| Server confirmed stored | “Submission received” |
| Server confirmed graded | “Grading complete” |
| Server explicitly rejected | “Could not submit: reason ...” |
| Sent, timed out, commit unknown | “Outcome unconfirmed; checking status” |
| Async grading in progress | “Received, grading in progress” |

Never show **“Submission failed—click again to start a new attempt”** purely from a read timeout.

### 30.12. Operational Scenario: Payment Provider Slowness

For a paid course, suppose calling the payment provider hits a read timeout. Safe strategy:

1. Preserve the **payment operation ID**.
2. Transition to **PAYMENT_UNKNOWN**.
3. Reconcile status via merchant reference / idempotency key.
4. If charged, record it and complete enrollment.
5. If explicitly not charged, proceed per policy.
6. While still unknown, never issue a second charge under a new ID.

**Do not treat this sketch as complete payment-integration instructions**: follow provider contracts, compliance rules, and fraud requirements strictly.

### 30.13. Invariants to Verify

One model invariant:

\[
\forall a:\quad
\#\{\text{final submission for attempt }a\}\le1.
\]

If resubmissions are allowed, express **attempt versions** explicitly—for example, one final outcome per version.

And:

\[
\text{operation confirmed completed}
\Rightarrow
\text{business state durable as promised}.
\]

If the API commits only to queuing jobs, the right-hand side guarantees **durable job persistence**, not completed grading.

### 30.14. Case-Study Test Plan

1. Normal submission.
2. Request dropped before reaching server.
3. Response dropped after DB commit.
4. Worker crash before commit.
5. Worker crash after commit, before queue ack.
6. Two concurrent POSTs with identical key hitting two API instances.
7. Same key with altered payload.
8. Same attempt ID with distinct operation keys.
9. Stale read from lagging DB replica.
10. Client page reload mid-timeout.
11. Overall deadline expiring during retry/backoff.
12. External provider returning unknown outcome.

Every case checks **durable state, record counts, API responses, side-effect counts, and reconciliation convergence**.

## 31. Common Misconceptions and Anti-Patterns

| False assumption | Why it fails | Better design |
| --- | --- | --- |
| “Timeout means the server didn't run.” | Request may have committed with lost response. | Mark UNKNOWN and reconcile. |
| “TCP ACK means database committed.” | ACK confirms TCP bytes, not business state. | Use API receipts and DB state. |
| “Connection reset means transaction rolled back.” | Reset can follow commit. | Use stable IDs and query state. |
| “HTTP `504` proves upstream never processed.” | Proxy only knows upstream was late. | Make writes idempotent. |
| “HTTP `500` guarantees nothing changed.” | Errors can occur post-side-effect. | Define commit milestones & reconciliation. |
| “POST can never be safely retried.” | Keyed POSTs can be idempotent. | Check endpoint contract, not just method. |
| “PUT makes all side effects safe.” | Secondary emails/webhooks can repeat. | Scope idempotency over all effects. |
| “GET can increment important counters.” | Breaks safe semantics with caches/retries. | Use proper state-changing methods. |
| “Generate a new UUID per retry.” | Server treats retries as new operations. | Keep one key per logical operation. |
| “UUIDs replace authentication.” | Knowing an ID does not prove ownership. | Enforce auth and per-user/tenant authz. |
| “Same key replays old response regardless of payload.” | Hides mutated requests or corrupts intent. | Check payload fingerprint; return conflict. |
| “In-worker cache handles deduplication.” | Other workers and restarts miss it. | Use shared durable authoritative storage. |
| “Unique constraint after side effect prevents duplicates.” | Side effect already ran twice pre-insert. | Claim atomically first or make effects idempotent. |
| “Writing PENDING guarantees completion.” | Workers can crash mid-run. | Add leases, recovery, and deadlines. |
| “Expired keys still protect late retries.” | Deduplication windows end. | Enforce retention policies & durable business IDs. |
| “Immediate tight retries finish faster.” | Amplifies overload. | Use backoff, jitter, and retry budgets. |
| “Jitter replaces idempotency.” | Random waits don't undo committed effects. | Pair jitter with keys and transactions. |
| “`timeout=2s` covers every HTTP phase.” | Library-dependent semantics. | Separate connect, read, write, and total limits. |
| “Every retry deserves a fresh deadline.” | Blows past end-to-end UX budgets. | Track overall deadline & remaining budget. |
| “Wall-clock time works fine for deadlines.” | Clocks can jump via NTP or admin edits. | Use local monotonic clocks. |
| “Pass `time.monotonic()` directly between hosts.” | Monotonic epochs differ per host. | Propagate remaining budgets/synced protocols carefully. |
| “Client cancel rolls back server work.” | Side effects may already be running/committed. | Separate wait cancellation from business cancellation. |
| “Queue ack equals TCP ACK.” | Different layers and guarantees. | Distinguish transport vs. broker contracts. |
| “Acking before DB commit is safe.” | Crashes drop uncommitted work. | Commit safely with recovery-aware acks. |
| “Outbox ensures events never duplicate.” | Crashed publishers re-send events. | Deduplicate in consumers. |
| “Broker exactly-once covers third-party emails.” | Scope stops at the broker boundary. | Use external idempotency / reconciliation. |
| “Missing row on replica proves uncommitted.” | Replication lag hides recent writes. | Read authoritative primary / consistency contracts. |
| “Hedging always speeds systems up.” | Multiplies load, hits stale replicas, doubles writes. | Restrict hedging to safe reads with budgets. |
| “OPEN circuit breaker means remote crashed.” | It is a local throttling/suspicion control. | Never infer prior outcomes from breaker state. |
| “Running tests a few times proves no races.” | Misses rare concurrency interleavings. | Use fault injection, transactions, and invariants. |

### 31.1. Five Questions Before Clicking “Retry”

1. **Could the previous attempt have caused a side effect?**
2. **Does the logical operation carry a stable ID?**
3. **Does the endpoint enforce an idempotency/deduplication contract?**
4. **Do deadline, quota, and retry budget still remain?**
5. **Can we query an authoritative source instead of writing again?**

If you cannot answer the first three for an **important write**, do not auto-issue another write request.

## 32. Guided Practice Exercises

### Exercise 1 — What Does a Timeout Confirm?

**Prompt:** A client sends POST and waits 3 seconds with no reply. Can it conclude the server never received the request?

**Solution hint:** No. A timeout confirms only that the client **did not observe a response within the limit**; the request may be lost, still running, or committed with a lost response.

### Exercise 2 — Two Histories, One Symptom

**Prompt:** Give two distinct execution timelines that both produce a client timeout, only one of which commits.

**Solution hint:** (1) Request lost before reaching server, no commit; (2) server receives, commits, response drops. Timeout alone cannot distinguish them.

### Exercise 3 — TCP ACK vs. Business State

**Prompt:** Why isn't a TCP ACK proof that a submission was saved?

**Solution hint:** An ACK is a **transport-layer** acknowledgment of received bytes, carrying no meaning about DB transactions or grading state. Application confirmation is required.

### Exercise 4 — Proxy Timeout

**Prompt:** A gateway returns `504` while the backend has a longer timeout. Can the backend still commit?

**Solution hint:** Yes, unless guaranteed cancellation cuts execution short. `504` means only that the gateway timed out waiting for the upstream response.

### Exercise 5 — Commit Milestone

**Prompt:** The server commits at t=200 ms, sends a response that drops, and the client times out at t=2 s. What are client and DB states?

**Solution hint:** Client is `UNKNOWN`; DB is **committed**. There is no contradiction.

### Exercise 6 — Distinguishing Timeouts

**Prompt:** Do connect timeouts and post-POST read timeouts carry identical duplicate side-effect risks on retry?

**Solution hint:** Not necessarily. Confirming no request was sent carries minimal side-effect risk, whereas read timeouts after POST leave an **unknown outcome** requiring inspection of exact API/transport/library guarantees.

### Exercise 7 — Retrying Logical Operations

**Prompt:** One submission triggers 3 HTTP attempts. How many idempotency keys should be used?

**Solution hint:** Usually **one stable key per logical operation** across all three attempts per API design—never a fresh key per attempt.

### Exercise 8 — Idempotency of Assignments

**Prompt:** Between `completed=True` and `completed_count += 1`, which is idempotent for the final column value?

**Solution hint:** Boolean assignment can be idempotent; integer increment is not. If the assignment also fires emails, evaluate **all side effects**.

### Exercise 9 — HTTP POST

**Prompt:** When can a `POST` request be retried safely?

**Solution hint:** When the endpoint contract protects the **same logical operation** via idempotency/transactions/deduplication, the error class permits retries, and deadline/budget remain—never from HTTP method name alone.

### Exercise 10 — HTTP DELETE

**Prompt:** Deleting a resource returns `204` the first time and `404` the second time. Can this still be idempotent?

**Solution hint:** Yes, if the final resource state is absent and semantics align. Idempotent methods need not return identical status codes.

### Exercise 11 — Changing Payload Across Retries

**Prompt:** A client retries with the same key while mutating answers from A to B. What should the server do?

**Solution hint:** Check the payload fingerprint and return a **conflict** per contract, or require a properly issued new operation—never silently treat the new payload as matching the old.

### Exercise 12 — Key Scoping

**Prompt:** Two tenants both submit key `k-1`. Should the server treat them as the same order?

**Solution hint:** No. Scope keys by tenant/user/endpoint or matching identity boundaries, alongside auth and authorization checks.

### Exercise 13 — Deduplication Race

**Prompt:** Two workers both read `key absent` and both call the payment API before inserting the key. Does a unique constraint on insert prevent double-charging?

**Solution hint:** No. Side effects already ran twice **before** insertion checked uniqueness. Claim operations atomically first or rely on provider idempotency and recovery workflows.

### Exercise 14 — Stuck `PENDING`

**Prompt:** A worker writes `PENDING` and crashes. What else does the system need?

**Solution hint:** Leases/heartbeats, timeouts, reconciliation, and ownership-safe recovery/retry so operations do not hang permanently.

### Exercise 15 — Expired Deduplication Cache

**Prompt:** An idempotency key is retained for 24 hours, and a client retries after 48 hours. Is it guaranteed not to duplicate side effects?

**Solution hint:** No, if deduplication relies solely on a 24-hour key cache. Define retention policies and **durable business IDs/constraints** when long-term uniqueness matters.

### Exercise 16 — Reconciling Outcomes

**Prompt:** A client timed out, then `GET /operations/op-7` returns `COMPLETED` from an authoritative source. Should the client fire a new POST?

**Solution hint:** No. Display the completed result instead of creating a new operation. Querying status resolved the ambiguity.

### Exercise 17 — Slow Replicas

**Prompt:** Primary commits before a replica sees the row. A client GETs from the replica and sees “not found.” Does that prove no commit happened?

**Solution hint:** No—it may be **replication lag**. Define consistency guarantees and read authoritative sources.

### Exercise 18 — HTTP 429

**Prompt:** The server returns `429` with `Retry-After`. Should the client hammer retries immediately?

**Solution hint:** No. Respect wait guidance per policy, honor overall deadlines and quotas, and retry only safe operations.

### Exercise 19 — HTTP 400

**Prompt:** An API rejects malformed JSON. Will exponential backoff fix the JSON?

**Solution hint:** No. With unchanged payloads this is a permanent validation error; fix the input.

### Exercise 20 — Backoff Calculation

**Prompt:** \(d_0=0.1\) s, \(d_{\max}=0.8\) s. Compute non-jittered exponential delays for retries 1, 2, 3, 4, and 5.

**Solution hint:** \(0.1, 0.2, 0.4, 0.8, 0.8\) seconds.

### Exercise 21 — Jitter

**Prompt:** Why does 10,000 clients retrying exactly 1 second later cause trouble?

**Solution hint:** Synchronized retries trigger a **thundering herd**. Jitter spreads load across time.

### Exercise 22 — Remaining Deadline

**Prompt:** Remaining overall deadline is 0.4 s and per-attempt cap is 2 s. What is the maximum timeout for the next attempt?

**Solution hint:** At most **0.4 s** (and potentially less to leave cleanup slack); skip retrying entirely if backoff exceeds remaining budget.

### Exercise 23 — Monotonic Time

**Prompt:** Why is `time.monotonic()` preferable for measuring timeouts inside one process?

**Solution hint:** It tracks **elapsed durations** unaffected by wall-clock jumps from time adjustments.

### Exercise 24 — Three Stacked Retry Layers

**Prompt:** Three nested layers each allow up to 3 attempts. What is the illustrative upper bound on deepest-layer calls?

**Solution hint:** \(3^3=27\) when each upper attempt triggers full lower retries—demonstrating **retry amplification**.

### Exercise 25 — Retry Storm Rate

**Prompt:** 200 logical ops/s average 2 retries each. What is the mean attempt rate?

**Solution hint:** \(200(1+2)=600\) attempts/s under that assumption.

### Exercise 26 — Circuit Breaker

**Prompt:** If a circuit breaker trips OPEN, does that prove the provider crashed and rolled back prior charges?

**Solution hint:** No. OPEN is a local policy choice to **stop sending new calls**; previous uncertain calls still require reconciliation.

### Exercise 27 — Hedged Requests

**Prompt:** Should you hedge a non-idempotent charge API across two servers to trim tail latency?

**Solution hint:** No—that risks double-charging. Hedging fits safe read-only calls with clear consistency and load budgets.

### Exercise 28 — Queue Redelivery

**Prompt:** A worker commits to DB then crashes before queue ack. The broker redelivers. What protection is needed?

**Solution hint:** **Job/operation-ID deduplication/idempotency**, authoritative DB transactions, and proper ack ordering.

### Exercise 29 — Early Ack Risk

**Prompt:** A worker acks before committing DB work and crashes. What goes wrong?

**Solution hint:** The broker treats the job as complete before durable storage, causing **lost work**.

### Exercise 30 — Transactional Outbox

**Prompt:** Why store outbox rows in the same DB transaction as business updates?

**Solution hint:** It closes the crash window where **business state commits without recording the event to publish**. Consumers still need idempotency because publishers can duplicate deliveries.

### Exercise 31 — Saga Compensation

**Prompt:** A payment call times out right after sending the charge command. Should you fire a refund blindly without checking status?

**Solution hint:** You lack proof the charge succeeded; **reconcile payment state** first, then compensate based on authoritative facts.

### Exercise 32 — Cancellation

**Prompt:** A user closes their browser tab right after POSTing. Can you conclude the server rolled back?

**Solution hint:** No. Closing a tab / canceling local waits does not automatically abort remote transactions.

### Exercise 33 — Network Partitions

**Prompt:** A peer sends no reply for 5 seconds. Is that proof it died and stopped processing?

**Solution hint:** No. In networks without strict latency bounds, peers may simply be slow or partitioned. Timeouts represent **failure suspicion**, not certainty.

### Exercise 34 — Fault Injection Point

**Prompt:** Pick the exact fault-injection point to test “DB committed yet client still timed out.”

**Solution hint:** Intentionally **drop the response after DB commit and before client receipt**, then verify client queries/retries with the same ID converge without duplicate writes.

### Exercise 35 — Multi-Worker Key Collisions

**Prompt:** Two server processes receive POST with key `op-5` concurrently. Why is an in-process Python mutex insufficient?

**Solution hint:** Separate processes hold separate memory locks; use a shared store with **unique constraints/transactions and conflict handling**.

### Exercise 36 — UI on Unknown Outcome

**Prompt:** After a submission read timeout, which UI message fits better: “Not submitted” or “Status unconfirmed; checking now”?

**Solution hint:** The second, because a missing response never proves an uncommitted state.

### Exercise 37 — Secondary Side Effects

**Prompt:** `PUT /profile` updates profile fields identically on every call yet sends an email per retry. Is the entire workflow idempotent?

**Solution hint:** No, if duplicate emails are undesirable. Idempotency scope must cover email/event emission too.

### Exercise 38 — Confirmation Milestones

**Prompt:** An async grading endpoint returns `202 Accepted`. Can the client immediately announce “Grading complete”?

**Solution hint:** Not without explicit contract proof. `202` normally means **accepted for processing**; wait for status polling and final outcome.

### Exercise 39 — Key Reuse vs. Versions

**Prompt:** A learner edits answers after a committed submission. Should the client retry using the same key with a new payload?

**Solution hint:** No. Follow allowed edit/resubmit rules using a **new operation/version**; the old key represents the old payload.

### Exercise 40 — Three Confirmation Layers

**Prompt:** For a submission job, distinguish TCP ACK, HTTP `202`, and DB commit.

**Solution hint:** TCP ACK confirms byte-stream receipt; HTTP `202` is an **application acceptance signal** per contract; DB commit is durable storage under DBMS guarantees. None substitutes for another.

## 33. Pre-Implementation Checklist for Retrying Critical Operations

~~~text
[ ] I distinguish timeouts from confirmed business failures.
[ ] I recognize requests and responses can drop independently.
[ ] I model an explicit UNKNOWN state for unverified outcomes.
[ ] I do not equate TCP ACK with DB commit.
[ ] I do not assume HTTP 500/504 means zero server processing.
[ ] I separate connect, write, read, and total deadline timeouts.
[ ] I verified exact timeout semantics of my HTTP client library.
[ ] I keep one stable logical operation ID across retries.
[ ] I never mint fresh idempotency keys per retry attempt.
[ ] I scope keys by user/tenant and operation type.
[ ] I authenticate and authorize every call, including retries/lookups.
[ ] I check payload fingerprints and reject mismatched key reuse.
[ ] I know key retention limits and post-expiry deduplication risks.
[ ] I enforce durable business IDs or constraints where needed.
[ ] I prevent concurrent-worker races when claiming operations.
[ ] I never run unprotected side effects before atomic claim succeeds.
[ ] I align transaction boundaries with reported outcome states.
[ ] I have recovery for stuck PENDING records.
[ ] I provide reconciliation endpoints/sources for UNKNOWN states.
[ ] I never treat missing replica reads as proof of non-execution.
[ ] I separate retryable vs. permanent errors explicitly.
[ ] I never infinitely retry auth or bad-payload failures.
[ ] I cap both max attempts and overall deadlines.
[ ] I use monotonic clocks for local elapsed intervals.
[ ] I propagate remaining budgets to downstream calls appropriately.
[ ] I use exponential backoff with jitter.
[ ] I honor Retry-After bounded by policies and deadlines.
[ ] I add retry budgets or load caps where appropriate.
[ ] I checked hidden retries inside proxies, SDKs, or service meshes.
[ ] I avoid multiplicative retry amplification across layers.
[ ] I understand circuit breakers never confirm prior unknown outcomes.
[ ] I never hedge writes without full safety guarantees.
[ ] I enforce queue backpressure.
[ ] I handle redeliveries when workers crash post-commit, pre-ack.
[ ] I apply outbox/inbox patterns or recovery protocols for DB+broker flows.
[ ] I never claim broker exactly-once covers external APIs.
[ ] I define explicit Saga states and compensations for external calls.
[ ] I distinguish cancel-waiting from business cancellation.
[ ] I track logical operations separately from network attempts.
[ ] I correlate logs/traces with IDs while redacting sensitive data.
[ ] I explicitly test dropping responses AFTER DB commit.
[ ] I test two concurrent requests sharing an idempotency key.
[ ] I test worker crashes post-commit, pre-queue-ack.
[ ] I test retries across timeouts, reloads, replica lag, and expired deadlines.
[ ] I verify both safety and liveness under network failures.
~~~

## 34. Summary: Knowing What You Don't Know Is Part of Correctness

A **timeout** reports only that the waiting party **did not observe completion on time**. It does not prove a request never arrived, does not prove a transaction rolled back, and does not guarantee side effects stopped executing. Because **requests or responses can be lost**, an unknown client state is normal in distributed systems and must be modeled explicitly rather than forced into binary “success/failure” labels.

**Retries** help recover from transient failures, yet can also cause **concurrency races, duplicate side effects, and retry storms**. Sound designs pair **logical operation IDs, idempotency, atomic transactions/unique constraints, reconciliation APIs, overall deadlines, jittered backoff, and load limits**. Across queues and external services, prepare for **redeliveries, outbox/inbox bridges, sagas, and external unknown outcomes**. Every meaningful “exactly once” claim must specify **exactly which effects are guaranteed once and within what boundary**.

The core mindset separates **authoritative system truth** from **evidence received by an observer**. When evidence is missing, hold state at `UNKNOWN`, consult authoritative sources, and retry strictly within designed contracts. The goal is not pretending networks never fail, but **preserving business invariants and enabling clean recovery even when links drop, responses vanish, or workers restart**.
