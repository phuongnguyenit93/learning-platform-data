# Label-Based Sharing Policy

## 1. What Problem Does a Label-Based Sharing Policy Solve?

A **label-based sharing policy** is a set of rules that determines **which classified data may be shared, with whom, for what purpose, over which channel, and within what scope and duration**, while requiring corresponding safeguards before, during, and after sharing. It turns a label like **INTERNAL**, **CONFIDENTIAL**, or **RESTRICTED** from descriptive metadata into **enforceable and verifiable protective conditions**.

For example, a document containing delivery addresses is labeled CONFIDENTIAL. That label does not mean every internal employee can download the full file, nor does it mean all sharing is forbidden. An assigned courier may need the address for **the active order being delivered**; the BI team may need only province/month counts; a shipping partner may need contact info only during order fulfillment. Sharing policy must distinguish these scenarios rather than relying on a single "Share" button.

The **"Label-Based Sharing Policy"** lesson belongs to the **Label-Based Controls** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module covers designing data classification and minimization policies from inventory and sensitivity labeling to defining processing purpose and sharing scope; applying masking, collection limits, retention, deletion, and protecting logs, copies, and test data throughout the lifecycle. Consequently, sharing policies must cover **both the transmitted content and downstream copies and receiving systems**.

After this lesson, learners can:

1. Distinguish **protection labels**, **data categories**, **processing basis/conditions**, **sharing approvals**, and **technical authorization decisions**.
2. Build a sharing matrix by label, purpose, recipient role, action, and channel type.
3. Design **deny-by-default / fail-closed** policies when labels, permissions, purposes, or recipient details are missing.
4. Implement label-based checks combined with RBAC/ABAC, field scope, record scope, export quotas, and approval conditions.
5. Re-evaluate and relabel derived assets after aggregation, redaction, masking, or partner sharing.
6. Govern download links, APIs, emails, messages, BI, AI, logs, caches, staging, backups, retention, and data deletion.
7. Measure enforcement quality through negative tests, audits, access reviews, and end-of-sharing evidence.

## 2. Proper Perspective: Labels Are Inputs, Not the Entire Decision

A sharing request involves at least three layers of questions:

| Layer | Question | Example |
| --- | --- | --- |
| **Classification** | If disclosed, altered, or misused, what is the impact? | Delivery record: CONFIDENTIAL |
| **Processing permission** | Does the sharing activity serve a necessary purpose and meet applicable conditions? | Sharing with an assessed order-fulfillment partner |
| **Authorization** | Which fields and records may this identity access, via which channel, right now? | Partner queries only assigned active orders |

**A CONFIDENTIAL label does not grant permissions by itself**, nor does it create a legal basis for processing. Conversely, a permitted purpose does not allow bypassing the data's protection level. A data owner's approval represents internal accountability within **delegated authority**, not a substitute for statutory, contractual, or data-subject rights obligations where applicable.

Specifically, keep these separate:

- **Classification label:** PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED per an organization-approved taxonomy.
- **Category tags:** `personal_contact`, `payment_data`, `health_context`, `authentication_secret`, or regulated categories needing review.
- **Purpose ID:** `fulfill_shipment`, `resolve_customer_case`, `monthly_operations_reporting`.
- **Recipient trust/domain:** same tenant, same organization, assessed partner, unidentified recipient, general public.
- **Requested action:** view, query, copy, download, export, forward, publish, `share_link`, `train_model`, or `create_derivative`.
- **Conditions/obligations:** masking, encryption, approval, watermark, TTL, quotas, audit, prohibition on onward sharing, deletion requirements.

A message may carry an INTERNAL label while containing a `secret` category tag because a user accidentally pasted a token inside. Secret protection policies **must still apply**; never open sharing based solely on the overall label.

## 3. Label Scale and Reference Sharing Matrix

The label names and rules below are an **illustrative internal model**, not universal rules or mandatory legal standards. Each organization must define impacts, baselines, approvers, and specific obligations.

| Label | Illustrative Meaning | Default Sharing |
| --- | --- | --- |
| **PUBLIC** | Content approved for publication within corresponding scope | Exact approved **version** may be published; protect publishing rights and integrity |
| **INTERNAL** | Content not meant for public release; relatively limited disclosure impact | Internal recipients with job need and appropriate permissions only |
| **CONFIDENTIAL** | Personal/business info where disclosure could cause significant harm | Named recipients, valid purpose, and required fields/records only; restrict exports |
| **RESTRICTED** | Compromise could cause very severe harm | Minimal sharing, authorized approvals, protected channels, and tight monitoring |
| **UNKNOWN/REVIEW_REQUIRED** | Lacks trusted label or awaiting classification | Never treat as PUBLIC; restrict sharing safely by default, route to review |

**PUBLIC does not mean anyone can edit** or publish a new version. Public files still need integrity protection and release history. **INTERNAL does not mean every employee may read**: many internal workflows still require restrictions by department, task, and tenant.

### 3.1. Action Matrix by Label

