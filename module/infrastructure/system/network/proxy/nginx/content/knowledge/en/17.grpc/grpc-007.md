# Load Balancing, Retries, and Duplicate RPC Risks

## 1. The Problem: Distributing RPCs and Handling Failures Without Duplicate Side Effects

In the **NETWORK_PROXY_NGINX** module, Nginx can act as a gateway for gRPC services via the `grpc_pass` directive. When a service has multiple replicas, the gateway must pick an appropriate backend, handle unavailable backends, and bound retries. These decisions directly affect latency, fault tolerance, and business correctness.

A gRPC request typically flows through the chain:

```text
gRPC client
    |
    | HTTP/2 stream, RPC method
    v
NGINX gateway
    |
    | select one peer in upstream group
    +--------------------+
    |                    |
    v                    v
backend A             backend B
    |                    |
    +---------+----------+
              |
              v
      database / payment / queue
```

Three questions must be solved together:

1. **Load balancing:** which backend is selected for each RPC, based on which algorithm and upstream state?
2. **Retries:** when a peer fails or times out, should the RPC be sent to another peer, and how much time remains?
3. **Duplicate calls (duplicate RPCs):** if the backend already performed side effects while the response was lost, can a retry execute the business operation a second time?

The crucial point is that **a connection failure does not prove the business operation was not performed**. Nginx can lose the connection after the backend has already written data or sent a payment request. Retrying a non-idempotent RPC can produce two transactions for one user intent.

After this lesson, the learner will be able to:

- Configure Nginx using `grpc_pass` and upstream groups to distribute RPCs.
- Compare round robin, `least_conn`, `ip_hash`, and `hash ... consistent`.
- Understand the effects of HTTP/2 multiplexing, streaming RPCs, and TCP-layer load balancers.
- Configure `grpc_next_upstream`, attempt limits, and bounded retry windows.
- Distinguish HTTP status from gRPC status in response trailers.
- Explain why `DEADLINE_EXCEEDED` or connection drops can leave ambiguous business outcomes.
- Design idempotency keys, deduplication, and result storage to prevent duplicate side effects.
- Test load balancing and retries with two gRPC backends in a lab.

## 2. Where Does gRPC Load Balancing Happen?

### 2.1. One RPC Is One HTTP/2 Request

gRPC uses HTTP/2 to transmit RPCs. A client channel can maintain a long-lived HTTP/2 connection and open multiple independent streams over the same connection. Each stream carries one RPC, including method name, metadata, messages, and completion status.

```text
One HTTP/2 connection from client to Nginx
  |
  +-- stream 1: /lab.ProxyLab/GetBackend
  |
  +-- stream 3: /lab.ProxyLab/Charge
  |
  +-- stream 5: /lab.ProxyLab/Watch
  |
  +-- stream 7: /lab.ProxyLab/GetBackend
```

Nginx receives each RPC over HTTP/2 and uses `grpc_pass` to forward the request to the upstream. Peer selection occurs at the level of the request/RPC processed by Nginx. A streaming RPC remains **one RPC** for the entire lifetime of the stream: messages within the same RPC are not distributed round-robin across multiple backends.

### 2.2. Distinguishing TCP Connection Load Balancing from Per-RPC Load Balancing

A Layer 4 load balancer in front of Nginx typically distributes **TCP connections**. If a client maintains a single HTTP/2 connection, many RPC streams can travel over that connection to the same Nginx instance.

```text
Client HTTP/2 connection
    |
    | one TCP connection
    v
L4 load balancer
    |
    +----> Nginx instance 1
              |-- RPC A
              |-- RPC B
              |-- RPC C
```

When Nginx acts as a gRPC reverse proxy, Nginx can select an upstream peer for each forwarded RPC. This is a different distribution layer from the L4 LB in front.

Distinguish between:

- **L4 LB:** typically selects a target when establishing a TCP connection.
- **Nginx gRPC proxy:** selects a peer in an upstream group for each gRPC request it processes.
- **gRPC client-side load balancing:** the client resolver and load balancing policy can pick backend endpoints directly in the channel, depending on client config.

Do not stack these mechanisms without identifying which layer is actually distributing requests. If clients call backends directly via client-side balancing, Nginx is not on that RPC's path.

### 2.3. One Streaming RPC Sticks to One Backend

With server-streaming or bidirectional streaming, Nginx picks an upstream for the RPC when forwarding begins. The RPC continues using that backend until the stream finishes or fails.

For example, a 20-minute event-watching RPC cannot seamlessly shift the remaining half of its stream to backend B the way a new RPC picks a peer. If backend A stops mid-stream, the client typically must handle the error and open a new RPC with a cursor/sequence to resume from the acknowledged position.

This affects:

- Load balancing when many long-lived streams exist.
- Draining backends during deployments.
- Retries for streams that have already started.
- Persisting state/cursors so reconnects neither miss nor replay events.

## 3. Declaring Upstreams for gRPC

### 3.1. Basic Configuration

Example of Nginx receiving plaintext gRPC on loopback and forwarding to two backends:

```nginx
upstream grpc_pool {
    server 127.0.0.1:50051;
    server 127.0.0.1:50052;
}

server {
    listen 127.0.0.1:15000 http2;
    server_name grpc.lab.test;

    location / {
        grpc_pass grpc://grpc_pool;

        grpc_connect_timeout 2s;
        grpc_send_timeout 10s;
        grpc_read_timeout 30s;
    }
}
```

`grpc_pass grpc://grpc_pool;` uses unencrypted gRPC to the upstream. Two servers are declared in an upstream group, so Nginx can distribute RPCs across peers according to the chosen algorithm.

Port `15000` binds only to loopback for the lab. In production, gRPC clients typically connect over TLS. Nginx needs an HTTP/2 listener and a matching server certificate; how HTTP/2 is enabled depends on the Nginx version:

```nginx
server {
    listen 443 ssl;
    http2 on;

    server_name grpc.example.com;

    ssl_certificate     /etc/nginx/certs/grpc-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/grpc.key;

    location / {
        grpc_pass grpc://grpc_pool;
    }
}
```

In older Nginx versions, HTTP/2 can be enabled with the `http2` parameter on `listen`. Starting from Nginx 1.25.1, `http2 on;` is the new directive style; verify your installed version and HTTP/2 module before applying.

### 3.2. HTTPS to the Upstream

If the gRPC backend requires TLS, use the `grpcs://` scheme:

```nginx
location / {
    grpc_pass grpcs://grpc_pool;

    grpc_ssl_server_name on;
    grpc_ssl_name grpc-backend.internal.example;

    grpc_ssl_trusted_certificate /etc/nginx/trust/backend-ca.pem;
    grpc_ssl_verify on;
}
```

The `grpc_ssl_*` directives govern TLS on the **Nginx → gRPC upstream** hop. If the backend requires a client certificate (mTLS), also configure `grpc_ssl_certificate` and `grpc_ssl_certificate_key`. Do not confuse these directives with `ssl_certificate` on the Nginx listener accepting client connections.

### 3.3. Do Not Use proxy_pass for gRPC

`proxy_pass` is for standard HTTP reverse proxying. For gRPC, use `grpc_pass` so Nginx handles the gRPC/HTTP/2 protocol properly.

Unsuitable example:

```nginx
location / {
    proxy_pass http://grpc_pool;
}
```

This configuration does not replace a gRPC proxy. gRPC backends expect HTTP/2 and gRPC framing; a regular HTTP proxy setup does not automatically turn into a gRPC gateway.

## 4. Load Balancing Algorithms

Nginx upstream supports several peer-selection methods. Choose an algorithm based on RPC characteristics, not merely backend count.

### 4.1. Round Robin (Default)

If no algorithm is specified, Nginx distributes requests across peers using weighted round robin:

```nginx
upstream grpc_pool {
    server 10.0.0.11:50051;
    server 10.0.0.12:50051;
    server 10.0.0.13:50051;
}
```

With equal-weighted, available peers, new RPCs are distributed cyclically per Nginx's mechanism.

Advantages:

- Simple and predictable when RPC loads are uniform.
- No sticky sessions required.
- Fits when backends have similar capacity and requests have relatively even duration.

Limitations:

- Unaware of internal queues, CPU, DB latency, or pending tasks inside the application.
- Long-lived streaming RPCs can skew actual load distribution relative to new RPC counts.
- Requests with vastly different costs mean equal call counts do not equal balanced load.

Weights can be assigned:

```nginx
upstream grpc_pool {
    server 10.0.0.11:50051 weight=3;
    server 10.0.0.12:50051 weight=1;
}
```

The first peer receives a higher share of requests proportional to its weight under normal operating conditions. Weights are not an exact guarantee of RPC counts over arbitrary short windows.

### 4.2. least_conn

`least_conn` selects the peer with the fewest active connections, factoring in weights:

```nginx
upstream grpc_pool {
    least_conn;

    server 10.0.0.11:50051;
    server 10.0.0.12:50051;
    server 10.0.0.13:50051;
}
```

Suitable when request durations vary and active connection counts reasonably reflect load. With long RPCs, a peer holding many long-lived streams can be chosen less frequently if Nginx tracks more active connections on it.

However, `least_conn` does not measure CPU, queue depth, processing speed, or database saturation. A backend with fewer connections whose RPCs are CPU-heavy can still overload. Measure latency, active RPCs, queue depth, and application resources to confirm whether the algorithm fits.

### 4.3. ip_hash

`ip_hash` uses the client IP address to increase peer stickiness:

```nginx
upstream grpc_pool {
    ip_hash;

    server 10.0.0.11:50051;
    server 10.0.0.12:50051;
    server 10.0.0.13:50051;
}
```

Requests from the same client address tend to go to the same peer while membership remains unchanged.

Do not treat `ip_hash` as user identity:

- Many users behind the same NAT/proxy share an IP.
- Client IPs can change across networks.
- Clients behind a CDN cause Nginx to see edge IPs unless trusted real IP handling is configured properly.
- Sticky routing does not replace a shared session store or state replication.

For long-lived gRPC channels, IP hash may yield little benefit if RPCs already have affinity from another layer.

### 4.4. hash key and Consistent Hashing

A stable key can be used to select peers:

```nginx
upstream grpc_pool {
    hash $request_uri consistent;

    server 10.0.0.11:50051;
    server 10.0.0.12:50051;
    server 10.0.0.13:50051;
}
```

`hash ... consistent` reduces key remapping when peers are added or removed. However, using `$request_uri` for gRPC typically groups only by service/method path; all tenants calling the same method could pile onto a single peer.

If hashing on a tenant/user key, extract it from verified and normalized metadata. Do not trust an arbitrary header to pick sensitive backends, as clients could deliberately create hotspots or manipulate routing.

### 4.5. Choosing an Algorithm by Workload

| System Characteristic | Consideration | Reason |
| --- | --- | --- |
| Short RPCs, similar cost | Round robin | Simple distribution |
| Widely varying RPC durations | least_conn | Can better balance active connections |
| IP-based affinity needed | ip_hash | Pins peer by source address, with NAT/CDN caveats |
| Tenant/key-based affinity needed | hash ... consistent | Same key typically routes to same peer |
| Long streams, in-process state | Design state/reconnect first | No algorithm migrates open streams automatically |
| Heterogeneous backend capacities | weight and load measurement | Selection ratios can be tuned to capacity |

No algorithm replaces stateless service design, shared state storage, and monitoring real load.

## 5. Health, Peer Failures, and Load Balancing Limits

### 5.1. max_fails and fail_timeout

Nginx can passively track connection failures via peer parameters:

```nginx
upstream grpc_pool {
    server 10.0.0.11:50051 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:50051 max_fails=2 fail_timeout=10s;
}
```

Within `fail_timeout`, if failed communication attempts reach `max_fails`, Nginx temporarily marks the peer unavailable via passive health checking.

Understand the limitations:

- This observes traffic passing through Nginx, not comprehensive active health probing.
- A backend may still accept TCP connections while the gRPC application is deadlocked or returning business errors.
- A group with only one server behaves specially: these parameters may not apply the same way as with multiple peers.
- Which failure types count as unsuccessful attempts depends on retry conditions and Nginx version/module.

### 5.2. Active Health Checks

Nginx Open Source upstreams typically rely on passive health checking in common configurations. NGINX Plus built-in active health checks are a separate feature requiring configuration per that version's documentation.

At the gRPC application level, you can implement the gRPC Health Checking Protocol to report service status. Distinguish application health checks from whether Nginx actually invokes that health RPC; do not assume declaring an upstream automatically runs gRPC health RPCs.

### 5.3. Readiness, Draining, and Deployments

When deploying backends:

1. Mark the instance as no longer accepting new RPCs (readiness false or remove from discovery/LB).
2. Wait for short in-flight RPCs to finish.
3. For long streams, notify clients to reconnect or apply an appropriate drain mechanism.
4. Give the backend a termination grace period for controlled shutdown.
5. Exit the process only after the drain period expires per policy.

An open streaming RPC cannot migrate to another peer simply because upstream membership changed. Clients must support reconnect and resume via cursor/sequence if required by business logic.

## 6. Retries in Nginx: Conditions and Limits

### 6.1. grpc_next_upstream

The `grpc_next_upstream` directive defines which upstream communication failures are considered unsuccessful and can pass the call to the next peer:

```nginx
location / {
    grpc_pass grpc://grpc_pool;

    grpc_next_upstream error timeout;
    grpc_next_upstream_tries 2;
    grpc_next_upstream_timeout 3s;
}
```

Important parameters:

- `error`: error establishing connection, sending request, or reading response headers.
- `timeout`: timeout during those phases.
- `grpc_next_upstream_tries 2`: limits the number of attempts per config.
- `grpc_next_upstream_timeout 3s`: limits the time window allowed for switching to subsequent peers.

The default of `grpc_next_upstream` is `error timeout`. `grpc_next_upstream_tries 0` and `grpc_next_upstream_timeout 0` disable those respective limits; set explicit bounds to prevent unintended retries.

HTTP status conditions like `http_502`, `http_503`, `http_504` can be configured when appropriate for your version/module. They inspect HTTP response statuses, not all gRPC application statuses.

### 6.2. Nginx Does Not Automatically Interpret Every gRPC Status Code

A gRPC response typically uses HTTP status 200 and places the RPC outcome in trailers, e.g.:

```text
:status: 200
content-type: application/grpc
grpc-status: 14
grpc-message: backend temporarily unavailable
```

`grpc-status: 14` is `UNAVAILABLE`. This is a gRPC protocol status, distinct from HTTP 503.

Nginx `grpc_next_upstream` primarily triggers retries on communication errors, timeouts, and supported HTTP conditions. Do not assume it automatically inspects every `grpc-status` trailer to retry `UNAVAILABLE`, `RESOURCE_EXHAUSTED`, or other business statuses.

If retries based on gRPC status are needed, design them in the gRPC client/service config or a proxy layer supporting that policy. Do not make every status retryable: `INVALID_ARGUMENT`, `PERMISSION_DENIED`, or `FAILED_PRECONDITION` are usually not resolved by calling the same request again.

### 6.3. Cannot Retry After Response Transmission to Client Has Started

Once Nginx has sent response headers or data to the client, passing the same RPC to another backend cannot replace the already-started response. A streaming RPC that has emitted several messages cannot be transparently replayed without resume rules.

Therefore, retries are mainly useful when errors occur early enough for Nginx to try another peer before the client receives a response. Exact behavior depends on error type, whether the request was sent, and Nginx version.

### 6.4. Caution with non_idempotent

gRPC methods are transmitted as HTTP POST. Nginx cannot infer from a protobuf method name whether an RPC is idempotent.

Some upstream configurations have a `non_idempotent` option permitting retries of non-idempotent requests after they have been sent to an upstream. Do not enable this broadly for gRPC. If the backend already executed side effects while the response was lost, retrying can apply the effect twice.

Consider retrying after sending a request only when the application genuinely implements idempotency/deduplication and operators understand each method's semantics.

## 7. Retries in the gRPC Client

gRPC clients can configure a retry policy via service config if supported by the library/language. A policy typically includes:

- `maxAttempts`: maximum number of attempts, including the first.
- `initialBackoff` and `maxBackoff`: initial wait and backoff cap.
- `backoffMultiplier`: factor by which backoff grows.
- `retryableStatusCodes`: gRPC statuses permitted for retry.
- Retry throttling or server pushback depending on implementation.

Illustrative JSON policy example:

```json
{
  "methodConfig": [
    {
      "name": [
        {
          "service": "lab.ProxyLab",
          "method": "GetBackend"
        }
      ],
      "retryPolicy": {
        "maxAttempts": 3,
        "initialBackoff": "0.2s",
        "maxBackoff": "2s",
        "backoffMultiplier": 2,
        "retryableStatusCodes": [
          "UNAVAILABLE"
        ]
      }
    }
  ]
}
```

This is an illustrative config; how service configs are supplied, attempt limits, and retry support depend on the gRPC library. Do not assume every client automatically honors this policy.

### 7.1. Common gRPC Statuses and How to Think About Retries

