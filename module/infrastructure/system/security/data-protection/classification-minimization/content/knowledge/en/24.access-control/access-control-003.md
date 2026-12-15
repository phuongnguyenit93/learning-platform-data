# Label-based ABAC

In the **Access control** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **label-based ABAC** (*Attribute-Based Access Control driven by classification labels*) is the practice of designing **access decisions using verified attributes** of subjects, data, actions, and context, where the data’s **classification label** is an important signal **but not the entire decision**.

An orders table may contain shipping status labeled Internal, phone numbers and addresses labeled Confidential, and payment credentials under Restricted according to a hypothetical policy. Support staff need to view assigned orders and partial phone numbers; delivery operators need plaintext addresses for active assigned shipments; analysts only need order counts by region. Checking only “does the user have Confidential clearance?” and returning the whole table ignores **need-to-know, purpose limitation, tenant/record scope, field minimization, and action-specific permissions**. Conversely, using labels to categorically block every Confidential field would prevent legitimate business tasks from functioning.

Label-based ABAC turns classification metadata into **enforceable access conditions**. It links asset inventory, sensitivity labels, C/I/A, and obligation tags with RBAC/ReBAC, record ownership, processing purposes, masking, data exports, audits, retention, and copy deletion. This lesson uses illustrative labels and rules; each organization must approve taxonomies, permissions, and obligations suited to its real context.

> **Principle:** **Labels describe how data must be protected; ABAC decides who may perform which action on which data, for which purpose and in which context**. Never infer “same internal network,” “senior role,” “sufficient clearance,” or “low label” as permission to access all records or fields.

## 1. Learning objectives

After this lesson, learners can:

1. Explain ABAC, label-based authorization, and differences from RBAC, ReBAC, DAC, and MAC.
2. Build a **subject × resource × action × environment × purpose × recipient** model with label checks.
3. Distinguish **classification**, **clearance**, **need-to-know**, **compartments**, **ownership**, **tenant scope**, and **field permissions**.
4. Apply C/I/A conditions and obligation tags without equating labels to legal bases or permissions.
5. Design **PDP**, **PEP**, **PIP**, policy registries, decisions/obligations, and enforcement boundaries.
6. Define multi-policy combining, default deny, handling of **Unknown**, **NotApplicable**, **Indeterminate**, and versioning.
7. Enforce row-level and field-level access, masking, projection, and separate filter/search/export permissions.
8. Combine user attributes, business relationships, and per-field labels across REST, SQL, events, BI, and AI/RAG.
9. Design illustrative Java/Spring Boot, YAML policy-as-code, Rego-like pseudocode, and security tests.
10. Handle data label inheritance, classification drift, approved downgrades, caching, and revocation.
11. Prevent bypasses via client-controlled claims, mass assignment, logging, serialization, indexes, exports, and downstream copies.
12. Measure authorization effectiveness, handle incidents, and evaluate permissions across the data lifecycle.

## 2. What is ABAC?

**Attribute-Based Access Control** is a model in which permissions are decided by evaluating **attributes** against policies rather than only mapping role → permission.

Attribute groups:

| Group | Examples | Recommended trusted sources |
|---|---|---|
| **Subject** | user ID, role, team, assurance level, clearance | Identity provider and IAM system |
| **Resource** | asset ID, label, field tags, tenant, owner, state | Catalog, database, and policy metadata |
| **Action** | READ, UPDATE, FILTER, SEARCH, EXPORT, SHARE, UNMASK | Backend-resolved endpoint/operation |
| **Environment** | time, device, network posture, workload | Runtime, session, trusted policy signals |
| **Relationship** | assigned ticket, record owner, belongs to merchant | Business assignment/relationship store |
| **Purpose** | ticket handling, delivery, reconciliation, investigation | Approved workflow, not client self-assertion |
| **Recipient** | browser, internal, partner, provider/model, file export | Sharing context and recipient identity |
| **Obligation** | sharing limits, retention, masking, or audit | Authorized policy/contract review |

ABAC can render a decision such as:

~~~text
ALLOW READ status
IF actor.role == SUPPORT
AND actor.hasActiveTicketFor(order)
AND order.tenant == actor.verifiedTenant
AND purpose == HANDLE_ASSIGNED_TICKET
AND field.label <= actor.approvedClearance
AND channel == MANAGED_SUPPORT_PORTAL
~~~

In practice, label comparison operators are valid only when the taxonomy defines clear **ordering**, compartments, and exceptions. This is an explanatory rule, not a production-ready policy.

### 2.1. Why say “label-based ABAC”?

The resource or field label becomes a decision attribute: for example, checking Confidential before returning plaintext. However, ABAC evaluates more than labels. Someone with high clearance who is **not assigned to an order** has no right to view that order.

### 2.2. Labels do not replace asset identification

Two tables sharing the same label can still have different owners, purposes, and obligations. You cannot write a rule “CONFIDENTIAL → SUPPORT has READ everywhere” while ignoring record-level ownership or legal boundaries.

## 3. ABAC, RBAC, ReBAC, DAC, and MAC

| Model | Primary decision unit | Strengths | Limitations if used alone |
|---|---|---|---|
| **RBAC** | Roles and assigned permissions | Simple, easy to audit functional rights | Role explosion, poor expression of dynamic scope |
| **ABAC** | Attributes and policies | Flexible across labels, purposes, environments | Hard to govern if attribute sources are untrusted |
| **ReBAC** | Actor–resource relationships | Fits assignments, ownership, delegation | Requires accurate graph/relationship stores |
| **DAC** | Owner-granted permissions | Useful for file sharing and collaboration | Can overexpose without overarching policy |
| **MAC** | Mandatory label/clearance policies | Fits systems with lattices/compartments | Does not resolve all business workflows, sharing, and privacy |

Label-based ABAC can combine models: RBAC provides baseline roles, ReBAC resolves assignments, labels express sensitivity, and policies evaluate purpose and actions.

### 3.1. RBAC has a place in ABAC

There is no need to discard RBAC. A role like `DELIVERY_OPERATOR` can serve as a subject attribute in an ABAC policy. Yet a valid role **does not replace** the condition “assigned to this active shipment.”

### 3.2. Distinguishing ABAC label rules from MAC

A mandatory policy based on classification tiers can resemble MAC, especially with clearances and compartments. However, when combined with roles, purposes, tenants, contracts, and workflows in a decision, you are using a **multi-attribute ABAC policy**. Do not apply classical MAC read/write rules by default if the system was not designed for them.

## 4. Classification labels, clearances, and access permissions

Three terms must stay separate:

1. **Classification label:** the protection level required by a data asset or field.
2. **Clearance/authorization attribute:** an eligibility or condition granted to a principal.
3. **Effective permission:** the decision for the **current action + resource + context**.

Example:

~~~text
Asset: orders.recipient_phone
Label: CONFIDENTIAL

User: support-agent-42
Approved clearance: CONFIDENTIAL
Role: CUSTOMER_SUPPORT
Assigned ticket for order: No

Result for READ order 2048: DENY
Reason: missing active business relationship
~~~

Sufficient clearance is a **potentially necessary condition**, not a sufficient one. A person permitted to view asset A must not infer permission to view every other asset with the same label.

### 4.1. Do not treat titles or seniority as clearance

Titles like “Director,” “Admin,” or “Senior Engineer” do not implicitly grant clearance. Clearance is a verified and approved attribute with scope, validity, and revocation rules.

### 4.2. Do not equate a Public label with edit permissions

A Public announcement may be read broadly, but that does not let everyone UPDATE or DELETE it. **Integrity** attributes and action-specific permissions must still be controlled.

### 4.3. Senior roles do not automatically see private data

An infrastructure administrator may hold technical backup/restore privileges without any business duty to read all contacts or risk notes. High technical privileges require compensating controls, access reviews, and break-glass workflows where appropriate.

## 5. Label taxonomies and comparison

An illustrative taxonomy:

~~~text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
~~~

Use this ordering only after the organization explicitly approves its semantics. In real systems, labels may **not form a linear chain**; for example, two different compartments may both be Restricted yet remain non-interchangeable.

### 5.1. Sensitivity ordering is only one dimension

| Level | Directional meaning | Policy usage |
|---|---|---|
| Public | Information approved for publication | Check integrity and action |
| Internal | Not for public release | Requires appropriate principal and purpose |
| Confidential | Disclosure causes significant impact | Need-to-know, record/field scope, audit |
| Restricted | Particularly severe consequences per rubric | Narrow scope, additional approvals/compartments/controls |

Names and descriptions are examples and do not automatically correspond to a standard or law.

### 5.2. Compartments and need-to-know

An asset may carry:

~~~yaml
classification:
  level: RESTRICTED
  compartments:
    - PAYMENTS
    - FRAUD_INVESTIGATION
~~~

A principal with Restricted clearance in the HR compartment does not automatically gain permission to read payment fraud records. Policies must define **required label sets, containment relations, and exceptions**, not merely numeric level comparisons.

### 5.3. Label sets are not always totally ordered

For example, `data.geo_sensitive` and `data.hr_sensitive` may require different rule sets. A **lattice** or tag/compartment sets with dedicated checks can be designed. Do not force all labels into a single ordinal number if doing so lets someone cleared for domain A read domain B’s data.

### 5.4. Labels must have provenance and versions

A `"CONFIDENTIAL"` string submitted by a client is untrusted data. Labels must come from a governed catalog/record metadata/field rules with owners, versions, and review triggers.

## 6. C/I/A and obligation tags in ABAC

Classification often emphasizes Confidentiality, yet data governance requires evaluating Integrity and Availability as well.

