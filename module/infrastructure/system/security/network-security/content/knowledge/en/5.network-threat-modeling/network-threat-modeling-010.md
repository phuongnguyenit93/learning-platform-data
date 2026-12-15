# Elevation of Privilege over the Network

> **Module:** `SECURITY_NETWORK_SECURITY`  
> **Chapter:** Network Threat Modeling  
> **Focus:** Modeling paths through which a low-privilege actor can gain higher privileges across network connections, services, identities, and trust policies.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **Elevation of Privilege (EoP)** in the STRIDE model and distinguish it from mere address reachability, lateral movement, or data theft.
2. Identify assets, actors, initial privileges, target privileges, entry points, data flows, and **trust boundaries** in network architectures.
3. Describe EoP scenarios involving VPNs, firewalls/segmentation, internal APIs, service-to-service calls, DNS/Wi-Fi, and cloud/Kubernetes.
4. Construct threat statements, represent attack paths, assess risks, and choose layered controls.
5. Design negative authorization tests, IDS/IPS monitoring, and evidence checks to confirm EoP is prevented.

## 1. What Is Elevation of Privilege over the Network?

**Elevation of privilege** occurs when an actor holding a certain privilege level can perform an action or exercise a capability that policy restricts to a higher privilege level. In networks, this commonly appears when access over a network channel is mistaken for authority to execute operations on the receiving system.

Example: an employee with a `viewer` account is permitted VPN access to read reports. If, solely because traffic originates from the VPN, an admin API allows that employee to edit other users' roles, an authorization boundary has been bypassed. **Network entry** was treated as **proof of administrative privilege**.

EoP can cross multiple types of boundaries:

- **Network boundaries:** Internet → DMZ → internal network → management network; employee VLAN → server VLAN.
- **Identity boundaries:** standard user → admin; workload A → identity of workload B; low-privilege service account → cloud-admin account.
- **Application boundaries:** read-only endpoints → endpoints modifying configs, roles, secrets, or permissions.
- **Control-plane boundaries:** application data flows → APIs controlling Kubernetes, hypervisors, firewalls, cloud IAM, or DNS administration.

**Being able to connect to an IP/port does not create EoP on its own.** To conclude EoP exists, you must also demonstrate a **flawed authorization decision** or ability to exercise privileges outside granted scope. Good network design narrows reachability; proper authentication and authorization at the service decide whether an actor is permitted to perform an action.

### Distinguishing Often-Conflated Phenomena

| Phenomenon | Meaning | Necessarily EoP? |
|---|---|---|
| **Network reachability** | Can send packets to destination IP/port | **No**; proves only a network path exists |
| **Lateral movement** | Actor moves from one host/service to another | **Not necessarily**; may still operate at the same privilege level |
| **Privilege escalation** | Actor gains capability reserved by policy for higher privilege | **Yes**; this is the outcome to demonstrate |
| **Authentication bypass** | Service accepts requests lacking valid identity | **Can** lead to EoP if it unlocks privileged operations |
| **Authorization bypass** | Valid identity permitted to do things outside its scope | **Common source of EoP** when the action requires higher privilege |
| **Information disclosure** | Reads unauthorized data | An access-control flaw; **not always** equivalent to gaining admin control |
| **Remote code execution (RCE)** | Can run code on a remote component | Privilege gained depends on compromised process and accessible identities |

In **STRIDE**, the final **E** stands for *Elevation of Privilege*. Other STRIDE categories can participate in the same attack path: Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service. A path may cross several categories; state clearly **which condition actually elevates privileges**.

## 2. How to View a Network-Based Privilege Escalation Path

A clear EoP scenario answers six questions:

1. **Who starts?** Standard user, guest Wi-Fi device, VPN account, public app, or low-privilege workload?
2. **What is the baseline privilege?** Read-only reports, calling public APIs, subnet connectivity, limited service account?
3. **What is the higher-privilege asset?** Admin API, token-minting service, secrets store, IAM, control plane, admin host, writable database?
4. **What path exists?** DNS → endpoint → VPN/firewall → API gateway → backend → management service?
5. **Which control failed or is missing?** Letting source network determine privilege, missing backend role checks, trusting internal headers, overly broad shared tokens, over-privileged service accounts?
6. **What is the observable escalated outcome?** Successful role change, high-privilege token issuance, firewall policy edit, admin account creation, or querying privileged resources under a low-privilege identity?

A simple attack-path representation:

```mermaid
flowchart LR
    A["Low-privilege actor"] --> B["Network path / VPN / API"]
    B --> C{"Trust boundary"}
    C --> D["Target service"]
    D --> E{"Authn and per-action permission check"}
    E -- "Sufficient privilege" --> F["Execute legitimate action"]
    E -- "Insufficient privilege" --> G["Deny and write audit"]
    C -. "Flawed assumption: from this net = admin" .-> H["Skip permission check"]
    H --> I["Unauthorized privileged action (EoP)"]
```

The dashed line illustrates a **dangerous trust assumption**. This is an analytical diagram, not a claim that every system has that flaw.

## 3. Sample System Model and Trust Boundaries

Consider an enterprise reporting platform with regular users, admins, VPN, API gateway, backend, management system, and cloud services.

```mermaid
flowchart TB
    subgraph Z0["Zone 0 — Internet / Wi-Fi / external devices"]
        Guest["External users / devices"]
    end
    subgraph Z1["Zone 1 — Managed entry points"]
        VPN["VPN / Identity-aware access"]
        GW["API gateway + TLS"]
    end
    subgraph Z2["Zone 2 — Application services"]
        API["Reporting API"]
        DB[("Reporting database")]
        Worker["Background worker workload"]
    end
    subgraph Z3["Zone 3 — Management / control plane"]
        Admin["Admin API"]
        IAM["IAM / secrets / cloud control plane"]
    end
    Guest -->|"Account + VPN auth"| VPN
    Guest -->|"HTTPS + user token"| GW
    GW -->|"Identity + context"| API
    API -->|"Business read/write permissions"| DB
    API -->|"Controlled service requests"| Worker
    VPN -->|"Restricted management path"| Admin
    Worker -->|"Workload identity"| IAM
    Admin -->|"Admin identity + permission check"| IAM
```

**Boundaries to mark on the diagram:**

- **Z0 → Z1:** is the device allowed onto the network or to call APIs; how are user identity and device posture verified?
- **Z1 → Z2:** how does the gateway pass identity context to the backend? Does the backend verify signatures, audience, scope, role, and resource itself?
- **Z2 → Z3:** can business workloads call management? Who is authorized to obtain control-plane tokens? Are roles separated or is a shared service account used?
- **Among Z2 components:** are there separate boundaries for service-to-service calls, mTLS, tokens, database permissions, and east–west networking?

**Do not use a subnet as an identity.** Internal IPs, VPN presence, or an mTLS connection prove something about the connecting source, yet do not prove the end user behind it is allowed to alter permissions. Every sensitive operation must check **principal + action + resource + context** against applicable policy.

### Assets and Target Privileges Table

| Asset | Legitimate actor | Privileged action | Enforcement boundary |
|---|---|---|---|
| Reporting API | Employees with matching role | Read/edit authorized reports | API authorization and data-object scoping |
| Admin API | Authenticated administrators | Assign roles, lock accounts, change config | Identity-aware access, role/permission checks at Admin API |
| Database | Backend with service identity | Update admin tables / read sensitive data | Connection rights, DB accounts, table/operation permissions |
| Cloud IAM | Authorized workload identity | Create keys, change roles, edit policies | Workload identity, IAM policies, and auditing |
| DNS/VPN/firewall control plane | Authorized operations team | Change routes, rules, DNS records, VPN profiles | Management APIs, MFA, authorization, and change approvals |

