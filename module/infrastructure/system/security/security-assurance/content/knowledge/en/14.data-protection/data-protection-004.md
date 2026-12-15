# Data Flow in Data Protection and Security Assurance

## 1. Why Must Data Protection Start with Data Flow?

An organization developing a SaaS invoicing service might enable encryption on the primary database, enforce authorization checks in the API, and restrict employee access. Yet customer data can still traverse **message brokers, caches, export files, analytics tools, logs, backups, and third-party services**. A well-designed control at the database does not automatically protect copies elsewhere.

Suppose the API only permits tenant A users to read invoices belonging to A. Later, a worker handling export requests uses a service account able to read all tenants; the message queue carries a client-supplied tenant ID; and the CSV file is placed into object storage with a broadly shareable download URL. Testers confirm only that the API returns HTTP 403 for cross-tenant requests and conclude **"customer data is isolated."** That conclusion overlooks the rest of the **data flow**.

A **data flow** describes **where data originates, which components it passes through, what processing it undergoes, who accesses or receives it, what copies exist, and where it goes across its entire lifecycle**. In data protection, data flows form the basis for determining:

1. **Sources and destinations:** Who creates, who receives, and which systems hold originals or copies.
2. **Purpose and scope:** Why data must be moved/transformed, and which fields are genuinely needed.
3. **Trust boundaries:** Which systems, tenants, networks, accounts, organizations, or regions data crosses.
4. **Security risks:** Where data could leak, be tampered with, lost, misused, or accessed without authorization.
5. **Security controls:** Measures required at source, in transit, at destination, and across governance activities.
6. **Assurance evidence:** Checks proving controls work on the actual flow, not merely on paper.

In the **SECURITY_SECURITY_ASSURANCE** module, the focus is on **evidence-based evaluation** that systems meet security objectives—from risk analysis, requirements, and security controls to testing, auditing, and finding remediation. Thus, the **Data flow** lesson does not merely teach diagramming; it explains how to turn a **concrete data flow** into verifiable **security requirements, test cases, evidence, and residual risk decisions**.

> **Core Principle:** You cannot claim a data type is protected across an entire system without knowing its movement paths, copies, and critical access paths within the assessment scope.

## 2. How Do Data Flow, DFD, Data Lineage, and Data Inventory Differ?

| Concept | Question Answered | Typical Artifact | Limitations |
| --- | --- | --- | --- |
| **Data inventory / data catalog** | What data assets exist, who owns them, and how are they classified? | List of datasets, tables, objects, fields, owners, and labels. | Does not fully show which systems data traverses. |
| **Data flow** | Along which paths is data created, transmitted, processed, shared, and destroyed? | Diagrams, flow registers with metadata and lifecycle. | May lack detail if only arrows are drawn. |
| **Data Flow Diagram (DFD)** | Which entities, processes, stores, and flows are involved at a given abstraction level? | Context-level or decomposed DFDs with trust boundaries. | DFDs do not inherently specify every field, retention period, or destination permission. |
| **Data lineage** | Where did a destination dataset/field originate and how was it transformed? | Source -> transformation -> destination links, schema mappings. | Technical lineage may omit business purpose or data contracts. |
| **Data classification** | How sensitive and critical is the data, and what is its CIA impact? | Labels/attributes and approval criteria. | Labels do not themselves enforce permissions or encryption. |
| **Data mapping / processing record** | Who processes which data, for what purpose, and under what responsibilities? | Processing tables, systems, recipients, retention, and obligations. | Governance tables lacking technical routes may miss caches/events/logs. |
| **Threat model** | How could attackers or mistakes exploit components/boundaries? | Scenarios, trust boundaries, controls, and risk decisions. | Does not replace tests and evidence from the running system. |

They **complement each other**. The data catalog shows the "Customer Contact" dataset is Confidential. Data flow shows customer emails traverse the API, event bus, search index, and shipping system. Lineage proves which event populated the warehouse email field. Threat modeling identifies the risk of events routing to the wrong consumer. Security assurance verifies **policies and actual state** at each point.

### Two Levels to Separate

- **Logical flow:** Describes "Invoice Service sends transaction data to Analytics Service" to discuss purpose and permissions.
- **Physical/deployment flow:** Describes APIs, topics, object storage, regions, service accounts, network routes, namespaces, and replication for real-world inspection.

Do not force one diagram to hold every field, yet maintain **traceability** between logical diagrams and physical inventories/flows. If a high-level diagram says "Analytics" while production has three data stores and two vendors, the assessment must extend to the exact receiving endpoints.

## 3. Elements of a Security-Focused Data Flow Diagram

A DFD typically uses the following element types:

| Element | Meaning | Example |
| --- | --- | --- |
| **External entity** | Subject/system outside the processing scope being modeled. | User, Identity Provider, shipping partner. |
| **Process** | Component receiving, processing, transforming, or deciding on data. | Invoice API, Export Worker, ETL Job. |
| **Data store** | Location where data is stored for later use. | Database, bucket, cache, message broker, backup. |
| **Data flow** | Path data takes from a source element to a destination element. | HTTPS API request, queue event, object download. |
| **Trust boundary** | Boundary where trust level, control authority, or accountability changes. | Browser -> API; tenant A -> platform; SaaS -> vendor. |

Arrows in diagrams must specify **data type and direction**. An arrow labeled "HTTPS" describes the channel but not what is inside; "Customer contact subset" is more useful for assessing data minimization. One channel may carry **requests and responses containing different data types**, requiring two flows or separate details when risks differ.

### Why Do Trust Boundaries Matter?

Boundaries are not just firewall gateways. Data can change trust levels when:

- Moving from an **untrusted user** into an API processing valuable data.
- Passing through a **service with a different identity and permissions**.
- Crossing from **tenant A** into a multi-tenant processing component.
- Moving from **production** to staging or a warehouse managed by another team.
- Crossing from the **organization** to external SaaS or partners.
- Moving from a **database** to logs, caches, backups, CDNs, or personal devices.

**Cross-boundary flows require controls on both sides.** TLS protecting transit reduces network eavesdropping/tampering risks, yet does not prove the recipient is permitted to retain the data or that the worker processes the right tenant.

## 4. Metadata Fields Required for Each Flow

Diagrams are easy to view, yet audits require a **data flow register** with traceable details.

| Field | Question | Example |
| --- | --- | --- |
| **flow_id / version** | Which flow is this and what version? | FLOW-INV-EXPORT-03 / rev 4 |
| **business purpose** | Why is the data transferred? | Generate customer-requested invoice file. |
| **source / destination** | Which components produce and receive? | Invoice Service -> Export Worker. |
| **dataset / fields** | Data types and actual fields? | invoice_id, tenant_id, amount, status; no secrets. |
| **classification / impact** | Sensitivity level and CIA? | Confidential, high integrity. |
| **identity / owner** | Which principal processes it and who is accountable? | export-worker identity, service/data owner. |
| **trust boundary** | Does the flow cross privilege or organizational zones? | App service -> broker consumer; SaaS -> partner. |
| **transport / format** | How is it transmitted and in what format? | mTLS, JSON event, batch CSV, HTTPS API. |
| **authorization / purpose** | How is the right user/tenant/purpose verified? | Job created after object-level authorization. |
| **storage / copies** | Is data persisted, cached, retried, or backed up? | Queue DLQ, export bucket, analytics copy. |
| **protection controls** | Which controls apply at source, channel, and destination? | Field allowlist, IAM, encryption, monitoring. |
| **retention / deletion** | How long kept, where deleted, how are copies handled? | Job TTL, lifecycle rule, supplier obligations. |
| **tests / evidence** | How was it assessed and which release was checked? | AUTHZ-05, DATA-MIN-02, test report, config snapshot. |
| **exception / risk** | What remains unexamined or non-compliant? | Vendor log retention unverified, finding F-17. |

