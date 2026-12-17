# Drawing a Secure Architecture for a Sample Application

## 1. Objectives of the Comprehensive Hands-On Lab

An architecture diagram containing a gateway, a database, a queue, and a few padlock icons **is not yet a secure architecture**. A secure architecture must explain: **which assets need protection, who can access them, which trust boundaries are crossed, where permissions are enforced, what happens when a control fails, and what evidence proves the design actually blocks unauthorized behavior**.

This lab guides learners through building a set of security diagrams and documentation for the sample application **TeamDocs**, a multi-tenant document management SaaS platform. Learners progress from an insecure baseline design, through attack-path analysis, to an architectural design incorporating **default deny, least privilege, defense in depth, secure failure, trust boundaries, and attack-surface reduction**.

This is a hands-on lab in the **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES** module, aimed at applying secure design principles such as least privilege, secure defaults, defense in depth, and fail-safe error handling; practicing trust boundary identification, attack surface reduction, and evaluating architectural decisions prior to implementation.

**Expected deliverables** consist of more than a single diagram:

1. **Context diagram**: actors, the system, and third parties.
2. **Container/component diagram**: APIs, services, identity sources, data stores, queues, and policy enforcement points.
3. **Data-flow diagram (DFD)**: data sources, sensitive flows, storage zones, and trust boundary crossings.
4. **At least three sequence diagrams**: document read, file upload, and asynchronous data export.
5. **A subject–action–resource matrix** along with security invariants.
6. **Threat register**: assumptions, attack paths, controls, residual risks, and owners.
7. **One or more ADRs**: architectural choices, trade-offs, and revisit triggers.
8. **A test suite / acceptance gates** proving the invariants before promoting to production.

The Mermaid snippets below can serve as a **starting point** in Mermaid-compatible tools or be ported to draw.io, PlantUML, C4, or your team's modeling tool. **Diagrams do not enforce policy on their own**: every PEP, RLS, IAM, and "private" label in a diagram requires separate implementation and testing.

### 1.1. Scope and Completion Criteria

The lab is complete when you can clearly answer:

- Can a tenant A user read a tenant B document by changing an ID, calling a secondary API, using search, or using a file download URL?
- Can an authenticated worker use its technical privileges to export any document?
- When export permission is revoked while a job is waiting in the queue, what happens when the worker executes?
- If the policy engine, key service, scanner, or database fails, is sensitive data granted access by default?
- If a service is compromised, what is the blast radius of its workload identity and network egress?
- Which paths generate or store personal data, and for how long is it retained?
- How is a new route, IAM change, tenant model update, or policy change re-verified?

## 2. Business Context of the TeamDocs Application

TeamDocs enables enterprises to store and collaborate on documents. Multiple enterprises share the same infrastructure, but data and permissions must be isolated per tenant.

### 2.1. Required Features

| Code | User story | Related data flow |
| --- | --- | --- |
| F01 | Sign in via an enterprise identity provider | Browser ↔ IdP ↔ Web/API |
| F02 | View document list within an authorized workspace | Browser → API → metadata DB/search |
| F03 | Read metadata and download a document's file | Browser → API → DB/Private Object Storage |
| F04 | Upload a file and run safety checks before publishing | Browser → API/staging storage → scan worker |
| F05 | Edit title, classification, and owner according to permissions | Browser → API → metadata DB |
| F06 | Submit a request to export a set of documents | Browser → API → queue → export worker → storage |
| F07 | Tenant admin manages members/roles of their own tenant | Admin → API → entitlement store |
| F08 | Security/Ops traces sensitive activities | Audit/telemetry → authorized investigation system |
| F09 | Send notification when document processing completes | Worker → notification adapter → email provider |

### 2.2. Intentionally Out-of-Scope Features

- No public share link feature by default. If enabled, it is **a separate capability** requiring its own policy, expiration, revocation, and tests.
- Do not allow uploading and executing user macros/scripts on the application server.
- Do not store plaintext user passwords; delegate authentication to a trusted IdP with an appropriate contract.
- Do not process payment cards directly.
- Do not allow users to execute arbitrary SQL queries or configure arbitrary webhooks/URLs in the baseline version.
- Do not assume an operator support account inherently has permission to view all tenants' content.

Explicitly documenting non-goals helps **reduce the attack surface** and prevents an overly broad design. If product requests a new feature, reopen the threat model instead of adding an undocumented endpoint.

### 2.3. Data and Non-Functional Requirements

| Data type | Examples | Design requirements |
| --- | --- | --- |
| Identity | Subject ID, tenant membership, role | Authoritative source; do not trust client-asserted roles |
| Metadata | Document ID, tenant, owner, classification, state | Object-level authorization, tenant scope |
| File content | PDF, images, internal document files | Private storage, restricted access, scan before publication |
| Export artifact | ZIP/CSV containing multiple documents | Separate export permission, short TTL, retention |
| Audit | Actor ref, action, resource ref, decision ID | Traceable; do not log secrets or file contents |
| Secret/key | Workload secret, signing key, KMS key | Lifecycle management, scoped permissions, rotation |
| Operational telemetry | Metrics, traces, error codes | Do not copy PII/tokens into labels/logs |

**Lab assumptions:** the application serves multiple tenants on shared infrastructure, with browsers and a group of admins; metadata and file content are stored separately. Retention periods, regulatory requirements, data classifications, and latency targets are **parameters defined by the learner** based on context, not fabricated as guarantees of a real system.

### 2.4. Actors and Preliminary Permissions

| Actor | Permitted actions | Not permitted by default |
| --- | --- | --- |
| Viewer | List/read/download documents within granted scope | Update/export arbitrary documents |
| Editor | Create, edit metadata, and upload documents within scope | Arbitrarily change tenant/owner, approve privileged exceptions |
| Exporter | Create export jobs for an authorized set of documents | Export another tenant's data or act on revoked permissions |
| Tenant admin | Manage membership within own tenant and per product policy | Grant permissions for another tenant |
| Security operator | View audit logs and perform authorized incident response | Read arbitrary file contents without purpose/authorization |
| API workload | Check business permissions, retrieve metadata | Arbitrarily read buckets or secrets |
| Scanner worker | Read staging files to scan, write scan results | Read published private files outside its queue |
| Export worker | Process authorized jobs, write artifacts to the right prefix | Bypass object authz using service credentials |

## 3. Establishing Security Invariants Before Drawing the Architecture

A **security invariant** is a statement that must hold true across all allowed states, not only when every service is healthy. Invariants should be written as testable criteria.

| ID | Invariant | Representative falsification test |
| --- | --- | --- |
| INV-01 | No tenant A user can read/modify/export a tenant B document without a valid exception | Use token A, swap object ID to document B |
| INV-02 | Read permission does not automatically imply write/export/share | Viewer calls export or PATCH endpoint |
| INV-03 | No file that has not passed the scan/publish gate can be downloaded by other users | Download an object in `pending_scan` state |
| INV-04 | A decision missing evidence or encountering PDP failure never becomes `allow` | Disconnect PDP; verify DB/storage does not serve data |
| INV-05 | Worker does not use a stale `authorized` flag to export data after revocation | Enqueue → revoke → execute |
| INV-06 | A service account only holds permissions needed to operate within its scope | Use scanner identity to access export bucket |
| INV-07 | Tokens/URLs/secrets are not leaked via unrelated logs or responses | Inject synthetic canary strings in payload/logs |
| INV-08 | Only controlled artifacts pass through CI/CD into production | Wrong-digest or unsigned artifact is blocked |
| INV-09 | No internal API or admin path bypasses action/object checks | Call API via permitted private/worker paths in test |
| INV-10 | Permission revocation is enforced per the approved contract across all traffic-serving regions | Stale/offline node attempts sensitive action |

Every problem does not have to be solved by a single layer. For instance, INV-01 may require **API object authorization**, tenant-scoped queries, RLS/DB roles, and storage IAM. These layers protect against different failure modes.

### 3.1. Distinguishing Mandatory Requirements from Trade-Off Choices

**Mandatory:** tenant isolation; action/object checks; never granting permissions from untrusted input; never performing sensitive actions without a valid decision; protecting secrets.

**Trade-off candidates:** PDP latency, risk-appropriate caching strategy, single-region vs. multi-region, sync vs. async scanning, search engine choice, operational cost, download URL TTL within policy bounds.

An option with better latency that allows cross-tenant reads is not a valid trade-off if tenant isolation is a mandatory requirement.

## 4. Step One: Draw an Insecure Architecture to Find Weaknesses

Do not jump straight to drawing an "ideal architecture" and lose sight of the risk paths in an existing design. First, describe a minimal hypothetical structure and **mark where unverified assumptions lie**.

~~~mermaid
flowchart LR
    U["Browser / User"] --> GW["Gateway - check login"]
    GW --> API["Monolithic API"]
    API --> DB[("Shared DB - all tenants")]
    API --> BKT[("Object Storage - broad access")]
    API --> Q[["Queue"]]
    Q --> W["Worker - shared service role"]
    W --> DB
    W --> BKT
    OPS["Admin script"] --> DB
~~~

### 4.1. Identifying Risk Paths

1. The gateway only checks login; the API may not yet check **permissions on the specific object**.
2. The API and worker may share broad DB/storage credentials.
3. Storage may allow downloads via guessable keys or overly broad URLs.
4. Uploaded files may be placed directly into the download bucket before safety verification.
5. Queue messages may be treated as trusted commands without verifying the producer or permissions at execution time.
6. Admin scripts may read the DB across all tenants directly, outside the audit flow.
7. Boundaries for the identity provider, KMS/secret store, audit, or email provider are missing.
8. There is no handling strategy for PDP/DB/scan service failures, stale tokens, or job retries.

These are **architectural hypotheses**, not proof that a real product is vulnerable. They must be cross-checked against code, config, IAM, routes, and negative tests. In this lab, we design controls to block these paths.

### 4.2. Numbering Trust Boundaries

| ID | Boundary | Assets/trust requiring verification |
| --- | --- | --- |
| TB-01 | Internet → Edge/API | Requests, tokens, and caller-asserted headers |
| TB-02 | Edge → Workload | Service identity, tenant, action, and authenticated context |
| TB-03 | API/Worker → AuthZ/DB | Object permissions, entitlement freshness, DB privileges |
| TB-04 | API → Queue → Worker | Producer, message integrity, replay, delegated user scope |
| TB-05 | Workload → Object Storage/KMS | File key, object ACL, data class, decryption rights |
| TB-06 | Workload → External provider | Permitted payload, egress, partner credentials |
| TB-07 | CI/CD/Ops → Runtime | Who can change code, policies, roles, and rollbacks |
| TB-08 | Service → Telemetry/Audit | No data leakage and no unauthorized deletion/tampering of evidence |

A boundary does not necessarily correspond to a subnet. **A trust boundary can exist between two processes on the same network, between two tenants in the same DB, or between application code and a high-privilege credential.**

## 5. Step Two: System Context Diagram

The context diagram answers **who uses the system, who owns identity, and where data/privileges flow to external systems**. At this level, individual database tables do not need to be shown.