## 4. Typical EoP Scenarios

These scenarios help **specify required defensive conditions** without assuming any system is flawed. In each scenario, the crux is whether **a network path + flawed authn/authz/delegation** creates privileges exceeding initial authority.

### 4.1 Over-Trusting VPN Users

**Context:** A user in the `viewer` group has VPN access and report-reading permissions. The Admin API is protected by an ACL allowing only VPN range sources, yet the application **omits per-operation admin permission checks**.

**Risk path:** Standard VPN account → permitted to reach Admin API → role-modifying call accepted by backend.

**EoP point:** A `viewer` user edits others' permissions. Allowing port access over VPN is **not yet** EoP; accepting the admin operation is EoP.

**Defenses:** decouple network policy from authorization policy. Protect Admin APIs with strong authentication, per-request and per-object role/permission checks; enforce deny-by-default and audit privileged changes.

### 4.2 Confused Deputy Between Microservices

**Context:** The API gateway authenticates users. Service A receives a request from a `viewer` user, then calls Service B using an **over-broad admin service token**. Service B checks only Service A's token without considering the original user's permissions or business context.

**Risk path:** Low-privilege user → Service A (permitted to call) → Service B trusts A's authority → admin-only action executes.

**EoP point:** The system exercises Service A's privilege to perform an action the user was unauthorized to request (*confused deputy*). mTLS between A and B authenticates the two services, yet **does not replace intent-aligned authorization**.

**Defenses:** clearly separate service identity from user permissions; issue/exchange narrow-audience, narrow-scope tokens; enforce authorization inside Service B, never trusting arbitrary client headers; authorize per operation and resource.

### 4.3 Public Service Acting as Bridge to Internal Endpoints

**Context:** A public API accepts a user-supplied URL to fetch resources. Lacking destination controls, this feature can be abused to make the public service send requests to admin endpoints or internal resources unreachable directly from the Internet.

**Related concept:** **Server-side request forgery (SSRF)** can create unintended access paths. **SSRF is not automatically EoP**; you must determine whether the request carries stronger identity, whether internal endpoints lack controls, or whether privileged credentials can be exposed or reused.

**EoP point:** If the public service uses its own privilege to execute admin actions on behalf of a low-privilege user, a privilege boundary has been crossed.

**Defenses:** restrict outbound destinations via allowlists, block unnecessary internal/metadata targets, enforce consistent redirect and DNS checks, use least-privilege workload identities, and check identity/business rules at target endpoints. In cloud environments, metadata access controls and attached identity scopes are two separate layers.

### 4.4 Over-Broad Service Account Privileges in Cloud or Kubernetes

**Context:** A workload tasked solely with shipping logs runs with a service account allowed to edit secrets, RBAC, or other management resources, and can reach the control-plane API.

**Risk path:** Low-business-privilege workload compromised or abused → uses workload identity → calls control-plane API → modifies resources beyond need.

**EoP point:** Workload privileges exceed business duties and intended boundaries; an actor can execute control-plane actions via that identity. **NetworkPolicy** narrows reachability to the API yet does not replace **RBAC/IAM** when a valid path remains.

**Defenses:** dedicated service accounts per workload, least-privilege RBAC/IAM, avoid mounting unnecessary tokens, restrict egress, lock down management paths, and audit grant events. Distinguish Kubernetes permissions from cloud-provider permissions: they use distinct policy systems.

### 4.5 Manipulated Wi-Fi, DNS, or Connectivity Paths

**Context:** A device joins untrusted Wi-Fi or receives anomalous resolvers/routes. An attacker may try steering an admin workflow or making the device connect to an unexpected endpoint.

**Distinction:** DNS spoofing or route manipulation belongs to **Spoofing/Tampering**. They form part of an EoP chain only if followed by identity theft/swapping, skipped TLS verification, or executing unauthorized actions. TLS with proper hostname and certificate verification blocks many simple redirection vectors.

