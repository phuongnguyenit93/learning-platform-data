# Managing Ports, Protocols, and Limitations of Transport-Layer Network Policies

A Kubernetes application may expose three ports serving three distinct purposes: an HTTP port for users, an internal gRPC port, and a metrics port for monitoring systems. **Not every Pod in the cluster should be able to connect to all three ports.** When multiple workloads and teams share infrastructure, network segmentation should be declared as policy rather than relying on the convention that “only trusted apps know the address.”

Kubernetes' `NetworkPolicy` object allows declaring **which Pods can communicate with which Pods, in which ingress/egress direction, and on which ports and protocols**. This is primarily a **network/transport-layer (L3/L4)** policy, not a firewall capable of understanding every application protocol. A rule allowing TCP port 8080 **does not know** whether an HTTP request is `GET /health` or `POST /admin/delete`; user authentication, path-based authorization, and payload inspection must be handled by appropriate components at the application layer.

In the **NetworkPolicy** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, this lesson connects network security with Pods, Deployments, Services, DNS, CNI, scheduling, RBAC, autoscaling, monitoring, and workload troubleshooting under **desired state and safe operational principles**.

After this lesson, you can:

- Understand accurately how `podSelector`, `policyTypes`, `ingress`, and `egress` determine isolated Pods.
- Distinguish **destination ports** in NetworkPolicy from Service ports, `targetPort`, and client ephemeral source ports.
- Write rules for **TCP, UDP, SCTP**, numeric ports, named ports, and `endPort` ranges when supported by the CNI.
- Interpret **OR across policies/rules**, selector **AND/OR** logic, and the meaning of empty lists.
- Design **DNS UDP/TCP 53** flows when applying egress default-deny, avoiding accidentally breaking name resolution for apps.
- Recognize key limitations: **L7 HTTP/TLS, FQDN, ICMP, `hostNetwork`, node paths, NAT/Service VIPs, dual-stack, and CNI dependencies**.
- Practice a **deny ingress → allow only one client on TCP 8080** policy while port 9090 and other clients remain blocked.
- Use checklists and **positive/negative** test procedures to verify policy enforcement rather than mistaking API apply for active security.

## 1. At which layer does NetworkPolicy control traffic?

A request from Pod A to an application in Pod B may traverse these layers:

```mermaid
flowchart LR
    A["Client Pod A"] --> E["A's egress policy"]
    E --> DNS["DNS / Service discovery"]
    DNS --> VIP["Service VIP / proxy (if any)"]
    VIP --> I["Pod B's ingress policy"]
    I --> TCP["TCP/UDP/SCTP socket in Pod B"]
    TCP --> APP["HTTP, gRPC, database, or app protocol"]
```

The path above is a **logical model**, not a fixed packet-filtering hook order across every CNI. Some dataplanes enforce policies before/after Service address translation or in eBPF rather than iptables. What matters for policy authors is: **you must check source, destination, protocol, destination port, and connection direction**.

### 1.1. L3/L4 differs from L7

| Aspect | Can standard NetworkPolicy express it directly? | Appropriate solution when more is needed |
| --- | --- | --- |
| Select Pods by labels | **Yes** | `podSelector`, `namespaceSelector` |
| Allow connections to CIDRs | **Yes** | `ipBlock`, note NAT/CNI caveats |
| Traffic direction into/out of Pods | **Yes** | `policyTypes: Ingress/Egress` |
| TCP/UDP/SCTP | **Yes in API**, enforcement depends on CNI/cluster | CNI supporting corresponding protocol |
| Numeric ports, named ports | **Yes** | `ports[].port` |
| Contiguous port ranges | **Yes** with `endPort` under support conditions | Check CNI and version |
| HTTP method/path/Host/header | **No** | Gateway, L7 proxy, service mesh, extended policies |
| URL, domain/FQDN for egress | **Not a feature of standard NetworkPolicy** | DNS-aware egress proxy/CNI extension |
| SNI/certificate identity | **No** | TLS/mTLS, identity-aware proxy, mesh |
| Request/s rate limits, HTTP quotas | **No** | Rate limiting at gateway/app |
| Block by app user/JWT/role | **No** | L7 authentication/authorization |
| ICMP type/code in standard policy | **No matching field** | Extended CNI policy or appropriate firewall |

**Scope summary:** Standard NetworkPolicy primarily determines **whether an L3/L4 connection is allowed**, while applications must still protect privileged operations and sensitive data themselves.

### 1.2. Policies require an enforcing CNI to take effect

The Kubernetes API server can accept a `NetworkPolicy` object even if the cluster **lacks a policy-enforcing network plugin**. NetworkPolicy does not automatically become a firewall simply by existing in etcd.

Verify from platform documentation:

- Does the running CNI support **ingress and egress policies**?
- Does it support **UDP, SCTP, named ports, `endPort`, and IPv6** in the current mode?
- Does NetworkPolicy apply to Pods with `hostNetwork`, tunnels, or node-local traffic?
- How do policies work across **Service ClusterIP, NodePort, LoadBalancer, overlay/eBPF, or NAT**?

**Do not test in production by intentionally cutting connections.** Use a lab namespace with defined sources/destinations and test both allowed and denied flows.

## 2. NetworkPolicy structure and Pod selection semantics

Example of an inbound policy:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: only-web-ingress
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
```

Interpretation:

1. Policy resides in namespace `shop`.
2. Applies only to **Pods labeled `app=checkout` in namespace `shop`**.
3. Isolates and specifies **Ingress** flows only for selected Pods.
4. Allows **TCP traffic to destination port 8080** from Pods with `role=frontend` in **the same namespace**.
5. Does not by default forbid egress of `checkout` Pods because this policy only has `policyTypes: [Ingress]`.
6. If another policy also selects the Pod and allows an additional flow, allowed flows are **unioned**, not vetoed by this policy.

### 2.1. Spec-level `podSelector` selects target Pods of the policy

```yaml
spec:
  podSelector: {}
```

In a NetworkPolicy belonging to namespace `shop`, `podSelector: {}` selects **all Pods in that namespace**. This is commonly used for ingress/egress default-deny.

Conversely:

```yaml
spec:
  podSelector:
    matchLabels:
      app: checkout
```

selects only Pods matching the label. If the label is wrong, a Pod intended to be protected may **not be selected by any policy**, leaving it non-isolated contrary to expectations.

**Distinction needed:** top-level `spec.podSelector` selects Pods **governed by the policy**; `ingress[].from[].podSelector` or `egress[].to[].podSelector` sets **peer conditions**.

### 2.2. `policyTypes` determines isolated directions

```yaml
policyTypes:
  - Ingress
  - Egress
