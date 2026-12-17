# Controlling Ingress and Egress Traffic

A container may run from an image that has already been scanned for vulnerabilities, has an SBOM, and has a valid signature, yet still serve as an entry point if **its service is exposed too broadly** or **processes inside can freely connect outbound**. For example: an internal API is exposed via a port published on all node interfaces; a compromised Pod sends data to an external endpoint; or an application in a testing namespace can access another system's database because there are no network isolation policies.

In the **DEVSECOPS_CONTAINER_SECURITY** module, container security spans the entire lifecycle **build → distribution → running workloads**: image design, vulnerability scanning, SBOM, registry protection, Linux privileges, secrets, Pod/Kubernetes policies, runtime observability, and incident response. This lesson in the **Container Networking** chapter focuses on designing, implementing, and **practically verifying** both directions of traffic:

- **Ingress (inbound):** who is allowed to initiate connections to a container/Pod, over which port and protocol?
- **Egress (outbound):** which services is a container/Pod allowed to actively connect to, on internal networks or the Internet?

The goal is to build a **default-deny, allow-as-needed** policy, combining L3/L4 controls with application authentication, TLS, DNS, runtime policies, and monitoring capabilities. A policy is only considered effective when there are **tests for both allowed and blocked paths**.

## Learning Objectives

After this lesson, learners can:

1. Map ingress/egress flows from client through Load Balancer/Ingress/Service to Pod, and from Pod to database, DNS, and external APIs.
2. Distinguish Docker port publishing, host firewall, bridge network, Kubernetes Service, and NetworkPolicy.
3. Explain the **additive** behavior of Kubernetes NetworkPolicy; design default-deny ingress/egress and minimal allowlists.
4. Write NetworkPolicy rules by Pod/namespace label, protocol, port, and CIDR; understand limitations regarding FQDN, DNS, NAT, and host networking.
5. Conduct a lab proving that connections are denied after default-deny, allowed after adding the exact policy, and still blocked for unauthorized sources.
6. Build a checklist for monitoring, incident handling, and verifying network security when deploying containers.

## 1. Threat Model: Protecting Both Directions of Traffic

An example system consists of a web frontend, an API backend, a database, and an external update service:

```mermaid
flowchart LR
    U["Internet user"] --> G["Gateway / Ingress / LB"]
    G --> F["frontend Pod"]
    F --> A["api Pod"]
    A --> D["database"]
    A --> DNS["DNS resolver"]
    A --> X["Partner API / Internet"]
    T["Compromised Pod"] -. "Lateral movement" .-> D
    T -. "Data exfiltration" .-> Y["Unauthorized endpoint"]
```

Not every arrow in the diagram should be allowed. Each communication path needs a **source, destination, initiation direction, protocol/port, identity, and business justification**.

| Flow | Necessary Example | Risk if Over-Permitted | Typical Constraint |
| --- | --- | --- | --- |
| Ingress Internet → frontend | HTTPS to public gateway | Exposing admin or backend ports | Expose only the gateway, TLS, auth/WAF/rate-limit as required |
| Ingress frontend → API | TCP 8080 from Pod `app=frontend` | Any Pod in the cluster calling the API | Allow only trusted source Pods/namespaces |
| Ingress API → database | TCP 5432 from Pod `app=api` | Lateral movement and unauthorized queries | Database allows only the specific application workload |
| Egress API → DNS | UDP/TCP 53 to designated DNS | Arbitrary resolution, DNS tunneling | Managed resolver only; combine with DNS logging |
| Egress API → partner | HTTPS 443 to partner service | Data exfiltration to unknown endpoints | Egress gateway/proxy, firewall/ACL, TLS verification |
| Egress workload → metadata/node | Link-local address or node API | Credential or node information leakage | Block by default, protect metadata endpoint and node services |

**Ingress** controls who can enter the application; **egress** restricts what the application can do after being exploited. Blocking ingress does not stop a malicious dependency inside a Pod from opening outbound connections. Conversely, controlling only egress does not prevent an internal service from being called without authorization.

### Design Principles

1. **Least privilege:** do not use `allow all` rules just to troubleshoot connectivity issues.
2. **Defense in depth:** NetworkPolicy/host firewall is one layer; applications still need authentication, authorization, TLS/mTLS, and secret controls.
3. **Default deny + allowlist:** define the exact required flows before opening connections.
4. **Authentication and verification:** distinguish "routable to" from "authenticated to use the service"; test from both authorized and unauthorized sources.
5. **Continuous observability:** access-controlled logs/flow records with sensitive data filtered; alert on drift between policy and actual traffic.

## 2. Understanding Container Network Control Layers

