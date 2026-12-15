# Entry Points and Exposed Services in Network Threat Modeling

## 1. Why Start from Reachable Points?

A system may be segmented with subnets, VLANs, firewalls, VPNs, IDS/IPS, and multiple access rules. However, to assess real risk, you must first determine **who can introduce data or requests into the system, through which path, and which service is receiving them**. In network threat modeling, these locations are called **entry points** and **exposed services** (services made reachable from a given network scope).

This is a foundational skill in the **SECURITY_NETWORK_SECURITY** module: understanding network defense layers from segmentation, firewalls, VPNs, IDS/IPS, and connection authentication to DNS, Wi-Fi, and cloud infrastructure; knowing how to analyze traffic, model threats, monitor intrusions, and design secure architectures.

After this lesson, you will be able to:

- Distinguish *entry point*, *exposed service*, *attack surface*, *trust boundary*, and *attack path*.
- Identify entry points from the Internet, internal networks, VPNs, Wi-Fi, cloud infrastructure, and integration partners.
- Inventory reachable services, tying each service to an owner, data flows, identities, and protective mechanisms.
- Use data flow diagrams and a threat modeling method to identify plausible attack paths, prioritize them, and propose controls.
- Verify conclusions using configuration data and network observations within authorized scope.

## 2. Distinguishing Core Concepts

| Concept | Question to answer | Example |
| --- | --- | --- |
| **Entry point** | Where can an actor or data enter the system? | Login page, request-handling API, VPN gateway, event-receiving webhook |
| **Exposed service** | Which service is permitted to be reached from a network zone? | HTTPS on `443` from the Internet; PostgreSQL on `5432` from the application subnet |
| **Attack surface** | Which contact points can be interacted with or abused? | API endpoints, protocols, accounts, parsers, management interfaces, integrations |
| **Trust boundary** | Where does data or a principal cross from one trust level to another? | Internet → reverse proxy; application network → data network |
| **Attack path** | What sequence of steps can lead from an entry point to a target asset? | Partner account access → calling overly privileged API → reading customer data |
| **Exposure** | Under what conditions can a specific actor reach a service? | Internet users can call the API; only operations machines inside the VPN can SSH |

**An entry point is broader than an open TCP port.** An API URL, a user-controlled parameter, an uploaded file, a DNS resolver accepting queries from an untrusted zone, or a system receiving webhooks can all be entry points. Conversely, a process listening on a network port is not necessarily reachable from the Internet.

**Exposed does not mean vulnerable.** A public HTTPS service designed for customer use is still an *exposed* service even when authentication, rate limiting, and monitoring are in place. Whether it has an exploitable weakness is a separate analytical question.

**Not every exposure is public.** A database permitting access only from the application network is still *exposed to the application network*. If an application server is compromised, the data service is the next target on the attack path.

### 2.1. Dimensions for Describing an Entry Point

A useful entry point in a threat model should be described along at least these dimensions:

1. **Source:** Internet, partner, employee machine, internal subnet, cloud workload, Wi-Fi device, or service account.
2. **Destination:** IP/FQDN, VIP/load balancer, server, container, API, or logical service.
3. **Connectivity path:** DNS, routes, NAT, VPN/tunnel, proxy, firewall, security group, port, and protocol.
4. **Identity:** anonymous, user account, API key, OAuth token, mTLS certificate, or workload identity.
5. **Post-authentication privileges:** resources permitted for read/write, administrative roles, delegated internal access.
6. **Input data:** parameters, body, files, headers, queue messages, control commands, protocol messages.
7. **Control and observation points:** firewalls/ACLs, WAF, gateways, application permission checks, logs, metrics, IDS/IPS.

A single service can have **multiple entry points**: the same backend may serve a public API, an administration dashboard behind a VPN, and partner webhooks. Do not collapse them into a single access privilege.

## 3. Where Do Entry Points Sit in a Network Architecture?

### 3.1. North–South and East–West Flows

