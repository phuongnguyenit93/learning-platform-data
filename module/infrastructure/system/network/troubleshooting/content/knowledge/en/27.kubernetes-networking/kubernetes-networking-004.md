# Distinguishing an Unready Pod from a Network Forwarding Failure

A Kubernetes Service has three Pods in the **Running** state, yet users receive HTTP 503. The operations team immediately suspects kube-proxy or the CNI is dropping traffic. When they inspect the **EndpointSlice**, they see zero endpoints with **`ready=true`**: the application is still initializing its database, so the readiness probe returns 503. In another incident, the Pods are already **`Ready=True`** and the EndpointSlice lists the right Pod IP and port, yet requests through the Service ClusterIP time out due to the dataplane or NetworkPolicy. Both situations share similar symptoms, yet **require fixes at completely different layers**.

This lesson belongs to the **Kubernetes** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to practice the diagnostic workflow from symptom to DNS, IP, routing, TCP, TLS, HTTP, and gRPC using **`kubectl`, logs, EndpointSlice, routing, and packet captures**. The focus is **separating a Pod not yet eligible to receive traffic from a forwarding failure from client through Service to Pod**, avoiding restarting Pods, deleting NetworkPolicy, or editing CNI without evidence.

Examples use namespace **shop**, Service **checkout-svc**, Deployment **checkout**, Pod **checkout-7d8b6c9f5-x1abc**, port **8080**, Pod IP **10.244.2.15**, ClusterIP **10.96.12.34**, and hostname **checkout-svc.shop.svc.cluster.local**. These are assumed data in a lab cluster; actual CIDRs and IPs depend on the cluster, CNI, and IPAM. Run tests only on authorized namespaces, nodes, and workloads.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish **Pod phase Running**, the **READY** column, **ContainersReady/Ready** conditions, container state, and readiness gates.
2. Explain how **readinessProbe, livenessProbe, and startupProbe** differ in traffic removal vs. restart behavior.
3. Read **Service selector**, **`targetPort`**, **EndpointSlice addresses/ports**, and **ready/serving/terminating**.
4. Compare **in-Pod**, **client → Pod IP**, **client → Service ClusterIP**, and **client → Service DNS**.
5. Separate missing backends, unready backends, DNS, NetworkPolicy, Service dataplane, Pod CNI, and application/TLS errors.
6. Gather controlled evidence with read-only commands, small requests, logs, and packet captures.
7. Conclude the mechanism and verify post-fix from the exact affected client.

## 2. Four Layers That Must Not Be Conflated

~~~mermaid
flowchart LR
    C["Client Pod"] --> D["DNS: checkout-svc"]
    D --> V["Service VIP:80"]
    V --> T["Dataplane: kube-proxy / eBPF / CNI"]
    T --> P["Pod endpoint:8080"]
    R["Pod Ready / EndpointSlice conditions"] --> T
~~~

This is a logical diagram. **EndpointSlice and readiness are control data driving backend selection**, not a hop that packets traverse. **CoreDNS does not forward TCP requests**: DNS returns an address, and the client connects to the destination. Service VIP forwarding is handled by the dataplane, using kube-proxy or an alternative implementation.

| Layer | Question | Primary Evidence |
| --- | --- | --- |
| **Pod/application** | Is the container running, app listening, and app ready? | Conditions, probes, sockets, logs |
| **Service/control plane** | Which Pods does the Service select, and which endpoints can receive traffic? | Selector, labels, EndpointSlice, ports |
| **Service/CNI dataplane** | Are packets from client to backend forwarded properly? | Service VIP, Pod IP, node/CNI/NetworkPolicy, captures |
| **DNS and application** | Did the client reach the right IP:port and get valid TLS/HTTP? | DNS, TCP trace, SNI/Host, status |

**Pod Ready=True does not prove the Service route works. Having an endpoint does not prove requests complete.** Likewise, a Service with no ready endpoints is not enough to blame the CNI.

## 3. Pod Running Is Not Pod Ready

| Field | Practical Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| **status.phase=Running** | Pod is bound to a node and has containers created/running or restarting per phase definition | All containers are ready |
| **Container state=Running** | Process inside the container is running | HTTP `/ready` succeeds |
| **ContainersReady=True** | Containers have met container-ready conditions | Pod `Ready` is definitely True if readiness gates exist |
| **Pod condition Ready=True** | Composite Pod readiness conditions are satisfied | Network paths from all clients work |
| **`kubectl get pods` READY 1/1** | Displayed count of ready containers out of total | Custom Pod readiness gates are definitely True |
| **`CrashLoopBackOff` in STATUS** | `kubectl` display of container restart/backoff | That this is a Pod phase |
| **`Terminating` in `kubectl`** | Pod is being deleted/drained | Existing TCP sessions ended immediately |

~~~text
NAME                           READY   STATUS    RESTARTS   AGE
checkout-7d8b6c9f5-x1abc       0/1     Running   0          2m
checkout-7d8b6c9f5-y2def       1/1     Running   0          2m
~~~

The first Pod is **Running yet its container is not ready**. With readiness gates, you can also see **1/1** while **Pod condition `Ready=False`**. Read **PodScheduled**, **Initialized**, **ContainersReady**, **Ready**, and any custom conditions. Some versions also show **PodReadyToStartContainers**; do not assume this condition exists on every cluster.

**Pending** can result from node scheduling, image pull, storage, init containers, or sandbox/CNI setup. Inspect Events and specific reasons rather than calling every Pending Pod a network failure.

## 4. Readiness, Liveness, and Startup Probes

| Probe | Objective | On Failure |
| --- | --- | --- |
| **readinessProbe** | Ready to accept new requests? | Container unready; Pod `Ready` can turn False; normally excluded from ready endpoints |
| **livenessProbe** | Is the container still alive by criteria? | Kubelet may restart container after `failureThreshold` |
| **startupProbe** | Has the app initialized enough for liveness/readiness? | Until it succeeds, liveness/readiness do not run; exceeding threshold may restart |

**Readiness failure does not automatically restart a container**, whereas **liveness failure can trigger restarts**. Whether clients see HTTP 503 from an ingress/proxy or a TCP timeout depends on where the client connects and the implementation; not every "no backend" condition yields the same HTTP status.

Partial Pod spec example:

~~~yaml
containers:
  - name: checkout
    image: example.invalid/checkout:demo
    ports:
      - name: http
        containerPort: 8080
    readinessProbe:
      httpGet:
        path: /ready
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3
    livenessProbe:
      httpGet:
        path: /live
        port: http
      periodSeconds: 10
      timeoutSeconds: 2
    startupProbe:
      httpGet:
        path: /startup
        port: http
      periodSeconds: 5
      failureThreshold: 24
~~~

This snippet is illustrative, not a complete manifest or standard threshold set for every workload. Tune parameters to startup duration, dependency latency, and SLOs.

## 5. Unready Can Also Stem from the Network Path to the Probe

Kubelet normally runs HTTP/TCP probes along the **node → Pod IP:port** path, not client → Service VIP. Therefore:

- An app listening only on **127.0.0.1:8080** can answer `curl localhost` inside the Pod yet fail HTTP/TCP probes targeting **Pod IP:8080**.
- A `/ready` probe returning 404 or 503 from the app/dependency still makes the Pod Unready even when TCP connect works.
- A broken **Node → Pod IP** path due to CNI/routing/firewall can also make probes time out; do not conclude every Unready Pod is an app bug.
- An **`exec` probe** runs inside the container and has a different vantage point than kubelet HTTP/TCP probes.
- A **gRPC probe** has distinct health semantics; do not assume every Pod exposes HTTP `/ready`.

To conclude, read **probe spec + Events + app logs + Pod IP tests**; never remove a probe just to "turn the dashboard green." Doing so can expose an incapable backend through the Service.

## 6. Service Selector, targetPort, and Actual Backends

~~~text
Service selector: app=checkout
Pod A labels: app=checkout, tier=api      -> match
Pod B labels: app=inventory, tier=api     -> no match
Service port: 80
Service targetPort: http
Pod/container named port http: 8080
EndpointSlice port: 8080
~~~

A Service with a **selector** normally selects Pods via labels and the controller reflects endpoints into EndpointSlices. A selectorless Service can manage endpoints through other mechanisms. To investigate **checkout-svc:80**, verify **port 80 → targetPort 8080**.

**`containerPort`** is declarative metadata and does not create a listener; **`targetPort`** can be a name or number. Names must match a named container port per design. Never infer from the replica count that the Service definitely has that many ready endpoints.

## 7. Read All EndpointSlices and Conditions

~~~bash
kubectl -n shop get svc checkout-svc -o wide
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-svc -o wide
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-svc -o yaml
~~~

A Service can have **multiple EndpointSlices**. Inspect **addresses**, **ports**, **targetRef**, **nodeName**, **addressType**, and **conditions** for every endpoint; do not read only one slice or infer all slices from the legacy Endpoints resource.

| Condition | Interpretation | Exceptions |
| --- | --- | --- |
| **ready** | Eligible for normal traffic per controller/policy | `publishNotReadyAddresses` Service and special backend semantics |
| **serving** | Endpoint is still considered able to serve, including while terminating | Does not guarantee every request succeeds |
| **terminating** | Endpoint's Pod is currently being deleted | Does not mean all active connections stop immediately |

On terminating endpoints, **`ready` is typically false**, while **`serving` may be true** to support conditional draining/traffic policies. Some dataplanes handle local terminating endpoints specially; verify policy and implementation rather than assuming they are always selected or always excluded.

With **`publishNotReadyAddresses=true`**, normal readiness-based filtering has an exception; **do not rigidly equate the `ready` flag with Pod Ready** before reading the Service configuration.

