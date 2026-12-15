# Assets in Threat Modeling: Identifying What to Protect and Proving It with Security Assurance

## Learning Objectives

After this lesson, learners can:

1. Explain **assets** in threat modeling and distinguish assets requiring protection from technical components, attack surfaces, threats, weaknesses, and controls.
2. Identify business assets, data, identities, permissions, cryptographic secrets, transaction states, services, configurations, software supply chain artifacts, and audit evidence.
3. Associate each asset with **security objectives**, owners, data flows, trust boundaries, lifecycle timing, and critical dependencies.
4. Choose appropriate granularity and priority to build an asset inventory for a threat model; avoid missing copies, background processing, integration paths, or partners.
5. Translate asset identification into **risk scenarios, testable requirements, security controls, and evidence** of control effectiveness.
6. Maintain the asset inventory and assurance assertions when architecture, data, access permissions, or operating environments change.

In the **SECURITY_SECURITY_ASSURANCE** module, threat modeling supports evidence-based evaluation that the system meets security objectives. Identifying assets is essential: without knowing **what must be protected and why**, an organization struggles to accurately identify risks, set requirements, design security controls, test, audit, or track finding remediation.

## 1. What Is an Asset in Threat Modeling?

An **asset** is any information, capability, state, component, privilege, or resource **that holds value toward objectives** and could suffer consequences if disclosed, corrupted, abused, rendered unavailable, or made unverifiable. In threat modeling, the term "asset" is typically used more broadly than a list of servers or physical devices.

Example with a payment service:

- **Recipient account data** is an asset because ensuring the right recipient and limiting disclosure are essential.
- **An approval decision bound to an amount and recipient** is an asset in the form of business state and rules, even though it is not a standalone file.
- **Authority to disburse funds** is a high-value capability requiring prevention of unauthorized payouts.
- **A key for signing messages to partners** is a supporting asset because anyone obtaining the key could spoof the issuer under the applicable mechanism.
- **The payment system remaining operational** is an asset in the form of service capability.
- **Audit logs and approval evidence** also need protection: losing or tampering with logs can prevent the organization from investigating, accounting for actions, or proving compliance.

What matters is not putting an "asset" label on everything, but clarifying: **where the object's value lies, which properties must be protected, who is impacted if a property is violated, and which trust conditions the system relies upon**.

### 1.1. Distinguishing Assets from Related Concepts

| Concept | Primary Question | Example in a Refund Platform |
|---|---|---|
| **Asset** | What holds value and needs protection? | Approved refund order content, legitimate payout capability |
| **Component** | What stores, processes, or transmits the asset? | Refund API, database, payment worker |
| **Data store / data flow** | Where does the asset reside or move through? | Refund table, events on message broker |
| **Trust boundary** | Where does trust level or controlling party change? | Client → API; internal service → partner |
| **Entry point / attack surface** | Where can an actor interact with the system? | Order edit endpoint, CI/CD admin account |
| **Threat** | What could cause harm? | Privilege abuse, forged orders, duplicate message processing |
| **Vulnerability** | Why could the event happen? | Approved version not bound to executed version |
| **Control** | What mechanism prevents, detects, or limits impact? | Object-level authorization, idempotency, audit logging |
| **Evidence** | What proves the control meets requirements within a defined scope? | Negative tests, deployment records, reconciliation results |

One object can play **multiple roles across different contexts**. A database is a component storing data; at the same time, DB configuration data, backups, and DB recovery capability can be separate assets needing protection. In system-level modeling, we often record **"balance accuracy"** as the core asset rather than treating the server storing balances as the entirety of what needs protection.

### 1.2. Primary Assets and Supporting Assets

A useful grouping:

- **Primary/business assets:** Direct business value such as customer funds, health records, order data, transaction validity, ability to deliver service, and reporting obligations.
- **Supporting assets:** Infrastructure, software, accounts, keys, configurations, pipelines, logs, providers, or personnel that enable primary assets to operate and stay protected.

Do not interpret "supporting" as less important. A **release signing key** might not be a product sold to customers, yet losing the key could allow many services to be spoofed simultaneously. A CI/CD repository with production deploy privileges can affect multiple primary assets.

## 2. Asset Categories to Consider

Instead of listing only servers, survey multiple forms of value and capability.

| Category | Examples | Typically Notable Security Properties |
|---|---|---|
| **Business data** | Customer profiles, invoices, shipping addresses, price lists | Confidentiality, integrity, retention period, traceability |
| **Business state and invariants** | Approved orders, transfer limits, payment statuses | Integrity, proper authority, anti-duplication, processing order |
| **Capability to act** | Authority to disburse funds, issue promo codes, delete records | Authorization, actor authentication, accountability |
| **Identities and access rights** | User accounts, service accounts, admin roles, tokens | Authentication, credential confidentiality, permission integrity |
| **Cryptographic secrets** | Private keys, HMAC keys, API secrets, decryption keys | Confidentiality, correctness of key management, revocability |
| **Software and configuration** | Source, dependencies, container images, feature flags, IAM policies | Integrity and provenance, change control |
| **Infrastructure and service capability** | DB, queues, DNS, network, identity service, backups | Availability, recoverability, protection against unauthorized change |
| **Investigation-supporting data** | Audit logs, security alerts, traces, approval decisions | Integrity, timestamps, provenance, retention, access rights |
| **Integration/third-party assets** | Payloads to payment gateways, vendor data, SaaS calls | Integrity across boundaries, authenticity, responsibility limits |
| **Non-technical assets** | Reputation, contractual obligations, response procedures, operational capacity | Targets or consequences to trace through technical assets |