| Action | Approved PUBLIC | INTERNAL | CONFIDENTIAL | RESTRICTED |
| --- | --- | --- | --- | --- |
| **In-app view** | Per publication policy | Check login/group | Check purpose, role, record | Special permissions and narrow scope |
| **Search/snippet** | Public content of exact version only | Respect ACLs | Results scoped by record/field; do not leak snippets | Index/preview protected accordingly or excluded from indexing |
| **Download/copy** | Per release rights | Authorized users only | Limit by role, purpose, and download capability | May require separate approval, audit, and mandatory controls |
| **Internal email/forward** | Exact published content | Recipients with need | Verify recipient list, minimize data | Approved channels/workflows only |
| **External sharing** | Exact release version | Not permitted by default | Must assess recipient, purpose, conditions, and safeguards | Escalation/strict approval per policy; may be disallowed |
| **Public link / Internet post** | Exact approved version | Not by default | Not by default | Not by default |
| **Bulk export** | Consider release conditions | Quotas and permissions | Dedicated export permission, row/field reduction, audit | Strongly restricted or unsupported per policy |
| **Send to AI/BI/SaaS** | Still check terms of use | Evaluate recipient/purpose | Necessary and permitted data subset only | Special vetting; do not transfer if conditions unmet |

These cells are **decision guidance**, not unconditional ALLOW directives. For instance, viewing a PUBLIC document on a website differs from publishing an unapproved draft of that same document. Data requiring special conditions may be restricted even if provisionally labeled INTERNAL due to incomplete classification.

## 4. Sharing Decision Model: Who, Which Data, Why, and Where?

A sufficiently concrete policy should specify the following dimensions:

| Dimension | Attributes to Define | Example |
| --- | --- | --- |
| **Subject/principal** | User/service identity, role, tenant, unit, authentication state | `support-agent` in tenant A |
| **Resource** | Asset ID, version, classification, category, field/record tags | `customer_case.attachment`, CONFIDENTIAL |
| **Purpose** | Approved purpose, necessity, and permissions granted for that purpose | `resolve_assigned_case` |
| **Action** | View, download, export, share, publish, copy, transform | Download a single attachment |
| **Recipient** | Specific person, partner/org, service identity, onward-sharing capability | `partner-delivery-01` |
| **Destination** | Workspace, API, bucket, email domain, storage region, tenant | `approved-partner-workspace` |
| **Channel** | Protected API, expiring link, transfer job, email, broker, BI | `controlled-transfer-api` |
| **Data minimization** | Fields, row count, granularity, aggregation/redaction method | Order ID and delivery status only |
| **Time** | Permission lifetime, retention, temp-file TTL, deletion anchor | Duration of order resolution |
| **Conditions** | Approvals, verified legal conditions, encryption, audit, DLP | Owner approval and permission checks |

Policies decide **ALLOW/DENY/REVIEW** across multiple attributes; the label is one key condition. Trusted attributes must come from **IAM, data catalogs, policy registries, and verified business sources**. Never rely unverified on client-submitted `classification=PUBLIC`, `purpose=fulfillment`, or `tenant_id=A`.

### 4.1. Defining "Sharing" Broadly to Avoid Blind Spots

**Direct sharing:** users downloading files, sending emails, issuing links, or exposing partner APIs. **Indirect sharing:** ETL copying tables to BI, generating previews/search indexes, forwarding messages to subscribers, sending prompts and files to AI providers, or writing logs accessible to another team.

Allowing **UI viewing** differs from granting **download**, **forward**, **bulk export**, or **model training** rights. Sharing policies must authorize actions separately; someone able to view one assigned order cannot automatically download all orders in the tenant.

### 4.2. Internal Boundaries Still Matter

"Same company" does not mean "same purpose." Customer support may need individual complaint details, operations only needs ticket counts by category, and developers may only need event IDs and error codes. Confidential labels must combine with **need-to-know**, record-level authorization, and purpose limits even when all recipients are employees.

## 5. Foundational Rules for Building a Sharing Policy

### 5.1. Deny by Default and Fail Closed

When a verified label is missing, policy is expired, identity is unclear, or verification fails, **do not open external sharing**. Apply temporary safeguards, set `REVIEW_REQUIRED`, and process via a queue with an owner, TTL, and escalation path.

Avoid halting the entire system indefinitely over a slow catalog service. Design **time-bounded, version-pinned policy caching**, safe denial/wait states, business-approved fallbacks, and operational alerts. Never let fallback degrade into `allow_all`.

### 5.2. Need-to-Know and Purpose Limitation

Share only data needed for the specific business outcome. If a department needs order counts per province/month, do not supply individual customer names, phone numbers, and addresses. New purposes or secondary uses must be assessed independently, even when the same data was previously shared for another purpose.

### 5.3. Do Not Auto-Downgrade Labels

Moving a file from a RESTRICTED store into a workspace defaulting to INTERNAL must preserve source-level protections **until verified transformation evidence and declassification approval exist for that specific derived asset**. Hiding a name in a preview or column in a UI does not reduce source content sensitivity.

