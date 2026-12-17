# Distinguishing Control Plane Failures from Stale Config Still Running in the Data Plane

## Lesson Objectives

In the **Service mesh** chapter of the **NETWORK_TROUBLESHOOTING** module, this lesson addresses a common incident paradox: **the control plane has a problem yet many requests still succeed**, or **the control plane recovered yet some workloads continue using old routes, endpoints, or policies**. Looking only at an HTTP 200 chart, a Running `istiod` Pod, or a single "STALE" line can lead engineers to conflate control issues, config distribution failures, and traffic forwarding failures into a single cause.

This module follows a diagnostic workflow from symptoms/impact scope through DNS, IP, routing, TCP, TLS, and HTTP/gRPC, using measurements, logs, and packet captures to **isolate the root cause instead of modifying configs by guesswork**. With a service mesh, you must add measurements for both the **configuration distribution path** and the **request processing path**.

This lesson uses **Istio/Envoy sidecars** as practical examples while explaining limitations for **Istio ambient mode, Linkerd, and other meshes/proxies**. Commands and component names are examples; always verify actual versions, revisions, controller/data-plane implementations, and permissions before applying.

After this lesson, you can:

- Distinguish **control plane**, **data plane**, **Kubernetes API state**, **xDS discovery streams**, **active configuration**, and **request outcomes**.
- Explain why an Envoy proxy can keep serving with **in-memory last-known-good config** after losing xDS connectivity, and the limits when proxies restart, endpoints change, or certificates expire.
- Read **LDS, RDS, CDS, EDS** config types, place **SDS** and certs/mTLS in the right distribution path, and understand **ACK/NACK**, versions, nonces, sync status, and generations.
- Separate control-plane-wide failures, per-revision/namespace/node failures, single-proxy failures, single-xDS-resource failures, and app/backend failures.
- Cross-check `istioctl proxy-status` with `istioctl proxy-config listeners/routes/clusters/endpoints`, Kubernetes resources, and live telemetry.
- Distinguish **Envoy receiving and accepting a config version** from **requests matching routes and backends staying healthy**.
- Inspect control-plane logs, xDS/TLS transport errors, reconciliation, and EndpointSlice updates without restarting every proxy to "force sync".
- Recognize mTLS certificate/SDS expiry, gateways, workload identity, NetworkPolicy/CNI, or DNS causing failures even when xDS routes exist.
- Write falsifiable hypotheses, collect **before–after** evidence, protect sensitive config data, and hand off to the proper layer owner.

> **Principle:** "Control plane down" does not mean "all traffic down"; "data plane returning HTTP 200" does not mean "new config reached every proxy". Always determine **which config version is used by which proxy, at what time, for which flow**.

## 1. Opening Incident: Istiod Loses Connectivity Yet Old Requests Still Succeed

An operations team updates a rule to shift 10% of traffic from `v1` to `v2` of service `checkout`. After the change:

- Some client Pods continue sending 100% of traffic to `checkout-v1`.
- Many existing requests still return HTTP 200 and p95 latency barely moves.
- Newly started workloads fail to establish mesh connections as expected.
- `istioctl proxy-status` shows a group of proxies **STALE** on RDS or EDS.
- Control-plane logs show xDS distribution errors or a recent `istiod` instance restart.

At least five hypotheses must be tested:

1. **Control plane unavailable or partitioned:** cannot push new config, yet older proxies keep previously received state.
2. **Control plane healthy yet specific proxies lost xDS streams:** only some workloads miss updates.
3. **Control plane pushed update yet Envoy NACKed it:** proxies keep prior valid config while new Kubernetes objects sit saved.
4. **Route updated yet endpoint discovery is stale or backends failed:** requests may hit replaced v1 Pods, hitting resets or timeouts.
5. **Control plane and xDS are normal; metrics mislead:** sticky connections, retries, session affinity, mismatched labels/namespace/host, or proxies managed by another revision.

No hypothesis is confirmed solely by **a Running `istiod` Pod** or **one STALE proxy line**.

### 1.1. Four Priority Questions

- **Which change should have taken effect?** Which route, cluster, endpoint, policy, workload identity, or certificate; at which generation and timestamp?
- **What is a specific proxy actually running?** Which listener/route/cluster/endpoints/secret are active, and under which revision/control plane?
- **What did the control plane do with the update?** Did it receive the Kubernetes event, compute config, push xDS, receive ACK or NACK, and maintain streams?
- **Where is live traffic going?** What do access logs/request IDs show for selected upstreams, receiving backends, and status/TLS/transport?

## 2. Two Planes and Different Sources of Truth

### 2.1. Control Plane

The control plane typically handles:

- Watching resources and discovery state: Services, Pods, EndpointSlices, mesh policies/routing objects.
- Computing per-proxy configuration based on namespace, service discovery, revision, labels, workload identity, and mesh topology.
- Distributing dynamic configuration to proxies via **xDS** or an equivalent protocol/mechanism.
- In some meshes, participating in **certificate/CA** and credential issuance; SDS/cert distribution architecture varies by implementation.

For example, in Istio, `istiod` is the main control-plane component. Deployment names, namespaces, revisions, and Pod labels **do not have to match** across installations.

### 2.2. Data Plane

The data plane directly receives and forwards traffic:

- Envoy sidecars, gateway proxies, or other data-plane components.
- Listeners, filter chains, routing, upstream clusters, and endpoint pools.
- TLS/mTLS, HTTP/2/gRPC processing, retries/timeouts/circuit breakers.
- Policy/telemetry enforced at the proxy or matching components.

An Envoy holding valid config can usually keep processing existing traffic **without consulting the control plane per request**. Thus brief control-plane unresponsiveness **does not automatically stop existing traffic immediately**.

### 2.3. Diagram Separating the Two Flows

```mermaid
flowchart TB
  K["Kubernetes API<br/>Service, EndpointSlice, mesh configs"] --> CP["Control plane<br/>Istiod / discovery controllers"]
  CP -->|"xDS stream + ACK/NACK"| A["Envoy A<br/>LDS RDS CDS EDS / SDS"]
  CP -->|"xDS stream + ACK/NACK"| B["Envoy B<br/>LDS RDS CDS EDS / SDS"]
  CP -->|"xDS stream + ACK/NACK"| C["Envoy C<br/>LDS RDS CDS EDS / SDS"]
  CLIENT["Client / app traffic"] --> A
  A -->|"TCP/TLS/HTTP/gRPC"| S["Backend service/endpoints"]
  B -->|"TCP/TLS/HTTP/gRPC"| S
  C -->|"TCP/TLS/HTTP/gRPC"| S
  K -. "Desired state, not per-request verdict" .-> S
```

The "SDS" label in the diagram indicates **related secret/config delivery**, not an assertion that SDS always shares the exact same stream/destination as ADS. In Istio sidecar mode, workload certificates are typically delivered to Envoy by an agent over SDS, and the agent may contact the CA/control plane separately. In ambient mode, distribution paths and components differ.

### 2.4. Five Layers to Measure Separately

| Layer | Required data | Does not prove by itself |
|---|---|---|
| **Desired Kubernetes state** | Updated route/policy/Service/EndpointSlice saved, generation | Proxies received it |
| **Control plane process** | Pod/instance ready, logs, watches, xDS push health | Every proxy is connected |
| **Per-proxy delivery** | Stream/xDS type, sent version, ACK/NACK, status | Envoy routes the flow correctly |
| **Applied data-plane state** | Active listeners, routes, clusters, endpoints, TLS secrets | Backends are healthy and requests succeed |
| **Observed traffic** | Client/proxy/backend logs, TCP/TLS/HTTP/gRPC, request IDs | New config applied across all proxies/regions |

**Never collapse** these layers into one "mesh healthy=true" column.

## 3. xDS: Configuration Does Not Arrive as One Monolithic Bundle

### 3.1. xDS Types to Distinguish

| Type | Abbreviation | What the proxy learns | Common sign when stale |
|---|---|---|---|
| Listener Discovery Service | **LDS** | Listeners/filter chains/traffic intake | Ports/listeners/filters not updated |
| Route Discovery Service | **RDS** | Virtual hosts/routes, matches, routing weights, rewrites | Traffic follows old v1 routes or old canary weights |
| Cluster Discovery Service | **CDS** | Upstream cluster definitions, connection policy | Missing new cluster or stale cluster config |
| Endpoint Discovery Service | **EDS** | Cluster endpoints/addresses/ports/health | Proxy picks old Pod IPs, misses new endpoints |
| Secret Discovery Service | **SDS** | TLS cert/key/trust/secret config per implementation | Rotation/mTLS trust/cert failures, yet separate agent vs. CA |
| Other types | ECDS, VHDS, etc. | Extensions/filters or other configs per proxy/mesh | Do not limit checks solely to LDS/RDS/CDS/EDS if extensions are used |

A **VirtualService route weight** change normally affects RDS, though it can trigger cluster/endpoint updates depending on the controller. A Pod IP change typically affects EDS; there is no reason to expect LDS to change.

### 3.2. Discovery Streams and ACK/NACK

In Envoy xDS implementations, the control plane pushes resources with version and nonce metadata; the proxy responds with **ACK** or **NACK** per protocol/type/version. Keep in mind:

- **ACK:** proxy accepted an update at that xDS layer; **does not** confirm backends are listening, requests match, or business KPIs are healthy.
- **NACK:** proxy rejected an update due to an error; proxy may keep using its **prior valid configuration** for the affected resource/config instead of applying the broken one.
- **Version/nonce:** links responses and replies; nonce is not a timestamp, and version does not necessarily equal Kubernetes `metadata.generation`.
- **Stream connected:** control channel exists, yet may not have received the latest push, ACKed it, or resolved dependencies; an active TCP/gRPC connection **does not automatically mean synced**.
- **SotW xDS** vs. **Delta xDS** have different subscribe/update/ACK semantics; do not read a single global version across all resources when the implementation uses granular versions.

Safe phrasing: "Proxy A ACKed RDS version V according to the controller's status mechanism; still verify active routes and request matches," instead of "RDS ACKed so traffic definitely shifted to v2."

### 3.3. Changes Can Arrive Asynchronously

```text
T0  VirtualService route weight 0% -> 10% updated in API.
T1  Control plane observes new configuration.
T2  Proxy A receives/ACKs RDS; proxy B has not received it yet.
T3  EndpointSlice replaces v2 Pods; EDS computed/pushed next.
T4  Proxy A routes part of traffic to v2; proxy B still routes to v1.
T5  A v1 Pod terminates, proxy B still holds stale EDS -> connect fails.
```

This timeline is **illustrative**, not a mandatory Istio sequence: config pushes can batch or debounce, different resources update at different times, and proxies are scoped in or out. Gather **per-proxy timestamps and active state**, never assuming all proxies switch simultaneously.

### 3.4. Envoy Does Not Query the Control Plane Per Request

Once configured, Envoy can:

- Serve new traffic using listeners/routes/clusters/endpoints already in memory.
- Keep existing upstream/downstream connections, connection pools, and route decisions per request-start semantics.
- Enforce prior circuit breakers/timeouts/retries.

Hence a control-plane outage may surface only when **new changes occur**, **new proxies start**, **backends change IPs**, or **certs need rotation**. HTTP 200 on live connections does not prove config propagation works.

