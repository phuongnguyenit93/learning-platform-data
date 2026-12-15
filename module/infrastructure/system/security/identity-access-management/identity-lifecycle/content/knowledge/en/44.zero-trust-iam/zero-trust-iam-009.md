# Micro-Segmentation — Micro-Segmentation in Zero Trust IAM

> **Chapter:** Zero Trust IAM  
> **Topic:** Micro-segmentation  
> **Module Scope:** Identity and access lifecycle management under **Joiner–Mover–Leaver (JML)**: verification, account creation, provisioning, reviews, role changes, and revocation. This lesson ties micro-segmentation to **IdP, SSO, SCIM, RBAC/ABAC, workload/service account identities, auditing, and reducing residual access**.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain **micro-segmentation** and its goal of reducing **lateral movement** and **blast radius** when a user, device, or workload is compromised.
2. Distinguish **network segmentation**, **micro-segmentation**, **Zero Trust Network Access (ZTNA)**, **identity-aware access**, and **application-layer authorization**; understand why they complement yet do not replace one another.
3. Identify **resources, access flows, subjects, and trust boundaries**, translating them into policies with clear **source, destination, action, protocol, context, scope, and expiration**.
4. Design PEPs at gateways, hosts, cloud, Kubernetes, service meshes, or APIs; combine PDPs/identity attributes with RBAC/ABAC and **default-deny** policies.
5. Explain technical traits of **Kubernetes NetworkPolicy**, workload identity, mTLS, service-mesh L7 authorization, and backend tenant verification.
6. Connect **Joiner–Mover–Leaver** events, JIT privileges, unexpired tokens/sessions, and orphaned service accounts to granting, adjusting, and revoking **connection paths** and **action permissions**.
7. Build phased rollout plans, test allowed/blocked flows, reconcile policies, and monitor metrics for **coverage, enforcement latency, drift, and false-block errors**.

## 2. What Is Micro-Segmentation?

**Micro-segmentation** divides application, infrastructure, and data environments into **granular access boundaries governed by specific policies**, rather than letting most entities inside one network or cluster freely connect with one another.

Its goals are:

- Allow only **the right source** to connect to **the right destination** for **a required purpose**.
- Never treat "inside the internal network" or "same Kubernetes cluster" as sufficient proof to permit access.
- Reduce how far a compromised identity or workload can scan, reach, or abuse other services.
- Enable **observing, auditing, and revoking** individual connection groups when needs change.

In **Zero Trust IAM**, micro-segmentation is most effective when network boundaries combine with **identity, lifecycle state, business permissions, and contextual conditions**. Policies should not stop at "subnet A can reach subnet B"—they must know **which service or user may access which resource, why, and for how long**.

### Example: Property Rental Platform Environment

Suppose a platform runs these services:

- **web-gateway** receives client requests.
- **tenant-api** manages lease information per tenant.
- **billing-api** processes invoices.
- **notification-worker** dispatches notifications.
- **finance-db** holds payment data.
- **admin-tool** serves approved operational duties.

If all services share a flat network with unrestricted connectivity, compromising one `notification-worker` instance opens a path to `finance-db` even though the worker only sends emails. With micro-segmentation:

- `web-gateway` calls only identified and permitted APIs.
- `tenant-api` accesses only data within its required scope.
- Only `billing-api` connects to `finance-db` over defined ports and protections.
- `notification-worker` has zero direct network reachability to `finance-db` or `admin-tool`.
- `admin-tool` connects only through admin/JIT channels, while target APIs still enforce action checks.

**Key takeaway:** permitting network connectivity does not mean permission to read every row in a database; the network blocks paths, whereas **app/data-layer AuthZ** validates specific actions and records.

## 3. Related Concepts to Distinguish

| Concept | Typical Boundary | Example | What It Does Not Solve Alone |
|---|---|---|---|
| **Network segmentation** | VLAN, subnet, zone, physical/virtual network | User network separated from production network | Within the same zone, far too many paths may remain |
| **Micro-segmentation** | Workload, application, resource group, granular flow | `notification-worker` cannot reach `finance-db` | Does not verify invoice tenant inside the API |
| **Network ACL / security group / firewall** | IP, CIDR, port, protocol, sometimes labels/identity per platform | Only `billing-api` opens TCP to `finance-db` | IP/port does not necessarily prove true service identity |
| **ZTNA** | User/device/session to specific application | Support staff access only CRM through proxy | Does not protect all east–west microservice traffic |
| **Service mesh / identity-aware proxy** | Workload identity, service connections, sometimes method/path | Only `billing-api` identity calls Billing endpoints | Does not hold business permissions per record |
| **RBAC / ABAC / ReBAC** | Roles, attributes, relationships to resources | Finance reads same-tenant invoices, cannot self-approve | Does not isolate networks or block raw sockets |
| **PAM / JIT** | Privileged access rights and durations | Opens 20-minute production admin session | Does not close open connections if enforcement misses revocations |

In strong environments, layers stack:

**Network allowlist → workload/user authentication → session/context evaluation → API authorization → data-level authorization → audit.**

Layers need not execute linearly on every request; the point is **losing one layer must not collapse every boundary**.

### Avoid Two Extremes

- **Flat network, trusting only SSO:** a service can reach far too many targets, enlarging the exploitable surface even if APIs enforce AuthZ.
- **Blocking only with firewalls:** a permitted service connection can still exploit BOLA/IDOR flaws or hold overly broad API rights if backend checks are missing.

Micro-segmentation is **one component of Zero Trust**, not the entire Zero Trust program.

## 4. Why Does Micro-Segmentation Connect Directly to IAM?

In IAM, identities and permissions govern **who may do what**. Yet if the network and runtime let a subject reach too many services, governing access becomes hard to defend when tokens or credentials leak.

Suppose a service account holds read-only rights in `billing-api`. If it can directly reach the database, admin message broker, and secret store with a shared credential, **paths outside the API** can bypass `billing-api`'s AuthZ controls.

Therefore design must cover:

1. **Identity:** which exact service is calling, and which owner is accountable?
2. **Network reachability:** which destinations may the service connect to?
3. **Authentication of peer:** does the destination verify the connecting service?
4. **Authorization:** which methods/actions on which resources may the service perform?
5. **Lifecycle:** how are permissions and paths updated when a service changes roles, retires, or is quarantined?
6. **Evidence:** can we prove out-of-scope connections are blocked while valid traffic works?

**Micro-segmentation does not require putting every user in a separate VLAN.** Some boundaries guard **services/workloads**; others guard **user-to-application paths**, while business authorization stays with APIs.

### Assume Breach Mindset

Suppose a `web-gateway` pod is compromised. Worthwhile questions:

- Can it connect directly to `finance-db`?
- Can it call `admin-api`, or only authorized gateway endpoints?
- Can it read secrets/tokens of other services from runtime or the secret store?
- If its token is stolen, do other APIs reject it by issuer/audience/scope/tenant?
- When quarantined, do policies block new connections and handle active sessions promptly?

Reducing reachable surface from a compromised pod **limits blast radius** and impedes lateral movement, even when risk cannot be reduced to zero.

## 5. Classifying Access Flows Before Writing Policies

Typically distinguish:

- **North–South:** access entering an application from outside or leaving to external systems, e.g., users reaching CRM via ZTNA/gateway.
- **East–West:** traffic among internal workloads, services, VMs, databases, and data tiers, or across connected environments.

In microservices, east–west is pivotal because **sharing a cluster is not a single trust zone**. Still, north–south needs user/device/app identity controls via IdP and PEP.

### Minimal Dependency Map

| Source | Destination | Valid Purpose | Method | Desired State |
|---|---|---|---|---|
| web-gateway | tenant-api | Process leases and tenant info | HTTPS/gRPC by service identity | Conditional allow; API checks user/tenant |
| web-gateway | finance-db | No direct business need | Database protocol | Deny |
| billing-api | finance-db | Read/write required invoice transactions | DB via defined port, dedicated credential | Narrow allow |
| notification-worker | finance-db | No business need | Database protocol | Deny |
| notification-worker | notification-provider | Send approved notifications | Controlled HTTPS egress | Narrow allow |
| monitoring-agent | telemetry-collector | Send metrics/logs | Approved protocol | Narrow allow |
| admin-tool | cloud-admin-api | Ticketed incident handling | PAM/JIT channel | Time-bound, audited allow |

**Reachability differs from data permissions:** `billing-api` reaching `finance-db` does not mean running arbitrary queries under a database admin account. Grant business-matched DB roles and objects/statements.

### Building a Flow Graph

Model the system as:

- **Nodes:** users, devices, workloads, APIs, databases, namespaces, cloud accounts, SaaS.
- **Edges:** permitted connections or actions from source to destination.
- **Edge labels:** protocol/port/method, identity, resource scope, duration, and policy ID.
- **Node attributes:** owner, environment, tenant, criticality, lifecycle state.

This graph exposes connections serving no business purpose, high-blast-radius "transit hubs," and policies needing priority tightening.

## 6. Policy Model: Source, Destination, Action, Conditions

A micro-segmentation policy must avoid rules merely named `"allow_internal"`. A minimal specification should cover:

| Field | Meaning | Example |
|---|---|---|
| **Source identity** | Authentic workload/user/group allowed to initiate | `spiffe://example.test/ns/finance/sa/billing-api` |
| **Source scope** | Environment, project, namespace, tenant, or deployment zone | production / finance |
| **Destination** | Service/resource group with clear owner | finance-db |
| **Operation** | Connect, read, write, method/path, API action depending on enforcement layer | TCP 5432 or invoice.read |
| **Trust condition** | Peer identity, token audience, device/workload posture | mTLS peer verified, workload active |
| **Lifecycle / time** | Effective/expiry, JIT approval, version | grant until 12:30Z |
| **Default** | Behavior when no match occurs | Deny |
| **Owner / audit** | Accountable team and evidence | finance-platform, policy v7 |

Note: **IPs/CIDRs** still play a role, yet pod or autoscaling instance IPs change rapidly. Workload identities and **labels controlled by a trusted platform** generally fit service policies better, provided the platform truly supports and protects label sources.

### Conceptual Policy

~~~yaml
# Pseudocode expressing intent, not direct configuration for a product.
policy_id: microseg.finance-db
default: deny
source:
  workload_identity: billing-api
  environment: production
  namespace: finance-prod
  lifecycle_status: active
destination:
  service: finance-db
  environment: production
connection:
  protocol: tcp
  port: 5432
  mutual_authentication: required
conditions:
  workload_posture: acceptable
  entitlement: db.connection.billing
  policy_version: current
governance:
  owner: finance-platform
  justification: "Read and write invoice business operations"
  review_cycle: periodic_risk_based
audit:
  capture: [source_identity, destination, action, policy_id, decision, timestamp]
~~~

Such a policy may span **several distinct enforcement points**. NetworkPolicy enforces pod/namespace/port; service mesh verifies peer identity; the DB evaluates credentials/roles; the app enforces record-level permissions. Never assume pasting this illustrative YAML into one tool builds every defensive layer.

## 7. Enforcement Layers: PEP, PDP, and Actual Traffic Paths

~~~mermaid
flowchart LR
    U["User / Client"] --> G["ZTNA / API Gateway PEP"]
    IDP["IdP / SSO / JML"] --> POLICY["PDP + current attributes"]
    RISK["Device / workload / session risk"] --> POLICY
    G --> POLICY
    G --> W["web-gateway"]
    W --> N["Network PEP: host/CNI/cloud"]
    N --> M["Service mesh / mTLS PEP"]
    M --> A["tenant-api / billing-api"]
    A --> B["Backend AuthZ"]
    B --> DB["Database / data policy"]
    POLICY --> M
    POLICY --> B
    S["SCIM / provisioning / IAM events"] --> POLICY
    L["Audit / SIEM"] --> POLICY
    G --> L
    N --> L
    M --> L
    B --> L
~~~

The diagram illustrates **complementary defensive roles**, not a mandate to deploy this exact component count.

**PEP (Policy Enforcement Point)** can reside in:

- Cloud security groups, distributed firewalls, endpoint agents, host firewalls, CNIs.
- Service mesh sidecars/ambient proxies or identity-aware proxies.
- API gateways, ZTNA gateways, backend authorization middleware.
- Database/resource policies or secret-management gateways.

**PDP (Policy Decision Point)** evaluates policies and attributes; it may live in-service or centrally. **Policy Administrator (PA)** in ZTA coordinates establishing/terminating access paths per decisions. Separate this role from human business approvers to avoid terminology confusion.

### Questions to Ask at Each Layer

1. **Network PEP:** may packets/flows travel from workload A to B?
2. **Peer authentication:** is B certain it is talking to workload A rather than a label-spoofing pod?
3. **L7 policy:** may A invoke B's method/path?
4. **Business AuthZ:** may the user or workload perform this action on an invoice in tenant X?
5. **Data protection:** are query results constrained to the right records and fields?
6. **Audit:** can we trace which layer allowed/denied, under which policy version?

A connection permitted at L3/L4 **is not a permission ticket at L7**. Conversely, an API with sound AuthZ is no reason to let every pod in a cluster connect directly to the DB.

## 8. Source Identity: Humans and Workloads Need Different Protections

### 8.1. Users Reaching Applications

A Support staffer signs in via IdP, MFA, and receives a session to CRM. ZTNA policy can enforce:

