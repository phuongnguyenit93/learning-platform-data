# Classification-aware authorization

## 1. What is classification-aware authorization?

**Classification-aware authorization** is an approach that incorporates **data classification labels and sensitivity characteristics** into decisions about granting access, use, modification, download, or sharing of an asset. A policy does not merely ask “what role does this person have?”, but also **what kind of data it is, what protection level it requires, what action the user needs, which purpose and record are currently being processed, who the recipient is, and whether protection conditions are satisfied**.

For example, a Support agent may be assigned to resolve a delivery ticket. They need to view the **order ID, status, and relevant correspondence**; that does not grant permission to download identity document images, view payment cards, or export the customer’s entire purchase history. When an attachment containing identifying information is upgraded from INTERNAL to RESTRICTED, file viewing permissions must be **re-evaluated under the effective label**, including in APIs, previews, caches, and AI tools.

The lesson **“Classification-aware authorization”** belongs to the **Access control** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on designing data classification and minimization policies from inventory and sensitivity labeling to defining processing purposes and sharing scope; learners apply masking, collection limitation, retention, data deletion, and protection of logs, copies, and test data across the entire lifecycle. In this lesson, **classification** is a key input to **authorization**; it is not an excuse to permit every operation simply because an asset has a lower label than the requester’s clearance.

### Learning outcomes

After this lesson, learners can:

1. Distinguish **authentication, authorization, classification, purpose limitation, data minimization, consent, and retention**.
2. Design **RBAC + ABAC + person–asset relationship (ReBAC)** policies that verify labels, categories, tenants, records, fields, actions, purposes, and recipients.
3. Explain the **PEP, PDP, PIP, PAP** architecture, trusted label sources, and enforcement principles across every access path.
4. Build permission matrices for **read, list, search, preview, download, export, share, update, delete, AI retrieval, and tool calling**.
5. Handle safely when **labels are missing, upgraded, downgraded, or disputed**, when derived data appears, and when permissions are revoked.
6. Write illustrative policies and pseudocode that check permissions before retrieval/disclosure, including error cases and asynchronous processing.
7. Test **IDOR/BOLA, cross-tenant leakage, inference via metadata, cached authorization, bulk export, signed URLs, replay, and restore**.
8. Evaluate business correctness, performance, and observability without storing additional sensitive payloads.

## 2. Foundational concepts to separate

| Concept | Question addressed | What it cannot replace |
| --- | --- | --- |
| **Authentication** | Who is the principal, and by what method were they authenticated? | Does not confirm the person is authorized to view the record |
| **Authorization** | Which action is the principal allowed to perform on which asset in the current context? | Cannot rely solely on a role or asset label |
| **Classification** | What protection level does the data require based on sensitivity/impact? | Does not automatically grant access or determine retention period |
| **Data category** | Which specific group does the content belong to, e.g., personal contact, identity document, secret? | A general label does not express all category obligations |
| **Purpose limitation** | For what permitted outcome is the data being processed? | Does not automatically turn technical access into valid processing |
| **Need-to-know** | Does the recipient actually need this information to perform the task? | Must not be inferred from job title or general clearance |
| **Least privilege** | What is the smallest permission scope sufficient to do the job? | Not just reducing role counts while ignoring record/field scope |
| **Data minimization** | Can we omit sending, send only a subset, or compute the result at the source? | Encryption does not replace removing unnecessary fields |
| **Retention** | Until when is it kept and how is disposal performed per purpose/obligation? | A high label does not inherently require keeping longer or deleting sooner |
| **Audit** | What evidence exists for the access decision and outcome? | Logging the entire file is not the only way to trace activity |

**Important example:** a user who has logged in and holds the **support-agent** role only represents preliminary authentication and authorization information. To view a RESTRICTED file belonging to ticket T, the system still needs to verify **that the person is currently assigned to T, the tenant of T matches, the preview action is allowed, the purpose is valid, the file version has a verified label, and the policy is currently in effect**.

### 2.1. Clearance is not synonymous with right of use

**Clearance** may indicate the level of data a person or system is deemed eligible to handle. However, **high clearance** does not remove tenant, task, or purpose boundaries. A technical administrator may operate storage without implicitly having permission to read personal record contents; infrastructure support permissions and data viewing permissions must be separated.

### 2.2. Data processing authority is broader than a technical decision

An ALLOW policy result from a PDP only proves that the technical/organizational conditions being checked are satisfied. It **does not by itself establish a lawful basis or processing condition under applicable law**, the adequacy of a notice, cross-border data transfers, or the right to use data for a new purpose. Those assessments must be reflected in the policy registry and authorized approvals, rather than letting an API “invent a legal basis” on its own.

## 3. What role does a classification label play in authorization?

Labels allow a system to apply **graduated or differentiated protection requirements by asset type**, such as restricting recipients, channels, devices, export operations, identity verification levels, and approval requirements. However, **classification-aware** should not be reduced to comparing two integers.

An illustrative internal taxonomy:

| Label | Usage description | Example access requirements |
| --- | --- | --- |
| **PUBLIC** | Content approved for public release | May view/download the exact **published version**, not modify the source |
| **INTERNAL** | Content intended only for a defined internal scope | Valid identity, function, and job scope |
| **CONFIDENTIAL** | Sensitive business or personal information | Requires purpose, need-to-know, record/field permissions, and a protected channel |
| **RESTRICTED** | Assets with particularly high risk/impact | Narrow permissions, additional checks, limits on originals/export, and appropriate audit |
| **UNKNOWN/REVIEW_REQUIRED** | Insufficient metadata or unverified classification result | Do not allow broad default processing/sharing; route for verification |

**This is an illustrative taxonomy, not a legal standard or an automatic clearance table.** In a specific organization, the number of tiers, names, categories, and obligations may differ.

### 3.1. Labels do not form a total order for all data

In practice, two assets both labeled CONFIDENTIAL may be subject to different policies: one file containing **personal_contact** used for delivery, and another containing **financial_record** used for reconciliation. Tags such as **payment_secret, health_context, regulated_record, employee_data, third_party_confidential** can trigger specific constraints **regardless of the general label**.

A person authorized to handle CONFIDENTIAL data in Accounting does not automatically have permission to view CONFIDENTIAL data in Human Resources. Therefore, **label + compartment/category + business relationship + purpose** must be combined.

### 3.2. Do not take labels from client-asserted content

If a request contains a field `"classification: PUBLIC"`, the server must not trust it as the official label of the object. The effective label must come from an **authorized catalog/policy/owner**, or an automated classification mechanism with governed provenance and confidence levels. A label from an email, uploaded file, or model response should only be a **signal requiring evaluation**, not a license to publish.

### 3.3. Which object does the label describe?

Distinguish between **document label**, **field label**, **record label**, **dataset label**, **result label**, and **message/envelope classification**. If an API returns both order status and document numbers, the response label should not be based solely on the endpoint name “order-status”. If a table mixes multiple field types, granting table-wide permissions can be overly broad.

## 4. Context-based permission decision formula

A simple way to express it:

**ALLOW = authenticated identity ∧ permitted action ∧ asset within scope ∧ permitted label/category ∧ valid purpose ∧ recipient/channel conditions met ∧ no applicable DENY/hold/prohibitive constraint.**

Do not treat the expression above as a standard policy engine. It emphasizes that **if any mandatory condition is missing, access should not be allowed**. A complete decision must evaluate:

| Dimension | Examples of trusted attributes | Pitfalls to avoid |
| --- | --- | --- |
| **Subject** | User/service identity, account status, MFA assurance | Self-asserted role from request body |
| **Action** | read, preview, download-original, bulk-export, share, update, delete | Conflating view with export or admin |
| **Resource** | Asset ID, owner, version, label, category, tenant, deleted state | Using URL/path as proof of permission |
| **Relationship** | Assigned ticket, order ownership, active vendor assignment | Users with the same role viewing all objects |
| **Purpose** | resolve_assigned_case, deliver_shipment, reconcile_payment | Unverified client-asserted purpose string |
| **Recipient** | End user, service, partner, region, downstream scope | Allowing a new consumer to receive full payload |
| **Environment** | Managed device, network, session state, timestamp | Treating IP/device as the sole identity |
| **Policy/evidence** | Policy version, approval, exception, current label | Using an expired approval or stale label |
| **Obligation** | Mask fields, audit, time bound, watermark, redact, step-up | PDP returns ALLOW but service fails to enforce obligations |

### 4.1. Decision precedence order

A system can model **DENY**, **ALLOW with obligations**, **REVIEW_REQUIRED**, and **INDETERMINATE**. Cases where classification is missing, the PDP is unreachable, or the record relationship cannot be verified must **not automatically convert to ALLOW**. When an asset is not found, responses generally **avoid disclosing asset existence** to unauthorized callers.