## 4. What "Last-Known-Good" Means and What It Does Not Guarantee

### 4.1. Practical Definition

**Last-known-good (LKG)** here means the **most recent dynamic configuration accepted and actively used by the data plane**. When an xDS stream drops or an update NACKs, a running Envoy **can typically keep operating on its current in-memory configuration**, depending on resource semantics and implementation.

Do not assume "old config is definitely persisted on disk". Dynamic xDS state may not survive proxy process restarts/container replacements the same way. A freshly started proxy depends on bootstrap config and receiving required dynamic xDS.

### 4.2. Status Matrix During a Control-Plane Outage

| Component/flow | Can continue? | What must be proven |
|---|---|---|
| Existing TCP/HTTP connections on a live Envoy | **Possibly** | Connection state, certs/sessions, peer still reachable |
| New requests via active Envoy listeners/routes | **Possibly** | Listeners/routes/clusters/endpoints remain valid, proxy didn't restart |
| Newly added VirtualService/HTTPRoute policy | **Uncertain** | Did proxy receive/ACK and activate the new resource? |
| New backend Pod with new endpoint IP | **Uncertain** | Did EDS update on the exact proxy handling the flow? |
| Recently terminated old endpoint | **At risk of failing** | Is Envoy still picking an address no longer serving? |
| New proxy starting during control-plane outage | **At risk of bootstrap/sync failure** | Readiness, xDS availability, bootstrap/dependencies |
| Expiring mTLS workload certificate | **At risk of failing at expiry/renewal** | CA/agent/SDS path and per-workload expiry |
| Gateway route active yet backend certificate rotated | **May fail upstream TLS** | SDS/trust/SNI/cert rotation on that TLS leg |

The word "possibly" matters: behavior varies by proxy version, discovery source, listener state, TLS/certificates, networking, and controller/mesh design.

### 4.3. Stale Config Can Both Work and Create Risk

An old route pointing to running Pods keeps returning HTTP 200. Yet if the new policy **revoked access** (authorization), stale config means **access-control restrictions have not taken effect on that proxy**. That is not just an availability issue—it is a **security exposure**.

Never test by sending real unauthorized user data to "see if it's blocked yet". Use approved synthetic requests/identities with the security owner, prioritizing propagation-lag monitoring.

### 4.4. TTLs/Leases Are Not a Universal Guarantee

Some discovery/config systems have TTLs/heartbeats/expirations, or proxies have local caches/agents. Do not claim all Envoy xDS configs "live forever" or "expire after N seconds" without checking the actual protocol/version and policy. Base conclusions on **active proxy config and control-plane/discovery status**.

## 5. Decision Matrix: Control Plane Fault or Proxy Holding Stale Config?

### 5.1. Four Easily Confused States

| State | Typical symptoms | Facts to check |
|---|---|---|
| **A. Broad control plane unavailability** | Many proxies lose xDS, CP errors/restarts; old traffic still OK | Coverage across Pods/revisions, CP readiness/network, per-proxy LKG |
| **B. Control plane healthy, single proxy loses xDS** | Most SYNCED, a subset STALE/disconnected; overall CP metrics OK | Pod-specific route/DNS/TCP/TLS/auth to CP, node/sidecar version |
| **C. Update NACKed or omitted for proxy** | CP available, one resource/version unapplied; old config active | Rejection reason, resource semantics, scope/namespace/selectors |
| **D. Data plane config right yet traffic fails** | xDS SYNCED/active route matches, backend connect timeout/TLS/app 5xx | CNI/Service endpoints, mTLS, backend, return path |

These states **can coexist**. For instance, an overloaded Istiod drops some streams while a syntax-invalid VirtualService triggers NACKs on other proxies. Never force every symptom into a single label.

### 5.2. "Investigation Complete" Statements That Are Wrong

- "Istiod is Running so there is no control-plane issue."
- "Istiod is down so all requests must return 503."
- "Envoy is SYNCED so the 10% canary reached every client."
- "RDS is STALE so the entire control plane is dead."
- "EndpointSlice updated so every Envoy has the new endpoint IP."
- "Proxy still returns HTTP 200 so the new policy is enforced."
- "Restarting the proxy cleared errors so we know the root cause."

Each statement skips **an observation boundary**. Pin down proxy, config, flow, and timestamp.

## 6. Discriminating Test: New Change vs. Old-Route Requests

### 6.1. Why Health Checks on Old Routes Are Not Enough

A `GET /health` workload probe on an old route can keep succeeding throughout a control-plane outage. Meanwhile, new policies never arrive and new Pods receive no traffic. Measuring `GET /health` only proves **an old path can still serve**.

Appropriate controls around an approved change:

1. **Known old route:** existing synthetic request, which may succeed via LKG.
2. **Known new route/version:** new synthetic request expected to match; compare proxy A vs. proxy B.
3. **New endpoint:** if Pod IPs changed, compare active EDS on each proxy against Kubernetes EndpointSlice.
4. **New proxy:** observe bootstrap/sync on workloads created by normal rollouts—do not recreate production Pods just to "test".
5. **Security change:** if applicable, test using an identity approved by the owner.

If the old route works while the new route fails specifically on STALE proxies, xDS propagation is a stronger hypothesis than "all backends are down". Still, **a failing new route can stem from wrong config semantics**; check NACKs/status and active routes.

### 6.2. Still Watch for Traffic Reuse

Client HTTP/2 multiplexing, connection pooling, retries, or sticky sessions can keep the same client hitting an old upstream even after the proxy received the new config. Read proxy access logs for **route name, upstream cluster/host, and request ID** instead of response ratios alone. With multiple replicas/control planes, tests may also hit different proxies behind a load balancer.

### 6.3. Never Create a "Test Route" in Production to Probe the CP

Tests like "add a test route", "flip weights", "kill Istiod", or "restart sidecars" mutate the environment. Rely on **legitimate changes already made** or approved lab/chaos environments. In live incidents, prioritize **read-only comparison** between desired state and active proxy config.

## 7. Preflight: Identify Mesh Implementation, Cluster, Namespace, Revision

### 7.1. Do Not Assume Every Pod Has an Envoy Sidecar

Istio supports multiple dataplane modes: classic **sidecar**, **ambient** with ztunnel and waypoints (depending on version/policy), and gateway proxies. Linkerd uses its own proxy with separate control/discovery mechanisms; Consul and other meshes differ too. Never run `istioctl proxy-config` and assume every dataplane in the cluster was inspected.

### 7.2. Pin Down Kubernetes Context and Scope

```bash
# Read current cluster context; do not switch context.
kubectl config current-context

# Find workloads in the authorized target namespace.
kubectl -n shop get pods -o wide --show-labels
kubectl -n shop get deployments -o wide

# Namespace labels show potential injection/revision policies.
kubectl get namespace shop --show-labels

# Inspect specific resource; avoid printing all secrets/envs.
kubectl -n shop get pod checkout-client-example -o yaml
```

Names `shop`/`checkout-client-example` are illustrative; substitute real objects confirmed by the owner. A Pod with an injection label enabled might not have a sidecar injected into the running Pod; inspect `spec.containers`, injected annotations/revisions, and actual status.

### 7.3. Inventory the Exact Istio Control Plane Revision

```bash
# Namespace istio-system is a common example, not mandatory.
kubectl -n istio-system get deployments,pods,services -o wide --show-labels

# Distinguish multiple control-plane revisions if present.
kubectl -n istio-system get pods --show-labels

# If Istio CRDs are installed and RBAC allows:
kubectl -n shop get virtualservices.networking.istio.io
kubectl -n shop get destinationrules.networking.istio.io
kubectl -n shop get peerauthentications.security.istio.io
kubectl -n shop get authorizationpolicies.security.istio.io
```

If a CRD is missing or permission is denied, note **limited observability**. Istiod namespace, revision names, labels, and deployments vary by installation. Do not equate "one Pod named istiod is Ready" with **all revisions/control-plane replicas** being healthy.

### 7.4. Map Proxies to the Control Plane Actually Managing Them

A cluster can have:

- Multiple `istiod` revisions serving different workloads.
- Proxies injected long before namespace labels changed.
- Gateway proxies on a different revision from app sidecars.
- Multiple clusters in a multi-primary/multi-network mesh.

Record **proxy ID, Pod namespace/node, mesh revision, Istio/Envoy version, and xDS management address** where permitted. Never inspect logs of revision A to conclude proxy B on revision B received a push.

### 7.5. Key Timestamp Snapshots

```text
T_change     : Kubernetes/mesh resource updated
T_observed   : CP controller received/reconciled update
T_push       : CP sent xDS to proxy
T_ack/nack   : Proxy responded
T_active     : Active config dump shows new version/route
T_request    : Which route/upstream the request used
```

Not all timestamps exist in one log; **never fabricate missing timestamps**, and watch for clock skew, retries, and connection reuse. Relative order can be read from events/logs/metrics as long as each source is cited.

## 8. Checking Control Plane Health: Process, Dependencies, and Coverage

### 8.1. "Ready" Is One Signal, Not End-to-End xDS

```bash
# Read control-plane components in the actual namespace.
kubectl -n istio-system get deployments,pods,services -o wide
kubectl -n istio-system get events --sort-by=.lastTimestamp

# Once the exact Istiod Pod for the revision is confirmed:
kubectl -n istio-system describe pod istiod-example
kubectl -n istio-system logs istiod-example \
  --since=20m --timestamps --tail=300
```

`istiod-example` is a placeholder; do not run verbatim. `kubectl logs` is read-only yet may expose sensitive info, such as config push errors containing hostnames/identities. Never share raw logs outside the incident boundary. Events have short retention; seeing no events does not prove no restarts/partitions occurred.

### 8.2. Four Control Plane Dimensions

1. **Process health:** ready replicas, restarts/OOM, CPU/memory, liveness/readiness, overload.
2. **Kubernetes watch/discovery:** is it receiving updates to VirtualServices, Services, EndpointSlices, Pods, namespace labels, and registry state?
3. **xDS serving:** are gRPC streams connected, and are push queue/latency/errors/NACKs rising?
4. **Proxy coverage:** which proxies belong to this revision, which are missing/stale, and which update types are affected?

A Ready Istiod instance with lagging watches/caches or resetting xDS streams can still pass health probes while delaying config. Conversely, one restarting istiod Pod does not knock out the control plane if healthy replicas remain.

### 8.3. Targeted Logs Beat Generic "error" Greps

Search by **proxy ID, cluster/namespace, resource name/type, xDS stream identity, version, nonce/timestamp** where log schemas support it. Signals to distinguish:

- xDS stream disconnect/reconnect/transport errors.
- Push queue delays, slow/unhealthy clients, gRPC `RESOURCE_EXHAUSTED`, or saturation.
- Invalid configuration/validation errors and rejected resources.
- Endpoint watch/informer cache lag.
- Cert/CA/auth issues between proxy agents and discovery services.
- Revision mismatches and proxy version incompatibilities.

Do not treat a single `context canceled` or gRPC EOF as a full outage: normal proxy restarts, scale-ins, TCP idle disconnects, or client rotations produce them too. Check rates, impact, and correlation.

### 8.4. Metrics to Monitor by Revision and Proxy Cohort

Useful metric groups (actual names vary by release/vendor):

