# Connect Timeouts, Read Timeouts, and Behavior When the API Server Is Unavailable

## 1. Why Must Kubernetes API Timeouts Be Designed Separately?

A Spring Cloud Kubernetes application may call the Kubernetes API for discovery, reading ConfigMaps or Secrets, and watching changes via watches. This call path differs from business HTTP traffic between `checkout` and `orders`. When `kube-apiserver` is slow or temporarily unreachable, the application must distinguish between timeout types to choose the right behavior.

Three concepts are frequently conflated:

- **Connect timeout**: maximum time to establish a connection to the API endpoint.
- **Read timeout**: time spent waiting for data or a response after the connection is established.
- **Request timeout or deadline**: limit on total elapsed time for an operation from start to finish.

A watch also has a different lifecycle: the connection may stay open long-term waiting for events, close periodically, or be severed when the API server, proxy, or load balancer enforces limits. The client must reconnect with backoff and maintain consistent state.

Timeouts do not make the API server faster. Timeouts only bound how long the application waits and protect threads, connection pools, and startup. Values that are too short cause false failures; values that are too long leave requests hanging, exhaust resources, and mask outages.

## 2. Four Call Paths to Separate

~~~text
Spring application
   |
   +--> Kubernetes API: discovery, ConfigMap, Secret, watch
   |
   +--> Business APIs: orders, catalog, payment
   |
   +--> DNS resolver
   |
   +--> Metrics/logging backend
~~~

Each path may have its own endpoint, certificate, authentication, timeouts, and retries. Never blindly apply business API timeouts to the Kubernetes API.

For example:

| Call Path | Purpose | Consequence on Timeout |
| --- | --- | --- |
| Kubernetes API `get` ConfigMap | Read configuration | Use cache, retain old values, or fail startup |
| Kubernetes API `list` Service | Initialize discovery | No fresh instance list available |
| Kubernetes API `watch` | Receive changes | Reconnect and resync |
| `orders` HTTP request | Process business logic | Return error, conditional retry |
| DNS lookup | Resolve address | Cannot open new connections |
| Health probe | Report status to cluster | Pod may become NotReady or restart depending on probe |

A Kubernetes API server outage does not necessarily disrupt the `orders` business API. Conversely, `orders` may continue running smoothly while Configuration Watcher misses new updates. Metrics and logs should label by endpoint or client separately.

## 3. Connect Timeout

### 3.1. What Is Connect Timeout?

Connect timeout bounds the phase where the client attempts to establish a connection to the Kubernetes API. Causes may include:

- API endpoint DNS fails to resolve;
- routing or NetworkPolicy drops traffic;
- API server is not listening;
- proxy or load balancer does not respond;
- TLS handshake does not complete within the allowed time;
- connection pool has no idle connection and opening a new connection is slow.

When a connect timeout occurs, the client has received no API response. Do not infer that a resource does not exist or that RBAC denied access. Distinguish network errors, TLS errors, and HTTP status errors.

### 3.2. Connect Timeout Too Short

If the timeout is below normal cluster latency, the application may:

- fail startup even when the API server is healthy;
- reconnect watches too aggressively;
- generate noisy logs;
- increase retry volume;
- add extra load to the API server;
- mark valid config as failed simply due to slow networking.

Connect timeout should reflect realistic network latency while still remaining bounded so threads never block indefinitely.

### 3.3. Connect Timeout Too Long

If an endpoint blackholes packets, each request can tie up a connection and thread for a long time. When discovery, config, and watchers all wait simultaneously, the connection pool can drain. Business requests that do not even touch the Kubernetes API can suffer too if they share an executor or pool.

Design must bound both connect timeout and pool acquisition timeout if the HTTP client supports them. Never set a single timeout at the business layer and assume every lower layer is protected.

## 4. Read Timeout

### 4.1. What Is Read Timeout?

Read timeout limits how long the client waits for data after a connection is established. The API server may accept the request yet process slowly, a proxy may hold the connection, or the response may stall mid-stream.

Read timeout differs from connect timeout:

- connect timeout occurs before a connection exists;
- read timeout occurs after a connection exists;
- HTTP 403 or 404 is a valid response, not a read timeout;
- an empty response or closed stream may surface as a different error depending on the client.