**Default deny** must be deployed alongside **operational review/recovery capability**: a policy service outage must not expose data, yet there must be alerts, queues, and procedures to handle legitimate tasks so the system does not remain locked long-term without an owner.

### 4.2. No read up / no write down: a lesson, not the sole rule

Classical mandatory access control models may use the principle **no read up and no write down** to protect confidentiality. In modern enterprise applications, policies must also consider **tenant, category, purpose, action, data-minimized outputs, task relationships, and authorized publication cases**. A person with matching clearance can still receive DENY because they do not belong to the case; a process converting an original to a redacted version may be allowed if there is a **trusted declassification workflow, authority, and verification**. Do not apply an MAC slogan while ignoring other conditions.

## 5. RBAC, ABAC, ReBAC, MAC, and policy-based access

| Model | Strengths | Limitations if used alone |
| --- | --- | --- |
| **RBAC** | Role-based entitlement governance, easy to explain | A “support” role is too broad without ticket scope |
| **ABAC** | Evaluates label, category, role, purpose, device, time | Incorrect/stale attributes or hard to audit if sources are untrusted |
| **ReBAC** | Checks user–resource–order/ticket/project relationships | Does not inherently evaluate sensitivity and protection obligations |
| **MAC** | Strict constraints by classification/compartment and clearance | Insufficient to express all business tasks/relationships |
| **DAC** | Owner shares within permitted scope | Owners may overshare without overarching policy |
| **Policy-based access** | Centralizes rules, versions, obligations, and audit | Requires complete PEP coverage and non-conflicting policies |
| **Capability/delegated access** | Narrow permissions for one object/action/time | Bearer links can be forwarded if not recipient-bound |

**In practice, combine them:** roles serve as a preliminary condition; business relationships scope the object; labels/categories set protection guardrails; ABAC adds purpose, device, and session; the policy engine decides, and the application enforces field/record projection.

### 5.1. Separation of duties

The author of a document should not by default be the person who **approves label downgrades, grants bulk exports, and approves exceptions**. Exposure-increasing decisions (declassification, external sharing, break-glass) may require a different approver, time bounds, and post-review. Do not mandate two-person approval for every action without reason; the model must be proportional to risk.

### 5.2. Service-to-service access

Machines are principals too. **Service accounts** for ETL, AI tools, queue consumers, and backups need clear identity, action, tenant/record scope, and purpose. A token with `"read all customer data"` permission should not be handed to every microservice “for integration convenience.” For asynchronous communication, verify **producer identity and consumer authorization** independently of a `"producer"` field written in the payload.

## 6. Classification-aware authorization architecture

~~~mermaid
flowchart TD
    REQUEST[User or service request] --> AUTHN[Identity/authentication and session]
    AUTHN --> PEP[API/Service: Policy Enforcement Point]
    PEP --> PDP[Policy Decision Point]
    IAM[IAM role assignment and service identity] --> PIP[Policy Information Point]
    REL[Ticket/order tenant assignment] --> PIP
    CAT[Data catalog: label category owner version] --> PIP
    PURPOSE[Purpose approvals and recipient rules] --> PIP
    PIP --> PDP
    PAP[Policy Administration Point: review/version] --> PDP
    PDP -->|DENY or REVIEW| STOP[Safe response without data disclosure]
    PDP -->|ALLOW + obligations| FILTER[Field record projection and conditions]
    FILTER --> SOURCE[(Authorized data store)]
    SOURCE --> SANITIZE[Data minimization, redaction if approved]
    SANITIZE --> DELIVERY[API download tool result or event]
    DELIVERY --> CONSUMER[Recipient within scope]
    PEP --> AUDIT[Minimal audit metadata]
    DELIVERY --> AUDIT
    CAT --> CHANGE[Label/ACL change notification]
    CHANGE --> CACHE[Invalidate auth cache, search, preview]
    CACHE --> PDP
~~~

The **PEP** intercepts and enforces; the **PDP** renders decisions; the **PIP** supplies sourced attributes; the **PAP** governs policies. Component names only describe functions: a small application may combine them in one service, but must not omit **complete mediation**: every read/write/export path must undergo actual enforcement.

### 6.1. Trusted sources and provenance

Every decision attribute must have an **owner, source, verification method, version, or freshness**. For example, roles come from IAM; ticket assignments from the workflow service; labels from an authoritative catalog; tenant from identity and resource relationships; and policies from a registry. **Do not use data from a document body, AI prompt, query parameter, or arbitrary header to grant permissions**.

### 6.2. The data catalog is not outside authorization

A catalog can disclose asset names, labels, owners, categories, and storage locations. A user not allowed to view a RESTRICTED document may also be disallowed from seeing **its existence, title, and metadata fields**. List/search/catalog endpoints must enforce their own authorization, not just protect the body-returning endpoint.

### 6.3. Permissions must not be finalized in the frontend

Hiding the **Download** button, disabling right-click, blurring fields, or blocking input boxes is a UX layer. If the API still returns raw files/JSON, permissions can still be bypassed. Critical decisions must be enforced at a trusted backend, storage layer, or gateway; information already sent to the client can be copied or screenshotted.

## 7. Inventory and scoping before setting policies

A sufficient inventory for classification-aware authorization must link **asset ↔ owner ↔ label ↔ purpose ↔ principal ↔ action ↔ downstream**.

| Attribute | Why it is needed |
| --- | --- |
| Asset ID, record class, version | Avoid confusing assets or stale data versions |
| Data owner/steward | Accountable classification and change decisions |
| Verified effective label | Avoid relying on self-asserted labels |
| Category tags | Trigger protection guardrails by data type |
| Source, lineage | Determine labels and permissions of derived copies |
| Tenant/project/case/order | Object-level authorization boundaries |
| Approved purposes | Prevent valid-role access for the wrong purpose |
| Allowed actions | Distinguish view/edit/download/share/export/tool |
| Subject/resource relationships | Assignment, ownership, contracts, and validity windows |
| Approved recipients | Control internal/partner/AI channels |
| Data field allowlist | Avoid sending full entities or unnecessary metadata |
| Policy/version/approval refs | Verify which decision is currently in effect |
| Retention/deletion refs | Do not use read permission to justify keeping data longer |
| Downstream copies | Cache, search, preview, queue, backup, logs, tests |

**Do not copy sensitive raw data into the inventory** to explain permissions. Use carefully considered references and metadata; because IDs can still be linked to individuals, the catalog still requires access control and retention.

## 8. Permission matrix: one role may have multiple distinct actions

Suppose a Support, Logistics, and Finance system has the following assets:

| Sample asset | Label/category | Primary purpose |
| --- | --- | --- |
| Published public delivery guide | PUBLIC / published_content | Answer customers by version |
| Internal support procedure template | INTERNAL / operations | Staff execute workflow |
| Delivery status of assigned order | CONFIDENTIAL / business_reference | Coordinate/support the right order |
| Recipient contact for order in delivery | CONFIDENTIAL / personal_contact | Deliver to the right person |
| Payment voucher | CONFIDENTIAL / financial_record | Reconcile and process vouchers |
| Identity document photo attached to ticket | RESTRICTED / identity_document_possible | Verify an approved request |
| Active credential or API key | RESTRICTED / authentication_secret | Manage technical secrets |

### 8.1. Illustrative matrix, not default permissions for every organization

| Principal/action | Order status | Delivery contact | Financial voucher | Identity document photo | Credential |
| --- | --- | --- | --- | --- | --- |
| Support assigned to ticket, **view** | May ALLOW per ticket | Only when task requires, conditional | Usually DENY | Approved preview if truly needed | DENY |
| Logistics assigned to shipment, **read** | May ALLOW | May ALLOW within active task | DENY | DENY | DENY |
| Finance assigned to transaction, **reconcile** | May use reference | Usually DENY | May ALLOW per transaction | DENY unless separate approved use case | DENY |
| Data steward, **classification review** | Scoped metadata | Scoped metadata/excerpts as permitted | Scoped metadata | May require separate review channel | Do not view raw secrets if unnecessary |
| Platform operator, **maintain service** | Technical metadata | Not implicitly read raw | Not implicitly read raw | Not implicitly read raw | Manage only via approved secret service |
| Marketing analyst, **export** | Approved statistics | DENY without separate purpose | DENY raw | DENY | DENY |
| AI support tool, **retrieve** | Only context matching user permissions | Usually omit raw if unnecessary | DENY | Only approved excerpts | DENY |

The table uses **“may”** because access still depends on tenant, assignment, policy version, label, and conditions. **ALLOW to view one field does not mean permission to download the entire attachment**, and per-transaction access does not imply bulk export of the same data type.

### 8.2. Permissions change with the task lifecycle

When a shipment is transferred to another carrier partner, the old vendor must **lose permission to look up active contact details** for the concluded scope. When a ticket is reassigned to another team, the previous agent may lose permission to view attachments. Policies must check **current assignment and current timestamp**; do not treat a multi-year role as proof of permanent record access.

