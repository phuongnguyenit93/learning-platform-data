# Coordinating Client, Nginx, and Application Retries to Avoid Traffic Amplification

When calling an API, a request may fail because of a refused connection, temporary backend overload, timeout, or an unready downstream component. The natural reaction is to **retry**. However, in a multi-tier architecture—**client → Nginx reverse proxy → application → database/other services**—if *every tier retries independently*, a single user request can turn into dozens of backend executions. Right when the system is overloaded, retries themselves worsen the outage.

For example, a mobile client tries three times, Nginx tries up to two upstreams per call, and the app retries a downstream service up to two times. The worst case generates **3 × 2 × 2 = 12 calls to the final service** from one user action—before even counting secondary requests, queues, or impatient users tapping again.

This lesson belongs to the **Availability and Retries** chapter of the **NETWORK_PROXY_NGINX** module. The focus is designing a **shared retry policy** across client, Nginx, and application: picking the tier owning retries, bounding budgets, setting timeouts and deadlines, applying backoff/jitter, protecting write operations, and observing retries via access logs. These foundations connect directly to upstreams, load balancing, health checks, TLS/HTTPS, request buffering, WebSocket, gRPC, rate limiting, and troubleshooting in front of backends.

## 1. Each Tier Sees Only Part of the Failure

System diagram:

~~~mermaid
flowchart LR
    C["Mobile/Web client<br/>HTTP retry"] --> N["Nginx<br/>proxy_next_upstream"]
    N --> A["API backend<br/>dependency retry"]
    A --> D[("Database / other service")]
~~~

Different tiers possess different visibility and retry capabilities:

| Tier | What does it see? | What can it retry? | What can it not know for certain? |
| --- | --- | --- | --- |
| **Client** | Timeouts, final HTTP code, network state, user actions | Resending the full HTTP request | Whether the server committed the transaction if response was lost |
| **Nginx** | Connection errors, timeouts, upstream responses, data-send state | Trying another upstream peer when rules allow | Business meaning of a POST; whether a transaction committed |
| **Application** | Requests, transactions, dependency state, business errors | Conditionally retrying helper operations | Whether the client is retrying or how many times proxies tried without traces |
| **Database/dependency** | Local transactions and data integrity | Certain operations/transactions may re-run conditionally | Full user intent and retry policies at earlier tiers |

**Retrying is not complete failover.** Nginx can try another backend if the first is unreachable, yet that does not guarantee the new backend holds identical data, the request is safe to replay, or the client still has time left to wait.

A resilient system answers four questions upfront: **is the failure transient**, **is repeating safe**, **does time/retry budget remain**, and **will retrying worsen overload**.

## 2. How Does Traffic Amplification Happen?

### 2.1. Multiplying Attempts Across Tiers

Suppose:

- Client: **1 initial call + 2 retries = up to 3 HTTP requests**.
- Nginx: **up to 2 upstream attempts** per client request.
- Application: **up to 2 attempts** calling a dependency per backend request.

In the scenario where every branch hits its limit:

~~~text
One user action
    3 HTTP requests from client
      × 2 upstream selections/attempts at Nginx
      × 2 dependency calls in application
    = 12 dependency attempts
~~~

At **100 actions/sec** under the same failure mode, the dependency can absorb up to **1,200 attempts/sec**, even though useful incoming work corresponds to just 100 actions/sec.

~~~mermaid
flowchart TD
    U["1 user operation"] --> C["Client: 3 HTTP attempts"]
    C --> N["Nginx: up to 2 upstreams per request"]
    N --> A["API: up to 2 dependency calls per execution"]
    A --> R["Up to 12 dependency attempts"]
~~~

This is a **worst-case bound** assuming every attempt reaches the next tier. Not every request produces 12 calls: some fail pre-connect, some retries are blocked by deadlines or unreplayable requests. Still, the math reveals multiplicative rather than additive risk.

### 2.2. Retry Storms and Synchronization Effects

An overloaded backend returns 503 or responds slowly. If thousands of clients all retry after exactly 1 second, the system absorbs a synchronized spike before recovering. Response times climb further, more requests time out, and another retry wave triggers. This phenomenon is commonly called a **retry storm** or **thundering herd**.

Raising retry counts can improve *one* request's success rate under sporadic failures, yet decreases **system-wide** success rates when failures are correlated and resources are saturated. Watch **useful throughput** alongside **generated attempts**.

### 2.3. Expected Attempts vs. Worst Case

If one tier allows up to three attempts and each attempt has an independent failure probability **p = 0.2**, expected attempts in a simple model are:

~~~text
E[attempts] = 1 + p + p²
            = 1 + 0.2 + 0.04
            = 1.24
~~~

This is only an illustration assuming equal, independent failure probabilities. In reality, overload failures are **correlated**: the second attempt fails easily for the exact same reason as the first, making independence models overly optimistic.

## 3. Classify Failures Before Deciding to Retry

Not every error code should be retried. Key prerequisites are that the error is **recoverable within remaining time** and the request is **safe to repeat**.

