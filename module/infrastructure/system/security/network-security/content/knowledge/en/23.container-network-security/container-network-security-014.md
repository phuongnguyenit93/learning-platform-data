# Pre-Release Container Network Verification

## Learning Objectives

After completing this lesson, you will be able to:

1. Define **pre-release container network security acceptance criteria** and distinguish declared configuration (*declared*), runtime observations (*observed*), and actual traffic enforcement (*effective enforcement*).
2. Build a **source → destination → protocol/port → purpose → allow/deny matrix** across frontends, APIs, databases, DNS, monitoring, administration, external services, and the control plane.
3. Verify **Docker/Compose networking**: bridge networks, `ports`, `expose`, `network_mode: host`, multi-network attachments, IP bindings, IPv4/IPv6, daemon sockets, firewalls, and direct routing.
4. Verify **Kubernetes Services, Ingress/Gateways, NetworkPolicies, CNIs, namespaces, `hostNetwork`, `NodePort`, `LoadBalancer`**, and alignment with cloud SGs/NSGs/firewalls.
5. Verify **DNS, outbound Internet egress, NAT, egress proxies, TLS/mTLS, service identity, certificate expiry, trust chains, and API authorization** wherever raw network controls stop short.
6. Design **preflight, staging, canary, positive/negative reachability checks, and rollback** backed by traceable evidence and release-blocking gates.
7. Author and interpret **Compose specs, Kubernetes YAML, checklists, release evidence records, and an offline Python evaluator**, understanding each tool's limits.
8. Classify outcomes accurately as **PASS / BLOCK / WARN / INCONCLUSIVE** without confusing a timeout or clean config file for security proof.

## 1. Why Verify Container Networking Before Release?

A containerized service can pass unit tests, vulnerability scans, and CI builds yet trigger an outage or breach immediately upon deployment:

- A database or Redis instance accidentally gets published on a public interface.
- An API meant only for the frontend proves reachable from a guest VLAN, another workload, or an unauthorized namespace.
- Security policies lock down ingress while forgetting **egress**, leaving containers free to open arbitrary outbound Internet connections.
- Kubernetes `NetworkPolicy` YAML exists, yet the **CNI does not enforce it**, selectors match zero Pods, or blocked DNS stalls startup.
- HTTPS ingress enforces protection properly, yet a **NodePort, Pod IP, or direct route** bypasses the gateway straight to the backend.
- IPv4 rules look tight while IPv6 `::/0` or a secondary UDP/443 listener stays open.
- Service mesh mTLS protects primary HTTP while a debug port or non-sidecar flow skips enforcement.
- A NetworkPolicy edit drops kubelet/LB health probes, causing HTTP 503s with zero app-code changes.
- Updated firewall policies land in Git while live workloads never receive the changes.
- Incidents surface late, rollback paths were never exercised, and logs lack root-cause attribution.

**Pre-release container network verification** acts as a **security gate** inside delivery pipelines: promoting releases only when intended network topology works cleanly, dependencies pass, and unapproved paths are verified blocked.

Within `SECURITY_NETWORK_SECURITY`, this sits in **Container Network Security**, uniting **segmentation, firewalls, VPN/ZTNA, IDS/IPS, DNS, TLS/PKI, cloud security, and threat modeling**.

> **Core principle:** "Observing no successful connection" does not prove a policy blocked traffic; "having a default-deny YAML" does not prove CNI enforcement; and "app HTTP 200" never proves TLS, end-user authorization, or segmentation is secure.

### 1.1. What Questions Must a Release Gate Answer?

1. **Who needs to talk to whom?** Verified source/destination identities, not just container names.
2. **Which hops carry traffic?** Host, network namespace, bridge, proxy, NAT, cloud VPC, CNI, mesh, load balancer.
3. **Which directions are allowed?** Explicit rules for both ingress and egress.
4. **Which protocols and ports?** TCP, UDP, ICMP/ICMPv6, HTTPS, gRPC, DNS, management ports.
5. **Which identities are accepted?** Workload identity, TLS server names, client certs, ServiceAccounts, user roles.
6. **What fails if a policy is wrong?** Data exposure, lateral movement, broken DNS, outages, blind monitoring.
7. **Which evidence proves compliance?** Manifest diffs, runtime inventories, live rules, logs, positive/negative tests, owner sign-off.
8. **What triggers a BLOCK?** Unexpected public ports, exposed admin interfaces, cross-tenant leaks, failed negative tests, or missing evidence on critical boundaries.

## 2. Defining Scope and Verification Layers

### 2.1. Three States That Must Never Be Conflated

| State | Question Answered | Example Evidence | Limitation |
|---|---|---|---|
| **Declared** | How is the system *configured*? | Compose `ports`, Kubernetes YAML, Terraform, Helm values, policy-as-code | May differ from live runtime |
| **Observed** | What is *actually running* now? | `docker inspect`, `kubectl get`, cloud rule inventories, live listeners/routes | Does not confirm packets actually pass or drop |
| **Enforced** | Are real packets/requests *permitted or denied*? | Probes from exact source zones, firewall/CNI telemetry, proxy logs, mTLS/auth results | Skewed by app health, sampling, timeouts, or test scope |

**Pre-release PASS demands correlated evidence across all three layers** on critical boundaries. Not every flow needs full packet capture; calibrate testing rigor to risk.

### 2.2. Verification Targets

- **Workloads:** containers, Pods, sidecars, init containers, Jobs, and gateway components.
- **Runtime / host:** Docker Engine, containerd/CRI, namespaces, `veth`, bridges, `hostNetwork`, port mappings.
- **Orchestrator:** Compose, Kubernetes, CNI, NetworkPolicy, Gateway/Ingress, service discovery.
- **Cloud:** VPC/VNet, SG/NSG/firewall rules, load balancers, NAT, peering, private endpoints.
- **Security services:** DNS, WAF, service mesh, cert managers, IdPs, secrets, egress proxies, telemetry.
- **Callers:** Internet, internal users, guest/BYOD, admin workstations, CI runners, sibling workloads/namespaces/tenants, partners/VPNs.
- **Targets:** public HTTPS, private APIs, databases, caches, metrics, admin interfaces, metadata/control plane.

This gate does not audit full OS hardening or source-code quality—it focuses strictly on **controls shaping network reachability and access boundaries**.

### 2.3. Target Topology Diagram Required Before Deployment

```mermaid
flowchart LR
    I["Internet"] --> LB["Public LB / WAF / TLS edge"]
    LB --> GW["Ingress gateway"]
    GW --> API["API workload"]
    API --> DB["Database"]
    API --> DNS["Trusted DNS"]
    API --> EXT["Approved outbound service"]
    MON["Monitoring collector"] --> MET["Restricted metrics"]
    ADM["Managed admin"] --> Z["VPN / ZTNA / PAM"]
    Z --> CTRL["Private management endpoints"]
    UN["Untrusted namespace / guest"] -. "Expected DENY" .-> API
    UN -. "Expected DENY" .-> DB
    I -. "Expected DENY" .-> CTRL
```

This is a **logical architecture diagram**, not a substitute for real IP ranges, routes, NAT behavior, and enforcement rules. An L7 reverse proxy terminates and opens separate upstream sessions, while cloud LBs and CNIs rewrite source IPs across hops.

## 3. Setting Acceptance Criteria and Ownership

### 3.1. Mandatory Inputs

Every release candidate should document:

| Input | Required Details |
|---|---|
| Release | Release ID, commit/image digest, environment, target rollout time |
| Workload | Image, container/Pod, namespace/network, ServiceAccount, owner |
| Host / cluster | Node/VM, VPC/VNet, zone/region, CNI/network driver version |
| Network intents | Approved allow flows + explicit deny boundaries, protocols/ports |
| Public exposure | DNS/FQDN, VIP/LB, host-published ports, IPv4/IPv6 |
| Private traffic | App→DB, DNS, metrics, mesh control, secrets, artifact registries |
| Management | Admin endpoints, bastion/PAM, CI identity, runtime/daemon/API access |
| Security policies | NetworkPolicy, cloud SGs/firewalls, gateway/mTLS/auth policies |
| Evidence | Test plan, observed inventories, logs, change ticket, rollback plan |
| Ownership | Service owner, platform/network owner, security reviewer |

**An unowned newly exposed port** should pause release or mandate formal review—never assume "the framework opened it, so it must be fine."

### 3.2. Risk Tiering Before Designing Tests

| Tier | Examples | Suggested Controls |
|---|---|---|
| **Public edge** | Intentionally Internet-facing HTTPS | TLS, WAF/rate limits, ingress scoping, app AuthN/AuthZ |
| **Private application** | Service-to-service APIs | Segmentation + workload auth + scoped ports |
| **Data tier** | Databases, secret stores, caches | Non-public, exact caller allowlist, auth/encryption, audits |
| **Control / management** | Docker API, Envoy admin, Kubernetes API | Zero Internet exposure; IAM/MFA/PAM/UDS and auditing |
| **Observability** | Metrics, traces, health endpoints | Read-only collectors, zero admin rights |
| **Third-party egress** | Payment, email, registries | Allow per endpoint/identity; never allow-all |
| **DNS / time / PKI** | DNS resolvers, NTP, OCSP/CRL | Minimal grants needed for TLS, startup, and logging |

An unexpectedly exposed admin or data port usually triggers a **release blocker**, whereas an internal metrics label change adding zero network exposure merits routine review.

## 4. Start From the Expected Traffic Matrix

### 4.1. Three-Tier Illustrative Matrix

Workloads:

- `edge`: public HTTPS reverse proxy.
- `api`: order API.
- `db`: private database.
- `observability`: read-only collector.
- `management`: isolated admin gateway separate from public edge.

| Flow ID | Source | Destination | Protocol/Port | Decision | Rationale |
|---|---|---|---|---|---|
| F01 | Internet | `edge` | TCP/443 | ALLOW | Public ingress |
| F02 | `edge` | `api` | TCP/8080 | ALLOW | Reverse proxy upstream |
| F03 | `api` | `db` | TCP/5432 | ALLOW | Database queries |
| F04 | `api` | approved resolver | UDP/TCP 53 | ALLOW | DNS lookup |
| F05 | `api` | secrets endpoint | TCP/443 | ALLOW | Config / credential fetch |
| F06 | `observability` | metrics exporter | TCP/9100 | ALLOW | Telemetry scraping |
| F07 | approved admin via ZTNA | `management` | TCP/443 | Conditional ALLOW | Operations |
| F08 | Internet | `db` | TCP/5432 | DENY | Database is non-public |
| F09 | Internet | `management` | Any | DENY | Management is private |
| F10 | untrusted workload | `api` | TCP/8080 | DENY | Outside trust zone |
| F11 | `edge` | `db` | TCP/5432 | DENY | Edge must not hit DB directly |
| F12 | `api` | arbitrary Internet | Any | Policy DENY | Egress least privilege |
| F13 | guest / BYOD | internal metrics | TCP/9100 | DENY | Metrics are non-public |
| F14 | `db` | `api` (new session) | TCP/8080 | DENY | No reverse connection need |

