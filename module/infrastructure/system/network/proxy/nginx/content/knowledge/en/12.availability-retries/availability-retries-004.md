# Limiting Attempt Counts and Total Retry Duration

## 1. Objectives and the Availability Problem

In the **Availability and Retries** chapter of the **NETWORK_PROXY_NGINX** module, Nginx is commonly used as a reverse proxy in front of a group of backends. A backend may become temporarily unreachable, respond too slowly, or return an HTTP error code. If the `upstream` group contains multiple servers, Nginx can **try forwarding the request to another server** under configured conditions.

However, unlimited retrying does not make a system more reliable. A single request traversing multiple failing backends increases latency, multiplies load, and introduces dangerous behavior for data-writing operations. Therefore, you must cap both **the number of attempts** and **the time window allowed for trying alternative upstreams**.

The three core directives in this lesson:

```nginx
proxy_next_upstream         error timeout http_503;
proxy_next_upstream_tries   2;
proxy_next_upstream_timeout 3s;
```

- `proxy_next_upstream` defines **under which conditions** Nginx may pass a request to another upstream.
- `proxy_next_upstream_tries` caps **the total number of upstream attempts**, **including the first attempt**.
- `proxy_next_upstream_timeout` caps **the time window during which Nginx may continue passing the request to a next server**, rather than acting as an absolute deadline for the entire request.

**Expected outcomes:** Learners will be able to read retry configurations, explain `tries=1` and `tries=0`, distinguish retry timeout from connect/read/send timeouts, evaluate retry safety for POSTs, reproduce failover in a lab, and inspect tried upstreams via logs.

This lesson connects directly to `proxy_pass`, `upstream`, load balancing, TLS/HTTPS, connection limits, caching, streaming, WebSocket, gRPC, logging, and troubleshooting. Other protocols such as FastCGI, uWSGI, and gRPC have corresponding retry directives, but **do not automatically use HTTP proxy's `proxy_next_upstream_*` directives**.

## 2. A Single Request Can Traverse Multiple Upstream Attempts

Consider a group with two HTTP backends:

```text
                      Client
                        |
                   GET /catalog
                        |
                        v
                    NGINX
                        |
                 attempt #1
                        |
                        v
                 Backend A: 503
                        |
              Is retry allowed?
                        |
                  yes, within budget
                        |
                 attempt #2
                        |
                        v
                 Backend B: 200
                        |
                        v
                Client receives 200
```

Within a single client request, Nginx can make **two separate upstream connections/exchanges**. The client still sends only one HTTP request to Nginx; retrying is internal reverse-proxy behavior.

Concepts to distinguish:

| Concept | Definition |
| --- | --- |
| **Client request** | Initial request from a browser or curl to Nginx |
| **Upstream attempt** | One attempt by Nginx to send the request to an upstream peer |
| **Retry/failover** | Trying another peer when conditions permit and budget remains |
| **Final response** | The final response Nginx returns to the client after the attempt chain |
| **Unsuccessful attempt** | Nginx's concept for counting peer failures under specific conditions |
| **Retry budget** | Caps on attempt count and time window allowed for retrying |

Backend A may have started processing before the connection dropped. Therefore, Nginx trying backend B does not guarantee **exactly-once** execution in a distributed system. This risk must be recognized even when Nginx reports a network error instead of receiving an HTTP response.

## 3. The proxy_next_upstream Directive: When Is Retrying Allowed?

Abbreviated syntax:

```nginx
proxy_next_upstream error timeout invalid_header http_500 http_502 http_503 http_504 http_403 http_404 http_429 non_idempotent off;
```

This is a **list of selectable parameters**, not a recommendation to turn them all on. A sensible example for a read API:

```nginx
proxy_next_upstream error timeout http_502 http_503 http_504;
```

The typical default value for this directive in Nginx is:

```nginx
proxy_next_upstream error timeout;
```

Parameters to remember:

| Parameter | Meaning |
| --- | --- |
| `error` | Error while establishing connection, passing request, or reading response header from upstream |
| `timeout` | Timeout during connecting, passing request, or reading response header |
| `invalid_header` | Upstream returned an empty or invalid response header as parsed by Nginx |
| `http_500` | Backend returned HTTP 500 |
| `http_502` | Backend returned HTTP 502 |
| `http_503` | Backend returned HTTP 503 |
| `http_504` | Backend returned HTTP 504 |
| `http_429` | Backend returned HTTP 429 Too Many Requests |
| `http_403` | Backend returned HTTP 403; **rarely should be retried blindly** |
| `http_404` | Backend returned HTTP 404; **rarely should be retried blindly** |
| `non_idempotent` | Permits retrying certain non-idempotent methods after the request has been sent to upstream |
| `off` | Disables passing requests to the next upstream |