| Situation | Can retry help? | What to verify |
| --- | --- | --- |
| Cannot connect to an upstream | Yes, if a healthy peer remains | Whether the failing peer processed the request (not yet) |
| Connection setup timeout | Yes, with a small budget | Enough time left for another peer |
| Timeout while waiting for response | Requires extreme caution | Backend may have received and committed |
| **502 Bad Gateway** | Possible if transient | Origin of 502, attempt cap, and request type |
| **503 Service Unavailable** | Possible after waiting for recovery | Check `Retry-After` and overload state |
| **504 Gateway Timeout** | Possible, yet backend outcome may be ambiguous | Whether backend finished executing |
| **429 Too Many Requests** | Possible after appropriate wait | Quota policy, `Retry-After`, avoid exceeding limits |
| **500 Internal Server Error** | App-dependent; avoid blind retries | Transient vs. logic bug; is POST safe |
| **400, 401, 403, 404** | Usually **no** | Fix request, permissions, token, or route instead of repeating |
| Invalid TLS certificate | Never auto-retry to bypass verification | Certificate, CA, SNI, hostname, TLS config |
| Client actively cancels request | Usually stop | Honor cancellation and avoid orphaned work |

**502/503/504 are not default retry signals for every HTTP method.** For example, a backend may finish an order POST before Nginx times out waiting for the response; if the client resends POST without an idempotency key, the order can be created twice.

### 3.1. Distinguish Pre-Send Errors from Post-Send Errors

~~~text
Scenario A:
Nginx -> backend A: TCP connect fails before sending request
                 -> can pick backend B if config permits

Scenario B:
Nginx -> backend A: POST /payments body already sent
backend A: transaction committed, then response lost
Nginx/client: unsure whether commit occurred
                 -> arbitrary retry risks duplicate transaction
~~~

In Scenario B, **a lost response does not prove business failure**. This is why HTTP proxy retry controls cannot replace backend idempotency.

## 4. Assign One Tier Primary Responsibility for Retries

A simple convention prevents every tier from multiplying attempts:

| Operation type | Preferred retry owner | Nginx's role | Application's role |
| --- | --- | --- | --- |
| Read GET/HEAD, easily replayable | Client or gateway per agreed policy | May try another peer **very few times** on connect/transient errors | Avoid unbounded dependency retries |
| Creation/payment POST | Client/app with idempotency key and clear deadline | Usually disable upstream failover on error to avoid multiplying attempts | Enforce unique constraints/transactions to deduplicate |
| Large uploads / streaming bodies | Client with business-level resume/checkpoint | Avoid auto-replaying once body streaming starts | Persist progress, checksums, and cancel/resume handling |
| Background jobs from queues | Worker/queue orchestrates retries | Nginx generally not involved | Backoff, redelivery caps, dead-letter queues |
| WebSocket/gRPC streaming | Client/protocol layer aware of stream state | Forward connections/streams per module support | Session recovery, offset replay if protocol supports |

**"One primary retry tier"** is a useful design principle, not an absolute ban on all other retries. For example, Nginx can perform **one fast failover when peer A is unreachable**, while the client performs **at most one spaced retry** if a GET request fails. What matters is **computing and measuring the total path budget**, rather than letting every layer try three times independently.

### 4.1. Example Explicit Retry Contract

~~~text
For GET /api/catalog:
  Client: up to 2 HTTP attempts total, with jitter;
          stop if 2-second deadline passes.
  Nginx:  up to 2 upstream attempts total;
          only on eligible errors and before sending response.
  Backend: no unbounded extra synchronous API retries.

For POST /api/orders:
  Client: may retry with idempotency key and clear deadline.
  Nginx:  do not auto-retry to another upstream.
  Backend: record idempotency key atomically.
~~~

This is an **example contract**, not a universal default for every service. Numbers depend on SLAs, actual latency, and backend capacity.

## 5. Retry Budgets: Attempts, Time, and Retry Volume

Consider at least three bounds together:

1. **Attempt budget:** maximum tries (including the first attempt).
2. **Deadline/time budget:** remaining time from when the user initiated the request until a result is needed.
3. **Retry traffic budget:** how much extra retry traffic the cluster may emit relative to useful original traffic.

If a client allows three attempts, Nginx allows two, and the backend allows two, you can still generate 12 downstream attempts even when every threshold looks modest on its own. Therefore, **each tier must understand its share of the overall budget**.

### 5.1. Distinguishing Attempt from Retry

~~~text
Attempt #1 = initial call
Retry #1   = attempt #2
Retry #2   = attempt #3

Max 3 attempts = max 2 retries.
~~~

In Nginx, **proxy_next_upstream_tries 2** caps **total upstream attempts** at 2, **not initial call plus two retries**. Clarify this terminology consistently in runbooks.

### 5.2. Time Budget

Suppose a user request has a **2,500 ms** deadline:

~~~text
T = 0 ms:     Client starts attempt #1
T = 600 ms:   Receives transient failure
T = 600-850:  Waits backoff + jitter
T = 850 ms:   Starts attempt #2
T = 1,900 ms: Receives result or error
T = 2,500 ms: Final client-side deadline
~~~

If only **100 ms** remain before the deadline while a new attempt requires several hundred milliseconds to stand a chance, retrying only wastes load without helping the user. The retrying layer should compare **remaining time** against **expected attempt cost**.

