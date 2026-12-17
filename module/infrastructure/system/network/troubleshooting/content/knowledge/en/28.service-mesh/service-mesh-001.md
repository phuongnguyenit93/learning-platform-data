# Identifying Whether Traffic Passes Through a Sidecar, Node Proxy, or Mesh Data Path

## 1. Why Can the Same Service Have Multiple Network Paths?

A Kubernetes cluster has three workloads: `frontend` calls `checkout` over HTTPS/gRPC, `checkout` calls `payments`, and a job in another namespace calls the Pod IP of `payments` directly. Monitoring shows that requests from `frontend` appear in Envoy's access logs, while requests from the job have **no logs**, even though the backend still receives them. The operations team concludes that the proxy is "dropping packets" and prepares to restart the sidecar. That conclusion is premature:

- The first request may go through the **sidecar** at the source Pod, the sidecar at the destination Pod, or both.
- The second request may go through a **shared proxy on the node**, a **node tunnel proxy** and an L7 **waypoint**, or a **direct** path without passing through an L7 proxy.
- Access logging may be disabled, sampled, logged at a different proxy, or the proxy may only observe **one direction**; not seeing a log line **does not prove** there is no interception.
- Two requests may use **different destinations, ports, protocols, source identities, DNS results, and policies**.

This lesson belongs to the **Service mesh** chapter in the **NETWORK_TROUBLESHOOTING** module. The module's goal is to diagnose from symptoms to DNS/IP/routing/TCP/TLS/HTTP using commands, packets, and logs to pinpoint the failing boundary **instead of changing mesh/CNI settings by guesswork**. The direct topic: **determining whether a specific flow goes through a sidecar, node proxy, node tunnel, waypoint, or directly along the mesh data path**.

### Learning Objectives

After this lesson, you can:

1. Distinguish the **control plane** (configuration and policies) from the **data plane** (where actual packets/streams are forwarded and processed).
2. Recognize **sidecar-per-Pod**, **node-level L7 proxy**, **node tunnel + waypoint**, and **direct/eBPF path without an L7 proxy** models.
3. Determine the **source→destination flow, port, protocol, L4/L7**, mesh enrollment, socket, route/redirect, and the actual responsible proxy.
4. Read evidence from Pod specs/labels, proxy configs/logs/metrics, CNI hooks, network captures, and request IDs.
5. Distinguish traffic **passing through an mTLS tunnel**, traffic **HTTP-processed by a proxy**, **bypassed** traffic, and traffic **going directly to the application**.
6. Separate DNS/IP/route, TCP/UDP, mTLS identity/policy, Envoy cluster/route, HTTP/gRPC upstream, and backend issues.
7. Design bidirectional, authorized, minimally invasive control checks and hand over conclusions **with bounded evidence**.

> **Environment Scope:** Mesh syntax and components depend on the product, version, CNI setup, proxy mode, and policies. Names like `shop`, `frontend`, `checkout`, `payments`, `api.example.test`, and IPs `10.40.x.x` are examples. Do not expose Envoy admin listeners externally, disable mTLS, delete NetworkPolicies/AuthorizationPolicies, restart DaemonSets, or flush conntrack just to prove a hypothesis. Only read/trace on authorized clusters; logs/pcaps may contain workload identities, headers, and sensitive data.

## 2. Four Common Data Path Patterns

### 2.1. Sidecar Proxy Running Alongside the Pod

A Pod has the app and a sidecar proxy (for example, Envoy or another proxy) in the **same network namespace**. Outbound/inbound traffic can be redirected from the app's socket/packets to the local proxy via iptables/nftables, eBPF, or another mechanism, and the proxy opens **its own connections**.

~~~mermaid
flowchart LR
    subgraph S["Source Pod netns"]
      SA["App A"] --> SP["Local sidecar proxy"]
    end
    SP --> N["Network/CNI"]
    subgraph D["Destination Pod netns"]
      DP["Local sidecar proxy"] --> DA["App B"]
    end
    N --> DP
~~~

Even though they share a netns, **the two processes are not identical**. The app may open a socket to the local proxy or the original destination may be transparently redirected; the proxy has separate inbound/outbound listeners and upstream connections. One logical request can correspond to **multiple TCP handshakes**, multiple port tuples, and multiple TLS contexts.

**The presence of a sidecar does not guarantee that every flow goes through it**: capture exclusions, port exemptions, localhost, hostNetwork, workload identity/policy, UDP/TCP family, or namespace bypass can create exceptions.

### 2.2. Centralized L7 Proxy Per Node

Some meshes/CNIs deploy an **L7 proxy on the node** (such as a single Envoy pod/process serving multiple workloads on the node), sending flows from the Pod through CNI/eBPF redirection to the proxy. There is no need for an Envoy container inside each app Pod.

~~~mermaid
flowchart LR
    subgraph A["Node A"]
      APP["App Pod"]
      HOOK["CNI/eBPF interception"]
      PX["Shared L7 proxy on node"]
      APP --> HOOK --> PX
    end
    PX --> T["Network"]
    T --> DEST["Destination Pod/app"]
~~~

Each environment may deploy the proxy at different locations/hooks: socket connect, TC ingress/egress, netfilter redirect, or tunnel. **Seeing a proxy DaemonSet on a node only proves the proxy is deployed**, not that the flow `A→B` is redirected into it. You need flow policies/maps, proxy connections/telemetry, and packet/socket evidence tied to the same request.

### 2.3. Node Tunnel + Waypoint Mesh Style

Another architecture runs a **node-level L4 tunnel proxy** for workload traffic and can use an **L7 waypoint proxy** to process HTTP/gRPC policies/routing when a workload/service is configured to use a waypoint. A familiar example is the ambient model: `ztunnel` handles the secure overlay/tunnel on the node; the waypoint serves L7 for traffic routed to it.

~~~mermaid
flowchart LR
    A["Source application Pod"] --> Z1["Node A tunnel proxy<br/>L4 identity/mTLS"]
    Z1 --> W{"Does traffic need L7 waypoint?"}
    W -->|Yes| WP["Waypoint proxy<br/>HTTP/gRPC policy"]
    WP --> Z2["Destination node tunnel proxy"]
    W -->|No| Z2
    Z2 --> B["Destination application Pod"]
~~~

This is a **logical** diagram: transport paths, HBONE/tunnel endpoints, and waypoint selection vary by implementation/version/direction. A request can be protected by an mTLS tunnel **without passing through an HTTP waypoint**. Conversely, traffic that is not mesh-enrolled, is excluded, or does not support interception may go direct.

**Do not equate "sidecarless" with "meshless"**: having no proxy inside the Pod can still involve a node tunnel and/or waypoint.

### 2.4. Direct Path Without an L7 Proxy for the Flow Under Investigation

A flow may not be intercepted by an L7 proxy and instead travel via Pod veth/CNI/host routes, with or without policy enforcement in eBPF/netfilter. **Traffic passing through an eBPF dataplane** does not mean it passed through an **HTTP L7 proxy**; eBPF may only enforce L3/L4 routing/policy or load balancing.

~~~mermaid
flowchart LR
    A["App Pod"] --> C["CNI route/policy/NAT"]
    C --> B["Peer Pod/backend socket"]
~~~

When calling something "direct", specify what is excluded: **bypassing the sidecar? bypassing the waypoint? bypassing the node L7 proxy? bypassing the L4 tunnel as well?** A flow that does not go through a waypoint may still go through a node L4 proxy; a flow that bypasses the outbound proxy at the source may still go through the inbound proxy at the destination.

### 2.5. Scope Comparison Table

| Path type | Visible components at app Pod | Observable components at node/mesh | What cannot be inferred yet |
| --- | --- | --- | --- |
| Sidecar | `istio-proxy`/`linkerd-proxy` or other sidecar container, local listeners | CNI/netfilter redirection + proxy configs | All ports go through the sidecar |
| Node L7 proxy | May have **no** sidecar | Shared Envoy/proxy process, CNI redirect policies | All Pods go through the shared proxy |
| Node tunnel + waypoint | Usually no sidecar | Tunnel daemon per node, waypoint workload | Every flow goes through the waypoint |
| Direct L3/L4 | App process/veth/socket | CNI route, eBPF/iptables policy/NAT | No policy or no end-to-end TLS |
| Special HostNetwork/VM/egress gateway | Pod may use host netns/route | Mesh gateway, node interception, or bypass | Same behavior as a regular Pod |

**Principle:** identify the **specific flow and direction**; do not assign a single architecture to the entire cluster from one isolated sign.

## 3. Control Plane, Data Plane, and Question Order

The control plane may distribute clusters/listeners/routes/certificates and mTLS/authorization policies to proxies. The data plane performs the actual **accept/forward/reset/drop**. Therefore:

- A namespace having a mesh injection or ambient enrollment label is **intent/configuration**.
- A Pod having a sidecar, a node having a tunnel DaemonSet, or a waypoint existing is **evidence that components were created**.
- A proxy being in connected/ready state is **evidence of configuration/control-plane liveness**.
- Having the right route/cluster/listener in the proxy config is **evidence that the proxy knows how to handle the flow if the flow reaches it**.
- An access-log entry, proxy counter delta, packet/socket mapping, CNI redirect event, and backend trace with the same request ID are stronger evidence that **the flow actually passed through that component**.

### 3.1. Four Questions Before Every Command

1. **Which flow?** Source workload Pod/UID/IP/namespace/service account, destination FQDN or PodIP, port/protocol, IPv4/IPv6, request ID, time.
2. **Where is interception?** App socket, sidecar, node CNI/eBPF, tunnel, waypoint, egress gateway, destination inbound path?
3. **Where are we observing from?** App Pod, Pod sidecar, node proxy, node NIC, waypoint, backend? Are logs/metrics sampled?
4. **What is known and what is unknown?** Having a sidecar does not mean the flow went through it; not seeing Envoy logs does not mean bypass.

### 3.2. Distinguishing Outbound and Inbound Directions

~~~text
A app -> A outbound proxy -> network -> B inbound proxy -> B app
          ^  may bypass                 ^  may still intercept
~~~

An outbound flow might not use a source sidecar while the destination has inbound policy; or the source uses a proxy while the destination is not mesh-enrolled. A node tunnel may handle hops individually, and a waypoint may apply to only one direction/gateway. You must state clearly **source outbound, destination inbound, L4 tunnel, L7 proxy, and direct hops**.

### 3.3. Pinning Down Transport Protocols

- TCP/HTTP1.1, HTTP/2/gRPC, opaque TCP, or UDP/QUIC?
- Does the sidecar/router actually support L7 inspection for the assigned port?
- Is mTLS proxy-to-proxy or end-to-end application TLS? Is there TLS passthrough?
- Does DNS return a Service VIP, PodIP, headless endpoints, or a proxy address?
- Does the app use an egress proxy/HTTP CONNECT outside the mesh?

A gRPC flow with TLS passthrough can **be forwarded by an L4 proxy without HTTP route telemetry**. HTTP/3/QUIC over UDP/443 may be handled differently by the mesh than HTTP/2 over TCP/443. Do not use a TCP:443 test to assert the UDP path.

## 4. Establishing Environment and Baseline Evidence Before Inspecting Proxies

### 4.1. Recording the Ticket and Timeline