## 8. Readiness Gates and Rolling Updates

A Pod with **`readinessGates`** requires additional custom conditions beyond container readiness. Even when containers are ready, if a gate is not True, the Pod stays **`Ready=False`**. During a rolling update, new Pods may be Running yet unready (warming up), while old Pods are Terminating and draining connections.

Also check **`readyReplicas`**, **`availableReplicas`**, **`minReadySeconds`**, **`maxUnavailable`/`maxSurge`**, shutdown grace periods, and custom readiness conditions. Never force custom gates True or weaken probes just to populate Service endpoints while the workload is unsafe.

## 9. Four Hop-by-Hop Tests

| Test | Source | Destination | What Is Tested |
| --- | --- | --- | --- |
| **A. In-Pod** | Pod `checkout` | `localhost:8080` or `PodIP:8080` | Process/listener/app |
| **B. Direct Pod IP** | Authorized client Pod | `PodIP:8080` | CNI/NetworkPolicy/Pod listener |
| **C. Service VIP** | Same client Pod | `ClusterIP:80` | Service selection/dataplane |
| **D. Service DNS** | Same client Pod | `checkout-svc.shop.svc.cluster.local:80` | DNS + Service |

**A passes, B fails:** consider loopback bind, CNI/NetworkPolicy. **B passes, C fails:** check selector, EndpointSlice, `targetPort`, and Service dataplane. **C passes, D fails:** DNS/name/family is a likely candidate. **B succeeding does not prove C will succeed.** Keep the same client Pod, timeframe, protocol/path, and TLS Host/SNI where applicable.

## 10. Read Pod/Service/Deployment in the Right Namespace

~~~bash
kubectl -n shop get pods -l app=checkout -o wide
kubectl -n shop get deploy checkout -o wide
kubectl -n shop get svc checkout-svc -o yaml
kubectl -n shop describe pod checkout-7d8b6c9f5-x1abc
kubectl -n shop get pod checkout-7d8b6c9f5-x1abc -o yaml
~~~

Record **Pod IP/node/labels/conditions**, container readiness/restarts, probe config, and Service selector/ports/`targetPort`. `-n shop` is illustrative; substitute the assigned namespace. **Forbidden** from RBAC does not mean the resource is absent. Avoid `-A` on multi-tenant clusters outside your investigation authority.

## 11. Inspect Unready Causes via Describe, Events, and Logs

Within the same failure window:

~~~bash
kubectl -n shop describe pod checkout-7d8b6c9f5-x1abc
kubectl -n shop logs checkout-7d8b6c9f5-x1abc -c checkout --tail=150 --timestamps
kubectl -n shop get events --sort-by=.metadata.creationTimestamp
~~~

**`kubectl describe`** shows **Conditions**, probe definitions, container restart counts, and Events such as *Readiness probe failed: HTTP probe failed with statuscode: 503* or *connection refused*. Event phrasing depends on Kubernetes version and component. **An Event only confirms kubelet recorded a probe failure**; find the underlying cause from responses, sockets, app dependencies, or the node→Pod path.

If the container restarted, previous-instance logs can help explain why:

~~~bash
kubectl -n shop logs checkout-7d8b6c9f5-x1abc -c checkout --previous --tail=150 --timestamps
~~~

**`--previous`** can error if no prior container exists; do not treat that as proof a restart never occurred. In multi-replica Deployments, read logs from the **failing Pod** and a control Pod without mixing requests across Pods.

### Distinguishing Common Probe Messages

| Event/Log | Priority Hypothesis | Next Evidence |
| --- | --- | --- |
| HTTP **503** from `/ready` | App received request but self-reports unready | App startup, DB/cache, dependencies |
| HTTP **404** from `/ready` | Wrong path/virtual host/route or app doesn't expose endpoint | Probe spec, app routes, Host headers |
| **`connection refused`** to Pod IP | App not listening, loopback bind, wrong port, or active reject | Pod socket, port, SYN/RST |
| **`context deadline exceeded`** / timeout | App too slow, CPU stall, node→Pod network loss | Latency, CPU, CNI path, packet capture |
| **`exec probe failed`** | Command inside container or app check failed | Command output, executable, permissions |
| **`FailedCreatePodSandBox`** | CNI/sandbox/network setup failed | Events, runtime/kubelet/CNI logs |
| Restarts rising due to liveness | Container restarted by kubelet per threshold | Liveness spec, prior logs, node health |

**Do not conclude root cause from Event text alone**: a TCP timeout can come from an app not accepting connections, the network path, a firewall, or node congestion.

## 12. Extracting Exact Ready Conditions from the API

Read Pod conditions cleanly instead of relying only on the READY column:

~~~bash
kubectl -n shop get pod checkout-7d8b6c9f5-x1abc \
  -o jsonpath='{range .status.conditions[*]}{.type}={.status} reason={.reason}{"\n"}{end}'
~~~

Read container statuses:

~~~bash
kubectl -n shop get pod checkout-7d8b6c9f5-x1abc \
  -o jsonpath='{range .status.containerStatuses[*]}{.name} ready={.ready} restarts={.restartCount}{"\n"}{end}'
~~~

Read only `spec.readinessGates` if present:

~~~bash
kubectl -n shop get pod checkout-7d8b6c9f5-x1abc \
  -o jsonpath='{.spec.readinessGates}'
~~~

If **`ContainersReady=True`** and **`Ready=False`**, inspect `readinessGates`/custom Pod conditions, Pod deletion state, and node status; do not immediately call it a TCP fault. If the container is unready, check probe configuration and startup/app status. JSONPath snippets illustrate supported `kubectl` queries; absent fields print blank, so read the full YAML when in doubt.

## 13. Service Selector Label Drift: Not a Packet Forwarding Failure

Example Service config:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-svc
  namespace: shop
spec:
  selector:
    app: checkout-api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Yet the Pod carries label **`app=checkout`**. **The Service does not select that Pod**, even if the Pod is `Ready=True` and returns HTTP 200 on Pod IP. Consequently, EndpointSlices created by the Service controller will omit this Pod's endpoint.

Verification:

~~~bash
kubectl -n shop get svc checkout-svc -o yaml
kubectl -n shop get pods -l app=checkout-api --show-labels
kubectl -n shop get pods -l app=checkout --show-labels
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-svc -o yaml
~~~

**Direct mechanism:** control-plane selector mismatch, not CNI dropping SYNs. Before fixing labels/selectors, verify the Deployment/Helm/GitOps owner and rollout scope; a label may be referenced by multiple Services or NetworkPolicies, so changing it can unintentionally open or block traffic.

## 14. Wrong targetPort Can Fail Even When Endpoints Are Ready

Suppose the Service specifies:

~~~yaml
ports:
  - name: http
    port: 80
    targetPort: 9090
~~~

While the app **listens on `0.0.0.0:8080`**. Endpoint entries may still be created with **port 9090**, and Pod `Ready` can be True if the readiness probe checks port 8080. Clients calling `Service:80` are directed to `PodIP:9090`, where nothing listens.

**Separate three fields:**

| Field | Example | Purpose |
| --- | --- | --- |
| Service **port** | 80 | Port clients call on Service VIP/DNS |
| Service **`targetPort`** | 9090 | Backend port the Service forwards to |
| App listening socket | 8080 | Actual port on Pod IP owned by process |

If `targetPort` is a **named port**, inspect the port name **on the selected Pod**, not just another sample Pod. For workloads with differing Pod templates, a single Service can resolve named ports differently across EndpointSlices if supported; check actual EndpointSlices rather than assuming.

**Declaring `containerPort: 8080` does not create a listener.** The app might not be running, might bind loopback, or might serve on a different port.

## 15. Empty EndpointSlice, Unready Endpoint, and Pod IP Failure Are Three Different Things

| Observed State | Possible Meaning | First Direction |
| --- | --- | --- |
| No EndpointSlice or addresses for selector-based Service | No Pods matched, controller sync lag, wrong selector or endpoint management | Service selector/Pod labels/controller |
| Has addresses but **`ready=false`** | Pod unready/terminating/gates; Service policy exception | Pod conditions, probes, terminating, `publishNotReadyAddresses` |
| Has **`ready=true`** and right port | Control plane reports eligible backend | Test direct Pod IP and Service VIP to verify dataplane |
| Direct Pod IP unreachable from client | CNI routing, NetworkPolicy, Pod listener, or firewall | Source→PodIP capture, node/Pod socket |
| Direct Pod IP works, Service VIP fails | Selector/endpoint metadata, `targetPort`, or Service dataplane | EndpointSlice/Service policy + node dataplane |
| Service VIP works, FQDN fails | DNS record/search domain/family/cache | DNS query, CoreDNS, policy |

**Zero ready backends does not mean network packets are being dropped.** Conversely, Kubernetes reporting ready backends does not guarantee the dataplane works: valid control-plane metadata does not ensure all nodes have programmed state or forwarding succeeds.

## 16. Collect Service Endpoints by Exact Address Family and Port

Read commands:

~~~bash
kubectl -n shop get svc checkout-svc \
  -o jsonpath='{.spec.type}{" "}{.spec.clusterIP}{" "}{.spec.ipFamilies}{"\n"}'
kubectl -n shop get endpointslice \
  -l kubernetes.io/service-name=checkout-svc -o yaml
~~~

Key details:

- **`addressType: IPv4` or `IPv6`** on the EndpointSlice; do not mix up an IPv4 ClusterIP with an IPv6-only Pod endpoint.
- **`ports[].protocol`** is TCP, UDP, or SCTP as configured; running TCP tests against a UDP Service is meaningless.
- **`ports[].name/port`** must match the selected Service `targetPort`.
- **`targetRef`** if present links to the Pod, though another controller may manage the EndpointSlice; do not guess from slice name alone.
- **`nodeName`/`zone`/hints** can relate to topology-aware routing if enabled.
- **`publishNotReadyAddresses`**, **`internalTrafficPolicy`/`externalTrafficPolicy`**, **`sessionAffinity`**, and termination can alter endpoint selection.