**Defenses:** separate guest/employee/admin Wi-Fi, protect DHCP/DNS, use VPN or authenticated links where appropriate, enforce TLS checks, MFA, and device management. DNSSEC/DoH/DoT solve specific DNS properties; **they do not enforce API admin authorization**.

### 4.6 Proxy, Header, and Connection-Identity Trust Flaws

**Context:** A backend trusts headers like `X-User-Role` or `X-Forwarded-For` as proof of higher privilege while clients can reach the backend directly or proxies fail to sanitize incoming headers.

**EoP point:** A client-controlled value is accepted by the backend as admin authority. Forwarded headers carry meaning only within a **properly configured proxy trust model**; header names are not cryptographic proof.

**Defenses:** accept identity metadata only from authenticated, trusted gateways, block bypass routes, strip/overwrite client-sent headers, verify tokens at enforcement points, and enforce authorization in the backend.

## 5. From Network Diagrams to Threat Statements

A useful **threat statement** captures *actor*, *entry point*, *boundary*, *broken assumption*, *privileged action*, *impact*, and *verification evidence*. Avoid vague statements like "hacker gets admin over network," which fail to identify what control needs fixing.

Suggested structure:

> **If** [actor with initial privileges] can [traverse a valid or unintended network flow] to [service/asset], **and** [identity/permission checks fail], **then** the actor can [specific privileged action], causing [impact]; **detected by** [logs/events] and **prevented by** [policy/control].

### Scenario Analysis Table

| ID | Initial privilege / entry point | Boundary & assumed weakness | Unauthorized action | Defenses to verify |
|---|---|---|---|---|
| `EOP-01` | `viewer` user with VPN | VPN → Admin API; network ACL used instead of RBAC | Grant admin role | All role changes require admin permission inside app |
| `EOP-02` | Low-privilege user calls Reporting API | Gateway → Service A → B; service token too broad | Modify B's policies | B validates original principal/business authz and call scope |
| `EOP-03` | Internet client uses URL-fetch endpoint | Public service → internal zone; unrestricted egress | Drive admin feature via service identity | Block unapproved targets, least privilege, authz at target |
| `EOP-04` | Log-processing workload | Pod/workload → control plane; over-privileged service account | Modify secrets/IAM policies | Least-privilege RBAC/IAM, egress policy, audit |
| `EOP-05` | User on untrusted Wi-Fi | DNS/route → admin workflow; accepts wrong target identity | Abuse admin session | TLS validation, MFA, segmentation, appropriate session binding |
| `EOP-06` | Client reaches backend directly | Proxy → backend; backend trusts role header | Execute admin commands | Block proxy bypass and enforce independent backend authz |

Every row requires a **feasible path** and a **concrete flaw**. If only an "open port" hypothesis exists, classify it as *exposure to verify* rather than immediately labeling it EoP.

## 6. EoP Threat Modeling Workflow

### Step 1 — Define Scope and Assumptions

Record the product/environment, endpoints, admin flows, user and workload identities, source networks (LAN, Wi-Fi, VPN, Internet, cloud), and out-of-scope items. Separate **legitimate paths** (e.g., admin reaching management API via VPN) from **unwanted paths** (e.g., `viewer` user calling the same API directly).

### Step 2 — Inventory Privileged Assets and Operations

List permission-granting APIs, IAM, secret managers, Kubernetes control planes, DNS updaters, firewalls, VPNs, databases, and config-changing actions. For each action, specify authorized principals and **policy enforcement points**. One service may expose public read APIs alongside ultra-sensitive write APIs; never collapse them into a single "has server access" label.

### Step 3 — Draw Data Flow Diagrams (DFD) and Trust Boundaries

Record **source → destination** flows, protocols, transmitted identities, who validates tokens/certificates, routes/firewalls, and where user tokens swap to service tokens. Mark where untrusted data enters high-privilege zones. Never omit **east–west** microservice traffic and management flows inside VPCs/VNets.

