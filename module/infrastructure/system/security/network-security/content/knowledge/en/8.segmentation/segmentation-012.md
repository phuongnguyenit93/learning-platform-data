# Bypassing Segmentation via Shared Services: Indirect Access Paths Across Network Zones

## 1. Problem Statement: The Network Is Segmented, So Why Is There Still a Path?

**Network segmentation** divides infrastructure into zones with differing trust levels, roles, or sensitivities; inter-zone connections are governed by firewalls, ACLs, security groups, microsegmentation, access policies, and identities. The aim is to shrink the attack surface, curb *lateral movement*, and reduce blast radius if a device or application is compromised.

However, many systems depend on **shared services**: DNS resolvers, Active Directory / Identity Providers, management servers, proxies, gateways, CI/CD runners, logging systems, backups, artifact registries, message brokers, or monitoring platforms. These services typically accept connections from **multiple segments** or hold permissions to reach multiple segments to fulfill business needs.

Those very legitimate connections can create an **indirect access path** from a low-trust zone to a sensitive zone. If a shared service is compromised, overly permissive, executes unvalidated requests, or holds broad credentials, an attacker can exploit the **intermediary service's privileges** to affect assets the origin was never allowed to reach directly.

> **Core idea:** "Bypassing segmentation via shared services" does not require breaking a firewall. Often every network rule works exactly as configured, yet **the trust relationships and privileges of an intermediary service** open a path overlooked by the segmentation design.

### Short Example

- The **Development** network cannot connect directly to the **Production** database.
- A shared **CI/CD service** accepts requests from Development and deploys software into Production.
- If CI/CD authorization, build approvals, and deployment identities are not isolated, input from Development can impact Production through CI/CD.

This is a **cross-zone trust path** problem spanning network, application, and identity. Direct TCP between Development and Production may still be blocked by the firewall as intended.

Within the network security module, understanding this phenomenon unifies segmentation, firewalls, VPNs, IDS/IPS, DNS, cloud architecture, connection authentication, and threat modeling.

## 2. Foundation: What Boundaries Does Segmentation Protect?

A segment may be defined by VLAN, subnet, VRF, VPC/VNet, security group, namespace, workload group, firewall zone, or identity layer. These concepts **are not equivalent**:

| Mechanism | Primary Function | What to Remember |
|---|---|---|
| **VLAN/subnet** | Groups devices into a link-layer or address domain | Not a complete access control policy alone; still relies on routing and ACLs/firewalls |
| **VRF** | Separates routing tables | Route leaking or approved gateways can interconnect VRFs |
| **Firewall/ACL** | Allows/blocks traffic matching rules | Must evaluate direction, other policies, NAT, stateful connections, and rule order if applicable |
| **Cloud VPC/VNet** | Logical network scope and connected resources | Peering, transit hubs, private endpoints, and shared services build cross-scope links |
| **Security group/NSG** | Filters inbound/outbound resource flows per cloud semantics | Effectiveness depends on platform, attachment relationships, and routing |
| **Microsegmentation** | Applies granular policies between workloads | Requires trustworthy identities/labels and full coverage of workloads, hosts, and services |
| **Zero Trust access** | Makes per-request decisions by identity and context, often per app | Does not completely replace firewalls, path controls, and hardening of intermediary services |

At least three boundary planes should be inspected:

1. **Data plane:** regular application traffic, such as user HTTPS to an API or API connections to a database.
2. **Control/management plane:** permissions to **alter** configurations or control workloads: cloud management, deployment pipelines, Kubernetes API, hypervisors, firewall managers.
3. **Identity/trust plane:** authentication systems, token/certificate issuers, key management, IAM roles, service accounts, group memberships, and authorization policies.

A network can be tightly segmented on the **data plane** while leaving broad permissions open on the **management** or **identity plane**. Assess all three when evaluating risk.

### 2.1. Distinguishing "Reachable," "Permitted to Use," and "Permitted to Control"

For any application, distinguish:

- **Network reachable:** a route and firewall permit packets to reach a listener.
- **Authenticated:** the connection/principal proved an acceptable identity.
- **Authorized:** the identity is permitted to perform a specific operation on a resource.
- **Privileged control:** the identity can configure, update, execute jobs, or grant privileges to other components.

A shared service may **accept** requests from a low-trust network while holding **its own privileges** to write data or deploy into a sensitive network. Being able to send a request to the service **does not automatically** convert into control over its downstream targets; risk emerges when the service lacks authorization checks, processes dangerous input, holds over-scoped rights, or gets compromised.

## 3. Modeling Indirect Access Paths via Shared Services

Consider three zones:

```mermaid
flowchart LR
    subgraph LOW["Low-Trust Zone: Dev/Guest"]
      D[Dev workstation or workload]
    end
    subgraph SHARED["Shared Services Zone"]
      S[Shared service]
      I[Identity / secrets / management]
    end
    subgraph HIGH["Sensitive Zone: Production"]
      A[Production application]
      B[(Database)]
    end
    D -- "permitted to call shared service API" --> S
    D -. "direct connection blocked" .-> B
    S -- "granted connection/authorization" --> A
    S -. "may use admin identity" .-> I
    I -- "config or auth rights" --> A
    A --> B
```