For a **headless Service (`clusterIP: None`)**, DNS can return endpoint addresses directly rather than a Service VIP. Therefore, **having no ClusterIP to probe** is not a Service failure; diagnose name resolution, Pod IPs, and readiness/endpoint publication under headless semantics.

## 17. Test A: Check the Application Inside the Pod

In an authorized Pod that has tools:

~~~bash
kubectl -n shop exec checkout-7d8b6c9f5-x1abc -c checkout -- \
  sh -c 'curl -sS -v --connect-timeout 3 --max-time 8 http://127.0.0.1:8080/ready'
~~~

If the image has **`ss`**:

~~~bash
kubectl -n shop exec checkout-7d8b6c9f5-x1abc -c checkout -- \
  sh -c 'ss -lnt'
~~~

Not every image has **`sh`, `curl`, `ss`**. An **`executable not found`** error only indicates a missing tool, **not a network failure**. If the Pod contains multiple containers, containers in the same Pod normally **share the network namespace** and therefore see the same localhost/socket table, even when filesystem and process views differ.

**If the app binds only `127.0.0.1`**, a localhost test succeeds while kubelet TCP/HTTP probes and peer Pods targeting the Pod IP fail. Therefore, when authorized, also test **`PodIP:8080`** or inspect socket binds rather than testing localhost alone.

## 18. Test B: Client Pod Directly to Pod IP

From the **same source Pod that hit the error**, when tools exist:

~~~bash
kubectl -n shop exec client-demo -- \
  sh -c 'curl -sS -v --connect-timeout 3 --max-time 8 http://10.244.2.15:8080/ready'
~~~

**`client-demo`** and the IP are placeholders; use the real Pod/endpoint from inspection. Workloads can face different NetworkPolicies based on **namespace/pod labels**: testing from a random debug Pod with a different identity **may not represent the real client**.

If B fails, record **actual Pod IP/port, source Pod IP/node/labels, destination node**, and inspect routing, CNI, NetworkPolicy, ingress/egress policies, and app bind. If B succeeds, it proves at least the **source→PodIP:8080 path** and that the app answered that request; it does not yet prove Service VIP/dataplane or any other backend works.

## 19. Tests C/D: ClusterIP and DNS from the Same Client Pod

~~~bash
kubectl -n shop exec client-demo -- \
  sh -c 'curl -sS -v --connect-timeout 3 --max-time 8 http://10.96.12.34:80/ready'

kubectl -n shop exec client-demo -- \
  sh -c 'curl -sS -v --connect-timeout 3 --max-time 8 http://checkout-svc.shop.svc.cluster.local:80/ready'
~~~

**Using `/ready` here is only to match the same app path.** In real systems, a readiness endpoint may be internal-only or unrepresentative of business APIs; test with the real app contract and authorization. **Do not confuse Service port 80 with Pod port 8080.**

Test branching:

- **VIP succeeds, DNS fails:** record DNS answer, search domains, resolver, and actual family.
- **Pod IP works, VIP fails:** inspect backend metadata, Service `port`/`targetPort`, dataplane, and traffic policy.
- **VIP works, FQDN returns HTTP 404/421:** could be HTTP Host, virtual host, TLS SNI, or routing rather than DNS.
- **VIP works intermittently:** Service may pick among multiple backends where one Pod/endpoint fails; correlate requests to actual backends rather than running a single `curl`.

One HTTP test does not prove an entire Service is healthy, especially with multiple replicas, load balancing, session affinity, and proxies.

## 20. NetworkPolicy: Backend Ready Yet Connections Blocked

**NetworkPolicy does not directly determine Pod `Ready`**; it defines ingress/egress rules between endpoints when the **CNI supports and enforces NetworkPolicy**. Having no NetworkPolicy does not mean no firewall/security group exists; policies can live at the node, cloud, service mesh, or platform level.

~~~bash
kubectl -n shop get networkpolicy
kubectl -n shop describe networkpolicy checkout-policy
kubectl -n shop get networkpolicy -o yaml
~~~

`checkout-policy` is just an example name. To evaluate a flow, determine:

- Which namespace and **labels** the **source Pod** has.
- Which namespace and **labels** the **destination Pod** has.
- Which NetworkPolicy selects the **destination Pod** for ingress, and which selects the **source Pod** for egress.
- Whether `policyTypes`, `ports`, `protocol`, and `podSelector`/`namespaceSelector`/`ipBlock` match the real flow.
- Whether the CNI enforces policy as expected, and whether non-NetworkPolicy controls also apply.

If a Pod is isolated for **Ingress**, inbound traffic needs a **matching allow rule**; if the source Pod is isolated for **Egress**, outbound traffic needs an allow rule. When both sides are isolated, **both directions must allow the flow**. Standard NetworkPolicies use **additive allow** semantics, not linear deny/allow ACL ordering.

### Illustrative Policy Example

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-policy
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: checkout
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Under this policy, **Pods in the same namespace `shop` carrying `role=frontend`** match the illustrative source rule. Pods in other namespaces **are not automatically allowed** simply by carrying `role=frontend`; cross-namespace access requires an explicit `namespaceSelector` or combined selector. The NetworkPolicy port refers to the **destination Pod port (8080)**, not automatically the Service port (80).

**Note:** Whether packets are evaluated before or after Service DNAT/SNAT varies by network plugin, so when using `ipBlock` for ClusterIP or source NAT, consult the implementation and measure actual packets. Do not assume every plugin evaluates Service VIP and Pod IP at the same hook.

## 21. Control Matrix Separating NetworkPolicy from Service Dataplane

Assume `checkout` Pod `Ready=True` and EndpointSlice `ready=true`:

| Test | Result | Isolation Direction |
| --- | --- | --- |
| `checkout` `localhost:8080` | Pass | App works at least inside its namespace |
| `frontend` Pod same namespace → `checkout` PodIP:8080 | Pass | CNI/path/policy works for this source |
| Client Pod in another namespace → same PodIP:8080 | Timeout | Suspect source identity/NetworkPolicy, cross-namespace path |
| `frontend` → `checkout-svc:80` | Pass | Service dataplane works for `frontend` |
| Client Pod in another namespace → `checkout-svc:80` | Timeout | Source policy, egress/ingress, routing, or per-node dataplane |

These inferences are **hypotheses**, never final conclusions from the table alone. If the source Pod is on **another node** while `frontend` shares a node with the backend, a cross-node CNI issue could also explain the difference. Test a **same-label client on another node** and a **different-label client on the same node** if valid controls exist.

A NetworkPolicy may permit **readiness probes from kubelet/node** per CNI behavior while blocking a **client Pod**, leaving the Pod Ready while a consumer times out. Conversely, misconfigured CNI/host policy can block probe traffic and make the Pod Unready; **never assume kubelet probes are always exempt from or always blocked by NetworkPolicy**.

## 22. CNI Pod-to-Pod Networking: Same-Node vs. Cross-Node

Every regular Pod has its own IP in the Pod network, and containers inside the same Pod share a network namespace. The **Pod → Pod** path can traverse veth/bridge, vRouter, VXLAN/Geneve overlays, underlay routing, eBPF forwarding, or cloud network interfaces depending on the plugin.

~~~text
Client Pod P1 on Node A
   | TCP to 10.244.2.15:8080
   v
Node A CNI forwarding / routing / policy
   |
   +-- same node? --> veth/destination Pod
   |
   +-- different node? --> underlay/overlay/tunnel → Node B → destination Pod
~~~

Minimum comparison:

1. Record **PodIP and `nodeName`** of client and backend.
2. Pick one **same-node** backend and one **cross-node** backend if available and permitted.
3. Test **direct Pod IP:port** with the same protocol/time from the same source.
4. Correlate packet captures at Pod/source node/destination node with CNI counters/logs.
5. Record routes, MTU, tunnel/firewall state, and actual packet translations.

**Same-node passes while cross-node fails** points toward inter-node underlay/overlay/encapsulation/MTU/security-groups rather than an unready app, though you must still rule out selector, policy, node taints, and backend differences before assigning blame.

## 23. How Is a Service VIP Implemented?

A **Service ClusterIP** is a Service virtual address. It normally does not correspond to a process binding that ClusterIP on every node. Depending on the cluster, Service packet translation and backend selection can be handled by:

- **kube-proxy `iptables` mode**;
- **kube-proxy `IPVS` mode**;
- **kube-proxy `nftables` mode** on supported versions/platforms;
- **eBPF-based kube-proxy replacement** or CNI/cloud dataplane;
- **user-space proxy / L7 service mesh** in other architectures.

**Absence of a `kube-proxy` DaemonSet does not prove the Service dataplane is broken**: the cluster may use a kube-proxy replacement or managed control plane. Conversely, a **`kube-proxy` Pod in Running state** does not guarantee all Service rules or BPF maps are properly programmed on the failing node.

Questions to answer:

| Question | Evidence |
| --- | --- |
| Which dataplane does the source node use? | CNI/operator config, authorized node agent/component logs |
| Are the Service VIP and port programmed? | Implementation-specific iptables/IPVS/nftables/eBPF maps/counters |
| Have endpoints synced? | Latest EndpointSlice state and dataplane backend state |
| Which Pod IP is traffic NATed/forwarded to? | Conntrack/flow logs, TCP capture |
| Is there a node-specific failure? | Compare client Pods across multiple nodes for the same request |