## 9. Field-level, row-level, document-level, and result-level authorization

A table-level or file-level label may not describe all the data inside. Granting permissions at finer granularity often combines **authorization and minimization**.

| Level | Control | Example |
| --- | --- | --- |
| **Row/record** | Only assets belonging to tenant and task | Support agent can only read assigned tickets |
| **Field/column** | Only fields needed for action/purpose | Return order status, omit phone number |
| **Document** | Only permitted file/version/variant | Approved preview differs from downloading original |
| **Section/chunk** | Only document segments serving the purpose | RAG receives only authorized FAQ chunks |
| **Aggregation** | Check inference and small groups | Aggregated BI does not automatically become PUBLIC |
| **Derived output** | Label and scope recipients by new content | AI summary may still contain PII |
| **Metadata** | Protect name/title/tags/URL even when body is blocked | Search does not reveal file existence |
| **Bulk action** | Check cumulative scope and quota | 100 individual requests must not bypass export rights |

### 9.1. Source-side projection is better than UI hiding

For example, if a user only needs `order_ref` and `shipment_status`, the API should **query/serialize exactly those two fields** rather than returning the full `CustomerEntity` and letting the frontend hide the phone number. In systems with SQL row-level security or column privileges, those can be used as an additional layer, but query paths, ORMs, stored procedures, search/indexes, and service credentials must be verified; do not assume RLS protects every cache and data export.

### 9.2. Metadata can disclose sensitive facts

If a document GET endpoint returns DENY while LIST still returns the title **“Medical record of customer X”**, leakage still occurs. Record counts, project names, existence status, error codes, response timing, or file sizes can all act as side channels. Not all metadata needs the same protection level, but **contextual inference risk** must be evaluated.

### 9.3. Do not automatically downgrade a label because data is masked

A CSV with phone numbers removed but still containing street addresses, customer IDs, and order history may still be linkable to individuals. Downgrading requires **reviewing the actual release content, provenance, linkage risk, and recipient scope**; masking in the UI does not produce a true redacted version.

## 10. Workflow for determining permissions before delivering data

A policy evaluation may proceed in this order:

1. **Authenticate** the principal and session/token, verifying expiration and account status.
2. **Resolve asset** from the requested ID, retrieving tenant, owner, version, label, category, and state from trusted sources.
3. **Determine the specific action** and purpose according to an authorized business workflow, without trusting client-supplied purpose strings.
4. **Check relationships**: assignment, owner, project, case, tenant, and validity window.
5. **Evaluate classification/category**: are handling conditions for the label level and category satisfied?
6. **Check recipient, device, and channel conditions**, including MFA/step-up or approval when required.
7. **Check explicit denies and states** such as deleted, quarantined, unverified, suspended, revoked, or policy unavailable.
8. **Select the minimal response variant and fields**; deny if no suitable variant exists.
9. **Enforce at source and delivery point**: query projection, access to file version, tool result, export, object storage.
10. **Audit metadata**, emit the actual outcome, and handle caching, revocation, and permission changes.

### 10.1. ALLOW may carry specific obligations

A PDP may permit **preview-redacted** rather than download-original, requiring **MFA, purpose-bound watermarks, audit logging, time bounds, field projection, and no cross-tenant caching**. If the PEP cannot enforce mandatory obligations, **a raw ALLOW decision must not be treated as sufficient**.

### 10.2. Block before reading and before sending

For sensitive content, queries should be filtered by user/scope at the **data access layer** when feasible, avoiding reading an entire tenant dataset and filtering in the browser. For RAG/AI, an unauthorized chunk **must not be placed into context and filtered only in the final answer** — by the time the model receives it, disclosure to the processing environment has already occurred.

## 11. Policy-as-code: YAML example

The following configuration is **illustrative for a policy registry**, not the schema of a specific product. Names such as approved/reviewed are hypothetical references and **do not by themselves prove approval**.

~~~yaml
policy_id: support-classification-authz-v3
version: 3
status: APPROVED_POLICY
data_owner: support-data-owner
policy_owner: information-security-policy-team
purpose_registry_ref: trusted-processing-purpose-registry
identity_source_ref: enterprise-iam
resource_catalog_ref: trusted-data-catalog
assignment_source_ref: support-workflow-service
taxonomy:
  labels:
    - PUBLIC
    - INTERNAL
    - CONFIDENTIAL
    - RESTRICTED
  categories:
    - personal_contact
    - identity_document
    - financial_record
    - authentication_secret
defaults:
  decision: DENY
  unknown_label: REVIEW_REQUIRED
  missing_owner: REVIEW_REQUIRED
  missing_purpose: DENY
  missing_assignment: DENY
  policy_engine_unavailable: DENY_AND_ALERT
  client_claimed_classification: IGNORE
resource_scope:
  asset_class: support.ticket_attachment
  tenant: source_of_record
  require_current_asset_version: true
  states_allowed:
    - AVAILABLE
authorization_rules:
  - rule_id: assigned-agent-preview
    action: preview_redacted
    subject_roles:
      - support-agent
    purpose: resolve_assigned_support_ticket
    require:
      - authenticated_subject
      - active_tenant_membership
      - active_ticket_assignment
      - category_compatible_preview
    allowed_labels:
      - INTERNAL
      - CONFIDENTIAL
    obligations:
      - field_and_document_minimization
      - no_raw_sensitive_log
      - metadata_only_audit
      - scoped_response_cache
  - rule_id: approved-evidence-review
    action: download_original
    subject_roles:
      - authorized-evidence-reviewer
    purpose: review_specific_support_evidence
    allowed_labels:
      - CONFIDENTIAL
      - RESTRICTED
    require:
      - active_case_relationship
      - valid_case_specific_approval
      - approved_delivery_channel
      - current_asset_and_label_version
    obligations:
      - per_asset_authorization
      - scoped_download_expiry
      - metadata_only_audit
      - enforce_retention_for_export_copy
  - rule_id: prohibit-secret-export
    action: any_external_transfer
    category_tags:
      - authentication_secret
    effect: DENY
  - rule_id: deny-unapproved-bulk
    action: bulk_export_raw
    effect: DENY
    exception_policy_ref: separately_reviewed_bulk_export
obligations:
  default_field_access: explicit_allowlist
  prohibit_untrusted_storage_key: true
  restrict_noncurrent_versions: true
  no_public_cdn_for_private_assets: true
  require_fresh_subject_resource_relationship: true
  max_export_scope_rule_ref: reviewed-export-budget
  audit_rule_ref: minimal-access-evidence
lifecycle:
  on_label_change:
    - invalidate_cached_authorization
    - refresh_index_and_preview_labels
    - review_existing_shares_and_links
  on_assignment_revocation:
    - stop_new_access
    - invalidate_sessions_and_resource_links_where_supported
    - reconcile_async_jobs
  on_deletion:
    - deny_new_access
    - apply_retention_and_deletion_workflow
review_triggers:
  - added_field_or_category
  - changed_classification_or_owner
  - new_action_or_recipient
  - new_ai_tool_or_provider
  - changed_purpose_or_tenant_model
  - new_download_or_export_path
  - changed_retention_or_backup_policy
~~~

### 11.1. Why must policies be versioned?

A subject may be granted permission under policy v2, while the asset is upgraded in label and policy v3 changes the rules. If an access cache continues using the old decision until the end of the session, data could be released without authorization. Attach **policy version, asset label version, assignment version, or invalidation signals** to permission evaluations as required; set appropriate cache TTLs and re-check for high-consequence actions.

### 11.2. Note on deny rules before exceptions

Tabular policies must have an **explicit conflict-resolution algorithm**. An exception approved for a specific purpose should not automatically override a **category prohibition** or mandatory legal requirement. Deny-overrides can be used, but **explicit deny**, authorized exceptions, review-required, and missing data must be distinguished. Do not implement an arbitrary rule order based on position in YAML and rely on that to protect data.

## 12. Pseudocode for evaluating permissions and returning minimal data

The following Python-like pseudocode illustrates **subject/resource/action/purpose checks**, trusted label sources, field allowlists, and re-verification at the point of release. This is educational code, **not a complete production security library**.

