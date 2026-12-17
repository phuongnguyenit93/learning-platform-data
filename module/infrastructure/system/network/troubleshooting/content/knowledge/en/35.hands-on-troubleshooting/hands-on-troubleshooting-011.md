# Isolating Kubernetes Service Wrong targetPort, EndpointSlice, or NetworkPolicy

## 1. Objectives, Scope, and Safety Principles

In the **Hands-On Troubleshooting** chapter of the **NETWORK_TROUBLESHOOTING** module, we diagnose a common failure: **a client Pod cannot reach a Kubernetes Service**, or works intermittently while timing out/returning 503. An investigator may see a Service `ClusterIP`, `Running` Pods, and successful DNS resolution yet still not know where the fault lies.

This lesson focuses on three groups of causes that appear similar on the surface:

1. **Wrong Service `targetPort`**: packets arrive at the right Pod yet target a port with no listening application, or a named port does not match container metadata.
2. **EndpointSlice lacks usable endpoints/ports**: Service selector fails to select the right Pods, Pods are not Ready, endpoints are terminating, or a manual EndpointSlice is misconfigured/out of sync with the Service.
3. **NetworkPolicy blocks traffic**: the source Pod is egress-restricted, the destination Pod is ingress-restricted, the policy selects the wrong labels/namespaces/ports, or DNS traffic is blocked before the client ever obtains an IP.

In reality, issues can also stem from **DNS, kube-proxy/eBPF dataplane, CNI cross-node routing, loopback-only listeners, mTLS/service mesh, Ingress/Gateway, TLS/HTTP, and application bugs**. This procedure separates layers so you do not blame every timeout on NetworkPolicy or tweak `targetPort` by guesswork.

After this lesson, you will be able to:

- Diagram the path **client Pod → Service DNS/ClusterIP:port → EndpointSlice selected endpoint → PodIP:targetPort → application listener**.
- Read `Service.spec.ports[].port`, `targetPort`, `name`, `protocol`, and `selector`, and distinguish numeric ports from **named target ports**.
- Read `EndpointSlice` via the `kubernetes.io/service-name` label, checking `addresses`, `ports`, `conditions.ready/serving/terminating`, `targetRef`, and address family.
- Identify why a `Running` Pod may not be selected or serving: labels, readiness, startup/termination, app listener, `127.0.0.1` vs `0.0.0.0`.
- Evaluate **ingress + egress NetworkPolicies** according to what the CNI actually enforces, namespace/pod selectors, additive allow rules, port/protocol, and DNS dependencies.
- Design tests from the **exact source Pod** to **Service name:port**, **ClusterIP:port**, and **PodIP:targetPort**, along with each test's limitations.
- Use `kubectl` to read state, bounded logs, lightweight TCP/HTTP checks, and packet capture evidence under authorization.
- Write **Observed / Configured / Hypothesis** conclusions, preserve evidence, and execute changes with owner/approval/canary/rollback.

> **Principle:** `Service port`, `targetPort`, `EndpointSlice port`, and **the actual listening application port** are four items to cross-check—never assume they are always identical.

### 1.1. Lab Safety Rules

The YAML definitions and addresses below are **educational examples**, not instructions to apply to a production cluster. `kubectl get`, `describe`, and `logs` are predominantly read-only. `kubectl exec` spawns a process in a container, `curl` generates traffic, `kubectl debug` creates/modifies resources, and packet captures may require elevated privileges: use them only when authorized, time-bounded, and rate-limited. **Do not delete NetworkPolicies, restart Pods, edit Services, alter selectors, or launch privileged debug Pods just to test.**

## 2. Reference Diagram and Tuples to Remember

Suppose namespace `shop` hosts a frontend client and a backend application named `orders`.

~~~text
Namespace shop

[frontend Pod]
 IP 10.244.1.12
       |
       | HTTP GET http://orders.shop.svc.cluster.local:80/health
       | DNS lookup -> 10.96.42.10 (ClusterIP)
       v
[Service orders]
 ClusterIP 10.96.42.10
 spec.ports[].port: 80/TCP
 spec.ports[].targetPort: 8080
 selector: app=orders
       |
       | dataplane selects a ready endpoint
       v
[EndpointSlice for orders]
 endpoint A: 10.244.2.31, TCP port 8080, ready
 endpoint B: 10.244.3.32, TCP port 8080, ready
       |
       v
[Pod orders-a or orders-b]
 app LISTEN 0.0.0.0:8080/TCP
 HTTP /health -> 200 (assuming app healthy)
~~~

This model illustrates a **selector-based ClusterIP TCP Service**. Address `10.96.42.10` is illustrative; port 80 on the Service and 8080 on the Pod are deliberately distinct so learners differentiate them. The cluster DNS domain is often `cluster.local`, though it can be customized: **never assume** every cluster uses that suffix.

### 2.1. Observation Point Comparison Table

| Point | Observed destination | Controlled by field | Not yet proven |
| --- | --- | --- | --- |
| Client calls hostname | `orders.shop.svc.cluster.local:80` | DNS search/resolver, URL | TCP handshake succeeds |
| DNS answer | `10.96.42.10` | Service ClusterIP/DNS | Endpoint is healthy |
| Service virtual address | `10.96.42.10:80/TCP` | `spec.ports[].port` | Pod port is right |
| Selected endpoint | `10.244.2.31:8080/TCP` | EndpointSlice + Service targeting | App is LISTENing |
| Backend listener | `0.0.0.0:8080` | App runtime binding | Source Pod is allowed by policy |
| HTTP response | `200` or corresponding error | App/proxy behavior | All clients/Pods work |

A Service can expose **multiple ports** and protocols (TCP, UDP, or SCTP if cluster-supported). Always match the **exact Service port name/protocol**, rather than looking solely at the first port number in `kubectl get svc`.

### 2.2. One Hostname Does Not Mean One End-to-End Connection

Kube-proxy iptables/IPVS or an eBPF Service dataplane may **rewrite the destination** from `ClusterIP:servicePort` to `PodIP:targetPort`. If client and backend traverse service mesh sidecars/waypoints or L7 ingress, a **new TCP connection** may open at the proxy, so source IP/port at the backend need not match the frontend's original socket.

### 2.3. Data-Plane Mechanics Depend on Implementation

Not every cluster shares identical `iptables` chains. Kubernetes Services may be implemented by kube-proxy (iptables, IPVS, or other modes depending on version) or an eBPF CNI. NAT and policy enforcement may happen at different hooks, so lacking a specific iptables rule on a node **is not enough to prove** Service routing is broken.

## 3. What Must Hold True for a Service to Be Reachable?

A TCP/HTTP request from a client Pod to a Service requires **multiple conditions simultaneously**:

1. Client obtains the **right hostname/IP and port** (via DNS or explicit IP).
2. Service exists in the **right namespace**, with a `ClusterIP` and right `ports[].port`/`protocol`.
3. Service selects **valid, suitable endpoints** per selector/EndpointSlice, readiness/termination/traffic policy.
4. Endpoint holds a **PodIP and target port** routable by the dataplane.
5. Backend app **listens on a reachable Pod address and exact port/protocol**.
6. Dataplane/L3/CNI has forward and return paths between source and backend, including cross-node if applicable.
7. Source egress and destination ingress policies permit the flow **according to plugin semantics**, alongside other controls like cloud firewalls/service mesh.
8. TCP handshake, TLS (if any), HTTP/gRPC request, and response complete within the deadline.

If one check succeeds, it validates only **that check's scope**. For example, DNS success does not validate endpoints, TCP success does not prove TLS certs/HTTP paths, and `Pod Ready=True` does not prove every client is permitted by NetworkPolicy.

### 3.1. Observable Fault Classes

| Symptom | Layer to isolate | Do not jump to concluding |
| --- | --- | --- |
| `NXDOMAIN` for Service FQDN | DNS/name/namespace | Wrong targetPort |
| DNS returns ClusterIP, connect timeout | Service dataplane, NetworkPolicy, CNI, listener/return path | DNS broken |
| DNS returns ClusterIP, TCP refused/RST | Listener/endpoint/REJECT/proxy reset | NetworkPolicy is definitely denying |
| Service returns 503/no healthy upstream | Endpoint availability, proxy route, readiness, app | Kubernetes lacks Pods |
| PodIP:8080 OK, Service:80 fails | Service mapping, selected endpoints, Service path vs direct path | NetworkPolicy completely ruled out |
| Client A succeeds, client B fails | Egress, selectors, namespace, node/topology, mesh identities | Backend app always broken |
| TCP connect OK, HTTP 404 | Host/route/path/app layer | NetworkPolicy blocking TCP |
| HTTP 200 from one endpoint, intermittently 503 | Endpoint-specific/readiness/rollout/retry/topology | Whole Service has wrong targetPort |

## 4. Reading Service: `port`, `targetPort`, `selector`, and `protocol`

Standard lab Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: orders
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
~~~

### 4.1. Distinguishing Four Concepts

- `port: 80` — the port **clients call on the Service virtual IP/DNS**.
- `targetPort: 8080` — the destination port **on the endpoint Pod** that the Service forwards to when selecting a backend.
- `containerPort: 8080` in Pod template — **declarative metadata** for the container port; does not open a socket itself and, with numeric `targetPort`, does not strictly have to be declared for the app to listen there.
- **Actual listening socket** — must be verified via app startup logs, `ss -lnt` inside the exact Pod network namespace, or TCP tests.

An app listening on `8080` behind a Service with `targetPort: 9090` sends packets to the right PodIP on **port 9090** and fails. The observed error may be timeout, RST/refused, or HTTP proxy 503/502 depending on dataplane/policy/listener.

### 4.2. Named `targetPort` Instead of Numeric

Correct configuration using a named port:

~~~yaml
# Illustrative Service fragment:
ports:
  - name: http
    port: 80
    protocol: TCP
    targetPort: http-api
~~~

In the Pod template:

~~~yaml
containers:
  - name: orders
    image: example.invalid/orders:lab-only
    ports:
      - name: http-api
        containerPort: 8080
        protocol: TCP
~~~

`targetPort: http-api` resolves against the **named container port** on the Pod endpoint, not the Service port name `http`. If the Pod declares `name: web` while the Service specifies `http-api`, they **do not match**. The backend listener may still run on 8080, yet named-port resolution produces no valid target.

A Service can target Pods with **different numeric ports** if each Pod defines the same name `http-api` mapped to its own numeric port; EndpointSlices should reflect the resolved port per endpoint group. Do not assume one fixed numeric port across all Pods when using named `targetPort` without reading EndpointSlices.

### 4.3. Service Port, NodePort, and Ingress Port Are Not Synonyms

For NodePort/LoadBalancer Services, `nodePort` (if present) is the node-facing port for external traffic; it remains distinct from Service `port` and Pod `targetPort`. Ingress/Gateway controllers normally route to the **Service port**, and the Service selects the Pod `targetPort`. Calling `https://api.example.test:443` externally does not mean the Pod must listen on 443.

### 4.4. Service Selector Applies Only to Selector-Based Services

When `spec.selector` is present, the control-plane controller manages corresponding EndpointSlices based on matching Pods. For Services **without a selector**, endpoints may be created manually via matching EndpointSlices with differing service/endpoint conditions; `kubectl get pods -l ...` alone is insufficient. Avoid adding a selector when the design intentionally relies on externally managed endpoints.

### 4.5. Commands to Inspect Service

~~~bash
kubectl config current-context
kubectl -n shop get svc orders -o yaml
kubectl -n shop describe svc orders

# List Services and ports in namespace:
kubectl -n shop get svc -o wide
~~~

`kubectl describe svc` may display endpoints depending on tool/version; inspect **EndpointSlice** to verify detailed conditions, ports, and address family. Always verify context/namespace so you never read or modify the wrong cluster.

## 5. Reading EndpointSlice: Which Backends Does the Service Actually Have?

EndpointSlice is the API object representing the **set of endpoints, ports, conditions, and metadata** for a Service. A Service can have **multiple EndpointSlices**; never read just one Slice and conclude the whole Service has no endpoints.

### 5.1. Example Controller-Managed EndpointSlice