| gRPC status | General Meaning | Handling Approach |
| --- | --- | --- |
| `UNAVAILABLE` | Service temporarily unavailable | Can retry with backoff if method is safe and deadline remains |
| `DEADLINE_EXCEEDED` | RPC exceeded deadline | Side-effect outcome may be ambiguous; check idempotency/status before re-calling |
| `CANCELLED` | RPC cancelled | Determine who cancelled and business state before retrying |
| `RESOURCE_EXHAUSTED` | Quota/resources exhausted | Shed load, respect retry-after/pushback if present; avoid aggressive retries |
| `ABORTED` | Operation aborted due to conflict | Can retry at transaction/workflow level |
| `FAILED_PRECONDITION` | System state fails precondition | Fix state first; do not retry blindly |
| `INVALID_ARGUMENT` | Invalid input data | Do not retry with same payload |
| `PERMISSION_DENIED` | Insufficient permissions | Do not retry hoping permissions appear |
| `UNAUTHENTICATED` | Missing or invalid credentials | Refresh credentials per policy; do not retry indefinitely |
| `INTERNAL` | Internal error | Classify cause; not every INTERNAL is safe to retry |

`UNAVAILABLE` is often a retry candidate for safely repeatable operations. Still, a client cannot conclude solely from the status that the server did not execute side effects.

### 7.2. Overall Deadline Must Cover All Attempts

Suppose a client has a 5-second deadline, a retry policy allowing three attempts, and backoffs of 200ms then 400ms. Three attempts do not each get a fresh 5 seconds; they must share the remaining total deadline.

```text
Total deadline: 5s
|---------------------------------------|
 attempt 1 | backoff | attempt 2 | attempt 3
    1.2s      0.2s      1.5s       remaining
```

When the deadline is nearly exhausted, the client should stop retrying instead of starting an attempt guaranteed to fail. Propagate deadlines/cancellation contexts to servers and dependencies.

### 7.3. Retry Amplification

Suppose:

- Client allows up to 3 attempts.
- Nginx can try up to 2 peers.
- Application calls a dependency with up to 3 attempts.

In the worst case, calls to the dependency can multiply across nested retry layers: 3 × 2 × 3 = 18 calls for a single initial intent. This is an illustrative example when nested retries all exhaust their attempts, not a guaranteed count for every request.

Reduce amplification by:

- Choosing one primary retry owner per error category.
- Bounding attempts and total retry budgets.
- Using exponential backoff with jitter.
- Respecting server pushback or retry-after when supported by the implementation.
- Not retrying validation, authorization, or precondition errors.
- Monitoring distinct attempts alongside total logical RPCs.

## 8. Duplicate Call Risk: Response Lost After Side Effects Occur

### 8.1. Dangerous Scenario

A client invokes a payment RPC:

```text
Client              Nginx              Backend A          Payment DB
  |                   |                    |                  |
  |--- Charge(id=7) ->|                    |                  |
  |                   |--- RPC ----------->|                  |
  |                   |                    |--- commit ------>|
  |                   |                    |<-- committed ----|
  |                   |       X response lost                 |
  |<---- timeout -----|                    |                  |
  |                   |                    |                  |
  |--- retry Charge(id=7) ---------------->| Backend B        |
  |                   |                    |--- commit 2nd -->|
```

The client sees a timeout and does not know whether the transaction committed. Re-sending with a new request can cause the backend to execute side effects a second time.

Situations that produce ambiguous outcomes:

- Backend commits to DB then the process is killed before sending the response.
- Network resets after the server finishes processing.
- Client deadline expires while the server is still completing the transaction.
- Nginx loses the upstream connection while the backend does not receive cancellation in time.
- Retries occur in the client, Nginx, or another gateway.

### 8.2. At-Most-Once, At-Least-Once, and Idempotency

- **At-most-once:** attempts never to execute more than once, though may execute zero times if a request is lost.
- **At-least-once:** retries until a result arrives or limits expire; the operation may be received multiple times.
- **Idempotent operation:** executing the same intent multiple times leaves the same business state as executing it once.
- **Deduplication:** identifies repeated requests and returns the stored outcome instead of running side effects again.

You cannot achieve "exactly once" merely by configuring retries in Nginx. Correctness must be enforced at the business and storage layers.

### 8.3. Idempotency Keys

For RPCs that create orders or process payments, the protobuf request can include a unique key for the **business intent**:

```protobuf
message ChargeRequest {
  string idempotency_key = 1;
  string account_id = 2;
  int64 amount_minor_units = 3;
  string currency = 4;
}
```

The client generates the key once per operation and keeps that key across all attempts. Do not generate a new key on each retry, as the backend would treat each attempt as a distinct intent.

The key should be scoped to the caller identity, method name, and relevant business data. If the same key arrives with a different payload, the server should reject or report a conflict rather than returning the result of an unrelated request.

### 8.4. Deduplication Must Be Atomic with Side Effects

A transaction-level design can look like:

```text
BEGIN TRANSACTION
  |
  +-- INSERT idempotency record
  |      (principal, method, key, payload_hash)
  |      with UNIQUE constraint
  |
  +-- If key already exists:
  |      check payload_hash
  |      return saved response
  |
  +-- If key is new:
         apply business change
         save response/result
         COMMIT
```

Pseudo-code example:

```text
handleCharge(request, principal):
    key = (principal.id, "Charge", request.idempotency_key)
    digest = hash(canonicalize(request))

    begin transaction

    record = insert idempotency(key, digest)
             on conflict do nothing

    if record already existed:
        existing = load idempotency(key)
        if existing.payload_hash != digest:
            rollback
            return ALREADY_EXISTS
        if existing.state == COMPLETED:
            commit
            return existing.saved_response
        handle in-progress record according to policy

    result = apply_charge_in_same_transaction(request)
    save completed state and result
    commit
    return result
```

This is a conceptual algorithm; implementations must handle concurrent inserts, `IN_PROGRESS` states, transaction isolation, crash recovery, and retention. Unique constraints/transactions must be used properly so two backends receiving the same key simultaneously cannot both execute side effects.

