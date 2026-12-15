# Tenant-Based Segmentation: Isolating Customers in Shared Network Infrastructure

A SaaS platform can serve hundreds of enterprises on shared infrastructure. Each enterprise is a **tenant**: with its own users, configurations, data, and access rights. If segmentation is flawed, a bug in an application, network rule, or request router can allow access to another tenant's resources even when each user authenticated validly.

**Tenant-based segmentation** is the practice of creating, enforcing, and verifying boundaries so that traffic and access permissions for tenant A do not implicitly bleed into tenant B. Within the **SECURITY_NETWORK_SECURITY** module, this connects network segmentation, firewalls, VPN/ZTNA, connection authentication, IDS/IPS, DNS protection, and cloud with **threat modeling** and flow monitoring. The ultimate goal is not merely carving out more subnets, but preventing **unauthorized cross-tenant access** across network, service, data, and control planes.

## 1. Tenants, Trust Boundaries, and Isolation Goals

### 1.1. How Tenants Differ from Users, Roles, and Environments

| Concept | Meaning | Example |
|---|---|---|
| **Tenant** | Customer unit or organizational domain with its own assets and policies | Company A and Company B both use a SaaS accounting app |
| **User** | A principal belonging to a tenant or holding delegated rights | An employee of Company A |
| **Role** | Permission group within a defined scope | `accountant`, `tenant-admin`, `platform-support` |
| **Resource** | Object requiring protection | Invoices, backups, databases, buckets, queues |
| **Environment** | Deployment environment, potentially hosting multiple tenants | `production`, `staging` |
| **Security zone** | Domain applying a uniform set of security controls | Internet, edge, workload, data, management |

One tenant has many users; one user may hold permissions across multiple tenants. **Identically named roles in two tenants never merge permissions across both.** Systems must bind every check simultaneously to **identity, active tenant, resource, and operation**.

A **trust boundary** is where trust levels or administrative authority change. Always evaluate authorization boundaries between two distinct tenants, even if they share a VPC, cluster, namespace, or database table. Separate network domains enforce part of the policy, yet do not prove the application verified the right tenant.

### 1.2. Four Security Goals of Segmentation

1. **Confidentiality:** tenant A's data, tokens, secrets, and logs cannot be read by tenant B.
2. **Integrity:** tenant A cannot modify tenant B's configurations, records, or resources.
3. **Availability:** errors or abnormal load from one tenant cannot easily exhaust shared resources and take down other tenants.
4. **Accountability:** administrative actions, network paths, and business requests carry enough tenant context for investigation without exposing sensitive data.

How to phrase a solid control requirement: **"Workloads belonging to tenant A may connect only to approved services of tenant A; every request to read an invoice must verify that the principal holds permission in the tenant owning that invoice."** Saying "the two tenants sit in different subnets" does not yet define data-tier authorization.

## 2. Tenant Isolation Models

Isolation levels should align with data sensitivity, customer commitments, operational needs, and cost. Three common models:

| Model | Typical Architecture | Advantages | Limitations and Areas to Protect |
|---|---|---|---|
| **Silo / dedicated** | A separate account/project/subscription, VPC, cluster, or service stack per tenant (as chosen) | Reduces shared components; easy to enforce independent resource/privilege limits | Higher cost and ops overhead; shared control plane, CI/CD, DNS, or monitoring can still bridge tenants |
| **Pool / shared** | Multiple tenants share APIs, workers, databases, and networks, distinguished by `tenant_id` and policy | Optimizes resources, simplifies feature rollout | Heavily dependent on tenant context, object-level authorization, data isolation, and quotas |
| **Bridge / hybrid** | Shared API/gateway, while data, workers, or sensitive assets are separated per tenant | Balances cost and protection level | Routing and tenant-to-resource mapping are sensitive points; shared components reach multiple domains |

**Logical isolation** and **infrastructure isolation** are not binary true/false states. A system may separate databases per tenant on a shared cluster, or use separate VPCs while sharing an IdP, secret manager, and deployment pipeline. Explicitly document **what is separated** and **what remains shared**.