A `list` ConfigMap request may need a fast response. A `watch` intentionally waits long periods for events, so you cannot apply the same short read timeout used for a normal `get` without understanding the reconnect mechanism.

### 4.2. Read Timeout on Normal API Calls

For `get` or `list` resources, read timeout protects the client from an unresponsive API server. On timeout, treat the result as indeterminate:

- do not conclude the resource changed or vanished;
- do not blindly overwrite state;
- use a valid cache or retry;
- enforce a total duration limit;
- emit latency metrics so operators see the slowdown.

If the request is a read operation, retrying is usually safer than for writes. Even so, retries still need backoff and jitter; tight retry loops make incidents worse.

### 4.3. Read Timeout on Watches

A watch is not like a request that returns an immediate response. The server holds the connection open to stream events. A client may configure a sufficiently long read timeout or use heartbeats, socket timeouts, and library-managed reconnects.

Avoid:

- treating several silent seconds on a watch with no events as a data error;
- restarting the entire application simply because a watch connection closed;
- retrying without backoff;
- dropping `resourceVersion` when establishing a new watch.

When a watch disconnects, the client typically needs to re-list or resync and then start a new watch from the appropriate `resourceVersion`. Exact handling depends on the Kubernetes client library.

## 5. Request Deadline and Upper-Layer Timeouts

A single operation can span multiple layers:

~~~text
Application deadline
       |
       +-- retry budget
              |
              +-- connection pool wait
                     |
                     +-- connect timeout
                            |
                            +-- TLS handshake
                                   |
                                   +-- read timeout
~~~

If each layer sets its own timeout without an overall budget, total elapsed time can exceed what the caller tolerates. For instance, three retries with a 10-second read timeout each can turn what looks like a 10-second operation into more than 30 seconds.

Define:

- startup operation deadline;
- single API call deadline;
- total retry budget;
- connect timeout;
- read timeout;
- backoff schedule;
- maximum allowed cache staleness.

When the upper-layer deadline expires, stop retrying even if individual attempts still have timeout budget remaining.

## 6. Types of API Server Disruption

### 6.1. Broken API DNS or Route

The client cannot resolve or reach the endpoint. Typically manifests as `UnknownHost`, connection refused, or connect timeout. Check Pod DNS, endpoint variables, routes, and NetworkPolicies.

### 6.2. TLS or CA Failures

The TCP connection may open, yet the handshake fails. Errors report certificate, trust anchor, or hostname verification failures. Never disable TLS checks as a temporary fix in production. Check the CA bundle, endpoint, and client configuration.

### 6.3. API Server Returns 401

The token is missing, expired, has the wrong audience, or the identity failed authentication. Retrying immediately with the same token usually will not help. Refresh credentials or fix identity configuration.

### 6.4. API Server Returns 403

The request reached the API server and the identity was recognized, but RBAC denies the verb, resource, or namespace. Retrying does not alter policy. Inspect Roles, ClusterRoles, Bindings, and ServiceAccount.

### 6.5. API Server Returns 429 or 5xx

The API server may be throttling, overloaded, or experiencing transient errors. Retries require backoff, jitter, and caps. At the same time, curb polling, keep watches healthy, and avoid creating multiple clients or reconnecting simultaneously.

### 6.6. Connection Closed Mid-Watch

This is a normal event in a watch's lifecycle. The client must reconnect and resync per library behavior. The application should retain the most recent values or list briefly rather than treating every connection close as fatal.

## 7. Startup and Runtime Behavior

### 7.1. Startup Requiring the Kubernetes API

If an application needs a mandatory ConfigMap to build core beans, you can choose to fail startup when it cannot be read. The advantage is avoiding running a Pod with undefined configuration. The drawback is that an API outage breaks rollouts.

Avoid this loop:

1. Pod starts.
2. API times out.
3. Container exits.
4. Controller spawns a replacement Pod.
5. All Pods hammer the API simultaneously.

Mitigate risk with bounded startup timeouts, backoff, jitter, and an appropriate rollout strategy. Readiness can keep the Pod out of traffic while waiting if the process is otherwise safe to keep alive.

### 7.2. Runtime Discovery

If the API server suffers a temporary disruption after discovery already populated a list, the cache can be retained for a bounded window. However, the cache must have a maximum age. Deleted or NotReady instances should not be served forever.

