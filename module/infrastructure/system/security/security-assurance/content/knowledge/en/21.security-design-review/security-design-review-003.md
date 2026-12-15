# Data Flow Review

A SaaS platform allows customers to upload documents, extract text using an OCR service, and search documents. The development team added authentication, HTTPS, and storage encryption. However, during processing, the system sends document content to an external OCR provider, the worker logs part of the content on errors, and the search-result cache uses a key missing the tenant identifier. These transmission paths can leak data even though the initial upload API is protected.

**Data flow review** is the systematic evaluation of **what data moves from where to where, across which components and trust boundaries, how it is transformed/stored, who has access, and which controls protect each step**. It is a critical activity in **security design review**: uncovering architectural flaws before they become implementation defects or operational incidents.

For the **SECURITY_SECURITY_ASSURANCE** program, data flow review also generates evidence that security requirements and security controls can meet defined security objectives. A conclusion is well-founded only when it links **risk → requirement → data flow → control → verification → evidence → findings and decisions**, while documenting scope and unverified areas.

## 1. Why Must Data Flows Be Reviewed?

An application may have a complete API specification yet fail to describe everywhere data actually travels. Alongside synchronous APIs, there are queues, batch jobs, webhooks, caches, backups, metrics, logs, operational support tools, third-party vendors, and administrative paths.

Without thoroughly examining those paths, teams often miss:

- **Bypass paths:** the API enforces permissions, yet a worker or direct download URL allows access under a different policy.
- **Cross-tenant leakage:** cache keys, queries, or storage paths lack sufficient tenant identifiers.
- **Unintended data egress:** payloads or logs containing sensitive information are sent to a third-party service.
- **Integrity loss during transformation:** messages are tampered with, reprocessed, or mis-versioned, updating the wrong record.
- **Excessive data retention:** copies in queues, backups, search indexes, and logs violate retention/deletion policies.
- **False trust boundary assumptions:** internal services accept client-sent headers as trusted identities.
- **Operational blind spots:** the main processing path emits audit logs, while error, retry, or recovery paths go unmonitored.

A solid review does not merely note "uses TLS," "database encrypted," or "has JWT." It asks about **the source of data, subject identity, permission checks, usage conditions, retention periods, and where evidence is generated**.

### 1.1. Data Flows Are Not Identical to Deployment Diagrams

A deployment diagram might show three services running in Kubernetes. A Data Flow Diagram (**DFD**) must show:

- Where users send documents, metadata, and session information;
- What the gateway verifies and what it forwards to services;
- How workers receive jobs via queues and where they obtain permissions and data;
- How content is stored in object storage, extracted at OCR, and indexed into search;
- Which data fields logs, metrics, backups, exports, and third parties receive.

Deployment diagrams, sequence diagrams, API documentation, and DFDs complement one another. DFDs focus on **data movement and transformation**, revealing paths that component diagrams can obscure.

## 2. Objectives and Outputs of a Data Flow Review

The review should answer six questions:

1. **What data?** Content, classification, sensitivity level, owner, processing purpose, and retention requirements.
2. **From whom, to whom?** Origin, processing components, storage locations, consumers, third parties, and operators.
3. **Across which boundaries?** Public/internal networks, tenants, cloud accounts, regions, organizations, roles, or administrative boundaries.
4. **How is it protected?** Authentication, authorization, input validation, transit/storage protection, tenant isolation, export controls, auditing, and recovery.
5. **How can controls fail?** Threat scenarios, abuse cases, misconfigurations, retries, error paths, compromised credentials, dependency failures.
6. **What evidence exists?** Design, reviews, source code, configurations, tests, logs, and verification results within the reviewed version scope.

Outputs typically include a reviewed DFD, flow catalog, data inventory, trust boundaries, risks/findings, requirement-and-control mapping, verification plan, scope limits, and review decision.

### 2.1. Core DFD Elements

| Symbol / Concept | Meaning | Review Question |
| --- | --- | --- |
| **External entity** | User or system outside the control scope under evaluation | Who authenticates the entity, and what data is it permitted to send/receive? |
| **Process** | Component processing or transforming data | Which identity and permissions does it rely on? Does it alter data classification? |
| **Data store** | Database, object storage, cache, queue, index, log, or backup | Who can read/write, how long is data retained, and is it encrypted and deleted? |
| **Data flow** | Information transmitted between two points | What are the payload, protocol, permissions, frequency, lifetime, and protections? |
| **Trust boundary** | Point where trust assumptions or control responsibilities change | Which authentication and policies must be enforced upon crossing? |
| **Control point** | Location enforcing a specific policy | Can it be bypassed, and how can it be verified? |

Every tool does not need identical DFD shapes. What matters is that symbols are explained, diagrams carry scope/version, flows have IDs, and reviews trace back to real artifacts.

## 3. Define Scope Before Drawing Diagrams

An overly narrow review can lead to a false conclusion: "Document API is secure" even though the export worker and external sharing paths were never examined.

Specify:

- **Functions or use cases:** document upload, OCR processing, search, view/download, export, deletion.
- **Version and environment:** design revision, release, staging/production configurations, deployment regions.
- **User and workload types:** regular users, admins, support, service accounts, batch jobs, third-party clients.
- **Data scope:** original documents, metadata, extracted text, tokens, keys, tenant identifiers, log details.
- **Entry/exit points:** APIs, UI, webhooks, queues, DNS, storage URLs, admin consoles, backup/restore.
- **System boundaries:** which components the team owns versus those operated by partners/cloud providers.
- **Exclusions and unknowns:** undocumented legacy flows, uninventoried regions, vendors lacking storage details.

Feature-based reviews can start with the highest-impact flows and expand to secondary paths. However, **excluded flows must be explicitly documented**; assurance conclusions apply only to evaluated flows.

## 4. Data Classification, Purpose, and Lifecycle

A flow can only be evaluated accurately when its contents are known. "JSON payload" or "file" is not a security classification.

### 4.1. Data Inventory by Obligations and Risk

| Data | Examples | Issues to Check |
| --- | --- | --- |
| Public data | Guide pages, public images | Content integrity, secure distribution, tamper resistance |
| Internal data | Business configurations, internal order codes | Access permissions, environment segmentation, and logging |
| Sensitive data | Contracts, account details, customer records | Object-level authorization, encryption, recipient limits, exports |
| Personal data | Full names, contact numbers, identifying details | Purpose, minimization, retention period, data subject rights |
| Credentials / secrets | Tokens, keys, passwords, service credentials | No logging, scoping, lifetime, rotation, and revocation |
| Operational data | Audit logs, traces, metrics, backups, crash dumps | Whether they contain sensitive data, who can view, how stored and deleted |

Classification must reflect organizational policies and obligations. An identifier that seems non-sensitive can become protected data when linked with profiles or logs.

### 4.2. Tracing the Full Lifecycle

For each data category, examine at least:

1. **Collection:** who inputs the data, are users informed of processing purposes, is input validated?
2. **Transmission:** which networks, proxies, queues, service meshes, or webhooks does it traverse?
3. **Processing/transformation:** normalization, OCR, decompression, masking, aggregation, transformation, and data combination.
4. **Storage:** databases, object storage, indexes, caches, logs, backups, temporary copies.
5. **Sharing/export:** other accounts, other tenants, vendors, partners, sharing URLs, reports.
6. **Retention/deletion:** TTL, retention policies, deletion requests, handling of copies and backups.
7. **Recovery and decommissioning:** does data remain in snapshots, test environments, or legacy systems?

Do not confuse **data deleted from the primary database** with **all copies deleted**. Search indexes, retried queues, object versions, backups, and audit records may require separate policies; immediate backup deletion may be infeasible or disallowed under retention obligations. Reviews must record actual mechanisms and constraints.

## 5. Identifying Trust Boundaries and Enforcement Controls

A **trust boundary** is where the system must change how it evaluates the trustworthiness of data or subjects. Boundaries can be technical, administrative, data-oriented, or legal.

Common examples:

- Internet → API gateway.
- User device → identity provider.
- API gateway → application service (do not assume the service trusts all headers by default).
- Workload A → workload B.
- Tenant A → Tenant B within the same database or cache.
- Application → secret manager or key management.
- Application → third-party OCR/email processor.
- Production → logging/monitoring or backup environment.
- Operations account → cloud control plane.

### 5.1. Avoid "Internal Means Safe" Reasoning

An internal network, VPC, or cluster is only part of the context. A compromised service can send internal requests; an overly broad service account can read data outside its purpose. Inter-workload authentication, resource authorization, segmentation, and auditing must be evaluated based on risk.

### 5.2. Evaluate Identity at Every Hop

Suppose a request traverses `Browser → Gateway → DocumentService → Database`.

At the gateway, tokens may be verified for signature, issuer, audience, and expiry. Yet the service still needs to know which claims are trusted, who forwarded them, whether the gateway can be bypassed, and where document/tenant permissions are enforced.

If `tenant_id` is taken directly from a client header and passed into queries, the system can mix data across organizations even though the API authenticates callers. Reviews must distinguish **client-supplied values** from **values derived from a verified identity**.

## 6. Example DFD for a Multi-Tenant Document Processing Service

Suppose a SaaS has these components:

- Users log in via an Identity Provider (IdP) and call APIs through a gateway.
- `Document API` verifies permissions, stores metadata in a database, and saves original files to object storage.
- The API submits processing jobs to a message queue.
- `OCR Worker` retrieves files, calls an external OCR provider, and writes results to a search index.
- Users search, download, or export documents; the system sends audit events to a monitoring pipeline.
- Backups retain data for recovery.

The diagram below is an **illustrative model**, not actual implementation evidence.