- Active user, assigned right group, valid contract.
- Device posture meets requirements for accessible data.
- Expose only the CRM app instead of the whole production subnet.
- Session has a TTL and re-evaluation capability on user Mover/Leaver.
- API enforces **RBAC/ABAC and tenant/ticket checks**.

**Never bind all user identities to a single NAT IP**, as many people share networks and IPs change. If the network layer sees only app/device, keep user checks at the application tier.

### 8.2. Workload Calling Workload

A service cannot enter interactive MFA per request; instead it needs:

- Dedicated principal/service identity and team owner.
- Short-lived credentials, explicit issuer/audience, and key protection where appropriate.
- Peer authentication via mTLS or equivalent identity mechanisms.
- Verifying true source identity instead of trusting arbitrary hostnames/headers.
- Destination permissions by service/action/resource.
- Current workload status (active, quarantined, retired) and policy.

**Workload identity federation, SPIFFE/SPIRE, cloud service identities, or Kubernetes service accounts** are usable mechanisms depending on architecture. Merely finding a service name or label in a token does not make it trusted unless issued/verified against a sound trust policy.

### 8.3. Limiting Credential Replay

When bearer tokens are used, an exposed token can be replayed within its lifetime. Reduce risk using short lifetimes, narrow audiences, live authorization checks, and sender constraints (such as mTLS or DPoP where appropriate). **mTLS between two services does not automatically bind an access token to that exact client**, unless token binding/corresponding checks are actually implemented.

## 9. Kubernetes NetworkPolicy: Example Segmentation at L3/L4

Standard Kubernetes NetworkPolicy controls traffic to/from pods by **pod selector, namespace selector, IPBlock, port, and protocol**, depending on CNI. This is **connection-layer segmentation**; API/business authorization does not live in NetworkPolicy.

To illustrate, suppose:

- Namespace **finance-prod** holds pods **billing-api** and **finance-db**.
- Only **billing-api** may connect to **finance-db** over TCP 5432.
- The destination must deny unmatched traffic rather than leaving access open to other pods.

### 9.1. Default-Deny Ingress for the Namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: finance-prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
~~~

This policy selects every pod in namespace **finance-prod** and isolates ingress under standard NetworkPolicy semantics if supported by the CNI. It does not block **egress** on its own. Connections to a pod are permitted only when another NetworkPolicy selecting that pod allows them.

### 9.2. Allowing `billing-api` to `finance-db`

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-billing-to-finance-db
  namespace: finance-prod
spec:
  podSelector:
    matchLabels:
      app: finance-db
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: billing-api
      ports:
        - protocol: TCP
          port: 5432
~~~

This is an **inbound allow rule for `finance-db`** from pods labeled `app=billing-api` in the same namespace. In standard NetworkPolicy, allow lists from all applicable policies are **additive**: another overly broad policy can still admit extra sources to the same pod. Always review **all effective policies**, not just two sample manifests.

### 9.3. Restricting Egress of `billing-api`

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: billing-egress
  namespace: finance-prod
spec:
  podSelector:
    matchLabels:
      app: billing-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: finance-db
      ports:
        - protocol: TCP
          port: 5432
~~~

When `billing-api` pods are egress-isolated, this policy allows only TCP 5432 to `finance-db` in the same namespace matching the selector. **This manifest does not yet open DNS, telemetry, or other APIs**; if the app needs them, design explicit additional allow flows instead of widening with allow-all.

**Critical deployment notes:**

1. NetworkPolicy takes effect only when **the CNI/plugin actually supports and enforces** policies. Creating the API object does not prove traffic is blocked.
2. **Ingress and egress are separate control directions.** For a connection, both isolated directions need matching permissions; test both source and destination in practice.
3. **Standard NetworkPolicy lacks a higher-priority deny rule overriding allow.** Applicable allow policies combine additively.
4. Pod labels alone do not equal strong security identity. Restrict who can create pods, edit namespaces/labels, service accounts, and admission policies.
5. Inside a rule, **`namespaceSelector` and `podSelector` in the same `from`/`to` item** match pods satisfying both (AND); placed as two separate array items, peers combine as OR.
6. When rolling out egress policies, check DNS/service discovery, monitoring, external APIs, and bootstrap flows; never add cluster-wide allow rules to "fix" errors.
7. Standard Kubernetes NetworkPolicy does not address L7 method/path, user identity, per-tenant roles, or JWT state.

### 9.4. Example Combining Namespace and Pod Selectors

~~~yaml
# One peer entry inside an ingress rule, same array element => AND.
from:
  - namespaceSelector:
      matchLabels:
        purpose: finance-clients
    podSelector:
      matchLabels:
        app: report-worker
~~~

The snippet allows `report-worker` pods **within namespaces labeled `purpose=finance-clients`**, not every pod in `finance-clients` nor every `report-worker` in all namespaces.

Never let unauthorized teams freely edit namespace **`purpose` labels** if those labels define access boundaries. For sensitive multi-tenant environments, consider adding workload identities verified via proxy/mTLS rather than relying solely on labels.

## 10. Service Mesh and L7 Policies by Workload Identity

A **service mesh** can support mTLS between services and policies keyed by peer identity, HTTP method/path, namespace, or other attributes. Exact features depend on product, deployment mode, and identity definitions.

Typical model:

1. Mesh authenticates **peer workload identity**.
2. Network PEP checks whether the source may connect to destination/port.
3. L7 PEP checks source principal, method/path, and supported protocol attributes.
4. Backend checks business permissions: actor, action, tenant, ownership, SoD.
5. Retire/quarantine/revoke events propagate to policies and credentials.

### Service Identity Policy Pseudocode

~~~yaml
# Descriptive policy, NOT a CRD/syntax for a specific service mesh.
rule_id: billing-api-to-finance-report
source:
  workload_principal: "spiffe://corp.example/ns/finance-prod/sa/billing-api"
  lifecycle_state: active
destination:
  workload_principal: "spiffe://corp.example/ns/finance-prod/sa/report-api"
transport:
  mutual_tls: required
layer_7:
  methods: [GET]
  paths: ["/v1/reports/summary"]
conditions:
  source_posture: acceptable
  environment: production
default: deny
~~~

**Why not check only the path?** Without authenticating source principal, another service could call the same method/path. Yet checking `billing-api`'s identity alone is not enough—the API still must verify **`billing-api` is authorized to read reports for the requested tenant**.

### Watch Out for Paths Bypassing Sidecars/Proxies

A deployment may leave traffic outside the mesh (host networking, direct admin ports, alternate DB endpoints, legacy clients). Inventory bypass paths, protect inbound/outbound at the network tier, and test actual traffic routes.

