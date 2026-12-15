# Data Flow Diagrams (DFD) in Threat Modeling and Security Assurance

## 1. Which Security Questions Does a DFD Help Answer?

A **Data Flow Diagram (DFD)** describes **where data comes from, what processes handle it, where it is stored, where it goes**, and how external components interact with the system. In **threat modeling**, a DFD creates a shared map for the team to identify entry points, assets, trust boundaries, and scenarios that could defeat security objectives.

In the **SECURITY_SECURITY_ASSURANCE** module, the ultimate goal is not merely drawing a diagram. The DFD must help **build an evidence-backed argument**: which flows and boundaries carry risk, which security requirements and security controls are needed, which tests/audits verify control effectiveness, which findings remain open, and when re-evaluation is required.

Java/Spring Boot learning platform example:

- A student downloads a submitted assignment via API: which gateway, application service, and storage repository does the submission data pass through?
- Where are student tokens issued, where are they validated, and where is **per-submission** permission decided?
- When the backend returns a **signed URL** for a file, can the client access the storage service directly? Does a new data path bypass the backend at that point?
- When a new `/api/submissions/export` route is added, which risks, tests, and evidence must be updated?

**Learning outcomes:** After this lesson, learners can (1) create context and decomposition DFDs for a feature; (2) distinguish external entities, processes, data stores, data flows, and trust boundaries; (3) label sensitive data, identities, and permissions; (4) use DFDs to identify threat scenarios; (5) connect DFDs to risk assessment, requirements, controls, test cases, evidence, and continuous security assurance processes.

> **Principle:** A DFD is a model of **data movement and processing**, not evidence that a flow is protected. Every claim such as "encrypted," "authorized," or "least-privileged" still needs verification through configuration, source code, testing, or operational evidence within the corresponding scope.

## 2. Five Core Elements of a Security DFD

Notation may vary across DFD methodologies and tools. When using DFDs in threat modeling, publish a **legend** and apply it consistently.

| Element | Representation and Role | Learning Platform Example | Security Question to Ask |
| --- | --- | --- | --- |
| **External entity / external interactor** | An actor or system **outside the scope of the process** being modeled that produces or consumes data. | Student, instructor, IdP, payment provider. | Who is trusted? Where are identity/permissions authenticated? |
| **Process** | An activity that transforms, checks, routes, or processes data. | API gateway, `submission-service`, webhook handler. | Does the process perform authentication, authorization, validation, and auditing? |
| **Data store** | A place where data is held at rest, persistently or temporarily when relevant. | Metadata table, object storage, message queue. | Who reads/writes? How is data encrypted, backed up, retained, and deleted? |
| **Data flow** | A **directed** flow carrying data types from source to destination. | Request `GET /api/submissions/{id}/file`, token, metadata, signed URL. | What sensitive content is carried, what transit protection is needed, who controls it? |
| **Trust boundary** | A line separating two domains with **different trust assumptions, control authority, or policies**. | Internet ↔ system, app ↔ provider, user ↔ admin, tenant A ↔ tenant B. | Which flows cross the boundary, and where must identity/permissions/origin be re-verified? |

### Illustrative Legend for Mermaid

This lesson uses the following labeling convention:

- `E1`, `E2`: external entity (rectangle); the letter "E" does **not** mean the actor is necessarily malicious.
- `P1`, `P2`: process (rounded/rectangular box depending on renderer; the P label is what matters).
- `D1`, `D2`: data store (cylinder; when a storage provider is out of scope it may be represented as an **external service** and decomposed in another diagram).
- `F1`, `F2`: data flow (directed arrow with data description).
- `TB1`, `TB2`: trust boundary (grouping box or dashed separator clearly stating the rationale).

**Process is not synonymous with server:** one server can run multiple logical processes; one logical process can span multiple services. **Data store is not synonymous with SQL database:** a message queue holding pending data, object storage, cache, or a secrets store can also be a data store relevant to the threat model.

### What a DFD Does Not Describe on Its Own

Traditional DFDs focus on **data and data transformations**, so they cannot by themselves replace:

- **Sequence diagrams:** timing progression, call order, callbacks, timeouts, and retries.
- **Network/deployment diagrams:** subnets, firewalls, zones, IPs, load balancers, regions, and deployment configs.
- **State machines:** lifecycle of an exam/order, valid states, transition conditions.
- **Identity/authorization models:** role tables, ABAC/RBAC policies, record-level permissions, and how access decisions are made.
- **Asset inventory/data classification:** data owners, intended use, retention, protection requirements.

These diagrams and documents **complement the DFD** when drilling into risks. One diagram containing every detail is usually harder to read than multiple linked diagrams with clear scopes.

## 3. Defining Scope: Level 0, Level 1, and Level 2 DFDs

Before drawing boxes, ask: **Are we assessing the entire system or a specific feature?** A DFD needs the right level of decomposition.

| Level | Content | Example | When to Use |
| --- | --- | --- | --- |
| **Context diagram / Level 0** | Treats the system as **one overarching process**, showing external entities and key inbound/outbound flows. | Learning platform interacting with students, instructors, IdP, file storage service. | Defining the system boundary, stakeholders, and inbound/outbound data. |
| **Level 1** | Decomposes the overarching process into meaningful internal processes, data stores, and flows. | Gateway → submission service → metadata DB → object storage. | Finding trust crossings, authentication/authorization points, data at rest. |
| **Level 2 or deeper** | Decomposes a specific process into logical steps requiring separate analysis. | Validate token → load metadata → check ownership → issue signed URL → write audit. | Analyzing weaknesses in authorization, validation, replay, and exception paths. |

**Not every feature has to be drawn down to Level 2.** Decompose only when needed to answer risk questions or explain controls. If a signed-URL issuance path, an admin flow, or a batch job has distinct risk characteristics, give it a dedicated branch or diagram.

### Level Balancing Rules

Inputs and outputs of a decomposed process at Level 0 should **semantically match** the combined inputs and outputs of its child processes at Level 1. If Level 1 introduces a sensitive outbound flow to a provider that does not appear in Level 0 at all, **update Level 0** or explain how flows are aggregated. Conversely, an important flow at Level 0 must be traceable to where it is handled at deeper levels.