### 2.1. Isolation Layers Within a System

| Layer | Per-Tenant Controls | Examples |
|---|---|---|
| **Network** | VPC/VNet, subnets, security groups, firewalls, CNI NetworkPolicy, egress | Workload A cannot open TCP to database B |
| **Connection/service** | mTLS/workload identity, service authorization, gateway routing | Only service identity A can call internal API dedicated to A |
| **Application** | Verify tenant context, per-object authorization | User in A cannot request `invoiceId` belonging to B |
| **Data** | Separate database/schema/table; row-level security; scoped bucket/prefix policies and keys | Queries return only records belonging to the authenticated tenant |
| **Compute/resources** | Quotas, limits, queues, connection pools, autoscaling | Tenant A cannot exhaust all workers serving B |
| **Control plane** | IAM/RBAC, rights to edit tags/labels, deployments, secrets, and audits | Operators for tenant A cannot alter policies for tenant B |

A major pitfall is implementing segmentation at one layer and expecting other layers to inherit that boundary automatically. **Network policies do not replace business authorization; a tenant ID in data does not block network connections.**

## 3. Diagramming Tenant Data Flows and Trust Boundaries

Suppose an invoicing platform has a shared gateway and two separate processing environments:

~~~mermaid
flowchart LR
    subgraph EXT["Internet: customer devices"]
        UA["Tenant A Users"]
        UB["Tenant B Users"]
    end
    subgraph EDGE["TB1: Shared zone - gateway and authentication"]
        G["API gateway"]
        AUTH["Verify identity and tenant context"]
        G --> AUTH
    end
    subgraph A["TB2A: Tenant A workloads"]
        WA["Invoice API A"]
        DA[("Invoice Store A")]
        WA -->|"TLS / data auth A"| DA
    end
    subgraph B["TB2B: Tenant B workloads"]
        WB["Invoice API B"]
        DB[("Invoice Store B")]
        WB -->|"TLS / data auth B"| DB
    end
    subgraph CTRL["TB3: Shared control plane"]
        P["Policy / identity / deploy"]
        LOG[("Access-controlled centralized logs")]
        P --> WA
        P --> WB
    end

    UA -->|"HTTPS / request"| G
    UB -->|"HTTPS / request"| G
    AUTH -->|"Verified flow for A"| WA
    AUTH -->|"Verified flow for B"| WB
    WA -.->|"Event with tenant context"| LOG
    WB -.->|"Event with tenant context"| LOG
~~~

The diagram **illustrates a bridge model**. Forwarding to A/B relies on verified tenant context per policy; arrows show permitted paths and do not imply every user can call both branches. Return flows, DNS, backups, and management connections are omitted for clarity; include them in real assessments.

### 3.1. Boundaries to Define

- **TB1 — users to gateway:** HTTP payloads, tenant names in URLs/hostnames/headers, and client-supplied cookies must all be treated as untrusted input. The gateway must authenticate context before selecting sensitive routes.
- **TB2A/TB2B — per-tenant services:** traffic from gateway to workloads must be constrained by policy. Resources of A and B do not gain mutual access merely because the same organization operates them.
- **TB3 — shared management systems:** deployment pipelines, secret issuers, controllers, log collectors, and support staff can touch multiple tenants. This is a **high-privilege domain**, requiring authorization, change control, and independent monitoring.
- **Data boundaries:** whether using separate DBs or a shared DB, query permissions must be bound to the record's owning tenant and caller role.
- **Third-party boundaries:** IdPs, email providers, message brokers, object storage, or partner APIs may handle multi-tenant data; define permissions and tenant context transmitted outward.

In a pooled API model, a single instance can serve A and B on the same process. There is **no network boundary between two requests inside the same process**; preventing tenant leakage depends directly on authN/authZ, state management, and application data handling.

### 3.2. Sample Flow Inventory Table

