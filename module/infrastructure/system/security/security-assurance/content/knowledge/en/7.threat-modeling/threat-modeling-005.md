# STRIDE in Threat Modeling and Security Assurance

## 1. What Problem Does STRIDE Solve?

When assessing a system's security, asking "Do we have HTTPS, login, a firewall, and security testing?" is not enough. You need to know **which components and data flows an attacker or incident could exploit to violate security objectives**. Relying only on lists of known vulnerabilities can cause development teams to miss flaws specific to business logic, access permissions, and trust boundaries.

**Threat modeling** is the activity of describing the system, assets to protect, assumptions, and potential attack paths; from there, identifying risks, choosing controls, and determining what needs verification. **STRIDE** is a method that categorizes threats into six groups so assessors can ask systematic questions:

| Letter | Threat Category | Core Question | Property Potentially Violated |
| :---: | --- | --- | --- |
| **S** | **Spoofing** | Can an actor impersonate another user, service, or system? | Authentication / identity authenticity. |
| **T** | **Tampering** | Can data, commands, configurations, or states be improperly altered? | Integrity. |
| **R** | **Repudiation** | Can a principal deny an action due to lack of trustworthy traces? | Accountability / traceability. |
| **I** | **Information Disclosure** | Can information be accessed by or leaked to unauthorized principals? | Confidentiality. |
| **D** | **Denial of Service** | Can the service be prevented from meeting legitimate demand? | Availability. |
| **E** | **Elevation of Privilege** | Can a principal perform actions exceeding granted permissions? | Authorization / privilege enforcement. |

STRIDE is used to **elicit and organize threat hypotheses**, not as an automated tool proving vulnerabilities exist. A STRIDE item is only considered a confirmed issue when backed by corresponding evidence; beforehand it may be a **scenario needing analysis or testing**.

In the **SECURITY_SECURITY_ASSURANCE** module, the goal is to build an evidence-backed assessment method showing the system meets security objectives—from risks, requirements, and controls through testing, auditing, and remediation. STRIDE helps produce the **verification question set** for a continuous assurance program: knowing what to protect, what to prevent, why controls were selected, and what evidence shows they remain effective.

### STRIDE Is Not the CIA Triad

CIA consists of Confidentiality, Integrity, and Availability; STRIDE adds perspectives on **identity, repudiation, and privilege** to uncover causes of security property failures. STRIDE categories can overlap: an identity spoofing event (S) can lead to privilege escalation (E), information disclosure (I), or data tampering (T). Applying multiple labels to one scenario is normal, provided the **attack path and consequences** are clearly described.

## 2. Preparing a System Model Before Asking STRIDE Questions

STRIDE is more effective when participants examine a **concrete system model** together rather than naming technologies and guessing vulnerabilities. A simple model commonly uses a **Data Flow Diagram (DFD)**.

Elements of interest:

| Element | Meaning | Example |
| --- | --- | --- |
| **External entity** | User or system interacting with the analyzed system from outside its scope of control. | SaaS user, partner, Identity Provider. |
| **Process** | Component executing processing and business decisions. | API Gateway, Invoice Service, Notification Worker. |
| **Data flow** | Information or commands transmitted between components. | HTTP request, event on message broker, query result. |
| **Data store** | Place where data or state is stored. | PostgreSQL, object storage, log store, cache. |
| **Trust boundary** | Boundary where trust levels or control authority change. | Internet → Gateway; Gateway → Service; tenant A → tenant B's data. |

**Trust boundaries matter more than whether components sit on the same network.** For example, even if the API Gateway and Invoice Service run in the same Kubernetes cluster, the service should not implicitly trust a client-supplied tenant header simply because the request passed through the gateway. Service accounts, gateways, message brokers, and applications have different identity models, permissions, and compromise likelihoods.

### 2.1. Identifying Assets, Requirements, and Assumptions

Before drawing the DFD, the team should define:

1. **Critical assets and data:** invoices, customer records, API keys, tokens, payment statuses, logs, backups.
2. **Security requirements:** e.g., only authorized principals belonging to the matching tenant can read invoices; invoice edits must leave a traceable trail; transaction APIs must meet SLOs.
3. **Roles and identities:** users, admins, service accounts, identity providers, and actual granted permissions.
4. **Analysis scope:** version, in-scope/out-of-scope components, environments, partners, access paths, and assessment timing.
5. **Assumptions to verify:** whether the gateway enforces authentication, broker ACLs, shared credentials across systems, synchronous vs. background processing.

If an assumption lacks evidence, mark it **unverified** rather than presenting it as a known fact.

### 2.2. DFD Example: Multi-Tenant Invoicing Platform

Suppose a SaaS platform allows users from multiple companies to log in, read invoices, export reports, and receive notifications. Simplified model:

~~~mermaid
flowchart LR
    U["User / Internet"] -->|HTTPS: token + invoice ID| G["API Gateway"]
    IDP["Identity Provider"] -->|Keys / identity metadata| G
    G -->|Authenticated request| A["Invoice Service"]
    A -->|SQL query| DB[("Invoice Database")]
    A -->|Invoice-export event| MQ[("Message Broker")]
    MQ --> W["Export Worker"]
    W --> OBJ[("Object Storage")]
    A --> LOG[("Audit / Observability")]
    W --> LOG
    W -->|Download link / notification| U
~~~

**Trust boundaries to mark during the review session:**

- **B1 – User ↔ Gateway:** inputs and tokens from the Internet are untrusted until authenticated, validated, and permission-bound.
- **B2 – Gateway ↔ Invoice Service:** identity/tenant info passes through another component; the service must verify trusted context and enforce object-level permissions.
- **B3 – Service ↔ Database:** the service account has read/write privileges; queries, tenant scope, and data modification capabilities must be controlled.
- **B4 – Service ↔ Broker ↔ Worker:** messages could be replayed, modified, spoofed in origin, duplicated, or processed by an over-privileged account.
- **B5 – Worker ↔ Object Storage ↔ Recipient:** export files may contain sensitive data; control download permissions, link expiration, resharing risks, and logs.
- **B6 – Application ↔ Logging/Monitoring:** logs could expose tokens, customer data, or be edited/deleted; alerting systems also need protection.

The diagram above is **illustrative only**. In a real system, update it to reflect exact Gateway/IdP authentication flows, flow directions, auxiliary APIs, caches, backups, admin paths, and third-party integrations. An omitted data path is a blind spot in the threat model.

## 3. Applying STRIDE to DFD Elements

A common technique is **STRIDE-per-element**: checking relevant threat categories against each element on the diagram. The following table is a **review guide**, not a rule excluding other categories:

| Element | Categories Commonly Checked | Practical Questions |
| --- | --- | --- |
| **External entity** | S, R (others can be added by context) | Can identity be spoofed or a performed action repudiated? |
| **Process** | S, T, R, I, D, E | Can identity be misidentified, state altered, audit missing, data leaked, service overloaded, or privileges exceeded? |
| **Data flow** | T, I, D; also check S/R if sender identity and origin matter | Can data be modified, exposed, or blocked; is the sender authenticated? |
| **Data store** | T, I, D; add S/R/E when accounts or admin actions exist | Can data be altered, read, deleted, or made inaccessible? |
| **Trust boundary** | Review all categories per boundary-crossing flow and mechanism | What is being trusted as data or authority crosses the boundary? |

For example, the **invoice export flow** requires reviewing S (spoofing worker execution account), T (altering invoice ID in event), R (unable to identify who requested export), I (file leakage), D (queue backlog), and E (worker reading data across all tenants). A single flow can involve multiple threat types; do not assign only one label per DFD arrow.

## 4. End-to-End STRIDE Practice Workflow

### Step 1 — Define Security Objectives and Scope

Specify the **system/version**, critical assets, legitimate users, environments, critical business flows, obligations to satisfy, and out-of-scope parts. Prioritize high-consequence flows such as reading customer data, payments, account administration, and recovery.

### Step 2 — Draw the DFD with Trust Boundaries

Describe processing components, stores, actors, and every flow carrying data/commands. For each flow, answer: who sends, who receives, protocol, what data, which identity, what controls are in place, and who owns the component? Also check **alternative paths** like admin APIs, batch jobs, webhooks, file exports, backups, and operational access.

### Step 3 — Iterate Over Elements and STRIDE

Ask specific questions per path, avoiding generic labels like "system can be hacked." Write each threat as **condition → behavior/event → affected asset → consequence**.

### Step 4 — Map Existing Controls and Gaps

For each threat, identify **preventive, detective, containment, and recovery** measures. Record status as **present and verified**, **present but unverified**, or **planned**. Do not mark "addressed" simply because the architecture includes a tool name.

### Step 5 — Assess Risk and Prioritize

Analyze **impact** on data, users, business operations, and obligations; analyze **likelihood** based on conditions, exposure, and evidence. Use organizationally approved scales/rubrics; avoid treating STRIDE categories or CVSS scores as business risk scores. Examine risk before and after controls within the specific scope.

### Step 6 — Assign Ownership, Remediate, and Verify

Link threat IDs to **control owner**, implementer, tester, risk owner, and due date. Convert threats into **testable security requirements**, e.g., "every invoice query must check the principal's tenant server-side." After fixing, **retest** on the relevant version and scope.

### Step 7 — Maintain the Model Through Changes