**North–south traffic** flows across the boundary between the enterprise system/network and the outside: customers accessing the web, employees connecting to VPN, partners calling APIs. **East–west traffic** is communication among subnets, services, containers, and servers inside the system; this flow is especially critical for *lateral movement* risk.

```mermaid
flowchart TB
    U[Internet user] -->|HTTPS 443| Edge[CDN / WAF / Load balancer]
    P[Partner system] -->|Webhook HTTPS| Edge
    A[Operations staff] -->|VPN + MFA| VPN[VPN gateway]
    Edge -->|Allowed API| API[API application]
    API -->|Controlled queries| DB[(Database)]
    API -->|Internal connection| Worker[Background worker service]
    VPN -->|Management policy| Admin[Admin service]
    Admin -->|Scoped privileges| API
    subgraph Application and data zone
        API
        Worker
        DB
        Admin
    end
```

The diagram above has at least three trust zones: **Internet/partner**, **management access network**, and **application/data network**. Public HTTPS, webhooks, and VPN are distinct entry points. API → database is also a boundary requiring control, even if both reside in the same data center or the same VPC/VNet.

### 3.2. Catalog of Common Entry Point Groups

| Zone / channel | Typical entry point or service | What to examine |
| --- | --- | --- |
| Internet | Web `443`, API, DNS, mail gateway | Public endpoints, authentication, rate limits, routes to backend, logs |
| Remote access | VPN, ZTNA, management ports, SSH/RDP via jump host | MFA, device posture checks, privilege scoping, session lifetime |
| LAN / branch | SMB, LDAP, internal DNS, business applications | Subnet ACLs, identity governance, trust zoning |
| Wi-Fi | Captive portal, authentication system, guest network gateway | Guest/corporate separation, link protection, paths to internal network |
| Cloud | Public load balancer, VM public IP, ingress, API gateway | Security groups, network ACLs, routes, IAM, IPv6, and origin bypass |
| Container / Kubernetes | Ingress, NodePort, LoadBalancer Service, dashboard, API server | Network policies, RBAC, management ports, secrets, mTLS when needed |
| Partner / integration | Webhooks, B2B APIs, message consumers, SFTP | Source and signature verification, authorization, replay protection, SLA |
| Management & monitoring | Metrics, logs, tracing, backup consoles, CI/CD runners | Privileged accounts, secrets, network scope, and auditing |

> The concept of an entry point depends on the **perspective of the model**. If protecting the database, the internal API service is an actor outside the data trust boundary; if protecting the entire enterprise, the initial entry point may be the VPN or website.

## 4. Why "Has an Open Port" Differs from "Reachable from the Internet"

For an actor to connect to a service, a chain of conditions must hold simultaneously:

```text
Sender source
  -> DNS / destination address (if using a domain name)
  -> route + NAT / load balancer / proxy (if present)
  -> network policy: firewall, ACL, security group
  -> listening process and matching protocol
  -> application-layer filters and authentication
  -> permitted resource / operation
```

Each layer can permit, alter the path of, or reject a request. Separate **the ability to establish a network connection** from **the ability to perform an application-authorized action**.

| Observed signal | Can conclude | Cannot yet conclude |
| --- | --- | --- |
| Process binds `127.0.0.1:8080` | Listening only on the host's IPv4 loopback | That no proxy, tunnel, or port-forward exposes it indirectly |
| Process binds `0.0.0.0:8080` | Listening on all suitable local IPv4 addresses | That the Internet can definitely reach it through firewalls/NAT/routes |
| Process binds `[::]:8443` | Listening on the unspecified IPv6 address, depending on socket mode | Whether IPv4 shares the socket; whether IPv6 paths are permitted |
| Firewall has `allow 443` rule | A network-level allow condition exists within that rule's scope | That the application is running, a route exists, or users are authorized |
| Domain has A/AAAA records | DNS publishes the configured addresses | That the service is alive or that IP is the sole entry point |
| Test tool receives HTTP `401`/`403` | A component is responding to HTTP and enforcing a check at that point | That no other unauthenticated endpoints exist |
| Load balancer public IP answers HTTPS | An Internet-facing contact point exists | That the backend is only reachable through that load balancer |

