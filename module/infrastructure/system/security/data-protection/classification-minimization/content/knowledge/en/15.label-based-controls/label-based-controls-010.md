# Label-Based Policy Automation: Automatically Enforcing Data Controls from Classification Labels

**Label-driven policy automation** uses **classification labels and data governance metadata** as inputs to **automatically decide, apply, and verify safeguards** when data is collected, stored, read, modified, exported, shared, copied, or deleted. Instead of stating in static documents that "sensitive data must not be exported carelessly," systems check labels and context to **block, trim fields, mask data, require approvals, or execute lifecycle rules** at the exact processing point.

This lesson belongs to the **Label-Based Controls** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. The module designs **data classification and minimization** policies from inventory, sensitivity labels, processing purposes, and sharing scopes through masking, collection limits, retention, deletion, and safeguarding logs, copies, and test data. Label-driven automation helps only if these controls **truly connect to policy decisions**, rather than sitting as decorative tags in a database.

**After this lesson, learners should be able to:**

1. Distinguish **data labeling**, **decision policies**, and **enforcement mechanisms**.
2. Design label-based evaluation models **combining** caller, action, purpose, tenant, data source, and lifecycle state.
3. Understand **PAP, PDP, PIP, PEP** architecture; pinpoint mandatory control points across APIs, exports, events, search, logs, and derived data.
4. Define versioned policy-as-code, safe defaults for missing labels, and approval/override workflows.
5. Apply minimization, field masking, sharing limits, and retention/deletion without **using labels as excuses to retain or delete data arbitrarily**.
6. Test both allow and deny flows, monitor drift, and execute policy rollouts.

> **Scope:** Label names, policies, YAML/SQL/JSON structures, and operational targets are **design examples**, not default standards or legal conclusions. Fields like `purpose`, `lawful_basis_ref`, or `consent_state` merely reference separate evaluation workflows: a label never independently proves authority to process personal data.

## 1. From Label to Action: Four Layers to Distinguish

Consider an order record labeled `CONFIDENTIAL`, category `PERSONAL`, and purpose `ORDER_FULFILLMENT`.

- **Classification:** How sensitive is the record assessed to be?
- **Policy:** Who, for what purpose, may perform which action on the record?
- **Decision:** For a specific request, does the system return **deny, permit, require review, or permit with conditions**?
- **Enforcement:** How do the API, query, gateway, or worker **actually execute** that result?

If you only attach `CONFIDENTIAL` while an endpoint still returns all phone numbers and addresses to every signed-in employee, no protective automation exists. If the policy engine returns `DENY` yet the service ignores it, protection still does not exist.

| Component | Data / Role | Example |
|---|---|---|
| **Label/metadata** | Describes properties of the data object. | `CONFIDENTIAL`, `PERSONAL`, `tenant_a`, `retention_policy_ref`. |
| **Policy definition** | Approved rules on actions/conditions. | Exporting raw customer data requires approval and valid purpose. |
| **Policy decision** | Evaluation outcome for a specific request. | `PERMIT_WITH_OBLIGATIONS`, return three fields only. |
| **Policy enforcement** | Actually blocks or transforms access. | Backend builds DTO, blocks download, or strips PII before publishing events. |
| **Audit/verification** | Proves what was decided and applied. | Decision ID, policy version, outcome, tests, and downstream checks. |

**Core Proposition:** *Labels support controls; labels are not the controls themselves.*

## 2. Which Labels Can Feed Automation?

Never stuff every condition into a single `classification` string. Real policies require a well-defined set of attributes.

| Metadata Dimension | Example | Purpose |
|---|---|---|
| **Classification level** | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`. | Signals protection level and review per organizational policy. |
| **Data categories** | `PERSONAL`, `FINANCIAL`, `CONTRACTUAL`, `CREDENTIAL`. | Triggers category-specific handling rules. |
| **Ownership / tenant** | `tenant_id`, `data_owner`. | Prevents cross-tenant sharing; identifies accountable owners. |
| **Purpose scope** | `ORDER_FULFILLMENT`, `ACCOUNTING`, `SUPPORT`. | Validates assessed processing purpose; does not grant access alone. |
| **Lifecycle** | `ACTIVE`, `PENDING_REVIEW`, `RESTRICTED_USE`, `EXPIRED`. | Blocks processing when unapproved or when purpose ends. |
| **Label provenance** | `source`, `label_policy_version`, `review_state`. | Identifies trusted labels and when re-review is due. |
| **Field classification** | `delivery_address: PERSONAL`. | Drives per-field projection/masking. |
| **Retention reference** | `retention_policy_id`, `hold_ref`. | Coordinates separately assessed lifecycle rules. |
| **Destination classification** | `approved_recipient`, `data_region`. | Governs export channels and destination safeguards. |

**Note:** `classification` differs from **data category**. A published price sheet may sit in a financial/commercial category yet carry a `PUBLIC` label for that release version; personal payment histories need distinct controls. Likewise, a tenant A record must never be read by tenant B staff merely because both carry `INTERNAL`.

### Label Sources Must Be Trusted

Labels may come from data owners, schema rules, DLP scanners, AI classifiers, or review flows. Automated signals have **false positives/false negatives**; clients may intentionally send `classification=PUBLIC` to weaken safeguards.

Before using a label in security decisions, verify:

1. **Who or which service** assigned the label?
2. Which **asset, record, field, and version** does it cover?
3. Which **policy version** governed the rule/approval?
4. Has content changed since labeling?
5. Are there **conflicts**, pending approvals, or unreadable sources?
6. Are workflows in place for **immediate upgrades** and **approved downgrades** on changes?

A label typed by a user in an upload form should be a **candidate signal**, not an effective classification authorized to open sharing.

## 3. From Classification to Contextual ABAC Decisions

**Attribute-Based Access Control (ABAC)** evaluates requests using attributes of the **subject, object, action, and environment**, rather than merely comparing roles against labels.

Model of a policy request:

| Attribute Group | Question | Example |
|---|---|---|
| **Subject** | Who is requesting? | Support agent, tenant A, authenticated role. |
| **Object** | Which data? | Order `ord_882`, `CONFIDENTIAL`, category `PERSONAL`. |
| **Action** | Doing what? | `VIEW_SUMMARY`, `DOWNLOAD_RAW`, `EXPORT`, `SEND_TO_VENDOR`. |
| **Purpose** | Why? | Supporting an assigned order. |
| **Environment** | Where and under what conditions? | Production, valid auth session, approved API channel. |
| **Lifecycle / policy state** | May the record still be processed? | `ACTIVE`, label approved, not restricted/deleted. |
| **Destination** | Where is the data going? | Internal DTO, email, analytics, partner, or public website. |

**Illustrative rule:** support staff may view `order_id`, `status`, and necessary delivery info for **assigned orders**, yet cannot export the whole table or load other tenants' data. `CONFIDENTIAL` does not block all access; conversely, `INTERNAL` never authorizes a user to read all organizational data.

### Do Not Infer Access from a Single Label Comparison

**Wrong** reasoning pattern:

```text
if user.clearance >= data.classification:
    return ALLOW_ALL_FIELDS