```

When a policy selects a Pod with `Ingress` in `policyTypes`, the Pod becomes **ingress-isolated**: only inbound connections allowed by **at least one** applicable policy pass.

Likewise, `Egress` makes the Pod **egress-isolated**. For a connection between two Pods, if the source is egress-isolated **and** the destination is ingress-isolated, matching permissions are needed **on both sides**. Having an open path from the source does not mean the destination automatically allows it.

Always **declare `policyTypes` explicitly** so readers do not have to infer defaults from the presence of `egress`. When omitted, Kubernetes applies defaulting rules: `Ingress` is always included; `Egress` is added when egress rules exist.

### 2.3. No deny-then-allow ordering

Standard NetworkPolicy uses an **additive allow model**:

- There is no standard high-priority `deny` rule to veto another `allow`.
- There is no policy order like “apply policy A first, then policy B.”
- If a Pod is isolated, the **union of all allowed flows** across policies selecting the Pod determines which traffic passes.
- If a Pod is **not** selected by an isolating policy in a direction, traffic in that direction is unrestricted by standard NetworkPolicy by default.

Thus, applying a `default-deny` policy after an `allow-all-ingress` policy already selects the Pod **does not make allow-all disappear**. To narrow permissions, you must **remove/edit the overly permissive policy**, paying attention to ownership/GitOps.

## 3. Empty lists vs. empty rules: a huge difference

This category of syntax errors can turn a restrictive policy into an expansive one.

### 3.1. Deny all ingress for selected Pods

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
```

This policy has no ingress allow rules. If no other policy opens additional access, **all NetworkPolicy-governed inbound traffic to Pods in the namespace is blocked**, while egress is not isolated by this policy.

### 3.2. Deny all egress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-egress
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
```

Now Pods are not allowed by NetworkPolicy to send egress to any destination, **except exceptions/communication behaviors outside standard scope and CNI enforcement**. Pay special attention to DNS, control-plane dependencies, telemetry, and cloud services before applying.

### 3.3. A `{}` rule is not deny

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-all-ingress
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress:
    - {}
```

The `- {}` rule imposes no peer or port restrictions, so it **allows all ingress within NetworkPolicy scope** to selected Pods. It is completely different from `ingress: []`.

| Configuration | Meaning for the selected direction |
| --- | --- |
| `ingress: []` | No ingress allow rules |
| `ingress: - {}` | One rule allowing ingress from all peers on all supported ports/protocols |
| `egress: []` | No egress allow rules |
| `egress: - {}` | One rule allowing egress to all destinations on all supported ports/protocols |
| Omit `ports` in an allow rule | That rule does not restrict ports |
| `ports: []` in an allow rule | No port restriction, equivalent to omitting `ports` |
| Omit `from`/`to` in an allow rule | Does not restrict peers |

When reviewing manifests, inspect both **the list level** and **the list-item level**. A misplaced dash can invert the intent.

## 4. Port and protocol rules in `ports`

A `NetworkPolicyPort` has these fields:

```yaml
ports:
  - protocol: TCP
    port: 8080
```

Where:

- `protocol`: `TCP`, `UDP`, or `SCTP`; if omitted, defaults to **`TCP`**.
- `port`: **numeric port** (1–65535) or valid **port name**.
- `endPort`: **ending port number** of a contiguous range when `port` is numeric; inclusive of both endpoints.
- If a rule omits `ports`, it is unrestricted by port/protocol.

### 4.1. Allowing multiple ports, multiple protocols

Suppose a backend Pod opens:

- TCP 8080 for application HTTP.
- TCP 9090 for internal metrics.
- UDP 8125 for a hypothetical telemetry protocol.

A rule can list:

```yaml
ports:
  - protocol: TCP
    port: 8080
  - protocol: TCP
    port: 9090
  - protocol: UDP
    port: 8125
```

Each item allows **one destination protocol/port**; the same port number across TCP and UDP constitutes two distinct flows. `TCP/8080` **does not imply** `UDP/8080`.

**Important:** if the three ports have different sensitivity levels, do not group them in one rule from the same set of clients just for convenience. Use separate rules/policies matching each peer's identity/role.

### 4.2. Rules split by caller group and port

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8080
  - from:
      - podSelector:
          matchLabels:
            role: monitoring
    ports:
      - protocol: TCP
        port: 9090
```

Meaning of this pattern:

- `role=frontend` can reach TCP/8080.
- `role=monitoring` can reach TCP/9090.
- Not every caller can reach both ports.

If a Pod carries **both matching labels**, or another policy expands access, the Pod may be permitted on both ports. Read the **union of permissions across all policies**, not just a single YAML.

## 5. TCP, UDP, and SCTP: similarities and differences

### 5.1. TCP

TCP is a connection-oriented protocol commonly used for HTTP/HTTPS, gRPC, PostgreSQL, Redis, and many other services. Example:

```yaml
ports:
  - protocol: TCP
    port: 5432
```

This policy allows **TCP connections to destination port 5432** for selected peers; **it does not mean PostgreSQL has TLS, authentication, or data authorization enabled**.

Return traffic for an already allowed connection is usually handled by the CNI via connection state tracking. You do not need to create a rule “opening all random source ports” for every TCP response, though enforcement must be verified when using special protocols/tunnels.

### 5.2. UDP

UDP is used for DNS, certain telemetry, QUIC/HTTP/3, streaming, or custom application protocols.

```yaml
ports:
  - protocol: UDP
    port: 53
```

Allowing UDP/53 does not guarantee names resolve: you also need the **right DNS target**, healthy DNS service/pods, and return path. Some DNS queries may use **TCP/53** (e.g., large payloads, fallback, zone operations, or depending on resolver), so DNS egress designs typically account for **both UDP and TCP port 53**.

For connectionless UDP without a TCP handshake, successfully sending a datagram **does not prove the server received and processed it**; tests must verify responses or metrics on the destination side.

### 5.3. SCTP

SCTP is a transport protocol used in telecommunications and specialized applications. Kubernetes NetworkPolicy API supports `SCTP`:

```yaml
ports:
  - protocol: SCTP
    port: 5000
