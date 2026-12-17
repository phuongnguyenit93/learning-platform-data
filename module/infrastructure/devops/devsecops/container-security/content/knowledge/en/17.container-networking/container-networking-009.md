# Restricting Access to Internal Services and Host Management Endpoints

## 1. Context: Why Is an Internal Network Not Inherently Trustworthy?

A container serving HTTP for just one application in a system can still cause massive damage if network configuration lets it call every internal service or host management interface. Once an application endpoint is exploited, an attacker can pivot from that container to databases, caches, monitoring systems, host APIs, metadata services, or the container runtime. This is the risk of **lateral movement** and **blast radius escalation**.

For example, a frontend Pod needs only to call an API on port 8080, yet the cluster applies no NetworkPolicy. A compromised Pod can scan other Services in the cluster, probe databases, and reach node addresses/management endpoints allowed by the network. Similarly, a Docker container sharing a network with an admin dashboard can call that dashboard by container name, even if the dashboard publishes its port only on the host's **127.0.0.1**.

The lesson **Restricting Access to Internal Services and Host Management Endpoints**, part of the **Container Networking** chapter of **DEVSECOPS_CONTAINER_SECURITY**, guides you through building verifiable connectivity boundaries. It complements image security, SBOMs, registries, secret management, Linux privilege restrictions, Pod Security, runtime monitoring, and incident response. No single NetworkPolicy or firewall replaces all of these layers.

**After this lesson, you can:**

1. Distinguish the **north–south** (system ingress/egress), **east–west** (inter-workload), and **host management plane** surfaces.
2. Identify dangerous access to the Docker socket, container runtime sockets, Kubernetes API, kubelet, node admin/debug/metrics endpoints, and cloud metadata.
3. Design Docker networks separating frontend/backend without publishing backend ports, exposing admin ports strictly within genuine operational scope.
4. Author Kubernetes NetworkPolicies following **default-deny + allowlist**, selecting the exact Pods/namespaces, ports, and traffic directions.
5. Explain standard NetworkPolicy limitations regarding `hostNetwork`, node-local traffic, Service NAT, DNS, and metadata endpoint access.
6. Complete two Docker/Kubernetes labs with negative/positive tests and inspect runtime evidence.
7. Build operational checklists, monitoring plans, and response procedures when a management endpoint is accessed without authorization.

**Scope:** Examples focus on Docker Engine on Linux and Kubernetes using a CNI that enforces NetworkPolicy. Docker Desktop, rootless Docker, IPv6/dual-stack, overlay networks, service meshes, and managed clusters may behave differently; check live environments and platform docs before applying to production.

## 2. Define Trust Boundaries Before Writing Rules

### 2.1. Three Traffic Categories

| Flow Type | Example | Desired Policy |
| --- | --- | --- |
| **North–south** | Internet → Ingress/API Gateway → frontend | Expose only necessary public endpoints; TLS, auth, rate limiting, WAF where suitable |
| **East–west** | frontend → API, API → database, worker → queue | Only exact source, destination, port, and protocol; verify application identity |
| **Host management plane** | Pod/container → Docker daemon, kubelet, Kubernetes API, SSH, metrics admin, metadata endpoint | Deny regular workloads by default; exceptions require owner and scoped privileges |

**Common misconception:** A name like "internal", a private IP **10.0.0.0/8**, a **ClusterIP** Service, or a port open only inside a VPC **does not create an authorization boundary**. They describe placement and routing paths; an attacker with a foothold on the same network can still connect unless blocked by rules.

~~~mermaid
flowchart LR
    U["Internet / users"] --> GW["Managed gateway"]
    GW --> FE["Frontend"]
    FE -->|TCP 8080 allowed| API["API"]
    API -->|TCP 5432 allowed| DB["Database"]
    FE -. "Not allowed" .-> DB
    API -. "Not allowed" .-> HOST["Host admin: kubelet/socket/SSH"]
    DB -. "Not allowed" .-> HOST
    POLICY["Docker/CNI/firewall + identity policy"] --> FE
    POLICY --> API
    POLICY --> DB
~~~

### 2.2. Write a Connectivity Matrix

Before creating NetworkPolicies, interview service owners and document real requirements:

| Source | Destination | Protocol/Port | Justification | Decision |
| --- | --- | --- | --- | --- |
| Ingress gateway | frontend | TCP 8080 | Receives HTTP behind gateway | Allow, with TLS/auth per architecture |
| frontend | api | TCP 8080 | Business API | Allow |
| api | postgres | TCP 5432 | Data access via least-privilege account | Allow |
| frontend | postgres | TCP 5432 | Unneeded | Deny |
| api | Internal DNS resolver | UDP/TCP 53 | Name resolution | Allow to exact resolver |
| Any app Pod | Kubelet management / Docker socket | Per endpoint | Unneeded | Deny, enforce at host too |
| CI signer | Internal registry | TCP 443 | Push images and signing evidence | Allow by identity/permissions |
| Approved monitoring agent | Specific metrics endpoint | Specified TCP | Observability | Allow narrowly with authentication |

**This matrix captures business requirements**, not a universal open-port list for all environments. Live configs must specify namespaces, labels, Services, Pod endpoints, CIDRs, protocols, and ownership.

### 2.3. Defense Layers

- **Network segmentation:** Bridges/VLANs/VPCs, Kubernetes NetworkPolicy, host/node firewalls, egress gateways.
- **Identity and authorization:** mTLS, JWTs, service accounts and RBAC, database roles, admin authentication.
- **Runtime least privilege:** no `privileged`, no unneeded `hostNetwork`, no host socket mounts, dropped capabilities, seccomp/LSM.
- **Supply chain:** digest-pinned scanned/signed images, pinned dependencies, controlled registries.
- **Detection:** network flow logs, admission audits, runtime events, dashboards, and anomaly alerts.

Constraining one layer must never become an excuse to drop others. If the frontend is compromised yet allowed to call the API, the API must still authenticate and authorize every action.

## 3. Host Management Endpoints: What Needs Protection?

### 3.1. Common Surface Inventory