~~~text
Incident ID, UTC/local timezone, first-bad/last-good:
Cluster context/namespace, mesh vendor/mode/version:
Source Pod name/UID/node/IP/service account:
Destination Service/FQDN/Pod name/UID/IP/node:
Source/destination ports, TCP/UDP, IPv4/IPv6:
TLS mode, ALPN, SNI/HTTP Host, method/path/request ID:
Observed symptom: NXDOMAIN, SYN timeout, TLS alert, 403, 503, reset:
Source/destination mesh enrollment labels/annotations:
Visible sidecar containers, node proxies, waypoints, gateways:
App container logs, proxy metrics/log availability:
Changes/rollout/policy updates, existing attempts:
Collector permission, evidence storage/privacy/retention:
~~~

A Service with multiple replicas and routing policies can select **multiple destinations**. If only one backend fails, looking at the proxy logs of another Pod will show "no requests". Record the **Pod UID/replica, actual upstream host/IP, and node** along with the trace.

### 4.2. Read-Only Commands to Select the Right Pod and Service

~~~bash
# Names and labels are examples; use the authorized cluster context
kubectl get pods -n shop -o wide
kubectl get service -n shop checkout -o wide
kubectl get pod -n shop checkout-abc123 --show-labels -o wide
kubectl describe pod -n shop checkout-abc123

# Containers, node, Pod IP, and uid for the failing instance
kubectl get pod -n shop checkout-abc123 \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.status.podIP}{"\n"}{.spec.containers[*].name}{"\n"}'

# Endpoints data for the Service if analyzing the Service path
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=checkout -o wide
~~~

These commands are read-only, though output may contain internal addresses and labels. **Do not edit labels/injection annotations** to "test another mode" before locating the flow; those changes can restart pods or alter traffic policy.

### 4.3. Labels and Annotations Are Hints, Not Proof of Data Path

For example, some environments have `istio-injection=enabled`, `istio.io/rev`, or `istio.io/dataplane-mode=ambient` labels. They may only indicate desired state: old Pods may not have been injected yet, workloads may opt out, revisions may differ, or the node CNI may not have processed them as expected. A Pod whose namespace labeling just changed may not change its networking until recreated.

Use labels to **guide checks**, then confirm container/daemon enrollment, actual proxy config, CNI redirects, and flow evidence.

### 4.4. Healthy Control Plane, Yet Requests Still Fail

A proxy connected to the control plane and reporting config "ACK" does not guarantee the app:

- Created a socket or sent a request to that destination;
- Was redirected by CNI to the right interface/port;
- Has the right mTLS identity/certificate;
- Has a healthy upstream endpoint and DNS;
- Received the expected HTTP Host/path/headers;
- Was not denied by an AuthorizationPolicy/NetworkPolicy.

You must correlate **app Pod logs → proxy/tunnel logs → backend logs**, not just look at a "mesh green" dashboard.

## 5. Determining Whether a Flow Has a Sidecar in the Pod

### 5.1. Check Actual Containers, Not Just the Namespace Name

~~~bash
kubectl get pod -n shop frontend-abc123 \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\n"}{end}'

kubectl get pod -n shop frontend-abc123 \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" ready="}{.ready}{" restartCount="}{.restartCount}{"\n"}{end}'
~~~

A sidecar may be named `istio-proxy`, `linkerd-proxy`, or a deployment-specific name. A Pod having a container named `proxy` does not prove it is a service-mesh proxy; check the image, args, owner/annotations, and known architecture. If the Pod has no sidecar, it may be **ambient/node proxy**, not bypass by default.

### 5.2. Inspecting the App and Sidecar in the Same Pod Netns

~~~bash
# Only run if the app container has ss, curl, and kubectl exec permission
kubectl exec -n shop frontend-abc123 -c app -- ss -lntup

# Read proxy container logs if that container actually exists
kubectl logs -n shop frontend-abc123 -c istio-proxy \
  --since=15m --tail=200 --timestamps
~~~

In a normal Pod, the app and sidecar **share a network namespace**, so the socket table can show sockets of both; `ss -p` only shows the owner if PID/proc visibility allows. A local proxy may have separately configured listeners, though **specific port numbers are not a universal contract across all meshes/vendors/versions**.

**Seeing no access logs** may be due to access logging being disabled, log sampling, rotation, the request not passing through the proxy, or the flow belonging to another proxy. You must gather additional negative/positive evidence.

### 5.3. Sidecar Ready Does Not Mean It Is Selected for All Traffic

A Pod spec may have a sidecar container and passing readiness probes, yet routing may bypass it:

- Excluded inbound/outbound ports or IP ranges;
- Loopback/local socket traffic not going through interception as assumed;
- Proxy startup race, init/CNI redirect not yet in place;
- Host networking or traffic originating from another process/capability;
- UDP traffic not handled by the L7 HTTP sidecar under inspection;
- Service mesh egress policy excluding the endpoint;
- The workload intentionally using a direct socket or another networking mechanism.

To know whether **a flow** goes through a sidecar, check the listener/redirect config and request traces at the sidecar with matching **time, tuple, protocol, and trace ID**.

### 5.4. Reading Proxy Configuration with Admin Tools, If Available

For Istio/Envoy sidecar environments where `istioctl` is provided by the organization, **read-only** examples:

~~~bash
# Syntax/capabilities depend on Istio version and RBAC
istioctl proxy-status
istioctl proxy-config listeners frontend-abc123 -n shop
istioctl proxy-config clusters frontend-abc123 -n shop
istioctl proxy-config routes frontend-abc123 -n shop
~~~

These commands return control/data-plane config snapshots and **do not by themselves prove traffic is flowing through the proxy**. Output may contain sensitive endpoint names and policy/metadata; do not paste secrets or full config dumps into public tickets. If not using Istio or using a different CLI version, use the tool for the **exact vendor/version**, and do not assume all meshes support `istioctl`.

### 5.5. TCP Sockets Can Sometimes Mislead

An application calls `payments:443`. Due to transparent redirection, `ss` inside the app may show a socket with the **original destination** according to the socket API, while actual packets are redirected to the local proxy. The proxy opens a new upstream connection. Seeing remote `payments:443` in `ss` **does not prove bypass**; you must examine NAT/original-destination metadata, proxy downstream/upstream connections, and netfilter/CNI hooks.

## 6. Distinguishing Node-Level Proxies from Sidecarless Direct Traffic

### 6.1. A Node Proxy Can Serve Multiple Workloads

A node-level Envoy/proxy can be a special process/Pod on each node or a subset of nodes, handling L7 authorization, visibility, and HTTP routing. It can receive traffic via CNI eBPF redirection at a **TC hook, socket hook, or netfilter**, depending on implementation. The absence of a proxy container in the source Pod does not rule out an L7 proxy.

~~~text
Source Pod App TCP/HTTP
     |
     v
CNI/eBPF policy match (flow identity, port, protocol)
     |
     +-- proxy redirect -> Shared node Envoy -> upstream
     |
     +-- L3/L4 allow/drop/route without L7 proxy
~~~

Do not treat the existence of a node proxy as proof of redirection. You need **the policy routing traffic to the proxy**, flow-specific proxy telemetry, and upstream correlation.

### 6.2. Signals to Check Before Requesting Node Tracing

1. Which CNI/mesh implementation is active? Is there an actual L7 proxy?
2. Do the workload/source identity/namespace labels belong to a policy selecting L7?
3. Do the port/protocol match a rule directing traffic into the proxy?
4. Which node hosts the source/destination Pod? Which node does the proxy process run on?
5. Does the node proxy have logs/counters/active connections for this **tuple and timestamp**?
6. Is traffic taking an alternate path: service LB, socket acceleration, hostNetwork, excluded ports?
7. Does mTLS or HTTP L7 redirect policy apply only to a subset of endpoints?

Answers must come from **authorized readable CNI/policy configs and telemetry**, not by assuming every policy applies cluster-wide.

### 6.3. Cilium/Envoy Examples Are Types of Evidence, Not Universal Commands

Some Cilium setups may use an eBPF policy/datapath and an Envoy proxy for L7. Exact observation commands vary by setup/version/CLI and where the proxy runs (DaemonSet or another configuration). When the platform team provides tools, prioritize **flow records** containing source/destination identity, verdict, L7 proxy decision, and corresponding **Envoy access logs/stats**.

Do not take a single `FORWARDED` record in eBPF L3/L4 and conclude HTTP passed through Envoy. `FORWARDED` may only confirm the packet was allowed through the policy hook. Conversely, a `DROPPED` record at CNI before the proxy explains why Envoy has no access log.

### 6.4. A Pod Can Be Subject to Two Policy Layers

Kubernetes NetworkPolicy/CNI L3/L4 and mesh AuthorizationPolicy mTLS/L7 can apply simultaneously:

~~~text
Client -> CNI eBPF/network-policy  -> shared proxy L7  -> backend
              | denied                    | HTTP 403
              v                           v
       No proxy access log         Proxy log/policy denial
~~~

A connection timeout **before the proxy** typically differs from a proxy-generated HTTP 403 or gRPC PERMISSION_DENIED. Do not use a `403` status as proof there is no packet loss at another layer; a request might reach the proxy while an upstream retry fails.

## 7. Node Tunnel, Waypoint, and mTLS in a Sidecarless Mesh

### 7.1. An L4 Tunnel Does Not Necessarily Perform HTTP Routing

In a node-tunnel ambient model, a node agent/tunnel proxy may carry workload traffic over a secure overlay channel such as **HBONE** (HTTP-based overlay transport) to the destination node, performing identity/authentication at L4. Having no waypoint does not mean traffic **is unprotected by the mesh**.

~~~text
App A (no sidecar)
    |
    +--> node A CNI capture/redirect
              |
              v
         node A tunnel proxy == secure overlay ==> node B tunnel proxy
                                                    |
                                                    v
                                               App B socket
~~~

The tunnel may encrypt the inner traffic so a physical-NIC capture only sees **outer endpoints/tunnel packets**, not HTTP paths/headers. To verify "tunneled", correlate node agent flow mappings and peer tunnel metrics, rather than just seeing TCP port 443 on the underlay.

### 7.2. Waypoints Process L7 for Configured Traffic

~~~text
App A -> source node tunnel -> waypoint Envoy -> destination node tunnel -> App B
                                  |
                                  +-- HTTP route, authorization, telemetry
~~~

**Waypoints are not a mandatory hop for every flow.** How waypoints are enrolled (namespace, service account, service/workload label, policy) varies by product/version; a service having a waypoint does not prove every source/traffic type goes through that waypoint. A flow protected by an L4 tunnel yet **having no HTTP logs at the waypoint** can be valid by design.

### 7.3. Verify Both Node Agent and Waypoint Have the Right Scope

Basic read-only commands to explore **within an authorized namespace**:

~~~bash
# Check namespace labels/enrollment intent
kubectl get namespace shop --show-labels

# Check Pod specs/labels to verify specific Pods
kubectl get pods -n shop --show-labels -o wide

# Check Gateway API objects if the cluster has the CRDs/permissions
kubectl get gateway -n shop
~~~

A Gateway object can be a waypoint or an ingress depending on **GatewayClass/labels/listeners/owner**; seeing one with `kubectl get gateway` does not automatically make it the workload's waypoint. Do not list/dump cluster-wide resources outside your permission scope. With Istio ambient, verify data plane enrollment and actual traffic using **version-appropriate ztunnel/waypoint telemetry**, not labels alone.

### 7.4. Do Not Use HTTP Access Logs to Disprove L4 mTLS

An L4 tunnel knows source identity, destination, and connection metadata, but may not record full HTTP request paths. If a client reports `connection reset`, node tunnel logs show an authorization reject, and the waypoint sees no request: traffic may have been blocked **before the L7 waypoint**, or was never configured to go through the waypoint. Prove the blocking point with L4 flow telemetry and policy, rather than inferring from missing L7 logs.