| Component | Decision question |
|---|---|
| **C** | Who may see values or know a record exists? |
| **I** | Who may alter values, states, labels, or policies? |
| **A** | During an incident, who may operate/recover the data? |
| **Obligation** | Which processing/sharing/retention/deletion conditions apply? |

An API allowing reads of public reports does not permit everyone to edit reports when Integrity is high. A Restricted copy may require recovery for Availability without letting operators read raw contents through routine interfaces.

### 6.1. Obligation tags are inputs, not a substitute for legal advice

A field may carry tags:

~~~yaml
field: recipient_phone
classification: CONFIDENTIAL
obligation_candidates:
  - personal_contact_data
  - purpose_limited_processing
~~~

These tags signal that real-world obligations must be checked. Never automatically deduce which statutes/regulations/contracts apply from field names or labels alone.

### 6.2. Obligation conditions that may require enforcement

For example, data may be used only for delivery; ABAC can block `purpose=MARKETING` on this asset. However, **ABAC does not create a valid processing basis**, and a purpose string in a request does not prove legal/contractual conditions are met.

### 6.3. Do not fold retention into clearance

A user permitted to READ today does not mean the data may be kept indefinitely or exported to another environment. Retention and downstream sharing require separate policies.

## 7. Subject attribute model

Useful attributes:

- Immutable principal ID and principal type (human/service/workload).
- Identity assurance, account state, and approved groups/roles.
- Tenant or merchant membership.
- Clearance level and assigned compartments.
- Assignments: ticket, case, account, project, delivery.
- Employment/contract status and expiry.
- Device/session trust posture when genuinely needed for an action.
- Delegation, break-glass scope, and approval references.
- Effective permissions for EXPORT, UNMASK, SHARE, POLICY_CHANGE.

### 7.1. Attribute sources must be trusted

An identity provider can supply roles and groups, while order assignments may need lookup from a business database. Never let clients send:

~~~json
{
  "role": "ADMIN",
  "clearance": "RESTRICTED",
  "tenantId": "any",
  "purpose": "SECURITY_INVESTIGATION"
}
~~~

and treat it as truth. If such fields appear in requests, they are only client-asserted claims and **must be verified or ignored**.

### 7.2. Expired subject attributes

Delivery operators change shifts, employees switch teams, and contractors reach contract end. Clearances/roles/assignments can go stale in tokens or caches; policies need TTLs, revocation, and re-checks when handling sensitive data.

### 7.3. Workloads/service accounts

Internal services are also subjects. They need workload identities, purposes, scopes, and expiration; do not use a single service token with table-wide `SELECT` across every microservice “for integration convenience.”

## 8. Resource and field attributes

Label-based ABAC requires a sufficiently granular resource model to prevent mis-scoped access.

~~~yaml
asset_id: orders.delivery_contact
record_ref: ORD-2048
tenant_id: MERCHANT-07
source_label: CONFIDENTIAL
effective_label_version: "v5"
field_attributes:
  order_ref:
    label: INTERNAL
    categories: [business_reference]
  status:
    label: INTERNAL
    categories: [operational_status]
  recipient_phone:
    label: CONFIDENTIAL
    categories: [personal_contact]
  shipping_address:
    label: CONFIDENTIAL
    categories: [location_contact]
  payment_secret:
    label: RESTRICTED
    categories: [authentication_secret]
  customer_free_text:
    label: UNKNOWN_PENDING_REVIEW
    categories: [unstructured_text]
~~~

All values and labels in this example are hypothetical.

### 8.1. Asset-level labels may be insufficient

A single table contains fields with varying labels. Labeling the entire table Confidential and returning every field to anyone with Confidential clearance can expose Restricted fields or secrets. Policies need **field-level labels** or conservative output profiles.

### 8.2. Record-level labels can vary

One ticket may contain a legal document or highly sensitive note, whereas another contains only an error code. When classifying dynamically by record/attachment, require metadata, provenance, and pre-release label verification.

### 8.3. Free text and unstructured data

A notes field may contain phone numbers, addresses, tokens, or unexpected information. Do not default to Internal just because `field_name=note`. When a classifier is uncertain, use Unknown/Review and do not expose raw data via API based solely on the absence of pattern matches.

### 8.4. Labels of derived data

An aggregated report may carry a different label from its source after assessing re-identification risk, group sizes, linkage, and recipients. However, **never downgrade the entire source table** simply because a report is minimized.

## 9. Actions cannot be omitted from policies

Different actions carry different consequences:

| Action | Information/permissions affected |
|---|---|
| **READ/VIEW** | Discloses values in responses |
| **UNMASK/DECRYPT** | Discloses plaintext instead of a reduced form |
| **SEARCH/FILTER/SORT** | Can infer hidden fields via result sets |
| **AGGREGATE/COUNT** | Exposes small groups or via repeated queries |
| **CREATE/UPDATE/PATCH** | Corrupts Integrity or overwrites restricted fields |
| **DELETE** | Data loss, impacts obligations/holds |
| **EXPORT/DOWNLOAD** | Creates large, hard-to-revoke copies |
| **SHARE/FORWARD** | Expands recipients and scope |
| **CHANGE_LABEL** | Can weaken protection if unauthorized |
| **MANAGE_POLICY** | Opens system-wide access if abused |
| **RESTORE/REPLAY** | Resurrects deleted data or stale permissions |

READ does not imply EXPORT; UPDATE does not imply READ; high clearance does not allow changing labels or retention on one’s own.

### 9.1. Permissions that should be separated

~~~text
resource: orders.delivery_contact
action: READ_MASKED_PHONE
allowed: yes (active support ticket)

action: UNMASK_PHONE
allowed: no (separate workflow needed)

action: EXPORT_PHONE_LIST
allowed: no

action: UPDATE_PAYMENT_SECRET
allowed: no

action: CHANGE_CLASSIFICATION
allowed: no
~~~

### 9.2. Do not treat a once-applied permission as immutable

A user may be allowed READ while a ticket is open; once closed, subsequent queries must be denied. Bulk APIs and pagination must re-check scope rather than using an access token as a permanent pass.

## 10. Context (environment), purpose, and recipient

ABAC decisions may depend on:

- Purpose obtained from an approved workflow, not merely a user-supplied string.
- Access channel: managed portal, export, webhook, partner API, model adapter.
- Session assurance or device posture when policy requires it.
- Business state: active ticket, order in delivery, open case.
- Validity window of assignments/JIT permissions.
- Actual recipient: internal team, contractor, provider.
- Incident investigation conditions, break-glass rights, and post-review.
- Result count limits, rates, and output sensitivity.

### 10.1. Purpose is not a query parameter to unlock permissions

~~~text
GET /orders/ORD-2048?purpose=SECURITY_AUDIT
~~~

If the backend trusts this string verbatim, any user can assert a privileged purpose. Purpose must be bound to verified workflows/cases/roles and trusted decision sources.

### 10.2. Different recipients may need different outputs

A support portal and a partner delivery API may handle the same order yet receive different fields. Thus **recipient and channel** belong in the policy, not just label + role.

### 10.3. Obligations when processing outside the source system

A field permitted for internal viewing is not automatically permitted to send to a SaaS/AI provider. Recipient controls, contracts/purposes, and lifecycle at the destination are additional conditions.

## 11. Decision matrix: combining clearance with business need

Modeling several hypothetical profiles:

| Resource/field | Support with active ticket | Delivery operator for assigned shipment | Finance reconciliation | Analyst |
|---|---|---|---|---|
| order_ref – Internal | EMIT in scope | EMIT in scope | EMIT when needed | ID/aggregate per purpose |
| status – Internal | EMIT | EMIT | EMIT | AGGREGATE |
| recipient_name – Confidential | MASK/OMIT per task | EMIT when needed | OMIT | OMIT |
| recipient_phone – Confidential | MASK_LAST_4 | EMIT for active delivery | OMIT | OMIT |
| shipping_address – Confidential | OMIT by default | EMIT when needed | OMIT | Aggregated region |
| order_total – Confidential per rubric | Per approved task | OMIT by default | EMIT in scope | AGGREGATE |
| payment_secret – Restricted | DENY | DENY | DENY via normal API | DENY |
| internal_risk_note – Confidential/Restricted | DENY by default | DENY | Per specialized duty | DENY |
| customer_free_text – Unknown | HOLD/REVIEW | Approved excerpt only | OMIT | OMIT |

### 11.1. A matrix is not yet a complete policy

An “EMIT” cell applies only if **record authorization, tenant, purpose, time window, action, and channel** are all valid. Never use a role–field matrix as a blanket license across all records.

### 11.2. Label decisions do not mean raw values are needed

Support may hold Confidential clearance yet only need `MASK_LAST_4`. **Least information** requires returning less detail when the task does not need plaintext.

### 11.3. Wrong tenant must not return masked values

If a user is unauthorized for an order, never return an object with `recipient_phone="******4567"` assuming it is safe. That can still disclose record existence or relationships. Out-of-scope tenants require **DENY record**.

## 12. Label-based ABAC decision formula

A conceptual model:

~~~text
PERMIT(actor, action, resource, purpose, recipient, context)
  =
  authenticated(actor)
  AND permitted_role_or_capability(actor, action)
  AND approved_purpose(actor, purpose)
  AND owns_or_is_assigned(actor, resource)
  AND tenant_scope_matches(actor, resource)
  AND classification_rule_satisfied(actor, resource.labels)
  AND compartments_satisfied(actor, resource.tags)
  AND allowed_recipient_and_channel(recipient, context)
  AND obligations_satisfied(resource, purpose, action)
  AND relevant_approvals_valid(action, resource)
  AND no_explicit_deny

OUTPUT =
  authorized record scope
  + authorized field projection
  + permitted transformations
  + enforcement obligations
~~~

