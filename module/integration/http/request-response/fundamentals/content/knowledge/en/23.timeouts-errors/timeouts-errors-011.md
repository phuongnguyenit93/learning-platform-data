# Periodic Polling, Long Polling, and Limits on Long-Waiting Requests

An application submits a report export request and receives `202 Accepted` along with job ID `job-874`. While the worker is running, the UI needs to answer **"Is the report done yet?"**. If it calls `GET /jobs/job-874` every 200 milliseconds, thousands of users can generate massive polling traffic even when the state barely changes. If it holds a single HTTP request open for two minutes waiting for an update, proxies or HTTP clients may expire and cut the connection. **Periodic polling** and **long polling** solve the problem in two different ways, each with its own time limits, resource footprints, and semantics.

This lesson belongs to the **Timeouts and Errors** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. From the HTTP request–response journey across URL, method, status code, headers, body, protocol versions, and connections, we will learn how to design status-checking APIs, wait for changes within bounds, distinguish caller timeouts from HTTP `408`/`504`, handle caching/`ETag`/`Retry-After`, prevent missed updates, and reduce server load. The lesson includes Java 17, JavaScript Fetch, `curl`, NGINX, tracing, and practice exercises.

## 1. Problem: Client Needs to Know State Changes Over Time

Suppose the API accepts a report generation job:

```http
POST /report-jobs HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"reportType":"annual-transactions","year":2026}
```

Server replies:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /report-jobs/job-874
Cache-Control: no-store

{"jobId":"job-874","state":"QUEUED"}
```

**`202 Accepted` does not confirm the job finished.** The client needs to track a status resource, such as:

```http
GET /report-jobs/job-874 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "jobId":"job-874",
  "state":"RUNNING",
  "progress":{"percent":42},
  "version":7
}
```

A `GET` returning `200 OK` means **the status lookup call succeeded**, not that **the job succeeded**; the `state` field is still `RUNNING`.

Distinguish three lifecycles:

- **HTTP request lifetime:** from sending GET until reading the full response.
- **Observation lifetime:** how long the UI still wants to watch the job.
- **Job lifetime:** how long the backend processes until a final state such as `SUCCEEDED`, `FAILED`, or `CANCELLED`.

These three spans can differ completely. Closing a tab or aborting a polling GET **does not automatically cancel the job**.

## 2. Periodic Polling: Ask, Get an Immediate Answer, Wait, and Ask Again

**Periodic polling** is a model where the client calls the status endpoint on a schedule:

```text
Client                          Server
  │── GET /jobs/874 ────────────>│
  │<── 200 RUNNING ──────────────│
  │       wait 3 seconds         │
  │── GET /jobs/874 ────────────>│
  │<── 200 RUNNING ──────────────│
  │       wait 3 seconds         │
  │── GET /jobs/874 ────────────>│
  │<── 200 SUCCEEDED ────────────│
```

Characteristics:

1. Each GET normally returns a response **immediately after reading current state**.
2. The client controls the **rest interval** between calls; it can incorporate server hints.
3. HTTP exchanges are short requests, avoiding piling up many pending requests on the server.
4. When state has not changed, fresh requests still consume network, auth, gateway, logging, and state-read work.
5. Without caching/conditional requests, repeated responses may return identical JSON.

### Example Polling Load Calculation

Suppose **10,000 clients** are watching simultaneously, each calling GET status **every 2 seconds** at steady state:

\[
\text{Average request rate} \approx \frac{10\,000}{2}=5\,000\ \text{requests/second}
\]

This is a simple estimate, **excluding** retries, synchronized clients, backoff, CDN/caching, or multiple open screens. Reducing the interval to 0.2 seconds increases average requests roughly **10x** to **50,000 requests/second**.

**Do not choose intervals solely from "the UI wants it fast"** while ignoring watcher counts, data change frequency, DB read cost, and gateway limits.

## 3. Long Polling: Server Waits for **a Change** Before Returning Response

**Long polling** also uses regular HTTP requests, typically GET, yet **the server does not reply immediately when no update exists**. The server holds the request pending for a **bounded wait window**. When a new state appears or the window expires, the server returns **one complete HTTP response**; the client can then send the next request.

Example where the client already knows version 7:

```http
GET /report-jobs/job-874/changes?afterVersion=7&waitMs=15000 HTTP/1.1
Host: api.example.test
Accept: application/json
Cache-Control: no-cache
```

If state version 8 arrives after 4 seconds:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "jobId":"job-874",
  "state":"RUNNING",
  "version":8,
  "progress":{"percent":63}
}
```

If **no change occurs within 15 seconds**, the illustrative API can return:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store
```

In this contract:

- `200` + body means **new state is available**.
- `204` means **waited through the allowed window with no new state**; not that the job finished.
- After either case, the client can send the **next long-poll GET** with the confirmed cursor/version.
- Expiring `waitMs` on the server **is not necessarily an error**. A `204` response is **normal idle completion** by design here.

**This is an API convention, not a requirement that all long polling uses `204`.** Another API may return `200` with `changed=false`, or use conditional GET returning `304 Not Modified` where appropriate. What matters is a **consistent, time-bounded contract where clients distinguish no-change from errors**.

### Sequence Diagram

```mermaid
sequenceDiagram
    participant C as Client
    participant S as HTTP Server
    participant W as Worker
    C->>S: GET /changes?afterVersion=7&waitMs=15000
    Note over S: Check current version
    Note over S: Unchanged, hold request pending
    W->>S: Job update: version 8
    S-->>C: HTTP 200 + version 8
    C->>S: GET /changes?afterVersion=8&waitMs=15000
    Note over S: No change within 15s
    S-->>C: HTTP 204 No Content
    C->>S: GET /changes?afterVersion=8&waitMs=15000
```

Long polling **does not create an immortal HTTP connection**. It is a **sequence of finite HTTP exchanges**, each lasting longer than a normal GET yet still ending in a final response.

## 4. Comparison Table: Periodic Polling vs. Long Polling

| Criterion | Periodic polling | Long polling |
|---|---|---|
| GET reply time when unchanged | Usually near-immediate | Server holds until change or wait timeout expires |
| Request count when data rarely changes | Can be high if interval is short | Potentially lower, depending on wait window and reconnects |
| **Open** concurrent requests | Usually short-lived, few pending | Can approach the number of active watchers |
| Update delivery latency | On average influenced by interval | Can be low when server wakes immediately |
| Server resources | Repeated GET handling | Many pending waits, connections/streams, and state |
| Implementation cost | Simple | Needs wait/subscribe, deadlines, race prevention |
| Behavior through proxies | Usually easy compatibility | Must consider idle timeouts, max request duration, buffering |
| Network drop | Wait until next scheduled GET | Current wait lost; reconnect with version/cursor |
| Cache/ETag usage | Very useful for status GET | Can use validators, yet must control wait semantics |
| Best suited for | Slowly changing state, tolerable delay | Prompt updates, sparse changes, many watchers |
| Operational risks | Poll storms, DB read amplification | Concurrent pending waiters, connection exhaustion, fan-out spikes |

**Long polling is not always cheaper than polling.** With many watchers, the server may hold tens of thousands of pending requests, each consuming connection/stream capacity, memory, metric/tracing context, and sometimes a thread.

### Three Questions for Choosing a Model

1. How often does state change, and how much latency do users tolerate?
2. How many clients watch concurrently, and how many pending requests can the server hold?
3. Do networks/proxies/clients allow a request to wait 10–30 seconds, or are limits shorter?

If you need a **continuous event stream** delivering multiple updates in one response, consider **SSE** or **WebSockets** instead of calling long polling "streaming".

## 5. The `afterVersion` Parameter and the Missed-Update Problem

Why not simply send `GET /wait?waitMs=15000` without telling the server which state the client already knows?

Suppose:

```text
t=0.00   Client receives state version=7
t=0.05   Worker writes version=8
t=0.10   Client starts long poll
t=0.11   Server registers wait for "next change"
t=15.11  No further change, server returns no-change
```

If the server only waits for **new events after subscribing**, the client **misses version 8** even though the update happened between requests. This is a **lost wakeup/lost notification**.

### Right Approach: Send an Observed Version/Cursor

The client says: "I have already seen version 7; if current state is newer than 7, reply right away. Otherwise, wait at most 15 seconds."

```text
Client: afterVersion=7
Server (atomic):
   if currentVersion > 7:
       return current state immediately
   else:
       register waiter atomically
       wake up if version changes or deadline arrives
       re-check condition in a loop