As a graph:

```text
Dev --(allowed to call service)--> Shared
Shared --(allowed to act on Prod)--> Production
Dev --(directly blocked)-------X-----> Production
```

This is a **two-hop path requiring inspection**, not automatic proof that Dev can access Production. For a Dev request to trigger an action in Production, at least one condition must hold:

- The shared service exposes a legitimate capability that **impacts Production** without tightly restricting callers.
- The shared service is compromised, letting the actor abuse the service's own outbound paths and privileges.
- An **identity/secret/token** authorized for Production leaks, is misassigned, or is used outside its intended context.
- Authorization, forwarding, routing, workload identity, or pipeline configurations create **unintended transitive authority**.

If a shared service is strictly a standard DNS resolver answering DNS queries with no application-proxying capability, simply letting Dev query DNS **does not give Dev a TCP path to Production**. Evaluate the actual capabilities of each shared service type.

## 4. Shared Service Types That Commonly Introduce Cross-Segment Risk

| Shared Service | Why Multiple Zones Access It | Risk Paths to Model | Key Controls |
|---|---|---|---|
| **DNS resolver/forwarder** | Resolves internal and Internet names | Exposes internal naming topology, wrong zone scoping, broad forwarding; DNS can become an unintended data channel if policy allows | Split scopes/zones, control resolvers and DNS egress, monitor queries |
| **Active Directory/IdP/LDAP** | Central auth, groups, Kerberos/OIDC | One zone's identities/group rights accepted outside intended zone | Tiered administration, conditional access, harden controllers, audit changes |
| **PKI/CA or secret manager** | Issues certs, credentials, secrets to workloads | Mis-issues identities/keys to low-trust workloads, broad roles | Issuance policies, host attestation, secret scoping, rotation, auditing |
| **Jump server/bastion/remote mgmt** | Administers servers across networks | Unsuitable users or hosts control machines in higher-trust zones | MFA, JIT/JEA, target-scoped policies, session logs, separate bastions |
| **Forward proxy/API gateway** | Reaches services or Internet via a shared point | Proxy permits reaching unlisted internal targets, SSRF in shared apps, lost source identity | App-scoped allowlists, auth, block sensitive targets, egress policy |
| **CI/CD runner / artifact registry** | Builds and deploys to multiple environments | Jobs from low-trust branches access Production deploy credentials | Dedicated runners, protected environments, signed artifacts, isolated secrets |
| **Shared backup/restore and storage** | Backs up/restores multiple zones | One identity can read or overwrite backups across tiers | Per-tenant roles, immutable backups, restore approvals, monitoring |
| **Monitoring/SIEM/EDR management** | Collects telemetry and manages agents | Management console/agents hold high privilege across zones; unisolated log pipelines | Separate read vs. control rights, lock down agent mgmt, tenant permissions |
| **Message broker, queue, event bus** | Decouples services without direct calls | Unauthorized producer injects commands/inputs to sensitive consumers | Topic/queue authz, producer auth, schema validation |
| **Cloud shared VPC/Transit/Hub** | Central routing, DNS, firewalls, NAT | Broad peering/transit routes and policies, route leaks | Control routes/attachments, separate accounts, flow-based policies |
| **Kubernetes shared cluster/control plane** | Hosts multi-team workloads, DNS, ingress, APIs | Namespace/RBAC rights, service accounts, nodes, or control plane crossing pod policy | NetworkPolicy, RBAC, admission, separate tenants/clusters when needed |

**Important:** having a shared service is not inherently bad design. It is often a practical way to eliminate operational duplication. Risk depends on **which clients may call it, what actions it can perform, under which identity, and which assets it can reach**.

## 5. Example 1 — Shared Jump Host for Dev and Production

### 5.1. Risky Design

An organization uses one admin bastion to reach both environments:

```text
User/Dev network ──(SSH or RDP over VPN)──> Shared bastion
                                                  ├──> Dev servers
                                                  └──> Production servers

User/Dev network ───────────────X──────────────> Production servers
```

The firewall permits Production servers to accept management connections only from the **bastion**. At the network level, the segmentation rule works as intended. Yet if the bastion grants Production sessions to too many user groups, caches unprotected credentials, or fails to isolate sessions, effective access boundaries depend heavily on the bastion.

### 5.2. Threat Model

| Element | Content |
|---|---|
| Critical asset | Administrative control of Production servers and the data they process |
| Entry point | VPN/ZTNA/bastion from user network |
| Bridge path | user → bastion → Production server |
| Trust assumptions to verify | Bastion authenticates identity, binds rights per target, and isolates sessions from each other |
| Potential impact | Unintended admin access, lateral movement, service outage |
| Defenses | Tiered bastions, MFA, scoped privileged access, JIT, appropriate session recording |
| Evidence | Entitlement lists, access grant logs, per-target sessions, authorized unauthorized-access tests |

**Better approach:** administer Production through a **dedicated** bastion or PAM system; allow sessions only for verified identities granted specific targets and time windows. Separate Production admin accounts from daily user accounts, disable unneeded file transfers/clipboards, and log critical admin events.

Do not merely update the firewall from "bastion → Production" to a new IP without reviewing **who can ask the bastion to open a session**. Real privilege comes from combining network allow with bastion authorization.