| Management Endpoint | Typical Location / Port | Risk if Reachable by Workloads |
| --- | --- | --- |
| Docker daemon socket | **/var/run/docker.sock** (Unix socket) | Control daemon, launch containers, mount host paths, escalate privileges |
| Docker Engine remote API | TCP **2375** unencrypted or **2376** with TLS if enabled | Remote control of containers/host without strict authn/authz |
| Containerd/CRI socket | Socket in **/run/containerd/** or runtime-configured path | Control runtime/containers if socket permissions allow |
| Kubelet HTTPS API | Usually TCP **10250** on nodes | Inspect/act on Pods/nodes depending on authn/authz and API |
| Kubernetes API server | Usually TCP **6443** or via LB | Perform cluster operations per credentials/RBAC |
| SSH / node admin services | Usually TCP **22**, or custom port | Host administration, lateral movement |
| Admin / debug dashboards | Service-specific port, e.g., 8080/9090/... | Leak configs/secrets or allow admin actions |
| Node / service metrics | Node exporter, kubelet/Prometheus endpoints, custom ports | Leak infrastructure topology or expose admin endpoints if misconfigured |
| Cloud instance metadata | Typically **169.254.169.254** on several clouds | Leak metadata or workload/instance credentials depending on platform/config |

**These are examples, not a fixed endpoint list.** Many clusters customize ports/hostnames, hide kubelet behind node firewalls, or disable Docker TCP APIs. Audit your live inventory and infrastructure configs.

### 3.2. Bypassing via Unix Sockets

TCP ports are not the only route to the host. If a container mounts **docker.sock**, L3/L4 NetworkPolicy cannot block daemon operations sent over the Unix domain socket.

~~~bash
# DANGEROUS CONFIGURATION — RECOGNITION ONLY, DO NOT RUN:
docker run \
  -v /var/run/docker.sock:/var/run/docker.sock \
  image-with-admin-tool:tag
~~~

The same holds for containerd/CRI sockets and other privileged sockets. **Solution:** Never mount runtime sockets into application containers. For build systems, use dedicated builders/runners with authenticated, scoped APIs; for monitoring, use read-only metrics endpoints or proxies enforcing strict API allowlists. A "read-only" proxy must genuinely block sensitive methods/endpoints, not merely rename them.

### 3.3. Paths from Container to Host

Common ways containers can reach the host:

- **hostNetwork** or **--network host**: shares the host network namespace, reducing network isolation.
- Docker bridge gateway IP or node IP: containers can route to host services if firewalls/bind addresses allow.
- **host.docker.internal**: convenience hostname available on Docker Desktop; Linux can configure **host-gateway** when needed.
- **hostPort**, **NodePort**, node addresses, and LoadBalancers: open paths to node/cluster services differently from ClusterIP.
- Host-mounted sockets: control daemons via the filesystem rather than IP addresses.
- Cloud link-local metadata or provider-specific metadata APIs.

**No single hostname represents the entire host management plane.** Blocking the string **host.docker.internal** does not block direct IPs, bridge gateways, IPv6, or socket mounts.

## 4. Docker Networking: Private Networks and Inter-Container Access

### 4.1. User-Defined Bridges

On Docker Engine, a user-defined bridge network lets containers on the same network resolve each other by name and exchange data across the bridge. Containers **not** sharing a network typically have no direct route by container name/address across isolated bridges in default configs.

~~~bash
# Example separate frontend and backend networks, on a test host:
docker network create web-segment
docker network create --internal data-segment

docker network ls
docker network inspect web-segment
docker network inspect data-segment
~~~

**--internal** configures a network with restricted external connectivity per Docker networking; it is not a per-container firewall and does not block two containers **on the same network** from talking. A container attached to both networks can talk to both sides. Host reachability, IPv6, NAT, and rootless behavior can vary by driver/environment.

### 4.2. Multi-Network Attachment Is an Impactful Exception

Common architecture:

- `frontend` joins only **web-segment**;
- `database` joins only **data-segment**;
- `API` joins both **web-segment** and **data-segment** to receive requests and query the database.

This creates a valid communication path from the API to both networks. However, if the API is exploited, an attacker can use that exact connectivity to hit the database. Network separation **does not enforce authorization** on SQL queries or API calls. Least-privilege DB credentials, mTLS/service identity, rate limiting, hardening, and monitoring remain necessary.

### 4.3. Do Not Publish Internal Ports Unnecessarily

Docker distinguishes two concepts:

- **EXPOSE 8080** in a Dockerfile is metadata/documentation about intended app ports; **it does not publish ports to the host**.
- **-p 8080:8080** or **--publish** maps host ports to container ports; omitting a host IP in many configs binds all suitable interfaces, potentially exposing the service externally.

~~~bash
# Illustration of port publishing; substitute lab IP and image:
docker run --rm -p 127.0.0.1:18090:8080 app-image:reviewed

# Broader risk if the host has external interfaces and firewalls permit:
docker run --rm -p 18090:8080 app-image:reviewed
~~~

**127.0.0.1** restricts binding to host loopback on many modern Docker deployments, yet does not replace authentication, firewalls, and live network testing. On some older Docker Engine releases, localhost-published ports could be reached by hosts on the same L2 segment; keep Engine updated and test from another machine when relying on this as a security boundary.

Docker manages its own NAT/filtering rules. Relying casually on host firewall rules does not guarantee blocking published ports; check your firewall backend and how it interacts with Docker rules, especially when Docker uses iptables/nftables or the OS runs firewalld.

### 4.4. Inspect Actual Configuration, Not Just the Dockerfile

~~~bash
docker ps --format "table {{.Names}}\t{{.Ports}}"
docker port CONTAINER_NAME
docker inspect CONTAINER_NAME \
  --format 'NetworkMode={{.HostConfig.NetworkMode}} Privileged={{.HostConfig.Privileged}}'
docker inspect CONTAINER_NAME \
  --format '{{json .NetworkSettings.Networks}}'
docker inspect CONTAINER_NAME \
  --format '{{json .HostConfig.PortBindings}}'
docker inspect CONTAINER_NAME \
  --format '{{json .HostConfig.Binds}}'
~~~

Replace **CONTAINER_NAME** with a container in your test environment. **Ports**, **PortBindings**, and network endpoints show declared paths; real reachability also depends on firewalls, policies, and routing. Entries like **0.0.0.0:80->80/tcp** must be reviewed against your threat model.

### 4.5. Docker Compose: Network Separation

Reference configuration:

~~~yaml
services:
  frontend:
    image: registry.example.com/team/frontend:reviewed
    networks:
      - edge
    ports:
      - "127.0.0.1:18090:8080"

  api:
    image: registry.example.com/team/api:reviewed
    networks:
      - edge
      - data
    # Do not publish ports to the host if only frontend needs to call it.

  db:
    image: registry.example.com/team/db:reviewed
    networks:
      - data
    # Do not declare ports: for the database.

networks:
  edge: {}
  data:
    internal: true
~~~

Architectural illustration: images/tags are placeholders; production needs scanned/signed digests, secret managers, controlled volumes, resource limits, and least-privilege runtime settings. **The `edge` network here still lets frontend/API communicate freely per Docker networking**, without per-port filtering; protect at the app layer or with firewall/overlay policies when stricter controls are required.

## 5. Host Management Plane: Defending at the Host Itself

### 5.1. Reduce Exposure Instead of Hiding Names

Typically needed steps:

1. Never enable an unauthenticated Docker Engine TCP API; if remote management is required, use SSH contexts or TLS/mTLS with scoped permissions and protected keys.
2. Never bind admin/debug endpoints to **0.0.0.0** for convenience; use loopback, dedicated management interfaces, authenticated reverse proxies, or private endpoints.
3. Enforce node firewalls/VPC security groups/host firewalls on management addresses and ports, scoped to admin gateways or management subnets.
4. Never mount container runtime sockets or host credential directories into containers.
5. Restrict **ssh**, **kubectl exec**, **port-forward**, **pods/ephemeralcontainers**, creating `privileged`/`hostNetwork` Pods, and node operations.
6. Enable audit logs, patch kernels/runtimes, and isolate node pools/workloads with special requirements.

### 5.2. Management Access via the Kubernetes API

A user with **kubectl port-forward** permission can reach permitted Pods/Services via the Kubernetes API even when the Service has no public LoadBalancer. This is a control path through Kubernetes API/RBAC, distinct from direct Pod-network connections.

Therefore, govern **RBAC for `pods/portforward`, `pods/exec`, `pods/attach`, and Pod/Service creation/updates**; secure admin workstations, identity, MFA, and auditing. NetworkPolicy cannot replace API server authorization.

**ClusterIP** is the default Service type assigning a cluster-internal IP, not an ACL. Pods from other namespaces can connect if routing/CNI/policies permit.

### 5.3. Kubelet, Metadata, and Node-Local Services

Node management endpoints are often reachable via node IPs or host networking depending on config. Standard Kubernetes NetworkPolicy **does not guarantee** blocking all connections to nodes/`hostNetwork` across all CNIs; Pod-to-node traffic has implementation-specific exceptions/enforcement. To protect kubelet, container runtimes, admin metrics, and SSH, apply:

- Endpoint authn/authz, disabling anonymous APIs and unneeded interfaces.
- Node/VPC/host network ACLs/firewalls, restricting Pod CIDRs where appropriate.
- Admission controls on **hostNetwork**, **hostPID**, **hostPath**, and `privileged`.
- Kubelet API access restricted strictly to authorized control plane/monitoring components.
- Monitoring of node-local traffic, socket mounts, and admin audits.

Cloud metadata such as **169.254.169.254** on several providers requires separate controls even when Pod egress is restricted. Depending on cloud, use workload identity, hop/IMDS hardening, CNI metadata policies, node firewalls, and avoid overly broad instance-profile roles. **Never treat a single `ipBlock` NetworkPolicy as a guaranteed fix for all node metadata access paths.**

## 6. Kubernetes NetworkPolicy: Understand Mechanics Before Writing YAML

### 6.1. Pod Selection and Additive Semantics

Standard Kubernetes NetworkPolicy selects Pods within a namespace via **spec.podSelector**. If a Pod is selected by at least one policy specifying **Ingress**, inbound connections are permitted only per **the union** of matching ingress rules. Egress works identically. Policies **have no linear firewall priority order**; allow rules are additive.

Key rules:

- No policy selecting a Pod for a direction → traffic in that direction is allowed per default NetworkPolicy semantics, aside from non-NetworkPolicy mechanisms.
- **podSelector: {}** selects every Pod in the policy's namespace.
- **ingress: []** with **policyTypes: [Ingress]** adds no ingress allow rules in that policy.
- A **from** rule containing **namespaceSelector** and **podSelector** in **the same list item** means **Pods matching both conditions**.
- Splitting them into two separate **from** items means **OR**, potentially widening access unintentionally.
- NetworkPolicy is L3/L4; it does not verify HTTP URLs, JWTs, gRPC methods, TLS SANs, or SQL roles.

**Mandatory requirement:** The network plugin/CNI must support and enforce NetworkPolicy. The Kubernetes API accepts valid YAML even when the dataplane does not enforce it. Checking **kubectl get networkpolicy** alone is insufficient.

### 6.2. Default Deny Ingress and Egress for a Namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
~~~

**shop** is an example namespace. Do not apply straight to a production namespace: it blocks required connections—including DNS, health/observability, or webhooks depending on flows—unless allow rules are written and tested first. Roll out default deny via dependency inventory, canary/staging, monitoring, and rollback plans.

### 6.3. Allow Exact Source/Destination in the Same Namespace

Assume:

- Pod **frontend** has label **app=frontend**.
- Pod **api** has label **app=api**.
- API listens on TCP **8080**.

Policy selecting **API** as target and allowing only **frontend** to port 8080:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-from-frontend
  namespace: shop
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
~~~

This **does not restrict frontend egress**. When both sides have default-deny egress/ingress, add egress from `frontend` to `API/8080` and open DNS to the resolver. A Pod→Pod flow succeeds when both destination ingress and source egress policies allow it, where network policies apply.

### 6.4. Cross-Namespace Allow: AND vs. OR

Example allowing only Pods labeled **app=ingress-gateway** in namespaces labeled **purpose=edge** to reach the API:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-from-edge-gateway
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              purpose: edge
          podSelector:
            matchLabels:
              app: ingress-gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

One **from** item containing both selectors forms an **AND** condition. Writing two separate items—one with `namespaceSelector` and one with `podSelector`—allows **every Pod in namespace `edge`** OR **Pods `app=ingress-gateway` in the current namespace**. That is a frequent copy-paste YAML mistake.

**Protect labels:** If untrusted users can add **purpose=edge** to a namespace or create a Pod labeled **app=ingress-gateway** in a trusted namespace, the policy can be bypassed. Govern Pod creation, namespace label edits, and admission policies; in sensitive environments, add mTLS identity.

## 7. Restricting Egress: DNS, Databases, and Management Endpoints

### 7.1. Open Only Required Business Flows

Example policy allowing **frontend** to call `API/8080` in the same namespace and DNS to CoreDNS in `kube-system` (assuming the live cluster uses Pod label **k8s-app=kube-dns**):

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-egress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8080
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

**Scope:** This template assumes DNS is served by CoreDNS Pods and the CNI evaluates policy appropriately after Service DNAT. Clusters using NodeLocal DNSCache, node-local DNS IPs, cloud-managed DNS, or special CNI modes require matching rules. Inspect nameservers in **/etc/resolv.conf**, DNS Services, actual Pod labels, and packet paths before applying. Never open **0.0.0.0/0:53** as a default fix.