**Not every HTTP 5xx is retried automatically.** For instance, `http_503` triggers status-based retries only if you declare it. Default `error timeout` focuses on connection/transfer errors and does not treat every 503 response as a reason to switch peers by default.

Also distinguish "permitted to retry on status X" from "attempt counted as a failure in passive health tracking." Per module rules:

- `error`, `timeout`, and `invalid_header` always count as unsuccessful attempts for upstream failure tracking, even when not listed for retry.
- `http_500`, `http_502`, `http_503`, `http_504`, and `http_429` count as unsuccessful attempts under that mechanism **only if specified**.
- `http_403` and `http_404` are **not** counted as unsuccessful attempts under that mechanism, even if you configure retrying another peer on those codes.

These are two related yet non-identical policies. If A returns 404 because data does not exist, trying B can waste resources without improving correctness, or produce inconsistent results if replicas are out of sync.

## 4. proxy_next_upstream_tries: Counts the First Attempt Too

Syntax:

```nginx
proxy_next_upstream_tries 2;
```

This value caps **the maximum upstream attempts for a single client request**, **including the first attempt**.

| Value | How to interpret |
| --- | --- |
| `proxy_next_upstream_tries 1;` | At most **1 attempt**: no remaining turn to switch to another peer |
| `proxy_next_upstream_tries 2;` | At most **2 attempts**: one initial attempt and at most one next attempt |
| `proxy_next_upstream_tries 3;` | At most **3 attempts**: initial attempt and at most two next attempts |
| `proxy_next_upstream_tries 0;` | Imposes no limit via **the tries directive**; still bounded by usable peers, retry conditions, and other timeouts |

The default is **0**, meaning `proxy_next_upstream_tries` itself imposes no attempt cap. That does **not** mean Nginx sends requests endlessly: available peers, selection rules, already-sent client response data, time windows, and other retry rules still constrain it.

Example:

```nginx
location /catalog/ {
    proxy_pass http://catalog_pool;
    proxy_next_upstream error timeout http_503;
    proxy_next_upstream_tries 2;
}
```

When the first peer returns 503, Nginx **can** try the second peer. However, if both peers return 503, there is no third turn. The final outcome may be the 503 response corresponding to the last attempt.

**Common mistake:** "`tries=2` means retry two more times." Incorrect; here Nginx is permitted **two attempts total**.

### 4.1. When There Is Only One Backend

If the upstream group has only one peer, `tries=3` does not conjure two new peers to try. Peer-selection eligibility and other policies govern behavior; never design failover merely by raising `tries` when no alternative backend actually exists.

In addition, with a single-server group, passive health parameters such as `max_fails` and `fail_timeout` behave specially; do not use a one-peer lab to draw conclusions about peer failure-marking policy in multi-server groups.

## 5. proxy_next_upstream_timeout: The Retry Time Window

Syntax:

```nginx
proxy_next_upstream_timeout 3s;
```

This directive caps **the time period during which Nginx may continue passing a request to the next server**. The default **0** disables limits from this directive.

Example:

```nginx
proxy_next_upstream         error timeout http_503;
proxy_next_upstream_tries   3;
proxy_next_upstream_timeout 2s;
```

Even with up to three attempts allowed, if the first attempt is too slow and the permitted retry window expires, Nginx may **not start** the next attempt.

**Very important:** `proxy_next_upstream_timeout 2s` **is not an absolute deadline guaranteeing the entire request finishes under 2 seconds**. An in-flight attempt, read/write I/O, sending the response to the client, and other proxy tiers still follow their own timing rules.

Contrast this with:

| Directive | What is bounded? |
| --- | --- |
| `proxy_connect_timeout` | Wait time to establish a connection to an upstream |
| `proxy_send_timeout` | Wait interval between successive writes of the request to an upstream |
| `proxy_read_timeout` | Wait interval between successive reads of the response from an upstream |
| `proxy_next_upstream_timeout` | Time window **allowed for moving to a next peer** |
| `proxy_next_upstream_tries` | Maximum number of attempts |
| Client timeout | Client-side waiting rule, independent of Nginx's retry policy |

Send/read `proxy_*_timeout` directives usually do not measure total request duration; they measure **the interval without I/O progress between consecutive operations**. An upstream steadily sending data can extend a response beyond the read timeout value. Nginx does not automatically enforce a "total request deadline" simply because these three timeouts are declared.

### 5.1. Rules Combining tries and timeout