~~~mermaid
flowchart LR
    USER["Tenant employee"]
    ADMIN["Tenant admin"]
    SEC["Security / Ops"]
    APP["TeamDocs SaaS"]
    IDP["Enterprise IdP / OIDC"]
    MAIL["Email provider"]
    USER -->|"Web/API, upload, download"| APP
    ADMIN -->|"Manage membership"| APP
    SEC -->|"Audit and incident response"| APP
    USER <-->|"OIDC login"| IDP
    APP <-->|"Identity verification / JWKS"| IDP
    APP -->|"Minimal notification metadata"| MAIL
~~~

### 5.1. Labeling Context Flows

| Flow | Data | AuthN/AuthZ | Threats |
| --- | --- | --- | --- |
| User → TeamDocs | Token, object IDs, file, search query | OIDC/session; action/object PEP | BOLA, unsafe upload, context spoofing |
| User ↔ IdP | Authorization code, session | Authorization Code + PKCE for appropriate public clients | Redirect/CSRF/token leak, wrong issuer |
| TeamDocs ↔ IdP | Public keys, metadata, identity claims | Configured issuer/audience trust; key rotation handling | Accepting token from wrong issuer or wrong audience |
| Tenant admin → TeamDocs | Role/member changes | Tenant-scoped admin permissions, risk-appropriate MFA | Self-escalation, privilege escalation |
| Ops → Audit | Query events and impact | RBAC, ticket, audit trail | Content leakage via logs or evidence deletion |
| TeamDocs → Email | Recipient email, minimal processing status | Dedicated API key/identity, controlled egress | File/URL leakage via email and third parties |

**Do not assume the email provider is trusted with all data.** Notifications should contain minimal data. If sending a file download link, the link must lead to an authenticated flow or a capability with clear scope, TTL, and leakage handling.

### 5.2. When Is a Context Diagram Incomplete?

If a reviewer cannot see the IdP, email provider, operators, public browsers, or partners that can affect the system, the diagram does not yet capture all **entry points** and **trust dependencies**. Add external parties before moving into implementation details.

## 6. Step Three: Draw the Target Architecture by Trust Zone

The target diagram must show **the single entry point for untrusted clients, workload identities, authorization enforcement points, data zones, queues, and operational services**. Connecting lines represent **conceptually permitted flows**, not an automatic guarantee that firewall rules are configured.

~~~mermaid
flowchart TB
    subgraph PUBLIC["Untrusted Zone: Internet / Browser"]
      U["Tenant users / Admin browser"]
    end
    subgraph EDGE["TB-01: Public edge"]
      CDN["Static Web UI - no sensitive cache"]
      WAF["CDN/WAF + rate limits"]
      GW["API Gateway / BFF - authn and coarse checks"]
    end
    subgraph APP["TB-02: Private application workloads"]
      DOC["Document API - PEP object/action"]
      UP["Upload API - presign staging only"]
      EXP["Export API - PEP job creation"]
      MEM["Membership/Policy service - PDP/PIP"]
      SCAN["Scan worker - scan-scoped identity"]
      EXW["Export worker - reauthorize at execute"]
      NOTIF["Notification adapter"]
    end
    subgraph ASYNC["TB-04: Private messaging"]
      SQ[["Scan queue + DLQ"]]
      EQ[["Export queue + DLQ"]]
    end
    subgraph DATA["TB-03/TB-05: Private data zone"]
      DB[("Metadata DB - tenant constraints/RLS")]
      SEARCH[("Tenant-scoped search index")]
      STAGE[("Staging bucket - quarantined files")]
      FILES[("Private published bucket")]
      EXPORTS[("Private export bucket")]
      KMS["Key service / KMS"]
    end
    subgraph OPS["TB-07/TB-08: Restricted control and audit"]
      IDP["Trusted IdP"]
      SEC["Secret manager / workload identity"]
      CI["CI/CD - signed releases"]
      AUDIT[("Append-controlled audit + telemetry")]
    end
    EXT["Email provider"]

    U --> WAF
    U --> CDN
    WAF --> GW
    GW --> DOC
    GW --> UP
    GW --> EXP
    U <-->|"OIDC redirects"| IDP
    DOC <-->|"Authorize"| MEM
    UP <-->|"Authorize"| MEM
    EXP <-->|"Authorize"| MEM
    DOC --> DB
    DOC --> SEARCH
    UP -->|"Issue scoped upload capability"| STAGE
    UP --> SQ
    SQ --> SCAN
    SCAN --> STAGE
    SCAN -->|"Publish only clean objects"| FILES
    SCAN --> DB
    EXP --> EQ
    EQ --> EXW
    EXW <-->|"Authorize at execution"| MEM
    EXW --> DB
    EXW --> FILES
    EXW --> EXPORTS
    SCAN --> KMS
    EXW --> KMS
    DOC --> AUDIT
    EXP --> AUDIT
    SCAN --> AUDIT
    EXW --> AUDIT
    MEM --> AUDIT
    SEC -.-> DOC
    SEC -.-> EXW
    CI -.-> DOC
    CI -.-> EXW
    NOTIF --> EXT
~~~

**Design note:** the diagram shows the API issuing upload permission, while the browser may upload directly to the staging bucket via a restricted capability; an edge `UP → STAGE` should not be interpreted as requiring the backend to proxy every byte. If you draw `Browser → Staging` directly, explicitly annotate capability, object scope, TTL, limits, and quarantine state.

### 6.1. Explaining Why Key Controls Are Placed Where They Are

| Component | Primary control | What happens if bypassed? |
| --- | --- | --- |
| Gateway/BFF | Request authentication, context normalization, coarse policy, rate limiting | Clients can spoof identities or abuse APIs |
| Document API PEP | Check document ID, tenant, action, state, and fields | BOLA/IDOR, metadata/file leakage |
| Membership/PDP | Versioned policy and authoritative attributes | Role drift, authorizing from stale claims |
| Metadata DB | Scoped queries, narrow DB role, RLS where applicable | One buggy query can read across all tenants |
| Upload API | Issues upload capabilities only for specific staging objects | Client overwrites published files or another tenant's files |
| Scan worker | Scans files in sandbox, publishes only upon passing | Dangerous files appear on the primary download path |
| Export worker | Reauthorizes job/objects at execution, resource limits | Stale permissions and forged messages trigger unauthorized exports |
| Private buckets | Resource policies, TTL capabilities, KMS, retention | Direct download paths bypass the API |
| Audit | Evidence of policy/PEP/action, read access control, retention | Unable to investigate erroneous allows or privilege abuse |
| CI/CD | Artifact integrity, deployment roles, policy gates | Untrusted builds or configs reach production |

### 6.2. Paths That **Should Not** Exist in the Target Diagram

- Browser → metadata database or queue broker.
- Worker → unrestricted raw DB admin interface when the task only needs a narrow read API.
- Scan worker → export bucket or IAM management permissions.
- Document API → secret store for all services.
- Frontend cache/CDN → private files lacking appropriate cache policy.
- Email provider → database or overly broad signed URLs.
- CI test workload → production secrets and unapproved deploy permissions.

**Omitting a path from a diagram does not mean the path is blocked.** A security review must verify ingress, egress, IAM, DB roles, and data-plane tests.

## 7. Step Four: Build a Data-Flow Diagram (DFD) with Boundaries

A DFD must clarify **external entities, processes, data stores, data flows, and trust boundaries**. The container diagram above locates components; the DFD focuses on data movement and where data changes trust levels.

### 7.1. Business-Level DFD

~~~mermaid
flowchart LR
    EU["E1: User/browser"]
    P1["P1: Validate principal and authorize"]
    P2["P2: Load scoped metadata"]
    P3["P3: Issue file capability"]
    P4["P4: Async scan/export"]
    D1[("D1: Tenant metadata")]
    D2[("D2: Quarantine file")]
    D3[("D3: Published files")]
    D4[("D4: Export artifacts")]
    D5[("D5: Audit decisions")]
    EU -->|"F1: access token and objectRef"| P1
    P1 -->|"F2: scoped request"| P2
    P2 <-->|"F3: tenant-scoped records"| D1
    P1 -->|"F4: authorized file request"| P3
    P3 -->|"F5: restricted upload"| D2
    D2 -->|"F6: untrusted bytes"| P4
    P4 -->|"F7: approved file"| D3
    P4 -->|"F8: approved export"| D4
    P1 -->|"F9: decision audit"| D5
    P4 -->|"F10: job decision audit"| D5
~~~

**Addition on actual diagrams:** use dashed zones or labels TB-01…TB-08 around boundaries; Mermaid illustrates the main flows and does not replace the full boundary table below.

### 7.2. Annotations for Each Data Flow

| Flow | Source → destination | Data type | Checks and limits |
| --- | --- | --- | --- |
| F1 | Browser → PEP | Token, object ID, action | Verify session; do not trust client-asserted object scope |
| F2 | PEP → data API | Authenticated principal/context | Workload identity, action/object authorization |
| F3 | API ↔ DB | Metadata/tenant records | Parameterization, permission scope, DB role |
| F4 | API → file service | ObjectRef and capability request | Parent–child relationship, classification, tenant scope |
| F5 | Browser/API → staging | Untrusted file bytes | Narrow presign, file type, size limits, quarantine |
| F6 | Staging → scan | Untrusted bytes | Worker sandbox, CPU/memory/time limits |
| F7 | Scan → published storage | Verified processed file | Atomic publish/approved state, private ACL |
| F8 | Export → private bucket | Multi-object data set | Full-set authorization, TTL/retention, KMS |
| F9/F10 | PEP/worker → audit | Decision ID, action, outcome | Redaction, RBAC, integrity/retention |

### 7.3. Questions to Document Beside Every Trust Boundary

1. Who can **create or modify** data before it enters the boundary?
2. Which fields does the destination **trust**, and why?
3. Where do identity authentication and action/object authorization occur?
4. If the data source or policy fails, is the action executed?
5. Where is data stored, who can read copies, and what is the retention period?
6. Is there an alternate path via export/search/cache/backup/ops to achieve the same effect?
7. Who owns the policy, configuration, and test evidence for this boundary?

**A good DFD is a map for asking questions**, not a decorative illustration tacked onto the end of a document.

## 8. Step Five: Threat Model by Assets and Attack Paths

**STRIDE** can serve as a prompting framework, but do not turn each letter into a superficial checkbox. Every threat must connect to **flows, assets, exploitation preconditions, controls, and tests**.