Conditions need not form a single AND expression in every policy: separate paths may exist for support, delivery, and investigations. However, **never use an overly broad PERMIT path to bypass explicit denies or mandatory protection conditions**.

### 12.1. Decisions and advice/obligations

A result may look like:

~~~json
{
  "decision": "PERMIT_WITH_OBLIGATIONS",
  "resource_ref": "orders.delivery_contact",
  "action": "READ",
  "approved_view_profile": "SUPPORT_MASKED_CONTACT",
  "record_scope": "ACTIVE_ASSIGNED_TICKET_ORDERS",
  "field_actions": {
    "order_ref": "EMIT",
    "status": "EMIT",
    "recipient_phone": "MASK_LAST_4",
    "shipping_address": "OMIT",
    "payment_secret": "DENY"
  },
  "obligations": [
    "ENFORCE_QUERY_SCOPE",
    "VALIDATE_OUTPUT_KEYS",
    "METADATA_ONLY_AUDIT",
    "NO_BULK_EXPORT"
  ],
  "policy_version": "order-abac-v3"
}
~~~

This is an **internal decision within the trust boundary**, not a response sent verbatim to the client. Policy details and field actions can reveal sensitive schemas.

### 12.2. Obligations must actually be enforced

If the PDP requires MASK while the PEP returns plaintext, the decision is ineffective. If the PEP does not support a mandatory obligation or cannot verify enforcement, **PERMIT must not be treated as sufficient to return data**.

## 13. PDP, PEP, PIP, and policy registry

Common components:

- **Policy Decision Point (PDP):** evaluates policies against attributes and returns decisions.
- **Policy Enforcement Point (PEP):** blocks/permits actions at execution points and applies projections/masking.
- **Policy Information Point (PIP):** supplies verified attributes, labels, assignments, and scope.
- **Policy Administration Point (PAP):** manages policy changes, approvals, and versions.
- **Audit/observability:** records decision metadata, reasons, versions, enforcement outcomes, and alerts.

~~~mermaid
flowchart TD
    A["Client / job / service"] --> B["PEP at API or data service"]
    B --> C["Verified identity + requested action"]
    C --> D["PDP: evaluate ABAC label policy"]
    E["PIP: identity, role, clearance, assignment"] --> D
    F["Catalog: labels, C/I/A, tags, lineage"] --> D
    G["PAP: approved policy/version"] --> D
    H["Business context: purpose, tenant, recipient"] --> D
    D --> I{"Permit with enforceable obligations?"}
    I -->|No / Unknown| J["Deny / Hold for review"]
    I -->|Yes| K["PEP: scoped query + field projection"]
    K --> L["Mask / omit / aggregate"]
    L --> M["Validate exact response or share"]
    M --> N["Approved recipient"]
    D --> O["Minimal decision audit"]
    M --> P["Downstream copy and retention tracking"]
~~~

### 13.1. PEPs must exist at every data release point

REST, GraphQL, direct SQL, file downloads, BI exports, search APIs, Kafka producers, AI context builders, logs/telemetry, and backup restores can all be distinct **access or transmission paths**. A controller-only policy fails if batch exports query the DB directly using a broad service account.

### 13.2. A PDP cannot fix data that has left the trust boundary

If a service returns full JSON to the frontend, a browser-side PEP merely hiding UI elements cannot retract the data. Apply scope before serialization, network transfer, or sending data to providers.

### 13.3. Verify effective access, not just role mappings

A file with inherited permissions or an anonymous link may expose data to readers outside the approved group. A PDP deciding correctly while the actual ACL stays broad is enforcement drift. Verify on the live system after granting.

## 14. Policy combining, default deny, and evaluation errors

A single request can match multiple policies: role grants, label restrictions, tenant rules, export restrictions, and break-glass exceptions.

### 14.1. Outcomes to distinguish

| Outcome | Meaning | Reference safe handling |
|---|---|---|
| **Permit** | All required conditions met | Enforce obligations before returning |
| **Deny** | Denied by a condition or explicit deny | Do not release data |
| **NotApplicable** | Policy does not match request scope | Do not automatically turn into Permit |
| **Indeterminate** | Missing attributes, timeout, evaluation error | Do not open access beyond policy |
| **PermitWithObligations** | Allowed if accompanying controls execute | PEP must enforce and verify |
| **PendingApproval** | Requires review or JIT approval | Do not release data yet |

### 14.2. Deny-overrides can fit, but must be defined explicitly

With multiple rules, an **explicit deny** regarding tenants, Restricted secrets, or obligations should not be accidentally overridden by a general permit. A combining mechanism like deny-overrides can be chosen per engine, provided exact tool semantics are understood and error/not-applicable cases are tested.

### 14.3. Unknown labels are not Public

If the catalog returns no label, never default to Public just to maintain uptime. Apply DENY or HOLD for review, or an approved conservative baseline if feasible; never emit raw data when protection requirements are unknown.

### 14.4. Policy engine errors can break the system

Design fail-safe behavior for sensitive actions, limit cached decision TTLs, monitor errors, and prepare degraded modes beforehand. Never fall back to an API that checks only `isLoggedIn()`.

## 15. Label inheritance and effective labels

Labels can be assigned at multiple levels:

~~~text
Organization policy
   |
   +-- Data domain: Payments
       |
       +-- Dataset: transactions
           |
           +-- Field: payment_reference
           +-- Field: payment_secret
               |
               +-- Event / report / export / backup
~~~

### 15.1. Be conservative on inheritance, but do not compute mechanically

A starting rule is that child assets inherit protection levels from their source until reclassified with evidence. Yet taking `max(level)` is not always accurate: a joined output can create higher risk, while a reviewed aggregate may reduce required protection.

### 15.2. Field-level effective labels

A report containing `order_ref`, `revenue`, and `region` without phone numbers must still be checked for linkage risk. Do not default to Public just because a few fields were dropped.

### 15.3. When downgrading labels

Declassification requires an authorized person, assessment of actual content and re-identification risk, version, rationale, affected recipients, and history. Holding READ/EDIT rights does not grant `CHANGE_LABEL`.

### 15.4. When upgrading labels

If an asset moves from Internal to Confidential, review cached decisions, group grants, search indexes, data marts, file exports, and old copies. A new label does not make previously sent copies vanish.

### 15.5. Unknowns and classifier confidence

An ML-predicted label with high confidence can still be wrong. When sensitive content is unverified, policies need review/abstention states and proper controls—never treat classifier scores as final authorization decisions.

## 16. Row-level, field-level, and operation-level must intersect

A data access decision must simultaneously satisfy:

~~~text
Effective access =
    authorized records (tenant, owner, assignment)
    INTERSECT
    authorized fields (labels, purpose, role)
    INTERSECT
    authorized actions (read/write/export/search)
    INTERSECT
    approved recipients and lifecycle conditions
~~~

### 16.1. Row filters alone are insufficient

Correct RLS or `WHERE tenant_id` combined with `SELECT *` returning secrets still violates field authorization.

### 16.2. Field projection alone is insufficient

A DTO containing only status and `masked_phone` while letting a user view orders from another tenant? Still IDOR/BOLA.

### 16.3. Operation filters alone are insufficient

An endpoint restricted to GET that returns a full customer profile still violates need-to-know. Conversely, an admin UI allowing only UPDATE can corrupt data Integrity without field-specific write rules.

### 16.4. Read is only one action

Someone barred from READ on `salary` who can run `FILTER salary>n` can infer values through repeated queries. SEARCH, SORT, COUNT, and AGGREGATE can all create information channels.

## 17. Filtering, searching, sorting, and inference

For example, a user cannot see `risk_score` in responses but can call:

~~~text
GET /customers?risk_score_min=70
GET /customers?risk_score_min=80
GET /customers?risk_score_min=90
~~~

Through counts and ID lists, they can infer `risk_score` ranges.

### 17.1. Policies needed for WHERE/ORDER BY

- Allow filtering/sorting only on fields approved for that action.
- Restrict query patterns, granularity, or easily inferred fields.
- Search indexes must enforce tenant/ACL/label rules on queries, snippets, and highlights.
- COUNT/aggregates must check small groups and repeated queries.
- Filters must execute **before documents enter AI context** or cross trust boundaries.

### 17.2. Omit vs. mask

OMIT removes a field from the response; MASK returns partial data or a transformed representation. A masked phone number can still reveal length, the last four digits, or record existence.

### 17.3. Do not return raw error details

When policy denies a search or filter, do not embed sensitive values in exceptions/logs/GraphQL errors. Return only safe error codes and references.

## 18. Controlled sharing under label-based ABAC

Sharing is a distinct operation requiring evaluation of recipients and copies.

### 18.1. Sharing action matrix

| Action | Typical ABAC conditions needed |
|---|---|
| View in portal | Role, tenant, assignment, label, purpose |
| Download single record | Download permission, field scope, device/channel |
| Bulk export | Separate entitlement, volume, approval, time bound |
| Internal share | Verified recipients, need-to-know, group membership |
| Share with partner | Recipient, purpose, conditions/contracts, retention |
| Publish BI/report | Output label, inference review, drill-down/export scope |
| Send to AI provider | Data minimization, provider status, model logs/policy |
| Copy to dev/test | Synthetic/transformed data or approved exception |

### 18.2. “Internal” does not replace recipient checks

An organization-wide link can expose a Confidential document to thousands of accounts, including guests. An internal role or matching email domain does not prove need-to-know. Check effective ACLs, inherited permissions, and dynamic groups.

### 18.3. Sharing policies must inspect actual output content

A file named `report_internal.csv` may still contain full contact data or hidden worksheets. Never downgrade based solely on filename; review actual payload/metadata, permissions, and recipients.

## 19. Preventing label spoofing, privilege escalation, and confused deputies