### 5.4. Attach Explicit Obligations to ALLOW

ALLOW should not be a bare boolean. A sharing decision may carry **obligations**: protected channels only, recipient caps, field reduction, link locking at expiry, no onward sharing, download auditing, retention enforcement, and revocation when projects end. If any mandatory condition is unverified, **do not activate sharing**.

### 5.5. Approved Policy Differs from Legal Compliance Assessment

Processing conditions, contracts, notices, individual rights, or statutory transfer duties must be verified by authorized teams. **Internal sharing policy does not create a legal basis**; nor does a PUBLIC label make every form of reusing personal data valid.

## 6. Decision Flow and Enforcement Points

~~~mermaid
flowchart TD
    A[User/service requests share] --> B[Authenticate subject and identify recipient]
    B --> C[Query catalog, approved label, category, and version]
    C --> D{Trusted label and active policy?}
    D -->|No| HOLD[Block or controlled REVIEW_REQUIRED]
    D -->|Yes| E[Check purpose, authority, and processing conditions]
    E --> F{Purpose, rights, and mandatory conditions met?}
    F -->|No| DENY[Deny; minimal audit]
    F -->|Yes| G[Check field/record scope and destination]
    G --> H{Valid label, recipient, action, and channel?}
    H -->|No| DENY
    H -->|Needs extra approval| REVIEW[Review and verify conditions]
    REVIEW --> G
    H -->|Yes| I[Minimize data and enforce obligations]
    I --> J[Verify payload, permissions, link, and policy]
    J --> K{Verification evidence PASS?}
    K -->|No| HOLD
    K -->|Yes| L[Share exact version, scope, and duration]
    L --> M[Audit, monitor, revoke, retain, and delete]
~~~

### Step 1 – Identify Asset and Trusted Label

Query the data catalog or inventory for **asset ID, data owner, classification, category tags, source lineage, and version**. If a new file carries an unreviewed default label, distinguish it from an approved label. An unexpected sensitive field in the payload may require raising protection or halting the flow.

### Step 2 – Authenticate Requester and Recipient

Verify user/service identity against IAM, roles, tenant, employment/task status, assigned groups, and recipient permissions. For email, check **actual addresses, distribution lists, mail groups, forwarding rules**, and forwarding potential. For partners, verify the actual receiving organization and service identity—not merely a display brand name.

### Step 3 – Verify Purpose and Processing Scope

Confirm the use case is approved, data is minimal, and conditions hold. For instance, "delivery" requires a specific field set and timeframe; it does not permit using purchase history for advertising.

### Step 4 – Evaluate Channel and Destination

Even with a valid recipient, using an **unexpiring public link**, misconfigured bucket, or unreviewed third-party app can violate policy. Verify encryption, bulk download potential, storage location, retention, and onward sharing.

### Step 5 – Enforce Before Transmission

Filter data **at the source/server prior to transmission**, rather than sending the full payload and asking the recipient to "ignore the extra parts." If using redacted or aggregated outputs, re-evaluate the output itself, including embedded metadata and inference risks.

### Step 6 – Post-Sharing Monitoring

Log **who, what action, which asset/version, which policy, which recipient, when, and what decision**; avoid writing full sensitive content into audits. Track permission/link expiries, exports, downstream copies, purpose changes, and revocation/deletion requests.

## 7. Policy-as-Code: Expressing a Concrete Policy

A policy record should link **labels, recipients, purpose, actions, scope, obligations, and evidence**. The YAML sample below uses hypothetical data; it is neither a standard tool schema nor an automated legal determination.

~~~yaml
policy_id: shipment-contact-sharing-v2
status: APPROVED_POLICY
data_asset: order.shipment_contact
owner_role: order-data-owner
classification:
  minimum_label: CONFIDENTIAL
  category_tags:
    - personal_contact
  source_classification_ref: order-data-catalog
approved_purpose: fulfill_assigned_shipment
producers:
  - trusted-order-service
recipients:
  - recipient_id: approved-delivery-partner
    trust_domain: contracted-partner
    allowed_identity_type: authenticated-service
    onward_sharing: prohibited_unless_separately_approved
allowed_actions:
  - retrieve_contact_for_assigned_shipment
allowed_fields:
  - shipment_ref
  - recipient_name
  - delivery_address
  - contact_phone
prohibited_fields:
  - payment_card
  - purchase_history
  - unrelated_customer_notes
record_scope: assigned_active_shipments_only
allowed_channels:
  - protected-partner-api
disallowed_channels:
  - public_link
  - personal_email
controls:
  - verify_service_identity
  - enforce_tenant_and_assignment
  - filter_fields_at_source
  - encrypt_approved_transport
  - limit_bulk_retrieval
  - no_sensitive_payload_in_logs
  - revoke_access_when_assignment_ends
  - record_minimal_audit_event
retention_rule_ref: approved-partner-delivery-retention
deletion_workflow_ref: partner-shipment-data-deletion
required_reviews:
  - approved-owner-sharing-record
  - verified-legal-and-privacy-conditions