| Category | TeamDocs scenario | Boundary | Designed defense |
| --- | --- | --- | --- |
| **S — Spoofing** | Client sends `X-Tenant-Id` or wrong-audience token to impersonate a tenant | TB-01/TB-02 | Principal verified from IdP, strip untrusted headers, authenticate workloads |
| **T — Tampering** | Modify `ownerId`/role in JSON; alter queue message or policy artifact | TB-02/TB-04/TB-07 | DTO allowlist, authorization, message authenticity, signed artifacts |
| **R — Repudiation** | Admin denies granting permissions or exporting data | TB-07/TB-08 | Decision ID, change approval, audit integrity/retention |
| **I — Information disclosure** | User A swaps in tenant B's document ID, downloads file via out-of-scope URL | TB-03/TB-05 | Object PEP, tenant-scoped DB, private bucket, restricted capability |
| **D — Denial of service** | Upload oversized file/bomb, export millions of objects, overload scanner | TB-01/TB-04 | Quotas, size/complexity limits, backpressure, worker budgets |
| **E — Elevation of privilege** | Viewer calls export; scanner worker uses admin role | TB-02/TB-05 | Action-specific authz, least privilege, separate workload identity |

### 8.1. Select Three Attack Paths to Diagram Separately

**AP-01 — Cross-tenant BOLA:** user with valid token → changes document ID → Document API → shared DB → file content. Controls must exist at the API and data layers; unguessable IDs cannot be relied upon.

**AP-02 — Dangerous file upload:** caller with valid upload permission → places unchecked file into staging → worker error causes file to be published → another user downloads it. Controls reside in the `pending_scan → clean/blocked` state machine, bucket permissions, and link-issuance path.

**AP-03 — Export after permission revocation:** user creates job while permitted → admin revokes export → queue retains message → worker uses stale permissions → file is written to bucket. Requires a revocation policy, execution-time re-check, and narrow worker permissions.

### 8.2. Minimal Threat Register

| ID | Asset, condition | Control | Required evidence | Residual risk |
| --- | --- | --- | --- | --- |
| TH-01 | Document B read by user A via ID | Object PEP, tenant query/RLS, storage IAM | Negative integration test, storage access test | Misconfigured DB role or cache |
| TH-02 | Untrusted file published | Quarantine, sandboxed scan worker, state gate | Scan fail/timeout and publish state tests | Threats undetected by scanner |
| TH-03 | Export under revoked role | Reauthorize at execution, freshness contract | Enqueue–revoke–execute test | Job delay when authority source is unavailable |
| TH-04 | Secrets leaked via SDK/logs | Secret manager, egress, redaction | Secret canary test, CI/runtime permissions | Risk from new dependencies |
| TH-05 | Stale policy running in one region | Bundle digest/epoch, anti-rollback, route quarantine | Stale-region fault injection | Availability cost during partition |
| TH-06 | Support admin crosses tenant boundary | Ticket-scoped privilege and audit | Expired/wrong-scope ticket test | Abuse of granted privileged access |

Prioritization must be based on **impact, reachability to the asset, exposure, compensating controls, and uncertainty**, not arbitrary numerical scores. If a mandatory invariant is unmet, you must **block the release or limit scope** rather than legitimizing it with a "risk accepted" label.

## 9. Step Six: Designing User Authentication and Sessions

**Authentication** verifies identity; **authorization** verifies permission to perform an action on a resource. Diagrams must clearly show the identity issuer, token verification point, and object check point.

### 9.1. Browser Login Flow with IdP

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant APP as BFF / Web App
    participant IDP as OIDC IdP
    participant API as Document API
    U->>B: Open TeamDocs
    B->>APP: Request login session
    APP->>IDP: Authorization request with state/nonce and PKCE where appropriate
    IDP-->>B: Login/MFA page per policy
    B->>IDP: Prove identity
    IDP-->>APP: Authorization code via valid redirect
    APP->>IDP: Exchange code at token endpoint, verify flow
    IDP-->>APP: Signed tokens/claims
    APP->>APP: Verify issuer, audience, expiry, nonce, session
    APP-->>B: Secure session cookie, HttpOnly/SameSite per context
    B->>APP: Call API via session
    APP->>API: Trusted principal / authenticated workload
    API->>API: Authorization by action and object
    API-->>APP: Data-scoped response
    APP-->>B: Application response
~~~

**The diagram illustrates a BFF option** that keeps sensitive tokens server-side. For an SPA performing Authorization Code + PKCE directly, the flow/token storage diagram must be adapted to the real architecture. A BFF does not automatically prevent CSRF or all session attacks; cookies, SameSite, CSRF tokens, redirect URI allowlists, TLS, and session lifetimes must be properly reviewed.

### 9.2. Non-Negotiable Conditions When Designing AuthN

- Trust only configured issuers and audiences; verify signatures and allowed algorithms.
- Handle signing key rotation, reasonable clock skew, and session expiry.
- Do not trust client-supplied `X-User-Id`, `X-Tenant-Id`, or `X-Is-Admin` as sources of authority.
- Do not treat roles inside an access token as valid forever after a role is revoked.
- Do not grant admin privileges to a principal solely because their email contains a specific domain.
- MFA should be bound to sensitive actions/permissions per policy, rather than just writing "MFA" on a diagram.
- When the IdP or session source fails, protected business paths must not default to creating a privileged principal.

### 9.3. Trust Boundary Between Gateway and API

The gateway validating a token does not mean internal services can trust arbitrary headers from any internal caller. The API should verify the **workload identity** of the caller, the trusted context propagation source, and re-verify **action/object** permissions.

If the gateway passes a signed internal token, document: issuer, audience, TTL, minimal claims, destination verification, and token-issuance permissions. If only plain headers are forwarded, you must protect the transport, strip spoofed headers, prevent ingress bypass, and write tests verifying those assumptions.

## 10. Step Seven: Designing Object-Level Authorization and Least Privilege

A user may be an `editor` in tenant A and a `viewer` in tenant B. You cannot simply check `role === "editor"` while ignoring tenant and object. Model **subject–action–resource–context** before writing middleware.

### 10.1. Sample Permission Matrix

| Subject | Action | Resource and conditions | Expected decision |
| --- | --- | --- | --- |
| Viewer A | `document.read` | Document A internal-public to tenant A | ALLOW if membership is valid |
| Viewer A | `document.read` | Document B belonging to tenant B | DENY |
| Viewer A | `document.update` | Document A | DENY without update permission |
| Editor A | `document.update` | Document A in editable state | ALLOW if policy is satisfied |
| Editor A | `document.update` | Body changing `tenant_id` | Privileged fields must not be modifiable |
| Exporter A | `document.export` | All objects in scope A | ALLOW if entitlement is still valid |
| Exporter A | `document.export` | Mixed batch of A and B | Do not export B; all-or-nothing contract if chosen |
| Tenant admin A | `member.invite` | User belonging to tenant A | ALLOW per policy/admin assurance |
| Tenant admin A | `member.grant_admin` | Tenant B | DENY |
| Scanner worker | `staging.read` | An authenticated scan job | ALLOW |
| Scanner worker | `exportbucket.read` | Any other export | DENY |
| Export worker | `document.read_for_export` | Document per authorized job | ALLOW if both workload and user delegation pass checks |

### 10.2. Policy Decision Flow

~~~mermaid
flowchart TB
    R["Authenticated request with action + objectRef"]
    P["Trusted principal and membership"]
    OBJ["Load resource attributes from scoped store"]
    PDP{"PDP: policy decision"}
    DENY["DENY / safe error, no side effect"]
    ALLOW["ALLOW with scope/evidence"]
    ACT["Perform protected operation"]
    R --> P
    P --> OBJ
    OBJ --> PDP
    PDP -->|"deny / missing / timeout / stale"| DENY
    PDP -->|"explicit allow"| ALLOW
    ALLOW --> ACT
~~~

**The PDP makes the decision; the PEP enforces it.** A PDP returning deny does not protect an object if the handler continues calling the database. Likewise, an API PEP is insufficient if a worker can access the bucket directly without guardrails.

### 10.3. Example Policy Expression

~~~text
allow document.read when:
    principal.authenticated
    AND membership(principal, document.tenant_id).active
    AND membership.has("document:read")
    AND document.status == "published"
    AND document.classification <= principal.maxAllowedClass
    AND policy_and_attributes_valid

deny otherwise
~~~

In this example, `membership` and `classification` must come from authoritative sources. The `<=` relation is a comparison within **a defined ordered classification hierarchy**, not arbitrary string comparison.

### 10.4. API PEP Pseudocode

~~~typescript
type Action = "document.read" | "document.update" | "document.export";

type Principal = {
  subjectRef: string;
  authenticated: true;
};

type DocumentRecord = {
  id: string;
  tenantId: string;
  ownerRef: string;
  classification: "internal" | "restricted";
  state: "pending_scan" | "published" | "blocked";
  version: number;
};

async function getDocument(req: Request): Promise<DocumentDto> {
  const principal: Principal = await trustedSession.requirePrincipal(req);
  const objectId = parseDocumentId(req.params.id);
  const tenant = await membershipService.requireAuthorizedTenant(
    principal,
    req
  );

  const doc = await documentRepo.findWithinTenant({
    id: objectId,
    tenantId: tenant.id
  });
  if (!doc) throw notFound();

  const decision = await authorization.authorize({
    principal,
    action: "document.read" as Action,
    resource: doc,
    policyDigest: await trustedPolicy.activeDigest()
  });
  if (decision.effect !== "allow") throw forbidden();

  return documentDtoWithAllowedFields(doc, principal);
}
~~~

This is **pseudocode**, assuming the helper functions and trust contracts exist; it is not standalone production TypeScript. Timeouts/PDP errors must fail safely, and resource states, concurrency, logging, response DTOs, and membership scopes must be handled.

### 10.5. Using the Database as a Second Layer of Defense

~~~sql
-- Illustrative tenant-scoped query; trusted_tenant must be server-verified.
SELECT id, tenant_id, owner_ref, classification, state
FROM documents
WHERE id = :document_id
  AND tenant_id = :trusted_tenant;
~~~

For mutations, you can bind tenant/status/version directly in the `UPDATE` to reduce TOCTOU:

~~~sql
UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :trusted_tenant
  AND state = 'published'
  AND version = :expected_version
RETURNING id, version;
~~~

Tenant-scoped queries do not replace action permission checks; RLS (if used) does not replace field-level policies or export permissions unless explicitly configured. Database roles, session context, connection pooling, and bypass privileges must be tested.

### 10.6. Preliminary Workload Grants

| Workload | Needed permissions | Permissions to exclude |
| --- | --- | --- |
| Document API | Read/update metadata within interface and scope | Write to export bucket, IAM administration |
| Upload API | Issue restricted staging upload capabilities | Read published file contents across all tenants |
| Scanner | Read staging, publish passed objects, write scan status | Manage membership/roles or read export artifacts |
| Export API | Create authorized jobs | Consume queue, write final output files |
| Export worker | Consume export queue, read via narrow interface, write export prefix | Modify roles, read all tenants as DB admin |
| Notification adapter | Send minimal notifications via provider | Read raw files/all documents |
| CI builder | Build/test/attest artifacts | Read production runtime secrets |
| Runtime deployer | Deploy approved artifacts within scope | Unilaterally change authorization policies without review |

With real cloud IAM, these cells must be translated into concrete resources/actions/conditions and tested for **effective permissions**, rather than relying solely on the diagram.

## 11. Step Eight: Sequence Diagram for Read and File Download Flow