### 7.2. Metadata Endpoints and Egress IPs

When crafting allowlists, note:

- Service/Pod IPs can change, so prefer label selectors for Pod workloads instead of hardcoding Pod IPs.
- **ipBlock.cidr** is useful for external IP ranges or stable-IP endpoints, though whether policy evaluates pre- or post-Service DNAT and against Pod CIDRs varies by CNI; never use `ipBlock` as a default replacement for Pod selectors.
- **169.254.169.254**, node-local services, and `hostNetwork` can follow different processing paths than Pod-to-Pod traffic and must be tested specifically on your cloud/CNI.
- Blocking UDP/TCP 53 to external resolvers does not block DoH over HTTPS; restrict outbound 443 to approved endpoints via proxy/firewall when required by your threat model.
- Default-deny egress may not filter all host/node traffic; pair with node firewalls, metadata service hardening, and admission control.

**Never announce "metadata is blocked" solely because a YAML was applied.** Conclusive claims require safe negative tests and flow evidence on the right node type, alongside cloud metadata/host firewall configs.

### 7.3. Restrict Databases at Both Network and Account Levels

NetworkPolicy for API→database/5432 narrows only the network path. Inside the database, you still need:

- Dedicated least-privilege accounts per workload.
- TLS/mTLS where supported by architecture, verifying server identity.
- No hardcoded credentials in images; managed secrets and rotation.
- Sensitive query logging/auditing, connection caps, and rate limits.
- Backup, role, and schema governance to contain damage if the API is exploited.