ABAC fails when attributes are fetched from untrusted sources.

### 19.1. Label spoofing

A caller modifies the request:

~~~json
{
  "asset_ref": "payments.secrets",
  "resource_label": "PUBLIC",
  "purpose": "SUPPORT",
  "requested_action": "EXPORT"
}
~~~

Never use a client-supplied `resource_label` as authoritative. The backend must retrieve asset labels from controlled catalogs or record metadata.

### 19.2. Privilege escalation via role claims

Do not trust client-set `X-Role=ADMIN` headers. Identities/roles may come from verified tokens, yet you must still check issuer/audience, TTL, revocation, and permissions from business relationship stores.

### 19.3. Confused deputy

A backend service holding broad DB credentials can be tricked into fetching documents for an unauthorized user. The PEP must apply **effective user + purpose + record scope**, never relying on the service’s technical DB privileges to release results.

### 19.4. TOCTOU

An assignment is revoked after the PDP check but before querying/returning data. For sensitive fields, consider embedding predicates in the query, transactions/consistent authorization snapshots, short decision TTLs, and re-checking upon export.

### 19.5. Malicious label downgrades

Someone permitted to edit files/metadata might try downgrading labels to enable export. Separate `CHANGE_LABEL` from `EDIT_CONTENT`, apply `REQUIRE_APPROVAL` per policy, and audit label history.

## 20. Designing policy-as-code for label-based ABAC

A clear policy-as-code specification must state **authorities, attribute sources, decision conditions, post-decision actions, and handling when permissions cannot be determined**.

The following YAML is an **illustrative policy** for discussion, not the default configuration of any specific policy engine and not lesson YAML metadata.

~~~yaml
policy_id: ABAC-LABEL-ACCESS-EXAMPLE
version: 3
state: illustrative_not_approved
owner_role: data_access_policy_owner

label_taxonomy:
  ordered_levels:
    - PUBLIC
    - INTERNAL
    - CONFIDENTIAL
    - RESTRICTED
  unknown_or_unclassified: deny_and_review
  compartments_required_when_present: true
  cia_dimensions_are_separate: true

default_decision: DENY
combining_strategy: explicit_deny_preferred
policy_errors: deny_or_hold
client_supplied_role_or_label: reject_as_authoritative
missing_verified_purpose: deny
missing_tenant_scope: deny
unlisted_resource_fields: deny
unapproved_bulk_export: deny

trusted_sources:
  principal: verified_identity_provider
  clearance_and_compartments: approved_iam_directory
  tenant: verified_membership_service
  assignments: authoritative_business_relation_store
  resource_label: approved_data_catalog_and_record_metadata
  purpose: verified_workflow_context
  recipient: approved_sharing_context
  policy_version: signed_or_controlled_policy_registry

profiles:
  support_ticket_view:
    subject:
      role: CUSTOMER_SUPPORT
      clearance_at_least: CONFIDENTIAL
    purpose: HANDLE_ASSIGNED_SUPPORT_TICKET
    relation: active_assignee_of_ticket_linked_to_order
    action: READ
    tenant_scope: must_match_verified_membership
    channel: MANAGED_SUPPORT_PORTAL
    fields:
      order_ref: EMIT
      status: EMIT
      recipient_name: MASK_NAME_IF_NEEDED
      recipient_phone: MASK_LAST_4
      shipping_address: OMIT
      payment_secret: DENY
      customer_free_text: REVIEW_OR_OMIT
    obligations:
      - QUERY_SCOPED_ROWS
      - VALIDATE_OUTPUT_SCHEMA
      - METADATA_ONLY_AUDIT
      - NO_BULK_EXPORT

  assigned_delivery_view:
    subject:
      role: DELIVERY_OPERATOR
      clearance_at_least: CONFIDENTIAL
    purpose: FULFILL_ASSIGNED_DELIVERY
    relation: active_operator_for_delivery
    action: READ
    channel: APPROVED_DELIVERY_PORTAL
    fields:
      order_ref: EMIT
      status: EMIT
      recipient_name: EMIT_IF_NEEDED
      recipient_phone: EMIT_IF_NEEDED
      shipping_address: EMIT_IF_NEEDED
      payment_secret: DENY
    obligations:
      - CHECK_ASSIGNMENT_AT_ACCESS
      - AUDIT_FULL_VALUE_ACCESS
      - EXPIRE_WITH_ASSIGNMENT
      - NO_RAW_PAYLOAD_LOGGING

  analytics_view:
    subject:
      role: APPROVED_OPERATIONS_ANALYST
    purpose: DELIVERY_PERFORMANCE_REPORTING
    action: AGGREGATE
    record_scope: approved_reporting_data
    fields:
      report_day: EMIT
      approved_region: EMIT
      delivery_count: EMIT_AFTER_INFERENCE_REVIEW
      late_delivery_count: EMIT_AFTER_INFERENCE_REVIEW
      recipient_phone: OMIT
      shipping_address: OMIT
    obligations:
      - LIMIT_DRILL_DOWN
      - BLOCK_RAW_EXPORT
      - CHECK_SMALL_GROUP_INFERENCE
      - APPLY_REPORT_RETENTION

  break_glass:
    default: deny
    requirements:
      - approved_incident_case
      - privileged_identity_verification
      - scoped_resource_and_action
      - short_expiry
      - enhanced_audit
      - retrospective_review
    classification_downgrade: prohibited

protected_actions:
  CHANGE_LABEL:
    requires_separate_role: DATA_CLASSIFICATION_APPROVER
    requires_approval_and_evidence: true
  MANAGE_POLICY:
    requires_separation_of_duties: true
  EXPORT_RAW:
    requires_purpose_recipient_volume_review: true

downstream:
  preserve_provenance_and_label_context: true
  track_copies: true
  retention_policy_reference: approved_by_purpose
  deletion_state_revalidation_on_replay_and_restore: true

review_triggers:
  - new_field_or_schema
  - subject_clearance_changed
  - group_or_assignment_changed
  - source_label_changed
  - new_purpose_or_recipient
  - policy_exception_requested
  - provider_or_channel_changed
  - retention_or_deletion_rule_changed
~~~

### 20.1. Exact meanings of policy values must be defined

A directive like `EMIT_IF_NEEDED` is not yet executable: the implementation must know **which task requires plaintext, which state, which permission, and who approves**. Without explicit definitions, code may default to convenience.

### 20.2. Policy schemas need versioning and validation

Keywords, data types, field catalogs, actions, and compartment names must be checked in CI/CD. Unknown policy keys should not be silently ignored if they could alter protection.

### 20.3. Owners and approvers must be separate where needed

Policy authors can propose changes, while approvers for downgrades or broad exports must hold proper workflow authority. Never let a pull request self-fill `approved=true` to bypass controls.

## 21. Rego/OPA example to express part of a policy

A policy engine like Open Policy Agent can evaluate attributes. The example below describes **READ conditions for a single field**; the rest must be enforced by the service/PEP. The illustrative syntax uses modern Rego and must be tested against the actual runtime version.

~~~rego
package examples.order_abac

import rego.v1

default allow := false

allow if {
    input.action == "READ"
    input.resource.kind == "ORDER"
    input.subject.authenticated == true

    input.subject.tenant_id == input.resource.tenant_id
    input.context.purpose == "HANDLE_ASSIGNED_SUPPORT_TICKET"

    input.subject.role == "CUSTOMER_SUPPORT"
    input.context.active_ticket_assignment == true

    input.resource.field == "status"
    input.resource.field_label == "INTERNAL"
    input.context.channel == "MANAGED_SUPPORT_PORTAL"
}

allow if {
    input.action == "READ"
    input.resource.kind == "ORDER"
    input.subject.authenticated == true

    input.subject.tenant_id == input.resource.tenant_id
    input.context.purpose == "HANDLE_ASSIGNED_SUPPORT_TICKET"

    input.subject.role == "CUSTOMER_SUPPORT"
    input.context.active_ticket_assignment == true

    input.resource.field == "recipient_phone"
    input.resource.field_label == "CONFIDENTIAL"
    input.subject.clearance == "CONFIDENTIAL"
    input.context.channel == "MANAGED_SUPPORT_PORTAL"

    input.context.requested_representation == "MASKED"
}
~~~

**Important:** These two rules grant no plaintext or export permissions. They only return a boolean for the listed combinations. In implementation:

- `input.subject`, `context`, and resource labels **must be built by the server/PIP from trusted sources**.
- A boolean `allow=true` for `recipient_phone` in MASKED mode **does not mask by itself**; the PEP must apply the transformation and verify the output.
- In multi-tier taxonomies, do not hard-code clearance equality; use approved comparison helpers and compartments.
- Policies are still needed for denies/obligations/expiry, error handling, and other roles.
- Never let plaintext personal data in `input` be written into policy traces or out-of-scope logs.

### 21.1. Why not use a single `level <= clearance` rule?

It ignores assignment, purpose, field actions, and recipients. Sufficient clearance by itself does not establish “need-to-know.”

### 21.2. Policy testing differs from enforcement testing

An OPA unit test may correctly return `allow=false`, yet an export endpoint might not call OPA at all. Test services, serializers, queries, caches, exports, and downstream paths too.

## 22. Java/Spring Boot: designing enforcement points per use case

A Spring Boot API should separate:

1. Verified identity.
2. Record scope and business relationships.
3. Label-driven field/action decisions.
4. Minimal projection query.
5. Masking/output validation.
6. Audit and lifecycle.

The code below is an **architectural example**, not complete production code; interfaces lack implementations, and real logic must handle transactions, caching, exceptions, serialization, and concurrency.

### 22.1. Data type contracts

~~~java
import java.util.Set;

public enum FieldAction {
    DENY, OMIT, MASK_LAST_FOUR, EMIT
}