| ID | Source → Destination | Data | Key Controls |
|---|---|---|---|
| F1 | Browser A → gateway | Token/cookie, request, and input tenant ID | TLS, token/session verification, tenant membership, rate limiting |
| F2 | Gateway → API A | Verified tenant context, business operation | Controlled routing, upstream auth/mTLS where appropriate, prevent bypass |
| F3 | API A → DB A | Tenant A invoice queries | Least-privilege DB account, network open only for needed flow, API/DB authz |
| F4 | API A/B → shared logs | Event, request ID, tenant ID, status code | Redact PII/tokens, least-privilege IAM, isolate log read access |
| F5 | Platform operator → control plane | Policy, secret, config, and routing changes | SSO/MFA, authorization, approvals, and auditing |
| F6 | Tenant workload → third-party API | Permitted business data | Egress policy, destination verification, data minimization, quotas, identity |

During investigations, know **where tenant context is established, how it is authenticated and propagated across hops, where allow/deny decisions occur**, and what paths could emerge if a component is compromised.

## 4. Tenant Identity and Authorization Before Routing

### 4.1. Never Trust a Tenant ID Merely Because the Client Sent It

Example request:

~~~http
GET /api/tenants/tenant-b/invoices/4821 HTTP/1.1
Host: billing.example.test
Authorization: Bearer <redacted-token>
X-Tenant-ID: tenant-b
~~~

The `X-Tenant-ID` header, URL path, and `Host` can all be set freely by the client. The application must verify the token/session, confirm **whether the principal belongs to the selected tenant**, and then check permissions for **invoice 4821**. If the token is valid for tenant A while the client requests tenant B, reject unless explicit cross-tenant authority exists.

A signed access token is also insufficient if the receiver ignores `iss` (issuer), `aud` (audience), expiration, signature, or permitted usage scope. Tenant claims are trustworthy only when issued/verified by an authoritative component with unambiguous semantics for the target application.

**Rule:** a tenant ID in a URL, header, or message is only a **requested value**, never standalone proof of access rights.

### 4.2. Request Processing Flow

~~~mermaid
sequenceDiagram
    participant U as Tenant A User
    participant G as Gateway / AuthN
    participant API as Invoice API
    participant DB as Data Store
    U->>G: GET /tenants/A/invoices/42
    G->>G: Verify session/token and tenant membership
    G->>API: Pass verified context over trusted channel
    API->>API: Check permission to read invoice 42 in tenant A
    API->>DB: Query scoped to tenant A
    DB-->>API: Results matching query filter/policy
    API-->>U: Permitted data or appropriate error
~~~

The diagram assumes the gateway verified identity and passed context securely. The API service must still **authenticate the context source** or validate the forwarded token; never trust a header that could arrive directly from the Internet via a bypass path.

If an employee holds rights across multiple tenants, **switching active tenants** must be bound to granted permissions and logged. Never store tenant context in global variables shared across requests, reused thread-local memory, or unisolated connection pools.

### 4.3. Data-Tier Defenses

For shared tables:

~~~sql
SELECT id, amount, status
FROM invoices
WHERE tenant_id = :authorized_tenant_id
  AND id = :invoice_id;
~~~

`:authorized_tenant_id` must derive from the **authenticated and authorized context**, never directly from query parameters or headers. Bind parameters securely to prevent SQL injection.

**Row-Level Security (RLS)** can be added where the database supports it, or isolation via separate schemas/databases. However, RLS protects effectively only when the DB role lacks bypass rights, policies cover both reads and writes, tenant context is bound safely per request/transaction, and context cannot leak across connection pools. **Both application tenant filtering and RLS must undergo cross-tenant testing.**

In separate-database models, inspect the **tenant → connection/secret/database mapping**. Choosing the wrong connection string can still return another tenant's data even when the network is split into two zones.

## 5. Tenant-Based Network Isolation in the Cloud

### 5.1. Selecting the Right Isolation Unit