### One Data Flow Line Is Not One API Route

A single HTTP endpoint may read a cache, query a database, emit an event, and return a response; these represent **multiple flows with distinct purposes, assets, and controls**. A batch job may export data to multiple destinations without its own HTTP endpoint. Therefore, decompose by **paths and security decisions**, not merely by counting APIs.

## 5. Risk-Driven Data Flow Mapping Process

A practical eight-step workflow:

1. **Finalize objectives and scope:** Systems, data, tenants, environments, storage regions, and stakeholders.
2. **Build inventory:** Datasets/fields, data owners, apps, stores, events, files, vendors, service accounts.
3. **Draw context-level DFD:** System entities, boundaries, and major inbound/outbound flows.
4. **Decompose high-risk flows:** Exports, payments, privilege changes, analytics, backups, logs, file downloads.
5. **Attach classification, purpose, trust boundaries, authorization, and data minimization** to each flow.
6. **Identify risk scenarios and define controls:** Confidentiality, integrity, availability, privacy, and lifecycle.
7. **Inspect reality:** Code/config/schemas, sanitized traces, access tests, data sampling, logs, and vendors.
8. **Store evidence, handle findings, and update maps:** New events, schemas, consumers, vendor changes, or purpose changes must trigger reviews.

### Do Not Draw Every Detail Immediately

Start at the system level, then **drill down by sensitivity and impact**. If the primary risk is customer data export, prioritize mapping the export path from user to file and all copies. A public website may focus more on integrity, content provenance, and availability.

Still record **scope exclusions** so "what was inspected" is never misconstrued as "the entire system."

## 6. Context-Level Data Flow: SaaS Invoicing System

Hypothetical example: An Invoice SaaS application enables multiple businesses to create, store, look up, export invoices, and analyze metrics. Customers can download files; partners receive a restricted field subset to perform business tasks.

~~~mermaid
flowchart LR
    U["Customer / Browser"] -->|Login, requests, invoice data| API["Invoice SaaS API"]
    IDP["Enterprise IdP"] -->|Authentication info| API
    API -->|Controlled read / write| DB[("Invoice Database")]
    API -->|Processing request with tenant/job ID| MQ[("Message Broker")]
    MQ --> WORK["Export / Analytics Workers"]
    WORK -->|Controlled export files| OBJ[("Object Storage")]
    WORK -->|Transformed minimal data| WH[("Analytics Warehouse")]
    API -->|Approved subset| EXT["External Partner"]
    DB -->|Snapshot / backup| BK[("Protected Backups")]
    API -->|Security events / metrics| LOG[("Logging / SIEM")]
    U <-->|File after authz check| OBJ
~~~

### What This Diagram Does Not Prove

- Whether the API flow **actually** enforces the right tenant's objects.
- Whether the broker receives full sensitive payloads or metadata only.
- How broad the export worker's database privileges are.
- Whether object storage has public download links or CDN exposure.
- Whether analytics retains unnecessary customer identifiers.
- Whether backups and logs have copies outside the depicted regions.
- Whether the supplier stores or forwards data to other organizations.

Thus, a DFD is an **input for security questions**, not proof of control effectiveness.

### Boundaries in the Example

**TB-1 Browser <-> API:** User-supplied data can be tampered with; requires authentication, authorization, input validation, and session controls.

**TB-2 IdP <-> API:** Federation boundary; the API trusts verified authentication assertions yet must still make authorization decisions on invoices.

**TB-3 API <-> DB:** High-value data; service identities, tenant-scoped queries, database grants, and auditing.

**TB-4 API <-> Broker <-> Worker:** Payloads may be replayed, altered, delayed, or delivered to the wrong consumer; requires trusted sources, idempotency, and worker permissions.

**TB-5 SaaS <-> Partner:** External party controls the receiving environment, purpose, and retention.

**TB-6 Database <-> Backup/Analytics/Log:** Copies may live longer, hold different permissions, or contain more data than expected.

## 7. Decomposing a Critical Flow: Invoice Export

Exporting is a classic example of a **data path extending beyond API reads**.

~~~mermaid
sequenceDiagram
    participant U as User tenant A
    participant API as Invoice API
    participant DB as Invoice DB
    participant Q as Queue
    participant W as Export Worker
    participant S as Object Storage
    U->>API: POST /exports (filter, tenant context)
    API->>API: Authn, export permission, and policy
    API->>DB: Create job bound with tenant, actor, scope
    DB-->>API: Job ID
    API->>Q: Notify job ID / minimal metadata
    API-->>U: 202 Accepted + Job ID
    Q-->>W: Receive job
    W->>DB: Read job; verify scope; query tenant A data
    DB-->>W: Permitted field subset
    W->>S: Write protected file and TTL metadata
    W->>DB: Update job status / audit
    U->>API: GET /exports/{jobId}/download
    API->>API: Verify principal, tenant, permission, TTL
    API-->>U: Time-bound download grant / controlled download
    U->>S: Download file via granted mechanism
~~~

### Never Trust Tenant ID in Events as Authorization Proof

Clients may submit untrusted `tenant_id` values. Upon job creation, the server should bind **tenant and actor from the verified context**, persist required scopes, and evaluate permissions at appropriate points. The worker reads the job from a trusted source and verifies processing eligibility. Never allow callers to swap tenants inside a message and trick a service-account worker into reading cross-tenant.

### Asynchrony Changes Status Semantics

HTTP 202 **Accepted** only means the request was accepted per design; it does not mean the **file is complete**, permissions were checked at every step, or data was securely delivered. Distinguish:

- **EXPORT_REQUESTED / ACCEPTED:** Request/job approved.
- **EXPORT_STARTED:** Worker began execution.
- **EXPORT_COMPLETED / FAILED:** Final job outcome.
- **DOWNLOAD_GRANTED / DENIED:** Decision at file access time.
- **OBJECT_ACCESSED:** If storage supports proper tracing, correlatable with job/session.

A job may retry or run twice; a download link might be opened from elsewhere. **Data flow assurance** must span events, job states, file creation time, link issuance paths, and actual download paths.

## 8. Data Classification and Processing Purpose per Flow

Not all data in a flow shares the same sensitivity. Combine **data classification, CIA attributes, and business need**.