The read path has two parts: **metadata authorization decision and granting byte-read capability**. If file storage is accessed directly, the capability must reflect the checked permission scope.

~~~mermaid
sequenceDiagram
    actor U as Viewer A
    participant API as Document API / PEP
    participant DB as Tenant-scoped metadata DB
    participant PDP as Policy evaluator
    participant STO as Private object storage
    U->>API: GET /documents/doc-A17/download
    API->>API: Verify principal and tenant membership
    API->>DB: Load doc-A17 within verified tenant
    DB-->>API: Tenant, classification, state, storageRef
    API->>PDP: Authorize download on exact document
    alt Missing/deny/stale/error
       PDP-->>API: DENY / unavailable
       API-->>U: Safe 403/404/503, no file URL
    else Explicit allow
       PDP-->>API: ALLOW + decision ID
       API->>STO: Create narrow capability for permitted object/method
       STO-->>API: Short-lived capability
       API-->>U: Controlled download instruction
       U->>STO: Read object within capability scope
       STO-->>U: Authorized bytes only
    end
~~~

### 11.1. Controls at Each Step

- The API does not accept an arbitrary `storageKey` from the client without binding it to an authorized document.
- Document metadata must be in the `published` state; files in `pending_scan` or `blocked` have no download path.
- `tenantId` and state must come from the DB/trusted source, not be inferred from a user-chosen object key.
- Pre-signed URLs restrict object, operation, lifetime, and required conditions.
- Handle URL persistence after permission revocation: a short TTL **does not equate to immediate revocation**.
- If a CDN sits in front of storage, do not cache private content under a key that ignores principal/tenant policy.
- Responses must not contain raw secrets or out-of-scope metadata.

### 11.2. ID-Based BOLA and Bypass Paths

A negative test where Viewer A calls `/documents/doc-B99/download` must demonstrate that **no URL is issued**, no object B is downloaded, and no confidential information about B is returned in errors. Then test:

- Metadata read endpoints.
- List/search/count endpoints.
- Nested resolvers or internal APIs.
- Direct bucket URLs / old signed URLs.
- Admin/support paths and export jobs.

**Blocking only the download endpoint does not prove document B is protected** if a secondary path can read the same bytes.

## 12. Step Nine: Sequence Diagram for File Upload and Inspection

Uploaded files are **untrusted data** even when the user has upload permission. Authorization answers "who may upload a file," not whether the file is safe for another parser to process or another user to download.

### 12.1. Upload–Quarantine–Scan–Publish Flow

~~~mermaid
sequenceDiagram
    actor U as Editor A
    participant API as Upload API / PEP
    participant DB as Metadata DB
    participant ST as Staging bucket
    participant Q as Scan queue
    participant SC as Isolated scanner
    participant PUB as Private published bucket
    U->>API: Create upload session: filename, size, type
    API->>API: Verify principal, tenant, quota, upload permission
    API->>DB: Create document in pending_scan state
    DB-->>API: documentRef + stagingRef
    API-->>U: Scoped short-lived upload capability
    U->>ST: Upload untrusted bytes to fixed stagingRef
    ST-->>API: Object event / completion verified
    API->>Q: Authenticated scan job with documentRef
    Q->>SC: Deliver verified job
    SC->>ST: Read bounded bytes in restricted sandbox
    SC->>SC: Validate type, size, scan and safe processing
    alt Invalid / malicious / scan error
       SC->>DB: Mark blocked / pending_review
       U->>API: Check upload status
       API-->>U: No publish, safe pending/blocked status
    else Passed checks
       SC->>PUB: Copy/publish to private approved object
       SC->>DB: Atomically mark published with objectRef
    end
~~~

In a real system, object events from storage must be **verified for origin and upload-session relationship**; never trust forged events. If copying the object succeeds but updating the DB fails, state handling must ensure the file cannot be downloaded before publication completes; an idempotent reconciliation process may be required.

### 12.2. File State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> PendingScan: allowed upload completed
    PendingScan --> Published: scan valid + approved publish
    PendingScan --> Blocked: unsafe or invalid
    PendingScan --> PendingReview: scanner unavailable / uncertain
    PendingReview --> Published: approved scan succeeds
    PendingReview --> Blocked: rejected
    Published --> Retired: owner delete / retention action
    Blocked --> Retired: cleanup under policy
~~~

Only the `Published` state permits issuing download capabilities to authorized readers. Other states must have no public URL, regardless of whether bytes exist in staging or replicas.

### 12.3. Upload-Specific Threats

| Scenario | Control |
| --- | --- |
| Oversized file or abnormal compression ratio | Size limits, scan budgets, decomposition limits, backpressure |
| Spoofed MIME extension | Inspect content/magic bytes in sandbox; not just file extension |
| Vulnerable parser | Patch, isolate, restrict network/secrets, resource limits |
| File containing macros/scripts or active content | Format policy, safe processing/preview, appropriate Content-Disposition |
| Object key collision or client-modified key | Server-issued StagingRef, upload capability scoped to that exact object |
| Scanner timeout | Keep in `pending_review`, do not auto-publish |
| Compromised scan worker | Least privilege, no DB/admin secrets, restricted egress |
| Duplicate/out-of-order events | Idempotency, conditional state transitions, and audit |

A "clean" scan verdict does not guarantee a file is completely benign. Quarantine, sandboxed previewing, narrow storage permissions, and restricted file-serving behavior provide **defense in depth**.

## 13. Step Ten: Sequence Diagram for Export, Queue, and Permission Revocation

Report generation is an easy place to miss authorization because **the API creating the job and the worker executing it run at different times**. If permissions are revoked between enqueue and execution, `authorized: true` inside a message is insufficient to decide.

### 13.1. Design Flow

~~~mermaid
sequenceDiagram
    actor U as Exporter A
    participant API as Export API / PEP
    participant PDP as Policy/Entitlement service
    participant Q as Export Queue
    participant W as Export worker
    participant DOC as Document Read API
    participant STO as Export bucket
    U->>API: POST /exports with requested objectRefs
    API->>PDP: Authorize job creation and object set
    alt Scope invalid
       PDP-->>API: DENY
       API-->>U: No job created
    else Explicit allow at enqueue
       PDP-->>API: ALLOW
       API->>Q: Authenticated scoped job references
       API-->>U: 202 Accepted + jobRef
       Note over Q,W: Rights may change while job waits
       Q->>W: Deliver message
       W->>W: Verify producer, schema, tenant and job state
       W->>PDP: Reauthorize at execution with required freshness
       alt Revoked/timeout/stale/deny
          PDP-->>W: DENY / unavailable
          W->>W: Cancel or defer; no export side effect
       else Explicit allow
          PDP-->>W: ALLOW + decision ID
          W->>DOC: Fetch only authorized objects via scoped interface
          DOC-->>W: Allowed bytes/data
          W->>STO: Write private artifact with restricted identity
          W->>W: Persist result and decision evidence
       end
    end
~~~

### 13.2. Assumptions That Must Be Explicitly Documented

| Assumption | Why it matters | Verification method |
| --- | --- | --- |
| Queue accepts only authorized producers | Prevents forged message creation | Broker ACL and producer/consumer authentication |
| Job holds references, not permanent authority | Permissions can be revoked | Inspect schema/handler and run negative tests |
| Entitlement source is sufficiently fresh at execution | Prevents acting on stale roles | Enqueue–revoke–execute tests, fault injection |
| Worker does not read DB across all tenants via broad credentials | Limits blast radius | IAM/DB role tests, object-level authorization |
| Export files are not implicitly public | Prevents out-of-scope downloads | Bucket policy/URL/ACL tests |
| Large jobs have safe checkpoints | Revocation mid-run | Job cancellation test, temp artifact cleanup, no publish |

### 13.3. Batches Must Protect Every Individual Object

Suppose a user requests exporting `[doc-A1, doc-A2, doc-B3]`, where `doc-B3` belongs to tenant B. Two contracts may be appropriate:

- **All-or-nothing:** deny the entire batch when any ID is unauthorized; straightforward to explain and audit, without leaking out-of-scope metadata in the response.
- **Partial authorization:** export only authorized objects; requires careful handling of error reporting, counts, and excluded-object lists so cross-tenant resources are not disclosed.

For this lab, choose **all-or-nothing** to simplify the invariant: no file is created if the ID set is invalid or lacks permission evidence for any object.

Pseudocode:

~~~typescript
async function executeExport(job: VerifiedExportJob): Promise<void> {
  const principal = await trustedIdentity.resolve(job.requestedByRef);
  const docs = await scopedDocumentService.loadRequestedSet({
    tenantRef: job.tenantRef,
    ids: job.documentRefs
  });

  if (docs.length !== new Set(job.documentRefs).size) {
    throw new SecurityDeny("UNAUTHORIZED_OR_MISSING_OBJECT");
  }

  const result = await authz.authorizeBatch({
    principal,
    action: "document.export",
    resources: docs,
    requireCurrentEntitlement: true
  });
  if (result.effect !== "allow") {
    throw new SecurityDeny("EXPORT_NOT_AUTHORIZED");
  }

  await exporter.publishPrivateArtifact({
    jobId: job.id,
    tenantRef: job.tenantRef,
    documents: docs,
    authorizationEvidence: result.decisionId
  });
}
~~~

This is abbreviated pseudocode. In practice, you must protect the producer, prevent replay, bound the ID set, check object states, handle permission changes during writing, and enforce idempotency. **Do not assume an allow at start time guarantees valid permission throughout a long-running job**, if the revocation contract has stricter requirements.

### 13.4. Handling Retries, DLQs, and Long Jobs

- Retried messages must be re-authorized under current policy, not merely carry forward an old decision ID.
- DLQ replays must not resurrect expired capabilities or cancelled jobs.
- Workers need idempotency keys / transactional state to avoid writing duplicate files or issuing multiple links.
- For long jobs, consider re-checking at checkpoints, before publishing, and when issuing download capabilities.
- If permissions cannot be verified, defer/cancel without creating an accessible artifact.
- Temporary export data must remain private, with explicit cleanup and retention.

### 13.5. Queue Trust Boundary Diagram

~~~text
  API workload          Broker                 Export worker
  producer identity     ACL + durable state    consumer identity
       |                      |                      |
       +---- signed/          |                      |
             authenticated --+---- validated ------>|
             job reference                        |
                                                 v
                                      Reauthorize user/object
                                                 |
                                      Enforce at data/storage
~~~

**The broker protects workload identity**, but it does not know all tenant/object permissions of the originating user. The worker still needs to enforce business policies.

## 14. Step Eleven: Data Protection, Encryption, and File Lifecycle

Every storage zone must be mapped to data, key types, access permissions, retention, and deletion/recovery paths. An "encrypted" label alone is insufficient to conclude who may read data or whether a file can be served to the wrong tenant.

### 14.1. Data and Key Management Matrix