### 7.5. Which Hop Encrypts and Decrypts?

Mesh mTLS may occur **proxy-to-proxy, node tunnel-to-node tunnel, or application-to-application**. A packet capture at:

- App container: may see plaintext HTTP going into a local sidecar, or app TLS;
- Sidecar outbound: may see upstream mTLS established by the proxy;
- Node physical NIC: may see encrypted tunnel/outer transport;
- Node tunnel after decapsulation: sees inner IP/TCP flow, though possibly still without plaintext HTTP;
- Waypoint L7: may decrypt/observe HTTP depending on policy mode;
- App server: sees payload after TLS termination matching the architecture.

Do not use `tcpdump` on the underlay to claim HTTP content **does not exist** merely because HTTP headers cannot be read.

## 8. Chain of Evidence: When Can You Assert Which Component a Flow Passed Through?

### 8.1. No Single Signal Is Strong Enough for Every Mesh

To state "flow `frontend→checkout` passed through proxy X", you must connect three groups of evidence:

1. **Actual source emitting the flow:** app log/request ID, TCP/UDP tuple, and timestamp inside the source Pod.
2. **Interception and proxy receiving the flow:** CNI redirect/verdict, sidecar/node proxy inbound downstream metrics/access-log entry, or tunnel/waypoint session telemetry with matching identity/tuple/time.
3. **Post-proxy effect:** upstream TCP/TLS/HTTP connection, packets leaving the proxy, backend access log/trace with the same request ID or upstream host.

Having only a **deployed proxy** or **synchronized control-plane config** is not enough.

### 8.2. "Strong vs. Weak Evidence" Table

| Observation | Practical meaning | What must not be concluded alone |
| --- | --- | --- |
| Namespace label `istio-injection=enabled` | Intent to configure injection | Current Pods have sidecars or traffic passed through them |
| Pod containers include `istio-proxy` | Sidecar is present | All outbound/inbound flows pass through the sidecar |
| `istioctl proxy-status` synced | Config distributed per reported status | A specific HTTP request passed through the proxy |
| Node has ztunnel/Envoy DaemonSet | Node-level component exists | This workload is enrolled/matched by policy |
| Envoy route `checkout` exists in config | Proxy has a matching route if it receives the request | The request reached the right listener/virtual host |
| Proxy request counter increases by 1 | Some traffic was processed in the window | It was specifically the diagnosed request if background traffic exists |
| Proxy access log has matching request ID | One logical request entered the proxy per logging config | Enough to say prior/subsequent hops had no errors |
| CNI flow record redirect to proxy | Hook decided to send the flow to the proxy | Proxy accepted it successfully or L7 allowed it |
| Mesh node tunnel peer bytes increase | Traffic crossed the secure tunnel for that peer | Payload was HTTP or passed through a waypoint |
| Server access log has matching trace ID | Backend received the request | Which proxies were on the path to the backend |
| No proxy log seen | No record in that log source | Proxy was definitely bypassed |

### 8.3. Three Confidence Levels for Conclusions

- **Verified:** flow-specific ID/tuple and timestamp link app → interception → proxy → upstream/backend via matching logs/counters/captures; no major contradictions.
- **Likely:** deployment config + CNI policy + aggregate counters support it, but flow correlation is missing; note that direct evidence is absent.
- **Insufficient evidence:** logs are sampled/disabled, lack proxy visibility permissions, traffic is encrypted, capture was at the wrong hook, or the flow takes multiple paths.

When stating "flow **bypasses waypoint**", it is best to limit the conclusion to the **exact time/protocol/source/destination/policy scope** tested, along with coverage. **Do not prove an absolute negative for all flows** from a single test.

### 8.4. Request ID Is Not a TCP Packet Identifier

HTTP/2/gRPC can multiplex many requests/streams over a single TCP connection; a proxy can retry upstream and create **multiple attempts** for one request ID. Conversely, multiple request IDs can share one downstream connection. Use **request ID/trace span + 5-tuple + timestamp + proxy attempt/upstream host** together; do not match a packet to a request purely by sequence order.

A full L7 proxy opens a new TCP connection to the backend, so **downstream TCP sequence numbers not matching upstream** is normal. Do not call that packet tampering or loss.

## 9. Controlled Tests to Identify the Exact Flow

### 9.1. Prioritize the Failing Application Source

A client Pod `frontend-abc123` with authorized connectivity to checkout:

~~~bash
# If the app container has curl; URL and target are examples
kubectl exec -n shop frontend-abc123 -c app -- \
  curl -sS --connect-timeout 2 --max-time 8 \
  -o /dev/null \
  -w 'remote=%{remote_ip} http=%{http_code} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://checkout.shop.svc/healthz
~~~

Use the **exact failing container/source identity** and actual destination. A diagnostic Pod with different labels/service account may be treated differently by NetworkPolicy or mesh authorization. The health endpoint should be read-only and avoid excessive load; `curl` has its own proxy/environment/CA settings and does not necessarily reproduce the application client. Document the limitations.

### 9.2. Correlating an HTTP Request Across Proxy and Backend

If the system supports forwarded request IDs and the operator is authorized to use that header:

~~~bash
# Example unique request ID for testing, do not inject credentials
kubectl exec -n shop frontend-abc123 -c app -- \
  curl -sS --max-time 8 \
  -H 'X-Request-ID: mesh-diag-20261208-a01' \
  https://checkout.shop.svc/healthz
~~~

Check whether the proxy **preserves/generates/replaces** the header and whether logs record it. Adding a header can affect routing/policy, so only treat it as equivalent to real traffic if you know the system does not alter behavior based on that header. If using OpenTelemetry trace context, only use the system's standard format and tracing policy; do not fabricate invalid traceparent values.

In the report:

~~~text
request ID: mesh-diag-20261208-a01
source Pod UID/IP/service account:
client URL, actual destination, transport, HTTP version:
sidecar/node proxy or waypoint access log entry + upstream host:
CNI/tunnel flow record and verdict:
destination app/server log entry:
mismatch or missing hops, logging/sampling limitations:
~~~

### 9.3. Comparing Two Sources and Two Destination Types

To isolate source policy/mesh enrollment, the same target can be tested from:

- Client A: the exact failing application Pod;
- Client B: another Pod **with the same service account/namespace labels and policy** if genuinely equivalent;
- Service FQDN destination and PodIP destination **only when the test preserves matching Host/SNI/mTLS/policy**.

Do not arbitrarily call a PodIP over plaintext HTTP when production traffic mandates mTLS proxy: failing in that case may simply be **protective policy working as designed**.

### 9.4. Preserve Protocol and IP Family

- `curl --http2` on a client build supporting HTTP/2 can test HTTP/2, though actual negotiation must be recorded; it is not automatically equivalent to gRPC.
- `curl --http3-only` is only available on HTTP/3-enabled builds and tests QUIC/UDP; it is not a test of TLS/TCP.
- `curl -4` and `curl -6` help compare A/AAAA/IPv4/IPv6, though they may select different endpoints or routes.
- `--resolve name:port:IP` preserves the HTTP Host/SNI from the URL during a direct-IP test, but **proxy mode can change semantics**; record the remote/proxy peer.

Do not conclude "waypoint skips gRPC" if the command actually ran HTTP/1.1 on the wrong port or over a different route.

## 10. Reading Sockets and Proxy Forwarding Without Confusing TCP Endpoints

### 10.1. App Sockets May Not Reveal Which Hop Has a Proxy

~~~bash
# Only when the container has ss and exec RBAC is granted
kubectl exec -n shop frontend-abc123 -c app -- ss -ntoi
kubectl exec -n shop frontend-abc123 -c app -- ss -lntup
~~~

If the app shows remote `checkout:443`, with transparent redirection it **can still be passing through the local proxy**. A socket's original destination metadata differs from the proxy's upstream connection. Node-level eBPF/socket interception can also happen before the hook where packet-capture tools observe traffic.

### 10.2. One Logical Request, Multiple TCP Connections

~~~text
Source App socket:
  10.40.1.10:51422 -> checkout Service:443

Source sidecar downstream:
  accepts intercepted app traffic
Source sidecar upstream:
  10.40.1.10:49318 -> destination sidecar:port

Destination sidecar downstream:
  accepts mTLS from source proxy
Destination sidecar upstream:
  local connection -> app 127.0.0.1:8080

Backend app:
  sees proxy as peer or original source preserved depending implementation
~~~

This is a **logical example**; a proxy may preserve original destination, source, TCP metadata, or use sockets transparently depending on implementation. Do not assume every mesh has exactly four TCP handshakes or the same IP/port at every hop. With node tunnels, there is also an outer transport shared across flows.

### 10.3. L7 Logs Typically Distinguish Downstream and Upstream

When reading Envoy or similar proxy access logs/metrics, prioritize:

- **Downstream local/remote address**, listener/connection;
- **Upstream cluster/host/address** and retry attempts;
- Response code/response code details, reset reason, response flags;
- Route/virtual host, Host/SNI, ALPN, HTTP/gRPC status;
- Source workload identity, mTLS principal when present;
- Request ID/trace ID, bytes, duration, and start timestamp.

Do not rely on a single vendor/version-specific **response flag** to immediately assign root cause. For example, a "no healthy upstream" flag supports that the proxy could not select an upstream, without distinguishing an empty EndpointSlice, stale control plane, or unhealthy backend until you check config/health.

### 10.4. TCP RTT and TLS mTLS Are Two Separate Layers

`ss -i` can report TCP RTT/retransmissions for the **TCP leg where it runs**. Some app→sidecar proxy legs go over localhost so RTT is very low, while the proxy→destination tunnel leg has retransmissions or mTLS handshake failures. To measure end-to-end user latency, you need **app timing + per-hop proxy upstream timing**. TCP ESTABLISHED does not prove HTTP response or mTLS authorization.

## 11. Multi-Boundary Packet Capture: Do Not Capture at One Point and Conclude for the Whole Mesh

### 11.1. Identifying Points P1..P5

~~~mermaid
flowchart LR
    A["P1 app Pod/socket"] --> B["P2 sidecar or CNI redirect"]
    B --> C["P3 node proxy/tunnel egress"]
    C --> D["P4 waypoint/inbound proxy"]
    D --> E["P5 backend app"]
~~~

Across different meshes, P2/P4 in the diagram might not exist; do not invent fake hops to match a preferred architecture. **Determine from actual deployment and policy** before selecting capture locations.

### 11.2. Pod-Side Packet Capture Has Limitations and Permission Requirements

~~~bash
# Only when the app Pod has tcpdump and RBAC/capabilities allow
kubectl exec -n shop frontend-abc123 -c app -- \
  tcpdump -ni any -tttt -s 160 -c 120 \
  'tcp port 443 or tcp port 8080 or udp port 443'
~~~

- `-i any` inside a Pod only captures interfaces **in the Pod netns**, not all Pods/nodes.
- A packet may be recorded multiple times on lo/veth, and a TCP stream may be reopened by a proxy with a new tuple.
- Low snaplen reduces payload exposure but also drops TLS fields/ICMP quotes needed for inspection.
- If TLS/mTLS/tunnel encryption is used, HTTP bodies cannot be read from underlay captures.
- A BPF filter may miss outer tunnel/mTLS ports or the actual service may reside on another proxy.
- Capture drops/permissions/clocks must be recorded; **not seeing a packet does not prove the packet never existed**.

### 11.3. Node-Side Capture May Not See Inner Flows

When tunnel encapsulation happens at the node level:

~~~text
Source Pod inner:
  10.40.1.10:51422 -> 10.40.2.21:8080 TCP

Node A -> Node B underlay:
  nodeA:outer_port -> nodeB:tunnel_port
  encrypted/encapsulated payload carrying inner flow
~~~

If you only filter `tcp port 8080` on the physical NIC, you may see nothing because the wire only carries outer traffic. You must know the mesh/CNI tunneling protocol and hook; do not assume a fixed port across all vendors/versions. Use **agent/tunnel telemetry mapping workload identity→peer** and capture both sides appropriately when authorized.

### 11.4. Full Proxies Do Not Preserve TCP Seq/5-Tuple

An HTTP request entering a waypoint can be decrypted/authorized by the waypoint and sent over a new upstream TCP connection. Sequence numbers and source ports after the waypoint typically differ from before it; do not correlate by `tcp.seq` across proxies. Use **request ID + proxy downstream/upstream mapping + timestamps and backend logs**.

### 11.5. Isolating Drops Using Observation Pairs

| P1 | P2/P3 | P4/P5 | Prioritized interpretation |
| --- | --- | --- | --- |
| App does not emit request | Absent | Absent | App/DNS/proxy config before network |
| App emits SYN | CNI logs DENY/drop | Absent | CNI/NetworkPolicy or node hook |
| Redirected into proxy | Proxy downstream receives, upstream TLS fails | Backend does not receive | mTLS identity/cert/cluster/upstream |
| Node tunnel receives flow | Waypoint has no record | Backend has request | May bypass waypoint by policy; check logging/sampling |
| Proxy forwards upstream | Backend receives, returns 503 | Client receives 503 | Backend/app response, not a network drop |
| Backend returns 200 | Proxy reports downstream reset | Client errors | Return path, proxy/client timeout |
| Client does not see 200 | Proxy/backend logs both show 200 | Client timeout | Return path, connection reset/retry/timeout, or wrong correlation |

This table lists **discriminating hypotheses**, not self-proving facts. Pairs must match the same flow/time, and you must verify capture coverage and proxy retry/connection pooling.

## 12. DNS, Service VIP, Headless Endpoints, and Mesh Routing

### 12.1. DNS May Return One Address While the Proxy Chooses Another Upstream

Kubernetes Service DNS typically resolves to a ClusterIP, while the Service data plane selects an endpoint; a sidecar/mesh proxy may obtain its upstream list from service discovery/xDS, DNS capture, policy-based routing, or an egress gateway. Therefore:

- `nslookup checkout.shop.svc` returning a ClusterIP does not prove the **app's TCP socket** goes directly to the VIP;
- The proxy's upstream host/IP may differ from the cluster VIP;
- For headless Services, DNS may return Pod endpoints;
- HTTP Host/SNI/route policies may send requests to subset v1/v2 even though DNS did not change.

Record **app-resolved IP, app socket destination, selected proxy cluster/route, and actual backend Pod**. Do not blame the mesh solely from "DNS returned the right IP" or "host route to VIP exists".

### 12.2. Read-Only DNS and Service Metadata Inspection Commands

~~~bash
kubectl get service -n shop checkout -o wide
kubectl get service -n shop checkout -o yaml
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=checkout -o wide

# If the client container has the tool and exec permission
kubectl exec -n shop frontend-abc123 -c app -- \
  nslookup checkout.shop.svc
~~~

EndpointSlice contains `addresses/ports/ready/serving/terminating` and is normally tied to Service discovery, but proxy config may be stale or apply subset policies. Do not treat a single EndpointSlice snapshot as identical to dynamic proxy cluster state at the exact same millisecond. Record resource timestamps and proxy control-plane sync.

### 12.3. An Egress Gateway Is Another Hop

A policy may send external traffic through an **egress gateway** before exiting to the WAN. In that case, the app sidecar/node tunnel is working, yet gateway upstream/ACL/DNS failures can cause `502/503` or timeouts. Check source→gateway, gateway→external host, and return paths separately. Do not unilaterally "disable the egress gateway" to prove a direct route if doing so violates policy.

### 12.4. IPv4/IPv6 and Port/Protocol Context

Dual-stack Services/Pods have different IPv4/IPv6 endpoints. A TCP/443 flow may be inspected by HTTP policies, while UDP/443 QUIC bypasses the L7 proxy or takes a different path. Keep track of actual DNS A/AAAA, network source family, node/CNI routes, and mesh match config; do not take a successful `curl -4` as proof that all IPv6/UDP flows use the same proxy.

## 13. mTLS: Proving Identity and Encryption at the Right Hop

### 13.1. Which Components Perform the mTLS Handshake?

A sidecar architecture may protect **sidecar↔sidecar** with mTLS while app↔sidecar uses plaintext HTTP over localhost. A node tunnel may protect **ztunnel↔ztunnel**, while a waypoint may have separate connections/tunnels. Applications may also originate end-to-end TLS inside a tunnel.

In reports, do not write vaguely "the app has mTLS" if **mesh proxies** are actually the TLS endpoints. Specify clearly:

~~~text
Source identity: service account / workload SPIFFE principal (if present)
TLS origin: application / source sidecar / node tunnel
TLS peer: destination sidecar / node tunnel / waypoint / backend app
Transport: TCP/TLS, HBONE tunnel, UDP/QUIC, or app end-to-end TLS
Encryption observed at which capture boundary:
Authorization policy evaluated by which component:
~~~

### 13.2. Separating TLS Handshake, Peer Authentication, and HTTP Authorization

| Stage | Failure symptom | Check source |
| --- | --- | --- |
| DNS/route to proxy peer | No route, SYN timeout | App/node/sidecar socket, CNI |
| TCP/Tunnel connect | Retransmission, RST, timeout | Proxy/tunnel counters, capture |
| TLS negotiation | Alert, handshake timeout, SNI/ALPN mismatch | mTLS/proxy logs, cert validity |
| Peer identity | Invalid trust domain/SPIFFE principal, cert mismatch | Mesh identity/authn telemetry |
| Authorization | Proxy denial; may be HTTP 403/gRPC code or transport close | Authorization policy verdict and logs |
| L7 route | Missing route, unhealthy cluster, retries exhausted | Envoy route/cluster/upstream logs |
| Backend application | HTTP 4xx/5xx, timeout, DB error | Backend request trace |

An `HTTP 403` is usually an **L7 response/policy**, not proof that TCP packets failed to reach the proxy. A TCP reset may be caused by an L4 authorization reject or mTLS failure, or by an app/timeout threshold; inspect logs on the component actually generating the reset.

### 13.3. mTLS Configuration Does Not Mean a Flow Used mTLS

A policy requiring STRICT mTLS for a workload does not by itself prove the client completed the handshake or that all flows are protected. To confirm:

- Effective config of source/dest identities and ports;
- Peer certificate/identity verified by the proxy or tunnel;
- Session counters/logs/telemetry for the flow;
- Packets on the appropriate path showing encrypted outer transport or TLS negotiation (within capture limits).

**Do not decrypt TLS by exporting private keys/certificates** or disable STRICT policy in production to test. Use metrics/logs already configured for diagnostics with proper authorization.

### 13.4. Proxy Policy Failures vs. Kubernetes NetworkPolicy Drops

If CNI drops before the proxy, the proxy typically has no request log and the client may time out. If proxy HTTP authorization denies, you may see `403` with proxy response metadata; if mTLS fails, you may see a reset/alert. However, hook ordering varies by implementation, so verify the **CNI + proxy evidence pair** rather than inferring from status codes alone.

## 14. HTTP/2, gRPC, and Timeouts Across Multiple Proxy Hops

### 14.1. L7 HTTP Awareness Does Not Mean Every Protocol Is Parsed

A mesh may handle HTTP/1.1, HTTP/2/gRPC, opaque TCP, or TLS passthrough at different levels depending on protocol detection/port naming/ALPN/config. If L7 routes/policies see no requests while L4 proxy bytes increase, possible causes include:

- Traffic is treated as **opaque TCP** due to protocol identification;
- HTTP is end-to-end encrypted and not decrypted by the proxy;
- gRPC streams/HTTP2 frames are multiplexed on an existing connection;
- Requests bypass the waypoint while still traversing the tunnel;
- Log sampling/disabled logging, or the proxy only logs failed events;
- UDP/QUIC is handled on a separate path.

Do not assume every request on port 443 is readable HTTP/1.1.

### 14.2. Layered Deadlines and Timeouts

Suppose the client deadline is 2 seconds, while the proxy has an upstream timeout of 5 seconds and a retry policy of 2 attempts. The client may cancel the request after 2 seconds, the proxy reports a downstream reset, and the backend partially processes the request. Correlate:

- Client RPC deadline, app logs/timeouts;
- Proxy downstream duration, response flags, retried upstream attempts;
- Upstream connect/TLS time, pending request pool/queue;
- Backend trace, DB work, and cancellation behavior.

A `grpc-status=DEADLINE_EXCEEDED` is not automatically packet loss; HTTP/2 flow control, queueing, backend sleep, or sidecar buffering can also cause client deadlines to expire.

### 14.3. Retries Can Mask Partial Failures

A logical GET may be retried by the proxy and eventually return 200 even though an earlier backend returned 503. If you see **two backend requests for one client request**, do not immediately call it network duplication. Check proxy retry count, route policy, idempotency, upstream attempts, and backend Pod identity.

For POST or non-idempotent transactions, changing retry policies risks duplicating side effects; do not enable retries as a workaround without analyzing semantics and getting approval.

### 14.4. Splitting Latency by Hop

~~~text
Client total: 800 ms
  App DNS/connect/TLS stage
  Source proxy downstream queue
  Source proxy upstream connect or mTLS
  Node tunnel/waypoint if used
  Destination proxy processing
  Backend application/DB
  Return path and response framing
~~~

Do not add `curl time_connect + time_appconnect + time_starttransfer + time_total`, as those values are typically **cumulative timestamps from the start of the transfer**. Do not take HTTP TTFB/2 and call it one-way network delay. Record timings under the **same request ID** if attributing stages, keeping in mind that clocks across proxies/hosts may be skewed.

## 15. UDP, QUIC, DNS, and Non-TCP/HTTP Flows

### 15.1. QUIC/HTTP3 Over UDP Differs from HTTP2/TCP

A browser may use QUIC UDP/443, whereas `curl --http2` and Envoy L7 HTTP/2 routing use TCP/443. If HTTP/3 fails while HTTP/2 succeeds, you cannot conclude "L7 mesh proxy is broken" if mesh/CNI interception, UDP policy, NAT/MTU, or gateway handling differs. Use a **QUIC-capable client**, verify the actual version/protocol, and capture UDP/443.

### 15.2. DNS Can Sit Before or Inside the Mesh

Some meshes have DNS capture/proxying, while others let DNS go directly to CoreDNS; some apps use DoH/DoT outside the mesh. DNS UDP/53 flows may be excluded or handled by a node agent without appearing in HTTP proxy logs. If DNS lookups fail, inspect the **resolver config inside the exact Pod**, actual queried resolver, DNS packets/DoH, proxy settings, and logs rather than assuming "mesh skips the waypoint".

### 15.3. ICMP Ping Does Not Measure the HTTP mTLS Path

ICMP `ping` may bypass L7 proxies, match separate policies, or be blocked; a successful ICMP Echo to a Pod IP does not prove HTTP/gRPC over the mesh succeeds. Conversely, a failing ping does not prove HTTP Service traffic fails. Use ICMP as an IP/path baseline, then test the **exact TCP/UDP, Host/SNI, identity, and method**.