| Dataset / Field | Example Sensitivity | Typical Purpose | Control Point |
| --- | --- | --- | --- |
| Public product catalog | Public after approval | Display to any visitor | Protect integrity and publication source. |
| Invoice ID + tenant ID | Internal/contextual sensitivity | Resource identification and isolation | Do not leak tenant or permissions via IDs; object-level authz. |
| Full invoice | Confidential in hypothetical scenario | Process and provide records to authorized actors | Least privilege, encryption, export, and retention. |
| Customer email/address | Personal data in many contexts | Send invoices or contact per approved purpose | Data minimization, recipient limits, lifecycle. |
| Grouped revenue totals | Potentially business-confidential | Management/analytics reporting | Check small-group inference risk and recipient permissions. |
| API key, signing key | Highly sensitive authentication secret | System authentication or signing | Exclude from analytics/logs/events; dedicated secret/key management. |
| Audit/security event | May contain sensitive user/system details | Detection, investigation, control verification | Field limits, SIEM permissions, integrity, and retention. |

These tiers are **illustrative**; organizations need formal classification criteria and authorized approvers. Data with low confidentiality may still carry **high integrity or availability** needs, such as public pricing powering transactions.

### Classification at the Destination May Differ

When two datasets are joined, seemingly anonymous data may become identifiable or commercially revealing. Analytics extracts must be evaluated **based on actual destination contents and linkability**, rather than blindly keeping an "Internal" label from a single source field.

## 9. Data Minimization and Schema Contracts

**Data minimization** requires limiting collected, transmitted, and retained data to what is necessary for the approved purpose. In data flows, this principle must be verified **at every transition**, not only on input forms.

### Common Pitfall: Using an Entire Entity as Payload

Invoice Service has an entity holding email, address, internal notes, and payment history. When emitting an "Invoice Paid" event, the developer serializes the whole entity onto the broker. The analytics consumer only needs `tenant_id`, `invoice_id`, `amount`, and timestamp, yet receives everything else.

**Risk:** Sensitive data replicates across topics, dead-letter queues, debug logs, and consumers. Future schema additions inadvertently push new fields to every subscriber.

### Designing Event Contracts with Allowlists

~~~json
{
  "event_type": "INVOICE_PAID",
  "schema_version": 2,
  "event_id": "event-demo-482",
  "occurred_at": "2026-11-28T02:00:00Z",
  "tenant_id": "tenant-a",
  "invoice_id": "invoice-008",
  "amount_minor": 125000,
  "currency": "VND"
}
~~~

This is an **illustrative payload**, not a real record. IDs should come from trusted sources with sensitivity reviewed. `amount_minor` represents minor currency units per chosen business rules; real systems require precision definitions and validation.

### What a Data Contract Must Specify

1. **Producer/consumers and purpose** of the event.
2. **Permitted fields**, types, optionality, semantics, and version.
3. **Prohibited fields**, e.g., secrets, tokens, unnecessary personal data.
4. **Classification** and channel/topic protection requirements.
5. **Schema change mechanism** and compatibility testing.
6. **Retention, retries, DLQs**, and behavior on malformed payloads.
7. **Authorization/tenant context:** Trusted source for tenant and resource references.
8. **Evidence:** Contract tests, sample checks, and consumer inventory management.

### Essential Test

When adding a field to the source entity, run a test proving that field **does not automatically appear in the event payload**. Data flows must never expand merely because of default object serialization.

## 10. Authentication and Authorization at Every Decision Point

Never rely on one permission check at the start of a flow to assume every downstream component is safe.

### Three Separate Questions

- **Who is the actor?** User, service principal, batch identity, partner?
- **What may the actor do?** Read, write, delete, export, publish, subscribe, or download?
- **On which data?** Which tenant, object, field, purpose, time, and conditions?

Multi-tenant systems must be especially vigilant against **cross-tenant data leakage**.

### Layered Controls

| Layer | Example Control | Failure Scenario if Missing |
| --- | --- | --- |
| Browser/API Gateway | AuthN, session, route protection, rate limiting. | Unauthenticated actor calls sensitive endpoint. |
| Application service | Object-level authz, tenant binding, action limits. | User with valid token reads another tenant's object. |
| Queue/broker | Producer/consumer ACLs, topic isolation, payload verification. | Job routed to unauthorized consumer or forged. |
| Worker | Service identity permissions, job & tenant context checks, query limits. | Over-privileged worker trusts arbitrary `tenantId` in message. |
| Database | SQL permissions, query scoping, row-level policies if suitable. | An app bug leads to reading a massive dataset. |
| Object storage/CDN | Bucket/IAM policies, link issuance authz, expiry, access audits. | User B uses User A's file download link. |
| Analytics/reporting | Workspace rights, dataset-level access, export limits. | Analytics staff view unnecessary fields. |
| Vendor integration | Partner identity, data scope, processing terms. | Partner receives beyond purpose or retains too long. |

**A control at one layer may serve as defense in depth, not a total substitute for another layer.** For example, database row-level security can supplement application tenant checks, yet must be carefully designed for connection pools and service accounts; never assume DB policies protect all export paths without testing.

## 11. Java/Spring Boot: Protecting Data Flows in Applications

In Java applications, developers must avoid exposing a **multi-field entity** as public JSON or out-of-scope events. Use **explicit DTOs**, query projections, and clear authorization.

### Example: Reading an Invoice with Tenant Scope

~~~java
// VerifiedPrincipal, InvoiceRepository, Invoice, and InvoiceView
// are application-designed components illustrating the protection flow.
@Service
public class InvoiceReadService {
    private final InvoiceRepository repository;

    public InvoiceReadService(InvoiceRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public InvoiceView readInvoice(UUID invoiceId, VerifiedPrincipal actor) {
        String trustedTenant = actor.tenantId();
        if (trustedTenant == null || !actor.mayReadInvoice()) {
            throw new AccessDeniedException("Not authorized");
        }

        Invoice invoice = repository
                .findByIdAndTenantId(invoiceId, trustedTenant)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND));

        // DTO contains only fields authorized for display.
        return new InvoiceView(
                invoice.getId(),
                invoice.getIssueDate(),
                invoice.getAmount(),
                invoice.getStatus());
    }
}
~~~

**Safety conditions:** `actor` must come from a **verified security context**, not a client-supplied object or self-declared tenant header. Check authorization by action and object; notice email, address, and other sensitive fields are deliberately omitted from the returned DTO.

### Data Flows to Test

- Tenant A user reads authorized invoice A -> returns only permitted fields.
- Tenant A user requests invoice B -> no contents of B appear in responses, logs, or errors.
- Principal without permission or missing tenant -> denied.
- Another service calls internal API -> service identity and tenant permissions still checked.
- Export/batch endpoints -> must have dedicated tests; never infer safety from GET success.
- Cache/search indexes -> do not return cross-tenant results due to flawed cache keys or filters.

### Code Review Must Go Beyond Controllers

Inspect repository/query layers, serialization, async events, mappers, exception handling, and caching. A controller with proper role annotations yet backed by a worker running unrestricted SQL still creates an insecure data flow.

## 12. Encryption and Data Protection Across States

Data flows are commonly examined across three states:

| State | Typical Risk | Controls to Evaluate |
| --- | --- | --- |
| **In transit** | Eavesdropping/tampering on networks, connecting to wrong endpoints. | TLS/mTLS or appropriate protection, peer auth, endpoint verification, blocking unapproved channels. |
| **At rest** | Unauthorized access to stores, snapshots, disks, or objects. | Suitable encryption, IAM/storage policies, key protection, copy controls. |
| **In use** | App logic, processes, or privileged actors exposing data. | Authorization, scoped service identities, data minimization, hardening, and behavioral testing. |

### Encryption Does Not Replace Authorization

A worker can read encrypted data if it holds database and decryption key access. If the worker queries the wrong tenant, encryption at rest will not prevent that disclosure.

### Key Management Is Its Own Data/Permission Flow

When evaluating encryption, examine:

- Who or which service has permission to **use the key**, not just where the key sits.
- Is there separation between key administration and data retrieval where needed?
- How do key rotation, backup, recovery, and revocation affect older data?
- Which keys and permissions do copies/warehouses/exports use?
- Are permission changes or key operations audited?

**Evidence** must include transport configs, storage, KMS/secret policies, negative access tests, and post-change results. An `"encryption: enabled"` flag does not establish end-to-end data flow protection.

## 13. Data Transformation: Masking, Tokenization, Pseudonymization, and Aggregation

Transforming data can lower risk before sending it to another environment, yet must be verified against its intended purpose.

| Approach | Example | Points to Watch |
| --- | --- | --- |
| **Masking** | Show only the last few characters of an identifier. | UI masking does not protect APIs, raw data, or other events. |
| **Pseudonymization** | Replace customer IDs with pseudonymous IDs using a separate lookup table. | Data remains re-identifiable given the lookup table or auxiliary sources. |
| **Tokenization** | Replace sensitive numbers with tokens mapped via a vault. | The vault and detokenization API become critical assets to protect. |
| **Aggregation** | Sum orders by group. | Small groups or filters may infer individual info; check disclosure. |
| **Synthetic data** | Generate fake orders for testing. | If derived from real data, check memorization/leakage risks. |
| **Redaction** | Strip unnecessary fields before sending to logs/reports. | Must test error paths and debug modes as well. |

### Accountability at Transformation Points

An ETL job must not merely succeed; it needs a **data contract and tests** ensuring destination data has the right types, minimum fields, and no banned fields. If transformed outputs feed multiple datasets, lineage must document recipients and post-transformation classification.

**Never equate pseudonymization with anonymization.** Re-identifiability depends on remaining fields, lookup tables, external sources, and context; privacy conclusions require qualified specialist assessment.

## 14. Analytics, ETL, and Data Used for AI

Analytics pipelines are often bolted on after an app goes live, easily becoming massive data-replication channels.

### Questions Before Creating an Analytics Dataset

1. What is the analytical goal; is individual-level data actually needed?
2. Which fields are used, and **which must be excluded**?
3. Which consumers may read, export, or join with other sources?
4. Is data transformed, aggregated, or partitioned by tenant?
5. Are access permissions broader than the production database?
6. How long is data retained, how is it deleted, and how are changes synced?
7. Does the analytics or AI provider retain data, use it to improve models, or pass it along under what terms?
8. Are there tests for schema drift, PII leakage, authorization, and access auditing?

### Failing Scenario

Invoice Service emits `INVOICE_PAID` events packed with customer email and address. The analytics pipeline copies every field into the warehouse, and dashboards are shared company-wide. The original API still enforces authorization, yet the **downstream data flow created an independent disclosure path**.

**Remediation:** Constrain event schemas at the source, strip fields in ETL, enforce dataset permissions, handle already-ingested copies, and audit consumers; verify retention and deletion capability. Never rename columns or encrypt the warehouse and claim data minimization passes.

### Data Flows to AI/ML

If customer data enters training, retrieval, prompts, or logs of an AI tool, establish **purpose, data source, usage rights, processing location, retention, vendor rights, and output-leakage risks**. Never assume prompt data is "not stored" or transient within the request. The core challenge remains **data flows and recipient accountability**, accompanied by specialized threat scenarios requiring evaluation.

## 15. Logging, Tracing, and Observability Data

Logs and traces help security assurance verify where data went, yet they can also **replicate sensitive data** into observability platforms.

### Fields to Keep Out of Logs

- Passwords, OTPs, session cookies, access/refresh tokens, private keys, or API secrets.
- Full requests/responses containing customer profiles or document contents.
- Connection strings with passwords, signed download URLs, or secrets in query strings.
- Event payloads carrying sensitive data unnecessary for investigation.

Instead of logging raw payloads, emit **event type, source, verified actor/tenant, resource reference, outcome, timestamp, request/job ID, and reason code** per an event contract.

### Tracing Is Not Automatically an Audit Trail

A trace may show the API called a worker, yet fail to prove **which user was authorized to export**, which file was generated, who downloaded it, or the final outcome after retries. Audit events for sensitive actions must be emitted at the exact decision/business boundary.

### Logging System Evidence

- Event contracts and sensitive-field inspections.
- Log injection and redaction tests.
- Log read/export permissions, retention, and integrity.
- End-to-end checks from source -> collector -> storage -> SIEM.
- Monitoring for silent sources, backlogs, ingestion lag, and parser errors.

**No logs of unauthorized access** do not prove unauthorized access did not occur, especially when log coverage or retention has not been verified.

## 16. Backups, Caches, Retries, and Hidden Copies

Hard-to-see copies can shatter the assumption that "data lives in just one database."

| Copy / Path | Risk | Control and Verification |
| --- | --- | --- |
| **Cache** | Returns another tenant's data due to under-scoped cache keys or unclear retention. | Scope keys by tenant/permission where needed, invalidation, negative tests. |
| **Message queue** | Payloads linger, wrong consumer receives them, or broad subscribe rights. | Message schemas, ACLs, retention, replay/idempotency tests. |
| **Dead-letter queue (DLQ)** | Failed sensitive messages retained and widely read by operators. | DLQ permissions, retention limits, redaction where appropriate, retry/cleanup handling. |
| **Search index** | Copy lacks object-level authorization or missed deletion commands. | Index permissions, filter/tenant tests, sync/deletion lag. |
| **Object export** | Broad download links, overly long expiry, files outliving need. | Access tests, appropriately short-lived links, storage policies, lifecycle. |
| **Database snapshot/backup** | Source-deleted data persists in copies; overly broad restore permissions. | Backup encryption, IAM, retention, restore drills, and post-recovery procedures. |
| **Observability pipeline** | PII/secrets copied into logs, traces, and vendors. | Field minimization, controlled sampling, access reviews, scan tests. |
| **Developer/test copy** | Production data downloaded to laptops or weakly protected staging. | Prefer synthetic data, approvals, masking, and lifecycle checks. |
| **Partner downstream** | Recipient re-shares or retains beyond agreed schedule. | Contracts/terms, data transfer register, partner evidence, and incident handling. |

### "Copy" Does Not Mean "Same Access Level"

A backup may be encrypted and stored in another region; a search index may be queried by an analytics app; a DLQ may be viewed only by ops staff. **Each destination has distinct principals, permissions, retention, and evidence**, even when data originated from one table.