```

However, **not every CNI, kernel, node image, cloud firewall, or load balancer supports SCTP**. API acceptance does not prove SCTP datapaths will be filtered or forwarded properly. Confirm the feature on **your current cluster and dataplane**, then test with authorized SCTP clients/servers.

### 5.4. Other protocols outside the `protocol` field

Standard `NetworkPolicyPort.protocol` **has no `ICMP`, `ICMPv6`, or `ANY` values**. If you need policies by ICMP type/code, GRE, ESP, ARP, or special protocols, standard NetworkPolicy lacks a complete model for that requirement.

Some CNIs offer extensions for ICMP/FQDN/L7, but extensions are **implementation-specific** and cannot be assumed across every cluster. How non-TCP/UDP/SCTP traffic is handled under an isolating policy can depend on the plugin; **do not use ping success/failure as sole evidence of HTTP policy**.

## 6. Numeric ports, named ports, and `endPort`

### 6.1. Numeric ports

Example:

```yaml
ingress:
  - ports:
      - protocol: TCP
        port: 8080
```

Here, port refers to the **destination port on incoming connections to the Pod**, not the random ephemeral source port the client uses to open a TCP connection.

### 6.2. Named ports

A Pod container can declare:

```yaml
containers:
  - name: api
    image: registry.example.com/team/api:1.0.0
    ports:
      - name: web
        containerPort: 8080
        protocol: TCP
```

An ingress policy can reference:

```yaml
ports:
  - protocol: TCP
    port: web
```

`web` is resolved as the matching port name on **target Pods protected by the policy**. The benefit is that if the name `web` stays constant while the container port changes legitimately, the rule can keep using the name instead of hardcoding a number, provided the CNI enforces named ports properly.

**Do not confuse:** `port: web` in NetworkPolicy does not mean “allow all connections to a Service named `web`.” This is the **container port name**, not a Service name. In the lab manifest, named port `web` corresponds to **TCP/8080** on the receiving container.

For **egress named ports**, resolution typically ties to **target Pods**. Connections to out-of-cluster IPs or `ipBlock` lack clear target Pod/port names and may not behave as expected; use **numeric ports** when allowing egress to external endpoints.

### 6.3. Port ranges with `endPort`

Suppose a real application exposes three consecutive TCP ports:

```yaml
ports:
  - protocol: TCP
    port: 8080
    endPort: 8082
```

The rule describes ports **8080, 8081, and 8082**, inclusive of both ends. You don't need three separate rule items if the CNI supports `endPort`.

Key rules:

1. `endPort` is an **integer greater than or equal to `port`**.
2. `port` **must be a numeric port** when using `endPort`; do not use `port: web` with `endPort`.
3. Stay within the valid port range 1–65535.
4. `endPort` expands only the **numeric port range**, not across protocols or peers.
5. **API/server support does not mean the CNI enforces `endPort`**; check your plugin before production.

**Do not open wide ranges like 1–65535 just for “easy configuration.”** The wider the port set, the larger the attack surface, especially if processes change or a new container accidentally listens on an unreviewed port.

## 7. Service `port`, `targetPort`, and the port evaluated by NetworkPolicy

This is a frequent source of bugs when an application is exposed by a Service on a different port than the Pod's actual port.

Suppose:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
spec:
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
```

The backend actually listens on **TCP/8080**; clients call `http://orders:80`. The Service dataplane forwards connections to Pod endpoints with destination port **8080**.

Because NetworkPolicy applies to **connections reaching Pods**, the ingress rule normally needs to allow **container destination port 8080**, not Service port 80:

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8080
```

Or use `port: web` if the backend Pod declares named container port `web=8080`.

### 7.1. Port mapping table

| Property | Example | Where does it apply? |
| --- | --- | --- |
| Client URL | `http://orders:80` | Client connects to Service DNS/VIP port 80 |
| `Service.spec.ports[].port` | `80` | Frontend port of the Service |
| `Service.spec.ports[].targetPort` | `8080` or `web` | Pod endpoint port receiving traffic |
| `Pod.spec.containers[].ports[].containerPort` | `8080` | Container port declaration; does not open a socket by itself |
| `NetworkPolicy.ingress[].ports[].port` | `8080` or `web` | Allowed destination port to the Pod |
| Client TCP source port | e.g. `49152` | Ephemeral port picked by client, **not a port to open in ingress rules** |

**Note on NAT timing:** destination IPs and evaluation of egress `ipBlock`/Service VIPs can differ across CNIs/dataplanes. The table above describes the general meaning of **ingress destination port at the Pod**, not an absolute rule for iptables/eBPF/NAT ordering across every platform.

### 7.2. Container port declaration does not replace listening

`containerPort: 8080` is merely helpful metadata for naming, Services, and tooling. The application must actually bind a socket to the right address/port. A Pod whose port is allowed by policy can still return **connection refused** if no process is listening; that is a different failure from packets dropped by policy.

### 7.3. Do not use port-forward to prove NetworkPolicy

`kubectl port-forward` goes through API server/kubelet/tunneling mechanisms rather than normal client-Pod traffic through the CNI. A successful `port-forward` **does not confirm** NetworkPolicy on the **Pod A → Service/Pod B** path allows connections.

To verify, run the client inside a separate test Pod and send real TCP/UDP traffic in the cluster.

## 8. Restricting peers by Pod, namespace, and CIDR

A `from` (ingress) or `to` (egress) rule can combine:

- `podSelector`: selects Pods by label.
- `namespaceSelector`: selects namespaces by label.
- `ipBlock`: selects IPs/CIDRs, optionally with `except`.

### 8.1. Pods in the same namespace only

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8080
```

When only `podSelector` is in `from` without `namespaceSelector`, it selects Pods **in the same namespace as the NetworkPolicy**.

### 8.2. Combining `namespaceSelector` **and** `podSelector`: AND

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            networking.example.com/team: shop
        podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8080
```

**Both selectors in the same peer element** means the Pod must both have `role=frontend` **and** be in a namespace carrying `networking.example.com/team=shop`.

### 8.3. Two peer elements: OR

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            networking.example.com/team: shop
      - podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8080
```

Two elements in the `from` list mean:

- **All Pods** in namespaces with `team=shop` **OR**
- `role=frontend` Pods in **the current namespace**.

It is **broader** than the AND example. **A single `-` dash in a different position can drastically alter the trust boundary.**

### 8.4. Restricting by IP/CIDR

```yaml
egress:
  - to:
      - ipBlock:
          cidr: 198.51.100.0/24
          except:
            - 198.51.100.128/25
    ports:
      - protocol: TCP
        port: 443
