# Micro-segmentation in Zero Trust: Constraining Lateral Movement Paths and Proving Control Effectiveness

## 1. The problem: a single breached workload must not unlock the entire system

A cloud-hosted HR SaaS system runs a web frontend, APIs, a payroll service, databases, a message broker, an analytics platform, and a backup store. All services sit in a private network. If an API is exploited, an attacker can attempt to reach remaining services: scanning database ports, calling admin endpoints, accessing queues, or exfiltrating data externally. **A private subnet does not automatically restrict internal connection paths**. What matters is where a breached workload can connect and what actions it can execute after gaining a foothold.

**Micro-segmentation** is the practice of dividing an environment into granular access boundaries by application, workload, role, resource, or trust label, and **permitting only genuinely necessary flows**. Instead of trusting every host inside a VLAN/VPC/namespace, policy can dictate: frontend calls APIs only, `payroll-api` calls `payroll-db` only on the right port, analytics cannot reach the payroll database directly, and ordinary workloads cannot open connections to the management plane.

In the **Zero Trust assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, micro-segmentation is more than creating firewall rules. The learning target is **building an evidence-based assessment approach demonstrating the system meets security objectives**: starting from threats/risks, defining requirements and security controls, deploying, testing allow/deny behavior, auditing, resolving findings, and continuously evaluating residual risk across development and operations.

### Learning Outcomes

After this lesson, you can:

1. Distinguish traditional segmentation, micro-segmentation, and resource authorization in Zero Trust.
2. Build **workload inventories, communication graphs, and trust boundaries** to uncover east–west traffic needing protection.
3. Design policies using **default deny, minimal allowlists, identity/label-based authorization, ingress, and egress**.
4. Understand practical limits of cloud security groups, host firewalls, Kubernetes NetworkPolicy, service meshes, and L7 policies.
5. Write **positive/negative/bypass/failure** test plans with concrete requirements and expected/actual outcomes.
6. Collect evidence, detect drift, manage exceptions, and make residual risk decisions.

> **Scope note:** Kubernetes, cloud, and service mesh examples here are illustrative. Enforcement semantics depend on CNI, providers, versions, topologies, and running configurations. Making an assurance conclusion requires verifying behavior **inside the exact assessed environment**, never assuming YAML files or diagrams prove protection.

## 2. What is micro-segmentation, and what is it not?

### 2.1. From macro-segmentation to workload boundaries

**Network segmentation** commonly divides networks into zones such as Internet-facing, application, database, management, or production vs. test. Zones may use subnets, VLANs, routing, firewalls, and access control lists.

**Micro-segmentation** goes deeper: within the same application zone or container cluster, workloads maintain individual connection rules. Policies can rely on labels, service identities, workload groups, host agents, tags, security groups, or verified attributes. A machine in an application zone does not automatically get permission to reach every other machine in that zone.

| Criterion | Traditional segmentation | Micro-segmentation | Application/resource authorization |
| --- | --- | --- | --- |
| Subject | VLAN, subnet, zone, network boundary | Workload, service, pod, host, app group, or fine-grained resource | Principal, action, object/record, tenant, purpose |
| Typical decision | Can network A reach network B? | Can workload A connect to workload B, on which port/protocol? | Can user/service X read/modify record Y? |
| Enforcement point | Router, firewall, network ACL | Host agent, cloud policy, distributed firewall, CNI, sidecar/mesh | API/service, database, resource policy |
| Value | Prevents traffic across large zones | Reduces lateral movement and blast radius within zones | Stops BOLA/IDOR, cross-tenant flaws, unauthorized actions |
| Limitation | Within one zone, trust remains overly broad | Permitted connections can still carry unauthorized actions/data | Does not block unwanted network connections to services |

All three layers may be needed **simultaneously**. Micro-segmentation does not replace MFA, record-level authorization, encryption, secrets management, patching, monitoring, or backups.

### 2.2. The core goal is reducing implicit trust

Zero Trust principles: no implicit trust from network location, always verify necessary conditions, grant least privilege, and assume parts of the system may be breached. Micro-segmentation enforces part of this by **closing communication paths lacking an approved business justification**.

Not every process needs a separate firewall. The right granularity **meaningfully reduces risk impact** while staying operable, maintainable, and provable. Overly granular policies without owners, telemetry, or failure recovery can cause outages without increasing assurance.

### 2.3. "Cannot connect" differs from "cannot leak data"

If workload A cannot open a connection to database B, that supports **network isolation**. Yet if A legitimately calls `payroll-api` and that API returns the wrong tenant's payroll, a security flaw persists. Conversely, strong API authorization does not remove the risk of database ports being open to every workload.

**Conclusions must separate:** network reachability, peer identity, API authorization, data confidentiality, resilience, and incident detection capability.

## 3. East–west, north–south, and boundaries to consider

**North–south traffic** usually refers to flows between external networks and the application environment; **east–west traffic** refers to flows between workloads within or across internal zones. This distinction helps analysis, yet is not an absolute security boundary: an API behind a gateway can still expose paths to backend resources.

### 3.1. Illustrative communication graph

```mermaid
flowchart LR
    EXT["Users / Internet"] --> EDGE["WAF / API gateway"]
    EDGE --> APP["HR API"]
    APP --> IDP["Identity provider"]
    APP --> HRDB[("HR database")]
    APP --> QUEUE["Message broker"]
    QUEUE --> JOB["Payroll worker"]
    JOB --> PAYDB[("Payroll database")]
    JOB --> STORE[("Private export storage")]
    AUDIT["Security telemetry"] <-->|"Controlled events/alerts"| APP
    AUDIT <-->|"Controlled events/alerts"| JOB
    BI["Analytics workload"] --> BI_DB[("Analytics datastore")]
    OPS["Privileged operations"] --> MGMT["Management plane"]
```

Above are **intended flows**, not observed production traffic. Every edge must reconcile with actual configuration. For example, `payroll worker` may need a secret manager or DNS resolver, yet **there is no default reason** for analytics to call the payroll database or frontend to call KMS.

### 3.2. Required flow matrix

| Source | Destination | Action/flow | Approved conditions | What must be blocked |
| --- | --- | --- | --- | --- |
| API gateway | HR API | HTTPS on service port | Approved gateway identity, request policy | Direct calls from unauthorized sources |
| HR API | HR database | App queries to DB endpoint | Narrow DB identity and privileges, right environment | Admin DB access from arbitrary pods |
| HR API | Broker | Publish business events | Task-scoped topic/credentials | Reading unneeded internal topics |
| Payroll worker | Payroll DB | Fetch payout tables | Worker identity, right port/protocol | Analytics or frontend accessing DB |
| Payroll worker | Export storage | Write objects in allowed prefix | IAM/resource policies, encryption | Reading or writing arbitrary buckets |
| Analytics | Analytics datastore | Approved queries | Dataset/role/tenant policies | Direct connection to payroll DB |
| Operations | Management plane | Ticket/JIT-based admin | Identity, MFA, device posture, audit | Regular workloads hitting control plane |

**Flow allowlists carry bidirectional business meaning yet require separate ingress/egress inspection** per platform. One permitted direction does not guarantee responses, DNS, or reverse paths behave as expected. Stateful firewalls usually permit return traffic for established connections, though actual statefulness must be verified.

### 3.3. Protection boundaries to specify

- **Network:** Internet, VPC/VNet, subnets, clusters, nodes, namespaces, hosts.
- **Identity:** users/services, workloads, certificates, and cloud roles.
- **Resource:** databases, topics, objects, APIs, admin planes, KMS.
- **Control:** who can add labels, edit policies, create routes, open ports, or stop agents.
- **Data:** which tenant, classification, and whether flows carry plaintext.

Never draw boundaries solely on network diagrams if administrators or attackers can attach a `"trusted"` label to bypass policy. **Authority to assign labels/identities** is part of the trust boundary.

## 4. Inventory and observation before blocking

Effective micro-segmentation starts with **identifying existing workloads and communication flows**. Enabling default deny without knowing dependencies can inadvertently break DNS, health checks, CI/CD, service discovery, backups, or recovery operations.

### 4.1. Sample workload inventory

| Attribute | Meaning |
| --- | --- |
| Workload ID | Stable name or service identity, not ephemeral IPs |
| Owner / team | Who owns policy changes and incident handling |
| Environment | Production, staging, test, DR; account/region/cluster |
| Labels/tags | App, tier, environment, tenant scope if applicable, trust tier |
| Runtime | VM, container, function, bare metal, managed service |
| Data classification | Types of data read/processed/returned |
| Allowed initiators | Sources genuinely needing to initiate connections |
| Allowed destinations | Targets, ports, protocols, direction, purpose |
| Service identity | Certificates, workload identities, cloud roles, DB accounts |
| Dependencies | DNS, time, KMS, IdP, metrics, brokers, backups |
| Policy/evidence refs | Policy IDs, tests, findings, and latest reviews |

### 4.2. Sources for traffic discovery

- Cloud/VPC and firewall network flow logs.
- Kubernetes services/endpoints, network policies, CNI telemetry.
- Service mesh telemetry, mTLS identities, and tracing.
- Authoritative host-level process/socket telemetry.
- API gateway logs, database connection logs, broker topic subscriptions.
- App architecture/data-flow diagrams and owner interviews.
- CI/CD deployment manifests, resource tags, cloud IAM inventories.
- DNS/service discovery logs and scheduled job paths.