These categories are **not a mandatory checklist**; relevance depends on scope and objectives. For instance, a threat model for a cryptographic library focuses on keys, input/output data, and API assumptions; a payment system model usually must treat approvals, duplicate-event handling, and ledger accuracy as critical assets.

### 2.1. Do Not Overlook "Intangible" Assets

Some assets do not appear obviously as database rows:

1. **Ownership relationships:** "An order belongs to the right user" is a rule the application must uphold.
2. **State transition validity:** Cannot transition from `CREATED` to `PAID` without meeting approval conditions.
3. **Uniqueness of side effects:** Retrying the same request must not trigger a second payout.
4. **Provenance verifiability:** A configuration update is valid only if it originates from an authorized release process.
5. **Recoverability:** Not just having backup files, but restoring sufficient data within agreed RTO/RPO targets.
6. **Trustworthy evidence:** Tampered logs can render an unauthorized action uninvestigatable even if business data is restored.

If a threat model records only **"database holds orders,"** these rules can easily fail to become security requirements and test cases.

### 2.2. Assets Have Both Data and a Lifecycle

Take an **API token** as an example: before issuance, it must be generated from an appropriate source; in storage, protected against exposure; in transit, shielded from leakage; in use, restricted in scope; when expired or suspected compromised, revoked; in audits, traceable as to who created, authorized, and revoked it. One inventory cell named "token" does not capture these requirements.

For customer information, review **primary records, caches, logs, queues, export files, backups, test environments, and data sent to partners**. The same data type may have different **storage locations, accessors, purposes, lifetimes, and control levels**.

## 3. Identifying Assets by Moving from Objectives to Architecture

Discovery is usually more effective when starting with **what holds value**, then tracing where the asset is stored, processed, transmitted, and used.

### 3.1. Step 1 — Lock Down the Threat Model Scope

Before building the list, describe:

- **Product/system and objective:** e.g., Refund Service executes approved refund instructions.
- **In-scope parts:** API, database, queue, worker, reconciliation job, and service IAM.
- **Environments:** Production; consider staging, test, and developer workstations if paths to secrets or real data exist.
- **Out-of-scope parts:** e.g., internal processing inside the partner bank, while still describing related **interfaces, dependencies, and assumptions**.
- **Participants:** Business owner, data owner, system owner, engineering, operations, security, and vendor stakeholders.
- **Point in time and version:** Current architecture or upcoming release design, plus planned changes.

**Model boundaries do not imply absolute boundaries of responsibility.** A SaaS service outside direct control yet still a dependency can break the system's security objectives.

### 3.2. Step 2 — Find Primary Assets via Business Questions

Ask:

- **If this data is viewed without authorization**, what are the consequences, for whom, and to which objectives?
- **If content is altered** and the system still accepts it, what goes wrong?
- **If the ability to perform an action is abused**, what consequences can follow?
- **If the service stops** for a given duration, what fails to be met?
- **If a decision cannot be investigated or proven**, what accountability does the organization lose?

Examples of answers convertible into assets: "approved refund instruction content," "single-payout execution guarantee," "customer identifying information," "message verification key," "audit trail of administrative actions."

### 3.3. Step 3 — Draw Data Flows and Storage Locations

A Data Flow Diagram (DFD) helps visualize **data flows, processes, data stores, and external entities**. It shows where assets traverse and where trust assumptions must be checked.

Simplified example of a refund service:

```mermaid
flowchart LR
    subgraph CLIENT["User Zone"]
        U["Requester"]
        A["Approver"]
    end
    subgraph CORE["Internal Application Zone"]
        API["Refund API"]
        DB[("Refund database")]
        Q["Transactional outbox / queue"]
        W["Payment worker"]
        AUD[("Audit log store")]
    end
    subgraph EXT["Partner Zone"]
        PSP["Payment provider"]
    end
    U -->|"Refund request and details"| API
    A -->|"Approval decision"| API
    API -->|"Read/write instruction, version"| DB
    API -->|"Payout event"| Q
    Q -->|"Redeliverable event"| W
    W -->|"Disbursement request"| PSP
    PSP -->|"Result/reconciliation"| W
    API -->|"Audit events"| AUD
    W -->|"Audit events"| AUD
```

**Reading the diagram with an asset focus:** Do not just list `API`, `DB`, or `Q`. Specify the **value carried on each arrow**: recipient details, approval state, idempotency key, partner result, identity attributes, and historical evidence.