| Layer | Example | What It Controls | What It Cannot Replace |
| --- | --- | --- | --- |
| Docker network/port | User-defined bridge, `-p`, `--network host` | Container network placement and published host ports | Host firewall, application authentication, egress policy |
| Host/cloud network | Node firewall, security group, subnet ACL | Traffic across interfaces/nodes/subnets | Granular Pod identity; in-app permission checks |
| Kubernetes Service/Gateway | ClusterIP, NodePort, LoadBalancer, Ingress/Gateway | Routing/exposing services externally | NetworkPolicy specifying allowed caller sources for a Pod |
| Kubernetes NetworkPolicy | `Ingress`, `Egress`, Pod/namespace selector | L3/L4 flows to/from Pods when enforced by CNI | URL/FQDN, HTTP method, TLS identity, user information |
| Extended CNI / egress gateway | DNS/FQDN, IP, and identity policies depending on plugin | Additional controls depending on implementation | A universal standard not requiring vendor/config verification |
| Service mesh / L7 gateway | HTTP route, mTLS, API auth/rate-limit | Service identity and request content if traffic passes through proxy | Network namespace isolation, port publishing, node firewall |

**Key takeaway:** You can create a `NetworkPolicy` object in Kubernetes and still have the cluster **not enforce it** if the CNI/network plugin does not support it or enforcement is disabled. A successful `kubectl apply` only proves the API accepted the configuration; actual connectivity testing is required.

## 3. Docker: Controlling Ingress from Port Publishing

### 3.1 Published Port vs. Application Listening Port

Containers on a user-defined bridge network can listen on internal ports. An `EXPOSE 8080` instruction in a Dockerfile **does not automatically publish** that port to the host. On Linux Docker Engine, when publishing:

```bash
# Illustrated in a lab environment with administrative privileges.
docker run --rm -d --name demo-web \
  -p 127.0.0.1:8080:80 \
  nginx:stable-alpine
```

The option `127.0.0.1:8080:80` requests binding on the **Docker host** loopback, reducing reachability across interfaces compared to `-p 8080:80` (which typically binds all interfaces depending on daemon configuration). Test:

```bash
curl -I --max-time 3 http://127.0.0.1:8080/

docker port demo-web
docker inspect --format '{{json .NetworkSettings.Ports}}' demo-web
```

**Expected result:** HTTP response from localhost and binding showing `127.0.0.1:8080`. For Docker Desktop, loopback may be forwarded across the host/VM; test from an external machine on the network before claiming the port is unreachable from outside. Older Docker Engine versions had cases where machines on the same L2 could reach ports published on loopback; do not rely solely on a bind mechanism to protect sensitive services.

```bash
# Clean up the exact lab container created.
docker rm -f demo-web
```

Dangerous configuration example:

```bash
# Do not run on a host with a public interface without evaluation!
docker run --rm -p 8080:80 nginx:stable-alpine
```

If the application on port 8080 is an internal admin console, publishing on all interfaces can expose it. Use appropriate firewalls, reverse proxy/TLS, and authentication; do not assume the network is automatically safe because the image specifies `USER nonroot`.

### 3.2 User-Defined Bridge, Internal Networks, and Egress

A user-defined Docker bridge allows containers in the **same network** to communicate with each other by default design. Do not treat creating a bridge as a replacement for a firewall between workloads on the same bridge.

```yaml
# compose.yaml — architecture illustration example, not for production execution.
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - frontend

  worker:
    image: busybox:1.36.1
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - private

networks:
  frontend: {}
  private:
    internal: true
```

`internal: true` configures a Docker network without outbound connectivity via that network's normal routing mechanism, making it suitable as an additional layer for backend container groups. It is **not a comprehensive egress policy**: a container attached to another network, host networking, Docker socket, or an authorized proxy can still create an outbound path. Check network attachments, Compose edit permissions, and host firewall before confirming the isolation scope.

In critical host environments, control the firewall according to the corresponding Docker mechanism and understand the impact of NAT/port publishing (for example, the `DOCKER-USER` chain with supported iptables implementations). Some host firewall setups such as UFW may not filter Docker-published traffic the way operators expect. **Test from an actual external machine** and follow the documentation for your specific Docker/firewall version before modifying system rules.

### 3.3 Notes on Using Host Networking

Docker's `docker run --network host` or Kubernetes `spec.hostNetwork: true` shares the network namespace with the node, tying the container's loopback, ports, and routing to the host. Standard NetworkPolicy behavior for host-network Pods depends on the CNI; some implementations do not enforce it the same way as for regular Pod networks. Therefore, do not use host networking merely to "fix network errors" without review, especially in multi-tenant applications.

## 4. Kubernetes: Services Route, NetworkPolicy Decides Pod Flows

A request from the Internet typically traverses a LoadBalancer/Ingress Controller/Gateway, then a Service to a Pod endpoint. Distinguish their functions:

```mermaid
flowchart LR
    C["Client / API caller"] --> LB["External LB / Gateway"]
    LB --> IC["Ingress controller / proxy"]
    IC --> S["Service ClusterIP"]
    S --> P["Backend Pod :8080"]
    NP["NetworkPolicy ingress"] -. "Selects allowed peer and port to Pod" .-> P
    P --> DB["DB Pod / external DB"]
    EP["NetworkPolicy egress"] -. "Selects allowed peer/CIDR and port leaving Pod" .-> DB
```