**IPv4 and IPv6 must be reviewed separately.** A host might block management ports on IPv4 while still having a global IPv6 address with a different filtering rule. Likewise, DNS records do not reveal all addresses, direct IPs, subdomains, or partner paths that can reach a service.

**Proxies, NAT, and tunnels reshape exposure.** An internal service bound to loopback can become an entry point via a reverse proxy; a server without a public IP can still receive Internet traffic from a public load balancer. NAT does not replace a firewall, and allow rules must be evaluated per flow direction.

## 5. Scope and Assets to Protect Before Inventorying

Threat modeling begins with a clear scope: which system, which environment (production, staging, development), which cloud region, which network zone, and which roles are in scope. Prioritize **valuable assets** rather than merely counting open ports:

- **Data:** customer records, transaction histories, credentials, API keys, backups, and sensitive logs.
- **Execution capability:** server admin rights, deployment pipelines, schedulers, command execution, or configuration update functions.
- **Availability:** DNS, VPN, ingress, load balancers, databases, and essential monitoring systems.
- **Authorization boundaries:** customer, employee, partner, service account, operator, and automated system accounts.

Identify relevant **actors**: legitimate users, unauthenticated guests, partner accounts, compromised internal machines, untrusted Wi-Fi devices, automated bots, operations staff, and connected workloads. An actor may have network access without having permission to perform application actions.

### Exposure Inventory Table Template

| Inventory field | Concrete entry |
| --- | --- |
| Asset / owner | `customer-api`, application operations team |
| Environment / zone | Production, application VPC, public or private subnet |
| Service address | `api.example.test`, relevant endpoint or IP/VIP |
| Allowed source scope | Internet; authenticated partners; service subnet; management VPN |
| Protocol / port | HTTPS/TCP `443`, SSH/TCP `22`, DNS/UDP and TCP `53` |
| Logical entry point | `POST /orders`, `POST /webhooks/events`, `/admin` |
| Identity and authorization mechanism | OIDC, mTLS, webhook signatures, RBAC/ABAC |
| Downstream dependencies | Database, queue, payment system, storage, DNS |
| Network and application controls | Routes, firewalls/ACLs, WAF, backend policies, rate limits |
| Visibility and evidence | Approved configs, flow logs, gateway logs, traces, verification date |
| Status / decision | Intended public; internal; time-bound exception; under verification |

*The `.test` domains in examples are reserved for testing and documentation. Never assign them to an organization's live production assets.*

A useful inventory records **which sources can actually reach a service**, not just a list of machines with public IPs. A system with few machines yet many risky endpoints still has a large attack surface.

## 6. Process for Identifying Entry Points and Exposed Services

### Step 1 — Trace the Actual Path of Data Flows

Take each function (customer login, partner sending a webhook, employee deploying, backup system) and describe:

```text
Who sends? -> through which boundary? -> which service receives?
           -> where is authn/authz enforced? -> which asset is read/written?
           -> how does the response return? -> where is it logged?
```

Mark **trust boundaries** at Internet → edge; edge → backend; employee/VPN → admin; workload → database; workload → external providers. Inspect outbound paths, return paths, and action permissions, because crossing one boundary can unlock a second path.

### Step 2 — Gather Evidence from Multiple Sources

Information to cross-reference includes:

1. **Designs and owners:** network diagrams, services, and active environments.
2. **DNS and public infrastructure:** A/AAAA/CNAME records, load balancers, API gateways, reverse proxies, configured certificates/host lists.
3. **Internal and cloud infrastructure:** subnets, route tables, public IPs, NAT, peering, VPNs, firewalls, security groups, network ACLs.
4. **Servers and application platforms:** listening sockets, container port mappings, Kubernetes Ingress/Service, ingress controller configs.
5. **Application and identity layer:** endpoints, authentication mechanisms, role permissions, tokens, mTLS, webhook signatures, access logs.
6. **Actual observations:** flow logs, DNS logs, gateway/WAF logs, monitoring systems, connectivity tests from authorized source locations.