If side effects live outside the database (e.g., calling a payment provider), pass the idempotency key to the provider or use a transactional outbox/durable-state workflow. Writing the key only to a cache and then executing side effects in another system creates a crash window between the two steps.

### 8.5. Request ID Is Not an Idempotency Key

A Request ID joins logs and traces a single call. An Idempotency key represents **one business intent across multiple calls**.

If each retry generates a new request ID while preserving the idempotency key, the system can still trace every attempt and deduplicate business effects accurately. Conversely, using a fresh request ID as the key on each retry will not prevent duplicates.

## 9. Streaming RPCs and Retries

gRPC supports four RPC types:

| Type | Behavior | Retryability |
| --- | --- | --- |
| Unary | One request, one response | Easier to reason about if method is idempotent and response not yet received |
| Server streaming | One request, many response messages | Hard to retry after receiving the first message |
| Client streaming | Many request messages, one response | Requires replaying client data and ensuring side-effect safety |
| Bidirectional streaming | Many messages both ways | Most complex; requires sequences, resume, and dedup |

gRPC client retries are typically restricted once an RPC is "committed", such as after response headers are received. For streams that have already emitted messages, replaying can cause duplicates or missing segments without cursors/sequences.

A reconnect strategy for event streams:

1. Each event carries a monotonically increasing sequence ID.
2. The client durably persists the last processed sequence.
3. On stream failure, the client opens a new RPC sending `last_seen_sequence`.
4. The server resumes from the next event per defined semantics.
5. The client deduplicates events if it receives an older sequence again.

Do not assume reopening a stream automatically resumes from the old position; the application protocol must define it explicitly.

## 10. Nginx gRPC Configuration with Bounded Retries

Example:

```nginx
upstream grpc_pool {
    least_conn;

    server 127.0.0.1:50051 max_fails=2 fail_timeout=10s;
    server 127.0.0.1:50052 max_fails=2 fail_timeout=10s;
}

server {
    listen 127.0.0.1:15000 http2;
    server_name grpc.lab.test;

    location / {
        grpc_pass grpc://grpc_pool;

        grpc_connect_timeout 2s;
        grpc_send_timeout 10s;
        grpc_read_timeout 30s;

        grpc_next_upstream error timeout;
        grpc_next_upstream_tries 2;
        grpc_next_upstream_timeout 3s;
    }
}
```

Design choices in the configuration:

- `least_conn` selects peers by active connections tracked by Nginx.
- `max_fails` and `fail_timeout` provide passive health tracking.
- `grpc_connect_timeout` limits upstream connection establishment time.
- `grpc_send_timeout` and `grpc_read_timeout` bound wait intervals between writes/reads respectively, not total RPC deadlines.
- `grpc_next_upstream error timeout` permits retries only under the selected communication failures.
- `grpc_next_upstream_tries 2` and `grpc_next_upstream_timeout 3s` bound retry attempts and peer-switching window.

Do not add `non_idempotent` merely to increase retry rates. For RPCs with side effects, design idempotency first before deciding on a retry policy.

If the upstream uses TLS, replace `grpc://` with `grpcs://` and configure `grpc_ssl_*` to verify the server. If the backend requires mTLS, configure a client certificate separately for Nginx.

### 10.1. HTTP/2 Listener by Version

For newer Nginx supporting the `http2 on;` directive:

```nginx
server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.com;

    ssl_certificate     /etc/nginx/certs/grpc-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/grpc.key;

    location / {
        grpc_pass grpc://grpc_pool;
    }
}
```

For older versions, you may need:

```nginx
listen 443 ssl http2;
```

Check `nginx -v`, `nginx -V`, and `nginx -t` before deploying. Nginx must be built with the HTTP/2 and gRPC modules.

## 11. Lab: Load Balancing Two gRPC Backends Through Nginx

This lab uses Node.js, Nginx, gRPC JavaScript, and grpcurl. The goal is to observe which backend receives each RPC, then call a side-effecting method twice with the same request ID to see why retries require idempotency.

### 11.1. Lab Diagram and Ports

```text
grpcurl
   |
   | h2c / HTTP2
   v
NGINX 127.0.0.1:15000
   |
   | grpc_pass
   +----------------------+
   |                      |
   v                      v
Node backend A         Node backend B
127.0.0.1:50051        127.0.0.1:50052
```

All listeners bind only to loopback. Do not expose lab ports externally.

Prerequisites:

- Node.js LTS.
- Nginx with HTTP/2 and gRPC modules.
- grpcurl.
- npm able to install the two lab packages `@grpc/grpc-js` and `@grpc/proto-loader`.

### 11.2. Create the Proto File

Create a dedicated directory and `lab.proto`:

```protobuf
syntax = "proto3";

package lab;

service ProxyLab {
  rpc GetBackend(Empty) returns (BackendInfo);
  rpc Charge(ChargeRequest) returns (ChargeReply);
}

message Empty {}

message BackendInfo {
  string backend = 1;
  uint32 pid = 2;
}

message ChargeRequest {
  string request_id = 1;
  int64 amount_minor_units = 2;
}

message ChargeReply {
  string backend = 1;
  string request_id = 2;
  uint32 total_charges = 3;
}
```

The `Charge` method simulates side effects using an in-process counter. It **intentionally lacks idempotency** so learners can observe the effect of duplicate calls.

### 11.3. Install Packages

In the lab directory:

```bash
npm init -y
npm install @grpc/grpc-js @grpc/proto-loader
```

### 11.4. Create server.js