### Step 4 — Enumerate Scenarios by Baseline Privilege

For each low-privilege actor, ask:

- Which **interfaces/permissions** are reachable via VPN, Wi-Fi, API gateway, or intermediary workloads?
- Does the target service infer privilege from subnets, headers, mTLS service identity, or broad tokens?
- Does a service act on a user's behalf without checking the original user's permissions?
- What can an abused workload account do across the network and control plane?
- If DNS/routes/proxies are manipulated, do service and session authentication still hold?

### Step 5 — Assess Likelihood and Impact

You can use a qualitative **1–5** scale for *likelihood* and *impact* and compute *priority = likelihood × impact*. This is an **illustrative convention**, not a replacement for CVSS or corporate risk policy.

| Sample scenario | Likelihood (1–5) | Impact (1–5) | Illustrative score | Rationale |
|---|---:|---:|---:|---|
| Viewer over VPN edits roles due to missing RBAC | 4 | 5 | **20** | Many users have VPN; role modification has major impact |
| Logging workload holds very broad cloud IAM | 3 | 5 | **15** | Depends on workload abuse; broad privilege scope |
| Client reaches admin port yet blocked by both RBAC and MFA | 2 | 2 | **4** | Exposure exists, yet EoP preconditions unmet |

Explain scores factually: **who holds initial privilege**, whether multiple conditions must align, how compensating controls perform, and which assets target privileges affect. Never assign scores mechanically without adequate evidence.

### Step 6 — Lock Down Controls, Owners, and Acceptance Criteria

For each risk, record **preventive controls**, **monitoring**, **negative tests**, owner, and status. Re-run the threat model when adding endpoints, altering VPN networks, opening inter-subnet routes, changing RBAC/IAM, adding service accounts, editing DNS/DoH, or changing proxy architecture.

## 7. Designing Defense in Depth

### 7.1 Identity, Authentication, and Authorization

**Authentication** answers "who is calling?" **Authorization** answers "who may perform which action on which object?" EoP typically lives in the second decision.

- Enforce **server-side** permission checks per operation and resource, even when gateways or UIs already checked.
- Apply **deny by default**, least privilege, object-level authorization, and role/attribute verification at execution time.
- Validate token signature, issuer, audience, expiry, and scope; prevent tokens meant for Service A from authorizing Service B.
- Separate **service identity** from **end-user permissions**; when delegating across services, preserve context safely.
- Require MFA or strong authentication for admin tasks; protect admin sessions and tokens per policy.
- Never use IP addresses, VPN membership, DNS hostnames, or arbitrary headers as **sole proof** of privilege.

### 7.2 Segmentation, Firewalls, VPNs, and Zero Trust

- Design user, DMZ, application, data, and management zones; restrict inter-zone routes/ACLs to genuinely required flows.
- Isolate **management plane** connectivity from general user and workload networks; restrict direct admin paths.
- Apply **least privilege** to firewall and egress rules; monitor configuration changes.
- Treat VPN as a tunnel-establishment mechanism, **not an admin role**. Verify identity, privilege, and context at every sensitive service.
- In Kubernetes, pair NetworkPolicy (where enforced by the network plugin) with RBAC and workload policies; NetworkPolicy neither grants nor revokes IAM permissions.
- In cloud environments, security groups/NACLs, private endpoints, workload identities, and IAM policies address distinct layers and must be designed together.

**Example policy decision table** (architectural, not specific firewall syntax):

| Source | Destination | Network path rule | Operation permission |
|---|---|---|---|
| `viewer` via VPN | Reporting API | Allow HTTPS | Read only authorized reports |
| `viewer` via VPN | Admin API | Deny at network if possible | If reachable, server must still return `403` for admin actions |
| Strongly authenticated admin | Admin API | Only from approved admin channel | Permit role-aligned actions, log audit |
| Reporting workload | Cloud IAM | Only needed endpoints | Cannot create roles, keys, or out-of-scope policies |
| Guest Wi-Fi | Management network | Default deny | No management privileges |