```

These are **documentation addresses**, not a production allowlist. The illustrative rule allows TCP/443 to the portion of `198.51.100.0/24` **not belonging to** `198.51.100.128/25`.

Points to remember:

- `except` only excludes **subranges** of `cidr`, not a cluster-wide deny rule.
- `ipBlock` fits when defining **external destination** ranges with stable meaningful addresses; avoid using it to verify identities of Pods whose IPs change.
- On networks with NAT/Service VIPs, **address translation timing** and how the CNI recognizes `ipBlock` can vary by platform.
- `namespaceSelector`/`podSelector` are generally better than hardcoded IPs for traffic between Kubernetes workloads.

### 8.5. Confusing labels with security identity

A policy using `role: frontend` only forms a real boundary if **not every user can edit labels to claim that role**. Someone with permission to create arbitrary Pods in the namespace or patch Pod/namespace labels can make a Pod match the selector without proper admission/ownership controls.

Label-based NetworkPolicy does not replace Kubernetes RBAC, admission, and application identity management. For sensitive multi-tenant requirements, identify **who has permission to modify labels that grant network access**.

## 9. Egress default-deny and the DNS problem

A workload blocked from all egress also cannot arbitrarily connect to **DNS servers** to look up Service addresses, unless the CNI has an exception or another rule opens the flow.

### 9.1. Why must DNS be allowed?

Client executes:

```text
GET http://orders.shop.svc.cluster.local:80/
          │
          ├── DNS query to CoreDNS or NodeLocal DNSCache
          │
          └── TCP connection to Service/backend Pod
```

Two distinct flows:

1. DNS client → DNS server, typically UDP/53, sometimes TCP/53.
2. Client → backend application, e.g., TCP/8080 or corresponding frontend Service port.

Allowing TCP/8080 to the backend Pod **does not automatically allow DNS/53**. If DNS is blocked, `curl http://orders` fails unable to resolve the name, easily mistaken for an inactive Service.

### 9.2. Example opening DNS only to verified labeled CoreDNS

Suppose the cluster runs CoreDNS Pods in a namespace with standard label `kubernetes.io/metadata.name=kube-system` and CoreDNS Pods carry `k8s-app=kube-dns`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns-egress
spec:
  podSelector:
    matchLabels:
      app: api-client
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

This is a **pattern dependent on real labels**:

- Not every cluster uses `k8s-app=kube-dns`.
- DNS may run via **NodeLocal DNSCache** at a node-local/`hostNetwork` address, and NetworkPolicy handling for that flow can differ.
- Some systems use DNS proxies/CNI DNS policies or resolvers outside namespace `kube-system`.
- DNS Service VIPs and NAT paths can alter endpoint filtering depending on the implementation.

**Do not apply the template verbatim before checking DNS architecture/labels with granted read permissions.** Verify the actual flow to the Pod's DNS server and write the corresponding policy, instead of opening `UDP/53` to the entire Internet for convenience.

### 9.3. Allowing DNS does not mean every domain is allowed

The policy above lets the client query the DNS server; **it does not determine which FQDNs are valid**. Standard NetworkPolicy has no “`to: example.com`” field.

If the business requirement is “only allow connecting to the `payments.example.com` API over HTTPS,” consider **CNI FQDN-aware policies**, egress proxies, service meshes, or managed application gateways, including DNS caching, IP rotation, CDNs, SNI, and HTTP Host considerations. **Do not allow all TCP/443** and call that domain control.

### 9.4. Connections need both sides to allow

For example, Pod A in namespace `client` is Egress-isolated, Pod B in `server` is Ingress-isolated:

```text
Client A → TCP/8080 → Server B
     │                     │
     └─ Egress allow?      └─ Ingress allow?

           Both must allow if both are isolated.
```

One side allowing cannot compensate for the other side blocking. Read all policies selecting **the source Pod** and **the destination Pod**, not just policies in the server's namespace.

## 10. Important limitations of standard NetworkPolicy

### 10.1. Does not directly control HTTP/gRPC methods, paths, and headers

```text
TCP/8080 allowed
 ├── GET /health
 ├── GET /orders
 ├── POST /orders
 └── DELETE /admin/accounts
```

NetworkPolicy does not distinguish these four requests if they use the same **peer addresses, port, and protocol**. To authorize endpoints, use authentication/authorization in the application or an API gateway/service mesh with appropriate L7 policies.

### 10.2. Does not verify TLS identities or JWTs

Allowing TCP/443 **does not mean** the certificate is valid, the client is authenticated, or the user is allowed to read data. TLS handshakes, certificate SAN/SNI, mTLS, and JWT/role authorization all require solutions at other layers.

### 10.3. No priority denies or rule ordering

You cannot write a standard NetworkPolicy like “deny all ingress but override with another allow of higher priority” in a firewall-priority model. The rule is the **union of allows**. A misconfigured permissive policy still opens flows even while default-deny remains.

### 10.4. ICMP and non-TCP/UDP/SCTP packets

NetworkPolicy v1 has no `protocol: ICMP` rule or ICMP type/code policies. Behavior for ICMP, ARP, certain node traffic, and special protocols depends on the CNI/kernel; do not deduce “ping failed means HTTP is blocked” or vice versa.

### 10.5. `hostNetwork`, node-local, and system traffic

Certain special sources/destinations are not protected identically to **regular Pod-to-Pod traffic**:

- `hostNetwork: true` Pods share the node's network namespace; the CNI may apply policy differently or not distinguish peers like separate Pods.
- Direct traffic from/to **the node running the Pod** has standard/platform-dependent exceptions and behaviors; NetworkPolicy does not replace host firewalls.
- Kubelet probes, node-local DNS, CNI agents, CSI, API server, mesh sidecars, or cloud metadata endpoints may traverse different paths.
- NetworkPolicy does not replace security groups, VPC firewalls, node firewalls, Kubernetes RBAC, or runtime isolation.

**Do not design host/node security boundaries solely with standard NetworkPolicy**. Read platform policies and test the exact flows you need to protect.

### 10.6. Evaluation before/after NAT is not guaranteed identical across all CNIs

Some connection paths to Service VIP, NodePort, or LoadBalancer go through DNAT/SNAT. If an `ipBlock` relies on the IP seen by the policy implementation **after address translation**, the rule may fail to match the original IP range; another implementation may behave differently.