In production, attach **DNS names, namespaces, Pod/service identities, post-NAT IPs, IPv6, TLS names, owners, tests, and log sources**.

### 4.2. Specify Return Traffic Clearly

Under **stateful** filters, replies on an allowed `API → DB` flow need no separate rule allowing `DB → API` new sessions. Across **stateless ACLs**, however, explicit return rules are required.

Never write `F14 DENY` loosely as "drop all packets from DB to API," which would drop valid **return replies**. State clearly "**DB initiating new sessions to API**" vs. "**DB replying on API-initiated connections**."

### 4.3. Never Write Merely "Internal" or "Trusted"

A network named `trusted-net` creates zero identity or ACL enforcement. Specify **exact targets, allowed sources, ports, owners, and justifications**. Whenever rules select by labels/ServiceAccounts, govern **who can attach those labels or accounts**.

## 5. Threat Modeling Before Selecting Tools

### 5.1. Common Dangerous Assumptions

- "Container has no `ports`, so nothing can connect": peers on the same bridge/Pod or direct routes can still connect.
- "A Kubernetes NetworkPolicy file exists, so traffic is enforced": the CNI might ignore it or selectors might match nothing.
- "Same namespace means every service can call every other service": namespaces do not isolate networks.
- "No public IPv4 means zero public exposure": check global IPv6, LBs, VPNs, peerings, NodePorts, and proxies.
- "Blocking port 8080 on host `INPUT` suffices": Docker DNAT forwarded packets traverse `FORWARD` instead.
- "mTLS is enabled, so egress filtering is optional": peer authentication and network reachability solve different threats.
- "Obscure debug port numbers don't need auth": obscurity never authorizes callers.
- "Cloud SG denies it, so internal isolation is complete": same-node/same-Pod flows skip cloud SGs.
- "Smoke tests returned HTTP 200, so release is safe": ignores negative paths, TLS verification, and sensitive data leaks.

### 5.2. Analyzing a Container Compromise Scenario

Suppose an attacker gains code execution inside `edge` **without Docker/Kubernetes admin rights**. Ask:

1. Which APIs, DBs, metadata, metrics, or internal admin endpoints can that process dial?
2. Does the container attach multiple networks?
3. Which NetworkPolicies govern `edge` and its egress?
4. Which source IP do cloud/host firewalls observe after NAT?
5. Are Docker sockets, SA tokens, mounted secrets, or risky network capabilities present?
6. Are node IPs, host loopback (via `hostNetwork`), overlays, VPNs, or IPv6 routable?
7. Do target services enforce their own service identity and authorization?
8. Are Internet egress and DNS monitored?

The aim is not "guaranteed unhackable containers," but **bounding lateral movement and exfiltration if a workload is breached**.

### 5.3. Risk Findings Mapped to Release Gates

| Drift / Finding | Attack Path or Outage | Gate Outcome |
|---|---|---|
| Public `db:5432` | Unauthorized DB exposure | BLOCK |
| Unapproved app `--network host` | Listeners bypass bridge assumptions | BLOCK / exception approval |
| Docker socket mounted in web app | Host container control-plane exposure | BLOCK |
| Invalid cross-tenant allow | Lateral movement | BLOCK |
| Policy unenforced by CNI | Paper-only isolation | BLOCK |
| Out-of-baseline allow-all egress | Exfiltration / C2 risk | BLOCK or time-bound exception |
| New policy blocks DNS | Outage / startup failures | BLOCK |
| Monitoring scrape fails | Blind incident response | BLOCK if mandatory telemetry |
| Canary serves invalid certificate | TLS trust failure | BLOCK |
| Missing negative test evidence on high-risk boundary | Unproven isolation | INCONCLUSIVE → hold promotion |
| Unused label change affecting no rules | Minimal risk | WARN / normal review |

`BLOCK`/`WARN` thresholds here are **illustrative policy examples**; each organization defines its own severity levels and exception authority.

## 6. Checking Docker and Compose Before Release

### 6.1. Published Ports and Host Interfaces

Inspect every path:

- Docker CLI `-p`/`--publish` and `-P`/`--publish-all`.
- Dockerfile `EXPOSE` (metadata) and side effects with `-P`.
- Compose `ports` vs. `expose` (**`expose` never publishes to the host nor blocks other ports**).
- `HOST_IP:HOST_PORT:CONTAINER_PORT/PROTOCOL` and default bind behavior.
- `0.0.0.0`, `127.0.0.1`, `::`, `::1`, plus host global IPv6 ranges.
- UDP mappings alongside TCP (especially DNS, QUIC, metrics, debug).
- Compose overrides, profiles, and env vars altering published ports.
- Port collisions or ephemeral random host port assignments.

Example:

```yaml
services:
  edge:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80/tcp"
    networks: [front]

  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
    expose:
      - "8080"
    networks: [front, data]

  db-demo:
    image: nginx:alpine
    networks: [data]

networks:
  front:
    driver: bridge
  data:
    driver: bridge
    internal: true
```

**This example demonstrates network declarations only**, not a functioning reverse proxy or database: `edge` has no upstream proxy config to `api`, and `db-demo` acts solely as an internal placeholder. Loopback binding on `edge` suits **local labs**, never public production ingress.

### 6.2. Inspecting Network Modes and Attachments

- `bridge` / user-defined bridges.
- `host`: shares host networking directly on supported hosts; `ports` behaves differently from bridged containers.
- `none`: suitable for offline batch containers, yet still verify mounts and daemon permissions.
- `macvlan`/`ipvlan`: direct L2/L3 presence on LANs/subnets.
- `overlay`: multi-host reach; evaluate encrypted overlay options and workload policies.
- Rootless Docker / Docker Desktop: VM or user-space port forwarding behaves differently from Linux rootful Engine.

**Naming a network "private" blocks nothing automatically.** Peers on the same bridge reach every listening port absent extra controls, and multi-homed containers (`front` + `data`) bridge tiers if compromised.

### 6.3. Runtime Privileges and Control Sockets

Audit risks far larger than one app port:

- Bind-mounting `/var/run/docker.sock` into Internet-facing containers.
- `privileged` containers or broad capabilities like `NET_ADMIN`/`NET_RAW`.
- Unapproved `pid: host` or `network_mode: host`.
- Host network namespace mounts or sensitive secret/config host paths.
- Remote Docker TCP APIs lacking mTLS/auth and IP allowlists.
- Ungoverned host users holding Docker daemon privileges.

On rootful Linux hosts, Docker daemon privileges amount to powerful host control. **Container network isolation cannot compensate for over-privileged daemon access.**

### 6.4. Static Review Alone Is Insufficient

A Compose file showing `ports: []` never guarantees the host lacks:

- Other containers in the stack with published ports.
- CI Compose override files.
- Stale legacy containers left running.
- Manual reverse proxies or SSH/VPN tunnels into containers.
- Direct routing to container subnet prefixes.
- Out-of-band cloud/host firewall edits.
- Host-networked sibling services.

Static review only earns a **declared-state PASS**; live runtime and external reachability checks remain mandatory.

## 7. Checking Kubernetes Workloads and Services

### 7.1. Mandatory Manifest Inventory

| Resource | What to Verify |
|---|---|
| **Pod / Deployment / DaemonSet / Job** | Labels, namespace, ServiceAccount, `hostNetwork`, container ports, sidecars |
| **Service** | Type (`ClusterIP`/`NodePort`/`LoadBalancer`), `ports`/`targetPorts`, selectors, `externalIPs` |
| **Ingress / Gateway** | Hostnames, TLS listeners, backends, match rules, default catch-all routes |
| **NetworkPolicy** | `podSelector`, `policyTypes`, ingress/egress rules, `namespaceSelector`, `ipBlock` |
| **CNI / dataplane** | Active NetworkPolicy enforcement, host-traffic / IPv6 caveats |
| **Service mesh** | Sidecar/ambient enrollment, mTLS mode, authZ policies, egress gateways, exceptions |
| **Cloud infrastructure** | Node/Pod SGs, VPC routes, LB security, firewalls/NACLs |
| **RBAC / Admission** | Who can edit Services/Ingresses/NetworkPolicies, `exec`, `port-forward`, Secrets |

Setting `containerPort: 8080` in a PodSpec is merely **port metadata**; it neither publishes to the Internet nor blocks unlisted listening sockets.

### 7.2. `ClusterIP` Does Not Mean "Same-Namespace Callers Only"

`ClusterIP` typically serves cluster-internal routing, yet reachability depends on CNI topology, policies, and gateways. Never assume:

- Only same-namespace Pods can reach the Service.
- Cross-namespace Pods won't discover DNS names.
- VPN/VPC clients lack routes to internal endpoints.
- Only ports listed on the Service can be dialed directly on Pod IPs.

Distinguish **Service VIPs** from **direct Pod IPs** and confirm CNI/NetworkPolicy coverage across both.

### 7.3. `NodePort` and `LoadBalancer`

`NodePort` can expose Services across **node IPs** whenever routes and cloud firewalls allow; `LoadBalancer` provisions **public or internal cloud LBs** based on annotations and provider defaults.

Release gates must verify:

- Did Service `type` shift relative to baseline?
- Do annotations/controllers provision public LBs unexpectedly?
- Which nodes expose NodePorts, and which source zones can route to them?
- IPv4/IPv6 listeners and LB health-checker IPs.
- Whether `externalTrafficPolicy` and source IP preservation alter policy matching.
- Whether direct NodePort access bypasses WAF/TLS frontends.
- Whether `externalIPs` or `hostPort` create shadow paths.

Having a NodePort does not automatically prove Internet exposure—equally, omitting Ingress does not prove zero public paths exist.

### 7.4. `hostPort` and `hostNetwork`

`hostPort` and `hostNetwork: true` bind directly onto node networking depending on CNI/runtime, unlike overlay-isolated `containerPort`s.