### 3.4. Step 4 — Identify Trust Boundaries

Common boundaries:

1. **User device → API:** Values and permissions claimed by the client must be verified by the server.
2. **Service → database:** Which data can the application account read/write; can it alter its own logs?
3. **API → queue/worker:** Who can publish events; can events be duplicated or reordered; are origin and context verified?
4. **Internal → payment partner:** Can requests be altered or replayed; do responses match transactions; who handles timeouts?
5. **CI/CD → production:** Who has rights to modify artifacts, secrets, IAM policies, and feature flags?
6. **Production system → evidence storage:** Who can write, edit, delete, and retrieve evidence, and for how long is it retained?

A boundary can cross a network, an approval workflow, a service account, or **different legal/operational responsibility zones**. Not every boundary is a firewall.

### 3.5. Step 5 — Survey Where Assets Exist Outside the Main Flow

Idealized flows often overlook:

| Side Path | Example Assets That May Arise | Questions to Check |
|---|---|---|
| **Logs and tracing** | Customer IDs, transaction data, tokens accidentally logged | Is sensitive data in logs? Who can view them? |
| **Cache** | Copies of recipient details or balances | Can data become stale, wrong, or shared across wrong tenants? |
| **Message queue/DLQ** | Command payloads, unprocessed states | Is data retained past expiry or replayed outside workflow? |
| **File exports and reports** | Sensitive multi-customer spreadsheets | Do download links have proper authorization and expiration? |
| **Backups/snapshots** | Full copies of data, secrets, or configurations | Are they encrypted, access-controlled, restore-tested, and deleted on schedule? |
| **Staging/test** | Copied real data, over-privileged test accounts | Are anonymization, access control, and environment isolation in place? |
| **CI/CD/artifacts** | Signing keys, access tokens, production configs | Can someone editing the pipeline alter service behavior? |
| **Third parties** | Data sent via API, processing reports, data stored in SaaS | How are usage terms, storage locations, retention, and evidence defined? |

A threat model overlooking file exports or backups might claim data is protected in the main DB while leaving the asset lifecycle inadequately protected.

## 4. Recording an Asset Inventory That Supports Assessment

A useful inventory does not contain only *names and IP addresses*. It must enable tracing from objectives to components, trust points, controls, and evidence.

### 4.1. Fields to Record

| Field | Purpose | Example |
|---|---|---|
| **Asset ID / name** | Stable identifier for traceability | `AST-REFUND-APPROVAL` |
| **Objective and value** | Why does the asset need protection? | Pay only approved instructions |
| **Asset type** | Data, state, permission, key, service, evidence, etc. | Approval decision and version |
| **Business / data owner** | Who defines value, classification, and requirements? | Head of Payments |
| **System / control owner** | Who maintains the system and related controls? | Refund Service owner; API lead |
| **Scope and location** | Systems, DB, queue, API, cache, environment | Production Refund API/DB/worker |
| **Flows and boundaries** | Which zones and parties does it traverse? | API → DB → queue → PSP |
| **Properties to protect** | Confidentiality, integrity, availability, authenticity, traceability | Integrity, proper authority, auditability |
| **Criticality/impact** | Consequences if chosen properties are violated | Wrong payout, loss of reconciliation |
| **Assumptions and dependencies** | What is currently being relied upon? | PSP supports result lookup by transaction ID |
| **Controls and evidence** | Which mechanisms, who manages them, and how verified? | Version check, security tests, logs, reconciliation |
| **Lifecycle** | Creation, storage, transit, use, revocation/deletion/recovery | Retain approval history per policy |
| **Last updated** | Freshness and reassessment triggers | New release, IAM change, partner integration |

**Important tip:** Record both **security properties and objectives**. "Refund DB – Confidential" says nothing about the requirement *not to pay the wrong recipient*. One asset can carry different priorities per property: balance data may demand very high integrity; a public lookup system may prioritize availability over confidentiality.

### 4.2. Example Asset Record

The YAML below is **illustrative data** for threat modeling, not a project configuration or mandatory schema.

```yaml
assetId: AST-REFUND-APPROVAL
name: Approved refund instruction
category: business-state
businessObjective: Pay only the approved recipient and amount
assetOwnerRole: Payments Business Owner
systemOwnerRole: Refund Service Owner
controlOwnerRoles:
  - Refund API Lead
  - Payment Worker Lead
scope:
  environments:
    - production
  locations:
    - refund_database
    - refund_event_payload
  flows:
    - Refund API -> Database
    - Database/Outbox -> Payment Worker
    - Payment Worker -> Payment Provider
securityObjectives:
  integrity:
    priority: critical
    invariant: Payment content must match an approved immutable version
  authorization:
    priority: critical
    rule: Only delegated approvers may approve that version
  accountability:
    priority: high
    rule: Approval and execution decisions remain traceable
assumptions:
  - Worker can reliably compare approved version before execution
relatedRiskScenarios:
  - RSK-REFUND-TAMPER
  - RSK-REFUND-REPLAY
controlReferences:
  - CTRL-REFUND-VERSION
  - CTRL-REFUND-IDEMPOTENCY
evidenceReferences:
  - TEST-REFUND-VERSION-07
  - TEST-REFUND-REPLAY-12
limitations:
  - Legacy batch path has not yet been assessed
reviewTriggers:
  - Approval workflow changes
  - New execution channel or provider
```