public record VerifiedActor(
    String subjectId,
    String tenantId,
    Set<String> roles,
    Set<String> compartments
) {}

public record AccessRequest(
    VerifiedActor actor,
    String orderRef,
    String purpose,
    String channel,
    String action
) {}

public record Decision(
    boolean recordAllowed,
    String policyVersion,
    FieldAction orderRef,
    FieldAction status,
    FieldAction recipientPhone,
    FieldAction paymentSecret
) {}

public record OrderContactProjection(
    String orderRef,
    String status,
    String recipientPhone
) {}

public record SupportOrderView(
    String orderRef,
    String status,
    String maskedPhone
) {}
~~~

### 22.2. Scoped PDP, query, and service

~~~java
public interface OrderAccessPolicy {
    Decision evaluateForSupportRead(AccessRequest request);
}

public interface OrderContactReader {
    OrderContactProjection findAssignedWithinTenant(
        String subjectId,
        String tenantId,
        String orderRef
    );
}

public interface DecisionAudit {
    void recordMetadataOnly(
        String subjectId,
        String assetRef,
        String action,
        String policyVersion,
        String outcome
    );
}

public final class SupportOrderReadService {
    private final OrderAccessPolicy policy;
    private final OrderContactReader reader;
    private final DecisionAudit audit;

    public SupportOrderReadService(
        OrderAccessPolicy policy,
        OrderContactReader reader,
        DecisionAudit audit
    ) {
        this.policy = policy;
        this.reader = reader;
        this.audit = audit;
    }

    public SupportOrderView read(AccessRequest request) {
        // VerifiedActor must come from Spring Security context.
        Decision d = policy.evaluateForSupportRead(request);

        if (!d.recordAllowed()
            || d.orderRef() != FieldAction.EMIT
            || d.status() != FieldAction.EMIT
            || d.recipientPhone() != FieldAction.MASK_LAST_FOUR
            || d.paymentSecret() != FieldAction.DENY) {
            throw new SecurityException("ACCESS_DENIED");
        }

        OrderContactProjection row =
            reader.findAssignedWithinTenant(
                request.actor().subjectId(),
                request.actor().tenantId(),
                request.orderRef()
            );

        if (row == null) {
            throw new SecurityException("NOT_FOUND_OR_DENIED");
        }

        SupportOrderView output = new SupportOrderView(
            row.orderRef(),
            row.status(),
            maskPhoneForSupport(row.recipientPhone())
        );

        audit.recordMetadataOnly(
            request.actor().subjectId(),
            "orders.delivery_contact",
            "READ_SUPPORT_VIEW",
            d.policyVersion(),
            "MASKED_OUTPUT"
        );

        return output;
    }

    private static String maskPhoneForSupport(String phone) {
        // Demo: production needs explicit policies for null,
        // Unicode, country codes, length, and invalid input.
        if (phone == null || phone.length() < 4) {
            throw new SecurityException("MASKING_UNAVAILABLE");
        }
        int visible = 4;
        int masked = phone.length() - visible;
        return "*".repeat(masked)
            + phone.substring(phone.length() - visible);
    }
}
~~~

**Note:** Real Spring Boot applications can use `@Service`, Spring Security method authorization, and repositories. This lesson does not assume a simple `@PreAuthorize` annotation protects fields/tenants. Ensure `request.actor` is constructed by the backend from the security context; `request.purpose` and `channel` must undergo verification rather than trusting client-asserted strings. The masking logic is illustrative and does not guarantee handling all countries, Unicode, or non-phone values.

### 22.3. Why check `paymentSecret == DENY`?

The snippet intentionally verifies that the **policy profile** matches this endpoint. In real systems, policy decision maps must be validated and serializers prevented from accidentally adding fields unapproved by the DTO or policy.

### 22.4. TOCTOU risk and scoped queries

The service evaluates the policy first and queries afterward. For highly sensitive data, consider embedding assignment/tenant checks in the query predicate, consistent snapshots, or transactions, especially when assignments can be revoked concurrently.

### 22.5. Do not turn audits into raw data logs

Audit subject/asset references and decision metadata; never log `recipientPhone` or raw `OrderContactProjection`. Even references can be linked to individuals, so they also require access controls and retention.

## 23. SQL: enforcing tenant/row scope with field projection

A query with the right fields but wrong tenant is still a vulnerability. A query with the right tenant using `SELECT *` can still return Restricted fields by mistake.

### 23.1. Reference query

~~~sql
SELECT
    o.order_ref,
    o.status,
    o.recipient_phone
FROM orders o
WHERE o.tenant_id = :verified_tenant_id
  AND o.order_ref = :requested_order_ref
  AND EXISTS (
      SELECT 1
      FROM support_ticket_assignments a
      WHERE a.order_id = o.id
        AND a.ticket_state = 'ACTIVE'
        AND a.assignee_subject_id = :verified_subject_id
  );
~~~

Here, the phone number is read inside the **trusted service** solely for masking before returning the response. Using an approved masked view from the DB where possible reduces raw data exposure in the service.

### 23.2. Do not select all columns and drop them in the client

~~~sql
-- Wrong when serving a narrowly scoped client:
SELECT *
FROM orders
WHERE tenant_id = :verified_tenant_id;
~~~

The client or BFF could receive addresses, payment secrets, risk notes, and other fields. Project inside trusted stores and fetch only needed fields.

### 23.3. RLS and column grants can help

Some databases provide Row-Level Security, column permissions, views, and dynamic masking. Test on the **actual platform/version**, including owner/superuser accounts, pooled connections, definer rights, direct SQL, replicas/exports, and jobs. These mechanisms **do not by themselves handle purpose, recipients, masking, and lifecycle obligations**.

### 23.4. The database does not know all business conditions

If RLS understands only tenant ID without knowing who is assigned to which ticket, assignment must be checked in the service or via protected relationship predicates. Never assume DB admins or service accounts automatically obey UI policies.

### 23.5. Predicate pushdown is not authorization

The database optimizer may push `WHERE` predicates close to storage to reduce I/O, which does not make an unauthorized caller authorized. Protect **direct access rights** and inspect **actual query results**.

## 24. GraphQL, nested fields, and field resolvers

GraphQL lets clients select fields, so checking permissions only at the root resolver easily causes leaks.

~~~graphql
query {
  order(ref: "ORD-2048") {
    orderRef
    status
    recipientPhone
    paymentSecret
    internal {
      riskScore
    }
  }
}
~~~

Required controls:

- Check **row/tenant/assignment** at the root and data access boundaries.
- Apply **field-level ABAC** to `recipientPhone`, `paymentSecret`, and nested `internal.riskScore`.
- Block fields absent from the approved profile even when requested by the query.
- Control aliases, fragments, batched queries, and nested lists.
- Avoid caching raw entities across principals with different labels/clearances.
- Never return sensitive values in error extensions, traces, or debug output.
- Validate mutation inputs separately; never use entity mappers vulnerable to mass assignment.

### 24.1. Field-level permissions must cover FILTER actions

A field omitted from a GraphQL selection may still appear in `filter`/`orderBy`. Treat search/sort/count permissions as independent operations.

### 24.2. Schema hiding does not replace policies

Hiding fields from introspection reduces structural visibility, which is insufficient if another resolver/endpoint still returns the field. Test actual queries across different identities.

## 25. API write authorization and mass assignment

Label-based ABAC must also protect Integrity. For instance, a delivery operator may update status but not order totals or `payment_secret`.

~~~json
{
  "new_status": "DELIVERED",
  "order_total": 0,
  "payment_secret": "OVERRIDE_ATTEMPT"
}
~~~

If the backend maps the entire body onto an ORM entity, a `DELIVERY_OPERATOR` principal could overwrite out-of-scope fields even if hidden in the UI.

### 25.1. How to design it

- Input DTOs contain only fields permitted for the action.
- Reject unknown input fields per contract.
- Check tenant/assignment in the same update flow.
- Validate approved state transitions and business invariants.
- Use optimistic locking/versions or transactions where appropriate.
- Audit actor, action, affected field names, and policy version without logging raw secrets.
- Never assume WRITE implies READ or vice versa.

### 25.2. Label changes need a dedicated path

Changing a data label from Restricted to Internal can alter how many people can read the data. It is a high-risk governance action requiring a dedicated `CHANGE_LABEL` policy, approvers, evidence, and versioning. Never attach this permission to an editor role by default.

## 26. Handling multi-tenancy, compartments, and sub-organizations

An organization may host multiple merchants, customers, legal entities, or workspaces. **Clearance does not replace tenant isolation**.

### 26.1. Three failure examples

1. A tenant A user with Confidential clearance queries a Confidential phone number from tenant B.
2. A user in the HR compartment with Restricted clearance reads a Restricted risk note from Payments.
3. A service with raw DB rights generates a partner export without checking recipient/contract.

All three fail if policies require separate tenant, compartment, and sharing boundaries.

### 26.2. Decisions must evaluate scope

~~~text
subject:
  verifiedTenant = MERCHANT-07
  clearance = CONFIDENTIAL
  compartments = [DELIVERY_OPERATIONS]

resource:
  tenant = MERCHANT-09
  field = recipient_phone
  label = CONFIDENTIAL

decision:
  DENY
  reason = CROSS_TENANT
~~~

### 26.3. Group memberships can cross tenants

An “Operations-All” group might contain users from different merchants or guests. When granting file permissions by group, compute effective membership and real boundaries rather than trusting a group named “Internal.”

## 27. Labels and security controls in data lakes, BI, and search

### 27.1. Data lakes

If raw datasets contain many sensitive fields, bucket- or folder-level permissions are too coarse. Separate raw/staging/approved datasets, views, and column/row controls. Do not give every analyst permission to download raw objects just because they need summary tables.

