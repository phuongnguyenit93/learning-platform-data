# Retrying Read Requests and Assessing Write Duplication Risk

## 1. Objectives and Real-World Scenario

When an upstream returns an error or loses connection, Nginx can forward the request to another upstream server. This mechanism increases availability, yet resending requests is not always safe. A read request like GET can usually be retried without causing further data mutations. A write request like POST may have already been processed by the backend before the connection dropped or the response was lost. If Nginx resends that request, the second backend may execute the exact same operation again.

This lab sets up an Nginx reverse proxy with two backends and a shared Redis instance for state storage. Backend A is intentionally configured to return HTTP 503 after writing an order to Redis. Backend B receives the request if Nginx retries. Learners observe four cases:

1. Data-reading GET: backend A returns 503 without side effects, Nginx tries backend B and receives 200.
2. POST without `non_idempotent`: backend A already wrote the order and returned 503; Nginx does not resend a POST already transmitted to an upstream.
3. POST with `non_idempotent` enabled: Nginx tries backend B after 503; without deduplication, both A and B create orders.
4. POST with `Idempotency-Key`: Nginx can still try backend B, but both backends share a state store to recognize the operation already executed and avoid creating a second order.

The expected outcome is understanding the boundary between **transport retry** and **business idempotency**. Nginx can orchestrate the next attempt; the application and data tier must guard against duplicate side effects.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Backend A
    participant B as Backend B
    participant R as Shared Redis
    C->>N: POST /orders/retry
    N->>A: POST /orders
    A->>R: Create order-2
    A-->>N: 503 after commit
    N->>B: Retry same request
    B->>R: Create order-3
    B-->>N: 201 Created
    N-->>C: 201 Created
    Note over A,B: One logical operation can create two side effects
```

## 2. Understanding Nginx Retry Conditions

The `proxy_next_upstream` directive defines when Nginx can pass a request to the next upstream server.

Example:

```nginx
location / {
    proxy_pass http://app_pool;
    proxy_next_upstream error timeout http_503;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 5s;
}
```

Meaning:

- `error`: error while connecting, sending a request, or reading a response from the upstream.
- `timeout`: timeout while connecting to or communicating with the upstream.
- `http_503`: an upstream response with status 503 triggers trying the next server.
- `proxy_next_upstream_tries 2`: limits the number of upstream attempts.
- `proxy_next_upstream_timeout 5s`: limits the time window during which Nginx may forward a request to the next upstream.

If `proxy_next_upstream` is omitted, Nginx defaults to `error timeout`; status 503 does not automatically trigger a retry. Configure the conditions suited to your application.

Nginx can try the next server only while eligible upstream peers remain and no response has been sent to the client yet. Once response transmission to the client has begun, Nginx cannot switch to a different response from another backend.

### Whether the Request Was Already Sent Is the Decision Point

If the request has not yet been transmitted to the upstream, Nginx can route it to another server. However, if the request was already sent and the backend may have processed it, retrying can repeat side effects.

For non-idempotent methods such as POST, LOCK, and PATCH, Nginx by default does not forward the request to the next server once it has been sent to an upstream. The `non_idempotent` parameter enables that behavior:

```nginx
proxy_next_upstream error timeout http_503 non_idempotent;
```

This parameter changes the proxy's retry policy; it does not make business operations idempotent and does not deduplicate on its own.

### Retry Count and Retry Time

`proxy_next_upstream_tries` and `proxy_next_upstream_timeout` are two separate limits. A request may exhaust its attempt count before the timeout expires, or exhaust the retry window before using all tries. Never set unlimited retries. Each attempt adds latency and backend load.

An upstream with only one server provides no failover to another peer. The lab uses two backends to observe next-upstream attempts.

### Request Body and proxy_request_buffering

By default, Nginx enables `proxy_request_buffering`. Nginx reads the client body before sending it upstream, allowing the body to be replayed when trying another server.

If `proxy_request_buffering off` is set, Nginx streams the body upstream as it arrives. Once body transmission begins, the request cannot be passed to another upstream. The `non_idempotent` parameter does not make a partially streamed body replayable.

For large uploads, streaming, WebSockets, or gRPC streams, design retry/reconnect in client and application protocols. Do not assume the proxy can replay an in-flight stream.

## 3. Safety When Retrying Read vs. Write Requests

Do not decide retries solely by HTTP method name. Examine the actual operation performed by the backend.

| Operation Type | Typical Characteristics | How to Evaluate Retry |
| --- | --- | --- |
| Catalog read GET | Safe, creates no business mutation | Usually safe to retry on backend error |
| Metadata read HEAD | Safe, creates no business mutation | Usually safe to retry |
| State update PUT | HTTP-idempotent if backend complies | Check implementation and secondary side effects |
| Resource delete DELETE | HTTP-idempotent if backend complies | Check response and secondary side effects |
| Order/payment creation POST | Usually non-idempotent | Retry only with idempotency/deduplication mechanisms |
| Partial update PATCH | May be non-idempotent depending on update | Analyze operation and repeat conditions |
| Sending email, issuing tickets, charging money | External side effects | Needs idempotency keys and business-layer consistency |

A GET is truly safe only when the backend performs no significant side effects. If a GET logs audit events, increments counters, issues single-use tokens, or triggers jobs, evaluate duplicate impact separately.

PUT and DELETE are defined as HTTP-idempotent, yet implementations must still ensure repeated requests do not create extra business effects. For instance, a PUT endpoint that sends an email on every update causes duplicate side effects even if the final resource state is unchanged.

### Why Can a POST Have Succeeded Even When the Client Sees an Error?

A common sequence:

1. Client sends a POST to create an order.
2. Backend A writes the order to the database.
3. Backend A or the network fails before the response reaches Nginx.
4. Nginx or the client sees a timeout/503.
5. The request is resent to backend B.
6. Backend B is unaware the operation already completed and creates a second order.

An HTTP status only describes the response received by the proxy. It does not prove backend side effects did not occur. Timeouts are an uncertain outcome: the operation may not have run, may still be running, or may have already committed.

## 4. Lab Architecture

The lab uses Docker Compose, Nginx, two Python backends, and one shared Redis instance.

```text
Client
  |
  v