~~~yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: orders-abc12
  namespace: shop
  labels:
    kubernetes.io/service-name: orders
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses:
      - 10.244.2.31
    conditions:
      ready: true
      serving: true
      terminating: false
    targetRef:
      kind: Pod
      namespace: shop
      name: orders-a
  - addresses:
      - 10.244.3.32
    conditions:
      ready: true
      serving: true
      terminating: false
    targetRef:
      kind: Pod
      namespace: shop
      name: orders-b
~~~

Data is **illustrative**; `serving`/`terminating` fields may be omitted or populated differently across versions/controllers. Never manually edit a controller-managed EndpointSlice; the controller can overwrite it and introduce race conditions.

### 5.2. Commands to Read All Slices Belonging to a Service

~~~bash
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=orders -o wide

kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=orders -o yaml
~~~

If no matching resources appear, verify Service selector, Pod labels/readiness, RBAC permissions, namespace, and Service type. Do not assume “Kubernetes is broken” if the Service is actually ExternalName or does not use EndpointSlices like a ClusterIP selector Service.

### 5.3. `ready` / `serving` / `terminating` Do Not Substitute for Each Other

- `ready: true` generally indicates the endpoint **is considered ready for new traffic** per controller/Service conditions.
- `serving` may indicate an endpoint is still serving while terminating.
- `terminating: true` marks Pod/endpoint termination in progress.

EndpointSlice conditions have edge cases and compatibility defaults such as `publishNotReadyAddresses` and legacy/terminating semantics. **Never conclude an endpoint always/never receives traffic from a single boolean alone**; check Service policy, controller, dataplane, graceful termination, and exact version.

### 5.4. Endpoint `IP:port` Differs from Service `VIP:port`

Healthy lab data:

~~~text
Service DNS  orders.shop.svc.cluster.local
ClusterIP    10.96.42.10
Service      TCP/80
Endpoint A   10.244.2.31:8080
Endpoint B   10.244.3.32:8080
~~~

If the actual EndpointSlice reports TCP/9090 while the app only listens on 8080, check **Service `targetPort`** and named-port resolution. If endpoints are empty while Pods have the labels, check readiness vs selector. If endpoints point to Pod IPs that no longer exist, inspect controller lag/manual Slices and rollout timelines; do not guess.

### 5.5. EndpointSlices May Not Reflect Changes Instantaneously

Especially during rollouts, readiness transitions, Pod termination, or control-plane lag, a post-incident snapshot can differ from state during the outage. Record **resourceVersion, conditions, generation, Pod UID, timestamps/events, and request time** to avoid blaming historical errors on current state.

## 6. Pod Labels, Readiness, and Actual Listener

### 6.1. Service Selectors Match Labels Exactly

Example:

~~~yaml
# Service:
selector:
  app: orders
  component: api
~~~

Only Pods carrying **both** `app=orders` **and** `component=api` are selected. A Pod with `app=orders, component=worker`, even when Running, is excluded. Kubernetes Service selectors do not match Pods by Deployment name or image tag.

### 6.2. Commands to Read Pod/Labels/Conditions

~~~bash
kubectl -n shop get pods -o wide --show-labels
kubectl -n shop get pods \
  -l app=orders,component=api -o wide

# Replace orders-a with a verified existing Pod name:
kubectl -n shop describe pod orders-a
kubectl -n shop get pod orders-a -o yaml
kubectl -n shop logs orders-a --since=10m --tail=150
~~~

`kubectl get pods` is a snapshot. Pod `Running` indicates phase and **is not synonymous** with `Ready=True`, app listening on the port, NetworkPolicy permitting traffic, or requests succeeding. Absent HTTP requests in `kubectl logs` can mean TCP never arrived, app logging is sampled/disabled, or a proxy blocked it beforehand.

### 6.3. Loopback-Bound Listener Is a Different Fault Than Wrong `targetPort`

An app may print:

~~~text
Started HTTP server on 127.0.0.1:8080
~~~

From inside the Pod itself, `curl http://127.0.0.1:8080/health` works, yet the Service forwards to **PodIP:8080**, not loopback. Depending on app/netns, packets from another Pod to `PodIP:8080` fail with refusal/timeout; the app needs to bind `0.0.0.0:8080` or the PodIP as designed.

**Do not change `targetPort` if the app listens on the right port number yet binds only loopback**; verify the listener bind address.

### 6.4. Readiness and Endpoint Availability

A readiness probe validates readiness via the **configured check**; it does not prove every HTTP route or dependency is healthy. Probes can fail due to wrong `path`, wrong port, overly tight timeouts, or an actually unready app. When a Pod is NotReady, EndpointSlices normally mark the endpoint unready for ordinary traffic (subject to Service flags/config exceptions).

Use `kubectl describe pod` to read probe failures/events and **timestamps**. Never remove readiness probes in production just “to force Service endpoints” without diagnosing the underlying cause.

### 6.5. Declaring `containerPort` Does Not Open a Socket

Specifying `containerPort: 8080` does not make the process listen on TCP/8080. Inspect application config/logs or, when authorized:

~~~bash
# This command spawns a process in the container; use under control.
# Many production images lack ss/sh.
kubectl -n shop exec orders-a -- ss -lnt
~~~

If `ss` is absent and returns “executable not found,” that is **not proof the app is not listening**. Use app metrics, Pod logs, authorized CNI/pod netns monitoring, or an owner-approved debug session instead.

## 7. NetworkPolicy: Right Pods, Right Direction, and Right Port?

Standard Kubernetes `NetworkPolicy` defines rules **per Pod**. A policy in a namespace selects target Pods via `podSelector`, with `policyTypes` Ingress/Egress. Enforcement depends on whether the **CNI/network plugin actually enforces NetworkPolicy**; an API object existing does not prove dataplane enforcement.

### 7.1. No Policy Selecting a Pod Differs from a Default-Deny Policy

- If a Pod is **not selected by any policy** for ingress, inbound traffic is generally permitted under the Kubernetes NetworkPolicy model (though external firewalls/mesh/ACLs may still exist).
- When a policy **selects the Pod** for Ingress, the Pod becomes **ingress-isolated**; traffic is permitted by the **union of allow rules** across all policies selecting that Pod for that direction.
- The same applies to Egress: distinguish **source Pod egress isolation** from **destination Pod ingress isolation**.
- Standard NetworkPolicy uses **additive allow-list** semantics, with no ordered deny rules in the core NetworkPolicy API; some CNIs provide custom CRDs like GlobalNetworkPolicy with explicit deny semantics.

### 7.2. Illustrative Default-Deny Ingress Policy

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-deny-all-ingress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Ingress
  ingress: []
~~~

This policy **isolates ingress** to Pods matching `app=orders`; without another policy permitting `frontend`, requests to the app can fail. However, if another policy selects the same Pods and permits `frontend`, the union of allows can open the path even while the default-deny policy exists. Therefore, **never inspect a single NetworkPolicy and declare traffic blocked**.

### 7.3. Same-Namespace Frontend Allow Policy

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-allow-frontend
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

In this example, `podSelector` inside `ingress[].from` selects source Pods **in the same `shop` namespace**; if `frontend` lives in namespace `web`, this rule does not allow it. NetworkPolicy port 8080 describes **traffic to the backend Pod port** in a straightforward scenario; across Service translation and varying CNIs, NAT timing relative to policy enforcement is **not standardized in detail by core Kubernetes**, so check plugin behavior/flow logs when debugging ports.

### 7.4. Both Directions Can Be Required Simultaneously

Suppose the `frontend` Pod has **default-deny egress** and backend `orders` has **default-deny ingress**. For TCP from `frontend` to `orders` to succeed, you need:

- Frontend egress allowance toward backend matching policy/dataplane conditions/port/protocol.
- Corresponding `orders` ingress allowance from `frontend`.
- DNS queries from `frontend` to DNS resolver if connecting by hostname, with matching DNS egress policy.
- Correct L3/CNI routing and Service mapping.

An ingress allow at the backend **does not automatically open egress on the frontend**.

### 7.5. Policy Label Matching Reflects “Runtime Reality at Measurement Time”

If the backend Pod carries `app=orders` while the policy `podSelector` targets `app=order`, that policy **does not select** the backend; the Pod may remain **un-isolated** contrary to intent—a security exposure rather than an outage. Never assume “a policy blocks the Pod” when selectors do not actually match. Read **all relevant policies** and live labels on source and destination.

## 8. Cross-Namespace NetworkPolicy Selectors: AND vs OR

One of the subtlest YAML bugs is placing `namespaceSelector` and `podSelector` inside **the same list item** vs **two separate list items** under `from`.

### 8.1. Same Item: Pod in Namespace Matching Both Conditions

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: commerce
        podSelector:
          matchLabels:
            app: frontend
    ports:
      - protocol: TCP
        port: 8080
~~~

A peer matches when **the namespace has label `team=commerce` AND the Pod inside that namespace has `app=frontend`**. Verify actual namespace labels rather than assuming from the namespace name.

### 8.2. Two Items: Union of Two Peer Sets

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: commerce
      - podSelector:
          matchLabels:
            app: frontend
    ports:
      - protocol: TCP
        port: 8080
~~~

Here it is **OR**: any Pod in namespaces labeled `team=commerce` **or** `app=frontend` Pods in the NetworkPolicy's own namespace. This policy may **permit far more broadly** than intended. Two YAML files differing only by two spaces of indentation carry completely different security semantics; always check actual indentation and avoid “quick fixes” that stack selectors without understanding scope.

### 8.3. Cross-Namespace Frontend in `web` Namespace

For example, `frontend` in namespace `web`, backend in `shop`, and backend policy in `shop`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-allow-web-frontend
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: web
          podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Modern Kubernetes commonly sets `kubernetes.io/metadata.name` automatically on namespaces; **still inspect actual labels in the target cluster/version**. Other environments use organization-managed policy labels like `team=web`.

### 8.4. An Empty Rule Entry Allows Everything in That Direction

In NetworkPolicy, an ingress entry `- {}` can allow all sources and all ports for ingress (per schema). This contrasts with `ingress: []` in an isolation policy, which **adds no allowed ingress**. The same holds for `egress`. Never edit production YAML to turn `[]` into `[{}]` without full security evaluation.

### 8.5. Empty Selectors in Different Positions

- `spec.podSelector: {}` selects **all Pods in the policy's namespace**.
- `from: - podSelector: {}` selects all Pods **in the same namespace**.
- `from: - namespaceSelector: {}` selects all namespaces (and Pods within them) for that rule.
- `from: - namespaceSelector: {}` combined with `podSelector: {app: frontend}` in one item selects matching Pods **across all namespaces**.

Do not widen trust boundaries just to test connectivity.

### 8.6. `ipBlock` Peers and Service VIP Traps

`ipBlock` is designed for CIDR peers and supports `except`. For traffic to a ClusterIP undergoing DNAT, the policy engine sees addresses pre- or post-translation depending on CNI/dataplane; core NetworkPolicy does not mandate uniform NAT ordering everywhere. Therefore an egress rule allowing `10.96.0.0/12` (hypothetical Service CIDR) **does not guarantee** traffic to a backend PodIP is allowed on all plugins, and vice versa. Prefer **podSelector/namespaceSelector** for intra-cluster Pod traffic where possible, and verify with CNI policy logs.

## 9. Egress NetworkPolicy and DNS: Failures Before the Service Get Misattributed

A client in namespace `web` has a default-deny egress policy:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-deny-egress
  namespace: web
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes: [Egress]
  egress: []
~~~

In this state, `frontend` can neither query DNS to resolve `orders.shop.svc.cluster.local` nor open TCP to `orders`. If an investigator runs `curl http://orders.shop.svc...` and sees `Could not resolve host`, do not jump to blaming a CoreDNS outage or missing Service; **source policy may be blocking DNS**.

### 9.1. DNS Is Usually Another Service

CoreDNS may be reached via the `kube-dns` Service IP in `kube-system` or via NodeLocal DNSCache/local resolver depending on the cluster. DNS uses **UDP/53 and potentially TCP/53**; DNS over TLS/HTTPS or custom resolvers change the path. Never hardcode DNS IPs/selectors purely from the name `kube-dns`.