For Nginx to start a subsequent attempt, all of the following must hold simultaneously:

1. A valid retry condition per `proxy_next_upstream`.
2. No response data sent to the client that makes switching upstreams unfeasible.
3. Permitted attempt count under `proxy_next_upstream_tries` not exceeded.
4. Permitted peer-switching time window under `proxy_next_upstream_timeout` not expired.
5. Another peer is **eligible** for Nginx to select.

Think of it as two budgets:

```text
               RETRY BUDGET
       +--------------------------+
       | attempts <= tries        |
       | retry time <= limit      |
       +--------------------------+
                 |
        valid retry condition?
                 |
        another peer usable?
                 |
           new retry starts
```

If any condition fails, Nginx cannot continue retrying under that policy. Both count and time limits are **ceilings**, not mandatory attempts that must occur.

## 6. Retrying Is Not Always Safe: Methods and Data Writes

Nginx cannot know for sure whether an application performed side effects just from a closed socket. Example:

1. Client sends `POST /payments`.
2. Backend A successfully commits the transaction to the database.
3. The A → Nginx connection drops before Nginx receives a valid response.
4. Nginx tries B, and B creates a new transaction.

Without deduplication design, retrying can create **two transactions** even though the client sent one request.

### 6.1. Default Behavior with Non-Idempotent Methods

In Nginx, methods such as **POST, LOCK, and PATCH** are typically not passed to a next upstream **after the request has been sent to the first upstream**, unless the `non_idempotent` flag is enabled. This is an important safeguard, though it **does not** replace application-layer idempotency.

Example without `non_idempotent`:

```nginx
proxy_next_upstream error timeout http_503;
proxy_next_upstream_tries 2;
```

If a POST has been sent to backend A and A returns 503, Nginx normally **does not** retry that POST on B. Conversely, if the error occurs before the request is sent, switching peers may still be valid under technical rules.

Certain HTTP methods are defined as idempotent by standard (such as GET, HEAD, PUT, and DELETE in semantics), yet **real systems must ensure proper semantic implementation**. Do not rely on method names to assume every operation is safe to repeat.

### 6.2. Why Not Enable non_idempotent Indiscriminately?

Configuration:

```nginx
proxy_next_upstream error timeout http_503 non_idempotent;
```

allows Nginx to consider retrying non-idempotent requests in certain cases that would otherwise be blocked. This is a high-risk choice for payments, order creation, sending emails, account changes, or side-effecting updates.

Consider it only when required safeguards exist, such as **idempotency keys**, storing processing results by request identifier, transactions, and deduplication. Those safeguards must reside in the application and data store; a proxy parameter cannot substitute for them.

### 6.3. When Response Data Has Started Sending to the Client

Nginx can switch to another upstream **only if it has not yet sent response data such that the client already started receiving the response**. If an error happens mid-body from backend A to client, Nginx cannot retract bytes already sent and silently splice backend B's body into a single complete response.

For SSE, WebSocket/tunnels, or streamed responses, the "partially sent" constraint is even stricter. Retry configs for normal read requests cannot automatically recover an already-started stream. The client or application needs its own reconnection mechanism.

### 6.4. Impact of Request Buffering

For large request bodies or streaming uploads, `proxy_request_buffering off` can make Nginx stream the body directly to upstream as it arrives from the client. Once body streaming has started, retrying to another server may no longer be possible. To evaluate upload retries, inspect `proxy_request_buffering`, body reading, client protocol, and when data was sent.

**Summary:** attempt and timeout limits do not solve **exactly-once execution**. Retry policy must depend on workload type and backend deduplication capability.

## 7. Distinguishing Retry Policy from Health and Load Balancing

Consider an upstream group:

```nginx
upstream orders_pool {
    zone orders_pool 64k;

    server 10.0.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:8080 max_fails=2 fail_timeout=10s;
}
```

Parameters operate at two distinct layers:

| Mechanism | Governs |
| --- | --- |
| `proxy_next_upstream` | Which error/status types allow trying a next peer for **the current request** |
| `proxy_next_upstream_tries` | Maximum attempts for **the current request** |
| `proxy_next_upstream_timeout` | Time window to continue trying other peers for **the current request** |
| `max_fails` | Unsuccessful attempt threshold under the peer-evaluation mechanism |
| `fail_timeout` | Failure-counting window and duration a peer can be deemed unavailable via passive health |
| `weight` / `least_conn` | How peers are chosen during load balancing |
| `max_conns` | Limit on active upstream connections to a peer |