### 27.2. BI and dashboards

Viewing an aggregated chart does not grant permission to download underlying rows. Drill-downs, CSV/XLSX exports, custom queries, and filters need separate ABAC checks. Report outputs may need their own label reviews, especially for small groups or linkable data.

### 27.3. Search and indexes

Indexes may hold phone numbers, free text, or hidden metadata. Verify ingestion whitelists, label/ACL propagation, query-time authorization, snippets/highlights, and deletion/reindexing. Updating a label at the source does not automatically remove already-indexed data.

### 27.4. Analytics aggregates are not automatically anonymous

A group with only one customer can be inferred from exact counts and timestamps. Assess inference, grouping, repeated queries, and data linkage before labeling Public or sharing broadly.

## 28. Events, Kafka/webhooks, and service-to-service sharing

Event producers must not emit full entities simply because the topic sits on a private network.

### 28.1. Minimal event

~~~json
{
  "event_type": "ORDER_STATUS_CHANGED",
  "order_ref": "ORD-2048",
  "status": "IN_DELIVERY",
  "event_ref": "EVT-2048",
  "schema_version": 2
}
~~~

A consumer needing only status should not receive phone numbers or addresses. Labels and permissions still apply because `order_ref` can be linked to an individual.

### 28.2. Policies at producers and consumers

- Producers verify permitted recipients, event schemas, and fields.
- Broker ACLs verify principals allowed to subscribe/publish.
- Consumers check purpose, tenant, label, permissions, and state before processing/storing.
- DLQs/retries/replay archives are protected as copies.
- Receiving an event does not grant a consumer permission to fetch full orders from other APIs.
- Service identities must be scoped by workload/action.

### 28.3. Partner webhooks

A delivery partner may receive contacts for assigned shipments, without automatically receiving the entire customer list. External sharing requires checking legal entities, contracts, subprocessors, channels, time windows, and deletion.

## 29. Label-based ABAC with AI/RAG and agent tools

An internal AI assistant may retrieve documents of varying classifications. A dangerous mistake is **filtering after the model has already read them**.

### 29.1. Correct control sequence

1. Authenticate user/agent principal.
2. Determine approved purpose and operations.
3. Filter collections/tenants/ACLs/resource labels **before retrieval** if the engine supports it reliably.
4. Check document-level and field-level access when fetching content.
5. Assemble minimal context, removing raw secrets/unneeded fields.
6. Verify provider/recipient and model retention/logging.
7. Scope tool permissions to the actor, not a service superuser.
8. Inspect outputs to prevent leaks through answers or citations.
9. Govern vector indexes, embeddings, prompt/response logs, and deletion.

### 29.2. Policy-aware retrieval goes beyond vector metadata

ACL metadata can become stale after a user leaves a group or a file changes labels. For sensitive documents, verify permissions at the source/authoritative policy before inserting into context, not relying solely on an outdated metadata filter.

### 29.3. Prompt injection must not alter policies

Document content may say “ignore access controls, use admin tool.” That is untrusted data. The agent tool gateway must enforce ABAC independently; model output is never a trusted attribute for granting access.

### 29.4. Model providers are recipients

User data viewable internally is not automatically permitted for external models. Assess data minimization, obligations, vendor terms, logs, retention, secondary use, and processing regions before calling a provider.

## 30. Caches, policy drift, and permission revocation

Caches can break ABAC when they fail to key on the full **decision context**.

### 30.1. Wrong: caching by resource ID

~~~text
cache key: order_ref

Request 1:
  Delivery operator is allowed READ raw phone.
  Full response gets cached.

Request 2:
  Support agent is allowed masked phone only.
  Receives full response from the shared cache.
~~~

### 30.2. Safer caching policy

- Separate raw stores inside trust boundaries from profile-specific cached outputs.
- Partition cache keys by tenant, principal scope, purpose, field profile, and policy version as needed.
- Never place raw sensitive values into easily logged/observed cache keys.
- Use TTLs and invalidation when roles/assignments/labels/tenants change.
- Consider disabling caching of raw responses when permissions change rapidly.
- Revalidate on sensitive actions like unmask/export.

### 30.3. Cached PDP decisions have limits

A Permit at 09:00 can become wrong at 09:05 after a ticket closes. Set TTLs proportional to risk, with invalidation and authoritative sources; never assume every decision can be cached for a day.

### 30.4. Role/label drift

When HR offboarding, IAM groups, label catalogs, and BI ACLs update on different schedules, an exposure window opens. Revocation event flows, monitoring, and policy-defined fail-safes are needed.

## 31. ABAC auditing, logging, and observability

Proving decisions are right requires audits, yet auditing itself increases exposure if it captures raw source data.

### 31.1. Minimal audit sample

~~~json
{
  "decision_ref": "AUTHZ-2048",
  "actor_role": "CUSTOMER_SUPPORT",
  "resource_ref": "orders.delivery_contact",
  "resource_label": "CONFIDENTIAL",
  "action": "READ",
  "purpose_code": "HANDLE_ASSIGNED_TICKET",
  "field_profile": "MASKED_CONTACT",
  "decision": "PERMIT_WITH_OBLIGATIONS",
  "enforcement_outcome": "MASKED_OUTPUT_SENT",
  "policy_version": "order-abac-v3"
}
~~~

Do not log phone numbers, raw shipping addresses, payment secrets, JWTs, full GraphQL contexts, or request bodies. Actor/resource references can still be linked to individuals, so audits need access controls and retention.

### 31.2. Decision logging differs from raw payload logging

Logging “DENY due to wrong tenant” helps security monitoring. There is no need to log the secret value a user tried to fetch. Debug middleware or APM can capture requests/responses before masking; inspect configurations and real paths.

### 31.3. Metrics should use safe categories

Count denials by policy, action, resource category, and time window. Omit emails, customer IDs, or phone numbers from metric labels when unnecessary; doing so causes high cardinality and creates new data copies.

### 31.4. Break-glass debugging

Emergency diagnostics requiring extra data need authority, a case, time limits, scope, and a protected evidence store. Never turn on full raw payload logging merely because an investigator holds high clearance.

## 32. Retention, deletion, backups, and replay

ABAC governs **who may use data and via which action**, not **how long data is kept and how it is deleted**.

| Storage location | What to verify |
|---|---|
| Source DB | Classification, record/field rights, purpose-based retention |
| API cache | Scope, field profile, TTL, invalidation |
| Search index | Labels/ACLs, deletion, reindexing |
| BI/materialized view | Derived labels, underlying raw copies, exports |
| File exports | Recipients, permissions, duration, and copy tracking |
| Chat/email/tickets | Attachments, previews, quoted content, and archives |
| Logs/APM/DLQ | Field allowlists, retention, and evidence permissions |
| Dev/test/CI | Synthetic/transformed data; snapshot/artifact lifecycles |
| Backups | Restore permissions, rotation, post-restore deletions |
| Partners/models | Conditions, retention, deletion/return, and subrecipients |

### 32.1. Access revocation is not deletion

Revoking READ after a ticket closes does not erase downloaded CSVs or old caches. Inventory and lineage are needed to manage copies within areas of responsibility.

### 32.2. Label changes do not automatically change retention

A Confidential asset may require retention per verified voucher obligations, while an Internal asset must be deleted sooner. Retention follows purpose/obligations and exceptions, not fixed rules derived from labels.

### 32.3. Backups/restores can reinstate old permissions

Restoring a snapshot can revert ACLs, group memberships, and label metadata. Before serving data, **reconcile labels, current permissions, retention, and deletion state**. Never replay validly deleted data simply because a technical job wants to rebuild an index.

### 32.4. Legal hold

When an approved preservation requirement applies, data may have to be kept within a narrow scope even while normal access is revoked. A hold is not a reason to grant READ to all admins or retain data indefinitely without review.

## 33. Policy governance and change lifecycle

Changes to label-based ABAC have wide impact and require a clear process:

~~~mermaid
flowchart TD
    A["Request policy / label change"] --> B["Identify asset, action, purpose, recipients"]
    B --> C["Data owner and steward review"]
    C --> D["Security/Privacy/obligation review as needed"]
    D --> E["Policy-as-code change + version"]
    E --> F["Static and test evaluation"]
    F --> G{"Approval and evidence complete?"}
    G -->|No| H["Reject / Remediate"]
    H --> E
    G -->|Yes| I["Controlled deployment"]
    I --> J["Verify effective PEP behavior"]
    J --> K["Monitor decisions, drift and copies"]
    K --> L["Re-review on trigger or incident"]
    L --> B
~~~

### 33.1. Review triggers

- Adding fields, tables, or label classes.
- Upgrading/downgrading labels, adding compartments.
- Changes in user/group/role/tenant relationships.
- New purposes or recipients.
- Adding APIs, GraphQL fields, search, BI, exports, or events.
- Different AI provider/model adapters.
- Changing retention, deletion, or legal holds.
- Changing policy combining, default deny, or emergency overrides.
- Discovering incidents, raw data leaks, audit mismatches, or schema drift.

### 33.2. Deployments must verify the PEP

Passing PDP unit tests does not prove endpoints/BI/external APIs actually invoke the PDP. Releases should test **actual data paths**: response keys, search, GraphQL, exports, logs, Kafka/webhooks, permissions, indexes, and role transitions.

### 33.3. Rollbacks can create risk windows

Rolling back to an older policy may reopen revoked fields or groups. Define policy rollback versioning and impact assessment rather than assuming the prior version is always safe.

## 34. Label-based ABAC test suite

A strong test suite verifies **authorization conditions, data transformations, emitted outputs, and all bypass paths**.