### 9.2. Sample Lab DNS Rule

~~~yaml
# Illustrative egress rule fragment; valid when source Pod is egress-isolated
# and CoreDNS Pods actually carry label k8s-app=kube-dns.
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
~~~

**Do not copy this rule verbatim into production.** Namespace/pod labels vary by DNS deployment, NodeLocal DNSCache may run a node daemon with distinct policy semantics, and dataplane NAT ordering affects matching. First read `/etc/resolv.conf` inside the **exact source Pod**, check the DNS Service/EndpointSlices, and inspect CNI policy events.

### 9.3. Separating DNS Tests from Data-Plane Tests

Assuming authorization and tools exist inside the source container:

~~~bash
# From the exact source Pod in the lab; run each check once.
kubectl -n web exec frontend-abc -- \
  cat /etc/resolv.conf

kubectl -n web exec frontend-abc -- \
  getent hosts orders.shop.svc.cluster.local

# If exact Service ClusterIP is known and curl is in the image:
kubectl -n web exec frontend-abc -- \
  curl --connect-timeout 2 --max-time 5 -sv \
  http://10.96.42.10:80/health
~~~

`getent`/`curl` may be absent from the image, and `kubectl exec` spawns a process; a missing binary is not proof of “no DNS.” Calling ClusterIP directly **bypasses hostname lookup** while still traversing the Service dataplane/NetworkPolicy and may alter HTTP Host/TLS SNI compared to real requests. Record precisely what was and was not tested.

### 9.4. Recording Test States Separately

| DNS FQDN | ClusterIP direct | PodIP direct | Initial hint |
| --- | --- | --- | --- |
| Fail | Success | Success | Resolver/search/DNS egress, unlikely wrong Service |
| Success | Fail | Success | Service mapping/endpoint selection or policy differing from direct path |
| Success | Fail | Fail | Destination ingress, source egress, Pod listener/CNI to distinguish |
| Success | Success | Success | Base path valid for that source/time; app route/TLS can still fail |
| Fail | Fail | Fail | Possibly multiple causes; check source namespace/policy and tools |

**This matrix is not a 1-to-1 root-cause lookup table.** When Service load balancing picks among multiple endpoints, a direct PodIP test to one healthy Pod does not prove the entire endpoint set is healthy. NetworkPolicies may match on Pod identity even via ClusterIP, or behave differently via PodIP depending on the plugin. Differing HTTP Host/SNI can also change outcomes.

## 10. Reading and Analyzing NetworkPolicies Systematically

### 10.1. Commands to Read Policies in Both Relevant Namespaces

~~~bash
kubectl -n web get networkpolicies -o yaml
kubectl -n shop get networkpolicies -o yaml

# Read live labels:
kubectl get namespaces --show-labels
kubectl -n web get pods -o wide --show-labels
kubectl -n shop get pods -o wide --show-labels

# When a specific policy has been identified:
kubectl -n shop describe networkpolicy orders-allow-web-frontend
~~~

`kubectl get networkpolicies -o yaml` can be lengthy and expose trust boundaries; when reporting, retain only policies selecting the exact Pods under authorized sharing and redact internal info. **Do not just grep “deny” in policy names** and conclude anything; read selectors, `policyTypes`, and all combined allow rules.

### 10.2. Building an Isolation and Allow Matrix

| Pod | Namespace | Pod labels | Direction | Policy selects Pod? | Does an allow rule match? |
| --- | --- | --- | --- | --- | --- |
| frontend-abc | web | app=frontend | Egress | Yes/no | DNS and TCP to `orders`? |
| orders-a | shop | app=orders | Ingress | Yes/no | From `web`/`frontend` to 8080/TCP? |

If source egress is isolated without a matching allow, the flow can be blocked even if destination ingress allows it. If destination ingress is isolated without allowing the source, the same occurs. If both are isolated, **both directions' policy decisions** must permit the flow. Some plugins emit flow logs with **verdict/drop reasons** pinpointing the exact block; use them where available.

### 10.3. Policies May Select Unexpected Labels

Suppose the backend has `app=orders,version=v2` while the policy `podSelector.matchLabels` specifies `app=orders,version=v1`. That policy does not select v2; other policies may isolate v2 or leave v2 un-isolated. Saying “the policy blocks all orders Pods” fails if versions/labels are not cross-checked.

### 10.4. Egress Policy and Return Traffic

Kubernetes NetworkPolicies are stateful in design so return traffic is generally permitted if the original flow was allowed, depending on CNI implementation; you do not need a separate rule for ephemeral reply ports merely because responses return on the **same allowed connection**. Still, service meshes, external NAT, sidecars, asymmetric paths, and CNI quirks can complicate traces; verify with flow logs rather than relying strictly on theory.

### 10.5. Policy Enforcement Lives Outside the Kubernetes API Server

A NetworkPolicy API object can exist with clean `kubectl describe` selectors while the CNI **does not implement** standard NetworkPolicy, enforces only a subset, or adds separate tiers/deny rules. Whenever suspecting policy, identify the CNI (e.g., Calico/Cilium/Antrea and active mode), confirm policy controller/agent health, and read flow verdicts and exact Pod identities. Never infer “policy is denying” solely from the presence of an object without enforcement evidence.

### 10.6. Service Meshes Add Authorization Policies

Istio `AuthorizationPolicy`, Linkerd server policy, or Gateway API authorization operate at a **different layer** from L3/L4 NetworkPolicy. A TCP connection allowed by CNI may still receive a `403` or reset from mTLS authentication or L7 authz denial depending on the proxy. Do not modify Kubernetes NetworkPolicy when error logs show mTLS identity mismatches or Envoy RBAC denials.

## 11. Building a Source- and Destination-Matched Test Matrix

This is the most important tool of this lesson: **change only one variable per test**. Use the exact failing client Pod, exact namespace/labels, and identical protocol and HTTP hostname wherever possible.

### 11.1. Four-Stage Matrix

| Code | Source | Destination | Objective |
| --- | --- | --- | --- |
| T1 | frontend-abc (web) | Service FQDN:80 | DNS + Service mapping + Pod path + HTTP |
| T2 | frontend-abc (web) | ClusterIP:80 | Isolate away DNS, keep Service dataplane |
| T3 | frontend-abc (web) | PodIP:8080 | Isolate away Service VIP mapping, test direct Pod path |
| T4 | orders-a (shop) | 127.0.0.1:8080 and PodIP:8080 | Check listener bind/health inside Pod; **does not** test client policy |

For T3, test **each PodIP in the EndpointSlice** (under permission) and log endpoint conditions/version rather than testing just one healthy endpoint. T4 succeeding does not rule out ingress NetworkPolicy; local loopback typically bypasses the remote-Pod dataplane path.

### 11.2. Record Template for Each Test

~~~text
Timestamp UTC:
Cluster/context:
Source Pod UID/namespace/node/labels:
Source app or debug tool; exact command:
Hostname/IP, destination port/protocol:
DNS answer + resolver (if applicable):
Service ClusterIP/port and EndpointSlice selected set:
Target Pod UID/IP/node/ready condition:
TCP handshake: success/refused/timeout:
HTTP/TLS response/status/error message:
CNI/NetworkPolicy events in same time window:
Comparison T1/T2/T3/T4:
Evidence quality / missing metrics:
~~~

### 11.3. Constraining Active Probes

A single timeout-bounded `curl` against a lightweight health endpoint is appropriate in labs. Never run infinite loops, `hey`/`wrk` load tests, or privileged debug on production. If the app uses mTLS, sending plaintext to `PodIP` may fail **by design**; compare matching protocol/identity and never disable TLS validation.

### 11.4. When Pod Images Lack Tools

Kubernetes provides `kubectl debug` to attach ephemeral containers or debug nodes per RBAC/version, yet this is **not purely read-only**: it creates/modifies Kubernetes resources and carries RBAC/security requirements. Use it only in labs or approved incident runbooks with trusted images and CPU/network limits. If unauthorized, rely on application metrics/logs, flow telemetry, or the CNI operations team; never declare a test failed due to absent `shell`/`curl`.

## 12. Listener, PodIP, and `targetPort` Mismatch at the Packet Level

A numeric `targetPort` fault is easy to simulate:

~~~yaml
# Lab Service, intentionally misconfigured:
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
spec:
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      protocol: TCP
      targetPort: 9090   # Lab fault: app LISTENs on 8080
~~~

Other facts:

~~~text
Service orders:     10.96.42.10:80
EndpointSlice:      10.244.2.31:9090 / TCP
Pod orders-a:       listening 0.0.0.0:8080 / TCP
Direct PodIP:8080:  HTTP 200
Via Service:80:     TCP refused or timeout (depending dataplane/policy)
~~~

### 12.1. Why Editing DNS Won't Help

DNS only directs the client to the Service ClusterIP. Packets then map `port 80 → targetPort 9090`; lacking a listener on 9090 causes the request to fail even though the Service DNS A record is completely accurate.

### 12.2. Why Direct PodIP Tests Are Valuable

Direct `10.244.2.31:8080` verifies whether the app actually works on port 8080. If it succeeds from the exact same source while `Service:80` fails, that **supports** a mapping/selection/Service-specific path fault. However, some policies behave differently for direct IP vs Service IP or Host headers differ; verify EndpointSlice ports and flow captures before concluding.

### 12.3. SYN and RST May Point to an Unlistening Backend

If the source sends SYN to Service, the dataplane DNATs to `PodIP:9090`, and the backend stack replies RST because nothing listens there, the source may see `Connection refused`. If NetworkPolicy/CNI drops SYN before the Pod, the source usually times out/retransmits; yet middleboxes/proxies may also actively reject with RST/ICMP, so **do not blame every RST on the app**. Verify captures at source/backend and enforcement logs.

### 12.4. UDP `targetPort` Must Be Checked with UDP, Not TCP Probes

If the Service specifies `protocol: UDP` while the client tests TCP via `curl http://...`, the test is non-equivalent. NetworkPolicy also matches protocol and port. DNS UDP/53 is a classic example; do not confuse a UDP dataplane failure with an HTTP TCP service error.

### 12.5. Named Port Mismatches Can Leave EndpointSlice Lacking Ports

With `targetPort: http-api` when the Pod declares only `name: http`, the control plane may fail to resolve a port for that endpoint. How EndpointSlices/selected ready endpoints render varies across controllers/versions, so check the **`ports` field**, Service `targetPort`, Pod container port names, and controller events rather than assuming port 8080 just because app logs show it listening.

## 13. Empty EndpointSlice, Wrong Endpoints, and Readiness

### 13.1. Three Distinct “No Backend” Modes to Separate

- **No Pod matches selector:** Service `selector app=orders` while live Pods have `app=order` (missing `s`) or sit in another namespace.
- **Matching Pods exist yet are NotReady:** readiness probe failing, Pod terminating/not Ready; EndpointSlices may flag endpoints unready depending on controller/flags.
- **Manual/exceptional EndpointSlice:** selectorless Service where the Slice has wrong label/name/port/addressType or unreachable target.

Looking solely at `kubectl get pods -n shop` showing `Running` Pods cannot distinguish these three cases.

### 13.2. Cross-Checking Controller + Pod Identity

~~~bash
kubectl -n shop get svc orders -o yaml
kubectl -n shop get pods -l app=orders \
  -o wide --show-labels

kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=orders -o yaml

# Readiness details/termination events on exact Pod:
kubectl -n shop describe pod orders-a
~~~

Compare `Service.selector`, `Pod.metadata.labels`, `Pod.status.conditions`, `EndpointSlice.endpoints[].conditions`, `ports`, and `targetRef.uid` if present. When endpoint addresses change during rollouts, track by **Pod UID**, not solely Pod name/IP which can be reused.

### 13.3. IPv4/IPv6 Endpoints

A dual-stack Service has IPv4/IPv6 `ipFamilies` with EndpointSlices separated by `addressType`. If clients prefer IPv6 while only IPv4 endpoints are healthy, only one family fails. Never conclude the entire Service is healthy from one passing `curl -4`; test the client's actual family and inspect EndpointSlice `addressType`/CNI routing.