- `ClusterIP` is a virtual/Service target address, typically used within the cluster; it does not authenticate callers by itself.
- `NodePort` and `LoadBalancer` can open network paths from outside the cluster via nodes or LBs, depending on the environment. `Ingress`/`Gateway` defines HTTP/TLS routing per controller, without automatically ensuring all backend Pods have source restrictions.
- Standard `NetworkPolicy` applies to **selected Pods**, governing L3/L4 traffic. Connections to a Service may be NATed to a Pod; whether policy and `ipBlock` are evaluated pre- or post-NAT depends on the network plugin and configuration.
- The port in a NetworkPolicy is the **destination port of the connection to the Pod or destination**, not automatically the external LoadBalancer port.

**Example:** A Service exposes port 443/TLS at the gateway but forwards HTTP to backend Pods on port 8080. The backend's ingress policy typically allows **the gateway/controller source Pods** to port 8080, rather than opening 443 to all clients at the backend.

## 5. How Does NetworkPolicy Work?

### 5.1 Selected Pods and Default Behavior

A Kubernetes `NetworkPolicy` includes:

- `metadata.namespace`: the namespace containing the policy, which is also the scope of `spec.podSelector` selecting the **target or source Pods to which the policy applies**.
- `spec.podSelector`: Pods governed by the policy; `{}` selects all Pods in the namespace.
- `spec.policyTypes`: `Ingress`, `Egress`, or both.
- `spec.ingress[].from`: sources allowed to initiate connections to the selected Pods.
- `spec.egress[].to`: destinations that the selected Pods are allowed to initiate connections to.
- `ports`: allowed protocol and destination port, e.g., TCP 8080 or UDP/TCP 53.

When no NetworkPolicy selects a Pod for a given direction, that direction is **generally unrestricted by NetworkPolicy**. Once a Pod is isolated for ingress/egress, only traffic matching **at least one** allow rule in that direction is permitted (aside from specified/implementation exceptions such as traffic to and from the node).

### 5.2 Policies Are a UNION, No DENY Priority Order in the Standard API

Standard NetworkPolicies selecting the same Pod **additively combine their allow rules**:

```text
Allowed Ingress = union(ingress rules of policies selecting that Pod)
Allowed Egress  = union(egress rules of policies selecting that Pod)
```

There is no ordered priority `DENY` rule in the standard NetworkPolicy API. If you add an `allow-all` policy, it can nullify the default-deny intent of other policies for the selected Pods. To narrow permissions, you must **modify/remove the overly broad allow rule** or use an extended policy mechanism specifically designed with deny semantics.

A connection **between two Pods** must be allowed on both sides if both are isolated in the relevant direction: **egress of the source Pod** and **ingress of the destination Pod**. When one side is not isolated, there is no NetworkPolicy rule in that direction to block it; other firewall/CNI layers may still apply.

### 5.3 Default-Deny in Both Directions

For an application namespace, the minimal policy is:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Because there are no `ingress:` or `egress:` rules, the policy selects every Pod in the namespace and adds no permitted connections in either direction. Other allowlist policies can add exceptions as required. **After enabling default-deny egress, DNS and connections to databases/telemetry may also be blocked**, so a dependency list must be prepared prior to rollout.

### 5.4 Selector Logic: AND vs. OR Is a Common Trap

A `from` item containing **both** `namespaceSelector` and `podSelector` means **AND**: Pods with the matching label **in a namespace** with the matching label. Two separate items in the same list mean **OR**.

```yaml
# Strict example: only Pod app=gateway in a namespace with team=edge.
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: edge
        podSelector:
          matchLabels:
            app: gateway
    ports:
      - protocol: TCP
        port: 8080
```

```yaml
# CAUTION: two separate items = allows EVERY Pod in namespace team=edge
# OR any Pod app=gateway in the current namespace.
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: edge
      - podSelector:
          matchLabels:
            app: gateway
    ports:
      - protocol: TCP
        port: 8080
```

Both snippets are only `ingress` excerpts, not complete NetworkPolicy manifests. Before using, verify the **actual labels** of the namespace and Pods. Labels can be modified by users with Pod/namespace edit permissions, so RBAC, admission/GitOps, and label governance are also part of the trust model.

## 6. Designing Ingress Allowlists: Only the Right Caller and Port

Suppose the backend API has label `app: api`, and only the frontend in the same namespace with `app: frontend` is allowed to call TCP 8080:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-from-frontend
spec:
  podSelector:
    matchLabels:
      app: api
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
```

With default-deny ingress applied to the API, this policy opens only the specified entry path. However, **the source frontend Pod still needs allowed egress** if it is also subject to default-deny egress. Both directions must be reviewed against the dependency graph.

### Ingress Controller in Another Namespace

If the gateway is a Pod labeled `app: controller` in namespace `ingress-system`, use `namespaceSelector` **together with** `podSelector` in a single item:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: backend-from-ingress-controller
spec:
  podSelector:
    matchLabels:
      app: backend
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-system
          podSelector:
            matchLabels:
              app: controller
      ports:
        - protocol: TCP
          port: 8080
```

