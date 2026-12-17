# Reducing Open Protocols and Ports

## Learning Objectives

After this lesson, you can:

1. Explain why a protocol or port that is listening, routed, or permitted from another network zone can expand the **attack surface**.
2. Distinguish between a **listener**, a firewall-permitted port, a reachable endpoint, and the actual exposed application functionality.
3. Identify trust boundaries; inventory protocols, ports, connection directions, and actors requiring access before deployment.
4. Design the principle of **opening only necessary connections**, applying default deny, restricting both ingress and egress, and isolating management networks.
5. Verify actual configuration across applications, operating systems, containers, cloud, and Kubernetes; detect drift between design and deployment.
6. Evaluate port open/close decisions through allow and deny tests, balancing security with availability and operational needs.

## 1. More Paths Into the System Mean More Points to Defend

In **secure design**, reducing the attack surface means eliminating or narrowing the ways an actor can interact with system assets. At the network layer, those ways typically appear as **protocols**, **ports**, **listening addresses**, **routing paths**, and **connection allow rules**.

An API might only need to receive HTTPS from the Internet on TCP port 443. However, if deployment also exposes debug ports, metrics dashboards, admin endpoints, databases, or internal services, attackers gain more places to probe, exploit bugs, test credentials, or overload.

The goal is not to "close every port." The goal is that **every access path has an explicit business justification, source, destination, protocol, port, authentication method, authorization control, and owner**. Unnecessary paths must be removed; mandatory ones must be appropriately restricted.

> **Principle:** Design each component so it can only be called by the principals, network zones, and protocols necessary for its mission; even once a connection is established, the application must still verify identity and permissions at the resource boundary.

### 1.1. Commonly Confused Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Listener** | Process waiting for connections on an address/protocol/port | API listening on TCP 8080 across `0.0.0.0` |
| **Permitted port** | Firewall, security group, or policy allowing traffic to pass | Security group allowing Internet to TCP 8080 |
| **Reachable endpoint** | Caller actually has a network path to the service after routing, NAT, policies, and runtime state | Internet user calls API via public load balancer |
| **Exposed service** | Application functionality usable through the endpoint | `/health`, `/admin`, or docs API routed together over 443 |
| **Attack surface** | Set of interaction points that can be abused, at the network and other layers | Ports, endpoints, webhooks, parsers, libraries, admin permissions |

A listener on `127.0.0.1:9090` normally accepts connections only within the same network namespace; that differs from listening on `0.0.0.0:9090` across all local IPv4 addresses. However, containers, sidecars, reverse proxies, tunnels, or port-forwarding can alter who actually reaches the service. **Never infer exposure scope solely from the bind address.**

An "open" port does not automatically imply a vulnerability, and "no open TCP ports" does not prove absolute security. Services using UDP, HTTP behind a reverse proxy, or other protocols can still be reachable. Evaluate **actual paths and behavior**, not just port counts.

### 1.2. Protocol and Port Are Not the Same Thing

TCP 443 typically serves HTTPS, whereas HTTP/3 uses QUIC over UDP 443. These two flows must be evaluated separately if policies distinguish protocols. TCP 53 and UDP 53 can both be used for DNS depending on the scenario. A single TCP 443 port can also serve multiple endpoints and applications based on hostname or path.

Therefore, when writing a network surface inventory, record at minimum **destination address, transport protocol (TCP/UDP...), port, permitted sources, application function, and protection mechanisms**. Writing "port 443 is safe" is insufficient.

## 2. Start From Assets, Data Flows, and Trust Boundaries

Suppose a document management platform consists of user browsers, an HTTPS gateway, a Document API, a database, a metrics monitoring system, and an administrative channel.

```mermaid
flowchart LR
    INTERNET["Internet<br/>users"]
    EDGE["Public gateway<br/>TCP 443"]
    API["Document API<br/>internal TCP 8080"]
    DB[("Database<br/>internal TCP 5432")]
    MON["Monitoring collector"]
    ADM["Administrator<br/>via admin channel"]
    MGMT["Management boundary"]

    INTERNET -->|"HTTPS 443"| EDGE
    EDGE -->|"Restricted TCP 8080"| API
    API -->|"Restricted TCP 5432"| DB
    MON -->|"Metrics, permitted sources only"| API
    ADM --> MGMT
    MGMT -->|"Authenticated admin"| API
```