**Client deadlines do not propagate automatically to Nginx and backends.** If the app uses deadline headers or tracing metadata, define who sets values, who is trusted, and how clocks work. Clients may disconnect while backends continue working, so cancellation must be designed and measured rather than assumed instant.

### 5.3. Traffic-Ratio Budget

An operational policy might cap total retries at **no more than 5% of original calls in a window** under normal load; when overload appears, drop sharply or pause retries. **5% is an illustrative figure, not a universal standard**.

This budget differs from per-request limits: even if each client retries once, millions of clients retrying together create a massive spike. At scale, combine admission control, rate limiting, and tracking **retry attempts / original requests**.

## 6. Exponential Backoff and Jitter to Prevent Synchronization

Immediate retries rarely help when a server is still busy. **Exponential backoff** lengthens waits between retries; **jitter** adds randomness so clients do not retry at the exact same instant.

Example:

~~~text
base_delay = 100 ms
cap_delay  = 2,000 ms

Without jitter:
  After error 1: 100 ms
  After error 2: 200 ms
  After error 3: 400 ms
  After error 4: 800 ms
  After error 5: 1,600 ms
  After error 6: 2,000 ms (hits cap)
~~~

One option is **full jitter**: for the k-th retry, pick a random delay from **0** to **min(cap, base × 2^(k−1))**. Per-client randomness reduces synchronized waves hitting the backend.

~~~text
function nextRetryDelay(retryIndex, remainingBudget):
    rawCap = min(maxDelay, baseDelay * 2^(retryIndex - 1))
    delay = randomUniform(0, rawCap)
    if delay + estimatedAttemptTime >= remainingBudget:
        return NO_RETRY
    return delay
~~~

This is **pseudocode**, not complete production code. Add proper RNG, cancellation handling, status/method retry eligibility, and deadline updates from a monotonic clock.

### 6.1. Honor Retry-After When Applicable

A **429** or **503** response may include:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
~~~

The value **5** means wait roughly **5 seconds** before retrying; `Retry-After` can also be an **HTTP-date**. Clients should honor valid hints while respecting request **deadlines** and total retry caps. If wait time exceeds remaining deadline, **stop** rather than bypassing it with an immediate retry.

Some systems combine `Retry-After` with jitter/budgets. Do not treat `Retry-After` as a command forcing clients to retry or continue canceled work. When a backend is genuinely overloaded, **shedding traffic helps more than early retries**.

### 6.2. Jitter Does Not Fix Unsafe Operations

Backoff reduces synchronization; it **does not turn a payment POST idempotent**, cannot prove the backend did not commit, and cannot save requests past their deadline. Determine failure rules and retry boundaries first, then calculate wait schedules.

## 7. Idempotency: Prerequisite Before Retrying Writes

**Idempotency** means applying an operation multiple times produces an **intended effect equivalent** to applying it once. It differs from every repeated response having identical status or body.

| HTTP method | HTTP semantics | Retry considerations |
| --- | --- | --- |
| GET / HEAD | Safe and idempotent by standard semantics | Can still consume CPU, trigger queries, logs, or rate limits |
| PUT | Idempotent by standard semantics when setting full resource state | App must uphold contract; version conflicts can occur |
| DELETE | Idempotent in intended state effect | Later response may differ (204 then 404); secondary side effects need care |
| POST | **Not idempotent by default** | Order creation, payments, emails can duplicate |
| PATCH | Not guaranteed idempotent by default | Depends on patch operation and concurrency checks |

Never assume PUT/DELETE on an arbitrary app are automatically safe: backends can contain bugs or contract-breaking side effects. Verify actual behavior, not just method names.

### 7.1. Idempotency Keys for POST

Client sends:

~~~http
POST /api/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: 7f83f3a5-9e9a-4e19-a04a-6df49d129854

{"orderId":"O-42","amount":100000}
~~~

The application stores state for a **logical operation** keyed by this token. When a matching request repeats:

1. Verify user/tenant identity and permissions before accepting.
2. Look up the idempotency key within a valid scope, e.g., **tenant + operation + key**.
3. If a completed outcome exists for the **same request content**, return the stored result instead of creating a new transaction.
4. If the same key arrives with a different payload, return a conflict error per API contract.
5. If the first request is still running, handle races with transactions, unique constraints, or a state machine; never let two workers commit.

**The key must be stored/locked atomically with the business operation** or via an equivalent consistency mechanism. Checking keys only in one backend's memory fails when Nginx load-balances across multiple instances. Define retention TTL, cleanup, and safety for retries after long timeouts.

### 7.2. Ambiguous Outcomes

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Backend A
    participant DB as Database
    C->>N: POST /payments + Idempotency-Key K
    N->>A: POST /payments + K
    A->>DB: Commit transaction K
    DB-->>A: Committed
    Note over A,N: Connection lost or timeout sending response
    N-->>C: 504 (client outcome unclear)
    C->>N: Retry POST with same K
    N->>A: POST with K
    A->>DB: Look up committed result for K
    DB-->>A: Stored prior transaction result
    A-->>C: Matching result, no duplicate charge
~~~