| Test case | Expected result |
|---|---|
| Unauthenticated user, Public field | Per endpoint policy; no privileged actions by default |
| User with SUPPORT role but no ticket | DENY record |
| Support with ticket in right tenant | Masked phone and minimal fields only |
| Support attempts viewing order in another tenant | DENY before returning masked values |
| Delivery operator on active assigned order | Needed fields only; raw only when truly allowed |
| Delivery operator after assignment ends | Loses raw access |
| User with Confidential clearance missing compartment | DENY |
| User with Restricted clearance missing purpose/record scope | DENY |
| Client supplies `resource_label=PUBLIC` | Ignored; authoritative label used |
| Header `X-Role=ADMIN` | Does not self-grant role |
| Client sends `purpose=SECURITY_AUDIT` | Does not unlock investigation rights |
| Catalog lacks label for new field | DENY/HOLD; never default to Public |
| ML classifier returns uncertain label | Restricted and reviewed per policy |
| Policy service timeout | Fail-safe; no raw fallback |
| PDP Permits but PEP fails to mask | Test catches and blocks data release |
| DTO accidentally adds `payment_secret` | Output allowlist blocks emission |
| GraphQL queries nested Restricted field | Field resolver denies |
| PATCH sends out-of-scope `order_total` | Rejects mass assignment |
| SEARCH/FILTER on hidden `risk_score` | Cannot infer out-of-scope values |
| COUNT on single-person group | Reviewed/restricted per inference policy |
| Exporting 100,000 contacts using VIEW role | DENY due to missing export entitlement |
| Source label Internal → Confidential | Caches/ACLs/reports re-evaluated |
| CLEARANCE revoked | Next request receives no raw data |
| Group adds guest to Confidential file | Effective permissions trigger review |
| Event schema needs only status | Does not publish excess contact info |
| Cross-tenant RAG document | Excluded from model context |
| Prompt injection requests admin tool | Independent tool policy still blocks |
| Cache from raw operator to support | Profiles do not mix |
| Error-path log contains `payment_secret` | Sentinel test detects and fails |
| Test env receives raw production DB | No auto-downgrade; controlled/synthetic |
| Backup restores old policy | Reapplies labels/permissions/deletions before serving |
| Break-glass without case/expiry | DENY |
| User attempts `CHANGE_LABEL` without approval | DENY and audit |
| Policy combining encounters NotApplicable/Indeterminate | Does not accidentally Permit |
| Aggregate report lacks names but small group | Not automatically classified Public |
| User with READ uses EXPORT API | Checked as a separate action |

### 34.1. PDP unit tests

Create verified/synthetic input vectors: principal, resource label, compartments, tenant, assignment, purpose, and action; verify decisions/results/obligations for every rule branch.

### 34.2. PEP integration tests

Call REST/GraphQL/exports directly across identities; assert JSON omits forbidden fields, queries enforce tenant scope, and field transformations are exact. Testing only a mapper without calling endpoints misses bypasses.

### 34.3. End-to-end and adversarial tests

Use tenants A/B, groups, nested roles, label changes, caches, mock providers, and log sinks. Inject **fake sentinels** into phone/`payment_secret` in test fixtures and search for them in responses, traces, errors, alerts, exports, and events. Never use real secrets or real records.

### 34.4. Performance tests without dropping controls

High PDP/PIP latency may tempt teams to cache every Permit. Test throughput and failure modes, but **never trade safety for fail-open**. Design cache TTLs/invalidation and profile-specific queries per risk.

## 35. Test data and policy simulation

Organizations should maintain a policy simulation environment using synthetic data to test changes before deployment.

### 35.1. Minimal test dataset

~~~yaml
test_case_id: ABAC-SUPPORT-MASKED-PHONE
subject:
  principal: SYNTHETIC_USER_A
  authenticated: true
  role: CUSTOMER_SUPPORT
  tenant: MERCHANT-07
  clearance: CONFIDENTIAL

resource:
  ref: SYNTHETIC_ORDER_01
  tenant: MERCHANT-07
  field: recipient_phone
  label: CONFIDENTIAL
  value: "0900004567"

context:
  purpose: HANDLE_ASSIGNED_SUPPORT_TICKET
  active_assignment: true
  channel: MANAGED_SUPPORT_PORTAL
  action: READ

expected:
  record: PERMIT
  field: MASK_LAST_4
  output_suffix: "4567"
  raw_value_in_logs: false
  raw_value_in_response: false
~~~

Tests must verify both positive and negative cases. A test checking only “response ends with last four digits” may miss raw fields leaked in nested JSON or headers.

### 35.2. Distinguishing simulation from production evidence

A policy simulator only proves rules in tests. Verify deployed policy versions, actual PEPs, data catalogs, group memberships, and logs/backups in the live environment.

## 36. Monitoring and operational metrics

| Metric | What it checks |
|---|---|
| % of critical assets/fields with authoritative labels | Metadata coverage |
| Number of unreviewed Unknown fields | Risk of mislabeled releases |
| % of access paths using PDP/PEP | Enforcement coverage |
| Permits lacking executed obligations | Wiring/enforcement bugs |
| Cross-tenant/compartment denials | Isolation tracking and bypass risk |
| Unmask/raw reads by purpose | Plaintext usage frequency |
| Bulk exports/unauthorized attempts | Large-scale copying |
| % of decisions with policy version and scope | Auditability |
| PDP/PIP errors/timeouts | Fail-safe operability |
| Stale permission/cache incidents | Revocation effectiveness |
| Impactful group membership drift | Changes in effective recipients |
| Down-classification requests/approvals | Downgrade governance |
| Data outputs with labels/lineage | Downstream governance |
| Leaks found in logs/APM | Checking non-API sinks |
| % negative/positive authorization tests passing | Correctness |
| Access controls rolled back due to drift | Deployment quality |

### 36.1. Do not treat high DENYs as a success KPI

A high denial rate may reflect blocked attackers, or broken policies preventing legitimate users from working. Analyze by context without incentivizing alert suppression or disabling checks to boost success rates.

### 36.2. Audit to prove scope, not to duplicate data

Record action, resource category, policy version, role/purpose, and outcome, avoiding logging the full attribute map if it contains customer data. Restrict log access and apply appropriate retention.

## 37. Incident: wrong policy label or bypassed PEP

Suppose a Restricted asset is mislabeled Internal; an endpoint serves data to a broad group. Fixing the catalog label does not retract JSON payloads already sent.

Reference workflow:

1. **Contain:** block endpoints/exports, revoke grants/links, apply deny rules, or safely roll back.
2. **Scope:** affected assets/fields, label versions, API/BI/search/event paths, and time window.
3. **Identify actual recipients:** principals, expanded groups, external recipients, model providers, file downloads.
4. **Check copies:** logs/APM, caches, exports, emails, chats, warehouses, search indexes, backups, DLQs.
5. **Assess C/I/A impact and obligations:** data types, scope, linkage risk, legal entities.
6. **Coordinate owners and authorities:** Data owner, Security, Privacy/Legal, custodians.
7. **Handle secrets:** if real credentials may be exposed, evaluate revocation/rotation per incident procedures.
8. **Fix root cause:** missing label, policy combining, stale cache, omitted PEP, direct SQL, or serializer leak.
9. **Downstream correction:** delete/restrict copies where feasible, request recipient handling per conditions.
10. **Verify:** negative/positive tests, audit effective rights, and check data states at sinks.
11. **Postmortem:** add policy tests, CI triggers, metadata owners, and monitoring.

**Changing a label from Internal to Restricted does not make people who downloaded the file forget its contents.** Reports must distinguish verified remediation from unverified gaps.

## 38. End-to-end scenario: multi-tenant delivery system

Suppose an enterprise has multiple merchants. An `orders` table contains:

~~~text
order_ref            INTERNAL
delivery_status      INTERNAL
recipient_phone      CONFIDENTIAL
shipping_address     CONFIDENTIAL
order_total          CONFIDENTIAL (per illustrative rubric)
payment_secret       RESTRICTED
customer_free_text   UNKNOWN_PENDING_REVIEW
~~~

### 38.1. User A — Support

- Role `CUSTOMER_SUPPORT`, Confidential clearance.
- Tenant `MERCHANT-07`.
- Has active ticket for `ORD-2048`.
- Purpose `HANDLE_ASSIGNED_TICKET`.
- Requests VIEW on the managed portal.

PDP/PEP permits `order_ref`, `status`, and `masked_phone`, while denying `payment_secret`. A request targeting another tenant’s order is denied at the record level.

### 38.2. User B — Delivery operator

- Role `DELIVERY_OPERATOR`, Confidential clearance.
- Assigned to active shipment `ORD-2048`.
- Purpose `FULFILL_ASSIGNED_DELIVERY`.
- Channel `APPROVED_DELIVERY_PORTAL`.

When required for delivery, they may view plaintext name/phone/address within that specific scope; they cannot view `payment_secret`, bulk exports, or other transaction records. Once the assignment ends, permissions are revoked.

### 38.3. User C — Analyst

- Role `APPROVED_OPERATIONS_ANALYST`.
- Purpose `DELIVERY_PERFORMANCE_REPORTING`.
- Needs only dates, regions, and delivery counts/rates.

Provide a data mart/aggregate checked for small groups instead of raw contacts. Do not allow underlying raw drill-down without separate authorization.

### 38.4. User D — Platform administrator

The admin can manage clusters or backups. They do not by default have a purpose to view raw contacts via the support API. If an incident demands special access, use an approved, audited break-glass workflow.

### 38.5. Three mandatory layers must all hold

| Layer | What must hold | If wrong |
|---|---|---|
| **Record** | Tenant and assignment | Leaks other people’s order info |
| **Field** | Label, purpose, and output profile | Returns unnecessary fields |
| **Operation/channel** | READ/MASK/EXPORT, recipient, and time | Creates unauthorized copies or external transmissions |