## 6. Example 2 — Shared CI/CD and Deployment Services

### 6.1. Why CI/CD Bridges Multiple Zones

Build and deployment platforms pull source from dev repositories, receive webhooks, fetch packages from artifact registries, and deploy across environments. Consequently, they may hold **tokens**, cloud permissions, or machine identities capable of modifying Production.

```mermaid
flowchart LR
    subgraph DEV["Development"]
      C[Source repository / pull request]
    end
    subgraph CICD["Shared build environment"]
      P[CI service]
      R[Build runner]
      G[Artifact registry]
    end
    subgraph PROD["Production"]
      K[Deployment controller]
      W[Production workloads]
    end
    C --> P
    P --> R
    R --> G
    G --> K
    K --> W
    R -. "deployment privilege path to control" .-> K
```

A properly designed pipeline serves as an **approved path** from Development to Production. Problems arise when untrusted-branch jobs run on runners holding Production secrets, unapproved contributors can trigger deploys, or unverified artifacts get deployed.

### 6.2. Separating by Trust Level

- Use **separate runners and credentials** for jobs processing untrusted input vs. Production deployment jobs.
- Never expose Production secrets to branch, pull-request, or workspace jobs modifiable by lower-trust actors.
- Scope deployment rights on **machine identities** to a specific project, environment, and task; prefer short-lived credentials where supported.
- Use **protected environments**, requiring reviews and branch/tag conditions for Production releases.
- Control artifacts: store provenance, use checksums/signatures, and separate publish vs. promote rights.
- Record **who approved, which artifact deployed, and which runner/identity executed** to spot tampering.

Even if Development subnets have zero route to Production, **CI/CD privileges must be threat-modeled as a cross-zone management flow**.

## 7. Example 3 — DNS, Proxies, and Intermediaries with Egress Rights

### 7.1. Shared DNS Does Not Automatically Break Segmentation

Multiple VPCs/VLANs often query the same DNS resolver for hostnames, cloud services, or internal zones. Letting a low-trust client query a resolver is **different** from letting it connect directly to returned IPs. Firewalls/routes still govern application flows.

Yet DNS introduces distinct risks:

- **Exposing internal naming topology:** overly broad responses leak sensitive hostnames and service names.
- **Overly broad DNS update rights:** low-trust workloads may alter name records serving critical zones if write access is weak.
- **Compromised or mismanaged resolvers/forwarders:** alters resolution, misdirects traffic, or creates a single point of failure.
- **DNS communication channels:** when DNS egress is unmanaged, unusual query traffic can serve as a data channel; govern by policy and inspect signals rather than assuming every TXT query is malicious.

Controls: scope zone and dynamic-update permissions, restrict which clients can query resolvers, log appropriately, and evaluate split-horizon DNS, forwarding, DNS egress, and operational ownership. With DNSSEC, remember it authenticates DNS data per design—it **does not replace** segmentation or internal query authorization.

### 7.2. Proxies Able to Reach Many Destinations

Consider this pattern:

```text
Untrusted client → Shared HTTP proxy → Internal API
Untrusted client ─────────X──────────→ Internal API
```

If the proxy honors requests targeting internal endpoints the client cannot call directly, it undermines application-tier segmentation. When a server app lets users supply arbitrary target URLs, this also relates to **SSRF (Server-Side Request Forgery)**.

Defenses must reside on the proxy/application itself:

1. Authenticate callers and enforce permissions **by target and operation**, not merely "allowed to call the proxy."
2. Restrict destination targets by approved hostnames/addresses/services; account for DNS resolution, redirects, and every protocol the proxy actually supports.
3. Block paths to management endpoints, metadata services, loopback, or networks that workload should never reach by design.
4. Scope outbound identities; never reuse one broad credential for all clients.
5. Log **original principal**, requested destination, policy decision, and effective connected destination, while protecting sensitive data.

**Note:** DNS-name allowlists can face shifting DNS mappings; enforce verification/revalidation matching proxy behavior and app needs. Relying solely on a blocklist of select IPs is insufficient for a proxy allowed to target arbitrary hosts.

## 8. Example 4 — Shared Identity Providers, Directories, and Secrets Systems

### 8.1. Identity Boundaries Matter as Much as IP Boundaries

An Active Directory, IdP, or IAM system serving both Dev and Production manages accounts, groups, login rights, service accounts, and certificates for both sides. If a lower-tier user group receives a role with Production admin rights, IP segmentation cannot prevent **legitimate use of an over-privileged identity** over an allowed admin channel.

Questions to ask:

- Are there **separate admin accounts and roles** for sensitive systems?
- Can a credential used in Development be accepted on Production machines?
- Which services can mint/issue tokens, add group members, or edit Production policies?
- Do CA/secret managers enforce per-environment issuance, read, rotation, and revocation rules?
- Are device checks, MFA, session lifetimes, and periodic entitlement reviews enforced?

### 8.2. Shared Secrets Are Hidden Bridges

Suppose a central config store serves both Dev and Prod. If a Dev workload's service account can read a secret holding Prod DB credentials, an actor with Dev access can try using that credential over an **alternate permitted connection**. Blocking direct Dev → DB at the firewall reduces risk, yet cannot fully protect a mis-scoped credential.