```mermaid
flowchart LR
    subgraph PUBLIC["Outside application boundary"]
        U["User / device"]
        OCR["OCR Provider"]
    end
    subgraph EDGE["Boundary A: access edge"]
        G["API Gateway / PEP"]
        IDP["Identity Provider"]
    end
    subgraph APP["Boundary B: application workloads"]
        API["Document API"]
        W["OCR Worker"]
        Q[("Job Queue")]
    end
    subgraph DATA["Boundary C: data"]
        DB[("Metadata DB")]
        OBJ[("Object Storage")]
        IDX[("Search Index")]
    end
    subgraph OPS["Boundary D: operations / recovery"]
        LOG[("Audit / Telemetry")]
        BK[("Backup")]
    end
    U -->|"F01: login / token"| IDP
    U -->|"F02: upload / read / export"| G
    G -->|"F03: identity context + request"| API
    API -->|"F04: metadata"| DB
    API -->|"F05: original file"| OBJ
    API -->|"F06: job metadata"| Q
    Q -->|"F07: job"| W
    W -->|"F08: read file"| OBJ
    W -->|"F09: content sent to OCR"| OCR
    OCR -->|"F10: extracted content"| W
    W -->|"F11: index"| IDX
    API -->|"F12: search / returned data"| IDX
    API -->|"F13: events"| LOG
    W -->|"F14: events / errors"| LOG
    DB -->|"F15: backup"| BK
```

A single diagram may be insufficient when features grow complex. Separate high-level DFDs (context/level 0) from detailed DFDs for upload, async processing, export, and recovery flows. Flows must depict **data direction** and points where permissions or classifications change.

### 6.1. ID-Based Flow Inventory

| ID | Source → Destination | Data | Boundary / Control Point | Primary Review Questions |
| --- | --- | --- | --- | --- |
| `F01` | User → IdP | Credentials, auth info | User / identity system | Strong auth, session protection, token lifecycle? |
| `F02` | User → gateway | Documents, read/export requests | Internet / gateway | TLS, size limits, auth, rate limits? |
| `F03` | Gateway → API | Principal, tenant, request | Edge / workload | Trusted claims and any gateway bypass paths? |
| `F04` | API → DB | Metadata, tenant ID, permissions | Workload / data | Tenant-scoped queries and object authorization? |
| `F05` | API → object storage | Original file | Workload / storage | Private storage, encryption, permission scope? |
| `F06–F07` | API → queue → worker | Job ID, object ref, tenant context | Synchronous / asynchronous | Job spoofing, replay, or overprivileged worker? |
| `F08` | Worker → storage | File needing OCR | Workload / storage | Worker reads only files for approved jobs? |
| `F09–F10` | Worker ↔ OCR provider | Document content and results | Organization / vendor | Purpose, fields sent, processing region, retention, transit security? |
| `F11–F12` | Worker/API ↔ search index | Extracted text, results | Service / index | Tenant filter in search, authorization, caching? |
| `F13–F14` | Service → telemetry | Events and error info | Workload / operations | Do logs contain tokens, file content, or personal data? |
| `F15` | DB → backup | Potentially sensitive data | Production / recovery | Separate backup permissions, encryption, verified restore? |

This is a sample inventory; add **download flows, exports, data deletion, sharing URLs, data retention, support/admin operations, and backups of other stores** if in scope. A missing flow in the DFD can represent a major assurance gap.

### 6.2. Asynchronous Flows Require Separate Review

At `F06–F08`, a worker may receive a job after the user's session has expired or permissions have been revoked. Define the policy:

- Is the job allowed to run under creation-time permissions, or must it re-evaluate at execution time?
- Are user tokens placed directly into the queue and stored too long?
- Which identity does the worker use, and can it read across too many tenants?
- How are job messages authenticated, schema-validated, tamper-protected, and replay-protected?
- What do retries and dead-letter queues contain, who can read them, and for how long?
- Does a failed job log the entire document?
- Can duplicate processing write duplicate data or leak across tenants?

No single re-verification policy fits every business process. The team must choose, document the rationale, define acceptance criteria, and test permission changes while jobs are queued.

## 7. Threat Analysis Based on Each Flow

Frameworks like **STRIDE** help structure questions around identity spoofing, unauthorized tampering, repudiation, information disclosure, denial of service, and elevation of privilege. Supplement with privacy analysis, abuse cases, contractual requirements, and business-specific threats.

| Risk Category | Question on a Data Flow | Example and Consequence |
| --- | --- | --- |
| **Spoofing** | Who authenticates the sender and workload identity? | Attacker forges a job message so the worker reads unauthorized files |
| **Tampering** | Can payloads, metadata, or object references be modified? | Altering `tenant_id` in the queue causes processing of wrong documents |
| **Repudiation** | Who read, downloaded, modified, or exported data; is there an audit trail? | Cannot determine who downloaded a sensitive file |
| **Information disclosure** | Who can read payloads, caches, indexes, logs, or copies? | Error logs or OCR provider retain document content out of scope |
| **Denial of service** | Can abusing a flow exhaust queues, CPU, storage, or API quotas? | Oversized files or continuous uploads render the service unresponsive |
| **Elevation of privilege** | Can privileges be escalated across users, tenants, workloads, or admins? | OCR service account has access to the entire object storage |

STRIDE prompts thinking; it is not a checklist guaranteeing all bugs are found. For flows carrying personal data, evaluate purpose limitation, minimization, retention, sharing, and data subject rights even when no overt attack is apparent.