Nginx reverse proxy
  |                 |
  v                 v
Backend A         Backend B
  |                 |
  +--------+--------+
           |
           v
      Shared Redis
  order counter + idempotency records
```

Both backends access Redis. A is configured to return 503 after writing an order; B returns normal responses. Upstream groups in Nginx are separated so each test starts with backend A on a fresh startup. `max_fails=0` disables peer failure tracking for the lab so a single 503 does not change peer selection on the next test.

## 5. Creating the Lab Files

Create a new directory, e.g., `nginx-retry-lab`, then create these five files inside it:

- `compose.yaml`
- `Dockerfile`
- `requirements.txt`
- `backend.py`
- `nginx.conf`

### compose.yaml

```yaml
services:
  redis:
    image: redis:7-alpine
    command: ["redis-server", "--save", "", "--appendonly", "no"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 2s
      timeout: 2s
      retries: 20
    networks: [retry-lab]

  app-a:
    build: .
    environment:
      BACKEND_NAME: app-a
      FAIL_READ: "1"
      FAIL_POST_AFTER_COMMIT: "1"
      REDIS_HOST: redis
    depends_on:
      redis:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"]
      interval: 2s
      timeout: 2s
      retries: 20
    networks: [retry-lab]

  app-b:
    build: .
    environment:
      BACKEND_NAME: app-b
      FAIL_READ: "0"
      FAIL_POST_AFTER_COMMIT: "0"
      REDIS_HOST: redis
    depends_on:
      redis:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"]
      interval: 2s
      timeout: 2s
      retries: 20
    networks: [retry-lab]

  nginx:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      app-a:
        condition: service_healthy
      app-b:
        condition: service_healthy
    networks: [retry-lab]

networks:
  retry-lab:
```

Redis in the lab uses no volumes and disables persistence so each rebuild starts clean. Do not connect this lab to any real application's shared Redis or database.

### Dockerfile

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend.py .
CMD ["python", "/app/backend.py"]
```

### requirements.txt

```text
redis==5.2.1
```

### backend.py

The backend uses a Redis Lua script to check the idempotency key, compare the request body fingerprint, and record the order in a single atomic operation. If the key already exists with the same payload, the backend returns the existing order ID. If the same key is used with a different payload, the backend returns 409.

```python
import hashlib
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import redis

BACKEND_NAME = os.getenv("BACKEND_NAME", "app")
FAIL_READ = os.getenv("FAIL_READ", "0") == "1"
FAIL_POST_AFTER_COMMIT = os.getenv("FAIL_POST_AFTER_COMMIT", "0") == "1"

store = redis.Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    port=6379,
    decode_responses=True,
    socket_connect_timeout=2,
)

for attempt in range(30):
    try:
        store.ping()
        break
    except redis.RedisError:
        time.sleep(1)
else:
    raise RuntimeError("Redis is not ready")

IDEMPOTENCY_SCRIPT = """
local old = redis.call('GET', KEYS[1])
if old then
    local separator = string.find(old, '|', 1, true)
    local old_hash = string.sub(old, 1, separator - 1)
    local order_id = string.sub(old, separator + 1)
    if old_hash ~= ARGV[1] then
        return {-1, order_id}
    end
    return {0, order_id}
end

local number = redis.call('INCR', 'lab:orders:count')
local order_id = 'order-' .. number
redis.call('SET', KEYS[1], ARGV[1] .. '|' .. order_id, 'EX', tonumber(ARGV[2]))
return {1, order_id}
"""


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/healthz":
            self.send_json(200, {"backend": BACKEND_NAME, "healthy": True})
            return

        if self.path == "/catalog":
            if FAIL_READ:
                self.send_json(503, {
                    "backend": BACKEND_NAME,
                    "message": "temporary read failure",
                })
            else:
                self.send_json(200, {
                    "backend": BACKEND_NAME,
                    "items": ["book", "pen"],
                })
            return

        if self.path == "/stats":
            count = int(store.get("lab:orders:count") or 0)
            self.send_json(200, {"orders_created": count})
            return

        self.send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/orders":
            self.send_json(404, {"error": "not found"})
            return

        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        fingerprint = hashlib.sha256(body).hexdigest()
        supplied_key = self.headers.get("Idempotency-Key", "").strip()

        if supplied_key:
            key_hash = hashlib.sha256(
                ("lab-tenant:" + supplied_key).encode("utf-8")
            ).hexdigest()
            result = store.eval(
                IDEMPOTENCY_SCRIPT,
                1,
                "lab:idem:" + key_hash,
                fingerprint,
                3600,
            )
            state = int(result[0])
            order_id = result[1]

            if state == -1:
                self.send_json(409, {
                    "backend": BACKEND_NAME,
                    "error": "same idempotency key used with different payload",
                    "existing_order_id": order_id,
                })
                return

            if state == 0:
                status = 200
                outcome = "duplicate suppressed; original order returned"
            else:
                status = 201
                outcome = "order created"
        else:
            number = store.incr("lab:orders:count")
            order_id = "order-" + str(number)
            status = 201
            outcome = "order created without idempotency key"

        if BACKEND_NAME == "app-a" and FAIL_POST_AFTER_COMMIT:
            self.send_json(503, {
                "backend": BACKEND_NAME,
                "committed": True,
                "order_id": order_id,
                "message": "simulated response failure after commit",
            })
            return

        self.send_json(status, {
            "backend": BACKEND_NAME,
            "order_id": order_id,
            "outcome": outcome,
        })

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args), flush=True)


server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
print("Starting %s on port 8000" % BACKEND_NAME, flush=True)
server.serve_forever()
```

In the lab, A always returns 503 after recording an order. The Redis Lua script makes key checking and order creation atomic so two backends cannot concurrently create two orders for the same key. The 3600-second TTL is illustrative.

## 6. Configuring Nginx per Retry Policy

### nginx.conf

```nginx
worker_processes 1;

events {
    worker_connections 256;
}

http {
    log_format retry_lab
        '$request_method $request_uri status=$status '
        'upstream_addr=$upstream_addr '
        'upstream_status=$upstream_status '
        'request_time=$request_time';

    access_log /var/log/nginx/access.log retry_lab;
    error_log /var/log/nginx/error.log info;

    upstream catalog_read {
        server app-a:8000 max_fails=0;
        server app-b:8000 max_fails=0;
    }

    upstream orders_default {
        server app-a:8000 max_fails=0;
        server app-b:8000 max_fails=0;
    }

    upstream orders_retry {
        server app-a:8000 max_fails=0;
        server app-b:8000 max_fails=0;
    }

    upstream orders_idempotent {
        server app-a:8000 max_fails=0;
        server app-b:8000 max_fails=0;
    }

    server {
        listen 80;

        location = /catalog {
            proxy_pass http://catalog_read/catalog;
            proxy_request_buffering on;
            proxy_next_upstream error timeout http_503;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;
        }

        location = /orders/default {
            proxy_pass http://orders_default/orders;
            proxy_request_buffering on;
            proxy_next_upstream error timeout http_503;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;
        }

        location = /orders/retry {
            proxy_pass http://orders_retry/orders;
            proxy_request_buffering on;
            proxy_next_upstream error timeout http_503 non_idempotent;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;
        }

        location = /orders/idempotent {
            proxy_pass http://orders_idempotent/orders;
            proxy_request_buffering on;
            proxy_set_header Idempotency-Key $http_idempotency_key;
            proxy_next_upstream error timeout http_503 non_idempotent;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;
        }
    }
}
```

Each location has its own upstream group. This ensures every test in a clean run starts with app-a. `max_fails=0` is used solely to make lab results repeatable; production environments must choose an appropriate passive failure policy.

All locations explicitly declare `http_503` so the lab can observe status-based retries. Location `/orders/default` does not enable `non_idempotent`; this tests Nginx's default protection rule for POST requests already sent to an upstream, not the default retry condition list (which defaults to `error timeout`). The lab port publishes only on loopback `127.0.0.1`.

Two important variables in the log:

- `$upstream_addr`: upstream addresses attempted; on retries, can contain multiple addresses.
- `$upstream_status`: status for each attempt, e.g., `503, 201`.

## 7. Starting Up and Testing Read Requests

In the lab directory:

```bash
docker compose up --build -d
docker compose ps
docker compose exec nginx nginx -t
```

Wait for Redis and both backends to become healthy. If Nginx fails to start, inspect `docker compose logs nginx app-a app-b redis`.

Send a GET to catalog:

```bash
curl -i http://localhost:8080/catalog
```

Expected outcome:

- app-a receives the GET and returns 503 without writing an order.
- Nginx sees condition `http_503` and forwards the request to app-b.
- app-b returns 200 with the catalog list.
- Nginx's access log records two upstream addresses and corresponding statuses, typically `503, 200`.

Check logs:

```bash
docker compose exec nginx sh -c "tail -n 20 /var/log/nginx/access.log"
docker compose logs --tail 50 app-a app-b
```

This is an appropriate read retry case: the first attempt produces no side effects, and the next backend can serve the exact same read operation.

## 8. Testing POST Without non_idempotent: No Retry Once Sent

Send an order creation request without an idempotency key:

```bash
curl -i -X POST http://localhost:8080/orders/default \
  -H 'Content-Type: application/json' \
  --data '{"sku":"book","quantity":1}'
```

Expected outcome:

- app-a receives the POST and increments the order counter.
- app-a returns 503 after committing the side effect.
- Nginx does not forward the POST already sent to app-a to app-b because this location does not enable `non_idempotent`.
- The client receives 503, yet the order creation operation already happened.

Check the counter:

```bash
docker compose exec redis redis-cli GET lab:orders:count
```

Expected value is `1`. This proves a 503 status does not mean the backend did not write data.

## 9. Enabling non_idempotent and Observing Duplicate Side Effects

Repeat the same operation on the location allowing POST retries:

```bash
curl -i -X POST http://localhost:8080/orders/retry \
  -H 'Content-Type: application/json' \
  --data '{"sku":"book","quantity":1}'
```

Because the location includes `non_idempotent`, Nginx is allowed to send a POST already transmitted to an upstream to the next server upon receiving retry condition `http_503`.

Expected outcome:

1. app-a writes a new order and then returns 503.
2. Nginx resends the same request to app-b.
3. app-b receives no indication that app-a already wrote the data, so it creates another order.
4. app-b returns 201 and the client receives 201.

Check the counter:

```bash
docker compose exec redis redis-cli GET lab:orders:count
```

The expected value increases from `1` to `3`: one order on app-a and one order on app-b. One logical client operation created two side effects. Check the access log to see two upstream addresses and status `503, 201`.

This is the risk of enabling `non_idempotent` on write endpoints when the backend lacks idempotency or deduplication.

## 10. Enabling Controlled Retry with Idempotency-Key

A common way to protect write operations is requiring the client to send a unique key for each logical operation. All retries of the same operation must reuse that key and the same payload.

Send a POST with a key:

```bash
curl -i -X POST http://localhost:8080/orders/idempotent \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: lab-order-0001' \
  --data '{"sku":"book","quantity":1}'
```

Expected outcome:

1. app-a checks that the key does not exist yet.
2. The Redis Lua script records the order ID and payload fingerprint in one atomic operation.
3. app-a has committed, yet returns 503 simulating a response failure.
4. Nginx retries the same POST to app-b.
5. app-b finds the matching key and fingerprint, returning the previous order ID without incrementing the counter.
6. The client receives a success response from app-b, typically 200 indicating the operation was deduplicated.

Check the counter:

```bash
docker compose exec redis redis-cli GET lab:orders:count
```

The expected value increases from `3` to `4`, meaning only one new order for the operation using key `lab-order-0001`. Nginx still performs the retry; the backend guarantees side effects are not duplicated.

### Test Reusing the Key With a Different Payload

Resend the same key with modified content:

```bash
curl -i -X POST http://localhost:8080/orders/idempotent \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: lab-order-0001' \
  --data '{"sku":"pen","quantity":1}'
```

The backend returns 409 because the same key was used with a different fingerprint. This behavior is essential so a client does not accidentally reuse an old key for a different business operation.

### Implementing Idempotency-Key at the Right Layer

In real applications:
- Keys must be unique within the appropriate tenant/user scope and operation type.
- Store key, fingerprint, processing state, order/resource ID, and the response to replay.
- Claiming the key and committing business state must be atomic or use a state machine handling in-progress/failed states.
- Same key and same payload must return the previous result.
- Same key with a different payload must be rejected.
- TTL must exceed the window during which clients, proxies, queues, and users might retry.
- External side effects beyond the database—such as payments, emails, and ticket issuance—require downstream idempotency or a transactional outbox.

Do not store keys solely in a single backend's memory. When Nginx has multiple upstream servers, every instance must consult the same idempotency store or a data system with appropriate consistency. If A and B have separate memory, a retry to B will not know A already processed it.

## 11. Critical Limits of Retries

### Retry Is Not Exactly-Once

Nginx cannot know for certain whether the backend committed if a response is lost. A retry merely creates another attempt. To achieve once-only business effects, applications must use idempotency keys, unique constraints, transactions, or equivalent deduplication mechanisms.

### Response Already Sent to Client

If Nginx has already started sending a response to the client, it cannot swap that response for one from another upstream. Retries must occur before the response is sent to the client.

### Request Bodies Cannot Be Replayed in All Configurations

With `proxy_request_buffering on`, Nginx buffers the body before sending it upstream, allowing the request body to be replayed when retry conditions permit. With `proxy_request_buffering off`, once the body starts streaming upstream, Nginx cannot transfer that request to another server.

### Timeouts Do Not Prove Backend Failure

Timeouts can occur after the backend has committed. For POST requests creating orders, payments, or state changes, a timeout is an ambiguous outcome. Clients should query status by operation ID or resend with the same idempotency key rather than generating a new key.

### Retries Can Amplify Load

If all backends are overloaded, retries increase request volume and can cause a retry storm. Limit retry counts, retry windows, and timeouts, apply circuit breakers at the proper layer, and use exponential backoff with jitter on clients. Never configure every proxy layer, service mesh, and client to retry multiple times without accounting for total combined attempts.

### Streaming and Long-Lived Connections

WebSockets, gRPC streaming, and large uploads may have already exchanged partial data when an error occurs. Nginx cannot transparently replay the entire session. Clients must reconnect and application protocols need operation identifiers to deduplicate.

## 12. Reading Logs, Resetting the Lab, and Evaluating Results

### Observing Attempt Counts

```bash
docker compose exec nginx sh -c "tail -n 50 /var/log/nginx/access.log"
docker compose logs --tail 100 app-a app-b
docker compose exec redis redis-cli GET lab:orders:count
```

Read `$upstream_addr` together with `$upstream_status`. A request whose retry succeeds can still have a final status of 200/201 while the log records a 503 on the first attempt. This matters when analyzing upstream error rates: client success rate and upstream attempt failure rate are two different metrics.

### Resetting Data to Start Over

Redis in the lab holds only test data. You can clear the DB:

```bash
docker compose exec redis redis-cli FLUSHDB
```

Each upstream group maintains its own round-robin state in Nginx. To have every scenario start with app-a just like the first run, rebuild the entire lab:

```bash
docker compose down
docker compose up --build -d
```

Run `docker compose down` only inside the lab's exact Compose directory. Never point this Compose file at shared projects or networks.

### Results to Record on the Lab Worksheet

| Test | Backend A | Backend B | Client HTTP Response | Order Increment |
| --- | --- | --- | --- | --- |
| GET /catalog | 503, no write | 200 | 200 | 0 |
| POST /orders/default | Writes then returns 503 | Receives no request | 503 | 1 |
| POST /orders/retry | Writes then returns 503 | Writes again, returns 201 | 201 | 2 |
| POST /orders/idempotent | Writes key then returns 503 | Recognizes key, returns old result | 200 | 1 |

Order increment is the delta for each individual test, not the cumulative total counter across the lab.

## 13. Exercises and Assessment Questions

**Exercise 1.** Why can Nginx retry a GET when the upstream returns 503?

*Hint:* GET is normally a safe read operation; `proxy_next_upstream` includes `http_503` and another peer is available.

**Exercise 2.** Why are POST requests not retried by default after being sent to an upstream?

*Hint:* The backend may have already executed side effects. Nginx avoids resending non-idempotent methods once the request has been transmitted.

**Exercise 3.** What does `non_idempotent` change?

*Hint:* Allows Nginx to retry methods like POST, LOCK, and PATCH after the request has been sent. It does not deduplicate side effects.

**Exercise 4.** Why doesn't a 503 response prove the order was not created?

*Hint:* The backend may commit first and then fail while generating or transmitting the response.

**Exercise 5.** If two independent backends have separate in-memory storage, is Idempotency-Key enough protection?

*Hint:* No. Every instance must share an idempotency store or storage with suitable consistency.

**Exercise 6.** Why must the request body fingerprint be stored alongside the idempotency key?

*Hint:* To detect when a client reuses the same key for a different payload and return an error instead of wrongly returning the old result.

**Exercise 7.** Why must claiming the key and creating the order be atomic?

*Hint:* Two concurrent requests could both check that the key doesn't exist and both create orders if the operation is not atomic.

**Exercise 8.** How should the idempotency key TTL be chosen?

*Hint:* Longer than the maximum duration clients/proxies/queues might retry; consider how long users might re-submit the operation.

**Exercise 9.** How does `proxy_request_buffering off` affect retrying request bodies?

*Hint:* Once the body starts being sent upstream, Nginx cannot transfer that request to another server.

**Exercise 10.** When can Nginx not retry even though the next upstream is healthy?

*Hint:* Request is ineligible for retry, tries/timeout exhausted, no peers left, body stream already sent, or response already sent to the client.

**Exercise 11.** What problem can retries at both Nginx and the client cause?

*Hint:* One operation can be sent many times across multiple layers; use the same idempotency key end-to-end and calculate total attempt counts.

**Exercise 12.** Can WebSocket or gRPC streams be completely replayed by Nginx after a failure?

*Hint:* Cannot be assumed. Clients must reconnect/retry at the protocol level and applications need operation identifiers.

## 14. Checklist and Conclusion

- [ ] Identify whether requests are reads, idempotent updates, or side-effecting writes.
- [ ] Select appropriate retry conditions in `proxy_next_upstream`.
- [ ] Add `http_503` or other status conditions only when the application has a clear reason.
- [ ] Limit attempt counts with `proxy_next_upstream_tries`.
- [ ] Limit the retry window with `proxy_next_upstream_timeout`.
- [ ] Understand whether the request has already been sent upstream before retrying.
- [ ] Evaluate the impact of `proxy_request_buffering`.
- [ ] Do not enable `non_idempotent` on write endpoints unless the backend deduplicates.
- [ ] Reuse the same Idempotency-Key for every attempt of one logical operation.
- [ ] Store keys and fingerprints in shared storage across backends.
- [ ] Handle key claiming and business commit atomically.
- [ ] Reject the same key with a different payload.
- [ ] Pick a TTL longer than the retry horizon and store enough result data to replay responses.
- [ ] Log `$upstream_addr`, `$upstream_status`, and request ID.
- [ ] Monitor retry rate, latency, duplicate rate, and backend saturation.
- [ ] Audit client retries, proxy retries, and service mesh retries to prevent retry storms.

**Conclusion:** Retries help Nginx shift requests to another backend upon failure, yet cannot definitively determine whether the prior backend already performed side effects. Read requests generally suit retries; write requests must be evaluated by semantics and business state. Enable `non_idempotent` only when backends use shared atomic idempotency keys or deduplication. Capping tries, logging each upstream attempt, and verifying in a lab prevent transient errors from turning into duplicated orders, payments, or operations.

### Official References

- [NGINX — ngx_http_proxy_module: proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream): retry conditions, non_idempotent, timeout, and tries.
- [NGINX — ngx_http_proxy_module: proxy_request_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_request_buffering): request body buffering and limits when switching upstreams.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): safe methods, idempotent methods, and request semantics.
- [Docker Compose — Services and depends_on](https://docs.docker.com/compose/how-tos/startup-order/): startup orchestration via health checks.
- [Redis — EVAL](https://redis.io/docs/latest/commands/eval/): atomic Lua script execution in Redis.