```

**Condition check and waiter registration must share the same synchronization boundary** (lock, atomic subscribe protocol, or equivalent). If done separately, an update can occur **between check and subscribe**, opening a lost-signal window.

### Client Updates Version **Only After Successful Parse/Validation**

If the server returns version 8 JSON yet the network cuts mid-body, the client does not yet hold reliable state 8. It must not advance `lastSeenVersion` to 8 just because headers or the first few bytes arrived. Keep version 7 and call again; the server will return the latest state.

### Snapshot Version Differs from Event-Log Cursor

A status resource may only need the **latest** state: jumping from version 7 to 10, receiving snapshot version 10 suffices to know the job is `RUNNING` or `SUCCEEDED`.

However, for workflows needing **every event** (e.g., every transaction or audit notification), jumping from 7 to 10 with snapshot 10 drops events 8 and 9. You then need an **ordered event log, cursors/offsets, pagination/gap detection, and retention**, rather than treating "current version" as guaranteed delivery of every intermediate event.

## 6. Server Waiting Must Have a **Deadline**, Never Wait Forever

A solid long-poll endpoint enforces a **maximum wait** even if the client asks to wait longer:

```text
requestedWaitMs = 60000
serverMaxWaitMs = 15000
effectiveWaitMs = min(requestedWaitMs, serverMaxWaitMs)

When effectiveWaitMs expires:
    return normal no-change response per contract
    release pending waiter and request resources
```

Illustrative configuration:

| Cap | Example | Purpose |
|---|---:|---|
| Long-poll server wait | 15 seconds | End request even with no update |
| Proxy upstream read idle timeout | 25 seconds | Avoid cutting off during intended server wait |
| Client per-request timeout | 28 seconds | Allow network/TLS/queuing/response to finish |
| UI observation lifetime | 2 minutes | Stop watching afterward; job may keep running |
| Job execution deadline | 5 minutes | Bound worker, independent of HTTP polls |

These numbers **illustrate relationships**, not universal optimal settings. Mobile networks, multi-hop proxies, load balancer hard caps, large bodies, or server queuing delays require tailored margins. Crucially, **long-poll wait must be shorter than the effective timeouts of intermediate hops and the client**.

### Per-Hop Limits Do Not Propagate Automatically

```text
Browser ──> CDN ──> API Gateway ──> Application
   28s       20s         25s           15s wait
```

Here, the CDN enforces a 20-second wait limit, so a 15-second wait normally fits. However, if the application queues for 8 seconds **before starting the 15-second wait**, the 23-second total can hit the CDN limit. **Budget the entire request**, not only the event wait time.

### Idle Timeout Differs from Total Deadline

For example, NGINX `proxy_read_timeout` usually measures time **between two read operations from upstream**, not a total request deadline. If upstream sends heartbeats every 10 seconds and idle timeout is 20 seconds, a request can run much longer. Thus the server still needs a **server max wait/total request cap** to avoid infinite long polling.

## 7. Long-Poll Wait Expiry Is Not Default HTTP `408` or `504`

When the server **explicitly sets long-poll wait=15s** and no update occurs, finishing with **`204 No Content`** or a contracted no-change response is **normal completion**.

This differs from:

- **`408 Request Timeout`:** HTTP server did not receive the complete **request message** within the time it was prepared to wait. This is **not** the standard status for "no job update within 15 seconds."
- **`504 Gateway Timeout`:** gateway/proxy did not receive a **required upstream response** in time. A real 504 indicates a failure along the proxy/upstream path, not a "normal poll window ended."
- **Client local timeout:** Java `HttpTimeoutException`, JavaScript abort/`TimeoutError`, or `curl exit 28`. These are **not HTTP statuses**.
- **`429 Too Many Requests`:** polling too fast or exceeding quota; server asks client to slow down.
- **`503 Service Unavailable`:** status/queue service overloaded or under maintenance, possibly with `Retry-After`.

| Client observation | Real HTTP response? | Sensible handling |
|---|---|---|
| `200` + new version | Yes | Parse and update state/cursor |
| `204` per unchanged contract | Yes | Keep cursor, wait/reconnect |
| `304 Not Modified` with valid `If-None-Match` | Yes | Reuse old representation, do not parse body |
| `408` | Yes if status arrived | Investigate server waiting for incomplete request |
| `429` | Yes | Slow down, back off, and respect policy |
| `502`/`504` | Yes | Investigate proxy/upstream; bounded GET retry |
| Client times out before response | Not necessarily | Do not declare job `FAILED`; reconnect with confirmed cursor |
| `200` then body resets | Status arrived, body incomplete | Keep old cursor, discard partial JSON |

**Never turn every timeout into a business job failure.** Polling is an **observation** mechanism; the job may still be running or finished while the client lost connectivity.

## 8. Useful HTTP Headers for Polling

| Header | Role | Note |
|---|---|---|
| `Accept: application/json` | Client requests JSON representation | Proxy can still return HTML error body; check `Content-Type` |
| `Content-Type: application/json` | Server declares body media type | `204`/`304` have no new body to parse |
| `Cache-Control: no-store` | Prevents HTTP caches storing response per semantics | Good for sensitive/fast-changing status |
| `Cache-Control: private, no-cache` | Private cache only, must revalidate before reuse | Usable with conditional GET/ETag when designed properly |
| `ETag` | Validator for status representation | Not automatically a lossless event cursor |
| `If-None-Match` | Client requests conditional response | `304` only when matching, carries no body |
| `Retry-After` | Delay hint in specific HTTP contexts | Using as a polling hint on `200/202` is a custom API contract |
| `Vary` | Tells caches which request headers select representation | Review if status varies by Accept/auth |
| `Location` | URI pointed to by server, e.g., status resource after POST | Not mandatory on every `202` response |
| `Authorization`/`Cookie` | Authenticates status access | Never forward to unknown origins from arbitrary URLs |

### Conditional GET in Periodic Polling

Server previously returned:

```http
HTTP/1.1 200 OK
ETag: "job-874-v7"
Cache-Control: private, no-cache
Content-Type: application/json

{"jobId":"job-874","state":"RUNNING","version":7}
```

Client later sends:

```http
GET /report-jobs/job-874 HTTP/1.1
Host: api.example.test
If-None-Match: "job-874-v7"
Accept: application/json
```

If representation is unchanged:

```http
HTTP/1.1 304 Not Modified
ETag: "job-874-v7"
Cache-Control: private, no-cache
```

**`304` carries no new response body.** Client reuses the old representation under valid cache conditions. If no old representation exists, never invent JSON from status 304; perform a full GET per contract.

**`no-cache` is not `no-store`.** `no-cache` requires revalidation before reuse in HTTP caching; `no-store` prevents caches from storing the response per directive semantics.

### Is Conditional GET Equal to Long Polling?

No. A regular conditional GET with `If-None-Match` normally **returns `304` immediately** when unchanged. It only becomes long polling if the **server deliberately holds the request for a wait window** before deciding no-change, per an explicit contract. Both can be combined, yet that is an **API design choice**, not built-in ETag behavior.

## 9. Polling Hints, Backoff, and Jitter

If 10,000 clients receive `202` together and all poll at seconds 0, 5, 10, 15, the server can suffer a **thundering herd**: traffic spikes in bursts even if the average rate looks modest.

### Jitter Spreads Timing

For example, client picks a delay around 3 seconds:

```text
baseIntervalMs = 3000
jitterMs = random(-500, +500)
nextPollMs = clamp(baseIntervalMs + jitterMs, min=1000, max=15000)
```

In production, rather than one rigid interval for every client, delays can gradually grow when status stays unchanged. After transient errors, use **exponential backoff with jitter** and cap attempts.

### Separating No-Change, Transient Error, and Terminal State

- **No-change (`204`/`304` per contract):** no need to ramp heavy error backoff; simply schedule the next poll.
- **`429`/`503`:** honor valid `Retry-After` and rate-limit policy, throttle retries.
- **Network timeout/reset:** safe to retry GET within bounds, tracking quotas/deadlines and avoiding synchronized client reconnects.
- **`SUCCEEDED`/`FAILED`/`CANCELLED`:** stop polling, transition UI to final state.
- **`UNKNOWN` or `RUNNING`:** keep bounded tracking; never merge into `FAILED`.

### Parsing `Retry-After` with Correct Units

`Retry-After` can be delay-seconds:

```http
Retry-After: 5
```

or an HTTP-date:

```http
Retry-After: Sun, 29 Nov 2026 10:00:10 GMT
```

When parsing dates, consider clock skew; when the header is missing, malformed, or huge, apply fallback/clamping and deadlines. Using `Retry-After` as the **next long-poll interval** on `204` responses is a documented API convention; HTTP does not mandate it on every `204`.

## 10. Always Keep **At Most One Pending Long Poll** per Watch Stream

A very common client bug:

```javascript
// WRONG: interval opens a new GET even while the previous request is waiting.
setInterval(async () => {
  await fetch("/events?afterVersion=7&waitMs=15000");
}, 1000);
```

After 15 seconds, one client can hold roughly **15 concurrent long-poll requests**. Across 10,000 clients, that becomes over 100,000 pending requests, exhausting pools, connections/streams, or memory quotas.

### Correct Flow

```text
request A → wait for result/timeout → process response
                                       ↓
                             wait interval + jitter
                                       ↓