The lines in the diagram are **policy-permitted flows**, not an implication that the internal network is unconditionally trusted. Each crossing from Internet to gateway, gateway to API, API to database, or management domain to workload is a **trust boundary** that must be verified.

For each flow, answer:

1. **Who is calling?** Internet user, gateway, workload, collector, background job, or operator?
2. **Why are they calling?** Serving public API, querying data, scraping metrics, recovery, or administration?
3. **From where to where?** Internet, namespace, subnet, VPC, cloud account scope, and both IPv4/IPv6.
4. **Which protocol?** TCP, UDP, TLS, SSH, database protocol, HTTP/2, HTTP/3...?
5. **What resource is exposed?** Endpoint, admin command, secret, metadata, tenant data, or dangerous capability?
6. **What if source or destination is compromised?** Which other zones can an attacker reach?
7. **How is it proven?** Final post-deploy config, valid connection tests, and attempts on paths that should be denied.

### 2.1. Desired Connection Matrix

| Source | Destination | Protocol/Port | Scope | Decision |
| --- | --- | --- | --- | --- |
| Internet | Public gateway | TCP 443 / HTTPS | Public | Allow; apply TLS, functional auth/rate limits |
| Internet | Document API directly | TCP 8080 | Public | **Deny**; route via managed gateway |
| Gateway | Document API | TCP 8080 | Gateway network/identity | Allow only required flow |
| Document API | Database | TCP 5432 | Designated app identity/zone | Allow with DB auth and least privilege |
| Internet | Database | TCP 5432 | Public | **Deny** |
| Monitoring collector | Metrics endpoint | Defined endpoint port/path | Monitoring zone | Allow permitted sources only with access control |
| Internet | Metrics endpoint | Any | Public | **Deny** |
| Operator | Management channel | Per management design | Authenticated admin source | Allow conditionally |
| Workload | External services | Approved ports/destinations | Egress | Allow by need; restrict by default |

The ports in this table are **design examples**, not recommendations to open them for every system. Some products do not need direct database access, metrics listeners, or SSH; remove corresponding flows in those cases.

## 3. Find Every Protocol and Port Before Closing Any

A common pitfall is inventorying only ports listed in deployment docs while missing points opened by runtimes or operational tools. Inventory both **inbound paths (ingress)** and **outbound paths (egress)**.

### 3.1. Exposure Categories to Search For

| Category | Examples | Risk If Missed |
| --- | --- | --- |
| **Business APIs** | HTTP, gRPC, WebSocket, webhooks | Unauthenticated endpoints or leftover legacy call paths |
| **Admin interfaces** | SSH, remote management, admin web UI | Privilege escalation, sensitive actions outside management flow |
| **Debug tools** | Remote debugger, profiler, dev console | Data exposure, state tampering, or code execution |
| **Monitoring** | Metrics, tracing receivers, health endpoints | Internal metadata leakage or accepting forged telemetry |
| **Databases/caches/queues** | PostgreSQL, Redis, message brokers | Direct data access or task manipulation |
| **Control plane** | Kubernetes API, service discovery, secret manager | Expanding privileges to other infrastructure |
| **Auxiliary protocols** | DNS, time sync, replication, agent updates | Broad connection paths or operational dependencies |
| **Dynamic ports** | RPC, services opening extra control/data ports | Opening overly wide port ranges from misunderstanding the protocol |
| **Bypass paths** | Port-forwards, tunnels, proxies, IPv6, secondary load balancers | Bypassing firewalls or approved ingress designs |

Attackability does not stem solely from having a listener. For example, a webhook routed over port 443 is still a new endpoint needing source verification and data limits. An app fetching arbitrary client-supplied URLs also expands the **egress** surface, potentially reaching internal addresses outsiders cannot hit directly.

### 3.2. Inventory From Three Perspectives

**From desired config:** Final rendered manifests, container ports, services, ingresses, security groups, firewalls, network policies, reverse proxies, IAM, and routing rules.

**From runtime:** Actual listeners and sockets on hosts/containers; IPv4/IPv6 bind addresses; ports exposed via Services, Load Balancers, NAT, or tunnels; active connection permissions.