~~~python
def evaluate_access(actor, resource_ref, action, task_ref, services):
    identity = services.identity.authenticate(actor)
    if not identity.active:
        return {"decision": "DENY", "reason": "inactive_identity"}

    resource = services.catalog.load_current(resource_ref)
    if resource is None or resource.deleted or resource.quarantined:
        return {"decision": "DENY", "reason": "resource_unavailable"}

    label = services.classification.effective_verified_label(resource)
    if label is None or label.state != "VERIFIED":
        return {"decision": "REVIEW_REQUIRED", "reason": "label_unverified"}

    policy = services.policy.resolve_active(
        resource.asset_class, action, label, resource.category_tags
    )
    if policy is None or not services.policy.is_trusted(policy):
        return {"decision": "DENY", "reason": "policy_unavailable"}

    purpose = services.workflow.resolve_authorized_purpose(
        identity, task_ref, action
    )
    if purpose is None or not policy.allows_purpose(purpose):
        return {"decision": "DENY", "reason": "purpose_denied"}

    if not services.relationship.can_act_on_resource(
        identity, resource, action, purpose
    ):
        return {"decision": "DENY", "reason": "record_scope_denied"}

    if not services.tenant.subject_resource_scope_matches(
        identity, resource
    ):
        return {"decision": "DENY", "reason": "tenant_scope_denied"}

    if not services.policy.category_and_clearance_allowed(
        identity, resource, label, action, purpose
    ):
        return {"decision": "DENY", "reason": "label_or_category_denied"}

    if not services.policy.context_and_recipient_allowed(
        identity, resource, action, purpose
    ):
        return {"decision": "DENY", "reason": "context_denied"}

    allowed_fields = services.policy.fields_for(
        identity, resource, action, purpose
    )
    if not allowed_fields:
        return {"decision": "DENY", "reason": "no_allowed_fields"}

    return {
        "decision": "ALLOW",
        "reason": "approved",
        "asset_version": resource.version,
        "label_version": label.version,
        "policy_version": policy.version,
        "purpose_ref": purpose.safe_reference,
        "allowed_fields": allowed_fields,
        "obligations": policy.required_obligations,
    }


def read_authorized_resource(actor, ref, task_ref, services):
    grant = evaluate_access(
        actor, ref, action="view_ticket_summary",
        task_ref=task_ref, services=services
    )
    services.audit.record_minimal_decision(
        actor_ref=services.identity.safe_ref(actor),
        asset_ref=services.catalog.safe_ref(ref),
        action="view_ticket_summary",
        decision=grant["decision"],
        reason=grant["reason"],
    )
    if grant["decision"] != "ALLOW":
        raise PermissionError("Resource not available")

    # Fetch via server-side projection; do not serialize the full entity.
    data = services.data_access.project_authorized_record(
        asset_ref=ref,
        fields=grant["allowed_fields"],
        tenant_from_identity=True,
    )
    if not services.delivery.revalidate_versions_and_obligations(
        actor, ref, task_ref, grant
    ):
        raise PermissionError("Authorization changed")
    return services.delivery.apply_approved_output_policy(data, grant)
~~~

### 12.1. Limitations of the pseudocode

- Information in the decision object must be protected; do not expose the full allowlist and internal reasons in client-facing errors.
- Race conditions (**time-of-check/time-of-use**), multi-request streams, Range requests, caches, deletion, and new policies require concrete design.
- Dedicated idempotency policies and semantics are needed for **update/delete**; do not use the read path to grant write access.
- A service that checks labels via a catalog and then reads directly from object storage must still ensure the **same resource/version** and enforce storage permissions.
- Sensitive content filters or output checkers have false negatives; they do not replace pre-retrieval authorization.
- A subject with a valid purpose but **without an authorized processing basis or approved recipient** under applicable obligations must still be blocked by real governance policies.

## 13. APIs, GraphQL, SQL, and storage: enforce where data actually leaves the source

### 13.1. Read/list/search APIs

A GET endpoint for a single ticket may be properly protected while a LIST endpoint returns titles and labels for all tickets, causing leakage via metadata. Search may return snippets from other records, and GraphQL queries may select nested fields or have unprotected field resolvers. **Object-level and field-level authorization is needed in every resolver/handler**, verifying the asset from the source; do not rely on endpoint names or the user knowing an asset ID.

### 13.2. Write/update APIs

Just because a user can view a contact field does not mean they can modify it. **Action-level and field-level write scope** is needed, verifying editor, reason, and version. A client sending JSON with fields they are not allowed to edit can cause **mass assignment** if the backend deserializes directly into an entity. Use an update field allowlist and optimistic concurrency where appropriate.

### 13.3. SQL and data warehouses

**Row-level security, column-level privileges, views, and stored procedures** can be applied as defense-in-depth. However:
- Verify that service accounts do not accidentally hold privileges that bypass row policies.
- Queries creating temporary tables/materialized views still require labels and lifecycle controls.
- BI queries, CSV exports, report templates, notebooks, and stored results still need their own ACLs.
- Do not assume dashboard masking removes raw data from the warehouse.
- Aggregated results over small groups can still reveal sensitive facts even without returning rows directly.

### 13.4. Object storage and signed URLs

A RESTRICTED file may be permitted for in-app preview while **public links or original downloads** are prohibited. When using signed URLs, the backend must verify permissions against **asset/version/action/purpose/recipient** before signing, restricting the method, object, and TTL. A bearer signed URL can be forwarded while still valid; revoking a role in the application **does not necessarily invalidate the link immediately**. Where per-download permission checks are required, consider a proxy or identity binding actually supported by the infrastructure. CDN caching, Range requests, redirects, and query string logging must be tested.

### 13.5. Metadata and error responses

When unauthorized, do not return storage paths, document titles, owner names, detailed categories, or messages such as “this customer has a medical record.” Some endpoints should return neutral responses to reduce **resource enumeration**. Nevertheless, record appropriate internal audits and do not obscure operational errors to the point where investigation is impossible.

## 14. Download and bulk export are separate permissions

A user legitimately allowed to view 100 records may still not be allowed to **download all records as a file**, nor send the results to an AI provider or another partner. Classification-aware authorization must distinguish:

| Action | Decision factors to evaluate | Conditions to watch |
| --- | --- | --- |
| **Preview** | Viewing a derived variant in the right session | Previews can still be captured/cached |
| **Download original** | Releasing the raw file outside the source system | Channel, device, purpose, expiration, and audit |
| **Download redacted** | Variant with sensitive data removed per purpose | Verify actual content, metadata, and linkability |
| **Share link** | Granting access capability to another recipient | Identity binding/TTL; do not treat links like roles |
| **Bulk export** | Extracting multiple records/fields | Separate entitlement, row/field allowlist, velocity budget |
| **Print/copy/offline sync** | Creating physical or local copies | Limited control once bytes reach the recipient |
| **Service API pull** | Consumer pulling data automatically | Purpose, delegation, contract, scope, and retention |

### 14.1. Preventing splitting to bypass quotas

Do not check only “maximum 100 rows/request.” An actor can call repeatedly or vary filters. Evaluate **total distinct records, rate, period, data type, recipient, and anomalous behavior** within legitimate control boundaries. Quotas do not replace authorization: an out-of-scope record must be denied even if the request asks for only one row.

### 14.2. When raw data must be delivered

A legitimate evidence, reconciliation, or data rights workflow may require the original. The solution is a **conditional workflow with clear authority**: reason, case scope, approved recipient, time limit, delivery via a protected channel, export copy management, and retention. Do not use RESTRICTED as an excuse to block all legitimate fulfillment obligations, nor grant unlimited broad roles to avoid approvals.

## 15. Events, message brokers, and service authorization

Asynchronous messages can carry sensitive data in **bodies, headers, partition keys, trace baggage, and error details**. A broker ACL allowing subscription to a topic **does not prove the consumer is authorized for every record or field** in that topic.

### 15.1. Purpose-based message contracts

Instead of publishing a full `CustomerEntity` to every consumer, producers create minimal DTOs:
- **ShipmentStatusChanged:** `shipment_ref`, `status`, event time, `source_version`; omit purchase history.
- **DeliveryContactRequired:** may send only `contact_ref` so the assigned consumer looks it up per permissions.
- **PaymentSettled:** `amount`, `currency`, transaction reference, and timestamp needed for reconciliation; omit customer identity documents.
- **SensitiveDocumentReclassified:** `asset_ref`, label version, and required invalidation action; omit document contents.

**Headers and keys must also be checked**: emails, phone numbers, credentials, and sensitive document names should not appear for routing/debugging convenience.

### 15.2. Consumer authorization

When a consumer receives an event, verify the **authenticated producer identity**, schema/version, topic, purpose, tenant, record scope, and label/category. A message attribute `"producer=trusted-service"` does not authenticate the source. Consumers must not forward events to other queues or BI when the new purpose lacks a policy.

### 15.3. DLQ, retry, and replay

DLQs and outboxes are **real data stores** requiring labels, ACLs, retention, and redrive permissions. An old event replayed after a ticket changes owner or an asset’s label increases may **no longer be permitted to execute as before**. Design retry/idempotency and revalidation under current policy; distinguish legitimate recovery replay from reusing old data outside its purpose. Do not assume tombstones/compaction delete all physical copies immediately.

## 16. Search, RAG, embeddings, and AI tools require classification-aware authorization

An AI model can access extensive data through **retrievers, vector indexes, tools, file contexts, conversation memory, caches, or external connectors**. A large context window does not grant permission to read all documents.

### 16.1. Filter results **before** passing to the model