No single source guarantees completeness. For example, design docs may omit temporarily deployed services; DNS may point to a CDN while the origin remains directly reachable; flow logs only show traffic that previously occurred and do not prove all active rules.

### Step 3 — Verify Reachability by Source

Check from multiple approved vantage points: an external Internet test host, a host inside employee VPN, the application subnet, and the management network. For the same destination, results across source zones can differ dramatically.

Example Linux observation commands in **your own** environment:

```bash
# List addresses and routes on the host under inspection
ip -br address
ip route
ip -6 route

# View listening TCP/UDP sockets and corresponding processes
ss -lntup

# Inspect expected path to a destination in a lab environment
ip route get 192.0.2.20

# Check DNS mapping of a lab-owned domain
dig A api.example.test
dig AAAA api.example.test

# View HTTP response headers of a test endpoint you are authorized to check
curl -I --max-time 5 https://api.example.test/
```

`ss` and `ip` provide the local view; `dig` only checks name resolution; `curl` checks a specific HTTP entry point. Cross-check them with firewalls, load balancers, and logs to determine exposure scope. A failed connection could stem from routing, TLS, authentication, rate limiting, or an unresponsive service; distinguish the cause rather than immediately labeling it "protected."

If authorized to inspect Kubernetes configs, these read-only commands help identify entry points:

```bash
kubectl get ingress -A
kubectl get svc -A
```

`Ingress` and `Service` express publishing intent; to know whether they are genuinely reachable from a source, you must still inspect the ingress controller, load balancer, network policies, cloud firewalls, and DNS. Active checks must obey authorized scope; avoid scanning the Internet, third parties, or production outside planned operations.

### Step 4 — Document Exposure and Uncertainties

Each inventory row should record **evidence, observation time, and confidence level**. Distinguish:

- **Confirmed reachable:** supported by valid connectivity test results from the designated source zone.
- **Configured to be reachable:** rules/routes/ingress allow it, but live verification from the source has not yet run.
- **Listening process detected only:** no path from external sources to the process has been established.
- **Unreachable at check time:** explain test conditions; do not conclude permanent non-exposure.

### Step 5 — Update When the System Changes

Exposure can shift after deployments, cloud config changes, added IPs, enabled IPv6, granted VPN access, CDN migrations, or temporary environments. Tie checks to the infrastructure lifecycle: architecture reviews, IaC pull requests, deployment pipelines, periodic inventories, and configuration drift alerts.

## 7. From Entry Points to Attack Paths

Merely knowing "which port is open" is not enough. Threat modeling must identify **chains of conditions** allowing an actor to impact sensitive assets.

```mermaid
flowchart LR
    X[External Internet actor] --> E[Public HTTPS API]
    E --> A{Check identity\nand access permissions}
    A -->|Valid, sufficient privilege| B[Business operation]
    A -->|Invalid or insufficient privilege| D[Deny + log]
    B --> C{Backend data\naccess control}
    C -->|In-scope data only| T[(In-scope data)]
    C -->|Misconfigured control| R[(Out-of-scope data)]
```

A path from the Internet to an API can be **intended and legitimate**. Weaknesses arise if identities can be spoofed, object-level authorization is flawed, input is handled unsafely, the gateway is bypassed, or the API holds overly broad internal privileges. Conversely, an internal-only service still carries risk if an intermediary machine is compromised.

### 7.1. Using STRIDE for Systematic Questioning

STRIDE is a prompt for threat categories. For **each entry point and data flow**, ask:

| STRIDE category | Questions for entry points / exposed services | Related controls |
| --- | --- | --- |
| **S — Spoofing** | Can a user, workload, gateway, or webhook source be impersonated? | MFA, token validation, mTLS, webhook signatures, identity checks |
| **T — Tampering** | Can requests, route configs, messages, or data in transit be modified? | TLS, data integrity, input validation, config-change authorization |
| **R — Repudiation** | Can actions occur without leaving trustworthy evidence? | Audit logs, correlation IDs, time synchronization, log protection |
| **I — Information disclosure** | Which endpoint might leak data, metadata, tokens, or topology? | Object-level authorization, response minimization, config secrets protection |
| **D — Denial of service** | Which service or dependency can be exhausted by valid/anomalous requests? | Rate limits, quotas, timeouts, redundancy, DDoS protection |
| **E — Elevation of privilege** | Can user/partner privileges be escalated to operations or DB rights? | RBAC/ABAC, least privilege, management plane separation, segmentation |