**From an independent vantage point:** Test connections from representative network zones, e.g., Internet, gateway, other pods/namespaces, monitoring zone, management zone, and other tenants. Observations from inside the host alone cannot prove whether a port is Internet-exposed.

A few commands **for inspecting authorized, managed systems only**:

```bash
# Linux: list listening TCP sockets and UDP sockets
ss -lntup

# TCP listeners only; do not assume every listener is externally reachable
ss -lnt

# Example checking Kubernetes resources in a managed namespace
kubectl -n documents get services
kubectl -n documents get networkpolicies
```

```powershell
# Windows: TCP listeners and UDP endpoints on a managed machine
Get-NetTCPConnection -State Listen
Get-NetUDPEndpoint
```

These commands read local state; appropriate privileges are needed to view full processes or configs. **Not every UDP port shows a `LISTEN` state like TCP**; a UDP endpoint does not guarantee the service can receive traffic from a specific source. When testing over the network, test only authorized assets and scopes.

### 3.3. Commonly Overlooked Details

- **IPv6:** Allowing or blocking IPv4 does not mean IPv6 carries the same policy.
- **Bind addresses:** `127.0.0.1`, `0.0.0.0`, `::1`, and `::` have distinct scopes; dual-stack behavior varies by OS and config.
- **Ephemeral return ports:** Outbound connections typically use dynamic source ports. Stateful policies permit return packets for allowed sessions; stateless filters require return-direction rules. Never open the entire inbound port range just because you see dynamic source ports.
- **Proxies and ingress:** An application may listen only on an internal port yet be routed to the Internet by a proxy on another port.
- **Additional protocols:** HTTPS on TCP 443 and HTTP/3 on UDP 443 are distinct network paths; enable only when needed and operationally supported.
- **Secondary environments:** Staging, temporary dashboards, backup/restore endpoints, or port-forwards can expose real data even when primary production is configured properly.

## 4. Architectural Decisions to Reduce the Attack Surface

### 4.1. Eliminate Unneeded Running Services

The strongest measure for an unused protocol/port is **not starting the listener and removing unneeded dependent capabilities**. Firewalls block access, yet the service itself still exists and can be reached via alternate paths or reopened by configuration changes.

For example, if you do not SSH into application containers, do not install and run an SSH daemon "just in case." If telemetry uses a collector model needing no public listener, do not open a public metrics endpoint.

### 4.2. Bind Only to the Necessary Scope

A service handling requests solely from a co-located reverse proxy may listen on loopback or a Unix domain socket, depending on architecture. Across separate containers, binding loopback **inside the container** typically prevents other containers from connecting; use appropriate addresses and network policies instead.

Do not blindly copy `127.0.0.1` across every environment. Identify required call paths and test within the real network namespace, combining network- and application-layer defenses.

### 4.3. Default Deny, Open Intentionally (*Allowlist*)

**Default deny** means no new connection is permitted merely because nobody wrote a block rule. Any flow that needs to work must have an explicit allow rule specifying source, destination, protocol, and port.

For ingress, this typically means "Internet reaches gateway only; gateway reaches API; API accepts nothing directly from the Internet." For egress, it may mean "API calls only the database, DNS resolver, and required business services." Verify mandatory infrastructure connections to avoid breaking the application.

### 4.4. Separate the Management Plane

User APIs and admin APIs carry **different sensitivity levels**. Administrative functions should traverse an authenticated management channel with authorization controls, logging, source restrictions, and separate policies. Simply "putting `/admin` behind HTTPS 443" does not ensure safety if outsiders can still call it directly and attempt abuse.

Separate management paths commensurate with organizational capabilities: dedicated policy gateways, management networks, non-public access mechanisms, strong authentication, and time-bounded permissions. Never turn a temporary maintenance hole into a permanent entry door.

### 4.5. Restrict Egress to Curb Lateral Movement

Suppose a worker parsing user-uploaded PDFs is compromised. If the worker can connect to every internal service, secret store, admin endpoint, and the Internet, attackers gain wide options for lateral movement and data exfiltration.

Functional egress restriction limits blast radius: the worker may call only the input file store, output service, and required dependencies. However, **IP/port allowlists do not replace destination service authentication**, and if an allowed destination can be abused as an exfiltration channel, application limits, data restrictions, and monitoring remain necessary.

### 4.6. Fewer Protocols Mean Lower Operational Burden

