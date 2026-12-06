# Selectorless Services and Managing Non-Pod Endpoints

A Java application inside Kubernetes needs to call a **legacy payment service** still running on data center virtual machines. Operations wants the application to use a stable name, such as **legacy-payment.integration.svc**, instead of hardcoding VM addresses across multiple Deployments. The external service has no Pods and is not managed by a Kubernetes Deployment. You can use a **selectorless Service** paired with **EndpointSlices managed manually or by a dedicated controller** to bridge the internal Service name to the actual backend addresses.

This is a valid pattern, yet it carries an important operational responsibility: **Kubernetes does not automatically discover, update addresses for, or health-check external backends simply because a Service exists**. If a backend changes IP, stops serving, or loses network reachability, whoever manages the EndpointSlice must detect and update it accurately. If an endpoint is misconfigured, the Service can still resolve in DNS while requests time out.

This lesson belongs to the **Services and DNS** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects Services, Pods, Deployments, networking, and DNS to external cluster integrations, RBAC, observability, safe operations, and **desired state** management.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why Kubernetes automatically manages endpoints for a **selector-based Service** while leaving a **selectorless Service** unmanaged.
- Design a **type: ClusterIP** Service omitting **spec.selector**, alongside an **EndpointSlice** pointing to the real backend IP and port.
- Distinguish **Service port**, **targetPort**, **EndpointSlice port**, **Pod port**, and Service dataplane routing responsibilities.
- Explain the roles of the two labels **kubernetes.io/service-name** and **endpointslice.kubernetes.io/managed-by** on EndpointSlices.
- Understand why **ClusterIP and internal DNS** still work even when endpoints are VMs or appliances outside Kubernetes, provided networking permits.
- Contrast this pattern with **ExternalName**, headless Services, selector-based Services, and NodePort/LoadBalancer.
- Validate EndpointSlice address rules: matching IP family, never using loopback/link-local addresses or another Service's ClusterIP as a backend.
- Understand that **conditions.ready** is maintained by whoever manages the EndpointSlice—kubelet does not probe external VMs.
- Design health checks, adding/removing endpoints, IP rotation, failover, and rollback without leaving stale endpoints.
- Practice with a simulated Pod backend to observe selectorless forwarding, then apply the pattern to non-Pod backends on authorized networks.
- Diagnose working DNS with failing connections, wrong ports, missing routes/firewalls, stale endpoints, wrong labels, or EndpointSlice controller conflicts.
- Restrict RBAC permissions, control egress/TLS, and prevent EndpointSlices from becoming an unauthorized internal pivot path.

## 2. How Does a Standard Selector-Based Service Work?

When a Deployment creates Pods, those Pods receive labels. A **selector-based Service** looks like:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: app
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: orders-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

When the Pod template carries the label **app.kubernetes.io/name: orders-api**, the corresponding controller creates and updates **EndpointSlices** reflecting selected Pods and backend ports. As Pods appear, are deleted, or change readiness, endpoint data reconciles under Kubernetes rules.

~~~mermaid
flowchart TD
    D["Deployment creates Pods"] --> P["Pod labels + readiness + Pod IP"]
    P --> S["Selector-based Service"]
    S --> C["EndpointSlice controller picks matching Pods"]
    C --> ES["Automatically managed EndpointSlice"]
    ES --> DP["Service dataplane"]
    DNS["Service DNS -> ClusterIP"] --> DP
    DP --> P
~~~

Key points:

- Service **spec.selector** is a **Pod label selector**, not a Node label selector.
- The controller uses Pod and Service metadata to maintain EndpointSlices per appropriate conditions.
- **Ready Pod** signals that a backend can serve; a Running Pod is not automatically Ready.
- Service DNS usually points to **ClusterIP** for ClusterIP Services, and the dataplane forwards traffic to endpoints.
- If zero Pods match the selector, the Service can still exist with zero Ready backends to serve traffic.

For backends on VMs or appliances outside Kubernetes, **there are no Pods for a selector to match**. That is why a different pattern is needed.

## 3. What Is a Selectorless Service?

A selectorless Service is still a normal **Service API object** with a ClusterIP, ports, and DNS, except **it does not ask the controller to list Pods by selector to build EndpointSlices**.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: legacy-payment
  namespace: integration
spec:
  type: ClusterIP
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
~~~

Defining feature: **there is no `spec.selector` field** in this manifest.

Kubernetes allocates a **ClusterIP** and DNS name for **legacy-payment.integration.svc**. However, without a separately managed EndpointSlice, clients have no backend to handle requests. To make the Service bridge to VMs, you must create one or more matching EndpointSlices.

~~~mermaid
flowchart LR
    A["Java app Pod"] --> B["legacy-payment.integration.svc:80"]
    B --> CIP["Service ClusterIP"]
    CIP --> DP["Service proxy / dataplane"]
    ES["Manual EndpointSlice: 10.50.20.10:8080"] --> DP
    DP --> VM["VM legacy-payment 10.50.20.10:8080"]
~~~

**10.50.20.10** in the diagram is a private address illustrating architecture; it is not a verified IP in your environment. Always use real backend IPs supplied by your network team during deployment.

### 3.1. No Selector Does Not Mean "Match All Pods"

A **selectorless** Service does not tell Kubernetes to select every Pod in the namespace. On the contrary, the controller **does not look up any Pod backends by label** for that Service.

| Service Pattern | Who Determines the Backend Set? | Do EndpointSlices Auto-Track Pod Readiness? |
| --- | --- | --- |
| **With selector** | Controller from Pod labels | Normally yes, per controller/EndpointSlice semantics |
| **Selectorless** | Operator or custom controller creating EndpointSlices | **No**; the manager must update them |
| **ExternalName** | DNS CNAME alias; does not use EndpointSlices to proxy like ClusterIP | No |
| **Selector-based Headless** | DNS/EndpointSlices from matched Pods | Has headless discovery semantics |
| **Selectorless Headless** | EndpointSlices managed by user/custom controller | Does not auto-discover external backends |

Never think of a selectorless Service as a way to "expose every Pod in the namespace." The very absence of a selector signals **independent endpoint management**.

### 3.2. Valid Use Cases

- Phased migration from VMs/bare metal to Kubernetes: in-cluster apps call legacy systems through a stable Service name.
- Connecting to an internal off-cluster system reachable over VPC, VPN, peering, or private network.
- Keeping a single Service name backed by VMs initially, then migrating to a Pod-backed implementation under an approved cutover plan.
- Defining an explicit backend set that cannot or should not be selected by Pod labels.

**Not suitable** when you merely want a DNS alias to an independently managed hostname without Service proxying; in that case **ExternalName** or client/proxy configuration may fit better, subject to TLS, SNI, and security needs.

## 4. How Manual EndpointSlices Connect a Service to Backends

**EndpointSlice** is an API resource in **discovery.k8s.io/v1**. When managing one manually for a selectorless Service, you declare the backend IPs and port used by the dataplane.

~~~yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: legacy-payment-backends-1
  namespace: integration
  labels:
    kubernetes.io/service-name: legacy-payment
    endpointslice.kubernetes.io/managed-by: platform-integration-controller
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses:
      - "10.50.20.10"
    conditions:
      ready: true
  - addresses:
      - "10.50.20.11"
    conditions:
      ready: true
~~~

Field breakdown:

| Field | Function |
| --- | --- |
| **metadata.namespace** | EndpointSlice lives in the same namespace as its Service |
| **metadata.labels["kubernetes.io/service-name"]** | Links the EndpointSlice to the Service by name |
| **metadata.labels["endpointslice.kubernetes.io/managed-by"]** | Identifies who manages this slice; use your own value without impersonating Kubernetes controllers |
| **addressType: IPv4** | Endpoints hold IPv4 addresses; use `IPv6` with matching addresses and family |
| **ports[].name** | Matches the Service port name to route, e.g., **http** |
| **ports[].protocol** | Backend endpoint protocol, here TCP |
| **ports[].port** | **Actual port on the backend**, here 8080 |
| **endpoints[].addresses** | List of endpoint addresses matching `addressType` |
| **endpoints[].conditions.ready** | Readiness asserted by the operator/controller; **no automatic health check runs against VMs** |

### 4.1. Two Required Labels to Understand

To link EndpointSlices to a Service, set accurately:

~~~yaml
metadata:
  labels:
    kubernetes.io/service-name: legacy-payment
    endpointslice.kubernetes.io/managed-by: platform-integration-controller
~~~

- **kubernetes.io/service-name** must match the **Service's `metadata.name`**.
- **endpointslice.kubernetes.io/managed-by** should identify your team or custom external-endpoint controller. Never impersonate the built-in Kubernetes EndpointSlice controller's `managed-by` value.
- EndpointSlice and Service must be in the **same namespace**.
- The EndpointSlice's `metadata.name` can differ from the Service name; the link is via the `service-name` label, not identical object names.

Misspelling **service-name** or putting the EndpointSlice in another namespace prevents the Service from seeing the endpoints.