Baseline policy should **forbid `hostNetwork` and `hostPort` outside approved DaemonSets/gateways**, pairing exceptions with host firewalls, node-pool isolation, and runtime telemetry.

## 8. NetworkPolicy: Verifying Exact Semantics Pre-Release

### 8.1. Selecting Pods for Isolation

Consider:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-default-deny
  namespace: app
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
    - Egress
```

This defines **zero allow rules** for ingress and egress on `app=api` Pods, assuming **active CNI enforcement** and zero overlapping permissive policies.

Remember:

- Native Kubernetes NetworkPolicies use **additive allow semantics**: any other matching policy can add permitted flows; "default deny" never blocks later allow rules from reopening paths.
- **Ingress and egress isolation operate independently** per `policyTypes` and selection.
- If no policy selects a Pod in a direction, that direction remains open by default.
- Standard NetworkPolicy offers neither end-user authentication nor universal FQDN firewalling.
- Verify CNI behavior on `hostNetwork`, node traffic, and local loopback.

### 8.2. Matching Namespace Labels and Selectors Accurately

Inside NetworkPolicy:

- Standalone `podSelector` in `from`/`to` matches Pods **in the policy's own namespace**.
- `namespaceSelector` selects peer namespaces by label.
- `podSelector` and `namespaceSelector` **in one peer element** intersect (AND).
- Two separate elements under `from`/`to` union (OR), frequently expanding access unintentionally.

Example matching *strictly ingress-gateway Pods in namespace `ingress`*:

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: ingress
        podSelector:
          matchLabels:
            app: ingress-gateway
    ports:
      - protocol: TCP
        port: 8080
```

This is a **policy snippet**, not a standalone manifest. Verify actual namespace/Pod labels live, and protect org-defined namespace labels against unauthorized edits.

### 8.3. Egress and DNS

Enabling default-deny egress requires opening traffic to the **approved DNS resolver**:

- Cluster DNS often runs in `kube-system` under distribution-specific labels.
- Queries hit a **DNS Service IP** or node-local cache depending on setup.
- CNIs evaluate policies pre- or post-Service DNAT depending on implementation.
- DNS needs **both UDP and TCP 53**.
- Apps using DoT/DoH require approved endpoints, as L3/L4 NetworkPolicy cannot inspect DNS names.

Never declare "DNS properly scoped" when a rule opens port 53 to **all destinations**—restrict to exact resolvers to curb exfiltration/bypass.

### 8.4. Allowed Ingress Often Needs Paired Egress

For `edge → api TCP/8080` to succeed:

- `edge`'s egress policy must permit `api`.
- `api`'s ingress policy must permit `edge`.
- Services, CNIs, routes, cloud SGs, and host policies must align.
- Replies follow stateful connection tracking—never add rogue reverse allow rules opening new connections backward.

Do not blame one selector blindly for timeouts; inspect every hop using telemetry.

## 9. Service Mesh: mTLS Alone Does Not Authorize Release

### 9.1. Signals to Verify

- Are workloads **actually enrolled in the mesh / sidecar / ambient dataplane**?
- Where is **mTLS strict vs. permissive vs. disabled**, and do proxy bypasses exist?
- Do client/server certs match **service identity, SAN/URI SANs, trust bundles, and validity**?
- Do `AuthorizationPolicy` rules enforce **`source principal → destination → action`**?
- Do ingress/egress gateways route cleanly, preserving HTTP/2/gRPC headers and mTLS identity?
- Do logs distinguish **TLS handshake errors, policy denials, app 401/403s, and network timeouts**?
- Could non-mesh clients reach backend Pods directly when L3/L4 rules stay overly permissive?

**mTLS does not authorize every service to call every endpoint**, nor does it replace quotas, rate limits, API authorization, or L3/L4 segmentation.

### 9.2. "Zero Trust" Needs Both Directions

NetworkPolicy trims which workloads can connect at L3/L4; workload identity and authorization govern **who calls and what actions succeed**. Release gates must verify both, not merely "TLS handshake succeeded."

Keep **monitoring and CA-outage runbooks** ready—never toggle off mTLS enforcement silently during recovery without risk sign-off.

## 10. Checking Ingress, Reverse Proxies, and Management Endpoints

### 10.1. One Intentional Public Entry Point

Standard architecture:

```text
Internet
  -> public LB / WAF / TLS edge
  -> ingress gateway
  -> application Service/Pod
  -> database (private)

Admin (managed workstation)
  -> ZTNA/VPN + MFA + PAM
  -> management service

Monitoring collector
  -> private metrics endpoint
```

Release gates verify:

- Only approved hostnames, routes, and ports face the public Internet.
- TLS certs match hostnames, remain valid, and enforce HTTP→HTTPS redirects.
- No default vhost / `Host` / `:authority` / SNI routing spills into admin or sibling tenants.
- Zero shadow `NodePort`, `hostPort`, Docker `-p`, or public-flipped internal LBs exist.
- Reverse proxies strip/ignore spoofable client `X-Forwarded-For` / `Forwarded` headers in trust checks.
- Read-only health/metrics routes stay cleanly separated from mutating admin APIs.
- Rate limits, DoS protections, body limits, and timeouts match operational specs.

### 10.2. Management Endpoints Are Not Ordinary App Routes

Interfaces such as **Envoy admin, HAProxy Runtime API, Traefik dashboard/API, Nginx status, Docker API, Kubernetes API, and cloud LB consoles** expose topology or control-plane actions.

Never expose admin listeners publicly behind "an obscure path and password." Isolate behind **dedicated management networks, strong AuthN/AuthZ, PAM/JIT, auditing, and OS/socket ACLs**, giving collectors strictly read-only metrics access.

### 10.3. Separate App Admin from Proxy Admin

Business `/admin` routes and proxy control APIs need independent tests specifying **exact endpoint, owner, role, and negative test**—an app `/admin` 403 proves nothing about Envoy's admin listener.

## 11. Egress: The Half of Release Gates Commonly Forgotten

### 11.1. Legitimate Egress Destinations

Authorized outbound flows typically include:

- DNS resolvers / NodeLocal DNSCache.
- Time sync (NTP) where required.
- Secret managers and cloud identity/STS endpoints.
- Approved partner APIs (exact FQDNs or governed IP lists).
- Container registries/mirrors (usually **node runtime image pulls**, distinct from Pod egress).
- Telemetry collectors and trace/log sinks.
- Certificate revocation/trust endpoints or service mesh control planes.
- Databases and internal private services on exact ports.

**Never open TCP/443 to `0.0.0.0/0` just to reach one partner HTTPS API.** Standard L3/L4 IPs cannot distinguish domains or URLs; deploy egress proxies, DNS firewalls, cloud L7 firewalls, or verified app allowlists when domain filtering is required.

### 11.2. Avoiding Accidental Egress Outages

Before turning on default-deny egress:

1. Measure live dependencies, separating startup tasks from steady-state traffic.
2. Cover DNS UDP/TCP 53, secrets, identity, telemetry, DBs, and PKI paths.
3. Map NAT/egress gateways and post-NAT IPs visible to external firewalls.
4. Roll out on canary first—test cold startup, token refresh, cert renewal, and retries.
5. Cover both IPv4/IPv6 plus `hostNetwork` and sidecars.
6. Check established-connection behavior across policy edits—test new sockets, timeouts, and live routes.

### 11.3. SSRF and Metadata Endpoints

Apps fetching caller-provided URLs can hit private IPs, loopback, link-local, or cloud metadata endpoints if routing permits.

Pre-release checks:

- Enforce **destination allowlists, redirect blocking toward internal IPs, and method/protocol restrictions** inside URL fetchers.
- Restrict egress to host/control-plane/metadata endpoints using **provider-supported mechanisms**.
- Keep workload IAM / identities strictly least privilege.
- Block more than RFC1918—cover IPv6, link-local, loopback, DNS rebinding, and overlay paths.
- Never run SSRF tests against out-of-scope targets; run safe policy denial verification in authorized labs.

## 12. DNS and Service Discovery in Acceptance Gates

### 12.1. Successful DNS Resolution Does Not Prove Connectivity

A container can resolve `db.internal.test` accurately while TCP/5432 remains blocked by NetworkPolicy, cloud SGs, or host firewalls—or TCP connects while TLS rejects a mismatched server certificate.

Verify **layer by layer**:

```text
Name resolution (DNS A/AAAA / internal service DNS)
    ↓
Routing / Service discovery / endpoint selection
    ↓
L3/L4 filtering + stateful return traffic
    ↓
TCP/UDP connection
    ↓
TLS/mTLS certificate + identity verification
    ↓
HTTP/gRPC/DB authentication and authorization
```

### 12.2. Docker and Kubernetes DNS Differ

- Docker user-defined bridges use **embedded DNS** for container/service discovery.
- Docker default bridge handles name discovery differently—never assume parity.
- Kubernetes Service DNS relies on CoreDNS/kube-dns and namespace suffixes.
- CNI egress policies handle Service VIPs vs. Pod IPs differently by plugin.
- Positive and negative DNS caching affects immediate post-rollout checks.
- IPv6 AAAA and dual-stack Services may choose different paths from IPv4.

Anchor test evidence to **service names and IP families**, never hardcoded ephemeral Pod IPs.

### 12.3. Prevent DNS from Becoming a Bypass Tunnel

Allowing **`UDP/53` to all destinations** lets workloads bypass approved enterprise resolvers or tunnel data. Scope DNS strictly to approved resolvers with logging/filtering while keeping cluster DNS highly available.

## 13. IPv4, IPv6, UDP, and HTTP/3

### 13.1. Dual-Stack Means Two Independent Paths to Test

Dual-stack Pods/hosts resolve both A and AAAA records. Reviewing only `0.0.0.0/0` leaves `::/0` wide open.

Gates must check:

- Actual IPv4/IPv6 addresses on nodes, Pods, Services, and LBs.
- Both IPv4 and IPv6 ingress/egress deny rules.
- Bindings across `127.0.0.1`/`0.0.0.0` and `::1`/`::`.
- Whether the CNI and cloud firewalls enforce IPv6 rules cleanly.
- Essential ICMPv6 (PMTUD/Neighbor Discovery)—avoid blanket ICMPv6 blocks.
- Flow logs and negative probes across both address families.

### 13.2. TCP/443 and UDP/443 Are Distinct Protocols

HTTP/3 uses QUIC/UDP while traditional HTTPS uses TCP. If edges advertise both:

- Enforce firewall/listener policies across **both TCP and UDP**.
- Enforce equivalent TLS, authority, and routing rules on HTTP/3 proxies.
- Never let a TCP `SYN` test represent UDP reachability.
- Never assume TLS-over-TCP sensors inspect QUIC.
- Restrict or fall back cleanly if security infrastructure lacks HTTP/3 visibility.

### 13.3. Direct IPv6 Routing and Bypassing Host Port Publishing

Docker bridges in direct-routing/gateway modes or VPC-routable Pods can be reachable directly over the network **without traversing host-published ports**.

**Absent `ports` in Docker or absent public Ingress in Kubernetes proves nothing alone.** Trace every route to container/Pod IPs, node IPs, Service VIPs, and alternate LBs.

## 14. Evaluate Host Firewalls, Cloud Policies, and NAT Together

### 14.1. Logical Traversal Order (Deployment-Dependent)

```text
External source
   -> public IP / VPN / private network
   -> cloud SG/NSG/firewall, route, NAT, LB (if present)
   -> host network namespace
   -> Docker netfilter / CNI service path
   -> container or pod network namespace
   -> process listener / mesh
   -> application
```

Hops shift or disappear by platform: Docker Desktop uses a VM, rootless Docker uses user-space forwarders, Kubernetes Services apply DNAT/eBPF, and L7 proxies terminate connections.

### 14.2. Docker Netfilter and UFW

On Linux Engine with `iptables`, published-port packets undergo DNAT and traverse **`FORWARD`**, bypassing host **`INPUT`** rules. UFW or host firewalls filtering only `INPUT` leave published container ports exposed.

In supported iptables modes, **`DOCKER-USER`** filters forwarded container traffic—yet **`nftables` backends, rootless mode, Docker Desktop, and gateway modes behave differently**. Verify exact host backends before writing chain-specific rules.

### 14.3. `conntrack`, Established Sessions, and Policy Rollback

Stateful filters pass replies on tracked flows. After a rule update, existing established sessions **behave differently per engine/provider**—removing an allow rule does not always kill open sockets immediately.

Release gates should:

- Test **new connections** post-change.
- Check long-lived gRPC, WebSocket, and DB connection-pool lifecycles.
- Monitor `conntrack`/NAT/LB tables and multi-node asymmetric routing.
- Maintain explicit session-termination plans during compromise response.
- Never call a rollback complete while stale pooled connections remain broken.

## 15. Verifying TLS, mTLS, and Network Identity

### 15.1. Key Checks

- Public ingresses present valid certificates matching exact FQDNs/`SAN`s, trusted issuers, and full chains.
- Clients enforce **hostname verification** and proper truststores—never `--insecure`.
- mTLS peers validate client/server EKUs, trust bundles, renewals, and authorization policies.
- Egress proxies and reverse proxies validate **upstream backend certificates**; edge TLS termination never protects internal hops automatically.
- Certificate/secret rotation works cleanly without dropping service calls.
- QUIC/HTTP3, SNI, and HTTP `Host`/`:authority` route strictly to intended origins with zero admin bleed-through.
- Logs record handshake failures and auth verdicts while omitting private keys and tokens.

### 15.2. Network Allow Differs from Authorization

Even when `api → db TCP/5432` passes network policies, the DB must still enforce **identity, credentials, RBAC, and data grants**. Even when mTLS passes, a peer cert does not grant arbitrary API methods.

**Include at least one negative test per sensitive tier proving "network reachable, yet app rejects under-privileged role"** so segmentation is never mistaken for authorization.

## 16. Release Gate Pipeline from Declaration to Enforcement

### 16.1. Pipeline Flow

```mermaid
flowchart TD
    A["PR / image / manifests"] --> B["Inventory + flow diff"]
    B --> C["Static policy-as-code checks"]
    C --> D{"Critical config issue?"}
    D -- Yes --> X["BLOCK + remediation"]
    D -- No --> E["Deploy staging / ephemeral environment"]
    E --> F["Observe effective runtime config"]
    F --> G["Positive reachability + TLS/app checks"]
    G --> H["Negative isolation + egress checks"]
    H --> I{"Evidence complete and pass?"}
    I -- No --> X
    I -- Yes --> J["Canary / progressive rollout"]
    J --> K["Telemetry, SLO, drift monitoring"]
    K --> L{"Healthy and compliant?"}
    L -- No --> M["Stop promotion + rollback"]
    L -- Yes --> N["Record evidence + release approval"]
```

Design the gate to **fail closed on critical risks**, while **holding promotion cleanly on `INCONCLUSIVE`** results in staging/canary rather than breaking Production over flaky test harnesses.

### 16.2. Gate Phases and Artifacts

| Phase | Activities | Output / Evidence |
|---|---|---|
| **Design** | Flow matrix, threat model, owners | Approved network intent |
| **Static** | Lint IaC/Compose/K8s and run policy checks | CI report + ruleset version |
| **Deploy staging** | Apply candidate into authorized environment | Deployment revision / image digest |
| **Observed inventory** | Capture listeners, Services/Ingresses, SGs, policies | Live runtime snapshot |
| **Positive tests** | Verify valid flows, DNS/TLS/auth, and health | Test results + UTC timestamps |
| **Negative tests** | Verify blocked Internet→DB, cross-namespace, admin, egress | PEP/probe evidence |
| **Canary** | Admit limited live traffic; watch connection reuse | SLOs, error metrics, audits |
| **Promotion** | Advance only when zero blockers remain | Sign-off + evidence links |
| **Post-release** | Watch drift/reachability regressions and alerts | Monitoring alert thresholds |

**Tools need not be identical across every stack.** Define required verification outcomes first, then pick scanners and probes fitting your Docker, Kubernetes, cloud, and CNI environment.

## 17. Static Preflight: Auditing IaC and Manifests Before Deploy

### 17.1. Config Anti-Patterns to Flag Automatically

| Category | Detection Condition | Gate Action |
|---|---|---|
| **Docker publish** | `0.0.0.0`/`::` or unapproved host IP on sensitive port | BLOCK or require public ingress sign-off |
| **Docker publish-all** | `-P` / `--publish-all` outside approved exceptions | BLOCK |
| **Host network** | `network_mode: host` or `hostNetwork: true` | BLOCK absent approved exception |
| **Privileged** | `privileged: true` or overly broad net capabilities | BLOCK lacking justification and owner |
| **Docker socket** | Daemon socket mounted in Internet-facing container | BLOCK |
| **Database exposure** | Host-published DB, cache, or admin port | BLOCK outside explicit approved cases |
| **K8s Service** | New `LoadBalancer`/`NodePort`, `externalIPs`, `hostPort` | Review / BLOCK per policy |
| **Ingress / Gateway** | Unlisted public listener or default route hitting admin | BLOCK |
| **NetworkPolicy** | Missing ingress/egress isolation on governed apps | BLOCK when policy is mandatory |
| **Policy selectors** | Over-broad or zero-matching namespace/Pod selectors | BLOCK or INCONCLUSIVE until verified |
| **Egress** | Unlisted allow-all Internet egress outside baseline | BLOCK / time-bound exception |
| **IPv6** | Public IPv6 omitted from rules/tests | BLOCK on critical dual-stack releases |
| **Mesh** | Sensitive workload left in permissive mode unapproved | BLOCK |
| **IAM / RBAC** | Workload able to edit Services/NetworkPolicies unnecessarily | BLOCK |
| **Secrets** | Plaintext tokens, API keys, or private keys in manifests | BLOCK and rotate/remediate per policy |

**"Image omits `EXPOSE`" is never a security control.** Container processes open sockets regardless of metadata; pair static scans with live listener audits.

### 17.2. Audit Rendered Manifests, Not Raw Templates

Helm, Kustomize, and Compose **values, overlays, profiles, and defaults** transform source templates heavily. Run gates against **final rendered deployment manifests**.

Illustrative inspection commands in **authorized environments**:

```bash
# Docker Compose: print resolved effective configuration.
docker compose -f ./compose.release.yaml config

# Kustomize: render YAML without applying.
kubectl kustomize ./overlays/staging

# Helm: render templates with values without installing.
helm template release-demo ./chart \
  --namespace app \
  --values ./values.staging.yaml
```

Cautions:

- Rendered output can expose **env vars or secrets** if templates inject them; run in secured pipelines, redact outputs, and keep raw renders private.
- `helm template` cannot verify admission webhooks, CNI enforcement, or cloud side effects.
- `kubectl kustomize` renders locally without mutating clusters.
- Record **config revisions and hashes** of scanned artifacts so nothing swaps between gate PASS and deploy.

### 17.3. Automated Enforcement via Policy-as-Code

Tools like **OPA/Conftest, Gatekeeper, Kyverno, or custom CI linters** enforce guardrails automatically:

- Ban `type: LoadBalancer` in namespace `data`.
- Allow Internet-facing listeners strictly in `ingress`.
- Block `hostNetwork` outside approved DaemonSet owners.
- Mandate owners and expirations on every network exception.
- Mandate NetworkPolicies (or equivalents) on sensitive workloads.
- Block default allow-all Internet egress absent allowlist approvals.

**Passing admission only checks declared rules.** Missing policies, unsupported CNIs, or runtime drift still leave systems exposed—always verify runtime and datapath enforcement.

## 18. Complete NetworkPolicy Verification Walkthrough

### 18.1. Topology Assumptions

- Namespace `app` contains Pods labeled `app: api`.
- Namespace `ingress` contains Pods labeled `app: ingress-gateway`.
- Namespace `data` contains Pods labeled `app: db`.
- Cluster DNS Pods reside in `kube-system` with label `k8s-app: kube-dns` **in some setups**, which must be verified live.
- `api` only accepts TCP/8080 from `ingress-gateway`, and only calls DB TCP/5432 plus DNS UDP/TCP 53.
- CNI enforces standard NetworkPolicy accurately across lab test paths.

### 18.2. NetworkPolicy Template