Do not run **`iptables -F`**, **`nft flush`**, delete BPF maps, or restart node agents to "reload Services" without change approval; that can disrupt traffic across the entire node.

## 24. Service Endpoints Are Healthy, Yet VIP Fails on One Node

Suppose **`PodIP:8080`** works from a client on Node A; **Service VIP:80** from Node A times out, while Service VIP from Node B succeeds. Meanwhile, the EndpointSlice has ready backends and Service/`targetPort` are right.

Possibilities to examine:

- Node A has not synced **Service backend programming**;
- `kube-proxy`/eBPF agent on Node A has errors or configuration drift;
- Policy or service routing behaves differently on Node A;
- Stale conntrack state, wrong tuple, or source NAT issue;
- Node A picks a failing backend via `sessionAffinity`/topology, while Node B picks another backend;
- The CNI path to the VIP-selected backend differs from the earlier direct Pod IP test.

**Do not conclude `kube-proxy` is broken just because direct Pod IP passed and VIP failed.** The direct test may have hit Pod A while the Service selected Pod B; identify the actual backend via app headers/logs, trace IDs, socket flows, or authorized captures.

Testing from the node host instead of a client Pod can also take the host **`OUTPUT` dataplane path** rather than the **Pod-to-Service** flow. Prefer testing from the **same client Pod**.

## 25. Headless Service: Having No VIP Is Normal Behavior

With **`spec.clusterIP: None`**, a headless Service uses DNS to return the set of eligible **endpoint addresses** instead of a shared ClusterIP.

~~~text
checkout-headless.shop.svc.cluster.local
  → 10.244.2.15
  → 10.244.3.22
~~~

Therefore:

- **Do not test `ClusterIP:80`** as a Service VIP when the Service has no ClusterIP.
- Check DNS A/AAAA records, Pod readiness/publication, and EndpointSlices.
- The client picks a Pod IP from DNS itself; load balancing and connection reuse depend on the client library and DNS caching.
- **`publishNotReadyAddresses`** can publish unready addresses for discovery purposes (such as StatefulSet bootstrapping); do not automatically call this a controller bug.

A Service DNS lookup returning multiple Pod IPs does not mean every Pod is serving well; test individual endpoints, logs, and status per workload requirements.

## 26. DNS: Ready Pods and Healthy VIP Can Still Fail Name Resolution

Kubernetes typically provides Service DNS via CoreDNS or an integrated provider, though a container can use **`dnsPolicy`/`dnsConfig`**, NodeLocal DNSCache, or a custom DNS proxy. Check from the **source Pod**:

~~~bash
kubectl -n shop exec client-demo -- sh -c 'cat /etc/resolv.conf'
kubectl -n shop exec client-demo -- sh -c 'getent hosts checkout-svc.shop.svc.cluster.local'
~~~

If the image lacks **`getent`/`sh`**, rely on client logs or an approved debug workflow. If `nslookup` is available, you can query A/AAAA, keeping in mind tool resolver/search-domain behavior can differ from the application.

| Result | Investigation Direction |
| --- | --- |
| Literal ClusterIP TCP/HTTP succeeds, Service FQDN NXDOMAIN | Wrong namespace, cluster domain, DNS records/policy |
| FQDN returns a different IP than expected ClusterIP | Headless Service, cache, name shadowing, wrong namespace |
| FQDN DNS timeout | Pod DNS route/egress NetworkPolicy to resolver, CoreDNS health |
| DNS succeeds, TCP timeout | Move to Service/endpoint/dataplane; do not call it a DNS bug |
| DNS returns AAAA, client lacks IPv6 connectivity | IP family/dual-stack, DNS client selection, and IPv6 path |

Inside a namespace, short name **`checkout-svc`** expands via search domains; from another namespace, use **`checkout-svc.shop`** or the cluster-domain FQDN. **Do not assume the cluster domain is always `cluster.local`**; read cluster config/`resolv.conf` if discrepancies appear.

## 27. InternalTrafficPolicy Local and Topology-Aware Routing

A Service can shape backend selection through configuration:

| Mechanism | Effect | Pitfall |
| --- | --- | --- |
| **`internalTrafficPolicy: Cluster`** | Normally allows forwarding to endpoints cluster-wide per policy | Still constrained by NetworkPolicy/CNI |
| **`internalTrafficPolicy: Local`** | Only accepts endpoints local to the source node for internal Service traffic | A node lacking eligible local endpoints may fail to serve the Service |
| **`externalTrafficPolicy: Local`** | Selects local endpoints for external NodePort/LB traffic | Do not apply reasoning directly to all ClusterIP clients |
| **Topology-aware routing/hints** | Prefers backends by topology when conditions qualify | Does not guarantee every request stays in-zone |
| **`sessionAffinity: ClientIP`** | Can pin a client to one backend for a configured duration | One unhealthy backend causes the same client to fail repeatedly |

For example, **`internalTrafficPolicy: Local`** can produce: a client on Node A fails calling the Service when Node A has no local ready endpoint, while Pod IP on Node B remains directly reachable. That can be **intended policy behavior**, not a kube-proxy bug.

Read:

~~~bash
kubectl -n shop get svc checkout-svc \
  -o jsonpath='{.spec.internalTrafficPolicy}{" "}{.spec.externalTrafficPolicy}{" "}{.spec.sessionAffinity}{"\n"}'
kubectl -n shop get pods -l app=checkout -o wide
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-svc -o yaml
~~~

**Do not flip `Local` → `Cluster` immediately to cure timeouts** if Local is required for locality, source-IP preservation, or cost policy. Confirm intended design and rollout placement.

## 28. Ingress, Gateway API, and LoadBalancer Add Multiple Hops

An Internet request can traverse:

~~~text
Internet client
  → cloud LB / node external IP / ingress gateway
  → Ingress/Gateway controller proxy
  → Service checkout-svc:80
  → endpoint PodIP:8080
  → app handler / dependency
~~~

If clients get **503 from ingress** while **Service VIP:80 succeeds from an internal Pod**, inspect ingress backend registration, Host/path/TLS routing, backend namespace, controller health, or auth/policy. If Service VIP fails from the client Pod itself, investigate the Service/endpoint path before blaming the cloud LB.

**An Ingress object does not forward packets itself**: a controller/proxy implements it, so identify the implementation. **Gateway API** uses resources such as Gateway/HTTPRoute and attachment conditions; your workflow must check controller, listener, route matching, `ReferenceGrant` (if cross-namespace), and `backendRefs`, rather than blaming every 503 on EndpointSlices.

Never expose a public NodePort or modify LoadBalancer health checks arbitrarily; changes affect security and availability.

## 29. Collecting Packet Captures and Logs at the Exact Hop

When PodIP and Service VIP tests diverge, **packet evidence** shows where SYNs arrive, whether SYN-ACK/RST occurs, and where tuples change. Potential observation points:

~~~text
P1: source client Pod / network namespace
  |
P2: source node dataplane / CNI / Service translation
  |
P3: destination node dataplane (if cross-node)
  |
P4: destination Pod network namespace
  |
P5: process listener / application log
~~~

When shell/node access and capture approval exist, Linux `tcpdump` example:

~~~bash
sudo tcpdump -i any -nn -s 128 -c 250 \
  -w /secure/incident/client-to-checkout.pcap \
  'tcp and (host 10.96.12.34 or host 10.244.2.15) and port 80 or tcp and host 10.244.2.15 and port 8080'
~~~

This BPF expression is a **narrowly scoped example**; adjust IP:port pairs and parentheses to your real topology. With CNI/NAT, packets on the source side can carry destination **`ClusterIP:80`**, whereas at the destination Pod they carry **`PodIP:8080`**; filtering by only one tuple misses the other leg. **`-i any`** and host captures can also capture duplicate copies across interfaces; do not count duplicate frames as retransmissions.

In eBPF/overlay clusters, host captures may miss certain hooks; use **CNI-specific flow observability** or capture at appropriate Pod/node points. **If packet capture is unauthorized, stop at logs, EndpointSlices, and controller/dataplane metrics**; never spawn a privileged debug Pod or access nodes without permission.

### Reading PCAPs

| Sign | Bounded Interpretation |
| --- | --- |
| Client sends SYN to ClusterIP | Client attempted connection to Service VIP |
| DNAT to PodIP observed | Partial evidence of Service translation |
| SYN reaches PodIP, no SYN-ACK | Listener, policy, Pod path, or capture miss |
| RST from Pod | Active rejection at endpoint/stack; verify origin and port |
| Pod sends SYN-ACK, client never receives | Suspect return path, NAT/stateful policy, or capture fidelity |
| TCP established, HTTP 503 | Error in HTTP/proxy/app or backend health, no longer a TCP failure |

**Do not infer packet loss solely because a packet is missing in one PCAP.** Record capture location, interface, dropped packets, offload/encapsulation, and clock sync. Two captures can show different IPs/ports due to DNAT/SNAT or an L7 proxy terminating TCP.

## 30. Correlate Request IDs and Timestamps, Not Just HTTP Status

In an incident, correlate:

- **Client request ID/trace ID**, source Pod/namespace/node, and actual FQDN/IP.
- **Service ClusterIP/port**, EndpointSlices, and traffic policies at the request timestamp.
- **Selected backend** if app headers, logs, or proxy traces record it.
- **Pod conditions/probe Events** and terminating state within the same time window.
- **TCP SYN/SYN-ACK/RST**, HTTP status, gRPC status/trailers, TLS SNI/certificate.
- **Policy/drop counters**, CNI/node dataplane logs, and route evidence if forwarding is suspect.

An HTTP 503 can originate from the **backend application**, **Ingress/proxy when no upstream is ready**, or a **service mesh sidecar**. Inspect response headers, proxy logs, and request IDs to confirm **who emitted 503**. Never use status 503 alone as proof of "Pod Unready."