Update DFDs and conclusions when new APIs, new data, IdP changes, new partner integrations, service account privilege changes, or incidents occur. Threat modeling is not just a pre-project workshop; it is a **continuous input to security assurance**.

~~~mermaid
flowchart TD
    A["Objectives, assets, scope"] --> B["DFD + trust boundaries"]
    B --> C["Identify S / T / R / I / D / E"]
    C --> D["Risk scenarios + Impact / Likelihood"]
    D --> E["Security requirements + controls"]
    E --> F["Testing / Audit / Evidence"]
    F --> G{"Claim has sufficient evidence?"}
    G -- "Not yet" --> H["Findings, remediation, retest"]
    H --> F
    G -- "Sufficient in scope" --> I["Residual risk conclusion + decision"]
    I --> J["Monitor changes, re-evaluate"]
    J --> B
~~~

## 5. S — Spoofing: Impersonating Identity

**Spoofing** occurs when an attacker or untrusted component causes the system to **misidentify the identity** of a communicating principal or system.

### Discovery Questions

- Can a client self-assert user/tenant via headers, cookies, or request fields without an authenticated source?
- Are tokens verified for signature, issuer, audience, expiry, and token type per trust contract?
- Can Service A impersonate Service B in internal calls or event publishing?
- Are service accounts, API keys, admin identities, and break-glass accounts managed and scope-checked commensurately?
- Is the relationship between a user account and tenant confirmed from a trusted source?

### Illustrative Scenario

Invoice Service accepts a client-sent header `X-Tenant-Id` and uses it to select data, even though the token identity is not bound to that tenant. A client can **spoof tenant context** when calling the API.

### Appropriate Controls

- Authentication based on trusted identities, full token validation, and credential lifecycle management.
- Service-to-service authentication where needed, binding service identity to granted permissions.
- Distrust client-supplied identity headers; establish and protect identity context across trust boundaries.
- MFA and privileged account lifecycle management appropriate to the scenario.
- Key and secret management, preventing credential reuse, handling revocation and rotation.

### Assurance Evidence

Tests with bad token signatures, wrong issuer/audience, expired tokens, and unauthorized accounts; tests where a tenant A user sends tenant B's ID or header; review of identity propagation between gateway and service; current identity provider configuration and exception list.

**Common pitfall:** successful authentication only tells "who is requesting" under that mechanism; it **does not prove the actor is authorized** to perform every action. Unauthorized data access scenarios must also be checked under E and I.

## 6. T — Tampering: Unauthorized Modification

**Tampering** is the ability to alter data, configuration, commands, or state **contrary to permitted rules**, in transit, at rest, or during processing.

### Discovery Questions

- Can a client edit price fields, tenant IDs, approval states, or amounts without server-side validation?
- Can event contents in a message broker be modified or old events replayed causing invalid state changes?
- Can build outputs, IaC configs, deployment scripts, logs, or backup data be altered?
- Are there rules preventing lost updates under concurrency, duplicate processing, and checking integrity?

### Illustrative Scenario

An invoice-creation event carries `amount` and `tenantId` from an unverified source. The worker consumes the event and saves it directly without cross-checking the original transaction state. The result could be an invoice with the wrong amount or wrong tenant.

### Appropriate Controls

- Server-side validation of input data, business rules, and authorization.
- Message integrity and origin protection suited to the environment (channel authentication, broker ACLs, signatures/MACs where the threat model requires).
- Idempotency keys, versioning/optimistic locking, or mechanisms preventing duplicate writes and lost updates as appropriate.
- Protecting build/deploy pipelines, configuration modification rights, and audit trails.
- Critical data reconciliation, integrity checks at receipt and post-recovery.

### Assurance Evidence

Negative tests with invalid amounts, invalid events, replays, and concurrent updates; schema and calculation rule reviews; data modification permission checks, actual broker configuration; source-to-target data reconciliation. Evidence must trace from **prohibited behavior** to rejection or safe handling.

**Common pitfall:** encryption aimed only at content confidentiality does not automatically guarantee integrity in all configurations. Choose protocols and mechanisms providing proper protection while still verifying business semantics of data.

## 7. R — Repudiation: Denying Actions

**Repudiation** refers to a principal's ability to deny an action because the system **lacks sufficiently trustworthy evidence attributing the action to the principal or processing chain**.

### Discovery Questions

- When a user exports an invoice list or an admin changes permissions, is there a record of who acted, when, and on which resource?
- Can requests, events, workers, and processing results be linked via correlation IDs?
- Are logs at risk of being edited/deleted by the very account under investigation?
- Are clocks synchronized across services; is the retention policy sufficient for audit and investigation?
- Is audit data protected against exposing secrets and unnecessary personal data?

### Illustrative Scenario