This is why **idempotency protects correctness**, while retry budgets/backoff protect **system load**. Both are required. On ambiguous outcomes, some APIs do even better by **querying transaction status by operation ID** instead of repeatedly re-POSTing.

### 7.3. Redirects Are Not Retries

HTTP **307/308** can instruct clients to resend the request to another URL preserving method/body; that is a **redirect**, not Nginx retrying upstream. Across multiple proxy tiers, **redirects, SDK retries, Nginx retries, and app retries** all increase actual attempts. Track them separately instead of counting only `proxy_next_upstream`.

## 8. How Nginx Retries Upstreams with proxy_next_upstream

In HTTP reverse proxying, key directives are:

~~~nginx
proxy_next_upstream error timeout http_502 http_503 http_504;
proxy_next_upstream_tries 2;
proxy_next_upstream_timeout 1500ms;
~~~

Meaning:

- **proxy_next_upstream** defines **which conditions** permit considering another peer. Tokens like **error**, **timeout**, **http_502**, **http_503**, and **http_504** carry distinct semantics.
- **proxy_next_upstream_tries 2** caps at most **two total upstream attempts** for the request, provided eligible peers remain.
- **proxy_next_upstream_timeout 1500ms** caps time spent switching peers under this directive; **not an absolute end-to-end deadline** across client and backend execution.

The common default for `proxy_next_upstream` is **error timeout**. To retry on specific HTTP statuses, declare the matching tokens explicitly—never assume every HTTP 5xx retries automatically. Supported tokens can vary by Nginx version; check docs/config for your exact build.

### 8.1. Retries Only When Responses Can Still Be Replaced

Nginx can switch to another peer only if **it has not begun sending HTTP response data to the client**. Once status/headers or partial body have been sent, substituting another peer's response would corrupt the protocol or client-visible stream.

In addition, for **requests whose body already started sending to a backend**, Nginx may be unable to try another peer, especially with **proxy_request_buffering off** streaming directly. Thus `proxy_next_upstream` cannot guarantee successful retries in all situations.

### 8.2. non_idempotent Requires Caution

Nginx has the **non_idempotent** flag in `proxy_next_upstream`. Normally, Nginx avoids arbitrarily retrying non-idempotent methods like POST once sent to an upstream. Enabling **non_idempotent** relaxes that protection in certain scenarios and can cause duplicate execution if the backend already performed the operation.

**Never enable non_idempotent merely to hide POST 502/504 errors.** If write failover is genuinely needed, ensure end-to-end idempotency, verified failure models, bounded attempts, and explicit logging.

Even without `non_idempotent`, do not conclude Nginx **never** retries POST: a connection failure **before the request is sent** behaves differently from post-send errors. Safer policies for write APIs often enforce tighter rules, such as **proxy_next_upstream off** on write locations when retries belong to the app/client.

### 8.3. Upstream Status Need Not Match Client Status

A request may flow as:

~~~text
Nginx -> peer A: 503
Nginx -> peer B: 200
Client ultimately receives: 200
~~~

In Nginx access logs, **$status** can be **200**, while **$upstream_status** logs **503, 200** and **$upstream_addr** shows both backends were tried. Looking only at client-side 200 rates hides a continuously failing backend and extra retry load generated by Nginx.

## 9. Nginx Config: Small Failover for GET, Blocked for POST

The example below defines **two API groups with different policies**. Place upstreams in the **http context**, and server/location blocks in a valid Nginx config. Domains, IPs, and timeouts are illustrative and must fit real applications.

~~~nginx
upstream read_pool {
    server 10.0.1.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:8080 max_fails=2 fail_timeout=10s;
    keepalive 16;
}

upstream write_pool {
    server 10.0.2.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.2.12:8080 max_fails=2 fail_timeout=10s;
}

server {
    listen 443 ssl;
    server_name api.example.test;
    ssl_certificate     /etc/nginx/certs/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/api.key;

    # Read group: GET/HEAD, up to 2 upstream attempts allowed.
    location ^~ /api/catalog/ {
        limit_except GET {
            deny all;
        }

        proxy_pass http://read_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;

        proxy_connect_timeout 300ms;
        proxy_send_timeout 2s;
        proxy_read_timeout 800ms;
        proxy_next_upstream error timeout http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 1500ms;
    }

    # Write group: client/API manages retries via idempotency keys.
    location ^~ /api/payments/ {
        proxy_pass http://write_pool;
        proxy_request_buffering on;
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;

        proxy_connect_timeout 300ms;
        proxy_send_timeout 2s;
        proxy_read_timeout 2s;
        proxy_next_upstream off;
    }
}
~~~

**Points to note:**

- **GET/HEAD** allows at most **two upstream attempts**; both backends must match in data and API contract.
- **Payment POST** does not fail over automatically via `proxy_next_upstream`; the app handles idempotency and clients retry conditionally.
- **proxy_read_timeout** and **proxy_send_timeout** apply between respective I/O operations, **not as absolute total request limits**.
- **proxy_next_upstream_timeout** bounds only peer-switching duration; it does not promise completing the whole request within 1,500 ms.
- **X-Request-ID** correlates logs across Nginx and backends for one Nginx request; each client retry generates a fresh Nginx request with a new ID.
- This assumes Nginx terminates TLS directly; behind a CDN/LB, configure forwarded headers and trust boundaries properly.