| Option | Isolation Scope | Common Controls | Limitations |
|---|---|---|---|
| **Separate account/project/subscription** | Control plane and resources sit in distinct cloud units | Org IAM, top-level policies, intentional peering/private links | Central admin and CI/CD pipelines may still span domains |
| **Separate VPC/VNet inside one admin unit** | Isolated routing and network spaces | Route tables, SG/NSG, firewalls, separate endpoints | Same account still shares IAM/control plane |
| **Separate subnets/security groups** | Groups resources and restricts connections | Default deny at destination, open ports only to valid sources | Separate subnets do not stop cross-tenant actions via cloud APIs or shared apps |
| **Namespaces/NetworkPolicies in a shared cluster** | Groups Pods by namespace/label with L3/L4 policies | CNI policies, RBAC, admission, quotas | Shared kernel/nodes and cluster control plane; verify CNI scope |
| **No network split; app/data tenant isolation** | Shared pooled infrastructure | AuthN/AuthZ, RLS, quotas, observability | Network cannot block lateral interference between requests in the same process |

Using **private IPs**, NAT, VPNs, or separate subnets does not prove workloads are trustworthy. Pair with workload identities, mTLS where needed, least-privilege IAM/DB rights, and admin path controls.

### 5.2. Provider Implementation Notes

- **AWS:** separate accounts/VPCs, security groups, network ACLs, IAM, and SCPs per scope. SG rules reference security groups or CIDRs per platform capability; **EC2 tags do not automatically become SG source/destination selectors**. IAM tags/ABAC govern cloud APIs, not TCP traffic between two hosts.
- **Azure:** separate subscriptions/resource groups/VNets, applying NSGs, Azure Firewall, and private endpoints per architecture. Resource groups are primarily management scopes; isolating traffic requires matching network and permission configs.
- **Google Cloud:** separate projects/VPCs, applying firewall rules/policies, service accounts, and IAM. Network tags or service account identities can select targets in supported rule types; verify policy versions and tag-editing rights.
- **Hybrid/on-premises:** VLANs/VRFs, routing domains, firewalls, ACLs, VPN/ZTNA, and NAC devices help separate customer connectivity. Management channels, DNS, hypervisors, and backups still need separate rules.

No universal "tenant tag" automatically creates network segmentation across every platform. Determine **who can assign tags, attach SGs/roles, how policies propagate, and how existing connections are handled when membership is revoked**.

### 5.3. East–West and North–South Traffic

- **North–south:** Internet/partners → edge → tenant workloads; authenticate tenants at ingress, route to the right domain, and restrict public endpoints.
- **East–west:** APIs/workers → DBs, caches, brokers, and tenant services; use explicit allow policies and block A → B by default.
- **Control plane:** CI/CD, IAM, secret managers, cluster/cloud management, logging servers; restrict cross-tenant rights and audit every change.
- **Egress:** tenant workloads → Internet, DNS, partner APIs, cloud services; govern destinations/data types/identities per tenant, preventing access to management nets, metadata services, or other tenants' assets.

Consider dedicated **DNS** or resolver policies if tenants have private domains/services. DNS resolving the right destination IP does not grant connection permissions; DNSSEC or encrypted DNS does not replace firewalls, TLS, and authorization.

## 6. Kubernetes: Separating Namespaces and NetworkPolicies by Tenant

Suppose tenant A owns namespace **`tenant-a`** with two Pod groups: **`app=invoice-api`** and **`app=invoice-db`**. Tenant B owns namespace **`tenant-b`**. Illustrative goal: default-deny ingress/egress for Pods in tenant A and open only API A → DB A on TCP/5432.

### 6.1. Default Policy and Specific Flow

~~~yaml
# 1. Isolate ingress and egress for all Pods in tenant-a.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: tenant-a
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
---
# 2. DB A accepts ingress only from invoice-api in the same namespace.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-api-to-db-ingress
  namespace: tenant-a
spec:
  podSelector:
    matchLabels:
      app: invoice-db
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: invoice-api
      ports:
        - protocol: TCP
          port: 5432
---
# 3. API side is permitted to open connections to DB A.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-api-to-db-egress
  namespace: tenant-a
spec:
  podSelector:
    matchLabels:
      app: invoice-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: invoice-db
      ports:
        - protocol: TCP
          port: 5432
~~~