review_triggers:
  - new_recipient
  - new_field
  - new_purpose
  - new_storage_region
  - changed_retention
  - bulk_export_added
~~~

In real deployments, references like `approved-owner-sharing-record`, `verified-legal-and-privacy-conditions`, and `approved-partner-delivery-retention` must link to **verified, active records**. Simply writing strings in YAML **does not prove** the recipient was approved, a contract was signed, or processing conditions were satisfied.

### 7.1. Trusted Decision Sources

- **Policy Administration Point (PAP):** where policies are governed, versioned, and approved.
- **Policy Decision Point (PDP):** component evaluating requests against trusted attributes and returning decisions.
- **Policy Enforcement Point (PEP):** execution layer such as API gateway, application service, object storage proxy, or export service.
- **Attribute source:** IAM, inventory, data catalog, approval ledger, order assignment systems, and business state stores.

These need not be four separate products; they represent **separation of responsibilities**. Every sensitive access path must have an enforcement point, including background jobs, admin tools, exports, and direct download paths.

## 8. Pseudocode for Evaluating Sharing Policy

The following code illustrates **a decision flow**. It is not production code and does not replace assessment of processing conditions by authorized personnel.

~~~python
def evaluate_share(request, asset, principal, policy, trusted_services):
    # Disallow when foundational info or identity is not yet trusted.
    if not principal.authenticated:
        return "DENY", ["unauthenticated"]
    if not asset.has_verified_classification:
        return "REVIEW_REQUIRED", ["unverified_label"]
    if not policy.active or policy.asset_id != asset.asset_id:
        return "DENY", ["no_active_policy"]
    if not trusted_services.is_approved_purpose(request.purpose_id, asset):
        return "DENY", ["purpose_not_approved"]
    if not trusted_services.conditions_valid(asset, request.purpose_id):
        return "DENY", ["processing_conditions_not_met"]
    if not trusted_services.is_approved_recipient(
        request.recipient_id, request.channel
    ):
        return "DENY", ["recipient_or_channel_denied"]

    if request.action not in policy.allowed_actions:
        return "DENY", ["action_denied"]
    if not trusted_services.principal_allowed(principal, request, asset):
        return "DENY", ["principal_denied"]
    if not trusted_services.record_scope_allowed(principal, request, asset):
        return "DENY", ["record_scope_denied"]
    if not trusted_services.fields_allowed(request.requested_fields, policy):
        return "DENY", ["field_scope_denied"]
    if not trusted_services.label_destination_allowed(
        asset.approved_label, asset.category_tags,
        request.recipient_id, request.channel, policy
    ):
        return "DENY", ["label_policy_denied"]

    # ALLOW carries obligations the PEP must enforce before/after sending.
    return "ALLOW", [
        "filter_payload_to_approved_fields",
        "verify_assignment_at_delivery_time",
        "apply_transport_and_download_controls",
        "record_metadata_only_audit",
        "enforce_retention_and_revocation",
    ]

def share_data(request, context):
    decision, obligations = evaluate_share(
        request, context.asset, context.principal,
        context.policy, context.trusted_services
    )
    if decision != "ALLOW":
        context.audit_decision(decision, request.reference_only())
        raise PermissionError("Sharing not permitted")

    payload = context.read_only_authorized_records(request)
    filtered = context.project_approved_fields(payload, request)
    context.verify_obligations_before_send(obligations, filtered, request)
    return context.send_via_approved_channel(filtered, request)
~~~

**Important:** `request.purpose_id`, `recipient_id`, or `requested_fields` are merely **proposals**. The server must validate them against real identity, authorization systems, and policies. `context.read_only_authorized_records` must constrain records at the source—never query everything and rely on the UI to filter.

The pseudocode omits full details for count/size limits, forwarded link access, freshness checks, assignment changes between check and send, partial failures, idempotency, and distributed handling. For high-risk operations, conditions **must be re-evaluated at actual usage time**, not once when a user opens a page.

### 8.1. Conditional Approval Is Not Active Permission

A request may receive **conditional approval** from a data owner: "share only after DLP and ACL checks PASS." While conditions remain pending, do not return ALLOW on the sharing path. An approval ledger may track states like `PENDING_REVIEW`, `APPROVED_CONDITIONAL`, `ACTIVE`, `REVOKED`, `EXPIRED`, yet access activates only once **all mandatory conditions are verified**.

## 9. Sharing Channels and Dedicated Controls