```javascript
const grpc = require("@grpc/grpc-js");
const protoLoader = require("@grpc/proto-loader");

const packageDefinition = protoLoader.loadSync("./lab.proto", {
  keepCase: true,
  longs: String,
  defaults: true,
  oneofs: true
});

const lab = grpc.loadPackageDefinition(packageDefinition).lab;

const name = process.env.BACKEND_NAME || "backend";
const port = Number(process.env.PORT || 50051);
let totalCharges = 0;

const server = new grpc.Server();

server.addService(lab.ProxyLab.service, {
  GetBackend(call, callback) {
    callback(null, {
      backend: name,
      pid: process.pid
    });
  },

  Charge(call, callback) {
    totalCharges += 1;

    console.log(JSON.stringify({
      event: "CHARGE_EXECUTED",
      backend: name,
      request_id: call.request.request_id,
      amount_minor_units: call.request.amount_minor_units,
      total_charges: totalCharges
    }));

    callback(null, {
      backend: name,
      request_id: call.request.request_id,
      total_charges: totalCharges
    });
  }
});

server.bindAsync(
  "127.0.0.1:" + port,
  grpc.ServerCredentials.createInsecure(),
  (error) => {
    if (error) {
      console.error(error);
      process.exit(1);
    }

    console.log(name + " listening on 127.0.0.1:" + port);
    server.start();
  }
);
```

### 11.5. Run Two Backends

Open a first terminal:

```bash
BACKEND_NAME=backend-A PORT=50051 node server.js
```

Open a second terminal in the same directory:

```bash
BACKEND_NAME=backend-B PORT=50052 node server.js
```

On Windows PowerShell, environment variable assignment syntax differs from Bash; you can use:

```powershell
$env:BACKEND_NAME="backend-A"; $env:PORT="50051"; node server.js
```

Open another terminal for backend B with the corresponding name and port. Do not run two servers on the same port.

### 11.6. Configure Nginx

Create a file included within the `http` context:

```nginx
upstream grpc_lab_pool {
    least_conn;

    server 127.0.0.1:50051;
    server 127.0.0.1:50052;
}

server {
    listen 127.0.0.1:15000 http2;
    server_name grpc.lab.test;

    location / {
        grpc_pass grpc://grpc_lab_pool;

        grpc_connect_timeout 2s;
        grpc_send_timeout 10s;
        grpc_read_timeout 15s;

        grpc_next_upstream error timeout;
        grpc_next_upstream_tries 2;
        grpc_next_upstream_timeout 3s;
    }
}
```

If your Nginx version requires `http2 on;`, use the matching syntax from section 10.1. The config file does not need another `http` block if it is already included inside one.

Validate and reload:

```bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -lntp
```

### 11.7. Test Each Backend Directly

```bash
grpcurl -plaintext -import-path . -proto lab.proto \
  127.0.0.1:50051 lab.ProxyLab/GetBackend

grpcurl -plaintext -import-path . -proto lab.proto \
  127.0.0.1:50052 lab.ProxyLab/GetBackend
```

Expect `backend-A` and `backend-B` respectively. This confirms both backends are running before testing Nginx.

### 11.8. Call Multiple Times Through Nginx

```bash
grpcurl -plaintext -import-path . -proto lab.proto \
  127.0.0.1:15000 lab.ProxyLab/GetBackend

grpcurl -plaintext -import-path . -proto lab.proto \
  127.0.0.1:15000 lab.ProxyLab/GetBackend

grpcurl -plaintext -import-path . -proto lab.proto \
  127.0.0.1:15000 lab.ProxyLab/GetBackend
```

Observe the `backend` field. Results may alternate or distribute based on connection state/algorithm. `least_conn` does not guarantee an A-B-A sequence at every instant; send enough requests and read both servers' logs.

If every request always hits one backend, check:

- Did Nginx load the expected upstream group?
- Are both backends listening?
- Is Nginx holding connections or is one peer marked failed?
- Are requests actually hitting the intended Nginx listener?

### 11.9. Observe Side Effects on Duplicate Calls

Call once:

```bash
grpcurl -plaintext -import-path . -proto lab.proto \
  -d '{"request_id":"order-42","amount_minor_units":"12500"}' \
  127.0.0.1:15000 lab.ProxyLab/Charge
```

Then send again with the **same request_id** and same payload:

```bash
grpcurl -plaintext -import-path . -proto lab.proto \
  -d '{"request_id":"order-42","amount_minor_units":"12500"}' \
  127.0.0.1:15000 lab.ProxyLab/Charge
```

In the current lab, the backend increments its counter on every received RPC. If the two requests go to different backends, each process has its own counter. Inspect logs to see that **a request ID does not automatically prevent duplicate side effects**.

These are two intentional client calls to illustrate the risk, not Nginx automatically retrying. Distinguish manual client retries from automatic retries performed by a proxy/client runtime.

### 11.10. Test an Unavailable Backend

Stop backend B and continue calling `GetBackend` through Nginx. Observe how Nginx can continue using the remaining peer and record peer failures in the error log. Restart backend B and observe when the peer is considered available again under passive failure tracking.

Results depend on request timing, failure counts, `max_fails`/`fail_timeout`, and upstream peer handling. The lab does not exercise every retry case after a backend has already committed business state; test that separately at the application layer.

## 12. Designing Idempotency for Side-Effecting RPCs

### 12.1. Identify Which Methods Can Be Repeated

| Example Method | Impact | Retry |
| --- | --- | --- |
| `GetAccount` | Reads state | Usually safe if side-effect-free |
| `ListOrders` | Reads list | Usually safe, though data can change between attempts |
| `CreateOrder` | Creates order | Requires idempotency key/deduplication |
| `ChargeCard` | Triggers payment | Requires idempotency end-to-end to payment provider |
| `SendEmail` | Sends notification | May send duplicates; requires dedupe/outbox |
| `ReserveInventory` | Reserves stock | Requires transaction/idempotency |
| `WatchEvents` | Long stream | Reconnect with cursor/sequence, not blind replay |

Idempotency depends on business semantics, not whether a method is named `Get` or `Create`. Even a read method might write audits or consume offsets; understand actual side effects.

### 12.2. Scope of an Idempotency Key