Every enabled protocol adds configuration, testing, logging, policy, patching, client support, and incident handling. Enable HTTP/3, WebSockets, remote management protocols, or new listeners only when there is a measurable need and an accountable owner.

When disabling a protocol, check clients and fallback mechanisms. For instance, if HTTP/3 was enabled at the edge, disabling UDP 443 removes the QUIC path, yet clients can fall back to HTTPS over TCP 443 **if infrastructure and clients support it**. Test this in practice rather than assuming.

## 5. Configuration Examples: Expose Only HTTPS, Keep API Internal

### 5.1. Application Config Avoiding Accidental Debug Listeners

The TypeScript snippet below illustrates setting bind values by role:

```ts
type ListenerConfig = {
  publicApiHost: string;
  publicApiPort: number;
  metricsEnabled: boolean;
  metricsHost: string;
};

function buildListenerConfig(env: NodeJS.ProcessEnv): ListenerConfig {
  return {
    // Example API protected in front by reverse proxy / network policy.
    publicApiHost: env.API_BIND_HOST ?? "0.0.0.0",
    publicApiPort: 8080,
    // Metrics listener is optional, disabled by default.
    metricsEnabled: env.ENABLE_METRICS === "true",
    metricsHost: env.METRICS_BIND_HOST ?? "127.0.0.1"
  };
}
```

This is **configuration pseudocode** and omits strict parsing, variable validation, TLS, deployment policies, and network controls. Listening on `0.0.0.0` accepts connections across IPv4 interfaces in the process's network namespace; it **does not verify the API is protected**. Verify gateways, service routing, and firewalls/NetworkPolicies. If the application can refrain from starting admin/debug listeners in production itself, do so rather than relying solely on firewalls.

Do not let environment variables arbitrarily turn on sensitive endpoints in production without policy validation. Environment variable `"false"` is a **string**, so parse explicitly rather than using truthy logic like `Boolean("false")` that produces unexpected behavior.

### 5.2. Kubernetes: Default-Deny and Allow Only Gateway to Call API

The example below assumes:

- Document API pods carry label `app: document-api` in namespace `documents`.
- The gateway resides in namespace `edge`, with pods labeled `app: edge-gateway`.
- The API receives traffic from the gateway on TCP port 8080.
- The Kubernetes cluster **enforces NetworkPolicy** and assumed labels match reality.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: document-api-default-deny
  namespace: documents
spec:
  podSelector:
    matchLabels:
      app: document-api
  policyTypes:
    - Ingress
    - Egress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: document-api-from-gateway
  namespace: documents
spec:
  podSelector:
    matchLabels:
      app: document-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              app: edge-gateway
      ports:
        - protocol: TCP
          port: 8080