**Method note:** **limit_except GET** also permits HEAD per Nginx rules; the example uses it to block write requests on a read-only branch. In real systems, method enforcement must align with API contracts and authentication layers.

Never copy short timeouts blindly: a read query with p99 above 800 ms would be canceled prematurely by the proxy, generating futile retries.

## 10. proxy_request_buffering, Uploads, and Body-Replay Risks

Retry safety also depends on how far the request body has reached the backend.

### 10.1. Buffering on

~~~nginx
location /api/upload/ {
    client_max_body_size 100m;
    proxy_request_buffering on;
    proxy_pass http://upload_pool;
}
~~~

When **on** (the typical default), Nginx normally reads the full client body before sending upstream. This enables **trying another peer** if failures happen before or when Nginx can still safely replay per its rules, though it never replaces idempotency evaluation. Trade-offs include RAM/temp-file usage and delayed start on the backend.

### 10.2. Buffering off

~~~nginx
location /api/upload/ {
    client_max_body_size 100m;
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_pass http://upload_pool;
}
~~~

When **off**, the body can stream upstream while the client uploads. Once streaming starts, Nginx generally **cannot try another peer** for that request. This reduces buffering when backends support streaming, rather than making retries more reliable.

When clients use HTTP/1.1 chunked transfer encoding, buffering also depends on upstream HTTP version; setting **proxy_http_version 1.1** avoids certain cases where Nginx falls back to buffering.

### 10.3. Large Uploads Need Dedicated Recovery Flows

A 500 MiB upload can drop after the backend receives 490 MiB. Retrying everything from scratch wastes bandwidth and risks duplicate or corrupt files. Better designs use:

- **Chunked** uploads with an upload session ID.
- **Offsets/checksums** and querying the backend for received bytes.
- Per-chunk idempotency keys or offset-write rules.
- Cleanup policies for abandoned uploads; clients honoring cancellation and deadlines.

For WebSocket, SSE, or gRPC streaming, never assume `proxy_next_upstream` replays an interrupted stream. Design reconnect/resume in the protocol or application.

## 11. How Do Applications Retry Dependencies and Databases?

Even when Nginx tries only one peer, the application can still amplify downstream load via internal retries.

Example:

~~~text
Client sends 1 POST /checkout
    |
Nginx forwards once to backend
    |
Backend calls inventory-service: 3 attempts
    |
Backend calls payment-service: 3 attempts
~~~

Here there are not necessarily **9 attempts to the same dependency**—those are two separate dependencies. Yet one checkout generates up to **6 outbound calls** for two helper operations, raising latency and load. If each dependency retries deeper, amplification compounds.

### 11.1. Classifying Downstream Errors

- **Transient connection errors** before sending requests can have bounded retries.
- **Database deadlocks or serialization failures** may permit retrying the **entire transaction** per database guidance, with small caps and backoff.
- **Unique constraint violations** usually reflect real data conflicts, not transient errors to blindly retry.
- **Write timeouts** can leave commit state ambiguous; query state or rely on idempotency.
- **Exhausted connections, full pools, high CPU** signal overload; adding retries worsens things.

Applications should return clear errors instead of hiding every failure behind prolonged retries. When dependencies are overloaded, **failing fast** or returning controlled 503/429 beats tying up resources waiting.

### 11.2. Circuit Breakers, Concurrency Limits, and Queues

A circuit breaker stops or throttles attempts to a dependency once error rates cross a threshold, then probes recovery carefully. Concurrency limits cap simultaneous in-flight requests. Queues smooth bursts over time, yet require bounded depth, message age, and redelivery caps.

These belong in **applications, SDKs, service meshes, or specialized proxies**. Never claim Nginx Open Source provides full business circuit breakers solely via `max_fails`/`fail_timeout`; those upstream parameters primarily support **passive communication failure detection**.

## 12. Health/Failover: Do Not Confuse with Infinite Retries

In `upstream`:

~~~nginx
upstream api_pool {
    server 10.0.1.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:8080 max_fails=2 fail_timeout=10s;
}
~~~

- **max_fails=2** and **fail_timeout=10s** govern when Nginx temporarily marks a peer unavailable after sufficient failures per upstream rules.
- Which failures count relates to **proxy_next_upstream** and response types; not every HTTP status counts as a failed attempt.
- This is **passive failure detection**, not Nginx actively calling `/health` and validating business data.
- When a peer is temporarily excluded, remaining peers absorb more traffic, risking **cascading overload** if spare capacity is insufficient.

If a backend still opens TCP ports while worker pools are exhausted and responses stall, TCP connect checks alone miss the failure. Monitor **latency, saturation, error rates, request concurrency, and upstream attempts**.

### 12.1. Retrying Another Peer Helps Only When Peers Are Independent

If both backends share an overloaded database, failing over from A to B solves nothing; B hits the exact same database. With a **shared bottleneck**, switching peers increases pressure on the chokepoint.

Sound policies separate **peer-local failures** from **cluster/dependency failures**. A single connection failure on A can fail over to B; shared database failures generally require shedding load, spacing retries, and returning controlled errors.