Blocking frontend→database while sharing a single admin DB account across all APIs still leaves high lateral movement risk.

## 8. Host/Node Connections: Gaps When Relying Solely on NetworkPolicy

### 8.1. Flows Not Protected Uniformly by NetworkPolicy

Standard NetworkPolicy defines Pod-to-Pod and Pod-to-IP protection per CNI capabilities. Paths via **hostNetwork**, node/host services, node-local DNS, loopback, and Service NAT have exceptions or dataplane-dependent behavior. Certain connections from a Pod to its own hosting node may be allowed by platform design despite default-deny Pod egress.

**Right action:** Trace the real packet path, determine which network namespace the destination endpoint lives in, check CNI policies (including host endpoint policies if supported), and lock down endpoints on the host itself. Avoid claiming a generic NetworkPolicy protects kubelet and the Docker socket.

### 8.2. Pod Security and Runtime Hardening

To keep standard workloads from opening extra paths to the host:

~~~yaml
# Illustrative Pod spec fragment, not a standalone manifest.
spec:
  hostNetwork: false
  hostPID: false
  hostIPC: false
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.com/team/app@sha256:REPLACE_WITH_VERIFIED_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Embed this fragment in a valid manifest, replace the digest, and ensure the image runs under the chosen UID. **hostNetwork=false** is insufficient to block all network paths to the host; it only keeps the Pod's network namespace separate from the host's. **automountServiceAccountToken=false** fits apps needing no Kubernetes API access, though cluster policies and projected service account volumes can alter access; verify on live Pods.

### 8.3. ServiceAccount Permissions and API Management Rights

When a Pod needs the Kubernetes API, assign a dedicated ServiceAccount with minimal RBAC. Never grant business workloads permission to create `privileged`/`hostPath` Pods, read all Secrets, `exec`/`port-forward` into other workloads, or edit NetworkPolicies. Verify **RoleBindings/ClusterRoleBindings** actually scope to intended namespaces and resources.

Connections to the API server on TCP 443/6443 may still be allowed by egress policies in some configs, yet **API tokens/RBAC decide which actions are permitted**. Control both network paths and identity instead of relying on one side.

## 9. Lab A — Docker: Isolating Backends and Not Publishing Admin Ports

### 9.1. Objective and Prerequisites

This lab clarifies three statements:

1. A container on the frontend network can call an API on the same network.
2. It **cannot automatically** call a backend attached only to a private network.
3. A port published only on host loopback has a host scope distinct from container-to-container connectivity; loopback binding is not an ACL for co-located containers on the same network.

**Requirements:** Docker Engine, permission to create test networks/containers, and images **nginx:1.27-alpine** and **busybox:1.36**. Run on your own machine/lab, never using production resources. Lab names end with **009**; if names collide, stop and pick new names without deleting others' resources.

### 9.2. Stand Up Two Networks

~~~bash
docker network create lab009-front
docker network create --internal lab009-back

# Simulate API on front network, container port 80 only.
docker run -d \
  --name lab009-api \
  --network lab009-front \
  nginx:1.27-alpine

# Attach API to backend network so it can talk to the private service.
docker network connect lab009-back lab009-api

# Simulate database/internal service on back network, no host port published.
docker run -d \
  --name lab009-private \
  --network lab009-back \
  nginx:1.27-alpine

docker network inspect lab009-front
docker network inspect lab009-back
~~~

Nginx is used purely as an easily observable HTTP endpoint; **lab009-private** is not a real database. In production, never share networks between DBs and unrelated workloads, and never use container names as authentication.

### 9.3. Positive Tests on Frontend and Backend

~~~bash
# Client on front can call API.
docker run --rm --network lab009-front busybox:1.36 \
  sh -ec 'nslookup lab009-api; wget -q -T 3 -O /dev/null http://lab009-api:80; echo "PASS: frontend -> API"'