### 4.2. Service Port vs. EndpointSlice Port

Example:

~~~yaml
# Service
spec:
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

~~~yaml
# EndpointSlice
ports:
  - name: http
    protocol: TCP
    port: 8080
~~~

When clients call **legacy-payment.integration.svc:80**, the dataplane forwards to **10.50.20.10:8080** or another matching backend.

**Distinguish the source of truth:** for selector-based Services, the controller derives endpoint ports from **targetPort** and Pod definitions. For **selectorless Services**, **`EndpointSlice.ports[].port`** directly specifies the backend port; no Pod controller inspects or corrects mismatches automatically.

Keep **Service port name/protocol** consistent with EndpointSlice ports to avoid mismatches. For multiple ports such as **http**, **grpc**, or **metrics**, manage each port and protocol explicitly without assuming one port fits all backends.

### 4.3. Never Use Another Service's ClusterIP as an Endpoint

A manual EndpointSlice must point to **real, routable backend addresses**, not virtual IPs of other Kubernetes Services. Never use:

- **Loopback** addresses like `127.0.0.1` or `::1` as cluster-wide backends.
- **Link-local** ranges like `169.254.0.0/16` or IPv6 link-local.
- **Another Kubernetes Service's ClusterIP** to nest virtual Services inside virtual Services.
- Unverified addresses not confirmed as real backends.

kube-proxy and Service dataplanes do not support arbitrary virtual IPs as backend destinations. In particular, **another Service's ClusterIP is not a valid manual backend endpoint**.

To call Service B inside the cluster, call **Service B's DNS/ClusterIP** directly or configure a proper proxy rather than pointing an EndpointSlice at Service B's ClusterIP.

### 4.4. IPv4, IPv6, and FQDN

**addressType** must match the address family:

~~~yaml
addressType: IPv4
endpoints:
  - addresses: ["10.50.20.10"]
~~~

IPv6 requires valid IPv6 addresses and compatible Service/IP family/dataplane setup. Dual-stack setups use separate EndpointSlices per **addressType** rather than mixing IPv4 and IPv6 addresses randomly inside one slice.

The EndpointSlice API includes **`addressType: FQDN`** in supported contexts, yet **never assume kube-proxy will resolve and route to FQDN destinations for a Service**. To proxy a Service to off-cluster backends, use **real IP endpoints kept updated by a controller when DNS/IPs change**, or use **ExternalName / a DNS-aware proxy** where appropriate.

## 5. DNS, ClusterIP, and the Real Data Path

A **selectorless ClusterIP Service** still has a normal Service DNS name:

~~~text
legacy-payment.integration.svc
legacy-payment.integration.svc.cluster.local
~~~

**cluster.local** is a common domain, not mandatory. Inside a Pod, the resolver uses search domains for short or same-namespace names; across namespaces, use a fuller name.

For a ClusterIP Service with an IPv4 ClusterIP:

~~~text
DNS legacy-payment.integration.svc -> ClusterIP of legacy-payment
Client TCP :80 -> Service dataplane -> EndpointSlice IP :8080
~~~

### 5.1. DNS Does Not Return VM IPs for a Standard ClusterIP Service

For a non-headless Service with a ClusterIP, Service DNS normally returns the **ClusterIP** (or dual-stack IPs), **not the EndpointSlice backend addresses directly**.

Therefore:

~~~bash
nslookup legacy-payment.integration.svc.cluster.local
~~~

confirms only that **the Service DNS name resolves**. It **does not prove** endpoint `10.50.20.10` is actually reachable.

Always test TCP/HTTP/gRPC requests, inspect EndpointSlices, and verify network reachability from the cluster to the backend.

### 5.2. A Selectorless Service Still Provides a Stable Access Point

When a VM's IP changes from **10.50.20.10** to **10.50.20.12**, you can update the EndpointSlice while keeping unchanged:

- Service name.
- Service ClusterIP.
- Service port.
- DNS name used by applications.

This is the key benefit: **clients do not change individual endpoint configs when backends change**. However, updating EndpointSlice IPs **does not happen automatically**; an operator or controller must perform it.

### 5.3. Return Traffic Path and SNAT

Traffic flowing `Pod → ClusterIP → VM` through the Service dataplane may undergo NAT depending on Kubernetes and CNI config. The backend VM must have:

- Reachability for packets to its actual listening address.
- Firewall rules allowing the observed source (Pod CIDR, node IP, or SNAT IP depending on architecture).
- Valid return routing back to that observed source.

Never assume the VM always sees the **original Pod IP**; it may see a node IP or SNAT address. If firewalls or audit logs depend on source CIDRs, verify with packet captures, flow logs, backend access logs, and CNI documentation in the real environment.

## 6. Who Manages Readiness and External Endpoint Lifecycles?

This is the biggest difference between selector-based and selectorless Services.

**With selector-based Pod Services**, Kubernetes controllers coordinate Pod readiness and EndpointSlices. **With external VM backends**, Kubernetes has no kubelet monitoring processes on the VM to know whether it is healthy.

~~~mermaid
flowchart LR
    M["Platform team / external endpoint controller"] --> HC["Check IP, port, health, auth"]
    HC --> ES["EndpointSlice addresses + ready"]
    ES --> K["Service dataplane"]
    C["Client Pod"] --> S["Service ClusterIP"]
    S --> K
    K --> V["Backend VM"]
~~~

### 6.1. `ready: true` Is an Assertion, Not a Measurement

~~~yaml
endpoints:
  - addresses: ["10.50.20.10"]
    conditions:
      ready: true
~~~

**`ready: true`** tells Kubernetes that the EndpointSlice manager **asserts this endpoint is eligible to receive traffic**. It does not cause Kubernetes to send HTTP GET probes to the VM.

If the VM crashes while EndpointSlice still says **`ready: true`**, the dataplane continues forwarding requests to a dead endpoint, causing timeouts or errors.

Therefore, implement independent **health checking and automation**:

1. Probe TCP/HTTP/gRPC on the actual port over the real network path.
2. Distinguish transient blips from real outages using timeouts, failure/success thresholds, and hysteresis.
3. When a backend fails health checks, remove it from serving endpoints or mark it unready appropriately.
4. Restore the endpoint once checks recover consistently.
5. Emit logs/metrics/Events on transitions and guard against flapping.
6. Restrict **EndpointSlice patch/update** permissions to the dedicated controller/team, never arbitrary workloads.

### 6.2. `conditions.ready`, `serving`, and `terminating`

EndpointSlices include `ready`, `serving`, and `terminating` conditions to represent serving capability and draining under Kubernetes semantics.

For off-cluster backends:

- The manager must reflect health and draining lifecycles according to policy.
- Before VM maintenance, stop sending new traffic prior to shutting down the backend where supported.
- Never assume every proxy/dataplane interprets all conditions identically across versions; verify your cluster's Service routing behavior.

In a simple lab, we set **`ready: true`** for a healthy endpoint and optionally test **`ready: false`** to see the effect. In production, avoid repeated un-audited manual edits; use a reconciler or controlled automation.

### 6.3. IP Changes and Open Connections

Updating an EndpointSlice from an old IP to a new IP converges the dataplane toward the new state. However:

- Established TCP connections may stay pinned to the old destination via conntrack/proxy until closed.
- There is no guarantee all clients switch to the new backend instantaneously.
- Abruptly shutting down the old backend can break in-flight requests.
- Service DNS does not change because ClusterIP remains constant; never use DNS TTL to estimate data-path convergence.

Coordinate **draining**, health checks, traffic monitoring, and appropriate grace periods during external backend replacements.

### 6.4. Having No Endpoint Owner Is an Operational Hazard

An EndpointSlice created once by hand and forgotten quickly becomes technical debt. You need:

- A **clear owner** and desired-state source (GitOps or external inventory).
- Procedures for **IP rotation**, adding/removing backends, and change approval.
- A scheduled health checker or controller.
- Metrics/alerts when zero Ready backends remain or addresses become unreachable.
- Rollback and manual resource cleanup procedures.
- Appropriate RBAC separating Service and EndpointSlice permissions.

**The Service abstraction is only as reliable as the endpoint data behind it.**

## 7. Comparing Against ExternalName and Other Integration Patterns

Not every off-cluster backend needs a selectorless Service. Choose based on **whether the target is an IP or hostname**, **whether clients handle DNS/TLS properly**, and **whether you need the Service dataplane to forward traffic**.

### 7.1. ExternalName Is a DNS Alias

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: legacy-payment-dns
  namespace: integration
spec:
  type: ExternalName
  externalName: payments.internal.example.com
~~~

An **ExternalName Service** tells cluster DNS to return a CNAME alias to the declared hostname (per cluster DNS semantics). It **does not** allocate a ClusterIP or use EndpointSlices to proxy to backend IPs like selectorless ClusterIP.

For example, when a Java app calls **legacy-payment-dns.integration.svc**, DNS returns **payments.internal.example.com**, and the resolver/client connects directly to the IP returned for that hostname.