### 15.4. Excluded or Unenrolled Traffic

HostNetwork Pods, node processes, health probes, specific ports/IP ranges, or platform agents may have interception exemptions depending on config. Do not assume everything without a Pod sidecar goes "direct" or that all ports use mTLS. Decide based on **effective capture configuration, policy, CNI/node telemetry, and actual flows**.

### 15.5. Be Careful with Kubernetes Probes

HTTP readiness/liveness probes may hit the Pod IP from the kubelet/node and take a **different path from client mesh mTLS**. A 200 readiness probe does not prove user gRPC requests will pass through a waypoint or have valid identity. A 503 readiness probe is not enough to identify the proxy path if the probe goes directly to a management port. Compare source/kubelet, destination port/protocol, and probe settings.

## 16. Diagnostic Matrix: From Symptom to First Blocking Point

| Observed symptom | Next evidence to gather | Prioritized hypothesis | What must not be concluded alone |
| --- | --- | --- | --- |
| Pod has sidecar, no access log | Access logging/sampling, redirect rules, proxy stats | Logging disabled, bypass, flow at another proxy | Sidecar is dead |
| No sidecar, mTLS tunnel observed | Node agent/ztunnel telemetry, CNI capture | Sidecarless L4 mesh | Traffic is direct or plaintext |
| ztunnel bytes increase, waypoint has no HTTP log | Workload/waypoint enrollment, policy, request ID | L4-only path or logging gap | Not going through mesh |
| Shared Envoy on node, flow lacks L7 log | CNI policy redirect/verdict, Envoy downstream | L3/L4 forwarding or node L7 bypass | Envoy exists = all HTTP uses Envoy |
| CNI drop before proxy | CNI flow event + source/target labels | NetworkPolicy/L3-L4 rule | Envoy dropped packets |
| Source proxy receives, upstream cluster unhealthy | Proxy endpoints/config vs EndpointSlice, backend readiness | No healthy upstream/discovery/config | Client DNS is broken |
| Proxy route matches wrong Host | Envoy route/virtual host, request :authority/SNI | L7 routing policy | IP routing is broken |
| TCP connected, mTLS handshake failed | Peer identity/cert/trust/clock, TLS logs | Authentication/negotiation | HTTP application timeout |
| mTLS completed, HTTP 403 | Authz policy, JWT/claims/route logs | L7 deny or app 403 | Network ACL drop |
| Client deadline 2s, upstream response 3s | Proxy timings, retries, backend trace | Deadline/server queue/pool | One-way packet loss |
| App PodIP direct 200, mesh path 503 | Upstream cluster/sidecar/waypoint/gateway | Mesh L7 path/config | App is completely broken |
| Mesh path 200, direct PodIP 403/reset | Mesh mTLS identity, inbound policy | Direct client unauthorized | App listener is broken |
| DNS fails and proxy logs are empty | Resolver/PAC/DoH/cluster DNS path | Request never reached proxy | Waypoint dropped it |
| Only UDP/443 fails | UDP policy/NAT/PMTU, QUIC support | QUIC transport path differs from TCP | HTTP/2 proxy is dead |
| Cross-node fails, same-node works | CNI tunnel, node proxy, MTU, return route | Underlay/overlay/node issue | Whole mesh control plane is broken |
| HTTP 502 at gateway, sidecar ok | Gateway→backend connect, TLS, upstream logs | Egress/Ingress hop failure | Source app DNS is wrong |
| One replica has logs, another does not | Subset, rollout, Pod UID, endpoint selection | Config/image/version skew | Log sampling is always the cause |

This table **guides hypothesis formation**; it does not determine root cause by itself. A flow may traverse multiple proxies, and each proxy may generate different error responses or resets; identify **which component emitted the signal**.

### 16.1. The "Last Known Good Observation Point" Rule

When a client times out, find the last component confirmed to **receive the exact request/flow** and the first component with evidence of **not receiving or rejecting** it. For example:

~~~text
Client app emitted request ID=mesh-42
Source sidecar downstream received mesh-42
Source sidecar upstream connect to gateway failed
Destination waypoint log absent
Backend app log absent
~~~

Prioritize the **source sidecar upstream→gateway** boundary; there is no reason yet to claim the waypoint lost the request. However, if proxy logs are sampled, "absent" still has limitations; supplement with upstream connect errors/counters and captures before assigning blame.

### 16.2. When the Proxy Shows 200 Yet the Client Times Out

The backend/proxy may have sent 200 after the client deadline expired, the downstream connection reset, the return path dropped packets, or the log belongs to a different **retry attempt**. Compare request ID, original client connection, timestamps, downstream bytes sent/received, retry/connection pools, and backend processing. An upstream `200` does not prove the client **received** 200.

### 16.3. When the Proxy Shows 503 Yet the Backend Also Shows 200

The 503 may be from **one attempt** and the 200 from another retry request; or the proxy generated 503 due to health/outlier detection while the backend of another attempt was healthy. Correlate request/trace ID, retry index, upstream host, and Pod UID; do not attribute two unrelated records to the same request based only on hostname.

## 17. Ten Field Scenarios: How to Prove the Data Path

### Case A — Sidecar Present in Pod, Yet One Port Is Excluded

**Symptom:** Application `checkout` sends HTTP to `orders:8080` with Envoy access logs, but database calls to TCP/5432 produce no logs. The operator concludes the sidecar is failing to intercept database traffic.

**Evidence:** The Pod has a sidecar, proxy config/pod annotations show an exclusion for outbound TCP/5432, and node/veth captures show direct DB connections; access logging is enabled only for HTTP. With opaque TCP, even passing through the proxy may not generate HTTP access logs.

**Conclusion:** If the exclusion and flow evidence align, the DB port **intentionally bypasses that specific outbound proxy**. That **does not prove** DB traffic is untouched by CNI NetworkPolicy or a destination inbound proxy. Do not capture full DB payloads or remove the exclusion without approval.

### Case B — Namespace Injection Enabled, Yet Old Pod Lacks Sidecar

**Symptom:** Namespace `shop` received the injection label 10 minutes ago; one Pod has Envoy, the other does not. Two replicas behave differently.

**Evidence:** `kubectl get pod ... -o jsonpath` shows actual containers and Pod creation timestamps: the old replica was created **before** the injection change; the new replica was injected. The CNI/mesh control plane only sees a proxy from the new replica.

**Conclusion:** The label expresses **intended enrollment**; it does not retroactively add sidecars to running Pods. Evaluate rollout/recreate policies with the owner, inspect all replicas, and assess change impact. Do not blame missing logs on the old replica on Envoy dropping packets.

### Case C — Node-Level eBPF Forwards Without Redirecting to Node L7 Envoy

**Symptom:** Apps have no sidecars, nodes have a shared Envoy, HTTP requests succeed, yet Envoy logs nothing. The operator believes all HTTP must traverse Envoy.

**Evidence:** CNI flow records show L3/L4 FORWARDED while the effective L7 redirect rule does not match the source identity/dest port; node Envoy downstream counters do not increment for the flow. The backend receives the request with the expected source tuple.

**Conclusion:** Traffic can follow the **direct CNI datapath at L3/L4**, bypassing node L7 Envoy for that flow. L3/L4 forwarding can still enforce network policies. Do not treat Envoy's presence as proof of proxy-path traversal.

### Case D — Ambient Node Tunnel Has mTLS, Waypoint Sees No HTTP

**Symptom:** App Pod has no sidecar; secure tunnel counters increment, backend receives HTTP, yet waypoint logs are empty. The on-call engineer insists the client bypassed the mesh.

**Evidence:** The node tunnel records the identity flow and secure peer traffic, while effective enrollment/policy does not assign a waypoint to that workload/service/traffic. Waypoint HTTP logs do not appear, while L4 mTLS flows and backend requests correlate by time/tuple.

**Conclusion:** This can be a **mesh L4 tunnel without an L7 waypoint**, not total mesh bypass. If a waypoint is required by policy, review enrollment/waypoint routing rather than modifying CoreDNS.

### Case E — Waypoint Exists, Yet Only One Namespace/Service Uses It

**Symptom:** Two Services in the same cluster: `orders` traverses the waypoint while `payments` does not. The team suspects the proxy is flaky.

**Evidence:** Gateway/waypoint ownership/enrollment config binds to the service account/namespace/service of `orders`; `payments` is not configured to use a waypoint. Node tunnel telemetry for both flows shows mTLS, while only `orders` appears in waypoint access logs.

**Conclusion:** **Intentional difference between L4 and L7 paths**, not every service defaults to a waypoint. Verify the policy contract before proposing enrollment; do not alter proxy ports or restart the node tunnel when no fault exists.

### Case F — CNI NetworkPolicy Drops Before the Request Reaches the Proxy

**Symptom:** Client `frontend` times out, backend logs are empty, and sidecar/waypoint also have no access logs. The on-call blames the mesh control plane.

**Evidence:** CNI flow telemetry records DENY for source Pod identity → destination port with matching timestamp/tuple; source capture sees SYN while post-policy hook capture sees nothing; proxy downstream counters do not increment. Effective NetworkPolicy selects the corresponding source/dest.

**Conclusion:** Packets are blocked at the **pre-proxy CNI policy boundary** per the specific implementation. Check policy intent and approved least-privilege allow rules; do not switch mTLS STRICT or restart gateways.

### Case G — Wrong mTLS Identity/Trust Despite Healthy TCP Connect

**Symptom:** Source proxy TCP-connects to destination proxy, yet HTTP requests fail; proxy logs record TLS verification/peer identity mismatch.

**Evidence:** Source/destination proxy configs show expected trust domain/workload identity, certificate validity/issuer, and mesh policy; packet capture shows TCP establishment followed by TLS handshake failure. Client/system clocks and certificate lifetimes are checked to rule out time skew.

**Conclusion:** Prioritize **mTLS identity/cert/policy**, not DNS or TCP routing. Do not disable mTLS to "test" in production; verify issuance/rotation/control-plane distribution and restore via proper procedure.

### Case H — Proxy Returns 503 Because Upstream Cluster or Subset Has No Healthy Endpoints

**Symptom:** Direct `PodIP:8080/health` returns 200, yet mesh Service FQDN route v2 returns 503.

**Evidence:** Envoy route selects subset `version=v2`; EndpointSlices contain v1 and v2, yet v2 readiness/labels mismatch or the proxy cluster has zero healthy endpoints. Proxy response details confirm upstream selection failure.

**Conclusion:** The fault lies in **L7 routing/service discovery/endpoint subsets**, not the app socket of all Pods. Compare source proxy config sync, DestinationRule/route-equivalent, and actual endpoint readiness; update subset/canary with approval.

### Case I — gRPC Deadline Caused by Proxy Retries and Upstream Queue, Not IP Loss

**Symptom:** gRPC streams intermittently hit DeadlineExceeded after 2 seconds; `ping` and TCP RTT look fine. Node proxy/L7 logs show retries, upstream pending requests, and backend traces show large queues.

**Evidence:** Per-request traces show a 2s client deadline, proxy tries upstream A then retries B, and backend B responds after client cancellation. CNI packet loss metrics show no corresponding spike.

**Conclusion:** Prioritize timeout/retry/pool/backpressure or backend processing; do not assert zero network loss solely from ping. Do not blindly increase retries, especially for non-idempotent RPCs.

### Case J — Egress Gateway or QUIC Takes a Different Path Than HTTP/2

**Symptom:** HTTP/2 TCP/443 to an external API works through the egress gateway, yet browser QUIC/UDP443 or an app using direct UDP times out.