The label `app=controller` is an example assumption; check the actual labels from your Helm chart/Ingress Controller. `kubernetes.io/metadata.name` is a namespace label provided by Kubernetes in supported versions. If the gateway runs with **hostNetwork** or is an external LoadBalancer device, the source IP observed at the destination Pod may differ; examine the specific CNI, SNAT, and packet path before applying selectors.

### What Ingress Policy Does Not Protect

A source permitted to **connect over TCP** must still authenticate at the application layer. NetworkPolicy does not read JWTs, inspect the HTTP method `POST /admin`, handle credentials, or replace TLS/mTLS. A Pod with an authorized label, if compromised, can still send malicious requests within that scope.

## 7. Designing Egress Allowlists: Dependencies, DNS, and the Internet

### 7.1 Allowing the API to Call an Internal Database

Suppose the API and database are in the same namespace, with labels `app=api` and `app=db`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-to-database
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: db
      ports:
        - protocol: TCP
          port: 5432
```

If the database has default-deny ingress, **it also needs a policy allowing the API source**. Access from the API to Service `db:5432` is typically handled by the CNI as a connection to the backend Pod; if your organization uses a special proxy/service mesh architecture, verify the actual path.

### 7.2 Allowing Controlled DNS

A typical default-deny egress also blocks name resolution to CoreDNS. Example when DNS Pods reside in namespace `kube-system` and carry label `k8s-app=kube-dns`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-cluster-dns
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Egress]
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

The two selectors in the same `to` item are ANDed, selecting only the intended DNS Pods in `kube-system`. **Before applying**, check `kubectl -n kube-system get pods --show-labels` and the CoreDNS Service endpoints. Not every cluster uses the label `k8s-app=kube-dns`; it may use NodeLocal DNSCache, a host-network DNS proxy, or an external DNS service. In those cases, the DNS Pod policy above may **not match the actual path**; adapt it to the cluster's CNI/DNS and test `nslookup` after blocking.

Do not treat opening UDP/TCP 53 to the entire Internet as the default DNS solution. DNS traffic can contain sensitive domain names and can also be abused as a data exfiltration channel; apply DNS logging, resolution policies, and egress controls at additional layers.

### 7.3 Allowing External Cluster CIDRs: Awareness of IPs and NAT

Standard NetworkPolicy provides `ipBlock`, illustrated with a documentation-reserved CIDR on the HTTPS port:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: worker-to-approved-cidr
spec:
  podSelector:
    matchLabels:
      app: worker
  policyTypes: [Egress]
  egress:
    - to:
        - ipBlock:
            cidr: 203.0.113.0/24
      ports:
        - protocol: TCP
          port: 443
```

`203.0.113.0/24` is a TEST-NET range used solely as an example, **not intended as an actual destination**. Replace it with a real CIDR owned/approved by your organization, and evaluate both IPv4/IPv6 if the cluster is dual-stack. `ipBlock` is better suited for managed IP ranges outside the cluster; when selecting **Pods**, prefer Pod/namespace selectors to avoid depending on ephemeral Pod IPs.

There is no universal guarantee on whether policy sees IPs **before or after NAT/SNAT/DNAT** across all Service/LoadBalancer paths; this depends on the CNI, routing, and policy enforcement. Test on the actual cluster before concluding which CIDRs are permitted.

### 7.4 FQDN, HTTPS, and Egress Gateways

Standard Kubernetes NetworkPolicy **has no `allow *.partner.example.com` rule** and does not understand URL paths, headers, or certificate identities. Allowing TCP 443 to `0.0.0.0/0` can still permit connections to many unnecessary systems.

If egress to endpoints with changing IPs or cloud SaaS is needed:

- Use an egress proxy/gateway with a domain/API allowlist, DNS policy, logging/auditing, and TLS validation.
- Or use **CNI-specific** FQDN-aware policy capabilities if available, and verify how they handle DNS caching, TTL, IPv6, and queries that bypass CNI-observed DNS.
- Restrict the accounts/credentials the workload can use, and block access to metadata services and node endpoints at the infrastructure layer; evaluate exceptions for node traffic separately.
- Continue verifying TLS hostnames, authorization, and payloads in the application/proxy.

**Do not equate DNS resolution with authorization:** the fact that a Pod can resolve a domain does not mean it is allowed to call that API; and blocking DNS does not prove it cannot initiate a connection to a known IP.

## 8. NetworkPolicy Limitations to Remember