Verify:

- Can **Pods** resolve the `externalName` hostname via DNS?
- Do NetworkPolicy/egress/firewalls allow Pods to reach the resolved IP directly?
- With **HTTPS**, which **`Host` header** and **TLS SNI** does the client send? Does the backend certificate cover that name?
- Do legacy clients lacking CNAME support or unable to adjust Host/SNI require a fixed ClusterIP?
- Do clients, JVM DNS caches, and resolvers handle DNS TTLs and IP rotation properly?

**ExternalName is not a transparent HTTP/TLS reverse proxy.** Calling an alias that differs from the backend's certificate name causes TLS hostname verification or virtual hosting failures. Never disable TLS validation to "fix" the mismatch; align client and proxy names properly.

### 7.2. Selectorless ClusterIP + EndpointSlice

~~~yaml
# Selectorless Service
spec:
  type: ClusterIP
  ports:
    - name: https
      port: 443
      targetPort: 8443
~~~

Manual EndpointSlices can point to specific IPs and ports. The Service allocates a **ClusterIP** and the dataplane forwards connections. However, **TCP forwarding to 8443 still does not rewrite TLS Host/SNI**.

If the Java app calls **https://legacy-payment.integration.svc** while the backend's TLS certificate is issued only for **payments.internal.example.com**, hostname verification still fails. Solve this with proper certificates, client config, or an L7 proxy—never use selectorless Services to silently bypass TLS checks.

### 7.3. Solution Selection Table

| Requirement | Option to Consider | What Must Be Verified |
| --- | --- | --- |
| Alias an existing DNS hostname | `ExternalName` | Client DNS handling, HTTP `Host`, TLS SNI/certificate |
| Off-cluster IP set needing internal Service name | Selectorless ClusterIP + EndpointSlice | IP reachability, manual health/rotation |
| HTTP routing, path rewrite, TLS termination | Reverse proxy / Gateway / Ingress | Controller, certificates, routes, auth |
| Backends are Pods with stable labels | Selector-based Service | Readiness / automatic EndpointSlice controller |
| Backends need direct per-member discovery | Headless Service + discovery | DNS semantics and client-side load balancing |
| Stateful connection from Java to managed DB | Provider DNS or Service/Proxy per architecture | TLS hostname, IP failover, connection pools |

A selectorless Service **does not add reverse proxy features** such as circuit breaking, retries, TLS termination, HTTP auth, or health-based failover. Those belong to the application, proxy/controller, or appropriate external component.

## 8. How Selectorless Headless Differs from Selectorless ClusterIP

You may encounter a selectorless Service with **clusterIP: None**:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: legacy-direct
  namespace: integration
spec:
  clusterIP: None
  ports:
    - name: http
      port: 8080
      targetPort: 8080
~~~

With a **headless Service**, DNS returns the associated endpoint addresses directly instead of a single ClusterIP (subject to DNS config and endpoint conditions). Clients connect directly to backend IPs and implement endpoint selection themselves.

Comparison:

| Characteristic | Selectorless **ClusterIP** | Selectorless **Headless** |
| --- | --- | --- |
| Service ClusterIP | Yes | No (**clusterIP: None**) |
| Standard DNS response | Returns ClusterIP | Can return endpoint addresses |
| Proxy / backend selection | Service dataplane | Client / DNS discovery participates directly |
| Endpoint management | Manual EndpointSlice / custom controller | Manual EndpointSlice / custom controller |
| Needs routes to off-cluster backends? | Yes, from dataplane path | Yes, from client Pods to backends |
| When backend IP changes | Update EndpointSlice | Update EndpointSlice, plus account for DNS/client caching |
| Preferred when | Want stable name and ClusterIP VIP | Want clients to see endpoint set directly |

**Use headless only when clients know how to pick and fail over across endpoints.** Some Java libraries grab only the first DNS answer, cache DNS indefinitely, or handle dead IPs poorly. For legacy TCP services, selectorless ClusterIP hides IP churn more cleanly, while still requiring health management.

## 9. What Behaves Differently from Pod-Backed Services

### 9.1. `kubectl port-forward service` on Selectorless Services Can Be Rejected

This is a critical debugging detail:

~~~bash
kubectl -n integration port-forward service/legacy-payment 8080:80
~~~

For **selectorless Services whose endpoints are not mapped from Kubernetes Pods**, **`kubectl port-forward service/...`** is not a reliable access method and can be rejected by the API server.

Security reason: the API server **must not act as an arbitrary proxy to external IPs callers may not be authorized to reach**. Forwarding to a normal Service locates a backing Pod to tunnel into, whereas a selectorless Service has no Pod selector for that step.

Instead of "fixing" it by adding a dummy selector:

- Run a **diagnostic client Pod** in an authorized namespace with proper RBAC and NetworkPolicy.
- Test **Service DNS/ClusterIP** from that client Pod.
- Verify routing/firewalls along the real path to the VM.
- If testing an app inside a lab Pod, port-forward **directly to that Pod** if permitted, recognizing it is a separate path from the selectorless Service.

### 9.2. Do Not Rely on Legacy `Endpoints` to Prove EndpointSlice Is Right

Kubernetes has both the legacy **`Endpoints`** API and **`EndpointSlice`**. EndpointSlice is the recommended model for managing endpoint sets with better scale and metadata.

If you create a **manual EndpointSlice** for a selectorless Service, never assume **`kubectl get endpoints`** displays the same list accurately. Always inspect EndpointSlices directly:

~~~bash
kubectl -n integration get endpointslices \
  -l 'kubernetes.io/service-name=legacy-payment' -o wide

kubectl -n integration get endpointslices \
  -l 'kubernetes.io/service-name=legacy-payment' -o yaml
~~~

Never maintain both legacy `Endpoints` and manual `EndpointSlices` for the same backend haphazardly, as mirroring and dataplane behavior can produce duplicates or conflicts. Pick **one authoritative endpoint source**.

### 9.3. No Automatic Pod-Style Readiness

VM backends have no **`Pod.status.conditions`** updated by Kubernetes, and kubelet runs no `readinessProbe` against the VM. Setting **`conditions.ready: true`** in an EndpointSlice merely reflects the manager's assertion.

If the VM is up yet its API fails due to a database outage, a TCP connect probe still succeeds while business requests fail. A proper health checker must verify actual serving readiness (e.g., HTTP readiness) rather than just opening a socket.

### 9.4. No Automatic Node Topology Assignment

For external endpoints, fields like **`nodeName`**, **`zone`**, topology hints, or locality may be absent or meaningless relative to cluster nodes. Never blindly enable **`externalTrafficPolicy: Local`**, topology-aware routing, or assume local-node affinity for VM IPs.

If cross-zone locality is required, design and test it against your network architecture and CNI/dataplane instead of inserting fake `nodeName` values.

## 10. Networking to Off-Cluster Backends

The Service proxy may know **`10.50.20.10:8080`**, yet packets still have to reach the VM.

~~~mermaid
flowchart LR
    P["In-cluster Java Pod"] --> C["Service DNS / ClusterIP"]
    C --> D["Kubernetes dataplane / NAT"]
    D --> R["CNI egress / node route / peering / VPN"]
    R --> F["VM firewall / security group"]
    F --> V["Backend 10.50.20.10:8080"]
    V --> R
    R --> P
~~~

This logical diagram does not require requests and responses to traverse every hop in exact order on every cluster. The takeaway is that **bidirectional routing, NAT, and real ACLs** govern connectivity.

### 10.1. Assumptions to Verify

1. **Is the VM IP real and still assigned to the backend?** Never use test/documentation addresses in production endpoints.
2. **Do Nodes/CNI have routes to the VM subnet?** Are VPC peering, VPN, Direct Connect/ExpressRoute, or internal routes valid?
3. **Which source IPs does the VM firewall allow?** Observed sources may be Pod IPs, Node IPs, or SNAT IPs.
4. **Is the backend listening on the right port?** Service port 80 does not mean the VM listens on 80 when EndpointSlice port is 8080.
5. **Do NetworkPolicies or egress policies apply?** Does the CNI enforce them on this flow and against which source/destination IPs?
6. **Is the return path valid?** A TCP SYN can reach the VM while replies drop if return routes back to the cluster are missing.
7. **Do TLS certificates and SNI match the hostname the app calls?**
8. **Are Service DNS and EndpointSlices synced with desired state?**

**Kubernetes Service abstraction does not replace physical or cloud networking to reach external backends.**

### 10.2. Source IP and Firewalls

A firewall might allow only **Pod CIDR**, while outbound traffic is SNATed to a **Node IP** or egress gateway IP. Conversely, a private network with full Pod routing might preserve Pod IPs.

Never guess source IPs from Service YAML. Verify using packet captures, flow logs, backend access logs, and CNI docs in the real environment.

When backends require IP allowlisting, prefer a **stable egress gateway or NAT IP** per platform policy over allowlisting dynamic Node IPs where appropriate.

### 10.3. Does This Require Internet Access?