**Evidence:** Egress policy/routing only matches TCP/HTTP; gateway logs show HTTP2 requests and no UDP QUIC; CNI UDP verdicts/NAT timeouts or firewalls reject it; packet captures verify actual source/destination/UDP flows. Browsers may fall back to HTTP2 so users see initial slowness.

**Conclusion:** The two transports **do not necessarily share a proxy path**. Check UDP support, policies, VPN/NAT/PMTU, and fallback; do not declare the L7 TCP node proxy broken when HTTP2 works.

### 17.1. Special Situation: Opposite Results After Restart

If restarting a proxy/Pod makes the issue vanish, that is not enough to claim a proxy "memory leak" or "stale route" was the root cause. A restart simultaneously changes **connection pools, DNS/caches, certificates, control-plane config, iptables/CNI state, Pod identity/UID, and route selection**. Capture logs/stats/captures **before restarting** and compare post-restart with the same source/target/workload; without evidence, the conclusion is only **temporary recovery, root cause unverified**.

## 18. Ten Practice Exercises with Solutions

### Exercise 1 — Sidecar Present, Is the HTTP Request Guaranteed to Pass Through It?

~~~text
Source Pod containers: app, istio-proxy
Source sidecar status: Ready
Request: GET /healthz to checkout.shop.svc:8080
Source app log: HTTP 200 at 14:02:11
Source proxy access log: no matching entry
Backend app log: HTTP 200
~~~

**Task:** classify the confidence level about the proxy path and list at least five checks.

**Suggested answer:** **insufficient evidence** to claim the request bypassed the sidecar. Check (1) whether sidecar access logging is enabled/sampled; (2) actual Pod/UID/container and time; (3) capture inclusion/exclusion ports/IPs; (4) proxy downstream counters before/after with controlled background workload; (5) proxy upstream connection/cluster and TCP tuple; (6) forwarded HTTP request/trace ID; (7) localhost/hostNetwork or egress policy exemptions. Only when indicators show redirection did not match and the flow went direct on that exact path should you call it an outbound bypass within that scope.

### Exercise 2 — No Sidecar, Yet mTLS Tunnel Present

~~~text
Pod A container list: app only
Node agent telemetry: A->B secure tunnel connection
Backend B: HTTP 200
Waypoint logs: none
Waypoint not configured for B according to effective policy
~~~

**Answer:** This matches a **sidecarless mesh L4 tunnel** without passing through an L7 waypoint. "No sidecar" and "no waypoint logs" are **not enough** to conclude mesh bypass. Verify flow identity/time/peer tunnel and policy, then record that L4 mTLS was observed and HTTP waypoint does not apply.

### Exercise 3 — CNI FORWARDED and Node Envoy Logs Nothing

~~~text
CNI flow: verdict=FORWARDED, TCP/8080
Node Envoy: no access log
Effective L7 redirect: only TCP/80 for this workload
Backend: receives TCP/8080 request
~~~

**Answer:** Given matching flow and logging coverage, TCP/8080 may be traversing the **eBPF L3/L4 dataplane** without redirecting into L7 Envoy; this does not mean no policies are enforced. Correlate source identity, flow counters, node proxy scope, and timestamp.

### Exercise 4 — HTTP 403 at Source Proxy Belongs to Which Layer?

~~~text
Client TCP connected
Source proxy: downstream HTTP request received
Proxy log: authorization denied, response 403
Backend log: no matching request
~~~

**Answer:** The request reached the proxy, and the proxy processed **L7 authorization** before forwarding. Do not call this a SYN timeout or network packet loss. Inspect policy principal/mTLS identity/JWT/route/headers, and proxy-generated vs. app-generated 403. Do not disable AuthorizationPolicy namespace-wide to test.

### Exercise 5 — Proxy Routes to v2 with No Healthy Endpoints

~~~text
Direct PodIP (v1): HTTP 200
Direct PodIP (v2): HTTP 200
Service EndpointSlice: v1 and v2 addresses present
Source proxy HTTP route: checkout subset version=v3
Proxy: no healthy upstream in chosen cluster
~~~

**Answer:** Having v1/v2 in the endpoint list does not prove the proxy selected them. The route selects subset **v3**, which has no corresponding endpoints; inspect proxy route/cluster, label selectors/subset definitions, control-plane sync, and request Host/SNI. Fix the routing contract with approval rather than modifying DNS or healthy v1/v2 app listeners.

### Exercise 6 — Two Proxy Logs Have Different TCP Sequences

~~~text
Source sidecar downstream: TCP seq=71001
Source sidecar upstream:   TCP seq=280301
Waypoint downstream:       TCP seq=93321
Backend application:       request ID=mesh-diag-7
~~~

**Question:** Do differing TCP seq numbers indicate tampering/loss?

**Answer:** **No.** A full proxy opens independent TCP connections with their own sequence spaces; segments cannot be matched 1:1 across a proxy. Use request ID/trace span, proxy downstream-upstream address mapping, timestamps, retry/attempt index, and backend logs.

### Exercise 7 — App Deadline, Proxy Retries, and Backend Processing

~~~text
Client request deadline: 2 s
Proxy upstream attempt 1: connect timeout after 0.8 s
Proxy upstream attempt 2: response arrives after another 1.7 s
Client: DEADLINE_EXCEEDED at 2.0 s
Backend: eventually reports HTTP 200
~~~

**Answer:** Total timeline is roughly ≥2.5 s, exceeding the client deadline. The backend 200 may arrive **after client cancellation**; this is not enough to call the whole issue L3/L4 loss. Check proxy per-attempt times, backend queue, retry policy/cancellation, connection pool, and client deadline semantics. Do not blindly increase retries, especially for requests with side effects.

### Exercise 8 — Two Views of the 5-Tuple Through a Node Tunnel

~~~text
Inside Pod:
  10.40.1.10:51000 -> 10.40.2.21:8080 TCP

Physical NIC:
  nodeA:outer -> nodeB:tunnel, encrypted payload
~~~

**Question:** Why might BPF `tcp port 8080` on the NIC miss the request? Can you conclude HTTP bypassed the mesh?

**Answer:** The physical NIC may carry only the encrypted/encapsulated **outer transport**, hiding inner TCP/HTTP ports. To prove the tunnel, use node agent telemetry and flow identity mapping, and capture at appropriate pre-/post-encapsulation points with authorization. You cannot conclude bypass from an inner filter placed at the wrong point.

### Exercise 9 — Proxy Counters Increase, Did the App Request Definitely Hit It?

~~~text
Request under test: one GET at 15:00:00
Proxy requests_total before: 11,200
Proxy requests_total after: 11,245
Other production requests during interval: unknown
~~~

**Answer:** A delta of \(11245-11200=45\) proves the proxy processed traffic during the window, **not specifically the GET under test**. You need appropriately scoped metrics, access logs/trace IDs, or controlled background traffic. Do not infer all 45 were packets of one GET; the metric may count L7 requests rather than TCP packets.

### Exercise 10 — Propose an Experiment to Distinguish Three Datapaths

Context: `frontend` calls `checkout`, there is a source sidecar, while the destination is in an ambient namespace and a waypoint exists on the cluster; requests time out. The practitioner has **read-only Pod/config/logs access**, without node root.

**Propose at least 12 steps. Guiding answer:**

1. Pin down timestamp, client request ID, FQDN, actual IP:port, TLS/gRPC/HTTP version, and source Pod UID.
2. Read source Pod spec, sidecar presence/restartCount, and source service account.
3. Read destination Pod/UID/node, containers, readiness, and service account.
4. Read namespace/Pod enrollment labels and annotations, noting they are intent only.
5. Inspect Service/EndpointSlice and the actual selected backend to avoid picking the wrong replica.
6. Read app logs/health at both ends, and TCP/UDP listeners if exec is permitted.
7. Read source proxy control-plane sync and effective listeners/routes/clusters (if version-appropriate).
8. Check source proxy downstream + upstream logs with the request ID.
9. Read node tunnel flow metrics/logs provided by the platform owner without escalating privileges.
10. Check effective waypoint selection/enrollment for the destination Service and policy scope.
11. If a waypoint is selected, correlate waypoint L7 access log/request ID and upstream host.
12. Correlate backend HTTP/gRPC trace ID with proxy attempt/route.
13. Separate policy deny, mTLS handshake failure, L7 route miss, and backend timeout.
14. Document what is not visible **along with logging/sampling/permission limitations**.
15. Formulate falsifiable H1/H2 hypotheses and propose the next minimally invasive check.
16. Only propose changes with owner/approval/rollback once sufficient evidence exists.

### 18.1. Grading Criteria for Practical Responses

A strong answer **does not just guess the right proxy name**, it proves:

- Clear **source/destination/time/protocol**;
- What each link observed and with what confidence level;
- Separation of config intent from actual flow;
- Separation of HTTP L7 proxy from L4 node tunnel and CNI policy;
- Not equating "no log" with "bypass";
- A next verification step capable of falsifying hypotheses;
- Explicitly stated security impact/limitations.


## 19. Playbook to Investigate a Flow from Client to Backend

~~~mermaid
flowchart TD
    A["User reports timeout / TLS / 403 / 503"] --> B["Record source Pod, destination, request ID, time, protocol"]
    B --> C["Check app logs, DNS, Service endpoint, actual socket"]
    C --> D["Check source/dest enrollment and data-plane mode"]
    D --> E{"Does source actually have a sidecar?"}
    E -->|Yes| F["Sidecar listeners/config + flow logs/metrics"]
    E -->|No| G["CNI eBPF / node tunnel / shared proxy enrollment"]
    F --> H{"Flow seen by proxy or CNI?"}
    G --> H
    H -->|No record and poor coverage| I["Check permissions, logging, sampling, wrong Pod/path"]
    H -->|Downstream or tunnel seen| J["Check mTLS identity, route/cluster/policy"]
    I --> K["Collect more evidence at exact boundary"]
    J --> L{"Is an L7 waypoint applied to flow?"}
    L -->|Yes| M["Waypoint HTTP request + upstream host"]
    L -->|No| N["Record L4 tunnel/direct path and reason for L7 bypass"]
    M --> O["Destination inbound proxy and backend logs"]
    N --> O
    K --> O
    O --> P["Identify first failing hop, H1/H2, and control test"]
    P --> Q["Targeted change with approval, canary, rollback, retest"]
~~~

### Step 1 — Pin Down the Exact Request, Do Not Investigate "The Whole Mesh"

Record source workload Pod/UID/node/IP/namespace/service account; destination FQDN/Service/PodIP, port, protocol, and HTTP Host/SNI; request ID/trace ID, UTC time, and exact error. For a Service with multiple replicas, identify the **actual upstream Pod** if proxy logs provide it, rather than picking an arbitrary Pod.

Saying "API timeout" does not tell whether the flow was blocked at DNS, TCP connect, mTLS, L7 route, proxy retry, or backend queue; record **exact measurements and verbatim errors** first.

### Step 2 — Verify App and Service Are Not Pre-Mesh Issues

Collect app logs, process/socket listeners, readiness, Pod/EndpointSlice status, and DNS A/AAAA. If the app is not listening on the right PodIP:port or has an independent application TLS certificate error, do not start by modifying the proxy. If direct PodIP works while the mesh path fails, focus on interception/policy.

**Direct bypass tests are not always permitted**: with STRICT mTLS or mesh identity-based policies, plain TCP direct to PodIP may be rejected by design. Use an **approved source identity/client mode** for fair comparison.

### Step 3 — Classify Sidecar, Node-Level L7, Node Tunnel, and Waypoint