`evidenceReferences` are only links; **having an evidence ID in the record does not by itself prove passing results**. Check whether tests ran on the relevant version/environment, checked the right invariant, produced actual results, and what limitations remain.

### 4.3. Asset-to-Component Mapping

| Asset to Protect | Component Storing/Processing | Critical Boundaries | Risks Worth Examining |
|---|---|---|---|
| Approved recipient and amount | API, DB, payment worker | User → API; API → worker | Post-approval tampering, replay, mismatch across versions |
| Approval privilege | IAM, permission management app | Identity service → Refund API | Impersonating approver, overly broad privileges |
| Message authentication key | Secret store, service runtime | Secret manager → worker; worker → PSP | Key leakage, wrong-environment key, no revocation |
| Non-duplicate execution capability | Queue, DB, PSP adapter | Queue → worker → PSP | Double payout side effect on retry |
| Operation evidence | Application, audit pipeline, log store | Application → evidence system | Logs edited/deleted or not delivered |
| Transaction ledger recoverability | DB, backup storage, runbook | Production → backup/restore | Failure to restore proper state or data loss |
| Approved artifacts | Repo, build runner, artifact registry | CI/CD → production | Unapproved code/config pushed to operations |

Assign **one stable asset ID** to what needs protection, then map it to **multiple components** if the asset traverses multiple places. Conversely, one component can hold multiple assets with different requirements.

## 5. Assessing Asset Criticality

Not every detail can be tested equally deeply. Prioritize assets based on the **consequences if security properties are violated**, scope of impact, and propagation potential to other assets.

### 5.1. Assessing by Individual Security Objective

| Asset | Confidentiality (C) | Integrity (I) | Availability (A) | Primary Rationale |
|---|---|---|---|---|
| Refund approval content | Medium | **Very High** | High | Wrong payout if content is altered |
| Customer identifying data | **High** | High | Medium | Exposure/tampering impacts users and obligations |
| Partner request signing key | **Very High** | High | High | Key leakage may allow request spoofing |
| Payment worker | Medium | **Very High** | **High** | Misprocessing or outage causes loss/disruption |
| Approval decision logs | High depending on content | **Very High** | Medium/High | Investigating and proving transactions |
| Public metrics dashboard | Low | Medium | Medium | Primarily display, minimal sensitive data |

These ratings **only illustrate the analysis method**, not an evaluation of a specific system. Each organization needs appropriate classification criteria and evidence sources for impact.

**Do not rank solely by data sensitivity.** A command to "disable payment processing" may hold no confidential data yet demands strict authorization and control-process availability. A key containing no customer data can still have widespread impact if leaked.

### 5.2. Identifying Crown Jewels

In a threat modeling cycle, focus first on assets whose compromise could:

1. Cause severe loss or break unacceptable business objectives.
2. Simultaneously impact multiple systems, customers, or privileges.
3. Be difficult to recover or impossible to re-verify for correctness.
4. Violate critical data, transaction, safety, or compliance obligations.
5. Enable **privilege escalation** or compromise of other assets.

For example, credentials of a pipeline account authorized to deploy multiple services have a large **blast radius**; they should be prioritized even though it is just one token. Conversely, a debug log with no sensitive data that can be easily regenerated may receive lower priority.

### 5.3. Be Careful with Scoring

If using a 1–5 impact scale, you must:

- Define the **meaning of each level** in the organizational context.
- Evaluate separately by **property** and consequence type; avoid arbitrarily summing numbers.
- Record **assumptions**, evaluators, and confidence levels.
- Distinguish **asset criticality** from **scenario risk level**.

Losing a critical asset may have very high impact, yet it does not imply **high likelihood** without examining threat sources, exposure, and actual controls. "Asset criticality" helps prioritize analysis; it does not replace risk assessment.

## 6. From Assets to Threat Scenarios

For each critical asset, ask: **which property is violated, by whom/under what conditions, via which path, and with what consequence?**

Example for asset `AST-REFUND-APPROVAL`:

```mermaid
flowchart TD
    AS["Asset: refund order<br/>matching approved content"]
    AS --> C["Confidentiality: who can view?"]
    AS --> I["Integrity: who can edit,<br/>and in what state?"]
    AS --> A["Availability: can it execute<br/>and reconcile on time?"]
    I --> T1["Edit recipient after approval"]
    I --> T2["Resend order and double-pay"]
    I --> T3["Worker uses stale data version"]
    T1 --> K["Controls + test cases<br/>+ evidence + risk owner"]
    T2 --> K
    T3 --> K
```

### 6.1. STRIDE Is a Discovery Prompt, Not an Asset Catalog

STRIDE can be used to discover threats related to assets:

| STRIDE Category | Asset-Tied Question | Example |
|---|---|---|
| **Spoofing** | Who can impersonate a principal permitted to interact with the asset? | Impersonating a service to send a payout request |
| **Tampering** | Who can alter content/state outside rules? | Changing the recipient after approval |
| **Repudiation** | Can an action be denied due to lack of trustworthy evidence? | Unable to trace who approved an order |
| **Information Disclosure** | Who can read unauthorized data or copies? | Logs containing customer details broadly accessible |
| **Denial of Service** | How can the asset/capability be rendered unavailable? | Queue fills up preventing workers from processing payments |
| **Elevation of Privilege** | Can an actor exceed permissions to affect other assets? | Support account granted approval privileges |

STRIDE helps avoid overlooking a threat category. However, **not every asset needs all six categories**, and a STRIDE label does not by itself state consequences or risk levels. Every statement must link to a **concrete event path** and corresponding controls.

### 6.2. Asset → Scenario → Control Matrix

| Asset / Property | Possible Scenario | Security Requirement | Controls and Evidence |
|---|---|---|---|
| Approved order content / integrity | Client or authorized user edits recipient post-approval; worker still pays | Order executes only against exact approved version | Version/snapshot binding, state validation; post-approval field-change test |
| Approval identity & privileges / AuthN–AuthZ | Support account changes role to approve orders | Only authorized roles, under valid conditions, may approve | Server-side policy, least privilege; authorization tests, access review |
| Message signing key / confidentiality | Secret appears in logs or CI artifacts | No key leakage and revocation/rotation mechanism exists | Secret manager, scanning, restricted access; config, permission audit, rotation drill |
| Non-duplicate payout capability / integrity | Worker reprocesses message after timeout | One business request produces at most one business side effect | Idempotency, unique constraint, reconciliation; replay/concurrency test |
| Audit trail / integrity | Application admin deletes logs to hide changes | Sensitive actions leave traces not easily altered by the same principal | Privilege-separated logging, retention, monitoring; delete/edit test, log pipeline health |
| Customer data / confidentiality | Export file has an unauthenticated/unauthorized URL | Only authorized principals download data scoped by tenant and expiration | Authorization, expiring links; IDOR test on file exports |
| Recoverability / availability–integrity | Backup corrupted or missing ledger data on restore | Recovery meets RPO/RTO targets and business consistency | Backup/restore controls; restore drill, post-recovery reconciliation results |
| Deployment artifacts / provenance integrity | Replacing image in registry then deploying | Only approved builds reach production | Registry permissions, provenance/digest checks; build and deployment records |

**Traceability is bidirectional:** From an asset you must find scenarios, requirements, and tests; from a finding/audit you must trace back to affected assets and objectives. If a control sits in the catalog yet links to no asset or risk, check whether it is in scope or merely performative.

### 6.3. Identifying Dependencies and Propagation Paths

One asset may depend on many other assets:

- **Approval decisions** depend on approver identity, permission policies, timestamps, and order version.
- **Accurate payout capability** depends on data integrity, workers, message IDs, partner communication, and reconciliation.
- **Trustworthy audit evidence** depends on log sources, clocks, write/delete permissions, storage systems, and retrieval capability.
- **Recoverability** depends on backup data, decryption keys, configuration info, runbooks, and operational capability.

Threat models should describe **dependency assumptions that could invalidate conclusions**. For instance, a backup tested for successful read might have its decryption key in an account deletable along with infrastructure; in that case, actual recoverability may be lower than "backup OK."

## 7. Writing Testable Requirements for Each Critical Asset

A statement like "protect payment information" is insufficient for assurance. Requirements must state **acceptable behavior and failure conditions**.

### 7.1. From Properties to Business Invariants

**Example 1 — Approval Integrity**

> `SEC-REFUND-01`: After approval, any change to amount or beneficiary must invalidate the previous approval or prevent order execution until the new version is approved.

**Example 2 — Data Authorization**

> `SEC-CUSTOMER-02`: Across all APIs and data export paths, the system must check customer/tenant authorization for the exact resource server-side before returning data.

**Example 3 — Recovery**

> `SEC-RECOVERY-03`: The system must restore transaction data within approved RPO/RTO targets and reconcile transaction states after recovery.

**Example 4 — Evidence**

> `SEC-AUDIT-04`: Approval and execution activities must have traceable audit records, and regular application operational accounts must not have permission to delete those records.

Each requirement needs **pass criteria**, an accountable owner, scope, and related evidence. Do not mark "tests passed" for an entire requirement if testing covered only one API route or one configuration version.

### 7.2. Example Asset-Linked Tests

```gherkin
Feature: Approved refund instruction integrity

  Scenario: Editing recipient invalidates old approval
    Given refund R1 has recipient A and version 3
    And an authorized approver approved version 3
    When recipient changes to B in a new version
    And payment execution is requested using old approval
    Then execution for recipient B must be rejected
    And a fresh approval for the new version is required
    And the decision must be auditable

  Scenario: Replayed payment event does not duplicate execution
    Given business request P1 has one successful payment effect
    When a duplicate event for P1 is delivered to the worker
    Then no second successful payment effect may occur
    And the event handling result must be traceable
```