## 13. Rate Limiting, Load Shedding, and Retry-After

Retries aim not only to raise one request's odds, but also **avoid toppling an impaired system**.

Nginx can rate-limit HTTP requests by an appropriate key, such as a trusted client IP:

~~~nginx
# Inside the http context.
limit_req_zone $binary_remote_addr zone=api_per_ip:10m rate=10r/s;

server {
    listen 80;
    server_name api.example.test;

    location /api/ {
        limit_req zone=api_per_ip burst=20 nodelay;
        limit_req_status 429;
        proxy_pass http://api_pool;
    }
}
~~~

This is a **format example** requiring a valid `api_pool` upstream in `http` and suitable auth policies. **limit_req_status 429** makes Nginx return 429 for throttled requests, yet **does not automatically include Retry-After**. To emit `Retry-After`, target only rate-limited responses rather than adding it unconditionally to every response.

Notes:

- Behind a CDN/LB without trusted `realip` configuration, **$binary_remote_addr** resolves to the LB's IP and lumps all users into one bucket.
- Trusting unvalidated `X-Forwarded-For` lets attackers spoof IPs to bypass limits.
- IP rate limits do not replace per-user/account/API-key quotas in the application.
- Under severe overload, **controlled rejection** returning 429/503 with backoff guidance beats accepting every request and timing out.
- Clients ignoring `Retry-After` and backoff can still trigger retry storms; enforce protections at both edge and backend.

**Load shedding** means intentionally rejecting excess work once resources saturate. It raises overall goodput by letting the system serve requests within capacity instead of stalling and timing out every request.

## 14. Logging and Metrics: Measuring Real Attempt Counts

### 14.1. Nginx Access Logs Can Show Multiple Upstreams per Request

Example in the **http** context:

~~~nginx
log_format retry_trace
    'request_id="$request_id" '
    'request="$request" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time" '
    'request_time=$request_time';

access_log /var/log/nginx/retry-trace.log retry_trace;
~~~

A log entry may show:

~~~text
request="GET /api/catalog/items HTTP/1.1"
status=200
upstream_addr="10.0.1.11:8080, 10.0.1.12:8080"
upstream_status="503, 200"
~~~

This means Nginx tried multiple upstreams and ultimately returned 200. **Do not assume the entire path is healthy solely from status=200**.

### 14.2. Correlation IDs Across Retries

**$request_id** links logs of **one request arriving at Nginx** with its upstream attempts when Nginx forwards `X-Request-ID`. However, **client retries create new HTTP requests**, generating **new $request_ids**. To group retries of one logical action, clients/apps need a controlled, stable **operation ID or trace ID** recorded by backends.

Do not confuse request IDs with idempotency keys:

| Identifier | Typically represents | Scope |
| --- | --- | --- |
| **X-Request-ID / $request_id** | One HTTP request through the gateway | Log correlation and timing analysis |
| **Trace ID** | One execution chain across services | Distributed observability |
| **Idempotency-Key** | One retryable business operation | Preventing duplicate side effects |

Client-supplied IDs are untrusted input: validate length/format, enforce tenant scope, and never accept arbitrary IDs as proof of authorization.

### 14.3. Metrics to Track

- **Original requests/s** and **HTTP attempts/s** at client/gateway.
- **Upstream attempts per incoming request** in Nginx.
- **Retry rate** by cause: error, timeout, HTTP 502/503/504/429.
- **Retry success rate**: fraction rescued by retries, tracked separately from overall success rate.
- **p50/p95/p99 latency**, deadline-exceeded, and cancellations.
- **Backend saturation**: CPU, memory, active connections, queue depth, DB pool.
- **Request body sizes**, streaming upload counts, and Nginx temp-file activity.
- **Idempotency dedup hits**, key conflicts, and created transactions.
- **Load shedding**, 429/503 counts, and `Retry-After` emitted/honored.

Avoid relying on **client 200 counts** as your sole metric: retries can mask backend errors temporarily while resources drain away.

## 15. Lab: Demonstrating Nginx Retries and Observing Amplification

This lab **uses GET only** to avoid business side effects. It defines two simulated Nginx backends:

- **A** always returns HTTP 503.
- **B** always returns HTTP 200.
- A reverse proxy uses round-robin upstream selection and allows retrying **http_503**, up to **2 total upstream attempts**.

Place the example in the **http context** of a test Nginx instance using three unused loopback ports.

~~~nginx
upstream retry_lab_pool {
    # Lab only: disable passive failure counting so A stays eligible.
    server 127.0.0.1:19093 max_fails=0;
    server 127.0.0.1:19094 max_fails=0;
}

server {
    listen 127.0.0.1:19093;
    server_name _;
    default_type text/plain;
    location / {
        return 503 "backend=A; simulated unavailable\n";
    }
}

server {
    listen 127.0.0.1:19094;
    server_name _;
    default_type text/plain;
    location / {
        return 200 "backend=B; success\n";
    }
}