request B → wait for result/timeout → process response
                                       ↓
                                      ...
```

Start request B only once A finishes (or is cancelled/reconciled) and resources allow. Keep **cursor/version** aligned with validated responses.

When multiple tabs/components watch the same job, add **deduplication at the UI/state layer** or coordination so each component does not spin up an independent long-poll loop; never share credentials/status across distinct users/tenants.

## 11. "One-Response" Long Poll vs. "Multi-Event Stream" SSE

Mechanisms often conflated:

| Mechanism | Communication shape | How does new data arrive? |
|---|---|---|
| GET polling | Multiple short GETs | Immediate current response, client sleeps then asks again |
| Long polling | Multiple potentially long GETs | Each GET finishes with **one response** upon change or wait deadline |
| SSE | One `GET` with long-lived `text/event-stream` response | Server pushes multiple event frames inside the same response |
| WebSocket | Upgraded/established bidirectional channel | Both peers send messages per WebSocket protocol |
| Webhook | Server calls receiver's HTTP endpoint | Service pushes callbacks when events happen |

With SSE:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

event: progress
data: {"version":8,"percent":63}

event: completed
data: {"version":9,"state":"SUCCEEDED"}

```

These are **not two HTTP responses**; they are two SSE events **inside one HTTP response stream**. You must handle heartbeats, proxy buffering, reconnection, `Last-Event-ID` if supported by contract, event retention, and auth.

Long polling fits when you want **GET + finite JSON responses** over existing HTTP infrastructure; SSE/WebSockets fit continuous high-frequency updates or ultra-low-latency needs.

## 12. HTTP/1.1, HTTP/2, HTTP/3, and Long Requests

### HTTP/1.1 over TCP

- A long poll occupies an in-flight HTTP request on a connection per client/server implementation.
- Browsers limit concurrent connections per origin; multiple long polls can starve other requests, especially with small connection pools.
- `keepalive_timeout` normally governs connections **idle between requests**, not total duration of an awaiting response.
- HTTP/1.1 `Content-Length` and `Transfer-Encoding: chunked` determine body completeness; closing mid-body leaves an incomplete response.

### HTTP/2

- Multiplexes many streams on one TCP/TLS connection, avoiding a dedicated TCP connection per long poll.
- Still, HTTP/2 has **concurrent stream limits, flow control, memory, and server resource costs**; 10,000 pending GETs are not free.
- `RST_STREAM` cancels one stream; it is not automatically HTTP `408`/`504` and does not necessarily cancel the backend job.
- If the server sent status `200` and the body resets, the client has **response headers without a complete body**.

### HTTP/3

- Uses QUIC/UDP with integrated TLS 1.3, multiplexing streams at the QUIC layer.
- QUIC `RESET_STREAM`/`STOP_SENDING` are stream signals, not HTTP statuses.
- HTTP/3 also has stream/concurrency limits and gateway timeouts; do not assume requests can wait forever just because TCP is not used.

### Server Crash or Deployment Mid-Wait

Across all versions, a process restart causes pending requests to fail. Clients must **reconnect using their confirmed version/cursor** with backoff/jitter, never turning a connection reset into job `FAILED`. Servers must persist state externally if clients should resume seamlessly across instances.

## 13. Proxies, Load Balancers, and CDNs: Limits on a Long Request

Suppose the backend holds a long poll for 15 seconds:

```text
Browser  ──> CDN  ──> Reverse Proxy  ──> App Server
  28s         20s       25s read idle      15s wait
```

These limits can belong to multiple categories:

- **Connect timeout:** establishing upstream connection, not event wait time.
- **Response-header/first-byte timeout:** waiting for response to begin; can cut long polls if backend stays silent too long.
- **Read idle timeout:** max interval between two reads from upstream.
- **Total request duration/hard cap:** some CDNs/LBs impose a hard max per request regardless of heartbeats.
- **Send/write timeout:** server/proxy slow writing response back to client.
- **Keep-alive idle timeout:** idle gap **between requests**, distinct from an active handler waiting inside one request.

There is no universal "30-second standard HTTP timeout." Every service/stack has its own policy. If any tier cuts off before the backend returns a no-change response, the client may see `502`/`504`, a reset, or a local timeout; **this does not mean the watched job failed**.

### NGINX Configuration Example

Illustrative learning config — **never copy straight to production**:

```nginx
upstream status_api {
    server 127.0.0.1:8096;
    keepalive 16;
}

server {
    listen 8080;

    location /events {
        proxy_pass http://status_api;
        proxy_http_version 1.1;

        proxy_connect_timeout 3s;
        proxy_send_timeout 10s;
        proxy_read_timeout 25s;
    }
}
```

Here, the backend should hold a long poll for **less than** the effective upstream header/read timeout and client/CDN limits. A server stuck in a 15-second queue before starting a 15-second wait can exceed 25 seconds; an **overall deadline** is needed.

**`proxy_read_timeout 25s` is not a 25-second total request deadline**: NGINX typically treats it as the timeout between two upstream reads. If the backend sends data periodically, total duration can exceed 25s. With JSON long polling returning once at the end, the backend stays silent while waiting, so pick max wait and margins safely.

### Buffering: Long Polling vs. SSE

- Long polling returns **one complete response** on update or no-change; proxy buffering usually does not block sending the response after the handler finishes, though it can affect timing/size.
- SSE sends **many events within an open response**; proxy response buffering can trap events/heartbeats and add latency. For SSE, tune buffering, flushing, and heartbeats appropriately.
- For upload/request body streaming, `proxy_request_buffering` affects the opposite direction. Regular GET long polls **do not upload a body**.

Never aim to "disable all buffering and timeouts" so requests live forever: that risks exhausting connections/file descriptors and complicates rolling deploys.

## 14. Backend Design: Never Tie Up a Busy Thread Polling in a Loop

Every pending long poll needs a wait mechanism. A naive design:

```text
For each long-poll HTTP request:
    open DB connection
    for 15s:
        query DB every 100ms
        sleep 100ms
    return response
```

This pins many DB connections and **turns client polling into expensive backend polling**. With 5,000 concurrent long polls, 5,000 DB queries every 100 ms is massive.

### A Better Architecture

```mermaid
flowchart LR
    W["Worker / business update"] --> DB["Durable state + version"]
    W --> BUS["In-process notification / event bus"]
    C["Client: GET afterVersion=v"] --> API["Status API"]
    API --> DB
    API --> WAIT["Bounded pending waiter"]
    BUS --> WAIT
    WAIT --> API
    API --> C
```

Approach:

1. Client sends last-seen version/cursor.
2. Server reads **current state** and compares versions inside a lost-notification-free protocol.
3. If a newer version exists, reply immediately.
4. Otherwise, register a pending waiter with **deadline, capacity cap, and cancellation**.
5. Worker persists state/version durably, then emits notification **after commit**.
6. Waiter wakes up, **re-reads durable state**, and returns snapshot/version.
7. On timeout, return the contract's no-change response and release the waiter.

### Notifications Only Wake; Durable State Is the Source of Truth

An in-memory event bus can lose notifications on API restarts or dropped events. Thus woken waiters should **re-read state**; clients pass last-seen version on subsequent requests. Even if a notification is lost after state changed, the next long poll still sees the newer version in the durable store.

With multiple API instances, an in-RAM `notifyAll` on instance A **will not wake** waiters on instance B. You need distributed pub/sub, changefeeds, or an appropriate event fan-out architecture. You also still need a **maximum wait** so servers respond cleanly even if notifications get dropped.

### Bounding Pending Waiters

Example:

```text
maxPendingWaiters=2000
maxWaitMs=15000
maxWatchersPerUser=5
maxWatchersPerJob=200
globalOpenConnections/Streams limit=matched to infra
```

Numbers are illustrative. When quotas fill, the server can return **`429 Too Many Requests`** (caller exceeded quota) or **`503 Service Unavailable`** (admission capacity exhausted), with an appropriate retry hint.

**Never leave requests pending unboundedly** or tie one thread/blocking DB connection per waiter at large scale. Use asynchronous/nonblocking I/O, event-driven waits, and framework cancellation/cleanup at scale.

## 15. JavaScript Fetch: **Sequential** Periodic Polling

The example below only needs an endpoint returning **`200` status JSON**. It does not use long polling. Each GET has its own timeout, and requests never overlap.