- Connected xDS clients / stream reconnections.
- Push counts, push queue depth, push latency, push failures, and NACKs.
- Discovery/sync state per proxy/resource type.
- Control plane CPU, memory, throttling, OOM, readiness.
- Cache/watch resync lag and EndpointSlice change counts.
- Envoy listener/route/cluster updates and per-proxy request successes/errors.
- Secret/certificate expiry/rotation health.

Never hardcode a `pilot_*` metric name without checking live exporters/versions and dimensions; an aggregate counter rising does not prove a specific failing proxy was involved. Scope by **per-proxy/revision/time window**.

## 9. Reading Per-Proxy Sync Status: SYNCED, STALE, NOT SENT

### 9.1. istioctl proxy-status Is a Helpful Starting Point

```bash
# Lists proxies and xDS distribution status per Istio.
# Must use version-compatible istioctl and right cluster kubeconfig.
istioctl proxy-status
```

In common versions, output shows columns like LDS/RDS/EDS/CDS, Istiod instance, and sync state. Column names and states are not invariant across releases. Labels like `SYNCED`, `STALE`, or `NOT SENT` must be read as **status observed from the control plane's perspective**, not a direct packet-level readout of every live xDS state.

### 9.2. Disciplined Interpretation

| Displayed result | Worthwhile hypothesis | Follow-up check |
|---|---|---|
| Most `SYNCED`, a few Pods `STALE` | Per-proxy stream/update mismatch | Proxy ID/revision, CP logs, config dump |
| Only EDS stale | Endpoint update lag or subscription/change issues | EndpointSlice vs. Envoy endpoints, NACK/stream |
| RDS stale, EDS synced | Route update unapplied or version mismatch | Desired VirtualService vs. active routes |
| Many `STALE` on the same revision | CP push outage/partition or proxy cohort unreachable | Istiod replicas/revision, xDS stream logs |
| `NOT SENT` on one type | Resource/subscription may not be needed | Listener/route/cluster dependencies, controller scope |
| All proxies `SYNCED` yet 503 | Backend/no healthy endpoints, TLS/mTLS, CNI, application | Proxy access/error logs and backend tests |
| Proxy missing completely | Uninjected/ambient mode, unregistered, permission/version/context | Pod containers, ztunnel/waypoint, revision, RBAC |

**Important:** "NOT SENT" is not an error by default; the proxy may not subscribe to that resource type or the implementation skips sending it in that context. Know the expected state.

### 9.3. Example Grouping

```text
Proxy                        CDS     LDS     EDS     RDS
checkout-client-a.shop       SYNCED  SYNCED  SYNCED  SYNCED
checkout-client-b.shop       SYNCED  SYNCED  STALE   STALE
checkout-client-c.shop       SYNCED  SYNCED  SYNCED  SYNCED
checkout-gateway.edge        SYNCED  SYNCED  SYNCED  SYNCED
```

This output is **simulated**, not an official schema. It suggests you should not declare "whole control plane is down" when most proxies remain synced. Read active RDS/EDS on `checkout-client-b` and determine whether its xDS stream dropped, updates were NACKed, or configs simply didn't match scope.

### 9.4. Compare Proxy Status Against Live Runtime

**Mandatory next step:** fetch the config dump or `istioctl proxy-config` for the **specific** proxy. A sync status never replaces checking route weights, cluster names, endpoint IPs, listener chains, TLS secrets, and access logs for the same request.

## 10. Reading Data-Plane Config with Read-Only Tools

### 10.1. istioctl proxy-config

```bash
# Replace Pod name and namespace with real targets.
istioctl proxy-config listeners checkout-client-b -n shop
istioctl proxy-config routes checkout-client-b -n shop
istioctl proxy-config clusters checkout-client-b -n shop
istioctl proxy-config endpoints checkout-client-b -n shop

# Depending on version, check filtering options for specific resources/clusters:
istioctl proxy-config routes --help
istioctl proxy-config endpoints --help
```

These commands **observe active proxy config** via Istio tooling without modifying state. Behavior depends on control-plane/sidecar type, version, RBAC, and Envoy admin access. Never paste full dumps into public channels; they can expose internal clusters, route domains, cert/identity metadata, or sensitive settings.

### 10.2. Relationship Across LDS–RDS–CDS–EDS

```text
Client request
   |
   v
Listener (LDS) -> HTTP connection manager / filters
   |
   v
Route config + virtual host/path (RDS)
   |
   v
Destination cluster (CDS)
   |
   v
Load assignment / endpoints (EDS)
   |
   v
Upstream TCP/TLS -> Pod/backend
```

This structure is common for Envoy HTTP routing; some routes use **static/inline** config, `original_dst`, DNS clusters, logical DNS, or extension-specific behavior rather than standard EDS. Never assume every cluster relies on EDS.

### 10.3. Method for Comparing Desired vs. Active

For the "10% to checkout-v2" change:

1. **Desired:** locate VirtualService/route object for the exact namespace/host, destination subsets, and weights.
2. **Listener:** does the actual proxy have a listener/filter chain for the service/port?
3. **Route:** do the proxy's active routes have the right match and destination cluster/weights?
4. **Cluster:** were cluster names and DestinationRule/subsets created per labels/ports?
5. **Endpoints:** does the target cluster hold valid, current Pod IP:port EDS entries for v1/v2?
6. **Traffic:** which upstream do proxy access logs show for synthetic requests with matching request IDs?
7. **CP:** were pushes/ACKs/NACKs recorded for those routes/clusters/EDS?

When the route is right yet the v2 cluster **has zero endpoints**, the issue is no longer simply "stale RDS"; focus on EndpointSlice/discovery/subset labels or Pod readiness.

### 10.4. Envoy Admin Interface Must Not Be Exposed Publicly

Some Envoy sidecars run an admin interface, such as local `127.0.0.1:15000` in certain Istio profiles. Endpoints like `/server_info`, `/config_dump`, `/clusters`, and `/stats` give detailed state, yet **address/port are not fixed** and may be disabled by security policy.

- Never expose the admin port via Service/LoadBalancer/public Internet.
- Never hit **state-changing** admin endpoints like logging level/drain/reload when readback suffices.
- `/config_dump` can include secret-related config and sensitive details; prefer scoped `istioctl proxy-config`.
- Running `kubectl port-forward` to the admin interface opens a new tunnel and can cross observation boundaries; obtain policy owner permission and do not run casually in production.
- **Never** put TLS private keys, SDS secret dumps, or full bootstrap/envvars in tickets.

### 10.5. Active Config and Sent Push Are Not Always the Same Snapshot

The CP may log "sent route V" while Envoy NACKed it, leaving active route at V-1. Conversely, a CP restart wipes in-memory push metrics while proxies still run active config V. Link them via **proxy identity, resource type/name, version/nonce, ACK/NACK, and timestamps**, rather than comparing version strings from different semantic domains like sequential integers.

## 11. Endpoints Change: Kubernetes Sees New Pods, Proxy Keeps Stale EDS

### 11.1. Why Failures Appear After Rolling Deployments

Example:

```text
T0: EndpointSlice has:
    checkout-v1 Pod A IP 10.42.1.10
    checkout-v1 Pod B IP 10.42.1.11

T1: Rolling update:
    Pod A terminates
    Pod C IP 10.42.2.30 Ready
    EndpointSlice updated

T2: Proxy B loses EDS stream and still holds:
    10.42.1.10, 10.42.1.11

T3: Proxy B selects 10.42.1.10 -> connect reset/timeout
    Proxy A received new EDS and selects 10.42.1.11/10.42.2.30
```

Outcome: a subset of requests fail even though new Kubernetes Services/Pods are Ready, other proxies succeed, and the affected Envoy still holds valid RDS/LDS. This is high-impact **stale EDS**—not fixable by scaling Istiod replicas without checking proxy B's stream.

### 11.2. EndpointSlice vs. Envoy Endpoints

```bash
# Kubernetes endpoints published for target Service:
kubectl -n shop get service checkout -o yaml
kubectl -n shop get endpointslice \
  -l kubernetes.io/service-name=checkout -o yaml
kubectl -n shop get pods -l app=checkout -o wide

# Endpoint view of the proxy serving failing requests:
istioctl proxy-config endpoints checkout-client-b -n shop
```

Inspect **IP:port, readiness/serving/terminating, node/zone, subset labels, and health states**, not just endpoint counts. Locality, circuit breaking, and outlier detection can make selected hosts differ from the full list; not every Pod IP in EndpointSlice belongs to every cluster/subset.

### 11.3. Do Not Infer CP Death from Differing Counts

Envoy EDS can:

- Receive fewer endpoints due to scope/subset selectors.
- Exclude unhealthy/outlier-ejected endpoints or update health flags.
- Receive only locality/cluster-specific views.
- Use direct DNS/static clusters rather than EndpointSlices.
- Hit a network path/CDS subscription error even while CP is healthy.

Check the **expected endpoint set for the cluster the request actually picks**, rather than using total Pod count in the namespace as the sole reference.

### 11.4. Data Plane Holds Old Endpoints, Yet Routing Is Not Broken

An HTTPRoute/VirtualService with RDS SYNCED can still connect to old endpoints due to stale EDS. Accurate conclusion: **"Route decision is right, yet upstream endpoint selection is stale/faulty on proxy X"** when backed by config dumps and access/error logs; do not add new VirtualService rules.

## 12. NACK: New Config Rejected, Old Config Continues Serving

### 12.1. Scenario Easily Mistaken for a Control Plane Outage

The Kubernetes API accepted a new mesh object; `istiod` replicas are Ready, and many proxies have active xDS streams. Yet the new route **never activates**, while the old route keeps returning HTTP 200. To users, it looks like "proxies aren't updating because the control plane is down".

If logs/metrics show Envoy **NACKing RDS/CDS/LDS** with a config error, follow a different branch:

```text
T0: Proxy A active route config V12.
T1: Control plane sends xDS response V13.
T2: Envoy A NACKs response V13 (config error logged).
T3: Envoy A continues serving requests with active config V12.
T4: Controller fixes/regenerates valid update V14.
T5: Envoy ACKs V14; new active config verified.
```

This is an **illustrative model**, with no guarantee version strings are literally V12/V13 or that every resource stays unchanged on a NACK. Exact details depend on **SotW/Delta xDS, resource types, and Envoy semantics**. The key point is that **a rejected push can leave prior active config running**, making it look like the CP applied a change while traffic never shifted.

### 12.2. Identifying NACKs Properly

Evidence sources to combine:

1. CP logs recording **xDS response sent**, proxy ID, type URL, and version.
2. Proxy/CP logs recording **NACK** or error details with matching nonce/resource.
3. `istioctl proxy-status` potentially showing mismatch/STALE for the relevant type.
4. Proxy active config lacking the new update or retaining the old version.
5. Request IDs/access logs showing the proxy still selecting the old route/upstream.

One error line on the CP **is not enough** unless tied to the exact proxy/type/version; YAML parsing cleanly at the API **is not enough** to guarantee Envoy accepts it.

### 12.3. Common Causes of Rejected Updates

- Route/filter config invalid for that specific Envoy version.
- Missing cluster reference or unready dependency.
- Extension/filter type unsupported by the data plane.
- TLS secret/filter chain mismatch or buggy policy generation.
- Version skew between CP and proxies during multi-revision rollouts.
- Resource schema incompatibilities after an upgrade.