| Channel | Specific Risks | Required Design Controls |
| --- | --- | --- |
| **Web/mobile UI** | IDOR, wrong-tenant access, displaying excess fields | Server-side checks by user, record, and purpose |
| **API/GraphQL** | Broad client queries, nested fields, implicit exports | Field-level authorization, record filters, rate/bulk limits |
| **Object storage/presigned link** | Forwarded links, public buckets, old versions accessible | Permission check at issuance, TTL, method scope, revocation if needed |
| **Email/attachment** | Auto-forwarding, wrong recipients, mailbox copies | Domain/recipient checks, DLP, minimized files, exception workflow |
| **Messaging/queue/stream** | Fan-out to new subscribers, DLQs storing raw payloads | Topic ACLs, schema + label propagation, consumer/purpose and retention |
| **Collaboration workspace** | "Anyone with the link," inherited group permissions | Guest/group reviews, link policies, document labels and versions |
| **BI/data warehouse** | Raw copies of sensitive data and CSV download rights | Aggregate at source, per-report roles, export limits, deletion |
| **AI/RAG/search** | Prompts with raw data, index/snippet bypassing ACLs, leaky summaries | Permission-trimmed retrieval, reduced inputs, recipient/output/retention controls |
| **SaaS/partner** | Subprocessors, cross-region storage, onward sharing | Identity, contracts, processing conditions, permissions, duration, deletion confirmation |
| **Personal devices/USB** | Copies outside central control | Endpoint/device policies, download restrictions, risk-aligned monitoring |

### 9.1. An Expiring Download Link Does Not Solve Everything

A presigned URL protects only according to the properties of link issuance. If a recipient can forward the link while valid, third parties can access it without passing the original user check. For RESTRICTED data, consider **identity-verifying download proxies on every fetch**, recipient-bound token rights, or revocation capability. Never rely on hard-to-guess URLs alone to protect sensitive data.

### 9.2. Search and Preview ACLs Must Follow the Source

If a CONFIDENTIAL document is indexed, search must not return **sensitive filenames, snippets, thumbnails, or metadata** to users lacking read rights on the source document. Document permission changes must propagate to indexes and caches. Even if search omits full text while leaking a sensitive subject or case title, that can constitute a metadata sharing incident.

### 9.3. One Broker Event Can Share with Many Systems

A producer publishes an event containing a phone number to a topic subscribed to by many consumers. Even if the producer intended one purpose, other consumers receive copies. Enforce **consumer ACLs, event schemas/field scopes, category tags, retention, and DLQs**, rather than merely attaching header labels. New consumers must have purpose and permissions assessed rather than gaining default access just for sharing a cluster.

## 10. Minimization and Handling Derived Data Before Sharing

Sharing policies should prioritize **not sharing unneeded data** rather than always sending originals and relying entirely on encryption. Options include:

| Approach | When Appropriate | Residual Risk |
| --- | --- | --- |
| **Do not transmit** | Consumer does not truly need the data to achieve its outcome | Ensure business workflows still succeed |
| **Opaque reference** | Consumer can look up at an authorized source | References can still link; needs availability and TTL |
| **Field projection/DTO** | Consumer needs only specific explicit fields | Check computed fields, serialization errors, and nested objects |
| **Record filtering** | Recipient needs only assigned orders/tickets | Never trust client-declared tenant/record IDs; test IDOR |
| **Output masking** | Viewer needs only part of a value | Raw data may remain at source or downstream |
| **Release redaction** | Need to export documents stripped of sensitive content | Inspect text layers, metadata, comments, embedded files |
| **Pseudonymization** | Need record linkage without direct identifiers | Mapping keys and remaining data may still identify |
| **Aggregation/statistics** | BI needs metrics only | Small groups, repeated queries, and linkage can re-identify |
| **Assessed anonymization** | No longer any need to link to individuals | Must evaluate reasonable re-identification risk, not just strip names |

### 10.1. Reclassification of Derived Data

A RESTRICTED file does not automatically become PUBLIC after masking a few characters or converting formats. Releasing a derived version at a lower label requires:

1. Identifying **source version, content to remove, and target recipients**.
2. Performing purpose-fit transformation: redaction, aggregation, field filtering, or precision reduction.
3. Inspecting **remaining data, embedded metadata, linkability, and re-identification risk**.
4. Obtaining a downgrade/release decision from an authorized person or rule.
5. Labeling **the specific exported output**, preserving lineage without downgrading the original.
6. Applying permissions, channels, retention, and deletion to the output; re-evaluating when source or transforms change.

Notably, **pseudonymization is not inherently anonymization**, and transport encryption does not alter payload sensitivity once the recipient can decrypt it.

## 11. Partner Sharing: Policy Must Go Beyond ACLs

An external recipient may satisfy authentication yet still be unauthorized to process for another purpose. Before sending CONFIDENTIAL or RESTRICTED data to a partner, document:

| Check Item | Mandatory Question |
| --- | --- |
| **Recipient identity and role** | Which organization and system receive it? On whose behalf and in what role do they process in context? |
| **Purpose and necessity** | Why share? Can fields, individuals, or outputs be reduced to a single result? |
| **Processing conditions/basis** | Have authorized teams verified applicable obligations and conditions? |
| **Scope** | Which fields, records, users, regions, durations, and operations are permitted? |
| **Channel and storage** | Where are partner APIs, SaaS, cloud regions, and support/backups hosted? |
| **Security** | What are identity, encryption, key, permission, audit, incident, and personnel controls? |
| **Onward sharing** | Are there subprocessors or secondary recipients? Who approves changes? |
| **Duration and termination** | How long retained, return/deletion upon termination, and how is evidence received? |
| **Changes** | When the recipient alters infrastructure, region, purpose, or fields, who reviews? |