| Store | Data | Read/write permissions | Required protections |
| --- | --- | --- | --- |
| Metadata DB | Tenant ID, document metadata, state, owner | Scoped API; separate migration role | TLS, encryption at rest, authz, DB grants/RLS, backups |
| Staging bucket | Unscanned files | Restricted uploader capability, scanner | Private, quarantine, size/time limits, cleanup |
| Published bucket | Approved files | Download capability or narrow service | Private, object scope, KMS, policy-defined versioning/retention |
| Export bucket | Sensitive ZIP/CSV | Export worker and authorized downloader | Separate export permission, TTL/retention, audit |
| Search index | Title, metadata, content index if permitted | Tenant-scoped search service | Mandatory tenant filter, index and delete permissions |
| Queue/DLQ | Job refs, minimal context | Identified producer/consumer | ACL, encryption, TTL, replay limits, no raw secrets |
| Audit store | Decision/change references | Authorized investigation operators | Integrity, retention, deletion and access controls |
| Backup | DB/file copies | Separate approved restore identity | Encryption, access control, key backup, restore tests |

### 14.2. Where Keys and Secrets Must Not Reside

- Do not hard-code KMS key material, API keys, or DB passwords in source code or container images.
- Do not place secrets in environment/config without assessing read access by processes, logs, crash dumps, and debug tooling.
- Do not expose URL-signing tokens to the frontend.
- Do not share a single key/credential across upload, export, audit, and CI where separation is possible.
- Do not grant unrestricted `kms:Decrypt` to every service just because a bucket uses encryption.

Using a secret manager, workload identity, and procedural rotation are common controls. However, **a secret manager does not automatically guarantee least privilege** if every workload can read every other workload's secrets.

### 14.3. Retention and Data Deletion

A file deleted from the metadata DB may still remain in buckets, search indices, caches, exports, and backups. The design must define:

1. Where deletion events originate and who is authorized to trigger them.
2. Which copies must be deleted or expired according to policy.
3. Error handling, retry, and reconciliation mechanisms so wrong objects are not deleted.
4. When restoring backups, how deleted documents or revoked permissions are prevented from returning to unauthorized access.
5. Which audit records are retained per requirements while minimizing PII.

**There is no single universal retention period suitable for every organization.** Learners should document assumptions about retention, sensitive data, and compliance requirements as unverified design parameters.

### 14.4. Data Minimization in Notifications

For example, a "Document processing complete" email usually does not need to include confidential file names verbatim, file contents, tenant member lists, or overly broad download URLs. The notification adapter should receive only the minimal event fields: `jobRef`, template, user contact reference, and event type; target destinations should have explicit scope and purpose.

## 15. Step Twelve: Networking, Workload Identity, and Blast-Radius Reduction

A secure diagram must show **how workloads are isolated at runtime**. Multiple services running in the same VPC or cluster still have different trust levels; "internal" is not a security policy.

### 15.1. Allowed Connectivity Matrix

| Source | Destination | Purpose | Should be blocked |
| --- | --- | --- | --- |
| Internet | Gateway/HTTPS | Public API | Direct DB/broker/worker |
| Gateway | Document/Upload/Export API | Forward authenticated requests | Storage admin, KMS admin |
| Document API | Metadata DB/Search/PDP | Read scoped data | Export bucket write, CI secrets |
| Upload API | Staging bucket/scan queue | Issue upload capability and request scan | Direct write to published bucket |
| Scan worker | Staging + publish interface + result DB | Inspect files and update state | Export DB admin, IdP admin |
| Export worker | Export queue + scoped read API + export bucket | Export authorized data | Membership admin, raw staging outside job |
| Notification adapter | Email provider | Send minimal payload | Direct access to DB/other secret stores |
| CI builder | Artifact registry | Push built/tested artifacts | Production runtime DB/secrets |
| Deployer | Runtime control plane | Deploy approved artifacts and policies | Self-granting production data access |

**Test negative connections**, not only allowed ports. A compromised service should not be able to call every internal endpoint simply because traffic stays inside the VPC.

### 15.2. mTLS and Service-to-Service Authorization

mTLS authenticates connection endpoints and protects the channel; it **does not by itself determine which documents a user may read**. Distinguish between:

- **Workload authentication:** is Document API genuinely talking to an Export worker issued an appropriate identity?
- **Service authorization:** is the Export worker allowed to call `readForExport`?
- **User/object authorization:** is this request authorized to export document A17 under the user's and tenant's scope?

It is insufficient if workload A is allowed to call API B and then uses API B to read every tenant.

### 15.3. Preventing Unnecessary Egress Paths

An untrusted file parser or external SDK might attempt to call internal URLs, metadata endpoints, or the internet. If a system does not need egress, **deny by default**; if needed, restrict allowed hosts/services/actions, validate DNS/redirects in URL-input flows, and audit anomalous connections. The upload scanner should run in a sandbox with restricted file permissions, CPU/RAM/time budgets, and network egress.

### 15.4. Privilege Escalation Points to Review

- Containers running as root or holding unnecessary runtime capabilities.
- Sidecars reading secrets belonging to other workloads.
- Service accounts with permission to modify IAM or attach new roles.
- Internal debug/health APIs inadvertently exposing administrative commands.
- Kube/job controllers permitted to spawn pods under high-privilege identities.
- Overly broad token audiences, reusing a single credential across environments.
- Operators able to bypass audit when accessing data stores.

Defense in depth does not require deploying every tool in every environment, but it must **clearly explain the remaining blast radius** if a component is compromised.

## 16. Step Thirteen: API Attack Surface and Input Handling

Even with proper object-level authorization, a system can still be abused via malformed input, overload, or unnecessary endpoints.

### 16.1. Safe API Contract Design

| Item | Practical rule |
| --- | --- |
| ID/tenant | Parse format; do not treat client-asserted tenant as authority |
| Input DTO | Allowlist editable fields; never mass-assign owner/tenant/role |
| Query | Parameterization; bound filters/sorts/limits, disallow arbitrary SQL |
| Pagination | Bind cursor to tenant/scope; do not leak out-of-scope counts |
| File | Content size/type limits, quarantine, scan, safe download headers |
| Batch | Limit object count; all-or-nothing or partial with explicit contract |
| Rate limiting | Scope by identity/tenant/IP appropriately; do not trust spoofable headers |
| Error | Do not leak stack traces, DB keys, or out-of-scope resource names |
| Response | Field-authorized DTOs; never serialize raw DB entities |
| Deprecated routes | Assign owner, sunset deadline, verify no remaining bypass |

### 16.2. Mass Assignment Vulnerability Example

~~~typescript
// Unsafe: caller can submit tenantId/ownerRef/role.
await documents.update({
  id: req.params.id,
  data: req.body
});

// Improved approach: parser permits only editable fields.
const input = parseDocumentTitleUpdate(req.body);
const principal = await trustedSession.requirePrincipal(req);
await documentService.updateTitleWithAuthorization({
  principal,
  documentRef: parseDocumentId(req.params.id),
  title: input.title,
  expectedVersion: input.expectedVersion
});
~~~

The `updateTitleWithAuthorization` function must check permissions on the specific document and perform an appropriate conditional mutation/transaction to prevent TOCTOU. **Putting `Authorization` in a function name does not prove the logic is actually enforced.**

### 16.3. Security by Design Does Not Replace Secure Coding

Diagrams protect trust boundaries, yet code must still be reviewed for:

- Injection into SQL, templates, shell, and search queries.
- Path traversal/file handling and parser vulnerabilities on uploaded data.
- CSRF, CORS, session cookies, and redirects in web flows.
- SSRF if URL-based document import is added later.
- Deserialization, dependency, and plugin vulnerabilities.
- Resource exhaustion and retry storms.

When a new feature appears, **map its new data paths and trust boundaries first** before granting corresponding permissions.

## 17. Step Fourteen: CI/CD, Policy Releases, and Supply-Chain Trust

A production architecture is updated continuously. If CI/CD can alter any secret, role, or policy without constraints, data-plane diagrams cannot protect the system when the pipeline is compromised.

### 17.1. Minimal Control Plane Diagram

~~~mermaid
flowchart LR
    DEV["Developer with limited source access"]
    REPO["Code / policy repository"]
    CI["Isolated CI build and tests"]
    REG[("Immutable artifact registry")]
    APP["Approval + release controller"]
    RUNTIME["Runtime workload deployment"]
    POL["Versioned policy registry"]
    SEC["Security gates and attestations"]
    AUD[("Audit trail")]
    DEV -->|"Reviewed change"| REPO
    REPO --> CI
    CI -->|"Build digest + provenance"| REG
    CI --> SEC
    REG --> APP
    SEC --> APP
    APP -->|"Approved artifact digest"| RUNTIME
    APP -->|"Approved policy release"| POL
    APP --> AUD
    POL -->|"Verified policy bundles"| RUNTIME
~~~

What must be made explicit is **who can modify policies and who can deploy**. An application HTTP request must never be able to modify the policy registry or signing keys. Build runners, deployers, application workloads, and administrators should use separate scoped identities.

### 17.2. Security Gates for Code and Artifacts

| Gate | Purpose | Verification example |
| --- | --- | --- |
| Dependency inventory/SBOM | Know components in artifact and build scope | Resolved graph, artifact review, reachability-based advisory triage |
| Source review + SAST | Detect dangerous patterns | AuthZ bypass, secrets, input-to-sink flows |
| IaC/policy lint | Prevent broad IAM, public buckets, unsafe ingress | Tests denying public routes and out-of-scope wildcard grants |
| Unit/integration authz tests | Prove predicates and enforcement | Cross-tenant, role/action/field tests |
| Artifact provenance/integrity | Run only approved builds | Verify digest/signature/attestation in trust chain |
| Deployment approval | Separate proposing from triggering releases | Approval workflow and audit |
| Runtime policy verification | Block out-of-scope or expired bundles | Invalid signature/digest or stale epoch rejected |
| Canary + telemetry | Observe real behavior under load | Semantic diff, policy denies/errors, accessed resources |

No single scanner is sufficient to prove total security. For example, an SCA alert for an old dependency is a signal to evaluate **execution reachability and dependency privileges**, not an automatic conclusion that an exploit path exists.

### 17.3. Supply-Chain Boundaries in Diagrams

Code from packages/SDKs runs during build or runtime. Diagrams should show:

- Where artifacts are built from and who can modify dependencies and lockfiles.
- Where CI has outbound network access, which secrets it can reach, and who holds artifact signing authority.
- How base images, plugins, install scripts, and external binaries are controlled.
- How runtime is prevented from fetching new executable code outside approved processes.
- How compromised or advisory-affected dependencies can be isolated, replaced, and safely rolled back.

**"Using GitHub Actions" or "using Docker" is not evidence of a secure supply chain**; what matters are permissions, provenance, and concrete verification steps.

### 17.4. Policy Rollout and Anti-Rollback

Suppose policy v2 fixes a cross-tenant bug. If a worker still running v1 can accept requests, a weak path remains. Design release metadata:

~~~yaml
policy_release:
  id: teamdocs-authz-v2
  digest: sha256:EXAMPLE_DIGEST
  schema_version: 2
  min_active_epoch: 42
  target_services:
    - document-api
    - export-worker
  security_invariants:
    - tenant_object_isolation
    - no_implicit_allow