A policy should state explicitly:

~~~text
API outage under 30 seconds:
  serve last known discovery list, emit warning.
API outage longer:
  shed new requests or fall back to Service DNS.
No initial list available:
  fail client initialization or return explicit error.
~~~

Numbers above are only examples. Actual thresholds depend on API safety requirements and data sensitivity.

### 7.3. Runtime Configuration

If a ConfigMap changes while the watcher loses connectivity, the application can retain existing values. This is intended design behavior, not a bug, provided existing values remain safe.

Define:

- maximum duration old values may be kept;
- whether expired config fails readiness;
- whether invalid incoming config is rejected;
- whether resync occurs when the API returns;
- which metrics indicate stale config.

Never use liveness probes to signal every config error. Restarting is only appropriate when the process cannot recover on its own or policy mandates a restart.

## 8. Retries, Backoff, and Jitter

Retrying is not the answer to every timeout. Before retrying, classify the error:

| Error | Auto-Retry? | Notes |
| --- | --- | --- |
| Temporary connect timeout | Possible | Backoff, jitter, and limit |
| Read timeout on list/get | Possible | Verify read-only request and deadline |
| Watch closed | Yes | Reconnect and resync |
| 401 | No blind loops | Refresh identity or fix token |
| 403 | No | Fix RBAC; retries do not change policy |
| 404 resource missing | Usually no | Verify name, namespace, and lifecycle |
| 429 | Controlled | Respect throttling and backoff |
| 5xx | Possible | Cap load and monitor API server |
| TLS certificate error | No blind loops | Fix CA or endpoint |

Exponential backoff stops clients from hammering a struggling API server. Jitter prevents all Pods from retrying in lockstep after a rollout or outage.

Do not stack one retry loop inside the client, another in the integration, and a third in the business service without calculating the combined budget. Layered retries multiply request counts.

## 9. Watches and Reconnection

A watcher typically follows this sequence:

~~~text
List initial state
        |
        v
Open watch from resourceVersion
        |
        v
Receive events or connection close
        |
        +--> valid event: update cache
        |
        +--> clean close: reconnect
        |
        +--> stale resourceVersion: resync list
~~~

During resync, handle the gap between `list` and `watch` per client library semantics. Do not write a naive watcher by polling `GET` in a tight loop when the library already provides watch and backoff.

Watchers need:

- a metric tracking reconnect counts;
- latency from event receipt to application adoption;
- current cache status;
- age of the latest data;
- logs free of Secrets;
- limits on client and connection counts.

If configuration is only needed at startup, avoid maintaining a continuous watch. Rollouts can reduce statefulness and simplify failure modes.

## 10. Timeout Design in Spring Integration

Property names depend on the starter, HTTP client, and dependency version. Never copy an unverified configuration key assuming it takes effect. Identify which client actually sends requests to the Kubernetes API:

- Java Kubernetes client;
- Spring Cloud Kubernetes integration;
- custom `WebClient` or `RestClient`;
- underlying wrapped HTTP client.

Then configure timeouts at the right layer. Conceptual configuration model:

~~~yaml
kubernetes:
  api:
    connect-timeout: 2s
    read-timeout: 5s
    request-deadline: 10s
    retry:
      max-attempts: 4
      initial-backoff: 200ms
      max-backoff: 5s
~~~

The keys above illustrate structure only, not guaranteed property names across every starter. In real projects, consult the exact dependency documentation and verify via logs that the client picked up the settings.

If a Spring application uses `RestClient` for business APIs, that timeout does not automatically govern the Kubernetes API client inside Spring Cloud Kubernetes. Both clients may need independent configuration.

## 11. Pools, Threads, and Concurrent Requests

Timeouts only work if the client still has resources to initiate requests. Monitor:

- active connections in use;
- requests queued waiting on the connection pool;
- threads blocked waiting for responses;
- active watcher connections;
- DNS and TLS timings;
- in-flight retries.

During an API server outage, all Pods reconnecting together can trigger a thundering herd. Limit connection counts, share a singleton client, and apply backoff and jitter. Never instantiate a new Kubernetes client per discovery or config request.

A watcher should use a controlled long-lived connection, while `get`/`list` calls should use an appropriate client pool. Isolate the watcher executor from the business HTTP executor if API server failures must not block primary traffic.