A common mistake is drawing Level 0 with only "client → server," then having Level 1 reveal an email provider, CI/CD credentials, object storage, and webhook paths without explanation. When that happens, the high-level model obscures **attack surface or third-party responsibilities**.

## 4. Preparing Inputs Before Drawing

Security DFDs should start from documentation and actual knowledge rather than guessing from Java class names.

| Input | What Information to Extract | Who Can Provide It |
| --- | --- | --- |
| **Business requirements** | Features, authorized actors, sensitive data, impact of failures. | Product owner, academic operations lead. |
| **API specification and route inventory** | Endpoints, requests/responses, actors, webhooks, batch/export routes. | Backend/API owner. |
| **Architecture/deployment diagrams** | Services, providers, deployment regions, networks, and permission boundaries. | Architect, platform/SRE. |
| **Data inventory and schema** | Data types, usage purpose, owner, storage locations, retention period. | Data owner, DBA, privacy. |
| **IAM and security configuration** | Identity sources, tokens, roles/scopes, service accounts, secret stores. | IAM/Security/Platform. |
| **Current code and IaC** | Actual processing flows, storage policies, integrations, feature flags. | Engineering, DevOps. |
| **Tests and runtime telemetry** | Proven flows, error behavior, logs/audits, or blind spots. | QA, security assessor, SOC. |
| **Third-party contracts/assessments** | What providers process, shared responsibility, controls, and evidence limits. | Third-party owner, GRC, Legal. |

The output of the preparation phase should be the **modeled system scope and version**, assets, data types, list of critical flows, and **unverified assumptions**. There is no need to score risk on every arrow upfront.

### Sample Scope Statement

> **SCOPE-DFD-SUB-01:** Analyze the flow of **students and instructors downloading submission files** across the Spring Boot `submission-service`, API gateway, metadata database, and object storage service in production for planned release X. Covers authentication, object-level authorization, signed URL generation, direct file access, and auditing. Excludes automated grading, billing, and email notification features. Preview/export endpoints will be inventoried to determine whether they share controls or need separate diagrams.

A concrete scope lets others evaluate whether the diagram is **sufficient for the security claims being made**.

## 5. Step-by-Step Guide to Building a DFD

### Step 1 – Place the System Boundary and External Entities

Draw external actors/mechanisms first: students, instructors, admins, IdP, cloud object storage provider, webhook senders. Distinguish **external to the diagram's scope** from **untrusted**: an IdP may be a contractually trusted provider, yet data from the IdP crosses a network boundary and still requires protocol verification.

### Step 2 – Add Processes That Transform or Decide on Data

Add the gateway, submission processing service, signed-URL generator, event handler, and batch jobs. A process should have a clear verb or duty: "Verify file read permission" carries more security meaning than a generic label like "Backend."

### Step 3 – Add Data Stores and Read/Write Relationships

Identify the metadata database, object storage, queues, caches, and audit logs. If the app retrieves keys from a secrets manager, include the key-retrieval flow when relevant to the claim; avoid putting **actual key values** in the diagram. Distinguish **reading metadata** from **reading files**: many BOLA flaws happen because metadata is protected while file download URLs are improperly issued.

### Step 4 – Draw Directed Flows and Data Names

Use separate arrows for requests and responses when both matter. Labeling "JWT bearer + submissionId" is more useful than "Request"; "signed read URL (TTL, object scope)" is more useful than "Response." The paths of **tokens, identifiers, file contents, events, secrets, and personal data** must be shown accurately.

### Step 5 – Add Trust Boundaries and Control Points

Mark Internet → API, app → storage provider, tenant A → tenant B, regular process → admin function, and runtime → CI/CD if deployment privileges are involved. Document intended controls right **where flows cross boundaries**: token validation, object authorization, signature verification, contextual TLS/mTLS, network policy, secret scoping, and auditing.

### Step 6 – Walk Through the Diagram to Validate It

Trace a real use case: **Student A logs in → calls API to view submission → backend checks permissions → receives URL → client downloads file from storage**. Ask about **happy paths, error paths, retries, batches, caches, revoked permissions, and provider outages**. If participants disagree on a data path, create an **open question** with an owner rather than picking an assumption arbitrarily.

### Step 7 – Assign IDs and Manage Versions

Each important flow, process, and boundary should have a stable ID; store the diagram version, build/release scope, reviewers, timestamp, and reference to the risk register. This allows findings or tests to state "protects flow `F8` across `TB3`" instead of "the API on the right."

## 6. Context DFD Example (Level 0): Downloading a Submission

Suppose a learning system uses Java/Spring Boot, authenticates via an IdP, keeps metadata in-house, and stores files at a storage provider. The context model treats the entire platform as one process `P0`.

```mermaid
flowchart LR
    S["E1: Student"] -->|"C1: Request to view/download submission"| P["P0: Learning Platform"]
    T["E2: Instructor"] -->|"C2: Request to view class submissions"| P
    S -->|"C3: Login credentials"| IDP["E3: Identity Provider"]
    T -->|"C4: Login credentials"| IDP
    IDP -->|"C5: Protocol tokens/claims"| S
    IDP -->|"C6: Protocol tokens/claims"| T
    P -->|"C7: API interaction with provider if architecture uses it"| ST["E4: Object Storage Provider"]
    ST -->|"C8: Response from provider API if applicable"| P
    P -->|"C9: Results and controlled download link"| S
    P -->|"C10: Results and controlled download link"| T
    S -->|"C11: Use signed URL to read file"| ST
    ST -->|"C12: File or error"| S
    T -->|"C13: Use signed URL to read file"| ST
    ST -->|"C14: File or error"| T
```

**What to note at Level 0:** Flows `C11–C14` show that students or instructors can download **directly** from storage once issued a URL. This is a separate data transmission path that no longer passes through the backend. If the diagram omits this flow, the review team may misjudge where permissions are enforced or where URLs appear in access logs. Codes `C1–C14` are dedicated to the **context diagram**; codes `F1–F12` at Level 1 identify detailed flows, avoiding reusing IDs for flows with different meanings.