In production, when filtering by external CIDR or Service IP, verify the **exact CNI/dataplane in use** and test results. Prefer Pod/namespace selectors for internal traffic where suitable.

### 10.7. IPv4, IPv6, and dual-stack

A policy using `ipBlock.cidr: 10.0.0.0/8` describes only IPv4. When Pods have IPv6, check corresponding IPv6 CIDRs/policy behavior; do not leave the IPv6 path accidentally unmonitored.

`podSelector`/`namespaceSelector` select workloads independently of specific IPs, yet **the CNI must still support and enforce NetworkPolicy for IPv6**. Run separate IPv4 and IPv6 tests on dual-stack clusters.

### 10.8. Policies do not fix application misconfiguration

If the backend is not opening a socket, Pods are NotReady, Service selector is wrong, EndpointSlice is empty, or DNS is broken, creating an allow-all policy may **solve nothing** while making the system less secure.

Always diagnose in order: **address/selector → endpoint → DNS → Pod listening → NetworkPolicy/CNI → TLS/HTTP/application**.

## 11. Hands-on: isolating TCP/8080, blocking TCP/9090 and unauthorized clients

This lab creates a backend serving **two TCP ports** and two clients in a dedicated namespace:

- `policy-web`: a single-Pod Deployment, demo HTTP app listening on `8080` (“web” port) and `9090` (mock “admin” port).
- `web-l4`: ClusterIP Service mapping `port 80 → targetPort 8080` and `port 9090 → targetPort 9090`.
- `policy-approved`: client Pod labeled `role=approved-client`.
- `policy-other`: client Pod labeled `role=other-client`.
- `deny-web-ingress`: policy blocking all ingress to the backend Pod.
- `allow-approved-web`: policy opening **TCP 8080** for the client labeled `approved-client`.

Expected verification matrix:

| Stage | Client | TCP to Service `:80` → Pod 8080 | TCP to Service `:9090` → Pod 9090 |
| --- | --- | --- | --- |
| Before applying NetworkPolicy | Approved | Can connect | Can connect |
| Before applying NetworkPolicy | Other | Can connect | Can connect |
| After `deny-web-ingress` | Approved | Blocked | Blocked |
| After `deny-web-ingress` | Other | Blocked | Blocked |
| After adding `allow-approved-web` | Approved | **Allowed** | Blocked |
| After adding `allow-approved-web` | Other | Blocked | Blocked |

This is the **target outcome on a properly enforcing CNI**. If the plugin lacks policy support, this table will not necessarily hold. “Blocked” may manifest as timeout/drop; some dataplanes fail fast, so do not rely on a single exact error message.

### 11.1. Conditions and safety limits

You need:

- A cluster/sandbox permitting creation of namespaces, Pods, Deployments, Services, and NetworkPolicies.
- A CNI confirmed to **enforce ingress NetworkPolicy**.
- Permissions to view Pods/EndpointSlices/Events and `pods/exec` in the lab namespace for testing.
- Nodes able to pull `busybox:1.36`.

The lab does **not** alter the CNI, touch iptables/eBPF/node firewalls, or generate heavy load. Do not run inside a namespace serving real users.

### 11.2. Dedicated namespace and required permissions

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace np-l4-lab

kubectl auth can-i create deployments.apps -n np-l4-lab
kubectl auth can-i create services -n np-l4-lab
kubectl auth can-i create pods -n np-l4-lab
kubectl auth can-i create networkpolicies.networking.k8s.io -n np-l4-lab
kubectl auth can-i create pods/exec -n np-l4-lab
```

If the namespace already exists or belongs to another team, choose an authorized dedicated name and replace it consistently in commands. **Do not create a `cluster-admin` RoleBinding to “bypass” cluster limits**.

### 11.3. Creating `np-workloads.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: policy-web
  labels:
    app: policy-web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: policy-web
  template:
    metadata:
      labels:
        app: policy-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        fsGroup: 10001
      containers:
        - name: web
          image: busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-ec"]
          args:
            - |
              printf 'hello-from-policy-web\n' > /tmp/index.html
              httpd -p 8080 -h /tmp
              exec httpd -f -p 9090 -h /tmp
          ports:
            - name: web
              containerPort: 8080
              protocol: TCP
            - name: admin
              containerPort: 9090
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: web
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 20m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          volumeMounts:
            - name: web-root
              mountPath: /tmp
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: web-root
          emptyDir:
            sizeLimit: 16Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web-l4
spec:
  type: ClusterIP
  selector:
    app: policy-web
  ports:
    - name: web
      port: 80
      targetPort: web
      protocol: TCP
    - name: admin
      port: 9090
      targetPort: admin
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: policy-approved
  labels:
    role: approved-client
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: toolbox
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: policy-other
  labels:
    role: other-client
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: toolbox
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Lab design notes:**

1. BusyBox `httpd` serves the same demo content on ports 8080 and 9090; no sensitive info.
2. The `Service` forwards `80 → 8080` to verify the policy must target **the Pod's actual port**.
3. `fsGroup` and `emptyDir` provide `/tmp` for the non-root container to write HTML; no `hostPath`.
4. The two clients differ only by **role label**, with no ServiceAccount API tokens; labels simulate policy matching, **not unforgeable security identities**.
5. If the cluster has additional admission controls, Pods may be mutated/defaulted for resources or policies; read the live Pod to verify.

### 11.4. Dry-run, apply, and policy-free baseline

```bash
kubectl -n np-l4-lab apply --dry-run=server -f np-workloads.yaml
kubectl -n np-l4-lab apply -f np-workloads.yaml

kubectl -n np-l4-lab rollout status deployment/policy-web --timeout=180s
kubectl -n np-l4-lab wait --for=condition=Ready pod/policy-approved --timeout=120s
kubectl -n np-l4-lab wait --for=condition=Ready pod/policy-other --timeout=120s

kubectl -n np-l4-lab get deployment,pods,services -o wide
kubectl -n np-l4-lab get endpointslices \
  -l kubernetes.io/service-name=web-l4 -o yaml
```

When **no other NetworkPolicy selects the lab Pods**, test connections from both clients to both ports:

```bash
kubectl -n np-l4-lab exec pod/policy-approved -- \
  wget -T 3 -t 1 -qO- http://web-l4:80/

kubectl -n np-l4-lab exec pod/policy-approved -- \
  wget -T 3 -t 1 -qO- http://web-l4:9090/

kubectl -n np-l4-lab exec pod/policy-other -- \
  wget -T 3 -t 1 -qO- http://web-l4:80/

kubectl -n np-l4-lab exec pod/policy-other -- \
  wget -T 3 -t 1 -qO- http://web-l4:9090/
```