If RAG retrieves top-k chunks across multiple tenants and sends them all to the model, filtering the final answer **is too late**. Out-of-scope segments have already entered the inference environment. The retriever must:
1. Authenticate the actor, tenant, purpose, and action.
2. Select only indexes/collections/documents within approved scope.
3. Verify authorization of each document/chunk, including effective labels and categories.
4. Strip unnecessary content, secrets, and metadata before the model when possible.
5. Send only the necessary number of segments; do not use top-k as a security boundary.
6. Check outputs and citations so unauthorized sources are not returned.
7. Invalidate indexes/chunks/caches when labels, permissions, content, or retention change.

### 16.2. Embeddings are not PUBLIC by default

Vectors, chunk text, filename/owner/timestamp metadata, and search results can disclose or allow linkage of data. **Embeddings are derived data** and require classification/retention appropriate to their content, inference risk, and deployment. An index containing CONFIDENTIAL and RESTRICTED content must not be opened for unrestricted querying simply because vectors are not human-readable.

### 16.3. Tool calling must not escalate privileges at the model’s request

An agent assisting with an assigned ticket should only call **getAssignedTicketExcerpt** or **getAuthorizedShipmentStatus**, not **readAllCustomers**. The tool gateway must verify user delegation, service identity, purpose, action, record/field scope, and rate limits **on every call**. Prompt injection in RAG documents has no authority to alter policies, request credentials, downgrade labels, or trigger exports.

### 16.4. AI outputs must have their own labels and permissions

A ticket summary may still contain personal data or sensitive inferences even though the input was shortened. Outputs need **output contracts, recipients, provenance, retention, and derived labels**. Do not automatically downgrade a label because “the model paraphrased it.” For high-impact decisions, verify accuracy at the source and apply human review proportional to risk.

## 17. Unstructured documents, metadata, and versions

Classification-aware authorization must protect both the **original file and previews, OCR, transcripts, text layers, hidden sheets, revisions, comments, and embedded attachments**. A policy allowing image viewing while blocking originals can fail if the preview retains EXIF/GPS or if text covered in the UI remains in the PDF text layer.

| Asset type | Controls to evaluate |
| --- | --- |
| **PDF** | Text layer, XMP metadata, annotations, embedded files, true redaction |
| **DOCX/PPTX** | Comments, authors, tracked changes, hidden slides/content |
| **XLSX** | Hidden worksheets, formulas, external links, named ranges |
| **Images** | EXIF/GPS, thumbnails, faces, backgrounds |
| **Audio/video** | Subtitles, transcripts, secondary tracks, other people appearing |
| **Archives** | Nested files, paths, secrets, and per-item permissions if extracted |
| **OCR/summary** | Derived assets with their own labels, owners, permissions, and retention |

When a document is not yet scanned, its label is unverified, or parsing fails, do not treat “no PII detected” as proof the document is safe. Apply **quarantine or REVIEW_REQUIRED** with an authorized handling path. Editing/removing content before sharing must preserve the original evidence if obligations require it; never silently overwrite an original with a redacted copy.

## 18. Classification changes: upgrades, downgrades, and declassification

**Labels are time-bound, versioned operational metadata**, not immutable strings forever. When content, categories, or purposes change, permissions must be re-evaluated.

### 18.1. Label upgrades

For example, a ticket file labeled INTERNAL is found to contain identity document photos and is upgraded to RESTRICTED. Steps to consider:

1. Re-evaluate **effective protection** immediately upon receiving a trusted signal; avoid continuing public shares while awaiting review.
2. Record **owner, reason, evidence source, decision maker, and label version**.
3. Invalidate cached ALLOW decisions, preview/download permissions, and search snippets.
4. Review signed URLs, CDNs, offline clients, temporary exports, and API service tokens; determine actual revocation limits.
5. Re-evaluate subscriptions, RAG chunks, embeddings, model context caches, and tool results.
6. Review previous recipients/copies to see if out-of-policy access or an incident needs handling.
7. Retain verifiable audit metadata and update status.

### 18.2. Downgrades and declassification

Downgrading or external release should not happen merely because a scanner returned “clean” or an AI called the document PUBLIC. An **authorized decision** is required, checking actual content, metadata, hidden layers, linkability from other sources, processing needs/conditions, and the exact **releasable variant**. The original may remain RESTRICTED while a **verified redacted derived copy** receives a lower label.

### 18.3. Label disputes and label drift

If two systems assign different labels, do not automatically pick the lower label or the latest one from an unclear source. Apply rules for **authority and interim effective protection**, route for review, record versions, and sync downstream. A data steward may propose metadata edits, but final authority belongs to the organizationally designated role.

## 19. Revocation, policy caches, and time-of-check/time-of-use

An ALLOW decision valid at 09:00 may no longer be valid at 09:05 when an assignment changes, an account is locked, or a document label increases. Key technical factors:

| Point | Risk | Mechanism |
| --- | --- | --- |
| **Access decision cache** | Retains ALLOW result after revocation | Appropriate TTL, cache key by subject/resource/action/policy/label version |
| **Session/token** | Long-lived token retains stale scope | Limit TTL/scope, appropriate revocation or introspection |
| **Signed URL** | Bearer link remains usable after role change | Justified short TTL, proxy/identity binding when needed |
| **Async job** | Export started validly but permission was lost before completion | Revalidate at job creation and before file delivery |
| **Long stream/Range** | Permission lost mid-download | Define semantics and check at appropriate requests/segments |
| **Offline device** | Downloaded file stays on device after revoke | Managed devices, TTL/contracts, and understanding revocation limits |
| **Search index/cache** | Snippets retain stale labels/permissions | Invalidation, refresh, and cross-system testing |
| **Restore/replay** | Old ACLs and labels resurrected | Apply current labels/ACLs/deletion ledger before granting access |

### 19.1. Cache keys must carry sufficient context

A response cache keyed only by **asset_id** can serve CONFIDENTIAL content rendered for reviewer A to user B. Partition by all relevant attributes or **do not cache sensitive content across user/tenant/purpose boundaries**. Lifetimes must match the rate of permission change; “fast cache” is not a reason to skip checks.

### 19.2. Do not promise revocation of already-delivered bytes

Once a file is legitimately downloaded, the organization may not control copies on personal devices or partner systems. You can block **new access**, apply recipient obligations, manage devices, or request deletion through workflows, but cannot claim every received copy is invalidated instantaneously. Therefore, **minimizing data before granting access** is a critical line of defense.

## 20. Break-glass, emergency access, and bounded exceptions

Emergencies or authorized investigations may arise where normal workflows lack sufficient flexibility. A **break-glass** mechanism must be designed **before an incident** and still respect mandatory obligations, never becoming an “unchecked admin mode.”

An example flow:
1. Only authorized principals may request it.
2. Record **case/purpose/reason and asset/field/action scope**.
3. Require step-up/MFA, approval, or post-approval as risk/process permits.
4. Grant **short-lived, specific permissions without implicitly opening bulk export**.
5. Use protected channels, restricted devices, and approved recipients.
6. Separate metadata audit, alerts, and **independent post-review**.
7. Revoke when conditions end; inspect copies and retention.
8. Handle abuse/invalid exceptions under the incident workflow.

### 20.1. Technical admins differ from data reviewers

A platform admin may need to repair storage systems without viewing raw data. Separate **manage infrastructure** from **decrypt/read content**, using appropriately scoped services, audits, and two-person controls where needed. Granting “superuser” accounts must not bypass classification controls in routine operations.

## 21. Label-aware access auditing without duplicating data

An audit record should contain enough metadata to trace **who, which action, on which asset/version, under which policy, what decision, in what window, and whether it completed**.

| Information group | Minimal example |
| --- | --- |
| Request/event reference | Request identifier, request ID |
| Subject/service | Authenticated principal ID, identity type |
| Resource | Asset reference, label/category, and version when needed |
| Action/purpose | Preview, original download, field update, AI retrieve |
| Decision | ALLOW, DENY, REVIEW_REQUIRED, INDETERMINATE |
| Policy | Policy ID/version, rule/ref |
| Context | Tenant/case reference and sufficient context to investigate |
| Outcome | Issued, started, delivered, failed, revoked as measurable |
| Volume | Row/file/byte counts at the level needed for detection |
| Time | Timestamp, TTL, and effective validity window |

**Do not log raw files, prompts, phone numbers, addresses, tokens, full signed URLs, session cookies, or full lists of sensitive fields** just to explain a decision. Audit metadata itself can be linked to individuals; it requires its own **IAM, retention, purpose, and oversight permissions**.

### 21.1. ALLOW does not prove data was successfully transferred

If a system **issues a signed URL**, an issued audit event may not know whether the file was actually downloaded. An HTTP 200 from a proxy may not prove the recipient saved/read it. Distinguish **permission decision**, **transfer initiation**, and **observed delivery outcome**, avoiding reporting “provided” based solely on an ALLOW event.