The test cases above clarify the **asset's invariant**, rather than merely confirming the API returns HTTP 200/403. To prove adequate coverage, the assurance team must also inspect **permissions, state, database transactions, broker retries, partners, and side processing paths** where relevant.

### 7.3. Claim – Argument – Evidence

A way to present an assurance conclusion:

- **Claim:** Only refund orders with approved recipients and amounts can be executed within the production Refund Service scope.
- **Argument:** Approval decisions bind to an immutable version; the worker checks version and authorization before creating payment side effects; retries cannot create a second side effect.
- **Evidence:** Design and code reviews, security/integration tests, build/deploy records, production configuration, audit logs, reconciliation, and replay test results.
- **Limitation:** If a legacy batch route or a new provider has not yet been tested, the conclusion must restrict its scope or retain corresponding findings.

Claims must be commensurate with evidence. **Staging tests** do not automatically prove equivalent production configuration; **success logs** do not automatically prove no attack paths exist outside monitoring scope; **having backups** does not automatically prove recovery meets objectives.

## 8. Assurance Evidence to Collect by Asset Type

| Asset Type | Design Evidence | Implementation Evidence | Effectiveness/Operational Evidence |
|---|---|---|---|
| Sensitive data | Classification, data flows, access and retention policies | Access configs, encryption, data masking | Unauthorized access tests, access reviews, export/backup checks |
| Approval workflows | State machines, invariant specs, role matrices | Code reviews, DB constraints, build records | Post-approval edit tests, concurrent updates, decision logs |
| Identities and roles | IAM model, provisioning/revocation policies | IdP policies, service permissions | Negative authz tests, account reviews, revocation activity |
| Keys and secrets | Key lifecycle, trust model, admin rights | Secret manager config, rotation policies | Access reviews, rotation/revocation tests, leak detection |
| Infrastructure/availability | RTO/RPO, redundancy architecture, runbooks | Backup configs, resource settings | Restore/failover tests, incident metrics, reconciliation |
| Artifacts and configs | Build process, change permission principles | Pipeline config, artifact digests, change approvals | Artifact/deploy verification, drift checks, pipeline audits |
| Audit evidence | Logging requirements, event schema, retention | Log forwarding, storage permissions | Edit/delete attempts, log-loss alerts, verified retrieval capability |
| Vendors/dependencies | Contracts, responsibility scope, assurance criteria | Integration configs, granted access rights | Scoped vendor assurance reports, SLA checks, incidents and follow-ups |

**What to record in evidence:** Asset ID or requirement ID, source, timestamp, version/build, environment, data and role scope, test cases, results, evaluator, known limitations, and links to findings or decisions.

**Do not expose secrets when proving controls:** Key evidence should consist of configuration state, policies, and appropriate test results; there is no need to copy real private keys or tokens into reports. Audit logs used as evidence must also redact sensitive data per least-disclosure principles.

## 9. Managing Owners and Responsibility Boundaries

In this module, several owner roles exist and cannot be used interchangeably:

| Role | Accountable For |
|---|---|
| **Business owner** | Business objectives and consequences when value is compromised |
| **Data / information owner** | Classification, processing purpose, protection requirements, and data lifecycle |
| **System owner** | Scope, lifecycle, dependencies, and control status of the system |
| **Risk owner** | Managing a specific risk, treatment options, and escalating decisions |
| **Control owner** | Designing, operating, and providing effectiveness evidence for a control |
| **Action owner** | Executing a remediation action per assigned deadline and criteria |
| **Security assurance / auditor** | Assessing per mandate, challenging evidence, verifying effectiveness, and logging findings |

One asset may **involve multiple groups**: the data owner sets confidentiality requirements for customer info; the system owner ensures all copies are in scope; the platform team owns encryption controls; the risk owner tracks leakage risk and authorized personnel accept residual risk. Clearly record each responsibility and the **specific individual filling it**, rather than listing only department names.

### 9.1. Vendor-Processed Assets

When using SaaS, managed databases, or payment providers:

- Identify which **data and permissions** are sent to the vendor, via which APIs, and where they are stored.
- Identify vendor-owned controls, organization-owned controls, and **shared-responsibility** controls.
- Require evidence matching the **service, timeframe, region, and scope** actually in use.
- Record limitations of vendor reports and required compensating controls.
- Have an internal risk owner to track dependencies, assess residual risk, and handle incidents.

One cannot infer from a cloud provider's assurance report that **authorization in the customer's business API** has been tested. Nor can full responsibility for asset protection be transferred to a vendor solely through contract clauses.

## 10. Maintaining Assets in a Continuous Model

A threat model is a document **bound to architecture and assumptions at a point in time**, so the asset inventory must stay updated across development and operations.

### 10.1. Changes That Should Trigger Review