```

**Sounder** reasoning pattern:

```text
permit only when:
    subject identity and tenant are verified
    AND subject is authorized for this object and action
    AND purpose is permitted and sufficiently justified
    AND record lifecycle allows processing
    AND destination and field set satisfy policy
    AND current label and policy version are valid
otherwise deny or route to explicitly approved review
```

Even those conditions form only a **logic skeleton**. Legal/sector rules, consent, or data-subject rights can introduce independent requirements that label comparisons cannot capture.

## 4. Policy Decision Model: Beyond Simple ALLOW/DENY

A policy engine often needs richer outcomes than a boolean flag:

| Effect | When Used | What the System Must Do |
|---|---|---|
| `DENY` | Wrong tenant, missing permissions, invalid purpose, or explicit block. | Return no content; emit no sensitive export/event. |
| `PERMIT` | All conditions and field sets satisfied. | Execute exact action within scope only. |
| `PERMIT_WITH_OBLIGATIONS` | Permitted, yet requires trimming fields, masking, or auditing. | **Enforce every obligation before releasing data.** |
| `REQUIRE_REVIEW` | Uncertain content, sensitive export, or exception needing approval. | Block unapproved action and create review workflow. |
| `NOT_APPLICABLE` | Specific rule does not apply. | Never turn into `PERMIT` by default; follow combining policy. |
| `INDETERMINATE` | Missing label, failed attribute source, unloaded policy. | Apply explicit safe behavior; never fail open. |

**Obligations** are **mandatory conditions** attached to permission, such as:

- Return only `order_id`, `status`, `shipment_eta`.
- Partially mask account numbers on the server.
- Drop `customer_email` from statistical events.
- Allow export only within approved timeframe and recipient scope.
- Record minimal audit metadata for sensitive access.

A "permit with masking" decision where the enforcement point lacks masking support must resolve **safely**, e.g., denying or routing to a controlled alternative—never dropping the obligation and serving plaintext.

## 5. Precedence Rules When Multiple Policies Apply

One record might simultaneously carry `classification=CONFIDENTIAL`, category `FINANCIAL`, tenant A, state `RESTRICTED_USE`, and field label `bank_account`. Explicit **policy combining rules** are essential.

An **illustrative** precedence order:

1. **Mandatory limits** from regulations/policies, deleted/restricted objects, cross-tenant mismatches, or insufficient rights -> deny.
2. **Missing trusted labels, unreviewed data, or indeterminate policies** -> never publish; use pending state or safe path.
3. **Category/field special requirements** -> mandate masking, projection, secret protection, or block specific actions.
4. **Role, purpose, and object-ownership permissions** -> allow only in-scope actions.
5. **Approved exceptions** -> affect only the approved fields, actions, assets, versions, recipients, and timeframe.
6. **Obligation enforcement check** -> if masking, logging, or destination checks cannot run, withhold sensitive payloads.

Combining rules must be versioned and tested. **Never auto-prioritize `PERMIT` just because one policy permits** while another blocks the related action.

### Unclassified or Conflicting Labels

- Unlabeled records never default to `PUBLIC`.
- When two sources disagree on labels, never pick **the lowest label** just to optimize UX.
- If a content version changes while a classifier lags, stale classifier results must not overwrite newer decisions.
- Minimal emergency read access for incident fixes requires a separately approved workflow; never treat `fail-open` as a general emergency mode.

**Fail securely** does not always require halting every service completely. A UI can switch to a PII-free notice or show only approved public content; the non-negotiable rule is **never widening sensitive data access**.

## 6. Label-Based Handling Policy: Action Matrix

The table below is a **starting point for policy design**, not a substitute for subject/tenant/purpose checks:

| Label / Scenario | API Read | Export / Share | Logs | Lifecycle |
|---|---|---|---|---|
| `PUBLIC` approved for release | Publicly readable for **exact published version**. | Export per rights and fitting license/purpose. | Public does not excuse logging IPs/tokens/bodies endlessly. | Update/takedown per publication policy. |
| `INTERNAL` | Internal authorized/contextual users. | No automatic external export. | Minimal operational metadata. | By purpose and obligations, not label alone. |
| `CONFIDENTIAL` | Task/record/field permissions. | Verify recipient and projection; may require review. | Redact PII/secrets; restrict rights and TTL. | Clear owner and fitting keep/delete rules. |
| `RESTRICTED` | Tight permissions and fitting oversight. | Strictly limited; review before sensitive actions. | Never log raw content; fitting audit. | Protect backups, copies, restore rights. |
| `UNCLASSIFIED_PENDING` | Secure/authorized channels for classification only. | Never auto-publish or auto-export. | Never log unknown content. | Manage review queue; neither auto-delete nor keep forever. |
| Category `CREDENTIAL` | Serve designated secret functions only, never display data. | Never place secrets in client/event/standard exports. | Never log secrets or sensitive tokens. | Rotation/revocation and dedicated policy. |
| Category `PERSONAL` | Assess rights, purpose, and minimal fields. | Requires sharing conditions and recipient accountability. | Keep PII out of default debug logs. | Define retention need, subject rights, and copy handling. |

Do not try to build a universal **`classification -> retention_seconds`** formula. A `CONFIDENTIAL` contract may require retention under obligations; temporary logs of the same label expire much sooner. Retention must follow **purpose, record class, trigger events, obligations, and valid exceptions**.

## 7. PAP–PDP–PIP–PEP Architecture

Policy automation architectures commonly separate duties as follows:

- **PAP — Policy Administration Point:** where authorized personnel author, review, approve, and version policies.
- **PDP — Policy Decision Point:** evaluates requests against approved policies and returns decisions with obligations.
- **PIP — Policy Information Point:** provides trusted attributes like label metadata, tenant, owner, purpose, consent/restriction state, roles, and destinations.
- **PEP — Policy Enforcement Point:** **blocks or executes** decisions—such as API gateways, services, query layers, export workers, or download gateways.

```mermaid
flowchart LR
    ADM["Data owner / Security / Privacy"] --> PAP["PAP: review + policy version"]
    PAP --> PDP["PDP: policy decision"]
    DB[("Data inventory + trusted labels")] --> PIP["PIP: verified metadata"]
    ID["Identity + tenant + purpose context"] --> PIP
    REG["Retention / approval registry"] --> PIP
    PIP --> PDP
    USER["Caller / Worker / Partner"] --> PEP["PEP: API, export, event, search"]
    PEP --> PDP
    PDP -->|"effect + obligations + decision id"| PEP
    PEP --> DATA[("Record / file / derived data")]
    PEP --> AUDIT[("Minimal audit + metrics")]