Do not assume every bad config causes an Envoy NACK: some mesh errors **are caught by control-plane validation/analyzers before sending xDS**, some fail per-proxy, and some ACK while behaving unexpectedly. Find the **error text at the exact layer** before assigning cause.

### 12.4. ACK Does Not Mean Zero Logic Errors

An Envoy-ACKed route can be structurally valid yet:

- Match the wrong hostname so it is never selected.
- Point to a cluster with zero healthy endpoints.
- Send the wrong SNI/trust roots for upstream mTLS.
- Configure timeouts too short for the app.
- Apply to a different proxy than the one receiving live traffic.

Hence "RDS SYNCED" is **proof of distribution**, not a test of business routing.

## 13. Healthy Control Plane Does Not Push Config to the Failing Proxy

### 13.1. Kubernetes Resources Outside Distribution Scope

A new `VirtualService` can exist while a workload never receives that route because:

- `hosts` or `gateways` do not apply to the request/mesh gateway context.
- Namespace visibility, `exportTo`, Sidecar scoping, or discovery selectors restrict scope.
- `DestinationRule` subsets/labels do not match existing Pods.
- The workload belongs to another control-plane revision or config source.
- The route targets only an ingress gateway while traffic traverses a client sidecar.
- The cluster spans multiple mesh networks or differently exported services.

Do not call this an xDS transport error before confirming **the proxy was actually expected to subscribe to/receive the resource**.

### 13.2. Verifying Desired Config in Istio by Scope

```bash
# Istio-specific CRDs below; read only if present and permitted by RBAC.
kubectl -n shop get virtualservices.networking.istio.io -o yaml
kubectl -n shop get destinationrules.networking.istio.io -o yaml
kubectl -n shop get sidecars.networking.istio.io -o yaml

# Inspect a specific known workload:
kubectl -n shop get pod checkout-client-b -o yaml

# Read active routes/clusters on the EXACT proxy:
istioctl proxy-config routes checkout-client-b -n shop
istioctl proxy-config clusters checkout-client-b -n shop
```

`-o yaml` across all resources can expose internal hostnames, namespace policies, and topology. Filter to specific resources once identified and avoid sharing raw dumps externally. Never edit `Sidecar`/`exportTo`/revision labels to "force an xDS refresh" without evidence.

### 13.3. Route Exists Only on Ingress Gateway, Not Every Sidecar

A rule specifying `gateways: [public-ingress]` is ingress-facing config and does not automatically inject into every sidecar's egress route table. Conversely, `mesh` routes differ from edge proxy routes.

**How to verify:** tie a specific request to the actual proxy: ingress gateway A, client sidecar B, or waypoint C. Compare active RDS on the **proxy that the TCP flow traverses**, rather than picking any convenient proxy in the namespace as representative.

### 13.4. Revision Pinning Leaves "One Group Permanently Old"

During mesh upgrades:

```text
Proxy A -> istiod rev-2026-01 -> receives style-1 updates
Proxy B -> istiod rev-2026-07 -> receives style-2 updates
Proxy C -> unhealthy revision -> stale
```

Revision names are illustrative. A cluster may have switched a namespace label to a new revision while **old Pods were never recreated/re-injected**. Rollout/restart decisions belong to the owner; inspect only `pod.spec.containers`/labels/annotations, CP instance mapping, and Istio version. Do not conclude Pod B uses the new revision just because the namespace currently carries the new label.

### 13.5. Control Plane API Watch Lag

CP process is Ready and gRPC xDS is connected, yet discovery cache/watch lag prevents **generating a new push** even after Kubernetes EndpointSlice updates. Unlike NACK:

- CP may not have received/merged the change event yet.
- No new xDS version exists for the proxy to ACK.
- Proxies hold stale active config without reporting obvious transport errors.

Correlate Kubernetes resource update timestamps, CP discovery logs/metrics, push timestamps, and per-proxy active endpoints. Never infer from "no NACKs" that every update arrived.

## 14. Dedicated xDS Path: DNS/TCP/TLS/gRPC to the Control Plane

### 14.1. xDS Management Connections Are Not Application Connections

```text
Proxy/agent -> DNS discovery service/control-plane endpoint
            -> TCP connect
            -> TLS/mTLS trust/auth
            -> gRPC ADS/xDS stream
            -> config response
            -> ACK/NACK

App client -> local proxy -> upstream service
           -> business data TCP/TLS/HTTP/gRPC
```

Both may use TLS/gRPC, yet **destinations, certificate identities, timeouts, and network paths differ**. An app getting HTTP 200 does not prove the proxy has a working gRPC stream to the CP.

### 14.2. xDS-Path Faults to Distinguish

| Symptom | Hypothesis | Evidence |
|---|---|---|
| CP service fails to resolve from proxy node/agent | DNS/network service discovery | Resolver, service endpoints, DNS logs |
| TCP connect timeout to xDS endpoint | Firewall/CNI/route/NAT/CP service | SYN/SYN-ACK, networkpolicy, CP listener |
| TLS alert/unknown CA | Wrong trust/cert/identity | Handshake logs, cert SAN/issuer/trust metadata |
| gRPC stream reset/reconnect | CP overload/rollout/network idle timeout | Stream timings, CP restarts, error codes |
| Stream live yet no route push | Scope/watch/debounce/config generation | Desired resource timestamp, push logs |
| Response pushed yet NACKed | Invalid/unsupported xDS resource | NACK details, old active config |
| ACK succeeded yet traffic fails | Dataplane/upstream/application | Route/endpoint selection, packets/logs |

### 14.3. Do Not Use a Single TCP Probe as Proof xDS Is OK

From an authorized context, a TCP connect to the control plane port can succeed while:

- The server rejects the mTLS identity.
- The gRPC stream fails immediately after TLS.
- The CP controller is missing API updates.
- The proxy is rejected due to version/revision/authorization.
- The proxy still runs old active config because updates were never sent.

Network probes rule out **one layer**, not CP/proxy telemetry. Never expose xDS admin/management ports to the Internet to test.

### 14.4. Multiple Streams and Multiple Control Plane Endpoints

The CP service can load-balance across multiple instances; one proxy may connect to an unhealthy instance while others hit healthy replicas. Aggregate health checks can mask **per-instance** errors. With multiple revisions/clusters, record the target instance/revision if visible rather than assuming all instances serve updates identically.

### 14.5. Time Synchronization

A disconnect at `09:10:01 UTC` and an update at `16:10:03 ICT` are 2 seconds apart, not 7 hours. Record timezones/clock sync; xDS version/nonce are not timestamps. If logs lack sufficient correlation IDs, assign low confidence and request additional telemetry from the right owner.

## 15. SDS, Workload Certificates, and mTLS: Routes Intact Yet TLS Starts Failing

### 15.1. Data Routes and Certificate Lifecycles Run on Different Clocks

A control-plane outage might not halt HTTP traffic immediately while routes/endpoints stay active. However, workload mTLS certs, CA bundles, or trust roots have **expiration times** and require rotation. When certificates cannot refresh, endpoints can eventually hit TLS handshake failures even while RDS/CDS/EDS remain valid.

**There is no universal default TTL**: it depends on mesh version, issuer, CA/SDS model, workload policy, and security settings. Never state "after 24 hours all traffic dies" or "certs always self-rotate without the CP".

### 15.2. Separate Three Related Paths

```text
A. Istio config/control:
   Istiod -> xDS -> listener/route/cluster/endpoint updates

B. Workload identity/certificate (illustrative model):
   Proxy agent <-> CA/issuer -> workload cert/trust metadata
   Proxy agent -> SDS/local secret delivery -> Envoy TLS contexts

C. Data traffic:
   Client proxy -- mTLS using current cert/trust --> Server proxy
```

External CAs/SPIRE/CSI/sidecar agents/ztunnels vary by implementation. Never assume SDS always rides the exact same xDS ADS TCP connection to Istiod or that Istiod always signs certs directly.

### 15.3. Symptoms to Separate

| Symptom | Investigation branch |
|---|---|
| Routes active, mTLS begins failing after prolonged outage | Certificates/rotation/SDS/CA dependency |
| A group of Pods fails as new certs roll out | Trust bundle mismatch across revisions/proxies |
| TCP connect succeeds yet peer reports x509/unknown CA | mTLS identity/SAN/trust/clocks |
| Proxy restarts and lacks a workload cert | Bootstrap/agent/CA reachability and secret provisioning |
| Public ingress TLS works yet service-to-service mTLS fails | Frontend vs. internal mesh TLS leg |
| Cert valid yet HTTP 403 | AuthorizationPolicy/app auth, unlikely TLS |

### 15.4. Reading Without Exposing Private Keys

```bash
# Inspect readable cert/identity metadata using approved tooling.
# Note outputs and fields vary by Istio version.
istioctl proxy-config secret checkout-client-b -n shop

# Pod status/agent logs for the exact workload.
kubectl -n shop get pod checkout-client-b -o wide
kubectl -n shop logs checkout-client-b -c istio-proxy \
  --since=20m --timestamps --tail=200
```

`istioctl proxy-config secret` displays secret/certificate metadata and in some modes sensitive details; **never paste raw secret dumps**. If the Pod lacks an `istio-proxy` container (ambient or custom), that command does not apply. Never read Kubernetes Secret private-key data or run `openssl pkey` on production keys as a default check.

### 15.5. When TLS Fails While CP Remains SYNCED

A certificate trust issue can prevent Envoy from establishing upstream mTLS **while xDS stays ACK/SYNCED**. Conversely, mTLS data traffic can keep working during a brief CP outage. Hence you need **TLS-leg, cert-expiry, and trust evidence** beyond proxy sync status.

## 16. New Config Active, Yet Requests Keep Taking the Old Path

### 16.1. Do Not Immediately Call It Stale xDS

A proxy has the new 90/10 route weight in active RDS, yet dashboards show nearly 100% v1 traffic for several minutes. Possibilities:

- Small request sample sizes fluctuate randomly; 10% does not guarantee 1 in every 10 requests goes to v2.
- Sticky sessions, consistent hashing, source affinity, or cookie routing.
- Retries/routing policies where the first try hit v2 and fallback succeeded on v1.
- Dashboard filtering on the wrong label/cluster, or traffic crossing a different proxy.
- Requests using a long-lived HTTP/2/gRPC connection with pooling/stream binding semantics.
- Active route matches fail to hit live requests' Host/path/headers.
- Weights apply to a different route while live traffic matches a higher-precedence rule.

### 16.2. A Strong Observational Test

With approved synthetic requests matching Host/path/identity:

1. Pick an identified proxy path and record request IDs.
2. Confirm active RDS **contains the desired route**.
3. Access logs record **matched route/cluster, upstream host**, and retry attempts if any.
4. Backend v1/v2 logs show where the request ID arrived.
5. Repeat enough samples to distinguish distribution without exceeding approved load.
6. Compare against STALE proxies if any exist.

If active config is right and requests hit v1 due to policy/hashing, that **is not evidence the control plane is down**.

### 16.3. Long-Lived Connections and xDS Updates

A config update does not necessarily force-close all existing connections; draining/filter-chain replacement and HTTP/2 stream handling follow Envoy semantics. An already-open HTTP/2/gRPC stream may keep its initial upstream selection while **new requests** behave differently. Never use a single hours-old stream as the sole probe for a newly deployed route.