A worker exports an invoice file to object storage, but the log only records "Export completed," omitting user/service principal, tenant, job ID, or timestamp linking back to the original request. When the file is leaked, it is very hard to prove who requested the export and how the chain executed.

### Appropriate Controls

- Audit logging for security- and business-sensitive actions, including trusted actor, action, resource, result, timestamp, and correlation ID.
- Protecting logs from unauthorized modification/deletion; managing access rights, retention, time synchronization, and log-loss detection.
- Tracing asynchronous chains from request through broker to worker.
- For high evidentiary assurance requirements, consider digital signatures, timestamps, or dedicated evidence mechanisms; do not automatically treat application logs as legally non-repudiable proof.

### Assurance Evidence

Testing successful, denied, and mid-flight failed export flows; verifying logs can correlate actors to resources and jobs; testing log write/delete permissions, retention, and retrieval during investigations. Independent assessment must distinguish **having logs** from **logs with sufficient provenance and integrity to support conclusions**.

**Common pitfall:** logging does not guarantee absolute *non-repudiation*. An unprotected log entry, wrong identity source, or incomplete evidence chain can still be disputed.

## 8. I — Information Disclosure: Exposing Information

**Information Disclosure** occurs when sensitive information is displayed, retrieved, or transmitted to a principal **without authorization or permitted purpose**.

### Discovery Questions

- Can an API return another tenant's data if an object ID is known or guessed?
- Do error responses reveal stack traces, SQL queries, tokens, secrets, config details, or others' identifiers?
- Is sensitive data written into logs, URLs, caches, test copies, object storage, or monitoring dashboards?
- Can export download links be shared, accessed after permissions end, or remain valid too long?
- Do result lists, searches, and statistics reveal data via inference or combining sources?

### Illustrative Scenario

An export file is placed in a publicly accessible bucket, or a download link lacks authorization checks and has an overly long expiration. Anyone holding the link outside the tenant can still read the invoices.

### Appropriate Controls

- Object-level authorization at services and data access points, least privilege, tenant isolation.
- Encryption in transit/at rest and proper key management; access control is the primary required layer, not replaced by encryption.
- Data classification, limiting returned fields, minimization, masking/pseudonymization where appropriate.
- Blocking public access outside policy, scoped/time-limited file download rights; protecting secrets, logs, caches, and non-production environments.
- Checking data lineage and export, backup, analytics, and error-handling flows.

### Assurance Evidence

Cross-tenant access tests, export file read permissions, actual environment bucket policy checks, scanning logs/test datasets for sensitive data, API response reviews, and permission expiration checks. Tie evidence to each data path; a passing read-API test does not prove export or backup paths are safe.

**Common pitfall:** having bucket access does not mean a user is authorized to view all data inside. Authorization at each layer must uphold the same policy.

## 9. D — Denial of Service: Disrupting Service Availability

**Denial of Service** is the ability to render a service or resource **unable to serve legitimate requests**; causes may include malicious traffic, business-feature abuse, system bugs, or exhausted dependencies.

### Discovery Questions

- Are there search/export endpoints consuming unbounded CPU, memory, database connections, or queues?
- Can a normal user trigger a large task that starves other tenants' services?
- Do retries have limits, backoff, jitter, and idempotency? When a downstream service fails, can a retry storm occur?
- Does one stalled worker cause a queue backlog affecting other critical tasks?
- Are there single points of failure in databases, DNS, IAM, brokers, cloud regions, or emergency operational access?

### Illustrative Scenario

The export API allows report requests over millions of invoices with no limit on size, duration, or concurrent jobs. One legitimate account can submit many requests, exhausting database connections and causing invoice creation/read APIs for other tenants to time out.

### Appropriate Controls

- Rate limiting, per-tenant/principal quotas, query limits, pagination, deadlines, and resource budgets.
- Resource isolation, dedicated queues for heavy tasks, concurrency controls, backpressure, and load shedding.
- Timeouts, circuit breakers, bounded retries, and idempotency for necessary operations.
- Transaction-level SLI/SLO observability, backlog alerts, connection pool monitoring, and error budgets.
- Redundancy, incident response plans, and recovery drills aligned to BIA/RTO/RPO.

### Assurance Evidence

Authorized load/stress tests with representative workloads; measuring legitimate-user completion rates, latency, recovery time, cross-tenant impact, and false positives from rate limiting. Failover and restore drill results demonstrating bounded impact within tested scenarios.

**Common pitfall:** an API returning HTTP 200 or a server staying up does not prove business transactions meet deadlines. Availability objectives must be defined with appropriate SLIs/SLOs.

## 10. E — Elevation of Privilege: Exceeding Granted Authority