```javascript
function sleepWithSignal(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(signal.reason ?? new Error("Cancelled"));
      return;
    }

    let timer;
    const onAbort = () => {
      clearTimeout(timer);
      signal?.removeEventListener("abort", onAbort);
      reject(signal.reason ?? new Error("Cancelled"));
    };

    timer = setTimeout(() => {
      signal?.removeEventListener("abort", onAbort);
      resolve();
    }, ms);

    signal?.addEventListener("abort", onAbort, { once: true });
  });
}

async function pollJobStatus(
  url,
  { userSignal, observationMs = 60000 } = {}
) {
  const deadline = performance.now() + observationMs;
  let failures = 0;

  while (performance.now() < deadline) {
    if (userSignal?.aborted) {
      throw userSignal.reason ?? new Error("Stopped observing");
    }

    const remaining = deadline - performance.now();
    const signal = AbortSignal.any([
      userSignal ?? new AbortController().signal,
      AbortSignal.timeout(Math.max(
        1, Math.min(3000, remaining)
      ))
    ]);

    let response;
    try {
      response = await fetch(url, {
        method: "GET",
        headers: { Accept: "application/json" },
        cache: "no-store",
        signal
      });
    } catch (error) {
      if (userSignal?.aborted) throw error;

      failures++;
      if (failures > 5) {
        return { observation: "UNAVAILABLE" };
      }

      const backoff = Math.min(
        15000, 1000 * 2 ** failures
      );
      await sleepWithSignal(
        Math.min(backoff, Math.max(0, deadline - performance.now())),
        userSignal
      );
      continue;
    }

    if (response.status === 429 ||
        response.status === 503) {
      failures++;
      if (failures > 5) {
        return { observation: "RATE_LIMITED_OR_UNAVAILABLE" };
      }
      await sleepWithSignal(
        Math.min(5000, Math.max(0, deadline - performance.now())),
        userSignal
      );
      continue;
    }

    if (response.status !== 200) {
      throw new Error(
        "Unexpected status lookup HTTP " + response.status
      );
    }

    const type = response.headers.get("Content-Type") ?? "";
    if (!type.toLowerCase().startsWith("application/json")) {
      throw new Error("Expected JSON status representation");
    }

    const job = await response.json();
    failures = 0;

    if (["SUCCEEDED", "FAILED", "CANCELLED"]
        .includes(job.state)) {
      return { observation: "TERMINAL", job };
    }

    if (!["QUEUED", "RUNNING", "ACCEPTED",
          "CANCELLING", "UNKNOWN"].includes(job.state)) {
      throw new Error("Unknown job state");
    }

    // 2–3 seconds, spreading timings across watchers.
    const delay = 2000 + Math.floor(Math.random() * 1000);
    await sleepWithSignal(
      Math.min(delay, Math.max(0, deadline - performance.now())),
      userSignal
    );
  }

  return { observation: "TIMED_OUT" };
}
```

Usage:

```javascript
const controller = new AbortController();

const outcome = await pollJobStatus(
  "/report-jobs/job-874",
  {
    userSignal: controller.signal,
    observationMs: 60000
  }
);

// "Stop watching" button only halts polling, does not cancel job:
// controller.abort(new Error("user stopped watching"));

console.log(outcome);
```

**Meaning:**

- A `while + await` loop keeps GETs **from overlapping**.
- `AbortSignal.timeout(3000)` applies to **one GET**, not worker lifetime.
- `observationMs=60000` is how long the client wants to watch; on expiry it returns `TIMED_OUT` without **auto-sending job cancellation**.
- `429`/`503` are retried within bounds, though the example intentionally uses simple backoff without parsing `Retry-After`; production needs full policy.
- `response.json()` can still fail after `200` if the body truncates; classify that error without assuming the job `FAILED`.
- `AbortSignal.any` requires runtime support; provide fallbacks on older client runtimes.
- When reading sensitive state, endpoints still need authorization, cache policies, size limits, and schema validation.

### Why Avoid Blindly Using `setInterval`?

`setInterval` does not know whether the previous request finished. When the network slows down, subsequent callbacks launch fresh GETs, causing **overlapping requests**. An `await` loop keeps execution ordered and bounds capacity.

## 16. JavaScript Fetch: Long Polling with Cursor and Timeout Longer Than Wait

This example uses the contract:

- `GET /events?since=N&waitMs=15000`;
- `200` JSON with `version` greater than N;
- `204` unchanged through server wait deadline;
- `429`/`503` overload/rate-limit;
- `408`/`502`/`504` or network exceptions are exchange failures, **not automatically job `FAILED`**.

```javascript
function waitWithAbort(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(signal.reason ?? new Error("Cancelled"));
      return;
    }

    const timer = setTimeout(finish, ms);

    function abort() {
      clearTimeout(timer);
      signal?.removeEventListener("abort", abort);
      reject(signal.reason ?? new Error("Cancelled"));
    }

    function finish() {
      signal?.removeEventListener("abort", abort);
      resolve();
    }

    signal?.addEventListener("abort", abort, { once: true });
  });
}

async function followVersionedState(
  baseUrl,
  {
    initialVersion = 0,
    userSignal,
    observationMs = 90000
  } = {}
) {
  const deadline = performance.now() + observationMs;
  const serverWaitMs = 15000;
  const clientRequestCapMs = 19000;
  let cursor = initialVersion;
  let transientFailures = 0;

  while (performance.now() < deadline) {
    if (userSignal?.aborted) {
      throw userSignal.reason ?? new Error("Stopped watching");
    }

    const remaining = deadline - performance.now();
    if (remaining <= 0) break;

    const effectiveWaitMs = Math.min(
      serverWaitMs,
      Math.max(0, Math.floor(remaining) - 3000)
    );

    const url = new URL(baseUrl, location.href);
    url.searchParams.set("since", String(cursor));
    url.searchParams.set("waitMs", String(effectiveWaitMs));

    // Request timeout exceeds server wait, while staying
    // within observation deadline as far as possible.
    const requestTimeout = Math.max(
      1,
      Math.min(
        clientRequestCapMs,
        remaining,
        effectiveWaitMs + 3500
      )
    );
    const signal = AbortSignal.any([
      userSignal ?? new AbortController().signal,
      AbortSignal.timeout(requestTimeout)
    ]);

    let response;
    try {
      response = await fetch(url.href, {
        method: "GET",
        headers: { Accept: "application/json" },
        cache: "no-store",
        signal
      });
    } catch (error) {
      if (userSignal?.aborted) throw error;

      // Failed request confirms no new version.
      transientFailures++;
      if (transientFailures > 6) {
        return {
          observation: "CONNECTION_UNAVAILABLE",
          lastConfirmedVersion: cursor
        };
      }
      const backoff = Math.min(
        10000, 500 * 2 ** transientFailures
      );
      await waitWithAbort(
        Math.min(backoff, Math.max(0, deadline - performance.now())),
        userSignal
      );
      continue;
    }

    if (response.status === 200) {
      const type = response.headers.get("Content-Type") ?? "";
      if (!type.toLowerCase().startsWith("application/json")) {
        throw new Error("Expected JSON long-poll result");
      }

      const update = await response.json();
      if (!Number.isSafeInteger(update.version) ||
          update.version <= cursor) {
        throw new Error("Invalid or stale version");
      }

      // Confirm cursor ONLY AFTER successful receive/parse.
      cursor = update.version;
      transientFailures = 0;
      console.log("Updated version", cursor, update);

      if (["SUCCEEDED", "FAILED", "CANCELLED"]
          .includes(update.state)) {
        return {
          observation: "TERMINAL",
          lastConfirmedVersion: cursor,
          update
        };
      }
      continue; // Start next long poll, no overlap.
    }

    if (response.status === 204) {
      // Normal no-change per contract; keep cursor intact.
      transientFailures = 0;
      const jitter = 100 + Math.floor(Math.random() * 400);
      await waitWithAbort(
        Math.min(jitter, Math.max(0, deadline - performance.now())),
        userSignal
      );
      continue;
    }

    if ([429, 502, 503, 504].includes(response.status)) {
      transientFailures++;
      if (transientFailures > 6) {
        return {
          observation: "SERVER_UNAVAILABLE",
          lastConfirmedVersion: cursor
        };
      }
      const backoff = Math.min(
        10000, 500 * 2 ** transientFailures
      );
      await waitWithAbort(
        Math.min(backoff, Math.max(0, deadline - performance.now())),
        userSignal
      );
      continue;
    }

    throw new Error(
      "Unexpected long-poll HTTP " + response.status
    );
  }

  return {
    observation: "TIMED_OUT",
    lastConfirmedVersion: cursor
  };
}
```

Usage:

```javascript
const controller = new AbortController();

const result = await followVersionedState(
  "/events",
  {
    initialVersion: 0,
    userSignal: controller.signal,
    observationMs: 90000
  }
);

console.log(result);
```

### Step-by-Step Takeaways

1. **One outstanding GET** at a time, preventing overlapping requests.
2. `since` carries the **client-confirmed version**; error responses never mutate the cursor.
3. `waitMs` is a **maximum request**; the server must still clamp it.
4. Request timeout is set **longer than expected server wait** so the caller does not abort right before every no-change response.
5. On `204`, **do not parse a JSON body**; keep cursor and issue the next request.
6. On `200`, read the full body before validating `version` and updating.
7. On `429`/`503`/`504`, do not assume business work failed; use bounded retries and jitter.
8. On observation deadline, **stop watching**, without auto-cancelling the job.
9. Handle `Retry-After`, auth/CORS/URL policies, and full state schemas in production; this example intentionally simplifies those parts.
10. Very near the observation deadline, `effectiveWaitMs` can hit 0: the server should return current state or no-change immediately rather than starting a wait longer than remaining time.

**Body error note:** `response.json()` after `200` can still throw on stream resets/truncated JSON; the example does not separately catch that error. In real systems, classify it, **keep the old cursor**, and apply bounded retries instead of marking the job `FAILED`.

## 17. Java 17 HttpClient: A Long-Waiting GET Is Still a Bounded HTTP Request

Java `java.net.http.HttpClient` separates new-connection timeout from per-request timeout:

- `HttpClient.Builder.connectTimeout(Duration)` covers connection establishment per API.
- `HttpRequest.Builder.timeout(Duration)` limits one HTTP request per Java semantics.
- `HttpTimeoutException` is a **local timeout**, not HTTP response `408` or `504`.
- `HttpResponse.statusCode()` can be `200`/`204`/`429`/`504` when the client actually receives that response.

The Java 17 example below uses **Jackson Databind** (an external dependency outside the JDK) to read `version` from JSON. The demo host is localhost `127.0.0.1:8096`, matching the server in the next section.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class LongPollingClientDemo {
    static final ObjectMapper JSON = new ObjectMapper();
    static final String ENDPOINT =
        "http://127.0.0.1:8096/events";

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        long cursor = 0;
        long started = System.nanoTime();
        long budget = Duration.ofSeconds(60).toNanos();
        int failures = 0;

        while (System.nanoTime() - started < budget) {
            // Demo server caps waitMs at 5000 ms.
            String url = ENDPOINT
                + "?since=" + cursor + "&waitMs=5000";

            HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(8))
                .GET()
                .build();

            try {
                HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8
                    )
                );

                int status = response.statusCode();
                if (status == 204) {
                    // No body and no new version.
                    failures = 0;

                } else if (status == 200) {
                    JsonNode root = JSON.readTree(response.body());
                    long next = root.path("version")
                        .asLong(-1);

                    if (next <= cursor) {
                        throw new IllegalStateException(
                            "Stale or invalid server version"
                        );
                    }

                    // Advance cursor only after successful body parse.
                    cursor = next;
                    failures = 0;
                    System.out.println(
                        "Update version=" + cursor
                        + " body=" + response.body()
                    );

                } else if (status == 429
                        || status == 503
                        || status == 502
                        || status == 504) {
                    failures++;
                    System.err.println(
                        "Transient HTTP status=" + status
                    );

                } else {
                    throw new IllegalStateException(
                        "Unexpected HTTP " + status
                    );
                }

            } catch (HttpTimeoutException e) {
                failures++;
                System.err.println(
                    "Local request timeout; cursor stays " + cursor
                );
            } catch (IOException e) {
                failures++;
                System.err.println(
                    "I/O error: " + e.getClass().getSimpleName()
                );
            }

            if (failures > 5) {
                System.err.println(
                    "Observation unavailable; job state unknown"
                );
                break;
            }

            // Small jitter avoids synchronized reconnects.
            Thread.sleep(
                100 + ThreadLocalRandom.current().nextInt(400)
            );
        }

        System.out.println(
            "Stopped observing. Last confirmed version=" + cursor
        );
    }
}
```

### Notes on the Java Code

- Add **Jackson Databind** to the project; `JsonNode/ObjectMapper` are not included in the JDK.
- The demo server only emits `version` with no terminal job state, so the client **stops only after the 60-second budget** or exceeding the failure count.
- When `204` is seen, the long-poll request still succeeded and the cursor does not change.
- Each GET has an 8-second timeout while the server holds at most 5 seconds; adjust margin for real networks/proxies.
- `HttpRequest.timeout` does not share an overall deadline across loop attempts; the code uses `System.nanoTime()` separately. A GET near the deadline can slightly exceed total budget because it does not clamp timeout to remaining budget.
- `IOException` after headers/body can reflect an incomplete response; never infer an HTTP status from an exception.
- `URLEncoder` and `ThreadLocalRandom` appear in imports, though the example URL only uses integers and needs no arbitrary string encoding.
- For production long polling, handle `Retry-After`, body size limits, JSON schemas, auth, conditional GETs, and tracing; this illustrates the happy/core path.

## 18. Java HttpServer Localhost: Long Polling **Without Lost Wakeups**

To observe a server waiting and replying when a new version appears, stand up an HTTP server bound strictly to `127.0.0.1`. This test uses no DB or event bus; a `version` variable in RAM is guarded by a `synchronized` monitor.

Demo contract:

```text
GET /events?since=0&waitMs=5000
    → 200 JSON if current version > since
    → 204 if no change within <= 5s
    → 429 if too many pending waiters

POST /publish
    → increments version by 1 then wakes waiters
    → returns 200 JSON with new version
```

Save as `LongPollServerDemo.java`, run with JDK 17+:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class LongPollServerDemo {
    private static final Object MONITOR = new Object();
    private static long version = 0;
    private static final Semaphore SLOTS = new Semaphore(4);

    static void respond(
        HttpExchange ex, int status, String type, String body
    ) throws IOException {
        ex.getResponseHeaders().set(
            "Cache-Control", "no-store"
        );

        if (status == 204) {
            ex.sendResponseHeaders(204, -1);
            return;
        }

        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set("Content-Type", type);
        ex.sendResponseHeaders(status, bytes.length);

        try (var out = ex.getResponseBody()) {
            out.write(bytes);
        }
    }

    static long queryNumber(
        String query, String key, long fallback
    ) {
        if (query == null) return fallback;

        for (String pair : query.split("&")) {
            String[] parts = pair.split("=", 2);
            if (parts.length == 2 && parts[0].equals(key)) {
                return Long.parseLong(parts[1]);
            }
        }
        return fallback;
    }

    static void handleEvents(HttpExchange ex)
        throws IOException {
        if (!"GET".equals(ex.getRequestMethod())) {
            respond(ex, 405, "text/plain", "GET required");
            return;
        }

        final long since;
        final long waitMs;

        try {
            String query = ex.getRequestURI().getRawQuery();
            since = queryNumber(query, "since", 0);
            waitMs = queryNumber(query, "waitMs", 5000);
        } catch (NumberFormatException e) {
            respond(ex, 400, "text/plain", "Bad query number");
            return;
        }

        if (since < 0 || waitMs < 0 || waitMs > 5000) {
            respond(ex, 400, "text/plain", "Out of range");
            return;
        }

        if (!SLOTS.tryAcquire()) {
            ex.getResponseHeaders().set("Retry-After", "1");
            respond(ex, 429, "text/plain", "Too many waiters");
            return;
        }

        try {
            long deadline = System.nanoTime()
                + TimeUnit.MILLISECONDS.toNanos(waitMs);
            long seen;

            synchronized (MONITOR) {
                // Check and wait inside the SAME monitor.
                // Object.wait releases MONITOR while waiting.
                while (version <= since) {
                    long remaining =
                        deadline - System.nanoTime();
                    if (remaining <= 0) break;

                    TimeUnit.NANOSECONDS.timedWait(
                        MONITOR, remaining
                    );
                }
                seen = version;
            }

            if (seen > since) {
                String body =
                    "{\"version\":" + seen
                    + ",\"state\":\"RUNNING\"}";
                respond(ex, 200, "application/json", body);
            } else {
                respond(ex, 204, "text/plain", "");
            }

        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            respond(ex, 503, "text/plain", "Interrupted");

        } finally {
            SLOTS.release();
        }
    }

    static void handlePublish(HttpExchange ex)
        throws IOException {
        if (!"POST".equals(ex.getRequestMethod())) {
            respond(ex, 405, "text/plain", "POST required");
            return;
        }

        long next;
        synchronized (MONITOR) {
            version++;
            next = version;
            MONITOR.notifyAll();
        }

        respond(ex, 200, "application/json",
            "{\"publishedVersion\":" + next + "}");
    }

    public static void main(String[] args)
        throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8096), 0
        );

        server.createContext("/events", ex -> {
            try {
                handleEvents(ex);
            } finally {
                ex.close();
            }
        });

        server.createContext("/publish", ex -> {
            try {
                handlePublish(ex);
            } finally {
                ex.close();
            }
        });

        server.setExecutor(
            Executors.newFixedThreadPool(8)
        );
        server.start();

        System.out.println(
            "Long poll demo on http://127.0.0.1:8096"
        );
        // Stop with Ctrl+C after the exercise.
    }
}
```

