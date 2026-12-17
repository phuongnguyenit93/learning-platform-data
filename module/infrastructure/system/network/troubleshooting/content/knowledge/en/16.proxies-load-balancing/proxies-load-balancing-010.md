# Monitoring Connection Draining When Adding, Removing, or Redeploying Backends

## 1. Context and Lesson Objectives

A system has three backends serving traffic through a load balancer. During a rolling deployment, old backend B1 receives a stop signal. B1 disappears from the endpoint list, yet seconds later users still receive `502 Bad Gateway` and an open gRPC stream drops with `UNAVAILABLE`. Seeing all new pods `Ready`, the engineer assumes the deployment went fine. The opposite failure also occurs: when adding B4 to the pool, requests hit B4 the instant it starts, causing a latency spike because caches and connection pools are still cold.

Both cases show that **backend lifecycle** is more than adding or removing an IP from a list. You must track **eligibility for new requests**, **established connections/streams**, **completion of in-flight requests**, **state propagation across proxies**, and **forced-close deadlines**. From the user's perspective, success means zero SLO violations throughout the change.

This lesson belongs to the **Proxies and Load Balancing** chapter of the **NETWORK_TROUBLESHOOTING** module. The consistent approach is establishing symptoms and scope; using DNS, IP, routing, TCP, TLS, HTTP/gRPC, metrics, and logs to isolate the hop; and avoiding raising timeouts, restarting proxies, or relaxing policies by guesswork.

After this lesson, you can:

1. Distinguish **backend deregistration/removal**, **readiness changes**, **stopping new requests**, **draining in-flight requests**, and **process termination**.
2. Diagram timelines for add, drain, remove, and rolling deployments; identify races across Kubernetes EndpointSlices, service proxies, ingress, load balancers, and apps.
3. Track exact figures for **new connections, active connections, idle keep-alives, in-flight requests, streams, retries, 5xx, TCP FIN/RST**, and elapsed drain time.
4. Explain differences among HTTP/1.1 keep-alive, HTTP/2 GOAWAY, gRPC streaming, WebSockets, and HTTP/3/QUIC during graceful shutdown.
5. Verify warm-up conditions when adding backends: readiness/health, TLS, connection pools, caches, and capacity before shifting real traffic.
6. Read states, metrics, and logs using Linux, Windows, and Kubernetes observation commands, matching exactly which backend served traffic at each moment.
7. Deliver an evidence-based conclusion noting observation limits and approved next actions.

> **Core principle:** "Backend receives no new requests" **differs** from "all old connections are closed", and both **differ** from "all business requests/streams completed". A rollout succeeds for user experience only when the client→proxy→backend path keeps serving within requirements.