### 7.3 DNS, Wireless, and Connection Trust Defenses

DNS can alter where a client attempts to connect without granting admin rights. To stop DNS/route manipulation from fueling EoP: enforce TLS name and certificate checks, block validation bypasses, isolate guest Wi-Fi, protect resolvers, and avoid exposing admin endpoints. mTLS identifies services **when properly deployed**, yet still requires app-layer authorization.

### 7.4 Blast-Radius Reduction When a Component Is Compromised

Assume a microservice is compromised: it should hold only the tokens, roles, routes, and secrets required for its job. Scope tokens by audience/scope, short lifetime, and context; separate admin accounts and avoid sharing credentials across workloads. Upon evidence of token exposure, be able to revoke/rotate keys and audit exercised privileges.

## 8. Detecting EoP in Logs and Traffic

EoP happens at the intersection of networking and authorization: NetFlow alone is usually **insufficient** to prove an unauthorized privileged action. Correlate:

| Signal | Observation source | Correlate with |
|---|---|---|
| Regular user hits admin endpoint | API gateway, WAF, firewall, VPN | User identity, role, endpoint, `401/403/2xx` status |
| Spike in role, token, or IAM policy edits | App audit logs, IdP, cloud control plane | Initiator, before/after privileges, approved change request |
| Unusual east–west traffic to management plane | Flow logs, firewalls, IDS/IPS | Workload identity, recent route edits, workload deployments |
| Backend receives identity header from untrusted source | Reverse proxy, API server, ingress logs | Proxy config, trust boundary, token validation |
| DNS points admin endpoint to unusual target | DNS resolver/zone audits | Valid changes, TLS validation, admin flow anomalies |
| Low-privilege workload calls high-privilege API | Service mesh, traces, app audits, cloud IAM logs | Service identity, token audience/scope, impacted resource |

**Key audit fields:** timestamp; actor and workload identity; action and resource; `ALLOW/DENY` decision; policy reason; connection source; request/correlation ID; state-change outcome. Never log raw passwords, access tokens, or secrets.

IDS/IPS can alert on unusual flows, yet many EoP cases use **valid HTTPS and real accounts**, making detection reliant on app and IAM audits. A `200` status also does not prove EoP by itself: it could be an authorized read. Confirm that **an unauthorized action actually succeeded**.

## 9. Controlled Defense Testing

Test in authorized environments using test identities and non-sensitive data. The goal is **verifying security invariants**, not compromising live production systems.

### Invariant 1 — Low-Privilege User Cannot Change Roles

```gherkin
Feature: Admin role assignment is restricted
  Scenario: Viewer attempts an administrator-only operation
    Given a test user with the viewer role
    And the user can reach the API through the approved VPN
    When the user requests a role-changing operation
    Then the API denies the operation with HTTP 403
    And the target user's role remains unchanged
    And the authorization denial is recorded in audit logs
```

Note: `401 Unauthorized` typically indicates missing or invalid authentication; `403 Forbidden` typically indicates authenticated identity lacking required permission. Some systems intentionally hide resources with `404`; **verifying actual state and audit logs matters more than a single status code**.

### Invariant 2 — Prevent Out-of-Context Service Token Reuse

```gherkin
Scenario: A workload token cannot authorize unrelated admin actions
  Given Service A has a token scoped to report generation
  When Service A calls a privileged IAM or administration operation
  Then the destination validates token audience and permission
  And the operation is denied
  And no administrator state is changed
```

### Invariant 3 — Independent Network Path and Permission Controls