mTLS **protects connections and authenticates peers** per config, without automatically deciding RBAC/ABAC for business records. Likewise, never assume "every pod has a sidecar" means full protection: inspect active policies, plaintext modes, and non-proxied paths.

## 11. Cloud, VMs, Databases, and SaaS: Segmentation Goes Beyond Containers

### 11.1. VMs and Security Groups

For VMs/cloud, segment using security groups, distributed firewalls, network ACLs, or resource-based policies. Avoid rules such as:

- Opening all ports from every "internal" subnet.
- Allowing any VM in a project to connect to the database.
- Sharing one admin security group across application and runtime workloads.
- Leaving SSH/RDP open permanently from broad networks to every server.

Instead, separate **app tier, data tier, management plane, and logging plane**, each with owners, purposes, and baselines. Where supported, reference governed groups/resources; where only IP/CIDR exists, use automation and drift control during autoscaling or machine replacement.

### 11.2. Databases and Secret Stores

Even when only `billing-api` can open the port to `finance-db`, check:

- Do database credentials hold **least-privilege roles**?
- Are read/write, schemas, tenants, and datasets separated?
- Are secrets issued to the exact workload principal, with defined lifetimes and rotation?
- When a service retires, do credentials stop working?
- Are there database admin, backup, ETL, or reporting paths bypassing the API?

**Database roles and row-level security** add defense at the data tier. If all services share one full-privilege DB user, network segmentation alone fails to limit damage.

### 11.3. SaaS and Partners

Micro-segmentation is not always "dropping packets" when APIs live in external SaaS. For these links, segment by:

- Dedicated OAuth clients/integrations;
- API scopes, resource tenants, and domains;
- Workload principals, IP allowlists where appropriate, and target-supported policies;
- Expiration, owners, export limits, and audits;
- Revoking tokens, webhook secrets, and partner permissions at contract end.

**SCIM synchronizes accounts and groups**, yet is neither a micro-segmentation protocol nor per-request API authorization.

## 12. JML: Role Changes Must Update Access Paths Too

Micro-segmentation is not a "configure once and forget" control. Users and workloads shift roles; once-valid connections become **residual access**.

| Event | Permission State | Segmentation / Path Change | What Must Be Verified |
|---|---|---|---|
| **Joiner** | User/service created and given initial rights | Expose only required apps/flows per role | Valid flows work; out-of-scope flows are denied |
| **Mover** | Role, tenant, project, or environment changes | Remove paths to old resources, add approved new ones | Old sessions/tokens/connections no longer reach outside scope |
| **Leaver** | User/integration loses authorization | Block new logins, revoke sessions, roles, and related connections | Zero access at APIs/SaaS/DB with old credentials |
| **Privilege expiry** | JIT rights or exceptions expire | Close or block creating further privileged actions/paths | Long connections and stale tokens handled within SLA |
| **Periodic access review** | Inspect effective permissions and need | Remove overly broad policies, stale rules, ownerless accounts | Deleted policies are not restored by other configs |

### 12.1. Joiner: Grant App Access, Not Network-Wide Access

A newly hired Support staffer needs CRM access. Good workflow:

1. HR/contract confirms identity, role, manager, tenant, and effective date.
2. IAM/IdP creates subject ID, sets up suitable authentication, grants least-privilege Support role.
3. ZTNA or access gateway allows the user only to CRM; never grant network-level access to the whole production subnet.
4. CRM enforces ticket permissions by tenant/assignment; export and admin actions have separate policies.
5. Test requests with the new user: CRM works within scope; Finance and admin APIs deny.

Being permitted to **view tickets** is no reason to open SSH to CRM VMs or direct connections to the database.

### 12.2. Mover: Especially Dangerous When Rights Overlap

Employee An transfers from Support to Finance at 09:00.

~~~text
Before Mover:
  User An -> CRM (ticket.read, ticket.comment, tenant-A)
  User An -X-> Finance production
  Legacy VPN group -> internal-operations-subnet (overly broad old right)

Desired after Mover:
  User An -X-> CRM operations
  User An -> Finance app (invoice.read, tenant-A)
  User An -X-> Finance DB direct / admin plane
  Legacy VPN group -> revoked
~~~

**Desired and actual state must be reconciled:**

- Remove old roles/groups in IdP and target apps.
- Remove memberships controlling ZTNA/VPN/network rules if no longer needed.
- Adjust ABAC resource scopes and SoD.
- Handle access tokens, refresh tokens, SaaS sessions, and open connections carrying old permissions.
- Check direct grants/nested groups, local accounts, and time-bound exceptions.
- Track failed SCIM/provisioning updates until target data updates.
- Test that **old paths are blocked at both network and API**, not just deleted in IdP groups.

If a few days of dual-role handover are needed, grant a **bounded exception with narrow scope, owner/approval, and end date**, never leaving "keep Support rights for convenience."

### 12.3. Leaver: Not Merely Locking the User in the IdP

A departing individual may still hold:

- Active VPN/ZTNA sessions, local app sessions, or WebSockets;
- Refresh tokens, unexpired JWT access tokens, API keys/PATs/SSH keys;
- DB credentials or direct storage access;
- Delegations/file shares and inherited cloud permissions;
- Bots/service accounts running with personal credentials.

Disable new logins, remove permissions in IdP and apps, handle tokens/sessions, revoke keys/certs, reconcile connection rules, and **verify in the data plane**. A self-contained JWT does not expire merely because the IdP disables an account if resource servers verify offline without mechanisms reflecting changes.

## 13. Service Accounts and Workload Lifecycles in Micro-Segmentation

Machine identities follow a lifecycle analogous to JML in design:

- **Register (Joiner-like):** new service gets dedicated principal, owner, namespace, scope, connection rules, and approval.
- **Change (Mover-like):** changing environment/tenant/release/owner recomputes permissions and connections.
- **Retire (Leaver-like):** stop deployments, revoke credentials, remove roles, secrets, rules, webhooks, and verify old paths no longer work.

### Governance Model for a Service

| Info | Example for `billing-api` |
|---|---|
| Principal | svc-billing-api-prod |
| Owner | finance-platform |
| Purpose | Process authorized tenant A/B invoices |
| Environment | production |
| Valid targets | finance-db, audit-collector, approved payment-provider |
| Actual actions | invoice.read/write per business rules |
| Credential | Dedicated workload identity, short-lived tokens/certs where suited |
| Posture | Approved release/config, active instance, not quarantined |
| Review | Risk-based and post-major-change |
| Retire | Remove workload, roles, network rules, keys, sessions, and verify deny |

If the engineer owning a bot leaves the company, do not keep their personal API key so the bot stays up. Transfer ownership to a team, issue an independent service identity, then revoke the personal credential under a non-disruptive plan.

### Why Shared Service Accounts Are an Anti-Pattern