## 17. Retention, Deletion, and Data Post-Deletion Request

Data protection must span the **entire lifecycle**; an arrow ending at storage with no deletion mechanism is an incomplete data flow.

### Questions for Every Copy

- How long must data be kept per purpose and applicable obligations?
- Who holds authority to place holds or extend retention?
- Do caches, indexes, warehouses, logs, archives, exports, and partners have separate schedules?
- Upon deletion at the source, how do delete instructions propagate to copies?
- Upon restoring from backup, does deleted data get reintroduced?
- Is there evidence of jobs, results, errors, retries, and completion timestamps?

### Distinguishing Three Events

1. **Delete requested:** Request received; does not prove data is gone.
2. **Delete applied:** A system executed deletion/anonymization per rules.
3. **Delete verified:** In-scope destinations checked or supported by verified process evidence.

A deletion request may face **legal limits, contracts, record-keeping purposes, or holds**. Do not impose a uniform duration across all data types; verify actual applicable obligations with designated specialists.

### Backups and Restores Are Special Cases

Do not promise immediate deletion across every backup if storage mechanics do not support it. Backup expiry schedules, restore restrictions, post-restore deletion-list reapplication, and obligation/exception records may be needed. Assurance conclusions must state **what is verifiable immediately and what depends on retention lifecycles**.

## 18. Third Parties, Processing Regions, and Shared Responsibility

When data flows to cloud services, suppliers, or external organizations, the boundary is not merely an API: **infrastructure ownership and protection responsibilities have shifted**.

### Data Transfer Checklist

1. **Recipient:** Legal entity, system, account, sub-processors if relevant.
2. **Purpose and data fields:** Strictly aligned with approved needs?
3. **Geographic/regional scope:** Where is data stored, processed, replicated, or backed up per contracts and architecture?
4. **Permissions/secrets/endpoints:** Who may call, API scopes, and authentication mechanisms?
5. **Channel and destination protection:** Transport configs, encryption, access policies, logging, and retention.
6. **Reconciliation:** Send/receive outcomes, failure handling, retries, idempotency, and duplicates.
7. **Retention/onward sharing:** Applicable conditions, limits, and evidence?
8. **Deletion/termination:** Procedures for handling copies and confirming closure?
9. **Incidents/monitoring:** Notification contacts, investigation, and evidence preservation terms.

### Obligation Scope Must Not Be Guessed

Transfers of personal, payment, or sector-specific data carry differing obligations by **jurisdiction, contract, data type, and processor**. Never assume cross-border flows are inherently valid or invalid; coordinate with privacy/legal and verify texts, versions, and applicability scope.

### Shared Responsibility Does Not Shift All Accountability to Vendors

A cloud provider may manage underlying infrastructure while the organization remains accountable for **permission configs, payload contents, data minimization, purpose, retention, and consumer inventories**. Vendor assurance reports must be reviewed for **scope, period, and controls actually operated by the vendor**, without replacing customer-side configuration checks.

## 19. Data Integrity and Availability in Asynchronous Transfers

Data flows do not involve confidentiality alone. When events are duplicated, dropped, delayed, or reordered, systems can **corrupt financial state** or fail business operations.

### Typical Risks

- **Replay/duplicate:** Same payment or export command executes multiple times.
- **Out-of-order:** Cancellation event arrives before or after creation in an unexpected sequence.
- **Partial failure:** DB commits yet event fails to send, or event sends while transaction rolls back.
- **Queue backlog:** Sensitive data lingers longer than expected; delayed processing causes drift.
- **Schema mismatch:** Consumer misparses fields or bypasses policies upon version upgrades.
- **Consumer permissions:** Worker lacks topic authorization yet overly broad ACLs allow subscription.

### Corresponding Controls

| Risk | Design Control | Verification Evidence |
| --- | --- | --- |
| Duplicate processing | Event ID, idempotency key, and idempotent side effects. | Duplicate-send tests, reconciliation showing no double transactions. |
| Lost event on DB commit | Transactional outbox or equivalent durable mechanism where suitable. | Crash test between commit/send, reconcile outbox and queue. |
| Delivery to unauthorized consumer | Broker IAM/ACL, environment/tenant scoping. | Negative subscribe/publish tests, config snapshots. |
| Tampered/spoofed message | Authenticated producer, channel/message integrity where needed, validation. | Spoofed-producer/payload-tamper tests, log inspection. |
| Out-of-order processing | Sequence/version rules, reconciliation, and conditional update rules. | Reorder tests, correct final state. |
| Delivery or processing failures | Bounded retries, permissioned DLQs, alerts, manual reconciliation. | Consumer outage tests, backlog/lag metrics, DLQ handling. |

**Never assume a broker guarantees end-to-end exactly-once delivery.** Depending on systems and transaction boundaries, consumers may see duplicates or side effects occurring before acknowledgment. Data flows must verify **final business outcomes**.

## 20. From Data Flow to Threat Model and Security Requirements

A data flow register delivers assurance value only when **each risk point becomes a verifiable requirement**.

| Data Flow | Threat Scenario | Requirement | Control | Evidence |
| --- | --- | --- | --- | --- |
| Browser -> Invoice API | User A spoofs tenant B or guesses invoice ID. | Object-level and tenant authorization before returning data. | Trusted principal, tenant-scoped queries, deny by default. | Negative A/B tests, response checks, audit events. |
| API -> broker -> worker | Tenant ID or job payload tampered/replayed. | Worker processes only verified jobs with duplicate protection. | Trusted-source job records, ACLs, idempotency. | Replay/tamper tests, worker logs, reconciliation. |
| Worker -> export storage | File has public download path or uncontrolled TTL. | Only authorized principals download within permitted window. | Storage IAM, download authz, lifecycle. | Negative download test, policy/config readback. |
| Event -> analytics | Consumer receives sensitive fields beyond purpose. | Only allowlisted fields traverse pipeline and exist at destination. | Data contract, ETL validation, dataset IAM. | Schema tests, field diffs, destination data scans. |
| API -> partner | Recipient gets excess data or re-shares. | Approved purpose, scope, permissions, retention, and incident path. | Field allowlist, processing agreements, API IAM. | Transfer records, sampled payloads, partner assessment. |
| DB -> backup | Backup read/deleted or unrecoverable. | Copies protected and recoverable per BIA. | Backup IAM/encryption, restore runbook. | Negative access test, restore drills, RTO/RPO. |
| Service -> logs | Tokens/PII written to observability platform. | Minimize logged data and control access/retention. | Structured logging, redaction, SIEM IAM. | Canary tests, log samples, access reviews. |

### Separating Design Claims from Operational Claims

**Design claim:** "The export flow uses jobs bound to tenants from verified principals; workers and storage check permissions per design."

**Operating claim:** "Within the evaluated release and period, in-scope export paths denied cross-tenant access, files were stored with appropriate permissions, and events reached log stores completely across executed tests and observations."

Diagrams and code reviews support **design**; concluding on operations requires **live tests, configs, and telemetry**, paired with limitations.