Successful HTTP responses normally return:

```text
hello-from-policy-web
```

This is an **expected result**, not output from an already-run cluster. If any of the four baseline checks fail, **stop and fix the cause** (DNS, EndpointSlice, image, Pod Ready, CNI, another policy) before adding a deny policy; otherwise, you cannot prove NetworkPolicy caused the block.

### 11.5. Applying `deny-web-ingress`

Save `np-deny.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-web-ingress
spec:
  podSelector:
    matchLabels:
      app: policy-web
  policyTypes:
    - Ingress
  ingress: []
```

Create policy:

```bash
kubectl -n np-l4-lab apply --dry-run=server -f np-deny.yaml
kubectl -n np-l4-lab apply -f np-deny.yaml
kubectl -n np-l4-lab get networkpolicies
kubectl -n np-l4-lab describe networkpolicy deny-web-ingress
```

Now repeat **the same measurements**:

```bash
kubectl -n np-l4-lab exec pod/policy-approved -- \
  wget -T 3 -t 1 -qO- http://web-l4:80/

kubectl -n np-l4-lab exec pod/policy-other -- \
  wget -T 3 -t 1 -qO- http://web-l4:80/
```

If the CNI enforces the policy and no other permissive rules exist, TCP ingress connections to `policy-web` from client Pods will be **rejected or time out**. Test after the policy has converged; do not hardcode expectations to one exact `wget` error string.

**Do not judge solely from `readinessProbe`:** kubelet may run readiness checks from the node via a special traffic path handled differently by NetworkPolicy. A Pod staying Ready while normal client Pods cannot connect is entirely possible.

### 11.6. Allowing only the approved client to TCP 8080

Save `np-allow.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-approved-web
spec:
  podSelector:
    matchLabels:
      app: policy-web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: approved-client
      ports:
        - protocol: TCP
          port: web
```

**`port: web` is TCP port 8080 declared on the backend Pod container**, not Service port 80. Label `approved-client` is meaningful only for Pods in the lab namespace.

Apply:

```bash
kubectl -n np-l4-lab apply --dry-run=server -f np-allow.yaml
kubectl -n np-l4-lab apply -f np-allow.yaml
kubectl -n np-l4-lab get networkpolicies
kubectl -n np-l4-lab describe networkpolicy allow-approved-web
```

Test the full matrix:

```bash
# Allowed: approved client → Service:80 → Pod:8080
kubectl -n np-l4-lab exec pod/policy-approved -- \
  wget -T 3 -t 1 -qO- http://web-l4:80/

# Blocked: approved client → Service:9090 → Pod:9090
kubectl -n np-l4-lab exec pod/policy-approved -- \
  wget -T 3 -t 1 -qO- http://web-l4:9090/

# Blocked: other client → Service:80 → Pod:8080
kubectl -n np-l4-lab exec pod/policy-other -- \
  wget -T 3 -t 1 -qO- http://web-l4:80/

# Blocked: other client → Service:9090 → Pod:9090
kubectl -n np-l4-lab exec pod/policy-other -- \
  wget -T 3 -t 1 -qO- http://web-l4:9090/
```

In a lab environment with a CNI supporting NetworkPolicy/named ports and no other permissive policies, the expected result is **only the first test returns the demo HTML content**. If port 9090 still passes, check all policies selecting the target Pod and CNI enforcement support; the default-deny policy still exists, yet **does not veto another allow**.

### 11.7. Testing numeric port instead of named port

If the CNI does not support named ports as expected, check capabilities first. You can edit the lab's `np-allow.yaml` from:

```yaml
ports:
  - protocol: TCP
    port: web
```

to:

```yaml
ports:
  - protocol: TCP
    port: 8080
```

Then re-apply the updated policy, wait for convergence, and re-test the matrix. **Do not make this change a default security workaround** before identifying why the named port failed: the cause might also be client DNS, CNI, or selectors.

### 11.8. Cleaning up the lab in order

Only inside the namespace you own:

```bash
kubectl -n np-l4-lab delete -f np-allow.yaml
kubectl -n np-l4-lab delete -f np-deny.yaml
kubectl -n np-l4-lab delete -f np-workloads.yaml
```

Delete the namespace only if you created it yourself and confirmed it holds no resources belonging to others:

```bash
kubectl delete namespace np-l4-lab
```

**Do not use `delete networkpolicy --all` in a shared namespace**, as it can strip network boundaries not belonging to the exercise.

## 12. Controlled expansion: Egress and multiple port types

The main lab applied only **Ingress** to the server Pod. Production commonly also needs Egress, though policies must be written purposefully by dependency.

### 12.1. Allowing a client only to the application backend

Suppose client `role=approved-client` needs to reach Pod `app=policy-web` on TCP/8080:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: client-egress-web-only
spec:
  podSelector:
    matchLabels:
      role: approved-client
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: policy-web
      ports:
        - protocol: TCP
          port: 8080
```

**Do not apply this manifest on its own and expect URL `http://web-l4` to still resolve**, because it **has not opened DNS egress yet**. To use Service names, add a DNS rule matching your real DNS architecture (section 9) or verify by Pod IP only inside the lab.

### 12.2. Do not open all UDP when only DNS is needed

Common mistake:

```yaml
egress:
  - ports:
      - protocol: UDP
```

In an allow rule like the one above, without `port` and without `to`, the meaning is **allow UDP to every destination and every UDP port**, not DNS alone. Specify the exact **DNS peer + UDP/53 and TCP/53** matching your system; do not use an “any UDP” rule.

### 12.3. Testing `endPort` with approved tests

If an app needs TCP/8100–8110, candidate policy:

```yaml
ports:
  - protocol: TCP
    port: 8100
    endPort: 8110
```

In a test environment, have a **real server listening** on the start, middle, and end ports, plus a port **outside the range**, to run both positive and negative tests. Without a listening process, `connection refused` does not prove NetworkPolicy blocked it.

If the CNI does not support `endPort`, consider listing each needed port individually instead of leaving an unenforced range while thinking it is protected.

### 12.4. UDP and SCTP require their own test tools