Three jobs share **`svc-admin`**, all able to reach `finance-db` and `secret-store`. When one job is compromised, tracing which job sent requests is difficult, and isolating it without disrupting the other jobs is impossible. Separating principals per workload/tenant/environment makes **identification, revocation, and limiting blast radius** far more effective.

## 14. Sessions, Tokens, and Long Connections: Boundaries Need Time Bounds

Micro-segmentation checks do not stop when a TCP connection opens. Permissions can shift mid-session:

~~~text
08:50  Employee An opens ZTNA session to CRM.
09:00  HRIS emits Mover: An no longer holds Support role.
09:01  IdP updates group; CRM misses SCIM due to error.
09:05  ZTNA connection remains open; CRM JWT valid until 10:50.
09:06  An calls export API over the old session.
09:06  If backend checks current rights: deny.
09:06  If trusting old claims/session only: may allow wrongly.
~~~

### Separate at Least Four Lifecycles

1. **Network session / tunnel:** may the VPN/ZTNA/mesh connection remain in use?
2. **Authentication session:** is the browser/SSO/app session still trustworthy?
3. **Authorization grant:** do current roles/ABAC/resource policies allow the action?
4. **Credential lifetime:** are tokens/certs/API keys still valid and unrevoked?

Closing a tunnel may block one route while a user still holds a token calling a public API if that API skips permission checks. Conversely, an API denying properly while a DB connection remains open stays risky if a secondary credential works.

### Ways to Propagate Changes

- JML and revoke events are source-verified, carrying **versions/effective times**.
- IdP/gateway/session manager terminates or restricts sessions per capability.
- PEP/PDP invalidates caches or looks up current state for sensitive actions.
- Workloads/service meshes use bounded certs and tokens, rotating or revoking during incidents.
- For long-lived connections (WebSockets, streaming, DB sessions), define **when to re-check, close connections, or block subsequent actions**.
- For quarantined workloads, inspect **both new requests and pending/in-flight work** within published scope and SLAs.

Revocation latency must be measured at the access point, not merely when the event was emitted.

## 15. Designing Around Tenants and Sensitive Data

In multi-tenant systems, micro-segmentation aids isolating services and data yet **does not guarantee tenant isolation automatically**.

### Three Common Isolation Patterns

| Pattern | Boundary | Benefit | Additional Controls |
|---|---|---|---|
| Shared app, shared database | Shared runtime, records carry `tenant_id` | Resource efficiency | Mandatory object/row-level AuthZ, per-tenant data and caches |
| Shared app, per-tenant DB/schema | Separate data boundaries | Reduces cross-data bleed in DB | Verify user/service maps strictly to right DB/tenant |
| Per-tenant workload/data | Separate namespaces/clusters/projects/services per tenant | Clearer network and IAM boundaries | Guard cross-tenant APIs, CI/CD, admin, and secrets |

No single model fits every case. **Data access rights** must be tested at the backend and database even when namespaces and network policies are separated.

### Example: Tenant A Reports

Service `report-worker` has valid network connectivity to `report-api`. The API receives `GET /reports/R-204`, yet record `R-204` belongs to tenant B. The right result is **deny**, even though `report-worker` uses mTLS and sits in the right namespace.

If a workload legitimately reads reports for multiple tenants, store its **approved scope** and never let clients arbitrarily supply their own tenant. For batch exports, enforce permissions on **every exported record**, not only on the job-creation endpoint.

## 16. Rollout Strategy: Do Not Block Blindly Overnight

Moving from a flat network to micro-segmentation requires understanding **real dependency flows**. Enabling global default-deny before accounting for DNS, monitoring, callbacks, and bootstrap traffic can take down production.

### Phase 1 — Inventory

- List applications, workloads, APIs, DBs, queues, secret stores, cloud accounts, SaaS, and owners.
- Identify sensitive data, production targets, and privileged principals.
- Gather network flows and dependencies from multiple trusted sources.
- Map east–west, north–south, admin paths, backup/monitoring, DNS, and health checks.
- Find orphaned principals/service accounts and access lacking business justification.

**Telemetry showing a flow existed does not prove it is legitimate.** Application owners must confirm necessity.

### Phase 2 — Target Policy Design

- Group by **application, environment, tenant, data sensitivity, and trust boundary**.
- Write allowlists by source/destination/action/protocol; assign owners and durations.
- Distinguish L3/L4 policies, L7 peer identity, and business authorization.
- Prioritize access paths needing urgent protection first.
- Choose label/identity mechanisms that are genuinely protected and supported by PEPs.

### Phase 3 — Safe Assessment / Observation

- Use flow logs, tracing, or shadow/dry-run policies **where supported by platforms**.
- Compare observed flows against business-approved flows.
- Catch missed dependencies and overly broad rules.
- Write tests for requests that ought to deny, not just happy paths.

Do not confuse "log-only" with enforcement; it only prepares the rollout.

### Phase 4 — Scoped Enforcement

- Start with a service or namespace having clear owners and a clean dependency map.
- Enable conditional default-deny and explicit allows for needed flows.
- Monitor connection errors, latency, denied flows, and impacts on batch jobs and external services.
- Maintain **scoped rollback**, avoiding standing allow-all rules.
- If multiple PEPs exist, confirm no alternate paths bypass the new policy.

### Phase 5 — Scale and Automate

- Manage policies as versioned configuration with reviews and pre-merge/deploy tests.
- Automatically update source attributes from IAM/service registries.
- Tie JML, retirement, and incident quarantine to permission and rule updates.
- Assign owners, expiries, and justifications to policy exceptions.

### Phase 6 — Operate and Improve

- Compare **desired policy** against **effective policy** at every PEP.
- Audit residual access, unused rules, shadowed/overlapping rules, and broad privileges.
- Rehearse Mover/Leaver, unexpired tokens, CNI/mesh failures, and delayed events.
- Report coverage, deny effectiveness, revocation latency, false denies, and availability.

~~~mermaid
flowchart LR
    A["Inventory + flow mapping"] --> B["Policy model + owner"]
    B --> C["Review + tests"]
    C --> D["Observe / shadow where supported"]
    D --> E["Canary enforcement"]
    E --> F{"Valid and ready?"}
    F -->|"No"| G["Fix / bounded rollback"]
    G --> B
    F -->|"Yes"| H["Expand by boundary"]
    H --> I["Audit + JML + reconciliation"]
    I --> B
~~~

## 17. Policy-as-Code, Safe Changes, and Consistency

Segmentation rules are often scattered across cloud security groups, Kubernetes NetworkPolicies, service meshes, and APIs. Without governance, a new rule in one layer can punch through policies in another.

### Checklist for Every Policy Change