### 7.1. Abuse Cases More Specific Than "Bad Actor Steals Data"

Example: *A legitimate user of Tenant B calls the search API with a Tenant A filter, exploiting a cache key missing the tenant ID to receive results cached for Tenant A.*

To review this scenario, you need to know:

- Which API is the entry point?
- Does the tenant filter come from user input or the principal?
- Which fields compose the cache key?
- Does the search index apply filters before or after caching?
- Do error responses or response timings reveal document existence?
- Are there cross-tenant negative tests and cache hit/miss checks?

A sufficiently concrete scenario leads directly to concrete requirements and verification tests.

## 8. Evaluating Security Controls at Each Point

### 8.1. Identity, Authorization, and Tenant Context

For flows reading/writing sensitive data:

- Identify the **principal**: user, service account, or workload identity.
- Identify the trusted source of tenant, roles, scopes, permissions, and lifetime.
- Check permissions **on the object and action**, not merely whether the user is logged in.
- Review paths bypassing the gateway, job workers, direct download URLs, caches, and admin APIs.
- Define behavior when permissions are revoked, accounts are locked, or the IdP fails.
- Test both authorized and unauthorized flows.

Illustrative Java pseudocode at the service layer:

```java
// Illustrates a check at the metadata read point.
public DocumentView read(UUID id, AuthenticatedPrincipal principal) {
    if (!principal.hasPermission("document:read")) {
        throw new AccessDeniedException("Access denied");
    }

    Document doc = repository
        .findByIdAndTenantId(id, principal.tenantId())
        .orElseThrow(DocumentNotFoundException::new);

    // Real systems may also require document-level permissions,
    // sharing checks, document status, and governance rules.
    return mapper.toView(doc);
}
```

This code illustrates a check point, but **does not prove all access paths are safe**. Export workers, download URLs, and search indexes might not pass through this method; they must be reviewed separately or proven to share effective controls.

### 8.2. Transit and Storage Protection

For data in transit, review protocols, endpoint authentication, certificate management, TLS settings, and partner trustworthiness. If using a message queue or service mesh, understand what protection exists at each hop. Encrypted connections protect transit but **do not automatically provide resource authorization**.

For data at rest, review encryption mechanisms, keys and access rights, key issuance/revocation, replicas, snapshots, backups, and administrator privileges. Storage encryption does not prevent an overly privileged service from reading another tenant's data.

### 8.3. Integrity, Replay Protection, and Consistency

An asynchronous flow can redeliver messages multiple times. The team must inspect whether duplicate processing creates duplicate records, corrupts state transitions, or emits twice. Idempotency keys, schema validation, transactions, DB constraints, and sender authenticity markers can be used depending on the threat model.

Do not sign every message indiscriminately if the system lacks that risk or requirement; instead, state clearly how **messages are prevented from being falsely trusted**, especially across trust boundaries.

### 8.4. Privacy and Data Minimization

At `F09`, ask: does OCR actually need the entire document or only the pages needing extraction? Does the provider retain content? What are the processing regions and subprocessors? Are deletion policies and customer notices in place? Can sensitive fields be masked or processed internally?

A review should examine **why data is processed** alongside how it is protected. If a flow does not serve an authorized purpose, transport encryption does not make that flow valid.

### 8.5. Auditing, Telemetry, and Error Flows

Review what data is logged when requests fail, time out, retry, throw exceptions, or are denied. Avoid logging raw JWTs, passwords, secrets, document content, or sensitive payloads; log metadata needed for investigation: actor, tenant, action, object reference, timestamp, outcome, and correlation ID.

Protect logs from unauthorized modification/deletion, control read access, define retention, and test event delivery to sinks. Having a log statement in code does not mean operational alerting is functioning.

### 8.6. Dependencies and Resilience

A flow may depend on queues, OCR providers, KMS, IdP, or storage. Ask what happens if each dependency slows down, fails, returns anomalous results, or changes its API contract. Can retries repeatedly send sensitive data to a third party? Are timeouts, backpressure, size limits, and safe stop mechanisms present?

The design assessment must specify behavior when a control is unavailable: are sensitive operations denied, queued, or allowed in degraded mode? Decisions must align with system risks and obligations.

## 9. Reviewing Flows to Third-Party Vendors

Flows crossing organizational boundaries must be treated as dedicated review subjects, not merely evaluating API-calling code.

| Area | Questions Requiring Answers |
| --- | --- |
| **Purpose and content** | Which fields are sent? Is any data unnecessary? Can it be reduced or masked? |
| **Processing basis and obligations** | What do organizational policies, contracts, and data processing terms require? |
| **Recipient and location** | Who processes it, in which region, and who are the subprocessors/sub-services? |
| **Transit/storage protection** | How are partner authentication, TLS, encryption, access control, and retention designed? |
| **Identity and keys** | Are API credentials least-privilege scoped, and how are they stored/rotated/revoked? |
| **Logs and derived data** | Does the provider retain inputs, outputs, debug logs, metadata, or use data for other purposes? |
| **Deletion and contract termination** | Who deletes data, within what timeframe, and with what evidence or commitments? |
| **Incidents and monitoring** | If a breach or error occurs, who is notified and who responds? |
| **Assurance limits** | What evidence supports vendor-operated controls, and what cannot be directly verified? |