A well-designed key should:

- Be generated once for one business intent.
- Stay identical across every retry of that intent.
- Be scoped by principal/tenant and RPC method.
- Be bound to a hash of the canonicalized payload.
- Have a TTL/retention long enough for retry windows and client resends.
- Persist state and outcome so retries receive the same response.

If a key already exists with a different payload, the server should return a conflict/appropriate status. Never return another request's result simply because the key collided.

### 12.3. Handling In-Flight Requests

Two attempts with the same key may reach two backends nearly simultaneously. Backends need an atomic claim mechanism:

1. Create a record with a unique key.
2. One attempt wins the right to execute; the other sees status `IN_PROGRESS`.
3. The second attempt can wait, return a retryable status, or return the saved result once complete.
4. If a worker dies, a lease/recovery policy decides how to proceed without multiplying side effects.
5. The outcome is committed together with business state or via a corresponding outbox/transaction.

Do not use process-local memory for deduplication across multiple replicas. Both backend A and B must see the same shared store/unique constraint.

### 12.4. Side Effects Outside the Database

If the server calls a payment provider, email provider, or external system, a local DB transaction cannot atomically commit both systems.

Options include:

- Passing the idempotency key to the provider if supported.
- Writing an outbox record inside the transaction and having a worker deliver it with idempotent retries.
- Using a stateful workflow/state machine with reconciliation.
- Querying provider status after timeouts rather than immediately issuing a new command.

Never promise "exactly once" merely because the RPC client has a retry policy.

## 13. Deadlines, Cancellation, and Retry Budgets

### 13.1. One Shared Deadline for the Entire RPC

If the client sets a 4-second deadline, all attempts and backoffs must fit within those 4 seconds. Each attempt must not grant itself a fresh 4 seconds.

Budget room for:

- DNS/connect/TLS.
- First attempt.
- Backoff.
- Subsequent attempts.
- Returning the result to the caller.

If too little deadline remains for an attempt to plausibly succeed, stop retrying. The server should also check remaining deadline before starting expensive downstream calls.

### 13.2. Cancellation Does Not Undo Side Effects

When the client cancels an RPC, the server receives cancellation if the framework and transport propagate it. Yet cancellation is not a rollback:

- A DB transaction may have already committed.
- A published message may not be retractable.
- A payment provider may have already accepted the charge.
- A worker may have already launched a background task.

The server should check cancellation between steps and define explicit commit points. Once side effects commit, later calls must check the idempotency record or business state.

### 13.3. Retry Only Appropriate Errors

A retry policy should specify:

- Which statuses are retryable.
- Maximum attempts.
- Total deadline and backoff.
- Whether jitter is applied.
- Whether the method is idempotent.
- Whether the server returns pushback/retry delay.
- When to halt retries to avoid overload.

Do not retry `UNAVAILABLE` infinitely while the system is overloaded. Retries amplify traffic at the exact moment backends have the least spare capacity.

## 14. Streaming RPCs and Graceful Shutdown

### 14.1. Do Not Migrate Open Streams to New Peers

With server-streaming and bidirectional streaming, if a backend is removed from an upstream group, running streams stay pinned to their established connections until completion or error. Upstream group changes mainly affect new requests.

Clients should support:

- Reconnecting with backoff/jitter.
- Cursors or sequence numbers.
- Deduplicating already-processed events.
- Clear deadlines and cancellation.
- Handling unclean stream termination.

### 14.2. Draining Backends During Deployments

Recommended sequence:

1. Mark the instance as not accepting new RPCs.
2. Wait for service discovery/load balancers to update.
3. Send drain/GOAWAY signals if supported by the stack.
4. Wait for short RPCs to complete.
5. Let long streams finish within a grace period or signal reconnect.
6. Shut down the server after the allowed period expires.
7. Monitor reconnect errors and dropped RPCs.

A graceful Nginx reload does not automatically migrate every gRPC stream to new workers/backends. Test actual shutdown behavior across your Nginx version, client library, and backend server.

## 15. Logging and Observing Retries

Distinguish one logical RPC from multiple attempts. Fields to capture:

- Trace ID and request ID of the logical call.
- Idempotency key (masked/hashed if sensitive).
- Service/method name.
- Selected backend/peer.
- Attempt number and retry reason.
- gRPC status, HTTP status, and duration.
- Remaining deadline when the attempt started.
- Side-effect outcome or idempotency state.

Example structured log:

```json
{
  "trace_id": "trace-abc",
  "rpc_method": "lab.ProxyLab/Charge",
  "attempt": 2,
  "upstream": "backend-B",
  "grpc_status": "UNAVAILABLE",
  "elapsed_ms": 1200,
  "deadline_remaining_ms": 1800,
  "idempotency_key": "key-opaque"
}
```

This is an illustrative schema. Do not log access tokens, private metadata, payment details, or sensitive payloads. An idempotency key may be protected data; logs should use masked or hashed references per policy.

### 15.1. Distinguishing HTTP Status from gRPC Status

- HTTP 200 with `grpc-status: 0` typically denotes a successful RPC.
- HTTP 200 with `grpc-status: 14` can denote gRPC `UNAVAILABLE`.
- HTTP 502/504 from Nginx may reflect proxy/upstream errors before a valid gRPC response arrived.
- Do not conclude an RPC succeeded solely from HTTP status 200; inspect gRPC trailers/status.

### 15.2. Metrics to Monitor

| Metric | Used to Detect |
| --- | --- |
| RPC requests by service/method | Volume and traffic shifts |
| RPC latency p50/p95/p99 | Latency and tail latency |
| gRPC status distribution | Application errors and transient failures |
| Attempts per logical RPC | Retry amplification |
| Upstream peer distribution | Skew or failing peers |
| Active RPC/stream count | Backends held by long streams |
| Deadline exceeded/cancelled | Deadlines too tight or slow downstreams |
| Duplicate idempotency hits | Client/proxy retries and repeated requests |
| In-progress idempotency records | Stuck tasks or slow recovery |
| Backend queue/CPU/DB saturation | True service capacity |