STRIDE is a question-generation tool, **not proof** that a vulnerability exists. Confirmation requires configuration evidence, permission reviews, and authorized testing.

### 7.2. Multi-Stage Attack Chains

A hypothetical chain can be described as follows:

```text
Public website
    -> request-handling service permitted to call backend
    -> backend permitted to connect to data network
    -> service account with overly broad privileges
    -> access to data outside original function
```

Each arrow is a **hypothesis** to verify: who can call whom, what controls exist, what actual permissions are granted, and whether logs support detection. There are multiple points to break the chain: validate input at the website, check permissions at the backend, reduce account privileges, filter between subnets, and detect anomalous access.

## 8. Exposures to Prioritize for Analysis

| Entry point / exposed service | Scenarios of concern | Priority questions and controls |
| --- | --- | --- |
| **Admin portal / management API** | Privileged interface appears on Internet due to misrouting or ingress | Does it require MFA, least privilege, management network/ZTNA? Can origin be reached directly? |
| **SSH/RDP/WinRM** | Management port reachable from broad source zones | Source restrictions, jump hosts, strong identity, session auditing, patching |
| **Database / cache / queue** | Data service accepts connections from unnecessary zones | Block direct Internet access, limit to needed workloads, proper auth and encryption |
| **Public APIs and webhooks** | Endpoint abuse, message spoofing, broken object-level authorization | Auth, signature + replay checks, per-operation authorization, rate limits |
| **DNS resolver / DNS control plane** | Resolver serves overly broad scope, lost record control, or info leak | Restrict recursion by client, DNS change controls, logging, admin protection |
| **VPN / remote access** | Compromised employee account opens access to many subnets | MFA, device posture checks where available, per-app access, logs, and revocation |
| **Ingress / load balancer / CDN origin** | Users take direct path bypassing edge controls | Allow origin traffic only from trusted edge; authenticate between layers as appropriate |
| **Metrics, tracing, backups, CI/CD** | Overlooked interfaces holding secrets, configs, or deployment rights | Non-public by default; network + identity + audit controls + sensitive data limits |
| **IPv6 / test environments** | Services outside production inventory still reachable | Inventory A/AAAA records, IPv6 firewalls, decommission temp resources, drift checks |

Note: priority does not rest solely on port numbers or whether a service uses a password. A management endpoint on a private network with broad privileges and a public webhook with weak signature verification are **two different risk profiles**; consider identity, source zone, target asset, protections, and business impact.

## 9. Case Study: Ordering System with Public API and Internal Admin

### 9.1. Hypothetical Architecture

An enterprise operates an ordering application with these components:

- `shop.example.test`: public website via CDN/WAF → HTTPS load balancer.
- `api.example.test`: public API via gateway → ordering app on a private subnet.
- `admin.example.test`: employee admin portal, intended to be reachable only via VPN + MFA.
- PostgreSQL `10.20.30.10:5432`: database strictly for the app/API and authorized workers.
- `POST /webhooks/payment`: receives payment confirmations from a service provider over HTTPS.

Suppose the operations team spots three indicators:

1. The load balancer for `admin.example.test` has a public address, whereas architecture docs require VPN-only access.
2. A network rule allows connections to PostgreSQL `5432` from both the application subnet and a legacy test-machine subnet.
3. The webhook checks an API key in a header, but it is unclear whether payload signatures, timestamps, and anti-replay are checked.

These are **signals to investigate**, not proof that an intrusion has occurred. Analysts must reconcile routes, firewalls, listeners, application policies, and logs to determine actual exposure.

### 9.2. Condensed Threat Model Table