```

When a single `from` item includes both `namespaceSelector` and `podSelector`, both conditions apply **simultaneously (AND)**: the pod must carry the matching label and reside in the specified namespace. This prevents unintentionally allowing similarly labeled pods in any namespace.

This policy is **incomplete for a real application** because it also default-denies egress. If Document API needs DNS, databases, auth systems, or other dependencies, add explicit egress rules for the exact destinations/protocols/ports. Kubernetes policies selecting the same pod are typically additive for allowed connections; do not assume a deny rule in another policy overrides an allow rule. Inspect effective state and other policies selecting the pod.

Additionally, Kubernetes NetworkPolicy is enforced only if **the network plugin supports it**. It does not replace restricting public `Service`/`LoadBalancer`/`Ingress`, Kubernetes API permissions, service-to-service authentication, or host/node access limits per CNI behavior. Exact network path behaviors must be verified in the live cluster.

### 5.3. Do Not Treat Single-Layer Config as Complete Proof

A security group blocking TCP 5432 from the Internet is insufficient if the database has a public endpoint via another path or a compromised workload holds broad data permissions. A NetworkPolicy blocking rogue pods does not stop an authorized gateway from calling the API if the API skips object-level authorization.

Defense in depth requires at minimum:

- **Eliminating unneeded listeners** in apps and hosts/containers.
- **Network restrictions** at ingress, firewalls, security groups, policies, and egress.
- **Authentication and authorization** for every action touching sensitive data, even internally.
- **Least privilege** for services and data accounts.
- **Runtime monitoring and verification** when routes or permissions change post-deployment.

## 6. Shifting From "Open Broadly So It Works" to Controlled Design

A common operational mistake occurs when an app hits dependency timeouts and the team temporarily opens "all ports from all sources" to diagnose it. That may mask the symptom while leaving a dangerous access path behind.

A safer workflow:

1. **Map valid flows:** Identify the exact missing source, destination, service name, protocol, port, and direction.
2. **Distinguish network errors from app errors:** DNS, routing, TLS, authentication, or authorization failures can surface as timeouts in the application.
3. **Test narrowly scoped rules in an appropriate environment:** Open only required flows, with an owner, rationale, and expiration for any exception.
4. **Measure results:** Verify business functionality, logs, health checks, and confirm expected blocked connections remain denied.
5. **Commit to desired state:** Update reviewed IaC/policies rather than leaving runtime changes as permanent exceptions.
6. **Reconcile post-deploy:** Ensure live policy matches manifests, with no leftover temporary routes, secrets, or test listeners.

**Fail securely** here means that when verification is missing or required policy config is unclear, the system does not widen access sources to keep sensitive operations running. Independent functions known to be safe may continue instead of shutting down the whole service.

### 6.1. Phased Rollout of Egress Restrictions

Default-deny egress can break DNS resolvers, OCSP/certificate checks (if the app relies on them), auth services, artifact registries, time sync, or monitoring depending on the system.

Therefore, before applying to production:

- Collect actual outbound flows over a representative window, distinguishing business flows from background flows.
- Verify which flows are required and eliminate redundant ones; do not treat every observed connection as mandatory.
- Test policies in an equivalent environment accounting for cold starts, token renewals, error recovery, and workload autoscaling.
- Roll out incrementally by scope, monitoring denied connections and feature health; maintain a verified recovery plan.
- Retain sufficient recovery access for limited durations rather than leaving public management ports open as permanent emergency backdoors.

Specifically, **never auto-rollback to an insecure configuration** simply because a health check fails. Identify root cause, exposure-minimizing options, and a safe recoverable state.

## 7. Evaluating Surface Reduction by Connection Paths, Not Just Port Counts

Suppose an API previously exposed three Internet ports: 443, 8080, and 9090. Afterward only 443 remains public, so public port count dropped. That is encouraging yet insufficient:

- Port 443 might still route `/admin` and `/metrics` endpoints.
- The gateway might let clients reach unapproved backends via unchecked paths or headers.
- Internal API on 8080 might be reachable from **every** workload without policy.
- The API's service account might read every database even though port count did not change.
- A debug port might keep listening and be reached via port-forwarding or unintended management paths.

Evaluate by **the count and sensitivity of completable connection paths**, source reachability scope, destination privileges, and active protective boundaries. A high-privilege admin route can be far riskier than multiple listeners serving public content.

### 7.1. Suggested Operational Metrics

| Metric | Meaning | Caveat |
| --- | --- | --- |
| Listeners without owner or approved need | Spot redundant services to disable | Distinguish legitimate internal listeners |
| Public paths to sensitive services | Measure exposure outside intended boundary | Account for both IPv4/IPv6 and proxies |
| Rules allowing broad sources | Detect `0.0.0.0/0`, `::/0`, or overly wide ranges | Valid for public gateways, invalid by default for DBs |
| Off-allowlist egress | Spot exfiltration or lateral movement paths | Classify traffic and approved exceptions |
| Drift from baseline | Detect ports, protocols, and routes opened post-deploy | Track owner and duration |
| Time to close unauthorized exposure | Measure responsiveness | Depends on risk severity |
| Pass rate of allow/deny connectivity tests | Prove policy works in practice | Does not replace app code review |

Metrics must anchor to managed environments, assets, and scopes. Increasing port count for a valid new feature is not a security failure if required boundaries remain enforced.

## 8. Testing Designs With Positive and Negative Connections

Before deployment, every intended flow should have **positive tests** (allowed and functioning) and **negative tests** (off-policy must be blocked).

| Scenario | Source / Destination / Protocol | Expected Outcome |
| --- | --- | --- |
| User calls public API | Internet → Gateway, TCP 443 | HTTPS works; app protections apply properly |
| Outsider calls backend directly | Internet → Document API, TCP 8080 | Cannot establish off-policy access path |
| Gateway calls backend | Identified Gateway → API, TCP 8080 | Valid connection and request handled per permissions |
| Non-gateway pod calls backend | Different namespace → API, TCP 8080 | Denied by policy unless allowlisted |
| Outsider connects to database | Internet → DB, TCP 5432 | No connection path |
| API accesses database | Document API → DB, TCP 5432 | Required connection works; DB still enforces authn/authz |
| Outsider accesses metrics | Internet → metrics endpoint | Denied per policy |
| Monitoring scrapes metrics | Authorized collector → metrics | Permitted functional connection succeeds |
| Worker attempts control plane connection | Worker → un-allowlisted cloud/admin API | Blocked at appropriate layer |
| Test IPv6 and UDP | Test source → same function via `::` or UDP 443 | No unintended path opened |

Network tests must stay within authorized infrastructure scope. If policy requires verifying non-reachability, test from **the corresponding source zone**. A "timeout" alone does not distinguish firewall blocking, missing routes, or a dead app; inspect policy logs, configs, and positive tests to interpret accurately.

### 8.1. Testing Changes and Failures

- **Adding a Service/Ingress:** Does a new public endpoint accidentally appear?
- **Enabling debug mode:** Are extra listeners opened? Do policies block them in production?
- **Creating a pod in a new namespace:** Can it reach backends unexpectedly?
- **Backend IP changes or autoscaling:** Do allowlists need updates using workload identity/labels instead of static IPs?
- **Changing DNS or network plugin:** Are egress and ingress policies still enforced?
- **A policy fails to apply:** Does the sensitive flow fail-secure as designed or widen permissions?
- **Incident requiring emergency access:** Does the designed admin channel work and expire/revoke afterward?

These scenarios must be re-verified post-deployment because **actual state** can drift from docs, IaC, or default app configs.

## 9. Hands-On Scenario: Cleaning Up Extra Ports on a Document Service

### Current State

The operations team observes a document system using these connections:

```text
Internet:
  TCP 443  -> public gateway -> Document API
  TCP 8080 -> Document API directly (legacy debug path)
  TCP 9090 -> metrics listener on API
  TCP 5432 -> PostgreSQL (temporary maintenance rule)
  UDP 443  -> Gateway (HTTP/3 has no planned usage)