**Example assumptions:** The URL is generated by the backend using the provider's temporary delegation mechanism, scoped to read-only with a time-to-live. Some architectures **sign URLs locally inside the backend** using pre-provisioned credentials, thus **generating no API call to storage just to sign a URL**; in that case, remove the URL-issuance flows `C7–C8` and model the source/access rights of signing credentials instead. Other architectures call a provider API to request temporary access; this diagram illustrates that case for Level 1. The server could also proxy files instead of returning signed URLs. The final DFD must reflect the **actual integration method**.

**Questions to verify:** Which OAuth/OIDC/SAML model does the login flow actually follow? Are tokens issued to the client, backend, or both? Who receives and validates `audience`, `issuer`, `expiry`, signature, and claims? A simple context diagram is not enough to conclude these details.

## 7. Level 1 DFD: Processes, Stores, and Trust Boundaries

Decompose `P0` into security-meaningful functions. The trust boundary partitioning below is an **architectural assumption for practice**, which must be reconciled against the real implementation.

```mermaid
flowchart LR
    U["E1: Student/Instructor"]
    IDP["E3: External IdP"]
    subgraph TB1["TB1: Platform API and Service Zone"]
        GW["P1: API Gateway / Token Validation"]
        SUB["P2: Submission Service / Authorization"]
        DB[("D1: Submission Metadata DB")]
        AUD[("D2: Audit Event Store")]
    end
    subgraph TB2["TB2: External Storage Service"]
        ST["E4: Object Storage Service"]
    end
    U -->|"F1: HTTPS token + submissionId"| GW
    GW -->|"F2: Principal + token-verified request"| SUB
    IDP -->|"F3: Keys/metadata for verification"| GW
    SUB -->|"F4: Read metadata, owner, classId"| DB
    DB -->|"F5: Metadata and policy context"| SUB
    SUB -->|"F6: Call provider API to issue URL, per example assumption"| ST
    ST -->|"F7: URL issuance result from provider"| SUB
    SUB -->|"F8: Audit decision"| AUD
    SUB -->|"F9: Temporary URL or error"| GW
    GW -->|"F10: Response"| U
    U -->|"F11: Signed URL to access file"| ST
    ST -->|"F12: File content or error"| U
```

**Reading the diagram from left to right:**

1. `F1` crosses **TB1**: the system must authenticate the request; the gateway may validate the token. That **does not yet confirm** access rights to a specific resource.
2. `F2–F5`: `submission-service` must use the verified identity, metadata, and policy to decide **per-submission authorization**. Differences between students, assigned instructors, and delegated admin roles must be checked.
3. `F6–F7` cross **TB2** under the **assumption that the provider offers a URL-issuance API**: creating temporary read rights for the exact object/scope/TTL. If URLs are signed locally, these two URL-issuance flows do not exist; in that case, model the signing step, where credentials are obtained, and permissions of the signing identity. Users can use the URL **after** the backend has returned the result; this is bearer-style delegation via URL, so leakage and revocation risks must be evaluated.
4. `F8`: records events to verify and trace who was granted/denied access; do not log full active URLs or file contents.
5. `F11–F12`: the client-to-storage path must be modeled separately and checked for URL properties, bucket policies, response headers, and leakage mitigation.

**Modeling warning:** Box `TB1` only groups processes controlled by the organization. It does not mean every service inside the box is unconditionally trusted; privileges across the gateway, service, database, and accounts may differ. For multi-tenant or microservice systems, add **service-to-service privilege boundaries** rather than drawing a single "trusted internal" box.

### Legend Table for Primary Flows

| Flow ID | From → To | Data | Properties to Protect | Expected Control Points |
| --- | --- | --- | --- | --- |
| `F1` | User → Gateway | Token, resource ID, headers | Token confidentiality, request authenticity | HTTPS, token validation, appropriate rate limiting. |
| `F2` | Gateway → Service | Principal identity, request | Principal and permission integrity | Anti-spoofing of internal headers; service distrusts arbitrary client headers. |
| `F3` | IdP → Gateway | Metadata/JWKS in appropriate model | Key/source authenticity | Secure discovery/caching, TLS, issuer/key rotation handling. |
| `F4–F5` | Service ↔ DB | Submission ID, owner/class mapping | Metadata confidentiality, integrity | Least privilege, parameterized queries, data access controls. |
| `F6–F7` | Service ↔ Storage | Object key, URL issuance request, result | Read scope and duration | Scoped service credentials, exact object, TTL, signing protocol. |
| `F8` | Service → Audit | Actor/object/decision/time | Audit integrity and privacy | Log access control, redaction, retention, monitoring. |
| `F9–F10` | Service → User | Signed URL or error | Confidentiality of bearer URL, error details | Avoid indiscriminate URL caching/logging, proper headers, error handling. |
| `F11–F12` | User ↔ Storage | URL and submission file | File confidentiality, access duration | TLS, storage policy, URL scope/expiry, access telemetry. |

Labels for "**expected** control points" do not confirm controls are properly implemented. To use in an assurance report, replace assumptions with verification of the **actual service, build, storage region, and runtime accounts**.

## 8. Level 2 DFD: Drilling into the Signed URL Issuance Decision

If the security objective is "users may only view authorized submissions," process `P2` needs further decomposition to expose the **order and conditions of authorization**.

```mermaid
flowchart TD
    IN["Request + authenticated principal"] --> P21["P2.1: Validate input, resource identifier"]
    P21 --> P22["P2.2: Load owner, class, submission state"]
    P22 -->|"Query by submissionId"| D1[("D1: Submission DB")]
    D1 -->|"Metadata"| P22
    P22 --> P23{"P2.3: Authorized for this submission?"}
    P23 -- "No" --> DENY["Deny; do not issue download access"]
    P23 -- "Yes" --> P24["P2.4: Request read-only URL for exact object + TTL"]
    P24 --> OUT["Return temporary URL"]
    DENY --> AUD["P2.5: Record audit decision"]
    OUT --> AUD
    AUD --> D2[("D2: Audit event store")]
```

Level 2 helps raise questions that Level 1 can obscure:

- **Principal source:** does `authenticatedPrincipalId` come from server-side authentication or a client-supplied query parameter?
- **Authorization check:** does it verify **owner/instructor–class/tenant relationships**, submission state, and special policies, or just a broad role?
- **Ordering:** could a signed URL be generated **before** permissions are verified? When a request is denied, are there side effects like creating a URL or caching?
- **Bypass paths:** do preview, export, batch, CDN download, or admin roles invoke the same policy?
- **Timing:** when permissions are revoked, does an already-issued URL remain usable until expiry? If business needs require immediate revocation, is a signed URL suitable?
- **Observability:** does the audit contain actor, object, decision, timestamp, and correlation ID while omitting active tokens/URLs?

In the example above, internal code of the URL-issuing process must be reviewed alongside **provider APIs, IAM policies, storage bucket policies, and how clients use the URL**. The DFD is the starting point to locate **exact places to test**.

## 9. Trust Boundaries: What Happens When Data Crosses?

A **trust boundary** is where assumptions regarding identity, permissions, operational control, policy, or trust level **change**. Some boundaries are physical/network; others are logical, such as tenant or privilege escalation boundaries. Not every boundary crossing is dangerous, but it requires checking **conditions for accepting data**.

| Boundary | Data Crossing | Assumption to Check | Example Security Control |
| --- | --- | --- | --- |
| **TB-INET: Internet → API** | HTTP requests, tokens, file uploads | Can the caller control inputs; is the token valid? | AuthN, input validation, rate limiting, TLS, abuse detection. |
| **TB-IDENTITY: IdP → app** | Keys/metadata, token claims, identity assertions | Are issuer, audience, lifetime, and key rotation accurate? | Protocol standards, signature/issuer/audience validation, provisioning review. |
| **TB-APP-DATA: service → DB** | Queries, owner mappings, sensitive data | Does the service account have proper privileges; is data tenant-appropriate? | Least privilege, query constraints, encryption, auditing. |
| **TB-CLOUD: app → object storage provider** | Object keys, signed URLs, metadata, files | Who owns secrets/keys, storage ACLs, data region, and audit? | IAM scoped to object, private bucket, signed URL controls, provider assessment. |
| **TB-USER-STORAGE: client → storage** | Read-authorized URL, file content | Backend is not in the middle to re-check permissions on every URL use. | Short TTL, minimal scope, HTTPS, secure URL handling, revoke strategy. |
| **TB-TENANT: class/tenant A ↔ B** | Resource ID, class/tenant claim | Can a valid user in A view data in B? | Object-level authorization, tenant isolation tests. |
| **TB-ADMIN: regular ↔ privileged workflow** | Config/permission updates, bulk exports | Which operations require elevated privileges? | Appropriate MFA, step-up approval, privileged auditing. |
| **TB-CI: pipeline → production** | Artifacts, deploy tokens, configs, secrets | Who can alter running code, change policies, or sign releases? | Branch protection, workload identity, artifact integrity, release gates. |

### Two Frequently Overlooked Boundaries

**Horizontal boundary between objects with the same role:** Two students share the `STUDENT` role yet do not share permissions on a submission. A model stating only "auth user → service" easily misleads teams into thinking RBAC is enough. **Resource context** must be shown or BOLA risk recorded separately.

**Boundary of bearer URLs/tokens:** When the server issues a signed URL, permission is delegated to an artifact that **anyone holding the URL** can use during its validity window unless the system enforces additional constraints. This differs from the backend authenticating API calls each time. Drawing client → storage reveals this difference.

## 10. Labeling Data and Security Attributes for Each Flow

A DFD labeled only "JSON," "Data," or "API" lacks sufficient detail for evaluation. Add metadata for critical flows, using an external table if labels are long.

| Attribute | Example `F11: client → storage` | Why It Matters |
| --- | --- | --- |
| **Flow ID** | `F11` | Links threats, requirements, tests, and findings. |
| **Source / target** | User browser → cloud object storage | Identifies both ends and responsibilities. |
| **Data classification** | Exam files may contain personal data | Prioritizes confidentiality and privacy protection. |
| **Identity / authorization** | Signed read URL issued by backend after object verification | Evaluates permission mechanism when backend is no longer inline. |
| **Transport / protocol** | HTTPS to provider | Verifies transit protection, certificates, redirects. |
| **Scope / privilege** | Read-only single object | Prevents overly broad permissions or path traversal. |
| **Lifetime / retention** | Short-lived URL; files retained per policy | Evaluates revocation, logging, data retention period. |
| **Controls / owner** | Signed URL settings, bucket IAM; platform/storage owner | Assigns implementer and verifier. |
| **Evidence** | Integration tests, config snapshot, provider artifact | Proves controls were applied within scope. |
| **Open questions** | Can URL still be used after instructor is revoked? | Captures uncertainties for investigation. |

**Do not record** active tokens, secret values, real personal data, or live access URLs in public DFDs/tickets. Use dummy data and references to properly access-controlled evidence.

### Data Classification Must Align with Objectives

Beyond Confidentiality/Integrity/Availability, consider **authenticity**, **accountability**, **privacy**, **data residency**, and **resilience** depending on context. For example:

- `F1` requires caller authenticity and token protection; `submissionId` may not be secret, yet it must not be treated as proof of authorization.
- `F5` carries owner/class mappings, so **integrity** is critical: tampering with mappings can break authorization.
- `F8` requires **integrity and traceability**, yet if logs contain signed URLs, the audit itself becomes a leakage source.
- `F12` carries exam files; content confidentiality is needed, while availability around submission deadlines can also be a critical requirement.

## 11. Using DFDs to Identify Threat Scenarios

A DFD **does not automatically generate a list of all threats**. It helps ask systematic questions across every process, data store, external entity, flow, and trust boundary.

### STRIDE as a Prompting Method