This is an **example of a single backend flow**. Applied verbatim, other flows in tenant A (users/gateway → API, DNS, logging, secret fetch, backups, software updates...) remain blocked unless matching allow policies are added. Before using in production, inventory legitimate flows and open those exact paths.

Common pitfalls explained:

1. `podSelector: {}` at `spec` level selects **every Pod in the NetworkPolicy's namespace**.
2. A `podSelector` appearing alone inside a `from` or `to` peer selects **Pods in the same namespace as the NetworkPolicy**. Thus, the rule above never admits `invoice-api` from tenant B simply due to matching label names.
3. Ingress and egress are evaluated in **two independent directions**: the target Pod must permit ingress, and an egress-isolated source Pod must hold a matching egress rule.
4. Standard NetworkPolicies **aggregate allow permissions**; another policy selecting DB and opening broad ingress can still admit tenant B. Standard Kubernetes NetworkPolicy has no higher-priority explicit deny rule.
5. The CNI/network plugin must **enforce NetworkPolicy**. Creating YAML objects alone does not prove traffic is blocked.

### 6.2. Allowing DNS When Required

In a typical cluster, DNS runs in namespace **`kube-system`**. You can add a dedicated DNS egress policy, provided you **verify actual DNS Pod labels and how the CNI handles the DNS Service**:

~~~yaml
# Illustrative; verify label k8s-app=kube-dns on your cluster before use.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns-egress
  namespace: tenant-a
spec:
  podSelector: {}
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
~~~

Within a single peer, `namespaceSelector` and `podSelector` in the same list item evaluate as **AND**: DNS Pods with the target label inside `kube-system`. Writing two separate `to` entries creates **OR** and can allow far more targets than intended.

**Operational note:** some clusters use NodeLocal DNSCache, CoreDNS with different labels, or Service/NAT paths observed differently by NetworkPolicy and CNI. Adapt the illustrative rule to real deployments and test from a Pod in tenant A. Never open egress to all addresses just to fix DNS errors.

### 6.3. Namespaces Are Not Complete Security Boundaries

A namespace is a resource-grouping and RBAC-scoping mechanism. It does not automatically place firewalls, isolate kernels, constrain cluster admins, or enforce encryption. To isolate tenants via namespaces, add:

- **RBAC/IAM:** tenant A must not create, modify, or delete workloads, policies, secrets, or security labels in namespace B.
- **Admission/pod security:** restrict privileged Pods, `hostNetwork`, `hostPath`, capabilities, and node access per policy; assess risks from high-privilege workloads.
- **NetworkPolicy/CNI:** default-deny ingress/egress where appropriate and test cross-namespace traffic.
- **Service accounts and secrets:** give each tenant/workload distinct identities rather than sharing broad cloud permissions or default tokens.
- **Quotas and limits:** `ResourceQuota`, `LimitRange`, HPA, and shared-service protections to limit one tenant exhausting Pods/connections.
- **Data and observability:** PersistentVolumes, object storage, logs, metrics, and backups require separated access controls.

Users with cluster-admin or node-level privileges can bypass namespace boundaries. For mutually untrusted tenants needing strong isolation, evaluate **separate clusters or accounts, additional runtime isolation, and separated management domains**.

## 7. Shared Services Are Cross-Boundary Points

In most multi-tenant platforms, not every component can be fully duplicated. Shared systems require dedicated policies:

| Shared Component | Cross-Tenant Risk | Controls to Inspect |
|---|---|---|
| **API gateway/ingress** | Routing to wrong tenant, trusting forged headers, cache returning wrong data | Verify context, validate routing, strip untrusted headers, tenant-scoped cache keys |
| **Service-to-service calls** | Worker A calls API B because network permits it | mTLS/identity where suitable, endpoint policies, verify tenant context at target service |
| **Shared database** | Missing tenant filter, bad RLS, connection pool retaining prior tenant | Record-level authz, restricted DB roles, transaction/context management |
| **Message broker/queue** | Consumer A receives B's events, unauthorized shared topics | Namespace/topic/producer-consumer authz, verified tenant context, dead-letter queue controls |
| **Cache** | Key collisions across tenants, A's data read by B | Key namespacing, authz and TTLs, never cache improperly scoped sensitive data |
| **Object storage** | Bad bucket/prefix policies, overly broad shared URLs | Resource-scoped IAM, time/scope-limited signed URLs, object ownership checks |
| **Logs/metrics/traces** | B's dashboard or trace visible to user A | Tenant-aware queries, IAM log read controls, redact secrets and filter data |
| **Backup/restore** | Restoring to wrong tenant or data exposure during exports | Backup ownership mapping, encryption, restore authz checks, and drills |
| **DNS/secrets/CI-CD** | One tenant's secrets, routes, or policies affecting another | Control-plane RBAC, verify deploy targets, auditing, change control |