Use design docs, contracts, data terms, scoped assessment reports, integration test results, and configuration checks. A vendor certification or audit report is valid only for the specific criteria, timeframe, and services it covers.

## 10. End-to-End Data Flow Review Process

### Step 1: Prepare Documentation and Clarify Owners

Collect security requirements, existing threat models, diagrams, APIs, authentication mechanisms, data classifications, services and dependencies, retention policies, and change lists. Identify only the artifacts needed for the review scope.

Identify **domain experts**, **architecture owners**, **control owners**, **verifiers**, and **risk-acceptance decision-makers**. Security reviewers should not have to guess a worker's behavior from its component name.

### Step 2: Draw High-Level DFDs

List actors, processes, stores, flows, and boundaries. The high-level DFD shows where to drill down. Assign unique IDs to flows—e.g., `F01`, `F02`, `F09`—to link with findings and evidence.

### Step 3: Trace Real Data from Source to Final Resting Place

Pick a Tenant A document and trace upload → metadata → object storage → queue → OCR → index → search → download → logs → backup → deletion. Ask every time data is copied, encrypted, transformed, or crosses organizations.

Do not stop at "service calls database"; understand exactly how queries enforce tenant constraints and whose permissions authorize the operation.

### Step 4: Classify Flows and Mark Trust Boundaries

Attach data classification, identity source, transport method, protocol, destination owner, deployment zone, permissions, TTL, and retention requirements. When crossing a trust boundary, specify which attributes must be re-verified.

### Step 5: Identify Threats and Abuse Scenarios

Use STRIDE, privacy assessment, and asset-based threat modeling. For each high-risk flow, describe **attacker, capabilities gained, operation, exploitation conditions, affected assets, and consequences**.

### Step 6: Review Controls and Coverage

Evaluate controls at the source, in transit, at the recipient, and at storage. Check bypass paths, overly broad privileges, error states, and revocation. Pay special attention to exports, webhooks, retries, caches, backups, support, and external components.

### Step 7: Convert Findings into Requirements and Verification Tests

Each gap needs a clear finding and action. For example, missing tenant isolation in a cache leads to the requirement "every cache key contains tenant and appropriate authorization scope" plus cross-tenant tests across both cache misses and hits. Controls untestable via automated tests may require configuration reviews, operational evidence, or independent checks.

### Step 8: Document Decisions, Unverified Areas, and Residual Risk

Never mark "Reviewed" as a generic conclusion. Document the reviewed scope, related requirements, open findings, assumptions, priorities, owners, and decision status. Unmet mandatory requirements must block or narrow scope per release policy; risk acceptance rests with designated authority.

### Step 9: Re-Evaluate on Changes

Changes to upload flows, OCR providers, permission models, queue payloads, bucket policies, log retention, or search caches can invalidate prior evidence. Reviews need triggers and owners to update before release or during operations.

```mermaid
flowchart TD
    A["Context and scope"] --> B["DFD + flow inventory"]
    B --> C["Data classification and trust boundaries"]
    C --> D["Threat / abuse cases"]
    D --> E["Control mapping"]
    E --> F["Verification + evidence plan"]
    F --> G{"Remaining gaps?"}
    G -->|Yes| H["Findings, owners, remediation / risk assessment"]
    H --> F
    G -->|No or decided| I["Conclusion within assessed scope"]
    I --> J["Monitor changes, drift, and incidents"]
    J --> B
```

## 11. Risk-Based Data Flow Review Matrix

The matrix below illustrates how to record observations; codes and statuses are sample data, not a real system assessment.

| Flow ID | Threat Scenario | Requirement / Control | Required Verification | Illustrative Status |
| --- | --- | --- | --- | --- |
| `F03–F04` | Client spoofs tenant and reads another org's document | `SR-AUTH-01`; object-level authorization, tenant scoping | Review principal mapping, cross-tenant API tests | Pending full testing |
| `F06–F08` | Job tampered with or service account reads out-of-scope file | `SR-JOB-02`; job authorization, scoped identity | Review queue schema/IAM, negative tests | Missing evidence |
| `F09–F10` | Data sent to vendor exceeds purpose or retained too long | `SR-PRIV-03`; minimization, vendor controls | Data mapping, contract, payload inspection, retention review | Needs vendor review |
| `F11–F12` | Search index/cache returns another tenant's results | `SR-TEN-04`; tenant filter/cache isolation | Two-tenant query/cache hit/miss tests | Open finding |
| `F13–F14` | Error logs contain document content or tokens | `SR-LOG-05`; redaction and access policy | Controlled log sampling, unit/integration tests | Pending verification |
| `F15` | Backup accessed, altered, or cannot be restored | `SR-REC-06`; backup integrity, least privilege | IAM review, restore exercise, retention check | Needs drill |

One requirement may relate to multiple flows and vice versa. Do not copy-paste the exact same control across cells and treat duplicates as independent evidence.