```

In production, **an unenforced decision protects nothing**. The PEP must deny when conditions fail or obligations cannot execute. PIP sources must resist tampering and handle stale data.

### Policy Plane vs. Data Plane

- **Control/policy plane:** manages taxonomies, rules, versions, approvals, testing, and decision combining.
- **Data plane:** APIs, databases, queues, file stores, and jobs touching real data.

Separating planes keeps rules consistent, yet creates an operational dependency: if the PDP fails, the PEP needs a **pre-designed safe mode**, never opening all data. Low-risk decisions may use short-lived version/context-bound caches; **never honor stale decisions after permissions revoke**.

## 8. Controlled Policy-as-Code Authoring

**Policy-as-code** expresses rules so they can be version-controlled, reviewed, tested, and released like software. Languages may be internal DSLs, YAML/JSON configs, or dedicated engines; file format alone does not make a policy sound.

Illustrative **YAML DSL example**, not ready-to-run config for a specific engine:

```yaml
policy_id: order-data-handling
version: 12
status: APPROVED
combining_rule: deny_overrides
default_effect: DENY
rules:
  - id: deny_cross_tenant
    when:
      subject.tenant_verified_equals: object.tenant_id
      predicate_result: false
    effect: DENY
    reason: CROSS_TENANT
  - id: support_view_assigned_order
    when:
      action: VIEW_ORDER
      subject.role: SUPPORT
      subject.assignment_matches_object: true
      purpose: CUSTOMER_SUPPORT
      object.lifecycle: ACTIVE
      object.classification_in: [INTERNAL, CONFIDENTIAL]
    effect: PERMIT_WITH_OBLIGATIONS
    obligations:
      allow_fields: [order_id, status, delivery_window]
      audit: METADATA_ONLY
  - id: review_sensitive_export
    when:
      action: EXPORT_RAW
      object.classification_in: [CONFIDENTIAL, RESTRICTED]
    effect: REQUIRE_REVIEW
    obligations:
      approval_policy: sensitive_export
  - id: block_secret_in_logs
    when:
      action: WRITE_LOG
      object.categories_contains: CREDENTIAL
    effect: DENY
    reason: SECRET_IN_LOG
```

**Important:** This YAML merely illustrates the idea; an actual engine must precisely define `when` evaluation, ordering, missing attributes, and multi-rule matches. It omits full legal rights, tenant checks on every rule, owners, consent, and field contents. Never copy it to production assuming complete protection.

### Policy-as-Code Review Rules

1. Every rule has an **ID, owner, purpose, rationale, and version**.
2. Senior/privileged reviewers check changes that widen access.
3. Include **positive and negative tests**, especially cross-tenant, wrong-purpose, unclassified records, and sensitive fields.
4. Validate label **schemas and taxonomies**; renaming a label must never silently disable a rule.
5. Diff **old vs. new policy outcomes** before turning on enforcement.
6. Maintain **rollback policies** and manage previously issued decisions.
7. Require approved exception/override workflows—never hot-patch production policies outside audit.

### Do Not Confuse Policy Rules with Data Deletion Commands

A rule `record.retention_expired=true` should signal a **verified lifecycle workflow**, never run blind `DELETE` statements everywhere. Deletion involves obligations, contracts, legal holds, copies, and recovery; use dedicated workflows.

## 9. Automation Loop: From Event to Effect and Evidence

Label-based decisions trigger across events:

| Trigger | Objects to Inspect | Typical Effect |
|---|---|---|
| **Ingest/upload** | File, record, schema, source metadata. | Assign safe label, quarantine/route to review, check minimization. |
| **Read/API request** | Caller, record, field, purpose, tenant. | Deny, project, mask, audit. |
| **Update record** | New fields, attachments, content version. | Reclassify, tighten protection, invalidate caches. |
| **Export/download** | Asset/version, fields, recipient, channel. | Review, generate minimized export, controlled links. |
| **Publish event** | Payload, topic, consumer group, categories. | Emit needed fields only, attach metadata, limit recipients. |
| **Index/analytics** | Derived content and linkability. | Inherit or reassess labels, filter fields, gate search. |
| **Log/trace** | Message text, exceptions, headers. | Redact, emit only diagnostic metadata. |
| **Retention trigger** | Purpose, retention limit, holds, record/copy state. | Route to archive/delete/restrict workflow. |
| **Restore/replay** | Snapshot, label version, post-backup changes. | Reapply deletions/permissions/labels; verify before serving. |

```mermaid
flowchart TD
    A["Action/trigger needing data processing"] --> B["Load identity, tenant, purpose from trusted sources"]
    B --> C["Load record, label, and content version"]
    C --> D{"Label/metadata valid and fresh?"}
    D -- "No" --> E["Temporary protection / deny / review"]
    D -- "Yes" --> F["PDP evaluates active policy version"]
    F --> G{"Decision"}
    G -- "DENY" --> H["Block + minimal audit"]
    G -- "REQUIRE_REVIEW" --> I["Approval workflow; action paused"]
    G -- "PERMIT" --> J["PEP enforces exact action/scope"]
    G -- "PERMIT_WITH_OBLIGATIONS" --> K["Projection / masking / recipient limits"]
    K --> L{"Obligations succeeded?"}
    L -- "No" --> H
    L -- "Yes" --> J
    J --> M["Log outcome, decision ID, reconcile copies"]
```

A crucial point is **never evaluate policy once and trust it forever**: records, permissions, consent, tenant assignments, or policy versions change. Design which events force re-evaluation.

## 10. End-to-End Example: Order Data with Multiple Recipients

**Hypothetical context:** a commerce platform stores orders and sends data to warehouses, shipping carriers, accounting, support, and analytics.

An internal record:

```json
{
  "order_id": "ord_882",
  "tenant_id": "tenant_shop",
  "customer_ref": "cust_17",
  "recipient_name": "Sample Recipient",
  "delivery_phone": "0000000000",
  "delivery_address": "Simulated Address for Lesson",
  "amount_minor": 250000,
  "currency": "VND",
  "payment_ref": "pay_2026_01",
  "status": "READY_TO_SHIP"
}
```

Values are **synthetic data**. Label metadata:

```yaml
asset_id: order_record_ord_882
classification: CONFIDENTIAL
categories: [PERSONAL, FINANCIAL, TRANSACTIONAL]
tenant_id: tenant_shop
owner: fulfillment_team
approved_purposes:
  - ORDER_FULFILLMENT
  - PAYMENT_RECONCILIATION