| STRIDE Category | Question on the DFD | Practical Example |
| --- | --- | --- |
| **S – Spoofing** | Can a user, service, provider, or message source be impersonated? | Gateway trusts client-supplied `X-User-Id` header. |
| **T – Tampering** | Where can data/requests/policies be modified without authorization? | Modifying owner mapping or overwriting a locked submission object. |
| **R – Repudiation** | Is there a lack of ability to prove who did what and when? | Export API creates no audit event linked to a principal. |
| **I – Information Disclosure** | Which flow or store can return unauthorized data? | Signed URL issued for another student's submission. |
| **D – Denial of Service** | Which process/store/provider is prone to resource exhaustion or disruption? | Large uploads exhausting storage quota during exams. |
| **E – Elevation of Privilege** | Which data/role/admin path allows exceeding legitimate privileges? | Student invoking admin export due to missing authorization check. |

Do not mechanically force **every** STRIDE category onto every shape in the DFD. Choose questions fitting the behavior and element type. You may combine **abuse cases**, **PASTA**, **LINDDUN** (privacy risk analysis), or other methods when objectives call for it; clearly state method, scope, assumptions, and coverage.

### Flow-Based Threat Scenario Matrix

| Threat ID | Component/Boundary | Possible Scenario | Affected Objective | What Needs Verification? |
| --- | --- | --- | --- | --- |
| `THR-01` | `F1–F2`, `TB-INET` | Backend trusts client-supplied principal/header. | Authenticity, authorization. | How do gateway and service derive identity from trusted authentication sources? |
| `THR-02` | `P2`, `D1`, `TB-TENANT` | Student B is issued a URL for student A's submission (BOLA). | Confidentiality, privacy. | Object-level authorization across all download paths? |
| `THR-03` | `F6–F7` | Service has permission to issue URLs for all objects unrestricted. | Least privilege, confidentiality. | IAM scope, TTL, and object key validation. |
| `THR-04` | `F9–F12`, `TB-USER-STORAGE` | URL leaks via logs, referer, history, or unintended sharing. | Confidentiality. | TTL, response headers, log redaction, revoke policy. |
| `THR-05` | `D1` | Owner/class mapping is incorrect or modified without authorization. | Integrity, authorization. | DB writes, admin privileges, constraints, auditing. |
| `THR-06` | `F8`, `D2` | Audit missing/untrustworthy, or audit leaks URL/token. | Accountability, confidentiality. | Event coverage, retention, access controls, redaction. |
| `THR-07` | `E4` | Storage outage at exam submission deadline or data cannot recover within RPO. | Availability, integrity. | Provider commitments, backup/restore exercises. |
| `THR-08` | `TB-CI` | Deploy token or pipeline abused, altering production policy. | Integrity, availability. | Least privilege, protected branches, artifact integrity, change audit. |
| `THR-09` | Batch/export job outside current scope | Export path bypasses record-level permission checks. | Confidentiality, privacy. | Route inventory and batch-specific testing. |

**Threat scenario ≠ finding:** a scenario can be a reasonable hypothesis to verify; only when evidence shows conditions violate a requirement is an evidence-backed finding logged. **Threat ≠ risk rating:** one cannot assign "Critical" solely from a STRIDE category name; likelihood, impact, and existing controls must be assessed per risk assessment methodology.

## 12. From DFD to Requirements, Controls, and Evidence

A DFD delivers value when it helps connect **risk scenarios** to **provable security behaviors**.

| Link | Example | Purpose |
| --- | --- | --- |
| **Flow/Boundary** | `F6` across `TB-CLOUD`; `F11` across `TB-USER-STORAGE` | Locates transmission paths and trust transition points. |
| **Risk** | `RISK-SUB-01`: issuing URLs to unauthorized persons | Articulates specific situation and consequence. |
| **Objective** | `OBJ-SUB-01`: only permitted persons view submissions | Defines the outcome to protect. |
| **Requirement** | `REQ-SUB-AUTHZ-01`: every URL-issuance request must check object and principal permissions | Verifiable condition. |
| **Control** | `CTRL-SUB-AUTHZ-01`: check object ownership/teacher assignment before granting access | Preventive measure. |
| **Assessment** | `TC-SUB-02`: student B requests A's file; `TC-SUB-07`: export/preview | Tests happy/negative paths and bypasses. |
| **Evidence** | `EVD-SUB-BUILD-123`: test report and code/config review | Evidence with scope, build, timestamp, method. |
| **Finding/decision** | `FIND-SUB-05` or `DEC-SUB-RELEASE` | Tracks discrepancies and residual risk decisions. |

### Sample Acceptance Criteria for the URL-Issuance Flow

1. If the principal is not authorized for the submission, the API denies and **does not generate a valid URL**.
2. If the principal is authorized, the URL reads only the **exact object**, with TTL and permissions per approved policy.
3. Preview/export/batch endpoints or public storage paths cannot be used to bypass authorization checks.
4. Changes to instructor or tenant assignments take effect as required; behavior of **already-issued** URLs is explicitly specified.
5. Audits reflect user, object, action, timestamp, and decision, without storing active tokens or URLs in unprotected logs.
6. Controls and evidence must match the build, configuration, storage policy, and environment referenced by the claim.

These criteria can go into **security requirements and test cases**. The DFD pinpoints **the exact places to verify**; assessment confirms whether controls pass or fail.

## 13. Spring Boot Example: Fixing the URL-Issuance Flow After Threat Modeling

An initial URL-issuance endpoint might work as follows:

```java
// Illustrative example of missing object-level authorization.
public String getReadUrl(UUID submissionId) {
    Submission submission = submissionRepository.findById(submissionId)
        .orElseThrow(() -> new NotFoundException("Submission not found"));

    return objectStore.createSignedReadUrl(submission.getStorageKey());
}
```

Looking at the Level 2 DFD, one can ask: **When issuing the URL at process `P2.4`, who verified permissions at `P2.3`?** If no check exists at another layer, the snippet above can lead to `THR-02`.

Illustration of improved controls:

```java
// Java pseudocode: principalId must come from a trusted security context.
public String getAuthorizedReadUrl(
        UUID submissionId, UUID authenticatedPrincipalId) {
    Submission submission = submissionRepository.findById(submissionId)
        .orElseThrow(() -> new NotFoundException("Submission not found"));

    boolean isOwner =
        submission.getStudentId().equals(authenticatedPrincipalId);
    boolean canTeachThisClass = teacherAssignmentService
        .canViewSubmission(authenticatedPrincipalId, submission.getClassId());

    if (!isOwner && !canTeachThisClass) {
        auditService.recordDeniedRead(authenticatedPrincipalId, submissionId);
        throw new AccessDeniedException("Submission access denied");
    }

    String url = objectStore.createShortLivedReadOnlyUrl(
        submission.getStorageKey());
    auditService.recordApprovedRead(authenticatedPrincipalId, submissionId);
    return url;
}
```