### 11.1. Example Finding from Review

**Finding `DESIGN-014` — OCR worker has permission to read documents across all tenants.**

- **Source:** `F07–F08`, IAM policy for `OCR Worker` and object storage access path.
- **Scenario:** if the worker or its credentials are compromised, an attacker can read large amounts of data outside approved jobs.
- **Consequence:** enlarged blast radius and cross-tenant data disclosure risk.
- **Related requirements:** `SR-JOB-02`, `SR-TEN-04`.
- **Mitigation direction:** restrict identity, scope access to job/resource, verify job source, audit; exact design depends on storage/credential model.
- **Verification:** attempt accessing an object not belonging to the job, inspect effective IAM policy, test revoked credentials and auditing.
- **Status:** cannot close solely on IaC edits without verifying runtime permissions.

Describing **cause, impact, controls, and proof of remediation** prevents engineers from merely "tightening policy" without knowing what to test.

## 12. From Data Flow Review to Assurance Evidence

Security assurance must clearly distinguish **design intent** (how the system is designed), **implementation** (how it is built), and **verified behavior** (how it has been observed/tested).

| Artifact Type | Can Prove | Insufficient to Prove |
| --- | --- | --- |
| DFD and flow inventory | Flows were identified and described at review time | Actual runtime flows strictly follow the diagram |
| Security requirements | Desired criteria for data and access exist | Controls are correctly implemented |
| Architecture decision / control mapping | Rationale for control placement, options, and assumptions | Runtime matches the design completely |
| Code review | Source logic was inspected within scope | No alternate paths or misconfigurations exist |
| Negative integration tests | Specific unauthorized scenarios are denied in test env | All attack scenarios are blocked |
| IaC/runtime policy check | Declared/deployed policies include checked conditions | All access paths are blocked in practice |
| Audit and telemetry tests | Test events reached monitoring sinks | All real incidents will be detected |
| Vendor report | Third party provided an assessment for a scope and timeframe | All services, flows, and subprocessors are proven safe |

### 12.1. Claim – Argument – Evidence for Data Flows

**Sample Claim `CLM-FLOW-01`:**

> In the assessed release and environment, all document read, processing, and export paths within the defined scope restrict data according to user permissions, tenant, and processing purpose; copies in queues, indexes, logs, and third parties are governed under their respective policies.

**Argument:** Flows are completely inventoried against scope; every trust boundary crossing has appropriate controls; synchronous and asynchronous paths have been reviewed; forbidden paths and error states have been tested; third-party obligations, retention, and residual risks are documented.

**Evidence:** Versioned DFD, flow inventory, threat model, policy/review records, test runs, runtime configurations, vendor evidence, findings/retests, and decisions.

With only a DFD, the claim lacks evidence of control execution. With only API tests, the claim may lack support for OCR, export, logs, or backups. State limitations clearly rather than overclaiming beyond verified evidence.

### 12.2. Illustrative Review Record

```yaml
review:
  id: "DESIGN-FLOW-<id>"
  service: "document-platform"
  release: "<release-id>"
  architecture_version: "<commit-or-architecture-revision>"
  environment: "<target-environment>"
  scope:
    functions: ["upload", "ocr", "search", "download"]
    included_flows: ["F01", "F02", "F03", "F04", "F05", "F06", "F07", "F08", "F09", "F10", "F11", "F12", "F13", "F14", "F15"]
    exclusions: ["<unassessed-flows>"]
  data_classes:
    - "customer-documents"
    - "derived-text"
    - "audit-events"
  trust_boundaries:
    - "internet-to-edge"
    - "edge-to-workloads"
    - "workloads-to-data"
    - "organization-to-ocr-provider"
  linked_requirements:
    - "SR-AUTH-01"
    - "SR-JOB-02"
    - "SR-PRIV-03"
    - "SR-TEN-04"
    - "SR-LOG-05"
  evidence:
    - type: "dfd-and-inventory"
      ref: "<diagram-and-inventory-ref>"
    - type: "authorization-review"
      ref: "<review-ref>"
    - type: "negative-test"
      ref: "<ci-run-id>"
    - type: "runtime-policy"
      ref: "<config-evidence-ref>"
  findings:
    - "DESIGN-014"
  limitations:
    - "<known-assumptions-or-gaps>"
  decision:
    result: "<accepted|needs-work|conditional>"
    owner: "<authorized-reviewer-or-risk-owner>"
    assessed_at: "<timestamp>"
    rationale: "<explanation-and-residual-risk>"
  review_triggers:
    - "new-data-egress"
    - "new-tenant-sharing-rule"
    - "iam-or-storage-policy-change"
    - "provider-change"
```

This YAML record is a **structural template**; by itself it does not replace original evidence. In real usage, ensure links are accessible, versions match, sensitive data is excluded from reports beyond necessity, and decisions carry signatures/traceability per organizational workflow.

## 13. Verification Plan for Data Flow Review Conclusions

Each finding or claim should translate into observable conditions. Example for a multi-tenant platform:

| Test ID | Flow | Test Case | Expected Result |
| --- | --- | --- | --- |
| `T-FLOW-01` | `F03–F04` | User B accesses Tenant A's object | Denied; no protected content/metadata returned |
| `T-FLOW-02` | `F06–F08` | Job spoofs tenant/object or service account reads outside job | Denied per policy; audit event recorded |
| `T-FLOW-03` | `F11–F12` | Search and cache hit/miss with identical query across two tenants | No cross-tenant results |
| `T-FLOW-04` | `F09–F10` | Payload sent to OCR contains unnecessary fields | Fields stripped/masked per policy; evidence of sent content |
| `T-FLOW-05` | `F13–F14` | Exception contains token or sensitive content in simulated input | Logs exclude forbidden data while retaining investigation details |
| `T-FLOW-06` | `F15` | Restore from backup in approved scenario | Data intact, permissions preserved, recovery criteria met |

Every test must record scope, fixtures, commit, environment, timestamp, and outcome. For vendor-operated security controls, evidence can include contract/config reviews and scoped integration tests; never mark `PASS` on an unverifiable control merely because the vendor has marketing material.

### 13.1. Positive Tests and Negative Tests

A test confirming User A can read Document A only proves the valid flow. Additional tests must verify User B, unauthenticated users, recently revoked permissions, and bypass paths. In asynchronous flows, simulate delayed, retried, tampered, incomplete-field, and permission-revoked messages.

### 13.2. Verifying Production Without Affecting Real Data

IAM/storage configurations, network policy flows, logging, and telemetry can be verified using representative environments or synthetic test data. When testing in production, define scope, approvals, load limits, and safe data. Do not use real customer data for unauthorized-access testing without proper controls.

### 13.3. Required Evidence Quality

- **Relevant:** directly supports the claim or requirement linked to the flow ID.
- **Traceable:** includes release, commit, policy/config version, tester, result, timestamp.
- **Complete enough:** critical flows and related secondary paths are covered; gaps are explicitly noted.
- **Reliable:** fixtures, methods, and environments accurately reflect the control under evaluation.
- **Current:** evidence remains valid after architecture, policy, provider, and data changes.
- **Transparent:** includes failed results, assumptions, exceptions, and residual risks.

## 14. Examining Data Flows in Special Cases

### 14.1. Caches and Search Indexes

A cache key containing only `documentId` or `query` can reuse another tenant's results. Reviews must specify cache scope, key generation rules, TTL, invalidation, cached response payloads, permission revocation policies, and where tenant filters apply.

In search indexes, verify direct queries, search suggestions, autocomplete, highlights, facets, result exports, and index administration. Authorization at the document-read API does not automatically protect all search features.

### 14.2. Temporary URLs and File Downloads

A time-bounded presigned URL limits usage duration, yet anyone possessing the URL can use it within that window if the mechanism relies solely on URL signatures. Reviews must ask to whom the URL is issued, which object it binds to, whether it can leak via logs/referrers, whether TTL is appropriate, whether early revocation exists, and whether storage policies permit alternate access paths.

### 14.3. Webhooks and Callbacks

If the system receives webhooks, verify sender origin, message integrity, replay protection where appropriate, schema, idempotency, size limits, and error behavior. For outbound webhooks, control destinations, data payloads, credentials, SSRF protections in endpoint configuration features, and safe retries.

### 14.4. Logging, Tracing, and Support Tools

Distributed tracing can carry URLs, query parameters, request headers, and bodies into multiple observability systems. Reviews must inspect interceptors, exporters, collectors, retention, and support/operations access rights. Enabling debug mode during an incident is also a data change requiring control.

### 14.5. Backups, Snapshots, and Test Data

Backups and copies used for staging/testing can hold sensitive data. Copying production data into a less protected environment shifts the trust boundary. Review masking policies, read permissions, storage locations, encryption keys, retention, restore procedures, and revocation of related credentials.

## 15. When Should Data Flows Be Re-Reviewed?

Data flow review is a lifecycle activity, not a diagram drawn once and archived. Common triggers:

- Adding export, upload, sharing, reporting, or data query APIs.
- Changing identity sources, authorization policies, tenant models, or cross-organization sharing capabilities.
- Adding workers/queues/event buses, webhooks, caches, or search indexes.
- Moving data to a new cloud region, account, storage, or vendor.
- Adding or modifying logging, observability, backups, snapshots, or retention.
- Upgrading cryptographic components, secret management, or identity integrations that alter trust assumptions.
- An incident uncovering an undocumented data path or ineffective control.
- Policy/obligation changes requiring different protection for the same data.

### 15.1. Integrating with Pull Requests and Release Gates

A pull request adding `bulk-export` should state affected flow IDs, where new data will travel, new boundaries, added controls and tests, and DFD updates.

Pre-release gates can check that sensitive changes were reviewed, findings above threshold were resolved or received valid decisions, and evidence aligns with exact artifacts/configs. Gates should not merely check a "design review done" flag; concrete evidence and gaps must be visible.

### 15.2. Detecting Drift Between Design and Reality

Service inventories, cloud resources, API routes, queue subscriptions, network flow logs, storage access logs, and operational observations can be reconciled against the DFD. However, telemetry only sees collected events and may miss some data paths.