record_version: 8
label_state: APPROVED
label_policy_version: 12
retention_policy_ref: order_transaction_policy
```

### Handling Matrix by Purpose

| Recipient / Action | Required Field Set | Automation Decision |
|---|---|---|
| **Shipping adapter** | Order ID and recipient/address/contact truly needed to deliver. | `PERMIT_WITH_OBLIGATIONS`: project per delivery purpose; send only to approved partners. |
| **Finance ledger** | Order/payment references, amount, currency, status. | Omit `delivery_address` and `delivery_phone` if unneeded. |
| **Support** | Order ID, status, delivery window; certain fields viewable per task. | ABAC by assigned staff; mask unneeded fields. |
| **Analytics** | Date, order count, aggregated revenue per purpose. | Generate derived dataset, check small groups, avoid copying raw records. |
| **Technical logs** | Request ID, errors, latency, and outcome. | Never log raw order bodies, phone numbers, or payment secrets. |
| **Public order tracking** | Permitted status shown to the rightful customer. | Verify ownership/token access; never mean a publicly open endpoint for everyone. |
| **Staging/test** | Record shape, state transitions, edge cases. | Generate synthetic data instead of copying production by default. |

**You cannot use one rule** `CONFIDENTIAL -> always mask all fields` because carriers need certain plaintext fields to deliver. Instead evaluate **who receives it, why, which fields, and via which path**.

### Data Map for Enforcement

```mermaid
flowchart LR
    CHECK["Checkout"] --> O[("Orders DB + label")]
    O --> API["Order API PEP"]
    API --> SUP["Support DTO"]
    O --> SH["Shipping Projection PEP"]
    SH --> V["Approved Shipping Partner"]
    O --> F["Finance Projection PEP"]
    F --> LED[("Ledger")]
    O --> E["Event Outbox"]
    E --> ANA["Aggregated Analytics PEP"]
    ANA --> DW[("Analytics Store")]
    API --> LOG[("Structured minimal logs")]
    O --> BK[("Backup + restore controls")]
    POLICY["PDP + trusted metadata"] --> API
    POLICY --> SH
    POLICY --> F
    POLICY --> ANA
```

Data lives in many places. Labeling the Orders DB is only an **input**—worthless if the shipping adapter, event publisher, analytics ETL, and exports ignore policy.

## 11. Enforcing in APIs: Server-Side Projection and Masking

**Critical boundary:** Policies must be evaluated and enforced **before sensitive data leaves the server**.

Java/Spring Boot-style **near-Java pseudocode** illustrating responsibilities (not a complete controller):

```java
OrderView getOrderForSupport(String orderId, AuthenticatedActor actor) {
    Order order = orderRepository.findAuthorizedContext(orderId);

    PolicyRequest request = PolicyRequest.of(
        actor.verifiedIdentity(),
        actor.verifiedTenant(),
        "VIEW_ORDER",
        "CUSTOMER_SUPPORT",
        order.id(),
        order.tenantId(),
        order.label(),
        order.version()
    );

    PolicyDecision decision = policyDecisionPoint.evaluate(request);
    if (decision.isDeny() || decision.requiresReview()) {
        throw new AccessDeniedException("Order not available for this action");
    }

    // PEP permits only fields authorized in the decision.
    // Never return JPA entities or serialize order directly.
    OrderView response = orderProjection.applyAllowlistAndMask(order, decision);

    if (!response.appliedAllMandatoryObligations()) {
        throw new AccessDeniedException("Mandatory data controls not applied");
    }

    auditService.recordMinimalDecision(decision.id(), actor.subjectRef(), order.id());
    return response;
}
```

Real implementations need **real authorization checks**, schema validation, transaction consistency, and proper error handling. `findAuthorizedContext` must never skip tenant/owner checks; `PolicyDecision` must come from a trusted PDP, never from client-crafted HTTP requests. `OrderView` should be a DTO decoupled from persistence entities.

### Why Not Mask in the Frontend?

If an API returns:

```json
{
  "order_id": "ord_882",
  "status": "READY_TO_SHIP",
  "delivery_phone": "0000000000",
  "delivery_address": "Simulated Address for Lesson"
}
```

and the frontend hides the phone number with CSS, data still sits in **network responses, browser memory, caches, and developer tools**. Masking/projection protects sharing scope only when applied **before** transmitting to unauthorized recipients.

A support response might need only:

```json
{
  "order_id": "ord_882",
  "status": "READY_TO_SHIP",
  "estimated_delivery_window": "Same day"
}
```

A rule may grant address access **only when** staff holds active exception-handling duties for that exact order—defined as a separate action/purpose, not granted to all support staff.

## 12. Record Labels and Field Labels Must Work Together

A `CONFIDENTIAL` record may contain fields with differing requirements:

| Field | Field Category / Sensitivity | Purpose-Based Action |
|---|---|---|
| `order_id` | Linkable identifier, traceable to an individual. | Use in approved flows; avoid arbitrary public exposure. |
| `status` | Business state. | May be sent to order-owning customer or assigned support. |
| `delivery_phone` | Personal contact. | Shipping/support with concrete need only; mask when full number unneeded. |
| `delivery_address` | Personal/location. | Delivery endpoints only; exclude from logs and aggregate reports. |
| `payment_ref` | Financial linkage. | Accounting/reconciliation per rights; never toss into generic events casually. |
| `amount_minor` | Financial transaction. | Needed for records; dashboards need aggregates only. |
| `provider_api_secret` | Credential if found in configs—**never belongs in order records**. | Must never appear in APIs, logs, or datasets. |

A **record label** describes protection for the whole record. **Field labels/projections** govern exact fields leaving a processing point. For unstructured files like PDF/Office documents, also inspect **paragraphs, tables, metadata, comments, hidden sheets, speaker notes, and embedded files** rather than guessing from filenames.

Never downgrade a **source record** merely because a derived output stripped PII. Create a new asset, record lineage, and evaluate the **output's** classification separately.

## 13. Automation for Exports and Third-Party Sharing

Exports are high-risk boundaries because data can leave direct system control.

An export policy should evaluate at minimum:

1. **Who** requests the export—authenticated and duty-bound?
2. **Which data** and exact version—are labels/categories still valid?
3. **Purpose** assessed and which exact fields are truly needed?
4. **Who is the recipient**, and are they within approved scope?
5. How are **transfer channels and target stores** governed?
6. Is **override approval** needed where default policy blocks?
7. How are **download expiry, retention, and deletion** of the export managed?
8. Upon revocation, which **links, tokens, caches, and copies** must be handled?

```mermaid
flowchart TD
    A["Export request"] --> B["PDP: actor + purpose + labels + destination"]
    B --> C{"Decision"}
    C -- "DENY" --> D["Deny and log metadata"]
    C -- "REQUIRE_REVIEW" --> E["Approval with scope, owner, version, expiry"]
    E --> F{"Approved for exact version and scope?"}
    F -- "No" --> D
    F -- "Yes" --> G["Create projection/derived asset"]
    C -- "PERMIT_WITH_OBLIGATIONS" --> G
    G --> H["Inspect output content/fields/metadata"]
    H --> I{"Meets conditions?"}
    I -- "No" --> D
    I -- "Yes" --> J["Grant controlled download channel + audit + retention"]