| Limitation | Deployment Impact | Risk Mitigation |
| --- | --- | --- |
| CNI does not support or enable enforcement | YAML is stored but traffic is not blocked | Confirm CNI, test real connections |
| Standard NetworkPolicy is L3/L4 only | Does not recognize URL, user, JWT, mTLS identity | Use gateway/mesh, app auth, TLS |
| Additive allow policy model | One overly broad policy can reopen blocked paths | Review all policies selecting a Pod, policy as code |
| Host ↔ Pod traffic | Traffic from/to nodes and hostNetwork has CNI-dependent exceptions/behaviors | Host firewall, CNI policies, avoid arbitrary hostNetwork |
| NAT and Service translation | Addresses seen during policy evaluation may differ from external source/dest IPs | Test along real paths, inspect CNI flows |
| DNS / NodeLocal DNSCache | Policy targeting CoreDNS Pods may not match actual DNS path | Verify DNS architecture and both UDP/TCP |
| External endpoints with changing IPs | Static CIDRs break or force overly broad rules | Egress gateway or specialized FQDN policies |
| Same-Pod traffic | Containers in the same Pod share a network namespace; cannot isolate via Pod-level NetworkPolicy | Separate workloads of different trust domains into different Pods, use app auth |
| NetworkPolicy does not govern all transports | Certain protocols, special traffic, and ICMP behavior depend on plugin | Check CNI capabilities; add host or kernel policies |

Permitted traffic may include return traffic for **already-accepted connections** via the plugin's stateful connection tracking mechanism; you do not need to open "all return ports" as arbitrary new connections. However, special paths (node, service mesh, hostNetwork, NAT) must be verified in the specific environment.

## 9. Kubernetes Lab: Default-Deny and Bidirectional Allowlist

This lab deploys three Pods **in a dedicated testing namespace**:

- `api`: runs an HTTP server on port 8080.
- `client`: authorized source that will be allowed to call the API.
- `other`: source that is denied even when attempting to connect to the same port.

**Prerequisites:** A test Kubernetes cluster with a CNI **that supports and enforces NetworkPolicy**, permissions to create namespaces/Pods/NetworkPolicies, `kubectl`, and a Bash shell (Linux/macOS/WSL). The Pods use no real secrets and do not publish Services to the Internet. Do not apply default-deny to a production namespace without a dependency inventory.

### 9.1 Create the Namespace and Three Pods

```bash
kubectl create namespace traffic-control-lab
kubectl label namespace traffic-control-lab \
  purpose=traffic-control-lab --overwrite
```

In a local lab directory, save the following manifest as `pods.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api
  labels:
    app: api
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: http
      image: python:3.13-alpine
      command: ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0", "--directory", "/tmp"]
      ports:
        - containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: client
  labels:
    app: client
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: shell
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: other
  labels:
    app: other
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: shell
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Creation and verification commands:

```bash
kubectl apply -n traffic-control-lab -f pods.yaml
kubectl wait -n traffic-control-lab \
  --for=condition=Ready pod/api pod/client pod/other --timeout=120s

kubectl get pods -n traffic-control-lab -o wide --show-labels
API_IP="$(kubectl get pod api -n traffic-control-lab -o jsonpath='{.status.podIP}')"
test -n "$API_IP"
printf 'API Pod IP: %s\n' "$API_IP"
```

The `API_IP=...` command runs in **Bash on the operator's machine**, not in a shell inside the Pod. Ensure images are pulled, Pods are Ready, and an IP address is assigned before testing traffic. If the cluster enforces additional policies on image registries or Pod security contexts, adapt the approved lab environment; do not relax production cluster controls to run examples.

### 9.2 Baseline: Before Any Policy, Client Can Call API

```bash
kubectl exec -n traffic-control-lab client -- \
  wget -q -T 3 -O - "http://$API_IP:8080/"
```

**Expected result:** receives the HTML directory listing from the Python HTTP server, exit code 0. Using the **Pod IP directly**, the lab does not depend on DNS. If the baseline fails, check the `api` container, Pod readiness, IP, CNI, firewall, and logs before drawing conclusions about NetworkPolicy impact.

### 9.3 Apply Default-Deny Ingress and Egress

Save the file `default-deny.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

```bash
kubectl apply -n traffic-control-lab -f default-deny.yaml
kubectl get networkpolicies -n traffic-control-lab

# Verify kubectl exec still works, avoiding confusing RBAC/API errors with deny.
kubectl exec -n traffic-control-lab client -- true

if kubectl exec -n traffic-control-lab client -- \
     wget -q -T 3 -O - "http://$API_IP:8080/" >/dev/null 2>&1; then
  printf '%s\n' 'FAIL: client still reaches API under default-deny' >&2
  exit 1
else
  printf '%s\n' 'PASS: default-deny blocked connectivity'
fi
```

**Expected result:** after the policy is applied by the CNI, the client cannot reach the API. If it still connects, the CNI may not enforce NetworkPolicy, another rule may allow it, or the policy may not have converged yet; inspect `kubectl describe networkpolicy`, policies selecting the Pods, and CNI documentation. **A single timeout does not prove the exact cause**; the baseline in step 9.2 and step 9.4 help cross-check.

### 9.4 Open Only the client → api Path: Ingress **and** Egress

Save the file `allow-client-api.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-from-client
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: client
      ports:
        - protocol: TCP
          port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: client-allow-to-api
spec:
  podSelector:
    matchLabels:
      app: client
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: other-allow-to-api-for-negative-test
spec:
  podSelector:
    matchLabels:
      app: other
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8080
```