### 16.4. Security Policy Negative Testing

If the update changed an `AuthorizationPolicy` from allow to deny an identity, check:

- Which proxies hold the new active policy/filter version?
- How do synthetic requests with permitted vs. denied identities behave?
- Are there bypass paths, other mTLS modes, or alternate gateways?

Run only with test accounts authorized by the security owner. Never use real customer tokens to prove gaps, and never add an "allow all" policy to test.

## 17. When Traffic Fails Despite Synced xDS: Back to TCP/TLS/HTTP

### 17.1. xDS Sync Is Config State, Not Backend State

Envoy can be SYNCED on LDS/RDS/CDS/EDS while:

- The cluster has zero healthy endpoints due to outlier detection/health checks.
- EndpointSlice lists a ready Pod whose process is not listening on the port.
- CNI/NetworkPolicy/iptables/eBPF causes SYN timeouts.
- External DNS clusters fail resolution or traffic traverses an egress gateway.
- mTLS SAN/trust/CA mismatches or peer authorization denies.
- Backend returns HTTP 500/503 or gRPC UNAVAILABLE/DEADLINE_EXCEEDED.
- Envoy circuit breaker/connection pool overflows or max streams trip.
- Cross-node return path drops due to NAT/conntrack/return routing.

Therefore investigation never stops at `istioctl proxy-status SYNCED`.

### 17.2. Actual Failure Layer Table

| Client sees | Question | Measurement |
|---|---|---|
| DNS failure | Which service FQDN did the app look up; is mesh DNS capture on? | Resolver/app logs, DNS query/reply |
| TCP connect timeout | Which Pod/remote IP did the proxy send SYN to? | Access/error logs, connection telemetry, 2 PCAPs |
| TCP reset | Who sent RST? Backend, sidecar, gateway? | Captures on same tuple, proxy reset reasons |
| TLS handshake failure | Mesh peer identity/SNI/trust/cert expiry? | TLS logs, cert metadata, mTLS policies |
| HTTP 404 | Does route match Host/path? Backend 404 or proxy? | Route config, upstream status, app logs |
| HTTP 503 | No healthy upstream, cluster overflow, backend 503? | Endpoint health, proxy response flags, req ID |
| HTTP 504 | Connect/response timeout at which hop? | Per-hop timings, upstream logs, response path |
| gRPC 14 | HTTP/2/proxy stream reset or business UNAVAILABLE? | grpc-status/trailers, h2/ALPN, deadline logs |
| HTTP 200 yet wrong version | Route weight, sticky/hash, proxy path, dashboard? | Matched route/upstream host + backend request ID |

### 17.3. mTLS Does Not Equal Application HTTPS

Mesh service-to-service mTLS can protect the **TCP leg between proxies** while the app inside speaks plaintext HTTP to its local sidecar. Running `curl https://service` inside the app container can initiate app-level TLS **on top of** mesh mTLS, causing double TLS or scheme errors if the backend speaks HTTP only. Know **which TLS layer** failed instead of saying "TLS on the mesh".

### 17.4. Return to Two-Point Packet Capture When Necessary

```text
Client App -> Client Sidecar -> Node/CNI -> Server Sidecar -> Server App
            ^                                         ^
          outbound                                   inbound
          capture                                    capture
```

If requests cross external gateways or ambient waypoints, the diagram changes. Captures between sidecars see mTLS ciphertext, while app↔sidecar loopback may be plaintext. Document netns/interface, post-NAT source/dest IPs, time windows, and privacy. Never disable mTLS to "get plaintext HTTP" without approval.

### 17.5. Response Flags and Retries

Envoy access logs (depending on format) can record response flags, upstream transport failure reasons, selected clusters/hosts, retry counts, and timings. These fields distinguish proxy-generated 503s from backend-generated 503s. There is no universal schema across every mesh; verify log formats with the system owner. Retries can mask initial upstream failures and yield final HTTP 200, so **success rate** alone does not prove endpoint selection is healthy.

## 18. Ambient Mode, Waypoints, and Other Meshes: Do Not Mechanically Apply Sidecar Runbooks

### 18.1. Istio Ambient

In Istio ambient deployments, the data plane can consist of **ztunnel** for L4 and **waypoints** for L7 when attached/configured. Application Pods **do not need an Envoy sidecar** to belong to the ambient mesh. Therefore:

- `kubectl -n shop get pod checkout-client-b -o yaml` lacking `istio-proxy` does not prove the mesh is disabled.
- `istioctl proxy-status`/`proxy-config` meant for sidecar/gateway Envoy may **not give the same view** of the ztunnel datapath.
- L4 tunnel/mTLS and L7 waypoint routes/policies may live on separate proxies/agents.
- Verify workload enrollment, waypoint bindings, ztunnel/waypoint status, and metrics using **tools appropriate to the running version**.

The flow remains **control-plane desired state → config delivery to responsible data plane → applied policies/routes → packet/request outcome**, yet **proxy identities and data must be read differently**.

### 18.2. Istio Ingress/Egress Gateways Are Envoy, Yet Not the Same Proxy as Workloads

Traffic entering via an ingress gateway can evaluate RDS at the gateway, followed by backend sidecar/ztunnel. RDS SYNCED on a workload sidecar does not prove the ingress gateway received the new route. Inspect the **proxy handling the failing hop**; check routes/clusters/endpoints there rather than whichever Envoy is easiest to query.

### 18.3. Linkerd and Other Meshes

Linkerd proxy/control-plane mechanisms do not map 1:1 to Istio Envoy's LDS/RDS/CDS/EDS columns; Consul and managed meshes also differ structurally. Never use Istio command names to define "mesh healthy" in another product. General workflow:

- Vendor-specific control-plane/identity/discovery health.
- Dataplane proxy process/config version and connectivity.
- Active service/backend endpoint view.
- mTLS/identity/cert rotation state.
- Request-level logs/metrics and actual network paths.

### 18.4. Technology-Neutral Conclusion Framework

> "Proxy group A received config V at time T; proxy group B still holds V-1 because stream updates did not complete; older requests still succeed while new endpoints/policies are not active."

That phrasing is far more valuable than "Istio is broken" and applies to other control/data-separated meshes as long as evidence supports it.

## 19. Logs and Metrics: Aligning Four Milestones on One Timeline

### 19.1. Minimum Timeline to Construct

```text
09:10:00  Kubernetes route resource generation=42 updated
09:10:02  Istiod rev-A observes/recomputes config for new generation
09:10:03  xDS pushes RDS version=R100 to proxy A
09:10:03  Proxy A ACKs R100; active route shows checkout-v2 weight=10
09:10:04  Proxy B loses stream, does not ACK R100
09:10:09  Proxy B still active on R99, request ID 9fa picks checkout-v1
09:10:10  Proxy A request ID 9fb uses new route and selects v2
```

This is a **hypothetical timeline**. In real systems, Kubernetes generation and xDS version may not appear together; link them via resource names, controller logs, and active state. If you lack basis to tie two milestones, state "not yet proven which version this update maps to" instead of guessing.

### 19.2. CP Logs vs. Proxy Logs

| Source | What to look for | Limitations |
|---|---|---|
| Kubernetes API/events | Resource updates/generations, Pod/EndpointSlice changes | Does not show Envoy ACK |
| Control plane logs | Watch/reconcile, push sends, stream errors, NACK details | CP does not directly see individual requests |
| Control plane metrics | Connected proxies, push lag/queue/errors by revision | Aggregates can hide a single failing proxy |
| Proxy sync/config | ACK state and active listeners/routes/clusters/endpoints | Does not prove app success |
| Proxy access/error logs | Matched routes/upstreams, flags, TLS errors/latencies | May be sampled/disabled, custom formats |
| Backend logs/metrics | Received request IDs, latencies, HTTP/gRPC status | Will not see requests blocked earlier |
| Packet/flow logs | SYN/SYN-ACK, TLS leg, path, NAT, return flow | Does not map object-level policy without logs |

### 19.3. Avoiding Bad Inferences from "No Logs"

Missing Istiod push logs may mean logging level is low, another CP replica handled it, the event was out of scope, or no update was needed. Missing proxy access logs may mean TLS failed before HTTP, sampling dropped it, or requests hit another proxy. Zero NACKs may mean **no new response was ever sent**, not that the proxy ACKed. Record coverage and time windows for every source.

### 19.4. Mind Sensitive Data

Envoy `config_dump` can reveal cluster domains, cert/secret metadata, route matches, and internal network topology; proxy logs can reveal tokens/headers; Kubernetes Pod YAML can reveal env vars and identities. Never post full Secrets, keys, bootstraps, or packet payloads to tickets. Prefer **resource name/type/version, timestamps, statuses, authorized endpoint IPs, and request IDs**, following security ACLs.

## 20. 15-Step Runbook: Isolating CP Faults vs. Stale Data-Plane Config

### Step 1 — Identify One Specific Change

Describe the expected new route/policy/endpoint/identity, version/generation, time window, target workloads, and expected new behavior. Avoid vague claims like "mesh hasn't updated".

### Step 2 — Identify Actual Request Symptoms

From app logs/traces: DNS, TCP, TLS, HTTP/gRPC, response flags, and selected backends. Record at least one **succeeding old request** and one **misbehaving new request** if available.

### Step 3 — Inspect Mesh Mode and Proxy Path

Sidecar, gateway, ambient ztunnel/waypoint, or another mesh? Pick the exact proxy handling the flow plus cluster/namespace/revision.

### Step 4 — Snapshot Desired State

Read Kubernetes Service/EndpointSlice/VirtualService/DestinationRule/AuthorizationPolicy/PeerAuthentication or equivalent APIs; record generation, namespace, selectors/hosts, and managing owner. Do not rewrite objects yourself.

### Step 5 — Verify Control-Plane Instances for the Exact Revision

Check Pod/Deployment readiness, restarts, resource pressure, service endpoints, controller logs, and watch/push health of the **exact revision serving the proxy**.

### Step 6 — Observe Per-Proxy Sync Status

Run `istioctl proxy-status` and inspect LDS/RDS/CDS/EDS states; note SYNCED/STALE/NOT SENT alongside proxy ID/revision. Do not infer "STALE" means all Istiods are down.

### Step 7 — Inspect the xDS Path If Proxies Are Unsynced

Check proxy/agent→control-plane DNS/IP/TCP/TLS/gRPC streams; connection resets, auth/CA errors, firewall/CNI/network policies, and xDS instance. Never treat app TCP 200 as a test of xDS.

### Step 8 — Look for ACK/NACK or Why No Push Occurred

Read CP/proxy logs by resource type/name/version/nonce/timestamp. NACKs need error details; missing pushes require checking scope/discovery watches; ACKs do not guarantee traffic outcomes.

### Step 9 — Compare Active LDS/RDS/CDS on the Proxy

Run `istioctl proxy-config listeners/routes/clusters` on the exact Pod/namespace. Compare against desired host/path/weight/subset on the **actual proxy** receiving traffic. Never use another SYNCED proxy's config as a stand-in.

### Step 10 — Compare EDS Against EndpointSlice/Pods

Within the same cluster/service/subset, compare IP:port/ready/locality/health. If endpoints are stale, pinpoint when EndpointSlice changed and whether CP pushed/ACKed EDS.

### Step 11 — Check Certificates/SDS/mTLS Separately