```

**Override approval differs from relabeling:** letting a partner read part of a Confidential contract can use a **narrowly scoped access exception and data-reduced copy** without turning the whole contract Public.

### Post-Export Revocation

Revoking new links cannot guarantee erasing copies partners already downloaded. Therefore prioritize **pre-export minimization, recipient limits, fitting processing/contract terms, and copy tracking**. Never claim data was "fully revoked" simply because a token expired.

## 14. Policies on Events, Queues, CDC, and Data Streaming

Labeled records can travel via outboxes, event buses, CDC, queues, or DLQs. Enforcement points extend well beyond user-facing APIs.

**Non-minimal** event example:

```json
{
  "event_type": "order_shipped",
  "order_id": "ord_882",
  "customer_name": "Sample Recipient",
  "phone": "0000000000",
  "delivery_address": "Simulated Address for Lesson",
  "payment_ref": "pay_2026_01",
  "full_order_payload": "..."
}
```

If consumers only count completed deliveries, that payload emits off-purpose data. A minimal event might be:

```json
{
  "event_id": "evt_721",
  "event_type": "order_shipped",
  "order_ref": "ord_882",
  "occurred_at": "2026-11-30T07:00:00Z",
  "source_record_version": 8,
  "classification": "CONFIDENTIAL",
  "label_policy_version": 12
}
```

`order_ref` can still link to individuals and should not be treated as anonymous. Consumers doing aggregation may need only **period counts** without record-level IDs if architecture permits.

### Technical Requirements for Event Policies

- **Producers** evaluate policy before publishing; use **allowlist** schemas—never serialize raw entities.
- **Topic/consumer access** restricted by duty and label; never let every team subscribe to everything to pick what they want.
- **Labels/provenance** travel with payloads sufficiently or resolve via trusted registries.
- **Consumers** never trust labels from untrusted senders; check tenant/purpose and destination rights.
- **Retries/DLQs** carry dedicated retention, preventing PII from lingering indefinitely on job failures.
- **Replays** do not restore old permissions by default; where current-state decisions apply, query live sources/policies.
- **Idempotency/versioning** prevents old events from overwriting newer labels or resurrecting deleted data.

Labels stamped when an event emits are **contextual snapshots**, not guaranteed valid hours later when consumers process them. Define which actions rely on historical labels versus which require **re-evaluation**.

## 15. Search, Indexes, Caches, and Warehouses: Policy Must Follow Derived Data

An OCR or search pipeline may take a `RESTRICTED` PDF and generate **text indexes and snippets**. If the search endpoint skips label/permission checks, users see sensitive excerpts even when the source file is locked down.

| Derived Location | Risk | Required Enforcement Point |
|---|---|---|
| **Search index** | Queries return sensitive snippets to unauthorized users. | Document/field ACLs, caller-scoped result filtering, sync rights/content. |
| **Preview/thumbnail** | Stale previews remain downloadable after permission/label changes. | Controlled links, invalidation, source-version checks. |
| **Cache** | Cache keys omit tenant/scope, leaking another user's data. | Context/policy-isolated caching, invalidation on permission edits. |
| **Warehouse** | Joining multiple sources increases identifiability. | Reclassify derived data, query permissions, and minimization. |
| **Materialized view** | Aggregates still expose small groups with personal data. | Check aggregation level, filters, permissions, and re-identification. |
| **Object storage export** | Misconfigured public-read files. | Generate only approved download paths; verify actual ACLs. |

### Never Blindly Propagate the "Lowest Label" to Derived Data

For **verbatim copies**, preserve source-equivalent safeguards per policy. For **projections, aggregates, redactions, or joins**, evaluate **the output content**:

- An aggregated report may carry less personal data than its source if conditions are met.
- Joining with customer tables can **raise** identifiability.
- A PDF covered with shapes yet retaining a text layer is **still unsafe**.
- Hashes/IDs remain linkable if mapping tables exist.

Choosing derived labels requires lineage, policy versions, and appropriate approval evidence—never just run `MAX(classification)` or `MIN(classification)` as the final word.

## 16. Automation for Logs, Traces, and DLP

Logs, traces, and error trackers become common leak vectors when developers log raw requests/responses.

**Avoid logging:**

```text
ERROR failed to process checkout, request_body={name, phone, address, card_token, ...}
```

**Prefer structured logs with permitted fields:**

```json
{
  "event": "shipping_adapter_failed",
  "request_id": "req_6c11",
  "operation": "submit_shipment",
  "error_code": "PROVIDER_TIMEOUT",
  "retryable": true,
  "elapsed_ms": 2300
}
```

A **logging PEP** can look up schema field labels, apply allowlists, and redact secrets/PII before shipping to log backends. However:

- Log interceptors **miss** plenty of unstructured data. Combine with reviews, debug limits, and tests.
- Exception messages, HTTP headers, SQL parameters, trace tags, and filenames can also carry sensitive info.
- `request_id` can link user activity; enforce access rights and retention.
- If the policy engine fails, never fall back to `log raw body for troubleshooting`.

### DLP and Classifiers Are Only Signal Sources

Scanners may tag an asset `FINANCIAL` or `PERSONAL`; matches can be **false positives**. Conversely, finding nothing **proves zero sensitive data does not exist**, especially in images, PDFs/Office files, encrypted archives, or new data formats. Automation must handle `PENDING_REVIEW`, `UNKNOWN`, label disputes, and false-positive verdicts via workflow—never auto-lower protections.

**Sound rule:** Detection -> candidate label -> review/policy -> effective label -> enforcement. Unscannable files must enter an explicit safe mode, never auto-converting to Public.

## 17. Label-Based Retention and Deletion: Limits and Conditions

Labels can trigger **lifecycle workflows**, yet retention should never derive solely from sensitivity.

A complete model needs:

```text
Retention decision inputs:
  record_id and content version
  business purpose / applicable obligations
  data category and classification
  event that starts retention clock
  approved retention policy version
  legal hold / dispute / restriction state
  data copies and downstream lineage
  deletion feasibility and verification evidence