This is **pseudocode to explain the control**, not a complete production patch. `teacherAssignmentService`, `objectStore`, and `auditService` are hypothetical interfaces. In a real system, additional concerns must be handled:

- **Role and tenant:** treat a user as an instructor only when the role is verified; check matching class, tenant, submission state, and delegation policy. `canViewSubmission` must reflect these conditions.
- **Identity source:** do not obtain `authenticatedPrincipalId` from arbitrary request bodies, paths, or headers; the principal must be set by server-side authentication.
- **Object key/URL scope:** do not use client-supplied arbitrary object keys; restrict to read-only operations, a single object, appropriate TTL, and least-privilege storage IAM.
- **Revocation latency:** already-issued URLs may remain accessible until expiry. If immediate revocation is needed, the design must provide an appropriate mechanism (re-checked proxy, available invalidation, or different requirements).
- **Atomicity and failures:** auditing might fail after a URL is issued, or vice versa. Failure paths and audit obligations must be designed per requirements, possibly using reliable eventing rather than assuming a single synchronous call suffices.
- **Preview/export/admin:** apply the same policy across all file-reading paths. Fixing one method does not prove other paths are correct.
- **Evidence freshness:** staging tests do not automatically confirm production bucket policies or credentials.

### Flow-Linked Test Suite

| Test ID | DFD Scope | Condition | Result to Prove |
| --- | --- | --- | --- |
| `TC-SUB-01` | `F1–F10` | Student A downloads their own submission. | Permitted per policy; receives URL for exact object. |
| `TC-SUB-02` | `P2.3–P2.4`, `TB-TENANT` | Student B uses A's submission ID. | Denied; **no** signed URL issued; no leakage of A's data. |
| `TC-SUB-03` | `F1–F2` | Missing/invalid token. | Request denied, principal cannot be spoofed. |
| `TC-SUB-04` | `P2.3` | Instructor of class A views class B submission. | Denied unless valid delegation exists. |
| `TC-SUB-05` | `P2.3–P2.4` | Revoke instructor assignment and request new URL. | Denied per policy timing; limitations of old URLs documented. |
| `TC-SUB-06` | `F6–F7`, `TB-CLOUD` | Inspect URL IAM/scope/TTL. | URL reads only the permitted object, expires as required. |
| `TC-SUB-07` | Preview, export, batch flows | Attempt unauthorized roles and object IDs across all paths. | No bypass or IDOR on related routes. |
| `TC-SUB-08` | `F8` | Valid and denied requests. | Audit includes actor/object/decision, no sensitive URLs/tokens logged. |
| `TC-SUB-09` | `F11–F12` | Direct storage access outside URL issuance. | Bucket/private policy blocks unauthorized reads. |
| `TC-SUB-10` | Provider and operations | Storage outage at request time. | Application handles errors gracefully, recovery meets RTO/RPO targets. |

Test reports must include **build ID, environment, relevant configuration, dummy test user/role IDs and data, method, results, timestamp, and scope**. If `TC-SUB-02` fails, log a finding and retest after fixing; one cannot conclude "secure" because other cases passed.

## 14. Artifact Package for an Assurance-Ready DFD

A single diagram is rarely enough as evidence. You can organize a **DFD assurance package** consisting of:

| Artifact | Content | Used For |
| --- | --- | --- |
| **Context DFD** | System boundary and external entities. | Identifying data ingress/egress channels, providers, responsibilities. |
| **Level 1/Level 2 DFDs** | Processes, stores, data, trust crossings, and exception paths. | Locating exact places to apply controls/tests. |
| **Element/flow register** | ID, source/target, data type, classification, owner, scope. | Traceability and change impact assessment. |
| **Threat register** | Scenarios, causes, impacts, assumptions, related flows/boundaries. | Risk identification and prioritization. |
| **Risk assessment** | Likelihood, impact, existing controls, uncertainty, risk owner. | Prioritization and treatment decisions. |
| **Requirement/control matrix** | Claims, controls, implementation owners, acceptance criteria. | Designing and assigning verification work. |
| **Assessment evidence** | Tests/reports, code/config reviews, timestamp, build, environment. | Concluding on control effectiveness. |
| **Finding/remediation/decision** | Discrepancies, risk treatment, retest, approvals, residual risk. | Tracking and auditing. |
| **Version/change log** | DFD changes, reviewers, rationale, re-evaluation triggers. | Continuous assurance in the SDLC. |

### Example YAML Metadata for a DFD

This is an **illustrative content structure**, not lesson YAML metadata or a mandatory standard:

```yaml
diagramId: DFD-SUB-DOWNLOAD-01
title: "Student submission download and signed URL"
diagramLevel: 1
service: submission-service
scope:
  environment: production
  release: "<release-build-id>"
  functions:
    - download-submission
    - issue-signed-read-url
  exclusions:
    - grading-engine
ownerRole: submission-service-owner
reviewedAt: "<ISO-8601-timestamp>"
reviewerRoles:
  - application-security-assessor
  - platform-architect

dataElements:
  - id: D1
    kind: data-store
    description: submission metadata database
    classification: restricted-example
  - id: E4
    kind: external-entity
    description: object storage provider

flows:
  - id: F1
    from: E1
    to: P1
    data:
      - bearer-token
      - submission-id
    crossesBoundary: TB-INET
    controlIds:
      - CTRL-TOKEN-VALIDATION
  - id: F11
    from: E1
    to: E4
    data:
      - signed-read-url
    crossesBoundary: TB-USER-STORAGE
    controlIds:
      - CTRL-SIGNED-URL-SCOPE

threatReferences:
  - THR-02
  - THR-04
riskReferences:
  - RISK-SUB-01
requirementReferences:
  - REQ-SUB-AUTHZ-01
assessmentReferences:
  - TC-SUB-02
  - TC-SUB-06
evidenceReferences:
  - EVD-SUB-BUILD-123
openQuestions:
  - "Is there a separate preview/export path issuing URLs?"
  - "How do revoked permissions affect already-issued URLs?"
reassessmentTriggers:
  - "Adding read-access routes or batch exports"
  - "Changing IdP, IAM, storage policy, or URL signing"
  - "Discovering authorization flaws or changing data types"
```