Do not equate `proxy_next_upstream_tries=2` with `max_fails=2`. One bounds attempts **within one request**; the other affects peer-selection state across requests.

If server A is already deemed unavailable due to passive health, new requests can go straight to B without the client ever seeing a retry. If no peer is eligible, raising `tries` does not magically add capacity.

### 7.1. Do Not Confuse Retries with Circuit Breakers and Queuing

Nginx can temporarily avoid a peer after failures via passive health, but that is not equivalent to a full application circuit breaker with rolling error budgets, half-open probes, or sophisticated shedding policies.

Similarly, no `proxy_next_upstream_tries` directive automatically creates a request queue when all backends are busy. Queuing features depend on edition/product, configuration, and architecture. If upstreams run out of capacity, requests may fail rather than wait automatically until a slot opens.

## 8. Two-Backend Lab for Testing Retries

### 8.1. Topology and Assumptions

Use a machine with Nginx, Node.js, and curl. All listeners bind to `127.0.0.1` to minimize impact on real systems:

- Nginx: `127.0.0.1:18084`.
- Backend A (primary): `127.0.0.1:3101`.
- Backend B (backup): `127.0.0.1:3102`.
- Test hostname: `retry.lab.test`.

To make interpretation straightforward, backend A deliberately returns 503 or responds slowly, while backend B returns 200. Nginx marks B as `backup` to create an A-before-B priority chain while A is eligible.

### 8.2. Create the Test Backends

Create `backends.js` **in a separate lab folder**, not inside the course module data directory:

```javascript
const http = require("node:http");

function createBackend(name, port) {
  const server = http.createServer((req, res) => {
    const chunks = [];

    req.on("data", (chunk) => chunks.push(chunk));
    req.on("end", () => {
      const url = new URL(req.url, "http://localhost");
      const body = Buffer.concat(chunks).toString("utf8");

      console.log(
        name + " " + req.method + " " + url.pathname +
        " bodyBytes=" + Buffer.byteLength(body)
      );

      function respond(status) {
        if (res.destroyed) return;

        res.writeHead(status, {
          "Content-Type": "application/json; charset=utf-8",
          "X-Backend-ID": name
        });
        res.end(JSON.stringify({
          backend: name,
          method: req.method,
          path: url.pathname + url.search,
          status: status,
          body: body
        }));
      }

      // Backend A fails by status, B always succeeds.
      if (name === "A" && url.pathname === "/unstable") {
        respond(503);
        return;
      }

      // Backend A is slower than proxy_read_timeout in the lab.
      if (name === "A" && url.pathname === "/slow") {
        setTimeout(() => respond(200), 2500);
        return;
      }

      // A closes the connection before sending response headers.
      if (name === "A" && url.pathname === "/disconnect") {
        req.socket.destroy();
        return;
      }

      respond(200);
    });
  });

  server.listen(port, "127.0.0.1", () => {
    console.log(name + " listening on 127.0.0.1:" + port);
  });
}

createBackend("A", 3101);
createBackend("B", 3102);
```

Run:

```bash
node backends.js
```

In another terminal, test directly:

```bash
curl --noproxy '*' -i 'http://127.0.0.1:3101/health'
curl --noproxy '*' -i 'http://127.0.0.1:3102/health'
curl --noproxy '*' -i 'http://127.0.0.1:3101/unstable'
```

Expected results:

- A `/health`: 200, JSON containing `backend: A`.
- B `/health`: 200, JSON containing `backend: B`.
- A `/unstable`: **503** intentionally.

The sample backend has no authentication, body limits, or production hardening; run it only on loopback for the lab.

### 8.3. Nginx Configuration for Two Attempts

Verify include paths with `sudo nginx -T`. If `/etc/nginx/conf.d/*.conf` is included inside `http`, create a lab file there with the two blocks below; **do not** wrap them in another `http { ... }`.

```nginx
upstream retry_lab_pool {
    zone retry_lab_pool 64k;

    # Disable passive failure counting in the lab so A is not
    # marked temporarily unavailable between tests.
    server 127.0.0.1:3101 max_fails=0;
    server 127.0.0.1:3102 backup;
}

server {
    listen 127.0.0.1:18084 default_server;
    server_name retry.lab.test;

    location = /nginx-health {
        default_type text/plain;
        return 200 "nginx ready\n";
    }

    location / {
        proxy_pass http://retry_lab_pool;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Connection "close";

        proxy_request_buffering on;

        proxy_connect_timeout 1s;
        proxy_send_timeout 3s;
        proxy_read_timeout 1s;

        proxy_next_upstream error timeout http_503;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 3s;

        # Lab observation only:
        add_header X-Lab-Upstream-Addr $upstream_addr always;
        add_header X-Lab-Upstream-Status $upstream_status always;
    }
}
```