**Elevation of Privilege** occurs when a principal can perform actions **beyond granted permissions**, including crossing roles, tenants, resources, or service components.

### Discovery Questions

- Can a user change `userId`, `tenantId`, `invoiceId`, or `role` in a request to act on someone else's behalf?
- Can admin endpoints be invoked or permission checks bypassed via REST, GraphQL, background jobs, or queues?
- Are service permissions overly broad: a worker reading all tenants when it only needs to handle one specific job?
- Are there direct service call paths or gateway identity changes that are not re-verified?
- When using delegated/service tokens, are permissions/claims validated and scoped to the intended purpose?

### Illustrative Scenario

The invoice-edit API checks only that the user is logged in, then reads `invoiceId` and `tenantId` from the request body. A tenant A user sends tenant B's `invoiceId` and updates invoice B's status: this is **Broken Object Level Authorization (BOLA/IDOR)** and can result in **object-level privilege escalation**, while also causing **tampering**.

### Appropriate Controls

- Server-side authorization on **every sensitive operation and object**, defaulting to deny when info/permissions are missing.
- Binding resources to principal/tenant from a trusted context using RBAC/ABAC or an appropriate policy model.
- Separating admin, service, and read/write/export privileges; granting least privilege and conducting periodic reviews.
- Separation of duties, controls on dangerous operations, protecting emergency flows, and governing *delegation* per policy.
- Testing bypass paths outside the main API route, including batches, webhooks, and asynchronous workers.

### Assurance Evidence

Approved role- and tenant-based permission matrices, integration/negative tests across all operational paths in scope, code reviews of authorization decision points, service account permission inspections, and deployment configuration evidence. Tests must cover **both permitted and denied cases**, not only success cases.

**Common pitfall:** a user holding a valid token is not necessarily permitted to modify a specific invoice. Distinguishing **authentication** (who) from **authorization** (what actions on which resources) supports accurate assessment.

## 11. STRIDE Table for a Sample System

This table illustrates how to turn questions into concrete scenarios and assurance tasks. Threat IDs are for example use only, not real system scan findings.

| ID | Type | Scenario in Invoice SaaS | Security Requirement / Control | Required Evidence |
| --- | --- | --- | --- | --- |
| **TH-S-01** | S | Client sends forged tenant via header and service trusts it. | Tenant context derived from verified identity; client-controlled headers grant no permissions. | Negative tests altering headers/claims; gateway and service review. |
| **TH-T-02** | T | Export event is altered in invoice ID or tenant causing wrong worker processing. | Event origin authentication, permission/context check, validation, and idempotency. | Tests with wrong origin, wrong tenant, replayed events; broker ACLs. |
| **TH-R-03** | R | Cannot trace who requested export after worker finishes. | Audit trail across request–job–worker, protected logs. | Correlation test, sample logs, delete/edit permission tests. |
| **TH-I-04** | I | Tenant A's export file downloaded by tenant B user. | Object authorization, scoped/expiring download rights, private bucket. | Negative download tests, storage configuration, and logs. |
| **TH-D-05** | D | Numerous exports clog database, causing timeouts across tenants. | Quotas, queue/concurrency limits, isolation, and monitoring. | Load tests, SLI results, and per-tenant backlog metrics. |
| **TH-E-06** | E | Read-only user calls invoice-edit API due to missing object-level authorization. | AuthZ per action and object; least privilege. | Read-only user edit attempt test; permission matrix and code review. |

**Note on prioritization:** IDs `TH-I-04` and `TH-E-06` do not automatically carry the same risk level. Severity depends on data types, object counts, exploit prerequisites, active controls, scope, and business consequences.

## 12. From Threat to Testable Security Requirement

A threat model delivers value when outcomes become **measurable control requirements** and **appropriate tests**. Each row in the threat register should have a traceability path:

**Threat → Security objective → Security requirement → Control → Verification → Evidence → Residual risk / Decision.**

Example for TH-I-04:

**Threat:** a non-tenant user downloads an export file.

**Objective:** only authorized users may view invoice data belonging to the corresponding tenant.

**Verifiable requirement:** "For every export file in scope, the user must be authenticated; prior to granting download access, the service verifies tenant, access rights, status, and permitted timeframe. Every unauthorized request is denied per policy without disclosing file contents."

**Controls:** authorization at link-creation endpoint and/or file-serving point; non-public object storage; time-limited access; download event logging; sharing controls.

**Tests and evidence:**

1. Tenant A creates file A and can download it under permitted conditions.
2. Tenant B cannot download file A even if knowing the URL or object ID.
3. Accounts lacking export permissions cannot create/download files; expired or revoked tokens grant no access.
4. Download paths via worker, CDN, or direct storage cannot bypass policy.
5. Production configuration, data paths, and verification evidence matching the deployed build.