Read cert metadata/expiry, agent/CA/mesh identity, TLS legs, and errors. Never assume LDS/RDS sync means TLS keys are valid; never print private keys.

### Step 12 — Check Backend/Network Path

If active config is right, check app listeners, NetworkPolicy/CNI, NAT/return routes, upstream TLS/HTTP/gRPC, and proxy errors. Capture packets only within approved scope.

### Step 13 — Run Least-Invasive Control Comparisons

Read-only comparison of proxy A vs. B, old route vs. new route, before/after an **existing change**, endpoint A vs. B. Never add test routes or mass-restart Pods to force sync during an incident.

### Step 14 — Write a Falsifiable Hypothesis

Example: "Proxy B did not receive new RDS V because its xDS stream broke; active route remains V-1." Prediction: CP pushed V yet B never ACKed, B's dump shows V-1, requests via B pick v1, while proxy A ACKed V and picks the new route. If B ACKed V and has the new active route, look elsewhere.

### Step 15 — Remediate Through Owner and Re-Measure End-to-End

Based on evidence, the owner fixes control-plane availability, xDS network/auth, invalid config, revision assignment, endpoint discovery, SDS/CA, or backend policy. All changes need approval, blast radius, rollback, and verification of **config propagation + request outcomes + negative security tests**, not just Pod Ready.

## 21. Ten Practical Scenarios with Evidence and Falsification

### Scenario A — Istiod Loses Availability, Old Requests Still Return 200

**Symptom:** An Istio sidecar cluster has an outage on control-plane revision `rev-a`. For 20 minutes, controller Pods of this revision are NotReady; existing sidecars keep returning HTTP 200 for `checkout-v1`. A new VirtualService raising `v2` weight to 10% never shows up on many client proxies.

**Hypothesis:** Existing proxies continue using in-memory LKG RDS/CDS/EDS. Clients whose active routes/endpoints remain valid keep succeeding, yet new updates cannot arrive via xDS. New workloads may stall waiting for dynamic config/bootstrap and fail readiness.

**Required evidence:**

- Kubernetes time window of CP outage for that exact revision, Pods/restarts/serving endpoints.
- `istioctl proxy-status` for proxies on that revision, stream connections/last pushes.
- Active RDS on one proxy showing old weights; another proxy with/without the update.
- Access logs and backend request IDs confirming old traffic hits `v1`.
- EndpointSlices and certs still valid during the window.

**Falsification:** If proxies already ACKed new RDS and active route weights are updated yet metrics still show 100% v1, inspect sticky connections/hashing, scope, or route matching. If another CP replica still serves that revision and xDS has no errors, you cannot claim total CP outage from one Pod restart.

**Do not:** Shut down all Istiods or restart all sidecars to "prove CP failed".

### Scenario B — Control Plane Healthy, Only One Node Cannot Reach xDS

**Symptom:** 98% of proxies are `SYNCED`. Five proxies on node `worker-b` are all `STALE`, even though istiod replicas are Ready and cluster-wide push latency is normal.

**Hypothesis:** NetworkPolicy/CNI/routing/DNS/TLS from node `worker-b` or its agents to the control-plane endpoint is broken; not a cluster-wide control plane outage.

**Required evidence:**

- Group proxies by node, namespace, revision, and Istiod instance.
- Proxy/agent logs showing stream disconnects/TCP timeouts/TLS alerts at matching times.
- Control-plane logs showing no ACKs from that proxy cohort.
- Read-only network/flow observability between node and CP within RBAC.
- Active config on 1–2 proxies still holding old routes.

**Falsification:** If proxies on other nodes using the same revision are also stale and CP reports widespread push failures, scope is wider than node B. If proxy B ACKed the new route, node CNI xDS issues do not explain stale routes.

**Owner direction:** Platform/network team coordinates with control-plane team; do not open all NetworkPolicies by guesswork.

### Scenario C — xDS NACKs One Resource, Old Route Continues Serving

**Symptom:** Kubernetes VirtualService updated; `istiod` is healthy and xDS streams are active. Proxy `checkout-client-b` keeps serving the old path. CP logs contain an RDS NACK citing an invalid filter/resource error.

**Hypothesis:** Envoy rejected the update and retained the previously accepted RDS configuration.

**Required evidence:**

```bash
istioctl proxy-status
istioctl proxy-config routes checkout-client-b -n shop
istioctl proxy-config clusters checkout-client-b -n shop
```

Correlate NACK details, version/nonce, resources, and active routes. Check Istio proxy version, generated policy config/features, and controller events.

**Falsification:** If no new response was ever sent to the proxy, you cannot call it a NACK because the proxy never saw the update. If RDS updated while EDS is stale, investigate endpoint discovery rather than RDS validation.

**Owner direction:** Fix the incompatible config/extension source via change control; do not "restart so Envoy forces it through".

### Scenario D — CP and Proxy SYNCED, Yet Route Is Out of Scope

**Symptom:** A new VirtualService declares `hosts: [checkout.shop.svc.cluster.local]` and `gateways: [edge-public]`. Users expect it to apply to `frontend` egress sidecars. `istioctl proxy-status` for frontend shows all SYNCED, yet RDS lacks the route.

**Hypothesis:** Policy scope/gateway/export visibility causes the control plane to **omit that route from frontend proxies**, not broken xDS.

**Required evidence:** VirtualService hosts/gateways, namespace visibility/`exportTo`, Sidecar scoping, actual destination host, proxy role, and active RDS. Check controller docs/version on scoping before calling it a bug.

**Falsification:** If the target route is actually subscribed/received and active on frontend, failure to apply is likely Host/path precedence or traffic path, not scope omission.

**Owner direction:** Mesh routing owner adjusts design if intended; avoid adding wildcard `*` that leaks routes.

### Scenario E — Stale EDS After Pod Rollover, RDS Still SYNCED

**Symptom:** After a rolling update, Service endpoints shift from `10.42.1.10` to `10.42.2.30`. Proxy A received the new EDS; proxy B still holds `10.42.1.10`. Proxy B intermittently logs upstream connect timeouts while RDS remains SYNCED.

**Hypothesis:** EDS did not update on proxy B, causing it to pick a terminated Pod.

**Required evidence:**

```bash
kubectl -n shop get endpointslice \
  -l kubernetes.io/service-name=checkout -o yaml
istioctl proxy-config endpoints checkout-client-b -n shop
istioctl proxy-status
```

Compare cluster/subset, IP:port, health/locality, timestamps, CP EDS pushes/ACKs, and access-log selected upstreams. Confirm `10.42.1.10` actually terminated.

**Falsification:** If active EDS already holds only new endpoints while the gateway returns 503, inspect outlier/health/circuit breakers/backend app rather than blaming stale EDS.

**Owner direction:** Restore the discovery/update path or fix the stale cause; do not manually alter Service ClusterIPs.

### Scenario F — Istiod Ready Yet Informer/Cache Misses Updates

**Symptom:** `istiod` is Ready and proxies hold xDS streams; Kubernetes EndpointSlice changed, yet the control plane logs no corresponding endpoint push. Several Envoys keep stale EDS.

**Hypothesis:** CP Kubernetes watch/informer/cache lag or discovery logic failed to recompute the new resource; process status and gRPC streams look fine while the **control source hasn't advanced**.

**Required evidence:** Kubernetes resourceVersion/generation/timestamps (do not treat resourceVersion as a wall-clock counter), CP controller logs/resync metrics, EDS push logs, and active proxy endpoints. Distinguish legitimately not-ready EndpointSlices from missed updates.

**Falsification:** If CP pushed a new EDS version and received a NACK from proxy B, the fault moved to per-proxy validation/delivery—no longer watch lag.

**Owner direction:** Control-plane/discovery owner investigates watches/queues/permissions/versions; do not randomly restart the cluster.

### Scenario G — Prolonged Outage Followed by Certificate mTLS Failures

**Symptom:** Many Envoys keep serving requests successfully for hours during a CP outage. Eventually service-to-service TLS handshakes begin failing, while active RDS and EDS remain unchanged.

**Hypothesis:** Agent/SDS/CA failed to rotate workload certificates or trust bundles, leading to expired certs or trust mismatches. The CP outage is not necessarily the direct cause if an external CA remained up.

**Required evidence:** Client/server workload cert expiry/NotBefore/NotAfter metadata, clocks/timezones, agent rotation logs, SDS secret state, peer TLS errors, CA/issuer availability, and xDS/RDS/EDS timestamps.

**Falsification:** If certs are valid, trusted by peers, mTLS handshake succeeds, and errors are HTTP 403 from AuthorizationPolicy, do not blame certificate expiry.

**Owner direction:** Mesh identity/PKI owner repairs rotation/trust paths per procedure; do not disable mTLS or print private keys.

### Scenario H — Two Control-Plane Revisions Create Divergent Proxy Cohorts

**Symptom:** Proxy A connects to `rev-old` with old canary routes; Proxy B connects to `rev-new` and receives new routes. Namespace label switched to `rev-new` yesterday, yet some Pods were not recreated; only the old cohort fails.

**Hypothesis:** Proxy injection/control-plane revision assignments differ across workloads. CP `rev-old` has an issue or different config logic, rather than one shared xDS stream failing across the mesh.

**Required evidence:** Pod containers/annotations/labels, proxy versions, control-plane instance/revision from sync status, logs for the exact revision, per-Pod active routes/endpoints, and change timeline.

**Falsification:** If both Pods share the same revision, identical active config, and same request path, differences may come from backend affinity/sidecar policy or app version rather than revision.

**Owner direction:** Mesh platform owner reviews revision rollout; do not restart all Pods and destroy comparison baselines.

### Scenario I — xDS SYNCED Yet Backend TLS or CNI Fails

**Symptom:** All LDS/RDS/CDS/EDS are SYNCED, and Envoy active routes and endpoints match expectations. Clients receive HTTP 503. Proxy access/error logs record upstream TLS alerts or TCP timeouts.

**Hypothesis:** Config propagation succeeded yet the **data path** from proxy to upstream failed: mTLS peer identity, listener, NetworkPolicy/CNI, routing/NAT, or backend readiness.

**Required evidence:** Selected endpoint IP:port, TCP handshake/return path, upstream TLS error reason/SNI, cert metadata, policy observability, and application logs. Follow the exact request ID/flow.

**Falsification:** If active RDS still routes wrongly and the proxy never ACKed the new config, "all SYNCED" may have been checked on the wrong proxy/time scope; re-measure the right proxy first.

**Owner direction:** Backend/service networking/PKI owner fixes the right layer; do not scale Istiod for a 503.

### Scenario J — Ambient ztunnel Has No Sidecar for proxy-config

**Symptom:** App in an ambient namespace lacks an `istio-proxy` container, so `istioctl proxy-config routes <app-pod>` fails to fetch Envoy config. A new L7 route has not taken effect.

**Hypothesis:** Workloads run over **ztunnel/waypoint** without sidecars; the wrong dataplane is being queried. A waypoint may be unattached or missing L7 config while ztunnel L4/mTLS stays healthy.

**Required evidence:** Ambient enrollment/labels, waypoint bindings/resources, version-appropriate ztunnel/waypoint availability and config/telemetry, waypoint flow logs, and request IDs/routes. Check implementation-appropriate tools.