### 7.1. Never Use Unverified Tenant Context as Authorization

Never forward an `X-Tenant-ID` header from the Internet across services and treat it as authentication. Pass tenant context **verified by the gateway over a trusted internal channel**, or use short-lived signed tokens with explicit issuer/audience and matching claims. Every receiver must check **whether the context source can be spoofed or bypassed**.

If service A is allowed to call a shared service, that proves only A's connectivity permission. The shared service must still verify whether the operation falls within a tenant that A validly represents.

### 7.2. Resource Isolation and Preventing Noisy Neighbors

A **noisy neighbor** occurs when one tenant consumes excessive CPU, memory, DB connections, storage, or bandwidth, degrading other tenants. Network segmentation limits connection paths but does not guarantee availability on its own.

Design per-tenant/identity quotas and rate limits at the API gateway, queues, workers, DB connection pools, storage, and network where supported. For strict SLAs, consider dedicated worker pools or infrastructure for high-volume tenants.

## 8. Threat Modeling Cross-Tenant Paths

Model adversaries as a legitimate user of tenant A, a compromised workload A, an over-privileged operator, or an Internet request. The case of a **legitimate user of A attempting to reach B** is vital because initial authentication succeeds.

| ID | Attack Surface | Scenario | Impact | Controls and Evidence |
|---|---|---|---|---|
| T01 | API / object ID | User A swaps invoice ID for B's ID (Broken Object Level Authorization) | Leaks or modifies B's records | Check tenant ownership per object in every API; test 403/404 properly |
| T02 | Gateway / routing | Forged tenant header used to pick backend B | Crosses into wrong tenant domain | Verify tenant context, untrusted headers stripped, block gateway bypass |
| T03 | Cluster network | NetworkPolicy selector overly broad or another allow-all exists | A connects to DB/Pod B | Audit all policies, default deny, test Pod A → Pod B blocked |
| T04 | Cloud IAM | Tenant workload shares cloud role reading bucket B | Leaks files or alters B's resources | Dedicated roles, least privilege, inspect object read paths and IAM audit |
| T05 | Shared DB | Connection pool retains previous request's `tenant_id` | Query results mix tenants | Set/reset context per transaction, strict RLS roles, concurrency tests |
| T06 | Queue/cache | Unscoped keys or overly broad topic subscribe permissions | B gets A's messages and vice versa | Tenant-namespaced partitions/keys, producer/consumer authz, cross-tests |
| T07 | Admin/control plane | Operator A edits B's labels/policies or CI/CD deploys to wrong target | Breaks boundaries and causes wide impact | RBAC/IAM, approvals, audits, policy-as-code, pipeline protection |
| T08 | Shared service | Tenant A floods load, exhausting DB connections/workers | Tenant B loses service capacity | Rate limits, quotas, resource isolation, per-tenant monitoring |
| T09 | Egress/SSRF | Workload A tricked into reaching cloud metadata or B's internal endpoint | Steals credentials or hits cross-domain assets | Egress policy, restrict metadata, URL/redirect checks, least-privilege IAM |

When prioritizing risks, evaluate **specific exploit paths, assets, sensitivity, likelihood, impact, and existing controls**. Do not assign risk ratings purely from technology names.

### 8.1. Scenario: Changing a Path Reveals Another Tenant's Data

Suppose an API exposes:

~~~http
GET /tenants/tenant-a/invoices/100
GET /tenants/tenant-b/invoices/991
~~~

