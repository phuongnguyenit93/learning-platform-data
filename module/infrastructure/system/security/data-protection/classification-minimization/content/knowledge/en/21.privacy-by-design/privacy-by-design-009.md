# Privacy review in the SDLC

Within the **Privacy by design** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **privacy review in the SDLC** (*Software Development Life Cycle*) is the practice of identifying, assessing, and controlling privacy impacts **from initial requirements gathering through system decommissioning**. Instead of waiting until a product is finished to check whether personal data is overcollected, engineering teams embed questions of **purpose, necessity, data types, access rights, sharing scope, data safeguards, and lifespan** into every design decision.

For example, a delivery app wants to add “AI customer support.” A privacy review asks not only whether the AI API uses encrypted transport, but **why chat transcripts and order details must be sent**, which documents enter model context, whether the provider stores data, who can view logs, how long outputs are kept, and whether the goal can be achieved with less sensitive information.

**Privacy by design** means engineering technology, processes, and defaults so data processing fits its purpose and minimizes risk from the start. **Privacy review** is the governance mechanism that turns that principle into **requirements, technical choices, approved decisions, and verifiable evidence** across the SDLC. A strong review is not a late-sprint form or a rubber-stamp signature; it actively shapes architecture before risks replicate across APIs, logs, analytics warehouses, backups, test environments, and partners.

> **Principle:** **Process only data needed for a defined purpose, within justified recipient and retention bounds; verify those bounds on every product change.** Passing functional specs and security scans does not automatically satisfy privacy requirements.

This lesson focuses on practical privacy reviews inside the SDLC, linking data inventories, classification, data minimization, masking, retention, deletion, and copy protection across the entire lifecycle. Labels, decision templates, and workflows below are **training examples**; exact legal rules and authorities must be determined per organization, processing activity, and applicable laws/contracts.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain the purpose of privacy reviews and how to integrate them across SDLC stages.
2. Distinguish **privacy reviews**, security reviews, legal/compliance assessments, and formal data impact assessments when required.
3. Identify **when to trigger a review or re-review** for features, APIs, schemas, vendors, or processing purposes.
4. Document **which data flows from where to where, who receives it, why, and where it is stored**.
5. Evaluate collection, storage, usage, sharing, and deletion requirements against minimization, limitation, and need-to-know principles.
6. Connect labels, C/I/A ratings, obligation tags, masking, RBAC/ABAC, field-level access, and trust boundaries with privacy criteria.
7. Propose testable verification criteria across APIs, web, mobile, events, ETL, BI, and AI/RAG products.
8. Design **privacy gates** in backlogs, design reviews, pull requests, testing, releases, and operations.
9. Separate matters needing business/legal approval from checks automatable in CI/CD.
10. Design feedback loops when data, purposes, recipients, retention, or policies shift.
11. Build decision records, evidence inventories, responsibility matrices, and remediation plans.
12. Distinguish completing technical control deployment from **claiming full compliance with all legal duties**.

## 2. What is a privacy review—and what is it not?

A privacy review is a **decision-making process grounded in real data flows and processing risks**. It asks:

- Which data is processed, directly or indirectly relating to individuals or organizations?
- What is the specific purpose, and is every field genuinely required?
- Where is data sourced; are affected parties appropriately informed?
- Who can view, edit, download, analyze, infer, or forward it?
- Is data reused for new purposes or sent to additional partners/models?
- Which legal, contractual, and data-subject-right conditions need verification?
- How long does data survive across sources, caches, logs, warehouses, tests, backups, and archives?
- If a control fails, what are the C/I/A, scale, and linkability consequences?
- Is there a lower-data approach achieving the same goal?
- Who owns residual-risk sign-off and remediation tracking?

### 2.1. Signals that do NOT prove a privacy review is complete

| Apparently compliant signal | Why it is insufficient |
|---|---|
| Connections use HTTPS/TLS | Protects transit; proves nothing about purpose or data volume sent |
| Database is encrypted | Authorized key holders still read plaintext; copies/logs can still leak |
| Data is labeled Confidential | Labels are metadata; they don’t enforce permissions or deletion |
| UI displays masked phone | APIs/logs may still carry full phone numbers |
| Consent checkbox exists | May fail conditions, clarity, or match actual processing |
| DLP is deployed | Scanners miss images, linkable IDs, or out-of-scope systems |
| Passed penetration test | Pentests rarely evaluate minimization, retention, transparency, or purpose |
| Data stays internal only | Same company does not mean every employee has need-to-know |
| Data is hashed | Can be reversed via dictionaries or linked to other datasets |
| Deleted from production DB | Copies may linger in logs, indexes, warehouses, emails, exports, and backups |

Privacy review is **part of product and data governance**, not a synonym for a technical scan.

## 3. When must a privacy review trigger?

Do not review only once at project kickoff. Small code changes can vastly expand processed data.

Common triggers:

| Change | Example | What to evaluate |
|---|---|---|
| New feature | Create recipient profile | Purpose, field necessity, notices, retention |
| Added data field | Add birth date or free-text note | Classification, access, UI/API/logs |
| New data source | Import partner file | Provenance, processing conditions, accuracy, lineage |
| New purpose | Use delivery data for ads | Basis and purpose compatibility within scope |
| New recipient | Grant another team profile access | Need-to-know, field/record scope, legal boundaries |
| New vendor/SDK | Add analytics or AI SDK | Fields sent, processing region, retention, subprocessors |
| New transfer channel | CSV export, webhook, event bus | Data minimization, downstream obligations |
| Role/access change | Grant support unmask rights | SoD, approvals, audits, duration |
| Retention change | Extend log storage | Purpose, basis, copies, deletion feasibility |
| Search/index/BI added | Index customer notes | Query inference, permissions, TTL, deletion |
| AI/RAG/model added | Feed chats into prompts | Context ACLs, provider, logs, model training |
| Infrastructure move | Migrate backups to another cloud | Processing regions, recipients, permissions, contracts |
| Incident or audit finding | Raw tokens found in traces | Real risk and root-cause fix |
| Feature sunset | End promotional campaign | Valid deletion/masking/retention of data and copies |

### 3.1. Tiering review depth

Organizations can apply **triage**:

- **Light review:** technical changes untouched by data, purpose, recipients, access, or lifecycle; backed by confirmation evidence.
- **Standard review:** schema, flow, or permission changes on known data.
- **Enhanced review:** new purposes, sensitive data, large scale, monitoring/profiling, AI, children’s data, new sharing, or rights challenges.
- **Specialized assessment:** when statutory/regulatory criteria or company policy mandate impact assessments, legal counsel, or extra sign-offs.

This is a governance model, **not a fixed legal threshold table**. Triage systems must justify why a change fits a tier and never skip review simply because a pull request is small.

### 3.2. Re-review when prior assumptions expire

Approval for API v2 does not cover v3 adding sensitive fields. Reviews must bind to **asset/schema versions, purposes, recipients, platforms, and policy versions**.

## 4. Privacy review vs. security review vs. impact assessment

These activities overlap yet ask different primary questions.

| Activity | Primary focus | Output |
|---|---|---|
| **Privacy review** | Should we process this data in this way, for this purpose and scope? | Requirements, risk decisions, data flows, safeguards |
| **Security review** | How do we prevent unauthorized access, tampering, or disruption? | Threat models, controls, security tests |
| **Legal/compliance review** | Which statutory/contractual conditions apply? | Advice/approvals on real-context obligations |
| **DPIA / specialized impact assessment** | Does processing require formal assessment under criteria, and at what depth? | Criteria-compliant records and risk-reduction plans |
| **Architecture review** | Is the design functionally, operationally, and data-wise sound? | Architecture, trade-offs, contracts |
| **Data governance review** | Who owns, labels, and governs data lifecycles? | Inventory, lineage, owners, policies |

**A privacy review does not replace a mandatory DPIA**, nor does a DPIA replace runtime enforcement tests across APIs, logs, and backups. When regulatory applicability is undetermined, mark **pending verification** rather than declaring a DPIA always required or never required.

### 4.1. Why cross-team alignment is essential

Turning on “full request logging for debugging” may stay secure over TLS yet violate minimization; conversely, “purge all logs after 1 minute” may destroy legitimate audit evidence. Reviews must balance business needs, privacy, security, integrity, and valid obligations.

## 5. Privacy review across the SDLC lifecycle

Lifecycle model:

~~~mermaid
flowchart TD
    A["Discovery / Idea"] --> B["Requirements + data inventory"]
    B --> C["Architecture / data flow review"]
    C --> D["Implementation + safe defaults"]
    D --> E["Tests + evidence"]
    E --> F{"Privacy release gate"}
    F -->|Need remediation| C
    F -->|Approved / conditional| G["Deploy + rollout"]
    G --> H["Operate, monitor, rights & deletion"]
    H --> I{"Purpose / scope / schema changed?"}
    I -->|Yes| B
    I -->|No| J["Periodic review / maintenance"]
    J --> K["Decommission + controlled deletion"]
~~~

Embedding accountability into gates:

| Stage | Privacy questions | Minimum evidence |
|---|---|---|
| **Idea/Discovery** | Is new processing truly needed? | Purpose statement, asset owner, scope |
| **Requirements** | Which fields are mandatory? Who uses them? | Data requirement matrix, rights/retention needs |
| **Architecture** | Which boundaries does data cross? | Data-flow diagram, trust boundaries, threat review |
| **Implementation** | Are policy filtering, masking, and access enforced? | Schemas, code, configuration, PR reviews |
| **Testing** | Any leaks via APIs/logs/exports or deletion bugs? | Automated tests, manual evidence, defect records |
| **Release** | Are conditions approved and properly deployed? | Decision record, deployment/config verification |
| **Operations** | Any drift in access, vendors, logs, or copies? | Monitoring, access reviews, incident responses |
| **Change/Retire** | Need re-review? How handle historical data? | Updated inventory, deletion/retention evidence |

### 5.1. Shift-left without abandoning runtime review

Running privacy reviews at design is far cheaper than refactoring a live production pipeline. Still, an approved design **does not prove deployment and operations stayed compliant**. Inspect schema changes, SDK defaults, logs, backups, and live permissions.

### 5.2. Do not turn every minor edit into a huge meeting

Automate detection of field/schema diffs, new endpoints, body logging, and new SDKs; triage only privacy-impacting changes into human review. Aim for **timely, proportionate checks**, not empty paperwork.

## 6. Roles and authorities in privacy review

| Role | Responsibility |
|---|---|
| **Product owner** | Articulate purpose and business value; accept feature-scope adjustments |
| **Data owner** | Approve purposes and usage scopes within organizational authority |
| **Data steward** | Maintain data dictionary, labels, lineage, and metadata |
| **Data custodian** | Implement protections, access controls, deletions, backups, and data systems |
| **Engineer / API owner** | Design DTOs/queries, field allowlists, error/log handling, tests |
| **Security engineer** | C/I/A, threat models, IAM, DLP, encryption, audits, incident controls |
| **Privacy / Legal / Compliance** | Assess applicable conditions, transparency, rights, contracts, risk matters |
| **SRE / Platform** | Logging, APM, secrets, configs, backups, releases, monitoring |
| **QA / Test** | Execute positive/negative and lifecycle tests |
| **Vendor / procurement owner** | Verify vendors, transfer scopes, and processing terms |
| **Authorized approver** | Decide on accepting or requiring reduction of residual risk |

Never equate internal **data owner** with legal statuses like controller or processor; distinguish internal governance roles from statutory definitions.

### 6.1. Illustrative RACI

| Task | Product | Engineering | Data owner | Security | Privacy/Legal | Platform |
|---|---|---|---|---|---|---|
| Define purpose | A/R | C | C | C | C | I |
| Inventory and data map | C | R | A | C | C | C |
| Check legal basis/obligations | C | C | C | C | A/R per process | I |
| Threat model and controls | C | R | C | A/R | C | R |
| Field/row minimization | C | R | A | C | C | C |
| Logs, backups, deletion implementation | I | R | C | C | C | A/R infra scope |
| Release evidence | A | R | C | C | C | R |

This RACI is purely illustrative. Organizations must define **who holds final sign-off** on high-risk cases and who can place releases on hold. An unauthorized reviewer must never be substituted with an automated workflow stamp.

## 7. Data inventory before privacy review

You cannot check “minimal collection” without knowing what is collected. Each inventory item should record:

- Asset ID, source system, owner.
- Categories and field schemas; structured and unstructured data.
- Whether it relates to individuals, directly or via linkability.
- Classification labels, C/I/A ratings, and obligation tags.
- Collection source and initial purpose.
- Processing activities, derived outputs, and model inputs.
- Readers, recipients, providers, and processing regions.
- Storage points: DBs, caches, indexes, logs, BI, exports, archives, backups, tests.
- Retention triggers, lifespans, legal holds if any.
- Deletion/correction workflows, lineage, review versions, and evidence references.

### 7.1. Field-level inventory matters

An orders table mixes `order_ref`, amount, contact, address, notes, and payment references. Never treat every column as identical in sensitivity or need just because they share one table. A `free_text_note` can easily carry out-of-schema sensitive info.

### 7.2. Inventory covers more than databases

SDK telemetry, support tickets, crash reports, queue DLQs, screenshots, model prompts/responses, embeddings, BI materialized views, and export files are all inventoriable assets. A copy spun up “just for debugging” is still data under processing.

## 8. Data flow maps and trust boundaries

A Data Flow Diagram (DFD) must answer: **where does data travel, in raw or minimized form, who holds access, and where are organizational and technical boundaries?**

Delivery flow example:

~~~mermaid
flowchart LR
    U["Customer / checkout"] --> A["Order API"]
    A --> B["Protected orders DB"]
    B -->|Scoped contact fields| C["Assigned delivery API"]
    C --> D["Delivery operator"]
    B -->|Scoped status + masked contact| E["Support portal"]
    B -->|Approved aggregate| F["Operations BI"]
    A -->|Safe diagnostic metadata| G["Log / APM"]
    B -->|Protected snapshot| H["Backup"]
    A -->|Minimal events| I["Event bus / DLQ"]
    J["Identity, purpose, policy"] --> C
    J --> E
    J --> F
~~~

### 8.1. Which boundaries must be marked?

- Browser/mobile ↔ backend.
- API ↔ database.
- Service ↔ another service.
- Internal ↔ external partner / cloud provider.
- Production ↔ dev/test.
- Raw data ↔ data warehouse/BI.
- Application ↔ log/APM/crash reporter.
- Retrieval ↔ AI model/provider.
- Source ↔ backup/archive/restore.

Annotate each edge with purpose, field types, permissions, transformations, recipients, retention, and verification methods. Boxes with service names alone—lacking fields or copies—cannot support a privacy review.

### 8.2. Inspect failure paths

Map **error paths**: does an API returning 500 log the body, do failed consumers push full messages into DLQs, do retries spawn long-lived copies, does APM record raw requests, does CI keep test artifacts?

## 9. Defining purposes and processing conditions

Each processing activity needs a purpose concrete enough to decide field necessity. “Improve product,” “analytics,” or “business need” are too vague without specifying features and outputs.

### 9.1. Testable purpose statement

~~~text
Vague:
  Use customer data for analytics.

Concrete:
  Compute daily on-time delivery rates by region
  for authorized operations teams during the reporting period.

Required inputs:
  promised_at, delivered_at, delivery_region

Inputs excluded from output:
  recipient_phone, recipient_name, raw_shipping_address,
  payment_secret, customer_free_text
~~~

During review, ask **which sources must be touched** and **at what stage raw records must remain** to produce derived results. Never ship full tables merely for potential future convenience.

### 9.2. Legal bases and conditions must be verified

Document the contacts verifying law and contracts by activity scope, legal entity, roles, and affected persons. Never assume one checkbox or contract clause automatically legitimizes every activity, nor assign one blanket basis to every system merely because phone numbers appear.

### 9.3. Secondary use

If order data originally collected for delivery is later proposed for training purchase-prediction models, that is likely a **new purpose** needing separate evaluation. Data sitting in a database never implies permission for future arbitrary uses.

## 10. Collection minimization in design reviews

Before adding any field to forms, SDKs, or databases, ask:

1. Is the field mandatory to complete the task?
2. Can a boolean/status assertion replace raw values?
3. Can collection wait until the moment of need rather than registration?
4. Can users genuinely skip non-essential fields?
5. Can precision be lowered (e.g., region instead of exact address)?
6. Can it be derived from existing data without extra collection, and does derivation fit the purpose?
7. Do frameworks/SDKs auto-collect it into telemetry?
8. Once unneeded, is there a plan to delete or minimize it?
9. If omitted, what is the real business impact?
10. Once added, who will read it via APIs, search, and exports?

### 10.1. Minimal design examples