**Observed traffic does not equal authorized traffic.** An existing connection may reflect overly broad permissions, scans, or legacy flows. Every edge must be confirmed necessary by owners and checked against business objectives.

### 4.3. Flows easily missed

Do not observe only during business hours. Nightly jobs, month-end payroll, data migrations, backup restores, health checks, certificate rotations, incident response, and failovers generate infrequent yet vital traffic. Choose observation windows or use tests/design diagrams to cover rare flows.

For **unknown flows**, record unverified sources, hypotheses, owners, and review deadlines. Never permanently allowlist traffic simply because it appeared once, nor delete it from docs before knowing its impact.

## 5. Threat modeling: attacker paths before and after micro-segmentation

### 5.1. Start from a concrete compromise scenario

Assume HR API has a remote code execution bug and an attacker takes over a container. Threat analysis must evaluate beyond "API breached":

1. Which databases or admin endpoints can the API reach?
2. Which service credentials, tokens, or secrets sit in the process?
3. Can it connect directly to `payroll-db` or the backup vault?
4. Can it scan internal ports/services, open reverse shells, or exfiltrate to the Internet?
5. Which policies block unneeded paths while permitting business traffic?
6. If a policy is modified, who detects it and how wide is the blast radius?

### 5.2. Attack path: illustrating risk reduction

```mermaid
flowchart TD
    A["Attacker breaches HR API"] --> B{"Is per-workload enforcement active?"}
    B -->|"No: broad subnet"| C["Scan connections to Payroll DB, BI, admin services"]
    C --> D["Move laterally and locate sensitive assets"]
    B -->|"Yes: verified policy"| E["Only genuinely needed API flows permitted"]
    E --> F["Connections to Payroll DB or admin plane blocked"]
    E --> G["Valid HR DB flow remains intact"]
    G --> H["Still requires authorization, secrets, logging, and monitoring"]
```

Micro-segmentation shrinks **reachable** paths yet does not eliminate abusing permitted connections. Test application permissions, secrets, data access, and exfiltration controls accordingly.

### 5.3. Risks and requirements

| Risk ID | Threat | Control requirement | Verification test |
| --- | --- | --- | --- |
| **ZT-MS-R01** | HR API pod calls Payroll DB directly. | Block unjustified connections between the two workloads. | Negative TCP/connectivity test from HR API to Payroll DB. |
| **ZT-MS-R02** | Analytics service scans internally, hits broker/jobs. | Permit only approved analytics flows; no subnet-wide opens. | Connectivity matrix and deny tests from analytics. |
| **ZT-MS-R03** | Compromised workload exfiltrates to arbitrary Internet host. | Policy-based egress controlling destinations and data. | Egress tests to approved/unapproved hosts; proxy/DNS evidence. |
| **ZT-MS-R04** | Attacker modifies labels to enter allowlist. | Only authorized roles may edit selectors/tags. | RBAC/admission/permission negative tests and audits. |
| **ZT-MS-R05** | Policy unenforced due to missing CNI/agent support. | Verify actual enforcement for in-scope resources. | Positive/negative tests on target nodes/clusters. |
| **ZT-MS-R06** | Failover or DR opens overly wide paths. | Policies hold during DR, scale, and failover events. | Restore/failover drills with flow tests. |
| **ZT-MS-R07** | Mistakenly blocking DNS/KMS causes outage. | Essential dependency flows identified with rollbacks. | Positive dependency tests, change rehearsals. |
| **ZT-MS-R08** | Policy drift exposes DB or management ports. | Detect and remediate unapproved policy shifts. | Runtime/IaC diffs, alerts, and retests. |

**Residual risk** depends on both resource sensitivity and internal service permissions. Never lower risk solely because a rule was deployed until proving effectiveness along the actual attack path.

## 6. Designing policies: source, destination, identity, action, and context

A micro-segmentation policy should answer: **which workload may initiate flows to which workload/resource, over which protocol/port, under which conditions, and where is it enforced**. L7 policies may add HTTP methods, paths, service identities, or action conditions; L3/L4 network policies must never be assumed to inspect application payloads.

### 6.1. Specifying a testable policy

| Field | Purpose | Example |
| --- | --- | --- |
| `policy_id`, `version` | Track changes, rollbacks, and tests | `MS-PAYROLL-DB-01/v2` |
| `owner`, `approval_ref` | Authority confirming business need | Payroll service owner |
| `source_selector` | Workload/service identity initiating connections | `app=payroll-api, env=prod` |
| `destination_selector` | Protected resource | `app=payroll-db, env=prod` |
| `protocol` / `port` | Connection constraints | TCP/5432 |
| `direction` | Ingress, egress, or both | DB ingress; API egress |
| `security_conditions` | mTLS/identity/namespace/region if applicable | Matching peer workload identity |
| `purpose_and_risk_ref` | Business rationale and mitigated scenario | Payroll DB queries; ZT-MS-R01 |
| `enforcement_point` | Where enforced and policy source | CNI, host firewall, SG, proxy |
| `evidence_refs` | Tests/traffic logs/runtime configs | ZT-MS-T01, EV-MS-01 |
| `expiry_or_review_trigger` | Prevent permanent stale permissions | On API, data flow, or owner changes |

If using IP/CIDR selectors, account for dynamic IPs, scaling, NAT, overlapping networks, and management overhead. When using **workload labels** or **service identities**, verify who can assign or edit them. Untrusted selectors can turn allowlists into bypass vectors.

### 6.2. Default deny and allowlists

**Default deny** blocks unpermitted flows within controlled scope. Next, construct **allowlists** for genuinely needed dependencies. This stops new flows from opening implicitly merely by sharing a network.

Process:

1. Define in-scope resources and traffic.
2. List exact owner-approved flows.
3. Determine ingress/egress directions and enforcement at each end.
4. Test **allowed** flows succeed and **unallowed** flows block.
5. Inspect bypass paths and behavior when policy services/agents fail.
6. Monitor denied flows, topology shifts, and DR events.

**Never treat default deny as "block everything in production first and fix later."** Especially on default-allow clusters, discover dependencies, test in representative environments, apply zone-by-zone with rollbacks and accountable owners.

### 6.3. Ingress and egress are distinct controls

**Ingress** restricts who can connect into a protected workload. **Egress** restricts where a workload may connect out. With bidirectional default deny, a connection may require explicit permission at both source and destination depending on semantics.

| Scenario | Ingress-only controls | Egress-only controls |
| --- | --- | --- |
| Compromised workload connects to new Internet host | Other internal resources may stay protected, yet exfiltration works | Exfiltration can be curbed, yet unauthorized internal sources can call services if destinations lack ingress rules |
| Database accepts only `payroll-api` | Blocks strange callers into DB | If blocked only at callers, new unpolicied workloads can still call DB |
| Service permitted DNS/KMS/IdP | Unclear exact outbound destinations permitted | Outbound controlled, yet critical targets still need protection |

Some platforms handle response traffic for established connections statefully, while others differ by CNI/host/network implementation. **Never infer response, conntrack, or NAT behavior without testing.**

### 6.4. L3/L4 vs. L7

| Layer | Controllable | Must not be inferred |
| --- | --- | --- |
| **L3** | IP, CIDR, routing, or endpoint network identity. | Users, HTTP methods, or record-read permissions. |
| **L4** | TCP/UDP ports and connection direction. | API operations or payload data classes. |
| **L7** | HTTP host/path/method, service identity, or proxy-parsed protocol metadata. | Tenant/record business rights if policy lacks resource context. |
| **Application/resource** | Subject, tenant, object, action, workflow, and purpose. | That all unauthorized network connections were blocked. |

**Key point:** allowing TCP/443 does not mean all HTTPS operations are safe. Even from a valid workload, cross-tenant requests require backend resource authorization.

### 6.5. Transport encryption and identity

mTLS authenticates peer identities and protects channels between services per trust model. It **does not replace** allowlists or resource permissions. A caller holding a valid cert must still be denied if unauthorized for that service/endpoint.

## 7. Selecting enforcement points by infrastructure

Micro-segmentation can operate across multiple layers; choices depend on workload placement, protection needs, available identities, observability, and operational capacity.

| Mechanism | Typical enforcement | Strengths | Limits to assess |
| --- | --- | --- | --- |
| **Host-based firewall/agent** | Host, process, or workload rules where supported | Close to workloads, useful for VM/bare metal | Bypassed if host/agent breached; varying config/telemetry |
| **Distributed virtual firewall/SDN** | Hypervisor/virtual switch policies | East–west coverage across VMs beyond perimeter | Identity mapping, VM mobility, agent/control-plane failures |
| **Cloud security group** | Network interface/resource policies | Easy for VMs/managed services, IAM/automation friendly | Granularity and east–west reach depend on service, account, platform |
| **Cloud network ACL/routing firewall** | Subnet/route/packet filtering | Wraps network zones | Too coarse for microservices; stateful/stateless semantics vary |
| **Kubernetes NetworkPolicy/CNI** | Pod-network ingress/egress | Pod/namespace selectors, deployment integration | CNI must enforce; standard policies lack general FQDN/L7 semantics |
| **Service mesh** | Proxy/waypoint/sidecar and service-identity policies | mTLS, service identities, and L7 rules | Does not protect out-of-mesh traffic by default; proxy failure/bypass |
| **Identity-aware/application PEP** | API gateways, proxies, middleware, resource policies | Evaluates users/actions/resources | Can miss direct DB, node, or legacy traffic |

### 7.1. Defense in depth is not stacking arbitrary rules

For `payroll-db`, layers could include:

- Cloud/network layer allowing only needed infrastructure sources.
- Kubernetes/host-level policy allowing only `payroll-api` or registered workloads.
- Service identity/mTLS authenticating callers on applicable flows.
- Database roles restricted to needed schemas/operations.
- Application authorization validating users, tenants, actions, and records.

Layers mitigate distinct risks. Yet if all layers trust one attacker-editable label, they are less independent than they appear. Assessors must check **common trust dependencies**.

### 7.2. Choosing granularity

Per-workload rules minimize blast radius yet increase rule volume, churn, and debugging complexity. Grouping by application, tier, or trust domain can fit when risk-justified and tested against lateral movement. Never cite "too many policies" to leave every workload in a namespace wide open.

## 8. Kubernetes NetworkPolicy: understandable and verifiable examples

In Kubernetes, `NetworkPolicy` objects use selectors to specify allowed ingress/egress traffic and protocols/ports for selected pods. **API acceptance does not mean cluster enforcement**: the network plugin/CNI must support enforcement, and runtime behavior must be tested inside the cluster.

### 8.1. Default deny template for the payroll namespace

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-by-default
  namespace: payroll
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

Meaning: for selected pods in namespace `payroll`, no ingress/egress flows are allowed by this policy alone; other policies may add allowed flows. **It does not inherently block all node-level, host-network, or out-of-model traffic**; out-of-scope behavior must be verified per CNI.

### 8.2. Allowing payroll-api to call payroll-db on TCP/5432

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-payroll-api-to-db
  namespace: payroll
spec:
  podSelector:
    matchLabels:
      app: payroll-db
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: payroll-api
      ports:
        - protocol: TCP
          port: 5432
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-payroll-api-egress-to-db
  namespace: payroll
spec:
  podSelector:
    matchLabels:
      app: payroll-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: payroll-db
      ports:
        - protocol: TCP
          port: 5432
```

These two policies illustrate **DB ingress** and **API egress** by pod labels inside namespace `payroll`. They **do not form a complete production configuration**. The default deny above would block other required flows like gateway -> API, DNS, metrics, secrets, IdP, broker, or backups unless corresponding allow rules exist.

### 8.3. Namespace and pod selectors are easily misconfigured

When a `from` item contains **both** `namespaceSelector` and `podSelector` in one entry, both must match simultaneously. Splitting them into **two separate list items** under `from` means **either** namespace matches **or** pod matches, widening access unintentionally. Review this carefully pre-release.

Pod labels and namespace labels must be protected via RBAC, admission policies, and deployment permissions; if attackers can spin up pods labeled `app=payroll-api` in `payroll`, label-only selectors fail intended trust boundaries.

### 8.4. Limitations of standard NetworkPolicy

- Does not authenticate users, tokens, or record permissions.
- Standard policies primarily express selectors/IPs/protocols/ports; **FQDNs and HTTP methods are not universally available**. CNI-specific extensions must be verified and documented.
- Does not by default govern host-networking traffic, node services, out-of-scope protocols, or platform-specific bypass paths.
- Audit deny/allow detail varies across CNIs.
- Service IPs, pod IPs, NAT, external IPs, DNS, and service discovery affect matching; test end-to-end.
- When multiple NetworkPolicies select a pod, allowed rules combine additively per Kubernetes semantics; never assume an ordered firewall "deny override" rule exists.

### 8.5. Implementation test guidance

Using authorized test identities/pods:

1. `payroll-api` calls `payroll-db` on TCP/5432: **expected allow**, with DB auth still enforced.
2. `analytics` pod calls `payroll-db` on same port: **expected deny**.
3. `frontend` calls `payroll-db`: **expected deny**.
4. `payroll-api` calls `payroll-db` on unregistered port: **expected deny**.
5. `payroll-api` uses DNS for service discovery: **expected allow once matching DNS policy exists**.
6. Scaling/rolling updates spawn new pods: policy applies regardless of old IPs.
7. Authorized CNI agent/controller disconnect scenario: observe whether policies remain enforced and recovery works.

Record pod identities, namespaces/labels, policy version, node/cluster, CNI version, test time, expected/actual, outcome, and limitations. **A test failing due to missing DNS does not prove DB policy worked**; separate dependency connectivity errors from the target deny/allow rule.

## 9. Service mesh: service identity, mTLS, and L7 policies

Service meshes can provide workload identities, mTLS, and proxy-level policies for service-to-service traffic. They complement micro-segmentation at connection and app layers, yet protect only traffic the mesh genuinely observes and intercepts.

### 9.1. Illustrative access flow

```mermaid
sequenceDiagram
    participant A as Payroll API
    participant P as Proxy/PEP
    participant ID as Workload identity
    participant B as Payroll service
    A->>P: Business request
    P->>ID: Verify peer/service identity
    ID-->>P: Identity and trust conditions
    P->>P: Check mTLS, service policy, and context
    alt Permitted
        P->>B: Forward request to service
        B-->>P: Response after business authorization check
        P-->>A: Response
    else Denied
        P-->>A: Deny and minimal audit metadata
    end
```

This diagram is conceptual; handshake details, identities, and evaluation timing vary by product/mode. Verify policies run on the right proxies/waypoints with no direct bypass paths.

### 9.2. Things to verify

- Do workloads hold IP-independent identities bound to right namespaces/service accounts?
- Do certificates/tokens have valid issuers, trust domains, expiries, renewals, and revocation paths?
- Is peer identity verified before policies allow traffic?
- Do rules permit by service identity and resource rather than DNS name alone?
- Do L7 policies cover exact methods/paths/hosts and equivalent endpoints?
- If sidecars/waypoints are absent or bypassed by apps, do network/resource controls block calls?
- When policy controllers are unavailable, how are enforcement state and TTL handled?
- Do audits record actor, target, action, outcome, and policy version without exposing tokens/payloads?

**mTLS does not distinguish tenant A vs. tenant B permissions** when both traverse the same service. Backends must still enforce tenant/resource authorization.

## 10. Cloud security groups, VMs, host firewalls, and hybrid environments

Micro-segmentation is not exclusive to containers. Organizations also run legacy VMs, managed databases, physical servers, datacenter networks, SaaS, or systems unable to run sidecars.

### 10.1. Cloud-native boundaries

Cloud security groups/firewall policies attach to network interfaces, VMs, databases, or services depending on provider. Good designs typically:

- Allow only specific applications to hit DB ports rather than the entire VPC CIDR.
- Restrict admin access to controlled management paths.
- Constrain egress or route via inspection points when required.
- Use identity/tags/security-group references where available instead of manual dynamic IP lists.
- Inspect **cross-account/cross-region/VPC peering/private endpoints** as distinct paths.
- Reconcile effective rules, inherited policies, routes, and public or NAT paths.

Never treat security groups and network ACLs identically. Many clouds pair stateful groups with stateless ACLs having distinct response-traffic semantics; verify per platform.

### 10.2. Host-based segmentation for VMs/bare metal

Host agents enforce rules by workload/process/host identity close to assets. However, check:

1. Does the agent run on **every in-scope host**?
2. When new hosts spin up or IPs change, do rules follow the workload automatically?
3. Are agents hardened against unauthorized stopping/tampering per threat model?
4. When controllers disconnect or hosts reboot, what policy remains active?
5. Compatibility with legacy OSes, network stacks, interfaces, and workloads?
6. Are logs sufficient to prove denials and investigate?

Host compromise can undermine trust in an agent residing on that host; apply defense in depth and constrain management privileges.

### 10.3. Hybrid and multi-cloud

When workloads traverse on-prem <-> cloud <-> SaaS, policies applied on one side may miss end-to-end segments. Determine:

- Does source identity survive gateways/NAT/proxies?
- Where are IPs or service principals translated?
- Which managed services lack equivalent policy granularity?
- Which routes carry backup, monitoring, admin, and disaster recovery traffic?
- Can policies and evidence be reconciled across providers?

If one cloud enforces tag-based policies while on-prem has only subnet ACLs, never assume equal assurance. Document coverage gaps and compensating measures.

## 11. Multi-tenant SaaS: micro-segmentation does not replace data isolation

Multi-tenant SaaS platforms often combine two strategies:

- **Shared infrastructure:** tenants share APIs, workers, and databases while tenant access is enforced at app/data layers.
- **Dedicated resources:** specific tenants or tiers receive isolated workloads, databases, networks, and keys per requirements/risk.

Separate namespaces, VPCs, or databases per tenant are not mandatory by default; choices depend on risk assessment, contracts, performance, scale, and operations. Yet on shared infrastructure, micro-segmentation **only isolates workload components**—it does not stop tenant A users from reading tenant B records through an allowed API.

### 11.1. Four isolation layers to assess

| Layer | Question | Evidence |
| --- | --- | --- |
| Network/workload | Can analytics connect to payroll DB? | Effective policy state and negative reachability tests |
| Workload identity | Does payroll job have dedicated scoped identity/credentials? | Service account/IAM, certificate, and token checks |
| Application/data | Can tenant A requests read/edit tenant B resources? | BOLA/IDOR negative tests, DB grants, record-level checks |
| Cryptographic/storage | Do exports, backups, and keys enforce access boundaries? | Object/KMS policies, decrypt denials, and restore evidence |

An application authorization finding **cannot be closed** by proving network segmentation passes. Conversely, proper API tenant checks do not excuse overly broad database/admin network connections.

### 11.2. Designing around sensitive data

A payroll-export flow may go user -> gateway -> `payroll-api` -> job -> DB -> storage -> download service. Each leg needs policies, service identities, queue topics, object/key permissions, user authorization, and file TTLs. If the download service connects to storage on the right port yet returns the wrong object ID, that is a **resource authorization** flaw.

### 11.3. Trust boundaries of labels and deployments

In a shared cluster, if CI/CD or developers from another tenant/product can alter labels, namespaces, or roles to match allowlists, micro-segmentation can be bypassed. Protect:

- Kubernetes RBAC and admission/namespace ownership.
- CI/CD deployment identities and approvals.
- Permissions to edit `NetworkPolicy`, cloud tags, and service accounts.
- Image provenance, pod/host security, and service identity issuance.
- Audits and reviews for label/selector/policy changes.

## 12. From traffic discovery to enforcement: a seven-step process

Adopt micro-segmentation via a loop of **discovery -> design -> validate -> rollout -> monitor -> improve**, not a set-and-forget rule push.

### Step 1 — Define scope, owners, and objectives

Prioritize assets by risk: payroll DBs, KMS, control planes, backups, CI/CD, and sensitive workloads. Identify owners, environments, tenant models, criticality, downtime tolerance, and success criteria. Build concrete risk scenarios rather than picking scope merely because a CNI exists.

### Step 2 — Discover flows and dependencies

Gather flow logs/traces/configs, match with app architectures, and confirm with owners. Include **infrequent temporal flows** such as month-end payroll, restores, certificate rotations, and failovers. Classify:

- **Required and approved**
- **Observed but unapproved**
- **Expected but not observed yet**
- **Unknown or suspected malicious**

Never turn all observed traffic blindly into allow policies.

### Step 3 — Design policies and defense in depth

For each workload group:

1. Identify selectors/identities and trusted issuers.
2. Set ingress/egress default deny within suitable scope.
3. Allow only flows with owners, purposes, ports/protocols, and durations.
4. Account for data egress, management, logs, DNS, KMS, IdP, and DR flows.
5. Align with API authorization and database/IAM grants.
6. Prepare test cases, exceptions/rollbacks, and telemetry.

### Step 4 — Simulate or observe before enforcement

Some platforms support audit/observe policy modes before blocking; others need staging or canary deployments. Compare would-be denials against live business flows. Never treat a few hours without observed traffic as proof no dependency exists.

### Step 5 — Roll out by risk group and controlled scope

Start in staging or low-risk workloads, advancing service/tier by service/tier with owners and rollback triggers. Watch health, error rates, transaction success, latency, policy denies, SLOs, and topology shifts. **Never revert indefinitely to allow-all on errors**; find root causes, add narrow rules, or perform controlled rollbacks.

### Step 6 — Verify positive, negative, bypass, and failure paths

Test allowed and blocked paths, varied namespace/host contexts, via-proxy/mesh vs. direct paths, stateful responses, DNS, failovers, and policy controller outages. Store evidence with resource/identity/policy versions and expected/actuals.

### Step 7 — Monitor, reassess, and improve

When releases add services, alter ports, move clusters/regions, swap identities, or reveal compromises, re-evaluate policies and evidence. Review unused allow rules, stale exceptions, wildcards, shadow IT flows, and policy drift. Findings require owners, deadlines, and retests; residual risk must rest on fresh evidence.

### 12.1. Rollout decision flow diagram

```mermaid
flowchart TD
    A["Scope assets, threats, and owners"] --> B["Inventory and flow discovery"]
    B --> C["Confirm required/approved/unknown flows"]
    C --> D["Design deny-by-default + minimal allowlist"]
    D --> E["Test/simulate in authorized environment"]
    E --> F{"Positive and negative tests pass?"}
    F -->|"No"| G["Finding, fix policy or dependency, retest"]
    G --> E
    F -->|"Yes"| H["Bounded rollout and observe"]
    H --> I["Runtime verification, bypass and failover tests"]
    I --> J{"Assurance criteria met?"}
    J -->|"No"| K["Containment / controlled rollback"]
    K --> G
    J -->|"Yes"| L["Evidence, residual risk decision, continuous monitoring"]
    L --> M["Change/incident/expiry trigger"]
    M --> B