### 13.4. Topology, Local Policy, and Selected Subsets

Policies such as `internalTrafficPolicy`, topology-aware hints, traffic distribution, or implementation-specific selection can cause **one node/zone** to see a different endpoint subset than another. An endpoint marked `ready:true` does not guarantee every client picks it, and if a client lacks a local endpoint in certain modes, behavior differs from the global set. Check Service spec/version and kube-proxy/CNI settings before assuming “every Pod load-balances evenly across all endpoints.”

### 13.5. Rollouts Cause Transient Gaps

During a Deployment rollout, new Pods may be Running before becoming Ready, old Pods are terminating, and endpoint states shift continuously. Ingress HTTP 503 logs at 10:00 despite healthy `kubectl get endpointslices` at 10:20 do not refute an endpoint gap at 10:00. Gather rollout timelines, Pod conditions/events, EndpointSlice change telemetry if available, ingress no-upstream logs, and retry attempts.

## 14. CNI-Level NetworkPolicy Issues and Service VIP Traps

### 14.1. Enforcement Points and NAT Ordering Vary by CNI

Logically, Services select Pod backends; in the dataplane, however, DNAT may run before or after specific enforcement hooks depending on iptables/IPVS/eBPF/hostNetwork/sidecars. Core Kubernetes NetworkPolicy **does not guarantee whether NetworkPolicy sees ClusterIP or PodIP across every implementation**. When evaluating `ipBlock` rules or destination ports, check CNI documentation/flow logs/traces for the live cluster rather than extrapolating from another plugin.

### 14.2. Policy Port 80 vs Backend Port 8080

In our example, Pod `orders` listens on 8080 while Service `port` is 80. A standard ingress rule on the destination Pod usually specifies **TCP port 8080**. However, source egress policy on ClusterIP traffic may be enforced pre- or post-translation per dataplane, especially for `ipBlock` rules; never assert every CNI matches `port 80` or `8080` identically. Prefer Pod selectors, flow verdicts, and a controlled PodIP contrast test.

### 14.3. Missing CNI Support or Broken Policy Controller

If a NetworkPolicy object exists yet the cluster CNI does not enforce it or the policy agent is unhealthy, the policy may **block nothing**. Conversely, a CNI-specific global deny rule may block traffic invisible to `kubectl get netpol`. Investigators must know the **active plugin and extended policies**; check CNI agent metrics/logs with owner/RBAC rather than restarting/removing the CNI to test.

### 14.4. Why “Deleting NetworkPolicy Fixed Everything” Is Still Insufficient

Deleting a policy is a severe security change that shifts multiple variables at once. If traffic recovers, a rule may have been involved, yet rollouts/endpoint updates/timeouts in the same window could also explain it. You still need before–after evidence, explicit flow verdicts, scope, and rollback. In this lesson, **never delete production policies**; use an isolated lab or offline simulation.

### 14.5. External Services, FQDN Policies, and Selectorless Services

Core Kubernetes NetworkPolicy uses Pod/namespace selectors or `ipBlock` and **has no native FQDN-based egress allow rule**. Some CNIs offer CRD-based egress FQDN policies outside the core schema. When a backend calls an external DB/`ExternalName`, policies may affect both DNS and external IP traffic; do not touch Service `targetPort` when external egress restriction is the culprit.

## 15. Reading TCP, TLS, HTTP, and Proxy Errors Layer by Layer

When a Service is unreachable, the client's error string is crucial yet **never sufficient on its own** to separate `targetPort`, EndpointSlice, and NetworkPolicy.

### 15.1. Symptom and Competing Hypothesis Table

| Original symptom | Suggested layer | Next evidence to gather |
| --- | --- | --- |
| `Could not resolve host`, NXDOMAIN | DNS name, namespace, DNS egress | FQDN, `resolv.conf`, DNS RCODE, source egress policy |
| `Connection refused` | TCP RST/REJECT, unlistening endpoint | EndpointSlice port, Pod listener, RST origin, CNI verdict |
| `Connection timed out` | SYN unanswered in time, route/policy/return path | SYN/SYN-ACK captures, policy verdict, direct PodIP |
| `No route to host` | L3 routing/ICMP unreachable/CNI/host netns | Source routes, CNI/node network, gateway events |
| HTTP `502` at ingress | Upstream connect/reset/TLS error | Selected upstream IP:port, response details, backend logs |
| HTTP `503` at ingress | No healthy endpoint, circuit breaker, local reject | Ingress upstream/cluster health, EndpointSlices |
| HTTP `504` | Gateway/upstream deadline | Connect/read timeout, backend service time, request ID |
| HTTP `404` | HTTP Host/path/routing mismatch | Host/`:authority`, ingress rules, app route |
| TLS handshake alert/mismatch | SNI/certificate/trust/mTLS | TLS logs, service mesh sidecar policies |
| gRPC `UNAVAILABLE` | Transport/channel/proxy/service failures | Nested cause, endpoint, retry/connection logs |
| gRPC `DEADLINE_EXCEEDED` | RPC deadline elapsed, possible queuing | Per-stage traces, proxy/backend deadlines |

**Check where logs originate.** HTTP 503 at ingress can be generated locally by Envoy/nginx when no healthy upstream exists; the backend app may never receive the request. Conversely, the backend may return 503 due to a DB error even though Service targeting and NetworkPolicy are intact.

### 15.2. RST Is a Packet, Not a Root Cause

A client receiving TCP RST does not prove the `orders` application sent it: the backend kernel may reset for an unlistening port, an L4 LB/proxy may emit RST, or a CNI firewall may actively reject. Identify the **source address, TTL/hops, backend capture, and CNI/drop logs** instead of guessing from a Java exception.

### 15.3. HTTP Client Timeout Differs from TCP Connect Timeout

If TCP handshake and TLS complete, the HTTP request may stall inside an app worker pool, connection pool, upstream retries, service mesh, or backend dependency. Do not tweak EndpointSlice/`targetPort` when logs show the app already received the request and took seconds to respond. Measure time-to-connect, TLS handshake, first byte, and total duration separately.

### 15.4. Host Header and SNI When Testing PodIP

Calling `curl http://10.244.2.31:8080/health` may return 404 if the app routes by Host/virtual host, or 403 if authz depends on Host. Calling `https://10.244.2.31:8443` may fail TLS hostname verification even when the HTTPS service name is fine. **Never use `-k` to disable TLS verification as “network proof”**; in labs, use `--resolve` or a controlled Host header under authorization, documenting client TLS/mTLS identity.

### 15.5. Sidecars/Service Meshes Break Direct-PodIP Equivalence

In a service mesh, traffic leaving `frontend` may be intercepted by an outbound proxy, and traffic arriving at `orders` enters via an inbound sidecar. Depending on mTLS/authorization, hitting `PodIP:8080` from outside the mesh may be denied even when the proxied Service DNS path works, or vice versa. Inspect sidecar proxies/identities, routes/clusters, and ingress/egress policies separately; never assume direct PodIP “bypasses all policies.”

## 16. Collecting Evidence on the Right Pod, Node, and Time Window

A Kubernetes incident typically spans three independent evidence layers:

1. **Control plane/API objects:** Service, EndpointSlice, Pod labels/conditions, NetworkPolicy, rollout events.
2. **Dataplane:** kube-proxy/eBPF maps/CNI flows, drops, routes, socket/listener, node interface.
3. **Application/proxy:** request IDs, selected upstream, connect/read/TLS status, HTTP/gRPC errors.

No single source replaces the other two.

### 16.1. Recording Investigation Window and Resource UIDs

~~~bash
# Context and API objects in the right namespace:
kubectl config current-context
kubectl -n shop get svc orders -o yaml
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=orders -o yaml

kubectl -n shop get pods -l app=orders \
  -o wide --show-labels

# Pod UID, readiness state, node:
kubectl -n shop get pod orders-a \
  -o jsonpath='{.metadata.uid}{" "}{.spec.nodeName}{" "}{.status.phase}{"\n"}'
~~~

`kubectl get -o yaml` may contain sensitive metadata and annotations. Log the **execution UTC timestamp**, `resourceVersion`, UIDs, actual container image/config, and extract only authorized fields in reports.

### 16.2. Bounded Backend Application Logs

~~~bash
# Logs of exact inspected Pod/container; avoid full log dumps.
kubectl -n shop logs orders-a \
  --since=10m --tail=200

# If container name is orders in a multi-container Pod:
kubectl -n shop logs orders-a -c orders \
  --since=10m --tail=200
~~~

Missing request IDs in backend logs can mean TCP never arrived, the app did not log it, sampling dropped it, another Pod was chosen, or an upstream proxy returned the error. Correlate with EndpointSlice selection/proxy logs. If the Pod restarted, check `--previous` **when available**, keeping timestamps and Pod identity exact.

### 16.3. Focusing on Nodes When Failures Are Cross-Node Only

Suppose `frontend` and `orders-a` on the same node succeed while `orders-b` on another node times out. EndpointSlice ports/readiness are right and NetworkPolicy labels match. Suspect **cross-node CNI encapsulation/underlay routing, node firewall, MTU, or topology selection** before editing global Service `targetPort`. Collect Pod/node placements and CNI dataplane drops from those specific nodes with owners. Never start by running `kubectl drain` or restarting CNI agents.

### 16.4. Bounded Packet Capture — When Authorized

Illustrative Linux command on the **appropriate network namespace/interface** for a lab cluster or approved investigation:

~~~bash
# Linux command at an authorized capture point.
# Max 10 seconds or 100 packets, snaplen 128 to limit payload.
sudo timeout -s INT 10 tcpdump -ni eth0 -nn -c 100 -s 128 \
  'tcp and host 10.244.2.31 and port 8080'
~~~

If source capture sees `ClusterIP:80` while backend capture sees `PodIP:8080`, that is normal DNAT. If Service `targetPort` is wrongly set to 9090, filtering backend port 8080 will miss all packets arriving on 9090; map the **pre- and post-translation tuples** before choosing BPF filters.

### 16.5. Two-Point Captures and Confidence Levels

| Source Pod capture | Backend Pod capture | Initial conclusion | Additional evidence |
| --- | --- | --- | --- |
| SYN to ClusterIP:80 | No SYN to PodIP | Service dataplane/policy/CNI or capture mismatch | Selected endpoint, CNI verdict, translated tuple |
| SYN to ClusterIP:80 | SYN to PodIP:9090 | Mapping to targetPort 9090 occurred | Compare app listen 8080 vs Service/EndpointSlice |
| SYN to ClusterIP:80 | SYN to PodIP:8080, with RST | App listener/host policy/proxy reset | Socket `ss`, RST origin |
| SYN to ClusterIP:80 | SYN to PodIP:8080, SYN-ACK returned | Backend TCP accept viable at capture point | Did source get SYN-ACK? TLS/HTTP path? |
| Full TCP handshake | Backend logs HTTP request | L3/L4 forwarding works for that flow | App response/timeout/TLS/HTTP |
| Source DNS timeout, no SYN | No TCP packets | Failure occurred pre-TCP | DNS egress, resolver/cache, and source logs |

Not observing a packet at one point **does not automatically prove packet loss on the wire**: capture filter, namespace, offload, mirror drops, or another selected endpoint could explain it. Record capture start/end UTC, interface, BPF filter, packet drops, selected PodIP, and node clock sync.

### 16.6. Debug Permissions and Side Effects

`kubectl exec` relies on exec RBAC and container tools; `kubectl debug` adds ephemeral containers/modifies Pods; `kubectl port-forward` opens a tunnel that can **bypass ordinary Service dataplanes or NetworkPolicies**, so **port-forward success does not prove Pod-to-Service dataplane health**. Never use privileged debug, `hostNetwork`, `NET_ADMIN`, edit `iptables`, or create unauthorized test Pods.

## 17. Diagnostic Decision Tree: Right Stage, Right Test

~~~text
Client fails to call orders.shop.svc:80
    |
    v
[1] FQDN resolves to intended Service ClusterIP?
    |-- NO  -> DNS name/namespace/search, source DNS egress, CoreDNS
    |
    v