No. A very common use case is integrating **private VMs on a corporate network**. A cluster Service can proxy across private networks without any public IPs or NodePorts.

If the external backend lives on the Internet, evaluate outbound firewalls/egress policies, TLS, hostname verification, and security monitoring. Never use a selectorless Service to silently bypass outbound access controls.

## 11. Security: EndpointSlices Can Route to Sensitive Addresses

Permission to edit **EndpointSlices** is security-sensitive. On a selectorless Service, anyone allowed to update endpoint IPs can redirect workload traffic to a different network target, even while the **Service name stays identical**.

For example, a trusted API calls **legacy-payment.integration.svc**. If someone authorized to edit EndpointSlices swaps the IP to a restricted internal system, traffic gets sent to the wrong target or leaks sensitive business data.

### 11.1. Least-Privilege RBAC

Teams or controllers actually managing endpoints typically need:

- **`get/list/watch`** on EndpointSlices in the relevant namespace.
- **`create/patch/update`** on specific EndpointSlices per reconciler design.
- Read access to Services and required observability objects.

Never automatically grant:

- **`cluster-admin`** to a controller managing endpoints in one namespace.
- Cluster-wide **`services/endpointslices`** write permissions when managing a single integration.
- EndpointSlice write access across all app Services out of convenience.

RBAC supports **`resourceNames`** on certain verbs per API schema, though **`create`** generally cannot be constrained by `resourceNames` the way named `patch` can. For tight isolation, combine namespace boundaries, admission policies, and dedicated ServiceAccounts.

### 11.2. Separating Service Ownership from Endpoint Ownership

A sound division of duties:

- **Application team** owns client apps and the Service name/port contract.
- **Platform/integration team** manages the backend IP set, health checks, TLS routing, and EndpointSlices.
- **Security/network team** approves destination CIDRs, egress rules, and audits.
- **GitOps/controller** reconciles from a versioned desired-state source.

Separating permissions prevents an app team from accidentally altering sensitive backend targets when merely updating a Java container image.

### 11.3. Admission Control, Allowlists, and Endpoint Validation

For critical integrations, consider:

- Admission policies restricting **destination CIDRs**, namespaces, Service names, labels, and managers.
- Validation blocking **loopback/link-local**, **other Services' ClusterIPs**, mismatched `addressType`, and invalid ports.
- Restricting connections to network-approved subnets only.
- TLS/mTLS between clients and backends where appropriate.
- Audit logging on every EndpointSlice write.
- Controllers refusing to overwrite EndpointSlices they do not own.

**EndpointSlice is not a security control replacing backend TLS/mTLS or authorization.** It tells the network where to send packets; it does not verify the destination app's identity.

## 12. Managing Multiple Backends and Controlled Changes

Suppose the legacy API runs on two VMs:

~~~text
10.50.20.10:8080  primary
10.50.20.11:8080  secondary
~~~

You can list both endpoints in one EndpointSlice as in Section 4, or across multiple EndpointSlices managed by a controller at scale. The Service dataplane sees all eligible endpoints, yet **there is no guarantee apps always hit primary before secondary** solely based on declaration order.

### 12.1. Do Not Treat Endpoint Order as Priority

EndpointSlice is not an application-level load balancer's "primary/backup priority 1/2" config. If business rules require:

- Calling primary exclusively unless it fails health checks,
- Sticky sessions,
- Circuit breaking,
- Bounded retries with jitter,
- Transaction idempotency checks,

implement those in the application, an L7 proxy, or a health controller updating Ready endpoints. YAML address ordering does not dictate connection priority.

### 12.2. Managing IP Rollovers

Practical workflow:

1. Provision the new backend and verify networking, TLS, and API contract/schema.
2. Add the new endpoint or swap the old one per reviewed change plan.
3. Monitor connection ratios, HTTP errors, latency, and backend health.
4. Stop sending new connections to the old backend when draining.
5. Wait for existing connections or in-flight transactions to finish within bounded limits.
6. Remove the old endpoint, keeping a rollback window where appropriate.
7. Record the Git revision, EndpointSlice change, and verification results.

Immediately overwriting the IP and powering down the old VM breaks long-lived connections or conntrack flows still pointing to the old IP.

### 12.3. Use a Controller/Reconciler When Endpoints Change Frequently

If backends come from a CMDB, registry, service discovery, health monitor, or cloud API, a controller can:

~~~mermaid
flowchart TD
    INV["Source of truth: CMDB / registry / desired config"] --> R["Reconciler"]
    HC["Health checker"] --> R
    R --> V["Validate IPs, ports, ownership, limits"]
    V --> ES["Apply owned EndpointSlices"]
    ES --> DP["Service dataplane"]
    DP --> B["External backends"]
    ES --> OBS["Metrics / audit / alerts"]
~~~

A reconciler should:

- Never touch EndpointSlices lacking its own **`managed-by`** label.
- Maintain desired state idempotently across runs.
- Use timeouts, retries/backoff, and anti-flapping hysteresis.
- Sequence creates/updates/deletes safely without accidentally leaving the Service with zero backends.
- Apply API updates using optimistic concurrency or Server-Side Apply ownership.
- Reject invalid or non-allowlisted endpoint IPs.
- Fail safe when inventory is unreliable—never wipe all endpoints because of a single registry timeout.

### 12.4. OwnerReference and Cleanup

You may set **`ownerReferences`** pointing to the Service when the EndpointSlice lifecycle should follow the Service, ensuring accurate UID, namespace, GC behavior, and controller ownership. For manually created EndpointSlices without `ownerReferences`, **deleting the Service can leave orphaned EndpointSlices behind**.

Never assume the Garbage Collector cleans up manual EndpointSlices merely because `service-name` references a deleted Service. In the lab, **delete the EndpointSlice explicitly**, then delete the Service.

## 13. What Kubernetes Does Not Infer from Off-Cluster Backends

| Attribute | Selector-Based Pod Service | Selectorless Service + Manual EndpointSlice |
| --- | --- | --- |
| Backend address | Pod IP observed by controller | Manually declared or externally reconciled IP |
| Ready status | Derived from Pod/EndpointSlice controller semantics | Determined and updated by the manager |
| Target port | Resolved from Service `targetPort` + Pod port | `EndpointSlice` port must be explicitly right |
| Pod lifecycle | Tracked by Deployment/ReplicaSet/StatefulSet | VMs/bare metal are outside those controllers |
| NodeName / topology | Derived from Pod/Node | Cannot be inferred automatically for off-cluster backends |
| Pod IP change | Controller updates endpoints | Must update IP when backend changes |
| Service DNS name | Provided for matching Service | Provided for matching Service |
| ClusterIP proxy path | Works | Works if dataplane and endpoint IPs are valid |
| Liveness/readiness probes | Kubelet runs them against Pods | Kubelet runs no probes against external VMs |
| `kubectl port-forward service` | Usually finds backing Pod via selector | Unreliable; may be rejected by API server |
| Network reachability | CNI to Pod IP | Requires routing/firewalls/NAT to external IP |
| TLS identity | Managed by app/proxy | Still managed by app/proxy |
| Change audit | Pod/Service/controller history | Audit both EndpointSlices and source inventory |

An endpoint showing **`addressType IPv4, ready true, port 8080`** can still be functionally wrong if the server is a different database or an incompatible API. Kubernetes does not verify the protocol or application contract behind that IP.

## 14. Safe Lab: Selectorless Service + Manual EndpointSlice

The lab has two stages:

1. **Simulate a backend with a standalone Pod** to get a real IP, a ready HTTP endpoint, and a testable network path. This Pod is **not selected by any Service selector**; only a **manual EndpointSlice** links its Pod IP to the Service. This proves selectorless mechanics without needing an external VM.
2. **Apply the pattern to an off-Pod backend**: swap the EndpointSlice IP/port to a real authorized VM/API address with routing. This stage is real-world integration and should only be run when an approved off-cluster target exists—never use random addresses.

**Honest note:** the Pod in Stage 1 **is not an off-cluster endpoint**. It simply **simulates a backend IP** to demonstrate the dataplane, since a self-contained lab cannot assume every learner has an external VM and VPN. Knowing how to swap that simulated Pod IP for a real VM IP in Stage 2 is the core takeaway.

### 14.1. Prerequisites and Safety

- A test cluster or authorized dedicated namespace; never production.
- `kubectl` pointing to the right context, with permissions to create Namespace/Pod/Service/EndpointSlice in the lab namespace.
- Cluster with IPv4 Pod networking and ability to pull **`python:3.12-alpine`** and **`busybox:1.36`**. On IPv6-only clusters, adjust EndpointSlice `addressType` and IPs accordingly.
- Do not create NodePort, LoadBalancer, or Ingress; Service is **ClusterIP** only.
- Do not modify kube-proxy/CNI, Node labels, taints, firewalls, DNS, or other apps' EndpointSlices.
- The simulated backend holds no credentials, needs no ServiceAccount token, uses minimal resources, and includes `readinessProbe` and health endpoints.
- Explicitly delete the manual EndpointSlice afterward because Garbage Collector will not auto-clean it with the Service.