A contract does not prove the system filtered data to scope; a passing technical test does not replace contractual or legal conditions. Both **approved decisions and enforcement evidence** are required.

### 11.1. Two-Layer Design Instead of Sending Raw Data

For instance, a delivery partner only needs recipient contact details while an order is in delivery. The system can send **order ID and contact reference** via webhook/API, then resolve contact details at the source using service identity, assignment, and TTL. Once delivered, lookup rights are revoked.

This reduces personal data sitting in brokers and partner stores, though **availability, offline delivery, and retries** must be weighed; if the partner genuinely needs a minimal snapshot, tightly scoped and time-bounded sharing may fit better. The choice depends on business design—no single option is always best.

## 12. Sharing Policy and Copy Lifecycle

Sharing decisions create data at **destinations** and often at intermediate hops. Data maps must track:

~~~mermaid
flowchart LR
    SRC[(Labeled source data)] --> POLICY[PEP: check sharing policy]
    REG[Catalog, IAM, approval registry] --> POLICY
    POLICY --> TRANSFORM[Field reduction, redaction, or aggregation]
    TRANSFORM --> CHAN[Approved channel]
    CHAN --> DEST[(Recipient store)]
    POLICY --> AUDIT[(Minimal audit)]
    TRANSFORM --> TEMP[(Temp file/queue/cache with TTL)]
    DEST --> DERIVED[(BI/index/derived data)]
    SRC --> BACKUP[(Controlled source backup)]
    DEST --> END[Revoke access, retention, and deletion]
    DERIVED --> END
    TEMP --> END
    BACKUP --> END
~~~

### 12.1. Each Copy Carries Separate Obligations

| Storage Point | Risk | Required Policy |
| --- | --- | --- |
| **Primary source** | Unauthorized access or modification | ACL by label, tenant, record, field, and purpose |
| **Temp export file** | File lingers after task completes | TTL, download rights, link limits, clean up error paths too |
| **Email or downloaded file** | Hard to revoke copy after delivery | Restrict issuance, verify recipients, assess risk pre-send |
| **Queue/DLQ** | Messages hold raw payloads, linger on retry | TTL, debug access controls, redrive, and stale-message handling |
| **Search/BI/AI** | Snippets or derived results leak source info | ACLs, scope, necessity, retention, and deletion |
| **Logs/tracing** | Recording sensitive bodies or headers | Minimal audit metadata, access control, retention limits |
| **Backup/DR** | Restoring deleted data or stale permissions | Expiry schedules, restore rights, reapply deletions/revocations |
| **Staging/test** | Production copies given lower labels | Synthetic data by default, controlled exceptions |
| **External recipient** | Copies and onward sharing beyond direct control | Usage limits, safeguards, deletion evidence, incident coordination |

### 12.2. Retention Does Not Depend on Labels Alone

You cannot conclude CONFIDENTIAL stays one year and RESTRICTED stays six months from label names alone. **Retention depends on purpose, record class, applicable obligations, and approved recovery needs**, whereas labels govern protection levels during existence. Brokers may hold events briefly for retries while transaction systems keep records under a different valid schedule.

### 12.3. Revocation and Post-Sharing Deletion

When purpose ends, permissions revoke, or a valid deletion request arrives:

1. Identify assets/versions, shared items, derived outputs, and all recipients via the data map.
2. Halt new flows; revoke permissions/links/tokens wherever feasible.
3. Process source, caches, indexes, exports, queues, and derived copies via approved workflows.
4. Coordinate deletion/return or storage limits with recipients per agreements and applicable obligations.
5. For immutable backups, enforce expiry schedules, restrict restore rights, and **prevent deleted data from resurrecting out of scope**.
6. Record evidence per checkpoint, incomplete items, and valid exceptions; never claim full deletion without verification.

Revoking access rights **does not guarantee deleting previously downloaded copies**. Sharing policy must therefore weigh revocability before allowing download/export, especially for high-sensitivity categories.

## 13. End-to-End Testing and Error Handling

A polished policy on paper proves nothing about system safety. Test **valid paths, denied paths, and error paths** at every boundary.

| Scenario | Expectation |
| --- | --- |
| User authorized for assigned order | Receives only valid fields and order, no out-of-scope payload |
| User alters ID to read another tenant's order | Blocked by server-side record/tenant authorization |
| Client spoofs label header as PUBLIC | Cannot bypass trusted classification source |
| File lacks label or catalog unreachable | Does not auto-release; blocks/reviews per policy |
| Policy or owner approval expired | Does not grant access from stale decision |
| New partner added to recipient list | Requires purpose, permission, condition, and authority checks |
| Email field added to order-ID-only DTO | Contract test catches or triggers label re-evaluation |
| Bulk CSV export using single-record view rights | Blocked without dedicated export permission and quotas |
| Download link forwarded externally | Enforces recipient binding, TTL, and revocation per design |
| CONFIDENTIAL document has search snippet | Unauthorized users see no sensitive snippet, title, or thumbnail |
| Redacted copy retains text layer or EXIF | Release rejected; must fix and re-test |
| BI output contains very small statistical groups | Do not auto-downgrade; review inference risk |
| Consumer reads DLQ message after revocation | Redrive/consume checks active policy, no bypass |
| API or transfer job failure | Logs contain only required refs and statuses, no raw payload |
| Temp file persists after timeout | Cleanup/lifecycle disposes per approved TTL |
| Backup restored from before label change/deletion | Reapplies new rights, revocations, and deletions before opening |
| Staging holds real data snapshot | Detected; permitted only with valid exception and controls |