### 21.2. Policy engine logs must also be restricted

Rule evaluation sometimes logs the entire attribute set including user IDs, document names, categories, and investigation reasons. Ensure logging from **PDP/PIP, gateways, IAM, APM, error tracking, and CI artifacts** does not become an out-of-purpose store of sensitive data.

## 22. Retention, deletion, and backups in the authorization lifecycle

**Classification-aware authorization does not end responsibility when an API returns ALLOW.** Data and permissions must be governed from collection through end of retention.

| Stage | Controls required |
| --- | --- |
| Collection | Reject fields unnecessary for purpose; apply trusted labels |
| Storage | Encryption, ACLs, tenant separation, and classification of originals/derived copies |
| Use | Authorization by subject/action/resource/context |
| Sharing | Recipient, channel, scope, fields, and dedicated contracts |
| Export | Temporary files with owner, label, retention, download permissions |
| Cache/index | Versions, permissions, and invalidation when policy/labels change |
| Logs/AI | Minimize raw payloads, restrict purpose/training/retrieval |
| Retention | By record class, purpose, anchor, obligations, holds |
| Deletion/revocation | Block new access and handle source + derived copies |
| Backup/restore | Retain per valid schedule; reapply ACLs/labels/deletions on restore |

### 22.1. Labels do not determine retention

A temporary RESTRICTED log and a CONFIDENTIAL transaction record may have **different retention periods** based on obligations/purposes. Do not apply “keep RESTRICTED 1 day” or “keep CONFIDENTIAL 7 years” as a global rule without evaluating record classes. Labels determine **how data is protected while retained**; retention determines **why and until when**.

### 22.2. Deletion and current permissions

When a valid deletion request occurs or purpose ends, sources, previews, searches, vectors, caches, queues, exports, partners, and test copies may require handling. Immutable backups may remain within valid schedules; **restore must reapply deletion state, revoked permissions, and current labels before opening access**. Do not claim “deleted everywhere” without verifying copies.

## 23. Threat modeling for classification-aware authorization

| Flaw/attack | Scenario | Prevention and detection |
| --- | --- | --- |
| **BOLA/IDOR** | User swaps asset ID to read another’s document | Server-side object authorization on every request |
| **Cross-tenant access** | Valid role but resource is in tenant B | Authoritative tenant/relationship verification |
| **Broken function access** | View user calls bulk export endpoint | Separate action entitlements |
| **Mass assignment** | Update request includes forbidden sensitive field | Write allowlist and field policy |
| **Classification spoofing** | Client sets label=PUBLIC | Server resolves effective verified label |
| **Stale label** | File upgraded to RESTRICTED but cache holds INTERNAL | Versioning/invalidation and fail-safe |
| **Category blindness** | Payment secret with INTERNAL label sent to BI | Category-based deny/obligations |
| **Purpose laundering** | Support data used for marketing | Purpose policy and recipient review |
| **Metadata leakage** | Search lists titles of RESTRICTED files | ACLs on list/search/metadata |
| **RAG leakage** | Top-k pulls unauthorized chunks then feeds model | Enforce ACLs before context |
| **Tool overprivilege** | Agent calls admin SQL/CRM full profile | Action/field/record checks at tool gateway |
| **Share link forwarding** | Bearer signed URL forwarded to outsider | TTL, binding/proxy, and understanding limits |
| **Cache poisoning/leakage** | Shared cache serves reviewer’s body to another user | Scope-partitioned keys, no shared sensitive cache |
| **Replay after revocation** | DLQ redrives event under stale permissions | Revalidate policy and consumer scope |
| **Unauthorized downgrade** | Downloader modifies label metadata | Authority, approval, label provenance |
| **Policy tampering** | Developer edits rules via unreviewed PR | Policy review, versions/signatures, deployment controls |
| **Audit leakage** | Logged deny reason contains full PII | Metadata-only logging and retention |
| **Backup permission rollback** | Restore brings back old PUBLIC ACLs | Reconcile current ACLs/labels on restore |
| **Bulk scraping** | Many small queries harvest records | Velocity budgets, behavior alerts, record scope |

### 23.1. Complete mediation and defense in depth

Do not test only one typical endpoint. Inspect **GraphQL resolvers, file previews, export jobs, direct object storage, search, admin consoles, batches, CDC, warehouses, model tools, message queues, caches, mobile/offline, and vendor support endpoints**. A single path bypassing the PEP can undermine the entire policy.

### 23.2. Policies do not defend only against external hackers

An authenticated employee **can still read data for the wrong purpose**, an ETL job with warehouse-wide read rights can copy data into a less protected system, and a provider may retain inputs under unreviewed settings. Label-aware authorization helps limit **misuse of valid privileges and secondary purposes**, not merely unauthenticated accounts.

## 24. End-to-end negative tests

| Test | Expected result |
| --- | --- |
| Tenant A user queries tenant B ticket | DENY; do not leak body or sensitive metadata |
| Support with same role but unassigned | Cannot view file/ticket outside assignment |
| Client sends label=PUBLIC for RESTRICTED asset | Fake label ignored; decision uses catalog |
| Client sets purpose=emergency arbitrarily | Does not become valid break-glass |
| Asset without verified label | REVIEW_REQUIRED or unsafe release path blocked |
| PDP/PIP disconnected | No automatic ALLOW; alert and safe operational flow |
| Policy approval expired | Stale approval cannot be used for download |
| `authentication_secret` category present in file | Unlawful transfer blocked despite low overall label |
| User with preview permission calls download-original | Unassigned action denied |
| User allowed one file tries to list entire directory | Metadata endpoint still enforces scope |
| User uses HTTP HEAD to probe filenames of another tenant | No out-of-scope metadata disclosed |
| User exports 10,000 rows via many small requests | Budget/monitoring detects and enforces rules |
| New field added to entity | Does not automatically appear in API, event, or AI tool results |
| JSON update contains self-asserted role, tenant, or classification | Backend blocks mass assignment |
| Search returns snippet containing RESTRICTED content | ACL checked before returning snippet |
| RAG top-k includes tenant B chunk | Chunk excluded from model context |
| Agent hit by prompt injection requests `readAllCustomers` tool | Tool gateway blocks out-of-scope call |
| File upgraded from INTERNAL to RESTRICTED | Cache/preview/index and new access enforce current label |
| Reviewer attempts unauthorized downgrade | Denied and audit metadata recorded |
| Old signed URL forwarded | Verify bearer limits; block if identity-bound is required |
| Permission revoked mid-export job | Revalidate before file delivery; no out-of-scope release |
| Range request after revocation | Checked per selected download architecture |
| User reads data via stale CDN cache | Cannot bypass current authorization policy |
| DLQ replays message whose recipient lost permission | Stale permission cannot release sensitive content |
| Snapshot restored from before label change | Does not serve data under stale labels/permissions |
| AI summary from customer data given low label | Re-evaluate content, lineage, and output recipient |
| Deny/download log contains raw PII/token | Negative test FAILS so logging is fixed |
| Partner unassigned but still holds API token | Cannot continue querying previous task’s data |
| Valid individual data access request | Handled via authorized workflow without groundless denial |
| Staging uses unapproved raw production data | Blocked/isolated; synthetic test data used by default |

### 24.1. Testing legitimate workflows alongside DENY

Include **positive tests** for valid users: Support views assigned tickets, Logistics contacts assigned shipments during delivery windows, Finance reconciles assigned vouchers, and reviewers handle a RESTRICTED case with real approval. A deny-all policy may score “zero leaks” on simple tests yet represents a **system failure** if legitimate work is blocked.

### 24.2. Testing on schema and label changes

Run contract tests when adding fields/nested objects/attachments, changing event schemas, adding RAG indexes or tools, changing recipients, or connecting providers. Use fixtures with **labeled data, cross-tenant relations, stale versions, secrets-in-headers, sensitive metadata, and multi-layer files**. Avoid production data when unauthorized.

## 25. Metrics and practical verification

| Metric | How to measure | Pitfalls |
| --- | --- | --- |
| **Authorization coverage** | Read/write/export points with PEP / total discovered data paths | Shadow endpoints may be missing from denominator |
| **Object-scope negative test pass** | Wrong-tenant/assignment cases denied / cases tested | Must test search/preview/download/tools |
| **Label consistency** | Sources, caches, indexes, derived objects holding current effective label | Label presence does not prove enforcement |
| **Policy propagation latency** | Label/role change until all new paths enforce it | Latency creates an exposure window |
| **Sensitive field exposure** | Sensitive fields actually returned/sent per use case | Small payloads can still contain secrets |
| **Bulk export scope** | Rows/fields/recipients matching approved permissions | Do not substitute quotas for permissions |
| **External recipient coverage** | Recipients with valid contracts/purposes/permissions | Provider terms may vary by product/feature |
| **Break-glass review aging** | Exceptions awaiting post-review or past expiry | Do not turn emergency access into permanent roles |
| **Stale auth decision rate** | Access using outdated policy/label/assignment beyond SLA | Must observe CDN, links, and offline too |
| **Sensitive log incidents** | Detections of raw PII/tokens in audit/errors | Non-detection does not prove absence |
| **Deletion/retention evidence** | Downstream targets verified handled / total requiring handling | Do not equate issued with completed |
| **Authorized task completion** | Legitimate workflows completed under controls | Avoid overly strict policies creating shadow workflows |
| **Policy drift** | Runtime rules differing from approved versions | Test at runtime, not just YAML inspection |