### 14.2. Step 1 — Verify Context and Namespace

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace bridge-lab
kubectl auth can-i create pods -n bridge-lab
kubectl auth can-i create services -n bridge-lab
kubectl auth can-i create endpointslices.discovery.k8s.io -n bridge-lab
kubectl auth can-i patch endpointslices.discovery.k8s.io -n bridge-lab
~~~

If **`bridge-lab`** already exists, confirm you own it and it is dedicated to this lab. If you lack namespace creation permission, use an assigned namespace and update **`metadata.namespace`**, **DNS names**, and all **`-n`** flags consistently.

**No `cluster-admin` permission is required** for this lab. If your account lacks EndpointSlice permissions in the lab, request namespace-scoped permission or skip the live apply steps; never grant yourself broader permissions than organizational policy permits.

### 14.3. Step 2 — Save `backend-and-service.yaml`

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: backend-sim
  namespace: bridge-lab
  labels:
    lab-role: external-backend-simulator
spec:
  restartPolicy: Always
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: http
      image: python:3.12-alpine
      command: ["python", "-u", "-c"]
      args:
        - |
          import json
          import os
          from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

          class Handler(BaseHTTPRequestHandler):
              def do_GET(self):
                  if self.path in ("/healthz", "/readyz"):
                      code, body = 200, b"ok\n"
                  elif self.path == "/":
                      code = 200
                      payload = {"message": "external backend simulator",
                                 "pod": os.environ.get("POD_NAME")}
                      body = (json.dumps(payload) + "\n").encode()
                  else:
                      code, body = 404, b"not found\n"
                  self.send_response(code)
                  self.send_header("Content-Type", "application/json")
                  self.send_header("Content-Length", str(len(body)))
                  self.end_headers()
                  self.wfile.write(body)

          ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
      env:
        - name: PYTHONDONTWRITEBYTECODE
          value: "1"
        - name: POD_NAME
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
      ports:
        - name: http
          containerPort: 8080
          protocol: TCP
      readinessProbe:
        httpGet:
          path: /readyz
          port: http
        periodSeconds: 3
        failureThreshold: 2
      livenessProbe:
        httpGet:
          path: /healthz
          port: http
        periodSeconds: 10
        failureThreshold: 3
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          memory: 128Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Service
metadata:
  name: legacy-bridge
  namespace: bridge-lab
spec:
  type: ClusterIP
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
~~~

Key observations:

- Pod **`backend-sim`** has label **`lab-role`**, while the Service **has no `spec.selector`**.
- The container actually listens on **0.0.0.0:8080** inside the Pod.
- The Service has **port: 80** and **targetPort: 8080**, yet **generates no EndpointSlice** for `backend-sim`.
- No secrets or public exposure; `securityContext` drops unnecessary privileges.
- The simulated Pod is not managed by a Deployment; if deleted and recreated with a new IP, the manual EndpointSlice **will not auto-update**—directly illustrating the stale-endpoint risk.

### 14.4. Step 3 — Apply and Confirm the Service Has No Endpoints Yet

~~~bash
kubectl apply --dry-run=server -f backend-and-service.yaml
kubectl apply -f backend-and-service.yaml
kubectl -n bridge-lab wait \
  --for=condition=Ready pod/backend-sim --timeout=180s
kubectl -n bridge-lab get pod backend-sim -o wide
kubectl -n bridge-lab get service legacy-bridge -o yaml
kubectl -n bridge-lab get endpointslices \
  -l 'kubernetes.io/service-name=legacy-bridge'
~~~

At this stage, the Service has a ClusterIP and `backend-sim` is Ready. **Because the Service has no selector, no EndpointSlice was auto-created from the Pod.** The last command normally lists no slices for this Service.

If unexpected slices appear for this service name in the namespace, stop before applying. Another controller or user may own that name; do not overwrite or delete without checking.

### 14.5. Step 4 — Read the Simulated Backend Pod IP

~~~bash
kubectl -n bridge-lab get pod backend-sim \
  -o jsonpath='{.status.podIP}{"\n"}'
~~~

Suppose it returns **10.244.1.23** (illustrative only). Record the **actual IP** to place into the EndpointSlice next.

Never use the **ClusterIP of `legacy-bridge`** as an endpoint. The endpoint must be the **actual Pod IP** of the simulated backend—or the **real VM IP** in production.

### 14.6. Step 5 — Save the Manual EndpointSlice

Save as **`legacy-bridge-endpointslice.yaml`**:

~~~yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: legacy-bridge-manual
  namespace: bridge-lab
  labels:
    kubernetes.io/service-name: legacy-bridge
    endpointslice.kubernetes.io/managed-by: lab-manual-endpoints
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses:
      - "10.244.1.23"
    conditions:
      ready: true
~~~

**Important: replace `10.244.1.23` with your actual Pod IP from Step 4 before applying.** The example address is syntactically valid yet does not exist in your cluster, which would point the Service nowhere.

Two key labels:

- **`kubernetes.io/service-name: legacy-bridge`** links the slice to the Service.
- **`endpointslice.kubernetes.io/managed-by: lab-manual-endpoints`** marks this slice as lab-managed—a valid label value that does not impersonate system controllers.

Port correspondence:

~~~text
Client Pod -> Service legacy-bridge:80
             -> EndpointSlice backend PodIP:8080
~~~

Notice that **port 8080 is declared directly inside the EndpointSlice**, rather than derived from a Pod selector.

### 14.7. Step 6 — Validate and Apply the EndpointSlice

~~~bash
kubectl apply --dry-run=server -f legacy-bridge-endpointslice.yaml
kubectl apply -f legacy-bridge-endpointslice.yaml
kubectl -n bridge-lab get endpointslice legacy-bridge-manual -o yaml
kubectl -n bridge-lab get endpointslices \
  -l 'kubernetes.io/service-name=legacy-bridge' -o wide
~~~

Verify:

- **`addressType: IPv4`** matches the Pod IP.
- **`endpoints[].addresses[0]`** matches the real IP of `backend-sim`.
- **`ports[].name: http`** matches the Service port name.
- **`ports[].protocol: TCP`** and **`ports[].port: 8080`** match the HTTP server.
- **`conditions.ready: true`** was set manually by you.
- Namespace and labels are exact.

**Apply succeeding does not prove forwarding works.** Create an in-cluster client to test.

### 14.8. Step 7 — Save `bridge-client.yaml`

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: bridge-client
  namespace: bridge-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          echo "DNS lookup:"
          nslookup legacy-bridge.bridge-lab.svc.cluster.local
          echo "Request through Service:"
          wget -T 5 -qO- http://legacy-bridge.bridge-lab.svc.cluster.local/
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

If your cluster uses a DNS domain other than **cluster.local**, change the hostname in the command to **legacy-bridge.bridge-lab.svc** or your cluster's actual domain. Do not mistake a DNS domain mismatch for an EndpointSlice failure.

Run the client:

~~~bash
kubectl apply --dry-run=server -f bridge-client.yaml
kubectl apply -f bridge-client.yaml
kubectl -n bridge-lab wait \
  --for=jsonpath='{.status.phase}'=Succeeded \
  pod/bridge-client --timeout=120s
kubectl -n bridge-lab logs pod/bridge-client
~~~

Expected:

- **`nslookup`** returns the Service's ClusterIP.
- **`wget`** through `Service:80` returns JSON containing **`"message": "external backend simulator"`**.
- No Service selector matching the backend Pod's labels is needed because the **EndpointSlice is manually managed**.

If the client Pod fails to finish, inspect:

~~~bash
kubectl -n bridge-lab get pods -o wide
kubectl -n bridge-lab describe pod bridge-client
kubectl -n bridge-lab get events --sort-by=.metadata.creationTimestamp
~~~

Separate image-pull/quota issues, DNS failures, NetworkPolicies, and endpoint errors. **`kubectl wait`** only waits for a condition; it does not replace logs and Events in diagnosis.

### 14.9. Step 8 — Prove EndpointSlice Does Not Auto-Detect Backend Failure

Optional experiment inside the **lab namespace**: simulate an unready endpoint **without stopping the Pod** by manually flipping the condition:

~~~bash
kubectl -n bridge-lab patch endpointslice legacy-bridge-manual \
  --type=json \
  -p='[{"op":"replace","path":"/endpoints/0/conditions/ready","value":false}]'

kubectl -n bridge-lab get endpointslice legacy-bridge-manual \
  -o jsonpath='{.endpoints[0].conditions.ready}{"\n"}'
~~~

EndpointSlice now reports the endpoint **not Ready**. Standard Service dataplanes will stop choosing it for new traffic unless `publishNotReadyAddresses` overrides it.

To test with a fresh client, delete **only the lab client Pod** and recreate it:

~~~bash
kubectl -n bridge-lab delete pod bridge-client --wait=true
kubectl apply -f bridge-client.yaml
kubectl -n bridge-lab get pod bridge-client -w
kubectl -n bridge-lab logs pod/bridge-client
~~~

Expected: the request fails because the Service has **no Ready endpoints**, even though `backend-sim` is still running. Stop watching with **Ctrl+C** once observed; stopping `watch` does not delete the Pod.

**Intentional takeaway:** manually managed EndpointSlice conditions can diverge from actual backend health. Production systems need an accurate health controller to keep this condition honest.

Restore the condition and re-run the client if desired:

~~~bash
kubectl -n bridge-lab patch endpointslice legacy-bridge-manual \
  --type=json \
  -p='[{"op":"replace","path":"/endpoints/0/conditions/ready","value":true}]'

kubectl -n bridge-lab delete pod bridge-client --wait=true
kubectl apply -f bridge-client.yaml
kubectl -n bridge-lab wait \
  --for=jsonpath='{.status.phase}'=Succeeded \
  pod/bridge-client --timeout=120s
kubectl -n bridge-lab logs pod/bridge-client
~~~

If GitOps or a reconciler manages EndpointSlices, avoid manual patching because it can be overwritten or conflict with ownership. The lab assumes you are the manual manager.

### 14.10. Step 9 — Compare Against Direct Pod IP Connection

To confirm Service forwarding, you can optionally reach the backend Pod IP directly from an authorized debug Pod with HTTP tools. However, **reaching `PodIP:8080` directly does not prove the selectorless Service works**; the key test remains **`legacy-bridge.bridge-lab.svc:80`**.

The difference:

~~~text
Direct:      Client Pod -> PodIP:8080
Via Service: Client Pod -> ClusterIP:80 -> EndpointSlice -> PodIP:8080
~~~

If direct works while Service fails, focus on Service/EndpointSlice labels, ports, and dataplane. If both fail, inspect the Pod process, NetworkPolicy, or Pod network.

### 14.11. Step 10 — Clean Up Lab

~~~bash
kubectl -n bridge-lab delete pod bridge-client --ignore-not-found
kubectl -n bridge-lab delete endpointslice legacy-bridge-manual --ignore-not-found
kubectl -n bridge-lab delete service legacy-bridge --ignore-not-found
kubectl -n bridge-lab delete pod backend-sim --ignore-not-found
~~~

**Explicitly delete the manual EndpointSlice.** Never assume deleting the Service cleans up the slice without an appropriate `ownerReference`.

Delete **`bridge-lab`** only if you created it exclusively and verified it holds no one else's resources. Never delete unfamiliar EndpointSlices in shared namespaces.

## 15. From Lab to Real Off-Pod VM Backends

Stage 1 above used a **Pod IP** purely to simulate a reachable backend. In production, a **selectorless Service** points to **off-cluster VM/bare-metal/API IPs**, not Kubernetes Pods.

Architectural example:

~~~text
In-cluster Java Deployment
    |
    v
legacy-payment.integration.svc:80 (ClusterIP)
    |
    v
EndpointSlice:
  10.50.20.10:8080  ready
  10.50.20.11:8080  ready
    |
    v
Two VMs in private subnet via VPN/peering
~~~

### 15.1. Workflow for Switching to Real External Endpoints

**Proceed only once the network team confirms an external backend is authorized, routed, and testable.** Never plug in someone else's private IPs just to "test."

1. Obtain the backend's real IPs/ports, TCP/UDP protocol, and TLS hostname/certificate.
2. Verify network reachability from client namespace/Pods to the backend **under allowed policies** without opening production firewalls ad-hoc.
3. Create the selectorless Service in the integration namespace (or use existing Service from desired-state repo).
4. Create the EndpointSlice with accurate **`addressType`** and **`ports[].port`**, replacing simulated Pod IPs with real backend IPs.
5. Set **`ready`** accurately, ideally via a health controller or independent probe workflow.
6. Verify from an in-cluster client: Service DNS → ClusterIP → endpoint → business response.
7. Enable monitoring and alerts for endpoint health, latency, timeouts, and IP drift.
8. Document ownership, inventory source, and rollback steps when backends change IPs.

If the backend uses HTTPS, do not test merely with lab HTTP **`wget`**. Use a proper TLS client, trust the right CA, and verify hostname/SNI and auth—never rely on **`-k/--insecure`** permanently.

### 15.2. When the Backend Changes IP

Suppose a new VM has IP **10.50.20.12**:

~~~yaml
endpoints:
  - addresses: ["10.50.20.12"]
    conditions:
      ready: true
~~~

This is an **EndpointSlice snippet**, not standalone YAML. When editing, keep `service-name`/`managed-by` metadata, `addressType`, ports, and other endpoints intact. Verify the new backend before removing the old one.

**Never modify the Service ClusterIP** just to change a backend IP. The entire purpose of the abstraction is keeping the Service name and ClusterIP constant while endpoints change.

### 15.3. If the VM Only Has a Hostname with Frequently Changing IPs

Storing static IPs manually risks stale endpoints. Choose one of:

- **`ExternalName`** if clients support DNS and matching TLS hostnames.
- A **DNS-to-IP reconciler** that resolves DNS, runs health checks, and updates EndpointSlices while handling TTLs and multiple IPs.
- A centrally managed **DNS-aware Proxy/Gateway**.
- Connecting directly to the backend hostname inside the app if no Kubernetes Service abstraction is needed.

Distinguish "a stable Kubernetes Service name" from "a stable endpoint IP." One does not create the other.

## 16. Diagnosing When Service DNS Resolves Yet Requests Time Out

Diagnose from inside out; avoid modifying CNI or firewalls when the root cause is an empty EndpointSlice.

### 16.1. Read the Service and Confirm Selectorless Configuration

~~~bash
kubectl -n integration get service legacy-payment -o yaml
kubectl -n integration describe service legacy-payment
~~~

Verify:

- **`spec.type`** is ClusterIP (or another intended type).
- **`spec.selector`** is absent when following the selectorless pattern.
- **`spec.ports[].name/port/protocol/targetPort`** are accurate.
- ClusterIP is allocated and namespace is right.
- No controller or GitOps sync accidentally added a selector.

If a selector was accidentally added, the controller may start generating EndpointSlices from matching Pods, changing the backend set unexpectedly. Never edit selectors in production without checking ownership and traffic impact.

### 16.2. Inspect Linked EndpointSlices

~~~bash
kubectl -n integration get endpointslices \
  -l 'kubernetes.io/service-name=legacy-payment' -o yaml

kubectl -n integration get endpointslice legacy-payment-backends-1 -o yaml
~~~

Check:

- Same namespace and matching **`service-name` label**.
- **`managed-by`** matches the legitimate manager.
- **`addressType`** matches endpoint IP formats.
- **`ports[].name/protocol/port`** match Service expectations.
- Endpoints hold real backend IPs—not stale, loopback, link-local, or ClusterIPs.
- **`conditions.ready`** reflects actual serving state.
- Across multiple EndpointSlices, no duplicate, invalid, or orphaned stale endpoints remain.

### 16.3. Compare DNS Against the Dataplane Path

From an authorized client Pod:

~~~text
nslookup legacy-payment.integration.svc
GET/TCP to legacy-payment.integration.svc:80
GET/TCP directly to 10.50.20.10:8080 (if policy permits)
~~~

Interpretation:

- **DNS fails to resolve:** check CoreDNS/search domains, Service name/namespace, and DNS policy.
- **DNS returns ClusterIP yet ClusterIP request fails:** check EndpointSlice, CNI/Service proxy, and backends.
- **ClusterIP fails while direct IP succeeds:** suspect Service/EndpointSlice mapping or dataplane.
- **Direct IP also fails:** suspect routing, firewalls, VM listener, or backend health—checking source/test location and NAT as well.
- **TCP connects yet HTTP/TLS fails:** suspect protocol, Host/SNI, auth, or application contract.

### 16.4. Kubernetes Sees Desired State, Not Full VM Health

The Kubernetes API can display a completely valid EndpointSlice even when the VM is powered off. Beyond `kubectl`, check:

- Backend VM monitoring and logs.
- Firewall/VPC flow logs and packet captures where permitted.
- Real health checks executed from networks sharing the client's path.
- Latency/error rates in the Java client and backend.
- Audit trails for IP, firewall, certificate, and endpoint-controller changes.

Never diagnose solely from a single **`kubectl get svc`** output.

## 17. Migration Scenario: From VM to Pod-Backed Service

An enterprise is migrating a legacy payment app from VMs onto Kubernetes while keeping **`legacy-payment.integration.svc`** stable for Java clients.

### 17.1. Phase A — Off-Cluster VM Backends

~~~text
Service legacy-payment (selectorless)
  -> EndpointSlice managed-by integration-controller
     -> VM 10.50.20.10:8080
     -> VM 10.50.20.11:8080
~~~

Application Pods call **`Service DNS:80`** without knowing VM addresses.

During this phase, maintain a health checker/endpoint controller or runbook for VM IPs, permissions, and firewalls. Never leave an unowned YAML file of static IPs sitting around indefinitely.