Internal:
  Gateway -> Document API: TCP 8080
  Document API -> PostgreSQL: TCP 5432
  Monitoring collector -> metrics endpoint: TCP 9090

Management:
  SSH on several app hosts open from all IP addresses
  No recorded owners or expiration for access privileges
```

**Tasks:**

1. Classify each flow as **keep**, **narrow**, **remove**, or **verify further**. Explain using assets and access sources, not just port numbers.
2. Propose a trust boundary diagram: Internet, gateway, API, database, monitoring, and management.
3. Build a minimal allowlist table for ingress and egress, plus two extra defensive layers beyond firewalls.
4. Write at least three negative tests and two positive tests proving the app still works post-change.
5. Outline a production rollout plan, drift detection, and how to recover if DNS or valid DB connections are accidentally blocked.

### Reference Comparison

| Flow | Recommendation | Rationale |
| --- | --- | --- |
| Internet → Gateway TCP 443 | **Keep** | Needed public entry point; maintain TLS and app protections |
| Internet → API TCP 8080 | **Remove** | Allows bypassing gateway and edge controls |
| Internet → Metrics TCP 9090 | **Remove** | Only authorized collectors need access |
| Internet → PostgreSQL TCP 5432 | **Remove** | Database must restrict sources and enforce separate auth |
| Internet → Gateway UDP 443 | **Verify then disable if unused** | Extra protocol adds surface to manage; not every HTTPS deployment needs UDP |
| Gateway → API TCP 8080 | **Keep, narrow** | Only explicitly identified gateways should call backend |
| API → PostgreSQL TCP 5432 | **Keep, narrow** | Only appropriate app identity/zone, DB uses least privilege |
| Collector → Metrics TCP 9090 | **Keep, narrow** | Only observability systems need to connect |
| Public SSH on hosts | **Remove or move to controlled admin channel** | No need to expose system control to the entire Internet |

Disabling HTTP/3 requires confirming clients and proxies still have a valid path over TCP 443. When closing maintenance rules, ensure an approved management/recovery channel exists for incidents so the team is not forced to reopen public ports.

**Sample negative tests:** Internet source cannot reach API directly on 8080; cannot access metrics on 9090; cannot connect to database on 5432. **Positive tests:** Users still reach API over HTTPS 443 and gateway reaches internal API; collector still scrapes metrics from its authorized source.

## 10. Architecture Decision Record (ADR) Template

```text
ADR-031: Narrowing Ports and Protocols for Document Platform