Either HTTP 403 or 404 may be chosen per API policy; the critical criterion is **not granting data and not creating additional leakage**, rather than hardcoding one status code across all products.

### Java/Spring Security Testing Example

For an API using Spring Security Resource Server, an **integration test** can verify that a tenant A context cannot read an invoice belonging to tenant B. The snippet below illustrates the **authorization** portion when `MockMvc` is configured with Spring Security Test and the test dataset contains tenant B's invoice:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class InvoiceAuthorizationTest {

    @Autowired
    private MockMvc mvc;

    @Test
    void tenantACannotReadTenantBInvoice() throws Exception {
        mvc.perform(get("/api/invoices/{id}", "invoice-of-tenant-b")
                .with(jwt().jwt(token -> token.claim("tenant_id", "tenant-a"))))
            .andExpect(status().isForbidden());
    }
}
~~~

In the example, the design assumes returning **403** when an authenticated principal lacks permission; products choosing **404** to avoid disclosing resource existence should adjust the assertion accordingly. Imports, test fixtures, principal authorities, and test configuration must match the real system. In particular, Spring Security Test's `jwt()` helper **creates a mocked authentication**, so this test **does not prove** JWT signature, issuer, audience, or expiry validation works. Additional tests at the authentication boundary with real or test-signed tokens are needed to support Spoofing claims.

**One test case does not replace test coverage.** Evidence must tie tests to the endpoint inventory, read/write/export operations, roles, tenants, versions, and environments in scope.

## 13. Risk Assessment After Threat Identification

STRIDE **does not automatically provide likelihood, impact, or acceptable risk levels**. Once scenarios are identified, the team must apply the organization's risk assessment method:

1. **Impact:** if the scenario occurs, what are the consequences for confidentiality, integrity, availability, customers, finances, obligations, and operations?
2. **Likelihood:** what conditions are needed, exposure level, exploitability, precedent, and what do control evidence items indicate about probability/frequency?
3. **Inherent risk:** risk level assuming selected controls are absent, if required by the organization's methodology.
4. **Current residual risk:** remaining risk factoring in **deployed controls backed by appropriate evidence**.
5. **Target residual risk:** estimated level after planned improvements, clearly marked **not yet achieved** until retest.
6. **Decision:** authorized person treats/accepts residual risk per policy; record deadline, scope, and review conditions.

For example, `TH-I-04` may have **high impact** due to exposing commercial info, yet likelihood differs when files are public, when links are time-limited, or when object authorization is enforced. Assessments must rest on **actual mechanisms**, not reducing scores simply because "there is a WAF."

### Do Not Count Threats as Risk Level

Ten minor scenarios are not necessarily more serious than one scenario capable of disrupting the entire service or leaking sensitive data broadly. Threat counts are useful to track **analysis coverage**, while investment and remediation decisions rely on **risk, mandatory requirements, and business impact**.

## 14. Auditable Threat Model Records

If a threat model lives only in diagram images and meetings, auditors struggle to tell which assumptions have been addressed. Link **threat ID**, owner, control, test, and status to system versions.

Example of an **illustrative** YAML artifact, not lesson metadata or a mandatory format:

~~~yaml
threat_id: TH-I-04
category: Information Disclosure
title: Cross-tenant export file download
scope:
  system: invoice-saas
  release: "2.8"
  environment: production
  components:
    - Export API
    - Export Worker
    - Object Storage
  trust_boundaries:
    - External client to API
    - Worker to object storage
scenario: >
  A principal from tenant B attempts to download
  an export owned by tenant A.
security_objective: Only authorized tenant members can read exports
requirements:
  - REQ-AUTHZ-EXPORT-01
controls:
  - CTRL-EXPORT-OBJECT-AUTHZ
  - CTRL-STORAGE-PRIVATE
evidence:
  - artifact: tests/export-authorization-release-2.8
    covers: tenant-level denial cases
  - artifact: reviews/storage-policy-production
    covers: non-public storage configuration
limitations:
  - CDN edge cache policy not yet independently verified
owner_role: Invoice Service Owner
risk_owner_role: Customer Data Risk Owner
current_status: Open - evidence gap
planned_action: Verify CDN path and retest download permissions
decision: Pending authorized risk review
reassessment_triggers:
  - New export delivery mechanism
  - Change in tenant identity handling
  - Object storage or CDN policy changes
~~~

Paths, names, and results in the template are **examples**; in practice they must point to real artifacts, accountable persons, releases, and assessment dates. Records may live in risk management tools or version-controlled code repositories, provided they are **traceable and protected from unauthorized edits**.

### Claim – Argument – Evidence (CAE)

One way to present an assurance conclusion:

- **Claim:** "Within the specified release and file-download paths, only authorized members of the tenant can download export files."
- **Argument:** "The service validates principal and tenant against permissions on the export object; storage is non-public; download paths enforce equivalent policies; denied cases are tested."
- **Evidence:** API inventory, access policy, cross-tenant tests, actual storage configuration, CDN/worker flow review, retest report, and exception list.

If a CDN path remains untested, you can conclude only for the **paths with evidence**. Do not turn a scoped claim into "all data is secure."

### Evidence Quality Table

| Criterion | Assurance Question | Signs of Weakness |
| --- | --- | --- |
| **Relevance** | Does the evidence test the exact STRIDE scenario? | Checking successful login to prove per-invoice authorization. |
| **Coverage** | Were all relevant data paths, roles, accounts, and tenants examined? | Testing only GET endpoints, ignoring exports, batches, or admins. |
| **Provenance** | Who/which tool produced it, and where is the original artifact? | Screenshot saying "PASS" with no test report. |
| **Freshness** | Does it match the assessed version, environment, and configuration? | Old tests from before changing API Gateway or IdP. |
| **Repeatability** | Are inputs, method, and expectations documented for reproduction? | "Team tested manually and it looked fine." |
| **Integrity** | Can evidence be edited/deleted or contain secrets? | Logs without access control or timestamps. |
| **Independence** | Is the reviewer sufficiently independent relative to risk? | Implementer self-approving high-risk items without needed review. |
| **Limits** | Are untested items and exceptions explicitly stated? | Reporting "zero threats" while DFD scope omitted exports. |

## 15. Organizing Threat Modeling Sessions and Assigning Accountability

A good review needs multiple perspectives. Participants may include:

| Role | Contribution |
| --- | --- |
| **Product/business owner** | Defines business flows, asset values, and consequences if compromised. |
| **Architect/technical lead** | Provides DFDs, trust boundaries, communication models, and design decisions. |
| **Developer/service owner** | Confirms actual code paths, validation, authorization, and error conditions. |
| **Security engineer/threat model facilitator** | Guides STRIDE questions, challenges assumptions, and proposes verification criteria. |
| **Data owner** | Defines sensitivity, data scope, usage rights, and relevant obligations. |
| **Control owner/operations** | Provides configuration status, operations, evidence, and response/recovery capability. |
| **Risk owner** | Decides treatment/acceptance within authority based on impact and evidence. |
| **Security assurance/assessor** | Evaluates sufficiency of arguments, evidence, limits, and independent testing as needed. |

A practical review session can start with the **riskiest business flow**, tracing from input to sensitive data; each participant notes threats, conditions, and expected consequences. The facilitator deduplicates essentially identical threats, assigns IDs/owners, and avoids endless debates over STRIDE labels when what matters is the **attack path and mitigation**.

### Review Session Outputs

Record: DFD version and scope, threat/assumption list, security objectives/requirements, current controls and gaps, verification steps, owners, priority, and undecided risks. Each finding must link to implementation work and retest results.

## 16. STRIDE in the SDLC and Continuous Operations

There is no need to re-run a system-wide workshop after every line of code, yet you need to know **which changes invalidate old trust assumptions**.

| Timing | STRIDE Activity | Evidence/Output |
| --- | --- | --- |
| **New design** | Build DFD, assets, trust boundaries; scan six threat categories. | Versioned model, threat register, security requirements. |
| **Feature development** | Review new data paths/APIs, controls, test cases; review assumptions. | Pull request review, integration/security tests, threat mapping. |
| **Pre-release** | Verify key threats have controls/evidence matching the release. | Risk acceptance if needed, test results, and open findings. |
| **In operations** | Monitor incidents, config drift, logs/telemetry, and new applicable weaknesses. | Incident timeline, alerts, config checks, action tracker. |
| **Post-incident or audit** | Check whether the threat was predicted or missed, and why controls failed. | Post-incident review, updated DFD/requirements/retest. |
| **Architecture/dependency change** | Re-check trust boundaries and shared dependencies, prioritizing new paths or permission changes. | Threat model delta, reassessment evidence. |

**Special triggers to watch:** adding export endpoints, opening webhooks, adding service accounts or admin privileges, changing JWT providers, altering tenant isolation, elevating worker permissions, adding caches/CDNs, changing object storage policies, migrating regions, and integrating new partners.

### Supporting Governance Metrics

- Percentage of high-risk business flows with updated DFDs and threat model reviews.
- Percentage of critical threats with security requirements, control owners, and verification plans.
- Number of threats with evidence gaps, overdue findings, or soon-to-expire exceptions.
- Percentage of threats retested post-remediation with residual risk conclusions.
- Number of trust boundary changes lacking threat review prior to release.