### 17.2. Phase B — Canarying the New Backend

Create a new in-cluster Deployment and a separate selector-based Service **`payment-v2`** to test behavior and data compatibility. Never point production EndpointSlices to the new backend solely because the container image built cleanly.

Verify:

- Does the new backend match API contracts, timeouts, and error responses?
- Do Java clients use idempotency keys when retrying transactions?
- Could sending the same request to both VM and Pod create duplicate transactions?
- Are DB schemas, tokens, mTLS, and NetworkPolicies compatible?
- If percentage-based canarying or HTTP routing is needed, should an L7 reverse proxy/Gateway manage traffic split instead of raw EndpointSlice IPs?

**EndpointSlice is not a guaranteed percentage-based canary router.** Adding one address to the list does not force the dataplane to route an exact 10% of connections to the new backend.

### 17.3. Phase C — Full Cutover to Pod-Backed Service

Once clients and data stores are ready, migrate the Service contract to a **selector-based Service** targeting the new Deployment under an explicit rollout plan.

Consequences to manage:

- Adding a selector to the Service causes the controller to start creating controller-managed EndpointSlices.
- Old manual EndpointSlices **do not disappear automatically** when a selector is added.
- Leaving both old manual slices and new controller slices active can mix VM and Pod backends **unintentionally**.
- Plan traffic shifting, VM draining, and exact timing for deleting manual EndpointSlices.
- Avoid accidentally leaving the Service with zero Ready endpoints.
- For rollback, know which endpoint source gets restored; never assume removing the selector regenerates deleted manual slices.

Alternatively, keep two Services and switch routing at a proxy/Gateway with clean canary and rollback controls, rather than mutating a single Service across ownership models if risk is high.

### 17.4. Update Desired State

After migration, update GitOps/Helm/controller ownership and retire the legacy backend inventory. Never leave both an external-endpoint reconciler and a Pod-backed controller editing slices for the same Service without clear ownership boundaries.

## 18. NodePort and LoadBalancer with Selectorless Services

Selectorless Services **are not conceptually limited to ClusterIP**. Depending on API/dataplane and platform, a NodePort or LoadBalancer Service can use manually managed EndpointSlices. However, that creates a **much larger network exposure** requiring extra verification.

~~~mermaid
flowchart LR
    EX["External client"] --> LB["LoadBalancer / NodePort entrypoint"]
    LB --> S["Selectorless Service"]
    ES["Manual EndpointSlice: backend VM IP"] --> S
    S --> VM["Backend VM via authorized network"]
~~~

Mandatory questions:

- Does the external VM have valid routing and return paths when traffic enters via NodePort/LoadBalancer?
- How does the LB/controller run health checks—against nodes, the Service, or the actual backend?
- Does **`externalTrafficPolicy: Local`** make sense when external endpoints lack a Pod `nodeName`? Never assume an off-cluster VM is "local" to any node.
- Are post-NAT/proxy source IPs allowed by the backend's firewall?
- Are TLS termination, authentication, rate limiting, and WAF required?
- Has security approved exposing the legacy backend outside the cluster?

**The lab uses ClusterIP only.** Never switch to NodePort/LoadBalancer just to "make testing easier" on public clusters or without security policies.

## 19. Troubleshooting Scenarios and Remedies

| Symptom | Common Cause | Verification / Action |
| --- | --- | --- |
| Service DNS resolves yet TCP times out | Stale endpoint, missing route/firewall, backend not listening | Check EndpointSlice IP/port, test permitted direct path, flow logs |
| Service has no EndpointSlices | Manual slice uncreated or wrong `service-name`/namespace | Filter by `kubernetes.io/service-name` label |
| EndpointSlice exists yet Service ignores it | Wrong `service-name`, port name/protocol mismatch, dataplane sync lag | Compare Service and EndpointSlice YAML |
| EndpointSlice `ready=true` yet VM is dead | Health status not updated | Run off-cluster health checks, update readiness or remove endpoint |
| Backend healthy yet endpoint `ready=false` | Stale manual/controller state | Check health source and reconciler |
| Endpoint IP is another Service's ClusterIP | Unsupported virtual IP used as backend | Point to real backend IP or call the other Service directly |
| Endpoint IP is `127.0.0.1` or `169.254.x.x` | Address unsuitable for shared cluster endpoints | Replace with approved routable IP |
| IPv4 backend yet `addressType: IPv6` | Family mismatch | Align `addressType` and addresses |
| FQDN placed in EndpointSlice for kube-proxy | Dataplane does not resolve FQDN targets as expected | Use IP endpoints with a reconciler, or ExternalName/proxy |
| Client calls Service port 8080 instead of 80 | Confused backend port with Service port | Call Service DNS:80; keep ES backend:8080 |
| TCP connects yet returns HTTP 404 | Wrong path, Host header, or backend contract | Check URL, request headers, backend logs |
| HTTPS fails hostname verification | Service alias mismatches certificate/SNI | Align TLS hostnames or use an L7 TLS proxy |
| Reachable from VM yet fails from Pod | CNI egress/routing, source SNAT, NetworkPolicy | Test from client Pod, inspect flow logs and firewalls |
| Direct IP works from Pod yet ClusterIP fails | Service/EndpointSlice mapping or dataplane | Check Service ports, labels, conditions, CNI |
| `kubectl port-forward service` fails | Selectorless Service maps to no Pod | Use a client Pod; do not use API server as a proxy |
| `kubectl get endpoints` empty while EndpointSlice populated | Using manual EndpointSlices; legacy Endpoints API differs | Read EndpointSlices by `service-name` |
| Java client hits only one backend | Long-lived connections, pooling, DNS/affinity | Check per-backend metrics, pool settings, retries |
| Traffic still hits old VM after IP change | Conntrack/long-lived TCP, another stale slice | Inspect all EndpointSlices, drain, manage connection lifecycle |
| Service mixes VM and new Pod backends unexpectedly | Manual slices left behind after adding Service selector | Audit ownership/labels and migration plan |
| Health checker flaps `ready` true/false constantly | Tight timeouts or flaky dependency | Add backoff, hysteresis, health budgets, and alerts |
| Deleted Service yet EndpointSlice remains | Manual slice lacks `ownerReference`/cleanup policy | Delete specific slice and fix automation |
| `Forbidden` when patching EndpointSlice | RBAC/Admission policy | Use namespace-scoped ServiceAccount with minimal permissions |
| Service reaches external backend without security | Unapproved external IP, missing TLS/auth | Enforce destination allowlists, TLS, egress policies, audits |
| HPA scales Pods up and overloads VM | Service proxy does not rate-limit backend capacity | Add rate limits, circuit breakers, pool caps, load tests |
| External backend IP rotates frequently | DNS rotation/cloud lifecycle with static slice | Switch to ExternalName/proxy or IP-updating reconciler |

### 19.1. Avoid Unrelated Edits

Counterproductive reactions to avoid:

- **Scaling up Java client replicas** when the backend VM is unreachable: only generates more failing requests.
- **Bumping client CPU/memory limits** when the EndpointSlice IP is stale.
- **Opening Internet-wide egress** when only a route to a private subnet is missing.
- **Adding a dummy selector to the Service** just to make `port-forward` work: alters endpoints and drops traffic.
- **Setting every endpoint `ready=true`** to "have backends": sends traffic to dead hosts.
- **Disabling TLS certificate verification** on hostname mismatches: introduces security vulnerabilities.
- **Deleting all EndpointSlices in the namespace** to reset: breaks unrelated Services.

Inspect **the exact Service and owned EndpointSlices**, isolate the failing layer, and make the smallest targeted change.

## 20. Observability and Operational Runbook for External Backends

Long-lived selectorless Services require telemetry from both Kubernetes and external systems:

| Layer | Recommended Signals |
| --- | --- |
| Service | Name, namespace, ClusterIP, ports, spec changes, and ownership |
| EndpointSlice | Address list, ports, conditions, `managed-by`, update timestamps |
| Controller / health monitor | Health check results, reachable backend count, failed checks, reconcile errors |
| Client app | Request rate, error rate, timeouts, latency, circuit-breaker state |
| Backend VM | Listener, process health, logs, CPU/memory, saturation, TLS certificates |
| Network | VPC/VPN routes, firewall drops, SNAT source IP, TCP resets, RTT |
| Security | Audit logs of EndpointSlice writes, allowlist changes, auth/TLS failures |

### 20.1. Useful Alerts

Consider alerting when:

- A selectorless Service has **no valid EndpointSlices**.
- **`ready` endpoint count** drops to 0 or below minimum threshold.
- Backend latency or error rate breaches SLOs.
- EndpointSlice addresses drift from inventory/source of truth.
- The reconciler fails to reconcile within expected intervals.
- Endpoint IPs shift into unapproved CIDRs.
- Backend TLS certificates approach expiration.
- DNS/ClusterIP succeeds while business requests fail continuously.