**Falsification:** If the workload actually has a sidecar or L7 traffic terminates at another gateway, an ambient waypoint is not the dataplane handling this flow.

**Owner direction:** Pivot diagnostics to the right ambient component; do not inject new sidecars into production just to make old `istioctl` commands run.

## 22. Quick Decision Table to Avoid Confusion

| Observation | Appropriate level of inference | Discriminating check |
|---|---|---|
| Istiod Pod NotReady | One CP instance affected | Other replicas/revisions, per-proxy xDS streams |
| Istiod Ready | Process passes current probe | Watch/queue/push/NACK/connected clients |
| Old request HTTP 200 during CP outage | Existing data path/config still works | New routes/new proxies/EDS updates and cert expiry |
| Proxy `STALE` | Desync on observed type | Active config and CP stream/ACK/NACK |
| Proxy `NOT SENT` | May not subscribe to that type | Expected resource scope/dependencies |
| Proxy `SYNCED` | Tool reports xDS synced | Active match/upstream/HTTP outcome |
| CP logs `sent RDS V` | Response was transmitted | ACK/NACK, active RDS, request route |
| CP logs `NACK RDS` | Resource response rejected | Exact error and last active RDS |
| New Kubernetes VirtualService | Desired state updated | Controller watch, generated xDS, active proxy |
| EndpointSlice contains new Pod | Source discovery saw endpoint | Envoy EDS for right cluster/subset and readiness |
| EDS still holds old Pod IP | Proxy endpoint view hasn't updated | CP EDS push/ACK, scope, Pod lifecycle |
| New RDS active yet traffic hits v1 | Possible match miss/sticky/retries | Access logs matched route/upstream per request |
| SDS cert expired | Risk of TLS data failures | Agent/CA rotation, peer TLS logs, and trust bundle |
| xDS stream timeout | Proxy misses control updates on that path | DNS/TCP/TLS/gRPC, CP instance/revision |
| HTTP 503 with SYNCED | Data path/backend/security may fail | Selected upstream, backend logs, CNI/mTLS |
| Pod lacks `istio-proxy` | Possibly ambient or uninjected | Mesh enrollment, ztunnel/waypoint |
| Restarting proxy "fixes" error | State reset by restart | Root cause unconfirmed; capture before/after |
| No access logs seen | Logging may be off/traffic at another proxy | Request ID, TLS/TCP path, sampling |

## 23. Thought Lab and Safe Verification Experiments

This lesson does not ask you to trigger production incidents. Below are **designed experiments** to run only in test environments authorized by the owner.

### 23.1. Experiment 1 — Control Plane Outage While Old Traffic Keeps Running

**Lab setup (requires approval if executed):** At least two proxies already hold route V1 and live endpoints; controller can generate route V2. Simulate a CP network outage in an isolated environment with rollback.

**What to observe:**

- Before outage: CP connected, active RDS/CDS/EDS V1, V1 requests OK.
- During outage: proxy xDS disconnected yet V1 requests **may** stay OK.
- After V2 update at source: proxies lack active V2 if unreceived/unACKed.
- Proxy restarted during outage: may fail to bootstrap full dynamic config.
- After recovery: verify CP push, ACK, active RDS V2, and live request matching.

**What a single run does not prove:** Cannot generalize that every mesh/version/sidecar always preserves LKG identically. Cert expiry, endpoint lifecycle, runtime dependencies, and network paths still matter.

### 23.2. Experiment 2 — NACK vs. Disconnected

Create two groups **in the lab**:

- Group A: proxy loses xDS stream, receives no new config.
- Group B: stream stays alive, CP pushes config that the proxy NACKs.

**Prediction:** Both may keep the old route and HTTP 200, yet logs/metrics differ: A shows no new ACK due to stream failure; B shows a **NACK with error details**. Once valid config is fixed, B can receive/ACK without fixing network connectivity like A.

**Do not do in production:** Intentionally push invalid xDS or firewall-block CP ports to "compare".

### 23.3. Experiment 3 — Stale EDS vs. Backend App Error

In the lab, compare two cases:

- **Stale EDS:** proxy keeps selecting terminated Pod IP, misses new endpoint.
- **Active/right EDS:** proxy selects new Pod yet the app returns 500 or mTLS fails.

**Prediction:** Both can make dashboards show 5xx, yet **selected upstream hosts, EDS dumps, and app logs** differ. That forces investigators to rely on packets/logs rather than saying "503 = Istiod".

### 23.4. Negative Controls

An approved canary or security policy change should include:

1. Test old route still works where compatibility is required.
2. Test new route actually matches on target proxies.
3. Test unauthorized identities **remain denied**.
4. Test unready backends are excluded per policy.
5. Test new/restarted proxies in the change window if rollout demands.
6. Test after control-plane failover/reconnect and expiry windows if planned.

Avoid using production user data or real accounts to run security negative tests.

## 24. Incident Report Template Distinguishing Control and Data Planes

Data below is **illustrative only**, not an observed incident:

```text
INCIDENT ID           : MESH-CP-LKG-DEMO-008
Module/service        : NETWORK_TROUBLESHOOTING / shop-checkout
Time window           : 2026-12-08 09:10–09:35 ICT (UTC+07)
Kubernetes cluster    : prod-east (illustrative), namespace shop
Mesh mode             : Istio sidecar, Envoy; revision rev-a
Change desired        : Route checkout-v2 weight 0% -> 10%
Desired resource      : VirtualService shop/checkout-route
Kubernetes generation : 42 (illustrative)
Control-plane owner   : Istiod rev-a, two replicas (illustrative)
Istiod health         : One replica restarted, other replica serving
Watch/push evidence   : RDS pushed to proxy A; proxy B not yet ACKed
Proxy A               : checkout-client-a, xDS RDS SYNCED
Proxy A active        : v1=90%, v2=10% route
Proxy B               : checkout-client-b, RDS STALE
Proxy B active        : v1=100% route (previous known-good)
Proxy B xDS stream    : Disconnected at 09:10:03 (if verified in logs)
Proxy B NACK          : Not seen; logging coverage must be noted
Cluster endpoints     : v1/v2 EndpointSlices ready per subset
TLS/SDS state         : Workload certs valid; renewal not fully checked
Traffic evidence      : Req ID abc1 via proxy A -> v2
Traffic evidence      : Req ID abc2 via proxy B -> v1
Client outcome        : Both 200, yet canary rollout split wrong
Observed              : Per-proxy active config differs at the same time
Inferred              : Proxy B missed new RDS due to xDS delivery issue
Unknown               : TCP/TLS/CP-side cause of stream B loss
Next discriminator    : CP instance logs, proxy B xDS errors, network path
Not performed         : No proxy/Istiod restarts, no route/policy edits
Proposed owner        : Mesh control-plane + node/network team
Post-fix checks       : New ACK, right active route, canary sampling + denies
Security notes        : Do not export raw secrets, Envoy config dumps, tokens
```

### 24.1. Three Defensible Levels of Conclusion

| Level | Example | Must not infer |
|---|---|---|
| **Observed** | "Proxy B active RDS still 100% v1; Proxy A has 90/10; matching timestamps/versions." | "Global Istiod down" |
| **Inferred** | "RDS propagation/acceptance differs across proxies; xDS delivery needs inspection." | "NetworkPolicy definitely blocks xDS" |
| **Confirmed** | "Proxy B lost TCP/TLS xDS to CP endpoint at exact time, CP pushed without ACK, active config B stayed V-1, and network fix verified." | "Old config can never keep running" |

### 24.2. Handover Checklist for Prime/Owner During Real Incidents

```text
[ ] Which change was expected? Resource namespace/name, generation/time
[ ] Exact proxy serving requests (Pod/Node/revision/mode)
[ ] CP instances for exact revision, process/readiness/watch/push health
[ ] xDS transport DNS/TCP/TLS/gRPC and proxy's connected instance
[ ] Sync status LDS/RDS/CDS/EDS and expected subscriptions
[ ] Response sent/ACK/NACK + error details/nonce/version if available
[ ] Where active LDS/RDS/CDS/EDS differs from desired state?
[ ] Kubernetes Service/EndpointSlice readiness, cluster/subset mapping
[ ] SDS/workload cert metadata, expiry/rotation/CA trust, and mTLS leg
[ ] Request ID, upstream host/cluster, response flags, HTTP/gRPC status
[ ] Evidence per proxy/revision/time window, clock sync
[ ] CNI/NetworkPolicy, backend TCP listener, return path if relevant
[ ] Observed/Inferred/Unknown and next falsifying check
[ ] Owner/change approval/rollback, verification + negative controls
[ ] Log/PCAP/config dump privacy and retention
```

## 25. Common Investigation Mistakes

- **"Istiod down means all HTTP requests go down immediately."** Running Envoys can hold LKG.
- **"HTTP 200 means the control plane is healthy."** Requests may be using old active routes.
- **"Istiod Pod Running means xDS is OK for all proxies."** Check watches, streams, pushes, ACKs.
- **"One replica restarting is a full CP outage."** Multiple replicas/revisions may exist.
- **"STALE definitely means control plane down."** Could be NACK, scope, single proxy stream, or stale metrics.
- **"NOT SENT is always an error."** That resource/subscription may not be needed.
- **"SYNCED proves backends are healthy."** Routes can still pick broken endpoints.
- **"RDS SYNCED means EDS is also SYNCED."** Resource types update independently.
- **"EDS stale means Pod is NotReady."** Proxy caches and Kubernetes readiness are separate sources.
- **"EndpointSlice updated so every proxy updated."** Still requires EDS push/ACK and active endpoints.
- **"NACK means CP never sent config."** NACK normally means the proxy saw a response and rejected it.
- **"No NACK means config was ACKed."** Push may never have happened or logging is off.
- **"ACK means requests match the route."** ACK only accepts the resource; does not prove live traffic.
- **"xDS version = Kubernetes generation."** Different numbering systems and semantics.
- **"Nonce is a timestamp."** It is a protocol request/response correlation identifier.
- **"All resources sync under one global version."** Delta/SotW xDS and resource types differ.
- **"Control plane Ready means API discovery watches are always current."** Cache/queue lag is still possible.
- **"A VirtualService exists so every sidecar gets it."** Hosts/gateways/exportTo/scope may differ.
- **"Namespace label switched revision so old Pods switched too."** Verify actual proxy injection/restarts.
- **"One gateway route dump represents all proxies."** Each proxy has distinct listeners/roles/scopes.
- **"Dynamic config definitely persists across Envoy restarts."** In-memory LKG is not guaranteed durable.
- **"One long-lived gRPC stream reflects new route updates."** Streams carry existing state/pooling/affinity.
- **"10% canary means 1 in every 10 requests hits v2."** Account for sampling, routing policies, and retries.
- **"New config ACKed yet dashboard shows v1 means xDS is broken."** May be route mismatch, sticky/hashing, or metric lag.
- **"New routing/security deny rules apply immediately everywhere."** On stale proxies, enforcement updates may not have arrived yet.
- **"SDS always shares the RDS stream."** Secret/cert distribution varies by implementation.
- **"CP outage makes certs expire after fixed N hours."** TTL/rotation/CA vary by mesh.
- **"xDS SYNCED means mTLS certs are valid."** Check SDS/CA/peer trust metadata separately.
- **"Mesh mTLS is the same as app HTTPS."** It can be sidecar-to-sidecar TLS with internal app HTTP.
- **"TCP timeout to backend is definitely CP."** CNI/NetworkPolicy/NAT/return paths can fail.
- **"503 always means zero healthy endpoints."** App/gateway can emit 503 themselves.
- **"HTTP 200 means gRPC succeeded."** Check `grpc-status` trailers.
- **"No istio-proxy means mesh is inactive."** Ambient ztunnel/waypoints may serve it.
- **"istioctl proxy-config works on every mesh."** Istio sidecar/gateway differs from Linkerd/ambient.
- **"Envoy admin port can be opened to everyone for debugging."** Exposes secrets/configs and proxy control.
- **"Changing logging levels/scope is a read operation."** It mutates state and adds overhead.
- **"kubectl logs/Pod YAML has no sensitive data."** May contain identities/env/tokens.
- **"Restarting all sidecars to refresh routes is a harmless check."** Drops connections and destroys evidence.
- **"Scaling Istiod fixes all stale proxies."** NACKs, scoping, stale EDS, or cert issues need targeted fixes.
- **"Changing multiple configs at once finds root cause faster."** Destroys attribution.
- **"Measure one proxy and generalize to the whole cluster."** Partition by revisions/nodes/cohorts.