[2] Service exists, TCP/80, correct selector/targetPort?
    |-- NO  -> Service spec; compare declared vs intended
    |
    v
[3] EndpointSlices for this Service contain viable endpoints/ports?
    |-- EMPTY/NOT READY -> labels, readiness, rollout, manual Slice
    |-- PORT mismatch  -> targetPort numeric/named-port mapping
    |
    v
[4] Pod backend actually listening at selected PodIP:targetPort?
    |-- NO  -> app bind/config/startup; no automatic listener from containerPort
    |
    v
[5] From failing source Pod:
    DNS test / ClusterIP:port / each PodIP:targetPort
    |
    +-- DNS fail, ClusterIP works
    |         -> resolver path / source egress DNS
    |
    +-- PodIP works, Service path fails
    |         -> endpoint selection / dataplane / policy NAT behavior
    |
    +-- All remote TCP tests fail, local listener works
    |         -> source egress / dest ingress / CNI cross-node / route
    |
    +-- TCP works but HTTP/TLS fails
              -> Host/SNI/mTLS/proxy/app dependency
    |
    v
[6] Cross-check CNI verdict, service mesh, packet/path, UTC
    |
    v
Observed / Configured / Hypothesis -> approved change / verify / rollback
~~~

**Do not branch from a single error string.** For instance, DNS FQDN passing while direct ClusterIP fails could be NetworkPolicy blocking or Service endpoint/targetPort; inspect Service+EndpointSlice and direct Pod checks together. One healthy PodIP does not clear every endpoint when multiple backends exist.

## 18. 12-Step Field Runbook: From Symptom to Testable Hypothesis

### Step 1 — Lock Down Exact Client, Error, and Time Window

Record source Pod name/UID/namespace/node/labels, destination FQDN:port/protocol, request/trace ID, verbatim error, deadline, and UTC window. Distinguish ingress HTTP 503 from app TCP timeout instead of writing “Service down.”

### Step 2 — Lock Cluster/Context and Service Identity

Check `kubectl config current-context`, namespace, `kubectl -n shop get svc orders -o yaml`. Verify `Service.type`, ClusterIP/headless/ExternalName, `ports[].name/port/protocol/targetPort`, and `selector`. Avoid confusing an `orders` Service in a different namespace.

### Step 3 — Verify DNS from the Source

Read `resolv.conf` and look up the exact app hostname, DNS RCODE, and DNS egress policy. Once ClusterIP resolves accurately, move forward rather than keeping blame on DNS for TCP timeouts.

### Step 4 — Retrieve All EndpointSlices Matching the Label

Read all EndpointSlices with `kubernetes.io/service-name=orders`, checking `addressType`, `addresses`, `ports`, `conditions`, `targetRef`, and `nodeName`. If empty, follow the selector/readiness/manual Slice path.

### Step 5 — Cross-Check Pod Labels/Conditions and EndpointSlice `targetRef`

Run `kubectl get pods --show-labels`, `describe pod`, checking Pod UID, readiness events, and rollout timestamps. A `Running` Pod or ready image does not automatically belong to the Service.

### Step 6 — Cross-Check `targetPort` and App Listener

Read numeric/named Service `targetPort`; compare EndpointSlice resolved port, Pod declared port name/number, app logs, and actual listener (`0.0.0.0:8080` or `PodIP:8080`). If the app binds only `127.0.0.1`, changing Service `targetPort` will not fix it.

### Step 7 — Measure from the Exact Source Pod to the Service Path

Where permitted, issue a timeout-bounded request to `FQDN:servicePort`, then `ClusterIP:servicePort`. Log actual DNS answer, HTTP Host/SNI, and response. Do not substitute a debug Pod with different namespace/labels for the failing client without recording the delta.

### Step 8 — Probe Individual Endpoints Directly Under Control

Where policy/mesh/authorization permit, test `PodIP:targetPort` on each endpoint, noting ready/selected family/node. If only one Pod fails, suspect app listener/rollout/node rather than changing global Service `targetPort`.

### Step 9 — Analyze NetworkPolicies in Both Directions

Read all policies selecting the source Pod for Egress and destination Pods for Ingress; check namespace/pod selectors, ports/protocol, and union of rules. Do not overlook DNS UDP/TCP 53 or service mesh security policies.

### Step 10 — Check CNI Service Dataplane/Flow Evidence

If Service+EndpointSlice+listener are valid yet traffic still fails, check CNI implementation, kube-proxy/eBPF mode, policy verdicts, Pod/node placement, cross-node routes, and two-point captures. Never infer an eBPF dataplane is broken from an empty iptables table.

### Step 11 — Separate TCP Routing from TLS/HTTP/gRPC

Once TCP handshake is confirmed, examine Host/SNI, mTLS authz, ingress routing, HTTP status, backend request logs, and dependency latency. Do not tweak NetworkPolicy when logs confirm the backend already received the request and returned 500 due to an app error.

### Step 12 — Write O/C/H and Canary Before Changing Anything

Document **Observed**, **Configured**, **Hypothesis**, telemetry gaps, and falsifying tests. Any edit to `targetPort`, selector, readiness probes, or policies requires owner/approval, security review, baseline, canary/rollback, and post-change validation. Never create a cluster-wide allow-all policy just to test.

## 19. Eighteen Solved Diagnostic Scenarios

Each case simulates an **incident in an authorized test cluster**. Always log Kubernetes version/CNI mode, source Pod/node/labels, protocol, IP/port, and UTC. Errors like `timeout`, `refused`, and `503` do not map 1-to-1 to root causes across every proxy/dataplane.

### Scenario A — Service `targetPort=9090`, App Listens Only on `8080`

**Data:** Service `orders:80/TCP → 9090`; EndpointSlice lists `10.244.2.31:9090`. Pod `orders-a` logs `Listening on 0.0.0.0:8080`, direct `PodIP:8080` test returns HTTP 200, `Service:80` refused.

**Solution:** Mapping forwards to **9090**, where nothing listens. Strong evidence of **numeric `targetPort` mismatch**, not a DNS outage. Next step: verify Service template/owner and app listeners across all endpoints; update `targetPort` only via a change plan, then confirm EndpointSlice resolved port and client requests.

### Scenario B — Named `targetPort` Typo

**Data:** Service sets `targetPort: http-api`, whereas Pod container ports declare `name: http`, `containerPort: 8080`. App still listens on TCP/8080.

**Solution:** Kubernetes cannot resolve `http-api` from the Pod spec because names mismatch. Read `EndpointSlice.ports` and Service/Pod specs across all Pod versions rather than editing the app listener over a metadata typo. Check every Pod, as different versions may declare different named ports.

### Scenario C — Service Port 80 Differing from App Port 8080 Is Valid

**Data:** Service `port:80,targetPort:8080`, EndpointSlice TCP/8080, app listens on `0.0.0.0:8080`, requests to `Service:80` return 200.

**Solution:** There is no fault because Service port and target port differ. That is **normal port translation design**. Do not change `port: 8080` thinking “both ports must match”; doing so breaks existing API clients.

### Scenario D — Service Selector Misses Pod Labels

**Data:** Service `selector: app=orders`; Pods carry `app=order`. All Pods are Running/Ready. EndpointSlices for the Service contain zero usable addresses.

**Solution:** Selectors perform exact matching; `order` differs from `orders`. Check `kubectl get svc -o yaml`, `kubectl get pods --show-labels`, and EndpointSlices. Confirm intended labels/Deployment ownership before changing the selector or Pod template; never blindly edit both simultaneously.

### Scenario E — Pod `Running` Yet Not Ready

**Data:** Three Pods `Running`; one Pod fails readiness because `/ready` returns 503. Its EndpointSlice entry is unready, so the Service distributes only to the other two Pods.

**Solution:** Pod phase does not guarantee endpoint eligibility for new traffic. Inspect `kubectl describe pod`, readiness failure, EndpointSlice conditions/timestamps, and app dependencies. **Do not remove the probe** to inflate endpoint count while the app is unready.

### Scenario F — EndpointSlice Terminating

**Data:** Pod `orders-v1` terminates during a rolling update; EndpointSlice shows `terminating: true`, `serving: true`, and `ready` may be false per semantics. Some in-flight requests finish while new requests route to `v2`.

**Solution:** Termination/draining behavior cannot be inferred from `ready` alone. Review Deployment rollout timeline, Service traffic policy, controller mode, proxy retry logs, and actual endpoint selection. Never assume `serving:true` means clients must keep choosing that endpoint.

### Scenario G — Manual EndpointSlice in Wrong Namespace or Missing Label

**Data:** A selectorless Service intentionally uses custom EndpointSlices; the Slice was created in another namespace or lacks `kubernetes.io/service-name: orders`.

**Solution:** EndpointSlices must bind to the Service via matching namespace, label, and resource rules. Inspect Service type/selector, enumerate slices in the Service namespace, check labels/owner metadata, and verify addresses/ports. Do not “fix” it by adding a selector if external endpoint management is intentional.

### Scenario H — Stale PodIP Retained Briefly After Rollout

**Data:** Over a 90-second deploy window, ingress logs show attempts to `10.244.2.31:8080` after that Pod UID entered terminating; subsequent retries succeed on new endpoints.

**Solution:** Correlate selected backend vs Pod UID/EndpointSlice transition timelines and proxy upstream caches instead of blaming NetworkPolicy. A healthy post-deploy snapshot does not disprove the 90-second churn. Never manually edit controller-managed EndpointSlices.

### Scenario I — Default-Deny Ingress NetworkPolicy Blocks Backend

**Data:** Backend `orders` is selected by an Ingress policy with `ingress: []` and no other policy permits `frontend`. Service DNS/EndpointSlices/Pod listener are healthy; TCP from `frontend` times out while local app health is OK.

**Solution:** Consistent with ingress isolation lacking an allow rule, yet still verify CNI enforcement and drop verdict. Proper fix: a narrow allow rule matching source Pod/namespace and actual backend port `8080/TCP`. Never delete the namespace default-deny policy.

### Scenario J — Same-Namespace Ingress Allow Policy While Client Lives in `web`

**Data:** Backend policy in `shop` specifies `from.podSelector app=frontend`, whereas the real frontend lives in namespace `web`; a test frontend inside `shop` succeeds.

**Solution:** A standalone `podSelector` in an ingress peer selects Pods **in the same `shop` namespace**, excluding `web`. Combine `namespaceSelector` + `podSelector` inside **the same list item**. Inspect namespace labels and additive policy sets; avoid `namespaceSelector: {}` if it overly widens scope.

### Scenario K — Mis-Indented YAML Creates Overly Broad OR

**Data:** Security wanted only frontend Pods inside `team=commerce` namespaces, yet `from` lists two items: one `namespaceSelector: team=commerce` and one `podSelector: app=frontend`.

**Solution:** That specifies OR between all Pods in commerce namespaces and frontend Pods in the policy's own namespace, **not AND**. Rather than causing an outage, it silently creates security exposure. Fix via security review and lab label verification; never edit production policy indentation by intuition.

### Scenario L — Default-Deny Egress Breaks DNS Before Requesting Service

**Data:** Client Pod `web/frontend` cannot resolve the Service hostname while backend listener and EndpointSlice are valid. Source egress NetworkPolicy allows TCP/8080 to backend yet omits DNS UDP/TCP 53.

**Solution:** Investigate DNS egress first. Read `resolv.conf`, resolver Pod/NodeLocal path, and CNI drop logs. Distinguish hostname resolution failure from ClusterIP request failure; do not alter CoreDNS Service or `orders` `targetPort` while DNS egress remains blocked.

### Scenario M — Source Egress Denied Despite Backend Ingress Allow

**Data:** Backend `orders` policy permits `web/frontend` on `8080/TCP`, yet `frontend` has egress isolation permitting DNS only. Direct PodIP/Service TCP fails.

**Solution:** **Both source egress and destination ingress** must allow the flow. An allow rule on the backend cannot override a source egress deny. Check all policies selecting `frontend` and CNI flow verdicts; add a scoped egress rule via owner instead of enabling allow-all egress.