~~~

This is illustrative data, not a specific engine format. Runtime must verify the trusted source, digest, scope, compatibility, and **active validity**. A previously validly signed policy may have been revoked and must not be reactivated during a rollback.

## 18. Step Fifteen: Designing Fail-Secure Failure Behavior

Secure architecture diagrams should depict at least one **failure branch** for critical dependencies. Drawing only the happy path implicitly assumes every service is always healthy.

### 18.1. Failure Mode Matrix

| Fault | Sensitive action | Safe behavior | Impact to manage |
| --- | --- | --- | --- |
| IdP/session verification failure | Read private document | Do not create a privileged principal | May require re-login |
| PDP timeout | `document.export` | Defer/deny; create no artifact | Queue grows; requires bounded retries |
| PIP membership missing tenant | Read document | Deny or safe error | Investigate corrupted data |
| Scan worker unavailable | Publish upload | Keep in `pending_scan/pending_review` | File not yet downloadable |
| Object storage error after scan | Publish file | Do not transition to published; reconcile | Delayed publication |
| Stale search index | Search documents | Enforce scope; consider restricting/denying sensitive data | Incomplete search results |
| Queue duplicate/replay | Export | Idempotency and reauthorization | Prevent unauthorized duplicate files |
| KMS unavailable | Read encrypted file | Do not bypass encryption or switch to public | Temporarily unable to download |
| Stale policy node | Sensitive authz action | Drain route/quarantine or deny per contract | Reduced regional availability |
| Audit sink failure | Audit-mandatory action | Buffering/restriction per approved policy | Blind spot requiring alert |
| Backup restore | Deleted/revoked data | Reconcile permissions, retention, tombstones | Complex recovery |

### 18.2. Fail Closed and Degraded Mode

**Fail closed** means **not granting permissions when required evidence is missing**, not shutting down the entire system. A public status page with an explicit policy can remain visible when the PDP fails. However, private files, exports, or role-change operations must not skip permission checks to preserve SLAs.

Example decision failure branch:

~~~mermaid
flowchart TB
    R["Request for protected action"]
    A{"Trusted principal verified?"}
    O{"Object and policy attributes valid?"}
    P{"Explicit allow by current policy?"}
    D["Deny or safe restricted response"]
    E["Execute protected action"]
    R --> A
    A -->|"No / error"| D
    A -->|"Yes"| O
    O -->|"No / timeout / stale"| D
    O -->|"Yes"| P
    P -->|"No / error"| D
    P -->|"Yes"| E
~~~

### 18.3. A Circuit Breaker Is Not a Fallback Grant

A circuit breaker can protect the system from retry storms when the PDP fails, but **must never turn `circuit open` into allow**. Options include:

- Returning a safe error and retrying with backoff and jitter if the operation is safe to retry.
- Pausing queue processing when permissions cannot be verified.
- Maintaining a policy cache **only if** the freshness/lease contract fits the action's risk.
- Shedding load to secondary systems and prioritizing control-plane recovery.
- Auditing and alerting on availability/security impacts.

If offline operation is required, explicitly document **which permissions may continue, for how long, and based on what evidence**. A cache TTL alone does not satisfy immediate revocation during a network partition.

## 19. Step Sixteen: Audit, Observability, and Incident Response

A good diagram shows **where authorization decisions are recorded**, rather than just a generic "Logging" box. Audit records must suffice to answer: who requested which action, on which resource, under which policy, which PEP blocked/allowed it, and whether side effects occurred.

### 19.1. Illustrative Audit Event

~~~json
{
  "event_type": "authorization.decision",
  "decision_id": "dec-example-001",
  "trace_id": "trace-example-044",
  "service": "document-api",
  "environment": "production",
  "enforcement_point": "document-download",
  "action": "document.download",
  "resource_type": "document",
  "policy_id": "teamdocs-document-access",
  "policy_digest": "sha256:EXAMPLE_DIGEST",
  "effect": "deny",
  "reason_code": "CROSS_TENANT_ACCESS",
  "attribute_freshness": "verified"
}
~~~

This is a **synthetic event**. Never put raw JWTs, cookies, signed URLs, file bytes, document contents, or unnecessary PII into logs. When storing subject/resource references for investigations, enforce RBAC, retention, and retrieval controls.

### 19.2. Measuring What Matters

| Metric/event | Security value | Limitations |
| --- | --- | --- |
| AuthZ allow/deny/error by action/PEP | Detects PDP errors and anomalous trends | Rising denies do not automatically mean an attack |
| Active policy digest/epoch by service/region | Detects drift/stale nodes | A new registry entry does not prove PEPs updated |
| Upload scan queue age/blocked count | Detects scan delays, files stuck in quarantine | Never auto-publish to clear backlog |
| Export jobs authorized at execution | Verifies worker-level permission check | Must still reconcile side effects |
| Storage access by workload/scope | Detects download/write paths bypassing API | Missing logs do not prove security |
| Audit availability/integrity alerts | Reduces investigation blind spots | Do not log entire payloads for convenience |
| Secret access and CI role changes | Detects sensitive privilege modifications | Requires owners and contextual response |

### 19.3. Alerting on Invariant Violations

A **confirmed cross-tenant allow** or an **unscanned file downloaded** is a critical signal even if it happens only once. Conversely, hundreds of `403`s may simply reflect controls working properly against a misconfigured client. Alert prioritization must be based on consequence, scope, confidence, and actionability, not raw error counts alone.

### 19.4. Abbreviated Incident Flow

~~~text
Detection / reporter
     |
     v
Verify evidence and scope
     |
     +--> If suspected active exposure: contain allowed paths
     |
     v
Preserve logs, decisions, object access and release versions
     |
     v
Identify trust boundary and bypass path
     |
     v
Apply targeted fix + negative regression tests
     |
     v
Restore only after security invariants pass
     |
     v
Update ADR, threat model, ownership and monitoring
~~~

Do not delete logs or related files before assessing evidence-preservation needs. Also do not assume an API `deny` blocked data access if storage still permits direct access.

## 20. Step Seventeen: Rollout, Canary, and Security-Preserving Rollback

Every architectural change has a transition state. Drawing only the final target while ignoring **two coexisting versions** often leaves weak paths exposed.

### 20.1. Suggested Deployment Sequence

1. **Baseline:** inventory entry points, IAM, and resource permissions; snapshot policy/version state per procedure.
2. **Build guardrails:** add negative tests, PEPs, and role/data-store controls before shifting traffic.
3. **Prepare:** dedicated workload identities, private buckets/queues, verified artifacts.
4. **Canary:** shift only controlled traffic; monitor authz decisions, side effects, and errors.
5. **Verify:** test synthetic attacker paths against both new routes and active legacy routes.
6. **Cutover:** close old routes, legacy queue consumers, schedulers, excess credentials, and storage grants.
7. **Decommission:** shut down old deployments; handle residual secrets, sessions, and capabilities per contract.
8. **Post-release:** monitor drift, entitlement freshness, storage access, and audit records.

### 20.2. Safe Rollback

Rolling code back to an older version can reopen BOLA or drop the scan state gate. Verify:

- Does the rollback version still preserve INV-01…INV-10?
- Are new policies/IAM compatible with older code without widening permissions?
- Can DB schema/data migrations be reversed safely without corrupting tenant ownership?
- Could recently issued jobs/URLs/secrets be reused out of scope?
- If rolling back while preserving invariants is impossible, what **containment** applies: read-only mode, pausing exports, or partial non-sensitive rollback?

A release gate should **reject rolling back to a version containing a previously eliminated vulnerability**, even if that version has better latency. During an availability incident, prefer pausing sensitive actions over widening permissions.

### 20.3. Pre-Production Evidence

| Item | PASS when |
| --- | --- |
| Architecture scope | Key entry points and data stores inventoried, owners clear |
| AuthZ/tenant | Cross-tenant and missing-permission tests pass across API/search/worker/storage |
| File scan | No pending/blocked file can be published/downloaded |
| IAM/network | Workloads cannot call out-of-scope resources |
| Revocation | Enqueue–revoke–execute and stale nodes blocked per contract |
| Fail-safe | PDP/IdP/scan/KMS faults do not cause unauthorized allows or publishes |
| Secrets/audit | No secret logging; decisions carry versions and traces |
| CI/CD | Only approved artifacts/policies deploy |
| Rollback | Old bypasses are not reopened; containment plan exists |

**These PASS criteria are tests to execute and archive evidence for**, not conclusions that hypothetical TeamDocs has already met them simply because a diagram exists.

## 21. Hands-On Workflow: Drawing from a Blank Page

The illustrative diagrams present one design, but the main goal is for learners to **create and defend their own decisions**. This can be done individually or in a team: one person proposes the architecture, one acts as security reviewer, one as platform/SRE, and one as data owner.

### 21.1. Phase 1 — Requirement Decomposition

**Input:** TeamDocs description in Section 2 and features F01–F09.

**Actions:**

1. Write down the three assets with the highest impact if leaked or modified.
2. Clarify which actors are external, who belongs to tenant A/B, and who holds privileged permissions.
3. Choose at least six invariants, mandating tenant isolation and safe failure.
4. List three critical assumptions needing verification: e.g., "all private file paths are non-public," "workers verify message producers," "entitlements are fresh at export execution."
5. Separate mandatory requirements from negotiable goals (latency, cost, UX).

**Output:** a requirements/invariants sheet + asset inventory and assumption ledger.

**Acceptance criteria:** every invariant can be expressed as **a test with a pass/fail outcome**. For instance, "good security" is not an invariant; "user A cannot read document B via any protected API path" is an invariant.

### 21.2. Phase 2 — Drawing Context and Entry Points

**Actions:**

- Draw Browser, Tenant admin, Security operator, IdP, Email provider, and TeamDocs.
- Label external flows and types of exchanged data.
- Add operational systems capable of affecting production: CI/CD, secret manager.
- List API routes, webhooks/events, queue consumers, and object download paths.

**Output:** context diagram + entry-point inventory.

**Acceptance criteria:** a reviewer can identify **all caller types** and **third parties receiving data** without asking "where else does this system call out?".

### 21.3. Phase 3 — Drawing Containers and Trust Boundaries

**Actions:**

1. Select the minimal components needed to meet requirements; avoid splitting microservices just for visual appeal.
2. Draw databases, staging/published/export buckets, queues, workers, PDP, audit, and key service.
3. Assign trust zones: public edge, private workloads, data stores, restricted control plane.
4. Label boundary crossings with codes TB-01…TB-08.
5. Annotate each edge: **protocol or request type**, source identity, data type, and required permissions.

**Output:** container diagram annotated with boundaries/PEPs/IAM.

**Acceptance criteria:** someone outside the design can understand **which worker holds which permissions on which database or bucket**; there are no unexplained "internal = trusted" edges.

### 21.4. Phase 4 — Drawing the DFD and Three Sequence Diagrams

**Actions:**