```

## 13. Test matrix: proving allow and deny behavior

**Positive tests** prove approved flows run. **Negative tests** prove unneeded paths block. Add **bypass tests** and **failure tests** to confirm policies actually cover reachable paths.

| Test ID | Source -> target | Test condition | Expected | Required evidence |
| --- | --- | --- | --- | --- |
| **ZT-MS-T01** | Payroll-api -> Payroll DB | Valid identity/labels, TCP/5432 | Allow; DB still validates credentials | Workload refs, policy version, handshake/test result |
| **ZT-MS-T02** | Frontend -> Payroll DB | No business flow | Deny | Source/destination, effective policy, timeout/deny result |
| **ZT-MS-T03** | Analytics -> Payroll DB | Same private subnet/cluster | Deny | Connectivity negative test, CNI/firewall telemetry |
| **ZT-MS-T04** | Payroll-api -> Payroll DB | Wrong port/protocol | Deny | Port test and policy |
| **ZT-MS-T05** | Payroll-api -> DNS/KMS | Owner-approved dependencies | Allow within scope | Dependency checks, service logs |
| **ZT-MS-T06** | Payroll-api -> Non-allowlisted Internet | Unapproved egress | Deny | Egress route/proxy/policy, synthetic target test |
| **ZT-MS-T07** | HR API -> management plane | No admin duty | Deny | Network/host enforcement evidence |
| **ZT-MS-T08** | Spoofed pod in same namespace with sensitive labels | Unauthorized identity/label | Cannot assign label or bypass policy | Admission/RBAC deny and runtime test |
| **ZT-MS-T09** | Service A -> B via mesh | Valid service identity | Allow per L7/identity policy | Peer identity, mTLS, decision trace |
| **ZT-MS-T10** | Unauthorized service -> B | Valid mTLS yet wrong service identity | Deny | Proxy/PEP policy decision |
| **ZT-MS-T11** | New pod post-rolling update -> dependency | IP changes, labels/identity match | Allow by workload | Before/after rollout, pod/node refs |
| **ZT-MS-T12** | Direct DB IP bypassing service DNS | Attempt bypassing hostname/proxy | Cannot circumvent policy | Direct endpoint test, policy/logs |
| **ZT-MS-T13** | Pod via `hostNetwork`/node interface | Path potentially outside policy scope | No bypass path or compensating control exists | Node/host/CNI-specific checks |
| **ZT-MS-T14** | DR region workload -> recovery DB | Approved failover | Allow right sources, deny out-of-scope sources | Failover drill, policy mapping |
| **ZT-MS-T15** | Unapproved pod -> broker topic | Misconfigured network allow | Network deny if unneeded; broker auth still blocks | Network + broker authorization tests |
| **ZT-MS-T16** | Controller/agent disconnected | Approved failure mode | Policy does not turn broad allow | Authorized fault injection, dataplane state |
| **ZT-MS-T17** | New policy deployed | Obsolete rule removed | Effective rules match approved version | IaC diffs, runtime readbacks, deny retests |
| **ZT-MS-T18** | Workload with revoked credentials | Network path exists, identity invalid | API/DB/resource rejects; network policy stays scoped | Credential revocation + auth results |
| **ZT-MS-T19** | Service invokes rare job/backup path | Scheduled/DR scenario | Valid flows work when needed | Scheduled-job/restore rehearsals |
| **ZT-MS-T20** | Generate synthetic deny event | Unauthorized source hits sensitive resource | Event logged, alerted/triaged per target | Event-to-alert-to-response trace |

### 13.1. Classifying results accurately

- **Pass in scope:** test proves expected behavior at recorded resource, cluster, node, policy version, and time.
- **Failed:** evidence of non-compliant behavior—e.g., analytics still reaches Payroll DB.
- **Partial:** ingress passes while egress/DR fails or remains uncovered.
- **Implemented, unverified:** policy applied without trustworthy behavioral tests.
- **Unknown:** lacking read permissions, telemetry, or path details.
- **Not applicable:** only when proven excluded from test scope with rationale.

A `connection refused` outcome needs explanation: it may mean **no service is listening** rather than a policy deny. To prove enforcement, combine **effective rule inspection and controlled checks**, e.g., ensuring a listener exists and an authorized source succeeds against the same target.

### 13.2. Negative tests must be independent of business auth

If DB password fails, the test does not prove the firewall blocked the connection. If a workload fails simply because DNS did not resolve, you cannot conclude L3/L4 segmentation denied it. Where feasible, test network reachability and authentication/authorization as **two separate layers** to prevent false passes.

### 13.3. Never run unauthorized disruptive tests

Negative/fault/compromise simulations must happen in authorized environments, accounts, and windows with rollbacks and monitoring. Never port-scan third-party production networks or disable agents/firewalls live during normal operations to "prove" controls.

## 14. Bypasses, edge cases, and failure behavior: where segmentation loses effect

A passing sample connectivity matrix across a few pods does not prove boundaries are tight. Micro-segmentation runs in constantly shifting environments: dynamic IPs, service discovery, sidecars, node traffic, managed services, stateful connections, backups, and redundant network paths.

### 14.1. Platform-specific bypass checklist

| Scenario | Why it slips through | What to verify |
| --- | --- | --- |
| **Direct IP/alternate port** | Workload skips hostname/gateway, calls another endpoint directly | Direct paths blocked by policy or covered by equivalent PEP |
| **HostNetwork/node/host processes** | Some traffic skips pod-policy dataplanes | CNI/host firewall semantics, node access, compensating controls |
| **Proxy/sidecar bypass** | Service uses network paths outside mesh | Out-of-mesh paths blocked or separately governed |
| **IP/NAT/SNAT** | Source IP translated, causing mismatched or overly broad rules | Trace packet paths and effective selectors |
| **DNS/service discovery** | Egress deny breaks DNS, or DNS opens too widely | Required DNS flows, resolver identity, destination filtering, and tests |
| **Ephemeral ports** | Return traffic/side channels behave unexpectedly | Stateful/stateless behavior and established connections |
| **Cross-namespace/account/region** | Policy applied to one environment only | Inventory and test every boundary/DR path |
| **Managed services/private endpoints** | Intermediate platforms apply separate controls | Effective provider policies, routes, IAM/resource authorization |
| **Policy/cache/version drift** | Data plane out of sync with desired state | Runtime readbacks and propagation/rollout tests |
| **Shared labels/service accounts** | Untrusted callers carry valid selectors | Label/identity assignment rights, RBAC, identity attestation |
| **Existing connections** | Pre-change flows may persist depending on implementation | Test established-flow behavior and revocation timings |
| **IPv4/IPv6 or alternate protocols** | Checked only one address family or TCP | Resource-specific traffic inspection, protocol coverage |
| **Break-glass/diagnostic paths** | Temporary rules left open post-incident | Expiry, approvals, activity audits, and reviews |

### 14.2. DNS and FQDN pitfalls

Apps use service names, yet standard L3/L4 network policies enforce by address/selector, not natively by FQDN. Allowing DNS **enables resolution only**—it does not constrain a workload to calling one domain. Conversely, an egress proxy may offer FQDN/L7 rules, yet non-proxied paths, DNS tunneling, and target IP churn require threat-model evaluation.

### 14.3. Egress must consider exfiltration paths

Blocking `analytics -> payroll-db` closes one unauthorized access path, yet if legitimate `payroll-api` can transmit arbitrary data out to the Internet, an attacker breaching the API retains an exfiltration path. Egress policies restrict destinations, network routes, or force proxies, yet never replace **data minimization, authorization, DLP, log redaction, secret protection, and incident response**.

### 14.4. When policy/control planes fail

Distinguish:

- **Control plane unavailable:** controller cannot push updates; how does the current dataplane keep enforcing?
- **Dataplane/agent unavailable:** do active rules hold or fail open?
- **PIP/identity unavailable:** how are requests needing fresh identity verification handled?
- **Inconsistent policy rollout:** some nodes hold new rules while others keep old ones.
- **Emergency changes:** are scope limits, durations, and post-reviews defined?

**Never assume every platform fails closed.** Know exact architectures, test within authorized scope, measure availability figures, and document residual risk. Fallbacks for critical services may exist if approved, privilege/time-bounded, monitored, and tested.

## 15. Telemetry and detection: seeing blocked flows and policy changes

Micro-segmentation is incomplete without observability. **Accurate denies lacking telemetry** impede investigation and tuning; **complete logs lacking triage/response** fail to prove incident handling.

### 15.1. Useful signals

- Allow/deny events by source/destination workload, rule ID, port/protocol, and timestamp.
- Policy add/update/delete, label/tag shifts, service account and RBAC modifications.
- New workloads appearing, shifting nodes, IPs, services/namespaces unmapped to policies.
- Out-of-catalog traffic: rare connections, wide destination scans, flows to new regions/recipients.
- Policy controller/agent health, coverage, sync status, and version skew.
- API/DB access logs separating network allows from data privileges.
- Privileged actions, break-glass, ingress/egress policy exceptions.
- Failover/backup/restore events altering network paths.

### 15.2. Minimum event schema

| Field | Meaning |
| --- | --- |
| `event_id` / `timestamp` | Identifier and timestamp |
| `source_workload_ref` / `source_identity` | Reconciled source identity |
| `destination_workload_ref` | Receiving resource or managed target |
| `protocol` / `port` / `direction` | Traffic traits and direction |
| `policy_id` / `version` | Effective rule or decision |
| `decision` / `reason` | Allow/deny and investigative rationale |
| `environment` / `cluster` / `node` | Technical scope |
| `correlation_id` | Links traces, API events, and findings |
| `collector` / `source_integrity` | Origin and reliability assurance |

Never log request payloads holding payroll figures, tokens, private keys, or secrets merely to prove a deny event occurred. Use **opaque resource/identity IDs** and store evidence in access-controlled repositories.

### 15.3. Event-to-response test

1. Generate an unauthorized test connection from a test workload.
2. Verify policy actually denies it and emits an event.
3. Confirm the event reaches logs/SIEM with accurate ID/source/destination.
4. Verify alert rules or triage workflows trigger per severity.
5. Measure elapsed time: event -> alert -> acknowledgement -> action.
6. Check who can edit/delete logs, retention windows, and signal loss when pipelines break.

Having an "alert enabled" rule without triggering an alert in testing is only **design/implementation evidence**, insufficient to prove operational detection.

## 16. Designing the Micro-segmentation Assurance evidence package

### 16.1. Mandatory traceability

For every critical flow, connect:

**Workload/data asset -> trust boundary -> threat/risk -> requirement -> policy/control -> enforcement point -> behavioral test -> raw evidence -> finding/action -> retest -> residual risk -> authorized decision.**

A 200-line policy without knowing **which sources match selectors** cannot be thoroughly evaluated. A screenshot showing "network isolated" hides bypass paths, running policies, and tested scenarios.

### 16.2. Four evidence layers

| Layer | Questions | Example artifacts | Does not prove by itself |
| --- | --- | --- | --- |
| **Design** | Why block/allow? Which assets/flows are protected? | Threat model, DFD, flow allowlist, policy spec, owner approval | Dataplane enforces rules |
| **Implementation** | Which rules are declared and deployed? | IaC, NetworkPolicy/SG configs, service mesh policies, release changes | Zero drift, accurate across all nodes |
| **Operating** | Are requests allowed/denied properly in scope? | Runtime policies, connectivity tests, logs, negative/bypass/failure tests | Untested environments/flows pass |
| **Remediation/decision** | Were deviations fixed and re-evaluated? | Findings, action owners, before/after, retests, exceptions, risk decisions | Zero risk |

### 16.3. Minimum evidence metadata

| Field | Purpose |
| --- | --- |
| Evidence ID and requirement/control/risk refs | Trace claim being verified |
| Source and destination resource IDs | Pinpoint exact flow |
| Labels/identities and authority | Verify selector trustworthiness |
| Policy ID/version and enforcement point | Identify which rule runs where |
| Cluster/account/region/node/environment | Bound conclusions |
| CNI/agent/mesh/cloud service versions when relevant | Clarify platform semantics/dependencies |
| Collected/tested timestamp, collector, and source | Provenance and freshness |
| Expected/actual, outcome, logs, and limitations | Separate pass/fail/unknown |
| Source snapshot or immutable artifact reference | Enable re-verification |
| Reviewer, finding, retest, and risk decision refs | Close governance loop |

### 16.4. Six quality criteria

**Completeness:** are workloads/entry points, east–west flows, DR/legacy paths, and policy owners reconciled?

**Accuracy:** were effective rules and behavior verified, rather than just reading Git configs?

**Freshness:** does evidence remain representative after label, cluster, CNI, app release, or firewall changes?

**Provenance:** are source, time, method, filters, and collector recorded?

**Reproducibility:** can authorized reviewers rerun tests with synthetic data under matching conditions?

**Protection:** do records avoid exposing sensitive diagrams, credentials, exploitable asset names, or personal data?

Artifact hashes help detect post-capture tampering, yet **do not prove provenance or scope completeness**. Verify logs/tests and control planes from trusted sources.

### 16.5. Separating coverage from control outcomes

For example, "90% of workloads have network policies" can hide that the remaining 10% are the payroll DB, KMS proxy, and privileged services. Separate:

- Workloads/assets **holding policies**.
- Paths **behaviorally tested**.
- Paths with **failing evidence**.
- **Unverified** paths and reasons.
- Impact severity, owners, actions, and deadlines.

A default-deny policy applied to a namespace without CNI enforcement **must not count as an operating pass**.

## 17. Sample YAML evidence manifest and policy review

This is an **educational descriptive template**, not an audit-ready manifest or runnable enforcement config. IDs, timestamps, workload names, and outcomes are hypothetical.

```yaml
assessment_id: "ZT-MS-HR-2026-Q4"
service: "HR SaaS multi-tenant"
assessment_scope:
  environment: "staging"
  cluster: "hr-staging-cluster"
  network_stack_ref: "CNI-STACK-REVIEW-04"
  namespaces: ["payroll", "analytics", "hr-app"]
  resources: ["payroll-api", "payroll-db", "analytics-job"]
  observation_window: "2026-Q4"
  exclusions:
    - "Production DR failover not yet tested"