| ID | Asset and entry point | Threat hypothesis | Evidence to gather | Proposed controls |
| --- | --- | --- | --- | --- |
| TM-01 | Admin via `admin.example.test` | Internet actors can reach privileged interface | LB listeners, DNS, routes, firewalls; authorized external checks | Allow only authorized admin sources, MFA, least privilege, and audit |
| TM-02 | PostgreSQL `10.20.30.10:5432` | A host in the legacy test subnet can unnecessarily reach DB | Source/dest rules, routes, and approved connectivity checks | Narrow rule to required app workloads; remove expired exceptions |
| TM-03 | `POST /webhooks/payment` | Spoofed or replayed requests cause incorrect state updates | Auth config, signature checks, logs, idempotency policies | Message authentication, protocol timestamp/nonce checks, anti-replay, idempotency |
| TM-04 | CDN/WAF → API origin | Origin can receive direct requests bypassing WAF | IP lists, origin ACLs, edge authentication rules | Restrict origin to edge sources or appropriate auth mechanism |
| TM-05 | App → DB | Over-privileged app account abused after host compromise | Service account DB permissions, connections, and audits | Reduce DB privileges, separate roles, monitor high-risk queries |

### 9.3. Prioritizing Without Equating Exposure with Vulnerability

A simple 1-to-3 scale can **support discussion**; scores do not replace expert judgment:

- **E — Exposure:** 1 = narrow managed source; 2 = multiple internal/partner zones; 3 = broad Internet.
- **L — Likelihood based on evidence:** 1 = difficult or strong controls exist; 2 = unverified/partial controls; 3 = clear weakness or easy abuse in model context.
- **I — Impact:** 1 = limited; 2 = affects one service/data group; 3 = sensitive data, privileged rights, or major business disruption.

Suggested score: `R = E × L × I`, from 1 to 27; used to order work **within the same system**, not treated as an exact probability metric or industry standard.

| Illustrative scenario | E | L | I | R | Handling |
| --- | ---: | ---: | ---: | ---: | --- |
| Confirmed public admin lacking required controls | 3 | 3 | 3 | 27 | Prioritize immediate fix of public path and authentication |
| DB open to legacy test subnet; no evidence of abuse | 2 | 2 | 3 | 12 | Verify connections, remove unneeded rules |
| Webhook lacks evidence of anti-replay checks | 3 | 2 | 2 | 12 | Check design/protocol, add controls if gaps confirmed |
| Public API with OIDC, granular authz, load limits, and logs | 3 | 1 | 2 | 6 | Keep in inventory; review periodically and on changes |

**Proper interpretation:** if it has not been verified whether the admin endpoint is actually reachable from the Internet, do not treat the first scenario as a confirmed incident. Verify evidence before assigning status and urgency. Similarly, a risk score does not indicate whether a specific weakness has been exploited.

### 9.4. Outputs Should Be Actionable to Fix

For each finding, specify *path from source to destination*, conditions needed to cross each boundary, evidence, owner, remediation, closure verification criteria, and review deadline. Example:

```yaml
id: TM-02
asset: order-database
entry_point: tcp/5432
source_scope: legacy-test-subnet
trust_boundary: test-network -> data-network
evidence: security-rule-and-route-reviewed
status: needs-validation
owner: database-and-network-team
mitigation: restrict-access-to-authorized-app-workloads
verification: connection-from-legacy-test-subnet-is-blocked
```

This is an **illustrative template for threat model documentation**, not a runnable configuration; statuses and evidence in a real system must reflect recorded verification results.

## 10. Designing Controls per Boundary

### 10.1. Reduce Unnecessary Exposure

- **Non-public by default:** only open ingress/ports with a clear owner and business purpose; decommission test resources and expired rules.
- **Separate data and management networks:** DBs, caches, metrics, backups, SSH/RDP, and operations dashboards accept connections only from appropriate source scopes.
- **Cover both IPv4 and IPv6:** keep policies, monitoring, and endpoint inventories aligned across both stacks.
- **Manage identities:** MFA for privileged access, service identities, and least privilege for workload-to-workload communication.
- **Control partner paths:** restrict sources where meaningful, verify signatures/mTLS/tokens per integration design; do not rely solely on IP if app-layer spoofing is possible or IPs change.