This metadata supports traceability, yet having `controlIds` in a record only shows that a **control is assigned to a flow**; it does not prove the control works. Only an evidence-backed assessment allows an assurance conclusion within the stated scope.

## 15. Threat Modeling Workshop with a DFD

An effective threat modeling session should include representatives from **product/asset owner, architect, backend, platform/IAM, security assessor**, and data-processing/third-party stakeholders when relevant.

### Illustrative 60–90 Minute Agenda

| Phase | Activity | Outcome |
| --- | --- | --- |
| 1. **Scope** | State security objectives, assets, version, use cases, and exclusions. | Scope statement and expected claims. |
| 2. **Walk the flow** | Trace login, download, signed URL, and cross-permission cases. | Context + Level 1 DFD and missing flows. |
| 3. **Mark boundaries** | Identify where principal, privilege, tenant, or service/provider changes. | Trust boundaries with rationale. |
| 4. **Elicit threats** | STRIDE, abuse cases, and questions at each critical boundary/flow. | Threat scenarios with IDs. |
| 5. **Review controls** | Distinguish existing, planned, and unverified controls. | Control mapping and gaps. |
| 6. **Assign follow-up** | Risk owner, risk assessment, required tests/evidence, due dates. | Risk/assurance backlog with assigned owners. |

Do not try to turn the workshop into an immediate pentest. If participants debate "Does the API use gateway auth or not?", record a **verification action**: who will inspect code/IaC, what artifact is needed, and the update milestone. Outputs must reflect **unknowns** rather than false certainty.

### Questions a Facilitator Can Use

- **Who** is the data source, and which fields of the request can they control?
- **Which data** is confidential, requires integrity, or must be available by a deadline?
- **Where** is identity authenticated, resource-level authorization checked, and privilege escalation logged?
- **Which flows** go directly to third parties or bypass the backend?
- **What** happens if requests are repeated, arrive out of order, time out, replay, or lack authorization?
- **Who** can alter configs, secrets, owner mappings, or running code?
- **If a control fails**, what evidence helps detect and verify the consequences?
- **Upon release**, which assumptions and evidence could become invalid?

## 16. DFDs in Continuous Development and Operations

A DFD abandoned after early design quickly diverges from reality. **Continuous security assurance** requires a change-impact assessment mechanism.

| Timing | DFD Action | Evidence/Output |
| --- | --- | --- |
| Feature design | Draw scope, actors, data classification, trust boundaries, and flows. | Initial DFD, threat backlog, security requirements. |
| Architecture review | Verify assumptions regarding IdP, storage, service accounts, and boundaries. | Architecture review, open questions, owners. |
| Pull request | Check for new endpoints, data flows, permissions, or stores. | Change impact record, DFD diff if needed. |
| CI/security testing | Run tests linked to affected flows/controls; store artifacts. | Test reports, scan/review findings tied to build. |
| Release gate | Does the DFD accurately describe the release, key risks, and sufficient evidence? | Scoped approval, remediation/retest, residual risk. |
| Production | Detect drift, provider changes, IAM/permission changes, incidents. | Operational evidence, reassessment records. |
| Periodic audit | Reconcile DFD against current route inventory/config, check hidden flows. | DFD review and updated controls/evidence. |

### Triggers to Update the DFD and Re-assess Threats

- Adding `/export` APIs, webhooks, batch jobs, previews, signed URLs, CDNs, or direct download paths.
- Changing roles, tenants, instructor–class associations, IdP, token claims, or authentication/authorization architecture.
- Moving data to a different provider/region, changing object storage policies, secret managers, service accounts, or network segmentation.
- Collecting additional personal data, increasing retention periods, or using data for new processing purposes.
- Incidents, BOLA/IDOR findings, config drift, or newly applicable vulnerability advisories.
- Adding admin tools, customer support data access, analytics pipelines, or asynchronous data paths.
- Changes to build/deploy systems with privileges to manipulate secrets or production.

**Not every change requires redrawing the entire system.** Identify which flows/boundaries are affected, update relevant diagram levels, risk scenarios, controls, acceptance criteria, and evidence. Also check **level balancing** so the Context DFD does not become stale.

## 17. Common Mistakes When Using DFDs for Security

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Drawing only "Frontend → Backend → Database" | Omits IdP, secrets, providers, direct downloads, admin/batch. | Walk through use cases and list actual inbound/outbound flows. |
| Omitting **trust boundaries** | Unclear where identity/permissions must be checked or transit protected. | Mark network, tenant, privilege, provider, and IAM boundaries. |
| Treating everything "internal" as trusted | Easily overlooks lateral movement, header spoofing, compromised service accounts. | Verify every handoff of authority/identity, including service-to-service. |
| Labeling flows simply as "Data" | Fails to distinguish tokens, PII, signed URLs, critical metadata. | Specify data type, direction, permissions, source, and target. |
| Omitting the client → storage path | Misses data bypassing the backend and URL permission duration. | Draw direct access, expiry, provider policy, and URL leakage scenarios. |
| Drawing only the happy path | Ignores errors, retries, batches, admin, logout, revoked permissions. | Review exception/abuse cases and critical alternative paths. |
| Confusing API authentication with object authorization | Valid accounts can view other accounts' data. | Show principal and object policies; write negative tests. |
| Marking "AES/TLS/IAM" and concluding secure | Control implementation/operation has not been verified. | Attach assessments, build/config evidence, and limitations. |
| Putting everything in one giant diagram | Reviewers cannot follow flows or risk points. | Use Context, Level 1, and Level 2 per objective. |
| DFD lacks owner/version | Old evidence gets reused for new releases. | Add ID, scope, commit/release reference, review date, and triggers. |
| Treating every DFD threat as a finding | Inflates issues or logs unsubstantiated conclusions. | Record scenarios to verify; finalize findings only against criteria and evidence. |
| Turning the DFD into a document containing secrets | Creates an additional leakage surface. | Use placeholders, reference access-controlled artifacts. |