| Item | Mandatory Question |
|---|---|
| Owner | Who holds business and technical accountability? |
| Source / destination | Which exact service, environment, tenant? |
| Action / port | What is the minimal sufficient flow? |
| Justification | Why is the connection needed? Is there a ticket/design review? |
| Time | Does access have an expiration or end event? |
| Effective scope | Do other policies additively widen permissions? |
| Regression tests | Allow valid flows, deny invalid, cross-tenant, stale credentials? |
| Rollout | How are canary, monitoring, and rollback handled? |
| Audit | Can a policy version be traced to requests and operators? |

### Avoiding Common Consistency Bugs

- **Label drift:** namespace label changes cause unexpected broad pod matches.
- **Policy merge:** a leftover broad allow NetworkPolicy defeats default-deny.
- **Version skew:** PEP A runs policy v10 while PEP B still runs v8.
- **Stale identity:** service retired yet certificates/keys or principals stay accepted.
- **Out-of-order events:** newer revocation overwritten by delayed grant event.
- **Shadow rules:** an allow-all in cloud or mesh neutralizes narrow rules elsewhere.
- **Unattributable rules:** nobody knows why a flow is open or owns removing it.

Release processes need automated tests, appropriate approvals, and **visibility into effective policies**, not just inspection of stored config files.

## 18. Operational Risks: DNS, Telemetry, Incidents, and Fail-Safe

A classic error when enabling default-deny egress is forgetting core dependencies:

- DNS/service discovery, control planes, or certificate rotation.
- Telemetry, audit collectors, logging, tracing, and health checks.
- Secret-fetching channels, token issuers, artifact registries, or time sync.
- Callbacks from payment providers, message brokers, object storage.
- Disaster recovery or emergency administration channels.

**The fix is never allowing the whole internet or cluster.** Identify legitimate dependencies, owners, actions/protocols, and ways to reduce coupling.

### When PEPs/PDPs Are Unavailable

| Situation | Risk | Design Direction |
|---|---|---|
| CNI / controller failure | Rules deploy unevenly, flows blocked or exposed unexpectedly | Verify data-plane enforcement, alerts, and platform runbooks |
| Mesh control plane down | Sidecars/proxies miss fresh policies/certs | Define explicit cache/expiry/fail-safe policies |
| IdP / issuer disconnected | Cannot verify or reissue workload/user credentials | Bounded credentials, controlled emergency access if needed |
| PDP timeout | No fresh decision | Sensitive actions do not default permit; approved risk-based fallbacks |
| Audit / telemetry lost | Insufficient incident evidence | Durable log queues or restrict sensitive actions per policy |
| Delayed JML event | Stale rights linger at checkpoints | TTL/invalidation/reconciliation; test revocation SLAs |

**Fail closed** denies when mandatory conditions cannot be verified, yet availability still requires design. For low-risk operations, bounded, time-limited degraded modes may exist if approved; never treat infrastructure outages as an excuse to open all access.

### Break-Glass and JIT

When recovering a service broken by misconfigured segmentation, break-glass paths must:

- Belong to approved subjects/teams with protected credentials.
- Open **only the exact path/port/action needed to fix**, for a short duration.
- Carry an incident ticket, audit trail, and alerts.
- Be revoked and re-tested once the incident ends.

Emergency allow-all rules should never linger after normal operations return.

## 19. Anti-Patterns and Fixes

| Anti-Pattern | Impact | Fix |
|---|---|---|
| "Internal traffic = trusted" | One compromised workload calls many services | Default-deny east–west, verify peers and AuthZ |
| Grouping solely by huge subnets | Every service in a zone gains unneeded paths | Segment by workload/app/tenant/risk |
| Relying solely on pod IPs | IPs churn or recycle, hard to assign owners | Use protected labels and identities where supported |
| Treating NetworkPolicy as RBAC/ABAC | API on right port still returns wrong tenant | Backend enforces action/resource/tenant |
| One service account for whole cluster | Cannot cap blast radius and hard to audit | Dedicated principals per service/env, narrow scope |
| Allowing all RPCs whenever mTLS passes | Valid peer calls invalid actions | L7 policies and business AuthZ |
| "Temporary" allow-all rule without expiry | Over-broad rights persist long-term | Exceptions require owner, ticket, TTL, review |
| Modeling flows only at deploy time | Mover/Leaver leaves old paths and tokens open | Integrate JML, events, revocation, data-plane tests |
| Blocking UI while API/DB stay open | Boundaries bypassed via alternate routes | Protect all equivalent paths to resources |
| Skipping effective-policy checks | Additive policies widen permissions | Inventory and test merged policies |
| Turning on default-deny without dependency map | Breaks DNS/monitoring/production | Observe, review, canary, and regress |
| Audit logs only firewall "allow/deny" | Cannot identify user, workload, or data | Correlate identity, policy, action/resource, and outcomes |

**A narrow policy that goes unenforced offers zero defensive value.** Prove it with connection and request tests at the right layers.

## 20. Auditing Micro-Segmentation

Useful decision logs should capture:

- **Source identity** (user or workload), plus instance/session reference if needed.
- **Destination identity**, service, resource scope, and action/protocol.
- **Network decision** and **application authorization decision** where present.
- **Policy ID/version**, final merged rule result.
- **Lifecycle version** or current permission state and effective timestamps.
- **Timestamp and correlation ID** linking JML events, policy rollouts, incidents, and requests.
- **Enforcement outcome**: actually blocked, allowed, disconnected, or obligations applied.
- **Reason code** sufficient for investigation without leaking secrets.

### Illustrative Audit JSON

~~~json
{
  "timestamp": "2026-11-23T09:06:13Z",
  "event_type": "microseg_enforcement",
  "correlation_id": "req-a41f",
  "source_principal": "svc-notification-worker-prod",
  "source_environment": "production",
  "destination_service": "finance-db",
  "destination_port": 5432,
  "protocol": "TCP",
  "network_policy_id": "finance-db-ingress",
  "network_policy_version": 17,
  "network_decision": "deny",
  "enforcement_action": "connection_blocked",
  "reason_code": "SOURCE_NOT_IN_ALLOWLIST",
  "source_lifecycle_state": "active"
}
~~~

This is a **conceptual sample**, not a standard Kubernetes/CNI schema. Never log passwords, bearer tokens, private keys, secrets, or raw customer data. Protect logs against unauthorized edits/deletions and keep retention aligned with investigation needs and privacy policies.

### Combining Network and API Logs

A valid flow like **`web-gateway → billing-api`** may pass the network PEP, while `billing-api` rejects `invoice.read` for the wrong tenant. Both log streams should share **correlation** to prove:

- The connection followed appropriate network policy.
- Peer identity and session were authenticated.
- The request carried a specific action/resource, authorized or denied.
- Zero data leaked when AuthZ denied.

Do not assume every network flow carries end-user identity unless the design propagates user context to backends. Distinguish **connecting service identity** from **business actor identity**.