| Change | Questions to Re-examine |
|---|---|
| Adding APIs, background jobs, or report exports | Are there new assets/copies/access paths, and which controls/tests lack coverage? |
| Changing schemas or approval workflows | Have business invariants and approved data changed? |
| Adding vendors, cloud regions, SaaS, or message brokers | Are there new trust boundaries, storage locations, or authorized principals? |
| Granting new permissions to service accounts/staff | Could a critical asset be edited/viewed/deleted by the new principal? |
| Changing CI/CD, IAM, or secret management | Have deployment, issuance, revocation rights, or artifact trust changed? |
| Moving data to caches, data lakes, backups, or tests | Do copies share the same classification, retention, and appropriate controls? |
| Incidents, pentest findings, audits, or restore failures | Which assumptions were wrong? Were assets or failure paths missed? |
| Decommissioning systems or merging products | Were keys/permissions revoked, data migrated/deleted, and evidence retained per policy? |

### 10.2. Recommended Tracking Loop

```mermaid
flowchart TD
    A["Business objectives and scope"] --> B["Identify assets,<br/>lifecycle, and owners"]
    B --> C["DFD, boundaries, dependencies,<br/>assumptions"]
    C --> D["Threat scenarios and<br/>risk assessment"]
    D --> E["Security requirements and<br/>security controls"]
    E --> F["Testing, audit,<br/>evidence collection"]
    F --> G{"Meets scope<br/>and criteria?"}
    G -- "No" --> H["Findings, risk treatment,<br/>remediation, and retest"]
    H --> E
    G -- "Yes" --> I["Monitor changes<br/>and re-evaluate"]
    I --> B
```

### 10.3. Supporting Tracking Metrics

You can track:

- Percentage of critical assets with **named owners, classifications, security objectives, and updated flow diagrams**.
- Percentage of critical assets with **risk scenarios, control owners, and corresponding test evidence**.
- Number of production assets/copies **missing from the inventory**.
- Number of changes affecting assets/trust boundaries where the **threat model has not been updated**.
- Number of critical controls **unverified on the running version** or having stale evidence.
- Findings linked to critical assets that are **overdue, untested, or missing a risk owner**.
- Vendor exceptions/evidence **nearing expiration or having mismatched scope**.

Metrics are governance signals; **they do not by themselves prove security**. A "100% inventoried assets" rate can be misleading if the inventory omits queues, file exports, or legacy APIs. Combine with hands-on checks, operations interviews, architecture reviews, and runtime observation.

## 11. Synthesis Scenario: Missing an Asset Leads to a False Conclusion

A sales system processes orders, payments, and shipping. The initial threat modeling iteration lists:

- Web frontend
- Order API
- Order database
- Payment gateway

The assessment team concludes customer data is encrypted in the DB, the API has authentication, and the system "passes requirements." Later, the organization discovers a **CSV export report file** containing orders of multiple customers stored in object storage with a long-lived shareable access URL. At the same time, a legacy sync job holds permissions to read orders without tenant restrictions.

### 11.1. Where Is the Problem?

The team treated the **primary component list** as the complete list of assets and paths needing protection. The real asset of concern is **customer order information and the constraint that each tenant sees only its own data**. This asset has additional copies in CSVs and an access path via a background job; neither path was in the prior testing scope.

**Impact on assurance conclusions:** Authorization tests on the Order API and DB encryption remain valid **within the tested scope**, yet are insufficient to prove data confidentiality across all export and copy paths.

### 11.2. Adjusting the Asset Model

| Addition | How to Record | Why It Matters |
|---|---|---|
| **Primary asset** | Order data and tenant-scoped access | The objective to protect, independent of storage location |
| **Data copies** | CSVs in object storage and report download path | Creates a distinct access surface |
| **Access capability** | Sync job account with data read permissions | Can cross tenant boundaries if controls are weak |
| **Trust boundary** | Report service → object storage → link recipient | URL/copies traverse different authorization zones |
| **Lifecycle** | CSV creation time, recipient, URL expiry, deletion deadline | Data can outlive user permission changes |
| **Required evidence** | CSV download authorization tests, storage config, access logs, retention tests | Verifies the previously missed data path |

### 11.3. New Scenarios and Controls

**Scenario 1 – Report exposure:** A user outside the tenant receives a long-lived URL and downloads a CSV containing another tenant's order data. Controls can include **authorization checks at download time**, limited validity windows, tenant-isolated data separation, least-privilege storage permissions, and retention controls. Evidence must verify **URLs and roles across different grant/revocation states**.

**Scenario 2 – Over-privileged background job:** The sync job's service account can read every tenant's data even though the feature needs only a subset. Controls can include **least-privilege scoping, object-level authorization, query monitoring**, and service account reviews. Testing must verify both interactive APIs and background jobs.

### 11.4. Revised Conclusion