```yaml
# Lab example: apply ONLY after verifying live namespace/Pod labels.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-network-allow-required
  namespace: app
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress
          podSelector:
            matchLabels:
              app: ingress-gateway
      ports:
        - protocol: TCP
          port: 8080
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: db
      ports:
        - protocol: TCP
          port: 5432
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

### 18.3. What This Policy Covers—and What It Does Not

Assuming assumptions hold, this policy:

- Permits strictly **matching ingress-gateway Pods in namespace `ingress`** to hit `api` TCP/8080.
- Permits `api` outbound strictly to **matching DB Pods in `data`** on TCP/5432.
- Permits `api` DNS queries to selected DNS Pods on UDP/TCP 53.
- Isolates other ingress/egress flows **within this policy's additive scope**.

Caveats:

1. **Another NetworkPolicy** matching `api` Pods can **widen** allowed traffic additively.
2. **Node, `hostNetwork`, kubelet, and control-plane traffic** follow CNI-specific rules.
3. If ingress arrives from an external LB/node IP, gateway Pod selectors might fail to match—test the real path.
4. Clusters with differently labeled DNS Pods or NodeLocal DNSCache need adjusted rules.
5. Secrets, cloud metadata, or telemetry egress require explicit scoped rules—never fix with allow-all.
6. NetworkPolicy checks neither **HTTP methods/paths, DNS domains, nor DB user grants**.
7. This policy never guarantees `db` blocks other callers—**`db` needs its own ingress rules**.
8. Always verify label matches post-deploy; syntactically valid selectors matching **zero Pods** cause silent outages.

**Never promote this manifest straight to production without a traffic matrix plus positive/negative tests.**

## 19. Safe Read-Only Runtime Inspection

### 19.1. Docker / Compose

```bash
# Run on authorized lab hosts; strictly read-only.
docker ps --format "table {{.Names}}\t{{.Ports}}\t{{.Networks}}"

# Inspect port bindings and network mode for a specific container.
docker port CONTAINER_NAME
docker inspect --format \
  '{{.HostConfig.NetworkMode}} {{json .HostConfig.PortBindings}}' \
  CONTAINER_NAME

# View attached containers, driver, subnet, and gateway.
docker network inspect NETWORK_NAME

# For Compose stacks, view resolved configuration.
docker compose -f ./compose.release.yaml config
```

Check **every running container**, especially orphaned instances or similarly named containers. Skip dumping `Config.Env` secrets just to inspect network bindings.

### 19.2. Kubernetes

```bash
# Read-only checks within authorized namespaces.
kubectl get pods -n app -o wide
kubectl get services -n app -o wide
kubectl get ingress -n app
kubectl get networkpolicy -n app
kubectl describe networkpolicy api-network-allow-required -n app

# View resolved Service endpoints:
kubectl get endpointslices -n app \
  -l kubernetes.io/service-name=api

# Check caller rights without opening a port-forward session:
kubectl auth can-i create pods/portforward -n app
```

Also inspect **Ingress/Gateways across related namespaces**, peer egress/ingress policies, CNI features, cloud LBs/SGs, and admission webhooks.

Never mistake `kubectl describe` output for runtime enforcement proof—**API acceptance never proves CNI packet dropping**.

### 19.3. Linux Host and Cloud

```bash
# Read-only checks on authorized lab machines.
ip route
ip -6 route
ss -lnt
ss -lnu

# Check active firewall backend with read permissions.
sudo iptables -S
sudo iptables -t nat -S
sudo nft list ruleset
```

Never run `iptables -F`, toggle `ip_forward`, stop Docker, or drop firewalls to debug. Inspect cloud SGs/NSGs/effective routes read-only via proper roles—never open `0.0.0.0/0` temporarily "just to see if timeouts stop."

### 19.4. Runtime Snapshots Can Expose Sensitive Metadata

Inventories reveal network aliases, internal IPs, environments, and host metadata. Handle evidence carefully:

- Redact tokens, cookies, private keys, and cloud secrets.
- Scope storage access strictly to owners and reviewers.
- Record policy/code revisions, UTC timestamps, and test scopes.
- Keep full `kubectl get secret -o yaml` or `docker inspect` dumps out of public logs.

## 20. Dynamic Testing: Positive Paths and Negative Paths

### 20.1. Probe From the Real Source Location

Testing from a **cluster node** to a Pod IP cannot substitute for testing from an **untrusted namespace Pod**. NetworkPolicies treat node-originated traffic differently from Pod traffic, and cloud SGs observe different post-NAT source IPs.

Representative test sources:

- **Synthetic client inside the allowed `ingress` namespace**.
- **Client inside a restricted untrusted namespace**.
- **External Internet/LAN lab client** crossing public ingress.
- **Managed admin** traversing ZTNA/PAM.
- **Monitoring collector** holding its real service identity.
- **Application workload** probing approved DB/DNS/egress.
- **IPv6 or UDP client** where dual-stack or HTTP/3 applies.

Ensure explicit **authorization** before running probe clients, keeping production secrets out of test harnesses.

### 20.2. Testing Specific Target Paths

In authorized labs or staging:

```bash
# Test strictly against pre-configured lab endpoints.
curl --connect-timeout 3 --max-time 8 \
  --cacert ./lab-ca.pem \
  https://api.lab.example.test/health

# Probe an owned TCP listener directly in the lab:
nc -vz -w 3 198.51.100.30 5432
```

These commands test different layers:

- `curl` over HTTPS validates **TLS hostname/CA trust** plus HTTP handling.
- `nc` tests L4 TCP connectivity **only**—proving nothing about mTLS, DB credentials, or data permissions.
- Example hostnames/IPs above are purely illustrative; execute strictly against owned endpoints.

### 20.3. Negative Tests Require Enforcement-Point Evidence

A rigorous negative test records:

```text
Test ID: NEG-DB-001
Source identity / namespace: untrusted/ns-b
Source pod/node: synthetic-client-b (authorized)
Destination: db/data TCP/5432
Expected: DENY NEW CONNECTION
Observed: TCP timeout + CNI deny telemetry
Destination health: PASS from authorized API source
Policy revision: policy-commit-abc123
Timestamp: UTC
Decision: PASS
```

If you observe only a **timeout** without confirming the target is healthy and the CNI/firewall logged a drop, classify the result **`INCONCLUSIVE`**, never `PASS`.

### 20.4. Layering Positive Tests Too

For permitted `API → DB` traffic, verify:

1. Valid DNS resolution via approved resolver.
2. Clean routing to target endpoint.
3. Successful TCP handshake.
4. Valid server TLS verification where mandated.
5. Least-privilege database user permissions.
6. Under-privileged DB user rejected despite network reachability.
7. Updated logs and metrics.
8. Application SLOs met under live policies.

**Network reachability = transport open**, never automatic proof of proper application authorization.

## 21. Evidence, Verdict Classification, and Blocking Criteria

### 21.1. Four Standard Verdicts

| Status | Meaning | Eligible to Promote? |
|---|---|---|
| **PASS** | Config and runtime match intent; positive/negative tests proven | Yes, absent other blockers |
| **WARN** | Policy-accepted low risk with owner and tracked remediation | Per policy / approval |
| **BLOCK** | Critical drift, unintended exposure, or failed deny check | **No** |
| **INCONCLUSIVE** | Missing proof, broken test environment, or ambiguous outcome | **Never treat as PASS**; hold and investigate |

An approved exception **never flips a vulnerability into an unconditional PASS**. Attach owner, justification, compensating controls, expiration date, and sign-off records.

### 21.2. Sample Release Policy Model

```yaml
# PSEUDOCODE: NOT runnable GitHub Actions / Kyverno / OPA config.
release_gate: container-network-v1
required:
  - rendered_manifest_review
  - runtime_listener_inventory
  - network_policy_enforcement_verified
  - public_port_allowlist_match
  - ipv4_ipv6_coverage_when_enabled
  - ingress_positive_tests
  - ingress_negative_tests
  - dns_egress_positive_tests
  - egress_negative_tests
  - tls_identity_validation
  - telemetry_available
  - rollback_plan_reviewed

block_on:
  - unapproved_admin_or_data_port_exposure
  - docker_daemon_socket_to_untrusted_workload
  - unauthorized_cross_tenant_network_path
  - missing_isolation_for_sensitive_workload
  - unapproved_internet_egress
  - invalid_tls_identity
  - failed_required_health_or_negative_test
  - missing_high_risk_evidence

exception_policy:
  require_owner: true
  require_approver: true
  require_compensating_controls: true
  require_expiry_utc: true
  require_audit_link: true
```

This schema illustrates **target gate design** rather than native syntax for any CI product. Map every gate item to concrete scanners, admission engines, cloud checks, probe suites, and reporting formats.

### 21.3. Sample Release Evidence Record

```json
{
  "release_id": "container-net-lab-r014",
  "candidate_digest": "sha256:EXAMPLE_ONLY",
  "environment": "staging-lab",
  "recorded_at": "2026-11-28T12:00:00Z",
  "service": "order-api",
  "runtime": "kubernetes",
  "network_policy_revision": "policy-abc123",
  "manifest_revision": "manifest-def456",
  "expected_public_ports": ["tcp/443"],
  "observed_public_ports": ["tcp/443"],
  "required_tests": 12,
  "passed_tests": 11,
  "failed_tests": 0,
  "inconclusive_tests": 1,
  "critical_findings": 0,
  "decision": "INCONCLUSIVE",
  "approved_to_promote": false,
  "owner": "platform-security",
  "evidence_locations": ["private-artifact-store/test-report-014"]
}
```

Notice: despite `failed_tests=0`, one mandatory test returned **`INCONCLUSIVE`**, preventing automatic promotion. `candidate_digest` is a placeholder only.

### 21.4. Stop Exceptions from Becoming Permanent Shortcuts

Every exception requires: resource, rationale, owner, approver, risk tier, compensating controls, expiration date, telemetry feed, and re-test plan. Never wave through an open public debug port simply because "it ran in staging for months."

## 22. Offline Python Lab: Scoring a Release Candidate

This exercise processes **fixed in-memory Python objects only**—reading zero secrets, opening zero sockets, calling zero Kubernetes/Docker/cloud APIs, and running zero deployment commands.

### 22.1. Hypothetical Gate Policy

A release candidate is blocked when:

- Any published port falls outside the approved list.
- A Docker daemon socket is mounted into an untrusted workload.
- `hostNetwork` is active without explicit approval.
- A sensitive workload lacks **verified policy enforcement**.
- Any required negative test returns `FAIL` or `INCONCLUSIVE`.
- Required TLS identity validation fails to `PASS`.

Inputs represent already-collected, verified observations; production gates must **never trust container-self-reported fields**.

### 22.2. Complete Illustrative Python Code

```python
from dataclasses import dataclass
from typing import Tuple

Port = Tuple[str, int, str]  # host_ip, host_port, protocol

@dataclass(frozen=True)
class Candidate:
    name: str
    published: Tuple[Port, ...]
    approved: Tuple[Port, ...]
    docker_socket_mounted: bool
    host_network: bool
    host_network_approved: bool
    sensitive_workload: bool
    network_policy_enforced: bool
    negative_test: str
    tls_test_required: bool
    tls_test: str