### Why Do the Monitor and `while` Prevent Lost Wakeups?

On the GET handler side:

1. Enter `synchronized (MONITOR)`.
2. Check `version <= since`.
3. If unchanged, call `timedWait`, **releasing the lock while waiting**.
4. On the publish side, enter the same monitor, **increment `version`, then call `notifyAll()`**.
5. Waiter wakes up, reacquires lock, and **re-checks condition in `while`**.

Because check and wait are coordinated by the same monitor, an update cannot slip into a "checked yet not subscribed" gap as happens in buggy implementations. The `while` loop also handles **spurious wakeups**: never assume an event occurred just because `wait()` returned.

### Meaning of the 4-Waiter Limit

`Semaphore(4)` allows at most four requests in the waiting area in the demo; a fifth request gets `429` with `Retry-After: 1`. This illustrates **admission control**. In production, apply per-caller/tenant rate limits, pending request caps, async runtimes, and proper resource management.

### Intentional Limitations of the Demo

- All state lives in **single-process RAM**; restarting loses `version`.
- No auth/authorization, real jobs, event log, or body validation on `POST /publish`.
- `POST /publish` mutates state by incrementing version with **no idempotency**; never blindly retry after timeout.
- `notifyAll()` wakes all waiters: can cause fan-out spikes with many watchers; production needs pub/sub and proper scheduling.
- Each long poll occupies one server handler/thread in the demo; unsuitable for tens of thousands of watchers.
- If an HTTP client disconnects mid-wait, the demo **does not detect disconnect immediately**; the waiter keeps occupying a slot until an update or max wait. Real frameworks need cancellation/async I/O.
- `GET /events` returns a **current version snapshot**, not guaranteeing delivery of **every event** between two versions. A lossless event feed needs dedicated cursors/logs/retention.
- Unlike body-size caps in some other examples, this demo omits request header size caps, connection quotas, graceful shutdown, and worker lifetimes; use on loopback solely for learning.

## 19. Practicing with `curl`: Wait, Receive Update, Expire, and Timeout

Start `LongPollServerDemo.java` in terminal A:

```bash
java --add-modules jdk.httpserver LongPollServerDemo.java
```

Server listens on `127.0.0.1:8096`, with state `version` starting at 0. The commands below are for test/localhost; never fire mass long polls at production.

### A. No Event: Server Returns `204` After Up to 5 Seconds

In terminal B:

```bash
curl --silent --show-error --include \
  --connect-timeout 2 \
  --max-time 8 \
  --write-out '\nhttp=%{http_code} exit=%{exitcode} total=%{time_total}s\n' \
  'http://127.0.0.1:8096/events?since=0&waitMs=5000'
```

If nobody publishes:

- GET is **held waiting nearly 5 seconds** (subject to scheduling/network variance).
- Server returns `204 No Content`.
- Curl normally reports `exit=0`, `http=204` if transfer completed.
- No JSON body exists to parse.
- Job/event did not change; **not an HTTP 408 or 504 error**.

### B. Event Occurs While Request Is Pending: Returns `200` Early

In terminal B, start another long-poll request:

```bash
curl --silent --show-error --include \
  --max-time 8 \
  'http://127.0.0.1:8096/events?since=0&waitMs=5000'
```

Before 5 seconds elapse, in terminal C:

```bash
curl --silent --show-error --include \
  --request POST \
  'http://127.0.0.1:8096/publish'
```

Server increments version from 0 to 1 and wakes the pending waiter. Terminal B can show:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"version":1,"state":"RUNNING"}
```

Call again:

```bash
curl --silent --show-error --include \
  'http://127.0.0.1:8096/events?since=0&waitMs=5000'
```

Because **current version exceeds 0**, the server must **return `200` immediately**, without waiting for the next update. That property prevents **lost wakeups**.

Conversely, passing `since=1` with no further publishes causes the server to wait up to 5 seconds then return `204`:

```bash
curl --silent --show-error --include \
  'http://127.0.0.1:8096/events?since=1&waitMs=5000'
```

### C. Caller Expires Before Server Finishes Waiting

```bash
curl --silent --show-error \
  --max-time 2 \
  --write-out 'http=%{http_code} curl_exit=%{exitcode}\n' \
  'http://127.0.0.1:8096/events?since=999&waitMs=5000'
```

Here `since=999` is deliberately higher than the demo's current version, so no event wakes it. Curl **can** exhaust local `--max-time 2` before the server hits `waitMs=5000`, normally reporting **exit code 28** and no applicable status (`http=000`).

**`curl exit 28` is not HTTP `408`, `504`, or `28`.** This is a tool timeout. The backend may keep holding the waiter until max wait if it has not detected the disconnect, as warned in the demo notes.

### D. Bad Parameters and Too Many Waiters

```bash
curl --include \
  'http://127.0.0.1:8096/events?since=abc&waitMs=5000'

curl --include \
  'http://127.0.0.1:8096/events?since=0&waitMs=60000'
```

Per the demo contract, both return **`400`** for invalid parameters or exceeding max wait, rather than letting callers hold requests indefinitely.

If more than four GETs are pending concurrently in the demo, the request unable to acquire a slot receives **`429`** with `Retry-After: 1`. You do not need a script spawning thousands of connections to test this cap; a handful of localhost terminals suffices.

### Curl Exit Code and HTTP Status Are Two Different Numbers

| Observation | Right interpretation |
|---|---|
| `http=200 exit=0` | Complete JSON update received per tool |
| `http=204 exit=0` | Normal no-change response from demo API |
| `http=429 exit=0` | HTTP 429 response present; curl exits 0 on 4xx by default |
| `http=000 exit=28` | Local transfer timeout before an applicable status |
| `http=504 exit=0` | Gateway actually returned HTTP 504 while fail-on-status was off |
| `http=200 exit=18` | Likely status 200 with truncated body per transfer framing |

If you want curl to exit non-zero on HTTP 4xx/5xx, use `--fail-with-body` on supporting versions; that changes **exit code**, not the server's HTTP status. For truncated bodies or network errors, check I/O exit codes separately.

## 20. Failure After Response Headers: Status Arrived, Update Not Confirmed

A long poll may begin returning a new version:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 100

{"version":8,"state":"RUNNING",
```

Then the connection resets before the full body arrives. Two facts hold:

1. Client **received HTTP status `200`**.
2. Client **did not receive a complete JSON representation**, so version 8 must not be treated as confirmed.

On reconnect:

```text
lastConfirmedVersion remains 7
GET /events?since=7&waitMs=15000
```

The server sees version > 7 and returns the latest state immediately (if the snapshot is still retained). Never bump the cursor to 8 just because `"version":8` appeared inside a broken partial body.

### HTTP Framing Must Also Be Complete

- HTTP/1.1 with `Content-Length`: missing bytes means incomplete.
- HTTP/1.1 chunked: missing valid terminating chunk means incomplete.
- HTTP/2/3: stream reset or abnormal end can leave the body incomplete.
- `Content-Encoding: gzip`: client may receive some compressed bytes lacking trailer/checksum; decoder reports failure.
- `204`/`304` semantically have **no new body**, so never parse them as JSON.

For a **versioned state snapshot**, retrying GET with the old version is usually safe. For an **event feed** needing every event, keep cursors and sufficient retention to replay missed events; if a cursor expired, the API should return a meaningful error per contract, such as `410 Gone` when history is unrecoverable, guiding the client to fetch a fresh snapshot.

### Long Polling Does Not Guarantee "Exactly Once"

Network issues can cause a client to receive the same snapshot version twice; that is harmless when state updates are idempotent. However, if each received event triggers side effects like payouts or emails, you need **event IDs/deduplication** rather than counting HTTP responses.

## 21. Caching, Redirects, Authentication, and CORS Can Break Polling

### Caching Makes Stale State Stick Too Long

If a client GETs `RUNNING` status through a CDN cache that does not revalidate and keeps returning stale representations, the UI never learns the job became `SUCCEEDED`. Solutions depend on contract: `Cache-Control: no-store` for sensitive statuses; or `private, no-cache` + `ETag/If-None-Match` with exact revalidation.

When long polling waits for events, **never allow a shared cache to serve an old `204` no-change response for a fresh GET**. Set proper cache headers and check CDN overrides.