# Client on back can call private service.
docker run --rm --network lab009-back busybox:1.36 \
  sh -ec 'nslookup lab009-private; wget -q -T 3 -O /dev/null http://lab009-private:80; echo "PASS: backend -> private"'
~~~

If image pulls or container startup have not finished, check **docker ps** and Nginx logs before evaluating policy. A readiness error must not be mistaken for network blocking.

### 9.4. Negative Test on Frontend

~~~bash
docker run --rm --network lab009-front busybox:1.36 \
  sh -ec '
    if wget -q -T 3 -O /dev/null http://lab009-private:80; then
      echo "FAIL: frontend reached private service"
      exit 1
    else
      echo "PASS: frontend cannot reach private service by name"
    fi
  '
~~~

**Expected:** The frontend client cannot resolve or connect to **lab009-private** by container DNS name. This proves Docker bridge segmentation in the lab, **without** proving every host IP/port and external service is blocked.

Inspect what Docker actually created:

~~~bash
docker inspect lab009-api \
  --format '{{json .NetworkSettings.Networks}}'
docker inspect lab009-private \
  --format '{{json .NetworkSettings.Networks}}'
docker port lab009-private
~~~

**Expected:** API has two network endpoints; private has only the backend endpoint; **lab009-private** has no published ports.

### 9.5. Admin Port Lab Bound Only to Host Loopback

~~~bash
# Example HTTP interface pretending to be "admin", loopback-published only.
docker run -d \
  --name lab009-admin \
  --network lab009-front \
  -p 127.0.0.1:18090:80 \
  nginx:1.27-alpine

# Test right from the host:
curl -fsSI http://127.0.0.1:18090/

docker port lab009-admin
docker inspect lab009-admin \
  --format '{{json .HostConfig.PortBindings}}'
~~~

**Expected:** Docker reports mapping **127.0.0.1:18090** and the host can reach the loopback port. Yet another container **on the same `lab009-front`** can still call **http://lab009-admin:80**, because port publishing controls only **the host-side port**, not internal communication on the same Docker network:

~~~bash
docker run --rm --network lab009-front busybox:1.36 \
  sh -ec 'wget -q -T 3 -O /dev/null http://lab009-admin:80; echo "OBSERVE: peer container can reach admin"'
~~~

**Core lesson:** If a dashboard is truly meant only for administrators, never place it on the same network as untrusted workloads. Separate networks, require strong login, and enforce firewalls/admin gateways; loopback publishing does not replace those controls.

**Never use** these lab steps as justification to enable the Docker TCP API or expose a real admin port on the host.

### 9.6. Scoped Cleanup

~~~bash
docker rm -f lab009-admin lab009-private lab009-api
docker network rm lab009-front lab009-back
~~~

Run only if those containers and networks belong to the lab you just created. Never use **docker system prune** or delete others' networks/containers to clean up.

## 10. Lab B — Kubernetes: Only One Client Allowed to Access an Internal Service

### 10.1. Prerequisites

This lab proves **a ClusterIP Service is not a security boundary** and **ingress NetworkPolicy** can restrict who connects.

- Lab/staging cluster with a **CNI enforcing Kubernetes ingress NetworkPolicy**, not merely storing manifests.
- Permissions to create namespaces, Pods, Deployments, Services, and NetworkPolicies in the lab namespace.
- Never use production namespaces, `kube-system`, or alter host firewalls.
- Nginx/BusyBox test images available or pullable.
- Do not enable `hostNetwork`/`privileged`; if Pod Security enforces non-root images, adapt the lab with an approved non-root HTTP image rather than loosening cluster-wide policies.

Use namespace **net-lab-009** only if it is yours. If it already exists from someone else, pick another name and update manifests consistently.

### 10.2. Create Namespace and Workloads

~~~bash
kubectl create namespace net-lab-009
~~~

Save the YAML below as **net009-lab.yaml** in a lab directory outside the course repository:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: internal-api
  namespace: net-lab-009
spec:
  replicas: 1
  selector:
    matchLabels:
      app: internal-api
  template:
    metadata:
      labels:
        app: internal-api
    spec:
      automountServiceAccountToken: false
      containers:
        - name: api
          image: nginx:1.27-alpine
          ports:
            - name: http
              containerPort: 80
---
apiVersion: v1
kind: Service
metadata:
  name: internal-api
  namespace: net-lab-009
spec:
  type: ClusterIP
  selector:
    app: internal-api
  ports:
    - name: http
      port: 80
      targetPort: 80
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: allowed-client
  namespace: net-lab-009
  labels:
    access: approved
spec:
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: other-client
  namespace: net-lab-009
  labels:
    access: unapproved
spec:
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

The Nginx container is solely a simulated HTTP service for the lab; production requires digest-verified images and cluster-compliant `securityContext`. If the namespace enforces Pod Security Restricted, the sample Nginx may be rejected; **never alter cluster policies**—switch to an approved non-root HTTP server image for testing.

~~~bash
kubectl apply -f net009-lab.yaml
kubectl -n net-lab-009 rollout status deployment/internal-api --timeout=90s
kubectl -n net-lab-009 wait --for=condition=Ready pod/allowed-client --timeout=90s
kubectl -n net-lab-009 wait --for=condition=Ready pod/other-client --timeout=90s

kubectl -n net-lab-009 get pod,svc -o wide
~~~

### 10.3. Pre-Policy Baseline

~~~bash
kubectl -n net-lab-009 exec allowed-client -- \
  wget -q -T 3 -O /dev/null http://internal-api:80

kubectl -n net-lab-009 exec other-client -- \
  wget -q -T 3 -O /dev/null http://internal-api:80
~~~

**Expected:** Before restricting ingress in the namespace, with healthy CNI/Service, both clients reach the Service. If the baseline fails, check Pod/Service endpoints, DNS, image readiness, and networking first—avoid mistaking app failures for policy effectiveness.

### 10.4. Add Policy Allowing Only the Approved Client

Save as **api-ingress-policy.yaml**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-from-approved
  namespace: net-lab-009
spec:
  podSelector:
    matchLabels:
      app: internal-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              access: approved
      ports:
        - protocol: TCP
          port: 80
~~~

~~~bash
kubectl apply -f api-ingress-policy.yaml
kubectl -n net-lab-009 describe networkpolicy api-from-approved