## 26. Self-Assessment Exercises with Answers

### Exercise 1 — CP Down Yet HTTP 200

`istiod` for revision A loses xDS connectivity for several minutes; previously running Envoys still return 200 on route v1. Is this a contradiction?

**Answer:** No. Proxies can serve requests using previously received last-known-good listeners/routes/clusters/endpoints. Check live proxy processes, backend reachability/valid certs, and ability to receive **new config**; never use HTTP 200 as proof the CP is healthy.

### Exercise 2 — LKG After Restart

An Envoy holds dynamic config V10 in RAM. While the control plane is down, the Envoy Pod restarts. Can you be sure the new proxy immediately uses V10?

**Answer:** No. Dynamic xDS state is not automatically persisted/recovered identically across restarts. Bootstrap config may lack LDS/RDS/CDS/EDS and depend on the control plane to sync; check startup logs/readiness/version and deployment architecture.

### Exercise 3 — What Is RDS?

Changing VirtualService route weights from v1=100% to v1=90%/v2=10%. Which xDS type directly governs route selection?

**Answer:** **RDS** for route configuration; **CDS/EDS** may also be needed for new clusters/endpoints. Never infer from one type being SYNCED that the whole request path updated.

### Exercise 4 — What Is EDS?

EndpointSlice changed Pod IP `10.42.1.10` to `10.42.2.30`, yet Envoy keeps choosing the old IP. Which type to check first?

**Answer:** **EDS** for the corresponding cluster; compare EndpointSlice/subset labels, proxy-config endpoints, push/ACK/NACK, and selected upstream hosts. If the cluster uses DNS/static discovery instead of EDS, adjust the check.

### Exercise 5 — ACK vs. NACK

Istiod sent RDS V15; Envoy NACKed V15 and kept V14 active. Does that prove the CP is down?

**Answer:** No. CP successfully sent a response; Envoy rejected it due to a resource/compatibility error. Inspect error details and config owner rather than restarting the proxy immediately.

### Exercise 6 — Does ACK Mean HTTP OK?

Envoy ACKs new CDS. Can you conclude the backend Service is ready, TLS is OK, and HTTP succeeds?

**Answer:** No. ACK only accepts cluster config; EDS endpoints, CNI, TCP listeners, mTLS, and application status must still be checked separately.

### Exercise 7 — STALE vs. NOT SENT

A proxy shows `NOT SENT` for EDS when no cluster uses EDS. Is there enough basis to call it an error?

**Answer:** No. A discovery type may not need subscriptions in that scope. Verify expected cluster/discovery policies first.

### Exercise 8 — CP Healthy, 2 Proxies Stale

Most proxies are SYNCED, while two proxies on node B are STALE. Which direction to investigate?

**Answer:** Group by node/namespace/revision, inspect proxy→CP network/TCP/TLS/xDS connections, agent logs, and per-proxy active configs; do not declare a full CP outage.

### Exercise 9 — Istiod Ready Yet Not Pushing

Kubernetes EndpointSlice updates, yet CP logs show no new push; proxies retain old EDS while xDS streams stay connected. What could it be?

**Answer:** CP watch/cache/scope/reconciliation lag or the change fell outside expected subscribed resources; inspect source timestamps/CP logs without assuming a connected stream means updates were pushed.

### Exercise 10 — Versions from Different Domains

VirtualService `metadata.generation=42` and RDS version is hash `abc123`. Can you compare "42 is newer than hash" to decide ordering?

**Answer:** No. Kubernetes generation and xDS versions do not share ordering or meaning. Correlate via resource names, CP push/ACK logs, and active config.

### Exercise 11 — Wrong Gateway Scope

VirtualService applies only to `gateways: [public-ingress]`; a client sidecar is SYNCED yet lacks that route. Is that a NACK?

**Answer:** Not yet shown. The sidecar may be **out of scope** for the resource. Check hosts/gateways/exportTo/Sidecar configs, proxy role, and logs; NACK applies only when a pushed response was rejected.

### Exercise 12 — Revision Mismatch

Namespace label switched to a new revision; an old workload still runs an old Envoy version. Can you assume the Pod is managed by the new control plane?

**Answer:** No. Pod injection/revision assignment happens at Pod creation; inspect Pod spec/labels/annotations/proxy-status rather than guessing from current namespace labels.

### Exercise 13 — SDS and Certificates

RDS/EDS are SYNCED, yet mTLS starts failing after a prolonged outage. What to check?

**Answer:** Workload cert expiry, trust bundle, agent/SDS/CA/issuer availability, peer TLS logs, and clocks. xDS route sync does not prove certificates remain valid.

### Exercise 14 — Long-Lived Stream

A gRPC stream opened before a config update keeps hitting v1, while new requests hit v2. Is xDS definitely stale?

**Answer:** No. Existing streams/connections keep prior state/selected upstreams and pooling; distinguish new requests, route matches, retries, and active config. Never force conclusions from one old stream.

### Exercise 15 — EDS Right, Proxy Returns 503

EndpointSlice/Envoy EDS are both current; proxy selects the right Pod yet TCP SYN to the Pod gets no SYN-ACK. Can you blame CP sync?

**Answer:** No basis for that. Inspect Pod listener, CNI/NetworkPolicy, routing, firewalls, mTLS/TCP path, and return traffic. Config discovery was already confirmed aligned.

### Exercise 16 — HTTP 200 Broken gRPC

HTTP/2 response status 200 with gRPC trailer `grpc-status=14`. Is that a success?

**Answer:** No. 14 = UNAVAILABLE in gRPC. Investigate route/protocol, server/backend, and deadlines; HTTP transport status does not override gRPC semantics.

### Exercise 17 — Control Plane Replica Restart

One of three control-plane Pods restarts while other proxies stay SYNCED and serving. Is that enough to conclude a system-wide control plane outage?

**Answer:** No. Map per-proxy connections to CP instances/revisions, check remaining serving replicas, stream reconnects, push lag, and impacted client ratio.

### Exercise 18 — Ambient Mode

A Pod lacks `istio-proxy` yet has ambient mode enabled; `istioctl proxy-config routes Pod` fails. What should you do?

**Answer:** Identify ztunnel/waypoint and L4/L7 enforcement points; use tools/telemetry matching the implementation/version. Do not call the Pod "unmeshed" just because it lacks a sidecar.

### Exercise 19 — Restart Cleared the Error

An engineer restarts the client Pod and the route error vanishes. Can you immediately declare "corrupt cache" as root cause?

**Answer:** No. Restarting changes many variables at once: Envoy bootstrap, connection pools, workload versions, node placement, and policy sync. Preserve logs/config snapshots before restarting, compare versions and paths, and avoid unsupported conclusions.

### Exercise 20 — Testing New Security Policies

A new AuthorizationPolicy denying identity X was saved, yet proxy B is stale and identity X still passes through proxy B. What must be reported?

**Answer:** Potential **security enforcement lag** on proxy B, not just an availability glitch. Alert security/mesh owners, check active policies and approved synthetic negative tests, impact scope, and rollback. Never exploit real user data/tokens.

### Exercise 21 — "Ready" Endpoint Still Times Out

Kubernetes Pod is Ready and EDS holds the IP:port, yet Envoy access logs report upstream connect timeout. Next check?

**Answer:** Actual Pod listener, node/CNI/NetworkPolicy/host firewalls, mTLS/return routes, and proxy→Pod PCAPs/logs for that flow; readiness/EDS do not guarantee TCP connectivity.

### Exercise 22 — Sensitive Information

You want to attach raw `/config_dump` and `istioctl proxy-config secret` onto an external support ticket for help. Should you?

**Answer:** Not by default. Those outputs can leak routing topology, identities, cert/secret metadata, or sensitive settings. Extract only minimal versions/types/route names/endpoint stats, redact, and get policy approval.

## 27. Concluding Under the "Bounded Evidence" Model

Ask five questions before writing root cause:

1. **Source state:** was the new Kubernetes/mesh policy saved and scoped to that proxy?
2. **Control plane:** did the right instance/revision observe the change, compute pushes, and serve streams?
3. **Delivery:** did the proxy receive the update, ACK or NACK? Is there a TCP/TLS/gRPC stream to the right CP?
4. **Active data plane:** are the **currently active** listeners/routes/clusters/endpoints/secrets updated and matching the flow?
5. **Request outcome:** where did client/Envoy/backend logs and packet paths show TCP/TLS/HTTP/gRPC reaching?

```mermaid
flowchart TD
  A["Resource/policy changes"] --> B{"Did exact revision CP observe?"}
  B -->|No| C["Check Kubernetes watch, scope, reconcile"]
  B -->|Yes| D{"Was update sent to proxy?"}
  D -->|No| E["Check scope/subscription/push queue"]
  D -->|Yes| F{"Did proxy ACK or NACK?"}
  F -->|NACK| G["Read rejection details + active LKG"]
  F -->|Stream lost| H["Check proxy→CP DNS/TCP/TLS/gRPC"]
  F -->|ACK| I{"Does active config match?"}
  I -->|No| J["Compare version/resource/exact proxy"]
  I -->|Yes| K{"Is traffic outcome right?"}
  K -->|No| L["Check route match, EDS, mTLS, CNI, backend"]
  K -->|Yes| M["Verify propagation across remaining proxies"]
```

An **unavailable control plane** can leave the data plane serving on old config. A **stale proxy** can stem from lost streams, NACKs, scoping, revisions, or discovery lag. A **SYNCED proxy** can still route to broken endpoints or hit mTLS/HTTP timeouts. Only by aligning **source → CP → delivery → active config → request/packet outcome** on the same proxy and time window can you separate these cases with enough certainty to fix the right layer.

**Conclusion:** To **distinguish control plane failures from stale config still running in the data plane**, never stop at `istiod` status, `istioctl proxy-status`, or HTTP 200. Verify **ACK/NACK, versions, LDS/RDS/CDS/EDS, SDS/certificates, proxy identity/revision, endpoint lifecycles, and live request logs**; separate active config from desired state before proposing changes with owner, approval, rollback, and verification. **Never modify configuration by guesswork.**