## 21. Security Assurance with Claim - Argument - Evidence (CAE)

### Illustrative Claim

"In Invoice SaaS release 2.8, audited tenant invoice data flows exclusively through registered paths; export and analytics flows enforce authorization and data minimization per requirements; all in-scope copies carry appropriate permission and retention policies."

### Argument

1. Data asset inventories and physical flows are reconciled against application, queue topics, storage, warehouse, and provider configs.
2. The flow register defines fields, tenants, purposes, owners, and boundaries.
3. Access/field contracts are enforced at API, worker, ETL, and storage layers.
4. Tests cover valid paths, denied access, payload tampering, schema drift, and copy deletion.
5. Configurations/telemetry are monitored, and findings are remediated and retested.

### Evidence

- Approved flow diagrams and **timestamped inventories**.
- API, event, and ETL schemas; actual field lists at destinations.
- IAM policies, service identities, broker ACLs, storage access settings.
- Integration/security tests and deployment results for the inspected release.
- Protected logs/audits, correlating job IDs and request IDs.
- Retention checks, source/destination deletion, backup/restore checks.
- Partner data transfer records and obtainable recipient evidence within scope.
- Findings, exceptions, remediation, retests, and residual risk decisions.

**Failure in one critical link requires narrowing the end-to-end claim or attaching a finding.** Passing API authorization is insufficient if file download URLs are shareable without limits; passing storage encryption is insufficient if data flows to an out-of-purpose warehouse.

~~~mermaid
flowchart TD
    A["Data asset + business purpose"] --> B["Inventory + Data flow + Trust boundaries"]
    B --> C["Threats, obligations, CIA impact"]
    C --> D["Requirements + controls by flow"]
    D --> E["Tests + observed state + evidence"]
    E --> F{"Claim satisfied within scope?"}
    F -- "Yes" --> G["Time-scoped assurance conclusion"]
    F -- "No / missing evidence" --> H["Finding / action / risk decision"]
    H --> I["Remediation + retest"]
    I --> E
    G --> J["Monitor schema, consumer, tenant, vendor changes"]
    J --> B
~~~

## 22. Sample Data Flow Register in YAML

The following sample illustrates **one specific flow** with requirements, controls, and evidence; it is neither a directly usable system config file nor lesson metadata.

~~~yaml
flow_id: FLOW-INV-EXPORT-03
version: "4-example"
system: invoice-saas
environment: production
business_purpose: "Generate requested invoice export for authorized tenant"
data_asset:
  id: invoice-records
  classification: Confidential
  fields_allowed:
    - invoice_id
    - issue_date
    - amount
    - status
  fields_forbidden:
    - access_token
    - payment_secret
source:
  service: invoice-api
  owner_role: Invoice Service Owner
destination:
  service: export-worker
  storage: protected-export-bucket
  owner_role: Export Service Owner
trust_boundaries:
  - user_to_api
  - api_to_broker
  - broker_to_worker
  - worker_to_object_storage
processing:
  identity_source: verified_principal
  tenant_scope: server_side_job_record
  queue_payload: job_id_only_where_sufficient
  export_authorization: object_and_action_level
  file_download: authorized_time_bound_access
copies:
  - broker_retry_or_dlq
  - export_file
  - operational_audit_event
controls:
  - id: CTRL-AUTHZ-EXPORT-01
    objective: "Deny cross-tenant export and download"
  - id: CTRL-DATA-MIN-02
    objective: "Export only approved fields"
  - id: CTRL-STORE-03
    objective: "Protect files and enforce approved lifecycle"
retention:
  rule_reference: "approved-export-retention-schedule"
  copy_deletion: "include export files and queue copies as applicable"
tests:
  - negative_cross_tenant_download
  - forged_tenant_context
  - schema_field_allowlist
  - export_file_expiry_and_access
evidence:
  - "restricted://assurance/export/release-2.8/config"
  - "restricted://assurance/export/release-2.8/tests"
known_gaps:
  - "CDN path to be assessed separately if enabled"
review_triggers:
  - new_export_field
  - new_consumer_or_storage_path
  - tenant_authorization_change
  - retention_policy_change
~~~

These IDs, paths, values, and statuses are **hypothetical educational examples**, not real evidence. In operation, add timestamps, config/commit/deploy IDs, inspection methods, approvers, actual test outputs, and exception records.

## 23. End-to-End Testing Plan by Data Flow

Testing at each node must not merely check "service returns HTTP 200." Verify **where data may go**, **where it must not go**, **where it persists**, and **who holds access rights**.

| Test ID | Scenario | Expectation and Evidence |
| --- | --- | --- |
| **DF-01** | Client sends tenant B in request while authenticated under A. | API refuses to swap trusted tenant; reads no tenant B data. |
| **DF-02** | User A reads invoice B via guessable ID. | Denied; response, errors, and logs leak no contents of B. |
| **DF-03** | Producer sends job message with altered tenant. | Worker refuses to process data outside trusted job/tenant scope. |
| **DF-04** | Duplicate event/job sent in queue. | Causes no unintended side effects; results reconcile cleanly. |
| **DF-05** | Consumer receives malformed schema or added field. | Contract test detects mismatch; sensitive fields do not enter analytics. |
| **DF-06** | Export generates CSV with unapproved info. | Inspect actual file contents: strictly allowlisted fields only. |
| **DF-07** | User B knows file URL given to User A. | Download fails without appropriate authorization. |
| **DF-08** | Object storage or CDN has public configuration. | Controls detect/block per baseline; test effective access. |
| **DF-09** | Debug logging enabled with synthetic canary token in request. | Token does not appear in in-scope app logs, pipelines, SIEM/traces. |
| **DF-10** | Data deleted at source. | In-scope copies deleted/anonymized per schedule/workflow; document limits. |
| **DF-11** | Analytics consumer loses or changes permissions. | Only authorized principals access the dataset; changes audited. |
| **DF-12** | Vendor API errors out; job retries. | Retries do not send extra fields or duplicate transactions outside rules. |
| **DF-13** | Backup storage unavailable or key missing. | Restore drills/negative tests reveal risks and address per RTO/RPO. |
| **DF-14** | Broker DLQ holds sensitive failed messages. | ACLs, retention, access audits, and cleanup match requirements. |
| **DF-15** | New consumer or field added to event. | Triggers review of classification, contract, permissions, and evidence. |
| **DF-16** | An event source or collector goes silent. | Health monitoring detects silence; prevents false compliance from missing data. |

**Categorize results** as PASS, FAIL, PARTIAL, NOT TESTED, NOT APPLICABLE (with rationale), EXCEPTION, and EVIDENCE MISSING. If partner configurations cannot be inspected, never mark "PASS" solely on unsubstantiated assurances.

### Avoid Disruptive Production Testing

Never intentionally send real cross-tenant data or make sensitive production files public outside approved workflows. Use **synthetic data, sandboxes, equivalent staging environments, and tightly scoped tests**; verify production via configs, telemetry, and approved safe checks.

## 24. Case Study: Customer Data Leaking into Analytics Warehouse

### Context