### Redirects to Login Pages

An API may return `302` to `/login` when a session expires. If Fetch auto-follows redirects and receives `200` HTML, `response.json()` throws a parser error.

Inspect **`response.url`, redirect chain, `Content-Type`, and auth state** instead of blaming event/cursor bugs. In Java HttpClient, configure and observe redirect policy explicitly.

### CORS with Browser Fetch

If the status API lives on another origin, grant proper CORS permissions to the frontend. Reading custom response headers (such as `ETag`, `Location`, `Retry-After` if not auto-exposed by browsers) may require `Access-Control-Expose-Headers`. Non-standard request headers can trigger preflight checks.

A `TypeError: Failed to fetch` in browsers **does not pinpoint DNS/TCP failures**; it may be CORS, TLS, mixed content, or browser policy. Cross-check DevTools Network, gateway logs, and request IDs.

### Forwarding Tokens to Arbitrary URLs

If an API returns `statusUrl` or `Location`, neither client nor server may blindly forward `Authorization` to unknown domains. Resolve relative URIs properly, enforce origin/path allowlists, and scope credentials. Backend consumers fetching user-supplied URLs face SSRF risk; call only permitted endpoints.

## 22. Cancelling Polling Is Not Cancelling the Job

A user closes the tab or clicks **"Stop watching"**:

- Periodic polling stops issuing new GETs.
- A pending long poll can be cancelled via `AbortController.abort()`, `CompletableFuture.cancel(true)`, or closing the stream per library.
- Gateway/backend **may or may not immediately detect** the client stopped waiting.
- **The business job is not automatically rolled back**, especially if results already committed.

To actually cancel the job, the API needs its own contract:

```http
POST /report-jobs/job-874/cancel HTTP/1.1
Host: api.example.test
Accept: application/json
```