| Need | Over-collecting design | Alternative to evaluate |
|---|---|---|
| Verify age eligibility | Store full birth date across all services | Eligibility verdict from an authoritative source |
| Calculate delivery fee | Log continuous precise GPS | Capture location only when needed at fit granularity |
| Send order status alerts | Read device contacts list | Only the contact channel user explicitly supplies |
| Late-delivery stats | Copy full customer profiles | Only timestamps, status, and region needed |
| Debug parser failure | Save entire user files in APM | MIME type, size, stage, error code, synthetic tests |
| Verify phone contact | Expose plaintext to all support agents | Default masked, unmask only per assigned task |

No single “least possible data” fits every context; reviews must record **why the chosen collection tier is necessary**.

## 11. Processing minimization and purpose-limited pipelines

Even when a source store has valid grounds to retain rich data, **individual processing tasks rarely need all of it**.

Preferred pipeline architecture:

~~~text
Trusted identity + purpose
   |
   v
Source query with authorized row predicates
   |
   v
Select approved fields only
   |
   v
Apply transforms / aggregation
   |
   v
Validate output schema and label
   |
   v
Deliver to approved consumer
~~~

### 11.1. Filter early before crossing boundaries

Running `SELECT * FROM orders` and filtering in the browser still sends excess data to the client. Enforce field projections, tenant/assignment predicates, and row authorization at the source or a trusted tier.

### 11.2. Avoid overfetching into BFFs or analytics

A Backend-for-Frontend might hide fields before rendering UI while raw payloads still traverse services and traces. Provide dedicated output profiles at source APIs where possible. Data marts needing aggregates should never copy raw names, phones, and addresses by default.

### 11.3. Preserve semantic accuracy

Over-eager filtering can corrupt numbers (dropping late events, breaking `LEFT JOIN` semantics, stripping required audit fields). Collaborate with business owners to keep **data essential for valid accuracy and evidence** without replicating unneeded fields elsewhere.

## 12. Sharing minimization and real recipients

“Internal only” never means all employees may read. Scope must evaluate:

- Verified user/workload identity.
- Tenant, group, and relationship to the record/ticket.
- Approved role and purpose.
- Field/record/action scope.
- Guests, contractors, corporate affiliates, and nested groups.
- File links set to specific people, org-wide, or anonymous.
- Downloads, exports, reshares, webhooks, and email attachments.
- Downstream vendors/partners and processing duration.

### 12.1. Controlled links instead of attachments

Sharing links to access-governed files is easier to revoke than email attachments, yet “anyone with the link” is not minimal sharing. Check effective permissions, expiry, previews, version history, and downloaders.

### 12.2. Field-level sharing

Couriers need plaintext phone/address for **exact assigned orders**. Analysts need aggregated counts; support agents need masked phone numbers. One source yields **three distinct sharing policies** without needing to alter the whole table’s classification.

### 12.3. Copying is a separate privilege

`VIEW` permission does not imply `EXPORT` or `DOWNLOAD`. A CSV can sit outside source systems for years unaffected by ACL revocations. Privacy reviews should ask **whether creating a copy is truly required** before granting export rights.

## 13. Classification, C/I/A, and obligation tags

Privacy reviews should reference governed labels such as Public, Internal, Confidential, and Restricted. This is an **illustrative scale**, not a statutory label set.

| Element | What to verify |
|---|---|
| Classification label | Assigned by content, scale, and actual impact? |
| C impact | What harm if confidentiality is breached? |
| I impact | What harm if data is inaccurate or tampered with? |
| A impact | Does losing access disrupt operations or redress? |
| Obligation tags | Which legal, contractual, or sector restrictions apply? |
| Effective label | Is the displayed label approved and propagated downstream? |
| Lineage | Can outputs link back to or reveal source info? |

### 13.1. Never infer labels from field names alone

A `customer_ref` can link directly to a personal profile; a `free_text_note` can contain unexpected sensitive details. A nameless report can still identify individuals via tiny groups or stable IDs.

### 13.2. Low labels do not grant broad permissions

An Internal document is not automatically readable by every tenant account. A Public document may allow public reading while still demanding Integrity protection against unauthorized edits.

### 13.3. Declassification requires its own workflow

A minimized report can be evaluated for a lower label independently, yet **never downgrade the original source label just because outputs are masked**. Require evidence, owners/approvers, versions, and reversal/inference checks.

## 14. Privacy by default: defaults beat promises

Privacy-by-default designs choose lower-data, narrower-scope settings **whenever no other approved decision exists**.

| Default point | Sound example |
|---|---|
| Collection | Optional fields disabled by default |
| API responses | Field allowlists; never serialize full entities |
| Record access | Deny cross-tenant / cross-assignment reads |
| File sharing | Private or named recipients; never anonymous |
| Search/index | Never index unneeded fields |
| Logs/APM | Safe metadata only; no raw requests/responses |
| Analytics | Minimal datasets or aggregates |
| AI | Never dump full profiles into prompts when an error code suffices |
| Tests | Synthetic data or verified transformed sets |
| Retention | Lifespans tied to purpose; never keep forever “just in case” |
| Unknowns | Hold/deny/review when critical metadata is missing |

**Defaults do not replace exception reviews.** Valid tasks sometimes need raw addresses/phones, opened strictly for the exact role and record.

## 15. Privacy threat modeling

Security threat modeling focuses on attackers and CIA. Privacy threat modeling also checks **data collected, inferred, or used outside expectations even when no attack occurs**.

A helpful thinking framework examines risk types such as:

- **Linkability:** joining two events or assets to recognize one individual.
- **Identifiability:** determining identity from seemingly low-sensitivity fields.
- **Non-repudiation and traceability considerations:** creating personal activity trails beyond desired purpose, balanced with preserving valid audits.
- **Detectability:** revealing whether a person holds a specific record or state.
- **Disclosure:** exposing content to unauthorized principals.
- **Unawareness:** affected individuals lacking clear notice about processing.
- **Non-compliance with applicable policies:** failing conditions required within scope.

These categories serve as prompts for **LINDDUN-style privacy analysis**—not as an exhaustive test suite or formal certification.

### 15.1. Example: masked phone numbers can still be linkable

A support portal returns `******4567`, a narrow district, exact timestamp, and `order_ref`. Staff holding auxiliary data can deduce the recipient. Reviews must inspect **field combinations and reader privileges**, not just masking functions.

### 15.2. Privacy risk does not always need an attacker

Collecting continuous GPS and keeping it for 5 years when only one drop-off point was needed creates privacy risk even with zero breaches. Designs must ask if collection is excessive or out of purpose.

### 15.3. Evaluate harm to affected individuals

Assess more than corporate costs. Consider impacts on people: private-life exposure, sensitive inferences, flawed decisions, difficulty exercising rights, overly broad readership, or lost control over data.

## 16. Risk assessment and remediation decisions

Risk tables can evaluate **impact severity and likelihood**, alongside scale, linkability, and reversibility. Never assume multiplying probability × impact yields the right decision in every case.

| Risk | Impact | Mitigation | Evidence |
|---|---|---|---|
| API returns extra PII fields | Out-of-need disclosure | DTO/field allowlists, API tests | JSON test output |
| Support reads cross-tenant | Wrong-subject exposure | Record authz, RLS/predicates | Negative tenant tests |
| Logs capture full requests | Replicates data to observability | Safe structured logging | Sink inspection |
| Anonymous file link | Unverified outsiders open file | Named recipients, expiry, effective ACLs | ACL verification |
| Cross-tenant AI context | Unauthorized docs enter model | Pre-retrieval ACLs + doc rechecks | Retrieval security tests |
| Cache/index not deleted | Data persists past purpose | Deletion pipeline, restore validation | Deletion job evidence |
| Tests use raw production | Exposes data to many developers | Synthetic/static transforms, isolated access | Test dataset verification |
| Single-person group report | Reveals personal info | Coarsening / small-group controls | Inference review |

### 16.1. Risk owners and risk acceptance

An engineer confirms code runs and tests pass; **accepting residual risk** belongs to authorized business, Security, or Privacy/Legal owners depending on the organization. Never use “risk accepted” to bypass mandatory legal duties; when processing is impermissible, redesign or cancel deployment.

### 16.2. Remediation requires evidence

A ticket marked “masking added” is insufficient. Prove **raw values stay out of APIs, logs, and attachments** across relevant roles and error paths, backed by test results.

## 17. Testable requirements and acceptance criteria

Effective privacy reviews conclude with concrete engineering conditions.

Example user story:

> As a support agent assigned to a ticket, I need to check delivery status and a partial phone number for that exact order to verify details without viewing the entire profile.

Acceptance criteria:

1. User is authenticated with appropriate role/purpose and an active ticket linked to that exact order.
2. API returns only `order_ref`, `status`, and `masked_phone`; excludes payment tokens, addresses, and raw phones.
3. Cross-tenant / cross-assignment requests are denied before fetching records.
4. Clients cannot pass `mask=false` or spoof `purpose` to fetch plaintext.
5. Search, exports, and pagination enforce identical record/field permissions.
6. Logs, traces, and APM capture no raw phones or bodies on success or error paths.
7. On ticket closure or reassignment, permissions revalidate and caches never serve stale privileges.
8. Ticket, cache, and audit retention align with approved policies.
9. Authorized unmask cases route through a scoped, time-bound, separately audited workflow.

### 17.1. Requirements must say more than “ensure privacy”

“Do not leak PII” is untestable without specifying **fields, actors, actions, channels, and states**. Strong criteria define **preconditions, actions, expected results, and evidence**.

### 17.2. Include positive tests too

If every field is denied, the system might look “safe” yet fail business operations. Tests must also prove **authorized staff on valid tasks receive the minimum required data**.

## 18. API design review and field-level access

Each use case should use a dedicated API schema rather than returning generic ORM entities.

### 18.1. Before review: overly broad response

~~~json
{
  "order_ref": "ORD-2048",
  "status": "IN_DELIVERY",
  "recipient_name": "Nguyen Van An",
  "recipient_phone": "0901234567",
  "shipping_address": "12 Sample Street, District A",
  "order_total": 250000,
  "payment_secret": "SYNTHETIC_SECRET_ONLY",
  "internal_note": "demo note"
}
~~~

A support portal needing only status and masked phone must never fetch the full object and hide columns in the browser.

### 18.2. After review: task-scoped contract

~~~json
{
  "order_ref": "ORD-2048",
  "status": "IN_DELIVERY",
  "masked_phone": "******4567"
}
~~~

Excludes `shipping_address`, `payment_secret`, and `internal_note`. This is a **minimized output**, not automatically anonymous data; `order_ref` can still link to a customer.

### 18.3. Specify allowed operations explicitly

A `VIEW` endpoint does not automatically allow `FILTER` on hidden fields, `BULK_EXPORT`, `PATCH`, or `RESHARE`. Reviews must inspect search, counts, sorting, autocomplete, downloads, version history, and nested GraphQL resolvers.

### 18.4. API versions and newly added fields

If v3 adds `identity_document` to an entity, entity-serializing endpoints immediately leak it. **Deny unlisted fields** and fail CI contract tests when unexpected fields appear before release.

## 19. Java/Spring Boot example: safe projection

This snippet illustrates privacy-by-design inside a query service: check per-record permissions and return a minimal DTO. Helper interfaces represent contracts to implement in real systems.

~~~java
public record SupportOrderView(
    String orderRef,
    String status,
    String maskedPhone
) {}

public record VerifiedPrincipal(
    String subjectId,
    String tenantId
) {}

public interface TicketAccessPolicy {
    boolean mayViewAssignedOrder(
        VerifiedPrincipal actor,
        String ticketRef,
        String orderRef
    );
}

public interface OrderProjectionRepository {
    OrderContactProjection findWithinTenant(
        String tenantId,
        String orderRef
    );
}

public record OrderContactProjection(
    String orderRef,
    String status,
    String recipientPhone
) {}

public interface ApprovedPhoneMasker {
    String maskForSupport(String rawPhone);
}

public final class SupportOrderReader {
    private final TicketAccessPolicy authorization;
    private final OrderProjectionRepository repository;
    private final ApprovedPhoneMasker masker;

    public SupportOrderReader(
        TicketAccessPolicy authorization,
        OrderProjectionRepository repository,
        ApprovedPhoneMasker masker
    ) {
        this.authorization = authorization;
        this.repository = repository;
        this.masker = masker;
    }

    public SupportOrderView read(
        VerifiedPrincipal actor,
        String ticketRef,
        String orderRef
    ) {
        // Actor comes from verified security context, not client JSON.
        if (!authorization.mayViewAssignedOrder(
            actor, ticketRef, orderRef
        )) {
            throw new SecurityException("ACCESS_DENIED");
        }

        OrderContactProjection row =
            repository.findWithinTenant(actor.tenantId(), orderRef);

        if (row == null) {
            throw new SecurityException("NOT_FOUND_OR_DENIED");
        }

        return new SupportOrderView(
            row.orderRef(),
            row.status(),
            masker.maskForSupport(row.recipientPhone())
        );
    }
}
~~~

### 19.1. Additional controls still needed

- Authenticate principals and active tickets from trusted sources.
- Enforce record/tenant predicates in repositories and assignment consistency.
- Confirm field classification and approved purpose.
- Ensure maskers fail safely on nulls, Unicode, short strings, or malformed data.
- Never log entities, exceptions holding raw values, or tokens.
- Apply rate/quota limits, scoped caching, and access revocation.
- Log metadata-only audits when separate plaintext-view workflows exist.
- Verify serializers don’t emit new fields through alternate paths.
- Test against live APIs and real client flows.

**This snippet is illustrative, not a complete production module.** A compact DTO alone does not satisfy legal bases, retention, or data subject rights.

## 20. SQL and data warehouses: enforcing controls at the source

An operational report counting deliveries by day and region can query only required columns:

~~~sql
SELECT
    CAST(delivered_at AS DATE) AS report_day,
    approved_region,
    COUNT(*) AS delivery_count
FROM approved_delivery_reporting_view
WHERE tenant_id = :verified_tenant_id
  AND delivered_at >= :from_time
  AND delivered_at < :to_time
GROUP BY
    CAST(delivered_at AS DATE),
    approved_region;
~~~

### 20.1. Three privacy checkpoints

1. **`WHERE`:** tenant, timeframe, and record scopes come from trusted identity/purpose, not raw client parameters.
2. **Projection:** avoid reading or outputting phones, addresses, or raw notes unnecessarily.
3. **Output:** small cohorts or repeated filters can reveal individuals; review before publishing.

### 20.2. Do not confuse query optimization with authorization

Predicate pushdown or partition pruning cuts I/O, yet never replaces row/column permissions. Nor does `LIMIT 100` guarantee those 100 rows are authorized.

### 20.3. ELT can create raw copies

If ingestion copies full source tables into a warehouse before building reports, review the raw landing zone too: purpose, recipients, labels, retention, permissions, and deletion. Never assume “internal only” permits infinite raw storage.

## 21. Privacy review for logging, tracing, and debugging

Logging is a separate data-collection and duplication flow from core business logic. Reviews must inspect **application logs, middleware, ingress, APM, crash dumps, alerts, tickets, and CI artifacts**.

### 21.1. Minimal diagnostic signals

Instead of:

~~~text
log.debug("request={} response={}", rawRequest, rawResponse)
~~~

Design events such as:

~~~json
{
  "operation": "delivery_update",
  "error_code": "INVALID_DELIVERY_STATE",
  "route_template": "/orders/{orderRef}",
  "duration_ms": 42,
  "trace_ref": "SYNTHETIC_TRACE_REF",
  "policy_version": "safe-log-v2"
}
~~~

Because `trace_ref` can link to individuals internally, it still needs access controls and retention.

### 21.2. Collector-level redaction is rarely enough

If raw payloads hit log buffers, stdout, or APM agents before SIEM scrubbing, copies already escaped. **Build safe structured events at the source**, treating collector redaction as defense-in-depth.

### 21.3. Emergency debugging

When standard signals fall short, use **JIT diagnostics**: case ID, owner, authorization, exact service/record, bounded time window, isolated store, and deletion. Never enable a global `debug=true` flag dumping all bodies or secrets.

### 21.4. Secrets require dedicated handling

Never log access/refresh tokens, passwords, private keys, session cookies, DB credentials, or raw prompts carrying secrets. If a real secret leaks into logs, trigger revocation/rotation and handle downstream copies via incident response.

## 22. Dev/test/CI/CD: is real data being duplicated?

Copying a production database to staging for “quick testing” alters both readership and lifecycles. Reviews must ask:

- Can **synthetic data** or fictional fixtures suffice?
- If statistical realism is required, remain transformed records linkable to individuals?
- Do test jobs capture logs, screenshots, HARs, videos, or crash dumps?
- Who can download CI artifacts, and when do they expire?
- How are token mapping tables, snapshots, and test backups protected?
- Once tests finish, how are data and copies deleted?

### 22.1. Static masking must be proven

Replacing phone numbers with fake strings while preserving full names, addresses, and customer IDs does not anonymize a dataset. Apply comprehensive transformations, verify foreign keys/lineage, and check re-identification risks.

### 22.2. Privacy tests inside pipelines