Invoice SaaS wants monthly revenue summaries. The analytics team assumes it receives only `invoice_id`, `amount`, and `period`, yet a new version of `INVOICE_PAID` events includes `customer_email` after Invoice Service enabled an automatic serializer for the whole entity.

The warehouse stores emails, dashboards allow exporting them, and retention exceeds the transactional database. The previous high-level DFD only showed "Invoice Service -> Analytics" without **field-level lineage** or copies.

### Step 1 — Identify the Unmet Claim

**Initial claim:** "Analytics processes only fields required for revenue aggregation."

**Contradicting evidence:** Schema scans and sample warehouse records show the `email` field. This is a **data minimization control failure** within the tested scope, not just a missing diagram detail.

### Step 2 — Assess Scope and Risk

Data and security teams determine:

- When the field appeared in events and which consumers received it.
- Where emails were stored: topics, DLQs, warehouse, backups, report exports, logs.
- Who has view/export rights on the dataset, access logs, and available log retention limits.
- Processing purposes, recipient agreements, and applicable data obligations.
- Likelihood of out-of-scope sharing; never assume "nobody looked" merely due to missing logs.

### Step 3 — Containment and Remediation

**Containment:** Restrict dataset/export permissions if at risk, pause offending consumers or fields via controlled processes, and preserve necessary evidence.

**Source remediation:** Replace automatic entity serialization with an event DTO allowlist, add schema contract tests, and require reviews on field changes.

**Destination remediation:** Remediate unauthorized data across warehouse, queues, DLQs, and reports per schedules and obligations; audit permissions, retention, and downstream consumers; track prior exports.

**Root cause:** Schema rules lacked an owner and negative tests for sensitive fields, rather than simply "a developer forgot to remove email."

### Step 4 — Retest

| Test | Expected | Evidence to Retain |
| --- | --- | --- |
| New `INVOICE_PAID` event | No email/address or prohibited fields. | Contract test, synthetic event sample. |
| Analytics transform | Generates only data serving aggregation purpose. | Mapping, output schema, warehouse sample. |
| Dataset permissions | Personnel without a duty cannot access sensitive data. | Negative access tests, IAM policies. |
| Historical copies | Handled per approved plan with clear boundaries. | Deletion/retention records, reconciliation report, exceptions. |
| Future schema change | Adding a source field does not auto-propagate to events. | Regression test adding a canary field. |

### Step 5 — Assurance Conclusion

A responsible conclusion:

> "In the post-remediation release, prohibited fields do not appear in events or the warehouse across inspected flows; dataset read permissions meet criteria. Historical copies at partner systems remain unreconciled, so that portion stays an open finding/risk for owner resolution."

Never rewrite this to "data is completely protected" while unverified portions remain.

## 25. Ownership, RACI, and Cross-Team Coordination

Because a data flow can span multiple teams, ownership must be clear from source to destination.

| Role | Responsibility |
| --- | --- |
| **Data/business owner** | Defines purpose, data types, sensitivity, usage scope, and approves sharing within authority. |
| **Service owner / producer** | Maintains output schemas, source authentication/authorization, tests, and controlled changes. |
| **Consumer/warehouse owner** | Accountable for permissions, destination data minimization, retention, derived data, and evidence. |
| **Platform/cloud owner** | Protects brokers, IAM, storage, encryption, backups, monitoring, and pipeline health. |
| **Privacy/legal/compliance** | Advises on processing purposes, obligations, contracts, retention, and sharing within scope. |
| **Security architect/threat modeling** | Defines boundaries, trust assumptions, threat scenarios, and requirements. |
| **Control owner** | Accountable for design/operation of an assigned control. |
| **Security assurance/assessor** | Evaluates coverage, test methods, evidence quality, and scoped conclusions. |
| **Risk owner** | Decides treatment/acceptance of residual risk per delegation without replacing control owners. |
| **Incident response** | Coordinates investigation, containment, and evidence during data incidents. |

### Illustrative RACI for Invoice -> Analytics Events

**R** = Responsible; **A** = Accountable; **C** = Consulted; **I** = Informed.

| Activity | Producer owner | Consumer owner | Data owner | Assurance | Risk owner |
| --- | :---: | :---: | :---: | :---: | :---: |
| Finalize event fields & producer constraints | **A/R** | C | C | C | I |
| Finalize dataset purpose & required fields | C | **R** | **A** | C | I |
| Implement ETL, warehouse rights & retention | C | **A/R** | C | C | I |
| Independently test flows & evidence | C | C | C | **A/R** | I |
| Decide residual risk exceeding thresholds | C | C | C | C | **A/R** |

Specific RACIs vary by organization. Accountability between producer and consumer must never leave a "gap" at the boundary; where vendors are involved, incorporate **shared responsibility per contract and actual configurations**.

## 26. Continuous Assurance and Data Flow Change Governance

Data flows must be updated upon change, not just once at architecture launch.

### Key Triggers

- Adding APIs, fields, events, topics, consumers, or jobs.
- Changing **data classification**, purpose, retention, or usage rights.
- Creating new copies to warehouses, test environments, CDNs, caches, or partners.
- Modifying IAM, service identities, signing keys, KMS, storage regions, or network boundaries.
- Using data for AI/ML, reporting, or new customer segments.
- Changing serializers, ETL mappings, backup/restore, or deletion mechanisms.
- Security findings, incidents, evidence gaps, schema drift, or unauthorized access.
- Signing new contracts, offboarding vendors, or changes in applicable regulations.

### Data Flow Change Gate

When a pull request adds an `email` field to an event, the pipeline should:

1. Detect the schema diff.
2. Identify producer, consumers, classification, and data owner.
3. Verify the field is included in the approved contract and purpose.
4. Require appropriate reviews and update security requirements.
5. Run payload/field-level, IAM, tenant context, and retention tests.
6. Deploy, verify payloads at destinations, and store release-linked evidence.
7. Monitor drift and new consumers, triggering reassessment on unexpected changes.

**CI/CD PASS does not replace production verification.** Staging schema tests may miss misconfigured production broker ACLs or uninventoried consumers.

### Monitoring Metrics

| Metric | Purpose | Misinterpretation Risk |
| --- | --- | --- |
| **Data asset/flow coverage** | Shows how many critical flows have owners, classifications, and metadata. | Incomplete populations produce flattering yet false percentages. |
| **Unapproved consumer/field changes** | Detects new flows exceeding purpose. | Zero detections may indicate missing telemetry. |
| **Sensitive field leakage tests** | Tracks prohibited fields appearing in events/logs/warehouses. | Scanners have false negatives or run in only one environment. |
| **Cross-tenant authz test pass** | Verifies tenant boundaries across APIs/workers/exports. | Testing GET alone does not represent full data flows. |
| **Retention/deletion verification** | Ensures copies follow lifecycles and exceptions. | Database deletion does not equal backup/partner deletion. |
| **Config/evidence freshness** | Do artifacts still match live deployment and scope? | Newly uploaded files might hold stale information. |
| **Finding age/retest completion** | Tracks whether deviations are fixed and verified. | Closed tickets do not mean stale data copies were remediated. |
| **Pipeline delivery/health** | Spots dropped events, backlogs, silent collectors. | Absence of alerts does not prove absence of incidents. |