If **gRPC over HTTP/2** returns HTTP 200 yet **`grpc-status=14 (UNAVAILABLE)`** in trailers, the RPC still failed. If TCP SYN/RST happens before the TLS handshake, there is no reason yet to inspect app endpoints; if the TLS handshake succeeds yet SNI/Host mismatches, kube-proxy is not necessarily the cause.

## 31. Comparing Source Pods Across Nodes to Locate Position-Dependent Faults

Sample diagnostic matrix:

| Test Source | Source Node | Direct PodIP | Service VIP | Service DNS |
| --- | --- | --- | --- | --- |
| client-a | node-a | Pass | Pass | Pass |
| client-b | node-b | Pass | Fail | Fail |
| client-c | node-b | Pass | Fail | Fail |

If **Service DNS Fail** means **name failed to resolve**, test the resolver separately. However, if name-based `curl` fails **after DNS resolution** with the same TCP timeout as the VIP, DNS is not proven broken. Record **DNS answer**, **TCP outcome**, and **HTTP status** separately per cell.

This pattern points toward a **node-b-specific Service dataplane** issue, though `internalTrafficPolicy: Local`, backend affinity, source identity/NetworkPolicy, node health, or address family differences can also explain it. Compare Pod labels/policies, routes, selected backends, and agent metrics before blaming a component.

If **same-node direct PodIP passes while cross-node fails**, prioritize CNI/underlay/overlay/policy. If **no source can reach a specific Pod directly** while other Pods pass, prioritize that endpoint's Pod listener, Pod sandbox, or node.

## 32. Synchronization Timing and Endpoint Changes During Rollouts

Conclusions can be wrong if measurements span unaligned timestamps:

~~~text
10:00:00 New Pod Running, Ready=False
10:00:05 Old Pod terminating, EndpointSlice ready=False
10:00:07 Client request to Service fails
10:00:10 New Pod Ready=True, EndpointSlice updates
10:00:12 CNI/dataplane syncs backend
10:00:15 Retry curl succeeds
~~~

These timestamps are illustrative, not guaranteed Kubernetes timings. **Never use an EndpointSlice snapshot taken after recovery to deny that zero ready endpoints existed at the time of failure.** During rolling updates, lag can occur between Pod condition updates, EndpointSlice updates, and dataplane convergence.

To watch changes over time:

~~~bash
kubectl -n shop get pods -l app=checkout -w
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-svc -w
~~~

**`-w`** keeps watching; stop with Ctrl+C once enough data is captured. Two commands in separate sessions will not have strictly aligned display timestamps. For rapid transitions, rely on object timestamps, Events, and metrics, and avoid excessive API server watches.

## 33. Scenario A — Pod Running, Probe Returns 503 Because Dependency Is Unready

**Context:** Deployment `checkout` has 3 Pods Running, yet all three show `0/1 READY`. Clients hitting ingress get HTTP 503.

~~~text
describe pod:
  Ready: False
  Readiness probe failed: HTTP probe failed with statuscode: 503
app log:
  startup waiting for database connection pool
EndpointSlice checkout-svc:
  3 endpoints, conditions.ready=false
~~~

**Direct mechanism:** The app actively reports unready, so the Service has zero normal ready endpoints to serve requests. **Candidate root cause:** DB dependency unready; inspect DB logs/metrics, network to DB, auth, and app startup to verify. Do not label this a CNI Service forwarding failure without evidence.

**Safe action:** Resolve the dependency or align readiness with the contract; do not remove `readinessProbe` to route traffic into an unready Pod.

## 34. Scenario B — Readiness HTTP Probe Uses Wrong Path

**Context:** The app exposes `/health/ready` returning 200, yet the manifest `readinessProbe` checks `/ready` and receives 404. Kubelet logs `Readiness probe failed` while containers stay Running.

**Assessment:** The HTTP request to the Pod IP received a response, so there is no evidence of TCP loss on the probe leg. The direct mechanism is a **readiness path mismatch**, not kube-proxy dropping packets.

**Verification:** Check route logs, probe spec, `curl PodIP:port` against both paths, and Host header if the app uses virtual hosting. Fix the probe path only after confirming the contract; never change the Service port to mask a readiness error.

## 35. Scenario C — Container Ready Yet Pod Ready=False Due to Readiness Gate

**Context:** `kubectl get pods` shows `1/1 Running`, yet Pod condition **`Ready=False`**. Container `Ready=True`; custom gate **`example.invalid/ExternalAdmissionReady`** remains False.

**Candidate mechanism:** An external controller has not confirmed the Pod can serve, or gate management is failing. **Never conclude a Pod is Ready solely from `1/1`.**

**Measurements needed:** Pod spec `readinessGates`, custom condition/reason, controller owner/logs, and currently ready endpoints. Do not patch Pod status or delete the gate to force traffic before external prerequisites complete.

## 36. Scenario D — Pod Ready Yet Service Selector Is Wrong

**Context:** `checkout` Pod is `Ready=True` and direct `PodIP:8080` returns 200. Service `checkout-svc` has selector **`app=checkout-api`**, while all Pods carry **`app=checkout`**.

~~~text
kubectl get pod --show-labels:
  checkout-... app=checkout
kubectl get svc checkout-svc -o yaml:
  selector: app=checkout-api
kubectl get endpointslice -l kubernetes.io/service-name=checkout-svc:
  no checkout endpoints
~~~

**Direct mechanism:** Control-plane selection chose no backends, **not CNI failing to forward packets to the Pod**. Check the Deployment/Helm/GitOps owner and other Services sharing those labels before editing. For a selectorless Service with separately managed EndpointSlices, inspect its controller instead of assuming selector-based selection applies everywhere.

## 37. Scenario E — Pod Ready, EndpointSlice Has IP, Yet targetPort Is Wrong

**Context:** App listens on **`0.0.0.0:8080`**, probe `/ready` checks 8080, and Pod `Ready=True`. Service routes **port 80 → `targetPort` 9090**; EndpointSlice records backend port 9090.

~~~text
PodIP:8080 -> HTTP 200
PodIP:9090 -> connection refused
ServiceVIP:80 -> refused or error per dataplane
EndpointSlice: ready=true, port=9090
~~~

**Mechanism:** Service maps to the wrong backend port, not packet loss to the Pod IP. Check `targetPort` (name/number) and the app socket. **Do not use a passing health probe as proof that Service port mapping is correct**; the two configs can reference different ports.

## 38. Scenario F — App Binds Only Localhost Inside Pod

**Context:** Inside the `checkout` Pod, `curl 127.0.0.1:8080` returns HTTP 200, yet from another Pod to **`10.244.2.15:8080`** hits RST. An HTTP `readinessProbe` targeting Pod IP also fails.

**Strong candidate mechanism:** App listens only on **`127.0.0.1:8080`** inside the Pod network namespace, not on Pod IP. Check **`ss -lnt`** or logs before changing anything.

**Key distinction:** An `exec` probe calling localhost can succeed, which **does not guarantee** peer Pods can connect to Pod IP. In Pods with sidecar proxies, check actual proxy/app sockets and sidecar interception paths.

## 39. Scenario G — Pod Ready, Policy Blocks Clients from Another Namespace

**Context:** `checkout` Pod is `Ready=True` and EndpointSlice `ready=true`. A client in namespace **`shop`** labeled `role=frontend` reaches `PodIP:8080` fine; a client in namespace **`reports`** times out even though FQDN and Pod IP match.

**Comparison:**

~~~text
NetworkPolicy checkout-policy:
  ingress for role=frontend Pods in same namespace shop
Client reports:
  namespace=reports, role=frontend
Readiness probe:
  still passes and Pod Ready=True
~~~

**Candidate mechanism:** Policy restricts sources by namespace; matching `role` labels do not cross namespace boundaries automatically. Still check **`reports` egress NetworkPolicy**, non-Kubernetes policies, and CNI enforcement.

**Confirmation test:** Source labels/namespace, policy rules, flow drop logs/counters, and captures near endpoints. Adjust selectors/allow rules only for the **required source**; do not delete namespace-wide NetworkPolicies.

## 40. Scenario H — Same-Node Passes, Cross-Node CNI Fails

**Context:** `checkout` Pod on Node B is `Ready=True`. A client on Node B calls `PodIP:8080` cleanly; a client on Node A times out calling the same PodIP. Service VIP occasionally succeeds when it selects a backend on Node A.

**Hypotheses:** Inter-node underlay/overlay routing, tunnel encapsulation, host firewall, CNI agent, or cross-node NetworkPolicy. Confirm matching source labels and traffic policies, then inspect node routing/MTU, tunnel/VTEP logs, and captures on Node A and Node B.

**Do not jump to conclusions** about Pod readiness; kubelet on Node B can probe the local Pod successfully even when Node A cannot route to PodIPs on Node B. Consequently, readiness and cross-node connectivity **can diverge**.

## 41. Scenario I — PodIP Passes, Service VIP Fails Only on Node A

**Context:** Service `checkout-svc` has EndpointSlice `ready=true` and the right port. A client on Node A connects directly to **`10.244.2.15:8080`**, yet calling **`10.96.12.34:80`** times out. A client on Node B succeeds with both.

**Priority hypotheses:** Service dataplane/backend programming or flow state differs on Node A; could also be `internalTrafficPolicy: Local`, different backend selection, or source-specific rules.

**Must verify:** Service spec, Endpoints, policy, Node A `kube-proxy`/eBPF agent metrics, NAT/conntrack, the actual backend chosen by VIP, and packet path. **A Running `kube-proxy` Pod does not guarantee rules are right**; never restart `kube-proxy`/CNI cluster-wide as an experiment.