def review(candidate):
    findings = []

    approved = set(candidate.approved)
    for port in candidate.published:
        if port not in approved:
            findings.append("UNAPPROVED_PUBLISHED_PORT")

    if candidate.docker_socket_mounted:
        findings.append("DOCKER_SOCKET_EXPOSED")

    if candidate.host_network and not candidate.host_network_approved:
        findings.append("UNAPPROVED_HOST_NETWORK")

    if (candidate.sensitive_workload
            and not candidate.network_policy_enforced):
        findings.append("POLICY_ENFORCEMENT_NOT_VERIFIED")

    if candidate.negative_test != "PASS":
        findings.append("NEGATIVE_TEST_" + candidate.negative_test)

    if candidate.tls_test_required and candidate.tls_test != "PASS":
        findings.append("TLS_TEST_" + candidate.tls_test)

    if findings:
        return "BLOCK", sorted(set(findings))
    return "PASS", []

approved_edge = Candidate(
    name="edge",
    published=(("0.0.0.0", 443, "tcp"),),
    approved=(("0.0.0.0", 443, "tcp"),),
    docker_socket_mounted=False,
    host_network=False,
    host_network_approved=False,
    sensitive_workload=True,
    network_policy_enforced=True,
    negative_test="PASS",
    tls_test_required=True,
    tls_test="PASS",
)

private_database = Candidate(
    name="db",
    published=(),
    approved=(),
    docker_socket_mounted=False,
    host_network=False,
    host_network_approved=False,
    sensitive_workload=True,
    network_policy_enforced=True,
    negative_test="PASS",
    tls_test_required=False,
    tls_test="NOT_APPLICABLE",
)

bad_database = Candidate(
    name="db-public",
    published=(("0.0.0.0", 5432, "tcp"),),
    approved=(),
    docker_socket_mounted=False,
    host_network=False,
    host_network_approved=False,
    sensitive_workload=True,
    network_policy_enforced=True,
    negative_test="FAIL",
    tls_test_required=False,
    tls_test="NOT_APPLICABLE",
)

bad_control_plane = Candidate(
    name="debug-api",
    published=(),
    approved=(),
    docker_socket_mounted=True,
    host_network=True,
    host_network_approved=False,
    sensitive_workload=True,
    network_policy_enforced=False,
    negative_test="PASS",
    tls_test_required=False,
    tls_test="NOT_APPLICABLE",
)

missing_evidence = Candidate(
    name="api-unverified",
    published=(),
    approved=(),
    docker_socket_mounted=False,
    host_network=False,
    host_network_approved=False,
    sensitive_workload=True,
    network_policy_enforced=True,
    negative_test="INCONCLUSIVE",
    tls_test_required=True,
    tls_test="PASS",
)

cases = [
    (approved_edge, "PASS"),
    (private_database, "PASS"),
    (bad_database, "BLOCK"),
    (bad_control_plane, "BLOCK"),
    (missing_evidence, "BLOCK"),
]

for candidate, expected_decision in cases:
    decision, findings = review(candidate)
    assert decision == expected_decision, (
        candidate.name, decision, expected_decision
    )
    print(candidate.name, decision, ",".join(findings) or "NONE")