The last policy grants `other` **egress permission to the API**, but the API still allows ingress only from `client`. Therefore, testing from `other` proves that **the destination ingress policy** is working, rather than failing merely because source egress is blocked.

```bash
kubectl apply -n traffic-control-lab -f allow-client-api.yaml

if kubectl exec -n traffic-control-lab client -- \
     wget -q -T 3 -O - "http://$API_IP:8080/" >/dev/null; then
  printf '%s\n' 'PASS: authorized client reaches API'
else
  printf '%s\n' 'FAIL: expected authorized traffic was blocked' >&2
  exit 1
fi

# Verify commands can be executed inside the denied source Pod.
kubectl exec -n traffic-control-lab other -- true

if kubectl exec -n traffic-control-lab other -- \
     wget -q -T 3 -O - "http://$API_IP:8080/" >/dev/null 2>&1; then
  printf '%s\n' 'FAIL: unauthorized other Pod reaches API' >&2
  exit 1
else
  printf '%s\n' 'PASS: ingress policy rejects other Pod'
fi
```

If testing immediately after apply occasionally does not reflect the new policy yet, confirm CNI convergence and retry; do not add `allow all` to "fix" timeouts. When an expected pass fails, inspect labels, TCP port 8080, source/destination policies, CNI flow logs, and HTTP server health. Do not treat `kubectl exec` errors (RBAC/API server) as evidence that network traffic was blocked.

### 9.5 Independently Proving Client Egress Blocking

At this point `client` can call the API because **two** allow rules exist: API ingress and client egress. In the lab namespace, test **deleting only client's egress allow** while keeping API's ingress allow intact:

```bash
kubectl delete networkpolicy client-allow-to-api -n traffic-control-lab

# API still permits ingress from client, but client's egress must be blocked.
if kubectl exec -n traffic-control-lab client -- \
     wget -q -T 3 -O - "http://$API_IP:8080/" >/dev/null 2>&1; then
  printf '%s\n' 'FAIL: client egress was not blocked' >&2
  exit 1
else
  printf '%s\n' 'PASS: client egress default-deny is enforced'
fi

# Restore the reviewed file and confirm the allowed path works again.
kubectl apply -n traffic-control-lab -f allow-client-api.yaml
kubectl exec -n traffic-control-lab client -- \
  wget -q -T 3 -O - "http://$API_IP:8080/" >/dev/null
printf '%s\n' 'PASS: client connectivity restored'
```

This test proves **egress enforcement at the source** independently of **ingress enforcement at the destination**; both provide meaningful protection. Operate only in the lab namespace, and restore the policy before finishing. When a command is rejected or times out unexpectedly, re-check CNI policy propagation, `kubectl exec` capability, and server status; a random network error is not conclusive evidence.

### 9.6 Testing DNS Separately After Default-Deny

When egress is blocked by default, an `nslookup` in `client` may fail to reach cluster DNS. Perform this step only after checking the actual CoreDNS labels and DNS architecture; see section 7.2 for an example:

```bash
kubectl get pods -n kube-system --show-labels
kubectl get service -n kube-system kube-dns

# After creating/adjusting a DNS NetworkPolicy file matching your CNI:
# kubectl apply -n traffic-control-lab -f allow-dns.yaml
# kubectl exec -n traffic-control-lab client -- nslookup kubernetes.default.svc.cluster.local
```

Do not conclude HTTP egress is permitted solely because DNS resolves. Backend targets, proxies, external APIs, and metadata endpoints should be tested separately with organization-controlled data/endpoints.

### 9.7 Clean Up the Lab and Record Results

Before cleaning up, save evidence in an authorized location: namespace name, CNI/plugin, cluster version, timestamp, policies, **allow/deny** results, Pod labels, and relevant errors. Then delete **only the lab namespace you created**, ensuring no other users' resources exist inside:

```bash
kubectl delete namespace traffic-control-lab
```

Do not run a namespace deletion command in shared environments if the namespace does not belong to the lab. The files `pods.yaml`, `default-deny.yaml`, and `allow-client-api.yaml` here are the learner's test files; this Markdown lesson only illustrates their contents.

## 10. Testing and Auditing in Real Environments

A well-protected network requires both **configuration checks** and **dataplane tests**:

| Check | How to Perform | Pass Criteria |
| --- | --- | --- |
| Endpoint inventory | List Service types, Ingress/Gateway, port publishing, Pod labels | Only approved public surface exists |
| Review NetworkPolicy | `kubectl get netpol -A` and inspect selectors/policyTypes | No unapproved `allow-all` policies outside approved exceptions |
| Test allow path | From an authorized Pod/namespace, connect to the exact port | Succeeds; app still requires auth/TLS |
| Test deny path | From an unauthorized Pod/namespace, test the same port | Blocked at the network layer; not confused with app errors |
| Test default egress | Verify DNS, database, metadata, and unapproved targets | Only approved flows work; test safely, do not touch unauthorized systems |
| DNS observability | Inspect DNS resolver, UDP/TCP, NodeLocal DNSCache | Resolution occurs only via configured paths |
| Network flow logs | Use CNI/host/gateway observability | Records exist for expected allow/deny flows, no secret leakage |
| Policy as code | Validate schemas, rules, and manifests in CI/GitOps | PRs expanding permissions must be reviewed before deploy |
| Host-network inventory | Inspect `hostNetwork`, NodePort, metadata paths | No unevaluated bypass paths |