### 10.2. Protect Services That Must Be Exposed

- **L7:** authentication, per-operation and object-level authorization, input validation, upload restrictions, safe request handling, quotas, and rate limiting.
- **L3/L4:** segmentation, firewalls, ACLs, security groups, route and port limits, DDoS defense, and egress controls where appropriate.
- **Encryption and connection authentication:** valid TLS, server identity verification, consider mTLS/IPsec for flows needing mutual authentication or inter-zone traffic protection.
- **Detection:** gateway and application logs, flow telemetry, alerts on admin access from unusual sources, IDS/IPS at suitable observation points.
- **Operations:** patching, infrastructure-as-code config management, change reviews, exception revocation, backups, and response drills.

**A WAF does not replace business authorization.** A WAF can filter certain HTTP attack patterns, yet cannot inherently know whether user A is authorized to view user B's order. **A VPN does not mean the entire internal network is trusted.** Even after remote access authentication, authorization per application and resource remains necessary. **A firewall does not replace payload encryption**, and IDS/IPS must sit along traffic paths they can observe.

### 10.3. Defend at Multiple Cut Points Along the Attack Path

Suppose a potential attack path is `Internet -> API -> workload -> DB`:

| Cut point | Objective | Verification data |
| --- | --- | --- |
| Edge → API | Expose only intended endpoints, limit load | Gateway/WAF configs, HTTP logs, origin allowlists |
| API → business logic | Prevent privilege bypass across users/objects | Authorization tests, transaction audits |
| Workload → DB | Only needed workloads and ports can connect | Network rules, routes, flow logs, authorized connectivity tests |
| Workload identity → data | Read/write only permitted tables and operations | DB/service account grants, query logs |
| Cross-path monitoring | Detect anomalous behavior, trace root cause | Correlation IDs, flow logs, API logs, alerts |

Layered controls reduce the chance that a single weakness opens the entire attack path.

## 11. Reviewing Outcomes and Completion Criteria

After threat modeling, outputs should be clear enough for network, security, and application teams to execute:

1. **Data flow diagram** showing actors, services, assets, and trust boundaries.
2. **Entry point/exposed service inventory** with source scope, protocol, owner, environment, and evidence.
3. **List of threat hypotheses and attack paths** linked to valuable assets, clearly flagging unverified assumptions.
4. **Prioritized remediation table** based on exposure, abuse likelihood, impact, and business context.
5. **Control plan and acceptance criteria** with owners, verification evidence, and re-verification procedures upon change.

A useful threat model is more than a diagram: it should answer **"If a machine in zone X sends traffic to service Y, where does it travel, where is it authenticated/authorized, and who gets alerted when anomalies occur?"**

## 12. Practice Exercise: Finding Missed Entry Points

**Context.** A cloud-deployed application has a public API behind a load balancer. The admin team uses a VPN. The backend connects to a private database. You receive these notes:

```text
1. Public load balancer: TCP/443 -> backend API.
2. Backend VM: application binds 0.0.0.0:8080.
3. Backend subnet firewall: allows TCP/8080 only from load balancer.
4. Backend VM: has a global IPv6 address; IPv6 firewall not yet checked.
5. /admin shares the same host/API as customer endpoints.
6. Database: TCP/5432 allowed only from backend subnet.
7. A partner webhook uses /events; sender verification method unknown.
```

### Questions

1. List at least **four entry points** or exposure surfaces to include on the diagram. Distinguish them by access source.
2. Is line 2 sufficient to conclude `8080` is exposed to the Internet? Why or why not?
3. Does line 3 guarantee backend IPv6 is protected equivalently to IPv4?
4. Does `/admin` residing on the same host as the public API mean it is protected by the VPN? What else must be checked?
5. If a backend workload is compromised, what additional conditions govern risk to the database?
6. Pick three items to verify first and state the evidence source for each.