Read Pod containers and creation time, namespace labels, node/CNI mode, proxy/agent DaemonSets within your permissions, effective routing/authorization policies, and relevant Gateway/waypoint resources. **Labels are only intent; effective enrollment/redirection is data-path evidence.**

Record answers for each dimension:

~~~text
Source outbound:
  sidecar?      yes/no/unknown
  node proxy?   yes/no/unknown
  node tunnel?  yes/no/unknown
Destination inbound:
  sidecar?      yes/no/unknown
  waypoint?     yes/no/unknown
  CNI policy?   yes/no/unknown
Other:
  egress gateway? TLS termination? external LB?
~~~

There can be **multiple "yes" answers** at once. Do not force a mutually exclusive choice when a flow traverses an egress gateway + node tunnel + waypoint.

### Step 4 — Prove Interception at the Source

Correlate:

1. App socket/connection attempt (tuple/remote IP/time).
2. Redirect rule or CNI verdict applying to **source identity + port/protocol**.
3. Sidecar/node proxy/tunnel **downstream receive record** or per-flow metric.
4. Errors before/at interception (drop/denial, no route, refused, TLS failure).

If a rule exists yet no downstream record is seen, check actual rule match, proxy listener health, alternate routes/IPv6/UDP, logging coverage, and stale Pod/node identity. Do not restart the proxy before finding the cause.

### Step 5 — Check L4 Policy/Identity Before L7

When traffic passes through a tunnel/mTLS, inspect peer identity, certificate validation, trust domain, time drift, and mesh authorization. When CNI already dropped it, empty L7 logs make sense. When the TLS handshake fails, you cannot expect full HTTP request logs at the waypoint. Only once the request reaches the L7 proxy should you analyze routes, headers, JWT, HTTP codes, and upstream clusters.

### Step 6 — Waypoint Is Not a Mandatory Hop

Read effective waypoint enrollment for the target destination, protocol/port, source identity, and route config. If only an L4 tunnel applies, **missing waypoint HTTP access logs can be normal**. If a waypoint is selected, correlate the request ID at the waypoint and upstream host; if absent, check redirect/wiring/log sampling and policies.

### Step 7 — Check the Backend and Return Path

At the backend, check listener, TLS/application protocol, HTTP response, request ID, and time. A proxy may receive 503 from the backend and retry, or the backend may return 200 after the client cancelled. Correlate downstream/outbound connections, retry index, backend Pod UID, and sent response. Do not take "backend 200" as proof the client received 200.

### Step 8 — Controlled Comparison and Minimal Change

Pick H1/H2, define falsification criteria, and hold source/client/transport/Host/SNI equivalent. Use the **minimum captures/logs/metrics needed** to discriminate. Only modify policy, proxy config, app bind, Service routing, or mTLS issuance with owner, approval, and rollback. Afterward, measure the same request type, sample count, error/timeout rate, latency, and **multiple replicas/nodes** if errors are uneven.

## 20. Suggested Read-Only Command Set by Evidence Type

### 20.1. Pin Down Kubernetes Context and Pod Identity

~~~bash
# Read-only; displayed environment info may be sensitive
kubectl config current-context
kubectl get namespace shop --show-labels
kubectl get pod -n shop frontend-abc123 --show-labels -o wide
kubectl get pod -n shop checkout-abc123 --show-labels -o wide

kubectl get pod -n shop frontend-abc123 \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.status.podIP}{"\n"}{.spec.serviceAccountName}{"\n"}{.spec.containers[*].name}{"\n"}'
~~~

`kubectl config current-context` shows which cluster the CLI is targeting, preventing accidental collection from production/staging. It does not verify all credential/authorization details. Do not dump kubeconfig, tokens, or Secrets into reports.

### 20.2. App and Sidecar Logs in the Exact Window

~~~bash
kubectl logs -n shop frontend-abc123 -c app \
  --since=15m --tail=150 --timestamps

# Only if the Pod has a container named istio-proxy
kubectl logs -n shop frontend-abc123 -c istio-proxy \
  --since=15m --tail=150 --timestamps

kubectl logs -n shop checkout-abc123 -c app \
  --since=15m --tail=150 --timestamps
~~~

Some proxies do not enable stdout access logs; empty logs do not prove request bypass. If the application uses auto-generated IDs distinct from the proxy, understand header/tracing propagation. Store raw timestamps and logs securely and redact sensitive data when sharing.

### 20.3. Service Discovery and Replica Targets

~~~bash
kubectl get service -n shop checkout -o wide
kubectl describe service -n shop checkout
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=checkout -o yaml
kubectl get pods -n shop -l app=checkout --show-labels -o wide
~~~

Inspect **all EndpointSlices**, readiness/terminating conditions, ports, node affinity/traffic policy, and actual Pod UIDs. Mesh routes may select a subset that does not match all endpoints, so compare against **proxy config** before declaring Service discovery healthy.

### 20.4. Istio/Envoy-Specific Config When Using That Product

~~~bash
# Read-only, requires version-compatible istioctl and corresponding permissions
istioctl proxy-status
istioctl proxy-config listeners frontend-abc123 -n shop
istioctl proxy-config routes frontend-abc123 -n shop
istioctl proxy-config clusters frontend-abc123 -n shop

# Only when the mesh cluster actually has these CRDs
kubectl get virtualservice -n shop
kubectl get destinationrule -n shop
kubectl get authorizationpolicy -n shop
~~~

**Do not run Istio commands as universal commands for Cilium/Linkerd or every ambient mode.** The Istio CLI may not be able to query all node-level components with `proxy-config` using the same sidecar syntax. For waypoint/ztunnel, use **version-specific dedicated tooling approved by the platform team** to verify enrollment and flow telemetry.

Large proxy configs may contain internal endpoints, policy names, and certificate references; store according to access controls and minimize shared data.

### 20.5. Observing Policy Without Modifying Policy

~~~bash
kubectl get networkpolicy -n shop
kubectl describe networkpolicy -n shop
kubectl get namespace shop --show-labels
kubectl get pods -n shop --show-labels
~~~

Kubernetes NetworkPolicy applies by namespace/Pod labels and CNI enforcement; mesh AuthorizationPolicy applies according to the vendor's workload/mTLS identity/route/policy model. An L3/L4 allow rule **does not guarantee** L7 authorization, and vice versa. If CNI policy verdicts are inaccessible, record the blocker and ask the platform team for **flow-specific** records.

### 20.6. Sockets and Timings Inside the Exact Source App

~~~bash
# If the app container has ss/curl; do not install tools if minimal image
kubectl exec -n shop frontend-abc123 -c app -- ss -ntoi
kubectl exec -n shop frontend-abc123 -c app -- \
  curl -sS --connect-timeout 2 --max-time 8 \
  -o /dev/null \
  -w 'remote=%{remote_ip} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  https://checkout.shop.svc/healthz
~~~

If the container lacks a shell/tools, use an approved ephemeral/debug container, application traces, or a diagnostic source with **equivalent identity/policy**, noting remaining differences. `kubectl exec Forbidden` is an **RBAC restriction**, not network unreachable.

### 20.7. State-Changing Commands, Not to Be Run During Read-Only Steps

Operations requiring **separate change approval**, not initial evidence-gathering tools:

~~~text
kubectl rollout restart deployment/...
kubectl delete pod ...
kubectl label namespace ... istio-injection=...
kubectl annotate pod ... sidecar...
kubectl patch authorizationpolicy ...
kubectl delete networkpolicy ...
kubectl debug ... --privileged
iptables -t nat -F
nft flush ruleset
conntrack -F
systemctl restart ...
~~~

This list is only for **recognizing dangerous commands**, not instructions to run. Restarting, changing labels, deleting policies, flushing NAT/conntrack, or changing mesh revisions can impact the entire site, destroy traces, and cause downtime. Do not execute without owner, scope, approval, canary, and rollback.

## 21. Capture Quality, Clocks, and Measurement Limits

### 21.1. Clock Skew Causes Misordered Events

Source app, node proxy, waypoint, and backend logs have timestamps from **multiple machines**. If clocks drift by 50 ms, do not assume packets traveled "back in time" when waypoint logs appear before source logs. Keep UTC/timezone, time synchronization quality, known offsets, and request IDs; one-way latency diagnostics require properly synchronized clocks with known timestamping semantics.

### 21.2. Rollout-Time Snapshots Can Seem Self-Contradictory

~~~text
14:00 Pod A v1 running, Envoy cluster sends to A
14:01 Pod A terminating, Pod B v2 ready
14:02 EndpointSlice points to B
14:03 Client still uses HTTP/2 connection to A
~~~

A config snapshot at 14:02 is not automatically the state used by a request on a **connection opened at 14:00**. Proxy clusters/routes may update while long-lived streams, connection draining, and retries persist. Record control-plane config version, Pod UID, connection age, and request timestamps.

### 21.3. Captures from Virtual Interfaces Can Record Duplicates

Packets crossing Pod lo/veth/bridge/tunnel are seen at multiple capture hooks. `tcpdump -i any` or multi-interface captures may record **one logical packet multiple times**. Conversely, a full proxy sidecar opens a **genuine new connection**, also creating multiple streams for one request. You must distinguish:
- Duplicate observation of the **same packet**;
- Genuine TCP segment retransmission;
- New upstream TCP packet created by the proxy;
- Retry HTTP request created by the L7 proxy;
- Inner and outer tunnel packets.

These have different causes/metrics. Do not use total frame count as user request count.

### 21.4. Encrypted Networks Do Not Eliminate Diagnostic Capability

TLS/mTLS/HBONE hides HTTP bodies/headers in underlay captures. You can diagnose using **authorized flow metadata, proxy request IDs, upstream cluster/host, TLS handshake error counters, and backend traces**. Do not export private keys or downgrade mTLS to decrypt payloads; if deep packet inspection is required, follow the organization's security and data privacy procedures.

### 21.5. "Nothing Seen" Must Include Observation Scope

Report a negative observation like this:

~~~text
No waypoint HTTP access log entry matching request ID mesh-42
Window: 10:00:00-10:00:30 UTC
Waypoint instance(s) checked: specified proxy Pods and replicas
Logging: enabled? sampling configured? retention?
Request ID propagation: confirmed/unknown
Protocol: HTTP2/gRPC or TCP opaque?
Effective waypoint enrollment: verified/unknown
CNI/node tunnel flow for same request: verified/unknown
Conclusion: not yet evidence of total mesh bypass
~~~

This is a far better report than "waypoint saw nothing so the request went direct". Negative proof requires knowing **you looked in the right place, at the right time, and that logs would actually be generated**.

### 21.6. Security and Performance When Collecting Logs/Captures

- Limit duration, destinations, and filters; cap capture size/snaplen and check capture drops.
- Do not enable Envoy debug logs/high trace sampling in production without approval; it can increase CPU, disk, and metric cardinality.
- Do not expose the Envoy admin API on external interfaces or disable mTLS for a convenient measurement.
- Do not store tokens, bearer headers, mTLS cert private keys, or HTTP bodies containing PII in tickets.
- Store originals under retention/access policies; redact shared copies while keeping request IDs and timestamps sufficient for correlation.
- If the incident shows signs of a security breach, escalate to security/forensics and avoid restarts/flushes that wipe volatile evidence.


## 22. Fault Types to Route to the Right Component Owner

### 22.1. Assign Owners by Boundary, Not by Gut Feeling