Context:
- Document API needs to serve users via gateway and query the DB.
- Metrics and management are meant solely for internal systems/ops team.
- Several public ports exist from legacy config or incident support.

Decision:
- Expose only TCP 443 publicly at the gateway for user APIs.
- Do not publicly expose API TCP 8080, DB TCP 5432, or metrics TCP 9090.
- Allow only valid gateways to reach API and authorized APIs to reach DB.
- Administer via dedicated authenticated channel with scoped permissions and time limits.
- Do not enable extra protocols without documented need and evaluation.
- Use policies controlling both ingress/egress and monitor live state.

Verification:
- Test allowed and denied connections from each network zone.
- Check IPv4/IPv6, TCP/UDP, and routes through proxies/load balancers.
- Inspect runtime to confirm no leftover listeners or unneeded public paths.
- Rehearse controlled rollout/rollback and dependency outage scenarios.

Trade-offs:
- Must maintain connection inventories and policies when adding integrations.
- Must prepare secure management paths for emergency response.

Residual risk:
- Valid connections over 443 still require authn, authz, and data limits.
- Compromised gateways or workloads can still abuse granted permissions;
  pair with least privilege, defense in depth, and monitoring.
```

## 11. Pre-Deployment Review Checklist

- [ ] Inventoried active listeners, endpoints, protocols, ports, and ingress/egress paths.
- [ ] Drawn trust boundaries across Internet, gateway, workloads, database, monitoring, and management.
- [ ] Every allowed flow has an explicit purpose, owner, source, destination, protocol, port, and auth method.
- [ ] Unneeded services, listeners, debug endpoints, and admin tools have been removed or disabled.
- [ ] Bind addresses fit the runtime environment and network namespace.
- [ ] Only truly necessary gateways/endpoints are public; backends, databases, and metrics stay unexposed beyond design scope.
- [ ] Restricted both ingress and egress, not merely blocking inbound Internet connections.
- [ ] Checked TCP/UDP, IPv4/IPv6, HTTP/3, proxies, tunnels, port-forwards, and dynamic ports.
- [ ] Firewall rules, security groups, NetworkPolicies, and IAM do not grant overly broad permissions.
- [ ] Policies at enforcement points are active and cannot be bypassed arbitrarily by app/deploy accounts.
- [ ] All sensitive APIs continue authenticating and authorizing even for internal network connections.
- [ ] Executed positive and negative tests from representative network sources.
- [ ] Tested startup, monitoring, DNS, dependency access, and incident recovery under new policies.
- [ ] Processes exist for drift detection, time-bound exceptions, and post-deploy verification.
- [ ] Residual risks and operational trade-offs are documented in ADRs or design docs.

## 12. Self-Assessment Questions

1. Does a service listening on `0.0.0.0:8080` guarantee it is reachable from the Internet? Which layers must be verified?
2. Why can exposing only TCP 443 still present a large attack surface?
3. Is restricting ingress enough if a compromised worker can still call every internal service?
4. What is the difference between a listening port, a firewall rule, and a reachable endpoint?
5. Why must UDP 443 be checked when designing HTTPS/HTTP/3?
6. What risks arise when leaving metrics or databases listening publicly?
7. If applying default-deny egress breaks DNS, how would you diagnose and fix the policy without opening all connections?
8. How do you prove a NetworkPolicy or security group actually blocks unauthorized paths?
9. Why isolate administrative access from public APIs and limit operator privileges?

**Key Takeaway:** **Reducing open protocols and ports means shrinking the real connection paths that can bring actors to system assets.** Start from assets and trust boundaries, remove unneeded listeners, allow only purposeful flows, govern ingress and egress, and verify both config and runtime. Combining least privilege, secure defaults, defense in depth, fail-secure handling, and connectivity testing shrinks the attack surface while preserving required operations.