User A logs in validly, yet the app checks only **for an active session** and queries the invoice by ID without matching the tenant. Both firewalls and TLS can be functioning perfectly while B's data leaks. The bug lies in **object-level authorization**, not solely the network.

Remediation: derive the principal's authorized tenants from the verified session/token; enforce resource lookups within authorized tenants; check operation and object permissions; apply RLS where suitable. Write negative tests using tenant A accounts requesting tenant B object IDs.

### 8.2. Scenario: Separate Networks, Shared Control Plane

Tenant A sits in VPC A and tenant B in VPC B, yet a single automation role can alter routes/firewalls and attach secrets for both. If that role is compromised, network boundaries can be modified or new paths opened.

Remediation: scope IAM per tenant, separate duties, use short-lived credentials, require approvals for sensitive edits, and monitor audit logs. For high isolation requirements, evaluate separate accounts/subscriptions/projects and controlled organizational permissions.

## 9. Tenant-Based Segmentation Design and Deployment Workflow

### Step 1 — Define Constraints and Scope

List tenants, data types, compliance/contractual needs, committed isolation levels, and components that must be shared. Distinguish **isolation requirements** (goals) from **implementations** (specific subnets, namespaces, databases, or clusters).

### Step 2 — Draw DFDs and Inventory Flows

Map gateways, IdPs, workloads, DBs, queues, caches, logs, secret managers, DNS, backups, admin tools, and third-party APIs. For each flow, record source/destination, owning tenant, data, protocol, port, identity, enforcement point, and owner. Flag flows permitted to **cross zones**.

### Step 3 — Define Tenant Context and Administrative Authority

Choose trusted tenant-context sources, membership verification flows, resource routing logic, and inter-service context propagation. Control who can create tenants, change mappings, edit namespace labels/SGs, issue certificates, access backups, and change IAM.

### Step 4 — Design Defense in Depth

Establish **default deny** at appropriate scopes; open specific paths with firewalls, CNIs, SGs/NSGs, service identities, and app/DB permissions. Add quotas, rate limits, and logging policies. Ensure DNS, monitoring, health checks, CI/CD, and recovery workflows keep working.

### Step 5 — Positive and Negative Testing

Test A → A **allowed** per business flows and A → B **denied** across relevant layers. Cover wrong roles, wrong endpoints, wrong ports, tampered tenant claims, tag edits, autoscaling, IP shifts, colliding cache keys, expired tokens, and stale connections post-revocation.

### Step 6 — Monitor and Maintain

Aggregate firewall/flow denies, authN/authZ logs, CNI events, DB audits, and cloud IAM audits tagged with **verified tenant ID, request ID, and source service**. Never log tokens, passwords, or unnecessary personal data. Audit policy drift and admin rights when onboarding tenants, changing topologies, or updating software.

## 10. Pre-Production Verification Matrix

| Test Case | Source | Destination / Operation | Expected Outcome |
|---|---|---|---|
| P01 | Tenant A API | Tenant A DB TCP/5432 | Permitted with valid identity and DB permissions |
| N01 | Tenant A API | Tenant B DB TCP/5432 | Blocked at network boundary when DBs are separated |
| N02 | Tenant A User | View B's invoice via shared API | Denied due to missing authorization on object B |
| N03 | Pod in tenant B self-labeled `app=invoice-api` | Tenant A DB | Blocked when policies and label-assignment rights are properly enforced |
| N04 | Workload A | Bucket/secret B via cloud API | IAM or data policy denies |
| N05 | Tenant A User | Read tenant B logs or backups | Denied by data/observability permissions |
| P02 | Tenant A deploys new Pod matching policy | Approved A API/DB | Continues working after IP change without opening access to B |
| N06 | Tenant A heavy load exceeding quota | Shared workers/DB | Throttled per tenant; B maintains target service level |
| P03 | Authorized operations team | Restore tenant A | Targets only A's backup, with verification and audit |

**You cannot apply identical L3/L4 expectations to a fully pooled model:** when A and B share one process or database, segmentation must be proven primarily via application authorization checks, data policies, and state isolation.