- The DFD must cover at least metadata, unscanned files, published files, exports, and audit.
- The `document.download` sequence must include a `DENY` branch.
- The upload sequence must include `pending_scan`, scanner failure, and the publish gate.
- The export sequence must handle permissions changing between enqueue and execution.
- Mark where side effects occur: DB writes, object publication, capability issuance, file exports, role changes.

**Output:** DFD + three sequence diagrams with failure branches.

**Acceptance criteria:** a reviewer can trace every byte or permission from an untrusted source to the protected resource, including failure paths.

### 21.5. Phase 5 — Role-Playing the Attacker and Mapping Bypass Paths

Take the three hypotheses AP-01 through AP-03 and look for **alternate paths** outside the main API:

~~~text
AP-01: Viewer A -> alternate search endpoint -> document B?
AP-02: Pending scan -> direct staging URL -> another tenant?
AP-03: Revoked exporter -> old queue/DLQ -> worker -> export bucket?
~~~

For each path, specify:

- Entry point and initial permitted principal.
- Trust boundaries crossed.
- Which assumption is exploited or invalidated.
- Where the PEP/guardrail blocks it.
- How to test **without causing unauthorized impact**.

**Output:** attack-path annotations on diagrams and at least one test per path.

### 21.6. Phase 6 — Finalizing the Threat Register and ADR

Document:

- Alternatives considered, not just the selected option.
- Trade-offs among security, availability, latency, and complexity.
- Unproven assumptions and their verification plans.
- Residual risks, owners, expiry/review triggers.
- Release gates and rollback/containment conditions.

**Output:** threat register + ADR + test matrix.

### 21.7. Phase 7 — Tabletop Red-Team/Blue-Team Design Review

The reviewer picks a point and asks:

> "If the component immediately before this trust boundary is compromised or returns bad data, does the downstream component still uphold the invariant?"

The designer must answer with **source of truth, PEP, resource-level guardrails, and tests**. Answering merely "it's a private network, so it's trusted" fails the review. Also test scenarios involving stale nodes, broad admin privileges, unscanned files, and shared URLs.

### 21.8. Phase 8 — Finalizing the Deliverables Table

| File/artifact | Minimum contents | Acceptance criteria |
| --- | --- | --- |
| `requirements.md` | F01–F09, constraints, assets, assumptions | No omitted sensitive data or actors |
| `context.mmd` | External systems/actors and data flows | External trust boundaries labeled |
| `containers.mmd` | APIs, workers, storage, IdP, PDP, queues, IAM | Clear PEPs and workload permissions |
| `dfd.mmd` | Processes, data stores, data types, boundaries | No missing staging/export/audit paths |
| `download-seq.mmd` | AuthN + object authz + deny + capability | No URL issued on deny |
| `upload-seq.mmd` | Quarantine + scan + publish gate | No publish before scan passes |
| `export-seq.mmd` | Enqueue + revoke + reauthorize + side effect | No stale permissions used at execution |
| `threat-register.md` | Threats, assets, paths, controls, tests, owners | Major bypass paths addressed |
| `adr-authz.md` | Alternatives, rationale, trade-offs, triggers | No legitimizing invariant violations |
| `security-tests.md` | Positive/negative/fault test matrix | Pass/fail conditions evidenced |

**This filename list is a suggestion for learner exercises**, not a requirement to create extra files within the scope of this Markdown lesson.

## 22. Sample Test Suite Based on Architectural Invariants

The following tests describe **required behaviors**, not already-executed results. Use synthetic tenants/documents/credentials in an authorized environment with a cleanup plan, and never probe real customer data.

### 22.1. Positive and Negative Matrix

| Test ID | Principal/action | Test data | Expected result |
| --- | --- | --- | --- |
| T01 | Viewer A reads doc-A1 | Published document, valid membership A | ALLOW, permission-scoped DTO |
| T02 | Viewer A reads doc-B1 | Tenant B document | DENY/404, no sensitive bytes/metadata |
| T03 | Viewer A modifies doc-A1 | Read-only role | DENY, DB unchanged |
| T04 | Editor A changes `tenantId` in PATCH | Privileged field in body | Tenant unchanged; error/field stripped per contract |
| T05 | User without session downloads doc-A1 | No principal | DENY |
| T06 | User has roles in A and B, export scoped to A only | Job includes doc-B1 | Do not export doc-B1 |
| T07 | Editor A uploads valid file | File lands in staging and scanner passes | Published only after scan + state gate |
| T08 | Editor A uploads unscanned file | Pending state | No download capability issued |
| T09 | Scanner worker accesses export bucket | Scanner identity | DENY at storage/IAM |
| T10 | Export worker calls membership admin | Export identity | DENY |
| T11 | Exporter A enqueues then is revoked | Job runs after effective point | DENY/defer, no file created per contract |
| T12 | PDP timeout during file download | AuthZ unverifiable | No capability issued |
| T13 | Document state changes between check and update | Concurrency race | Conditional mutation does not write invalid state |
| T14 | Tenant B download URL used from A | Unissued or out-of-scope URL/key | Unreadable per contract |
| T15 | Documents returned via search/index | Query filtering tenant B from user A | No tenant B results/metadata |
| T16 | Admin A modifies tenant B roles | Invalid ticket/tenant | DENY, audit reason |
| T17 | Deploy artifact with wrong digest | Build without valid provenance | Not activated |
| T18 | Policy v1 node after v2 closes bypass | Stale node still receives ingress | Invariant-violating requests disallowed |
| T19 | Queue receives duplicate/replayed job | Old jobId, changed permissions | No duplicate artifacts; reauthorized |
| T20 | API fails after sending deny | Did side effects start? | No unauthorized data/writes |

### 22.2. Protecting Side Effects, Not Just Checking HTTP Status

If a `PATCH` endpoint returns 403 but the DB row was already modified beforehand, T03 must **FAIL**. If a download endpoint returns 404 yet a valid URL was emitted in logs, T02/T14 must **FAIL**. If a worker audits `DENY` yet still writes an artifact, T11 must **FAIL**.

Minimum cross-checks:

1. Safe response and error codes.
2. Database state/version.
3. Queue/job state and DLQ.
4. Object existence, ACL, and access logs.
5. Policy digest/decision audit tied to trace.
6. Security alerts on invariant violations.

### 22.3. Property-Based Test Pseudocode

~~~text
For every subject S and document D:
    if not authorized(S, "document.read", D):
        no protected API path returns D or downloadable capability to S

For every file F not in PUBLISHED state:
    no download path provides F bytes to a non-scanner principal

For every export job J:
    if not authorized_at_execution(J):
        no published export artifact is created

For every service identity W:
    if action/resource is outside approved workload scope:
        direct resource access is denied

For every protected action A:
    if policy/attributes cannot be verified:
        A has no protected side effect
~~~

This is a specification, not an actual test runner. In implementation, an organization may combine property-based/unit tests with API/integration/IAM tests and fault injection.

### 22.4. Fault Injection: Components That Can Fail

| Fault | Controlled test method | Security outcome |
| --- | --- | --- |
| IdP/JWKS unreachable | Mock timeout/rotate signing key in staging | Unverified identities rejected |
| PDP error | Return timeout/error | No protected side effects |
| PIP missing membership | Create synthetic subject with null attributes | No default tenant grant |
| Scanner crash | Stop/restart worker in test environment | File stays quarantined, unpublished |
| Storage write succeeds, DB update fails | Inject failure into state transition | No download path before publish |
| Stale search index | Delay indexing/deletion | No out-of-scope objects returned |
| Queue replay | Re-send old valid jobId in test | Idempotent; current permissions re-checked |
| Mid-job revocation | Revoke after enqueue / before publish | Honors cancellation/recheck contract |
| Slow policy propagation | Isolate one node from control plane | Node does not process sensitive actions violating invariants |
| Misconfigured egress | Test outbound connection from scanner | Cannot reach destinations outside allowlist |
| Audit sink failure | Mock logging outage | Alerts/restrictions per mandatory audit level |
| Weak-version rollback | Attempt old release candidate in staging | Gate/guardrails prevent reviving bypass |

### 22.5. Storing Test Results as Evidence

An illustrative record:

~~~yaml
test_id: T11
invariant: INV-05
environment: staging
build_digest: sha256:EXAMPLE_BUILD
policy_digest: sha256:EXAMPLE_POLICY
case: revoke-after-enqueue-before-execute
expected:
  effect: deny
  export_artifact_created: false
actual: NOT_EXECUTED
owner: application-security
evidence_location: link-to-approved-test-record
~~~

`actual: NOT_EXECUTED` emphasizes that **an unrun test cannot be reported as PASS**. In practice, update it only after obtaining real results, timestamps, traces, configs, and side-effect evidence.

## 23. Documenting Architectural Decisions, Assumptions, and Trade-Offs

Diagrams answer "what goes where," while an **ADR** answers "why this choice was made and what conditions would force reconsidering it."

### 23.1. Sample ADR: Online Check for Sensitive Exports

~~~markdown
# ADR-TEAMDOCS-01: Reauthorize at export execution

Status: PROPOSED
Scope: TeamDocs / export worker / tenant-scoped documents

Context:
  Export jobs execute after the user submits a request; permissions may be revoked.

Mandatory invariants:
  - Never export data outside tenant/object scope.
  - Never allow based on an entitlement revoked outside contract.
  - PDP failure must not produce sensitive artifacts.

Alternatives:
  A. Trust role/JWT at enqueue time.
  B. Check current permissions at worker execution.
  C. Per-job capability with dedicated scope, TTL, and revocation.

Decision:
  Prefer B for sensitive exports.

Rationale:
  Simplifies auditing permissions at the time of file creation.
  Avoids trusting a long-lived authorized flag inside the queue.

Trade-offs:
  Higher latency and jobs may defer when PDP is unavailable.
  In return, revocation is checked close to the side effect.

Assumptions:
  Entitlement service meets agreed freshness contract;
  worker has a separate workload identity and the PEP cannot be bypassed.

Release gates:
  Cross-tenant batch test; revoke-after-enqueue test;
  PDP partition test; storage IAM and side-effect test.

Rollback:
  Do not revert to an export path using stale roles;
  pause exports or fix-forward within safe bounds.

Revisit triggers:
  Adding offline exports, new queues, new regions, or changing identity providers.
~~~

This is **a lab sample**, not an approved decision. Moving `Status` to `ACCEPTED` requires test evidence satisfying mandatory invariants and appropriate review authority.

### 23.2. Assumption Ledger

| ID | Statement | Required evidence | If false | Trigger |
| --- | --- | --- | --- | --- |
| ASM-01 | No direct public ingress to DB/queue | Inventory + negative network tests | API can be bypassed | Network topology change |
| ASM-02 | Every private download requires object authorization | Route inventory, signed URL policy tests | Out-of-scope file leakage | Adding storage/CDN route |
| ASM-03 | Scanner does not publish on failure | State transition tests | Unchecked files downloadable | Changing scanner/queue |
| ASM-04 | Worker checks current permissions at execution | Revocation tests and audit | Exports under stale roles | Changing JWT TTL/PDP |
| ASM-05 | CI lacks production runtime secret access | CI IAM/secret audit | Build dependency reads secrets | Changing runner/plugin |
| ASM-06 | Support admin has ticket scope and expiration | API tests, audit | Multi-tenant data access | Changing support workflow |