## 21. Metrics to Evaluate Effectiveness

| Metric | How to Measure | Meaning |
|---|---|---|
| **Segmentation coverage** | Share of sensitive workloads/apps with real enforced boundaries, not just written policies | Finds flat network areas |
| **Unnecessary reachability** | Count of allowed source→destination edges lacking business need/approval | Shrinks blast radius |
| **Cross-boundary deny effectiveness** | Share of intentional boundary-crossing test scenarios blocked | Measures real defensive strength |
| **Identity-aware enforcement coverage** | Share of sensitive paths verifying source principal/peer | Reduces reliance on IPs/labels |
| **JML-to-enforcement latency** | From Mover/Leaver until old flows/permissions stop working | Measures residual access |
| **Policy drift / version skew** | Effective policies diverging from desired or PEPs running outdated versions | Catches bad rollouts |
| **Temporary rule expiry rate** | Exceptions/JIT revoked on time | Stops temporary rules turning permanent |
| **False block / false allow** | Erroneous results confirmed via investigation/tests | Balances security and operations |
| **Denied flow volume** | Blocked connections broken down by source/destination/rule | Detects anomalies; high denies alone is not automatically good |
| **Policy rollout failures** | Share of changes causing outages or policy drift | Improves deployment workflows |
| **Orphaned principal / rule count** | Ownerless or workload-less service accounts, security groups, policies | Finds residual access |
| **Lateral movement blast-radius score** | Count/sensitivity of resources reachable from a hypothetical compromised source per org model | Prioritizes tightening high-impact paths |

**Having 100% NetworkPolicy coverage is not enough.** Policies might permit all sources; CNI might not enforce; DBs might keep alternate paths; services might share an admin token. Combine inventories, **negative** tests, and data-plane logs.

## 22. End-to-End Testing Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| M1 | `web-gateway` calls `tenant-api` on proper port | Connects if peer and AuthZ pass |
| M2 | `notification-worker` attempts connecting to `finance-db` | Blocked by network PEP |
| M3 | `billing-api` reaches `finance-db` yet uses a DB role lacking DROP rights | Database denies command |
| M4 | Service with valid mTLS calls out-of-scope API | L7/backend deny |
| M5 | Support user logs in via SSO, calls unpermitted Finance app | ZTNA/API denies by role |
| M6 | Right-role user reads another tenant's record | Backend/data layer denies |
| M7 | Pod spoofs `billing-api` label lacking valid identity | Mesh/identity PEP denies actions requiring identity |
| M8 | Valid NetworkPolicy manifest yet CNI lacks enforcement support | Test detects unblocked path; do not mark PASS |
| M9 | Another NetworkPolicy broadly allows `finance-db` | Effective-policy test catches out-of-scope link |
| M10 | Mover removes Support role, old JWT unexpired | CRM/PEP denies old action within SLA |
| M11 | Leaver retains VPN session and personal API key | Session/key handled; APIs deny old rights |
| M12 | Service retires yet network rules and credentials remain | Reconciliation flags and demands revoke; negative test denies |
| M13 | JIT admin TTL expired while tunnel stays open | Privileged action denied or channel closed per policy |
| M14 | Workload quarantined mid-long-connection | Policy reflects risk event, limits flow within SLA |
| M15 | Old grant event arrives after newer revoke event | Does not restore rights thanks to version/effective time |
| M16 | DNS/telemetry blocked when egress deny turns on | Caught and scoped policies added, no allow-all |
| M17 | PDP fails on production secret access request | Fail closed or approved dedicated emergency path |
| M18 | Export worker processes job created by a now-Leaver actor | Re-evaluates actor/approval before side effects per policy |
| M19 | Policy v18 denies by scope, PEP B runs v16 | Version skew caught, restricted, and updated |
| M20 | Signed URL issued before user permissions changed | Evaluate URL lifecycle and blocking options per architecture |
| M21 | Staging workload tries calling production secret API | Network/identity/resource policy denies |
| M22 | Service exposes admin endpoint outside mesh | Test discovers bypass and demands dedicated protection |

### Testing Method

1. Create **test identities** and workloads in an authorized environment using sample data.
2. Specify flows that **must be allowed** (positive) and **must be denied** (negative).
3. Record expected policy/version, source identity, destination, and outcome beforehand.
4. Test live across **network layer**, **service auth layer**, and **API/data layer** where applicable.
5. For Mover/Leaver, mark event timestamps, replay old tokens/sessions, and measure actual blocking latency.
6. Correlate PEP/PDP and backend logs to verify denies happen **before data leakage or side effects**.
7. Test secondary paths and signal-loss scenarios; fix policies and re-run regressions.

**Never scan or attack production outside authorized scope.** For lateral-movement exercises, use controlled workloads and approved test plans.

## 23. Scenario Exercise: Containing Lateral Movement on Mover and Service Compromise

### Context

A platform uses IdP/SSO for employees, SCIM syncing groups to CRM/Finance, Kubernetes for microservices, and cloud security groups for databases.

Architecture:

- **web-gateway** receives user requests, calls `tenant-api` and `billing-api`.
- **billing-api** reads/writes `finance-db`.
- **notification-worker** sends emails via `notification-provider`.
- **report-worker** builds tenant A reports under a dedicated workload identity.
- **admin-tool** holds a production maintenance path via PAM/JIT sessions.
- Employee **Ha** is tenant A Support manager transferring to Finance.

#### Timeline

| Timestamp | Event |
|---|---|
| 08:40 | Ha signs in via SSO; CRM issues access token valid until 10:40. |
| 09:00 | HRIS reports Ha Mover; IdP removes Support group, adds Finance. |
| 09:02 | CRM SCIM update fails; ZTNA group cache still retains CRM access. |
| 09:05 | A `notification-worker` instance shows anomalous behavior, yet still has network reachability to `finance-db` from an old allow-all policy. |
| 09:06 | `notification-worker` tries connecting directly to `finance-db`; DB credentials are shared across multiple services. |
| 09:08 | Ha uses the old CRM token to request exporting tenant A data. |
| 09:10 | Ops engineer enables allow-all egress to fix a DNS issue, forgetting to set an expiry. |
| 09:15 | Security receives anomaly alerts and initiates containment. |

### Tasks

1. Draw the **permitted flow graph** and flag at least four paths that should not exist.
2. Design minimal policies across **network**, **mesh/peer identity**, **API/AuthZ**, and **DB**.
3. Identify risks from Ha's old token and failed SCIM; which enforcement points must JML link to?
4. For the suspected compromised `notification-worker`, design containment actions reducing blast radius while minimizing disruption to other services.
5. How do you resolve the 09:10 allow-all egress rule while safely restoring DNS?
6. Propose three negative tests and three operational metrics confirming remediation.