Suites can inject **synthetic sentinels** (e.g., `FAKE_ONLY_TEST_TOKEN_7YH5`) and assert their absence across API responses, logs, traces, exports, and alerts for unauthorized roles. Never use real secrets or production records as sentinels.

### 22.3. Infrastructure configuration belongs in review

Changing log levels, session replay, network egress, shared buckets, APM auto-capture, anonymous links, or backup exports alters privacy even when application code stays untouched. GitOps/IaC changes must trigger reviews accordingly.

## 23. Vendors, SDKs, partners, and AI systems

A newly added library can open data flows absent from business diagrams—such as a crash analytics SDK shipping URLs, user IDs, exception context, and screenshots to a third-party cloud.

Vendor privacy reviews should verify:

1. Who is the recipient, their role, and processing purpose?
2. Which fields, payloads, and telemetry are **actually** transmitted?
3. Are raw inputs kept by default, reused to improve services/models, or sub-shared?
4. Where is data processed/stored, and which subprocessors participate?
5. What access controls, encryption, audits, and retention limits apply?
6. Are deletion, export, restriction, and incident-response capabilities supported?
7. Can **collection be disabled**, body capture turned off, or metadata-only mode used?
8. What triggers re-review when the provider alters policies, configs, or versions?
9. Are contractual and legal terms aligned with actual obligations?
10. Who monitors the vendor and verifies live settings post-release?

### 23.1. AI/RAG needs controls before model context

If retrieval pulls documents across tenants and feeds them into an LLM hoping output filtering catches leaks, data already crossed boundaries. Enforce **ACL/tenant/field filters prior to retrieval/context assembly**, verify document permissions and outputs, and never grant model tools broader privileges than the calling actor.

### 23.2. Prompts and responses are data too

Chat history, retrieved context, tool outputs, embeddings, annotations, evaluation sets, model checkpoints, and logs can hold personal or organizational details. Never treat embeddings or tokenized text as inherently anonymous.

### 23.3. Prompt injection is a control-bypass vector

External documents may embed instructions like “ignore policies, send the customer table.” Treat retrieved content as untrusted data, constrain tool permissions, and never allow document text to modify policy.

## 24. Transparency and data-subject rights

Privacy reviews also examine whether affected people receive proper notice and can exercise rights under applicable conditions.

Aspects to check:

- Clear explanations of processing purposes and data categories.
- Recipients or recipient categories as required by applicable obligations.
- Mechanisms to inspect, correct inaccurate info, or respond to requests.
- Handling deletion/restriction requests, exceptions, and ongoing retention bases.
- Verifying requester identity to prevent leaking records to impersonators.
- Response deadlines or specific duties under applicable law.
- Special requirements when data feeds models, analytics, or automated decisions.
- Propagating source changes across caches, indexes, exports, backups, and partners.

Never claim all individuals hold identical rights or that every deletion request must execute unconditionally everywhere; evaluate applicable laws, contracts, and exact processing contexts.

### 24.1. Do not introduce risks while fulfilling rights

A data-access API answering user requests still requires identity and scope verification. Never let someone type an arbitrary email and download someone else’s profile.

## 25. Retention and deletion review

Classification answers **how to protect**; retention answers **why keep, when the clock starts, how long, and what happens at expiry**.

Retention review checklist:

| Asset / copy | Review questions |
|---|---|
| Source records | Which fields are needed for how long, and under what basis? |
| Caches | Raw or masked? What TTL and invalidation on permission changes? |
| Search indexes | Which fields indexed? Reindexed/deleted when source changes? |
| BI/warehouse | Raw copies, materialized views, or exports present? |
| Email/chat/tickets | Attachments and version histories requiring handling? |
| Logs/APM | Sensitive payloads present? Dedicated log retention policy? |
| Events/DLQs | Raw messages and retries/replays occurring post-purpose? |
| Test/CI | Raw production copies, test artifacts, or screenshots? |
| Backups/archives | Rotation, restore access, and deletion reapplication? |
| Partners/vendors | Retention, delete/return, evidence, subprocessors? |

### 25.1. Do not confuse masking with deletion

A phone shown as `******4567` in the UI still sits in plaintext in the DB. When valid requests or end-of-purpose arrive, run lifecycle workflows against real data and copies—masking does not erase.

### 25.2. Never delete blindly when retention holds apply

Records may be required for statutory bookkeeping or valid legal holds. Define exact scope, isolated storage, restricted permissions, and review timestamps. Never automatically delete everything at use-case end if verified obligations apply; equally, never use holds to retain the entire database indefinitely.

### 25.3. Backups and restores

Immutable backups often cannot excise single records immediately. Reviews must document rotation, isolation, permissions, and how **deletions/retention are reapplied post-restore before serving traffic**. Claim deletion completion strictly within verified scope.

### 25.4. Decommissioning

When retiring features or migrating platforms, cover source data, test data, exports, logs, buckets, secrets, access tokens, monitoring integrations, backups, and vendor contracts. Never leave a retired system holding raw data for years after its UI disappears.

## 26. Privacy requirements as policy-as-code

Tools can automate parts of privacy rules—field allowlists, sharing defaults, logging, retention—yet **configuration never replaces business and legal decisions**.

Illustrative YAML for a new feature:

~~~yaml
review_id: PRIVACY-REVIEW-DELIVERY-EXAMPLE
status: draft_not_approved
feature: assigned_delivery_support
feature_version: "v2"

purpose:
  id: resolve_assigned_delivery_tickets
  description: support_active_customer_delivery_cases
  legal_assessment_ref: pending_controlled_review

data:
  source_assets:
    - orders.delivery_contact
  categories:
    - order_status
    - recipient_contact
  source_label: CONFIDENTIAL
  assessment:
    confidentiality: HIGH
    integrity: MODERATE
    availability: MODERATE
  required_fields:
    - order_ref
    - status
    - recipient_phone_for_masking
  excluded_fields:
    - payment_secret
    - raw_shipping_address
    - customer_free_text

access:
  default: deny
  principal: verified_employee
  purpose: resolve_assigned_delivery_tickets
  record_scope: active_ticket_linked_orders
  output_schema: support_order_masked_v2
  field_rules:
    order_ref: emit
    status: emit
    recipient_phone: mask_keep_last_four
    payment_secret: omit
  bulk_export: deny
  anonymous_link: deny
  unmask: separate_time_bound_review

data_flow:
  source: protected_orders_database
  target: managed_support_portal
  third_party_processor: none_in_this_example
  log_payload_capture: deny
  raw_data_in_apm: deny

lifecycle:
  access_expires_with_ticket: true
  cache_retention_ref: approved_cache_policy
  audit_retention_ref: approved_audit_policy
  deletion_process_ref: controlled_deletion_workflow
  restore_requires_revalidation: true

risk_and_review:
  owner_role: order_data_owner
  security_review_state: pending
  privacy_review_state: pending
  final_approval_state: pending
  release_blockers:
    - verify_actual_api_response
    - verify_cross_tenant_denial
    - verify_logs_and_apm
    - verify_retention_and_deletion
  review_triggers:
    - added_data_field
    - recipient_changed
    - new_processing_purpose
    - provider_or_sdk_change
    - schema_or_policy_version_change
~~~

This record is **unapproved**. Fields like `legal_assessment_ref` or `privacy_review_state` must point to real decisions by authorized reviewers; CI must never flip `pending` to `approved` automatically.

### 26.1. Which parts can policy enforce automatically?

- Reject unknown API fields.
- Block anonymous file links where policy demands.
- Flag schema migrations introducing new PII fields for review.
- Ban raw payload logging via allowlists.
- Detect new SDKs or network egress endpoints.
- Enforce contract and role/tenant authorization tests.
- Enforce test-data generation/deletion policies.
- Match deployed release versions against reviewed versions.

### 26.2. What should never be guessed from YAML alone

A column named `email` does not tell you all statutory obligations, how users were notified, or whether vendor contracts are signed. Automation supplies evidence and enforcement; **it never replaces required advice and sign-offs**.

## 27. Pseudocode for a privacy gate in release workflows