IPs `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are documentation ranges; hostnames `api.example.com`, `backend.internal`, and resource names below are examples. Substitute authorized **observable** resources in practice. Never generate destructive traffic, kill pods, or delete backends merely for study without authorization.

## 2. What Connection Draining Is and Is Not

*Connection draining* (or *graceful deregistration*) is a process to wind down and end **traffic to a departing backend** while minimizing disruption to active work. Depending on product, `drain` may be a **pool state**, stopping new allocations, or the application's shutdown sequence.

In practice, separate the layers:

| Component | State Transition | What It Guarantees | What It Does **Not** Guarantee |
| --- | --- | --- | --- |
| Orchestrator | Pod/process enters termination, instance deregistered | Lifecycle change signaled | Every proxy has received and applied the new state |
| Discovery/health | Endpoint `ready=false`, health check fails, or pool marks draining | Backend can be excluded from new request selection | Already-open connection pools vanish immediately |
| Proxy/load balancer | Stops picking this backend for **new distribution** | New routing shifts elsewhere after propagation | Requests already dispatched upstream finished |
| TCP/QUIC connections | Kept, closed idle, or signaled to stop new streams | Can wind down open connection/stream counts | Business transactions committed durably |
| Application | Stops accepting new work, finishes jobs/streams, shuts down | Can complete in-flight work within deadline | Proxy/client timers won't time out earlier |
| Monitoring | Logs requests, errors, active/in-flight, resets/timeouts | Evidence of live behavior | Complete coverage if telemetry has scope gaps |

### 2.1. Four States to Track Separately

~~~text
RUNNING
  - Can accept new connections/requests
  - Can process existing requests/streams
      |
      v
NOT_READY / DRAINING
  - Excluded from new backend selection per policy
  - May retain old connections and finish in-flight work
      |
      v
QUIESCED
  - Zero remaining requests/streams to finish
  - Idle keep-alive/conntrack entries may linger briefly
      |
      v
STOPPED
  - Process or listener closed
  - Sockets may remain in kernel TCP closing states
~~~

This is a conceptual model to organize metrics, **not a universal state machine** across all proxies. Some products allow draining while `health=UP`; others mark `health=DOWN` or out-of-rotation. Verify **the exact config semantics and software version running** rather than guessing from state names.

### 2.2. "No New Connections" and "No New Requests" Differ

An HTTP/2 connection opened before draining can still launch new streams/requests afterward. An HTTP/1.1 keep-alive connection can likewise send another request on the same socket. Thus:

- `new TCP connections = 0` **does not** prove the backend receives no **new HTTP requests**.
- `active connections = 10` **does not** prove 10 requests are running: many connections may be idle.
- `in-flight requests = 0` **does not** prove it is safe to kill immediately if gRPC/WebSocket sessions or background jobs remain open.
- A proxy may stop picking an endpoint for new connections yet **reuse existing upstream keep-alive connections** to the draining endpoint depending on implementation/policy.

Identify the **drain unit**—connection, request, stream, or session; different components apply different rules.

## 3. Paths Crossing Multiple Load Balancers

A request in cloud/Kubernetes environments often traverses multiple tiers:

~~~text
Client / Mobile / API consumer
            |
            v
DNS + external LB (L4/L7)
            |     Has connection tracking, health checks, drain timeout
            v
Ingress / Gateway / Envoy / NGINX / HAProxy
            |     Has upstream pool, keep-alive, retries, HTTP/2 streams
            v
Kubernetes Service / CNI / service mesh (if used)
            |     Endpoints, policies, conntrack, sidecars
            +--------------------+--------------------+
            v                    v                    v
       Backend B1             Backend B2           Backend B3
       terminating            serving              serving
            |
     app listener, job queue, database, streaming
~~~

A `ready=false` change on B1 traverses a **state propagation chain**. Nothing guarantees every tier updates within the same millisecond:

1. B1's workload/health changes.
2. Orchestrator/discovery records new endpoint state.
3. Proxies/agents/controllers receive updates (with propagation lag).
4. Each component applies the update to its endpoint selector and connection pools.
5. B1 receives the shutdown signal and drains remaining requests.
6. After grace period or timeout, remaining connections/processes may be force-closed.

If step 5 finishes **before** step 4 completes, new requests still hit B1 after its listener closed: `connection refused`, `502`, or retry storms appear even with a valid deployment spec.

### 3.1. Two Paths to Measure Separately

| Path | What to Observe | Question |
| --- | --- | --- |
| **Client → proxy** | DNS/IP, TCP/TLS, HTTP status, latency, request ID | Can users reach the frontend cleanly? |
| **Proxy → backend** | Selected upstream, connect/TLS, request/stream counts, resets/retries, backend responses | Is the proxy still routing traffic to draining B1? |

If clients see `502`, that alone cannot prove the backend failed. The proxy may fail connecting to B1, fail upstream TLS, or see an invalid response. If clients see `504`, separate upstream connect timeout from response/header timeout. Decisive evidence is **proxy logs with upstream address/route/attempts** aligned to backend shutdown timestamps.

## 4. Safe Drain Timeline When Removing a Backend

An ideal sequence may look like:

~~~text
Time       Backend B1 State                     Proxy/Discovery

t0         RUNNING, serving                     B1 eligible
t1         Begin drain; stop new work           Signal B1 leaving pool
t2         Keep serving in-flight requests      Proxy stops selecting B1 for new requests
t3         In-flight=0, remaining streams=0     No new requests arrive at B1
t4         Close idle sockets cleanly           Connections wind down
t5         App shutdown complete                B1 removed/terminated
~~~

**Crucial point:** Exact ordering and timing of t1/t2 differ across systems. Kubernetes runs termination and endpoint updates asynchronously; never assume steps execute strictly sequentially as drawn. Engineer **a propagation delay window**, readiness/health signaling, graceful shutdown, and matching proxy/client deadlines. Timestamps t0–t5 **are not** universal production timeout recommendations.

### 4.1. Two Distinct Success Criteria

**New-traffic control criterion:** Once routing components finish updating, zero new requests select B1, or any exceptions have documented reasons (old connections, sticky sessions, proxy behavior by design).

**In-flight completion criterion:** Requests/streams already started on B1 complete properly or close per client contract—no abnormal spikes in resets/timeouts, 5xxs, aborted requests, duplicate transactions, or lost jobs.

Checking only that **the backend left the endpoint list** fails to prove the second criterion. Conversely, still seeing TCP `ESTABLISHED` on B1 does not prove draining failed if those are idle sockets awaiting timeout or permitted long-lived sessions.

### 4.2. Drain Deadlines Must Account for Multiple Layers

| Deadline | Controlled By | Consequence If Too Short |
| --- | --- | --- |
| Endpoint propagation | Controller, kube-proxy/CNI, ingress/LB | New requests reach a backend about to shut down |
| Deregistration/drain delay | External LB/proxy | Backend cut mid-request or held open too long |
| Application graceful shutdown | Process/framework | In-flight requests/streams killed or reset |
| Pod termination grace | Kubelet/runtime | Running process force-killed when grace expires |
| Proxy upstream request/stream timeout | Reverse proxy/gateway | Client gets 504/stream reset before backend finishes |
| Client deadline/timeout | Browser, SDK, RPC client | Client cancels while server still works |
| Job/session TTL | Business application | Work may need checkpointing for resume/handoff |

There is no "30 seconds is always enough" formula. Proper duration depends on **p95/p99 latency, gRPC/WebSocket durations, backend propagation, peak load, and product policy**. Unbounded streaming requests require explicit strategies so deployments do not stall indefinitely.

## 5. Monitoring When **Adding** a Backend: Warm-Up Is Not Draining

Adding B4 to the pool is the reverse case: determine **whether the backend is ready for load** and how the proxy ramps traffic onto it. Never call adding a new node "draining the new node"; instead track **starting → warming → ready → eligible → serving** per design.

### 5.1. Risks When a Backend First Appears

| Unready Factor | Impact on First Wave of Traffic | Measurement |
| --- | --- | --- |
| Server bound port yet dependencies unconnected | TCP health green, real requests return 503 | Business readiness, DB/cache/secret readiness, logs |
| Cold JIT/caches/connection pools | Sharp TTFB/p99 spike on B4 | Per-instance latency and pool warm-up |
| TLS certificate/trust invalid yet | Proxy→B4 handshake failure, 502 | SNI, chain, CA, mTLS identity, proxy logs |
| HTTP/2/gRPC lacks right ALPN/path | Unary/streams fail when routed to B4 | Protocol/authority/health RPC per instance |
| DNS/discovery not yet propagated | Proxy cannot find B4 or hits stale IP | Endpoint list, config revision, DNS/cache if applicable |
| Different resource sizing or connection limits | B4 overloads immediately at full share | CPU, FDs, queues, active/in-flight, throttling |
| Canary/weight/affinity skew | One user group fails while others succeed | Per-request selected backend, weights, version |

**Readiness ≠ full warm-up.** A simple `200` probe does not prove caches are warm or every feature/tenant is ready. If your proxy/LB supports *slow start*, *warmup weights*, or canary ramps, inspect the exact feature in your deployed version; do not assume every product ramps 0→100% safely on its own.

### 5.2. Backend Addition Timeline

~~~text
t0  B4 starts, ineligible → receives no traffic beyond readiness probes
t1  Initializes dependencies, TLS, workers, required caches/pools
t2  Readiness/health meets approved criteria
t3  Discovery/LB adds B4 to upstream pool
t4  Traffic ramps gradually or enters at policy weight
t5  Measure B4-specific 2xx/4xx/5xx, latency, saturation, resets, retries
t6  Increase load only while metrics and business behavior meet SLO
~~~

Traffic may arrive earlier or later due to propagation; measure **when real requests actually reach B4**, rather than equating Pod `Ready` time with LB routing time. For canary rollouts, record exact version, route rule, and weight/selector.

## 6. Planned Backend Removal vs Sudden Failure

| Case | Smooth Drain Possible? | Primary Risk |
| --- | --- | --- |
| Planned rolling deploy / version shift | Usually can warn ahead, drain, and stop gracefully | Propagation races, idle conns, streaming, mismatched timeouts |
| Controlled scale-down | Yes if orchestrator/proxy support and config align | Removing too much capacity, in-flight on shrinking nodes |
| Unhealthy instance replacement | Limited, depends whether app can still respond | Server already broken; keeping it causes 5xxs |
| Node crash / network partition | Usually no graceful signal from process | Relies solely on health checks, failover/retries, and timeouts |
| Force delete / `kill -9` / power loss | Cannot guarantee handler cleanup runs | TCP resets, lost streams/in-progress jobs |
| External LB maintenance | Depends on deregistration/drain support | One tier keeps routing after another removed it |

**You cannot "gracefully drain" a powered-off backend.** In sudden failures, distinguish LB failover, retry policies, idempotency, persisted state, and client recovery. Never use crash recovery behavior to judge whether planned rollout grace periods are misconfigured.

### 6.1. Capacity When Removing Nodes

If 4 backends each run at 60% safe capacity and you remove 1, load across the remaining 3 rises. With affinity or skewed workloads, actual load spikes unevenly. Before draining batches, check:

- Real replica counts and healthy/eligible backends **per pool/zone**.
- CPU, memory, connections, request rate, error rate, tail latency, and DB pools.
- PDB/rollout strategy, `maxUnavailable`/`maxSurge` in deployment specs.
- Per-tenant/session traffic and failover capacity.
- Rollback/canary triggers if latency or errors cross thresholds.

Never start with "restart all proxies/backends" to clear connections without checking capacity and blast radius.

## 7. HTTP/1.1: How Keep-Alive Complicates Draining

HTTP/1.1 normally permits **multiple sequential requests on one keep-alive TCP connection**. After B1 leaves selection for new flows, a proxy may still hold idle upstream connections to B1 in its pool; subsequent requests might reuse that socket **depending on policy**.

~~~text
P ─── TCP established ───► B1
      GET /a → 200
      idle keep-alive

      [B1 starts draining]

      GET /b → ?    (routed onto the old socket or not?)
                    depends on proxy and server policies
~~~

Graceful strategies may include:

- Proxy **stops picking** B1 for new requests, even on existing upstream connections.
- App B1 finishes in-flight requests and rejects/closes idle connections **cleanly**.
- Over HTTP/1.1, the server can send `Connection: close` on responses to signal no further reuse after that response finishes.
- When closing TCP connections, close cleanly per protocol instead of hard-killing mid-request/response.

**`ESTABLISHED` connections alone do not show active requests.** Check *active requests* and *idle upstream connections* metrics; TCP socket states do not distinguish HTTP messages.

### 7.1. FIN and RST Carry Different Meanings

| TCP Observation | Suggests | What Cannot Be Immediately Concluded |
| --- | --- | --- |
| FIN in normal close sequence | One side signaled no more outbound data on the connection | Every HTTP request succeeded functionally |
| RST while a request was active | Connection aborted or reset by stack/proxy | Which side triggered the error without RST origin |
| Many `TIME-WAIT` | Closed TCP connections in normal kernel lifecycle | Accept backlog saturation or failure |
| Persistent `CLOSE-WAIT` | Peer sent FIN yet local process hasn't closed socket | Definitely LB drain; app may be leaking sockets |
| `ESTABLISHED` declining steadily | Connections leaving backend | In-flight requests dropping at identical rate |

If a client reads an incomplete response and hits RST, it may report `ECONNRESET`, `EPIPE`, `502`, or HTTP parser errors depending on where reset occurred. Two-sided packet captures and upstream logs establish exact conditions.

## 8. HTTP/2 and gRPC: One Connection Carries Multiple Streams

HTTP/2 multiplexes many streams onto one TCP connection. That is why checking only **new TCP connects = 0** is especially misleading for draining. After deciding to stop serving new streams, HTTP/2 endpoints/proxies need proper protocol signaling.

### 8.1. GOAWAY and Graceful Draining

HTTP/2 uses `GOAWAY` frames to tell peers it will accept no new streams above a specified stream ID, while already-accepted streams can finish. Clients route new requests/streams onto fresh connections per protocol behavior and retry policy.

~~~text
Client  ───── HTTP/2 connection ─────────► Proxy or backend
         Stream #1: RPC A running
         Stream #3: RPC B running
                     |
         [Drain begins]
                     |
         ◄──────── GOAWAY ───────────────────
            Do not start new streams beyond allowed limit
         Streams #1/#3 finish if policy and deadlines allow
                     |
         Complete streams, then close connection
~~~

This is a conceptual model; exact `last_stream_id`, GOAWAY timing, wait durations, and allowed in-flight streams depend on protocol and implementation. **GOAWAY does not mean all streams finished**, nor does it guarantee clients won't retry a side-effecting RPC.

### 8.2. gRPC Unary and Streaming Cannot Share the Same Grace Period

| RPC Type | Graceful Condition | Drain Risk |
| --- | --- | --- |
| Short unary | Finish request and return proper `grpc-status` | Retries cause duplicates if method is non-idempotent |
| Server streaming | Complete stream per protocol or support resume | Stream reset mid-payload |
| Client streaming | Receive all messages and send final status | Sender transmitted messages yet lost app ACK |
| Bidirectional streaming | Coordinate both sides or hand off with resume | No natural end; drain outlasts deadline |
| Long polling/subscription | Reconnect cleanly preserving cursor | Event gaps or duplicates on backend switch |

A gRPC stream failing during backend drain can report `UNAVAILABLE`, `CANCELLED`, or `DEADLINE_EXCEEDED` depending on timing and location. Never automatically blame drain for every code: correlate request ID, selected backend, GOAWAY/`RST_STREAM`, and shutdown timeline.

**Never retry all RPCs by default.** For mutating requests, client/server need idempotency keys, deduplication, or semantic retry design. A proxy auto-retrying after a lost response can execute operations twice if the backend already committed.

### 8.3. Idle HTTP/2 Connections and Long-Lived Sessions

An open HTTP/2 connection with zero active streams can be normal. To shut down a backend, the app/proxy stops new streams, waits for active streams, and closes the connection within bounds. Leaving unbounded streams open indefinitely stalls rollouts or forces abrupt kills when grace expires. Applications need **bounded session lifetimes and reconnect/resume policies** matching business needs.

## 9. WebSocket, SSE, and HTTP/3/QUIC

### 9.1. WebSockets Are Long-Lived Connections

WebSockets typically start with an HTTP upgrade or protocol bootstrap, then maintain a persistent bidirectional channel. Draining cannot be judged by short GET 200 rates. Track:

- Open WebSocket sessions per backend and session age.
- Close reasons, close codes if any, client reconnect rates, and missing/duplicate events.
- Whether endpoints send controlled reconnect/migration notices per app contract.
- Where session state/subscriptions/cursors live; can new backends resume seamlessly?

A common pattern notifies clients to reconnect through the frontend, waits a grace interval, and closes cleanly per protocol. **You cannot keep every WebSocket alive forever** across process restarts.

### 9.2. Server-Sent Events (SSE) and Long Polling

SSE is a long-lived HTTP response usually relying on client reconnects. If the service emits event IDs/cursors, clients resume with minimal gaps; without resume mechanics, draining drops events even though the initial HTTP request succeeded. Measure **active SSE streams**, reconnect rates, duplicates/gaps, and event delivery latency—not socket counts alone.

### 9.3. HTTP/3/QUIC over UDP

HTTP/3 uses QUIC/UDP rather than HTTP/2/TCP. QUIC has **connection IDs**, connection-close frames, and HTTP/3 graceful shutdown signals such as `GOAWAY`. A QUIC connection can survive 5-tuple changes via connection migration per protocol/endpoint support; that **does not mean** every load balancer preserves backend mapping across path changes.

When draining QUIC backends:

- Monitor **connection IDs/active streams and paths** via authorized telemetry, not just `ss -tan`.
- Separate frontend UDP 443 from QUIC backend flows; a proxy may terminate QUIC and speak HTTP/2 upstream.
- Check LB affinity/routing by connection ID and actual policy.
- Read `GOAWAY`/`CONNECTION_CLOSE`/HTTP/3 status and reconnect behavior in telemetry; encrypted QUIC pcaps do not self-explain every stream.
- Never treat `nc -vz host 443` (TCP) success as an HTTP/3 check.

## 10. Kubernetes: Readiness, EndpointSlices, and Shutdown Timelines

In Kubernetes, deleting or replacing pods triggers **multiple concurrent events**, a common source of drain bugs.

### 10.1. Readiness Is Not Liveness

| Mechanism | Purpose | Caveat |
| --- | --- | --- |
| `readinessProbe` | Signals whether pod is suitable for normal Service traffic | `Ready=false` pulls pod from new endpoints **after propagation**, without finishing old requests |
| `livenessProbe` | Detects stuck processes needing restart | Using liveness to "drain" triggers restarts and cuts in-flight work |
| `startupProbe` | Gives slow-starting apps time before other probes apply per config | Does not replace readiness checks on business dependencies |
| `preStop` lifecycle hook | Runs work before main stop signal per kubelet lifecycle | Runs **inside** the termination grace budget; count hook duration |
| `terminationGracePeriodSeconds` | Window for graceful pod stop before forced kill | Does not guarantee requests finish if the deadline is too short |
| EndpointSlice conditions | Exposes `ready`/`serving`/`terminating` endpoint states | Must understand version-specific semantics, edge cases, and service proxies |
| Rollout strategy | Paces Deployment replica additions/removals | `maxSurge`/`maxUnavailable` governs capacity, not flow draining |

### 10.2. EndpointSlice: Three Conditions Are Not One

In modern Kubernetes, EndpointSlices carry related conditions:

- `ready`: endpoint is ready for normal selection; terminating endpoints typically set `ready=false` for compatibility (accounting for exceptions/Service settings like `publishNotReadyAddresses`).
- `terminating`: endpoint is terminating; lets consumers distinguish **departing** endpoints from ordinary unready ones.
- `serving`: indicates serving capability, which can remain true while terminating so consumers know the endpoint can handle existing connections during drain.

**Do not infer** from `ready=false` that sockets closed or all sessions ended. Conversely, `serving=true, terminating=true` is not a command for every LB to keep sending new requests there. Check how your exact service proxy/ingress/LB consumes EndpointSlice conditions.

### 10.3. Simplified Kubernetes Termination Flow

~~~text
Kubernetes API: pod begins terminating, deletionTimestamp set
            |
            +-- EndpointSlice/controllers propagate state
            |   (asynchronous with kubelet's shutdown sequence)
            |
            +-- Kubelet runs preStop hook if configured
            |   while pod terminates under normal lifecycle
            |
            +-- After preStop, kubelet sends stop signal to container
            |   (typically SIGTERM; configurable otherwise)
            |
            +-- App runs graceful shutdown
            |   stops accepting new work, finishes in-flight, closes sockets
            |
            +-- Termination grace budget expires: may be force-killed
~~~

**There is no strict ordering guarantee across all branches above.** EndpointSlice updates, proxy consumption, and `preStop` completion can interleave. That is why architectures design a *drain delay* or readiness transition before stopping listeners while monitoring propagation events. A `preStop` `sleep` can help in one architecture yet **is not a universal formula for every cluster**; blind sleeps consume remaining grace budget.

**Note:** `terminationGracePeriodSeconds` typically starts when pod termination begins, covering both `preStop` and subsequent shutdown. If `preStop` uses nearly all the grace budget, the app may lack time to finish requests/streams. Never add the two durations as if they were independent.

### 10.4. Read-Only Observation Commands in Cluster

~~~bash
# Namespaces/services/pods are illustrative; substitute real targets.
# Pod IP, node, readiness, and overall state
kubectl get pods -n demo -o wide

# Read-only strategy and grace settings on assigned deployment
kubectl get deployment -n demo api \
  -o jsonpath='{.spec.replicas}{"\n"}{.spec.strategy.type}{"\n"}{.spec.strategy.rollingUpdate}{"\n"}'

# Pod phase, termination start time, and grace period
kubectl get pod -n demo api-abc123 \
  -o jsonpath='{.metadata.deletionTimestamp}{"\n"}{.spec.terminationGracePeriodSeconds}{"\n"}{.status.phase}{"\n"}'

# Service endpoints (including conditions if output)
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=api

# Inspect exact EndpointSlice metadata and conditions when needed:
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=api -o yaml

# Read Service state and workload labels/policies
kubectl get svc -n demo api
kubectl get networkpolicy -n demo
kubectl get pod -n demo --show-labels
~~~

Extract only needed fields; YAML outputs may contain IPs, topology, metadata, and internal configuration. Never dump full resources/secrets into public tickets. `kubectl get endpointslice` captures only an API snapshot at query time; spotting races requires multiple timestamps and controller/ingress logs showing when each consumer got updates.

### 10.5. Logs During Rollouts and Draining

~~~bash
# Read logs over a short window without modifying workloads
kubectl logs -n demo api-abc123 -c app --since=15m

# If container restarted and prior logs remain available
kubectl logs -n demo api-abc123 -c app --previous --since=15m

# Rollout status (read-only; reflects deployment progress)
kubectl rollout status deployment/api -n demo --timeout=10s
~~~

`--previous` is not always available: old containers/pods may be garbage-collected, and logging agents have retention limits. Use centralized logging if available. `rollout status` reports Deployment rollout state per Kubernetes, **not** that existing gRPC streams/WebSockets survived unscathed or business errors are zero.

### 10.6. Deployment Strategy, PDBs, and Forced Termination

- `maxUnavailable` caps unavailable pods during rolling updates; `maxSurge` permits temporary extra pods. Cross-check replica counts and capacity headroom.
- **PodDisruptionBudget (PDB)** guards certain *voluntary evictions* via the eviction API, yet **does not** block all pod deletions/rolling updates identically and does not replace drain logic.
- Node crashes, force deletes, OOM kills, urgent evictions, or expired grace periods prevent applications from completing planned shutdowns.
- Apps running non-HTTP workers/batch jobs need their own mechanisms to pause intake, finish or hand off leases, and recover idempotently.

## 11. Proxy/LB: Pool Draining Does Not Equal Stopping the App

### 11.1. Reverse Proxies and Upstream State

NGINX, HAProxy, Envoy, managed LBs, and service meshes provide **different mechanisms** for health, removal, draining, connection reuse, and retries. Consult docs/metrics for your exact deployed version rather than assuming one generic "drain" command fits all.

| Place | What to Verify | Risk If Ignored |
| --- | --- | --- |
| External managed LB | Deregistration delay, connection tracking, graceful termination behavior | LB keeps forwarding requests to departing backend |
| NGINX/Ingress | Upstream selection, worker reload/drain, keep-alive pools, controller propagation | Old worker/config revision still retains departing backend |
| HAProxy | Backend server `UP`/`DRAIN`/`MAINT` per mode/config, active sessions, queues | `DRAIN` blocks only certain selections, does not auto-kill all sessions |
| Envoy/service mesh | EDS/cluster endpoint updates, draining listeners/connections, GOAWAY, upstream pools | Cluster updates lag reaching sidecars or old connections remain in use |
| Kubernetes service proxy/CNI | Endpoint updates/conntrack, readiness, flow policies | Deleted endpoint still receives existing flows via prior mappings |
| Backend application | Stops accepting new work, finishes in-flight, closes sockets | Proxy drained it yet process got killed before finishing |

**Never equate `health=DOWN` with `draining gracefully`.** A backend can be removed from new routing while still finishing old requests; a dead backend is `health=DOWN` with zero ability to finish anything.

### 11.2. Connection Tracking and Session Affinity

At L4, packets belonging to an existing TCP flow must keep reaching the same backend; mid-stream shifting to another backend **does not carry TCP/TLS/HTTP state**. At L7, proxies open fresh connections to other backends for new requests, yet cannot migrate an active request/stream mid-flight without explicit resume support.

Thus after removing B1:

- **New selections** avoid B1, yet old flows remain mapped to B1 via conntrack/affinity.
- Sticky cookies/consistent hashes may map a user group to B1; verify policy when endpoints drain.
- If B1 vanishes before flows complete, clients see resets/timeouts.
- Balancing new traffic is one problem; **preserving existing connection/transaction state** is another.

Never flush conntrack across nodes or disable session affinity in production just to "clean connections". Those actions sever unrelated active sessions beyond lesson scope.

### 11.3. Retries Cannot Replace Clean Draining

Proxies can retry requests when upstream B1 resets. For properly designed GET/idempotent operations, retries can mask faults. However:

- Retries increase load right when capacity shrinks.
- A backend may **have finished the operation** while the response got lost; retrying POST risks duplicate processing.
- For gRPC streams, retries do not automatically recover lost messages/ACKs/cursors.
- Post-retry success does not mean draining didn't drop the initial attempt.

Track both **final client responses** and **upstream attempts/retries**. Never configure infinite retries just to polish 5xx graphs.

## 12. Key Metrics for Monitoring Draining

A solid dashboard correlates *the exact same time window* across **frontend, proxy, and each backend**.

| Metric | Unit/Scope | Healthy Sign While B1 Drains | Warning Sign |
| --- | --- | --- | --- |
| B1 eligibility/weight | state/weight | Exits new selection set per config | Remains eligible after process stops |
| New upstream requests to B1 | req/s per backend | Drops to 0 post-propagation (accounting for reuse exceptions) | Keeps climbing abnormally post-drain |
| New TCP connects to B1 | conn/s per backend | Drops per policy | 0 alone does not prove new HTTP/2 streams = 0 |
| In-flight requests on B1 | active count | Winds down smoothly to 0 | Climbs again or stalls past deadline |
| Active TCP connections on B1 | connection count | May drop slower than requests | Idle sockets remain; not automatically a fault |
| Active HTTP/2/gRPC streams | stream count | Declines, or closes/resumes per contract | Premature stream resets / mistimed GOAWAY |
| WebSocket/SSE sessions | session count | Migrated/closed cleanly | Reconnect storms, gaps, duplicates |
| Proxy upstream connect errors | errors/s | Near baseline | Spike in `connection refused` to B1 |
| Resets, 502/503/504, RPC errors | errors/s per route/backend | Stays within SLO | Correlates tightly with pod shutdown |
| Retry attempts and successes | attempts/request | Brief bump if transient; must explain why | Retries mask faults or overload B2/B3 |
| Backend p95/p99 latency | ms per version/backend | Stable on B2/B3 | Reduced capacity triggers queuing and tail spikes |
| Termination/drain duration | s per instance | Within budget, enough for in-flight | Pod force-killed or hangs indefinitely |

### 12.1. Distinguishing Gauges, Counters, and Events

- `active_connections`, `in_flight_requests`, and `queue_depth` are usually **gauges**: instantaneous snapshots, not cumulative totals.
- `requests_total`, `resets_total`, `retries_total`, and `http_5xx_total` are usually **counters**: compare deltas or rates between timestamps within the same scope.
- Events `SIGTERM received`, `readiness false`, `drain begun`, `GOAWAY sent`, `listener closed`, `process exit` require timezone-aware timestamps.

Never add proxy `HTTP 502`s to backend `connection reset`s and call that total lost requests: a single request can trigger multiple events/retries/counters. Standardize **transaction unit** and reference frame.

### 12.2. Formulas to Verify Direction of Change

~~~text
Over measurement window T seconds, for monotonic counters:

new_request_rate_B1 = Δrequests_to_B1 / T
error_rate_proxy    = Δproxy_5xx / T
retry_rate          = Δupstream_retry_attempts / T

5xx error ratio = Δ5xx_responses / Δall_responses
  (only within same route, same request set, same window)

drain_elapsed = t_last_inflight_finished - t_drain_marked
  (must establish exact t_drain_marked milestone)
~~~

**Hypothetical example:** Before draining, B1 handles 100 req/s; once proxy routing updates, B1 gets 0 new req/s while holding 20 in-flight requests and 5 WebSocket sessions. The 20 requests finish within 3 seconds, whereas WebSockets could stay open for hours. If policy terminates after 20 seconds without reconnect/resume, the WebSockets drop even while short HTTP requests show zero errors.

When backends restart, process counters reset. Never compute negative deltas or skewed rates; distinguish pre/post-rollout instance identities (pod UID, PID start time, process version) and account for resets.

## 13. Linux Commands for Observing TCP and Processes

These commands are **read-only**. Run in the exact authorized namespace/host, substituting real IPs/ports and keeping scope narrow.

~~~bash
# Find TCP listener and PID for port 8443
ss -H -lntp 'sport = :8443'

# Track TCP connections on local port 8443
ss -tanp 'sport = :8443'

# Established connections in the running namespace
ss -tan state established

# Machine TCP state summary
ss -s

# Interface addresses and routes to proxy or backend
ip -br addr
ip -4 route
ip -4 route get 198.51.100.20

# With a verified app PID, check netns and process limits
APP_PID=4242
readlink /proc/$APP_PID/ns/net
cat /proc/$APP_PID/limits
~~~

**Proper interpretation:**

- `LISTEN` shows the server has a listening socket at that address/port **in the measured namespace**; it does not prove the LB still selects it.
- `ESTABLISHED` on the server does not show whether a request is active or idle keep-alive, nor whether HTTP/2 streams finished.
- Persistent elevated `CLOSE-WAIT` can suggest the process has not closed sockets after peer FIN; verify with logs/runtime.
- `TIME-WAIT` is a normal part of the TCP lifecycle, not automatically proof of broken draining.
- `ss -p` may omit PIDs due to permissions/namespaces; missing PID does not mean the socket has no owner.

On container hosts, `ss` in the host network namespace **does not fully show** sockets inside app pod/container namespaces. When needed, inspect inside the container or via `nsenter` only after verifying exact PID/namespace; `nsenter -n` does not automatically switch mount or PID contexts.

### 13.1. Windows: Sockets and Processes

~~~powershell
# Listeners and connections by port, if running on a real Windows host
Get-NetTCPConnection -State Listen -LocalPort 8443
Get-NetTCPConnection -State Established |
    Where-Object { $_.LocalPort -eq 8443 } |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

# PID verified from OwningProcess
Get-Process -Id 4242

# Address/route state on host
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
~~~

In Windows containers or VMs, socket context may differ from the host. Never map Linux counters like `TcpExtListenOverflows` or `ss` semantics directly onto Windows. For IIS/`HTTP.sys` or Windows load balancers, use corresponding performance counters/ETW and platform HTTP logs.

### 13.2. Packet Capture to Verify Connection Closure

~~~bash
# Observe only the authorized proxy→backend hop.
# Replace eth0, backend IP, and port before running.
sudo tcpdump -ni eth0 -tttt -s 128 -c 120 \
  'host 203.0.113.20 and tcp port 8443'
~~~

Captures show new SYNs, FINs, RSTs, and retransmissions. Yet **an RST alone does not prove who caused the error** when NAT, firewalls, or proxies sit in between. Cross-check both ends and application logs. Over HTTP/2 on TLS, TCP packets hide `GOAWAY` or `grpc-status` inside ciphertext; use endpoint logs or authorized telemetry.

## 14. Reading Proxy, Ingress, and Backend Logs During Draining

### 14.1. NGINX/Ingress: Upstream Addresses and Per-Attempt Outcomes

Useful proxy log fields (when pre-configured and authorized to read):

| NGINX Field | Helps Answer |
| --- | --- |
| `$upstream_addr` | Which backend IP:port did this request try? |
| `$upstream_status` | Which backend returned HTTP status, or did proxy fail before response? |
| `$upstream_connect_time` | How long did proxy spend connecting upstream? |
| `$upstream_header_time` | Was waiting for backend headers slow? |
| `$upstream_response_time` | Upstream response duration per attempt |
| `$request_time` | Total request duration inside NGINX |
| `$status` | Which HTTP status did proxy return to client? |
| Request ID / connection ID | Correlates across layers; reveals retries and connection reuse |

`$upstream_addr` and timing/status fields can contain **multiple entries** when proxies retry. Record attempt counts and every backend address; **never collapse a final 200** into "zero earlier errors". During config reloads or worker shutdowns, older worker processes can retain connections per version/config semantics; check logs for active worker/config revision.

Never run full config dumps exposing secrets/credentials or edit production access log formats without authorization. Read existing logging/tracing, extract only needed fields, and redact cookies/tokens.

### 14.2. HAProxy and Envoy: Observing Real State

For HAProxy, inspect backend/server states, active sessions, current queues, connection errors, response errors, retries, backend health, and drain/maintenance policies. For Envoy or service meshes, inspect cluster membership, endpoint health, active upstream/downstream connections, pending requests, connection destroy reasons, GOAWAY/drain metrics, and xDS/EDS update timestamps.

Proxy admin/stats endpoints are **sensitive management surfaces**. Access them only through organization-approved paths; never expose admin sockets/ports publicly. **Never issue commands mutating drain state** when tasked only with observation. Reading metrics differs from executing `drain_listeners`, `disable server`, or deleting endpoints.

### 14.3. Milestones Application Logs Should Record

~~~text
2026-12-08T03:40:00Z B1 lifecycle=RUNNING version=v1
2026-12-08T03:45:00Z B1 lifecycle=DRAINING reason=rollout
2026-12-08T03:45:02Z B1 readiness=false
2026-12-08T03:45:05Z B1 new_requests_per_sec=0 (observed)
2026-12-08T03:45:05Z B1 in_flight=14 streams=2
2026-12-08T03:45:12Z B1 in_flight=0 streams=2
2026-12-08T03:45:20Z B1 stream_close/reconnect_requested=2
2026-12-08T03:45:21Z B1 open_sessions=0 listener_closed=true
2026-12-08T03:45:22Z B1 exit=graceful
~~~

This is a **simulated log sequence**; real apps may not emit all metrics. Seeing only "SIGTERM received" and "process exit" does not prove in-flight requests finished. Prioritize adding **active/in-flight/per-backend** metrics, drain-start time, last new request time, cancelled stream counts, and termination reasons in app telemetry.

## 15. Control Timelines: Healthy Rollout vs Failing Rollout

### 15.1. Good Example (Hypothetical Numbers)

| Timestamp | B1 / Orchestrator | Proxy | Users |
| --- | --- | --- | --- |
| 10:00:00 | B1 running, 20 in-flight | 100 req/s to B1 | Errors at baseline |
| 10:00:01 | B1 marks draining | Endpoint update begins propagating | No notable change |
| 10:00:04 | B1 still serves old requests | B1 exits new routing eligibility | 5xx does not rise |
| 10:00:08 | In-flight down to 2 | New requests to B1 = 0 | Latency stable |
| 10:00:11 | In-flight = 0 | B2/B3 absorb new traffic within SLO | Zero resets |
| 10:00:15 | B1 closes idle connections, exits | Connection count drops to 0 afterward | Zero impact |

**Bounded conclusion:** Data from both tiers matches a clean drain for short requests in this window. If long-lived WebSocket/gRPC streams existed unaccounted for, this is **insufficient** to conclude all sessions were preserved.

### 15.2. Failing Example (Hypothetical Numbers)

| Timestamp | B1 / Orchestrator | Proxy | Users |
| --- | --- | --- | --- |
| 11:00:00 | B1 running | Proxy still keeps B1 in upstream set | Normal |
| 11:00:01 | B1 receives SIGTERM, closes listener immediately | Endpoint update hasn't reached P2 | Unclear |
| 11:00:02 | B1 TCP listener already closed | P2 still picks B1 for 12 new requests | 502s spike |
| 11:00:03 | B1 aborts 7 in-flight requests | P2 logs "upstream reset/refused" | gRPC `UNAVAILABLE` spikes |
| 11:00:05 | Pod vanishes | P2 finally gets update | Error rate returns to baseline |

**Assessment:** Strong suspect is **backend shutting down its listener before proxy P2 stopped picking it**, compounded by undrained in-flight work. Verify PID/termination reason, endpoint state over time, P2 config update timestamp, and backend request logs. Raising `terminationGracePeriodSeconds` alone may not help if the app still closes instantly on `SIGTERM`; design **stop taking new work, wait for propagation, and finish old requests** together.

### 15.3. Windowed Error-Rate Calculation

Suppose during 60s before rollout the proxy returned 30,000 responses with 15 5xx errors; during 60s of draining it returned 30,500 responses with 320 5xx errors:

~~~text
Baseline 5xx ratio = 15 / 30,000 = 0.05%
Drain 5xx ratio    = 320 / 30,500 ≈ 1.05%

Increase of roughly 1 percentage point during the drain window.
~~~

This is **time correlation**, insufficient alone to prove drain caused every error. Group by **route, source, selected backend, status subtype, `grpc-status`, and retry attempts**. Compare over matching windows and response definitions; never count retried attempts as separate client requests.

## 16. Evidence-Based Drain Diagnostic Workflow

~~~text
Backend add/remove/rollout triggers errors or latency spikes
                          |
                          v
          Pin down operation, time window, affected routes
                          |
                          v
          Which backend is adding/draining/terminating?
                          |
                          v
          When did endpoint/health change in discovery?
                          |
                          v
          When did each proxy update its pool?
               | Unclear → controller/proxy logs, config revision
               | Clear
               v
          Did new requests/streams hit old B after that mark?
               | Yes → reuse, affinity, delayed config, LB path
               | No
               v
          Did old B still have in-flight/streams/work to finish?
               | Yes → grace, GOAWAY, reconnect/resume, job handoff
               | No
               v
          Did connections close per protocol or reset/force-kill?
               | Reset/kill → SIGTERM handler, deadline, TCP trace
               | Graceful
               v
          Did error rate/latency/retries climb on remaining pool?
               | Yes → capacity, warm-up, pool/health/timeouts
               | No → cross-check SLO and real client data
~~~

### Eight Operational Steps

1. **Record the change event:** add, remove, scale down, rolling deploy, manual drain, or node crash? Start/end times, backend IDs, operation owner?
2. **Scope the symptoms:** which routes/tenants/clients failed, HTTP/gRPC/WebSocket or QUIC, before or after shutdown mark? Record request IDs, responses/resets/deadlines, and baseline.
3. **Confirm topology:** client→external LB→ingress/mesh→Service→backend, TLS termination points, L4/L7 hops, and every endpoint-selection tier.
4. **Read per-layer state:** Deployment/pod Ready and deletion timestamps, EndpointSlice conditions, proxy upstream eligibility/health/weights, and config revision timestamps.
5. **Measure new and remaining traffic:** requests/s, TCP connects/s, HTTP/2 streams, in-flight requests, long-lived sessions, and pending queues **per backend**.
6. **Check deadlines and close behavior:** app SIGTERM/`preStop`/grace, LB deregistration delay, proxy idle/request timeouts, FIN/RST/GOAWAY, and kill reasons.
7. **Inspect load after node removal:** new backend warm-up/health, remaining pool capacity, p95/p99 latency, 5xx, retries, and rate limits. An "Available" rollout can still breach SLOs.
8. **Propose discriminating tests and hand off:** present a timestamped causal chain; adjust **one** factor in an approved lab/canary (e.g., grace, readiness propagation delay, or app shutdown handler) and re-measure under matching traffic.

## 17. Practice Scenarios with Solutions

### Scenario A — Pod Exits Immediately on SIGTERM While Ingress Still Picks It

**Hypothetical context:** Three-replica Deployment. During rollout, B1 gets `SIGTERM` and closes its listener in 100 ms. Controller updates EndpointSlice fast, yet one ingress replica takes several extra seconds to stop picking B1.

**Evidence:** Ingress P2 logs `upstream_address=B1` for 3 seconds after `SIGTERM`; B1 logs `listener_closed` immediately; clients see a `502/connect refused` spike in that window.

**Assessment:** Priority issue is a **race between backend shutdown and routing propagation**, not client DNS. Verify timestamps across B1/P2/controller and design two-phase draining: drop eligibility ahead of/with a protective delay while keeping the listener serving already-dispatched requests, then shut down safely. Never treat "add `sleep 5`" as a universal answer without measuring propagation and grace budgets.

### Scenario B — Readiness False Yet Old HTTP/2 Connection Keeps Spawning Streams

**Hypothetical context:** B1 is marked draining in the proxy pool. New TCP connections to B1 drop to 0, yet B1 keeps receiving many new unary gRPC RPCs afterward.

**Evidence:** Proxy holds an older upstream HTTP/2 connection to B1; `new_connection_rate=0` while `new_stream_rate_B1` stays positive, and B1 access logs show incoming RPCs.

**Assessment:** Draining **stopped new connections yet failed to stop new streams on existing connections** per active policy. Inspect pool drain/reuse mechanics, GOAWAY, `last_stream_id`, and client/proxy behavior; never check only TCP SYNs to confirm success.

### Scenario C — Bidirectional gRPC Stream Outlives Grace Period

**Hypothetical context:** B1 holds 30-minute data-sync streams; pod termination grace is 45 seconds. Rollouts cause `UNAVAILABLE` for a subset of clients right around second 45.

**Evidence:** App reports short HTTP in-flight requests dropping to 0 while 7 bidi streams remain active; kubelet force-kills at grace expiry and clients log stream resets.

**Assessment:** Grace sized for short requests **cannot cover long-lived streams**. Design reconnect/resume, cursor/transaction checkpointing, and proper drain/GOAWAY signaling; infinite grace is not sustainable. For mutating RPCs, guard against duplicate processing on reconnect.

### Scenario D — New Backend Ready Yet Triggers p99 Latency Spike

**Hypothetical context:** When adding B4, HTTP readiness returns 200 immediately, yet initial requests run slow due to cold caches, JIT, and DB connections. LB sends full-share traffic to B4 as soon as health goes UP.

**Evidence:** B4 p99 exceeds B1–B3, B4 CPU/DB pool pending climbs; routes and TLS are fine, 5xx is low, yet latency SLO is violated.

**Assessment:** Issue lies in **warm-up/capacity readiness and traffic ramp**, not draining old backends. Define real readiness dependencies and LB slow-start/canary mechanics if supported; monitor B4 individually before raising weight. Never flood production with synthetic load tests.

### Scenario E — External LB Still Holds Connections After Deregistration

**Hypothetical context:** B1 left the external LB's new-selection pool, yet `ss` still shows dozens of open TCP connections from the LB with a few active long sessions.

**Evidence:** New sessions to B1 equal 0, active sessions decline gradually; legitimate pre-deregistration traffic traverses existing connections; at deadline LB/app closes cleanly.

**Assessment:** **No evidence draining failed** merely because `ESTABLISHED` sockets remain. Compare active requests/streams, idle sockets, LB deregistration delay, and close codes. If deadlines cut long sessions abruptly, address reconnect/grace design separately.

### Scenario F — One Proxy Replica Keeps Stale Routes After Pod Disappears

**Hypothetical context:** B1 leaves EndpointSlice; P1 updates its pool while P2 stays on old config for 10 seconds due to control-plane sync lag.

**Evidence:** Request errors cluster on clients landing on P2; P2 logs keep picking B1 while P1 picks B2/B3; P2's config revision/EDS timestamp lags.

**Assessment:** Isolated to **propagation/config synchronization on one proxy instance**, not all backends or DNS. Check controller→P2 event delivery, xDS/endpoint watch health, and controlled reconciliation rather than reloading every proxy simultaneously while P1 works cleanly.

### Scenario G — Retries Mask Drain Failure Yet Create Duplicate Transactions

**Hypothetical context:** Client POST creates an order; B1 commits yet connection resets before the response reaches the proxy. Proxy retries to B2, creating a second order, and returns 200.

**Evidence:** Final HTTP status 200, yet `upstream_attempts=2`, business logs show two transaction IDs for one logical operation, and B1 committed the first attempt.

**Assessment:** **Unsafe retries** on a non-idempotent operation broke correctness despite clean 5xx charts. Inspect retry policy, response timing, and idempotency keys/deduplication per design rather than just raising drain delay. Test only in environments creating no real financial transactions.

### Scenario H — Scale-Down Overloads Remaining Backends

**Hypothetical context:** Pool runs under heavy load. B1 drains cleanly and new requests shift to B2/B3, yet the two remaining backends spike latency and return 503 as connection pools saturate.

**Evidence:** Zero upstream requests to B1 post-propagation; B2/B3 request rates jump, pool pending/CPU climb, p99 degrades, and errors come from the surviving backends rather than B1.

**Assessment:** Core fault is **insufficient capacity during backend removal**, not B1 exiting too soon. Re-evaluate replica headroom, rolling strategy, autoscaling, and concurrency caps; textbook draining still causes outages without enough capacity.

### Scenario I — Normal TCP FIN Yet Business Stream Loses Data

**Hypothetical context:** WebSocket clients receive clean close handshakes when B1 drains; zero TCP RSTs and zero HTTP 5xx spikes. Yet clients report missing real-time events after reconnecting.

**Evidence:** App sends no last event ID/cursor; the new backend lacks the prior offset, and consumer metrics show gaps.

**Assessment:** **Graceful transport shutdown does not equal lossless business session handoff.** Add resume/replay/ack mechanics and measure event-level continuity. Looking only at FIN vs RST misses real user impact.

## 18. Common Diagnostic Errors

1. **Seeing pod `Terminating` and assuming it stopped receiving traffic.** Proxies may not have received endpoint updates yet.
2. **Seeing pod `Ready` and assuming the rollout is error-free.** Readiness does not check every route/tenant/stream or SLO.
3. **Seeing new TCP connections = 0 and assuming new RPC requests = 0.** HTTP/2/gRPC multiplex streams over existing connections.
4. **Counting every `ESTABLISHED` socket as an active request.** Many sockets may be idle keep-alives.
5. **Force-deleting a pod to "test draining".** Force kills do not replicate planned graceful shutdown.
6. **Raising `terminationGracePeriodSeconds` while the app still kills its listener immediately.** Does not fix propagation races.
7. **Adding a long `preStop` sleep and forgetting it eats into the grace budget.** Can starve the app of shutdown time.
8. **Reading one EndpointSlice snapshot and assuming all proxies updated.** Consumers update asynchronously.
9. **Assuming GOAWAY means all streams finished.** GOAWAY only caps new streams; watch existing streams.
10. **Tweaking retries to mask resets.** Can cause duplicate writes or retry storms.
11. **Seeing HTTP 200 after retry and ignoring the failed attempt.** Proxies must log every backend attempt.
12. **Confusing TCP draining with QUIC/WebSocket draining.** Connection/path/stream units and close semantics differ.
13. **Seeing low average CPU and ignoring busy backends.** Thread/worker/DB pools may be saturated or LBs skew load onto one replica.
14. **Skipping capacity checks on scale-down.** Smooth draining still triggers 503/latency spikes on remaining nodes.
15. **Disabling health/LB policies to force traffic onto a backend** without authorized testing. Can disrupt the entire pool.
16. **Inferring causation purely from deploy timing.** Always confirm with upstream IDs, request/stream logs, and time-aligned metrics/packets.

## 19. Technical Handoff Note Template

~~~text
Change name: add/remove/scale down/rolling deploy/drain
Start/end time + timezone, responsible person/team: ...
Affected host/Service/Ingress/API route; backend IDs/versions: ...
Baseline SLO, affected users/tenants/sites: ...
Path client→external LB→ingress/mesh→backend, L4/L7/TLS: ...
Readiness/health/drain-marked/terminating timestamps per backend: ...
EndpointSlice/Service discovery update timestamp: ...
Config/endpoint revision receipt timestamp per proxy: ...
Selected upstream, new TCP connections/s, new HTTP requests/s: ...
In-flight requests, active/idle connections, gRPC/WebSocket/SSE sessions: ...
TerminationGrace, preStop duration, app SIGTERM/handler timestamps: ...
LB deregistration delay, upstream idle/request/stream timeouts: ...
Last request/stream accepted and finished on departing backend: ...
GOAWAY/FIN/RST/CONNECTION_CLOSE, errors/close codes: ...
Proxy 502/503/504, grpc-status, retry attempts and reasons: ...
CPU/FDs/worker/DB connection pools, remaining backend capacity: ...
Health/readiness/warmup of new backend, traffic weight: ...
T1/T2 metric snapshots and counter deltas (same scope): ...
Request ID logs, source/proxy/backend IPs, packet captures if needed: ...
What is verified; what lacks sufficient evidence: ...
Discriminating hypotheses, safe tests, action owner, rollback: ...
~~~

**Data protection:** Proxy/ingress logs, flow traces, and pcaps may contain internal IPs, URL queries, API keys, cookies, user identifiers, or payloads. Collect only needed fields, redact secrets, and restrict retention and access. Never share raw session tokens, mTLS private keys, or sensitive connection dumps. Perform real drain/remove/restart actions only under approved plans; commands in this lesson prioritize read-only observation.

## 20. Self-Check Questions

**Q1.** B1 left the upstream pool yet `ss` still shows 12 `ESTABLISHED` TCP sockets. Can you say draining failed?

**A:** Not yet. Those may be existing serving connections or idle keep-alives. Check new request rate, in-flight requests, streams, drain deadline, and close behavior.

**Q2.** Why can `new TCP connection rate = 0` still coincide with new gRPC RPCs hitting B1?

**A:** HTTP/2 multiplexes many streams onto an existing TCP connection; the proxy may keep dispatching new streams over the older upstream connection per policy.

**Q3.** Kubernetes EndpointSlice reports `terminating=true, serving=true, ready=false`. Has the app stopped processing all requests?

**A:** No. Conditions can indicate an endpoint leaving the pool yet still capable of serving in-flight work. Measure app state, requests/streams, and how endpoint-consuming proxies behave.

**Q4.** `preStop` sleeps 25 seconds, and `terminationGracePeriodSeconds=30`. Is the app guaranteed 30 seconds after `SIGTERM`?

**A:** No. `preStop` shares the grace budget; if the hook uses 25 seconds, the app may have only a very brief window left before forced kill.

**Q5.** Immediately upon `SIGTERM`, the app closes its listener; one ingress takes 3 extra seconds to update endpoints. Expected symptom?

**A:** The ingress may keep selecting the closed-listener backend, triggering `connection refused`/resets and 502s on new requests. Inspect selected upstream logs, propagation timestamps, and shutdown handlers.

**Q6.** An HTTP/2 server sent `GOAWAY`. Does that prove all RPCs completed?

**A:** No. `GOAWAY` manages connections/new streams; existing streams may still be running. Check in-flight stream metrics and final outcomes/trailers.

**Q7.** A WebSocket closes with a normal close handshake and zero HTTP 5xxs, yet users still miss events. Why?

**A:** Graceful transport shutdown does not guarantee session/cursor handoff or data replay. Check event IDs, reconnects, and business continuity.

**Q8.** New backend B4 turns `Ready`, yet p99 spikes when the LB sends traffic to B4. Where to investigate?

**A:** Warm-up readiness, caches/JIT, DB pools, resource limits, slow-start/canary config, and B4 capacity. Readiness 200 does not prove all resources are warm.

**Q9.** Retries when B1 resets yield a final HTTP 200 at the client. Can we assume zero loss?

**A:** Not yet. Inspect upstream attempts, original responses, idempotency, and whether B1 committed the operation before retrying to B2.

**Q10.** B1 drains cleanly, yet B2/B3 return 503s and high p99 after scale-down. Likely direction?

**A:** Remaining pool lacks capacity or load skewed unevenly; inspect concurrency, CPU, worker/DB pools, per-backend RPS, and rollout strategy rather than just B1.

**Q11.** `kubectl rollout status` reports success. Does that prove existing gRPC streams weren't cut?

**A:** No. That reflects orchestrator Deployment status. Check stream closes/resets, client errors, deadlines, and business continuity.

**Q12.** A TCP RST appears during the drain window. Can you blame app B1 from that alone?

**A:** No. RST could come from peer, proxy, firewall, or stack. Need two-sided captures, source/dest, NAT, and shutdown logs.

**Q13.** Why can an external LB keep forwarding old flows to B1 after deregistration as normal behavior?

**A:** Connection tracking/affinity and drain policy can let established flows finish while excluding B1 from new flows. Separate active from new traffic.

**Q14.** After B1 leaves a Kubernetes Service, why might a sidecar still hit the old endpoint briefly?

**A:** Endpoint updates propagate asynchronously; sidecars may retain cached cluster configs, connection pools, or long-lived connections. Check EDS/config revision timestamps and request routing.

**Q15.** Can QUIC HTTP/3 draining be fully verified using `ss -tan` and TCP 443 alone?

**A:** No. QUIC runs over UDP with its own connection IDs/streams; inspect QUIC/HTTP/3 telemetry, LB paths, and close/reconnect metrics.

**Q16.** Why can't a PDB replace graceful application shutdown?

**A:** PDB regulates certain voluntary evictions; it does not implement stopping new work, waiting for open streams, closing sockets, or saving job state.

**Q17.** When measuring draining, why correlate logs by selected backend and request ID rather than looking only at total 5xx?

**A:** Total 5xx cannot separate failing backends, stale proxy routes, client timeouts, and capacity shortfalls. Selected upstream, attempts, and timelines pinpoint the failing hop.

**Q18.** Active connections drop from 100 to 20 while in-flight requests drop from 5 to 0. Can you infer 80 requests completed?

**A:** No. Connection count and request count are distinct units involving idle connections, keep-alive, and HTTP/2 multiplexing; use only request-specific metrics to confirm request completion.

## 21. Capstone Synthesis Exercise

In an **authorized lab**, simulate one proxy and three backends B1/B2/B3. Use side-effect-free GET traffic plus one simulated long-lived stream if your environment supports it. Prepare two timelines: (A) B1 marks draining, the proxy stops sending new selections, and only then does B1 close its listener; (B) B1 closes its listener before one proxy replica receives the pool update.

In each timeline, record **readiness/EndpointSlice or health transition timestamps**, **proxy route revision**, **new TCP connection rate**, **new HTTP request/stream rate**, **in-flight count**, **active session count**, **FIN/RST/GOAWAY**, **5xx/RPC errors**, **selected backends, and request IDs**. When adding B4, measure B4's readiness and individual p99 during warm-up before increasing traffic weight.

Write two competing hypotheses for each failure (e.g., **slow proxy update** vs **backend abruptly cutting in-flight work**), and state one discriminating measurement that changes no multiple variables at once. A passing conclusion proves with data the distinction among **stopping backend selection for new requests**, **completing old requests/streams**, **closing connections**, **preserving post-rollout capacity**, and **maintaining business continuity**—without killing proxies, force-killing pods, or sending dangerous load to production.