### 13.1. Checking Policy Evaluation Order

Especially critical is the **check-then-use gap**: if an order assignment ends after the API check yet before file download, the system must require re-checking at download time. For long-lived download links, revocation lag can be a meaningful flaw. For RESTRICTED data, consider checking identity **at retrieval time** rather than solely at link issuance.

### 13.2. Do Not Log Sensitive Payloads to Prove Policy

Audits should log request ID, asset/version, policy version, identity/recipient reference, purpose, action, decision, and reason codes. Never log customer names, phone numbers, documents, or tokens merely for evidence. IDs and labels themselves can link to individuals; audit read access and retention still require assessment.

## 14. Operating Sharing Policy: Owners, Reviews, and Exceptions

| Role | Responsibility |
| --- | --- |
| **Data owner** | Defines sharing boundaries for assets, approves within delegated authority |
| **Data steward** | Maintains labels, categories, inventory, lineage, flow lists, and evidence |
| **Business/Product owner** | Justifies purpose, necessity, outcomes, minimal data, and operational needs |
| **Security** | Designs controls, DLP, IAM, sharing channels, exception and incident handling per authority |
| **Privacy/Legal/Compliance** | Verifies processing conditions/basis, sharing obligations, contracts, and applicable limits |
| **Engineering/Platform** | Implements PAP/PDP/PEP, field/record scope, TTLs, audits, tests, and copy synchronization |
| **Recipient/Partner** | Uses strictly within scope, protects, avoids unauthorized onward sharing, handles retention/deletion |
| **Authorized risk acceptor** | Accepts or rejects residual risk under governance rules; never overrides mandatory obligations |

### 14.1. Triggers Requiring Re-Review

- Data label or category changes; missed secrets or sensitive data discovered.
- Moving an asset into an environment with a lower default label.
- Adding fields, records, versions, bulk export, or public link capabilities.
- Changing recipients, tenants, roles, partners, processing locations, or AI providers.
- New purpose, derived-data reuse, or changed processing conditions/basis.
- Changes to retention, deletion rights, backups, search indexes, logs, or recovery.
- Discovering sharing paths bypassing PEP, authorization flaws, or uninventoried copies.

### 14.2. Exceptions Must Be Bounded

An exception may be granted if organizational policy and applicable obligations allow, yet must specify **purpose, scope, authorized approver, compensating controls, expiration, and post-review**. Never treat "urgent" or "CEO requested" as an automatic bypass for every guardrail. When a mandatory legal condition fails, a data owner cannot use internal approval to waive it.

### 14.3. Governance Metrics

| Metric | Suggested Measurement | Limitation |
| --- | --- | --- |
| **Policy coverage** | Identified sharing flows with policies / flows discovered in scope | Shadow or manual exports may sit outside the denominator |
| **Label enforcement accuracy** | ALLOW/DENY tests matching policy / representative test suite | Must test real access and derived outputs too |
| **Out-of-scope exports blocked** | Out-of-scope attempts denied / total out-of-scope attempts | Does not prove all export paths were discovered |
| **Expired links still accessible** | Links genuinely downloadable after expiry/revocation | High priority to fix as real access diverges from policy |
| **Label-change propagation lag** | Time from label update until ACLs/search/consumers sync | Sync gap window can expose data |
| **Overdue exceptions** | Expired exceptions still enforced | Remediate and revoke access promptly |
| **Recipient deletion coverage** | Downstream points with disposal evidence / points requiring disposal | Track valid unexpired backups separately |
| **Data reduction rate** | Fields, records, recipients, or copies removed after review | Must verify business outcomes still succeed |

**Never optimize simply for raw denial counts.** A policy that denies everything drives staff to workarounds. The right goal is **enabling valid needs within minimal scope, blocking unauthorized uses, and proving controls actually operate**.

## 15. Case Study: Order and Support Data Sharing

**Context.** An e-commerce platform manages these assets:

- **A – Order records**: name, phone, address, order ID, status, order value, customer notes; labeled CONFIDENTIAL.
- **B – Support tickets**: free-text descriptions, image attachments, phone numbers, and occasional ID photos; default label INTERNAL, attachments not fully reviewed.
- **C – BI report**: order counts by province/month, some groups containing only one or two orders; team wants to label PUBLIC.
- **D – Business plan file**: internal RESTRICTED document copied into a Marketing workspace defaulting to INTERNAL.