## 42. Scenario J — internalTrafficPolicy Local Leaves VIP Without Local Backend

**Context:** Service sets **`internalTrafficPolicy: Local`**, and the ready `checkout` Pod runs only on Node B. Clients on Node A fail calling `ClusterIP:80`, while direct PodIP to the Node B backend works and clients on Node B call the VIP cleanly.

**Mechanism by design:** Internal Service traffic requires an eligible local endpoint on Node A; without one, the Service may not forward. This differs from CNI L3 failing to route to Node B.

**Next steps:** Confirm whether `Local` is an architectural requirement or misconfiguration, inspect replica placement/DaemonSet topology, and weigh the impact of changing traffic policy. Do not flip `Local` → `Cluster` or force Pod scheduling without change approval.

## 43. Scenario K — Headless Service Has No ClusterIP

**Context:** A StatefulSet uses **`checkout-headless`** with **`clusterIP: None`**. An operator runs **`kubectl get svc`**, sees an empty ClusterIP, and thinks the Service is broken; DNS returns Pod IP addresses instead of a VIP.

**Explanation:** A headless Service intentionally creates no ClusterIP-style VIP; traffic goes straight to IPs returned by DNS/EndpointSlice. If DNS returns no addresses, inspect Pod readiness, `publishNotReadyAddresses`, EndpointSlice, and DNS logic.

**Do not fix** by creating an arbitrary ClusterIP Service for a StatefulSet that relies on per-Pod DNS/endpoint identity. A valid discovery mode is not a forwarding failure.

## 44. Scenario L — ClusterIP Works, Service Name Fails to Resolve

**Context:** From the same client Pod:

~~~text
curl http://10.96.12.34:80/ready    -> HTTP 200
getent hosts checkout-svc.shop.svc.cluster.local -> no result
curl http://checkout-svc.shop.svc.cluster.local:80/ready -> resolve error
~~~

**Candidate mechanism:** DNS naming, `dnsPolicy`/`resolv.conf`, CoreDNS/NodeLocal DNSCache, or DNS egress policy—not direct Service VIP forwarding. Inspect hostname/namespace/cluster domain, DNS query logs, UDP/TCP 53 reachability, and caches.

**Caution:** **DNS resolving successfully while name-based `curl` returns 404** is different: HTTP Host/virtual host or SNI can change routing; do not lump every discrepancy between IP URLs and FQDN URLs into a DNS failure.

## 45. Scenario M — Ingress Returns 503 While Internal Service Works

**Context:** From a client Pod in namespace `shop`, **`checkout-svc:80`** returns HTTP 200. Internet clients hitting Ingress **`checkout.example.test`** receive 503 from the proxy.

**Isolation:** Ingress/Gateway controller backend reference, namespace/port match, Host/path routing, TLS SNI, controller readiness cache, Service name, ingress auth/service mesh, and backend health. Read proxy access/error logs and backend request IDs.

**Do not blame Pod Unready** when Service EndpointSlices show ready endpoints and the internal Service path succeeds in the same timeframe, unless the proxy picked a different backend or endpoint state changed during the failure.

## 46. Scenario N — Rolling Update Creates a Ready-Endpoint Gap

**Context:** Deployment `checkout` terminates old Pods while new Pods are warming up. For a brief window, **all new Pods are Running yet `Ready=False`**; EndpointSlices hold zero ready endpoints. Ingress returns 503 and then recovers on its own.

**Direct mechanism:** Rollout/readiness coverage gap, not necessarily CNI packet loss. Inspect rollout strategy, readiness/startup probes, `minReadySeconds`, terminating Pods/draining, PDBs, and capacity; record a before-and-after timeline.

**Note:** **`terminating`/`serving`** states can let some dataplanes continue draining under specific policies. Do not assume from the state name alone that terminating endpoints are always used or always dropped.

## 47. Scenario O — TCP Through Service Works, TLS/gRPC Fails

**Context:** TCP SYN/SYN-ACK completes via `ClusterIP:443` to the backend Pod, yet HTTPS fails with certificate mismatch or gRPC returns **`grpc-status=14 UNAVAILABLE`**.

**Distinction:**

- **TLS mismatch:** inspect SNI, URL hostname, certificate SAN/CA, and TLS termination at ingress/sidecar/backend.
- **HTTP 404/421:** inspect Host/`:authority` and virtual host/routing rather than immediately blaming IP packets.
- **gRPC UNAVAILABLE:** inspect HTTP/2 backend, deadlines, trailers, service/method paths, and upstream logs.
- **HTTP 200** does not mean a gRPC RPC succeeded if `grpc-status` in trailers reports an error.

**Mechanism:** Transport succeeded while application protocol failed. Modifying kube-proxy or NetworkPolicy without L3/L4 failure evidence usually will not fix TLS/gRPC errors.

## 48. Scenario P — Dual-Stack: IPv4 Succeeds, IPv6 Fails

**Context:** Service has `ipFamilies` containing IPv4 and IPv6; client Pod uses AAAA/IPv6 VIP yet the app or CNI lacks a working IPv6 backend path, while the IPv4 VIP succeeds.

**Cross-check:** Service `ipFamilyPolicy`/`ipFamilies`/`clusterIPs`, EndpointSlice **`addressType`**, source Pod IPv6 route, destination Pod IPv6 listener, CNI/NetworkPolicy IPv6, NDP, and PMTU/ICMPv6. An **IPv4** test does not prove an **IPv6** Service works.

If IPv6 DNS returns a valid answer yet TCP has no route, inspect the IPv6 path rather than editing the HTTP probe. If IPv6 TCP succeeds yet TLS fails, check SNI/cert. **Do not disable IPv6 or strip AAAA records** just to hide symptoms for one client group; doing so can violate dual-stack requirements.

## 49. Misconceptions That Lead to Fixing the Wrong Layer

| Hasty Assumption | Accurate Understanding |
| --- | --- |
| "Pod Running means it's ready for traffic." | Read **`containerReady`, Pod `Ready`, `readinessGates`**, and probes |
| "`READY 1/1` always means Pod `Ready=True`." | Readiness gates can keep Pod `Ready=False` |
| "Pod Unready proves CNI is broken." | App/dependency/probe config can also fail; CNI is one candidate to measure |
| "Readiness failure always restarts the container." | Readiness differs from liveness; liveness/startup can trigger restarts |
| "Probe passing means clients calling the Service will succeed." | Kubelet probes go node→Pod, not every client/Service path |
| "Replica count=3 means the Service has three ready endpoints." | Service selector, readiness, and EndpointSlice determine that |
| "Pod `Ready=True` means the Service selected the Pod." | Selector/labels or selectorless config still matter |
| "An address in EndpointSlice is a ready endpoint." | Read `conditions.ready/serving/terminating` and policy |
| "One EndpointSlice holds all backends." | A Service can have multiple slices |
| "`targetPort` and Service port are always equal." | Port 80 can map to Pod port 8080 |
| "`containerPort: 8080` proves the app is listening." | `containerPort` is metadata only; check the actual socket |
| "PodIP passing means VIP definitely passes." | Service selection/dataplane is a separate path |
| "VIP passing means DNS works." | DNS queries are separate; test FQDN/answer explicitly |
| "FQDN HTTP 404 means DNS is broken." | HTTP Host/SNI/route can change responses after DNS |
| "NetworkPolicy is an ordered allow/deny firewall." | Standard K8s NetworkPolicy uses additive allow once a direction is isolated |
| "No NetworkPolicy means no security rules." | Cloud SGs, mesh, host firewall, and CNI-specific policies can still apply |
| "Readiness probes and client Pods hit the same NetworkPolicy." | Source/host path and CNI behavior can differ |
| "`kube-proxy` Pod Running proves VIPs work." | Dataplane rules/maps and convergence require verification |
| "No `kube-proxy` DaemonSet means Services are broken." | Cluster may use an eBPF/kube-proxy replacement |
| "Service VIP is an IP bound by a process on each node." | Normally virtual translation/forwarding inside the dataplane |
| "Missing ClusterIP on a headless Service is a bug." | Headless Services intentionally return Pod endpoints via DNS |
| "Local traffic policy failing on a node without backends is a CNI bug." | Can be expected policy when no local ready endpoint exists |
| "Ingress returning 503 means the Service lost endpoints." | Ingress routing, controller, `backendRefs`, and app can also emit 503 |
| "TCP established means TLS/HTTP/gRPC all work." | Each layer has its own handshake/status |
| "HTTP 200 means gRPC succeeded." | Inspect `grpc-status`/trailers |
| "One `curl` from a debug Pod replaces the real client." | Differs in labels, namespace, node, policy, proxy, and routing |
| "Direct PodIP test by IP is always equivalent to HTTPS FQDN." | SNI/Host/certificate differ when changing hostname |
| "Deleting NetworkPolicy will prove the cause." | Overly broad change, high risk, and destroys evidence |
| "Restarting `kube-proxy`/CNI is a harmless test." | Can disrupt traffic across many Pods/nodes |
| "Current EndpointSlice proves state 10 minutes ago." | Correlate timestamps, probe Events, and rollout timeline |

## 50. Decision Process from Symptom to Cause