```

| Asset Type | Why Kept? | Automated Action to Evaluate |
|---|---|---|
| Active order record | Fulfill valid transaction. | Keep needed fields only; do not delete before purpose completes. |
| Accounting records with mandates | Concrete duties under applicable rules. | Restrict access and purpose; keep only required subset for exact term. |
| Diagnostic logs | Troubleshoot failures within needed window. | Policy-defined TTL; exclude raw PII by default. |
| Single-use export files | Purpose-bound sharing. | Expiring links, usage limits, cleanup on server and recipient. |
| OCR/index/previews | Support search and display. | Delete/update when source expires, changes permissions, or is deleted. |
| Backups/snapshots | Recover data still under valid need. | Retention schedules, safeguards, post-restore deletion handling. |
| Test data | Validate features. | Use synthetic data; delete temp sets when unneeded. |

### Protected Deletion Workflow

```mermaid
flowchart TD
    A["Retention trigger / delete request"] --> B["Verify subject, purpose, policy, asset"]
    B --> C{"Valid retention basis or restriction remains?"}
    C -- "Yes" --> D["Limit usage, keep needed subset, set review date"]
    C -- "No" --> E["Build deletion plan via lineage"]
    E --> F["Delete/trim source and controllable derived copies"]
    F --> G["Record tombstone/change to prevent resurrection"]
    G --> H["Reconcile indexes/caches/queues/exports and recipients"]
    H --> I["Log minimal outcome and copies awaiting backup expiry"]
```

**Never run irreversible deletions simply because** `classification=PUBLIC`, `LOW_RISK`, or a classifier returned low probability. Likewise, `RESTRICTED` is never grounds for indefinite retention. Lifecycle systems must balance **valid keeping mandates and deletion/restriction requests**.

### Restores Can Resurrect Old Data

Backups capture records and labels at **snapshot time**. Post-restore, **reapply deletions, permission edits, consent/processing restrictions, and labels** from trusted post-backup sources, then verify before serving traffic. Never rely solely on labels inside old snapshots.

## 18. Consistency and Preventing Race Conditions

Policy automation drawing from multiple metadata stores can hit **time-of-check to time-of-use (TOCTOU)**: a label looks valid at check time, yet before the payload ships, the record becomes more sensitive or the user loses access.

Scenarios to guard against:

| Scenario | Risk | Control |
|---|---|---|
| Record edited between check and export | Unapproved data exported. | Bind content versions, snapshots/transactions, or re-check before release. |
| Lagging classifier worker | Stale result downgrades newer record. | Optimistic concurrency; reject stale versions. |
| Cache holds stale ALLOW decision | Revoked users retain access. | TTLs/invalidation, policy/subject versions, revocation mechanisms. |
| Tighter policy not yet loaded on all PDPs | Inconsistent enforcement. | Version pinning/rollout, health checks, fail securely. |
| Event retry/replay post-deletion | Deleted record resurrected. | Tombstone/change ledgers, idempotency, reconciliation. |
| Backup restore reverts to old labels | Reopens restricted data. | Reapply changes and rights before serving. |

### Optimistic Concurrency Example for Labels

```sql
UPDATE data_assets
SET classification = :approved_label,
    label_policy_version = :policy_version,
    record_version = record_version + 1,
    updated_at = now()
WHERE asset_id = :asset_id
  AND tenant_id = :verified_tenant_id
  AND record_version = :expected_version
  AND classification = :expected_old_label;
```

If **0 rows** update, never blindly swap `expected_version` with the new version and retry: **re-read content, authority, and decision**. SQL is one concurrency guard—not a substitute for approvals, transactions, and audits.

### PEPs and Policy Decisions Must Share Versions

Policy updates can alter allowed field lists. An older PEP unfamiliar with a new obligation might **skip masking**. Check compatibility, version PDP–PEP contracts, and reject decisions carrying mandatory obligations a PEP cannot execute.

## 19. How Do Overrides and Policy Exceptions Take Effect?

When an employee asks to "drop Restricted to download a file," systems must distinguish:

- **Classification override:** is the current label wrong given content or rules?
- **False-positive verdict:** did a detector misfire on a match?
- **Policy/access exception:** data stays sensitive, yet can **one specific action** be allowed within an approved scope?

A valid approval should specify:

```yaml
exception_id: export_approval_204
request_kind: ACCESS_EXCEPTION
asset_id: report_2026_q4
content_version: 6
effective_classification: CONFIDENTIAL
action: EXPORT_SUMMARY
purpose: FINANCIAL_RECONCILIATION
recipient: approved_accounting_partner
allowed_fields:
  - invoice_ref
  - amount_minor
  - currency