**Why `max_fails=0`?** Backend A intentionally returns 503 across repeated tests. Disabling passive failure counting on A in the lab avoids A being temporarily excluded after one test and subsequent requests going straight to B; otherwise, it would be hard to tell a retry apart from initial peer selection. Production should normally evaluate and enable proper failure tracking rather than defaulting to `max_fails=0`.

Note on `backup`: peer B is used when primary peers cannot serve during upstream selection, such as when a request already tried A and hit a qualifying retry condition. Exact behavior depends on Nginx version and peer-selection rules.

Because lab logs/headers can expose internal upstream addresses, **never expose `X-Lab-Upstream-*` headers to the public Internet in production**.

Validate and load the configuration:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

If the host does not use systemd, use `sudo nginx -s reload` while Nginx is running with matching PID/config. Never reload when `nginx -t` reports errors.

## 9. Experiment 1: GET with Upstream HTTP 503

### 9.1. Allow 2 Attempts

Call Nginx without needing public DNS:

```bash
curl --noproxy '*' -i \
  --resolve 'retry.lab.test:18084:127.0.0.1' \
  'http://retry.lab.test:18084/unstable'
```

With the lab configuration, the expected sequence is:

1. Nginx selects A and sends `GET /unstable`.
2. A returns 503; since `http_503` is configured, Nginx is permitted to try another peer.
3. With a second attempt remaining and 3 seconds not yet elapsed, Nginx tries B.
4. B returns HTTP 200; Nginx sends 200 to the client.

The response may contain:

```http
HTTP/1.1 200 OK
X-Backend-ID: B
X-Lab-Upstream-Addr: 127.0.0.1:3101, 127.0.0.1:3102
X-Lab-Upstream-Status: 503, 200
```

Delimiters and exact presentation depend on the situation, so read the live output. **This is one client request resulting in two upstream attempts**.

If a GET endpoint causes side effects despite being named GET, retry safety still depends on application logic. HTTP specifies method semantics, yet reading config alone cannot prove your backend has no side effects.

### 9.2. Remove http_503 from Conditions

Change the line to:

```nginx
proxy_next_upstream error timeout;
```

Change this line **only in the lab config**, run `nginx -t`, reload, and call `/unstable` again.

Expected: the first attempt receives 503 from A and Nginx **does not** retry solely due to status 503. The client sees 503; B is not tried for this reason. Afterward, restore `http_503` for the remaining experiments.

This proves that having `tries=2` **does not automatically make every HTTP error eligible for retry**.

## 10. Experiment 2: Reduce Attempts to One

In the lab Nginx location, keep:

```nginx
proxy_next_upstream error timeout http_503;
proxy_next_upstream_timeout 3s;
```

But change:

```nginx
proxy_next_upstream_tries 1;
```

Run `nginx -t` and reload, then:

```bash
curl --noproxy '*' -i \
  --resolve 'retry.lab.test:18084:127.0.0.1' \
  'http://retry.lab.test:18084/unstable'
```

Expected: Nginx stops after A and the client receives 503. Even though 503 qualifies for retry, **the single attempt budget is spent**. For anyone thinking `tries=1` means "one additional retry," this is a direct counterexample.

Restore:

```nginx
proxy_next_upstream_tries 2;
```

and confirm `nginx -t` and reload before continuing.

## 11. Experiment 3: Upstream Timeout and Retry Window

### 11.1. First-Attempt Response Read Timeout

A waits 2.5 seconds at `/slow`, while Nginx has:

```nginx
proxy_read_timeout 1s;
proxy_next_upstream error timeout http_503;
proxy_next_upstream_tries 2;
proxy_next_upstream_timeout 3s;
```

Call:

```bash
curl --noproxy '*' -i \
  --resolve 'retry.lab.test:18084:127.0.0.1' \
  'http://retry.lab.test:18084/slow'
```

Expected: Nginx waits roughly 1 second for A, then hits a response-header read timeout. Because `timeout` is enabled and budget remains, Nginx tries B, receives 200, and returns it to the client. `X-Lab-Upstream-Status` may reflect a timed-out attempt followed by 200, typically `504, 200`.

Note that A may still finish its work after Nginx closes the waiting socket. In the lab A only builds JSON with no side effects; in a real application this is a source of duplicate processing risk.

### 11.2. Retry Window Shorter Than the First Attempt

Now change only:

```nginx
proxy_next_upstream_timeout 500ms;
```