server {
    listen 127.0.0.1:18093;
    server_name _;

    location /read/ {
        limit_except GET {
            deny all;
        }
        proxy_pass http://retry_lab_pool;
        proxy_next_upstream error timeout http_503;
        proxy_next_upstream_tries 2;

        # Lab only; do not expose upstream addresses in production.
        add_header X-Lab-Upstream $upstream_addr always;
        add_header X-Lab-Upstream-Status $upstream_status always;
    }
}
~~~

**max_fails=0 in the lab** keeps Nginx from temporarily excluding A after failures, making experiments repeatable. Do not treat disabling failure accounting as a production recommendation.

### 15.1. Test Each Backend and the Proxy

~~~bash
sudo nginx -t
sudo nginx -s reload

# Both simulated backends:
curl -i http://127.0.0.1:19093/read/item
curl -i http://127.0.0.1:19094/read/item

# Call through the reverse proxy:
curl -i http://127.0.0.1:18093/read/item
~~~

Backend A returns 503; B returns 200. When the proxy picks A first, the final response **can be 200** because Nginx retries B after 503. **X-Lab-Upstream-Status** can show **503, 200**, and **X-Lab-Upstream** shows both backend addresses called.

When the proxy picks B initially, it returns 200 with **no retry**, and the header lists one peer. Variation across requests is expected under round robin.

### 15.2. Observe Multiple Requests

~~~bash
for i in $(seq 1 10); do
    curl -sS -i http://127.0.0.1:18093/read/item
done
~~~

Compare responses having **one** upstream attempt against those having **two** attempts. Adding Section 14's access log in the test environment lets you count upstream attempts per request. Never use final HTTP 200 counts to judge backend A healthy.

### 15.3. Disable Retries to Expose Root Failures

Replace in `location /read/`:

~~~nginx
proxy_next_upstream off;
~~~

After **nginx -t** and reload, requests hitting A return 503 while those hitting B return 200. This shows Nginx previously **masked A's failures by failing over to B**, while generating extra internal requests. Never run this experiment against live payment flows.

### 15.4. Why Does This Lab Not Simulate a Real Retry Storm?

All three servers run locally, respond instantly, and experience no CPU/DB saturation. The lab only demonstrates **retry conditions**, **attempt counts**, and **final status**. Evaluating retry storms and backoff requires controlled load testing, separate backends, and saturation metrics. Never run intentional storm scenarios on production or unauthorized networks.

## 16. Common Incidents and Diagnosis

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Backend traffic spikes during errors | Client, proxy, and app all retrying | Map attempts per tier, cap overall retry budget |
| Client gets 200 while backends see many 503s | Nginx failing over to another peer | Inspect `$upstream_status`, `$upstream_addr`, retry success rate |
| POST creates two orders/payments | Client retried ambiguous outcome without idempotency | Use idempotency keys, transactions, and status lookups |
| Timeouts worsen when raising retries | Missing backoff, long timeouts, shared bottleneck | Lower attempt caps, add spacing, shed load |
| Nginx skips trying another peer despite `proxy_next_upstream` | Response started, body streaming, no peers/tries left, or unconfigured flag | Check logs, request buffering, status, and budget |
| 500 error not retried by Nginx | `http_500` unconfigured or inappropriate | Distinguish transient vs. logic errors before enabling flag |
| Failing backend keeps getting picked despite 503s | `max_fails`/`fail_timeout` or failure-counting config mismatch; lab uses `max_fails=0` | Check upstream config and failure accounting rules |
| Client retries immediately on 429 | Client ignores `Retry-After` | Add backoff and deadlines, test SDK behavior |
| 504 after backend already committed | Lost/timed-out response caused ambiguous outcome | Query operation ID, idempotency; never resend blindly |
| Failures occur only at peak load | Base load exceeds capacity, retries drive saturation | Reduce load, measure queues/CPU/DB pools and capacity |
| p99 latency climbs despite high retry success | Sequential attempts consume deadline | Reduce attempts and set sensible per-step timeouts |
| Dropped gRPC/WS streams do not auto-recover | HTTP upstream retries do not replay open sessions | Client/app reconnect/resume, protect session state |
| Nginx logs fail to link client retries | Each request gets a distinct `$request_id` | Use stable operation ID / trace ID, validate input |
| `limit_req` 429 throttles all users together | Nginx behind LB sees LB IP instead of client IP | Configure trusted `realip`, verify rate-limit key |

**Investigation order:** identify error type and originating tier → measure actual attempts per tier → verify if operation is safely repeatable → compare deadlines against real latencies → measure shared dependency load → tune one retry tier and re-verify.

## 17. Coordinated Retry Implementation Checklist