## 18. Practice: From Diagram to Threats and Tests

### Scenario A – Overlooked Export Endpoint

After the workshop, the backend adds `POST /api/submissions/export`, allowing instructors to export all submissions in a class. The Level 1 DFD currently describes only single-submission download flows.

**Question:** What needs to be updated?

**Guided answer:** Add the export path to processes and flows returning data/batch artifacts or object storage. Draw trust boundaries, check class and tenant authorization, exported data scope, post-export read permissions, retention, temporary storage location, and logging. Create a risk scenario for bulk extraction, test a class A instructor exporting class B, and update release evidence.

### Scenario B – Valid JWT but Wrong Resource

Student B has a valid token and calls `GET /api/submissions/{id}/file` with A's ID. The gateway successfully verifies the signature and the service returns a signed URL.

**Question:** What is wrong in the threat model?

**Guided answer:** A valid token proves only part of **authentication**, not **per-submission authorization**. At the authorization process, there must be a principal–object–policy check; open a finding if evidence confirms a missing control, add negative tests, and verify no unauthorized URL is issued.

### Scenario C – Private Storage but Signed URL Leaks in Logs

The app uses a private bucket. A successful request logs the full signed URL to a centralized log accessible by multiple teams.

**Question:** Does the threat still exist?

**Guided answer:** Yes. A read-authorized URL within its validity window can be used by unauthorized persons. The DFD needs to depict `F9–F12` along with the log sink (data store) or a separate log flow; evaluate log read permissions, redaction, TTL, revocation mechanisms, and access trails.

### Scenario D – Provider Changes Region

The storage provider moves the storage region for student data. Spring Boot code does not change.

**Question:** Does the DFD need to be revisited?

**Guided answer:** Potentially yes. Although application topology is nearly unchanged, the **data flow boundary and assumptions about where data is processed** have changed. Update metadata on region, processors, data protection obligations, contracts, and appropriate evidence; re-evaluate risk if the change is material.

### Scenario E – Green Test Suite Missing Direct Access URL

API test `TC-SUB-02` returns `403` for student B; however, object storage has another public access path. The assessor declares the objective met.

**Question:** Why is the conclusion insufficient?

**Guided answer:** The API test covers only one path; the DFD shows an additional flow to the data store/provider. Storage policy, public access, URL scope, and direct access paths must be inspected. One control may pass in scope while the overall security objective remains unproven.

### Scenario F – Control Relocated After Release

The platform team moves token verification from the gateway to the service to simplify deployment, without updating the DFD or tests.

**Question:** What needs to be reviewed?

**Guided answer:** Update the responsible process, new flows/trust boundaries, principal source, issuer/audience validation, behavior on missing/invalid tokens, logs, configuration, and negative tests. Evidence from the old build does not automatically prove the new release has the same effectiveness.

## 19. DFD Checklist for Security Assurance

Before including a DFD in a security assessment package, verify:

1. **Scope:** Are the system, feature, version, environment, timeframe, and exclusions clear?
2. **Actors:** Are users, admins, service accounts, IdP, external/providers, and critical fourth parties included?
3. **Processes:** Are authentication, authorization, data processing, signing/temporary delegation, and auditing shown where needed?
4. **Stores:** Are metadata, object storage, queues, caches, logs, and critical secret stores modeled accurately?
5. **Flows:** Do arrows have directions and **specific data names**; are request/response, direct access, and async/batch considered?
6. **Boundaries:** Are shifts in privilege, tenant, identity source, ownership, and provider clearly marked?
7. **Classification:** Are sensitive data, tokens, key references, object IDs, and retention noted at an appropriate level?
8. **Threats:** Do abuse/bypass scenarios have IDs and link to the right flows/processes/boundaries?
9. **Risk assessment:** Are likelihood/impact, existing controls, uncertainty, and risk owners determined per methodology?
10. **Requirements:** Does each significant threat have a security requirement, expected control, and verifiable acceptance criteria?
11. **Evidence:** Are tests, reviews, and audit/config snapshots tied to the right build/environment without confusing "control exists" with "control effective"?
12. **Findings:** Do discovered issues have owners, remediation, retests, and residual risk decisions?
13. **Level balancing:** Are context and decomposed levels consistent on inbound/outbound flows and external interfaces?
14. **Ownership:** Does the DFD have an owner, reviewers, version, assumptions, and review cadence?
15. **Change triggers:** Is there a mechanism to update upon adding APIs, changing IAM, storage providers, data categories, incidents, or releases?

**Learning conclusion:** DFDs help teams see **which data crosses which boundaries** so they can ask the right security questions. In security assurance, the diagram's value lies in **traceability from data flows to risks, requirements, controls, assessments, evidence, and remediation decisions**. Diagrams must be verified against real implementations and updated as the system evolves.

### Reference Guidance

- **OWASP Threat Modeling Cheat Sheet:** guidance on defining system models, threat identification, and controls; useful as a reference for threat modeling workshops.
- **OWASP Application Security Verification Standard (ASVS):** set of application security verification requirements, helping translate risk scenarios into acceptance criteria.
- **OWASP Web Security Testing Guide:** testing methods for authorization, sessions, configuration, and related data paths.
- **Microsoft STRIDE threat modeling:** categorization of questions covering spoofing, tampering, repudiation, information disclosure, denial of service, and elevation of privilege.
- **NIST SP 800-30:** guidance on risk assessment, identifying threats, vulnerabilities, likelihood, impact, and uncertainty.
- **NIST SP 800-53 and SP 800-53A:** security/privacy controls and effectiveness assessment methods.
- **NIST SP 800-154 (draft):** reference on data-centric threat modeling; note its draft status when citing.

When using these documents for formal assessments, check **versions, scope, and applicable requirements**. The IDs, architectures, and examples in this lesson are learning models; they do not validate the security posture of any specific production system without actual evidence.