These metrics help check whether the **assurance process has coverage and is maintained**; they do not directly prove the system is completely secure.

## 17. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "We already ran SAST/scanners, so we don't need STRIDE." | Scanners detect bug classes within tool capabilities; STRIDE finds scenarios, business logic, and trust boundaries. |
| "Each DFD element has only one STRIDE type." | One element/flow can produce multiple threats; mapping tables are prompting aids. |
| "STRIDE directly tells you probability and damage." | STRIDE categorizes/elicits threats; risk assessment must analyze separately. |
| "Having login means no privilege escalation." | Authentication does not replace action/resource-level authorization. |
| "All internal requests are trustworthy." | Privilege boundaries exist between gateways, services, workers, brokers, and service accounts. |
| "Enabling TLS prevents tampering or disclosure." | TLS protects the channel under appropriate conditions; data at endpoints, logs, storage, and business logic still need controls. |
| "Having logs makes actions non-repudiable." | Logs need valid identity sources, integrity, scope, retention, and sometimes stronger evidence. |
| "Having multiple servers prevents DoS." | Shared points of failure, databases, queues, and resource overload can still break availability. |
| "Closing the ticket means the threat is handled." | Deployed controls, retesting, and updated residual risk must be proven. |
| "Finding no threats means there are no threats." | Scope, assumptions, or perspectives may still be missing; conclusions always have limits. |
| "Threat models are written once before coding." | Changes to architecture, data, permissions, partners, and incidents must trigger appropriate reviews. |

## 18. Self-Check Exercises

### Scenario A — Trusting Client-Side Headers

Invoice Service receives `X-User-Role: admin` from an HTTP header directly settable by the client and uses it to grant invoice-editing rights. Identify the STRIDE categories and how to verify.

**Hint:** There is **Spoofing** (forged identity context) and **Elevation of Privilege** (unauthorized action); if invoices are altered, **Tampering** applies too. Verify identity source, build trusted principals, enforce server-side resource authorization, and run negative tests changing headers or tenants.

### Scenario B — Export Without Recording Actor

An invoice file is exported to object storage, yet audit logs do not record who initiated the job and the link can be forwarded. Analyze.

**Hint:** **Repudiation** from lack of traceability, **Information Disclosure** because shared links can expose data; inspect actor/job correlation, object permissions, link expiration, storage environment, and log access.

### Scenario C — Worker Processes Duplicate Events

The broker redelivers the same payment status update event. The worker lacks idempotency, creating another adjustment transaction each time. Which category is this?

**Hint:** **Tampering** in the sense of business state being improperly altered due to replay/duplicate processing; potentially **Denial of Service** if retries clog workers. Check idempotency keys, transaction boundaries, deduplication, schema validation, and transaction outcomes under *at-least-once* delivery.

### Scenario D — Load Test Passes Yet Tenant Isolation Missing

A single-tenant load test meets SLOs, yet one tenant can submit hundreds of heavy export jobs exhausting the entire connection pool. The team claims DoS is mitigated.

**Hint:** Insufficient. The **Denial of Service** threat involves **cross-tenant resource isolation**; test multiple tenants, quotas, queues, and impact on legitimate transactions under resource contention. A single-tenant load test does not prove fairness/isolation.

### Scenario E — Valid Token Yet Wrong-Tenant Data

An authenticated user with a valid token calls `GET /invoices/other-tenant-id` to fetch another tenant's data. JWT validation tests still pass. Has STRIDE been addressed?

**Hint:** No. A valid token addresses only **Spoofing** at the identity layer; **Elevation of Privilege** and **Information Disclosure** must be checked via object-level authorization. Require tenant- and role-based tests across every endpoint, including exports.

### Scenario F — Config Change Opens a New Path

Previously, the API accepted requests only through an authenticated gateway. The team deploys an internal endpoint for a partner to call the service directly without updating the DFD. What must be done?

**Hint:** Update **trust boundaries**, authentication model, authorization, and data flows; review full STRIDE for the new endpoint. Old gateway test results do not prove the partner path is safe. Attach threats, owners, requirements, evidence, and release/risk decisions per authority.

## Conclusion

**STRIDE** is a structured method for uncovering scenarios of **spoofing, tampering, repudiation, information disclosure, denial of service, and elevation of privilege** across components, data flows, and trust boundaries. STRIDE's practical value lies in converting those scenarios into **security objectives, security requirements, controls, and evidence-backed verifications**, clearly linked to owners and residual risks. In the **SECURITY_SECURITY_ASSURANCE** program, a trustworthy threat model must reflect the real system, openly state assumptions/limitations, update as design and operations evolve, and drive remediation and re-evaluation. STRIDE helps ask the right questions; evidence and accountable decisions determine within what scope a system has addressed a risk.