### Scenario N — NetworkPolicy Port 80/8080 and NAT Ordering

**Data:** An egress policy permits only destination TCP port 80 toward the Service CIDR; Service maps `80→Pod:8080`. On one CNI cluster traffic drops; on another, behavior differs.

**Solution:** NetworkPolicy and Service NAT hook ordering/peer matching carry dataplane-specific semantics. Never assert a port-80 rule is universally valid or broken across plugins. Check CNI docs/flow logs and translated tuples; align policies with Pod identity/port evidence before rollout.

### Scenario O — Cross-Node PodIP Timeouts, Same-Node Works

**Data:** App listener, Service mapping, and NetworkPolicies appear consistent. A `frontend` Pod on the same node as `orders-a` connects cleanly, while a `frontend` on another node times out to `orders-a`. Backend logs show no failed request attempts.

**Solution:** Suspect cross-node CNI underlay/overlay, encapsulation/MTU/node firewall, per-node policy enforcement differences, or node-level faults. Group failures by node; compare CNI counters/routes and bounded two-point captures. Do not edit global `targetPort` when direct success varies by node placement.

### Scenario P — IPv6 Fails While IPv4 Succeeds

**Data:** Dual-stack Service: IPv4 ClusterIP/EndpointSlices work, whereas IPv6 AAAA/IPv6 endpoint path times out against the same app port 8080.

**Solution:** Separate IPv4/IPv6 families, `addressType`, `ipFamilies`, Pod/node IPv6 routing, and NetworkPolicy family support. One passing IPv4 `curl` does not prove the IPv6 path; altering Service `targetPort` does not resolve IPv6-only routing/policy gaps.

### Scenario Q — Service Mesh mTLS Denial While NetworkPolicy Permits

**Data:** TCP connects cleanly to the sidecar, yet Envoy logs mTLS peer identity/RBAC denial. Service, endpoints, and CNI NetworkPolicies all permit the exact Pods.

**Solution:** **Mesh authentication/authorization** failure, not core Kubernetes NetworkPolicy. Inspect proxy/mesh policy logs, service account/workload identity, SNI, and mTLS mode. Never create allow-all policies or disable mTLS in production to test.

### Scenario R — Application HTTP Error Despite Healthy Underlying Network Layers

**Data:** T1 FQDN, T2 ClusterIP, and T3 PodIP all establish TCP cleanly; backend logs the request ID and returns HTTP 500 due to a database timeout.

**Solution:** Service targeting and L3/L4 paths are confirmed healthy for those requests/Pods; the fault sits in the **app/downstream dependency**. Do not modify `targetPort`, EndpointSlices, or NetworkPolicy. Inspect DB pool/service logs and request timelines; check remaining endpoints if intermittent.

## 20. Twenty Self-Assessment Exercises with Answers

### Exercise 1 — Distinguishing `servicePort` and `targetPort`

**Prompt:** Service has `ClusterIP=10.96.42.10`, `port: 80`, `targetPort: 8080`. Should an in-cluster client call port 80 or 8080 on the Service?

**Answer:** The client calls **`ClusterIP:80`** or the matching DNS name on port 80. The Service dataplane forwards to backend endpoints on TCP/8080. Differing numbers 80 and 8080 are valid.

### Exercise 2 — Is Declaring `containerPort` Mandatory for Numeric `targetPort`?

**Prompt:** The Pod app listens on `0.0.0.0:8080` yet the container spec omits `containerPort`; Service sets `targetPort: 8080`. Is routing guaranteed to fail?

**Answer:** No. For a **numeric `targetPort`**, declaring `containerPort` is typically unnecessary for the Service to deliver packets to that port number. What matters is the actual Pod listener, endpoint, and policy. `containerPort` is metadata and opens no socket.

### Exercise 3 — Which Name Does a Named Port Match?

**Prompt:** Service has `ports[].name: web`, `targetPort: api-http`. Pod declares `ports[].name: api-http`, `containerPort: 8080`. Does the named `targetPort` match?

**Answer:** Yes. `targetPort: api-http` resolves against the **container port name `api-http`** and does not need to match the Service port name `web`.

### Exercise 4 — Wrong Named `targetPort`

**Prompt:** Service sets `targetPort: http-api`, Pod declares only `name: http`, port 8080, while the app listens on 8080. Does fixing DNS solve it?

**Answer:** No. Align the named `targetPort` with the declared container port name and inspect the EndpointSlice resolved port. DNS only maps to the Service virtual IP and does not fix named-port lookup.

### Exercise 5 — Is Service Selector AND or OR?

**Prompt:** Service selector has `app=orders` and `component=api`. Is a Pod carrying `app=orders,component=worker` selected?

**Answer:** No. All label requirements in a Service selector must match simultaneously (AND). Deployment names or image tags never substitute for `metadata.labels`.

### Exercise 6 — Does Pod `Running` Guarantee EndpointSlice `ready`?

**Prompt:** Pod phase is Running, readiness probe is failing, Service selector matches. Can we claim the Pod is selected for new traffic?

**Answer:** Not safely. Check the Pod Ready condition, EndpointSlice conditions, and Service flags/traffic policy. `Running` proves neither readiness nor active endpoint selection.

### Exercise 7 — Why Fetch All EndpointSlices?

**Prompt:** A Service owns three EndpointSlices; a trainee reads one empty Slice. Can they conclude the Service has no endpoints?

**Answer:** No. Query all EndpointSlices labeled `kubernetes.io/service-name=orders` in the Service's exact namespace, checking `addressType`, `ports`, and `conditions`.

### Exercise 8 — `ready` vs `serving`

**Prompt:** Endpoint shows `ready:false`, `serving:true`, `terminating:true`. Are zero requests still hitting this endpoint?

**Answer:** No. It may be draining/terminating; traffic routing depends on Service/dataplane semantics and rollout timing, requiring logs and selected-endpoint evidence. Never extrapolate solely from a single boolean.

### Exercise 9 — Headless Service

**Prompt:** `clusterIP: None` and Service DNS returns Pod IPs. Must the Service have a ClusterIP VIP to debug `targetPort`?

**Answer:** No. A Headless Service lacks a virtual ClusterIP VIP like standard ClusterIP Services; DNS and client behavior differ. Analyze endpoints and direct Pod paths accordingly rather than blindly applying every ClusterIP lab test.

### Exercise 10 — Default-Deny Ingress

**Prompt:** A NetworkPolicy selects Pods `app=orders` with `policyTypes: [Ingress]`, `ingress: []`, and no other allow policy exists. Meaning?

**Answer:** It isolates inbound traffic to selected Pods without adding allow rules under core NetworkPolicy. The CNI must support/enforce it, and other layers may still apply. Never delete the policy to test production.

### Exercise 11 — Additive Allow Rules

**Prompt:** Policy A sets default-deny ingress for `orders`; Policy B selects the same Pods and allows `frontend` TCP/8080. Does Policy A's “deny” override Policy B?

**Answer:** Not in standard NetworkPolicy. Permitted traffic equals the **union of allow rules** across policies selecting the Pod for ingress. If B matches accurately, traffic is allowed on ingress—though source egress must also be checked.

### Exercise 12 — Ingress Allow Does Not Override Source Egress Deny

**Prompt:** Backend allows `frontend` ingress TCP/8080, while `frontend` egress policy permits DNS only. Is TCP to `orders` guaranteed?

**Answer:** No. An egress-isolated source Pod still requires an allow rule toward the backend. Inspect both directions and CNI verdicts rather than stopping at backend policy.

### Exercise 13 — Default Namespace for Peer `podSelector`

**Prompt:** A NetworkPolicy in `shop` specifies `ingress.from.podSelector app=frontend` without a `namespaceSelector`. Does it select `frontend` in namespace `web`?

**Answer:** No. A standalone peer `podSelector` matches Pods **only inside the policy's namespace**. Cross-namespace selection requires a matching `namespaceSelector`, combined in the same item if pairing with `podSelector`.

### Exercise 14 — AND vs OR in the `from` List

**Prompt:** How does `from: [{namespaceSelector: team=commerce, podSelector: app=frontend}]` differ from `from: [{namespaceSelector: team=commerce}, {podSelector: app=frontend}]`?

**Answer:** Single item = **AND** (namespace label AND Pod label). Two items = **OR** across all Pods in matching namespaces and `frontend` Pods in the policy's own namespace. The OR form can permit much more broadly than intended.

### Exercise 15 — DNS UDP and TCP

**Prompt:** Under egress default-deny, a client must resolve `orders.shop.svc.cluster.local`. Is allowing TCP/8080 to `orders` enough?

**Answer:** No. DNS resolver traffic must also be permitted along its actual path, typically UDP/53 and potentially TCP/53. CoreDNS/NodeLocal labels/IPs and NAT behavior vary by cluster; do not hardcode an unverified DNS selector.

### Exercise 16 — NetworkPolicy Exists Yet Plugin Does Not Enforce

**Prompt:** `kubectl get netpol` displays a default-deny policy, yet the Pod still receives traffic. Is the Kubernetes API definitely broken?

**Answer:** No. The API stores objects while enforcement belongs to the **CNI/plugin**; the plugin may ignore NetworkPolicy, another CRD policy may apply, or labels may not match. Inspect the active CNI, policy controller, and flow verdicts first.

### Exercise 17 — Direct PodIP Works, ClusterIP Fails

**Prompt:** From `frontend` Pod, `10.244.2.31:8080` returns 200 yet `10.96.42.10:80` times out. Is NetworkPolicy proven unrelated?

**Answer:** Not yet. Direct PodIP skips Service VIP selection, yet CNI policy/NAT hooks can match differently, or the Service selects a different endpoint. Check all EndpointSlices, `targetPort`, CNI translation/verdicts, and matching source/protocol/Host.

### Exercise 18 — Loopback Listener

**Prompt:** Inside `orders` Pod, `curl 127.0.0.1:8080` succeeds; from `frontend` to `PodIP:8080` it is refused. App logs `Listening on 127.0.0.1:8080`. Priority diagnosis?

**Answer:** The app binds **loopback** rather than PodIP/`0.0.0.0`. Local T4 success never proves remote Pod reachability. Verify app bind configuration rather than blindly modifying Service `targetPort`.

### Exercise 19 — 30-Second Failure During Rollout

**Prompt:** A new Pod stays Running yet NotReady for 30 seconds, leaving fewer Ready endpoints and ingress 503s during rollout; 10 minutes later all is healthy. Can we rule out an endpoint gap because things look healthy now?

**Answer:** No. Gather Pod condition timelines, rollout events, EndpointSlice updates, selected-upstream/no-healthy logs, and outage timestamps. Current snapshots cannot rewrite history.

### Exercise 20 — Minimal Checks Before Editing NetworkPolicy

**Prompt:** Service DNS works yet client times out; a teammate wants to delete all namespace NetworkPolicies “to test.” What is a lower-impact sequence?

**Answer:** Capture exact source labels/namespace, Service/EndpointSlice ports/readiness, actual Pod listener, read all ingress+egress policies, collect CNI verdicts/logs, and run bounded T1–T4 tests in an authorized scope. Only add a **narrow allow rule** once proven necessary, with security review/approval/canary/rollback. Never delete production default-deny policies.

## 21. Seven Capstone Labs: From YAML and Symptoms to Conclusions

All labs use **simulated output** suited for tabletop drills or an organization-authorized sandbox cluster. **Never run `kubectl apply/delete/patch/edit` on production clusters** from these examples. Read-only `kubectl get/describe/logs` commands below assume exact context/RBAC and authorized data.

### Lab A — Service with Wrong Numeric `targetPort`

**Reference setup:** `frontend` in namespace `web` calls `orders.shop.svc.cluster.local:80`. App `orders` listens on `0.0.0.0:8080/TCP`; intended Service mapping is `80→8080`.

**Provided logs:**

~~~yaml
# Current orders Service (intentionally faulty for lab)
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
spec:
  selector:
    app: orders
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 9090
~~~

~~~text
$ kubectl -n shop get endpointslices -l kubernetes.io/service-name=orders -o wide
... 10.244.2.31  9090/TCP  ...