A valid conclusion might read: "Data encryption controls at Order DB are verified on deployment X. The requirement to restrict data access by tenant is **not yet fully proven** because CSV and sync job paths failed/are pending testing; findings, action owners, deadlines, and risk owner tracking are in place." This conclusion reflects **actual scope and evidence**, avoiding lumping all controls under a single generic "PASS."

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Listing only servers, databases, and containers | Misses approval decisions, action permissions, and data in motion | Start from business objectives and valuable assets |
| Treating the "database" as the entire data asset | Overlooks caches, logs, backups, queues, exports, and test data | Follow the lifecycle and every copy of the data |
| Failing to distinguish assets from entry points | Threat model describes mechanics without consequences | Link each entry point to affected assets and properties |
| Assigning one generic criticality across all properties | Overlooks uniquely critical integrity or recoverability needs | Evaluate C/I/A and specific objectives per asset |
| Not recording system/data/risk/control owners | Findings and controls lack accountable points of contact | Assign clear roles, named individuals, and escalation paths |
| Forgetting permissions, keys, and CI/CD | Attackers can seize execution capability instead of reading DBs | Inventory action rights, secrets, and release paths |
| Treating vendor reports as whole-system evidence | Customer-managed controls may remain untested | Split responsibilities, check evidence scope |
| Omitting version and environment on asset maps | Staging evidence gets misapplied to production | Link assets/DFDs to release, config, and environment |
| Asset has requirements yet no corresponding tests | Unknown whether controls operate effectively | Trace asset → requirement → control → verification |
| Closing findings because code was merged | Fix not verified running in the right scope | Deploy, retest, verify logs/reconciliation, then re-evaluate |
| Failing to update after data/integration changes | Asset inventory and threat model become invalid | Put triggers in change/release/incident workflows |

## 13. Practical Exercises

### Exercise 1 — Identifying Assets Beyond Technical Components

A money-transfer service uses an API, DB, message broker, worker, and payment provider. The system includes an administrative order-approval function and writes audit logs.

**Task:** List at least **eight assets** across multiple categories; for each asset, state one **critical security property**, at least one **containing or processing component/flow**, and one **consequence** if the property is violated.

**Hint:** Consider data, approval rights, non-duplicate payout invariants, keys, release artifacts, logs, and recoverability; do not merely name five servers.

### Exercise 2 — Building a Contextual Asset Register

An ordering system generates summary CSV files and sends links to delivery partners. Files are stored in object storage, downloadable via URL, and backed up.

**Task:** Choose one **stable asset ID**, describe the **primary data, copies, owners, C/I/A, trust boundaries, lifecycle, access policy, and retention limit**. Write two scenarios: (a) unauthorized data access; (b) report file altered causing wrong deliveries.

**Hint:** Distinguish protection at the source DB from protection at object storage, download links, logs, and backups.

### Exercise 3 — From Asset to Evidence

The backend team reports: "All payout requests have TLS authentication and logging, so transaction integrity is assured." However, the system has retries and a worker handling asynchronous events.

**Task:** Identify the missing **business invariant**, two boundaries to check, at least four tests, and appropriate evidence. Explain why TLS/logs do not by themselves prove approved content is executed accurately without duplicates.

**Hint:** Link approved versions, execution permissions, idempotency, transactions, partner results, and reconciliation.

### Exercise 4 — Scoping Conclusions

A pentest report passed on API v2; production still runs API v1, a CSV export feature, and a background job using the same data. The system owner proposes concluding "customer data is protected."

**Task:** Write a **properly scoped claim**, list untested assets/paths, propose who is responsible for each action, and state the conditions required to elevate the assurance conclusion.

**Hint:** Select the right data and properties to protect; reconcile routes, builds, configurations, roles, and evidence in the real environment.

## 14. Checklist Before Finalizing the Asset Inventory for a Threat Model

- **Objectives:** Have I identified what business value needs protection and the consequences of failure?
- **Definitions:** Am I confusing assets with servers, access points, threats, or controls?
- **Asset categories:** Have I surveyed data, states, permissions, keys, artifacts, services, logs, and recoverability?
- **Lifecycle:** Where do data and permissions travel from creation, use, transit, storage, backup, through deletion/revocation?
- **Boundaries:** Are there any user, service, CI/CD, vendor, network zone, or admin privilege boundaries left undescribed?
- **Owners:** Does each critical asset have clear business/data, system, and control owners?
- **Security objectives:** Are critical properties and testable invariants documented?
- **Dependencies:** Are there supporting assets or assumptions where one failure spreads across multiple objectives?
- **Risks:** Does each critical asset have clear source–condition–event–consequence scenarios and time horizons?
- **Assurance:** Can one trace from asset ID to requirements, security controls, tests/audits, evidence, and findings/remediation?
- **Limitations:** Does evidence match the version/environment and list uncovered routes, copies, and providers?
- **Maintenance:** Are update triggers in place for releases, permission changes, vendors, schemas, incidents, or audits?

**Key point to remember:** In threat modeling, an asset is **something of value requiring protection**—whether data, state, capability to act, or evidence—not simply running hardware. Identifying assets accurately enables describing risk scenarios precisely and asking verifiable questions: **which asset, which property, who can affect it, which control protects it, and what evidence proves the control is effective within real-world scope**. That is the starting point of a **continuous security assurance** program.