~~~mermaid
flowchart TD
    A["Service failure: 503 / timeout / refused"] --> B["Identify source, dest, transport, and timestamp"]
    B --> C["Read Pod phase, Ready/ContainersReady, probes"]
    C --> D{"Is Pod Unready?"}
    D -->|Yes| E["Probe Events, readiness gates, app/dependency, node→Pod path"]
    D -->|No| F["Service selector, labels, targetPort, EndpointSlice"]
    E --> G["Read EndpointSlice ready/serving/terminating"]
    F --> G
    G --> H{"Eligible backends per policy?"}
    H -->|No| I["Control plane / readiness / rollout / selector"]
    H -->|Yes| J["Test local app, PodIP, ServiceVIP, ServiceDNS"]
    J --> K{"Direct PodIP fails?"}
    K -->|Yes| L["Pod listener, CNI, policy, route, node topology"]
    K -->|No| M{"Service VIP fails?"}
    M -->|Yes| N["Service dataplane/ports/traffic policy/backend selection"]
    M -->|No| O{"Service DNS or L7 fails?"}
    O -->|Yes| P["DNS/Host/SNI/proxy/TLS/HTTP/gRPC"]
    O -->|No| Q["Compare cohort, rollout timeline, intermittent failures"]
    I --> R["Correlate logs/packets/flows and falsifying tests"]
    L --> R
    N --> R
    P --> R
    Q --> R
    R --> S["Approved mitigation, rollback, verify with real client"]
~~~

### 16-Step Operational Checklist

1. **Define the failure:** source Pod/namespace/node, destination FQDN/VIP:port, TCP/UDP, status/error, request ID, and timestamp.
2. **Bound the scope:** one Pod, one node, one namespace, one Service, or multiple AZs/cluster-wide?
3. **Read Deployment/Pod:** phase, restarts, Conditions, readiness gates, probe config, and Events.
4. **Classify probe failure:** app HTTP 503/404, refused, timeout, exec failure, or CNI sandbox setup.
5. **Read Service spec:** namespace/name, selector, type, `clusterIP(s)`, ports, `targetPort`, traffic policies.
6. **Read all EndpointSlices:** addresses, `addressType`, ports, `targetRef`, `nodeName`, `ready`/`serving`/`terminating`.
7. **Check exceptions:** headless, `publishNotReadyAddresses`, terminating/drain, `internalTrafficPolicy: Local`.
8. **Test app locally inside Pod:** localhost/Pod IP, process listener, app health, and backend dependencies.
9. **Test direct Pod IP from real source:** check CNI/NetworkPolicy/routing and Pod listener.
10. **Test Service VIP from same source:** isolate Service mapping/dataplane; verify selected backend.
11. **Test FQDN from same source:** record DNS answer, address family, search domain, TCP status, and HTTP Host.
12. **Compare nodes/labels:** source Pods on different nodes, local/remote backends, different namespaces/policies.
13. **Collect network evidence when needed:** CNI agent/flow logs, `kube-proxy`/eBPF state, NAT/conntrack, and SYN/ACK captures.
14. **Verify L7:** Ingress/Gateway routes, mesh, TLS SNI/cert, HTTP/gRPC status, and request traces.
15. **Build the timeline:** rollout/Pod terminating, EndpointSlice update, dataplane convergence, source retries.
16. **Conclude and verify:** direct mechanism, root cause if evidenced, approval, rollback, retest from exact client/SLO.

**Do not jump from Step 1 to Step 13** just because a request timed out: many incidents are fully explained by readiness, selector, or `targetPort`. Conversely, when the Service has ready endpoints yet TCP fails, verify the dataplane rather than tweaking probes.

## 51. Investigation Report Template Separating Readiness and Forwarding

~~~text
Incident ID, UTC date/time, timezone, owner:
Symptom: HTTP status/TCP errno/gRPC status/timeout, request ID:
Client/source Pod, namespace, PodIP, node, labels, network policy:
Destination FQDN, A/AAAA, Service ClusterIP(s), port/protocol:
Deployment/Pod names, PodIPs, nodeNames, replica counts:
Pod phase, ContainersReady, Pod Ready, readinessGates:
Readiness/liveness/startup probe definitions and failures:
Pod Events, prior/current app logs and timestamps:
Service selector, Pod labels, type, port/targetPort:
Service traffic policy, publishNotReadyAddresses:
All EndpointSlices: addressType, addresses, ports:
Endpoint conditions ready/serving/terminating, targetRef:
Rollout/termination state and EndpointSlice timeline:
Test A in-Pod localhost/PodIP and app listener:
Test B source→PodIP:port, DNS N/A, TCP/TLS/HTTP:
Test C source→ClusterIP:servicePort, backend selected:
Test D source→Service FQDN:port, DNS answer, SNI/Host:
Same-node/cross-node, same/different namespace tests:
NetworkPolicy ingress/egress, CNI flow drops and logs:
Service dataplane mode, node-specific rules/maps/counters:
Route/CNI/overlay/MTU, source/destination before/after NAT:
Packet capture P1/P2/P3/P4: filter, drops, clock quality:
Ingress/Gateway/mesh logs, Host/path/backendRef, status:
TLS/gRPC/request trace and application dependencies:
Recent changes: image/probe/selector/targetPort/policy/CNI:
Hypotheses and falsifying tests:
Proven direct mechanism:
Root cause if verified, remaining uncertainties:
Change owner, approval, rollback, and blast radius:
Post-fix verification from exact source, error rate, latency, and SLO:
~~~

### Example Conclusion When Evidence Is Insufficient

> "Service `checkout-svc` returns timeouts from a client Pod on Node A. `checkout` Pods are `Ready=True` and EndpointSlices contain ready endpoints, but no direct PodIP test has been run and it is unknown which NetworkPolicies select the client. There is insufficient evidence to blame `kube-proxy`; next steps are testing PodIP/VIP from the same client and checking traffic policies and node dataplane."

### Example Conclusion When Readiness Mechanism Is Clear

> "Between 10:02–10:07, all three `checkout` Pods were Running yet `Ready=False`. Kubelet logged HTTP readiness probe `/ready` returning 503, and app logs in the same window reported inability to reach the dependency. EndpointSlices held zero ready endpoints under standard Service policy. The direct mechanism leaving the Service with no eligible backends is readiness failure; whether the dependency failed due to network or application remains unconfirmed until DB connectivity and logs are inspected."

### Example Conclusion With Forwarding Evidence

> "Between 10:02–10:07, EndpointSlice had `PodIP:8080` `ready=true`, and local app plus direct PodIP from client A returned 200, yet `ClusterIP:80` from A timed out. Service `port`/`targetPort` and traffic policy were verified. Capture on Node A showed SYN to VIP without corresponding forwarding to the ready backend during the error window; client B on Node B still reached the Service fine. The suspect mechanism is isolated to the Node A Service dataplane, though the specific `kube-proxy`/eBPF/conntrack root cause requires agent logs/counters."

## 52. Remediation and Safe Acceptance Criteria

| Verified Mechanism | Design-Aligned Fix | Risk of Wrong Fix |
| --- | --- | --- |
| Wrong readiness path/port | Align probe with app contract, consider startup timing | Routing traffic to genuinely unready Pods |
| App waiting on dependency | Fix dependency/connectivity/capacity, match readiness to true capability | Disabling probes hides outages |
| Readiness gate not met | Inspect controller/condition owner and lifecycle | Forcing Ready breaks safety invariants |
| Selector/labels mismatch | Align Service selector and Deployment labels via owner | Changing labels can impact other Services/Policies |
| Wrong Service `targetPort` | Fix Service backend mapping to match actual listener | Breaks all clients calling the Service |
| App binds loopback only | Adjust listener interface with controls | Widens Pod access surface |
| NetworkPolicy blocks right source | Update allow rule scoped to namespace/pod/port | Lateral exposure if widened too far |
| Cross-node CNI path fails | Fix route/tunnel/firewall/MTU per evidence | Affects many Pods/nodes |
| Node Service dataplane stale | Remediate agent/config/state per vendor runbook | Mass agent restarts drop traffic |
| Local traffic policy has no backend | Adjust placement/replicas or policy per design | Changes locality/source semantics |
| Ingress route error | Fix Host/path/`backendRef`/cert per request logs | Disrupts public endpoints |
| DNS resolution error | Fix `dnsPolicy`, resolver/CoreDNS/NetworkPolicy scope | Cluster DNS changes have wide blast radius |
| IPv4/IPv6 mismatch | Align IP families, routes, listeners, and policies | Can break other dual-stack clients |

**Avoid evidence-destroying actions:** `kubectl delete Pod/EndpointSlice/NetworkPolicy`, scaling Deployments to 0, patching Pod status, `rollout restart`, restarting CNI/`kube-proxy`/CoreDNS, or flushing conntrack/iptables as a first diagnostic step. Those actions **alter cluster state and can disrupt production**; use them only after building sufficient evidence, securing owner approval, and preparing a rollback.

If an image lacks `curl`/`ss`, rely on logs or organization-approved diagnostic tooling. **`kubectl debug`/ephemeral containers and launching debug Pods mutate cluster state/permissions** rather than being read-only; confirm RBAC, policy, image trust, and minimal collection first.

### Acceptance Criteria

1. Pod `Ready`/`ContainersReady` matches the **probe/gate contract**, not just "turning green."
2. Service selector and EndpointSlices show **correct backends, ports, and conditions**, including during rolling updates/termination.
3. Both **direct PodIP** and **Service VIP** serve from the **previously failing source** as designed; verify across nodes and labels.
4. Service DNS returns **addresses of the right family**, and clients connect successfully via the real name.
5. Ingress/Gateway/proxies (if present) return valid HTTP/gRPC statuses with valid TLS SNI/certificates.
6. Error rate, latency, and end-to-end SLO improve over a comparable observation window.
7. NetworkPolicy and exposure posture still satisfy security policy without over-granting access.
8. After rollout/redeploy, backend selection, readiness, and dataplane remain stable with owner monitoring and rollback ready.

## 53. Self-Practice Questions and Suggested Answers

### Exercise 1 — Is Running Enough for a Service to Select a Pod?

A Pod is in phase `Running` yet the `READY` column shows `0/1`; clients get errors through the Service. Can you conclude CNI is dropping packets?