# Positive test: approved client still connects.
kubectl -n net-lab-009 exec allowed-client -- \
  wget -q -T 3 -O /dev/null http://internal-api:80

# Negative test: other-client must fail or time out.
kubectl -n net-lab-009 exec other-client -- \
  wget -q -T 3 -O /dev/null http://internal-api:80
~~~

**Expected:** Client **access=approved** succeeds; **access=unapproved** fails. Failure in the negative test is expected, yet confirm the true cause: if both clients fail due to DNS/Service issues, the policy has not been properly verified.

**Note:** This policy selects only **Pod `internal-api`**, not all Pods in the namespace. Other Services remain open unless covered by matching policies. A **podSelector `access=approved`** can be abused if anyone can create Pods with that label; production requires RBAC/admission/mTLS and stronger identity controls.

### 10.5. Adding Restricted Egress: Extension Exercise

To control the source side as well, add an egress policy for **allowed-client** allowing only API TCP/80 and cluster-appropriate DNS. The example below **assumes DNS hits CoreDNS Pods labeled `k8s-app=kube-dns` in `kube-system`**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: approved-client-egress
  namespace: net-lab-009
spec:
  podSelector:
    matchLabels:
      access: approved
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: internal-api
      ports:
        - protocol: TCP
          port: 80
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

If the cluster uses NodeLocal DNSCache, special Service IP/CNI NAT, or different CoreDNS Pod labels, the DNS rule may not match. **Do not apply verbatim without inspecting nameservers and packet paths.** The exercise goal is designing real allowlists, not opening all egress when DNS breaks.

### 10.6. Read Evidence and Clean Up

~~~bash
kubectl -n net-lab-009 get networkpolicy -o yaml
kubectl -n net-lab-009 get pod,svc,endpointslice
kubectl -n net-lab-009 describe pod allowed-client
kubectl -n net-lab-009 describe pod other-client
~~~

If the CNI provides flow logs, cross-check **allowed ingress** and **denied ingress** by Pod IP, port, and timestamp. Never mark a policy **PASS** solely because the API server accepted the manifest.

Once confirmed **net-lab-009** contains only your lab resources:

~~~bash
kubectl delete namespace net-lab-009
~~~

Deleting a namespace destroys all resources inside it. Never run it on shared or production namespaces. YAML manifests here are educational examples created only when running labs in authorized environments.

## 11. Host Management Endpoints: Safe Verification Without Touching Production

Never probe blindly or scan management ports across hosts/clusters you do not administer. A read-only inspection checklist is usually enough to start:

### On a Managed Docker Host

~~~bash
# List ports published by containers.
docker ps --format "table {{.Names}}\t{{.Ports}}"

# Check whether containers use host network, privileged, or socket mounts.
docker inspect CONTAINER_NAME \
  --format '{{.HostConfig.NetworkMode}} / {{.HostConfig.Privileged}}'
docker inspect CONTAINER_NAME \
  --format '{{json .Mounts}}'

# Verify active Docker context to avoid targeting the wrong host.
docker context ls
~~~

If the daemon exposes a TCP endpoint, inventory its bind and authentication via host administration configs rather than calling management APIs from untrusted Pods. For the Docker socket, **Mounts** reveals which containers hold the socket path.

### On Kubernetes

~~~bash
# Observe Services and exposure types only.
kubectl get svc -A -o wide

# Read Pod specs / hostNetwork / hostPath in authorized namespaces.
kubectl -n YOUR_NAMESPACE get pods -o yaml

# View defined NetworkPolicies.
kubectl get networkpolicy -A

# Check permissions of an assigned administrative principal.
kubectl auth can-i create pods/portforward \
  --namespace=YOUR_NAMESPACE

kubectl auth can-i create pods/exec \
  --namespace=YOUR_NAMESPACE
~~~

Replace **YOUR_NAMESPACE** with an actual namespace you are authorized to audit. These commands do not prove host endpoints are blocked: correlate with node firewalls, security groups, CNI host endpoint policies, RBAC, and negative tests in staging.

### Protecting Cloud Metadata by Design

- Determine whether your cloud platform exposes a metadata service, its address, and how Pods obtain credentials.
- Use workload identity or scoped service accounts instead of granting broad instance roles to entire nodes.
- Apply cloud-supported hardening settings (such as token mode and hop limits where appropriate).
- Block Pod→metadata paths at the CNI/node firewall/egress layer where architecture permits, testing on a test node.
- Never trust DNS denials or **metadata hostname** blocklists if the endpoint can be called directly by IP.

## 12. Controlling Bypass Paths: `hostNetwork`, `port-forward`, and SSRF

### 12.1. `hostNetwork` / `hostPort` / `NodePort` / `LoadBalancer`

These mechanisms open or alter communication paths:

| Mechanism | Key Difference | Control |
| --- | --- | --- |
| **hostNetwork** | Pod shares the node's network namespace | Pod Security/admission, dedicated node pools, host firewall |
| **hostPort** | Exposes container port via node port | Admission, inventory, node firewall, and collision checks |
| **NodePort** | Service gets a port on nodes per config | Security groups/firewalls/allowlists; avoid unneeded exposure |
| **LoadBalancer** | Can expose service via internal or external LB | Explicit scheme/internal setting, ACLs, TLS, gateway policies |
| **Ingress/Gateway** | Routes HTTP/TCP per controller | Auth, TLS, host/path rules, backend NetworkPolicy |
| **kubectl port-forward** | Creates an access path via Kubernetes API per client permissions | RBAC, auditing, MFA, and restricted user privileges |

A **NodePort** Service is not "internal-only" merely because its Service name says internal; reachability depends on node addresses, routing, firewalls, and Service/LB configuration. An **Ingress** with internal DNS may still be reachable by IP if network layers and the gateway permit.

### 12.2. SSRF as an App-to-Host Path

An API accepting a user-supplied URL and fetching its contents can be abused to request internal services, nodes, or metadata. This is **Server-Side Request Forgery (SSRF)**. Common hazards include:

- HTTP redirects from external domains to private/link-local IPs.
- DNS records changing after hostname checks (DNS rebinding).
- URLs using IPv4/IPv6, alternate IP encodings, or aliases pointing to the host.
- Applications with broad network egress automatically attaching credentials to requests sent to wrong endpoints.

Defenses:

1. Avoid letting users pick target URLs where unnecessary; use fixed endpoint lists by feature.
2. Parse URLs strictly; verify scheme, host, port, and IP **after every resolution/redirect** per policy—specifically blocking loopback and private/link-local targets unless explicitly allowed.
3. Restrict network egress; route outbound HTTP through an egress proxy enforcing ACL/L7 policies.
4. Never attach cloud credentials, internal tokens, or `Authorization` headers to arbitrary destinations.
5. Monitor requests toward metadata/host endpoints and anomalous responses.

NetworkPolicy is an important layer, yet does not replace in-app SSRF defenses and actual metadata controls.

## 13. Troubleshooting: Distinguishing Policy Errors from Application Errors

| Symptom | Possible Cause | Verification |
| --- | --- | --- |
| Frontend times out calling API after default deny | Missing frontend egress, missing API ingress, or blocked DNS | Check policies on both sides, Service endpoints, and DNS |
| ClusterIP Service reachable from another namespace | No ingress policy selecting Pod or overly broad label selector | Inspect policies selecting target and CNI enforcement |
| Policy exists yet traffic is not blocked | CNI not enforcing, `hostNetwork`/node exception, flow bypasses expected dataplane | Negative test, CNI flow logs, node/network paths |
| Calling **db** by name fails | Not on the same Docker network or wrong DNS search/resolver | `docker network inspect`, `resolv.conf`, endpoints |
| Docker publishes port across all interfaces | **-p HOSTPORT:PORT** omits host bind IP | `docker port`, inspect `PortBindings`, node firewall |
| Admin service binds localhost yet peer container calls it | Peer on same Docker network calls container IP directly | Inspect network membership; separate admin network |
| API returns 401/403 | Network arrived yet auth/authorization rejected | Application auth logs, tokens/certificates |
| DNS PASSes yet HTTP FAILs | Backend not ready, NetworkPolicy/TCP egress, TLS, or wrong port | Service EndpointSlice, TCP connectivity, HTTP logs |
| Pod cannot call `kube-apiserver` | Egress/API routing or missing RBAC/token | Separate TCP/TLS 403 vs. timeout, policies, and ServiceAccount |
| Node-local access still works despite default deny | Node/`hostNetwork`/metadata exception or CNI behavior | Node firewall/host endpoint policy/flow test |
| Admin dashboard still exposed after removing NodePort | Old LB, Ingress, DNS, firewall rule, or `port-forward` | Inventory all entry points and API permissions |

**Distinguish three cases:**

- **Connection timeout / no route:** May be routing/firewall/NetworkPolicy, or an unready Pod.
- **Connection refused:** Path to destination may be open with no listening process (or an active reject rule).
- **HTTP 401/403:** Network and HTTP reached the app; authentication/authorization rejected it. Often expected behavior for unauthorized callers.

Never open all egress or disable admission as a "quick fix" before isolating which layer failed.

## 14. Monitoring, Auditing, and Detecting Lateral Movement

### 14.1. Signal Sources

- **CNI/VPC network flow logs:** source, destination, port, allow/deny action, namespace/workload identity where available.
- **Kubernetes audit:** Pod, Service, NetworkPolicy, RoleBinding creates/updates, `exec`/`port-forward`, namespace label changes.
- **Docker daemon logs:** container creation, network attachment, port publishing, socket/context management.
- **Runtime security:** anomalous in-container processes, calls to admin endpoints, unexpected sockets, capability changes.
- **Application auth logs:** auth failures, out-of-baseline API/database calls.
- **Cloud logs:** metadata requests, security group, route, load balancer, and IAM role changes.

These telemetry streams are sensitive (IPs, user identities, service names, or tokens if mislogged). Restrict read access, scrub/mask secrets, and set deliberate retention policies.

### 14.2. Scenarios Worth Alerting On

| Signal | Potential Meaning | Action |
| --- | --- | --- |
| Frontend Pod probes multiple internal IPs/ports sequentially | Recon / lateral movement | Isolate Pod, inspect processes and flows |
| Business Pod calls kubelet/metadata endpoint | Beyond workload scope | Check host/CNI policy, SSRF, identity |
| Container unexpectedly mounts Docker socket | Runtime privilege escalation | Block rollout, audit who created/edited config |
| NetworkPolicy or namespace label changed outside change window | Policy relaxed | Audit actor, perform controlled rollback |
| New `NodePort`/`LoadBalancer` Service | New entry point opened | Review owner, ACLs, TLS, exposure |
| Spike in 403s on internal API | Potentially unauthorized access attempts | Review auth and source workloads |
| Anomalous DNS tunneling/DoH before host access | Bypass/SSRF indicator | Correlate DNS + HTTP + flow telemetry |

Never equate every new access with an attack: rollouts, probes, backups, monitoring, and device plugins generate legitimate traffic. Prioritize using baselines, change provenance, and asset sensitivity.

## 15. Response Workflow When Container Access to Host Management Is Detected

**Scenario:** Audits show an app Pod attempted to reach the kubelet/node management API; simultaneously, signs indicate the Pod was exploited via a URL-fetching endpoint.

1. **Capture evidence:** Pod UID, namespace, ServiceAccount, node, image digest, process, network flows, request URL, timestamp, and related admin sessions.
2. **Contain:** block suspect workload egress, restrict inbound, pause rollouts, and isolate Pod/node if required by IR policy. Avoid destroying evidence before coordinating forensics.
3. **Identify used privileges:** did the Pod have **hostNetwork**, **hostPath**, runtime sockets, Kubernetes tokens, metadata credentials, or network exceptions?
4. **Assess actual access:** was it only SYN/timeout, HTTP 401/403, or an actual response and successful action? Inspect node/kubelet/container runtime logs.
5. **Revoke access:** rotate/revoke potentially exposed credentials, tighten RBAC/API access, remove unneeded mounts/sockets, close admin endpoints, and update host firewalls.
6. **Fix root cause:** patch SSRF, harden URL validation, egress proxies, images, and policies; rebuild from vetted artifacts if app source was affected.
7. **Controlled recovery:** roll out new images/manifests, run allowlist and negative tests. If host compromise is plausible, evaluate node replacement/reimaging and audit all co-located workloads.
8. **Prevent recurrence:** add admission rules blocking unapproved `hostNetwork`/sockets/NodePorts, improve flow alerts, and tighten admin endpoint governance.