When discovering an undocumented flow in the DFD, analyze its owner, data, trust boundaries, and update the review; never assume a flow is legitimate simply because it has existed for a long time.

## 16. Common Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Drawing component diagrams without labeling data and flow direction | Misses leakage or data-transformation paths | Label flows, payloads, storage locations, and boundaries |
| Reviewing only the API happy path | Misses retries, workers, caches, exports, download URLs | Review error paths and asynchronous processing |
| Treating the internal network as fully trusted | Compromised workloads can pivot and read other data | Enforce identity/authorization at each trust boundary |
| Treating TLS/encryption as sufficient | Data can still reach unauthorized recipients with access | Review purpose, object-level permissions, and recipient scope |
| Ignoring logs, indexes, backups, and temporary copies | Sensitive data persists outside primary stores | Inventory all data stores and retention |
| Recording only "reviewed" | No traceability to controls and outcomes | Record flow IDs, findings, verification, and evidence |
| Blindly trusting design diagrams | Implementation may differ in config or have bypasses | Review code, IaC, policies, and run runtime tests |
| Failing to identify owners across vendors | Difficult to assess processing, deletion, and incidents | Conduct vendor reviews, contracts, and proper evidence |
| Omitting unreviewed areas | Overstates assurance conclusions | Disclose exclusions and assumptions |
| Not updating after changes | Old evidence becomes invalid | Trigger reviews in PRs, CI/CD, and operations |

## 17. Data Flow Review Checklist

- [ ] Use cases, versions, environments, and review scope boundaries defined.
- [ ] Actors, processes, stores, and external services listed.
- [ ] Every critical flow has an ID, direction, source, destination, and data type.
- [ ] Data is classified by sensitivity, purpose, and retention requirements.
- [ ] Technical, tenant, organizational, and administrative trust boundaries marked.
- [ ] Identity sources and permissions documented at critical ingress/egress points.
- [ ] Synchronous, asynchronous, retry, error, cache, download, export, and webhook paths examined.
- [ ] Logs, tracing, search indexes, backups, snapshots, and test environments examined if containing data.
- [ ] Spoofing, tampering, disclosure, denial-of-service, and elevation-of-privilege risks evaluated.
- [ ] Privacy, data minimization, retention, and third-party sharing evaluated.
- [ ] Controls identified at each trust boundary and critical store.
- [ ] Appropriate tests/reviews/audits planned with evidence tied to release/config.
- [ ] Findings have owners, impact levels, remediation plans, and retests.
- [ ] Exceptions and residual risks approved by proper authority.
- [ ] Unverified areas disclosed openly rather than auto-marked PASS.
- [ ] Re-review triggers established when code, infrastructure, permissions, vendors, or data flows change.

## 18. Practice Scenarios

**Scenario A.** The API gateway validates JWTs and all internal connections use TLS. However, a worker takes `tenant_id` from a queue message indirectly controlled by the client and uses it to query the database. Can we conclude there is no risk of cross-tenant access?

No. TLS and gateway authentication do not prove job contents are trustworthy or object query permissions are valid. You must verify the source of `tenant_id`, job creation permissions, worker permissions, and run negative tests with forged/modified jobs.

**Scenario B.** The DFD lacks a flow sending application errors to a logging vendor. Logs may contain documents. Is this a security design change requiring review?

Yes. The new flow crosses organizational boundaries, risks sharing sensitive data, and carries its own retention policies. Update the inventory and review redaction, permissions, region, retention, vendor controls, and evidence.

**Scenario C.** A cross-tenant document-read API test passes, yet a shared search index caches results by query. Is the tenant isolation claim supported by sufficient evidence?

No. Search and cache represent distinct data paths. Check tenant scoping, cache keys, and cache hit/miss cases, including search suggestions or export features.

**Scenario D.** The system deleted the customer's DB record. Data still resides in backups and logs under active retention policies. Should we report "all data deleted everywhere"?

No. Accurately describe the retaining stores, timeframes, isolation/access mechanisms, and deletion conditions per applicable policies and obligations. Conclusions must reflect reality without exceeding evidence.

**Scenario E.** A security reviewer signed off on the DFD; later the platform team changed IAM to allow the OCR worker to read the entire bucket. Is the old review still sufficient?

No. The IAM change alters the blast radius and control assumptions. Perform impact analysis on `F08`, review the policy, check runtime permissions, and update the assurance conclusion.

## 19. Conclusion

**Data flow review** helps design teams see the entire journey of data: from ingestion, transmission, processing, storage, sharing, logging, and backup through deletion or decommissioning. It clarifies trust boundaries, access privileges, control bypasses, disclosure/tampering risks, and external dependencies.

In **security assurance**, a DFD is the starting point for building **scoped security claims, control arguments, and verification evidence**. Review results must link to requirements, risks, implementation, tests, findings, and decisions, and be refreshed whenever the architecture or environment changes.

**A data flow can only be considered reliably protected when the team understands where it travels, who can affect it, which controls enforce policy, and what evidence demonstrates those controls meet objectives within the defined scope.**