**Hint:** Not yet. Check Pod conditions/readiness probe, Service selector, and EndpointSlice conditions. An unready Pod can be excluded from backend selection before packet forwarding is even involved.

### Exercise 2 — Readiness vs. Liveness

A Pod is `Running`, `readinessProbe` returns 503 repeatedly, and `restartCount` does not rise. Is this abnormal?

**Hint:** No. Readiness failure marks the Pod unready per probe semantics yet **does not restart the container**; liveness/startup probes trigger restarts when thresholds are exceeded.

### Exercise 3 — 1/1 Yet Pod Ready=False

`kubectl get pods` displays `1/1 Running`, yet `.status.conditions` shows `Ready=False`. What should you read?

**Hint:** **`readinessGates`** and custom Pod conditions, `ContainersReady`, deletion state, and Events. The `READY` column counts ready containers and does not replace the Pod `Ready` condition.

### Exercise 4 — Probe HTTP 503

Kubelet reports readiness `/ready` HTTP 503, while app logs say "warming cache." Can you call this a Service forwarding bug?

**Hint:** Not yet. The probe reached the Pod and received an HTTP response. The direct mechanism is the app reporting unready per contract; cache/warm-up root cause requires app/dependency telemetry.

### Exercise 5 — Does a Probe Timeout Prove the App Is Deadlocked?

Kubelet HTTP probe times out while some requests from other Pods still succeed. Can you state the app is deadlocked?

**Hint:** No. Check the node→Pod IP path, CNI, host firewall, latency, app load, kubelet Events, and packet captures. Probes use a different source/path than peer clients.

### Exercise 6 — Selector Mismatch

Service selector is `app=checkout-api`, while `Ready=True` Pods carry `app=checkout`. EndpointSlice lacks `checkout` backends. Which failure layer?

**Hint:** **Service/control-plane selection**; align selector and labels per design. Do not touch `kube-proxy` when the Service has not selected endpoints.

### Exercise 7 — Service Port and targetPort

Client calls Service port 80, Service `targetPort` is 9090, app listens on 8080. `PodIP:8080` works while `Service VIP:80` is refused. Reasonable mechanism?

**Hint:** **Wrong `targetPort`** or no listener on the backend port. Check EndpointSlice port and app socket; Service port does not have to equal container port.

### Exercise 8 — Named targetPort

Service `targetPort=http`; Pod has named port `http:8080`. Is that enough proof a process is listening on 8080?

**Hint:** No. Named container ports only support mapping; verify with socket/process logs or a TCP test to `PodIP:8080`.

### Exercise 9 — EndpointSlice Has Address Yet ready=false

EndpointSlice lists `PodIP:8080` with `conditions.ready=false`. Should it be treated as a healthy backend for all requests?

**Hint:** No. Read Pod `Ready`, `terminating`, `serving`, `publishNotReadyAddresses`, and Service policy. Having an address does not mean ready for normal traffic.

### Exercise 10 — Terminating and Serving

Pod is `Terminating`, EndpointSlice `ready=false`, `serving=true`. Can you assert it will never receive traffic again?

**Hint:** Not yet. Some traffic policies and dataplanes implement draining/local terminating-endpoint logic. Inspect the implementation, endpoint conditions, and rollout timing.

### Exercise 11 — A Passes While B Fails

`checkout` Pod `curl localhost:8080` succeeds, while another Pod calling `checkout PodIP:8080` is refused. Which two hypotheses come first?

**Hint:** App **binds only `127.0.0.1`** or an **active reject/policy** exists on the remote path. Inspect socket bind and SYN/RST.

### Exercise 12 — B Passes While C Fails

From the same client, direct `PodIP:8080` gets HTTP 200 while `ClusterIP:80` times out. What should you inspect before restarting CNI?

**Hint:** Service selector, EndpointSlices, Service `targetPort`/traffic policy, the actual backend chosen by the VIP, and the node Service dataplane. Direct Pod IP does not test VIP translation.

### Exercise 13 — C Passes While D Fails

Client Pod gets 200 from literal `ClusterIP:80`, yet FQDN `checkout-svc.shop.svc.cluster.local` fails to resolve. Is the Pod unready?

**Hint:** No. The VIP already served; prioritize **DNS/search domains/`dnsPolicy`/CoreDNS/NodeLocal DNSCache**, checking actual queries and reachability to the resolver.

### Exercise 14 — NetworkPolicy Ingress/Egress

Source Pod is egress-isolated and destination Pod is ingress-isolated. Is allowing ingress on the destination enough to guarantee the flow?

**Hint:** No. When both directions are isolated, **source egress and destination ingress** must both have a matching allow rule; standard Kubernetes policy takes the union of allow rules.

### Exercise 15 — Same Label, Different Namespace

A policy in namespace `shop` has `from podSelector role=frontend` (no `namespaceSelector`). Is a `role=frontend` Pod in namespace `reports` automatically allowed?

**Hint:** No. A bare `podSelector` inside a peer in namespace `shop` normally matches Pods only in that same namespace; cross-namespace access requires an explicit `namespaceSelector`.

### Exercise 16 — Same-Node/Cross-Node

A client on Node B reaches the backend PodIP on Node B; a client with identical labels on Node A fails. Suggested measurement direction?

**Hint:** Cross-node CNI routing, overlay/VTEP, underlay firewall/MTU, source routing, and two-node flow logs. Readiness on Node B does not guarantee Node A can route there.

### Exercise 17 — eBPF Service Without kube-proxy

A cluster has no `kube-proxy` DaemonSet, yet ClusterIP Services work. Is this a contradiction?

**Hint:** No. The cluster may run an **eBPF/kube-proxy replacement** or managed dataplane. Identify the actual implementation before inspecting iptables/IPVS or claiming a component is missing.

### Exercise 18 — Local Traffic Policy

Service has `internalTrafficPolicy: Local`, client on Node A has no local ready endpoint, and the backend Pod sits on Node B. Direct PodIP to Node B works, yet VIP fails. Why?

**Hint:** Service policy intentionally restricts forwarding to local endpoints. This is not necessarily CNI loss; inspect placement and intended policy.

### Exercise 19 — Headless Service

Service `clusterIP: None`, DNS returns two Pod IPs. Did the control plane forget to allocate a VIP?

**Hint:** No. A **Headless Service** uses no regular ClusterIP VIP; clients use DNS-returned endpoints per configured semantics.

### Exercise 20 — Ingress 503

In-Pod client calls Service VIP for HTTP 200, while Internet clients via Ingress get HTTP 503. Which components do you check?

**Hint:** Ingress/Gateway controller, backend Service reference/port, HTTP Host/path, TLS SNI, proxy upstream/logs, and auth/mesh; do not assume `kube-proxy` or Pod readiness is the cause.

### Exercise 21 — HTTP/2 and gRPC

TCP connects cleanly to the Service, HTTP/2 returns status 200, yet gRPC trailers show `grpc-status=14`. Did the RPC succeed?

**Hint:** No. `grpc-status=14` is `UNAVAILABLE`; check method/deadline/backend logs and gRPC-level behavior rather than equating with TCP success.

### Exercise 22 — Reading Data in Time Order

After a 10:10 rollout all Pods are Ready, yet evidence shows ingress 503 at 10:07. Can you use the 10:10 snapshot to claim endpoints were always ready at 10:07?

**Hint:** No. You need the Pod/EndpointSlice readiness timeline, `terminating`/`serving` states, rollout Events, and dataplane convergence during the exact failure window.

### Exercise 23 — Dual-Stack

IPv4 ClusterIP succeeds yet IPv6 VIP times out, while IPv6 EndpointSlice has addresses. Is there enough basis to edit the HTTP readiness probe?

**Hint:** Not yet. Check IPv6 source/destination routing, CNI/NetworkPolicy family rules, Pod IPv6 listener, NDP/ICMPv6 PMTU, and IPv6 Service dataplane.

### Exercise 24 — Writing a Responsible Conclusion

You have: `checkout` Pods `Ready=True`, EndpointSlice `ready=true` on the right port, direct PodIP from Node A client returns 200, ClusterIP from Node A times out, VIP from Node B returns 200; no Node A packet capture or agent logs yet. Write the conclusion.

**Hint:** "Service has eligible backends; direct PodIP works, whereas VIP failures are concentrated on Node A clients. Suspect node-specific Service dataplane, traffic policy, backend selection, or source policy. Not yet proven `kube-proxy`/eBPF is broken; next step is tracing the flow from Node A through VIP to backend and reading agent logs/counters before intervening."

## 54. Remember

**Pod Running does not mean Ready; Ready does not mean the Service path works.** Start with **Pod conditions, readiness/liveness/startup probes, and readiness gates**, then inspect **Service selector, `targetPort`, and all EndpointSlices** including **`ready`/`serving`/`terminating`**. When no eligible endpoints exist, prioritize explaining **readiness/control plane**; when endpoints are ready yet clients still time out, isolate **local app → PodIP → ClusterIP → Service DNS** from the same source to locate the exact boundary.

**Readiness probes can fail either because the app is not ready or because the node→Pod network path has an issue.** Read Events, logs, and actual packets before blaming the app or CNI. NetworkPolicy, cross-node CNI, `kube-proxy`/eBPF, `trafficPolicy: Local`, headless DNS, ingress, TLS/HTTP/gRPC, and IPv4/IPv6 all have distinct semantics. Never restart Pods, delete NetworkPolicies, force Ready, flush conntrack, or edit routes by guesswork. A strong conclusion states **what was observed, the direct mechanism, falsifying tests, and what evidence is still missing**, followed by acceptance testing using **requests from the exact affected client** under designed policy and SLOs.