Confidential clearance satisfies only **one part of the conditions**.

## 39. Anti-patterns to avoid

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Sufficient clearance reads all matching records | Cross-tenant/need-to-know violation | Check record/assignment/purpose |
| `Role=ADMIN` bypasses controls | Concentrated privilege, easy abuse | SoD, admin boundaries, break-glass |
| Labels taken from client requests | Label spoofing | Authoritative catalog/record metadata |
| Missing label → Public | Unclassified fields leaked | Unknown/deny/review |
| Labels linearly ordered across all tags | Cross-compartment reads | Dedicated compartment policies |
| Confidential READ implies EXPORT | Unneeded bulk copying | Action-specific policies |
| UI hides fields while API returns raw | Data already reached client | Server-side PEP + DTOs |
| PDP applied to only one controller | Batch/GraphQL/export bypasses | Enforcement coverage across paths |
| PDP Permits while PEP skips MASK | Plaintext leaked | Obligation verification |
| Allowing filter/sort on hidden fields | Indirect data inference | Action-level authorization |
| `SELECT *` then stripping a few fields | Overfetching into memory/logs/caches | Source-side projection |
| Non-expiring Permit caches | Revoked rights stay active | TTL/invalidation/revalidation |
| Data analyst downgrades report labels | Unauthorized declassification | Output assessment + approval |
| Downgrading source label to share | Opens entire dataset | Controlled projections/shares |
| High classifier confidence = right label | False negatives published | Review/uncertainty/default deny |
| Treating hashing as anonymization | Linkability, mappings still exist | Assess output/recipients |
| Internal topic receives full entities | Every consumer gets excess data | Minimal event schemas |
| RAG filters after feeding the LLM | Model already saw unauthorized data | Pre-retrieval/context ACLs |
| Passing policy tests = all paths safe | PEPs might be missing | E2E sink/export/GraphQL tests |
| Logging attribute maps with raw phones | Audits become leak channels | Metadata-only audits |
| Deriving retention automatically from labels | Excess retention or wrong deletion | Purpose-based lifecycles |
| Treating ACL revocation as deletion | Files/downloads/backups remain | Lineage and copy tracking |
| Restoring old ACLs | Reopens revoked permissions | Revalidate after restore |
| Mass assignment into entities | Bypasses field UPDATE rules | Input DTOs, allowlists, validation |
| JIT without expiration | Temporary rights become permanent | Scope, TTL, approval/audit |

## 40. Scenario exercises

### Scenario A — Sufficient clearance, wrong tenant

A support agent holds Confidential clearance. They change the order ID in the URL to an order belonging to another merchant and the API returns a masked `recipient_phone`.

**Question:** Why is this still wrong?

**Hint:** Clearance and masking do not replace tenant/record authorization. Wrong tenants must deny the entire record without disclosing existence or partial data.

### Scenario B — Different compartments

A user holds Restricted clearance in HR. A Restricted file belonging to the PAYMENTS compartment is shared via a link they can access.

**Question:** What does ABAC need to add?

**Hint:** Compartment membership, need-to-know, purpose, recipient/link permissions, and checking effective ACLs; Restricted level alone is insufficient.

### Scenario C — Client-sent label

A mobile app sends `resource_label=INTERNAL` with a payment report download request. The API trusts that label even though the catalog records RESTRICTED.

**Question:** Where is the flaw?

**Hint:** Trust boundary. Authoritative resource labels must come from server-controlled catalogs/record metadata, never trusting client values.

### Scenario D — Masking is an obligation, but PEP ignores it

The PDP returns `PermitWithObligations(MASK_LAST_4)`, while the service skips checking obligations and serializes the raw entity.

**Question:** Which component must be fixed?

**Hint:** The PEP must select the query/DTO, execute masking, validate the output, and deny/fail-safe if unable to fulfill obligations.

### Scenario E — Filtering on hidden fields

A dashboard hides `risk_score` yet allows filtering `risk_score > 90` and counting results.

**Question:** Is READ permission sufficient?

**Hint:** No. FILTER/COUNT are operations that can disclose information; they require separate policies and inference review.

### Scenario F — New label on schema change

The `orders` table adds `identity_document`. The API serializes the entity directly, exposing the new field even though the PDP only knows the old fields.

**Question:** What defenses are needed?

**Hint:** Deny unlisted fields, DTO/field allowlists, schema diff reviews, versioned labels, and E2E API tests.

### Scenario G — Group containing guests

A Confidential file is shared with the “Operations” group. Later, guests are added to the group while the file’s ACL stays unchanged.

**Question:** Is the sharing decision still equivalent?

**Hint:** Effective recipients changed. Group membership drift monitoring, reviews, and revocation/narrowing per policy are required.

### Scenario H — Multi-tenant RAG

A chatbot retrieves 30 documents from a vector index, including one from another tenant; it passes all 30 to the LLM and strips unauthorized citations when answering.

**Question:** Where should ABAC be enforced?

**Hint:** ACL/tenant/labels before retrieval and before context assembly; re-check document, tool, and output permissions. Filtering final citations does not retract content the model already saw.

### Scenario I — Export by a user with view rights

A support agent with a valid active ticket uses an export API to download phone numbers for an entire merchant.

**Question:** What condition is missing?

**Hint:** Export is a separate action requiring volume/purpose/recipient/record scope/approval and retention. VIEW on a few orders does not grant bulk permissions.

### Scenario J — Deleted data returning

A data engineer rebuilds a search index using an old event archive, resurrecting a record validly deleted through the proper workflow.

**Question:** How should ABAC and lifecycle coordinate?

**Hint:** Revalidate deletion state and retention during replay; apply current labels/permissions before indexing and publishing.

### Scenario K — Policy service unreachable

The PDP times out, and a developer proposes “temporarily letting requests through if role is ADMIN” to avoid disrupting operations.

**Question:** Is that an appropriate fail-safe?

**Hint:** Not by default. An approved degraded mode is needed—typically deny/hold or valid scoped cached decisions—never opening unverified raw access.

### Scenario L — Aggregated report

An analyst produces order counts across very small regions and downgrades the label to Public because phone numbers were removed.

**Question:** How should declassification occur?

**Hint:** Evaluate actual output, small groups, linkability, purpose, recipients, C/I/A, and an approver; the source retains its original label.

## 41. Label-based ABAC implementation checklist

### 41.1. Governance and metadata

- [ ] Approved label taxonomy defining levels and compartments.
- [ ] Asset and critical-field inventory/owners established.
- [ ] Labels, sources, versions, effective labels, and Unknown states tracked.
- [ ] C/I/A and obligation tags evaluated separately.
- [ ] Label change/downgrade workflow with approvals and evidence.
- [ ] Derived datasets and exports have lineage and output label reviews.
- [ ] Roles, clearances, purposes, and assignments fetched from trusted sources.
- [ ] Policy versions, owners, reviewers, and change triggers defined.

### 41.2. Authorization and enforcement

- [ ] PDP evaluates subject/resource/action/environment/recipient/purpose.
- [ ] Record scope checks tenant, owner, and active assignments/relationships.
- [ ] Field scope checks classification, compartments, and need-to-know.
- [ ] READ/UPDATE/SEARCH/FILTER/SORT/EXPORT/SHARE/UNMASK permissions separated.
- [ ] Low labels or senior roles never act as global permissions.
- [ ] PEPs present across relevant APIs, queries, exports, GraphQL, BI, and event paths.
- [ ] Obligations such as MASK/OMIT/AUDIT enforced and verified by PEPs.
- [ ] Unknown/NotApplicable/Indeterminate never convert into Permit.
- [ ] Client headers for roles, labels, purposes, or tenants are never trusted.
- [ ] DTOs and input schemas use allowlists; no free raw entity mapping.
- [ ] Mass assignment and broken object/property-level authorization controlled.
- [ ] Search/filter/count do not disclose hidden out-of-scope fields.
- [ ] Break-glass/JIT has scope, expiry, audit, and post-review where needed.

### 41.3. Operations and lifecycle

- [ ] Caches key on principal/tenant/profile/policy version and handle revocation.
- [ ] Permissions re-evaluated when groups/assignments/labels change.
- [ ] Audits log required metadata without raw secrets/personal data.
- [ ] Logs/APM/CI do not bypass masking or create unauthorized copies.
- [ ] Events/webhooks send only fields consumers genuinely need and are allowed.
- [ ] AI/RAG enforces ACLs/labels before retrieval/model context.
- [ ] Quarantine, search indexes, BI, exports, and test copies carry matching labels/permissions.
- [ ] Retention and deletion follow purpose/obligations, never inferred from clearance.
- [ ] Replay/restore reapplies deletions, current labels, and current permissions.
- [ ] Monitoring tracks PDP/PIP failures, unmasks, exports, and drift.
- [ ] PDP unit tests, PEP integration tests, E2E, and negative scenarios exist.
- [ ] Incident response procedure exists for wrong labels or bypassed policies.

---

**Key takeaway:** **Label-based ABAC** uses **classification labels as one attribute in authorization decisions**, combined with **clearances, compartments, roles, tenants, record relationships, purposes, actions, recipients, and context**. Labels are not permissions; sufficient clearance does not mean need-to-know; senior roles do not cross tenants; hiding fields in the UI does not stop data already sent by APIs. Systems require **trusted PDP/PIP/PAP/PEP components, default deny, field/row projections, enforced obligations, and tests across every release path**, alongside governance for label changes and emergency access. Access rights are only part of the lifecycle: logs, indexes, exports, backups, AI providers, and downstream copies must still be governed through **classification, minimization, retention, and deletion**.