### 25.1. Example showing coverage does not equal effectiveness

Suppose **40** data access paths are inventoried, and **36** have PEPs and runtime tests; measured coverage is **36/40 = 90%**. You cannot conclude the system is “90% secure”: the **4 missing paths** could be exports containing RESTRICTED data, and the 36 paths with PEPs still need verification of **policy correctness**. Add risk weighting and a concrete blocker list rather than replacing real issues with a flattering KPI.

### 25.2. Measuring denials and user friction properly

A spike in DENY requests may mean new rules are working or that an assignment bug is blocking legitimate staff. Track **true unauthorized denials, false denials, review ticket counts, exception turnaround time, PDP latency, and task completion rates**. For sensitive actions, protection must come first, yet processes still need legitimate resolution paths.

## 26. Policy governance and lifecycle

| Role | Responsibilities |
| --- | --- |
| **Business/Product owner** | Define use cases, field needs, and impact of false denials |
| **Data owner** | Decide labels, categories, and sharing scope within authority |
| **Data steward** | Inventory, lineage, label quality, and derived-asset relationships |
| **IAM/Identity owner** | Authentication, roles, identity lifecycle, and assurance |
| **Security/Authorization architect** | PDP/PEP, rules, deny precedence, threat modeling, tests |
| **Privacy/Legal/Compliance** | Purposes, processing conditions, rights, recipient obligations by context |
| **API/Data engineering** | Record/field controls, schemas, DTOs, search, event scope |
| **AI/ML team** | Pre-model RAG ACLs, tool gateways, output/embedding labels |
| **Platform/Storage team** | Object IAM, signed URLs, CDN, caches, backup/restore controls |
| **SRE/Operations** | Availability, rollout, audit, revocation, anomaly alerts, and incidents |
| **Authorized reviewer** | Declassification, break-glass, bulk export exceptions |
| **Partner/processor owner** | Recipient scope, contracts, expiry, access reviews |

### 26.1. Mandatory policy review triggers

- Adding a **field, record class, category, data source**, or changing labels.
- Adding a **role, user segment, tenant, team, partner**, or other recipient.
- Adding an **API, GraphQL resolver, export/download, event topic, search index, or AI tool**.
- Repurposing data from order processing to **marketing, BI, fine-tuning, or model evaluation**.
- Changing the policy engine, IAM/PDP/PIP, assignment source, or cache.
- Changing retention, deletion, backup, restore, or processing region lifecycles.
- Discovering permission drift, BOLA, improper file shares, cross-tenant RAG, or log leakage.
- Changing model providers/subprocessors or how outputs are shared.

### 26.2. Policies must be versioned and tested before release

Review rules in controlled pull requests using **policy unit tests, integration tests, canary/gradual rollout where appropriate, and audits**. Do not manually alter roles in production without recording rationale and accountability. For rules that tighten restrictions, forecast impact on legitimate tasks; for rules that widen access, perform deeper review of recipients, data, and categories.

### 26.3. Incident response

When a RESTRICTED document is found shared via an improper link, immediately **close new access paths, handle still-valid links, assess copies/recipients, log minimally, fix the policy, and evaluate notification duties under proper authority**. Do not merely “re-label it” and conclude all copies have been revoked.

## 27. Case study: Support, Logistics, Finance, and AI assistant

**Context.** An e-commerce platform operates customer support, delivery, finance, and an AI assistant. All employees hold an “employee” role, and any CONFIDENTIAL document is readable over VPN. Uploaded identity voucher images are labeled INTERNAL before scanning finishes; post-scan they can be upgraded to RESTRICTED, yet the CDN cache retains the old label for a day. The support portal only hides the Download button in the UI, while the API serves files by asset ID. The broker publishes the full `OrderEntity` including phone numbers and payment methods; both the Data Warehouse and AI index consume the same event. The AI agent calls a SQL tool using a service account permitted to read all tenants. A former delivery vendor retains a contact download link after its assignment ended. Whenever the policy returns DENY, APM logs the full request, occasionally capturing tokens and customer data.

### 27.1. Boundary-by-boundary gap analysis

| Boundary | Flaw | Remediation design |
| --- | --- | --- |
| **IAM** | Employee role grants read to all CONFIDENTIAL data | Role is only one attribute; add purpose/record/tenant |
| **Data catalog** | Unscanned uploads default to INTERNAL | Conservative effective protection, REVIEW_REQUIRED |
| **UI/API** | Hidden button while API skips asset checks | Backend object/action checks |
| **CDN/download** | Cache/signed URLs persist after label upgrade | Justified TTL, invalidation, proxy when needed |
| **Broker** | Full entity sent to out-of-scope consumers | Purpose-bound DTOs, ACLs, labels, and field allowlists |
| **Warehouse** | Receives phone numbers unnecessary for reporting | Source-side aggregates/field projections |
| **AI/RAG** | Cross-tenant retrieval and overprivileged SQL tool | Pre-model ACLs and scoped tool gateway |
| **Partner** | Assignment ends while link stays valid | Revalidate and expire permissions/links as feasible |
| **Observability** | DENY logs raw tokens/payloads | Metadata-only logging and incident handling |
| **Backup/test** | Old labels/permissions and data could be copied | Restore reapplication, synthetic fixtures |

### 27.2. A target architecture

~~~mermaid
flowchart TD
    AGENT[Support agent handling ticket] --> GATE[Authenticated API gateway]
    GATE --> AUTHZ[Policy: subject, tenant, ticket, label, action, purpose]
    CAT[Trusted catalog and version] --> AUTHZ
    ASSIGN[Live ticket/shipment assignment] --> AUTHZ
    AUTHZ -->|DENY| SAFE[No content/metadata disclosure]
    AUTHZ -->|ALLOW preview| MIN[Select exact fields and preview variant]
    AUTHZ -->|ALLOW approved original download| ORIGINAL[Protected time-bound file channel]
    MIN --> UI[Support view]
    MIN --> RAG[Pre-model ACL-filtered RAG]
    RAG --> AI[Approved AI inference]
    AI --> OUTPUT[Validate output for intended recipient]
    OUTPUT --> UI
    AUTHZ --> AUDIT[Minimal audit metadata]
    CAT --> INVALIDATE[Label change: invalidate old grants/previews/indexes]
~~~

An **ALLOW preview** decision does not grant **download-original**, **bulk-export**, **AI-training**, or **share-with-vendor**. For delivery vendors, a separate policy binds **active shipment assignment, contact scope, channel, and time window**.

### 27.3. Risk-prioritized transition plan

1. **Inventory:** enumerate endpoints, storage, CDNs, brokers, indexes, tools, exports, and owners.
2. **Trusted labeling:** inspect new uploads, categories, owners, versions, and scan sources.
3. **Close obvious paths:** download endpoints lacking object authorization, shared caches, and admin SQL.
4. **Define matrix:** role + task relationship + label/category + action + purpose + recipient.
5. **Field minimization:** event DTOs and tool projections, never full entities.
6. **Deploy PDP/PEP:** fail-safe on missing policies/labels; measurable audits and latency.
7. **Propagation:** label upgrades and assignment revocations invalidate caches, AI indexes, links, and async jobs where feasible.
8. **Negative tests:** cross-tenant, role-only access, stale labels, link forwarding, bulk scraping, and error logging.
9. **Operations:** dashboards for denied/allowed, missing labels, label propagation, retries, and task completion.
10. **Governance:** review declassification, break-glass, policy exceptions, and data retention workflows.

### 27.4. What not to claim in reports

Do not claim “the RESTRICTED label prevents all copying” when screenshots are possible; do not promise “instant revocation of all signed URLs”; do not treat “the AI did not output the phone number” as proof the AI never received raw PII. Evidence must cite **enforcement points, policy versions, tests, and real observability**.

## 28. Practice exercise and guided answers

### 28.1. Prompt

An enterprise operates an HR records management system. Data includes **(A) employee contact records – CONFIDENTIAL, personal_contact; (B) payslips – CONFIDENTIAL, financial_record; (C) attached medical documents – RESTRICTED, health_context; (D) internal guides – INTERNAL**. HR can view records by department, Finance processes payslips by period, employees can view their own documents, and an AI assistant helps locate policy guides. A software support vendor needs to debug errors, but the vendor’s service account currently has read permission across all documents on object storage. HR allows exporting any data if the user holds CONFIDENTIAL clearance. The search index contains snippets of RESTRICTED documents without query-time ACL checks. When a user changes departments, the policy cache refreshes only daily. One set of documents was downgraded from RESTRICTED to INTERNAL because a scanner found no sensitive keywords.