Sharing requests:

1. Delivery Partner wants full A via webhook to deliver assigned orders.
2. Marketing team wants to export all B tickets to an AI SaaS to build customer segments.
3. A manager wants to share C with an external partner via an "Anyone with link" URL without expiration.
4. A Marketing employee wants to download D and email it to a personal address to work from home.

### 15.1. Practice Questions

1. For each request, state **label, purpose, recipient, action, necessary data, missing conditions, and initial decision**.
2. Why is the INTERNAL label of B and the Marketing workspace insufficient to permit flows 2 and 4?
3. Propose a **field reduction or reference pattern** for Delivery Partner.
4. Identify checks needed before publishing C; why might an aggregated table remain sensitive?
5. Write at least five **negative tests** proving the sharing policy works.
6. Describe which data locations must be handled when terminating the Delivery Partner contract and upon a valid user deletion request.

### 15.2. Solution Guidance

**Request 1:** Do not send full A because the partner needs only **assigned orders** and delivery fields. Send order IDs/references and allow lookup of required fields via an authorized API, or use an approved minimal operational DTO. Verify service identity, assignment, tenant, purpose, recipient, retention, and onward-sharing limits.

**Request 2:** Marketing segmentation differs from resolving support tickets. Ticket bodies may contain special data or secrets, and attachments are unreviewed; a default INTERNAL label **does not prove safety or reuse rights**. Deny transferring raw datasets without verifying processing conditions, authority, necessity, fields, and provider. If a valid analytics need exists, consider data-reduced statistics only.

**Request 3:** Even though C contains counts, check small groups, combined filters, and order/individual inference risk; decide the derived output label and publication conditions. An unexpiring link is risky; use authenticated channels, recipient limits, and appropriate expiries.

**Request 4:** File D inherits RESTRICTED from its source; a destination's INTERNAL default never weakens the label. Sending to personal email bypasses controls and spawns unmanaged copies, so deny or provide an equally protected policy-compliant work option.

**Tests:** client spoofing PUBLIC label, cross-tenant consumer, webhook sending unneeded payment/card fields, user attempting bulk ticket export via view permission, forwarded download link, search index showing snippets after label upgrade, revoked partner still querying, error logs containing phone numbers, backup restore reviving deleted data.

**End of sharing:** revoke credentials/connection rights, disable webhooks, dispose of partner and subprocessor copies per approved conditions; verify caches, queues/DLQs, exports, logs, BI/indexes, and other copies. For backups under retention obligations, document expiry schedules and post-restore measures; never claim total deletion without evidence.

## 16. Label-Based Sharing Policy Implementation Checklist

- [ ] Approved taxonomy, category tags, and impact-based protection criteria exist.
- [ ] **Sharing** explicitly covers viewing, copying, downloading, forwarding, public links, APIs, exports, AI/BI, and onward sharing.
- [ ] Trusted asset IDs, owners, approved labels, versions, purposes, and lineage exist.
- [ ] Missing labels, policies, identities, or mandatory conditions never default to ALLOW.
- [ ] Labels, processing conditions/basis, approvals, and technical permissions are kept distinct.
- [ ] Principal, recipient, tenant, purpose, action, channel, and destination are verified from authoritative sources.
- [ ] Field scope, record scope, quotas, and pre-transfer minimization are enforced.
- [ ] Special categories like secrets or sensitive personal data trigger fitting controls regardless of low overall label.
- [ ] Downgrading applies only to inspected, duly approved derived outputs.
- [ ] Policy enforcement points cover APIs, file downloads, exports, search, messaging, and admin paths.
- [ ] Shared links enforce permission/time limits, addressing forwarding and revocation risks.
- [ ] Partners/SaaS/AI providers are vetted for purpose, role, processing location, retention, and onward sharing.
- [ ] Headers/metadata, logs, and traces omit unneeded sensitive content.
- [ ] Caches, temp files, queues/DLQs, indexes, BI, tests, and backups are inventoried with owners.
- [ ] Retention follows purpose and obligations; durations are never inferred solely from labels.
- [ ] Revocation, deletion, and derived/partner-copy workflows exist, including restore scenarios.
- [ ] Negative tests cover spoofed labels, wrong tenants, excess fields, expired policies, link forwarding, indexes, and DLQ replays.
- [ ] Decisions and obligations are stored with policy version, asset version, recipient, and evidence.
- [ ] Exception workflows enforce authority, expiration, and post-review.
- [ ] Changes to labels, purposes, recipients, storage locations, or datasets trigger re-review.

**Key takeaway:** A label-based sharing policy is not a simple lookup table saying "PUBLIC can be sent, RESTRICTED is banned." It is a **contextual sharing decision and enforcement mechanism**: labels indicate protection level, while purpose, recipient, action, fields/records, channel, and applicable conditions define valid scope. A sound policy both enables necessary sharing and trims fields, curbs copies, protects logs and test environments, tracks retention/deletion, and proves real permissions always align with approved decisions.