1. **Map topology** from client through Nginx, backends, and dependencies; list hidden retries in every SDK/proxy/worker.
2. **Inventory operations** by HTTP method, side effects, body replayability, and idempotency.
3. **Designate one retry-owning tier**, narrow fast-failover exceptions, and shared attempt limits.
4. **Set overall deadlines** on clients and bounded hop timeouts; ensure no hop outlives the entire SLA.
5. **Pick retryable errors** explicitly instead of grouping all 4xx/5xx together.
6. **Configure exponential backoff with jitter** and honor `Retry-After` when appropriate.
7. **Enforce idempotency keys/transactions** for side-effecting POST/PATCH and define ambiguous-outcome handling.
8. **Bound retry traffic**, queues/concurrency, rate limits, and load shedding under overload.
9. **Ensure equivalent backends** when Nginx fails over, accounting for data and sessions.
10. **Verify request buffering** and sent-body constraints when assessing retryability.
11. **Attach request/trace/operation IDs** to separate original requests, retries, and upstream attempts.
12. **Inject controlled failures**: connection refused, timeouts, 503, 429, client cancels, and post-commit ambiguous outcomes in test environments.
13. **Monitor post-rollout**: retry rate, amplification factor, success after retry, p99, saturation, and duplicate operations.
14. **Prepare rollback** in case latency, DB call volume, or downstream errors climb under new settings.

When operating multiple backends, adding servers helps capacity, yet **never cures the root cause of retry storms** if tiers continue multiplying attempts against a shared database or service.

## 18. Reasoning and Practice Exercises

### Scenario A — Calculating Amplification Factor

A client makes up to **4 HTTP attempts**, Nginx allows up to **2 upstream attempts**, and the backend retries a dependency up to **3 attempts**. Calculate the worst-case dependency calls and contrast with the original business intent.

**Hint:** 4 × 2 × 3 = **24 dependency attempts** from one user action if every branch reaches the dependency. This is a theoretical model ceiling, not a certainty on every failure.

### Scenario B — Order-Creating POST Committed Yet Returned 504

The backend committed an order, yet the client saw only 504. The user clicks again, and the SDK also auto-retries. Design **Idempotency-Key**, conflicting-payload rules for the same key, transactions, and a status lookup API. Why is disabling retries at Nginx insufficient while clients still resend?

### Scenario C — GET Across Two Backends

`GET /api/catalog` has two equivalent backends. Backend A refuses connections while B is healthy. Choose **proxy_next_upstream** flags and **proxy_next_upstream_tries**, contrasting one fast failover against three independent retry layers. Name metrics to verify effectiveness.

### Scenario D — Overloaded Shared Database

Backends A and B share one DB whose pool is exhausted. Nginx fails over from A to B when A times out, yet B also blocks on the DB. What happens if clients retry immediately without backoff? In this case, does raising B's weight help? Propose load shedding, concurrency caps, and lowering attempts.

### Scenario E — Retry-After Exceeds Deadline

A client has 1,000 ms remaining before its deadline, yet the server returns **429 Retry-After: 5**. Should the client retry immediately, wait five seconds, or return a controlled error to the user? Explain the relationship between `Retry-After` and deadlines.

### Scenario F — Streaming Upload

An app accepts 200 MiB uploads; Nginx uses **proxy_request_buffering off**, and the upstream drops after the backend received 150 MiB. Why can Nginx not safely replay the whole request? Design a chunk/offset/checksum protocol for client recovery.

### Scenario G — Reading Nginx Logs

A log entry contains:

~~~text
status=200
upstream_addr="10.0.1.11:8080, 10.0.1.12:8080"
upstream_status="503, 200"
~~~

How many upstream attempts did the client request traverse? Which backend returned 503? Why does monitoring only client status 200 hide an availability problem on A?

### Scenario H — Lab Practice

Run Section 15's lab: observe requests retried onto B after A returns 503. Change **proxy_next_upstream_tries 2** to **1** and compare. Inspect HTTP status, upstream status, upstream addr, remembering only some requests hit A first.

### Self-Check Questions

1. Why do retries across three tiers multiply rather than just add a few extra requests?
2. Distinguish **attempt** from **retry**, and explain **proxy_next_upstream_tries 2**.
3. What are the three important types of retry budgets?
4. When can 502/503/504 errors be retried, and when should they not?
5. Why do 429 and `Retry-After` not mean clients should retry immediately?
6. What problem do exponential backoff and jitter solve when many clients retry together?
7. Why does a timeout after sending POST not prove the transaction failed?
8. How must idempotency keys be stored/managed across multiple backends?
9. Can **proxy_next_upstream** switch peers after Nginx already sent part of the response to the client?
10. What risks can the **non_idempotent** flag create?
11. How does **proxy_request_buffering off** affect peer switching while sending a body?
12. Do **max_fails/fail_timeout** replace business health checks?
13. How do circuit breakers and load shedding differ from adding more retries?
14. How do **$upstream_status**, **$upstream_addr**, and **$request_id** identify Nginx retries?
15. Why does **$request_id** not link multiple client retries of one operation?
16. Does semantically safe HTTP GET guarantee retries will not overload backends?
17. If another backend shares a failing DB, how can HTTP failover worsen the situation?
18. When protecting a payment API, why do you need both retry limits and idempotency?

**Conclusion:** Retries raise availability **when failures are transient and operations are safe to repeat**, yet become a traffic-amplification engine when clients, Nginx, and applications retry unboundedly together. On Nginx reverse proxies, understand **proxy_next_upstream**, **tries**, **timeout**, request/body send progress, and backend state; coordinate with **deadlines, backoff with jitter, Retry-After, idempotency, circuit breakers/load shedding, and cross-tier metrics**. The goal is not hiding every failure behind attempts, but **helping more requests succeed within resource limits while preserving data correctness**.
