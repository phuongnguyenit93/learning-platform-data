# Comparing Proxied Paths with Direct Connections

A Kubernetes application calls **https://payments.shop.svc.cluster.local** and receives HTTP 503. Testing a connection to the backend **Pod IP** sometimes succeeds, leading the operations team to declare: "The service mesh broke the network, because calling direct still works." That conclusion can be wrong: **Pod IP does not mean bypassing the proxy**. In the sidecar model, both the client's outbound traffic and the backend's inbound traffic can be redirected through Envoy; in the ambient model, the L4 layer can be handled by **ztunnel** and the L7 path can pass through a **waypoint proxy**. Even when the target is a Pod IP, at least one proxy may still participate.

This lesson belongs to the **Service mesh** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to diagnose from symptoms to DNS, IP, routing, TCP, TLS, and HTTP/gRPC by identifying the **actual path of each request** and correlating evidence across the application, proxy, Kubernetes Service, CNI, and backend. Learners distinguish faults caused by **proxy processing/routing/mTLS** from faults in **direct underlying network connectivity**, rather than changing configs or disabling the mesh by guesswork.

Examples use namespace **shop**, workload **frontend**, Service **payments**, Pod IP **10.244.2.15**, Service ClusterIP **10.96.12.34**, Service port **80**, application port **8080**, hostname **payments.shop.svc.cluster.local**, and illustrative identities/paths. This is **illustrative lab data**, not representative of real CIDRs or deployment policies. Read-only inspection commands and tests must remain within authorized namespaces, clusters, and workloads; operations that alter proxy policies, mTLS, or iptables must go through change approval.

## 1. Learning Outcomes

After this lesson, learners can:

1. Describe **application → outbound proxy → destination proxy → backend** and **direct application → backend** paths, along with ambient variants.
2. Distinguish the **target IP/port requested by the application**, the **upstream actually selected by the proxy**, and the **backend destination after Service translation/NAT**.
3. Understand **sidecar injection, transparent interception, egress/inbound listeners, Envoy xDS, mTLS SPIFFE identity**, and the differences between sidecars and ambient ztunnel/waypoint.
4. Design tests via **Service DNS**, **ClusterIP**, **PodIP**, **localhost**, and a **verified proxy-free path** without accidentally breaking security policies.
5. Use **kubectl, istioctl** (if using Istio and installed), proxy logs, metrics, routes/EndpointSlices, and packet captures to isolate issues.
6. Recognize failures caused by **No Route/No Healthy Upstream, upstream connect failure, mTLS authorization, retries, timeouts, L7 routing**, and **CNI/NetworkPolicy/routing**.
7. Write conclusions with confidence levels, propose minimal changes, and verify acceptance on the exact path users take.

## 2. Why Can the Same URL Traverse Multiple Layers?

In an environment **without a service mesh**, a client Pod can use Service DNS, a Service VIP, and the node dataplane to reach a backend Pod:

~~~mermaid
flowchart LR
    A["App client"] --> D["Service DNS"]
    D --> S["ClusterIP / Service dataplane"]
    S --> B["Backend Pod socket"]
~~~

In a **sidecar service mesh** model, connections can be intercepted and routed through proxies:

~~~mermaid
flowchart LR
    A["Client application"] --> I["Outbound interception"]
    I --> E["Client sidecar proxy"]
    E --> N["Service/endpoint routing and CNI"]
    N --> P["Destination sidecar proxy"]
    P --> B["Backend application"]
    C["Mesh config/control plane"] -.-> E
    C -.-> P
~~~

Both diagrams describe **logical** flows, not a guarantee that every packet traverses the same sequence of IP hops. A sidecar can receive traffic via iptables/nftables/CNI interception and **originate a new upstream connection**. Then the app's TCP connection to the proxy **is not the same TCP connection** as the proxy's connection to the backend. NAT, conntrack, tunnels, and identity can also make observed source/destination addresses differ at each point.

**There is no single "direct" path:** direct to **PodIP** differs from direct to an **application socket without a proxy**, and both differ from **ClusterIP** handled by kube-proxy/eBPF. You must define the exact "direct" conditions before comparing results.

## 3. Four Path Types to Distinguish

| Path type | Logical example | Can it pass through mesh? | What is tested |
| --- | --- | --- | --- |
| **A. Service DNS** | frontend → payments.shop.svc:80 | Yes, L4/L7 depending on mesh | DNS, service discovery, proxy routing, backend |
| **B. Service VIP** | frontend → 10.96.12.34:80 | Yes | Excludes part of DNS; proxy and Service dataplane can still participate |
| **C. Pod IP** | frontend → 10.244.2.15:8080 | **Possibly** | Reaching one endpoint; does not automatically prove proxy bypass |
| **D. Verified true bypass** | Authorized source → backend IP:port on unintercepted path | No within verified scope | L3/L4/backend app without that proxy's policy |
| **E. Backend local** | Inside backend → 127.0.0.1:8080 | Depends on listener/interception | Local app health; does not prove source↔backend path |

**Key point:** Comparing A, B, C, and D is only valid when recording **source identity/namespace/node, actual IP/port, HTTP Host/SNI, mTLS mode, request path, proxy presence, and timestamp**. Using the same PodIP with a different **Host** can cause HTTP virtual host routing to behave differently; using the same TLS IP with a different **SNI** can select a different certificate.

## 4. Sidecar Injection Does Not Mean Every Flow Is Intercepted

In a sidecar-based service mesh, a Pod can contain:

~~~text
Pod frontend:
  container app
  container istio-proxy / Envoy (example)
  shared network namespace
  interception rules configured by init/CNI

Pod payments:
  container payments-app
  container proxy sidecar
  shared network namespace
~~~

**Containers in the same Pod share a network namespace**, though they run separate processes and may have different permissions and filesystems. Interception can use **iptables REDIRECT, TPROXY, proxy CNI, or other mechanisms depending on version/mesh**.

What must be verified instead of assumed:

- Does the Pod actually have a **running/ready proxy sidecar**?
- Outbound/inbound traffic **to which ports** is intercepted? Are there excluded ports or IP ranges?
- Are there **trafficLoopback exemptions**, UID/GID exemptions, or host networking?
- Is **TLS origination**, an HTTP CONNECT egress gateway, or a waypoint used?
- Is part of the traffic handled as **raw TCP** without an HTTP parser?
- Does a container run with **hostNetwork: true** or a custom network setup that alters the model?

Do not infer **"sidecar present = all traffic goes through proxy"**, nor infer **"no sidecar = no mesh"** because ambient or node-level proxies may be involved.

## 5. Ambient Mesh: ztunnel and Waypoint Differ from Sidecars

In the **ambient** model of certain Istio deployments:

~~~text
Client workload (no dedicated Envoy sidecar needed)
   |
   v
node-level ztunnel / L4 secure overlay
   |
   +-- if workload/service uses L7 waypoint:
   |      waypoint proxy → backend L4 destination path
   |
   +-- without L7 waypoint:
          ztunnel/L4 path → backend
~~~

**Ztunnel** focuses on connection-layer dataplane, identity, and mTLS for ambient; **waypoint** handles L7 policy/routing when configured for the corresponding traffic. The actual path depends on **namespace/workload enrollment, waypoint binding, service address, destination, source, CNI, and policy**.

**Calling PodIP directly does not prove you bypassed ztunnel**. Conversely, calling PodIP may **not traverse the same L7 waypoint** as calling the Service identity, depending on how waypoints are attached/configured. Thus, when comparing PodIP with Service FQDN, state precisely **whether you are eliminating DNS, Service load balancing, waypoint routing, or all of them**.

Do not run commands to disable ambient capture or detach a waypoint just for a "quick check" in production. That operation changes both the identity and security policy of the flow.

## 6. Data Plane and Control Plane Are Two Distinct Fault Sources

| Component | Role | Signals to read |
| --- | --- | --- |
| **Client application** | Creates request and deadline | URL, proxy env, actual socket destination, status |
| **Client proxy/ztunnel** | Outbound interception, policy, upstream selection | listeners, clusters, routes, logs, errors |
| **Mesh control plane** | Distributes config/endpoints/identity per implementation | config convergence, xDS state, push errors |
| **Destination proxy/waypoint** | Inbound policy, mTLS, route/HTTP processing | downstream/upstream stats, access logs |
| **Kubernetes Service/EndpointSlice** | Backend addresses, ports, readiness | selector, ready endpoints, targetPort |
| **CNI/host dataplane** | Pod-to-Pod, VIP, routing, NAT, NetworkPolicy | route, flow/drop logs, packet capture |
| **Application backend** | TCP listener and business operation | bind IP/port, app logs, health, dependency |

**A healthy control plane does not guarantee the data plane has the latest config.** A proxy can have **stale xDS**, miss new endpoints, or hold misconfigured routes; a proxy that already received valid endpoints can still hit a CNI route failure. You must compare **control-plane intended config ↔ effective config inside the exact proxy ↔ actual packets/logs**.

## 7. From Hostname to Upstream: Three Different Addresses

For example, frontend calls:

~~~text
URL: http://payments.shop.svc.cluster.local:80/charge
DNS: payments.shop.svc.cluster.local → 10.96.12.34
Kubernetes Service VIP: 10.96.12.34:80
Backend Pod endpoint: 10.244.2.15:8080
Proxy outbound upstream: may select 10.244.2.15:8080 directly
Proxy inbound → app: 127.0.0.1:8080 or PodIP:8080 depending on interception
~~~