$ backend app log
Listening on 0.0.0.0:8080; health ready

$ frontend test to PodIP:8080
HTTP 200

$ frontend test to Service:80
connect failed / refused
~~~

**Questions:** (1) Which port does the client call on the Service? (2) To which Pod port does the dataplane forward? (3) Is DNS broken? (4) What check verifies the app listener? (5) What pre-change step is needed?

**Analysis and answers:** The client calls `Service:80`, and the Service forwards to `PodIP:9090`; the app actually listens on **8080**. DNS success and direct `PodIP:8080` success support a numeric `targetPort` mismatch. Verify across **all endpoints** via Pod logs/`ss` where permitted. The owner confirms intended 8080 and applies the fix via a change plan/canary; afterwards, verify EndpointSlice port and T1/T2/T3. Never change `Service.port` to 8080 merely because the Pod listens on 8080.

### Lab B — Service Selector Differs from Pod Labels

**Design:** Service selects `app=orders,component=api`.

~~~yaml
# Service spec selector:
selector:
  app: orders
  component: api
~~~

~~~text
$ kubectl -n shop get pods -o wide --show-labels
orders-7f5bb ... Running 1/1 ... app=orders,component=worker
orders-91dab ... Running 1/1 ... app=orders,component=worker

$ kubectl -n shop get endpointslices -l kubernetes.io/service-name=orders -o yaml
items: []
~~~

**Questions:** (1) Why don't Running Pods become endpoints? (2) Is changing the selector to `component=worker` safe? (3) Besides selector mismatch, what else leaves endpoints empty?

**Answers:** Pods lack `component=api` required by the selector. Verify Deployment/Service intended ownership; `component=worker` may be a non-HTTP workload, so forcing the selector to workers risks misrouting and creating a new outage. Inspect Pod declarations, labels/`ownerReferences`, Service selector, readiness, and namespace. If Pods were meant to be `api`, fix Pod template/rollout or Service selector via the owner rather than turning every worker into an API endpoint blindly.

**Learning point:** “Pods exist” ≠ “Service has the right EndpointSlices.” Selector matching and endpoint readiness require independent verification.

### Lab C — Named Port Mismatch

**Design:** An `orders` Deployment `v1`/`v2` runs HTTP on port 8080. Service uses named targeting so backend Pods can define version-specific port numbers.

~~~yaml
# Service fragment
ports:
  - name: http
    protocol: TCP
    port: 80
    targetPort: http-api
~~~

~~~yaml
# Actual deployed container fragment
containers:
  - name: orders
    image: example.invalid/orders:v2-lab
    ports:
      - name: web
        protocol: TCP
        containerPort: 8080
~~~

~~~text
Pod logs: started API on 0.0.0.0:8080
Service: port 80, targetPort "http-api"
Pod declared port name: "web"
EndpointSlice: port resolution is not the expected TCP/8080
~~~

**Questions:** (1) Can `targetPort: 8080` be used instead of a name? (2) Why doesn't Service port name `http` fix this? (3) Why check both `v1` and `v2` Pods?

**Answers:** Service `targetPort` can be numeric **8080** or named **http-api**, subject to change review. When using a name, it must match each selected Pod's **declared container port name**; Service port name `http` identifies the Service port itself, not the Pod target name. If `v1` declares `http-api` while `v2` declares `web`, a rollout yields inconsistent endpoint resolution. Inspect EndpointSlice port groups, Pod specs per version, and selected endpoint/proxy logs rather than patching only `v1`.

### Lab D — Backend Default-Deny Ingress and Wrong Namespace Selector

**Topology:** `orders` Pods in `shop`; `frontend` Pod in `web`; CNI enforces NetworkPolicy. Backend listens on 8080 and EndpointSlices are Ready.

~~~yaml
# Existing policy, faulty because from.podSelector selects only shop/frontend.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-only-frontend
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

~~~text
frontend in web namespace:
  TCP to orders Service:80 -> timeout

debug Pod in shop with app=frontend:
  TCP to orders Service:80 -> success

orders app:
  local listener 0.0.0.0:8080
EndpointSlice:
  10.244.2.31 TCP/8080 Ready
~~~

**Questions:** (1) Does a client in `web` match `from.podSelector`? (2) Should we delete the policy to confirm? (3) What must be confirmed before designing an allow rule?

**Answers:** No; a standalone `podSelector` in an ingress peer selects **the same `shop` namespace**. Differing outcomes across namespaces support a source identity/policy mismatch hypothesis, yet still inspect CNI drop logs and ensure the debug Pod does not differ in routing/mesh/labels. Never delete production policies; owner/security team reviews `namespaceSelector`+`podSelector` scoped properly inside **the same peer item**, targeting only `app=frontend` Pods in the verified `web` namespace.

**Intended rule example (lab illustration only, do not apply to production):**

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: web
        podSelector:
          matchLabels:
            app: frontend
    ports:
      - protocol: TCP
        port: 8080
~~~

If `frontend` is also egress-isolated, a matching source egress allowance is required separately; an accurate ingress policy **is not enough alone**.

### Lab E — Default-Deny Egress Prevents DNS Resolution

**Data:** `frontend` Pod in namespace `web` fails hostname lookup via `kubectl exec`; egress default-deny NetworkPolicy selects `app=frontend` and allows TCP to `orders` Pods yet omits any DNS rule. Direct `PodIP:8080` from the same client succeeds in simulation.

~~~text
$ cat /etc/resolv.conf
nameserver 10.96.0.10
search web.svc.cluster.local svc.cluster.local cluster.local
options ndots:5

$ getent hosts orders.shop.svc.cluster.local
(no address / temporary resolution failure)

$ curl --connect-timeout 2 --max-time 5 http://10.244.2.31:8080/health
HTTP 200

$ kubectl -n shop get svc orders -o yaml
ClusterIP: 10.96.42.10; port 80; targetPort 8080
~~~

**Questions:** (1) Should Service selector/`targetPort` be edited? (2) What should the DNS allow rule select? (3) Why doesn't direct `PodIP` success prove the FQDN Service path works everywhere?

**Answers:** DNS lookup fails **before** any Service TCP connection. Inspect the resolver path and CNI drop verdicts from `frontend`, especially UDP/TCP 53 toward CoreDNS or active NodeLocal DNSCache. Any DNS allow rule must match the **actual resolver namespace/Pod labels/IP/hooks** per CNI rather than a guessed template. Direct PodIP skips DNS and Service selection and may traverse a different policy hook; Service mapping still requires a dedicated T2 ClusterIP check. Leave the Service untouched when evidence shows DNS egress is blocked.

### Lab F — Cross-Node Failure Despite Valid Service/EndpointSlice

**Data:** Backend `orders-a` `10.244.2.31:8080` on `node-2` and `orders-b` `10.244.3.32:8080` on `node-3`. EndpointSlices are Ready with `targetPort` 8080. `frontend` on `node-2` reaches `orders-a` yet fails to reach `orders-b`; `frontend` on `node-3` exhibits the symmetric inverse. Pod logs record no failed request entries.

**Sample investigation matrix:**

| Source | Target `orders-a`/`node-2` | Target `orders-b`/`node-3` | Meaning |
| --- | --- | --- | --- |
| `frontend`/`node-2` | Success | Timeout | Same-node works, cross-node fails |
| `frontend`/`node-3` | Timeout | Success | Symmetric pattern, suspect inter-node path |
| Backend local listener | `0.0.0.0:8080` | `0.0.0.0:8080` | Base listeners exist |
| EndpointSlice | Ready/TCP 8080 | Ready/TCP 8080 | Service metadata normal |

**Answer:** Suspect cross-node CNI/underlay/overlay, node firewall, MTU/tunnels, or node-level policy enforcement. Do not edit `targetPort` since both endpoints cleanly use TCP/8080 and failure tracks node placement. Next checks: CNI/node drop logs, route/encapsulation config, inter-node security groups, and bounded two-point captures **after owner authorization**. Overlay meshes or `hostNetwork` alter hypotheses per actual topology.

### Lab G — Intermittent 503 During Rolling Update

**Data:** Deployment scales from `v1` to `v2`. `v1` terminates while `v2` is Running before passing readiness. Ready EndpointSlice set briefly drops to one Pod; ingress logs no healthy upstream for several seconds. Post-rollout, all Pods are Ready and probes succeed.

**Analysis:** Consistent with an endpoint availability gap or proxy health-cache lag during rollout. Inspect rollout history/`kubectl describe` events, Pod condition timestamps, EndpointSlice transition telemetry if available, ingress upstream/no-healthy logs, `maxUnavailable`, `maxSurge`, readiness/`terminationGracePeriodSeconds`, and `preStop` per workload. Do not alter `targetPort` or strip readiness when target ports match. Apply approved canary rollout policies and observability.

### 21.1. Compliant Lab Conclusion Example

> Between 10:32–10:34 UTC, Service `shop/orders` exposes `ClusterIP:80` with `targetPort:9090`. EndpointSlice records selected TCP endpoint `10.244.2.31:9090`, whereas `orders-a` actually listens on `0.0.0.0:8080` and direct `PodIP:8080` returns HTTP 200. Requests from the exact source Pod via `Service:80` fail. This strongly supports a **Service `targetPort` mismatch against the backend listener**, though it does not prove every endpoint shares the mismatch until all Pod versions are checked. Proposed action: owner verifies source-of-truth config, rolls out a canary fix under change approval, then confirms EndpointSlice resolved port and HTTP responses from the live source—without touching DNS or NetworkPolicy without evidence.

## 22. Incident Report Template and Confidence Assessment

When handing off to Platform, CNI, or Security teams, an accurate report clearly states **which paths were measured, which sources were blocked, what API objects existed at the time, and which evidence remains missing**. Never substitute a vague “Kubernetes Service down” for facts.

### 22.1. Structured Report Template

~~~text
Incident ID / owner / collector:
UTC start/end, known clock skew:
Cluster/context/region, Kubernetes version (if known):
Service namespace/name/type/FQDN:
Source Pod name/UID/namespace/node, actual labels:
Source client library/proxy/sidecar, DNS/HTTP/TLS behavior:
Destination Service ClusterIP/family, service port/protocol/name:
Service spec.selector, targetPort numeric/named:
Expected Service target mapping per approved design:
EndpointSlices count, names, resourceVersions, addressType:
All endpoint addresses, ports, ready/serving/terminating:
Endpoint Pod UID/name/node/labels/Ready condition:
Actual app listening IP:port/protocol and evidence source:
Readiness probe path/port/status and event timeline:
Service externalTrafficPolicy/internalTrafficPolicy/topology if relevant:
CNI type/version/mode, kube-proxy/eBPF Service dataplane:
NetworkPolicy objects selecting source Pod for Egress:
NetworkPolicy objects selecting destination Pods for Ingress:
NamespaceSelector + podSelector labels, peer matching, port/protocol:
Additional CNI global policies and mesh authorization if any:
DNS resolver from source /etc/resolv.conf, DNS question/RCODE:
T1: FQDN:servicePort result, time, exact client/Host/SNI:
T2: ClusterIP:servicePort result, time:
T3: every selected PodIP:targetPort result, time:
T4: local loopback/PodIP listener tests in backend:
Connection errors: DNS, TCP SYN/RST, TLS alert, HTTP/gRPC status:
Proxy request ID, selected upstream IP:port, response details:
CNI flow verdict/drop reason if available:
Packet capture point, filter, translated tuple, drop count:
Pod rollout/EndpointSlice readiness/termination events:
Observed O1/O2/O3 + source + UTC:
Configured C1/C2 + manifest/app config + snapshot time:
Hypothesis H1/H2, evidence for/against and falsifying tests:
Which data is missing (RBAC, CNI logs, capture, historical events)?:
Proposed lowest-impact next verification:
If change: owner, security approval, canary, rollback, monitoring:
After-change verification at correct source and all affected endpoints:
Evidence confidentiality / retention / redaction:
~~~

### 22.2. Conclusion Example: Wrong `targetPort` (Strong Evidence)