Control by combining **least-privilege IAM, workload identity binding, per-environment secret isolation, secret-read monitoring, and credential rotation**. Never store the same admin password across multiple trust zones.

### 8.3. AD, PKI, and Identity Infrastructure Are Critical Assets

Identity services spanning zones carry a massive **blast radius** if broken or compromised. Isolate privileged administration, enforce tier separation, protect communication channels, plan resilience, and prioritize alerting on group edits, certificate issuance, policy changes, trusts, and new service principals.

## 9. Example 5 — Message Brokers, Log Pipelines, and Backups

Cross-zone impact does not require a TCP session from a low network to a high network. **Data or commands** can travel through shared platforms.

### 9.1. Message Brokers and Queues

Suppose a queue receives messages from Development and is processed by a consumer holding Production privileges. If the consumer assumes every queued message is trusted, an untrusted message can drive Production actions even though Development has no direct route to Production servers.

Control via **producer identity, topic/queue authorization, schema validation, event provenance, idempotency, safeguards on high-impact tasks, and consumer privileges**. Split queues by trust tier when business needs do not require sharing.

### 9.2. Logging/Monitoring and Control Planes

A log collector may **ingest data** from multiple zones without granting log senders control over machines elsewhere. Risk spikes when the same platform supports **remote commands**, agent deployment, config pushes, or dashboards lacking per-environment authorization.

Clearly separate **ingest-only telemetry** from **agent management**, restrict collector-to-host paths, guard keys/credentials, prevent log source spoofing, and protect sensitive log contents. An account permitted to view Dev logs must never issue commands to Production agents.

### 9.3. Backups and Restores

Backup services read or write data across multiple zones and maintain central copies. If shared credentials or restore controllers hold wide privileges, an incident in a low-trust zone can endanger critical zones.

Solution: grant separate **read/write/restore permissions**, isolate tenants and repositories, require approvals for Production restores, maintain immutable or air-gapped copies where suitable, run restore drills, and monitor deletions or retention changes.

## 10. Cloud and Kubernetes: Shared Services Across Accounts, VPCs, or Namespaces

### 10.1. AWS: Shared Services VPCs and Cross-Account Rights

A cloud architecture may host DNS, proxies, firewalls, VPNs, or admin tools in a **shared services VPC**, linked to other VPCs via Transit Gateway, peering, or equivalents. Inspect:

- **Route tables and attachments:** which paths are actually advertised/permitted between VPCs and accounts?
- **Security groups/NACLs/firewalls:** which rules apply at origin, intermediary, and destination?
- **Identity:** which IAM roles can assume cross-account roles or edit network policies?
- **Shared resources:** who can use DNS resolver rules, RAM shares, endpoint services, and private links?
- **Logging:** do VPC Flow Logs, CloudTrail, and shared service logs cover all paths needing visibility?

Never assume VPC peering or Transit Gateway allows all traffic automatically; conversely, never assume VPCs are fully independent if routes, intermediaries, or IAM roles enable cross-account flows.

### 10.2. Azure: Hub–Spoke, Shared Gateways, and Central Governance

In a **hub–spoke** design, the hub typically houses VPN gateways, Azure Firewall, DNS/private resolvers, Bastion, and central admin tools, while spokes run workloads of varying trust levels.

Review **VNet peering, UDRs/effective routes, NSGs, Azure Firewall policies, Private Endpoints, Azure RBAC, and admin identities**. Giving a hub paths to multiple spokes does not mean spoke A users should call spoke B services; enforce controls **at the hub and at target resources**.

### 10.3. Google Cloud: Shared VPC and Service Projects

**Shared VPC** lets multiple service projects consume networking owned by a host project. Network paths may be shared even when applications belong to different projects and operations teams.

Evaluate **IAM roles in host/service projects, VPC firewall policies, service accounts, routes, Cloud NAT/Load Balancing, Private Service Connect, and hybrid links**. Project trust depends on both network policy and permissions to provision, deploy, and manage services.

### 10.4. Kubernetes: DNS, Ingress, Service Mesh, and Control Plane

Inside a cluster, pods across namespaces commonly share CoreDNS, ingress controllers, the control plane, nodes, and monitoring. **Namespaces do not build a complete network barrier**. Kubernetes NetworkPolicy works only when enforced by the CNI, and **multiple NetworkPolicies union allow permissions** on a pod.

Defenses include:

- Apply **default deny ingress/egress** to appropriate namespaces/workloads, then grant needed flows.
- Allow DNS only to **approved resolvers**, avoiding broad egress just for name lookup.
- Protect the Kubernetes API with **RBAC**, least-privilege service accounts, admission policies, and separation of differing trust workloads.
- For ingress/service meshes, verify gateway rights, mTLS, and service-identity authorization policies.
- Never assume standard NetworkPolicy covers `hostNetwork`/node traffic, the control plane, or special endpoints; reconcile against CNI and actual topology.

Where tenants require strict isolation, **separate clusters or control planes** may be necessary instead of relying solely on namespaces and labels.

## 11. Threat Modeling: From Network Diagrams to Trust Paths

In **STRIDE**, shared-service segmentation bypass risks relate to:

| STRIDE Category | Typical Questions |
|---|---|
| **Spoofing** | Does the shared service distinguish machine/user identities across zones? Can client or workload identities be forged? |
| **Tampering** | Can low-zone users alter artifacts, configs, DNS, or messages trusted by high-zone services? |
| **Repudiation** | Are logs sufficient to attribute actions through a proxy/runner/bastion back to the original identity and request? |
| **Information Disclosure** | Can the shared service return sensitive data, logs, secrets, or metadata to an unauthorized zone? |
| **Denial of Service** | Can one zone exhaust shared DNS, IdP, proxy, queue, or pipeline capacity, disrupting other zones? |
| **Elevation of Privilege** | Can a low-privilege client induce the shared service to execute operations using privileges above the client's rights? |

### 11.1. Drawing Conditional Path Graphs

For each edge between components, record:

```text
source → destination
  network: route / zone / port / protocol / enforcement point
  caller: user, service account, or workload identity
  API capability: read, query, deploy, execute, write, administer
  authorization: policy enforced at receiving service
  downstream identity: which identity does the service use on subsequent calls?
  controls: approval, MFA, mTLS, validation, limits, logs
```

**Network paths A→S and S→B do not prove A→B holds application authorization.** Determine whether A's request can cause S to act on B, what authorization protects that action, and what identity is logged. Edge labels in path analysis must capture both **network capability** and **business capability**.

### 11.2. Example Threat Model Table

| Item | Hypothetical Example |
|---|---|
| Asset to protect | Production orders database |
| Low-trust zone | Development and CI jobs processing unreviewed code |
| Shared service | CI/CD controller, runners, artifact registry |
| Permitted path | Dev submits jobs; deployment controller fetches artifacts and deploys to Prod |
| Risky assumption | Low-trust jobs can read deploy secrets or push unapproved artifacts into Prod |
| Impact | Altered app code, corrupted orders, outage, or data exposure |
| Desired controls | Separate runners and credentials, protected promotion, reviews, artifact provenance, audit logs |
| Verification evidence | Runner/service account privileges, job and env configs, deploy history, authorized policy tests |
| Residual risk | Compromised approved principal, misconfiguration, or shared-service outage |

In network threat modeling, specify **TLS termination points, proxy placements, which networks allow which flows, and connection auth rules**. TLS protects payloads and identities per configuration; it **does not automatically limit** the actions of an already-authenticated CI runner or proxy.

## 12. Defensive Design: Keeping Shared Benefits While Limiting Blast Radius

Good segmentation does not require duplicating every application everywhere. The goal is to **constrain the privileges and behavior of shared services** so compromising one zone does not easily topple others.

### 12.1. Separating Services by Trust Tier

Instead of one all-powerful shared service, you can:

- Use **separate bastions** for Production administration.
- Separate **CI runners/credentials** for untrusted branches vs. approved release pipelines.
- Use **separate queues/topics** by environment and business domain.
- Scope **secret scopes, CA enrollment policies, IAM roles, workspaces, storage, and backups** by sensitivity.
- For high isolation needs, deploy **separate accounts/subscriptions/projects/clusters** and restrict inter-zone links.

Balance management overhead, resilience, and risk. Duplicating service instances while keeping one shared **super-admin privilege** or reused secret still preserves bridge risk.

### 12.2. Per-Function and Per-Target Authorization

For example, a proxy accepting traffic from two zones must enforce:

- Zone A clients reach only approved Zone A services.
- Zone B clients reach only approved Zone B services.
- Admin operations require authorized roles with strong auth and auditing.
- Deny privileged or unlisted destinations even if low-level routes can reach them.

Likewise, a CI/CD service should authorize **by repo/branch, environment, approver, runner identity, and task type**, rather than handing every job a shared Production-modifying credential.

### 12.3. Bidirectional Network Controls and Application Layer

| Layer | Defense Measure | Effect |
|---|---|---|
| **Routing / network** | Explicitly designed routes/VRFs/VPCs, default-deny firewalls where suited | Prevents unneeded direct cross-zone links |
| **Shared service ingress** | Only valid sources to exact API/port, authenticate clients | Shrinks attack surface on intermediary service |
| **Shared service egress** | Restrict targets/ports/functions needed, separate service identities | Limits intermediary from acting on unrelated assets |
| **Application authorization** | Check permissions by principal, action, resource, tenant, environment | Blocks unintended transitive authorization |
| **Identity / privileged access** | Least privilege, JIT, MFA where appropriate, short-lived tokens | Reduces impact of leaked credentials |
| **Supply chain** | Harden builds/runners, verify artifacts, gate promotions | Prevents propagation through pipelines |
| **Observability** | Logs by identity and target, flow metadata, anomaly alerts | Exposes real paths and incidents |
| **Resilience** | Quotas, rate limits, resource separation, DR plans | Curbs cross-zone DoS through shared services |

Blocking all inter-zone traffic is impossible for systems that must exchange data. Instead, every accepted flow needs an **owner, business purpose, scope, identity, access conditions, review date, and verification evidence**.

## 13. Reference Design for Production, Development, and Shared Services

The diagram below is an **illustrative defensive design**, adaptable to specific technologies and operational needs:

```mermaid
flowchart TB
  subgraph LOW["Development / Low Trust"]
    DEV[Dev workloads]
  end
  subgraph SHARED["Scoped Shared Services"]
    DNS[Policy-governed resolver]
    LOG[Telemetry ingest-only]
    REPO[Source / artifact registry]
    ADMIN[Prod privileged access gateway]
    CICD[Protected Prod deployment controller]
  end
  subgraph HIGH["Production / Sensitive"]
    APP[Prod API]
    DB[(Prod DB)]
  end
  DEV -->|"DNS: only allowed queries"| DNS
  DEV -->|"send telemetry"| LOG
  DEV -->|"contribute code/artifacts"| REPO
  REPO -->|"verified and approved artifacts"| CICD
  CICD -->|"Prod-only deploy identity"| APP
  ADMIN -->|"JIT per-host privileges"| APP
  APP -->|"mTLS + dedicated DB rights"| DB
  DEV -. "no direct path" .-> DB
  DEV -. "cannot call Prod admin" .-> ADMIN
```

Key characteristics:

1. DNS and logging perform **narrow functions** with zero implicit command-execution rights over Production.
2. **Development → Production** promotion passes through source, artifact, and approval gates—never opening Dev → Prod simply because "CI/CD needs access."
3. Production administration uses a **separate gateway**, strong authentication, short-lived privileges, and auditing.
4. Production apps connect to the DB using dedicated **identities and policies**, never Dev secrets.
5. Shared service egress is narrowed; administration of shared systems itself is tiered.
6. Every rule or permission has an owner and review cycle; temporary exceptions carry expirations.

A diagram does not prove deployed configs are safe; effectiveness depends on **actual rules, IAM rights, how services process requests, and testing**.

## 14. Monitoring to Detect Bridged Access Paths

Routing through shared services complicates tracing: Production firewalls may see only the **proxy or bastion IP**, while the original identity and intent live in the intermediary's logs.

### 14.1. Correlating Telemetry Sources

| Source | What to Record | Questions Answered |
|---|---|---|
| Firewalls / routers / cloud flow logs | source, dest, port, bytes, accept/deny, timestamp | Which connections crossed enforcement points? |
| Shared proxies / gateways | original principal, requested destination, action, policy decision | **Who** asked the proxy to do what, and why was it allowed/denied? |
| Bastion / PAM | identity, target host, session, granted rights, time window | Who used cross-zone admin paths? |
| CI/CD | trigger, commit, branch, runner, artifact, permissions, approval, deploy target | Did Dev→Prod follow the full approval chain? |
| IdP / IAM / PKI / secrets | token issuance, assume role, group edits, cert issuance, secret reads | Who received which rights, and when? |
| DNS | client, queried name, response, policy decision per privacy rules | Which internal names were queried abnormally? |
| Queues / brokers | producer, topic, consumer, action, authorization failures | Which data/commands crossed from which zone to which? |
| Application / DB audits | action, authenticated principal, resource, request/correlation ID | Was the action authorized at the destination? |

Never assume every platform logs identically; **flow logs rarely know usernames or rule IDs**, while access logs may miss network details. Synchronize clocks and pass correlation/request IDs where supported to stitch events across layers.

### 14.2. Defensive Indicator Patterns

- A **Dev identity** appears in a Production deployment request flow lacking proper approvals.
- A shared proxy begins contacting **new targets/management endpoints** outside approved allowlists.
- A bastion reaches Production hosts outside maintenance windows or from unusual user groups.
- A telemetry service account exhibits new behavior like **altering agent configs** or touching unrelated assets.
- Sharp spikes in DNS queries for sensitive zones, or logs showing clients attempting unapproved resolvers.
- A shared queue gains a new producer or modified publish rights on a topic with Production consumers.
- Deployment credentials used from a runner/location violating policy.

These are **investigation hypotheses**, not standalone proof of compromise. Legitimate infrastructure updates can introduce new traffic. Cross-check alerts against tickets, approved changes, baselines, and business impact.

### 14.3. IDS/IPS When Traffic Is Encrypted

TLS/mTLS protects payloads and connection identities per config. Inline IDS/IPS often observe only metadata when payloads are encrypted, missing the business semantics of proxy or CI/CD actions. Detecting shared-service privilege abuse requires **logs at TLS termination, authorization decisions, and destination actions**.

TLS inspection/decryption, if deployed, requires proper authorization and data-protection policies. It is an architectural option with distinct costs and risks, not a mandatory prerequisite for every monitoring plan.

## 15. Verifying Segmentation Effectiveness in Practice

**A firewall policy file is not sufficient proof** that low-trust zones are isolated. Verification must test **direct flows** and **intermediary service behavior**, executed within authorized scope under change plans.

### 15.1. Verification Questions

1. **Direct access:** can network/zone A connect directly to sensitive addresses and ports in zone B?
2. **Shared-service ingress:** which APIs/functions of S can principals in A invoke?
3. **Shared-service egress:** over which routes/ports can S reach B, and is it scoped by client/tenant?
4. **Delegation:** can A instruct S to act on B? If so, is it properly scoped, approved, and identity-bound?
5. **Identity:** which resources in B can S's service credentials/roles access? Can they alter policies or escalate privileges?
6. **Observability:** when a valid action occurs, can systems trace **original caller → shared service → destination**?
7. **Failure behavior:** if S breaks, disconnects, or loses tokens, which flows fail? Does policy fail closed as expected?