Nginx access logs can record upstream address/status/time depending on config and version. Application-level gRPC logs remain essential to observe gRPC statuses in trailers and whether business effects committed.

## 16. Diagnosing Common Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `502 Bad Gateway` | Backend not listening, protocol/TLS mismatch, or connection reset | `ss -lntp`, error log, `grpc_pass` |
| `504 Gateway Timeout` | Upstream did not respond within timeout | `grpc_read_timeout`, backend latency, and deadline |
| HTTP 200 yet RPC fails | Non-zero gRPC status in trailers | grpcurl verbose, client status, app logs |
| All RPCs hit one peer | Only one peer healthy, sticky key/algorithm, or too few test calls | Upstream config, peer status, backend logs |
| Retries do not happen | Failure occurred after response started, unmatched condition, or budget exhausted | `grpc_next_upstream`, tries, timeout, and error log |
| Charge RPC billed twice | Retry after side effect, missing idempotency | DB/provider audit, idempotency store |
| Streams break during deploy | Backend shut down while streams remained open | Draining, grace period, client reconnect |
| Backend overloaded despite multiple replicas | Retry amplification, key hotspot, or balancing blind to load | Attempts, peer distribution, queue depth |
| Client sees DEADLINE_EXCEEDED yet DB wrote | Server committed after client deadline expired | Query state by idempotency key |
| Re-calling with same key still creates two results | Process-local deduplication or non-atomic check | Shared store, unique constraint, transaction |

### 16.1. Diagnostic Workflow

1. Identify the logical RPC, service/method, and trace ID.
2. Check client deadline, attempt count, and final status.
3. Check Nginx upstream peer, retry reason, HTTP status, and timings.
4. Check backend logs to see whether the request reached the handler.
5. Check the idempotency record or business state before re-calling any side-effecting RPC.
6. Inspect peer health, queues, CPU, DB, and stream counts.
7. If failures coincide with deploys, check readiness, draining, and reconnect behavior.

When a client observes a timeout, **do not immediately resend a payment/order-creation command with a new key**. First query state using the old key or invoke a business status-check RPC.

## 17. Practice Exercises

### Exercise 1 — Comparing Algorithms

Use the two-backend lab and test round robin, `least_conn`, `ip_hash`, and `hash ... consistent` in turn. Record which backend receives each RPC, vary peer counts, and explain the impact on distribution.

### Exercise 2 — Simulating a Failing Peer

Stop backend B, keep calling RPCs through Nginx, and inspect error logs and request distribution. Restart the backend and observe when the peer returns to the pool.

### Exercise 3 — Duplicate Charge Calls

Call `Charge` twice with the same `request_id` and inspect the counters on both backends. Explain why a request ID does not automatically deduplicate side effects.

### Exercise 4 — Designing Idempotency

Extend the proto with `idempotency_key`. Design a shared store with a unique key over principal/method/key, payload hash, `IN_PROGRESS`/`COMPLETED` states, and saved responses. Ensure two backends receiving the same key concurrently create at most one side effect.

### Exercise 5 — Failure After Commit

Simulate a backend writing data and closing the connection before returning a response. Let the client receive `UNAVAILABLE` or `DEADLINE_EXCEEDED`. Query state by idempotency key and prove that a retry returns the prior result instead of executing side effects again.

### Exercise 6 — Distinguishing HTTP and gRPC Status

Use a backend returning HTTP 200 with gRPC status `UNAVAILABLE`. Compare with a backend not listening on its port causing Nginx to return 502. Explain why the two cases require different handling and why Nginx retries do not automatically interpret all gRPC trailers.

### Exercise 7 — Retry Budget

Assume client max 3 attempts, Nginx max 2 peer attempts, and app max 3 dependency calls. Compute maximum call count assuming all nested retries trigger. Redesign so only one layer owns retries per failure class.

### Exercise 8 — Streaming and Deployments

Create a long-lived server-streaming RPC, stop the backend while the stream is active, and observe the client. Design cursors/sequences, reconnect, and deduplication to resume without losing or double-processing events.

### Acceptance Criteria

- Can configure an HTTP/2 listener and `grpc_pass` to an upstream group.
- Can explain round robin, `least_conn`, `ip_hash`, and consistent hashing.
- Can distinguish L4 connection balancing from per-RPC peer selection.
- Understands Nginx retries and gRPC client retries are two separate layers.
- Distinguishes HTTP status from gRPC status in trailers.
- Does not assume every `UNAVAILABLE` or `DEADLINE_EXCEEDED` can be safely retried.
- Can design idempotency keys and deduplication shared across replicas.
- Can explain why open streams do not migrate backends and require draining/reconnect.
- Can read logs/metrics to detect retry amplification and duplicate side effects.

## 18. Official References

- [NGINX gRPC Module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): `grpc_pass`, timeouts, retries, and upstream TLS.
- [NGINX Upstream Module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): round robin, `least_conn`, `ip_hash`, hash, peer failures.
- [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/): unary, streaming, deadlines, cancellation, and status.
- [gRPC Retry](https://grpc.io/docs/guides/retry/): retry policies, attempts, backoff, and commitment.
- [gRPC Deadlines](https://grpc.io/docs/guides/deadlines/): deadline propagation and RPC time bounds.
- [gRPC Health Checking](https://grpc.io/docs/guides/health-checking/): health checking protocol for services.
- [gRPC Protocol](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md): mapping gRPC onto HTTP/2 and trailers.
- [grpcurl](https://github.com/fullstorydev/grpcurl): tool for invoking and inspecting gRPC services.
- [Node gRPC JavaScript](https://github.com/grpc/grpc-node): `@grpc/grpc-js` library.