`wget`/`curl` default to testing HTTP over TCP, **not UDP or SCTP**. To test UDP, you need a responding app or a receiver with logs/metrics proving datagrams arrived; for SCTP, you need SCTP client/server tools along with node and CNI support. Do not use a successful TCP command to confirm UDP/SCTP policies.

## 13. Network diagnostic process when policy misbehaves

### 13.1. Read objects and application state first

```bash
kubectl config current-context
kubectl -n np-l4-lab get pods -o wide --show-labels
kubectl -n np-l4-lab get services,networkpolicies -o wide
kubectl -n np-l4-lab get deployments

kubectl -n np-l4-lab get endpointslices \
  -l kubernetes.io/service-name=web-l4 -o yaml

kubectl -n np-l4-lab get networkpolicy deny-web-ingress -o yaml
kubectl -n np-l4-lab get networkpolicy allow-approved-web -o yaml
kubectl -n np-l4-lab get events \
  --sort-by=.metadata.creationTimestamp
```

This data verifies **Pod labels**, Service selectors/ports, Ready EndpointSlices, and policy YAML stored by the API server. Kubernetes Events typically **do not record every packet dropped by NetworkPolicy**, so the absence of `Event Denied` does not prove traffic is allowed.

### 13.2. Diagnosing from the client Pod

```bash
# DNS: does the Service name resolve?
kubectl -n np-l4-lab exec pod/policy-approved -- \
  nslookup web-l4

# Does connecting to the serving HTTP port respond?
kubectl -n np-l4-lab exec pod/policy-approved -- \
  wget -T 3 -t 1 -qO- http://web-l4:80/

# Other ports must be verified separately
kubectl -n np-l4-lab exec pod/policy-approved -- \
  wget -T 3 -t 1 -qO- http://web-l4:9090/
```

If name resolution fails, do not immediately edit `ingress` on the server Pod: **DNS queries originate from the client** and may be blocked by client egress policies or DNS/NodeLocal DNSCache errors.

If DNS is fine, check Service port/`targetPort`, Pod readiness, source egress rules, target ingress rules, and only then inspect CNI flow logs or dataplane with appropriate permissions.

### 13.3. Distinguishing symptoms

| Symptom | Possible cause | How to differentiate |
| --- | --- | --- |
| DNS fails to resolve Service | CoreDNS/NodeLocal error, DNS egress blocked, wrong namespace | `nslookup` and inspect DNS flow |
| `connection refused` | No listening process, wrong Pod/port, dataplane actively rejects | Check backend socket/logs and baseline command |
| TCP timeout | NetworkPolicy drop, route/CNI/firewall, node pressure, hung backend | Compare allowed/denied matrix and flow logs |
| One client succeeds, another fails | Selector/namespace labels, egress/ingress rules, app identity | Compare Pod labels and effective policies |
| TCP/8080 works, TCP/9090 fails | May be right port rule, or 9090 isn't listening | Test 9090 **before applying policy** to prove listener works |
| Every client enters after default-deny | CNI lacks enforcement, policy misses Pod, another allow policy, host bypass | Check selectors, all policies, and plugin support |
| Service has endpoints yet traffic fails | NetworkPolicy, app port, CNI, NAT, DNS cache | Service/EndpointSlice and Pod-IP tests |
| One namespace works, another is blocked | `namespaceSelector`, labels, or other policies | Check namespace labels and peer list AND/OR |
| `ICMP ping` works while HTTP blocked | ICMP doesn't follow the same TCP rules or CNI handles differently | Test exact TCP/port, don't infer from ping |
| IPv4 works, IPv6 fails | CNI IPv6 policy/routing, backend bind, `EndpointSlice.addressType` | Test each family, logs/router |
| Fails only via NodePort/LoadBalancer | NAT/SNAT, node/network security groups, source IP preservation | Compare Pod-to-Pod vs. external LB paths |

### 13.4. Steps to troubleshoot without blindly widening permissions

1. Confirm whether the policy **selects the right Pods**.
2. Confirm `Ingress`/`Egress` directions and all policies that could grant access.
3. Check **peer selectors**: same-namespace, cross-namespace AND, OR elements, IP CIDRs.
4. Check **protocol and actual destination port**, especially when Service `port != targetPort`.
5. If DNS fails, inspect client DNS egress policies and CoreDNS/NodeLocal architecture.
6. Check API resources, EndpointSlice, Pod readiness, and listening sockets.
7. Verify the CNI has **NetworkPolicy enforcement** for the right protocol/feature type.
8. Only after pinpointing the gap, apply minimal policy edits via GitOps/CI and re-run the positive/negative matrix.

Do not react by applying `ingress: - {}` or `egress: - {}` in production without understanding the consequences, as that **opens the entire corresponding direction**.

## 14. Security boundaries: NetworkPolicy and complementary tools

### 14.1. RBAC and policy governance permissions

Anyone with `create/patch/delete networkpolicies` permissions in a namespace can alter network segmentation within policy capabilities. Anyone permitted to change Pod labels, namespace labels, or controller Pod templates can also affect which objects are selected.

| Permission | Risk | Mitigation |
| --- | --- | --- |
| `patch networkpolicies` | Self-open non-standard ingress/egress | Review, GitOps, admission, and audit |
| `delete networkpolicies` | Lose isolation protecting Pods | Restrict permissions and alert on deletions |
| `create pods` with arbitrary labels | Self-assign “allowed” label to match peer selector | Admission, namespace/tenant isolation, identity policy |
| `patch pods` or edit Deployment template | Alter labels/ports causing policy mismatch | Govern workload source of truth |
| `patch namespaces` | Self-edit labels used as `namespaceSelector` | Platform owns approved labels |
| Modify CNI/dataplane/host firewall | Can impact cluster-wide enforcement | Minimal platform privileges, change control |

RBAC does not replace NetworkPolicy and vice versa. For Pods using Secrets, NetworkPolicy also **does not prevent a process already granted credentials from reading values from filesystem/env**; govern Secret access and workload creation permissions.

### 14.2. L7 security and zero trust

NetworkPolicy is one layer of **defense in depth**:

```text
RBAC/admission:   Who can create Pods/policies/routes?
NetworkPolicy:    Which Pod/namespace connects to which port?
TLS/mTLS:         Is the connection encrypted / peer identity verified?
L7 authz:         Which user/service may call which method/path?
Rate limiting:    Are request bursts throttled?
Audit/telemetry:  Are wrong, denied, or anomalous accesses detected?
```