Example **read-only** commands in Kubernetes:

```bash
kubectl get networkpolicies --all-namespaces
kubectl get services --all-namespaces -o wide
kubectl get ingress --all-namespaces

# List Pods using host network (requires jq and list permission):
kubectl get pods -A -o json | jq -r '
  .items[]
  | select(.spec.hostNetwork == true)
  | [.metadata.namespace, .metadata.name, .spec.nodeName]
  | @tsv
'
```

For new policies, `kubectl apply --dry-run=server -f policy.yaml` validates API/admission validity, **not that the CNI enforces traffic properly**. Use positive/negative connectivity tests and plugin flow visibility to confirm. When changing policies, roll out per namespace/application group with monitoring and a rollback plan.

### Controlled Egress Test Plan

Build a **traffic matrix** for each workload:

| Source | Destination | Protocol/port | Expected | Evidence |
| --- | --- | --- | --- | --- |
| `frontend` | `api` | TCP 8080 | ALLOW | Successful HTTP and policy logs |
| `other` | `api` | TCP 8080 | DENY | Connection failure + CNI deny flow |
| `api` | `db` | TCP 5432 | ALLOW | Successful DB connection with least-privilege account |
| `api` | Approved DNS | UDP/TCP 53 | ALLOW | `nslookup` / DNS logs |
| `api` | Non-allowlisted IP | TCP 443 | DENY | Test against an organization-controlled lab endpoint |
| `api` | Node metadata | HTTP or dedicated port | DENY if unneeded | Policy/firewall + cloud-environment check |

Do not run a "deny test" by accessing unauthorized third-party websites or services. Use organization/lab-managed endpoints to avoid generating unauthorized traffic. With an egress gateway, observe both the **post-NAT source address** and workload identity at the proxy, since external servers typically see only the shared egress IP.

## 11. Troubleshooting When Connections Are Blocked or Overly Broad

### 11.1 When a Legitimate Service Is Blocked

Follow this sequence to avoid opening policies broadly:

1. Confirm the application is healthy: container Ready, listening on the right port, no TLS/auth error.
2. Identify the actual source/destination: Pod labels, namespace, Service endpoints, `targetPort`, and post-DNAT IP if needed.
3. Inspect both the destination's ingress policy **and** the source's egress policy; check for additive allow-all policies.
4. Confirm DNS if connecting by hostname; check UDP/TCP 53 and the NodeLocal DNSCache path.
5. Check CNI NetworkPolicy enforcement and flow logs; compare positive/negative tests.
6. Add the **narrowest** missing rule, review before applying; re-run positive and negative tests.

Do not use `namespaceSelector: {}` or `ipBlock: 0.0.0.0/0` arbitrarily to fix errors, as this can grant access to more sources/destinations than needed. If an emergency exception is required, document the owner, reason, expiration, scope, and revocation criteria.

### 11.2 When Unauthorized Access or Exfiltration Is Detected

Suppose a Pod is compromised and initiates unusual outbound egress connections:

1. **Scope:** record image digest, namespace, Pod UID, node, ServiceAccount, active policies, timestamp, and destination IPs/domains; do not print tokens into tickets/logs.
2. **Restrict traffic:** apply isolation at the CNI/egress gateway or node/firewall per runbook, accounting for impact on running applications.
3. **Check credentials:** if Secret/API token exposure is possible, revoke/rotate per procedure and tighten ServiceAccount/RBAC.
4. **Analyze traces:** correlate CNI flow logs, DNS logs, proxy logs, ingress/WAF logs, and audit events; verify escape paths via hostNetwork, NodePort, egress proxy, or other workloads.
5. **Fix the root cause:** patch the application/dependency vulnerability, redeploy a verified image, review policy configs, and run negative/positive tests.
6. **Prevent recurrence:** add egress allowlists, drift detection, and CI/GitOps gates; review label/namespace assignment and exceptions.

A new NetworkPolicy does not erase already-exfiltrated data and does not remediate a compromised image. It is a defense layer that narrows the blast radius and must be paired with runtime monitoring and incident response.

## 12. Common Misconceptions