| Test case | Network-layer expectation | Application-layer expectation |
|---|---|---|
| Guest Wi-Fi → Admin API | Blocked by segmentation | Still requires authn/authz if unexpected path exists |
| Viewer via VPN → read endpoint | Permitted required HTTPS path | Returns only granted resources |
| Viewer via VPN → admin action | Restricted path where possible | Rejects operation; no state change |
| Reporting workload → cloud control plane | Egress limited to need | IAM grants no admin rights |
| Valid admin → Admin API | Allowed only over approved admin channel | Valid role; action fully audited |

For failing tests, distinguish: **blocked by firewall**, **unauthenticated**, **unauthorized**, **resource missing**, or **application error**. These carry distinct meanings and remediations.

## 10. Worked Threat Modeling Exercise

**Simulated context:** An enterprise has two VLANs: employee and management. VPN lets employees access a reporting app. The reporting service calls a configuration storage service using a service token empowered to modify all configurations. The config storage service accepts any request from reporting and checks only the service token. The system logs VPN and firewall traffic, yet lacks per-user auditing on the config storage service.

**Analysis tasks:**

1. Name at least two trust boundaries and the principals crossing each.
2. Which action creates EoP, and which step is merely network reachability?
3. Propose mitigations at network, application/identity, and monitoring layers.
4. Provide two negative tests to verify the new design.

### Suggested Answers

**Boundaries:** VPN/client → reporting API (user token entering service); reporting API → configuration service (user identity/role transitioning to service token); configuration service → administrative config assets. Proper VLAN segmentation is one layer, yet insufficient to capture identity boundaries.

**EoP point:** A read-only employee asks reporting to perform an action that causes the configuration service to alter admin-only policies/configs. Having a route from reporting to the config service or holding a service token is **not enough to conclude EoP**; you must show the service executes admin edits outside the user's privilege.

**Mitigations:**
- Network: permit only necessary reporting ↔ configuration service flows; restrict management network and egress.
- Identity: least-privilege service tokens; configuration service enforces per-operation permissions, safely propagating user context where delegation is designed; separate read APIs from admin APIs by policy.
- Monitoring: audit user, service identity, operation, resource, policy decision, and correlation ID; alert on out-of-process config edits.

**Negative tests:** (1) A `viewer` user cannot modify config even with normal VPN and backend connectivity; system denies and leaves data intact. (2) Reporting token used for out-of-scope IAM/config admin calls is denied and logged even when a network path exists.

## 11. Review Questions

1. Why does opening a TCP connection to an Admin API not prove EoP?
2. Should a `viewer` user who succeeds at VPN login automatically gain firewall rule editing rights? Where must checks be placed?
3. What is the difference between mTLS service-identity authentication and per-user operation authorization?
4. When a workload holds an overly broad cloud IAM token, is NetworkPolicy enough to stop privilege abuse? Why or why not?
5. Is DNS spoofing EoP by itself? What additional steps create an EoP chain?
6. Which log sources distinguish an unfamiliar connection from a successful unauthorized privilege grant?

**Answer direction:** Everything centers on three questions: **who is calling**, **what are they allowed to do**, and **which control actually makes the decision**. Network reachability enables many attack paths, yet EoP is confirmed only when privileges expand beyond policy.

## Summary

In network threat modeling, **Elevation of Privilege** is crossing a **privilege boundary**, often through a network flow, intermediary service, or machine identity. Firewalls, segmentation, VPNs, DNS protection, TLS, and IDS/IPS create vital defensive layers; however, they must pair with **authentication, authorization, least-privilege IAM/RBAC, and auditing** right at the point of execution. Explicitly document baseline privilege, target privilege, path, policy flaw, impact, and verification checks so your threat model becomes an actionable defense plan.

**Further reading:** STRIDE threat modeling; NIST SP 800-207 (*Zero Trust Architecture*); OWASP *Authorization Cheat Sheet*, *API Security Top 10*; MITRE ATT&CK (*Privilege Escalation* and *Lateral Movement* tactics). These references complement categorizing, policy design, and environment-specific control selection.