### 15.2. Illustrative Verification Matrix

| Source | Intermediary Service | Destination / Action | Expected | Evidence |
|---|---|---|---|---|
| Dev workload | None | Prod DB TCP/5432 | **Deny** | route/policy and positive control test results |
| Dev workload | DNS resolver | Query permitted record | **Allow** | resolver access log and query response |
| Dev workload | Prod Bastion | Open admin session | **Deny** | IdP/PAM policy and access log |
| Dev pipeline | Protected deploy controller | Deploy to Prod without approval | **Deny** | pipeline policy, rejected event |
| Approved release pipeline | Protected deploy controller | Deploy verified artifact | **Allow** | approval + artifact ID + deployment audit |
| Prod API | None | Prod DB with scoped rights | **Allow** | flow and DB audit |
| Dev workload | Shared proxy | Internal target outside allowlist | **Deny** | proxy policy log and verified block |

Endpoints/ports in the table are **examples**, not verified paths of a live system. Design tests so they **do not execute destructive admin actions or read live sensitive data** unnecessarily: use test accounts, sample assets, and policy simulation where appropriate.

### 15.3. Distinguishing Three Evidence Layers

- **Configuration evidence:** rules, routes, permissions, service policies, and IaC sources.
- **Behavior evidence:** results of authorized connectivity/request probes, access/deny logs, flow logs.
- **Business authorization evidence:** owners, tickets, approvals, time-bound exceptions, and rationale for paths.

A logged network allow **does not prove** business operations succeed at the target. A rejected test request **does not automatically prove every other method, user, and path is blocked**. Build tests covering diverse trust boundaries and privilege levels.

### 15.4. Checking Drift and Changes

After changes to VPC peering, Wi-Fi/VLANs, routes, security groups, Kubernetes NetworkPolicies, IAM roles, CI/CD runners, or proxy rules, re-run affected tests. Compare **desired state (IaC/policy registry)** vs. **effective state (running config/control plane)** vs. **observed behavior**; all three can diverge.

## 16. Incident Response When Shared Service Abuse Is Suspected

If monitoring flags unusual sensitive-zone access from a shared service, respond according to incident plans and actual impact:

1. **Confirm scope:** which service, identity, endpoint, and recent changes surround the anomaly? Distinguish valid changes from abuse indicators.
2. **Map blast radius:** use route and permission graphs to list every asset the service can touch, including management and identity planes.
3. **Contain under authorized procedures:** restrict risky roles, tokens, outbound links, or features; avoid cutting off all DNS/IdP before assessing wider outages.
4. **Preserve evidence:** retain audit logs, CI job/deploy histories, policy diffs, session logs, and flow metadata per policy.
5. **Recover safely:** rotate credentials, review entitlements, deploy verified configs, and test legitimate service paths.
6. **Post-incident review:** determine how the shared service achieved unintended impact; tighten permissions, trust boundaries, alerts, and regression tests.

Never assume "only one host was affected" when that host is a **bastion, IdP, CI/CD controller, or secrets service** serving multiple environments. Scope investigations by **effective privileges and connectivity**, including downstream services.

## 17. Metrics and Design Acceptance Criteria

A sustainable segmentation program measures both **accurate blocking** and **preserved legitimate flows**.

| Metric | Meaning | How Used |
|---|---|---|
| **Cross-zone flow coverage** | % of cross-zone flows with owners, purposes, and approved policies | Prioritizes investigating undocumented paths |
| **Shared-service privilege scope** | Count of sensitive zones/targets and actions permitted per S identity | Spots services with excessive blast radius |
| **Denied-path test pass rate** | % of prohibited-path tests actually denied | Measures segmentation enforcement |
| **Allowed-path SLO** | Legitimate connections/tasks meeting latency and success targets | Prevents false blocks and outages |
| **Identity attribution coverage** | % of actions traceable from original principal through service to target | Improves investigation fidelity |
| **Cross-tier exception age** | Age and review status of exception allows | Eliminates permanent temporary rules |
| **Policy drift detection time** | Time to detect new routes/roles/policies diverging from baseline | Shrinks exposure windows |
| **Time to revoke shared privilege** | Time to strip sensitive rights once no longer needed | Evaluates IAM and network change velocity |

Do not optimize solely for "number of deny rules." Few rules with overly broad shared admin rights remain high risk; thousands of granular rules with no owners quickly drift out of sync.

### Short Risk Description Template

```text
Asset:                Production payment service
Trust boundary:       Development → Shared CI/CD → Production
Entry point:          CI job triggered from Dev
Shared capability:    Build, publish artifact, deploy
Risk hypothesis:      Unapproved job uses Prod deployment identity
Required controls:    Runner/secret separation, protected promotion,
                      scoped identity, approval, and audit log
Verification:         Unauthorized job cannot deploy;
                      approved release works and is traceable
Owner:                Platform + Application Security
Residual risk:        Compromise of approved deployment principal
Review trigger:       New runner, credential, repository, or deployment target
```

## 18. Common Misconceptions