inventory:
  workload_catalog_ref: "INV-HR-WL-01"
  flow_allowlist_ref: "FLOW-HR-02"
  owner_review_ref: "APPROVAL-FLOW-03"
policy:
  policy_id: "MS-PAYROLL-DB-01"
  policy_version: "v2"
  control_id: "ZT-MS-C01"
  risk_refs: ["ZT-MS-R01", "ZT-MS-R02"]
  enforcement_type: "kubernetes-cni-networkpolicy"
  runtime_policy_ref: "EV-MS-RUNTIME-01"
  expected:
    payroll_api_to_db_tcp_5432: "allow"
    analytics_to_db_tcp_5432: "deny"
evidence:
  - id: "EV-MS-TEST-01"
    test_ref: "ZT-MS-T01"
    type: "positive_connection_test"
    source_workload: "payroll-api"
    destination_workload: "payroll-db"
    protocol: "TCP"
    port: 5432
    executed_at: "2026-11-28T09:30:00+07:00"
    expected: "allow"
    actual: "allow"
    result: "pass_for_test_scope"
    artifact_ref: "protected-evidence-store:EV-MS-TEST-01"
  - id: "EV-MS-TEST-02"
    test_ref: "ZT-MS-T03"
    type: "negative_connection_test"
    source_workload: "analytics-job"
    destination_workload: "payroll-db"
    protocol: "TCP"
    port: 5432
    executed_at: "2026-11-28T09:45:00+07:00"
    expected: "deny"
    actual: "allow"
    result: "failed"
    finding_ref: "FIND-MS-01"
    artifact_ref: "protected-evidence-store:EV-MS-TEST-02"
  - id: "EV-MS-DR-03"
    type: "dr_bypass_review"
    expected: "deny-unapproved-dr-sources"
    actual: "not_tested"
    result: "unverified"
    action_ref: "ACTION-MS-03"