| Evidenced fault boundary | Team/contact to coordinate | What to provide |
| --- | --- | --- |
| App did not open socket, app 5xx | Workload/application owner | Pod UID, app logs, listener, request ID |
| DNS/Service discovery wrong | DNS/platform + workload owner | Source resolver config, DNS answer, Service/EndpointSlice, timestamps |
| CNI L3/L4 policy drop | Kubernetes networking/CNI owner | Flow identity, source/destination IP, port, verdict, policy reference |
| Sidecar capture/redirect mismatch | Mesh platform + app owner | Pod revision, proxy presence, redirect config, app socket, proxy downstream |
| Node L7 proxy does not receive flow | CNI/mesh node proxy owner | Node identity, L7 policy match, redirect verdict, proxy listener/metrics |
| Node tunnel mTLS failure | Mesh identity/tunnel owner | Workload principals, tunnel peers, cert validity, error counts |
| Waypoint route/authorization deny | Mesh policy/waypoint owner | Effective enrollment, Host/route, request ID, auth decision |
| Envoy cluster no healthy upstream | Mesh service discovery + backend owner | Route subset, cluster health, endpoint and readiness |
| Egress gateway fails upstream TLS | Egress/network security owner | Gateway downstream/upstream times, TLS peer, route/policy |
| HTTP request timeout despite proxy forward | Backend/application + mesh owner | Per-attempt trace, backend queue, pool, retry/deadline |
| TLS/mTLS trust domain mismatch | Identity/cert management owner | Certificate issuer/SAN/trust context, control-plane logs |
| Cross-node underlay loss/MTU issue | Node/CNI/underlay owner | Directional capture, tunnel mapping, ICMP PTB, interface counters |

An incident may require coordinating multiple teams. **The right owner is the team authorized to inspect/change the verified boundary**, not routing every ticket containing "503" to the Service mesh team or every timeout to the DNS team.

### 22.2. Only Propose Changes When Stop Criteria and Rollback Are Known

For example, if a faulty route selects subset `v3` which has no endpoints, the change plan is not just "edit VirtualService". Specify:
- Which route/match with Host/SNI/source identity;
- EndpointSlice and Envoy cluster before the change;
- Expected outcome afterward: proxy upstream cluster has healthy endpoints, requests succeed;
- Canary scope and how to revert;
- Abort conditions if 5xx/latency rise or identity/policy becomes overly permissive.

While investigating missing proxy logs, there are no grounds to restart all sidecars and node tunnels, because that can **sever long-lived HTTP/2/gRPC connections** and destroy volatile counters.

### 22.3. Before/After Evaluation Criteria

A good retest uses the same source workload identity, destination, route/Host/SNI, protocol, and load. Report at least:

~~~text
Before:
  eligible requests N=1000, success 980, timeout 15, HTTP 503=5
  p50/p95/p99 latency, protocol and sample window
  source proxy attempts/retries, gateway and backend errors

After:
  same source/path/protocol and comparable workload
  N=1000, success ..., timeout ..., 503 ..., latency ...
  per-replica/node distribution and long-lived connection behavior

Change:
  exact object/revision, time, owner, approval, rollback
~~~

The numbers above are examples, **not SLOs**. P99 from small samples or metrics aggregated across multiple routes can hide rare errors for one source identity. A single `curl` HTTP 200 after a restart is not proof of a root-cause fix.

## 23. Twenty-Five Misconceptions That Misdiagnose the Datapath

| Misconception | Correct understanding and measurement |
| --- | --- |
| "Pod without sidecar means mesh bypass." | May use node tunnel/waypoint/shared proxy |
| "Pod with sidecar means all traffic goes through sidecar." | Exclusions, protocols, directions, hostNetwork, redirect scope exist |
| "Namespace labeled inject means old Pods are injected." | Check Pod containers and creation time |
| "Node has Envoy means every Pod's HTTP goes through Envoy." | Check flow-specific eBPF redirect and downstream telemetry |
| "eBPF FORWARDED means Envoy processed HTTP." | L3/L4 forwarding does not equal L7 interception |
| "Waypoint has no logs means no mesh mTLS." | L4 node tunnel can operate without a waypoint |
| "Waypoint resource exists means all requests use waypoint." | Check effective enrollment/service/port/protocol |
| "mTLS enabled means every flow is encrypted." | Check effective policy, peer handshake, and flow scope |
| "TCP ESTABLISHED means mTLS HTTP request is allowed." | TLS/identity/authz/route/application are independent |
| "HTTP 403 means a firewall blocked before proxy." | May be proxy/app L7 authorization |
| "HTTP 503 always means Kubernetes Service has no endpoints." | Proxy subset/cluster/backend/app can also return it |
| "No healthy upstream means backend process is dead." | May be subset/config/discovery mismatch |
| "Access log missing a request means proxy dropped it." | Logging disabled/sampled, wrong proxy/Pod, bypass, or prior-stage failure |
| "Proxy request counter increased means that exact request was processed." | Background traffic and counter scope may mix |
| "Server received request means all proxies participated." | Backend may have received direct or alternate path |
| "TCP seq mismatch across two proxies means packet tampering." | Full proxy opens connections with new sequence spaces |
| "Same request ID means only one upstream attempt." | Retries/hedging/fan-out can create multiple attempts |
| "Proxy upstream 200 means client received 200." | Downstream cancel/reset/timeout/return path |
| "Missing inner TCP port on physical NIC means packet lost." | Tunnel encapsulation/encryption hides inner headers |
| "`tcpdump -i any` sees all node traffic." | Only current network namespace/hook, with duplicates |
| "Ping works so gRPC over mesh definitely works." | ICMP has different path/policy than TCP mTLS/HTTP2 |
| "HTTP2/TCP works so HTTP3/QUIC works too." | UDP/443 has different policy/NAT/MTU/mesh path |
| "Proxy-status synced proves request went through proxy." | Only config/control-plane status |
| "Port-forward succeeding verifies mesh policy." | Port-forward has an alternate path and source identity |
| "Restarting mesh components is a risk-free test." | Resets pools/config, cuts streams, loses evidence |

**Summary:** separate **component presence**, **effective config**, **actual interception**, **per-flow proxy/tunnel forwarding**, and **backend outcome**. Those are five distinct levels of evidence.

## 24. Handover Investigation Report Template

~~~text
INCIDENT ID / severity / owner / time window + timezone:
Cluster/context, Kubernetes version, mesh vendor/mode/revision:
Source Pod name/UID/namespace/node/IP/labels/service account:
Destination FQDN/Service/Pod UID/node/IP/port/protocol:
HTTP method, path, Host/SNI, ALPN/HTTP version, TLS mode:
Application request ID, trace ID, actual remote 5-tuple:
User symptom exact: DNS/TCP timeout, reset, TLS alert, 4xx/5xx:
Application logs and socket evidence at source/destination:
Kubernetes Service/EndpointSlice ports and readiness:
Source sidecar presence, image/revision, proxy readiness:
Destination sidecar presence, image/revision, proxy readiness:
Node proxy L7 mode, CNI redirect policies and flow verdict:
Node tunnel/ztunnel enrollment, peers, L4 mTLS status:
Waypoint configured/effective? target and route selection:
Egress/Ingress gateway path, if any:
Effective mesh authorization, identities, trusted principals:
Source proxy downstream listener/access log/request ID:
Source proxy upstream cluster/host/attempts/TLS/error:
CNI hook before/after redirect evidence:
Node proxy downstream/upstream evidence, if used:
Tunnel flow/peer counters and encrypted outer path:
Waypoint downstream/upstream HTTP record, if used:
Destination proxy inbound/app connection evidence:
Backend HTTP/gRPC status and request trace:
Packet capture points, timestamps, snaplen, filters, drops:
Original/translated/outer tuples, tunnel mapping and retries:
DNS resolution, route, TCP RTT/retransmission, TLS errors:
Clock synchronization quality across participating nodes:
Capture/log/metric coverage, disabled logging/sampling:
Last confirmed successful boundary and first suspected failure:
Hypothesis H1, supporting records and test that can falsify:
Hypothesis H2, supporting records and test that can falsify:
Verified conclusions vs uncertain or unavailable evidence:
Action proposal, approval, impacted identities and services:
Canary/rollback, before-after per-flow/per-node metrics:
Evidence paths, redaction, access controls and retention:
~~~

### 24.1. Example of a Verifiable Conclusion

> "The HTTP/2 flow from `frontend-abc123` to `checkout.shop.svc:8080` at 10:24 UTC appeared in the source sidecar downstream log with request ID `mesh-42`. Proxy upstream connect to cluster `checkout-v2` failed with no healthy endpoints; the proxy returned 503, and the backend recorded no request with that ID. EndpointSlice and the selected subset show version v2 currently has no Ready endpoints. Evidence isolates the failure **to proxy upstream discovery/route subset**, not source DNS or app TCP sockets. Check subset configuration and v2 rollout, canary approved changes, and retest the same source/route."

What makes a report valuable is **location, direction, request ID, layer, and measurements**, not listing many tools that were run.

### 24.2. Example When Evidence Is Insufficient

> "Source app recorded a timeout; Node Envoy proxy is deployed yet has no matching access log during the 30-second check. Logging enabled/sampling and CNI L7 redirect policy for the source identity are not yet verified. Therefore **we cannot yet classify the flow as proxy bypass, pre-proxy drop, or unlogged by proxy**. Requesting platform team to provide CNI redirect verdicts and node proxy downstream metrics by tuple/time. No configuration changes made."

A **clearly bounded** report is better than an unsupported root cause.

## 25. Summary: Prove the Flow, Do Not Guess by Proxy Name

- **Sidecar, node-level proxy, node tunnel, and waypoint are different data plane architectures.** One cluster can have multiple path types depending on workload, direction, port, and protocol.
- **No sidecar does not mean no mesh.** A node tunnel can enforce L4 mTLS without an L7 waypoint. A shared node Envoy may only receive flows matching L7 redirect policy.
- **Having a proxy does not prove all traffic traverses the proxy.** Pod labels/control-plane sync/proxy readiness are configuration signals; you need flow-specific interception and downstream/upstream evidence.
- **Report accurately per hop:** source outbound, node CNI, node L4 tunnel, waypoint L7, destination inbound, app, egress/ingress gateway. "Mesh bypass" is overly broad if you only checked for missing waypoint logs.
- **Correlate request ID/trace with tuple/time and proxy attempts.** Full proxies create new upstream TCP connections; HTTP retries can create multiple attempts; do not rely solely on TCP sequence numbers or a single proxy counter.
- **Separate DNS/IP/routing, TCP/UDP, mTLS identity, L7 authorization, route/cluster, and backend.** Timeouts, 403s, and 503s can originate at very different boundaries.
- **Capture at the right points and know the limits:** tunnels hide inner packets; eBPF redirection may occur before capture hooks; no log/no packet is only valid when coverage is confirmed.
- **Keep source identity, Host/SNI, port/protocol, and timing equivalent** during control comparisons. Plain PodIP tests may be rejected by mesh mTLS according to policy.
- **Do not restart sidecars/ztunnel/waypoint or delete policies without evidence and change approval.** Preserve logs, telemetry, request IDs, actual config, and have a rollback.
- **Conclusions must include confidence levels:** verified, likely, or insufficient data; state clearly where to measure next if evidence is missing.

**Final Principle:** Before asking "did this request go through the service mesh?", ask **"which flow, from which Pod/identity, to which IP:port/protocol, at which hook did interception occur, which proxy/tunnel/waypoint actually received and forwarded it, and did the backend receive that exact request ID?"**. Only after answering that chain should you decide to fix the right component; otherwise, continue measuring and running controls instead of altering the mesh by guesswork.