expiry: "Per approved duration"
requested_by: verified_user_ref
approved_by: authorized_reviewer_ref
policy_version: 12
status: APPROVED
```

This is an **illustrative** record. `status: APPROVED` **does not mean** the export succeeded; verify content version, approver authority, scope, and active status at **execution time**. The source retains `CONFIDENTIAL`; sending a summary to one partner never turns the source Public.

**Break-glass** for emergencies must also enforce authority, scope, expiry, alerts, and post-review—never downgrade labels to Public to bypass policies.

## 20. Automated Policy Testing with Targeted Scenarios

Policy-as-code is trustworthy only when tested alongside **actual enforcement points**. PDP unit tests are necessary yet never prove PEPs stripped fields or caches invalidated.

| Test Case | Key Input | Expected Result |
|---|---|---|
| Approved Public | Exact published version, public read action. | Returns **exact approved version**, no hidden/internal fields. |
| Internal in other tenant | Tenant B caller, tenant A record. | `DENY` despite both being Internal. |
| Support views assigned order | Right tenant caller, Support purpose. | Minimal DTO only; no unneeded raw PII. |
| Support downloads all data | `EXPORT_RAW` action, Confidential label. | Denied or routed to review per policy; never returns full entity. |
| Missing label | `UNCLASSIFIED_PENDING` record. | Never auto-published or auto-exported. |
| Client-supplied label | Request sends `classification=PUBLIC`. | Rejects client label as effective label. |
| Policy/PDP unavailable | No trusted decision available. | Defined safe path; never emits sensitive data. |
| Unsupported obligation | PDP requires mask while PEP lacks mapper. | Blocks; never returns raw field. |
| Record edited post-approval | Content version increments. | Old approval stale; neither downgrades nor exports new version. |
| DLP false positive on one match | Asset still holds other PII. | Never auto-downgrades entire asset. |
| PDF with hidden text | Release version only covered shapes visually. | Fails safe-redaction check. |
| Queue replay | Old event for restricted record. | Follows active policy state; never reopens data. |
| Warehouse join | Multi-source aggregate causes re-identification. | Re-reviews output label and target permissions. |
| Cross-tenant cache | Same order ref across contexts. | Never serves wrong tenant or wrong scope. |
| Retention trigger | Record past deadline yet valid retention obligation remains. | Never deletes against obligation; limits purpose and reviews. |
| Backup restore | Snapshot missing recent deletions/rights edits. | Reapplies state and verifies before serving. |
| Log exception | Error holds delivery/secret info. | Redacted log; no raw payload. |
| Expired override | Old approved token/export. | Grants no new access; invalidated wherever feasible. |

Tests must inspect **actual payload outputs** (any leaked fields?), **policy decisions**, and **downstream states**. Checking "HTTP 200" or "PDP returned PERMIT" is not enough.

### Property-Based and Regression Testing

Define invariants:

```text
Invariant 1: A caller from another tenant cannot obtain a protected record.
Invariant 2: A client cannot lower effective classification by changing input.
Invariant 3: A mandatory mask/projection obligation cannot be silently skipped.
Invariant 4: An expired approval cannot authorize a new export.
Invariant 5: A deleted/restricted record cannot become publicly readable after restore.
Invariant 6: Changes to classification/policy trigger downstream reconciliation.
```

Test with **synthetic records** covering edge cases: multi-label assets, unclassified records, hidden file metadata, delayed events, and revoked permissions. Never put real customer/card data in tests just to check rules.

## 21. Rolling Out New Policies: Shadow, Canary, and Rollback

Policy changes can impact thousands of APIs/exports/jobs. Turning on global blocking immediately risks **false positives** disrupting business; loosening rules risks leaking sensitive data.

A sound rollout sequence:

1. **Design:** state goal, affected data, owners, recipients, and legal/policy conditions.
2. **Static validation:** check DSL syntax, taxonomies, schemas, rule conflicts, and obligation contracts.
3. **Unit + integration tests:** include negative tests and payload/content checks.
4. **Shadow evaluation:** evaluate new policy in observe mode; **never let shadow decisions bypass active policy**.
5. **Diff:** compare flipped permit/deny decisions across sources, categories, tenants, purposes, and risk tiers.
6. **Canary:** apply narrowly with rollback paths and impact monitoring.
7. **Approval:** authorized approvers sign off on widened access, retention edits, or sensitive-data impacts.
8. **Rollout:** pin versions or maintain PDP/PEP compatibility; log policy versions in audits.
9. **Monitor + rollback:** watch leaks, false positives, latency, and drift; factor changed data into rollbacks.

### Rollback Cannot Always Undo Past Effects

If a buggy policy allowed downloading a sensitive file, rolling back the policy **does not recall downloaded files**. Engage incident response to assess scope, recipients, and remediation. If a buggy policy deleted records, rolling back code **does not restore** lost rows. Constrain **irreversible actions** and require proportionate approvals/verification.

## 22. Observability and Accountability for Policy Automation

Measure both **decisions** and **enforcement**:

| Metric | Question | Notes |
|---|---|---|
| Policy evaluation count | How many requests are evaluated? | Break down by action/source without leaking PII. |
| Deny/review/permit distribution | How do decisions affect workflows? | Rising denies may signal attacks or buggy rules. |
| Obligation enforcement failure | Did masking/projection ever fail to run? | Never fall back to raw content. |
| Unknown/unclassified asset rate | How many records lack trusted labels? | Prioritize by risk, not raw volume alone. |
| Policy decision latency | Is PDP becoming a bottleneck? | Track p95/p99 per action within operational bounds. |
| Stale label/policy rate | How many decisions use outdated metadata? | Narrow stale decision windows when permissions change. |
| Label propagation lag | How slowly do downstream rights/labels sync? | Prioritize upgrades tightening safeguards. |
| Export approval backlog | How do pending exceptions impact business? | Never rubber-stamp temporary access to clear backlogs. |
| Cross-tenant denial | Signs of boundary probing? | Minimal audit; avoid storing unneeded raw identifiers. |
| Retention/delete completion | Which copies succeeded/failed on schedule? | Honestly log exceptions and backup limits. |
| Drift between source and destination | Do indexes, caches, warehouses mirror policy? | Measure impact scope rather than raw event counts. |
| Unauthorized export incidents | Did out-of-policy actions succeed? | Trigger incident response, not just dashboard charts. |

A minimal decision log might look like:

```json
{
  "event": "label_policy_decision",
  "decision_id": "pd_84cc",
  "policy_id": "order-data-handling",
  "policy_version": 12,
  "asset_ref": "ord_882",
  "action": "VIEW_ORDER",
  "purpose": "CUSTOMER_SUPPORT",
  "effect": "PERMIT_WITH_OBLIGATIONS",
  "obligation_outcome": "APPLIED",
  "record_version": 8
}
```

Even transaction IDs can link to personal data. Protect logs, bound access/retention, and exclude request bodies, card numbers, addresses, or document text from audits. **Decision audits** and **technical logs** may carry different purposes and durations.

## 23. Common Design Mistakes

**"Having a Restricted label means the API is safe."** False if APIs fail to verify tenant, action, purpose, fields, and enforce decisions.

**"PUBLIC means dropping all access controls."** Only approved publication versions allow public reads; editing, admin, deletion, and related exports still require controls.

**"Labeling at the table level suffices for every record."** One table may mix drafts, published files, financial data, and user data of varying sensitivity.

**"Pick the easiest permit rule on policy conflicts."** Can waive mandatory restrictions. Define combining rules and explicit deny precedence.

**"PDP returning allow means no DTO needed."** Decisions may carry mandatory **projection/masking** obligations. Returning raw entities violates minimization.

**"Masking in the frontend hides the data."** Payloads already hit the browser; masking must happen at an authorized server boundary.

**"DLP found no PII, so the asset is Public."** Scanners miss images, PDFs, Office files, new formats, and combined attributes.

**"If the policy server is down, allow temporarily for uptime."** Fail-open leaks sensitive data. Design safe paths such as serving published content or PII-free responses.

**"Policy exceptions stay valid after file edits."** Approvals must bind versions/scopes; content changes invalidate old decisions.

**"Confidential means keep longer."** Security tiers do not dictate retention; use purpose, obligations, and lifecycle milestones.

**"Deleting the source finishes the job."** Search, caches, queues, exports, vendors, and backups may retain copies.

**"Policy-as-code removes the need for rollback drills."** Faulty policies can halt workflows or leak data; test, canary, monitor, and plan incident steps.

## 24. Case Study: Automating Data Controls on a Commerce Platform

**Context:** A platform holds three data groups:

- `orders`: transactions, recipient name, phone, address, amount, status.
- `product_catalog`: Public descriptions and prices for published releases; internally also holds supplier cost and draft prices.
- `documents`: PDF/Office contracts, potentially containing personal data, comments, hidden sheets, or embedded files.

Sources serve **Support**, **Shipping Partner**, **Finance**, **Analytics**, and the **Public Website**. Currently the app stores only a `classification` column in the DB. Export endpoints and the event bus emit **full objects**; error logs dump raw requests; analytics clones whole tables. A proposed "quick fix" labels all assets `INTERNAL` and lets every logged-in employee view them.

### Requirements

1. Propose a taxonomy covering **classification, category, owner, tenant, purpose, and lifecycle**, distinguishing record vs. field granularity.
2. Design **at least five policy rules** covering Support, Shipping, Finance, Analytics, Website, and logs.
3. Identify **needed PEPs** across APIs, exports, events, search, logs, and retention.
4. Build **projections** for three flows—shipping, finance, and public product catalog—explaining which fields are dropped.
5. Design workflows for when DLP flags false positives on a training PDF with dummy codes, and when a contract is redacted for sample publication.
6. Specify handling for **unlabeled records**, **PDP outages**, **stale versions**, **lagging caches**, and **backup restores**.
7. Write at least six negative tests, two policy rollout scenarios, and three monitoring KPIs.
8. Explain why relabeling all assets `INTERNAL` fails to solve data minimization or sharing permissions.

### Solution Guidance

| Flow | Proposed Rule | Rationale |
|---|---|---|
| Support views order | ABAC by tenant, assignment, `VIEW_ORDER`, purpose; summary DTO. | Not every employee may view all orders. |
| Shipping Partner receives shipment | Send only needed delivery fields to approved partners. | Omit amounts, payment refs, or purchase history when unneeded. |
| Finance reconciles | Transaction IDs, amount, currency, status, required proof only. | Do not forward addresses and phones to accounting unnecessarily. |
| Analytics | Build aggregated datasets; check small groups and re-identification. | Cut PII and avoid cloning raw tables. |
| Public Website | Approved catalog releases only; drop `supplier_cost`, `draft_price`, notes. | Public never spans all fields or drafts. |
| Logs/traces | Diagnostic metadata only; redact PII/secrets. | Keep raw payloads out of observability stores. |
| Public PDF template | Build inspected/redacted derived version; approve output version. | Never downgrade the original. |

**Scenario handling:** for false positives, reviewers verify the match on the right destination layer, record a scoped/versioned verdict, and keep asset-label reviews distinct. For unlabeled files or PDP outages, block public export; use safe fallback paths or route to review. If caches/warehouses hold stale labels after **tightening protections**, block at serving points and prioritize reconciliation. After backup restores, reapply active deletions/permissions/labels before serving.

**Suggested negative tests:** client sending `PUBLIC`; cross-tenant access; support calling `EXPORT_RAW`; policy requiring masking on an unsupported PEP; new unclassified record; expired approval; worker applying label from old version; event carrying addresses landing on analytics topic; exception log containing token; PDF covered visually yet still yielding extractable text.

**Suggested KPIs:** accurate policy-denial rate, obligation enforcement failures, stale-label propagation lag, out-of-scope exports, pending-review record share, and review resolution time. Never treat high permit rates as proof of system safety.

## 25. Label-Based Policy Automation Implementation Checklist

- [ ] Clear **taxonomy** covering classification, category, tenant, purpose, lifecycle, retention, and label provenance.
- [ ] **Candidate labels** from classifiers distinguished from policy-trusted **effective labels**.
- [ ] Clients prevented from setting `PUBLIC` or forging approvals to bypass controls.
- [ ] Policies define **ID, owner, version, combining rule, default effect**, and missing-attribute handling.
- [ ] Checks evaluate subject/object/action/purpose/destination—not merely labels or roles.
- [ ] PEPs deployed across APIs, exports, events, search/indexes, logs, sharing, and lifecycle workflows.
- [ ] When policies return `PERMIT_WITH_OBLIGATIONS`, PEPs **mandatorily** enforce masking/projection/audits.
- [ ] Read, raw download, export, edit, publish, delete, and override permissions evaluated separately.
- [ ] **Tenant isolation** and object ownership enforced at every access point, including background jobs.
- [ ] APIs/exports/events carry **purpose-required fields only**; raw entities never serialized.
- [ ] Unstructured data reviewed for text layers, images, comments, metadata, embedded files, and derived outputs.
- [ ] Caches/indexes/warehouses and queues/DLQs maintain lineage, permission-sync policies, and retention.
- [ ] Assets whose content/labels changed cannot reuse old approvals or policy decisions out of scope.
- [ ] Retention/deletion follow purpose, obligations, and copies—never inferred from `PUBLIC`/`RESTRICTED`.
- [ ] Backups/restores plan to reapply deletions, permission edits, and post-snapshot labels.
- [ ] Test/staging default to synthetic data, avoiding production PII clones just to test rules.
- [ ] Workflows handle FP/FN, override approvals, and access exceptions with scope, version, owner, and expiry.
- [ ] Policy-as-code carries negative tests, shadow/canary rollouts, peer reviews, and rollbacks.
- [ ] Safe behavior defined for **PDP unavailable, unknown label, unsupported obligation**.
- [ ] Minimal audits, decision/enforcement metrics, and **source–downstream drift** reconciliation active.
- [ ] Changes to schemas, categories, recipients, laws/policies, or retention trigger re-evaluation.

## 26. Summary

**Label-based policy automation** converts classification metadata into **enforceable control decisions** wherever data travels. Yet **labels alone cannot decide processing rights**: systems must combine labels with **caller, tenant, action, purpose, recipient, content version, and lifecycle**. Approved rules feed **PDPs**, while **PEPs** block or fully execute projections, masking, export controls, and mandatory obligations.

A complete design goes beyond APIs. It tracks **records, fields, events, indexes, caches, warehouses, logs, backups, and exports**, manages false positives, overrides, and policy changes, and integrates **data minimization, retention, deletion, and accountability**. The end goal is not "every piece of data has a label," but ensuring **every use or sharing of data passes a properly scoped, trustworthy, and verifiable decision**.