findings:
  - id: "FIND-MS-01"
    risk_ref: "ZT-MS-R02"
    owner_role: "Platform security engineer"
    verifier_role: "Security QA"
    state: "open"
decision:
  risk_owner_role: "HR product risk owner"
  current_residual_risk: "Unmitigated for analytics-to-payroll-db"
  target_residual_risk: "Evaluate after runtime retest"
  decision_ref: "DEC-MS-01"
review_triggers:
  - "Service identity or labels change"
  - "New resource/flow/tenant or region"
  - "CNI/mesh upgrade and policy drift"
  - "New incident or finding"
```

This sample intentionally includes one positive pass, one negative fail, and one unverified DR check. **Never summarize as "2/3 pass"**: analytics reaching the payroll DB may represent higher risk than all other policy tests combined. Real evidence packages must include raw artifacts, sources, context, effective policy states, and reviewers.

## 18. Case study: implementing micro-segmentation for HR SaaS

### 18.1. Initial architecture

Assume a multi-tenant HR SaaS runs across two clusters: production and staging. Workloads include `web-frontend`, `hr-api`, `payroll-api`, `payroll-worker`, `analytics-job`, `audit-collector`, and `backup-agent`. Resources include HR DB, payroll DB, broker, object storage, KMS, and management API.

Initially, many workloads on the same private network could connect to databases on TCP/5432 via a subnet-wide rule. Service accounts were reused, and flow logs existed without business owner mappings. The goal goes beyond closing ports: move **from a risk map to evidence-backed enforcement conclusions**.

### 18.2. Target flow table

| Flow ID | Source | Destination | Permit condition | Threat mitigated |
| --- | --- | --- | --- | --- |
| **FLOW-01** | Gateway | HR API | HTTPS, approved gateway identity | Out-of-scope direct entry points |
| **FLOW-02** | HR API | HR DB | DB TCP, matching workload and DB role | Lateral movement between app and payroll |
| **FLOW-03** | Payroll API | Payroll DB | DB TCP, dedicated workload | Analytics/HR API reading payroll DB directly |
| **FLOW-04** | Payroll worker | Broker | Approved topic/job identity | Other workers pulling sensitive jobs |
| **FLOW-05** | Payroll worker | Export storage | Narrow endpoint and resource permissions | Arbitrary data copy/egress |
| **FLOW-06** | Audit collector | Log platform | Controlled logging pipeline | Unauthorized log access or loss |
| **FLOW-07** | Backup agent | Backup/DB snapshot | Approved identity, schedule, and restore rights | Arbitrary backup read/edit/delete |
| **FLOW-08** | Privileged admin | Management plane | JIT approval, audited sessions | Regular workloads entering control plane |

### 18.3. Policy strategy

- **L3/L4 default deny** across in-scope workloads/namespaces.
- **Workload identity/label-based allowlists** for owner-approved flows.
- **Egress restrictions** for sensitive workloads, blocking arbitrary external hosts.
- **Cloud IAM/DB roles** constraining actions inside valid connections.
- **mTLS/service identity** for service-to-service where supported.
- **Backend resource authorization** by tenant/record; never rely on network tags for multi-tenant data isolation.
- **CI/CD policy reviews and runtime reconciliation** pre/post-release.
- **Monitoring and response** for anomalous denied flows, rule changes, and policy agent health.

### 18.4. Hypothetical inspection evidence

| Risk | Available evidence | Observation | Conclusion |
| --- | --- | --- | --- |
| **R01 HR API -> Payroll DB** | Effective CNI policy + negative test | HR API blocked; `payroll-api` connects | Pass in tested cluster |
| **R02 Analytics -> Payroll DB** | Effective cloud SG for subnet, CNI policy | Analytics still connects via broad policy in legacy namespace | Failed – open finding |
| **R03 Internet egress** | Proxy config/IaC | Runtime direct outbound routes untested | Implemented, unverified |
| **R04 Spoofed labels** | Kubernetes RBAC review | Developer role can edit labels on sensitive workloads | Failed/High concern |
| **R05 Production DR** | Design diagram | Failover drill not executed | Unknown/Unverified |
| **R06 API tenant isolation** | API authorization tests | Tenant A/B tests pass in staging | Pass for app scope; does not conclude network policy |
| **R07 Policy change logging** | Collector config | Events exist, yet alerts/triage untested | Partial |

**Conclusion:** micro-segmentation reduced certain lateral movement paths in staging, yet **analytics bypass, broad label-editing rights, and unverified DR** remain. Do not call it "Zero Trust complete" or lower current residual risk on R02/R04 merely because default deny deployed elsewhere.

## 19. Findings, containment, remediation, and retesting

### 19.1. Do not close findings from an unverified config change

Suppose `FIND-MS-01` flags `analytics` reaching Payroll DB against policy. A CI pull request updating `NetworkPolicy` proves only that declarative checks passed. To close the finding, confirm **effective rules, identities/labels, and all related access paths** are genuinely blocked post-deploy.

### 19.2. Remediation workflow

1. **Triage:** pinpoint source, destination, port, environment, data class, and unexpected behavior. Use sourced logs/test evidence; distinguish network reachability from actual data access.
2. **Impact assessment:** did analytics hold DB credentials? Any signs of queries, exports, or real data access? If compromise/exposure signals appear, evaluate triggering incident response per organizational criteria.
3. **Limit exposure:** narrow rules or IAM/DB permissions under proper authority without disrupting critical business flows unexpectedly.
4. **Find root cause:** broad selectors, unselecting policy, legacy namespace, broken CNI enforcement, alternate routes, SG/mesh bypasses, or rules created outside IaC?
5. **Review similar scope:** other namespaces, clusters, accounts, regions, legacy workloads, and service accounts sharing the pattern.
6. **Deploy remediation:** fix the offending layer with owner, approval, version, and rollback.
7. **Retest:** negative tests from analytics/HR API/invalid sources, positive from `payroll-api`, bypass/direct paths, and regressions.
8. **Risk decision:** reviewer and risk owner inspect evidence, assess current residual risk, decide next steps/authorized exceptions, and monitor drift.

### 19.3. Sample finding record

| Field | Illustrative value |
| --- | --- |
| Finding ID | `FIND-MS-01` |
| Risk / requirement | `ZT-MS-R02` / "Analytics must not connect to Payroll DB" |
| Source / destination | `analytics-job` -> `payroll-db`, TCP/5432 |
| Expected / actual | Deny / Allow in legacy staging namespace |
| Evidence | `EV-MS-TEST-02`, effective policy snapshot, job/connection traces |
| Data impact | Sensitive payroll DB; real record access unverified |
| Root-cause hypothesis | Policy selector missed legacy pod or another broad rule applied |
| Immediate action | Restrict connection path after confirming business impact |
| Remediation owner | Platform security engineer |
| Verifier | QA/Security assurance reviewer |
| Retest criteria | Analytics denied; `payroll-api` allowed; direct paths/DR scope verified |
| Current residual | Unreduced because unauthorized path can connect |
| Target residual | Expected level after closing path and checking DB permissions |
| Decision authority | Product/data risk owner or delegated authority |

### 19.4. Current, target, and inherent risk

- **Inherent risk:** expected risk level prior to controls, under stated assumptions.
- **Current residual risk:** remaining risk given **currently existing** controls and evidence.
- **Target residual risk:** expected post-remediation level, achieved only once planned conditions are verified.

| Status | Assessment rule |
| --- | --- |
| NetworkPolicy designed and reviewed | Design evidence only; never automatically lowers current risk |
| IaC merged, not yet deployed | Intended implementation; current remains at observed state |
| Deployed without dataplane tests | Implemented/unverified; do not claim Pass |
| Positive/negative/bypass tests pass in scope | Basis for authorized re-assessment of current residual risk |
| Label spoofing or alternate route discovered | Reopen finding/risk; review effectiveness and blast radius |

Never mechanically add risk-reduction credit when CNI, mesh, and cloud groups rely on the same easily compromised control plane/identity mapping. **Control independence** must be architecturally proven.

## 20. Policy as Code, CI/CD, and change control

### 20.1. Why manage policies like software artifacts?

Micro-segmentation shifts as services deploy, workers spin up, ports change, clusters/regions migrate, or DR activates. Policies need versioning, reviews, testing, and controlled deployment to prevent both **unintended openings** and **business disruptions**.

A sound workflow:

1. Owner proposes flow: source, destination, protocol, data, rationale, duration, risk, and accountable owner.
2. Security/platform reviews selectors/identities, label-assignment rights, egress, and bypasses.
3. Static checks catch wildcards, open-all, empty selectors, missing owners, or out-of-scope policies per internal standards.
4. Positive/negative tests in representative environments; test dependencies like DNS, KMS, logging, and backups.
5. Approve per risk tier; record policy version, commit/build, release context.
6. Canary/phased rollout with rollbacks; gather telemetry and verify effective state.
7. Reconcile Git/IaC with runtime; open findings on drift.
8. Periodically review unused allow rules and overdue exceptions.

### 20.2. Static checks are not enough

A linter can confirm `ingress: []` or valid label selectors. Yet linters **cannot verify** pods match selectors, CNIs enforce them, sources cannot spoof labels, or production lacks another broad rule. Coordinate checks:

| Check | Value | Limitation |
| --- | --- | --- |
| YAML/schema validation | Policy matches API structure | Does not prove runtime semantics |
| Policy-as-code static rules | Detects overly broad rules, missing owners/expiry | May miss inherited permissions |
| Unit/policy decision tests | Tests selector matching and intended rules | Does not prove traffic is blocked |
| Integration/behavioral tests | Verifies real connectivity in representative environment | Represents only tested CNI/topology/scope |
| Runtime reconciliation | Detects drift between desired and effective policies | Requires knowing authoritative source |
| Event-to-response tests | Proves monitoring and handling operate | Does not guarantee detecting all behaviors |

### 20.3. Change triggers

Reassess whenever:

- Adding services, APIs, databases, queues, storage, or ports.
- Moving workloads to other hosts, clusters, accounts, regions, or clouds.
- Changing CNI/mesh/agents or NAT/service discovery mechanisms.
- Modifying labels, namespace structures, service accounts, RBAC, or identity issuance.
- Changing backup/restore, failovers, or management planes.
- Discovering attack paths, bypasses, incidents, drift, or policy-induced outages.
- Policies/exceptions expire or owners change.

Never keep old evidence marked Pass after a change invalidates its representativeness.

## 21. Exceptions, legacy systems, and balancing availability

Not every workload can migrate immediately to service-identity policies. Examples include legacy databases with static IPs, vendor agents needing specific ports, or month-end jobs. **Exceptions are not automatic failures** if governed transparently, bounded, and paired with risk-mitigating controls. The problem is permanent, ownerless, or unverified exceptions.

### 21.1. Auditable exception template

| Field | What to record |
| --- | --- |
| Exception ID | Identifier and version |
| Asset / workload / flow | Source, destination, protocol, environment, tenant |
| Business justification | Why standard controls cannot apply yet |
| Risk and impact | Opened attack path and consequences |
| Compensating controls | IAM/DB ACLs, JIT, monitoring, proxies, or narrow network paths |
| Approval authority | Authorized acceptor within scope |
| Validity | Effective date, duration, and expiry triggers |
| Review and removal plan | Owner, replacement milestones, deadline |
| Evidence | Runtime rules, access tests, reviews, and audits |

### 21.2. Example of a dangerous exception

"Allow all workloads to reach DB on TCP/5432 because a legacy job sometimes needs it" **is not a quality exception**. Identify the job's true service identity, schedule, sources/targets, and rationale; if identity-based enforcement is impossible, use a narrower policy with expiring compensating controls.

### 21.3. Availability is also an assurance goal

Default deny blocks malware, yet an allowlist missing DNS, KMS, or health probes can trigger outages. Maintain:

- Business SLOs and downtime/latency acceptance criteria.
- Policy-change impact analyses.
- Positive tests and dependency rehearsals.
- Canary/gradual rollouts, monitoring, and approved rollbacks.
- Verified DR/recovery scenarios.

An outage never justifies arbitrarily switching to allow-all. Emergency procedures must define authority, scope, time limits, telemetry, and post-reviews.

## 22. RACI: who owns flows, who verifies?

**R = Responsible**, **A = Accountable**, **C = Consulted**, **I = Informed**. Illustrative matrix for Product Owner (PO), Security Architecture (SEC), Platform/Network (PLAT), Application Engineering (ENG), QA/Assurance (QA), Operations/SOC (OPS), and Risk Authority (RISK).

| Activity | PO | SEC | PLAT | ENG | QA | OPS | RISK |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Define assets, requirements, and business flows | **A/R** | C | R | R | C | C | I |
| Threat modeling and risk scenarios | R | **A/R** | C | R | C | C | C |
| Design workload ingress/egress policies | C | **A** | **R** | R | C | C | I |
| Protect labels/identities/policy privileges | I | C | **A/R** | R | C | R | I |
| Deploy and roll back CNI/cloud/host policies | C | C | **A/R** | R | C | R | I |
| Execute positive/negative/bypass/failure tests | C | C | R | R | **A/R** | R | I |
| Monitor events/drift and triage | I | C | R | C | C | **A/R** | I |
| Remediate policy flaws and verify deployment | C | C | **A/R** | R | R | R | I |
| Consolidate assurance/evidence/gaps | C | **A** | R | R | **R** | C | I |
| Decide residual risk within authority | R | R | C | C | C | C | **A** |
| Review exception expiry and legacy retirement plans | R | **A** | R | R | C | C | C |

Each illustrative row has one A so reviewers know who is accountable. Real accountability varies by organization and data; update matrices per delegated authority. Policy authors and high-risk approvers should maintain appropriate independence, avoiding self-approving exceptions.

### 22.1. Responsibilities for managed services and providers

Cloud providers may manage infrastructure-layer enforcement and logging, yet organizations must still configure **their own settings, key/identity policies, routes, and network rules**, mapping provider evidence to integration scope and recording shared responsibilities. A provider certification does not prove a customer's payroll DB policy is correct.

## 23. Metrics: measuring lateral-movement reduction with evidence

Metrics require **denominators, critical assets, collection methods, timestamps, and limits**—never just rule counts.

| KPI/KRI | How to measure | What to avoid |
| --- | --- | --- |
| **Workload inventory coverage** | Workloads with owner/classification/identity/flow map / total discovered workloads | Omitting legacy, DR, or rare jobs |
| **Flow ownership coverage** | Approved flows with owner and purpose / total flows needing decisions | Turning observed flows into approved by default |
| **Policy enforcement coverage** | Critical workloads with verified dataplane enforcement / total critical workloads | Counting YAML policies unenforced by CNI |
| **East–west deny test coverage** | Critical unauthorized paths negative-tested / total scenarios needing tests | Testing only within one node/cluster |
| **Positive dependency pass rate** | Mandatory business flows passing tests / total dependency cases | Over-blocking while claiming security passes |
| **Bypass path coverage** | Direct/alternate/node/mesh/DR paths verified / total impactful paths | Assuming all traffic hits PEPs |
| **Overbroad allow rules** | Wildcards/broad subnets/unowned rules by risk and age | Counting rules without blast-radius context |
| **Policy drift time-to-detect** | Time from unapproved runtime change to event/triage | Ignoring missed changes |
| **Policy propagation lag** | Time from approved change to effective state across nodes/regions | Tracking only controller success messages |
| **Unverified/stale evidence** | Controls lacking tests or stale post-change | Converting Unknown into N/A |
| **Exception age** | Overdue exceptions lacking compensating controls or owners | Leaving allow-all active indefinitely |
| **Policy-related incident recovery** | Time and impact recovering from rule-induced outages | Sacrificing security goals for availability |
| **Event-to-response effectiveness** | Deny/test events logged, alerted, triaged, acted per target / total test events | Counting only logged events while dropping unlogged ones |
| **High-risk findings aging** | Open flaws awaiting retest by severity and affected assets | Closing tickets without runtime checks |

### 23.1. Interpreting metrics by risk

Suppose 96/100 workloads have `NetworkPolicy`, yet the remaining four are Payroll DB, KMS proxy, backup agent, and privileged management service. You cannot report "96% of workloads are safe." State:

> "96/100 discovered workloads have declared policies; only a subset have behavioral tests. The four missing workloads include our most sensitive assets and require owners, exposure reduction, and priority verification. There is insufficient basis to conclude 96% of lateral movement is prevented."

A denied network connection does not prove data cannot leak via legitimate APIs; fewer incidents do not by themselves prove micro-segmentation caused it. **KPIs must match tested claims** without over-extrapolation.

## 24. Common mistakes in micro-segmentation

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling subnet/VLAN splits micro-segmentation. | Broad connectivity persists inside each zone. | Inventory and constrain workload-to-workload flows. |
| Treating private subnets as trusted. | Compromised hosts move laterally. | Verify sources, targets, actions, and resource policies. |
| Turning all observed traffic into allowlists. | Legitimizes unneeded or suspicious flows. | Owner approvals, threat/risk, and necessity reviews. |
| Enabling default deny across production at once. | Blocks DNS, backups, payroll jobs, causing outages. | Discovery, simulation, canaries, rollbacks, positive tests. |
| Locking ingress while ignoring egress. | Compromised workloads still exfiltrate data. | Egress risk assessments, proxies/allowlists, monitoring. |
| Using overly broad CIDR allowlists. | Scaling/co-located hosts exceed intended scope. | Appropriate workload/identity selectors and label controls. |
| Assuming CNI accepting YAML means enforcement. | Creates false security confidence. | Verify CNI capabilities, dataplane, and behavioral tests. |
| Ignoring other policies selecting the same pod. | Effective rules turn broader than intended. | Check combined effective rules and test unauthorized sources. |
| Confusing AND/OR in `namespaceSelector` and `podSelector`. | Allows more namespaces/pods than intended. | Review YAML structure and test source lists. |
| Granting broad label/tag-editing rights. | Attackers self-label as trusted to gain allow. | RBAC/admission, deployment identities, and audits. |
| Treating mTLS as complete authorization. | Valid callers hit wrong endpoints or cross tenants. | L7/service policies and resource authorization. |
| Testing only hostnames, skipping direct IPs. | Alternate endpoints bypass. | Test direct routes, storage, nodes/hosts, and admin planes. |
| Ignoring DNS, NAT, proxies, and return traffic. | False test failures or mis-enforced policies. | Trace packet paths, statefulness, and test in realistic environments. |
| Testing only happy paths. | Unknown whether unauthorized flows block. | Positive, negative, bypass, and failure tests. |
| Using `connection refused` as proof of deny. | May simply mean no service is listening. | Pair with listener/allowed-source controls and effective policies. |
| Skipping DR, scheduled jobs, or legacy agents. | Rare flows break when urgently needed. | Schedule-based rehearsals and failover scenarios. |
| Policy controller failure opens allow-all. | Fail-open creates huge blast radius. | Approved bounded fail-safes/fallbacks and tests. |
| Reporting "100% coverage" by policy count. | May miss critical assets. | Use inventory denominators, effective coverage, and risk weighting. |
| Closing findings when PRs merge. | Runtime rules may lag or have bypasses. | Deployment verification, retests, and risk decisions. |
| Skipping data authorization after segmenting networks. | BOLA/IDOR and wrong-purpose access persist. | Enforce permissions at API, DB, storage, and keys. |

## 25. Practical exercise: micro-segmentation for a hospital management platform

**Scenario:** a system serving multiple clinics uses `frontend`, `appointment-api`, `patient-record-api`, `payroll-api`, medical records DB, payroll DB, `notification-worker`, analytics, audit platform, object storage, KMS, backup vault, and CI/CD runners. Some workloads run on Kubernetes, others on legacy VMs and cloud managed databases.

Administrators state the entire infrastructure sits in a private network. However, preliminary checks reveal:

- `notification-worker` can open TCP connections to the medical records DB even though it only needs to call the notification API.
- The analytics job shares a cloud role with `patient-record-api`, reaching multiple resources.
- Kubernetes `NetworkPolicy` declares default deny, yet one legacy namespace has no selected policies.
- A developer can alter production workload labels to match allowlists.
- Service mesh covers new apps only; legacy VMs and backup-agent paths bypass the mesh.
- An egress rule opens all outbound CIDRs because "DNS is needed."
- New network policies broke DR failover; no rehearsal was run.
- Audits collect deny logs, yet lack an alert owner or triage plan.
- Medical records DB accepts only valid services, yet the API risks returning another clinic's record if the ID is known.

### 25.1. Task set

1. **Classify assets:** list at least 12 assets/workloads with owners, classification, identities, environments, tenants/clinics, data flows, and criticality.
2. **Threat model:** at least eight scenarios covering host compromise, lateral movement, label spoofing, service account misuse, arbitrary egress, VM/mesh bypass, DR failure, and cross-tenant data access.
3. **Communication graph:** diagram north–south/east–west flows across users, APIs, DBs, brokers, object storage, backups, and admin planes; assign flow IDs.
4. **Flow allowlist:** each flow includes source, destination, protocol/port, direction, owner, business justification, effective identity, and review triggers.
5. **Layer policies:** assign Kubernetes, cloud SG, VM host firewall, service mesh, or app resource policies per path; highlight uncovered enforcement gaps.
6. **Kubernetes rules:** write default-deny and allow policies for `patient-record-api -> patient DB`; explain why ingress/egress need separate review, selector semantics, and label governance.
7. **Egress controls:** replace the broad CIDR rule with minimal destinations, approved DNS dependencies, and telemetry; note FQDN limits when using standard `NetworkPolicy`.
8. **Test plan:** at least 12 tests covering positive/negative/bypass/failure—including direct IP, spoofed-label workloads, DNS, legacy hosts/VMs, managed DBs, DR, and policy controller outages.
9. **Evidence manifest:** include source/destination IDs, policy versions, CNI/agent scope, environment, timestamps, expected/actual, reviewers, limitations, finding refs, and protected artifact store.
10. **Remediation:** write findings for developers editing production labels and `notification-worker` reaching medical records DB; define containment, owners, deadlines, retests, and risk decisions.
11. **Separate Zero Trust layers:** demonstrate segmentation blocks network paths yet **does not** replace record-level authorization or multi-tenant data permissions.
12. **Governance:** create RACI, legacy VM exceptions, change triggers, risk-prioritized enforcement roadmap, and rollback/DR rehearsals.
13. **Assurance report:** distinguish Pass, Partial, Failed, and Unknown; state network control coverage, admin bypasses, recovery capability, and residual risks.

### 25.2. Grading criteria

Passing submissions let reviewers trace:

**Asset + workload identity -> approved flow -> threat/risk -> policy/control -> actual enforcement point -> tests & evidence -> finding -> remediation/retest -> residual risk -> authorized decision.**

Architecture diagrams or syntactically valid YAML alone are insufficient. Submissions must show **permitted paths working, unauthorized paths blocked, and evidence for both**. All tests must use authorized environments/accounts and synthetic data, avoiding disruption or real patient data disclosure.

## 26. Self-check questions

**1. How does micro-segmentation differ from VLAN/subnet splitting?**  
Micro-segmentation restricts communication granularly by workload/service/identity or small groups; traditional segmentation typically controls coarse network zones. Both can work together.

**2. Why does micro-segmentation fit Zero Trust?**  
Because it eliminates assuming workloads on the same network can connect freely, permitting only justified flows and shrinking blast radius if a workload is compromised.

**3. What is east–west traffic?**  
Traffic between workloads/services within or across internal zones. Micro-segmentation particularly targets these flows alongside external north–south traffic.

**4. Is an ingress rule allowing TCP/5432 sufficient for all DB flows?**  
No. Check source identity, source-side egress, other matching policies, DB credentials, and business authorization.

**5. Does "NetworkPolicy accepted by Kubernetes API" prove enforcement?**  
No. The CNI/network plugin must support and enforce it; runtime policy readbacks and behavioral tests are needed.

**6. Why are labels a trust boundary?**  
Because if attackers or unauthorized workloads can self-assign allowed labels, selectors grant unintended access. Proper RBAC/admission and deployment identities are needed.

**7. Does a namespace with default deny block all traffic in every case?**  
Not automatically. Other allow policies and traffic/paths outside enforcement semantics may exist depending on CNI/platform.

**8. Does standard NetworkPolicy universally block by hostname and HTTP method?**  
No. FQDN/L7 capabilities belong to specific extensions or proxies/service meshes and must be verified.

**9. Does mTLS between two services replace API authorization?**  
No. mTLS authenticates peers/protects channels; backends still must enforce action, tenant, and record permissions.

**10. Why are negative tests alone insufficient?**  
Because systems might block legitimate flows too. Positive tests prove required business dependencies run within scope.

**11. Why does `connection refused` not always prove a firewall deny?**  
Because an unlistening port or service crash also produces refused. Pair with controls, effective rules, and telemetry to differentiate causes.

**12. What do egress restrictions help stop?**  
They limit reachable destinations, curbing certain exfiltration/lateral-movement paths. They do not replace minimization, DLP, encryption, or data authorization.

**13. How do you prove a new policy does not break backups/DR?**  
Inventory dependencies, run positive tests and scoped failover/restore drills, measure availability, and reconcile expected/actual outcomes.

**14. Can a figure like "98% policy coverage" conclude data is safe?**  
No. Examine asset criticality, dataplane enforcement, bypass coverage, findings, and unverified paths.

**15. When can the finding about analytics accessing Payroll DB be closed?**  
Once effective policies are fixed/deployed, analytics denies and `payroll-api` allows within scope are tested, similar paths reviewed, verified by reviewers, and risk decisions updated.

**16. When must policies and evidence be re-evaluated?**  
Whenever workloads, labels, identities, ports, clusters/regions, CNIs/meshes, data flows, DR, owners, threats, or incidents change—plus at approved periodic reviews.

## 27. Summary

**Micro-segmentation divides and controls inter-workload connection paths to cut implicit trust, block unneeded flows, and curb lateral movement if a component is compromised.** The essence is not writing massive numbers of firewall rules, but identifying **assets and required flows**, placing enforcement close to sources/destinations, protecting identities/labels, governing ingress and egress, and maintaining provable isolation.

In **SECURITY_SECURITY_ASSURANCE**, follow **workload inventory & communication graph -> threat model/risk -> requirements -> policy design/owners -> CNI/cloud/host/mesh enforcement -> positive/negative/bypass/failure tests -> evidence/provenance -> findings/remediation/retests -> residual risk -> decisions -> continuous monitoring**. An existing NetworkPolicy or enabled service mesh does not alone prove success. Only with evidence covering both permitted and blocked paths, transparency on unverified gaps, and re-reviews upon change does micro-segmentation genuinely advance Zero Trust assurance across development and operations.