In a true zero-trust model, **IP addresses and labels are not the sole security identity**. Use identity-aware policies or mTLS when applications require peer authentication, and authorize data at the application layer.

### 14.3. Kubernetes NetworkPolicy is not an external cluster firewall

NetworkPolicy does not replace:

- Cloud security groups, VPC ACLs, host firewalls.
- WAF/API Gateways protecting HTTP/TLS.
- Egress gateways/NAT/FQDN filtering.
- Intrusion detection systems or node management networks.
- Service meshes and admission when identity/HTTP control is needed.

Conversely, external firewalls do not automatically understand Kubernetes Pod labels or accurately control east-west Pod-to-Pod traffic.

## 15. Checklist for deploying transport-layer policies in production

1. **Confirm CNI enforcement support:** ingress, egress, named ports, `endPort`, UDP/SCTP, and IPv6 in the running mode.
2. **Inventory app dependencies:** sources, destinations, directions, destination ports, protocols, DNS, metrics, external APIs.
3. **Select protected Pods accurately:** stable labels, namespace, and who can edit labels.
4. **Start from planned default-deny:** separate ingress/egress clearly; do not lock down production before drafting required allow tables.
5. **Write minimal allows:** exact peers, protocols, and ports; avoid wide port ranges or allow-all.
6. **Compare `port` with `targetPort`:** do not use the Service port when the Pod endpoint port is needed.
7. **Evaluate `namespaceSelector` AND/OR:** same item is AND, different peer items are OR.
8. **Design DNS egress:** UDP/TCP 53 to approved DNS, matching CoreDNS/NodeLocal and implementation.
9. **Read all effective policies:** policies are additive; default-deny does not veto an existing allow-all.
10. **Test both positive and negative:** at minimum allowed source, blocked source, allowed port, blocked port, and each protocol used.
11. **Keep a policy-free baseline:** prove the app actually listens and DNS/routing work before testing deny.
12. **Observe CNI-specific flow logs:** Kubernetes Events are not packet-drop logs; use request IDs/traces when needed.
13. **Check special cases:** Service NAT, `hostNetwork`, node-local, probes, external LBs, and dual-stack.
14. **Do not confuse L4 with L7:** HTTP methods/paths/auth/TLS certificates/FQDNs require appropriate layers.
15. **Control policy and label edit permissions:** RBAC, admission, GitOps reviews, audits, and rollback.
16. **Roll out incrementally:** staging → canary namespace/workload → check SLOs → monitored production.
17. **Document troubleshooting runbooks:** who can change policies, who owns the CNI, symptoms when DNS/Pod/Service fail.
18. **Review periodically:** Pod labels, port changes, deployment releases, policy drift, and obsolete temporary rules.

## 16. Self-check questions

1. Which connection attributes does Kubernetes NetworkPolicy primarily handle? Why doesn't it replace HTTP authorization?
2. How does a NetworkPolicy's top-level `podSelector` differ from `from[].podSelector` or `to[].podSelector`?
3. A Pod has an `Ingress` policy applied but no `Egress` policy. Is the Pod's outbound traffic blocked by default?
4. If Pod A is Egress-isolated and Pod B is Ingress-isolated, what conditions must connection A → B satisfy?
5. Distinguish the meanings of `ingress: []` and `ingress: - {}`.
6. Do multiple NetworkPolicies selecting the same Pod have ordering or priority deny policies?
7. What protocol does a `port: 8080` rule default to? Is TCP/8080 the same as UDP/8080?
8. Why do `Service.port=80` and `targetPort=8080` usually require an ingress NetworkPolicy for TCP/8080?
9. Does `port: web` mean the port of a Service named `web` or a named container port on the target Pod?
10. When using `endPort`, can `port` be a name? Is the range inclusive of both ends?
11. Does a network rule allowing UDP/53 guarantee every DNS query succeeds? Why consider TCP/53?
12. Why is a list of two separate `from` peers broader than a single `from` peer containing both `namespaceSelector` and `podSelector`?
13. Is `ipBlock.except` a deny command that vetoes other policies?
14. A Pod can attach label `role=approved-client` to itself if allowed to create Pods in the namespace. What does that imply for network permission design?
15. Why does `kubectl apply` of a NetworkPolicy succeeding not prove the policy is enforced?
16. If HTTP/9090 was already refused before applying a policy, does it remaining refused after deny prove the policy blocked port 9090?
17. Why are `kubectl port-forward` and ICMP ping not conclusive tests for TCP ingress NetworkPolicy?
18. Does standard NetworkPolicy select by HTTPS domain name or HTTP path/Host?
19. In a dual-stack cluster, does an IPv4 `ipBlock` cover IPv6?
20. Why must you check CoreDNS, NodeLocal DNSCache, NetworkPolicy, and resolver data when deploying default-deny egress?

**Suggested answers:** (1) Pod/namespace/IP, direction, TCP/UDP/SCTP, and port; does not distinguish HTTP methods/paths. (2) Top-level selector picks Pods subject to the policy; peer selector picks allowed sources/destinations. (3) No; that direction is not isolated unless another policy selects it. (4) Both A's egress and B's ingress must allow. (5) Empty list has no allows; empty rule allows the entire direction. (6) No, allows combine via union. (7) TCP; no. (8) The port at the Pod after Service forwarding is 8080. (9) Named port of the Pod, not a Service name. (10) Must be numeric; range is inclusive of both endpoints. (11) No; DNS server/path/responses and TCP fallback must also work. (12) Same peer is AND, two peers are OR. (13) No, only excludes a subrange from that IP rule. (14) Label-editing permissions and admission/namespace isolation must be protected. (15) CNI might not enforce or might lack feature support. (16) No, app may simply not be listening. (17) Port-forward takes another path; ICMP does not reflect TCP rules. (18) No; requires L7 policy or extension. (19) No; must handle IPv6 and CNI too. (20) DNS has multiple mechanisms/paths, requiring exact source, destination, and protocol/port grants.

**Key takeaway:** **NetworkPolicy is only truly effective with the right Pods, right direction, right peers, right protocol, and right destination port — while the CNI enforces the policy.** Distinguish **Service port vs. Pod `targetPort`**, **TCP vs. UDP/SCTP**, **empty rules vs. empty lists**, **AND vs. OR selectors**, and **L3/L4 vs. L7**. Verify using **connections that should succeed + connections that should fail**, monitor DNS/Services/EndpointSlices/CNI, and maintain RBAC, admission, and GitOps controls throughout the workload lifecycle.