If a container held control over the Docker daemon, assume the blast radius may extend beyond the container. Deleting that Pod/container alone does not guarantee the host remains trustworthy.

## 16. Checklist for Securing Internal Services and Host Endpoints

### Network Design

- [ ] Connectivity matrix documents source → destination → port → justification → owner and exception expiry.
- [ ] Networks/namespaces segregated by trust level, not project names alone.
- [ ] Backend databases/caches/queues do not publish ports to hosts or the Internet unnecessarily.
- [ ] Ingress, NodePort, LoadBalancer, `hostPort`, and `hostNetwork` fully inventoried.
- [ ] Identity/authorization enforced at APIs/databases, not relying solely on private networks.

### Docker and Host

- [ ] User-defined networks connect only containers needing to communicate; backends marked `internal` where suitable.
- [ ] Port publishing binds only approved interfaces, never defaulting to **0.0.0.0**.
- [ ] Docker/containerd sockets never mounted into ordinary applications.
- [ ] Unauthenticated Docker TCP API disabled; admin endpoints use TLS/IAM/firewalls.
- [ ] Host firewalls aligned with Docker iptables/nftables and tested from external sources.
- [ ] Containers run non-privileged, without host network unless needed, with minimal capabilities.

### Kubernetes and Egress

- [ ] CNI actively enforces NetworkPolicy; negative tests performed.
- [ ] Appropriate default deny exists with allow rules scoped by Pod/namespace and port/protocol.
- [ ] `namespaceSelector` and `podSelector` combined with proper AND logic, never widened accidentally via OR.
- [ ] DNS UDP/TCP 53 opened only to the real resolver; NodeLocal and Service NAT verified.
- [ ] Dedicated policies cover `hostNetwork`/host endpoints/metadata, beyond Pod NetworkPolicy alone.
- [ ] Kubernetes RBAC restricts **pods/exec**, **pods/portforward**, and `privileged`/`hostPath` Pod creation.
- [ ] ServiceAccounts do not auto-mount tokens when apps do not need the Kubernetes API.
- [ ] Workload and namespace labels protected via edit permissions/admission control.

### Verification and Operations

- [ ] Positive tests prove business connections work under policy.
- [ ] Negative tests prove unauthorized sources cannot reach destinations.
- [ ] Traffic to host/node/metadata verified in staging per CNI/cloud policies.
- [ ] Flow logs, admin audits, runtime detection, log retention, and alerts active.
- [ ] Review processes exist for exceptions, firewall changes, and rollbacks.
- [ ] Runbooks exist for SSRF, lateral movement, socket leaks, and host compromise.

## 17. Case Study Exercise and Rubric

**Context:** A company runs frontend, API, PostgreSQL, and an internal dashboard on Kubernetes. CI builds images with Docker on dedicated runners. Currently every Pod can connect to every Service; the dashboard is published via NodePort; a monitoring tool mounts **docker.sock** into a container. Security requires preventing a frontend SSRF vulnerability from reaching the host and database.

**Requirements:**

1. Build a connectivity matrix specifying required inbound/outbound ports.
2. Design ingress/egress NetworkPolicies so frontend calls only API, API calls only database and the exact DNS resolver, and frontend→database is denied.
3. Explain why ClusterIP and default deny alone do not stop all paths to kubelet, metadata, `hostNetwork`, and the Docker socket.
4. Propose replacing the dashboard NodePort with an admin endpoint gated by VPN/SSO/TLS and ACLs or a suitable internal gateway.
5. Propose replacing the Docker socket mount with a read-only collector/proxy or monitoring tool with strictly scoped permissions.
6. Write staging positive/negative tests for the API and database without disrupting production.
7. Add pipeline admission policies blocking unapproved `hostNetwork`, `privileged`, and `hostPath`/socket mounts.
8. Design alerts when business workloads access node IPs, metadata, or admin ports.

### Acceptance Rubric

| Criterion | Evidence |
| --- | --- |
| Business-aligned segmentation | Network matrix and flow diagram approved by owners |
| Backend unexposed | DB unpublished; matching NetworkPolicy/API/database ACLs |
| Unauthorized sources blocked | Negative tests frontend→DB and unapproved client→API FAIL |
| Valid paths preserved | Positive tests frontend→API and API→DB PASS |
| Host protected | Admin firewalls/auth, socket isolation, `hostNetwork` policy |
| CNI limits recognized | Environment-specific node-local/metadata tests included |
| Identity and auditing | TLS/mTLS/app auth, RBAC, flow/admin logs |
| Rollback ready | Change record, phased rollout, and recovery plan |

### Self-Check Questions

1. Why does a **ClusterIP** Service fail to stop Pods in other namespaces from calling it?
2. Does **--internal** on a Docker network block two containers on the same network from exchanging traffic?
3. With **-p 127.0.0.1:18090:80**, can a peer container on the same Docker network still call the container by name/port 80? Why?
4. Why can't mounting **docker.sock** be protected solely by NetworkPolicy?
5. How do **namespaceSelector** and **podSelector** inside a single **from** item differ from placing them in two separate items?
6. Why must both API ingress and frontend egress be checked if both have default-deny?
7. Why might a Kubernetes NetworkPolicy exist yet fail to block traffic?
8. How can an SSRF-vulnerable Pod leverage DNS rebinding or metadata addresses, and what defensive layers are needed?
9. Why does an HTTP **403** differ from a **connection timeout** when evaluating segmentation effectiveness?
10. If a workload is allowed to call an API yet uses shared admin credentials, is network segmentation sufficient?

## 18. Key Takeaways

- **Internal services are not automatically protected services**: restrict exact sources/destinations/ports and authenticate identities.
- **Docker bridge networks, host port bindings, and Kubernetes ClusterIP** organize connectivity; they do not replace policies/authorization.
- **NetworkPolicy must be enforced by the CNI and proven with negative tests**; paths to nodes, `hostNetwork`, metadata, and Unix sockets have exceptions requiring dedicated host/network layers.
- **Never mount container runtime sockets**, enable `privileged`, or open broad management ports merely for operational convenience.
- Sound design combines **sensible default-deny, business-matrix allowlists, permitted DNS egress, least-privilege RBAC/identities, audit/flow logs, and incident response plans**.