while keeping `proxy_read_timeout 1s;`. A takes around one second to time out; by the time B could start, the allowed retry window may have already expired.

After `nginx -t` and reload, call `/slow` again. Expected: no second attempt occurs and the client can receive **504 Gateway Timeout** from the first upstream failure. This is a practical demonstration that:

- `tries=2` does not force Nginx to make two attempts.
- `proxy_next_upstream_timeout` can block **trying another peer** after a slow first attempt.
- Actual response time is not hard-cut at 500 ms merely by the retry timeout.

Check the error log and `$upstream_addr` chain to verify whether B was actually tried. Restore `proxy_next_upstream_timeout 3s;` when finished.

## 12. Experiment 4: POST and Retry Restrictions for Idempotency

The sample backend reads the full request body before responding. Send a POST to A's endpoint that intentionally returns 503:

```bash
curl --noproxy '*' -i \
  --resolve 'retry.lab.test:18084:127.0.0.1' \
  -H 'Content-Type: application/json' \
  --data '{"order":"LAB-001"}' \
  'http://retry.lab.test:18084/unstable'
```

With `proxy_next_upstream error timeout http_503;` but **without `non_idempotent`**, after the POST is sent to A, Nginx normally stops at 503 instead of retrying on B. This is safer behavior for a potentially side-effecting request.

**Do not run this test against real payment systems or live write endpoints.** The lab backend only returns JSON and writes no database records.

If learners want to inspect `non_idempotent`, enable it only in the lab:

```nginx
proxy_next_upstream error timeout http_503 non_idempotent;
```

After `nginx -t` and reload, send the POST again. Nginx can try B; backend logs may show the exact same request body delivered to two peers. Record that as **a risk to manage**, not a production configuration suggestion.

Restore the configuration **without `non_idempotent`** after the test.

## 13. Experiment 5: Connection or Header Errors from Upstream

In the lab backend, A has `/disconnect` which closes the socket without sending response headers. Test:

```bash
curl --noproxy '*' -i \
  --resolve 'retry.lab.test:18084:127.0.0.1' \
  'http://retry.lab.test:18084/disconnect'
```

Nginx may log a message like `upstream prematurely closed connection while reading response header from upstream`. With `error` enabled, Nginx can try B if budget remains and no response was sent to the client.

This differs from a valid 503 response:

- A returns 503: Nginx read **an HTTP response with a status code**.
- A closes the socket without headers: Nginx hit **a transport/header-read error**.

Both can trigger retries, but under **different conditions** in `proxy_next_upstream`. Hence in operations you must read error logs, rather than labeling every 502 as "backend returned 502."

To generate connection refused, you can stop A in the lab; B can then be selected depending on upstream state and active conditions. Remember to restart the backend after testing.

## 14. Test Matrix to Record

| ID | Condition / config | Request | Expected behavior |
| --- | --- | --- | --- |
| T1 | `http_503`, `tries=2`, `timeout=3s` | `GET /unstable` | A 503, tries B and can return 200 |
| T2 | `http_503` omitted | `GET /unstable` | A 503, no retry for this code |
| T3 | `http_503`, `tries=1` | `GET /unstable` | Stops at A because attempt budget is spent |
| T4 | `read_timeout=1s`, retry window 3s | `GET /slow` | A slow, tries B if conditions still allow |
| T5 | `read_timeout=1s`, retry window 500ms | `GET /slow` | May not try B because window expired |
| T6 | `non_idempotent` disabled | `POST /unstable` | After sending to A, normally does not retry POST |
| T7 | `non_idempotent` enabled in lab only | `POST /unstable` | Can retry and duplicate the request on backends |
| T8 | `error` in conditions | `GET /disconnect` | A closes connection, can try B |
| T9 | `proxy_next_upstream off;` | `GET /disconnect` | Does not switch to B |
| T10 | Only one usable peer left | `GET /unstable` | Does not invent extra peers despite high tries |

In these tests, the phrase "can" is important because outcomes also depend on upstream state, whether response data was sent to the client, intervening configs, Nginx version, and real timing.

With curl, do **not** add `-L` because `-L` follows **client-side 3xx HTTP redirects**, completely different from Nginx internal retries. Do not confuse a curl trace showing 3xx/200 redirects via `Location` with server-side upstream attempts unseen by the client as separate requests.

## 15. Reading Logs to See Actual Attempt Counts

### 15.1. Access Log Format for the Lab

Place `log_format` in the `http` context:

```nginx
log_format retry_lab
    'request="$request" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_response_time="$upstream_response_time" '
    'request_time="$request_time"';
```

In the lab `server`:

```nginx
access_log /var/log/nginx/retry-lab-access.log retry_lab;
```

Explanation:

| Variable | Meaning |
| --- | --- |
| `$upstream_addr` | One or more upstream addresses Nginx tried |
| `$upstream_status` | One or more status codes associated with upstream attempts |
| `$upstream_connect_time` | Time to connect to each upstream |
| `$upstream_response_time` | Time receiving responses from upstreams |
| `$request_time` | Total time handling client request in Nginx |
| `$status` | Final status Nginx sent to the client |

When multiple attempts occur, upstream variables can contain multiple values, typically comma-separated for attempts within one group, with different delimiter rules across group transitions. **Never** assume they always parse as a single IP or single number.

An illustrative log:

```text
request="GET /unstable HTTP/1.1" status=200
upstream_addr="127.0.0.1:3101, 127.0.0.1:3102"
upstream_status="503, 200"
```

Compare with:

```text
request="POST /unstable HTTP/1.1" status=503
upstream_addr="127.0.0.1:3101"
upstream_status="503"
```

However, live output is always the ground truth for verification; these are format examples only.

### 15.2. Error Log and Useful Messages

```bash
sudo nginx -t
sudo nginx -T
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/retry-lab-access.log
```

Look for messages such as:

- `connect() failed ... while connecting to upstream`: failure creating connection.
- `upstream timed out ... while reading response header from upstream`: timeout waiting for headers.
- `upstream prematurely closed connection ...`: upstream closed the connection early.
- `no live upstreams`: the group has no peer Nginx deems usable at selection time.

Log paths may vary by package or container. `nginx -T` prints included configurations and may reveal internal addresses or sensitive details; share only redacted excerpts.

### 15.3. Watch for Retries Masked by the Final Code

If upstream A returns 503 and B returns 200, the client sees only **200**. Monitoring solely client 5xx rates makes the system look healthy while internal retries spike, raising latency and load.

Also monitor:

- Attempts per client request.
- Failover rate, connection errors, and timeouts.
- `$request_time` latency compared to individual upstream times.
- Which backends fail and which receive retries.
- Impact on DBs, message queues, transactions, or side-effecting operations.

A rising retry rate can be an early warning of backend degradation before final error rates appear at the client.

## 16. Choosing Retry Budgets by System Goal

### 16.1. Read API, Low Latency

Suppose a typical read API needs low p95 latency. You can start with a conservative policy:

```nginx
location /read-api/ {
    proxy_pass http://read_pool;

    proxy_connect_timeout 1s;
    proxy_read_timeout 2s;

    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 2s;
}
```

This is a **starting example for lab/load testing**, not a configuration guaranteeing a 2-second SLA. Choose real timeouts from historical data, normal processing times, service-level objectives, and backend recovery behavior.

Retries reduce transient failures yet add load onto surviving peers. If the entire cluster is overloaded, retrying more can make things worse.

### 16.2. Write APIs

For payments, order creation, sending emails, or updating profiles:

- Do not enable `non_idempotent` by default.
- Build idempotency keys or backend deduplication.
- Account for client timeouts and the possibility the request executed despite no response.
- Test mid-flight failures, post-commit failures, and partially sent responses.
- If application retries are needed, define clearly when to retry, max attempts, and duplicate prevention.

A reverse proxy cannot deduce "the request definitely failed" when a TCP connection drops.

### 16.3. Response Streaming

For Server-Sent Events or large downloads:

- Retrying before any response bytes are sent to the client can still help.
- Once response transmission begins, Nginx cannot switch peers to seamlessly splice bodies.
- SSE resume, HTTP Range downloads, or stream recovery must be supported by the protocol/application.
- Do not treat `proxy_next_upstream_timeout` as a deadline for a long-lived streaming connection.

### 16.4. Multiple Layers Retrying Together

The following diagram can trigger an explosion of attempts:

```text
Client SDK: up to 3 request attempts
        |
API Gateway: up to 2 upstream attempts
        |
Service A: up to 3 calls to Service B
        |
Database / dependency
```

In a worst-case scenario, one root action can generate many calls at lower layers. It is not always strictly `3 × 2 × 3` in every system, yet this multiplication illustrates **retry amplification** when each tier retries independently.

Design an end-to-end retry budget, per-tier timeouts, backoff mechanisms, and appropriate load limits. In critical systems, use request IDs/traces to track attempts and avoid unnecessary duplicate retries.

## 17. Pitfalls to Avoid