### 10.1. Read-Only Kubernetes Inspection Commands

In an authorized cluster, these commands reconcile labels and NetworkPolicies with design:

~~~bash
kubectl get namespaces --show-labels
kubectl -n tenant-a get pods --show-labels
kubectl -n tenant-a get networkpolicies
kubectl -n tenant-a describe networkpolicy default-deny-all
kubectl -n tenant-b get pods --show-labels
kubectl -n tenant-b get networkpolicies
~~~

**Seeing YAML** proves only that policies exist in the control plane. To verify enforcement, check the CNI, review all policies affecting an endpoint, and execute positive/negative connection tests in an authorized environment. If namespaces `tenant-a`/`tenant-b` do not exist, commands return not found; never create test resources on production solely to run examples.

## 11. Practice Scenario

**Context:** A document management service hosts three tenants: A, B, and C. Gateway and API are shared; file-processing workers run in the same cluster; files live in shared object storage under prefixes `tenant-a/`, `tenant-b/`, `tenant-c/`. Currently, the API reads the tenant ID from a client-supplied header and uses a single shared cloud role authorized to read all prefixes. Workers lack NetworkPolicies, and centralized logs share one dashboard across all users.

Evaluate:

1. Which trust boundaries exist? Which components share cross-tenant permissions?
2. Why does separating namespaces reduce risk yet **fail to fix** reading the tenant from a client header?
3. How should the tenant → object storage mapping be redesigned?
4. Which ingress/egress rules and cloud roles need tightening?
5. How can you prove user A, worker A, and operator A cannot read B's data?

**Comparison hints:**

- Tenant context must be **derived or verified from authoritative identity and membership permissions**, never raw client headers. The API checks resource permissions and validates prefixes/objects against the verified tenant.
- Assign distinct identities/roles per workload/tenant, scoping IAM policies strictly to needed resources. Sharing one broad role lets a single worker flaw expose all object storage.
- Apply NetworkPolicies/segmentation between Pod groups, restrict egress, and audit secrets and deployment rights. Check cloud metadata access and service accounts too.
- Isolate log and backup read access per tenant; attach verified request ID/tenant ID to telemetry while redacting tokens and sensitive info.
- Run negative tests: account A requesting object B, worker A probing endpoint B, messages/caches using B's keys, and user A opening dashboard B. Review admin, role, and label permissions to ensure no bypasses.

## 12. Tenant Segmentation Design Checklist

- [ ] Tenants, assets, required isolation levels, and shared services are identified.
- [ ] All ingress, east–west, egress, management, DNS, logging, and backup flows appear in DFDs where relevant.
- [ ] Tenant context is verified from an authoritative identity, never solely client-supplied URLs/headers.
- [ ] API decisions and data queries bind strictly to the resource-owning tenant and authorized actions.
- [ ] Network policies permit only needed sources, destinations, directions, and ports; both ingress and egress checked.
- [ ] For Kubernetes, namespaces, labels, RBAC, service accounts, privileged workloads, and CNI enforcement are secured.
- [ ] For cloud, IAM, SGs/NSGs/firewalls, tags, and control-plane rights are assessed independently.
- [ ] Shared components (caches, queues, logs, object storage, secrets, backups) enforce tenant-scoped access.
- [ ] Rate limits/quotas protect shared resources against noisy neighbors.
- [ ] Positive flows A → A and negative flows A → B are tested across network, application, data, and management tiers.
- [ ] Audit logs carry sufficient tenant/request context for investigation without storing unnecessary secrets or PII.
- [ ] Owners, policy-update workflows, and re-verification triggers exist for tenant onboarding, role edits, scaling, failover, or migrations.

**Remember:** Tenant-based segmentation is more than splitting IP addresses or namespaces. A secure multi-tenant architecture requires **proper network boundaries, verified identities, per-object data permissions, controlled shared components, and cross-tenant test evidence**. This forms the foundation for limiting lateral movement, data leakage, and cascading incidents in SaaS, cloud, and enterprise networks.