## 27. Common Pitfalls in Data Flow Mapping

| Misconception | Correct Understanding |
| --- | --- |
| "Having an architecture diagram is enough." | Needs fields/datasets, purposes, trust, owners, copies, tests, and evidence. |
| "The database is encrypted, so the data flow is safe." | Data in processing, exports, queues, logs, and consumer permissions still carry risk. |
| "Authenticated users may process any data." | Authorization must bind to action, object, tenant, and context. |
| "API blocks cross-tenant access, so the worker is safe too." | Workers use service identities and separate tenant sources; test every boundary. |
| "Async 202 means the transaction completed." | Merely means accepted; requires final outcome and correlation. |
| "Events lack email, so no PII exists anywhere." | Other identifiers, joined datasets, or DLQs/logs may still retain old copies. |
| "Pseudonymized means completely anonymous." | Can be re-identified; requires assessing context and linkable sources. |
| "Only map production flows." | Test/staging, backups, logging, and vendors may hold real data or copies. |
| "Deleting from the database means data is gone." | Must account for caches, exports, indexes, warehouses, backups, and partners. |
| "Vendor contract proves all our controls." | Shared responsibility and customer-managed configs still require checking. |
| "New schema parses cleanly, so no risk." | New fields can expand data sensitivity or audiences despite backward compatibility. |
| "No unauthorized access observed means no data leak." | Consider logging coverage, sources, retention, and observability. |
| "All data should share the same retention period." | Retention depends on purpose, obligations, data type, and copy; requires approval. |
| "Data flow was approved once, no updates needed." | Changes in consumers, fields, keys, tenants, providers, and purposes require reassessment. |
| "Opening a remediation ticket means risk decreased." | Only implemented and verified controls count; target risk differs from current residual risk. |

## 28. Pre-Audit or Pre-Release Data Flow Review Checklist

1. **Scope:** Are services, tenants, environments, regions, vendors, and exclusions stated?
2. **Inventory:** Are data assets, owners, fields, classifications, and copies complete?
3. **DFD/lineage:** Are sources, processes, stores, destinations, and trust boundaries shown?
4. **Purpose:** Does every flow have an approved purpose and data minimization?
5. **Authentication/authorization:** Who emits/sends/receives, with object/tenant checks and service identities?
6. **Transport/storage:** Do transit protection, encryption, key management, and IAM match risk?
7. **Async/data integrity:** Are retries, replays, idempotency, DLQs, ordering, and failure handling addressed?
8. **Logs/traces:** Does sensitive data leak into observability pipelines, and is auditing reliable?
9. **Downstream:** Are analytics, exports, caches, backups, CDNs, third parties, and AI/ML covered?
10. **Lifecycle:** Do retention, deletion, archiving, holds, and restores have procedures and verification?
11. **Tests:** Are there negative cases, schema tests, data sampling, config checks, and end-to-end verification?
12. **Evidence:** Does it include provenance, scope, timestamps, release versions, observed results, and limitations?
13. **Governance:** Are role/data/control owners, exceptions, findings, and residual risks clear?
14. **Change triggers:** Are mechanisms in place to detect schema/consumer/purpose/partner changes and update flows?

## 29. Applied Exercises and Solution Hints

### Exercise A — Diagram Missing Object Storage

The architecture team draws only User -> API -> DB. Later, an export feature creates CSV files in a bucket and lets users download via links.

**Hint:** Add Export Worker, queue if present, object storage, link issuance and actual download paths, expiration/retention, tenant permissions, and auditing. A diagram omitting storage cannot support the claim "all data read paths enforce authorization."

### Exercise B — Event Containing Too Many Fields

The analytics consumer needs `amount` and `month`, yet the `InvoicePaid` event carries email and address because the producer serializes the entire entity.

**Hint:** Apply a field-level allowlist, data contract, and schema-drift tests. Check historical copies in topics/DLQs/warehouse/logs and consumer permissions. Do not merely encrypt the broker and claim purpose alignment.

### Exercise C — Client-Supplied Tenant ID

A worker receives messages containing client-supplied `tenant_id` and `invoice_ids`, using a broad-privilege database account to generate files.

**Hint:** Bind jobs to server-verified tenant/principal context, store in a trusted source, check permissions at processing points, and reduce worker privileges. Test forged tenants, cross-tenant jobs, replays, and file downloads—not just UI checks.

### Exercise D — Database Deleted While Cache Retains Data

A customer submits a valid deletion request; the database deletes successfully, yet the search index and cache still retain data.

**Hint:** Update data lineage and deletion plans, measure propagation, check in-scope copies, and audit failures. Conclusions can only state "source deletion applied" until downstream systems are verified; backup retention/holds require separate assessment.

### Exercise E — Partner Stores Data Beyond Original Scope

The API sends only name and phone number to a shipping partner, yet contract changes result in syncing data to a sub-vendor absent from the flow register.

**Hint:** Add the downstream recipient and trust boundary; review purpose, permissions, contracts, retention, geography, and applicable obligations with specialists. Assess partner protections, incident notification, and update evidence/risks.

### Exercise F — Logs Exist Yet Downloader Is Unknown

The API logs `EXPORT_REQUESTED` with user ID, the worker logs `EXPORT_COMPLETED` with job ID, and storage only logs object access under a service account. Investigators cannot link a user to the downloaded file.

**Hint:** Design correlation across request/job/object and download actions, authenticate principals at permission issuance, and audit download paths. Verify log data safety, adequate retention, and recognize limitations if CDN/storage lacks per-user attribution.

### Exercise G — Schema Test Passes While Production Still Leaks

CI verifies the event DTO contains no email. However, a production debug handler logs raw message payloads to an external SaaS logging platform.

**Hint:** The data flow includes **service -> logging vendor**. Add inventory coverage, log minimization/redaction, debug-mode checks, and negative tests using canary secrets; control permissions, retention, and remediate already-logged copies. CI tests on event DTOs alone cannot sustain an end-to-end data protection claim.

### Exercise H — Backup Cannot Be Restored

An enterprise stores encrypted invoice backups in another region and reports job success. A restore drill fails to decrypt because KMS permissions only existed in the old environment.

**Hint:** Availability and Integrity requirements for the data flow are unmet. Assess key usage flows during restore scenarios, storage permissions, runbooks, RTO/RPO tests, and business reconciliation. Encrypted backups do not inherently prove recoverability.

## Conclusion

**Data flow** enables organizations to see **how data actually moves** from creation to processing, sharing, storage, backup, and deletion. Data protection therefore cannot be limited to inspecting primary databases or APIs: every boundary, consumer, copy, and asynchronous job carries its own purpose, permissions, risks, and obligations. In **SECURITY_SECURITY_ASSURANCE**, the value of data flow lies in **connecting concrete data and flows to security requirements, controls, test cases, evidence, findings, remediation, and residual risk**. A useful map must be reconciled against live state, verified across denied paths and failure cases, and updated whenever schemas, consumers, tenants, or vendors change. **Conclude that data protection passes only within the scope of flows and copies backed by reliable verification evidence.**