### Suggested Answers and Explanations

1. Points worth analyzing include HTTPS via load balancer, `/admin` endpoint, `/events` webhook, internal port `8080`, and backend-to-DB connection; VPN is also an entry point for employees. Each has a different source and trust boundary.
2. **Not sufficient.** Binding `0.0.0.0` only indicates a listener on all suitable local IPv4 addresses. Actual reachability still depends on routes, public addresses, firewalls, proxy/NAT, and platform configs.
3. **No.** You must verify IPv6 addresses, IPv6 filtering policies, and routes to the backend. IPv4 rules do not automatically imply equivalent IPv6 rules.
4. **No.** You must verify whether the gateway/ingress blocks `/admin` from non-VPN sources, then check authentication and admin authorization inside the app. Also check direct origin reachability.
5. Depends on network permissions to the DB, DB credentials held by the workload, read/write scope, secret access, authentication, and query visibility. "DB in private subnet" alone is insufficient to conclude low risk.
6. Example: (a) check backend IPv6 via routes/firewalls and authorized connectivity tests; (b) test `/admin` from outside VPN and inspect gateway configs plus authorization; (c) verify signature mechanism, validity window, anti-replay on `/events`, and webhook logs.

## 13. Pitfalls to Avoid

- **Inventorying only public IPs.** Services in internal subnets, VPNs, partner links, and workload-to-workload paths remain entry points for actors within those source zones.
- **Treating a listening port as already public.** Listeners, routing, firewalls, ingress, and authentication are distinct conditions.
- **Checking only IPv4.** Dual-stack deployments can create separate IPv6 entry paths requiring matching inventory and controls.
- **Assuming WAF/CDN always protects the origin.** If the origin accepts direct connections, edge controls can be bypassed.
- **Treating private subnets or VPNs as absolute trust boundaries.** Internal machines can be compromised; service-level identity and authorization controls remain necessary.
- **Scoring solely by port count.** Asset value, reachability, privilege level, controls, and dependency chains determine risk.
- **Overlooking management, test, and monitoring systems.** These services often hold broad privileges, secrets, or sensitive operational data.
- **Failing to record evidence and check dates.** Exposure shifts with configuration changes, so conclusions must carry scope and timestamp validity.

## 14. Self-Check Before Moving to the Next Topic

1. Is an API reachable only from the application subnet an *exposed service*? For which actors?
2. Why must you verify both routes/firewalls and business authorization for `/admin`?
3. Name at least two ways an origin can be reached outside the designed CDN/WAF path.
4. Describe an attack path from a compromised VPN account to the database; name at least three points to cut the path.
5. When seeing a rule allowing `0.0.0.0/0` to TCP/443, why can you not immediately conclude a critical vulnerability exists?

**Answer guidance:** (1) Yes, for principals inside that subnet or with paths into it; (2) because reaching a service and being authorized to perform an operation are two distinct questions; (3) origin public IP, alternate DNS/hostnames, or misconfigured routes/tunnels/ingress; (4) strong VPN auth, zoning, network path restrictions, app/DB authorization, and monitoring; (5) public HTTPS may be intentional and legitimate—you must evaluate assets, auth, permissions, exposure, config, and evidence of weakness.

### Glossary and Further Reading

- **Data Flow Diagram (DFD):** diagram of actors, processes, data, and paths crossing trust boundaries; used when building a threat model.
- **STRIDE:** question categories covering spoofing, tampering, repudiation, information disclosure, denial of service, and elevation of privilege.
- **OWASP Attack Surface Analysis Cheat Sheet:** approach to viewing and reviewing an application's attack surface.
- **MITRE ATT&CK:** reference techniques such as *Exploit Public-Facing Application* (T1190), *External Remote Services* (T1133), and *Network Service Discovery* (T1046) when framing threat hypotheses; mapping a technique does not equate to evidence of compromise.
- **NIST SP 800-207 — Zero Trust Architecture:** basis for evaluating access by identity, resource, and policy rather than implicit trust from network location.