> Within 10:30–10:32 UTC, Service `shop/orders` showed `port:80,targetPort:9090`, and the Service's EndpointSlice listed `10.244.2.31:9090/TCP` as ready. Backend `orders-a` was confirmed listening only on `0.0.0.0:8080/TCP`. From the exact failing `frontend` Pod, direct `PodIP:8080` returned 200 while `Service:80` failed to connect. Together, these observations **strongly support** a numeric `targetPort` mismatch on the checked endpoint; state of remaining endpoints is unconfirmed until all are measured. Next step: owner reconciles Service spec against app deployment source-of-truth, canaries the port fix, and verifies EndpointSlice/responses with a rollback plan.

### 22.3. Conclusion Example: NetworkPolicy Requiring Additional Evidence

> Client `web/frontend-abc` fails reaching `shop/orders:80` with a TCP timeout; Service DNS, EndpointSlice TCP/8080 Ready, and app listener are verified. Backend NetworkPolicy currently permits only `app=frontend` inside namespace `shop`, whereas the source resides in `web`. This is **consistent with** an ingress policy peer mismatch, though we still must verify whether another policy permits the flow and inspect CNI enforcement/drop verdicts at outage time. Deleting default-deny is unwarranted. Next checks: build a full ingress/egress policy matrix and examine flow logs; if denial is confirmed, design a narrowly scoped cross-namespace allow rule via security review/canary.

### 22.4. Report Example When Fault Location Is Not Yet Isolated

> DNS and Service metadata appear consistent, yet CNI logs and backend captures are currently unavailable. A direct PodIP probe failed from a debug Pod in another namespace; because source labels and traffic paths differ from the live application, that test does not isolate the drop point. Evidence is not yet sufficient to blame Service `targetPort`, EndpointSlice, or NetworkPolicy. Next step: run bounded T1–T3 tests from the exact failing Pod or gather authorized CNI flow telemetry, aligning listener/status checks to exact endpoints and UTC.

### 22.5. Separating Three Types of Information

| Category | Example | How to document |
| --- | --- | --- |
| **Observed** | `EndpointSlice.ports[0].port=9090` at 10:31 UTC; direct `PodIP:8080` HTTP 200 | Source/command/Pod UID/time |
| **Configured** | Manifest in Git specifies `targetPort:8080` | Version/branch/timestamp; does not prove applied live |
| **Hypothesis** | Dataplane forwards to a port lacking a listener | Falsifying test: PodIP:9090 capture, selected endpoint logs |

If Git declares `8080` while the live Service reports `9090`, that is **configuration drift**—never state “`targetPort` is 8080” just because source control intended it.

## 23. Operational Safety and Risks of Rushed Fixes

### 23.1. Actions That Are Not Read-Only Diagnostics

| Rushed action | Risk |
| --- | --- |
| Deleting default-deny NetworkPolicy | Opens cross-namespace/tenant traffic against security policy |
| Creating allow-all egress/ingress | Exposes internal services and obscures root cause |
| Changing `Service.targetPort` for all clients | Breaks traffic onto non-listening ports or wrong workloads |
| Widening `Service.selector` to `{}` or broad labels | Routes traffic to non-API Pods, harming security/availability |
| Blindly setting `publishNotReadyAddresses: true` | Sends traffic to unready endpoints where applicable |
| Disabling readiness/liveness probes | Routes requests to unhealthy Pods, masking app faults |
| Running `kubectl delete endpointslice` | Drops endpoint state, disrupts traffic and forensic evidence |
| Restarting kube-proxy/CNI agents cluster-wide | Broad impact, mutates state, impairs forensics |
| Launching unauthorized privileged/hostNetwork/NET_ADMIN Pods | Expands attack surface, impacts node/dataplane |
| Using `kubectl port-forward` and claiming network healthy | Port-forward tunnels around the Service dataplane |
| Unbounded/full-payload packet capture | CPU/disk strain and PII/secret exposure |
| Disabling mTLS/TLS verification | Weakens authentication and hides cert/identity failures |

Specifically, NetworkPolicy is a **security boundary** and must never be deleted arbitrarily just to test connectivity. Modifying a shared rule can affect many workloads sharing labels; inspect all namespace/Pod labels in scope first.

### 23.2. Criteria for Permitted Active Tests

Probes should target a **non-sensitive health endpoint** from one authorized source with low count, short timeouts, and zero side effects. Testing app POST or gRPC mutations requires business-contract idempotency or a sandbox environment; never infer safety for mutating methods from HTTP GET examples.

### 23.3. Sensitive Data in Logs and Manifests

`kubectl get pod -o yaml` may contain environment variables, annotations, and image registry references; `kubectl logs` may leak tokens, customer IDs, or URLs. Packet captures can expose HTTP headers/cookies, tenant IPs, or certificate metadata. Collect only required fields, redact secrets, enforce RBAC/retention/encryption policies, and avoid pasting raw YAMLs or pcaps into public tickets.

### 23.4. Owner-Driven Changes with Baseline, Canary, and Rollback

If `targetPort` is proven wrong, the authorized owner fixes the **source-of-truth** and rolls out a canary, validating EndpointSlice resolved ports, app listeners, and T1/T2/T3. If policy blocks validly required traffic, obtain security review for an allow rule **scoped tightly to namespace/labels/ports**, canary it, and verify no unintended access opened. If readiness fails, fix the probe or underlying app dependency rather than forcing Ready state. Declare resolution only after measuring the **exact original failing source, all relevant endpoint cohorts, return paths, HTTP/gRPC success, and absence of regression**.

## 24. Final Checklist, Summary Diagram, and References

### 24.1. End-to-End Diagnostic Checklist from Source Pod to Backend

- [ ] Recorded verbatim original error, UTC, source Pod UID/name/namespace/labels/node.
- [ ] Identified Service FQDN, namespace, actual ClusterIP/family, and service port.
- [ ] Did not assume the cluster domain is always `cluster.local`.
- [ ] Identified Service type (`ClusterIP`/`headless`/`ExternalName`/`NodePort`/`LoadBalancer`).
- [ ] Distinguished `port`, `targetPort`, `nodePort`, `containerPort`, and actual listener.
- [ ] Verified exact protocol (`TCP`/`UDP`/`SCTP`) and Service port name when multiple ports exist.
- [ ] Distinguished numeric `targetPort` from named `targetPort` (which must match Pod declaration).
- [ ] Did not treat `containerPort` metadata as opening a socket.
- [ ] Read Service `selector` and all relevant Pod labels/conditions.
- [ ] Recognized `Running` Pods can still be NotReady or unselected by the Service.
- [ ] Read **all** EndpointSlices matching `kubernetes.io/service-name` in the Service namespace.
- [ ] Recorded EndpointSlice `addressType`, addresses, ports, and `ready`/`serving`/`terminating` conditions.
- [ ] Recorded endpoint `targetRef`/Pod UID to avoid reused-IP confusion.
- [ ] Checked readiness probes and rollout timelines before labeling something an endpoint gap.
- [ ] Distinguished selector Services from manually managed EndpointSlice Services.
- [ ] Refrained from editing controller-managed EndpointSlices manually.
- [ ] Verified whether the backend app binds `0.0.0.0`/`PodIP` vs `127.0.0.1`.
- [ ] Did not use in-Pod `curl 127.0.0.1` to claim remote Pod connectivity.
- [ ] Read NetworkPolicies **selecting source Pod Egress** and **destination Pod Ingress**.
- [ ] Checked `policyTypes`, selectors, ports/protocols, namespace labels, and union of allow rules.
- [ ] Remembered standalone peer `podSelector` in ingress rules matches only the same namespace.
- [ ] Distinguished single-item `namespaceSelector`+`podSelector` (**AND**) from two list items (**OR**).
- [ ] Avoided widening selectors to `{}` or deleting default-deny just to test.
- [ ] Verified DNS egress UDP/TCP 53 and actual resolver (CoreDNS/NodeLocal/custom).
- [ ] Separated DNS resolution failures from TCP connectivity failures.
- [ ] Did not assume NetworkPolicy object existence guarantees CNI enforcement.
- [ ] Checked CNI mode, Service NAT/policy hook ordering when interpreting `ipBlock`/Service VIPs.
- [ ] Executed T1 FQDN, T2 ClusterIP, T3 PodIP, and T4 local listener tests within authorized scope.
- [ ] Did not treat one healthy endpoint as guaranteeing all EndpointSlices are healthy.
- [ ] Logged HTTP Host, TLS SNI, and mTLS identity whenever direct PodIP tests differ from Service tests.
- [ ] Accounted for Ingress/Gateway/service mesh proxies and authorization beyond NetworkPolicy.
- [ ] Accounted for cross-node CNI, MTU, policy enforcement, or traffic topology when node-correlated.
- [ ] Checked IPv4/IPv6 `addressType` independently on dual-stack Services.
- [ ] Did not label HTTP 503 as NetworkPolicy deny when proxies can generate 503 locally.
- [ ] Distinguished connection refused, timeout, TLS alert, and HTTP 404/502/503/504.
- [ ] Correlated client/backend request IDs, selected upstreams, and exact timestamps.
- [ ] If capturing packets, recorded interface/netns, pre/post-translation tuples, filter/drops/UTC window.
- [ ] Did not equate missing capture packets with wire loss without assessing capture drops/filters.
- [ ] Did not cite `port-forward` success as proof of Service dataplane health.
- [ ] Avoided requesting privileged debug Pods if barred by RBAC/security.
- [ ] Did not edit Service/NetworkPolicy/readiness or restart cluster components “for quick elimination.”
- [ ] Separated Observed/Configured/Hypothesis and documented remaining unknowns.
- [ ] Secured owner, security review, canary, rollback, and verification criteria before applying changes.

### 24.2. Five-Question Memory Tree

~~~text
1. Right hostname and Service:port?
   -> DNS, namespace, ClusterIP, protocol

2. Right endpoint and port?
   -> Service selector, EndpointSlices, targetPort, readiness

3. App on PodIP:port actually listening?
   -> bind address, Pod UID, app logs, local/direct tests

4. Is source permitted to reach backend?
   -> NetworkPolicy egress+ingress, DNS, CNI, cross-node path

5. If TCP works, which layer is failing?
   -> TLS/mTLS, Host/HTTP/gRPC, Ingress/mesh, app/dependency
~~~

### 24.3. Session Wrap-Up

A high-quality conclusion answers **exactly which Service port the client called, which EndpointSlice/PodIP:targetPort was selected, whether the app had a live listener, and which policies matched the flow**, complete with timestamps and probe origins. A plausible-looking YAML file or `Ready` Pod never replaces client-request, socket, CNI-verdict, or selected-upstream evidence. **Verify first, fix the right configuration source second**, preserving trust boundaries with a rollback plan.

### 24.4. Official References for Cluster Version Verification

The following upstream Kubernetes links help verify API schemas and version-specific differences across Kubernetes/CNIs:

1. [Services in Kubernetes](https://kubernetes.io/docs/concepts/services-networking/service/) — selectors, Service ports, `targetPort`, headless, traffic policy.
2. [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — endpoints, ports, `addressType`, and readiness/termination conditions.
3. [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — isolation, peer selectors, additive rules, and CNI dependency.
4. [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — DNS names, search paths, and resolver behavior.
5. [Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/) — methods for checking Services, DNS, and endpoints.

For Cilium, Calico, Antrea, or cloud-managed Kubernetes, consult the **exact plugin/product/version documentation** for policy NAT ordering, flow verdicts, mesh interactions, and topology behavior. Upstream docs do not specify how every CNI dataplane plugin behaves internally.

## Conclusion

**Lesson conclusion:** To isolate an unreachable Kubernetes Service, systematically separate **Service DNS/ClusterIP:port**, **`targetPort`**, **EndpointSlice address/port/conditions**, **actual Pod listener**, and **NetworkPolicy ingress/egress**. No single probe or `Pod Running` snapshot proves the cause. Inspect resources/labels/policies in the exact namespace, test from the exact client, and compare against controlled direct endpoint probes; use logs, packet captures, and timelines where needed. Modify Service specs, readiness, or NetworkPolicies only after proving the failing layer with owner sign-off, approval, canary, and rollback.