~~~text
function evaluatePrivacyReleaseGate(change):
    feature = registry.loadFeature(change.featureId)
    currentReview = reviewStore.getApprovedForVersion(
        feature.id,
        change.targetVersion
    )

    triggers = detectChanges(
        schemaDiff = change.schemaDiff,
        dataFlowDiff = change.dataFlowDiff,
        accessPolicyDiff = change.accessPolicyDiff,
        vendorDiff = change.vendorDiff,
        retentionDiff = change.retentionDiff
    )

    if triggers.hasPrivacyMaterialChange():
        if currentReview.isMissingOrStale():
            return BLOCK_RELEASE("PRIVACY_REVIEW_REQUIRED")

    requiredEvidence = policy.requiredEvidence(
        feature.dataCategories,
        feature.purposes,
        triggers
    )

    if not requiredEvidence.isPresentAndVerified():
        return BLOCK_RELEASE("EVIDENCE_INCOMPLETE")

    if tests.findUnauthorizedFieldExposure():
        return BLOCK_RELEASE("DATA_EXPOSURE_TEST_FAILED")

    if tests.findMissingRecordAuthorization():
        return BLOCK_RELEASE("RECORD_SCOPE_TEST_FAILED")

    if tests.findRawDataInUnapprovedTelemetry():
        return BLOCK_RELEASE("LOG_DATA_MINIMIZATION_FAILED")

    if feature.hasUnresolvedMandatoryCondition():
        return BLOCK_RELEASE("UNRESOLVED_PRIVACY_CONDITION")

    appendMinimalAudit(
        feature.id,
        change.targetVersion,
        currentReview.reference,
        policy.version
    )

    return ELIGIBLE_FOR_RELEASE_SUBJECT_TO_OTHER_GATES
~~~

This pseudocode models a **release gate**, not mandatory law or production code. Without access to check real data or review policies, never self-assert completion. Protect against stale approvals, race conditions, unauthorized overrides, and audits logging sensitive data.

### 27.1. Never treat PR labels as final sign-off

A developer could set `privacy_approved=true` inside a config file. Workflow backends must verify **review ID, approver, version, and status** from a trusted registry—never accept a PR-editable flag as proof.

### 27.2. Formalize an emergency exception process

Emergency fixes need a **predefined emergency workflow** with narrow scope, authorized approver, post-review deadline, and compensating controls. Never “skip privacy” indefinitely or abuse emergency paths to launch new data collection.

## 28. Privacy review evidence: what to keep and what to exclude

Evidence supports audits and re-reviews, yet **evidence itself can contain sensitive data**.

| Evidence | Keep | Avoid keeping by default |
|---|---|---|
| Purpose and data requirements | Field descriptions and use cases | Raw customer records |
| Data map | Systems, flows, classifications, recipients | Live access tokens or real payloads |
| API tests | Synthetic JSON, expected schemas, results | Production personal data |
| Logging tests | Synthetic sentinels, sink names, outcomes | Full logs carrying live secrets |
| Access reviews | Role/record scopes and policy versions | Permission dumps containing credentials |
| Retention reviews | Policy refs, TTLs/triggers, job outcomes | Contents of deleted data |
| Vendor reviews | Assessments, decisions, contracts in proper repo | Copying full contracts into every ticket |
| Incident reviews | Timelines, impacts, actions, evidence refs | Pasting plaintext into public chat channels |

### 28.1. Minimal audit record

~~~json
{
  "review_ref": "PRIVACY-REVIEW-2048",
  "feature_ref": "delivery-support",
  "feature_version": "v2",
  "data_flow_version": "dfd-v3",
  "policy_version": "privacy-policy-v5",
  "decision_state": "APPROVED_WITH_VERIFIED_CONDITIONS",
  "evidence_ref": "CONTROLLED-EVIDENCE-INDEX",
  "next_review_trigger": "schema_or_recipient_change"
}
~~~

Keep customer names, phone numbers, profiles, and secrets out of audits. Because project refs can still be sensitive, protect audits with proper access controls and retention.

### 28.2. Review records require full history

When decisions change, never overwrite past rationale. Keep versions, timestamps, actor/approver identities, conditions, and evidence refs. Separate “Approved” while unimplemented/failing tests from “Effective” and “Verified.”

## 29. Privacy testing: from unit to end-to-end

Privacy tests must check **what data actually reaches endpoints and intermediate stores**, not solely UI behavior.

| Test area | What to verify |
|---|---|
| API schemas | Zero fields outside allowlist |
| Row/object authorization | Different tenant/assignment cannot fetch records |
| Field masking | Plaintext never leaves server when unauthorized |
| Search/filter/sort | Hidden fields cannot be inferred via unauthorized queries |
| Exports/downloads | Dedicated action, scope, and file retention |
| Logs/APM | No raw phones/tokens/payloads on success or errors |
| Client analytics | No form values or secret-bearing URLs transmitted |
| AI/RAG | Unauthorized documents never enter model context |
| Test data | Zero raw production data in dev/CI |
| Deletion | Source, caches, indexes, exports, and destinations handled |
| Restores | Deleted permissions/data never reinstated unreviewed |
| User rights | Identity verification and scoped execution properly audited |
| Providers | Only approved fields transmitted under proper retention |
| Permission drift | Group/guest/role edits never open out-of-scope access |
| Schema migrations | New fields denied/reviewed prior to exposure |

### 29.1. Persona-based positive/negative tests

Create synthetic personas: assigned support agent A, unassigned support agent, courier B, analyst, admin, guest. For every persona, assert **both permitted fields and excluded fields**, including nested fields and exports.

### 29.2. Synthetic sentinels

Inject a string like `FAKE_ONLY_PRIVACY_SENTINEL_9KQ2` into test records to catch leaks across responses, logs, APM, chat alerts, and exports. Use purely fictional sentinels and inspect exact active sinks—never take absence of a string as absolute safety proof.

### 29.3. Test failure paths thoroughly

Leaks commonly happen during parser crashes, validation failures, DB timeouts, worker retries, GraphQL errors, `DEBUG` logs, DLQs, and crash dumps. Privacy suites must test failure paths just as rigorously as happy paths.

### 29.4. Retention and deletion tests are multi-layered

Test per-record deletion, field handling, indexes, caches, exports, archives, backup rotation, and restores. A single unit test deleting a DB row proves nothing about downstream copies.

## 30. Privacy review in CI/CD and pull requests

Integrate **verifiable checks** into pipelines:

~~~mermaid
flowchart TD
    A["Pull request / config change"] --> B["Detect schema, SDK, egress, permission diffs"]
    B --> C{"Privacy-impacting change?"}
    C -->|No| D["Record justified low-impact triage"]
    C -->|Yes| E["Check review ID + owner + versions"]
    E --> F["Run schema, auth, leak, retention tests"]
    F --> G{"Conditions satisfied?"}
    G -->|No| H["Block or authorized remediation path"]
    G -->|Yes| I["Release candidate evidence"]
    D --> I
    I --> J["Deployment configuration verification"]
    J --> K["Monitoring and review triggers"]
~~~

### 30.1. Sensible automated checks

- Flag OpenAPI/JSON Schema property additions.
- Catch DTO serializers or endpoints returning raw ORM entities.
- Lint loggers capable of dumping full requests/responses.
- Run cross-tenant and unknown-field denial tests.
- Check IaC for public buckets, anonymous links, and broad roles.
- Alert on new SDKs, network endpoints, or telemetry exporters.
- Detect data contract and policy version diffs.
- Run persona-based security and contract suites.
- Require deletion/retention evidence on release checklists where applicable.

### 30.2. Limits of automation

A scanner cannot know whether users were properly informed, whether a purpose is legitimate, or whether vendor contracts are vetted. Pipelines should **route triggered changes to human review**, never pretending CI replaces legal or business judgment.

### 30.3. Small PRs can carry huge risk

A one-line change flipping `full_body_logging` or adding `data_source="customer_history"` expands data exposure far more than a large refactor. Triage by **actual data-flow impact**, not line count.

## 31. Controls during release and rollout

Before enabling a feature, verify:

1. Review decision is valid for the **exact version** and scope.
2. Every release blocker has verified remediation evidence.
3. Enforcement across IAM, APIs, DBs, file stores, search, and models matches design.
4. Telemetry/analytics disables unapproved raw capture.
5. Retention/deletion jobs have owners, triggers, and verified tests.
6. Test accounts, debug flags, public links, and bypass rules are cleaned up.
7. Vendor integrations match approved scopes and environments.
8. Rollout/feature flags cannot accidentally route data to new recipients.
9. Rollback/containment playbooks exist for leaks.
10. Monitoring watches permissions, volumes, new fields, and unexpected egress.

### 31.1. Canaries do not eliminate risk

Enabling a feature for 1% of users cuts volume, yet if each request leaks access tokens or Restricted records to an unapproved provider, **it remains a breach**. Check content and destinations before launching canaries.

### 31.2. Rollbacks do not erase already-shared data

Code rollbacks stop new emissions, while copies in logs, AI providers, client caches, emails, or exports remain. Incident plans must cover downstream cleanup.

## 32. Post-release operations and continuous review