It may return:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"jobId":"job-874","state":"CANCELLING"}
```

Even then, the client must query status to learn whether the job reached `CANCELLED` or already `SUCCEEDED` before cancellation arrived. `202` on the cancel endpoint **is not proof that cancellation completed**.

A long poll purely to **observe status** normally uses `GET` with safe/idempotent semantics. Endpoints that **create jobs, publish events, or cancel tasks** have side effects and must use appropriate methods and idempotency contracts, never turning GET into a state-mutating call.

### Polling Client Times Out, Worker Can Still Finish

When a client sees `HttpTimeoutException`/`AbortError` after 15 seconds, that applies only to **that GET waiting for updates**. A worker may update state at the exact moment the response drops. Re-query using the confirmed cursor/version; never POST a duplicate job simply because a **status poll** failed.

## 23. Tracing and Metrics to Locate Bottlenecks

Flows spanning many short requests or multiple long polls need to **correlate the entire observation lifecycle**, not just trace one GET.

Illustrative application log example:

```text
operation_id=job-874
watcher_id=watch-52
request_id=http-909
protocol=HTTP/2
method=GET
route=/events
cursor_in=7
cursor_out=8
wait_requested_ms=15000
wait_actual_ms=4700
response_status=200
body_complete=true
close_reason=event_available
active_waiters_at_start=817
```

On normal expiry:

```text
operation_id=job-874
cursor_in=8
cursor_out=8
wait_requested_ms=15000
wait_actual_ms=15001
response_status=204
close_reason=no_change_deadline
```

When caller stops waiting:

```text
operation_id=job-874
cursor_in=8
response_status=none
close_reason=client_disconnect
wait_actual_ms=3000
```

This is purely an **illustrative telemetry schema**, not standard HTTP headers. `response_status=none` indicates **telemetry at that hop saw no completed status**, not an actual HTTP status.

### Metrics to Monitor

| Metric | Question |
|---|---|
| `poll_requests_per_second` | Are status GET rates spiking abnormally? |
| `longpoll_active_waiters` | How many requests are currently pending? |
| `longpoll_wait_duration` | Distribution of actual wait durations? |
| `longpoll_200_updates` | How many GETs returned updates? |
| `longpoll_204_no_change` | How many GETs simply hit wait deadline? |
| `longpoll_429_rejected` | Are capacity/rate limits being hit? |
| `client_aborted_waits` | Are many clients timing out before server max wait? |
| `gateway_504_for_status` | Are proxies cutting off long-waiting requests? |
| `cursor_gap_or_expired` | Are events lost or cursors expiring? |
| `status_store_read_latency` | Are state queries slow or costly? |
| `event_fanout_duration` | How long does one update take to reach all watchers? |
| `job_terminal_latency` | How long does the job actually take to complete? |

**Do not sum GET polling latencies into job execution time.** A 45-second job watched via three 15-second long polls does not mean the worker executed three times. Track **submission, queue, execution, status visibility, and client observation** separately.

### Finding the Cause of `504`

When a long-poll GET returns `504`:

1. Confirm whether the client **received a real HTTP `504`** from a gateway or hit a local timeout.
2. Identify which hop timed out using gateway error logs, not just the browser.
3. Compare server `waitMs`, pre-wait queue time, and proxy total/read/header limits.
4. Check whether the event notification arrived before the handler registered without waking it (lost wakeup).
5. Inspect thread pools, connection pools, DB wait, and active waiter counts.
6. Adjust settings **with evidence**: lower max wait or raise limits with margin, rather than disabling all timeouts.
7. Ensure clients reconnect **using their confirmed cursor**, with backoff/jitter.

## 24. Diagnostic Test Suite

Run any tests spawning many pending requests, aborts/timeouts, or proxy disruptions strictly on **loopback/authorized staging**.

| Test case | Scenario | What to prove |
|---|---|---|
| **A. Steady polling** | Status GET every 3s | No overlapping requests |
| **B. Unchanged state** | Long poll version N, no publish | Server finishes with no-change after max wait |
| **C. Early update** | Publish after 2s | Pending GET returns 200 before deadline |
| **D. Update before subscribe** | Version increments right before long poll | GET replies immediately because `currentVersion > since` |
| **E. Spurious wakeup** | Waiter wakes while version unchanged | Loop re-checks condition, no fake event sent |
| **F. Server overload** | Exceed pending waiter limit | HTTP 429/503 with retry policy |
| **G. Short client timeout** | `--max-time < waitMs` | Curl exits 28; no fabricated HTTP 408/504 |
| **H. Low proxy timeout** | Upstream wait exceeds read/header cap | Gateway may 504/reset, client preserves cursor |
| **I. Truncated response body** | 200 + incomplete JSON | Confirmed version does not advance |
| **J. Conditional GET** | Matching `If-None-Match` | `304` carries no new body |
| **K. Expired cursor** | Event log purged unread entries | Contract error/recovery; never pretends caught up |
| **L. Browser closes tab** | Abort pending poll | Waiter cleaned up; business job does not auto-cancel |
| **M. Load balancer rolling deploy** | Instance holding long polls restarts | Client reconnects, version durable |
| **N. Many watchers on one update** | 1 event wakes many | Fan-out bounded, no sustained thundering herd |
| **O. HTTP/2 multiplexing** | Cancel one stream | Sibling streams continue |
| **P. Job `SUCCEEDED`** | Final state appears | Client stops polling rather than calling GET every 3s forever |
| **Q. Auth/CORS error** | Session expired or cross-origin | Does not mistake login HTML/CORS for no-change |
| **R. Very long `Retry-After`** | Header exceeds remaining budget | Honors deadline/policy, avoids infinite wait |
| **S. Disconnect during publish** | Update arrives simultaneously with network reset | Reconnects from last-confirmed cursor without losing state snapshot |

### Primary Testing Goals

Testing just "server returns 200" is not enough. Good long polling guarantees:

- **No missed changes** under the published snapshot/event-feed semantics.
- **No duplicate side effects** when clients retry status-reading GETs.
- **Bounds** on wait duration, concurrent waiters, and retries.
- **Cleanup** when timers expire or callers disconnect.
- **Recovery paths** across restarts, proxy resets, or expired cursors.
- **Separation** between transport/local timeouts, HTTP statuses, and job states.

## 25. Common Mistakes

| Mistake | Why it is wrong | Right approach |
|---|---|---|
| Long polling = server holds connection forever | Proxy/client limits and finite resources exist | Max wait and no-change response |
| `204` means job finished | In the contract, `204` only means no-change | Keep cursor, send next GET |
| Using `408` for every "no update" | 408 means server did not receive full request | `204`/`200` no-change per contract |
| Treating `curl exit 28` as HTTP 504 | Curl exit codes differ from HTTP statuses | Log exit code and `http_code` separately |
| Using `setInterval` to fire long polls | GETs overlap | One outstanding request, `await` before next |
| Registering wait after check unsynchronized | Update can be lost between check and subscribe | Atomic check-and-subscribe |
| Storing version only in memory with no durable state | Restarts lose state | Durable snapshot/event log |
| Treating snapshot version as a lossless event log | Intermediate events can be skipped | Cursor/sequence log + gap handling |
| Advancing cursor before reading full JSON | Body reset drops updates | Update only after validation |
| Client timeout shorter than server wait | Client always aborts before normal response | Timeout hierarchy with margin |
| Treating `proxy_read_timeout` as total deadline | Usually idle between reads | Separate server max wait and total budget |
| Raising max wait without concurrency limits | Exhausts file descriptors/threads | Pending waiter caps and async I/O |
| Polling every 100ms for all clients | Very high RPS | Reasonable intervals, ETag/jitter |
| Ignoring `429`/`503` | Retry storms | Backoff, `Retry-After`, and quotas |
| Seeing status GET `200` as job success | Status GET and job state differ | Inspect `state` |
| Cancelling long poll cancels payment/report | Only stops observation | Separate business cancel API |
| Parsing `304` as JSON | `304` has no new body | Use cached representation |
| Caching no-change responses too long | Client never receives new version | `no-store` or proper revalidation |
| Following arbitrary `Location` with bearer token | Credential leak / SSRF | Origin/path allowlist and auth scoping |
| Reading only browser errors, ignoring gateway | Misses which hop timed out | Multi-hop tracing |
| Polling forever when tab is unused | Wastes resources | Observation deadlines and cleanup |

## 26. Self-Check Exercises

**Question 1.** How does periodic polling differ from long polling in how the server responds when state has not changed?

**Answer:** Periodic polling returns current state immediately and the client sleeps before the next GET. Long polling holds the request up to a bounded wait window to wait for an update or finish with a no-change response.

**Question 2.** There are 10,000 clients, each calling GET status every 2 seconds. Roughly what is the steady-state request rate?

**Answer:** About 5,000 requests/second at steady state, before accounting for retries or other factors.

**Question 3.** A long-poll API returns `204 No Content` after 15 seconds with no update. Does that mean the job `FAILED` or `DONE`?

**Answer:** No. Under the example contract, `204` only indicates the wait window expired without a change.

**Question 4.** Why send `afterVersion`/`since` on every long poll?

**Answer:** So the server knows which version the client already confirmed, replies immediately if a newer version exists, and avoids missing changes between GETs.

**Question 5.** Server checks `version==7` and then registers a waiter afterward; meanwhile version changes to 8. What problem can occur?

**Answer:** Lost wakeup: the notification fired before the waiter registered, leaving the client waiting despite an update. Atomic check-and-subscribe is needed.

**Question 6.** Does long polling guarantee receiving every event if the server only returns the latest snapshot version?

**Answer:** No. If version jumps from 7 to 10, snapshot 10 can skip intermediate events. Lossless delivery requires an event log/cursor/retention.

**Question 7.** Server wait is 15 seconds, client timeout is 10 seconds. What usually happens when no event occurs?

**Answer:** The client can cancel before the server returns a normal no-change response; set client timeout longer than effective server wait with suitable margin.

**Question 8.** Does `proxy_read_timeout 25s` in NGINX guarantee blocking all responses taking over 25 seconds total?

**Answer:** No. It usually measures gaps between upstream reads, not the total request deadline.

**Question 9.** Is a local `HttpTimeoutException` after a long-poll GET equivalent to HTTP status `408`?

**Answer:** No. Client timeout is a local failure; 408 exists only if a server actually sends HTTP response 408.

**Question 10.** What does HTTP `504` on a long-poll GET say about the business job?

**Answer:** The gateway failed to get a timely upstream response. There is no proof the job failed; keep the cursor and retry observing per policy.

**Question 11.** Do `ETag` and `If-None-Match` automatically turn a GET into long polling?

**Answer:** No. Conditional GETs normally return `304` immediately. Long polling requires the server to deliberately hold the request per contract.

**Question 12.** Does `304 Not Modified` carry a new JSON body to parse?

**Answer:** No. Use the valid cached representation; if no prior copy exists, issue a full GET.

**Question 13.** What is the risk of using `setInterval` every second for a long poll with a 15-second max wait?

**Answer:** Overlapping pending requests pile up, exhausting connection/stream quotas and overloading the server.

**Question 14.** A `200` long poll streaming version 8 JSON resets mid-body. Should the client advance its cursor to 8?

**Answer:** No. Update the cursor only after the body is complete and validated; re-GET from the previously confirmed version.

**Question 15.** Does `429 Too Many Requests` mean "no new events"?

**Answer:** No. It is an HTTP rate-limit response. The client must slow down/back off rather than treating it as normal no-change.

**Question 16.** Why can long polling cut down empty GETs yet still exhaust server resources?

**Answer:** It holds many pending requests/streams, memory, and possibly threads/connections; admission control and async I/O are needed.

**Question 17.** Is `Cache-Control` important on `204` responses for sensitive status long polling?

**Answer:** Potentially very important. You must prevent caches from serving stale no-change responses and hiding newer state; the example contract uses `no-store`.

**Question 18.** Does cancelling a long-poll request in the browser cancel the report export job?

**Answer:** Not automatically. That only cancels client waiting/HTTP exchange; business cancellation requires a dedicated API and state confirmation.

**Question 19.** Why does `notifyAll()` in the Java demo pair with a `while` loop checking `version`?

**Answer:** Because a waiter may wake without a matching update, or multiple waiters may wake at once. The `while` loop re-checks the condition, avoiding spurious responses and lost wakeups.

**Question 20.** With multiple backend instances, does an in-RAM monitor on one instance wake waiters on another instance?

**Answer:** No. You need shared durable state and cross-instance notifications/pub-sub or an appropriate distribution mechanism; subsequent requests must still verify current version.

**Question 21.** Is an HTTP/2 `RST_STREAM` on a long poll automatically HTTP 504?

**Answer:** No. It is a stream reset signal, not a gateway-generated 504 response status.

**Question 22.** Why doesn't `200 OK` from the tracking endpoint guarantee the job `SUCCEEDED`?

**Answer:** `200` describes the success of the status GET; the body can hold `state=RUNNING` or `FAILED`. Read the business state.

**Question 23.** When a user navigates away, should long polling keep running forever?

**Answer:** No. Stop observing per lifecycle and free resources, keeping `jobId` to resume later if needed; do not auto-cancel the job.

**Question 24.** When `Retry-After` exceeds the remaining observation deadline, should the client wait indefinitely?

**Answer:** No. Respect policy/deadlines; you can end the observation session and let the user check again later.

## Key Takeaways

- **Periodic polling** sends repeated short GETs; **long polling** holds a **bounded** pending GET and returns one HTTP response on update or wait expiry.
- **Long-poll no-change is not default HTTP `408`/`504`.** APIs can use `204`/`200`/`304` per contract; clients must separate real responses from local timeouts and transport errors.
- **Send last-seen version/cursor and use atomic check-and-subscribe** to avoid lost wakeups. Update the cursor only after receiving and validating the complete response.
- **Snapshot versions** suffice for latest state; **event logs + cursors + retention** are needed when every event must arrive in order.
- **At most one pending long poll per watcher**, with server max wait, longer client timeout with margin, observation deadlines, and bounded retries.
- **Long polling cuts empty requests yet holds pending resources.** Pair with waiter quotas, async I/O, backoff/jitter, distributed notifications, and durable state.
- Proxies/CDNs enforce their own **read idle timeouts, response header timeouts, and sometimes hard total limits**; `keepalive_timeout` does not replace per-request deadlines.
- **`ETag`/`304` is a revalidation mechanism** usable with polling; `no-cache` differs from `no-store`. Never parse bodies on `204`/`304`.
- **Cancelling observation does not cancel the job**; status `GET` failures do not prove job failure. Record business state and HTTP exchange state separately.
- When updates are frequent or long-lived push is needed, consider **SSE/WebSockets**, yet keep a snapshot/status endpoint to recover after disconnects.

### References

- [RFC 9110 — HTTP Semantics: GET, 200/204/202/304/408/429/503/504, Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: Cache-Control, ETag, and conditional requests](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9112 — HTTP/1.1 message framing and connection lifetime](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2 multiplexing, stream resets](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3 stream semantics](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [MDN — Conditional requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Conditional_requests)
- [MDN — HTTP 204 No Content](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/204)
- [MDN — HTTP 304 Not Modified](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/304)
- [MDN — Retry-After](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Retry-After)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [MDN — Server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [Java SE 17 — TimeUnit.timedWait](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/TimeUnit.html#timedWait(java.lang.Object,long))
- [NGINX — proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [curl — command-line options and exit codes](https://curl.se/docs/manpage.html)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