### Reference Solution

**1. Desired graph:** `web-gateway → tenant-api/billing-api`; `billing-api → finance-db`; `notification-worker → notification-provider` and telemetry in approved scope; `report-worker → report API/valid targets`; `admin-tool → PAM/JIT path`. Disallowed paths include `notification-worker → finance-db`, `notification-worker → admin-tool`, `web-gateway → finance-db` directly, staging workloads → production `finance-db`, and any workload → `secret-store` admin.

**2. Policy layers:** Kubernetes/cloud default-deny and narrow allows; mesh/mTLS verifies true principal before accepting connections and sensitive methods; billing API verifies invoice/tenant/action; database uses dedicated credentials and least-privilege roles instead of a shared full-privilege DB user. Test blocked connections and wrong-permission business requests.

**3. Mover:** remove groups and direct grants in CRM, ZTNA/VPN, IdP/session, SCIM app, and check old JWTs in backend; test `customer.export` post-effective-time and confirm denial. **SCIM errors need alerts/retries/reconciliation**, never marking revocation done unverified.

**4. Containment:** flag risky workload instance, restrict connections from `notification-worker` per policy, block/revoke associated credentials, and inspect logs. Separate credentials/service principals across jobs so each isolates independently. Do not blindly shut down `finance-db` for all apps if safer targeted limits suffice, unless incident severity demands it.

**5. DNS:** identify permitted DNS dependencies, open exact protocols/targets and source scopes; put rules through review/test/canary. Temporary allow-all rules require owners, alerts, and expiry/removal after recovery. If emergency steps occurred, audit exceptions and re-test forbidden paths.

**6. Tests and metrics:** `notification-worker → finance-db` must deny; Ha's old JWT post-Mover cannot export; staging/spoofed labels fail peer identity; DB roles forbid out-of-duty operations. Track **JML-to-enforcement latency**, **unnecessary reachability**, and **temporary-rule expiry compliance**; optionally add policy-version drift and false-block rates.

### Extension

If a team relies on **label-only NetworkPolicies**, propose how to protect labels/namespaces with RBAC and admission; then add **mTLS workload identity and API AuthZ** to mitigate metadata spoofing. Explain why three layers yield stronger independent evidence than an arbitrary pod label.

## 24. Implementation Checklist and Further Reading

### Checklist

- [ ] Inventory covers apps, workloads, users, devices, databases, owners, environments, and sensitive data.
- [ ] Micro-segmentation is distinguished from ZTNA, network segmentation, service identity, and business AuthZ.
- [ ] East–west/north–south flows are graphed with confirmed purpose and scope per path.
- [ ] Policies define **source, destination, operation, context, owner, expiration, and default deny**.
- [ ] Internal network location is never used as sole proof of access.
- [ ] Workload principals are verified; tokens/certs carry suitable issuer/audience/TTL; no shared admin keys.
- [ ] Kubernetes NetworkPolicies are **actually enforced by CNI**; additive effective policies and DNS egress are reviewed.
- [ ] Service mesh/mTLS policies check peer identity; backends still check tenant/action/resource.
- [ ] Cloud/VM/database/SaaS have dedicated boundaries and credentials, closing API bypasses.
- [ ] JML handles roles, groups, ZTNA/VPN, SCIM, sessions/tokens, service accounts, and residual connections.
- [ ] Mechanisms exist to restrict/quarantine workloads on risk events, aiding investigation and recovery.
- [ ] Policy changes pass reviews, versioning, negative tests, canary, and controlled rollback.
- [ ] Emergency/JIT exceptions have owners, narrow scope, TTLs, and revocation proof.
- [ ] Allow and deny paths are tested across layers, including wrong tenant, stale tokens, and long connections.
- [ ] Logs capture source/destination identities, policy versions, decisions, and enforcement outcomes without leaking secrets.
- [ ] Coverage, reachability, event-to-enforcement latency, false denies, and orphaned rules are measured.

### Glossary

| Term | Meaning |
|---|---|
| **Micro-segmentation** | Dividing and controlling access flows at granular workload/app/resource scopes |
| **East–West** | Traffic between internal components or among services |
| **North–South** | Traffic entering or leaving an application or environment |
| **Lateral movement** | Moving from one compromised entry point to other systems or resources |
| **Blast radius** | Potential scope of impact resulting from an incident |
| **ZTNA** | Zero Trust application access, commonly combining identity and context |
| **PEP / PDP / PA** | Enforcement / decision / access-path administration points under ZTA |
| **mTLS / workload identity** | Mutual connection authentication / identity used by a service or process |
| **NetworkPolicy** | Kubernetes object specifying permitted pod/namespace connections at L3/L4 |
| **RBAC / ABAC** | Role-based / attribute- and context-based access control |
| **IdP / SSO / SCIM** | Centralized auth / federated login / user and group lifecycle sync |
| **JML** | Joiner–Mover–Leaver: managing identity through onboarding, role change, and departure |
| **Effective policy** | Actual net connectivity/access rights after merging all applicable rules |
| **Residual access** | Paths, roles, sessions, or credentials still working after authorization ended |
| **Policy drift** | Divergence between desired policy and currently active policy |

### Conceptual References

- **NIST SP 800-207 — Zero Trust Architecture:** principles, PEP/PDP/PA, policy-driven access, and minimizing implicit trust.
- **NIST SP 800-207A — A Zero Trust Architecture Model for Access Control in Cloud-Native Applications in Multi-Cloud Environments:** applying ZTA to cloud-native workloads and apps.
- **NIST SP 800-53 — Security and Privacy Controls:** access, configuration, auditing, and monitoring control families.
- **Kubernetes Documentation — Network Policies:** `podSelector`, `namespaceSelector`, ingress/egress semantics, and additive policy behavior.
- **Kubernetes Documentation — Pod Security Standards and RBAC:** protecting workloads/namespaces, runtime configs, and metadata edit permissions.
- **SPIFFE/SPIRE and service mesh documentation:** workload identity models, mTLS, and principal-based policies where supported.
- **RFC 7643 / RFC 7644 — SCIM:** user/group synchronization in IAM, not a substitute for runtime authorization.
- **OpenID Connect / OAuth 2.0:** distinguishing SSO authentication, tokens, scopes, and resource-server checks.
- **OWASP API Security Top 10:** object-level/function-level authorization controls complementing network segmentation.

**Key takeaway:** Micro-segmentation in Zero Trust IAM is not merely "closing more network ports." It is the ability to prove that **the right human or workload, in the right state with valid rights, can traverse only the necessary boundaries to perform authorized actions on the right resources**. When identity, roles, sessions, workloads, or risks change under **JML and live operations**, access paths must be updated, revoked, and **verified at enforcement points**, reducing lateral movement and residual access.