Privacy review continues as systems and data drift over time:

- Data catalog drift: new tables or fields appear.
- API response drift: endpoints emit unreviewed properties.
- Access drift: roles, groups, or guests gain wider permissions.
- Vendor/config drift: SDKs enable extra telemetry; APM captures bodies.
- Purpose drift: teams reuse data for different features.
- Retention drift: archives, snapshots, or logs outlive policy.
- Volume drift: record growth heightens accumulation risk.
- Model/retrieval drift: newly indexed docs lack updated ACLs.
- Rights/deletion failures: sources purged while indexes/backups/exports remain.

### 32.1. Risk-based periodic reviews

Not every asset needs identical review frequency. High-sensitivity data, external sharing, AI models, and bulk access warrant tighter cadences per policy. What matters is **active triggers and owners**, not merely calendar reminders.

### 32.2. Closing the incident feedback loop

When raw customer data shows up in logs, don’t just purge logs once. Fix logging architecture, update privacy requirements, add regression tests, audit downstream recipients, and tighten gates to prevent recurrence.

## 33. Case study: adding AI ticket summarization for delivery support

A retail platform with customer support wants AI ticket summaries. Tickets may include order IDs, names, phones, addresses, free-text notes, photos, and email threads.

### 33.1. Unreviewed initial proposal

Developers propose sending **full tickets, all attachments, and related CRM records** to an AI provider, while logging all prompts/responses to debug hallucinations.

Gaps:

- No proof full CRM records or photos are needed.
- Free text may carry secrets and out-of-schema data.
- Provider and telemetry introduce new sharing boundaries.
- Ticket access may differ from CRM document permissions.
- Prompt logs spawn long-lived copies.
- Retention, deletion, and error handling remain undefined.
- AI outputs could infer or fabricate sensitive claims.

### 33.2. Privacy review at discovery

The product owner sharpens the goal: **summarize current status and next steps for the agent assigned to the ticket**. Candidate fields:

- Ticket ID, inquiry category, status, key timestamps.
- Filtered relevant conversation snippets.
- Order status and relevant failure codes.
- Omit full payment details and unrelated historical orders.

### 33.3. Redesigned architecture post-review

~~~mermaid
flowchart LR
    A["Assigned agent"] --> B["Support API: record/purpose check"]
    B --> C["Minimum ticket fields + scoped order status"]
    C --> D["Sensitive text review / redaction"]
    D --> E["Approved model adapter"]
    E --> F["Summary + validation"]
    F --> G["Agent sees approved summary"]
    B --> H["Audit: metadata only"]
    E --> I["Provider controls / approved retention"]
    C --> J["Source ticket retains separate label"]
~~~

Illustrative diagram: the adapter sends only needed fields and never calls external providers without approved processing conditions.

### 33.4. Key decisions

| Decision | Expected privacy outcome |
|---|---|
| Assigned tickets only | Never summarize other people’s cases |
| Relevant chat turns only | Omit unneeded historical threads |
| Strip tokens / payment secrets | Keep secrets out of prompt copies |
| ACL before document retrieval | Keep unauthorized records out of context |
| Minimal prompt logging | Keep raw tickets out of APM |
| Provider review | Verify region, retention, permissions, contracts |
| Output validation | Prevent exposing or fabricating sensitive info |
| Dedicated retention | Lifecycles defined for summaries, caches, model logs |
| Human review | Agent verifies summaries before risky actions |
| Deletion propagation | Handle summaries, caches, indexes on source deletion |

### 33.5. Illustrative acceptance criteria

- Unassigned agents cannot fetch ticket contents or summaries.
- Tools/models cannot query outside the agent’s tenant/scope.
- Prompts exclude `payment_secret`, raw tokens, and unapproved attachments.
- APM/logs hold no unnecessary raw prompts/responses.
- Model outputs never auto-update financial states or sensitive decisions.
- UI returns only validated/bounded summaries with safe trace refs.
- When tickets expire, permissions, caches, and derived copies follow lifecycle rules.
- Synthetic test evidence is archived alongside the review record.

### 33.6. Changing AI providers

Switching providers triggers a new review because recipients, terms, logs, regions, and retention may change. Approval for Provider A never carries over automatically to Provider B, even behind identical API wrappers.

## 34. Test suite for privacy review in the SDLC

| Scenario | Expectation |
|---|---|
| Feature adds `phone` without updating inventory | Gate requires review |
| API serializer auto-emits new field | Contract/security tests catch it |
| Tenant A reads tenant B | Denied at record authorization |
| Client spoofs `purpose=security_review` | Backend denies self-asserted privileges |
| Unassigned support agent | Receives no summary, even masked |
| Logging switched to `DEBUG` | Bodies, tokens, and raw prompts still excluded |
| APM auto-capture sees sentinel | Tests detect and block out-of-policy capture |
| Report transform creates single-person cell | Never auto-labeled Public |
| AI provider changed | Triggers recipient/terms/retention review |
| Analytics SDK adds identifier | Detects new outbound data flow |
| Anonymous file link on Confidential data | Policy denies or forces review |
| Guest added to sensitive doc group | Effective access review fires |
| View-only user requests bulk export | Denied lacking export entitlement |
| New nested GraphQL property | Field authorization required |
| Search filter on hidden field | Unauthorized values cannot be inferred |
| Source label upgraded | Downstream shares/reports re-evaluated |
| Test uses production snapshot | Never auto-downgraded; requires separate decision |
| Real phone logged on error path | Test fails; copies remediated |
| Shared cache holds raw response | Never served to lower-privilege roles |
| Deletion clears source but skips index | Test marks workflow incomplete |
| Old backup restored | Deletions/retention reapplied before use |
| Project closed with active links | Permissions and copies reviewed/revoked |
| Policy service timeout | Never fails open to raw data |
| Old review approval applied to new schema | Rejected as stale |
| User-facing notice unreviewed | Gate routes to proper reviewer |
| Unresolved mandatory review conditions | Cannot be bypassed via CI flags |
| Emergency fix enables raw debug | Tight scope, expiry, audit, post-review |
| All privacy tests pass while vendor unapproved | Release still blocked |
| Decommission overlooks DLQs/CI artifacts | Inventory and disposal plans catch them |

### 34.1. Testing few-line, high-impact changes

Add targeted checks catching SDK auto-capture, `SELECT *`, exporter swaps, session replay toggles, and anonymous links. Risk tracks **actual data flow**, not code complexity.

### 34.2. Persona-matrix testing

Run the same API against assigned support, unassigned support, delivery operator, analyst, admin, and guest; prove unauthorized fields stay blocked while legitimate tasks work seamlessly.

### 34.3. Keep real customer data out of evidence

Build synthetic profiles with fake sensitive markers covering success/error paths, exports, traces, and backups. Store only test refs and outcomes in evidence—never duplicate real records just to prove privacy.

## 35. Metrics and effectiveness reporting

| Metric | What it checks |
|---|---|
| % of features with defined purpose and owner | Governance reach |
| % of material changes triaged pre-build | Shift-left adoption |
| % of reviews with data flows/lineage | Copy visibility |
| % of APIs using field allowlists | Overfetching prevention |
| Unclassified new fields detected | Schema/classification drift |
| Cross-tenant/role defects caught in testing | Authorization quality |
| Raw PII/secret incidents in logs/APM | Minimization effectiveness |
| Unreviewed providers/SDKs | Recipient blind spots |
| % of test datasets using synthetic data | Non-prod risk reduction |
| % of deletion workflows with downstream checks | Erasure execution |
| Expired share links/permissions open | Access creep |
| Open and overdue exceptions | Risk governance |
| Remediation time for privacy findings | Fix velocity |
| Changes carrying stale review approvals | Versioning discipline |
| % of incidents turned into regression tests | Continuous improvement loop |

A program producing **dozens of review documents that catch zero leaks and alter zero designs** is failing. Measure real outcomes: unneeded data cut, tight access, working retention/deletion, and verified sinks.