**Do not assume Envoy always connects to the ClusterIP**. With mesh service discovery configured, the proxy can **load balance directly to Pod endpoints**, skipping the Service VIP for upstream connections even though the application URL points to the Service name. Conversely, some passthrough/TCP flows may use original destination or node NAT paths. Inspect **effective route, cluster, and upstream host** to establish reality.

If a PCAP at frontend shows the app opening a socket to a different address than Envoy's upstream host, that can be **two TCP sessions due to proxy termination**, not packet spoofing.

## 8. mTLS Creates a Major Difference Between Mesh and Non-Proxy Paths

A mesh can issue workload identities (for example **SPIFFE URIs**) and establish **mutual TLS** between proxies/tunnels. In that case:

- The client application can send **plaintext HTTP to its local sidecar** by design, and the proxy uses mTLS for the hop to the destination proxy.
- The **destination proxy** can require a client certificate/identity from the mesh.
- A "direct" client without an mTLS identity may be **rejected by TLS/authorization** even when IP routing and TCP are completely fine.
- When the mesh is in **STRICT mTLS** mode, testing an out-of-mesh client against the application in an unsupported way **is not a fair test** to evaluate CNI; rejection may be **correct policy enforcement**.
- If the backend implements its own TLS outside the mesh, **double TLS** or TLS origination is possible; document each leg and termination point explicitly.

**Do not disable STRICT mTLS, create allow-all exceptions, or skip certificate verification** to "prove the direct network is fine". Direct tests should only be run when the architecture already includes an authorized source/matching mTLS identity or in an isolated test environment.

## 9. Compare Equivalent Requests, Not Just curl Commands

Suggested matrix:

| Test name | Source | Destination | Must keep identical |
| --- | --- | --- | --- |
| **M1: user mesh path** | Failing frontend Pod | Service FQDN:servicePort | Method, path, Host, identity, headers, timeout |
| **M2: Service VIP** | Same frontend Pod | ClusterIP:servicePort | Host/SNI, protocol, payload |
| **M3: Direct endpoint address** | Same frontend Pod | PodIP:targetPort | Host/SNI, policy; **do not assume bypass** |
| **M4: backend local** | Backend Pod | localhost:appPort | Same health/business path if valid |
| **M5: controlled proxy-free path** | Authorized unintercepted workload | Corresponding backend endpoint | Security identity & network policy per design |

**M3 is not M5.** M3 only eliminates part of discovery or Service VIP selection; source sidecar, destination sidecar, ztunnel, or host-level interception may still operate. To call M5 "proxy-free", you need **evidence from capture config and actual proxy hops**, not just switching the URL to a PodIP.

When comparing HTTPS by IP, do not inadvertently alter **SNI, Host header, and certificate validation**. Some HTTP clients offer options to keep the URL hostname while overriding the IP; verify proxy mode/HTTP CONNECT and the actual endpoint in logs.

## 10. Identify the Real Topology Before Testing

Read-only commands within an authorized namespace:

~~~bash
kubectl -n shop get pods -o wide
kubectl -n shop get pod frontend-0 -o yaml
kubectl -n shop get svc payments -o yaml
kubectl -n shop get endpointslice -l kubernetes.io/service-name=payments -o yaml
kubectl -n shop get networkpolicy
~~~

**frontend-0** is a placeholder and may not exist; use the real Pod name. Record **proxy sidecar containers, init containers, mesh enrollment annotations/labels, Service selector/port/targetPort, PodIP/node, and EndpointSlice ready conditions**.

Do not read cluster-wide **-A** or dump YAML containing Secrets/credentials out of scope. **RBAC Forbidden** is different from **resource NotFound**, and sidecar names/annotations depend on mesh/controller/version.

## 11. Check Whether the Pod Has a Sidecar, Without Stopping at Container Count

Example on an Istio sidecar deployment:

~~~bash
kubectl -n shop get pod frontend-0 \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\n"}{end}'

kubectl -n shop get pod frontend-0 \
  -o jsonpath='{range .status.containerStatuses[*]}{.name} ready={.ready} restarts={.restartCount}{"\n"}{end}'

kubectl -n shop describe pod frontend-0
~~~

Compare **image/container names**, sidecar **Running/Ready** status, proxy logs, injection annotations, and network capture rules. A Pod without an **istio-proxy** container can still belong to an ambient mesh; a Pod with an Envoy sidecar might not have the proxy intercepting the **specific port** you are investigating.

If the proxy container is in **CrashLoopBackOff**, the app Pod may not be Ready or inbound/outbound traffic may not be served properly. If the proxy is Running yet xDS routes/clusters are missing, the problem can still be in proxy config. If a Pod was terminated/recreated, match the exact **Pod UID, timestamp, and proxy instance**; do not take logs from a different replica as evidence.

## 12. Inspect Service, EndpointSlice, and Backend Application

~~~bash
kubectl -n shop get svc payments -o wide
kubectl -n shop describe svc payments
kubectl -n shop get endpointslice -l kubernetes.io/service-name=payments -o yaml
kubectl -n shop get pods -l app=payments -o wide
~~~

Field meanings:

| Field | Diagnostic role |
| --- | --- |
| Service **port** | Port client uses with DNS/VIP |
| Service **targetPort** | Endpoint port application listens on |
| Pod **labels/selector** | Identifies Pods selected by the Service |
| EndpointSlice **addresses/ports** | Actual backend IP/port, not necessarily identical to ClusterIP |
| EndpointSlice **ready/serving/terminating** | Whether backend is eligible or draining |
| Pod **Ready condition** | Readiness from app/kubelet/gates, not L3 reachability by itself |
| Pod **nodeName** | Distinguishes same-node/cross-node issues |
| **internalTrafficPolicy** | May force Service to use local endpoints only |

An **HTTP 503 no healthy upstream** can occur because the **Service has no ready endpoints**, rather than Envoy failing to route a packet. Conversely, EndpointSlice ready=true does not prove Envoy received the endpoint update or that the backend socket is alive.

**Do not confuse Service port 80 with backend port 8080**. If testing PodIP:80 fails while PodIP:8080 succeeds, that may be a port mix-up rather than a Service mesh failure.

## 13. Read Actual Service DNS and IP Routes from the Client Pod

When the container has the tools:

~~~bash
kubectl -n shop exec frontend-0 -c app -- \
  sh -c 'cat /etc/resolv.conf; getent hosts payments.shop.svc.cluster.local'

kubectl -n shop exec frontend-0 -c app -- \
  sh -c 'ip route; ip -br address'
~~~

If the image lacks **sh/getent/ip**, that is a tooling limitation, not a network failure. Use app logs/metrics or an approved debug workflow instead.

In a sidecar mesh, **DNS can return the ClusterIP**, yet the proxy receives the intercepted outbound request and selects a **Pod endpoint** via xDS. Therefore record the **DNS answer seen by the app**, **proxy upstream selection**, and **post-interception packet tuple**. If **DNS capture/proxying** is enabled, DNS queries may be resolved/altered by the mesh per configuration, so check the DNS policy carefully.

A client calling a short hostname from a different namespace may hit a **different Service** via search domains. Confirm the exact namespace, cluster domain, and FQDN; do not blame "wrong mesh routing" when the app is calling the wrong service name.

## 14. Going Through a Proxy Is Not the Same as "Proxy Used Like HTTP_PROXY"

Two different mechanisms:

1. **Transparent interception**: the app still connects to the intended FQDN/IP; packets are redirected to the proxy via iptables/CNI or another dataplane mechanism.
2. **Explicit proxy configuration**: the application knows about the proxy via **HTTP_PROXY/HTTPS_PROXY** or a sidecar/app-level proxy API; HTTPS typically uses HTTP CONNECT.

In a transparent sidecar mesh, **env | grep HTTP_PROXY** may be empty while traffic still traverses Envoy. Conversely, an application with HTTP_PROXY set might send requests to an **out-of-mesh corporate proxy**, producing a different actual path.

**Do not dump the entire environment**: credentials/tokens can leak. Record only the presence or absence of relevant proxy variables with redacted values; correlate remote socket destination, access logs, and traces. With gRPC, client libraries may interpret proxy env vars differently from curl.

## 15. Envoy xDS: Desired Config Differs from Active Config

In the Istio/Envoy ecosystem, proxies receive xDS configuration sets, including:

| Type | General meaning | When faulty |
| --- | --- | --- |
| **LDS** | Listener configs and filters | Traffic enters proxy but no matching listener exists |
| **RDS** | HTTP routes/virtual hosts | No route, route mismatches Host/path |
| **CDS** | Upstream clusters | Cluster missing or wrong TLS/origination |
| **EDS** | Endpoint membership/health | Zero endpoints, stale backend IP |
| **SDS** | Secrets/certificates for TLS/mTLS | Identity/certificate not issued/invalid |

Configs can arrive via incremental/delta xDS, and implementations/versions differ; the table above is a **diagnostic model**, not a claim that every mesh uses Envoy or the same tools. Istio config may be generated from **VirtualService, DestinationRule, ServiceEntry, AuthorizationPolicy, PeerAuthentication**, and Kubernetes resources.

A new config push on the control plane that has not yet been accepted by the client proxy creates divergence. Check **sync status, effective listeners/routes/clusters/endpoints, and xDS error logs**, not only the intended manifests.

## 16. istioctl proxy-status and proxy-config on the Exact Proxy, If Using Istio

**Read-only** command examples requiring cluster-version-compatible istioctl, RBAC, and mesh permissions:

~~~bash
istioctl proxy-status
istioctl proxy-config listeners frontend-0.shop
istioctl proxy-config routes frontend-0.shop
istioctl proxy-config clusters frontend-0.shop
istioctl proxy-config endpoints frontend-0.shop
~~~

Pod reference syntax and flags can vary by Istio version; some versions use **-n shop** with the Pod name, e.g.:

~~~bash
istioctl proxy-config endpoints frontend-0 -n shop
~~~

**Do not run everything at once and guess from huge output.** For the failing service, locate the route/cluster for **payments.shop.svc.cluster.local**, port, and actual endpoint IP/port. Compare:

- **Proxy sync status** (only indicates whether the proxy synced config from the control plane per the tool's mechanism).
- **Route match** against actual URL Host/:authority/path/protocol.
- **Cluster** selected by the route: port, subset, TLS policy, load balancing.
- **Endpoints**: are the right/healthy backends and matching version/subset present?
- **Secrets/certs**: identity/expiry/issuer if authorized and without exposing private keys.

**SYNCED does not prove requests will succeed**; policy/route errors or packet loss can still occur. **STALE** alone also does not identify the failing resource type; drill down further.

## 17. Reading Proxy Logs and Metrics Without Assuming a Fixed Format

For an Envoy sidecar inside an Istio Pod, you can read:

~~~bash
kubectl -n shop logs frontend-0 -c istio-proxy --tail=150 --timestamps
kubectl -n shop logs payments-0 -c istio-proxy --tail=150 --timestamps
~~~

Container/Pod names are illustrative and must be chosen from reality; **access logs may not be enabled** or may use a custom format. Not seeing an access-log line **does not prove the proxy did not receive the request**; check logging level, sampling, and telemetry pipelines.

Commonly useful fields (when configured):

| Field | Question |
| --- | --- |
| Downstream remote address | Who does the proxy see as the client? Is there NAT/sidecar? |
| Requested server name / Host/:authority | Do route/SNI match the target? |
| Response code | Where did 503/404/200 actually originate? |
| **response_code_details / response_flags** | No route, upstream connection failure, local reply? |
| Upstream cluster/host | Which endpoint was selected for the request? |
| Upstream transport failure reason | TLS/reset/connection refused on the upstream hop? |
| Duration/upstream service time | Slowness in proxy queue/connect/response or backend? |
| Trace/request ID | Correlates app↔client proxy↔server proxy↔backend |

**Envoy response flags** such as **NR** (No Route), **UH** (No Healthy Upstream), **UF** (Upstream Connection Failure), **UT** (Upstream Request Timeout), and **UC** (Upstream Connection Termination) are often helpful in Envoy configs, but you must read **response_code_details and proxy version**; do not assume flags appear in every log/mesh or rely on one flag alone to assert root cause.

## 18. Interpreting HTTP 503 by Response Origin

| Origin emitting 503 | Possible interpretation | Required evidence |
| --- | --- | --- |
| **Frontend application** | Application logic itself reports unavailable | App logs and request ID |
| **Client Envoy sidecar/waypoint** | No route/healthy upstream, connect timeout, policy | Proxy response flags/details, effective xDS |
| **Ingress/Gateway** | Upstream Service/backend unavailable or wrong route | Gateway logs/routes/endpoint state |
| **Server sidecar** | Authorization/TLS/upstream app connect failure | Server proxy logs/transport reason |
| **Backend app** | Dependency/pool/overload failure | App logs, status payload |

When a client sees HTTP 503, you cannot conclude **"Service mesh is broken"** before knowing the **response origin**. On mTLS policy denials, the proxy may return 403 or a reset/connection error depending on protocol/policy/version; do not hard-bind one status code to every case.

If TCP was not established, HTTP 503 may come from another intermediate proxy; find the response source via verifiable logs/traces/headers rather than relying on a header the client could spoof.

## 19. Comparing Individual TCP Connections When Proxies Terminate and Open New Ones

~~~text
App client  -- TCP #1 -->  local/client proxy
Client proxy -- TCP #2/mTLS --> destination proxy / waypoint
Destination proxy -- TCP #3 --> backend app
~~~

The actual number of sessions is not fixed; HTTP/2/gRPC can **multiplex multiple streams over one upstream connection**; proxies can do connection pooling, retry/failover, or direct passthrough.

In packet captures:

- **TCP sequence numbers** across TCP #1, #2, and #3 need not match.
- Source IP/port at the backend may be a proxy/sidecar/ztunnel rather than the app client.
- TLS handshakes may occur between proxies even when the local app sends plaintext HTTP.
- **TCP retransmissions** must be evaluated within the same 5-tuple/session, never comparing seq across connections.
- One HTTP request can generate **multiple upstream attempts** on retries while the app only sends one logical request.

Therefore, when investigating "packet loss", identify the **exact hop with TCP retransmissions** before concluding which underlying network is broken.

## 20. Distinguishing Proxy Selection Errors from Upstream Connect Failures

From logs/metrics for the same request:

~~~text
T0: app sends GET /charge to payments.shop.svc:80
T1: outbound proxy receives it and selects cluster payments|80
T2: selects upstream 10.244.2.15:8080
T3: upstream connect timeout / TLS handshake failure
T4: proxy returns 503 to app
~~~

**If T1/T2 succeed yet T3 fails**, routing matched to some degree; prioritize proxy→upstream TCP/mTLS/policy/CNI. **If the proxy logs No Route at T1**, there is no evidence a packet was ever attempted toward the backend; prioritize HTTP Host, VirtualService/HTTPRoute, and xDS routes. **If upstream connect succeeds and the backend returns 503**, prioritize backend/dependencies rather than tweaking CNI right away.

Comparing against a client call to **PodIP** is only useful if you know whether the client proxy picks the **same cluster/policy** or a different route. A PodIP request may traverse **PassthroughCluster/OriginalDestination** while a Service FQDN request traverses a named cluster; thus differing results may stem from **different routing policies**, not the presence or absence of a proxy.

## 21. Choosing a Safe "Direct" Test and Confirming It Truly Bypasses Proxies

**A controlled direct test** should satisfy at least:

1. **Authorized source and destination** under security policy, without spinning up workloads to evade NetworkPolicy.
2. **Known capture/interception path**: mesh enrollment, sidecar/ambient, IP/port exclusions, policy, and gateway/waypoint.
3. **Evidence from proxy telemetry/packets** that the test request **did not pass through the proxy hop being excluded** (within telemetry scope and reliability).
4. **mTLS/identity** handled properly: if the destination requires mesh identity, testing without identity may be blocked by design.
5. **Same endpoint/protocol/Host/SNI/payload** as far as possible; record anything non-comparable.

### Three Levels of Proof

| Test | What is excluded | What is not excluded |
| --- | --- | --- |
| Switch Service FQDN to **Pod IP** from meshed Pod | Partial DNS/VIP discovery | **Client proxy and server proxy** can still intercept |
| Call **localhost** directly from inside **backend Pod** | Cross-node path, most Service discovery | Local app may be intercepted specially, not representative of remote path |
| From an **authorized non-mesh test source** to backend app via verified proxy-free path | Source-side proxy and verified-absent proxies on path | Different security/mTLS, policy/source identity/namespace may differ |

When comparing two traffic types with different source identities or security contexts, **you cannot draw an exact conclusion just because one path passes and another fails**. That is a **scoping** check, not a single-variable experiment when multiple factors vary.

In production with STRICT mTLS, prioritize **comparing proxy logs/metrics and routes/captures per hop** first; an unauthorized direct test can create false negatives or violate policy. If true bypass testing is needed, design an **isolated lab** with scoped exceptions, owners, and rollback.

## 22. Verifying Interception Instead of Trusting Injection Labels

Available data sources vary by mesh:

- **Pod spec/status** for sidecars, injection metadata, and startup order.
- **Mesh data-plane proxy configuration** for listeners and transparent/original-destination routing.
- **CNI/ambient enrollment** and policies for the corresponding source/destination.
- **Application socket**: connect target prior to interception, if logged by app telemetry.
- **Proxy access logs/metrics**: request ID, downstream/upstream, route/cluster, and timestamp.
- **Packet capture**: TCP flows at Pod/node/waypoint at the exact points, identifying redirection/NAT and mTLS.
- **NetworkPolicy/host firewall** and Service dataplane to rule out underlay blocks.

**Read-only** Linux commands when appropriately authorized, in the right network namespace:

~~~bash
ip -br address
ip route
ss -lntp
sudo iptables -t nat -S
sudo nft list ruleset
~~~

**Do not assume iptables -t nat -S on the host describes rules inside a Pod network namespace**; you need to know where the mesh CNI installs rules, iptables/nftables backends, ambient/eBPF, and namespace scope. Reading these tables can expose sensitive security information; restrict output. Do not use **iptables -F, nft flush**, or unapproved **nsenter/privileged containers**.

## 23. Where to Capture Packets for Comparison?

~~~text
A: Application client socket / namespace
    |
B: Client proxy outbound or ambient ztunnel
    |
C: Node egress/underlay, network tunnel, firewall
    |
D: Waypoint / destination proxy inbound
    |
E: Backend application listener
~~~

What each point can see:

| Point | What can be seen | Caution |
| --- | --- | --- |
| **A** | App calling Service IP/name and TCP source port | Transparent interception can redirect packets inside the namespace |
| **B** | Proxy downstream stream and upstream connection | HTTP/2 multiplexing, mTLS origination |
| **C** | TCP/mTLS encrypted traffic, NAT/overlay headers | Cannot decrypt HTTP payload from PCAP alone without keys |
| **D** | Upstream proxy receiving connection, policy/identity decision | May be L4 ztunnel or L7 waypoint |
| **E** | Request/app response and peer per architecture | Peer may be proxy/loopback, not the real client |

When packet loss is suspected, capture **both sides of the suspected hop** in the same time window, comparing 5-tuple/seq/ACK for the **same TCP connection**. If a proxy terminates TCP, correlate via **trace ID, timestamps, and proxy flow logs**—**do not match TCP sequence numbers across hops**.

**Packet captures can collect cookies, tokens, PII, or TLS handshake identifiers.** Capture only authorized flows, limit length/time, store securely, and record capture drops, interface/namespace, clocks, and offloads. Do not expose Envoy admin ports to the Internet or enable full payload logging without proper process.

## 24. Distinguishing mTLS Handshake Failures from TCP Route Failures

An illustrative event sequence:

~~~text
Client proxy selects upstream 10.244.2.15:150xx
TCP SYN/SYN-ACK/ACK: completes
TLS handshake: peer identity / trust verification fails
Proxy returns 503/connection reset to app
~~~

Here the TCP path is proven working at least up to the peer proxy; **do not conclude CNI is dropping packets** just because the application request fails. Check:

- **PeerAuthentication / mTLS mode** on the destination side by workload/port scope.
- **DestinationRule / client TLS origination** on the client side for matching mode/SNI.
- **SPIFFE identity/service account/namespace/trust domain**, cert expiry/rotation, and CA trust.
- **AuthorizationPolicy** and policy engine rule matches (identity, source namespace, method/path).
- Timing of **cert rotation**, xDS/SDS secret convergence, and proxy clock skew.
- If the app uses its own TLS, are **mTLS termination and backend TLS** misinterpreting ports/protocols?

**TLS alert vs. HTTP 403 vs. TCP timeout** are different. TLS failure after handshake initiation shows it crossed part of L3/L4; 403 indicates policy/L7 denial at a proxy or app; timeout may be at route/policy/peer or proxy timeout. Identify **who emitted the error**.

## 25. AuthorizationPolicy Differs from NetworkPolicy

| Policy | Focus | Possible result when unmatched |
| --- | --- | --- |
| **Kubernetes NetworkPolicy** | L3/L4 by Pod/namespace/port in supporting CNIs | Drop/deny network traffic, TCP timeout |
| **Mesh AuthorizationPolicy** | Workload identity, namespace, HTTP method/path/JWT/ports per mesh | HTTP 403, RBAC denied, or connection termination |
| **mTLS PeerAuthentication** | Peer mTLS requirement or mode | TLS handshake failure, reject/close |
| **VirtualService/HTTPRoute routing** | Host/path/header, destinations, retries/timeouts | No route, wrong upstream, 404/503 |

A request can be blocked by **NetworkPolicy** before reaching a proxy, or pass L3/L4 and get rejected by **mesh authorization**. **Do not open NetworkPolicy to fix an RBAC policy denial** when proxy logs already show an AuthorizationPolicy decision.

Mesh policies have specific scopes and precedence/semantics per implementation; do not apply a generic "first policy wins" rule across all resources. Inspect the actual effective policy for the exact workload/service account and traffic type.

## 26. HTTP/1.1, HTTP/2, gRPC, and TCP Routes Match Differently

Mesh proxies can differentiate:

- **HTTP/1.1 Host** or **HTTP/2 :authority**;
- **URL path and method**, headers, and cookies;
- **TLS SNI** during sniffing/passthrough;
- **service port protocol naming/AppProtocol** or explicit protocol selection;
- **raw TCP** when HTTP is not decoded;
- **gRPC service/method** over HTTP/2 and **grpc-status** in trailers.

Therefore:

~~~text
Service FQDN /charge: proxy selects route subset v2, timeout 3 s
PodIP /charge with different Host: proxy selects passthrough/original destination
Service FQDN /health: proxy selects different route, returns 200
~~~

**An HTTP 200 for /health does not prove the /charge route works.** **A successful PodIP request does not prove the Service FQDN route failed because of mTLS**; Host, SNI, HTTP version, retries, destination subset, and proxy config also matter.

With gRPC, **HTTP 200 can come with a non-zero grpc-status**; read trailers and method paths. If a proxy fails to classify HTTP/2/gRPC properly, it may alter handling or cause unexpected timeouts; verify protocol config at each hop.

## 27. Retries, Timeouts, and Circuit Breakers Can Make Faults "Look Like Networking"

Suppose a logical request:

~~~text
App request deadline = 5 s
Client proxy attempt #1 → backend Pod A: connect failed
Client proxy attempt #2 → backend Pod B: success HTTP 200
App sees HTTP 200 after 750 ms
Proxy metrics record one upstream connect failure
~~~

If you only read app logs, the transient failure is hidden. If you only read proxy connect_fail, you might falsely report an outage even though the retry succeeded. Record **logical operation vs. attempts**, retry count, upstream hosts, timeout budgets, and end-to-end latency.

Mechanisms:

| Mechanism | Symptom | Risk of blind tuning |
| --- | --- | --- |
| **Request timeout/per-try timeout** | Proxy returns timeout before backend response | Raising timeout can grow queues and mask slowness |
| **Retries** | Multiple upstream attempts for one request | Retry storm, duplicate side effects if non-idempotent |
| **Circuit breaker/connection pool limit** | Pending overflow, UO/outlier events depending on Envoy | Relaxing limits can overload backend |
| **Outlier detection** | Backend temporarily ejected from pool | Over-sensitive ejection leaves too few healthy endpoints |
| **Locality routing/subsets** | Only one region/version fails | Changing policy can shift data paths or compliance |

**Do not enable broad retries on non-idempotent POST/charge** to "make 503 go away" if the backend has side effects; idempotency keys and business semantics are required. In a mesh, an error can appear intermittent depending on backend selection rather than always reproducing.

## 28. L7 Errors Do Not Necessarily Mean the Service Mesh Is Broken

An error can occur after every network hop has succeeded:

~~~text
Frontend -> Envoy outbound: OK
Envoy outbound -> Envoy inbound: mTLS OK
Envoy inbound -> payment app: TCP OK
payment app -> DB: timeout
payment app -> Envoy inbound: HTTP 503
Envoy outbound -> frontend: HTTP 503
~~~

**The response origin is the payment app**, so investigation must continue into the DB/application dependency. Do not alter Envoy routes or CNI when proxy upstream connections and backend request logs already prove the app returned 503.

To distinguish, correlate IDs across hops along with **application dependency traces**. If proxy logs show response code 503 while upstream response flags are empty/normal, cross-check the **upstream HTTP response** instead of assuming it is a local proxy reply.

## 29. Service Mesh Can Worsen or Mask Tail Latency

Measure **end-to-end latency** alongside stages:

| Stage | Suggested measurement source |
| --- | --- |
| DNS & client scheduling | Application HTTP client metrics |
| App → local proxy | Client proxy downstream timings, app connect |
| Proxy queue/route/cluster selection | Envoy stats/trace |
| Proxy → upstream connect/mTLS | Upstream connect metrics, TLS errors |
| Destination proxy → application | Inbound proxy metrics, backend logs |
| Backend business logic/dependencies | Distributed trace, application timings |
| Response retries/body transfer | Proxy attempt logs, TCP RTT/retrans |

**p99(total) − p99(proxy) is not p99(application)** because percentiles do not add or subtract linearly. Compare the **same request ID/trace** to determine the critical path. When the mesh retries, one app request can spawn multiple TCP/TLS attempts, making the proxy's metric sample denominator **different** from the client's end-to-end denominator.

A Service showing healthy p99 in proxy metrics while clients still time out may be due to **requests not reaching the proxy** or being excluded from metrics; inspect client attempts, errors/deadlines, and observability gaps.

## 30. Running Test Commands and Collecting Responses at the Right Source Without Changing Config

If the image has curl and the investigator is authorized:

~~~bash
kubectl -n shop exec frontend-0 -c app -- \
  sh -c 'curl -v --connect-timeout 3 --max-time 10 http://payments.shop.svc.cluster.local:80/health'

kubectl -n shop exec frontend-0 -c app -- \
  sh -c 'curl -v --connect-timeout 3 --max-time 10 http://10.96.12.34:80/health'

kubectl -n shop exec frontend-0 -c app -- \
  sh -c 'curl -v --connect-timeout 3 --max-time 10 http://10.244.2.15:8080/health'
~~~

**These three commands use HTTP for illustration**, and may send different Host headers and therefore **are not yet a single-variable experiment** for L7 routing. When comparing routes, set the matching Host or use a tool option that preserves the hostname; for HTTPS, also preserve **SNI and certificate validation**.

Example forcing an identical HTTP Host (against an authorized endpoint):

~~~bash
kubectl -n shop exec frontend-0 -c app -- \
  sh -c 'curl -v -H "Host: payments.shop.svc.cluster.local" --connect-timeout 3 --max-time 10 http://10.244.2.15:8080/health'
~~~

**Do not treat the last command as a proxy bypass.** It only aligns the HTTP Host with the Service request where the protocol permits; it does not guarantee the same cluster/subset, identity, TLS, dataplane, or backend policy.

## 31. Scenario A — Pod IP Succeeds, Yet Service FQDN Gets No Route

**Hypothetical context:** frontend calls **http://payments.shop.svc:80/charge** and receives HTTP 404 or 503 from client Envoy. The same frontend calls **http://10.244.2.15:8080/charge** with a different Host and succeeds.

~~~text
Frontend app:
  Service FQDN: 503
  PodIP: 200
Client Envoy:
  Service request: response_code_details=route_not_found
  PodIP request: route=passthrough / original destination
~~~

**Mechanism:** the two requests match **two different routes/clusters** inside the proxy. PodIP may **still pass through Envoy** via passthrough logic. Therefore the result proves neither that the proxy was bypassed nor that the Service dataplane dropped packets.

**Controls needed:** hold Host/:authority, method/path constant, inspect outbound listener/route matches, VirtualService/HTTPRoute, and effective RDS. Check proxy version/config sync before proposing a route fix. If the Service request has not selected an upstream, **there is no evidence the backend Pod ever received that packet**.

## 32. Scenario B — No Healthy Upstream Due to Readiness

**Context:** payments Pods are Running yet 0/1 Ready. EndpointSlice lists addresses with **ready=false**; client proxy returns **503 UH / no healthy upstream**.

~~~text
Pod phase: Running
Pod Ready: False
Readiness probe: /ready → HTTP 503
EndpointSlice: endpoints ready=false
Envoy cluster: 0 healthy endpoints
~~~

**Direct mechanism:** the proxy has no eligible endpoints per Service/mesh discovery. **Do not blame CNI yet**: the application may still be warming caches/DB and readiness gates prevent the Service from publishing ready backends.

**Next steps:** app logs, kubelet probe Events, dependencies, EndpointSlice, and xDS EDS state. If EndpointSlice is ready while Envoy still reports zero healthy, pivot to config convergence/discovery; do not conflate the two causes.

## 33. Scenario C — EndpointSlice Updated, Yet Proxy xDS Is Stale

**Context:** Deployment just rolled out; EndpointSlice already points to the new PodIP with ready=true. Client proxy still selects the **old PodIP**; TCP attempts to that address time out.

**Illustrative observation:**

~~~text
10:00:00 Old Pod terminating
10:00:05 EndpointSlice only has new Pod 10.244.2.15:8080
10:00:07 Client Envoy upstream_host: 10.244.1.11:8080 (old address)
10:00:09 Proxy xDS status: stale/not synced or EDS update error
~~~

**Strong candidate mechanism:** discovery/control-plane data has not converged to the proxy at the time of the incident. **Looking only at the current EndpointSlice is not enough** to claim kube-proxy is broken.

**Correlate:** Envoy effective EDS, xDS stats/logs, proxy connectivity to the control plane, EndpointSlice update timestamps, and namespace/service configuration. If a proxy resync/restart is needed, follow a blast-radius-checked runbook rather than restarting all mesh proxies by guesswork.

## 34. Scenario D — STRICT mTLS Rejects a "Direct" Connection Lacking Mesh Identity

**Context:** frontend has a sidecar and calls Service FQDN successfully over mTLS. An out-of-mesh debug Pod tries **payments PodIP:8080** and gets reset/handshake failure.

**Wrong inference:** "PodIP is unreachable so CNI is broken." **Realistic hypothesis:** the destination sidecar/ztunnel requires workload identity/mTLS; the debug Pod lacks the corresponding identity. If the debug source is not allowed by AuthorizationPolicy, the direct test **should fail by design**.

**What to check:** effective mTLS mode, source service account/trust domain, TLS handshake/peer identity, authorization logs, NetworkPolicy, and backend endpoints. Do not switch **PeerAuthentication STRICT → PERMISSIVE** just to get HTTP 200. An underlay network test must be safely designed in a lab or use an authorized identity source.

## 35. Scenario E — AuthorizationPolicy Denies Despite Successful TCP and mTLS

**Context:** a request from service account **reports-sa** to **/charge** gets HTTP 403. Client sidecar establishes mTLS with the destination proxy, destination proxy logs **RBAC denied**; requests from **frontend-sa** are allowed.

**Mechanism:** mesh L7/L4 authorization rule by workload identity/path/source, not TCP packet loss. If NetworkPolicy shows no DROP rules, do not conclude the firewall allowed everything. Rather, mesh authz denial happens **after L3/L4 succeeds**.

**Verify:** effective AuthorizationPolicy on workload/namespace, JWT/identity, HTTP method/path, response origin, and proxy logs. **Do not remove the whole policy** to test; propose a minimal allow rule for the specific source/service/method with approval.

## 36. Scenario F — Destination App Not Listening on the Port Selected by the Proxy

**Context:** payments app actually listens on **0.0.0.0:9090**, while Service targetPort/mesh endpoint config selects **8080**. Client Envoy has a route and healthy endpoint metadata, yet upstream connections are refused.

~~~text
Client proxy route: payments cluster -> 10.244.2.15:8080
Backend Pod socket: LISTEN 0.0.0.0:9090
Client proxy: upstream connect error / reset before response
Application local: http://127.0.0.1:9090/ready -> 200
~~~

**Mechanism:** mismatched backend port/app listener; neither packet loss nor DNS errors are needed to explain it. Check Service targetPort, named containerPort, EndpointSlice port, app process socket, destination sidecar inbound redirect, and logs.

**Do not fix** by opening NetworkPolicy cluster-wide or increasing retries; align route/targetPort with the application contract after verifying rollout and port ownership.

## 37. Scenario G — VirtualService Selects Subset v2, Yet No Endpoints Exist

**Context:** Service payments has 10 ready endpoints, all Pod labels **version=v1**. An HTTP route matching header **x-canary: true** sends only to **subset v2**; DestinationRule defines subset v2 via **version=v2**.

~~~text
Normal GET /charge: HTTP 200 via subset v1
GET /charge with x-canary: true: 503 no healthy upstream
Kubernetes Service: 10 ready endpoints
Envoy cluster for subset v2: 0 endpoints
~~~

**Mechanism:** the Service as a whole has endpoints, yet the **selected route-subset has zero endpoints**. Seeing 10 ready Pods in EndpointSlice does not rule out a proxy route fault. Check **VirtualService/route match, DestinationRule subsets/labels, and effective Envoy cluster endpoints**.

**Do not arbitrarily shift all requests back to v1** if canary is tied to a separate API contract; review with the rollout owner, traffic split, and test cases, then adjust routing under change control.

## 38. Scenario H — Retry Storm Raises p99 Even When Most Requests Return 200

**Context:** 5% of upstream attempts time out; Envoy automatically retries twice. App metrics show high HTTP success rate, yet **p99 request latency** spikes and the backend DB sees double load.

**Analysis:** proxy connections may be masking attempt failures. Do not conclude "the network is clean" just because clients get 200; nor attribute the entire p99 jump to network RTT when proxy queuing/retry delay, circuit breaking, and backend load are all shifting.

**Evidence:** logical request ID, proxy attempt count, per-try timeout, upstream connect failures, selected backend, queue depth, and total latency distribution. Determine whether requests have **side effects** before altering retry policies.

**Possible remediation:** fix the upstream root cause, reduce retry amplification, configure retry budgets/backoff and idempotency per design; do not raise timeouts/retries indefinitely.

## 39. Scenario I — Cross-Node CNI Fails and Mesh Only Exposes the Symptom

**Context:** frontend sidecar on Node A calls payments sidecar on Node B and times out. An authorized client Pod testing **direct PodIP** from the same Node A to the backend Pod on B also times out; local backend health is normal. Node A capture has SYN; Node B capture sees no SYN.

**Investigation direction:** underlay route/overlay encapsulation, CNI, network ACL, MTU, packet capture location, and dropped packets. The mesh proxy reporting upstream connect timeout **may be a victim of an underlying network fault**, not the root cause.

**Do not pinpoint a specific intermediate hop** from Node A and Node B captures alone: NIC offloads, filters, clocks/namespaces, and overlay decapsulation can hide packets. Correlate network flow logs or captures/counters at intermediate hops as authorized.

## 40. Scenario J — Ambient ztunnel Still Processes Calls to PodIP

**Context:** namespace shop is enrolled in ambient mesh. Client calls **payments Service FQDN** via L7 waypoint and gets HTTP 403 due to an HTTP method policy; calling **PodIP** returns HTTP 200 in a test that did not preserve the Host.

**Misconception:** "PodIP bypassed the entire mesh." **Possibly** the PodIP flow only **did not traverse the same L7 waypoint route**, while still traversing **ztunnel/L4 mTLS**; or policy identity/Host/waypoint enrollment differed.

**Must prove:** source/dest ambient enrollment, waypoint association, ztunnel flow logs, waypoint access logs, effective policies, HTTP Host/SNI, and capture path. Only once actual proxy hops are known should you describe it as bypassing **waypoint**, **ztunnel**, or merely **Service discovery**.

**Do not disable waypoint or ztunnel** to "test direct" in production; that alters enforcement and impacts other workloads.

## 41. Scenario K — One Pod Lacks Sidecar Injection While Destination Requires mTLS

**Context:** a new frontend replica is missing its proxy due to differing annotations/injection policy, while the namespace uses sidecar mesh enrollment. The replica's app process is Running, yet requests to STRICT mTLS payments reset; replicas with proxies work.

**Evidence:** Pod spec/status sidecar, admission mutation annotations, app/outbound errors, mTLS peer handshake, and workload identity. **A Pod lacking a sidecar is not automatically an error**, since ambient or exclusion modes could explain it; verify intended mesh mode first.

**Remediation direction:** fix injection/enrollment config at the approved configuration source and roll out safely; do not downgrade destination mTLS to let a misconfigured Pod in.

## 42. Scenario L — Ingress Gateway Returns 503 While In-Cluster Path Is Healthy

**Context:** frontend Pod calls **payments.shop.svc:80** successfully. Internet client via **api.example.test/charge** gets 503 at the ingress gateway.

**Investigation:** gateway listener, Gateway/HTTPRoute/VirtualService host/path, TLS SNI, certificate, service backend reference, upstream gateway cluster, ingress proxy telemetry, and request ID. EndpointSlice readiness may be fine, yet the **gateway route** or **auth policy** differs from the frontend path.

**Do not modify** outbound sidecars or CNI solely because ingress returns 503. Compare the upstream endpoint chosen by the gateway, TLS termination, and forwarded headers; one healthy hop does not prove another hop is healthy.

## 43. Scenario M — Egress Registry Policy Causes Failures Calling Out-of-Cluster Services

**Context:** frontend inside the mesh calls **https://partner.example.test**. Public DNS returns the right address and the host/node has an Internet route, yet the client proxy returns an outbound error because the destination **lacks a matching service registry entry** or is blocked by egress policy.

**Hypothesis:** in some Istio setups, outboundTrafficPolicy may restrict traffic to registered destinations (often called **REGISTRY_ONLY**); ServiceEntry/egress gateway/AuthorizationPolicy may also steer or block traffic. Do not assume every cluster uses this mode.

**Evidence:** effective proxy cluster/route, mesh outbound policy, ServiceEntry host/port/protocol, DNS answer, egress gateway logs, and proxy response details. Do not enable cluster-wide **ALLOW_ANY** to "fix networking"; that is a major change to connectivity scope and security policy.

## 44. Scenario N — Incorrect TLS Origination and Double TLS

**Context:** the application sends **HTTPS** to payments:443, yet mesh policy TLS-originates an already application-encrypted connection incompatibly. The client gets TLS alerts/HTTP errors despite a healthy TCP path.

**Candidate mechanism:** proxy uses the wrong TLS origination mode, SNI/ALPN, upstream port/protocol, or destination requires TLS under a different contract. In another system, **HTTP app → sidecar mTLS → destination proxy → HTTPS backend** can be by design; draw every leg clearly.

**Measurements needed:** app request scheme, listener/protocol detection, DestinationRule tls mode, SNI, certificate chain/SAN, ALPN, destination sidecar/app SSL termination, and TLS handshake errors. Do not use **curl -k** or disable certificate validation as a fix.

## 45. Scenario O — gRPC HTTP/2 Passes Proxy, Yet Application Status Fails

**Context:** gRPC client and destination proxy establish HTTP/2 cleanly; proxy response HTTP status is 200, yet trailers contain **grpc-status: 14**. A tester looking only at HTTP 200 reports the service is healthy.

**Correct conclusion:** **grpc-status=14** is UNAVAILABLE and the RPC failed at the application layer, even though HTTP/2/TCP remained connected. Correlate service/method **:path**, **:authority**, gRPC deadline, proxy upstream resets/retries, headers/trailers, and backend application logs.

If gRPC is misclassified as raw TCP or an upstream downgrades HTTP/2 improperly, RPCs can fail at the proxy; verify protocol selection/ALPN and logs before blaming the service mesh.

## 46. Scenario P — NetworkPolicy Blocks Source Pod Even Though Destination Proxy Is Healthy

**Context:** payments proxy/config is synced and EndpointSlice has ready endpoints. Client namespace **reports** cannot reach PodIP:8080 or the Service VIP, while frontend in namespace shop connects fine. CNI flow logs show a policy drop from source reports before the destination.

**Direct mechanism:** L3/L4 source policy. Destination Envoy may have **no access log** because packets never arrived; this does not prove the proxy log pipeline is broken. Verify ingress/egress NetworkPolicies on both ends, labels, CNI implementation, post-Service-translation IP/port, and node path.

**Recommendation:** open only the specific source identity/namespace/port once approved by the owner; do not delete all NetworkPolicies or enable allow-all to compare.

## 47. Evidence Matrix: Determining How Far the Proxy Processed the Request

Do not just ask "is the mesh broken?"; determine **which stage** completed:

| App client | Client proxy | Proxy→destination | Backend | Provisional conclusion |
| --- | --- | --- | --- | --- |
| DNS returns no IP | No log | No attempt | No request | DNS/name/client config, insufficient to blame mesh |
| Sends request | No Route, no cluster selected | No upstream sent | No request | L7 route/xDS config |
| Sends request | Selects cluster, zero healthy endpoints | No Pod selected | No request | EndpointSlice/EDS/subset/outlier |
| Sends request | Selects endpoint, connect timeout | SYN/return path or peer proxy error | Not received | L3/L4/policy/mTLS needs separation |
| Sends request | Upstream TCP ok, TLS fails | TLS alert/cert mismatch | May not receive app request | mTLS/SNI/SDS/trust/policy |
| Sends request | Proxy HTTP 403 RBAC | Destination policy deny | No app request received | Mesh authz right or misconfigured policy |
| Sends request | Upstream HTTP 503 | TCP/TLS OK | Backend itself returns 503 | Application/dependency |
| Sends request | Retries and fails over | Some attempts fail | Successful request exists | Intermittent upstream, retries mask errors |
| Sends request | Upstream returns HTTP 200 | HTTP/2 OK | gRPC returns nonzero status | RPC-level failure |
| Client timeout | Proxy sees no request | No attempt | No request | Client→proxy interception/path, telemetry gap |

**This table is an inference map.** "Proxy sees no request" may be due to disabled access logging or sampling, not necessarily packets failing to arrive. "Backend did not receive" also requires checking log sampling and request IDs before asserting.

### Before/After Migration Diagnostic Sheet

~~~text
Source Pod: frontend-0, service account: frontend-sa
Destination: payments.shop.svc.cluster.local:80 /charge
Time window: T1 before rollout, T2 after rollout
T1 DNS result, proxy route/cluster, endpoint, mTLS mode:
T2 DNS result, proxy route/cluster, endpoint, mTLS mode:
T1 downstream/upstream HTTP status, response details:
T2 downstream/upstream HTTP status, response details:
T1 EndpointSlice/Ready states:
T2 EndpointSlice/Ready states:
T1 TCP upstream connect RTT/retrans:
T2 TCP upstream connect RTT/retrans:
T1 app business status/retries:
T2 app business status/retries:
Change diff: route, DestinationRule, cert, injection, CNI:
~~~

Record **actual values** rather than only "current state": by the time of investigation, endpoints/subsets may have changed again. When comparing before/after, keep source, traffic mix, Host/SNI, app build, and request type consistent as far as possible.

## 48. Branch-by-Branch Decision Workflow

~~~mermaid
flowchart TD
    A["Request from workload fails"] --> B["Record source, FQDN/IP, port, protocol, time, request ID"]
    B --> C["Pod/Service/EndpointSlice/mesh enrollment and source identity"]
    C --> D["Test from same client: Service FQDN, VIP, PodIP"]
    D --> E{"Does client proxy receive/route request?"}
    E -->|No or lacks evidence| F["Check DNS, interception, app proxy env, logging"]
    E -->|No Route| G["Host/path/VirtualService/RDS"]
    E -->|Has route| H{"Healthy endpoint selected?"}
    H -->|No| I["EndpointSlice Ready, EDS, subset, outlier, xDS"]
    H -->|Yes| J{"Upstream connect and TLS succeed?"}
    J -->|No| K["CNI route, NetworkPolicy, mTLS/SDS/auth"]
    J -->|Yes| L["Destination proxy / app / gRPC status and trace"]
    F --> M["Correlate packets/logs on both sides of exact TCP hops"]
    G --> M
    I --> M
    K --> M
    L --> M
    M --> N["Direct mechanism, root cause if sufficient evidence"]
    N --> O["Approved mitigation + rollback + verify user path"]
~~~

### Repeatable 16-Step Checklist

1. **Record the exact symptom**: connection refused, timeout, TLS alert, HTTP status, gRPC status/deadline; exact time.
2. **Identify the source**: app Pod, namespace, node, service account, sidecar/ambient enrollment, HTTP proxy env.
3. **Identify the destination**: Service FQDN, actual DNS IP A/AAAA, Service port, targetPort, and Pod endpoints.
4. **Read topology**: Pod Ready, EndpointSlice, source→dest Service/NetworkPolicy, and mesh routing resources.
5. **Read proxy presence**: sidecar, ztunnel, waypoint, proxy readiness, interception scope, and exceptions.
6. **Read mTLS/authz policies**: source identity/trust, TLS mode, AuthorizationPolicy, cert rotation.
7. **Test Service FQDN path** from affected client, recording Host/SNI and outcome.
8. **Test ClusterIP** with same source/time/protocol to isolate DNS separately.
9. **Test PodIP** while preserving Host/SNI, noting **it may still traverse proxies**.
10. **Test backend local** inside the Pod to verify app listener and dependencies if authorized.
11. **Read proxy effective config**: listener, route, cluster, endpoint, sync state, and SDS availability.
12. **Read access logs/metrics**: response flags/details, upstream host, attempts, connect errors, TLS identity.
13. **Read network evidence** if upstream connect fails: CNI route/Policy, NAT/conntrack, TCP seq/ACK, and packet captures at exact hops.
14. **Distinguish proxy-free test** only if an approved, verified path exists; otherwise report no safe direct control available.
15. **Correlate timestamps/request IDs** across app/proxy/destination and deployment/config/endpoint updates.
16. **Conclude and validate**: falsified hypotheses, direct mechanism, root cause if known, change approval/rollback.

Do not jump straight to **iptables flush, mTLS PERMISSIVE, or sidecar removal** at the first sight of 503. Conversely, do not rule out CNI just because a proxy returned the error—failures on **proxy→upstream TCP** can stem from the underlying network.

## 49. Common Misconceptions

| Misconception | What to remember |
| --- | --- |
| "Calling PodIP bypasses the entire mesh." | Client/destination sidecar or ztunnel can still intercept |
| "No sidecar means no mesh." | Ambient ztunnel/waypoint may be participating |
| "Sidecar present means all ports go through Envoy." | Excluded ports, UID/IP rules, host network, and traffic modes exist |
| "Istioctl proxy-status SYNCED means requests will succeed." | Routes/mTLS/CNI/backend can still fail |
| "Service DNS IP is always the upstream host Envoy uses." | Envoy can connect directly to Pod endpoints |
| "Pod Ready means Envoy has a healthy endpoint." | EndpointSlice/EDS/subset/ejection may differ |
| "EndpointSlice has 10 ready Pods so subset v2 has 10 Pods." | Subset labels may match 0 endpoints |
| "HTTP 503 is from the app." | Proxy/gateway can also emit local 503 |
| "HTTP 200 means gRPC succeeded." | Check grpc-status/trailers |
| "Proxy has no access log means request never entered proxy." | Logging may be disabled, sampled, or custom telemetry |
| "One Envoy response flag identifies root cause." | Need code details, logs, routes, and packet evidence |
| "Direct client rejected by STRICT mTLS means CNI is broken." | That can be proper security policy enforcement |
| "TCP established means mTLS and HTTP are fine." | Check TLS identity, authz, Host/SNI, and HTTP status |
| "No traffic at PodIP means kube-proxy dropped it." | Proxy may pick another endpoint, route mismatch, or missing telemetry |
| "One request has one single TCP connection." | Proxy termination, pooling/retries create multiple connections |
| "TCP seq across sidecar and backend must match." | Each proxy upstream TCP connection has its own sequence numbers |
| "High retransmissions in proxy metrics mean client lost packets." | Locate the actual TCP hop and 5-tuple |
| "Increasing retries definitely reduces timeouts." | Retry storms can raise tail latency/load and side effects |
| "NetworkPolicy and AuthorizationPolicy are the same." | CNI L3/L4 differs from mesh workload identity/L7 |
| "Switching from FQDN to IP keeps TLS identical." | SNI/Host/certificate verification can change |
| "Removing a waypoint is a security-neutral test." | May bypass L7 authz/routing policies |
| "Enabling ALLOW_ANY egress is fine just for debugging." | Can open unauthorized outbound paths |
| "Testing from a debug Pod in another namespace is a perfect control." | Source identity, NetworkPolicy, node, and proxy enrollment differ |
| "Measure p99 by subtracting proxy p99 from app p99." | Percentiles do not add/subtract linearly |
| "PodIP pass proves cluster-wide L3 has no faults." | Only tests the selected endpoint/hop, one node/cohort |

## 50. Sidecar/Ambient and Direct-Path Investigation Report Template

~~~text
Incident ID, UTC date/time, impact scope, owner:
Symptom: TCP errno/TLS alert/HTTP code/gRPC status, request ID:
Client Pod/namespace/node, app service account, mesh enrollment:
Destination FQDN/IP/Service port/targetPort, HTTP Host/SNI:
Backend PodIPs/nodes/labels, EndpointSlice ready/serving/terminating:
Kubernetes Service selector, routing/traffic policy:
Mesh mode: sidecar/ambient, proxy versions, CNI capture scope:
Client proxy, destination proxy, ztunnel, waypoint identifiers:
Interception inclusions/exclusions/port and namespace:
Effective mTLS mode, client/peer SPIFFE identity and trust domain:
AuthorizationPolicy/PeerAuthentication relevant match and decision:
App DNS answer, actual connect destination, source IP/port:
Proxy listener / RDS route / cluster / EDS endpoints:
Control-plane xDS sync state and config change timestamps:
Proxy downstream/upstream response details/flags/upstream host:
Upstream connection retries, connect/mTLS errors and timeouts:
Pod app listener, health/dependency, local response status:
M1 source→Service FQDN, result:
M2 same source→ClusterIP, result:
M3 same source→PodIP, result (NOT automatically bypass):
M4 backend local health, result:
M5 authorized verified proxy-free path if it exists, result:
Packet captures at each known hop, timestamp, filter, loss counters:
Original and translated 5-tuples, TCP SYN/ACK/retrans:
CNI/NetworkPolicy/host firewall/conntrack evidence:
Proxy/waypoint/ztunnel/ingress/app log correlation IDs:
Proxy env and request Host/SNI differences (redacted):
Control sample from another Pod/node/version:
Direct mechanism confirmed, alternative hypotheses excluded:
Root cause if verified; unknowns and evidence limitations:
Mitigation owner, approval, rollback and risk assessment:
End-to-end verification on previously failing client cohort:
~~~

### Example Conclusion When Evidence Is Insufficient

> "Frontend calling payments via Service FQDN gets 503; calling PodIP succeeds, yet we lack data on route match, upstream host, or proxy interception for the PodIP request. Because PodIP can still traverse sidecar/ztunnel, **there is insufficient basis to conclude the direct path bypassed the mesh or that the proxy is root cause**. Must compare client proxy routes/clusters, Host/SNI, and EndpointSlice at the same timestamp."

### Example Conclusion with Proven Route Error

> "During the error window, the client sidecar returned 503 with response_code_details=route_not_found when Host was payments.shop.svc, selecting no upstream endpoint. From the same Pod, a request to PodIP using a different Host hit passthrough and returned 200, yet proxy logs confirm that request still traversed Envoy. The direct mechanism is a route mismatch at client Envoy; inspect VirtualService/RDS config and update history to determine root cause."

### Example When mTLS Direct Test Fails by Policy

> "An out-of-mesh debug Pod calling PodIP directly gets a TLS reset while a client with a valid workload identity calling Service FQDN over mTLS succeeds. The destination proxy logs a policy requiring mTLS identity; the debug probe lacks that identity. There is currently no evidence of CNI failure. **Do not relax mTLS** to make the debug probe succeed; testing the underlying network requires an approved path and compatible policy."

## 51. Intervening at the Right Layer and Safe Acceptance Testing

| Verified mechanism | Potentially appropriate measure | Risk if done recklessly |
| --- | --- | --- |
| Service selector/EndpointSlice has no Ready backends | Fix readiness/dependency/selector per intended design | Routing traffic to unready Pods |
| VirtualService/HTTPRoute does not match Host/path | Adjust route rule/version under change control | Altering routes for multiple services |
| Route selects subset with zero endpoints | Fix traffic split/subset labels/rollout | Unexpected load spike on one version |
| Stale xDS EDS on a proxy | Resolve control-plane/config convergence per runbook | Mass proxy restarts causing outage |
| Incompatible DestinationRule TLS origination | Fix TLS mode/SNI/port per service contract | Breaking mTLS or weakening verification |
| PeerAuthentication mismatch | Fix enrollment/identity/cert issuance per policy | Relaxing STRICT can create vulnerabilities |
| AuthorizationPolicy denies valid source | Add minimal allow rule by identity/path | Allow-all destroys isolation |
| CNI/NetworkPolicy blocks confirmed hop | Fix exact CNI rule/route/tunnel/ACL | Lateral access or breaking other nodes' traffic |
| App backend not listening on expected port | Fix application listener/Service targetPort | Disrupting other proxies/backend clients |
| Egress registry missing authorized destination | Add ServiceEntry/egress route per policy | Overly broad outbound access |
| Retry storm/circuit breaker | Fix upstream root cause, retry budgets/pools | Increasing load, duplicate side effects |
| Ambient waypoint route/policy wrong | Fix waypoint enrollment/L7 route | Impacting multiple namespaces/services |

**Do not use as first diagnostic steps:** disabling sidecar injection, switching STRICT mTLS → PERMISSIVE, removing AuthorizationPolicy/NetworkPolicy, allowing cluster-wide egress, editing iptables/nftables, deleting BPF maps, restarting CNI/ztunnel/waypoint/control plane, scaling proxies to 0, or mass-deleting Pods. These actions affect security and availability while destroying original evidence.

### Acceptance Criteria

1. **Real user path** from app source identity to Service FQDN, not just curl localhost or PodIP.
2. Sidecar/ztunnel/waypoint proxies hold **correct config/policy/identity** and stable health status; no over-broad permissions.
3. Service/EndpointSlice/subsets contain the right ready endpoints, Service port, and targetPort.
4. **Upstream TCP/mTLS** succeeds on the failing hop, routing matches Host/SNI, HTTP/gRPC status meets contract.
5. **Retries, p95/p99 latency, and error rate** improve for the target request cohort, not just looking nicer in local proxy counters.
6. Neighboring workloads and unauthorized paths **remain blocked** per security policy.
7. Rollouts/recreates do not reintroduce stale xDS, lingering old endpoints, or policy drift; owner and rollback are defined.

## 52. Self-Practice Exercises and Suggested Answers

### Exercise 1 — Does PodIP Bypass the Service Mesh?

Frontend with a sidecar calls payments PodIP:8080 and gets HTTP 200, while calling Service FQDN gets 503. Can you conclude the PodIP request bypassed the proxy?

**Hint:** No. **Client and destination sidecars can still intercept.** Verify proxy logs, actual route/cluster, and interception config; PodIP may be using a passthrough route.

### Exercise 2 — Bypassing DNS Differs from Bypassing the Proxy

Frontend replaces payments.shop.svc with ClusterIP literal 10.96.12.34, and requests still traverse Envoy. What did this test exclude?

**Hint:** Part of **Service FQDN DNS resolution** if URL/IP/protocol match; **it did not exclude mesh routing, proxy interception, or the Service dataplane**. With HTTPS, changing the hostname can also alter SNI/Host.

### Exercise 3 — Backend localhost

Inside the payments Pod, curl 127.0.0.1:8080 returns 200. Is that enough to conclude the frontend→payments Service path is healthy?

**Hint:** No. A local test mainly proves the app socket/health inside the Pod; it does not check Service discovery, policy, mTLS, or upstream L3/L4.

### Exercise 4 — Ambient Without Sidecar

A Pod has no istio-proxy container, yet its namespace is ambient-enrolled and ztunnel is active. Can you say traffic bypasses the mesh?

**Hint:** No. L4 ztunnel can process traffic; an L7 waypoint may participate depending on enrollment and policy.

### Exercise 5 — Waypoint and PodIP

Service FQDN traffic goes through the L7 waypoint, while a PodIP call shows no waypoint access log yet shows ztunnel flows. How can this be described?

**Hint:** PodIP may have **bypassed the L7 waypoint in that test without bypassing ztunnel/L4 mesh**. Verify logging/capture and Host/identity before claiming different policies.

### Exercise 6 — STRICT mTLS

An out-of-mesh debug Pod gets reset when calling PodIP, while frontend with a sidecar works. Is there evidence CNI is broken?

**Hint:** Not yet. A destination requiring **mTLS identity** can reject it per policy. Do not downgrade STRICT or add allow-all just to debug.

### Exercise 7 — AuthorizationPolicy vs. NetworkPolicy

Client proxy completes TCP/mTLS to destination proxy, then receives 403 RBAC denied. Which layer should be checked first?

**Hint:** **Mesh authorization/identity/method/path**; L3/L4 NetworkPolicy already let it through. Inspect response origin and effective authz rules.

### Exercise 8 — Service Has Ready Pods, Yet Subset Is Empty

Service has 5 ready endpoints with version=v1; route sends canary traffic to subset version=v2. Envoy reports no healthy upstream. Why?

**Hint:** The selected subset **has no v2 endpoints**; Service-wide ready endpoint count does not guarantee every subset has backends. Check route/DestinationRule/EDS.

### Exercise 9 — RDS No Route

Envoy returns route_not_found before selecting an upstream host. Is there any basis to claim the backend Pod lost SYN packets?

**Hint:** No. Without a route match, the request may **never have attempted an upstream connection**; check Host/:authority, path, and effective RDS.

### Exercise 10 — Stale EDS

EndpointSlice points to the new PodIP, yet the proxy selects the old IP after rollout. Which direction to diagnose?

**Hint:** **xDS/EDS convergence, cluster membership, and rollout timeline**; do not look at the current Kubernetes snapshot and conclude the Service dataplane was right at every point in time.

### Exercise 11 — SYN-ACK Present, Yet TLS Fails

Proxy upstream TCP handshake completes, then mTLS trust verification fails. Should you check routes first instead of certs?

**Hint:** Routing at least reached the peer proxy; prioritize **SNI/cert/trust domain/SDS/PeerAuthentication** and policy, while still checking packets if additional evidence appears.

### Exercise 12 — One Request, Three TCP Connections

App → client proxy, proxy → destination proxy, destination proxy → app create three TCP connections. Why do TCP SEQ numbers at the app and backend differ?

**Hint:** Proxies **terminate/reoriginate connections**. Correlate via request ID/trace and timestamps rather than comparing SEQ across TCP sessions.

### Exercise 13 — Upstream Connect Fails After Route Match

Client Envoy has a route and selects PodIP:8080, yet reports upstream connection failure. What is the next step?

**Hint:** Check **TCP SYN/SYN-ACK/RST, mTLS handshake, NetworkPolicy/CNI, backend listener, and peer proxy** on that exact upstream hop. Do not edit RDS by guesswork once the route already matched.

### Exercise 14 — HTTP 503 Can Come from the App

Envoy selects a healthy backend, TCP/mTLS OK; payments app logs the request and itself returns 503 due to a DB timeout. Direct mechanism?

**Hint:** **Backend app/dependency.** The proxy merely forwarded the status; inspect app traces/DB path. Do not modify the mesh without evidence the proxy caused the fault.

### Exercise 15 — Response Flags

Envoy logs show flag **UH**, yet you have not read xDS endpoints, EndpointSlices, or outlier events. Can you state the Service has no Ready Pods?

**Hint:** Not yet. **No Healthy Upstream** can come from empty/missing EndpointSlice/EDS, an empty subset, health/ejection, or stale config; read context and proxy version.

### Exercise 16 — Retries Mask Errors

App returns HTTP 200, yet proxy metrics record two upstream connect failures and one successful retry. Can you conclude there is no network error?

**Hint:** No. The app saw logical success while upstream attempts failed; examine attempt-level logs, backend selection, request p99, and SLOs. At the same time, do not call it a user outage if retries completed within the deadline.

### Exercise 17 — Proxy p99 and App p99

Proxy p99=400 ms, backend p99=250 ms. Can you assert network p99=150 ms?

**Hint:** No. Percentiles **do not subtract linearly** and sample sets can differ due to retries/sampling. Correlate the same request/trace critical path.

### Exercise 18 — Pre-Proxy NetworkPolicy

Reports namespace calls payments Service and times out. Destination proxy has no access log; CNI flow logs show ingress deny for that source/port. Which direction to investigate?

**Hint:** **NetworkPolicy/CNI L3/L4** first; absence of proxy logs alone is insufficient, yet the matching flow deny reinforces the mechanism. Fix the minimal rule rather than deleting policies.

### Exercise 19 — Missing Sidecar Injection

A new frontend replica lacks a sidecar and lacks ambient enrollment; destination requires STRICT mTLS. The new replica fails while old replicas succeed. What to isolate first?

**Hint:** Mesh injection/enrollment, workload identity, Pod template annotations/labels, admission behavior, and policy. Do not downgrade destination mTLS.

### Exercise 20 — Egress Service Registry

Frontend resolves partner.example.test successfully, yet the sidecar reports the outbound destination is unregistered under egress policy. Is changing upstream DNS appropriate?

**Hint:** No. Check **ServiceEntry/outboundTrafficPolicy/egress gateway**, proxy cluster/route, and destination approval. Do not enable allow-all egress.

### Exercise 21 — TLS Origination

App calls HTTPS, yet the proxy is configured with incompatible TLS origination. TCP connects, then TLS alert occurs. Where to measure?

**Hint:** TLS policy at each hop, SNI/ALPN, certificate, DestinationRule TLS mode, app scheme, and TLS termination point; do not use -k as a fix.

### Exercise 22 — gRPC Trailers

HTTP/2 response has HTTP 200 and **grpc-status=14**. Did the RPC succeed or fail?

**Hint:** Failed at the RPC layer, **UNAVAILABLE**. Check gRPC method/deadline, upstream resets, retries, and app/proxy logs.

### Exercise 23 — Direct Comparison from the Wrong Source

A debug Pod in another namespace without a sidecar fails to reach the backend, while frontend through the mesh succeeds. Did the direct test prove the mesh is good and CNI is bad?

**Hint:** No. Source identity, NetworkPolicy, mTLS mode, node, Host/SNI, and proxy interception differ. You need an authorized, controlled comparison and to document variables not held constant.

### Exercise 24 — Correlating Proxy and Incident

After deployment, Service FQDN requests return 503; application logs show no requests; Envoy logs record NR route_not_found; PodIP with a different Host returns 200 and Envoy logs still show the request. Write a brief evidence-based conclusion.

**Hint:** "Client proxy did not match a route for the Service FQDN/Host and made no upstream attempt. The PodIP request took a different route and **still traversed Envoy**. The direct mechanism is route configuration/matching; compare effective RDS, VirtualService/HTTPRoute, and change history to verify root cause. There is no evidence CNI dropped packets or that the direct path bypassed the proxy."

## 53. Key Takeaways

**In a service mesh, replacing Service FQDN with PodIP does not mean the connection bypassed proxies.** Identify the exact **client sidecar/ztunnel, waypoint, destination proxy, Service VIP, and backend socket** participating in the real path, then compare each connection against **DNS, IP/route, xDS listeners/routes/clusters/endpoints, mTLS identity, AuthorizationPolicy, NetworkPolicy, and TCP/TLS/HTTP/gRPC logs and captures**.

When an application receives 503/timeout, first determine **whether the proxy received the request, whether a route matched, whether healthy upstreams existed, whether upstream TCP/mTLS succeeded, and whether the backend returned a response**. One request can generate multiple upstream attempts via retries; one proxy can open new TCP connections with independent sequence numbers. **Pod Ready and valid EndpointSlices do not prove Envoy synced**, and proxy response flags cannot confirm root cause without effective config and a timeline.

To compare against a **proxy-free path**, you need a path **truly verified free of interception** and **authorized for mTLS/authorization/security**; otherwise, use per-hop evidence rather than pretending PodIP means direct. **Do not disable STRICT mTLS, remove mesh policies, open broad egress, restart CNI/Envoy en masse, or flush rules for guesswork.** Change only the exact evidenced mechanism with approval and rollback; validate finally using **real requests from the previously failing source**, matching Host/SNI, identity, HTTP/gRPC status, latency, and SLOs.