## 12. Readiness, Liveness, and API Timeouts

Readiness can signal that mandatory configuration is missing or discovery is not yet ready, but use caution:

- failing readiness removes the Pod from Service endpoints;
- failing liveness can restart the container;
- failing startup probes can restart the container;
- a brief API timeout does not necessarily mean the process is broken.

If `kube-apiserver` is temporarily degraded while `checkout` can safely serve from cache, do not fail liveness. If the application cannot serve any requests without config, readiness may be more appropriate. If mandatory config is only read at startup, failing startup may be a clear policy.

Health endpoints should distinguish "Kubernetes API is slow" from "process deadlocked." Never bundle every external dependency into liveness.

## 13. Observability and Diagnostics

Metrics should separate at least:

- request count to the Kubernetes API;
- connect latency;
- TLS latency;
- time to first byte;
- read timeout count;
- `401`, `403`, `404`, `429`, and `5xx` counts;
- watch reconnect count;
- cache age;
- retry count;
- requests waiting on the pool.

Logs should capture:

- operation: `get`, `list`, or `watch`;
- resource and namespace, without tokens;
- attempt count and total deadline;
- error category;
- cache fallback activation;
- `resourceVersion` if non-sensitive;
- reconnect timestamps.

Diagnostic table:

| Symptom | First Check |
| --- | --- |
| Startup timeout | Endpoint, CA, ServiceAccount, API availability, and deadline |
| Immediate 403 | Role, Binding, resource, verb, and namespace |
| Repeated watch drops | Proxy, API load, timeouts, `resourceVersion`, and reconnect |
| Surging retries | Backoff, jitter, duplicate clients, or thundering herd |
| Excessively stale cache | Watcher state, resync, and expiration policy |
| Business HTTP slows down alongside API | Shared pool or executor, integration blocking threads |
| Pod restarts during brief API blip | Liveness/readiness mapping and failure policy |

Never reach for higher timeouts as a first step for `403` or wrong CA errors. Never grant a ClusterRole to cure a connect timeout. Never restart an application just to fix a watch connection that already has reconnect logic.

## 14. Example Policies by Mode

### Mandatory Startup Config

- short yet sufficient connect timeout;
- finite overall startup deadline;
- retries with backoff;
- fail startup if valid config is unavailable;
- log root cause without leaking Secrets;
- limit concurrent Pod rollouts.

### Optional Runtime Discovery

- initialize from Service list or DNS fallback;
- cache with maximum age limit;
- reconnecting watcher;
- never serve overly stale instances indefinitely;
- readiness reflects actual serving capability rather than every API warning.

### Runtime Configuration Watcher

- retain existing values during brief API disruptions;
- validate incoming values before applying;
- emit cache age metrics;
- resync after reconnect;
- roll back or preserve old values if validation fails.

## 15. Implementation Checklist

- Identify which requests call the Kubernetes API.
- Separate connect timeout, read timeout, and overall deadline.
- Set a retry budget instead of infinite retries.
- Apply backoff and jitter.
- Separate watch connections from `get`/`list` requests.
- Use a single managed client instead of creating one per request.
- Define fallback behavior during API server outages.
- Decide the maximum allowed cache age.
- Do not wire liveness restarts to every dependency error.
- Separate Kubernetes API metrics from business API metrics.
- Diagnose `401` and `403` via identity/RBAC, not retries.
- Never log tokens or Secrets.
- Test behavior when many Pods roll out simultaneously.

Timeout values should be measured and tuned against a real cluster. Never test by shutting down the production API server; use a test environment or safe failure injection procedures.

## 16. Conclusion

Connect timeout bounds establishing a connection to the Kubernetes API. Read timeout bounds waiting for data once connected. Request deadlines bound the entire operation and retry budget. Watches need dedicated reconnect, resync, backoff, and cache-age tracking.

When the API server is unavailable, a Spring Cloud Kubernetes application needs explicit behavior: fail startup when config is mandatory, serve bounded cached discovery lists, retain existing config when a watcher disconnects, or shed traffic when safe serving is impossible. Never apply one timeout or one retry strategy to every call path.

Designing timeouts alongside RBAC, ServiceAccount, readiness, and observability allows applications to survive brief outages without triggering retry storms, restart loops, or serving stale data forever.