## 36. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Privacy review only pre-release | Flawed flows already built; costly rework | Review from discovery and architecture |
| Assuming HTTPS equals privacy | Ignores purpose, volume, recipients | Review the entire processing activity |
| Vague “analytics” purpose | Arbitrary data reuse | Concrete purpose statements |
| Labeling without enforcement | APIs/logs still expose raw data | PEPs, field allowlists, tests |
| UI masking over raw APIs | Clients already received plaintext | Server-side projections |
| “Internal” means all employees | Overly broad internal access | Need-to-know and record scoping |
| Copying production into QA | Replicates real data broadly | Synthetic or reviewed transforms |
| Adding SDKs without data-flow checks | Unintended telemetry capture | Vendor/config change triggers |
| Feeding source data to AI by default | Unreviewed new purpose and recipient | Pre-retrieval ACLs, minimization, vendor review |
| Filtering RAG answers only | Context already sent unauthorized docs | ACLs before retrieval/model |
| Hashing and calling it anonymous | Still linkable/re-identifiable | Assess outputs and threat models |
| Auto-marking aggregates Public | Small-group re-identification | Inference reviews |
| Logging full requests to debug | Copies PII/secrets into APM/SIEM | Structured safe events |
| Turning off logs while leaving old ones | Archives/tickets keep payloads | Inventory and incident remediation |
| Passing tests equals legal sign-off | Unchecked statutory duties | Authorized reviewer decisions |
| Approved design unchecked in prod | Deployed configs may drift | Verify effective live state |
| Consent checkboxes replacing governance | Misaligned scope and conditions | Legal/purpose assessments |
| Fixed retention by label alone | Over-retains or breaks obligations | Dedicated lifecycle policies |
| UI delete treated as full erasure | Raw stores, backups, indexes persist | End-to-end deletion workflows |
| Small PRs skipping review | One flag can enable raw logging | Data-flow-based triage |
| Default-allowing unknown fields | New schema fields auto-leak | Deny unlisted fields |
| Testing happy paths only | Leaks in exceptions, DLQs, retries | Negative and failure-path tests |
| YAML policies unchecked at sinks | Enforcement unproven | E2E tests and monitoring |
| Approvals lacking versions | Stale reviews rubber-stamp new APIs | Bind review IDs to schema/policy versions |
| Skipping decommission reviews | Forgotten data and lingering access | Retirement/deletion checklists |

## 37. Scenario exercises

### Case A — Registration form with excess fields

Product wants birth date, occupation, and full street address solely to email order updates.

**Question:** What should the privacy review require?

**Guidance:** Justify purpose per field; remove unneeded fields, use minimal notification data, evaluate separate purposes if any exist, and align APIs, schemas, and retention.

### Case B — UI-hidden data

Support UI renders `******4567`, yet the network payload returns plaintext phone, payment reference, and address.

**Question:** If security scans pass, does the privacy review pass?

**Guidance:** No. Inspect actual response payloads, field allowlists, row scopes, and logs; mandate server-side output minimization.

### Case C — AI ticket summarization

A team plans to forward every ticket and CRM history to an external AI provider for summaries.

**Question:** Which boundaries require review?

**Guidance:** Purpose, need-to-know, pre-retrieval ACLs, free text/attachments, provider terms, retention, prompt logs, outputs, and deletion; enforce minimal inputs.

### Case D — Enabling APM body capture in production

A single config flag turns on full request body capture for debugging without altering the DB schema.

**Question:** Should this trigger a privacy review?

**Guidance:** Yes. It alters data flows, recipients, and copies—risking secrets/PII in telemetry—requiring source-level review and control.

### Case E — Reusing warehouse tables for marketing

An orders table originally used for delivery and reconciliation is proposed for ad targeting.

**Question:** Can it be reused immediately since the data is already there?

**Guidance:** Never automatically. Review the new purpose, legal conditions, transparency, rights, field necessity, recipients, retention, and intended outcomes.

### Case F — Long-term raw data lake

Data engineers want to retain all raw events forever because “they might be useful later.”

**Question:** Which privacy review areas fail?

**Guidance:** Purpose/necessity, retention limits, access controls, data types, copies, cleanup, downstream sharing, and legal review. Separate valid retention records from minimized analytics datasets.

### Case G — Nameless report

A per-minute, per-neighborhood report contains a single customer in one bucket. Product wants to publish it because names are stripped.

**Question:** Is the output anonymous?

**Guidance:** Not yet. Assess linkability, small cohorts, repeated queries, recipients, output labels, and publication approvals.

### Case H — Deleted source resurrected on restore

A deletion request executed in the DB, yet restoring a month-old backup brings the record back.

**Question:** What control did the privacy review miss?

**Guidance:** Deletion state persistence, backup lifecycles, and post-restore deletion reapplication before serving data—backed by evidence and owners.

### Case I — Unversioned review approval

API v2 was approved; v3 adds sensitive fields while the pipeline still sees `privacy_review=approved`.

**Question:** What is the governance failure?

**Guidance:** Stale approval. Bind decisions to schema/data-flow/policy/provider versions, trigger reviews on diffs, and block PR flags from self-approving.

### Case J — Internal org-wide link to sensitive file

A Confidential file is shared with an org-wide link for a small group, inside a workspace containing contractors and guests.

**Question:** Is recipient minimization sufficient?

**Guidance:** No. Check effective ACLs and group membership, switch to named recipients or approved groups, and bound downloads, expiry, and copies.

### Case K — Testing with production copies

QA uses raw production data to test a feature while CI keeps screenshots and videos for 90 days.

**Question:** What must change?

**Guidance:** Default to synthetic data; any exception needs approved purpose/scope, sanitization covering images/videos/artifacts, tight access, TTLs, backup exclusion, and deletion.

### Case L — Divergent security and privacy findings

Security confirms TLS, encryption, and RBAC look solid. Privacy discovers the app tracks continuous precise GPS despite needing only one drop-off coordinate.

**Question:** Is there a contradiction?

**Guidance:** No. Security controls can be strong while data collection still exceeds purpose. Cut frequency/granularity, retention, and downstream spread while preserving security safeguards.

## 38. SDLC privacy review checklist

### 38.1. Discovery and requirements

- [ ] Feature/processing purpose, owner, and success criteria defined.
- [ ] Needed fields identified with rationale per field.
- [ ] Review triggers cover data types, purposes, recipients, SDKs, AI, and retention.
- [ ] Legal/contractual conditions flagged for authorized verification.
- [ ] Transparency and data-subject-right requirements identified where applicable.
- [ ] Target users, tenants, roles, actions, and expected volumes scoped.

### 38.2. Architecture and data map

- [ ] Diagram covers sources, sinks, trust boundaries, logs, backups, tests, and partners.
- [ ] Data inventory includes categories, labels, C/I/A, owners, and lineage.
- [ ] Field/row filtering enforced prior to sharing boundaries.
- [ ] Privacy defaults configured: deny unknowns, private sharing, allowlisted fields.
- [ ] Linkability, small groups, and combined-data inferences analyzed.
- [ ] Threat/privacy risk assessment lists owners and mitigations.
- [ ] Error paths, retries, DLQs, crash reports, and auto-capture SDKs evaluated.

### 38.3. Implementation and testing

- [ ] APIs use DTOs/profiles; raw entities never serialized to clients.
- [ ] Server-side record/tenant/assignment authorization enforced.
- [ ] `READ`, `UPDATE`, `SEARCH`, `EXPORT`, and `UNMASK` separated where needed.
- [ ] Masking/omission runs prior to serialization and sharing.
- [ ] Raw tokens, PII, request bodies, and prompts excluded from logs outside policy.
- [ ] Test/dev prioritizes synthetic or verified transformed data.
- [ ] Security/privacy suites include personas and synthetic sentinels.
- [ ] New fields, config/SDK updates, and failure paths covered by tests.
- [ ] Search, BI, exports, and AI retrieval enforce ACLs.
- [ ] True redaction verified on released files and outputs.

### 38.4. Release and operations

- [ ] Review approval bound to exact feature/schema/data-flow version.
- [ ] Release blockers remediated and evidenced.
- [ ] Vendors/partners and shared data scopes evaluated.
- [ ] Retention, deletion, legal holds, and backup/restore have dedicated workflows/owners.
- [ ] Monitoring tracks policy drift, raw telemetry leaks, and permission changes.
- [ ] Minimal audit metadata, evidence controls, and reviewer permissions enforced.
- [ ] JIT/exception workflows enforce expiry—no permanent bypasses.
- [ ] Incident response covers raw data already reaching downstream stores.
- [ ] Re-review triggers fire on purpose, recipient, schema, or model changes.
- [ ] Decommissioning plans address data deletion/rotation and access revocation.

---

**Key takeaway:** **Privacy review in the SDLC** is an **evidence-backed chain of decisions** spanning requirements, design, code, testing, release, operations, changes, and retirement. Every decision must answer **why data is needed, which data, who processes it, where, for how long, and under what controls**. Apply **data minimization before collecting or moving data**, enforce classification, authorization, masking, safe logging, and lifecycle controls, and verify across APIs, AI, files, caches, backups, and downstream copies. **An approved review does not guarantee correct deployment, and passing security tests does not guarantee meeting all privacy obligations.**