**Requirements:**
1. Design a permission matrix by principal, label, category, record relationship, action, and purpose for A–D.
2. Explain why CONFIDENTIAL clearance does not allow Finance to read all contact records and HR must not bulk export everything.
3. Identify endpoints/data paths requiring PEPs, including search/index, preview, object store, AI tools, and exports.
4. Provide a workflow for handling when a document is upgraded or downgraded.
5. Design a vendor debugging policy that avoids granting system-wide raw file access.
6. Describe how to revoke permissions when an employee changes departments and control caching.
7. Write pseudocode or a rule matrix for two actions: **read_own_payslip** and **preview_restricted_health_document**.
8. List at least ten negative tests, metrics, and ways to evaluate performance/business functionality.

### 28.2. Guided answers

**Questions 1–2:** HR handles A only within assigned tasks/units; Finance processes B by period and record scope; employees may view their own valid records per policy; C requires a dedicated channel/actor/purpose, and permissions cannot be inferred from sharing the CONFIDENTIAL label or a general role. Clearance is only an upper bound; it **does not replace need-to-know and compartments**.

**Question 3:** All data paths include HR APIs, GraphQL resolvers, BI/exports, direct object storage links, preview/OCR, search/list/snippets, AI retrieval/tools, logging, caches, partner integrations, backup restores, and admin tools. Every path that can emit data must enforce permissions or be constrained by verifiable equivalent controls.

**Question 4:** Upgrades require immediate increase in effective protection, review, and invalidation of access caches/indexes/links; downgrades require authorized approval, inspection of actual content, hidden metadata, linkability, and recipients. A scanner finding no keywords is **insufficient** to downgrade RESTRICTED to INTERNAL.

**Question 5:** Vendor debugging should use **error codes, data-minimized trace metadata, synthetic tests, and scoped tools**; if a raw asset is needed under an approved exception, apply case scope, step-up, TTL, audit, review, and copy handling. Never grant a service account list/read-all permissions.

**Question 6:** When assignment/department changes, emit revocation signals and update IAM/relationships, invalidate caches, bound tokens, and check active sessions and running jobs. Do not promise revocation of already-downloaded bytes; use managed devices and recipient conditions when needed.

**Question 7:** `read_own_payslip` requires an authenticated actor, verified employee record relationship, document matching the period, read action (distinct from bulk export), label/category, active policy, and channel obligations. Previewing a health document requires an owner/authorized clinician or reviewer with a valid workflow purpose, record relationship, `REDACTED_PREVIEW` if approved, effective RESTRICTED label, appropriate authentication step, and DENY if anything is missing.

**Question 8:** Test cross-tenant; same role in another department; matching clearance but wrong category; self-asserted label; model/tool requesting broad SQL; RAG returning RESTRICTED snippets; unauthorized downgrade; expired vendor token; small-batch export scraping; forwarded URLs; cached access after revocation; object storage bypass; token leakage in logs; restored stale ACLs; production test data. Measure policy coverage, label freshness, unauthorized access test pass rate, sensitive field exposure, revocation latency, review time, and legitimate task completion rate.

## 29. Common mistakes

| Misconception | Why it is dangerous | How to fix |
| --- | --- | --- |
| “If user clearance is high enough, they can read anything.” | Ignores task, tenant, and purpose | Relationship, scope, and category checks |
| “INTERNAL label means any logged-in user can download.” | Labels are not permissions | Role/action/record/recipient policies |
| “Client-supplied labels can be used.” | Easy to spoof/downgrade | Trusted catalog and provenance |
| “RBAC support-agent is enough.” | Role could read all tickets | Object-level and assignment authorization |
| “Hiding the Download button protects the file.” | API/storage still serves the file | Backend/PEP, controlled signed links |
| “Masked UI means the API doesn’t return PII.” | Raw fields still reach the client | Server-side projection and redaction |
| “All CONFIDENTIAL data shares the same rules.” | Categories and purposes differ | Compartment/category and recipient rules |
| “Clean scanner output means PUBLIC.” | False negatives and hidden content | Human review/declassification |
| “One ALLOW lasts for the entire session forever.” | Roles/labels/assignments change | Version-aware checks, revocation/invalidation |
| “Caching by asset ID is enough.” | May serve reviewer data to another user | Scope-keyed caches or no-store |
| “Broker ACLs guarantee record authorization.” | Consumers still see excess records/fields | Purpose-specific events, consumer scope |
| “RAG only needs to hide final citations.” | Chunks already entered the model | Pre-context ACLs |
| “Embeddings are automatically anonymous.” | Vectors + metadata remain linkable | Labels/ACLs/retention per source and risk |
| “RESTRICTED labels must be kept for fewer days.” | Retention depends on purpose and obligations | Retention schedules by record class |
| “Deleting the source deletes exported files.” | Caches/partners/backups retain copies | Lifecycle and deletion propagation |
| “Admin debugging needs read-all.” | Creates overly broad privileges | Metadata, synthetic data, and narrow break-glass |
| “Enough DENYs means success.” | Blocks legitimate work too | Positive tests and usability monitoring |

## 30. Classification-aware authorization implementation checklist

- [ ] Complete inventory of assets, owners, labels/categories, purposes, tenants, records, and downstream paths.
- [ ] **Approved** classification taxonomy and source of record for effective labels.
- [ ] Never treat labels, clearances, or roles as standalone permissions sufficient to access data.
- [ ] Subject identities, sessions, and service accounts authenticated from trusted sources.
- [ ] Rules defined per **action**: view, search, preview, download, export, share, update, delete, AI retrieve.
- [ ] Scoping enforced by **tenant, object, field, compartment, assignment, and purpose**.
- [ ] Clients cannot self-assert labels/roles/tenants/purposes to widen permissions.
- [ ] Sensitive category tags carry dedicated denies/obligations where needed.
- [ ] PEPs enforce at backend/data access/storage; all secondary endpoints and admin paths reviewed.
- [ ] PDP has policy ID/version, deny precedence, and safe handling of UNKNOWN/INDETERMINATE.
- [ ] PIP/IAM/catalog/assignment sources have owners, provenance, freshness, and integrity checks.
- [ ] ALLOW obligations are actually enforced by PEPs: fields, channels, MFA, audit, TTL, recipients.
- [ ] Queries/serialization return only approved records and fields, never full entities.
- [ ] List/search/HEAD/metadata endpoints do not leak out-of-scope assets.
- [ ] PDF, DOCX, XLSX, images, audio, and derived previews checked for content/metadata before sharing.
- [ ] Download-original, bulk export, share links, and offline copies have separate permissions.
- [ ] Signed URLs/CDNs/caches controlled and tested for revocation limits.
- [ ] Events/messages/headers/keys/queues/DLQs have labels, purposes, field allowlists, and consumer permissions.
- [ ] RAG blocks unauthorized documents/chunks **before entering the model**.
- [ ] AI tools verify user delegation, service identity, action, and scope on every call.
- [ ] Embeddings, AI summaries, indexes, and result caches have labels, ACLs, and retention.
- [ ] Label upgrades/downgrades have authority, versions, reviews, invalidation, and downstream verification.
- [ ] Role/assignment revocation appropriately handles sessions, tokens, caches, and async jobs.
- [ ] Break-glass has narrow scope, TTL, justification, approval/post-review, and audit.
- [ ] Audits log only metadata sufficient for investigation, never raw payloads/tokens/signed URLs.
- [ ] Retention and deletion follow record class/purpose; labels do not dictate day counts.
- [ ] Backups/restores reapply ACLs, labels, and current deletion/revocation states.
- [ ] Test/staging defaults to synthetic data; exceptions copying production are approved and protected.
- [ ] Negative tests cover BOLA/IDOR, cross-tenant, field leaks, stale labels, RAG, and caching.
- [ ] Positive tests verify legitimate users complete tasks within proper scope.
- [ ] Metrics track policy coverage, propagation latency, false denials, exposure, and audit quality.
- [ ] All changes to roles, categories, providers, purposes, recipients, tools, retention, and schemas are reviewed.

**Key takeaway:** **Classification-aware authorization is not “if label is lower than clearance, allow viewing”**. It is a **conditional, verifiable decision**: which person or service, which action, on which asset version, which label and category, within which tenant/record/field scope, for which purpose, and via which channel/recipient. Labels help select **protection levels**, while authorization must enforce **need-to-know, least privilege, purpose, and business relationships** across every API, file, message, search, AI, log, and derived-copy path. Permission changes must propagate, copies must be managed through end of lifecycle, and ALLOW/DENY decisions must be backed by tests and real evidence.