| Pitfall | Reality |
| --- | --- |
| `tries=2` means retry **two additional times** | False: at most two attempts in total |
| `tries=0` means no retries | False: it removes the tries cap; `off` disables switching peers |
| `timeout=2s` guarantees the request finishes within 2 seconds | False: it bounds the window allowed to switch upstreams |
| With `tries=3`, Nginx always tries all three servers | False: tries more only if conditions, budget, and peers allow |
| Nginx retries every 500/503 by default | False: these statuses must be listed to retry by status |
| HTTP 404 always means upstream is dead | False: 404 is normally a legitimate business response |
| HTTP 503 from a backend and header-read timeout are the same error | False: one is a response status, the other is a wait/transfer failure |
| Retrying POST is always safe because the request went through a proxy | False: the backend may have executed side effects |
| `max_fails` caps attempts within a single request | False: it is a peer passive health parameter |
| HTTP retry can resume a broken streaming response | False: Nginx cannot retract bytes already sent to the client |
| Backend A 503 then B 200 means the system has no errors | False: internal failures can be hidden by a final 200 |
| Multiple automatic retry layers make systems more stable | Not necessarily; they can multiply load and worsen overload |

## 18. Practice Exercises

### Exercise 1 — Counting Attempts

With three backends A, B, C and:

```nginx
proxy_next_upstream error timeout http_503;
proxy_next_upstream_tries 2;
```

A returns 503, B returns 503, C is healthy. Explain the maximum attempt count, which backends can be tried, and why the request does not necessarily reach C.

### Exercise 2 — Retry Timing

Given:

```nginx
proxy_connect_timeout 1s;
proxy_read_timeout 1s;
proxy_next_upstream_tries 3;
proxy_next_upstream_timeout 500ms;
```

A fails to send response headers within 1 second. Why might Nginx not select B despite `tries=3`? Explain why 500 ms must not be treated as a total deadline for the client request.

### Exercise 3 — Comparing HTTP Status and Connection Error

Run `GET /unstable` and `GET /disconnect` in the lab. Record:

- Final client response status.
- Upstream-attempt diagnostic headers.
- Logs from backends A/B.
- Error log entries, if any.

Explain why `http_503` and `error` are two distinct conditions.

### Exercise 4 — POST and Non-Duplicated Data

Using the lab backend, send a POST with a body to `/unstable` under two configs: without `non_idempotent` and with `non_idempotent` (lab only). Record which backend receives the request, then explain why that same logic is unsafe to test on a live payment system.

### Exercise 5 — Peer State and max_fails

Change the lab's `max_fails=0` to a positive value with enough backends. Trigger several failures on A and observe when new requests go straight to B. Distinguish **failover within the current request** from **picking another initial peer because peer A is marked unavailable**.

### Exercise 6 — Designing Policy for Three Workloads

Propose a retry policy for:

1. A catalog-reading GET endpoint prioritizing low latency.
2. An order-creating POST with an idempotency key and key-stored results.
3. An SSE stream sending events for several minutes.

For each workload, state retry conditions, tries, retry time window, safety once response data is sent, what to log, and retry-amplification risk.

### Acceptance Criteria

- Distinguish `proxy_next_upstream`, `proxy_next_upstream_tries`, and `proxy_next_upstream_timeout`.
- Know that `tries=1` leaves no room to switch peers, and `tries=0` does not disable retries.
- Understand `proxy_next_upstream_timeout` is not an overall SLA/deadline.
- Know why Nginx does not retry every status by default, especially 503/404.
- Explain limits around POST/non-idempotent requests and partially sent responses.
- Use `curl`, upstream logs, and backend logs to verify attempt counts.
- Distinguish retry limits from `max_fails`, `fail_timeout`, `max_conns`, and load balancing.
- Propose retry policies grounded in latency targets, backend capacity, and side-effect risks.

## 19. Official References

- [NGINX ngx_http_proxy_module — proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream): conditions for passing requests to the next upstream and request retry limits.
- [NGINX ngx_http_proxy_module — proxy_next_upstream_tries](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream_tries): attempt count limit.
- [NGINX ngx_http_proxy_module — proxy_next_upstream_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream_timeout): time window for switching peers.
- [NGINX ngx_http_proxy_module — proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout): timeout reading upstream responses.
- [NGINX ngx_http_proxy_module — proxy_request_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_request_buffering): impact of request streaming on retries.
- [NGINX ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): `upstream`, `server`, `backup`, `max_fails`, and `fail_timeout`.
- [NGINX ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): logging to track attempts and outcomes.
- [curl manual](https://curl.se/docs/manpage.html): `-i`, `-v`, `--data`, `--resolve` for reproducing requests.