**Never monitor Pod Ready alone**, because external VM backends have no Pod status in the cluster.

### 20.2. Summary Runbook When an External Backend Stops Responding

1. Confirm context, namespace, Service name, and failure start time.
2. Inspect the selectorless Service and EndpointSlices matching **`kubernetes.io/service-name`**.
3. Verify slice IPs, ports, conditions, `managed-by`, and owner.
4. Test from an authorized client Pod inside the namespace.
5. Check Service DNS, direct backend IP, and TLS/app contract layer by layer.
6. Verify backend VM health and flow logs with the network team.
7. If an IP is wrong, update the inventory/source of truth and reconcile EndpointSlices cleanly rather than ad-hoc live patching outside GitOps.
8. When draining, unmark Ready endpoints per plan and monitor remaining connections.
9. Verify Java client responses, logs, and error rates recover.
10. Document root cause, changes, and safeguards against stale endpoints.

### 20.3. Protections Needed in the Java Client

Even with a stable Service name, the Java client still needs:

- Bounded **connect timeouts** and **read/request timeouts**, never waiting indefinitely.
- **Bounded retries** on transient failures with exponential backoff and jitter.
- Circuit breakers to avoid overwhelming a degraded VM.
- Bounded connection pools with proper idle/keep-alive lifetimes.
- Idempotency for side-effecting requests (payments, notifications, writes).
- Standard TLS hostname verification and trust stores.
- Metrics labeled by Service/operation without logging tokens or sensitive payloads.
- Safe failover that neither duplicates transactions nor triggers retry storms when zero Ready endpoints remain.

Kubernetes Services do not supply these application-layer protections automatically.

## 21. Pre-Release Checklist for Selectorless Services

### API Structure

- [ ] Service **genuinely omits `spec.selector`** and has the right name/namespace.
- [ ] Service type, ClusterIP, and **`ports[].name/port/targetPort/protocol`** match the contract.
- [ ] EndpointSlice has **`kubernetes.io/service-name`** matching the Service name.
- [ ] EndpointSlice has its own **`endpointslice.kubernetes.io/managed-by`** and clear owner.
- [ ] EndpointSlice shares the Service's namespace and uses the right **`addressType`**.
- [ ] Endpoints use **real backend IPs**—no loopback, link-local, or other Services' ClusterIPs.
- [ ] EndpointSlice `ports.name/protocol/port` match the real listener.
- [ ] No unintended stale or duplicate EndpointSlices exist.

### Networking and Security

- [ ] Nodes/CNI have routes to the external backend subnet and return paths work.
- [ ] Firewalls/VPN/peering allow traffic for the right sources, destinations, and post-NAT source IPs.
- [ ] Egress NetworkPolicy works as expected under the CNI; no unverified security assumptions.
- [ ] TLS/SNI/hostname and authentication verified end-to-end.
- [ ] Write permissions for EndpointSlices/Services restricted by RBAC and admission policies.
- [ ] Backend IPs belong to approved allowlists, preventing unintended destinations.

### Operations and Change Management

- [ ] Health checker/controller maintains **`ready`** and handles VM outages.
- [ ] IP rotation, adding/removing endpoints, and anti-flapping mechanisms exist.
- [ ] Desired-state source, code review, audit, monitoring, and accountable owner exist.
- [ ] Client apps implement timeouts, retries, backoff, and circuit breakers.
- [ ] Draining and rollback plans exist for endpoint changes.
- [ ] Tested DNS/ClusterIP **from a client Pod**, not merely `kubectl get service`.
- [ ] Not relying on **`kubectl port-forward service`** for external backends.
- [ ] Alerts configured for zero Ready endpoints or unreachable VMs.
- [ ] Manual EndpointSlice cleanup/`ownerReference` policy defined.
- [ ] Migration plan to Pod-backed Services accounts for manual vs. automatic endpoints.

## 22. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Selectorless means the Service selects all Pods" | It selects zero Pods; EndpointSlices must be managed separately |
| "Having ClusterIP/DNS means healthy backends exist" | Valid endpoints and network reachability are still required |
| "Once a manual EndpointSlice is created, Kubernetes health-checks the VM" | Readiness and IPs must be updated by the manager |
| "Service port and endpoint port must match" | Service:80 can forward to endpoint:8080 |
| "`targetPort` makes Kubernetes discover the VM port" | `EndpointSlice.ports[].port` declares the backend port directly |
| "EndpointSlice only needs the same name as the Service" | Requires the **`kubernetes.io/service-name`** label and matching namespace |
| "`managed-by` can mimic the built-in controller" | Use a distinct label reflecting real ownership |
| "Service B's ClusterIP is a valid endpoint for Service A" | Never use Service virtual IPs as backend endpoints |
| "Backend IP can be `127.0.0.1` to hit the same node" | Loopback is invalid for shared cluster endpoints |
| "kube-proxy resolves EndpointSlice FQDNs like hostnames" | Never assume FQDN routing; use IPs or DNS-aware proxies |
| "Service DNS normally returns VM IPs directly" | Selectorless ClusterIP DNS normally returns ClusterIP |
| "ExternalName is identical to ClusterIP+EndpointSlice" | ExternalName is a DNS alias with no Service proxy path |
| "`kubectl port-forward service` works for every Service" | Selectorless Services lack Pod mappings; API server may reject it |
| "`kubectl get endpoints` is the sole source of truth" | Always inspect EndpointSlices |
| "Changing VM IP makes Kubernetes auto-update the slice" | Requires a custom controller or runbook |
| "`ready=true` proves the VM is healthy" | It is merely a declared condition |
| "Updating EndpointSlice breaks no old connections" | Conntrack/keep-alive may stay pinned to old backends |
| "Service proxy provides circuit breaking and HTTP retries" | Application or L7 proxy must implement these |
| "NetworkPolicy blocks all VM IPs by default" | Depends on CNI enforcement, egress rules, and NAT |
| "Adding a selector for migration deletes manual slices" | Manual slices must be explicitly managed/deleted |
| "Deleting the Service deletes all manual EndpointSlices" | Not guaranteed without `ownerReference` or cleanup logic |
| "Adding a VM endpoint creates a fixed canary split" | EndpointSlice is not a percentage canary router |

## 23. Self-Check Questions

1. When do you need a **selectorless Service** instead of a selector-based Pod Service?
2. Does a selectorless Service still get a ClusterIP and internal DNS?
3. Why does a selectorless Service ignore Ready Pods in the same namespace?
4. Which two labels on an EndpointSlice link it to a Service and identify its manager?
5. If Service **`legacy-payment`** exposes port 80 and the VM listens on 8080, what value must appear in **`EndpointSlice.ports[].port`**?
6. What goes wrong if **`addressType: IPv6`** is set for an IPv4 backend?
7. Why should you never use **another Service's ClusterIP** as an endpoint address?
8. Does kubelet automatically measure **`conditions.ready: true`** for an external endpoint?
9. When a VM shuts down while its slice still says `ready=true`, what do clients experience?
10. Why must you check bidirectional routing and SNAT/source IPs?
11. Does DNS for a selectorless ClusterIP Service normally return the ClusterIP or the VM IPs?
12. How does **`ExternalName`** differ from selectorless ClusterIP + EndpointSlice?
13. When calling HTTPS via a Service alias, why can TLS hostname/SNI fail?
14. Why is **`kubectl port-forward service`** not a reliable test for external endpoints?
15. Is the lab using a simulated Pod backend a true off-cluster endpoint? Which part is simulated?
16. If `backend-sim` Pod is recreated with a new Pod IP, does the manual EndpointSlice auto-update?
17. When Service DNS resolves yet requests time out, in what order should you check layers?
18. If direct IP works while Service ClusterIP fails, which labels/ports/conditions should you inspect?
19. Why are **`EndpointSlice` update** permissions security-sensitive?
20. How can a health controller update EndpointSlices without causing constant flapping?
21. When migrating from two legacy VMs to new Pod backends, why must manual slices be deleted in a controlled manner?
22. With a selectorless headless Service, how do DNS and client responsibilities differ from ClusterIP?
23. Should you use plain EndpointSlices to guarantee sending 10% of requests to a canary? Why or why not?
24. If a backend VM's IP changes frequently in DNS, what is better than an unmaintained manual IP list?
25. For long-term integration operations, which Kubernetes, backend, and network signals should you monitor?

**Key Takeaways:** **A selectorless Service maintains a stable name and ClusterIP without discovering Pods or external backends on its own.** You must create and manage **EndpointSlices** with accurate **`kubernetes.io/service-name`**, **`endpointslice.kubernetes.io/managed-by`**, backend IPs, and backend ports. When backends live outside Kubernetes, **readiness, IP rotation, health checking, routing/firewalls, TLS, and security** become the responsibility of your custom controller or integration team. Always verify **from a client Pod via Service DNS/ClusterIP**, cross-check EndpointSlices against actual VM health, and manage changes through desired-state sources rather than assuming a successful `kubectl apply` of the Service is enough.