1. **"Firewalls block Dev→Prod, so no path exists from Dev to Prod."** **Application/identity paths** can still run via CI/CD, proxies, bastions, or message brokers.
2. **"Every shared service causes a bypass."** Only when the service's capabilities, privileges, or configs permit unintended impact. Normal DNS resolvers do not forward DB sessions.
3. **"Having route A→S→B means A can access B."** Check whether S performs actions on behalf of A and whether authorization allows it.
4. **"mTLS is enough."** mTLS authenticates connections and protects payloads, yet resource operations still depend on authorization.
5. **"Only inbound filtering on sensitive zones matters."** If a shared service elsewhere has wide egress and high-privilege identities, that path still matters.
6. **"Kubernetes namespaces isolate all pods automatically."** NetworkPolicy/CNI, RBAC, ingress, and shared components dictate actual boundaries.
7. **"Private IPs cannot be reached from other zones."** VPNs, peering, proxies, load balancers, hubs, shared VPCs, or the control plane can provide paths.
8. **"Looking only at flow logs is enough."** Flows through proxies/runners show only intermediary IPs; identity and action logs are needed too.
9. **"Logging services are read-only so they carry no risk."** Some platforms include remote agent management, secrets, or configuration privileges.
10. **"Adding another subnet means we're done."** Verify **effective paths**, identities, service policies, and test real use cases.

## 19. Comprehensive Practice Scenario

**Hypothetical scenario:** an enterprise has three zones: **Office/Dev**, **Shared Services**, and **Production**. Firewalls block Office/Dev from connecting directly to the Production DB subnet. Shared Services hosts DNS, IdP, a proxy, and CI/CD. Auditors discover Dev can trigger jobs on CI/CD while the same platform holds deployment rights into Production.

### Problem

Assess whether this constitutes a **segmentation bypass risk** and design mitigations without breaking legitimate release workflows.

**Step 1 — Map flows and identify privileges:** What kinds of jobs can Dev submit? Which runners execute them? Which secrets can runners and deployment controllers read? Do they hold rights to modify Production workloads, cloud policies, or DBs?

**Step 2 — Form hypotheses:** An untrusted job might reach Production credentials, or a Dev user might trigger a deployment lacking approval. Do not declare this exploited solely because CI/CD has a route to Production.

**Step 3 — Assess current enforcement:** Inspect pipeline configs, protected environments, per-repo/branch permissions, IAM roles, artifact registries, and deployment logs. Cross-check firewall/flow logs to confirm network paths.

**Step 4 — Propose changes:** Separate runners/secrets, deploy only from vetted artifacts, scope service rights per environment, require policy approvals, and restrict egress toward Production targets.

**Step 5 — Verify with authorized tests:** An ineligible test pipeline **cannot** deploy to a sample Production asset; an approved pipeline deploys to the test target with every step audited.

**Step 6 — Sustain:** Assign an owner for the Dev→CI→Prod flow, a review schedule, and triggers whenever runners are added, IAM roles change, repos are created, or deployment targets expand.

### Self-Check Questions

1. Why do **DNS queries to a shared resolver** and **HTTP proxy forwarding to an internal API** carry different segmentation implications?
2. If a bastion enforces MFA yet every internal account holds Production access, which layer has the flaw?
3. A service account in Shared can read secrets in both Dev and Prod. What must be inspected beyond firewalls?
4. In Kubernetes, why might deleting one allow NetworkPolicy fail to stop a connection?
5. Production firewall logs show only the proxy IP. How do you tie a request back to the original client identity?
6. When shared DNS/IdP fails, why can multiple isolated segments lose service simultaneously even without direct data paths between them?

**Design exercise:** build a table of at least 5 shared services for an environment with guest network, Dev, QA, and Production. For each service, record **allowed callers, permitted actions, outbound rights, downstream identity used, trust boundaries, enforcement points, logs, and recovery plans**. Identify the two highest-risk bridging flows and propose both **permitted** and **denied** test cases.

## 20. Summary

**Segmentation** limits connection paths and blast radius across zones. **Shared services** deliver essential capabilities to multiple zones, yet simultaneously can form **intermediary paths for data, administrative actions, or identity privileges**. Segmentation bypass risks typically appear when an intermediary holds broad rights, executes requests from low-trust zones without matching authorization, or route/firewall/IAM policies are evaluated in silos.

To defend effectively, analyze **trust flow graphs** across data, management, and identity planes; scope privileges of shared DNS, proxies, bastions, IdPs, CI/CD, queues, monitoring, backups, and cloud services; deploy identity-aware monitoring; and verify both **prohibited paths** and **legitimate business flows**. This ties segmentation, firewalls, VPNs, connection authentication, IDS/IPS, and threat modeling into a sustainable network security architecture.

**Further Reading:** NIST SP 800-207 (*Zero Trust Architecture*); NIST SP 800-41 Rev.1 (*Guidelines on Firewalls and Firewall Policy*); NIST SP 800-53 Rev.5 (especially SC-7 *Boundary Protection*, AC-6 *Least Privilege*); MITRE ATT&CK – *Lateral Movement* (TA0008); Kubernetes documentation – *Network Policies*; official documentation on AWS VPC/Transit Gateway, Azure hub–spoke networking, and Google Cloud Shared VPC.