```

### 22.3. Expected Output

```text
edge PASS NONE
db PASS NONE
db-public BLOCK NEGATIVE_TEST_FAIL,UNAPPROVED_PUBLISHED_PORT
debug-api BLOCK DOCKER_SOCKET_EXPOSED,POLICY_ENFORCEMENT_NOT_VERIFIED,UNAPPROVED_HOST_NETWORK
api-unverified BLOCK NEGATIVE_TEST_INCONCLUSIVE
```

**This evaluates synthetic data only**, not live cluster security. It deliberately **simplifies** reality: an alternative proven isolation control might substitute for native NetworkPolicy, whereas the lab function requires `network_policy_enforced`.

### 22.4. Extension Exercises

1. Scope `approved` ports **per environment** rather than reusing production allowlists in staging.
2. Differentiate `127.0.0.1`, `::1`, `0.0.0.0`, and `::`, checking IPv6 remote reachability.
3. Support UDP rules such as QUIC/443 and DNS/53.
4. Require signed/approved image digests and manifest digests.
5. Flag egress wildcards and validate DNS allowlists.
6. Track whether policy selectors matched live Pods (>0).
7. Model source zones verifying `edge → db` deny alongside `api → db` allow.
8. Simulate **YAML existing while CNI ignores NetworkPolicy**.
9. Implement `WARN` decisions gated by owner, expiration, and approver metadata.
10. Add Kubernetes `hostPort` and `type: LoadBalancer` checks.
11. Model a canary where policy drifts 5 minutes in, halting promotion.
12. Distinguish target service health and TLS failures from network firewall blocks.

## 23. Post-Release Rollout and Regression Control

### 23.1. What Purpose Does Canary Serve?

Static checks and staging tests never capture 100% of real traffic shapes. Canary validates under bounded live traffic:

- Real DNS/resolvers, caches, and connection pools work properly.
- Backend health, p95/p99 latency, and error rates stay inside SLOs.
- Rare background paths (batch jobs, webhooks, retries, gRPC streams) stay intact.
- Mesh mTLS introduces no handshake spikes.
- DNS, certificate rotation, and token refreshes stay reachable.
- Telemetry (metrics/logs) flows without egress drops.
- Dual-stack IPv6, HTTP/3, and LB health checks function properly.
- Unapproved ingress/egress attempts do not spike post-deploy.

### 23.2. Promotion Sequence

1. Record hashes of audited manifests, image digests, and policy revisions.
2. Canary a small replica slice/region with ready rollback.
3. Run scoped positive and negative verification checks.
4. Reconcile **flow matrix** against live logs, routes, and app authorization.
5. Compare metrics against pre-rollout baselines and SLO alert thresholds.
6. Check CNI enforcement, SG bindings, mesh status, and node health across new nodes.
7. Scale traffic/replicas only after all mandatory checks pass.
8. Archive evidence records and revoke any temporary test exceptions.

### 23.3. Keep Monitoring After Promotion

A release gate is a **point-in-time checkpoint**, yet cluster networking shifts continuously:

- Autoscaling adds new Pods and nodes.
- CNI/controller upgrades alter datapaths.
- Manual hotfixes alter cloud SGs, Ingresses, or Services.
- Subsequent app releases bind unexpected listeners.
- DR failovers switch regions with mismatched rules.
- DNS records or LB health-checker IPs rotate.
- Sidecar certs expire or mesh policies drift out of sync.

Schedule **periodic policy audits, synthetic reachability probes, and drift detection** strictly within authorized privileges and safe load bounds.

## 24. Troubleshooting Failed Release Gates

### 24.1. Symptom-Based Triage

| Symptom | Check First | Avoid Doing |
|---|---|---|
| Policy YAML valid yet traffic passes | CNI support, selector matches, additive allow rules, `hostNetwork` | Marking PASS from YAML alone |
| Valid traffic times out | Routes, ingress/egress policies, Service endpoints, cloud SGs, host firewalls | Opening allow-all to bypass debugging |
| DNS breaks post egress deny | Resolver IP/Service, UDP/TCP 53, NodeLocal DNS, labels, selectors | Opening UDP/53 to the whole Internet permanently |
| IPv4 passes, IPv6 fails | IPv6 policies, listeners, AAAA/routes, ICMPv6 | Disabling IPv6 without architectural review |
| HTTP 404 after network change | Ingress Host/path/default route, backend routing | Editing security groups before checking HTTP routing |
| TLS mismatch | SNI/SANs, CA/truststore, cert rotation state | Using `curl -k` to pass gates |
| HTTP 401 / 403 | AuthN/AuthZ, gateway/mesh identity policies | Opening extra network ports |
| HTTP 502 / 503 | Backend health, `targetPort`, Service selectors, upstream TLS | Exposing NodePorts blindly |
| NetworkPolicy drops LB health checks | LB source / node NAT paths, CNI rules, probe config | Removing default deny across the cluster |
| Port missing from manifest | Overrides, stale containers, `hostPort`, direct routes, manual edits | Editing source YAML while ignoring live runtime |
| Egress logs missing | Collector/agent blocked, sampling, disabled logging | Assuming zero logs equals zero traffic |
| Long-lived streams outlive new deny | `conntrack`/LB/mTLS session state | Concluding the policy failed completely |
| One region left exposed | Policy drift, alternate LBs, IPv6, SG attachments | Testing only the primary region |
| CrashLoopBackOff post-hardening | Blocked DNS, secrets, or API startup dependencies | Ripping out all network isolation |

### 24.2. Structured Triage Sequence

1. Pinpoint **candidate revision, namespace/network, Pod/node/container**, and UTC time.
2. Separate **DNS, routing, network filtering, TLS, and HTTP/app authorization**.
3. Inspect live process listeners and Service endpoints.
4. Audit NetworkPolicy selectors, `policyTypes`, and overlapping policies.
5. Check cloud SGs/NACLs/NSGs, LBs, NATs, and host firewalls.
6. Correlate flow logs, CNI verdicts, proxies, and app logs.
7. Run a positive probe from an authorized source to verify target health.
8. Run an evidenced negative probe from an unauthorized source.
9. Fix the narrowest root cause, re-test, and check for regressions.
10. Block promotion whenever root causes on critical boundaries stay unexplained.

## 25. Runbook When Pre-Release Exposure Is Discovered

### Phase A — Freeze Promotion and Verify

1. **Halt candidate promotion** immediately (do not roll back Production unnecessarily if exposure stays isolated to staging).
2. Log release ID, service owner, container/Pod ID, environment, exposed endpoint, and policy revision.
3. Determine whether exposure is **declared config, live runtime reachability, or already accessed unauthorized traffic**.
4. Gather manifests, Docker/Kubernetes/cloud inventories, and audit logs under authorized access.
5. Check source zones, IPv4/IPv6, UDP/TCP, routes/LBs/NAT, NodePort, `port-forward`, and `hostNetwork`.
6. Check target health so timeouts aren't misread as working blocks.

### Phase B — Fix the Right Layer

7. Remove unneeded Docker host port mappings via reviewed deploy configs—never merely delete `EXPOSE`.
8. Fix misconfigured Ingress/Service/LoadBalancer specs and cloud SG rules.
9. Fix non-enforcing CNI platforms rather than stacking un-enforced YAML.
10. Lock down exposed management APIs/sockets using network isolation and strong AuthN/AuthZ.
11. If compromise or secret leaks occurred, trigger incident response and revoke affected credentials.
12. If over-tight egress broke dependencies, add exact inventoried flows instead of opening all Internet access.
13. Re-test **allow and deny paths**, resolving every `INCONCLUSIVE`.

### Phase C — Release Decision

14. Run full regression checks across dependencies (DNS, DB, telemetry, TLS, health).
15. Re-audit network attachments and control-plane privileges.
16. Record test evidence, reviewers, time-bound exceptions (if any), and action owners.
17. Resume promotion strictly after authorized gate **PASS**.
18. Monitor canary health, config drift, and rollback signals through the approved window.
19. Postmortem template/admission/test gaps and patch CI guardrails so it cannot recur.

**Never erase logs or loosen firewalls rashly just to turn dashboards green.** Gates exist to **catch and remove real drift**, not silence alerts.

## 26. End-to-End Acceptance Matrix

| ID | Target / Source | Condition or Probe | Expected |
|---|---|---|---|
| T01 | Compose candidate | Rendered config matches source of truth | PASS |
| T02 | Docker published ports | Match exact approved host IP/port/protocol | PASS |
| T03 | Database | Zero public `ports`, `hostPort`, `NodePort`, or direct routes | PASS |
| T04 | Docker `-P` | Absent in releases outside approved exceptions | PASS |
| T05 | Docker socket | Never mounted into untrusted apps | PASS |
| T06 | Host networking | Zero unapproved `hostNetwork` | PASS |
| T07 | User-defined bridges | API joins strictly required networks | PASS |
| T08 | Cross-project bridges | Isolated across distinct trust zones | DENY |
| T09 | Internal services | Zero unintended host public publishing | PASS |
| T10 | Public ingress | Internet→`edge` TCP/443 | ALLOW + valid TLS |
| T11 | Internet→DB | New TCP/5432 connections | DENY |
| T12 | Internet→admin | Direct management API access | DENY |
| T13 | `edge`→`api` | TCP/8080 from exact identity/namespace | ALLOW |
| T14 | Untrusted ns→`api` | TCP/8080 | DENY with CNI evidence |
| T15 | `edge`→`db` | Direct TCP/5432 | DENY |
| T16 | `api`→`db` | TCP/5432 | ALLOW + separate DB auth |
| T17 | `db`→`api` new | Unsolicited reverse connection | DENY |
| T18 | App→DNS | Approved resolver UDP/53 | ALLOW |
| T19 | App→DNS TCP | TCP/53 where required | ALLOW |
| T20 | App→rogue DNS | Unapproved resolver | DENY |
| T21 | App→secrets service | TCP/443 to exact target and identity | ALLOW |
| T22 | App→unlisted Internet | Out-of-baseline egress | DENY |
| T23 | Monitoring→metrics | Scoped read-only scrape | ALLOW |
| T24 | Guest→metrics | Unintended access | DENY |
| T25 | Admin via ZTNA | Verified MFA/PAM/role | Scoped ALLOW |
| T26 | Direct admin access | Bypassing policy enforcement point | DENY |
| T27 | K8s NetworkPolicy | Selectors match real API Pods | PASS |
| T28 | CNI dataplane | Enforces Pod-to-Pod denials | PASS |
| T29 | Additive NetworkPolicies | No secondary policy reopens forbidden callers | PASS |
| T30 | Kubernetes NodePort | Zero unintended external NodePort paths | PASS |
| T31 | `hostPort` / `hostNetwork` | Cannot bypass edge gateways | PASS |
| T32 | Service VIP vs. Pod IP | Both tested per topology | PASS |
| T33 | Pod identity | Valid mTLS source identity verified | PASS |
| T34 | Unauthorized service caller | Calls to sensitive API resources | DENY |
| T35 | TLS certificates | SAN, CA, validity, and chain pass | PASS |
| T36 | Backend TLS | Validates upstream hostnames without trust-all | PASS |
| T37 | Public IPv4 | Strictly approved ingress | PASS |
| T38 | Public IPv6 | Parity rules; zero unexpected `::/0` | PASS |
| T39 | QUIC / HTTP/3 | UDP/443 matches ingress policy if enabled | PASS |
| T40 | Cloud firewalls | Effective SG/NSG/firewall rules align | PASS |
| T41 | Docker host firewall | Rules cover NAT/`FORWARD`/live backend | PASS |
| T42 | Egress & NAT | Correct routes/egress IPs; zero bypass | PASS |
| T43 | Health checks | LB/kubelet paths cleanly permitted | PASS |
| T44 | Long-lived streams | Sustained connections unaffected unexpectedly | PASS |
| T45 | HA / DR nodes | Security parity holds during failover | PASS |
| T46 | Secrets / CI logs | Zero tokens/private keys leaked in reports | PASS |
| T47 | Audit trail | Caller, ticket, policy/image revision, UTC recorded | PASS |
| T48 | Negative test proof | Healthy listener + verified PEP drop | PASS |
| T49 | Canary | Stable SLOs, error rates, latency, telemetry | PASS |
| T50 | Rollback | Verified safe rollback plan | PASS |

**This matrix is a template; skip inapplicable items transparently.** For example, an IPv4-only service need not invent an IPv6 server to test—just mark IPv6 **N/A** while verifying no accidental IPv6 listener or route exists.

## 27. Anti-Patterns in Network Verification

| Anti-Pattern | Flaw | Correction |
|---|---|---|
| Running unit tests only | Ignores live network enforcement | Add flow matrix + runtime/negative tests |
| Grepping `ports:` in one YAML | Misses overrides, NodePorts, `hostNetwork`, proxies | Inspect rendered manifests + runtime |
| Relying on Docker `EXPOSE` | Metadata neither publishes nor blocks traffic | Check host mappings and live sockets |
| Relying on Kubernetes `containerPort` | Does not reflect actual bound processes | Capture live listener inventory |
| Assuming one `default-deny` NetworkPolicy suffices | Additive policies and CNI/selector gaps undo it | Audit effective union + run deny tests |
| Opening DNS egress to all IPs | Bypasses resolver governance | Scope DNS narrowly + verify app health |
| Opening `0.0.0.0/0` for timeouts | Creates exposure and exfiltration paths | Troubleshoot layer by layer |
| Skipping NodePort / `hostPort` tests | Leaves WAF/Ingress bypass routes open | Inventory and probe negatively |
| Testing TCP/IPv4 only | Misses UDP/HTTP3 and IPv6 | Build protocol/IP-family test matrix |
| Passing TLS via `curl -k` | Skips server authentication | Validate CA chains and hostnames |
| Using shared namespaces as authZ | Namespaces never isolate traffic | Enforce CNI policy + app authorization |
| Scraping metrics with admin tokens | Over-privileges monitoring collectors | Issue scoped read-only endpoints/tokens |
| Trusting client `X-Forwarded-For` blindly | Enables IP spoofing | Require trusted proxy chains + strong authZ |
| Timeout = DENY PASS | Endpoint may simply be crashed | Verify listener health + PEP drop logs |
| Flow log ACCEPT = API auth PASS | L3/L4 differs from L7 authorization | Test user/service role denials too |
| Forgetting DNS under egress deny | Pods stall on lookup/startup | Allow approved DNS explicitly |
| Testing primary staging only | Prod/DR/HA topologies differ | Run canary + DR parity tests |
| Omitting image digest / policy revisions | Unclear whether tested artifact matches deploy | Link immutable digests and commits |
| Permanent non-expiring exceptions | Temporary debug holes linger forever | Enforce owner, expiry, and compensating controls |
| Treating rollback as `git revert` only | Leaves stale runtime, `conntrack`, or secrets behind | Test end-to-end operational rollback |
| Skipping CNI/firewall telemetry | Cannot prove isolation under load/audit | Verify telemetry capture and retention |
| Probing from nodes instead of restricted Pods | Tests wrong source context | Probe from real source identity/namespace |
| Disabling CNIs/firewalls to unblock apps | Strips security boundaries | Add narrow scoped allow rules instead |
| Rubber-stamping WARNs regardless of risk | Unapproved risk bypass | Enforce risk-tiered release authority |

## 28. Review Questions and Answers

**Q1 — Docker `EXPOSE`.** An image sets `EXPOSE 8080` with no `-p`. Is TCP/8080 guaranteed public on the host?

**Answer:** No. `EXPOSE` is metadata only. Still audit network attachments, since bridge peers or direct routes can reach listening sockets.

**Q2 — Port publishing.** Compose declares `ports: ["8080:80"]` and the developer only tested `localhost:8080`. What remains unchecked?

**Answer:** Default host interface binding (`0.0.0.0` vs. `127.0.0.1`), LAN/public NICs, cloud/host firewalls, IPv6/other mappings, external reachability, and app auth.

**Q3 — Database.** A DB has no `LoadBalancer` Service, yet another Helm chart adds a `NodePort`. Should the gate PASS?

**Answer:** No. Inspect the `NodePort`, routes/firewalls, and public/private exposure; BLOCK if it violates policy.

**Q4 — NetworkPolicy.** Default-deny YAML exists and `kubectl get networkpolicy` lists it. Does that prove isolation?

**Answer:** No. Verify Pod selectors, overlapping additive policies, active CNI enforcement, and negative reachability probes.

**Q5 — Namespace selectors.** Does splitting `podSelector` and `namespaceSelector` into two `from` list items behave identically to putting both in one item?

**Answer:** No. Two separate items act as **OR**, whereas combining both in one item intersects conditions (**AND**)—splitting widens callers unintentionally.

**Q6 — DNS.** After turning on default-deny egress, the API cannot resolve Service names. Open Internet TCP/443 or do what?

**Answer:** Check approved resolvers, UDP/TCP 53, CNI handling of Service/NodeLocal DNS, selectors, and flow logs—never open broad Internet egress.

**Q7 — Same bridge.** A container publishes zero ports yet listens on TCP/9000. Can a peer on the same bridge connect?

**Answer:** Yes, unless another firewall/policy blocks it. Neither Dockerfile `EXPOSE` nor Compose `expose` blocks ports.

**Q8 — Trust boundaries.** An API attaches both `front` and `data` bridges. Why does an app breach still endanger the DB?

**Answer:** The API already holds valid L3/L4 access into `data`. Rely on DB auth, narrow roles, runtime hardening, and monitoring—bridge separation never replaces authorization.

**Q9 — mTLS.** The API already uses mTLS. Is NetworkPolicy still needed?

**Answer:** Generally yes, per threat model, to shrink network reachability and lateral movement: mTLS authenticates peers while NetworkPolicy cuts connectivity paths.

**Q10 — TCP check.** `nc -vz` succeeds to the DB. Does that prove the service account can query tables?

**Answer:** No. It verifies L4 TCP reachability only; test DB authentication and schema/table grants separately.

**Q11 — TLS.** `curl --insecure` returns HTTP 200. Does TLS validation PASS?

**Answer:** No. Test valid CA chains and hostname matching against proper truststores.

**Q12 — Host network.** A Pod sets `hostNetwork: true` with no `hostPort`. Is host networking guaranteed unaffected?

**Answer:** No. The container shares the host's network namespace—audit socket bindings, node firewalls, and approved exceptions.

**Q13 — Inconclusive.** A negative probe timed out, yet the destination service was simultaneously crashed. What verdict applies?

**Answer:** `INCONCLUSIVE`. There is no proof a policy blocked the flow; fix target health and re-test both permitted and denied paths.

**Q14 — Egress.** NetworkPolicy permits only DB and DNS, yet the app also calls a secrets endpoint. What breaks?

**Answer:** Startup, token refresh, or secret/config loading fails. Map all dependencies and add narrow scoped egress allows.

**Q15 — IPv6.** IPv4 blocks `Internet → DB`, yet nodes/Pods gained an IPv6 route. Is IPv4 testing enough?

**Answer:** No. Audit IPv6 firewalls, listeners, routes, and run IPv6 probes.

**Q16 — HTTP/3.** The edge serves QUIC/UDP 443 and TCP/443 passed tests. Complete?

**Answer:** No. UDP/443 traverses separate listeners, paths, and firewall policies that require dedicated testing.

**Q17 — NodePort vs. WAF.** Clients bypass the WAF by hitting the Service `NodePort`. How do you fix it?

**Answer:** Restrict node/`NodePort` reachability via cloud SGs/firewalls and fix Service definitions so only approved ingress reaches backends rather than relying solely on the WAF.

**Q18 — Egress firewall logs.** Zero denied events appear in the SIEM. Does that prove zero unauthorized outbound attempts occurred?

**Answer:** No. Logging may be off, sampled, blocked at egress, or bypassed via alternate routes—verify telemetry coverage first.

**Q19 — Additive Kubernetes policies.** One policy applies default-deny to API Pods while a second policy permits all egress. Result?

**Answer:** All egress stays allowed under additive union semantics. Audit the complete set of matching policies, never one YAML in isolation.

**Q20 — Docker socket.** A web container mounts `/var/run/docker.sock` just to list containers. Safe to release?

**Answer:** Not without dedicated controls—daemon access carries severe host risk. Replace with least-privilege telemetry or a strictly scoped read-only broker instead of raw sockets in public apps.

**Q21 — Cloud SGs.** Cloud SGs filter inbound properly, yet an L7 proxy opens new connections to the backend. Which source should backend rules check?

**Answer:** The proxy/LB's real backend IP/identity rather than end-user IPs alone, inspecting both proxy hops and forwarded headers carefully.

**Q22 — Runtime drift.** Git declares no public ports, yet `docker port` reveals a new mapping. Gate verdict?

**Answer:** BLOCK or investigate immediately per severity—observed state contradicts declared config. Hold promotion until root cause is fixed and re-tested.

**Q23 — Release artifact binding.** Why record exact image digests and manifest revisions in gate reports?

**Answer:** Proves the deployed artifact matches the tested artifact, supporting audits and rollbacks without "test A, deploy B" drift.

**Q24 — Egress SSRF.** Blocking RFC1918 still lets an app's URL fetcher reach link-local cloud metadata. Secure yet?

**Answer:** No. Guard link-local, IPv6, DNS rebinding, redirects, and cloud-specific metadata paths via destination allowlists and layered controls.

**Q25 — Canary.** Static checks and staging passed, yet canary spikes p95 latency and DNS errors. Promote anyway?

**Answer:** No. Pause promotion, triage egress/DNS/routing/telemetry issues, and run scoped rollback if warranted.

**Q26 — Temporary exception.** A namespace needs wide egress for two days during migration. Acceptable?

**Answer:** Only under formal exception policy with owner, approver, tight scope, expiry, audit trail, compensating controls, and follow-up test—never mark an unconditional PASS.

**Q27 — Cross-tenant.** A negative test from another Pod inside the same namespace reaches Tenant B's backend. Why is that critical?

**Answer:** Namespaces do not isolate networks. Where tenant isolation is mandated, fix CNI policies/topology and application authorization immediately.

**Q28 — Post-release drift.** Why monitor network drift after a gate passes?

**Answer:** Autoscaling, SG/LB hotfixes, CNI upgrades, app updates, DR failovers, and manual actions continuously shift live networking beyond release-day state.

## 29. Pre-Release Gate Checklist

- [ ] Recorded release ID, immutable image digest, manifest/policy revisions, and owners.
- [ ] Mapped topology tiers and full allow/deny matrix by source, destination, protocol, and port.
- [ ] Documented business justification and approval for every public listener and domain.
- [ ] Inventoried Docker `ports`/`-P`, host IP bindings, IPv4/IPv6, and UDP mappings.
- [ ] Confirmed Dockerfile `EXPOSE` and Compose `expose` are not mistaken for publishing or firewalls.
- [ ] Confirmed zero unapproved public DB, cache, metrics, debug, or admin ports.
- [ ] Reviewed any `host`, `macvlan`, `ipvlan`, or `overlay` network drivers carefully.
- [ ] Verified zero raw Docker daemon socket mounts into untrusted workloads.
- [ ] Verified zero unapproved `privileged` flags or excessive network capabilities.
- [ ] Segregated bridges/networks by trust zone and audited multi-homed containers.
- [ ] Audited Kubernetes `Service` types, `NodePort`, `LoadBalancer`, `hostPort`, and `externalIPs`.
- [ ] Verified Ingress/Gateway TLS, Host/SNI/`:authority` routing, and default catch-all denial.
- [ ] Verified NetworkPolicy namespace/Pod selectors match live runtime labels (>0 targets).
- [ ] Confirmed CNI actively enforces NetworkPolicies along target datapaths.
- [ ] Audited overlapping additive NetworkPolicies for unintended allow unions.
- [ ] Evaluated host/node traffic, `hostNetwork`, sidecars, and CNI edge cases.
- [ ] Scoped DNS egress accurately (UDP/TCP 53, NodeLocal DNS, approved resolvers).
- [ ] Scoped Internet, cloud API, secret, registry, and telemetry egress to baseline.
- [ ] Verified SSRF, metadata, loopback, and private-endpoint protections.
- [ ] Enforced and negatively tested both IPv4 and IPv6 where dual-stack applies.
- [ ] Tested TCP, UDP, and HTTP/3 rules matching supported protocols.
- [ ] Evaluated host/cloud firewalls together with Docker/CNI NAT and routing.
- [ ] Verified mTLS/TLS chains, hostnames/SANs, EKUs, peer identities, and cert expirations.
- [ ] Verified application AuthN/AuthZ rejects unauthorized roles even when networking passes.
- [ ] Scanned **final rendered manifests/configs**, not single unrendered templates.
- [ ] Stored revision- and timestamp-bound evidence for both declared config and live runtime.
- [ ] Verified all positive tests pass from authorized source identities.
- [ ] Verified all negative tests from forbidden sources carry PEP/flow drop proof (not just timeouts).
- [ ] Confirmed health probes, monitoring, DNS, token refresh, connection pools, and SLOs stay green.
- [ ] Verified canary rollout stages and operational rollback readiness.
- [ ] Resolved all critical findings and every `INCONCLUSIVE` check on sensitive boundaries.
- [ ] Attached owner, approver, expiration, and compensating controls to all exceptions.
- [ ] Scrubbed secrets, private keys, and tokens from all test reports and snapshots.
- [ ] Enabled post-release drift alerts and exposure runbooks.
- [ ] Confirmed approver sign-off matches the exact promoted candidate digest and gate verdict.

## 30. References

- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): default vs. user-defined bridges, isolation behavior, and gateway modes.
- [Docker Docs — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): `-p`, host bindings, direct routing, and platform/version nuances.
- [Docker Docs — Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): netfilter, `iptables`/`nftables`, and Docker networking.
- [Docker Docs — Compose file reference](https://docs.docker.com/reference/compose-file/): `ports`, `expose`, `networks`, `network_mode`, and Compose schemas.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): daemon/API, host, and runtime security.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): additive allow semantics, Pod/namespace selectors, `policyTypes`, and caveats.
- [Kubernetes — Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/): Services, Ingress, Gateway, and cluster networking.
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/): `ClusterIP`, `NodePort`, `LoadBalancer`, and Service endpoints.
- [Kubernetes — Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/): virtual hosting and HTTP routing.
- [Kubernetes — Gateway API](https://gateway-api.sigs.k8s.io/): traffic routing, Routes, Gateways, and policy specs.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): API permissions, `port-forward`, controllers, and network resources.
- [Open Policy Agent — Documentation](https://www.openpolicyagent.org/docs): policy-as-code, admission, and CI checks.
- [Kyverno — Documentation](https://kyverno.io/docs/): Kubernetes admission and policy validation.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): securing container runtimes, orchestration, and networking.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): removing implicit trust by network location.
- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): network boundaries and firewall governance.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): transport security and certificate authentication.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP authority, request, and response semantics.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP/3 over QUIC and UDP transport.
- [RFC 4890 — Recommendations for Filtering ICMPv6](https://www.rfc-editor.org/rfc/rfc4890): filtering ICMPv6 safely without breaking path discovery.
- **Official documentation for your deployed cloud provider, CNI, service mesh, Docker Engine, Kubernetes, Helm, and policy-as-code engines:** always verify exact capabilities, syntax, and defaults per installed version prior to Production rollout.

**Key takeaway:** **pre-release container network verification confirms that both intended and live network paths align before changing release state.** Strong gates unite **a flow matrix, Docker/Compose/Kubernetes/cloud reviews, proven CNI/firewall enforcement, evidenced allow and deny probes, DNS/egress controls, TLS/mTLS/app authorization, runtime telemetry, canary/rollback, and owner-backed audits**. Whenever a critical boundary lacks evidence or exposes an unauthorized public/cross-tenant path, the verdict must be **`BLOCK` or `INCONCLUSIVE`**—never `PASS` solely because builds succeeded.