| Statement | Correct Understanding |
| --- | --- |
| "If the app does not publish a port, no other Pod can call it." | Port publishing mainly concerns host/external exposure; within the internal network, Pods can still connect if routing and policies allow. |
| "A ClusterIP Service means it is safe from all other Pods." | ClusterIP routes internally; it does not authenticate callers or create a source allowlist. |
| "With default-deny ingress in place, egress is unnecessary." | Separate egress controls restrict outbound connections from a compromised Pod. |
| "A later NetworkPolicy overrides an earlier policy." | Standard NetworkPolicies are a union of allow rules, with no priority-ordered deny rules. |
| "One-way allow egress is enough to call a Pod with deny ingress." | When both sides are isolated, both source egress and destination ingress must be permitted. |
| "`namespaceSelector` and `podSelector` in two items still mean AND." | Two separate items are OR; for AND, place both selectors in the **same** item. |
| "NetworkPolicy can precisely restrict HTTPS URLs." | The standard API is L3/L4; L7 requires a proxy/mesh/L7 policy or specialized CNI. |
| "Allowing only TCP 443 makes egress safe." | That only restricts the port; it does not verify destination, domain, certificate, or content. |
| "Successful NetworkPolicy apply means traffic is blocked." | A supporting CNI must enforce it, and actual dataplane testing is required. |
| "If DNS resolution is blocked, external IPs cannot be called either." | Clients can know IPs directly; egress must be restricted at the network/egress gateway. |
| "NetworkPolicy always protects `hostNetwork` Pods." | Host networking and node traffic have CNI-dependent exceptions/behaviors requiring separate verification. |

## 13. DevSecOps Project Adoption Checklist

- [ ] Ingress/egress source/destination diagrams and port/protocol lists exist per workload.
- [ ] Admin/DB ports are not published on all interfaces; bindings, Service types, Ingress, and cloud firewalls are verified.
- [ ] Workloads use the default Pod network; `hostNetwork` exceptions have owners and compensating controls.
- [ ] The cluster runs a CNI that enforces NetworkPolicy, verified with live traffic rather than manifests alone.
- [ ] Application namespaces have default-deny ingress/egress under a rollout plan; only necessary allow rules are added.
- [ ] **All** policies selecting a Pod have been reviewed due to additive behavior; no unapproved allow-all exists.
- [ ] Sources/destinations are selected via trusted Pod and namespace labels; RBAC/admission restricts label edits.
- [ ] DNS is permitted only to the actual resolver, covering both UDP/TCP 53 and NodeLocal DNSCache if used.
- [ ] External egress uses CIDRs/egress gateways/proxies as needed; TCP 443 to the entire Internet is not allowed by default.
- [ ] Traffic paths through NAT, LoadBalancer, ingress controller, Service, and hostNetwork have been checked for the specific CNI.
- [ ] Application authentication, TLS/mTLS, secret controls, and container privilege limits exist alongside NetworkPolicy.
- [ ] CI/GitOps validates policies, includes allow/deny tests, follows change review, and has rollback plans.
- [ ] CNI/DNS/proxy flow logs are collected, protected, retained per policy, and wired to alerts for anomalous connections.
- [ ] Runbooks exist for isolating exfiltration, revoking credentials, verifying policies post-incident, and handling missing CNI enforcement.

## 14. Self-Check Questions

1. How do ingress and egress differ from a connection-initiation perspective? Why do applications need to protect both?
2. How do `EXPOSE` in a Dockerfile and `docker run -p` differ? Why does `-p 127.0.0.1:8080:80` narrow the attack surface?
3. What roles do Kubernetes Service and NetworkPolicy perform? Does creating a ClusterIP block other Pods by default?
4. If default-deny ingress/egress is enabled for an entire namespace, why is allowing frontend egress to the API still not enough?
5. When should you use `podSelector`, `namespaceSelector`, and `ipBlock`? Why do selectors within a single item mean AND?
6. A new policy allowing all sources on TCP 8080 appears: does an older default-deny ingress still block those sources?
7. Why might DNS policy differ in a cluster using NodeLocal DNSCache?
8. Why can't standard Kubernetes NetworkPolicy express exact allowlists by URL or TLS certificate identity?
9. In the lab, why is `other` granted egress, yet its connection must still fail?
10. If a deny test fails because `kubectl exec` is rejected by RBAC, can you conclude NetworkPolicy is effective?
11. List signs that prove the CNI is enforcing ingress and egress according to policy.
12. When detecting a Pod calling an unusual external endpoint, how would you collect evidence and narrow the egress path?

## References

- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): NetworkPolicy ingress/egress, podSelector, namespaceSelector, ipBlock, AND/OR logic, and limitations.
- [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/): ClusterIP, NodePort, LoadBalancer, and routing to Pods.
- [Kubernetes — Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/): HTTP/TLS routing mechanisms and ingress controller dependencies.
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/): DNS resolution in the cluster.
- [Docker — Publishing container ports](https://docs.docker.com/engine/network/port-publishing/): publishing semantics, host binding, and security notes.
- [Docker — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridges and inter-container connectivity.
- [Docker Compose — Networks](https://docs.docker.com/reference/compose-file/networks/): network definitions, `internal`, and service scope.

**Key takeaway:** Controlling ingress protects the entry point, while controlling egress limits a compromised workload's actions. With Docker, narrow port publishing and host networking; with Kubernetes, deploy **default-deny + allowlist** NetworkPolicies with exact sources/destinations/ports, remember additive semantics, and verify the CNI. A policy is only trustworthy when **allowed paths work, unauthorized paths are blocked, and verifiable evidence is maintained** in operations.