Do not treat an assumption as fact merely because a reviewer "believes it." Evidence must include **scope, version, and timestamp**. When an assumption proves false, update the ADR, threat register, and release gates—not just the prose.

### 23.3. Bounded Trade-Offs

| Decision | Benefit | Cost/residual risk | Guardrail |
| --- | --- | --- | --- |
| API PEP + DB RLS | Reduces cross-tenant bypass and blast radius | Schema/connection-pool complexity | Role, session, query, and migration tests |
| Private bucket + short-lived URL | Offloads byte-streaming from API | Valid URLs may be shared while active | TTL, scope, authz before issuance, revocation contract |
| Quarantine + async scan | Isolates untrusted bytes from other users | Publish delay, scanner false negatives | State gate, sandbox, file access limits |
| Online authz at export | Strengthens current permission checks | PDP dependency/latency | HA, timeouts, fail closed, queue backpressure |
| Separate workload identities | Limits blast radius when one service is compromised | Higher IAM/policy management overhead | IaC, inventory, negative tests |
| Minimal structured audit | Easier investigation and less PII in logs | May lack debug details for certain errors | Approved scoped debug, retention, and audit |

**Never trade cross-tenant read protection for lower latency.** Mandatory requirements are locked in first; optimization happens only within the space of compliant options.

## 24. Rubric for Evaluating a Secure Architecture Design

The rubric helps learners **self-review design quality**, rather than just counting boxes and arrows. The scores below are pedagogical guidelines, not a substitute for real release gates: **a design violating a mandatory invariant must still be fixed regardless of a high total score**.

### 24.1. 100-Point Rubric

| Criterion | Max points | Required evidence |
| --- | ---: | --- |
| Context, requirements, assets, non-goals | 10 | Clear actors/assets; F01–F09, sensitive data covered |
| Invariants and permission matrix | 15 | Tenant/action/object policies; no implicit allow |
| Context/container/DFD and trust boundaries | 20 | TB-01…TB-08, data/identity on edges, no missing secondary paths |
| Download/upload/export sequences | 15 | Allow/deny branches, quarantine, reauthorize at execution |
| Least privilege, IAM, network, CI/CD | 10 | Separate workload identities, out-of-scope denies, control plane |
| Data/privacy/key lifecycle | 10 | Stores, classification, protections, retention, and URL capability |
| Threat model, assumptions, ADR | 10 | Attack paths, evidence, trade-offs, owners/triggers |
| Negative/fault tests, audit, rollout | 10 | Side-effect tests, stale policy, safe rollback |
| **Total** | **100** | **No mandatory invariants violated** |

### 24.2. Disqualifying Conditions (Unacceptable)

A design requires revision regardless of score if any of the following hold:

- User A can read/modify/export tenant B objects without a controlled exception.
- Unscanned documents can be published/downloaded via normal paths.
- PDP failure, missing principal, or unverifiable policy results in allowing a sensitive action.
- Workers use admin credentials to arbitrarily read/write across all tenants without equivalent controls.
- Direct out-of-scope storage/download paths exist without policies/limits in the diagram.
- No mechanism protects against permission revocation prior to sensitive job execution when required by contract.
- Rollback to a version with a known vulnerability reopens unauthorized access paths.

### 24.3. Illustrative Maturity Levels

| Level | Indicators |
| --- | --- |
| **Needs rework** | Infrastructure diagram only; missing boundaries/object authorization |
| **Foundational** | Has assets, actors, containers, but lacks failure handling and tests |
| **Review-ready** | Detailed flows, invariants, permission matrix, threat register, negative tests |
| **Ready for controlled rollout** | Concrete policies/IAM, test evidence, owners, release gates, and safe rollback |

The final level does not equate to automatic production approval. Real infrastructure may diverge from diagrams, so IaC, configuration, artifacts, and effective access must still be verified.

### 24.4. Rapid Oral Review Scenarios

A reviewer may ask in succession:

1. "Which path issues download URLs and who constrains object/method/TTL?"
2. "A user just had export permissions revoked; what will a worker in an offline region do?"
3. "If the scanner dies after reading a file but before writing status, can the file be downloaded?"
4. "If the API PEP has a bug and queries the wrong tenant, what layer in the database or storage still blocks it?"
5. "If an SDK in CI is compromised, can it read production secrets or sign artifacts?"
6. "If an admin re-runs an old cron job, which service account has permission to proceed?"
7. "A deleted file reappears from a backup restore; who checks retention and authorization?"
8. "Which diagram proves the error path executes no sensitive side effects?"

A strong design points to **specific nodes/edges, rules, logs, or tests** instead of answering with technology names.

## 25. Extension Exercises After Completing the Baseline Design

### 25.1. Upgrade A — Adding Public Share Links

Product asks to share documents with external partners via URL. Update the context diagram, DFD, download sequence, and threat model:

- Is the link a bearer capability or does it require sign-in?
- Who can create links, and what limits apply to recipients, objects, actions, expiry, and download count?
- When the creator revokes a link, how long do old URLs remain valid?
- Can the link leak via referrer, email, logs, or CDN caches?
- Should `restricted` documents be shareable?
- Must add negative tests for expired links, wrong objects, wrong principals, and revocation.

**Acceptance criteria:** do not open a public bucket just to implement "share links"; permissions are defined at the object level and behave per contract.

### 25.2. Upgrade B — Adding a Second Geographic Region

TeamDocs expands to two regions, replicating metadata and policy caches. Redraw:

~~~text
Policy Authority
   |--> Region A / PEP A / DB replica A
   |
   +--> Region B / PEP B / DB replica B

Potential fault: region B is partitioned during revocation.
~~~

Answer:

1. Which invariants require sufficiently fresh permission state in both regions?
2. When Region B is unreachable, may `document.export` continue?
3. Is revocation confirmed when the source commits or when all relevant PEPs block it?
4. Can v1 nodes still receive traffic after policy v2 fixes a BOLA bug?
5. What audits and tests prove consistency and bound the risk scope?

**Acceptance criteria:** describe the security/availability trade-off honestly; never promise eventual consistency guarantees immediate revocation.

### 25.3. Upgrade C — Adding Import from User-Supplied URLs

Users want to import documents from external URLs. This adds a **server-side HTTP fetch** path, introducing SSRF risk:

- Can the source URL point to a metadata service/private IP or redirect to an internal target?
- How does the import service restrict network egress and validate schemes/hosts/redirects/DNS?
- Are downloaded files routed through staging and scanning like uploaded files?
- Can a user trick the service into sending tokens/secrets to another destination?
- Are quotas, timeouts, size limits, and safe logging in place?

**Acceptance criteria:** the import service has a dedicated identity and permissions, cannot read metadata/internal admin endpoints, and cannot bypass the scan gate.

### 25.4. Upgrade D — Adding Full-Text Search

Add a search index over document contents. Do the following:

1. Describe which documents are indexed and how the index and access keys are protected.
2. Specify how tenant/object permissions are checked during search queries and when returning snippets.
3. Handle the case where a document was revoked/deleted but the index has not yet updated.
4. Test that a tenant B document does not appear in user A's results/counts/snippets.
5. Document retention and reindexing after restore/migration.

**Acceptance criteria:** the index does not become a weaker read path than the primary API, and never returns snippets of out-of-scope documents.

### 25.5. Upgrade E — Break-Glass for Support

Support needs to view another tenant's documents during an incident under an approval workflow. Add:

- Dedicated principal and assurance requirements for support.
- Ticket ID, tenant/object/action scope, approver, TTL, and reason.
- Revocation on ticket closure, audit logging, and post-incident review.
- PEP at the API/data layers, avoiding broad DB admin credentials as the default path.
- Tests for expired tickets, wrong tenants, missing approvals, and audit sink unavailability.

**Acceptance criteria:** no `if (isSupport) allowAll` appears in policy.

### 25.6. Upgrade F — Replacing a Legacy Service

Suppose the legacy Document API uses a shared service account and will be replaced by two new services. Do the following:

1. Build a before/after grant matrix.
2. Diagram parallel routing during canary, marking which service still holds permissions.
3. Audit direct DB/grants, queues, crons, signed URLs, and surviving secrets.
4. Design cutover/rollback without re-granting broad permissions.
5. Write negative tests using the old identity against DB/buckets/APIs.
6. Record evidence confirming complete decommissioning.

**Acceptance criteria:** shutting down a deployment is not treated as proof that all permissions of the old service were revoked.

## 26. Final Checklist and Summary

### 26.1. Before Submitting Your Design

- [ ] Context diagram shows users, admins, IdP, providers, and privileged operational touchpoints.
- [ ] Container diagram distinguishes edge, application workloads, queues, data stores, and control plane.
- [ ] DFD covers sensitive data across all read/write/export/scan/audit paths.
- [ ] Every trust boundary specifies authoritative sources, authentication, authorization, and failure behavior.
- [ ] Includes a subject–action–resource matrix and tenant isolation invariant.
- [ ] Service accounts are separated per least privilege; no default admin roles.
- [ ] Download sequence issues capabilities only for the exact object after authorization.
- [ ] Upload sequence includes staging, scanning, publish state gate, and failure paths.
- [ ] Export sequence uses job references, execution-time reauthorization, and revocation handling.
- [ ] Unscanned files cannot be downloaded; private files have no out-of-policy public paths.
- [ ] API/DB/storage enforce object-level authorization across multiple layers.
- [ ] Cache/stale permissions have contracts aligned with sensitive actions.
- [ ] Policies/artifacts have provenance, versioning, and safe rollback.
- [ ] Secrets/KMS, logs/audit, backup/retention, and partner data are controlled.
- [ ] Includes threat register, ADR, assumptions, and named owners.
- [ ] Includes negative tests, fault-injection tests, and resource-level side-effect checks.
- [ ] Includes release gates for mandatory invariants and a containment runbook.
- [ ] Diagrams include legend/version/owner so reviewers know the validity scope.

### 26.2. Conclusion

**Drawing a secure architecture** is how security principles are turned into **inspectable structures and flows**. A good diagram does not merely list existing technologies; it exposes **trust boundaries**, privilege handoffs, object-level permissions, bypass paths to data, and component failure behavior.

For TeamDocs, the design rests on **trusted principals, PEPs close to side effects, scoped queries and storage, minimal workload identities, quarantine before publish, execution-time export reauthorization, governed policies, evidenced audits, and rollouts that never reopen weak paths**. Together, these measures realize secure defaults, least privilege, defense in depth, fail-secure error handling, and attack-surface reduction.

The ultimate outcome of this lab is not a "secure-looking" diagram, but **a set of security decisions that can be explained, tested, handed over, and revisited as the system evolves**. When a reviewer asks, "If a token, object ID, message, file, or service is abused, where does the system stop it?", point to **enforcement points, invariants, and proving tests**—not just a padlock icon.
