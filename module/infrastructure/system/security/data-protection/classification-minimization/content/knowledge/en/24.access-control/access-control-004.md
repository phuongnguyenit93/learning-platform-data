# Policy condition – Designing contextual data access authorization conditions

A **Policy condition** is a **logical condition used by an access control policy to decide whether a subject is permitted to perform a specific action on a resource within a defined context**. Conditions can be based on roles and business relationships, tenant, record state, processing purpose, data category, sensitivity label, timestamp, authentication level, recipient permissions, and verified attributes.

For example, a support agent holding the `SUPPORT_AGENT` role is not necessarily permitted to view every ticket. To view ticket contents containing contact information, a policy may require **the agent to be currently assigned to the ticket, belong to the matching tenant, have an active support processing purpose, and access only the needed field scope**, while respecting sensitivity labels and updated restriction conditions. That same agent may be allowed to view the ticket and status, yet **prohibited from viewing original identity document numbers, detokenizing phone numbers, or exporting all tickets to CSV**.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **Access control** chapter, policy conditions connect **data inventory and classification** with **access minimization, purpose limitation, sharing scope, masking, tokenization, retention, data deletion, and protection of logs, copies, and test environments**. Effective policies define not only who holds permissions; they also narrow the **objects, actions, data fields, context, and time window** permitted for processing.

> **Core principle:** policy conditions must be evaluated from **trusted attributes** at **non-bypassable enforcement points**, under the active policy version. When information needed to decide is missing, never convert **UNKNOWN** into **ALLOW**, never downgrade data labels by default, and never let UI masking substitute for server-side authorization.

## 1. What is a policy condition?

An authorization decision can be expressed conceptually as:

~~~text
decision = evaluate(
    subject,       # Who is requesting?
    action,        # What do they want to do?
    resource,      # Which data/resource?
    context,       # Current context/purpose/relationship?
    policyVersion  # Which rules are in effect?
)
~~~

A **Condition** is a predicate inside one or more rules. For example:

~~~text
subject.role == SUPPORT_AGENT
AND subject.tenantRef == resource.tenantRef
AND subject.assignedTicketRefs CONTAINS resource.ticketRef
AND context.purposeRef == SUPPORT_CASE_RESOLUTION
AND resource.status IN [OPEN, PENDING_CUSTOMER]
~~~

These expressions are illustrative syntax, **not a standard directly executable policy language**. Real systems must distinguish which attributes come from an identity provider, an authoritative record, a policy registry, or dedicated verification mechanisms.

A satisfied condition may be a **necessary condition**, not necessarily **sufficient** to grant access. For example, matching tenant and role still yields denial under additional restrictive rules if the ticket is labeled `RESTRICTED` or the request is `EXPORT_BULK`.

## 2. Distinguishing authentication, authorization, policy conditions, and data handling

| Concept | Question | Example | Limitation |
| --- | --- | --- | --- |
| **Authentication (AuthN)** | Who is the subject? | Verifying an employee account or service identity. | Successful login does not grant permission to read all data. |
| **Authorization (AuthZ)** | What may the subject do with which resource? | Reading an assigned ticket. | Permissions can change with context and data. |
| **Policy condition** | Which conditions must hold to grant access? | Same tenant, active assignment, valid purpose. | Conditions must rely on trusted sources and complete checks. |
| **Policy effect** | What is the rule outcome when conditions match? | ALLOW or DENY; or not applicable. | An ALLOW from one rule is not necessarily the final decision. |
| **Obligation/handling** | When permitted, which constraints must be enforced? | Return masked phone only, forbid caching, log minimal audit. | If a mandatory obligation is unfulfilled, raw data must not be exposed. |
| **Data minimization** | Should this data be processed or shared at all? | Return status instead of full profile. | Lacking read access does not imply the data should have been collected. |
| **Retention/disposition** | When to stop retaining or processing data? | Purpose ends, retention trigger and holds apply. | Do not infer retention periods from roles or sensitivity labels. |

**Important example:** an employee permitted to view delivery progress does not necessarily receive the recipient’s phone number. A partner permitted to update delivery status has no permission to fetch purchase history. A technical account permitted to run aggregations should not by default receive permission to export all original records.

## 3. Decision model: subject – resource – action – context

### Subject – the requesting principal

Attributes may include `principalRef`, principal type (human, service, workload), tenant, role, department, assignment, authentication strength, account status, elevated rights, and validity expiry. Never use client-asserted `displayName` or `email` as authorization evidence.

### Resource – the data asset

Attributes include `assetRef`, owner/tenant, record class, data category, sensitivity label, field sensitivity, workflow state, allowed purposes, retention/hold state, and business relationships. Sensitive field metadata must be verified alongside the resource; never trust caller-attached labels to widen access.

### Action – the operation

`READ_METADATA`, `READ_MASKED`, `READ_PLAINTEXT`, `CREATE`, `UPDATE`, `DELETE`, `APPROVE`, `EXPORT`, `SHARE`, `DETOKENIZE`, and `USE_FOR_ACTION` are **distinct actions**. A `READ` permission does not imply `EXPORT_BULK`, `DOWNLOAD_ATTACHMENT`, or `DETOKENIZE`.

### Context – the operational context

Includes approved `purposeRef`, active session/ticket/order, recipient, tenant binding, timestamp, step-up authentication level, environment, policy version, linked data, and risk state. Context changes rapidly; policies must consider its **freshness** and provenance.

| Component | Illustrative attributes | Trusted source |
| --- | --- | --- |
| Subject | principalRef, role, activeStatus | Identity/authorization service. |
| Subject relationship | assignedTicketRef, teamScope | Support assignment SoR. |
| Resource | ticketRef, tenantRef, status | Ticket SoR. |
| Data classification | category, label, labelRevision | Approved classification registry. |
| Action | READ_MASKED_CONTACT, EXPORT_RAW | Server-side route/action mapping. |
| Purpose | SUPPORT_CASE_RESOLUTION | Workflow/approved purpose registry. |
| Recipient | internal UI, approved vendor | Authenticated recipient registry. |
| Time and posture | serverTime, authenticationStrength | Trusted server/policy clock and auth context. |
| Lifecycle | recordStatus, activeHold, deletionStatus | SoR/retention & hold authority. |

For sensitive data, **missing attributes** are meaningful signals: requests must not be granted merely because the engine could not locate a label or assignment.

## 4. Commonly used condition groups

| Group | Example predicate | Risk if omitted |
| --- | --- | --- |
| **Identity/role** | Subject holds a permitted role and is active | Accounts outside the duty read data. |
| **Tenant isolation** | `subject.tenantRef == resource.tenantRef` | Cross-organization/customer data leakage. |
| **Ownership/assignment** | Ticket is assigned to the subject or an approved team | Reading tickets outside job scope. |
| **Purpose limitation** | Purpose is active and matches the action | Support data reused for marketing. |
| **Classification/category** | Role/action fits sensitivity level and field type | RESTRICTED content exported under INTERNAL rights. |
| **Field-level need** | Only allowlisted fields serving the task | Returning ID numbers or free text unnecessarily. |
| **Workflow state** | Order still assigned, ticket not closed | Continued contact/processing outside task. |
| **Recipient/channel** | Approved recipient and channel | Sending raw data to wrong partner or environment. |
| **Time-bound grant** | Grant still valid at `trustedNow` | Temporary rights persisting indefinitely. |
| **Authentication strength** | Sensitive actions require appropriate step-up | Weak-session account runs privileged export. |
| **Environment/risk** | Action permitted from suitable workload/device and context | Dev/test or uncontrolled endpoints pull production PII. |
| **Retention/disposition** | Data not restricted from use/deleted per policy | Viewing or restoring data no longer permitted for use. |

Every signal does not belong in every rule. Conditions must be **proportional to the task and risk**, while avoiding collecting extra employee/user data solely to feed an unnecessary policy.

## 5. How RBAC, ABAC, and ReBAC work together

**RBAC (Role-Based Access Control)** evaluates permissions via roles. **ABAC (Attribute-Based Access Control)** uses subject, resource, action, and environment attributes. **ReBAC (Relationship-Based Access Control)** evaluates relationships such as “assigned to ticket,” “is owner,” or “member of authorized team.”

| Model | Example | Strengths | Limitations if used alone |
| --- | --- | --- | --- |
| **RBAC** | `SUPPORT_AGENT` has `READ_TICKET` | Easy to manage baseline permissions. | All agents easily treated as able to read all tickets. |
| **ABAC** | Read only if role, tenant, label, and purpose are valid | Constrains by data/context. | Wrong, stale, or untrusted attributes yield wrong decisions. |
| **ReBAC** | Only the ticket assignee can read that ticket | Captures real business relationships. | Assignment relationships must be updated and revoked promptly. |
| **Combined** | Role + assignment + tenant + purpose + sensitivity + action | Grants exact scope needed. | Requires conflict resolution, caching, and testing design. |

### Combined example

~~~text
READ_TICKET:
    subject.role IN {SUPPORT_AGENT, SUPPORT_LEAD}
AND subject.accountState == ACTIVE
AND subject.tenantRef == ticket.tenantRef
AND (
      ticket.assigneeRef == subject.principalRef
   OR trustedTeamScope.allows(subject, ticket)
)
AND context.purposeRef == SUPPORT_CASE_RESOLUTION
AND ticket.lifecycleState permits support processing
AND classificationHandlingPolicy.allows(
      subject, READ_TICKET, ticket.sensitivity
)
~~~

**Team leads must not automatically bypass all constraints.** A supervisor may read tickets within team scope for management purposes, yet tenant-wide expansion or viewing sensitive files requires explicit rules/approvals.

## 6. Relationship between condition, rule, policy, and final decision

A **Condition** is part of a **rule**. A **policy** comprises multiple rules, combination logic, version metadata, and optionally obligations. The final outcome is produced after evaluating all applicable rules under an approved combining algorithm.

~~~text
Policy: SUPPORT_CONTACT_ACCESS@3
  Rule A: DENY when subject inactive
  Rule B: DENY when cross-tenant
  Rule C: DENY when token/record is revoked or restricted
  Rule D: ALLOW READ_MASKED when ticket is assigned and purpose matches
  Rule E: ALLOW REVEAL_CONTACT with special grant and step-up
  Obligations: projection, masked response, metadata-only audit

Final decision = combine(applicable rule effects, current attributes)
~~~

Not all policy engines use the same result types or combining logic. A safe practical model may distinguish:

- **PERMIT/ALLOW:** action permitted with specific obligations.
- **DENY:** an applicable rule denies or a safety condition is unmet.
- **NOT_APPLICABLE:** policy/rule does not match request scope; never an automatic ALLOW.
- **INDETERMINATE/UNKNOWN:** cannot decide reliably due to missing/stale attributes, policy errors, or system failure.

**Default deny when no valid permit decision exists.** In sensitive data flows, if the policy engine cannot reach current label/assignment sources, that must never suffice to return plaintext.

## 7. PDP, PEP, PIP, and PAP in access architecture

A common separation of responsibilities:

| Component | Role |
| --- | --- |
| **PAP – Policy Administration Point** | Governs, reviews, and versions policies. |
| **PIP – Policy Information Point** | Supplies trusted attributes of subject, resource, and context. |
| **PDP – Policy Decision Point** | Computes decisions from policies and verified attributes. |
| **PEP – Policy Enforcement Point** | Blocks or enforces actions post-decision; applies filtering/obligations. |
| **Audit/monitoring** | Records outcome, reason, `policyRef`, and minimal evidence. |

~~~mermaid
flowchart TD
    U["User / service principal"] --> API["API / worker / export endpoint (PEP)"]
    API --> PDP["Policy Decision Point"]
    PAP["Policy registry, approval, version (PAP)"] --> PDP
    ID["Identity + relationship + tenant registry (PIP)"] --> PDP
    DATA["SoR + classification + retention state (PIP)"] --> PDP
    PURPOSE["Approved purposes + recipient registry (PIP)"] --> PDP
    PDP --> RESULT{"PERMIT, DENY, UNKNOWN?"}
    RESULT -->|DENY/UNKNOWN| STOP["Do not return data; audit metadata"]
    RESULT -->|PERMIT + obligations| API
    API --> CHECK["Row/field projection, masking, action-specific checks"]
    CHECK --> ACCESS["Read/return minimal data or execute task"]
    ACCESS --> AUDIT["Audit policyRef, decision and outcome"]
~~~

Conceptual diagram; in real deployments, the PEP must **intercept before sensitive data leaves the protection boundary**. When retrieving multiple records, rows may need secure filtering at the database or query layer using verified conditions rather than loading entire raw tables into the application and filtering afterward.

**PEPs can appear at many points:** HTTP APIs, database RLS, message consumers, file downloads, export jobs, tokenization gateways, analytics serving, search queries, and AI tool invocations. Placing a PEP solely in the UI does not prevent direct API access.

## 8. Policy combining, deny precedence, and UNKNOWN

With multiple rules, explicitly specify **which rule takes precedence and how conflicts resolve**.

| Case | Suggested decision for sensitive data | Reason |
| --- | --- | --- |
| Role gives ALLOW, cross-tenant gives DENY | DENY | Tenant isolation is a mandatory guardrail. |
| ALLOW ticket read, DENY raw export | PERMIT READ, DENY EXPORT | Permissions depend on the action. |
| No rule matches | DENY by default | Lack of a grant is not an implicit grant. |
| Missing label or field category | UNKNOWN → do not disclose data | Never assume the least sensitive tier. |
| Assignment just revoked | Deny new reads if permission ended | Context changes over time. |
| Policy v2 and v3 differ | Use only verified active version for action | Avoid falling back to broader older rules. |
| Policy engine timeout | Do not auto-ALLOW to meet SLA | Choose fail-safe and proper incident handling. |
| Approved break-glass | Scoped grant only, with audit/review and expiry | Do not drop tenant/resource/retention guardrails arbitrarily. |

### Deny-overrides and scoped privileges

**Deny-overrides** is one combining strategy: applicable denies win over allows. However, never assume every framework defaults to deny-overrides; configure accurately, review rule ordering, and test conflicts.

If an organization supports break-glass for incidents, it must be a **monitored special workflow** with justification, scope, approver, expiration, and alerts. Never edit a global DENY rule into `ALLOW_ALL` simply to work around a short-term incident.

## 9. Attribute sources must be trusted

**A predicate is only as good as the accuracy and freshness of its inputs.** Client information can express request intent, not grant permissions.

| Attribute | Do not trust directly | Appropriate source/check |
| --- | --- | --- |
| `tenantRef` | Query string or arbitrary client header | Tenant binding of authenticated principal and resource SoR. |
| `role` | JSON `role=ADMIN` or UI flag | Verified identity/role authority. |
| `purposeRef` | Client sends `MARKETING_APPROVED` | Purpose registry and approved workflow. |
| `assigneeRef` | Client claims “this ticket is mine” | Assignment SoR. |
| `dataLabel` | Client asserts `PUBLIC` | Active classification decision/label registry. |
| `contactTokenScope` | Token prefix or client-generated string | Token vault/server-side metadata. |
| `consent/choice status` | Unverified checkbox or stale cache | Authoritative choice/consent store. |
| `recordStatus` | Status in an outdated replica | SoR or projection with verified freshness. |
| `trustedNow` | Timestamp in the request | Trusted clock of server/policy service. |
| `recipient` | Email or `partnerId` asserted by sender | Authenticated recipient registry and destination allowlist. |

**Trusted inputs do not mean inputs can never be wrong.** Policies need versions, reconciliation, correction propagation, and freshness signals. If the assignment SoR is unavailable, pause privileged access rather than relying on an unverified cache.

## 10. Policy conditions and classified data

Classification is a resource attribute, while authorization decides the action. A **sensitivity label does not automatically determine which role may access it** without purpose, resource ownership, and action.

| Resource/field | Example need | Condition/handling to evaluate |
| --- | --- | --- |
| Order status / INTERNAL | Support checking progress | Same tenant, assigned case, `READ_STATUS` allowed. |
| Contact phone / CONFIDENTIAL | Sending delivery notifications | `PURPOSE=DELIVERY_CONTACT`, relay/action API instead of full phone when possible. |
| ID document / RESTRICTED | Verifying a special request | Specific grant, verified need, approved reviewer, no bulk export. |
| Support free text / content-based sensitivity | Resolving ticket | Assigned case, field filtering, no sending to analytics without purpose. |
| Auth secret / RESTRICTED | Used via trusted subsystem | Never return secrets to UI/logs; very narrow technical privilege. |
| Aggregate KPI / INTERNAL | Operational monitoring | Dashboard role, data disclosure policy, and approved filters. |
| Attachment past purpose | No remaining processing need | Disposition/hold state, restricted use, and lifecycle workflow. |

### Unknown classification

If a file’s contents are unclassified, OCR fails, or a consumer does not recognize the active `labelVocabularyRef`, never convert it to PUBLIC and allow export. Use **PENDING_CLASSIFICATION, RESTRICTED_PENDING_REVIEW, or DENY per policy**, with an owner and handling workflow.

**Label versions, handling policies, and assignment revisions** can differ. Policy v4 may impose stricter rules on a record upgraded yesterday; consumers must not keep reading under an old label revision after policy validly changes.

## 11. Purpose limitation as an authorization condition

**`PurposeRef` is not a decorative API string.** It must represent an approved purpose tied to the workflow, resource, and actor.

For example, the same contact information may serve:

| Purpose | Needed task | Preferred permission |
| --- | --- | --- |
| `DELIVERY_CONTACT` | Contact recipient about active shipment | `USE_CONTACT_RELAY` for assigned order. |
| `SUPPORT_CASE_RESOLUTION` | Reply to assigned support request | `READ_MASKED` or controlled `REVEAL` when necessary. |
| `ORDER_RECONCILIATION` | Reconcile transaction state | Read order status/amount per scope; no phone needed by default. |
| `OPERATIONAL_REPORTING` | Count orders/tickets | Aggregate endpoint, no raw contacts. |
| `MARKETING_CAMPAIGN` | Outreach under applicable basis/conditions | Dedicated purpose policy; do not reuse `DELIVERY` token as grant. |
| `INCIDENT_INVESTIGATION` | Justified investigation | Scoped time-limited grant and separate audit, no blanket access. |

### The reuse problem

A service receiving data for delivery must not also call an analytics API to build marketing profiles simply because it is the same company. **A new purpose must be assessed and approved**, covering needed categories/fields, recipients, retention, and applicable legal conditions.

Do not confuse **business purpose** with **lawful basis**. They are related but not synonymous; specific legal conditions must be determined by an authorized function under the applicable framework.

## 12. Field-level conditions and response projection

Permission to read a resource does not mean permission to read **every field**. A policy response may allow only a field subset along with masking obligations.

### Example full entity that should not be returned

~~~json
{
  "ticketRef": "T-204",
  "orderRef": "ORD-12",
  "status": "OPEN",
  "customerName": "Nguyen A",
  "contactPhone": "+84xxxxxxxxx",
  "identityDocument": "<du-lieu-giay-to>",
  "customerMessage": "<noi-dung-ticket>",
  "paymentDetails": "<du-lieu-thanh-toan>"
}
~~~

An API for an agent viewing progress only might return:

~~~json
{
  "ticketRef": "T-204",
  "orderRef": "ORD-12",
  "status": "OPEN",
  "contact": {
    "display": "***-***-12",
    "canUseRelay": true,
    "canRevealPlaintext": false
  }
}
~~~

This is illustrative data. **Masking must execute on the server or within a trusted zone before the response leaves the PEP**—do not send full phone numbers in JSON and hide them with CSS. `canRevealPlaintext=false` is also only a UI hint; the REVEAL endpoint must re-check permissions on execution.

### Projection options

| Permission | Output | When |
| --- | --- | --- |
| `READ_STATUS` | `ticketRef`, `status`, `category` | Only progress confirmation needed. |
| `READ_MASKED_CONTACT` | Partially masked display | Support distinguishes contact channel without full number. |
| `USE_CONTACT_RELAY` | Send-task status, no raw number | Sending notifications for the exact purpose. |
| `READ_PLAINTEXT_CONTACT` | Full value with constraints | Only when an approved task genuinely requires it. |
| `READ_RESTRICTED_ATTACHMENT` | Stream file under separate permission | Assigned case/reviewer, no bulk download. |
| `EXPORT_AGGREGATE` | Approved metric groups only | Operational reporting. |

**Allow fields via an allowlist** rather than returning a default DTO and trying to strip a few sensitive fields. When the source schema adds a new field, an allowlist prevents accidentally exposing it to consumers.

## 13. Row-level conditions and tenant isolation

Multi-tenant systems must ensure **no cross-tenant resource viewing** even if an ID is guessed. This vulnerability class is commonly called **Broken Object Level Authorization (BOLA/IDOR)**.

### Dangerous scenario

~~~text
GET /tickets/T-204
Authorization: Bearer <valid-session>

Bad rule:
  "User is authenticated" -> ALLOW

Required checks:
  principal active and entitled to support access
  ticket belongs to principal's authorized tenant
  ticket is within assigned cases/team scope
  purpose/action/label permit access
  response fields are projected and masked appropriately
~~~

**Permission to query a list does not imply permission to view details of any ID.** Row scope must apply uniformly across LIST, GET BY ID, SEARCH, attachment downloads, relation traversals, exports, webhooks, and background jobs.

### When filtering data in the database

In some architectures, database row-level security (RLS) or views can help prevent cross-tenant access. Yet **RLS is only one layer**: ensure appropriate database roles, avoid superuser/table owners with unintended bypasses, never trust arbitrary user-supplied `tenantId`, and keep field projection/authorization in the proper place.

Never pull all raw rows into the application and filter them in a loop if reading those rows already creates unnecessary sensitive data exposure.

## 14. Action-specific conditions: read differs from reveal, export, share, and delete

| Action | Additional conditions beyond baseline permissions |
| --- | --- |
| **READ_METADATA** | Valid object and permitted metadata display. |
| **READ_CONTENT** | Matching assignment, purpose, label, and field scope. |
| **REVEAL_PLAINTEXT** | Demonstrable need, narrow grant, step-up when policy requires. |
| **DETOKENIZE** | Token scope, tenant, recipient, purpose, and special permission. |
| **EXPORT_BULK** | Separate approval, row/field allowlist, volume limits, and recipient. |
| **SHARE_TO_PARTNER** | Third-party scope, approved destination, version, and time bound. |
| **UPDATE_RECORD** | Field-level edit rights, workflow state, concurrency, and SoR authority. |
| **DELETE_OR_DISPOSE** | Execution rights, retention rules, triggers, holds, and all-purpose status. |
| **RESTORE_FROM_BACKUP** | Restore rights and reconciliation with latest corrections/revocations/deletions. |
| **RUN_AGGREGATION** | Approved sources/metrics/periods only, producing aggregate outputs. |
| **USE_AI_TOOL** | Tool/action, prompt/input allowlist, purpose, and destination. |

### DELETE permission must differ from a deletion request

A user may have permission to **submit a data handling request**, which does not mean the frontend may run SQL DELETE or alter retention triggers. Verifying requests, retention obligations, holds, and executing disposition require dedicated workflows and authorized principals.

**Never use access conditions as a tool to evade obligations.** For example, denying user read access may be required for security, yet it does not resolve valid correction/deletion requests or transparency obligations in the applicable context.

## 15. Dynamic conditions: timing, step-up authentication, and workflow state

Conditions that change over time should be evaluated as close to the action as possible.

### Time-bound access

Grants can have trusted `effectiveFrom` and `expiresAt`; never let clients extend expiration or rely solely on device timestamps. Emergency access needs clear expirations and owners.

### Workflow state

Carrier A may view delivery details only for orders **currently assigned to Carrier A**. When the assignment moves to Carrier B, stale permissions remaining in A’s cache must not let A view new data. Eventual consistency must be paired with authoritative checks on sensitive actions.

### Authentication strength

An action like `REVEAL_ID_DOCUMENT` may require step-up authentication/MFA or a sufficiently fresh session per risk policy. However, MFA **does not replace** need-to-know, tenant, and case assignment.

### Network, device, and location context

IP, device, or region can be risk signals, but consider reliability, VPNs/proxies, roaming, and inaccuracies. Never apply a rule “matching IP address = definitely safe”; never collect unnecessary granular location data merely to build a simple policy.

### Time of evaluation

A long request or export job may start while permissions are valid and finish after the grant is revoked. High-impact operations need **revalidation at sensitive points**, version/lease checks, or proper revocation mechanisms rather than relying solely on a decision cached at request start.

## 16. Handling stale attributes and authorization caching

**An ALLOW decision valid at time T is not an eternal ALLOW.** Roles, assignments, labels, purposes, and token scopes change.

| Attribute | Stale failure mode | Mitigation |
| --- | --- | --- |
| Assignment | Ticket reassigned to someone else | Event invalidation, revision checks, or SoR fetch. |
| Role/account status | Employee locked/revoked | Token/session revocation and grant checks. |
| Sensitivity | File upgraded to RESTRICTED | Never cache low-tier handling past label revision. |
| Purpose | Workflow ended | Reject new uses outside active purposes. |
| Partner relationship | Contract or grant revoked | Revoke credentials, recipient bindings, and revalidate. |
| Legal/retention state | Record restricted or dispositioned | Never use cache to re-read blocked data. |
| Source revision | Copy holds stale values | Reconciliation/deny when evidence is insufficient. |

### Cache keys and TTL

When caching policy decisions, keys must include **principal, action, resource, tenant, field scope, purpose, policy version, and key volatile attributes**; never cache ALLOW by role alone. TTL is a time bound, **not a guarantee permissions did not change before expiry**.

For high-sensitivity resources or rapidly changing permissions, consider direct SoR checks, invalidation, or narrow-scope short-lived tokens. Choose fallbacks by risk; never fail-open just because PDP/PIP briefly blips.

## 17. Versioned policy conditions with clear metadata

The YAML below is a **teaching model**, not a mandatory configuration language or a specific policy engine format. It has effect only when the policy registry, attributes, and PEP are verified.

~~~yaml
accessPolicy:
  policyId: SUPPORT_SCOPED_DATA_ACCESS
  version: "3.0"
  ownerRole: security_access_governance
  businessOwnerRole: support_data_owner
  approvalState: APPROVED
  labelVocabularyRef: DATA_LABELS@2.0
  handlingPolicyRef: SENSITIVE_DATA_HANDLING@4.1
  defaultEffect: DENY
  unknownAttributeEffect: DENY_AND_REVIEW
  combiningAlgorithm: DENY_OVERRIDES

  trustedAttributeSources:
    subjectIdentity: identity-service
    roleAndGrant: authorization-service
    ticketAssignment: support-service
    resourceTenant: support-service
    classification: classification-registry
    purpose: approved-purpose-registry
    retentionState: retention-registry

  guards:
    - id: DENY_INACTIVE_PRINCIPAL
      effect: DENY
      when:
        subjectAccountStateNot: ACTIVE
    - id: DENY_CROSS_TENANT
      effect: DENY
      when:
        sameTrustedTenant: false
    - id: DENY_EXPIRED_OR_RESTRICTED_RESOURCE
      effect: DENY
      when:
        resourceUseStateIn: [REVOKED, DISPOSITION_PENDING, RESTRICTED]

  grants:
    - id: READ_ASSIGNED_TICKET
      effect: PERMIT
      actions: [READ_TICKET_STATUS, READ_TICKET_CONTENT]
      roles: [SUPPORT_AGENT, SUPPORT_LEAD]
      requireTrustedAssignment: true
      requireSameTenant: true
      purposes: [SUPPORT_CASE_RESOLUTION]
      allowedRecordStates: [OPEN, PENDING_CUSTOMER]
      fieldProjectionRef: SUPPORT_TICKET_SAFE_VIEW
      maxSensitivityPolicyRef: SUPPORT_CONTENT_LABEL_POLICY
      obligations: [METADATA_AUDIT, SERVER_SIDE_PROJECTION]

    - id: USE_APPROVED_CONTACT_RELAY
      effect: PERMIT
      actions: [USE_CONTACT_RELAY]
      roles: [SUPPORT_AGENT]
      requireTrustedAssignment: true
      purposes: [SUPPORT_CASE_RESOLUTION]
      relayScopePolicyRef: CONTACT_RELAY_TICKET_SCOPE
      obligations: [DO_NOT_RETURN_PLAINTEXT, RATE_LIMIT_ACTION]

    - id: REVEAL_CONTACT_EXCEPTION
      effect: PERMIT
      actions: [REVEAL_CONTACT]
      roles: [SUPPORT_CONTACT_REVIEWER]
      requireTrustedAssignment: true
      purposes: [SUPPORT_CASE_RESOLUTION]
      requiredGrantRef: VERIFIED_CONTACT_REVEAL_GRANT
      requireStepUpAuth: true
      obligations: [JUSTIFICATION_AUDIT, NO_SHARED_CACHE]

  actionOverrides:
    - action: EXPORT_RAW
      requirePolicyRef: SUPPORT_EXPORT_SEPARATE_APPROVAL
      noImpliedPermissionFromRead: true
    - action: DISPOSE_RECORD
      requirePolicyRef: AUTHORIZED_RETENTION_DISPOSITION
      noImpliedPermissionFromEdit: true

  reviewTriggers:
    - new_sensitive_field
    - new_recipient
    - purpose_change
    - label_revision_change
    - role_or_assignment_change
    - authorization_incident
    - retention_policy_change
~~~

**Warning about guards:** identically named conditions in the example are instructional expressions and do not prove tenants are actually compared in a real system. `requireTrustedAssignment: true` works only if the backend fetches assignments from an authoritative source, binds to the exact ticket, and enforces the result at the PEP.

Policy versions and data label versions must be managed independently. A small change in a source DTO can expose a new field even while the YAML policy stays unchanged; contract tests and allowlists must catch it.

## 18. Decision results should carry obligations and minimal reasons

To let the PEP enforce properly, the PDP can return a **structured decision** instead of a generic boolean.

~~~json
{
  "decision": "PERMIT",
  "policyRef": "SUPPORT_SCOPED_DATA_ACCESS@3.0",
  "principalRef": "support-agent-17",
  "resourceRef": "ticket-T204",
  "action": "READ_TICKET_CONTENT",
  "purposeRef": "SUPPORT_CASE_RESOLUTION",
  "allowedFields": [
    "ticketRef",
    "orderRef",
    "status",
    "issueType",
    "customerMessageMasked"
  ],
  "obligations": [
    "SERVER_SIDE_PROJECTION",
    "METADATA_AUDIT",
    "NO_RAW_BODY_LOGGING"
  ],
  "attributeRevisionRefs": {
    "assignment": "rev-11",
    "classification": "rev-8"
  }
}
~~~

This is illustrative data; decision objects must not be **client-created and resent as permits**. When passing decisions between services, authenticate provenance, scope, expiry, and tamper/replay protection. Usually the PEP or trusted service holds decisions briefly within the request flow and re-evaluates when actions change.

### DENY/UNKNOWN cases

~~~json
{
  "decision": "DENY",
  "policyRef": "SUPPORT_SCOPED_DATA_ACCESS@3.0",
  "reasonCode": "ASSIGNMENT_NOT_CONFIRMED",
  "auditCategory": "AUTHORIZATION_REJECTION"
}
~~~

Responses to external users may need a **generic reason** to avoid disclosing whether a sensitive ticket in another tenant exists. Detailed `reasonCode` values belong in restricted internal audits, not returned alongside resource data by default.

## 19. Pseudocode for policy decision and enforcement

This pseudocode puts guardrails directly on the request path, separating **permission evaluation** from **enforcing allowed fields**.

~~~text
function readSupportTicket(actor, ticketRef, requestedAction):
    assertAuthenticated(actor)
    assertActionSupported(requestedAction)

    principal = trustedIdentityRegistry.getCurrentPrincipal(actor)
    if principal is null or principal.state != "ACTIVE":
        denyWithoutResourceDisclosure()

    metadata = trustedTicketSoR.getAuthorizedMetadataForDecision(ticketRef)
    if metadata is null:
        denyWithoutResourceDisclosure()

    attributes = trustedPolicyAttributes.load({
        principalRef: principal.reference,
        ticketRef: metadata.reference,
        tenantRef: metadata.tenant,
        assignmentRevision: metadata.assignmentRevision,
        labelRevision: metadata.labelRevision,
        purposeRef: trustedWorkflow.resolveApprovedPurpose(actor, ticketRef),
        action: requestedAction
    })

    if attributes.hasMissingOrUntrustedRequiredField():
        safeAudit("AUTHZ_UNKNOWN", principal.reference, metadata.reference)
        denyWithoutResourceDisclosure()

    decision = trustedPolicyEngine.evaluate(
        policyRef = "SUPPORT_SCOPED_DATA_ACCESS@3.0",
        subject = principal,
        resource = metadata,
        action = requestedAction,
        context = attributes
    )

    if decision.effect != "PERMIT":
        safeAudit("AUTHZ_DENY", principal.reference, metadata.reference)
        denyWithoutResourceDisclosure()

    if not trustedPolicyEnforcer.canSatisfyAllMandatoryObligations(decision):
        denyWithoutResourceDisclosure()

    current = trustedTicketSoR.getRecordWithExpectedPolicyContext(
        ticketRef,
        expectedRevision = metadata.sourceRevision,
        expectedAssignmentRevision = attributes.assignmentRevision
    )
    if current is null:
        return recheckPolicyOrDeny()

    projected = trustedProjection.allowlisted(
        current, decision.allowedFields
    )
    safeResult = trustedMasking.applyMandatoryObligations(
        projected, decision.obligations
    )
    safeAuditMetadataOnly(
        actor = principal.reference,
        resource = metadata.reference,
        action = requestedAction,
        decisionRef = decision.reference,
        policyRef = decision.policyRef,
        outcome = "PERMIT_ENFORCED"
    )
    return safeResult
~~~

### Why include the `expectedRevision` step?

Assignments, labels, or resource states can change between PDP evaluation and PEP data read. Checking revisions (or an equivalent consistency mechanism) helps reduce **time-of-check to time-of-use (TOCTOU)**. Depending on risk, transactions, revalidation, short-lived leases, or direct action-time checks may be needed.

Never **return raw data to the frontend and mask afterward**, or run masked obligations after data has already been logged. When **mandatory obligations fail**, PERMIT must never be treated as permission to disclose the full record.

## 20. SQL Row-Level Security example and limitations

A database layer can enforce tenant/row bounds to reduce the risk of accidental application queries. PostgreSQL example:

~~~sql
-- Educational example; session/transaction context must be set from
-- authenticated server identity and use a DB role without RLS bypass.
CREATE TABLE support_ticket (
    ticket_ref  text PRIMARY KEY,
    tenant_ref  text NOT NULL,
    assignee_ref text NOT NULL,
    status      text NOT NULL,
    issue_type  text NOT NULL,
    message     text
);

ALTER TABLE support_ticket ENABLE ROW LEVEL SECURITY;
ALTER TABLE support_ticket FORCE ROW LEVEL SECURITY;

CREATE POLICY support_scoped_select
ON support_ticket
FOR SELECT
USING (
    tenant_ref = current_setting('app.trusted_tenant', true)
    AND assignee_ref = current_setting('app.trusted_principal', true)
);

-- App must pass trusted context per transaction, not from
-- client-supplied tenantRef/assigneeRef.
~~~

### Important warnings

- Session settings are not a security boundary if **clients or database users can set the values the policy trusts**. The application must control context, pool isolation, roles, and SQL execution; never grant direct DB access to untrusted callers.
- Superusers and roles with **`BYPASSRLS`** can bypass RLS; owner behavior and `FORCE RLS` must be understood accurately.
- RLS here evaluates only tenant + assignee; **purpose, sensitivity, field projection, exports, and policy decisions** still require additional mechanisms. Never treat this example as complete for RESTRICTED data.
- With connection pools, prevent a previous request’s tenant context from lingering into the next session. Where feasible, use **transaction-scoped context** set by a trusted server.
- Database views, stored procedures, ORMs, replicas, search indexes, and analytics exports may represent alternate access paths needing review.

The goal is **defense in depth**, not replacing all policy conditions with a context-blind SQL query.

## 21. Policy obligations: conditional grants paired with requirements

Beyond deciding PERMIT/DENY, some operations are permitted **only when the PEP fulfills all obligations**.

| Obligation | Goal | Evidence needed |
| --- | --- | --- |
| **SERVER_SIDE_MASKING** | Keep plaintext from consumers that do not need it | Response and network tests. |
| **FIELD_ALLOWLIST** | Return only attributes serving the purpose | Schema/projection tests and drift reviews. |
| **ROW_FILTER** | Return only authorized resources | Cross-tenant and cross-assignment tests. |
| **METADATA_ONLY_AUDIT** | Leave a trace without duplicating PII | Log/trace inspection. |
| **NO_SHARED_CACHE** | Avoid storing sensitive data in broad caches | Cache configs and tests. |
| **STEP_UP_VERIFIED** | Ensure authentication assurance for privileged actions | Auth context checks. |
| **RATE_LIMIT_ACTION** | Curb abuse of reveal/relay | API enforcement, alerts. |
| **EXPIRING_EXPORT** | Limit download window or receipt permissions | Link lifecycle, export registry. |
| **APPROVED_DESTINATION_ONLY** | Share only with the right recipient | Egress allowlists and identity checks. |
| **RETENTION_HANDLING** | Respect derived copy lifecycles | TTL, cleanup, and reconciliation. |

**Obligations are not “best-effort” footnotes.** If mandatory masking cannot be applied, the request must be blocked or routed to a safe alternative, never returning full data.

### Pre-conditions and post-conditions

For example, **pre-condition**: agent is assigned and purpose remains valid. **Execution obligation**: return masked phone only. **Post-condition**: audit metadata and verifiable export expiry. Do not treat a failed post-condition as trivial; for some actions, design appropriate transactions, rollbacks, or compensations.

## 22. Policy conditions for APIs, queues, caches, exports, and search

A policy enforced at a REST endpoint yet skipped in a background pipeline still leaves an out-of-scope access path.

| Channel | Conditions to apply | Common mistake |
| --- | --- | --- |
| **GET/LIST API** | Principal, tenant, object, action, purpose, and field allowlist | GET by ID skips assignment. |
| **GraphQL** | Check permissions on roots, relations, and relevant fields | Nested resolvers indirectly leak sensitive fields. |
| **Search** | Row scope, labels, current ACLs, and snippet masking | Index retains stale permissions/labels. |
| **Export jobs** | Separate policies for bulk export, recipients, and retention | Using READ rights to dump the entire database. |
| **Webhooks/events** | Recipient/purpose, payload schema, current grants | Publishing full entities to subscribers that do not need them. |
| **Message consumers** | Workload identity, action, validity window, revalidation | Retried message after revocation still emits raw data. |
| **Caches** | Partitioned by tenant/principal/scope, TTL/invalidation | Serving cached ALLOW or data across tenants. |
| **Token vault** | Scope, tenant, purpose, and detokenize permission | Anyone holding a token can read plaintext. |
| **File downloads** | Per attachment, label, and link expiry | Pre-signed URLs live too long; files logged/replayed. |
| **AI tools/RAG** | Tool invocation and retrieval ACLs, field scope | Retrieval returns documents unauthorized for the user. |
| **Analytics/dashboards** | Aggregate disclosure, filters, recipients | Self-service BI reads raw data via direct connections. |

**Evaluating both at event publish time and at consumer execution time** may be necessary. An event valid at publish time whose purpose or grant expired before retry must not automatically continue sensitive actions.

## 23. Third-party scope and policy conditions

In third-party data sharing, the subject may be a **partner’s service identity**, not an employee. Conditions must bind the **authenticated partner** to the matching sources, orders, actions, fields, and agreements.

### Example

~~~text
Partner carrier-A requests READ_DELIVERY_CONTACT:

Required:
  principal is active approved carrier-A workload
  delivery is currently assigned to carrier-A
  delivery tenant and contract match trusted records
  purpose == DELIVERY_FULFILLMENT
  action permits USE_CONTACT_RELAY
  request is within approved time and recipient scope
  no revoked/expired grant or invalid source policy
  no bulk raw contact export implied

Result:
  execute approved relay action, do not return raw phone
~~~

A subcontractor of `carrier-A` **does not automatically inherit all permissions** of `carrier-A`. When onward transfers are permitted, review subprocessors, recipients, processing regions where relevant, field types, retention, and copy deletion capabilities under applicable obligations.

**TLS encryption, NDAs, or processing agreements** are important safeguards yet insufficient to permit sharing beyond purpose. Data minimization and egress authorization remain necessary.

## 24. Retention and data-use conditions across the lifecycle

Access policies and retention policies interact but do not replace each other.

| State | Access condition | Lifecycle condition |
| --- | --- | --- |
| **ACTIVE** | Processable under active purpose and permissions | Retention rules/purposes continue applying. |
| **CLOSED_CASE** | Support permissions can usually be narrowed | Records may still require valid retention per triggers. |
| **RESTRICTED_PROCESSING** | Restrict actions per authorized decision | Do not delete data outside scope/holds automatically. |
| **DUE_FOR_REVIEW** | Do not allow broad access by default | Must evaluate obligations and eligibility. |
| **UNDER_VALID_HOLD** | Accessible only by authorized principals/scope | Blocks disposition covered by hold; creates no reuse rights. |
| **DISPOSITION_PENDING** | Restrict processing outside cleanup/verification tasks | Jobs need policies, permissions, and expected revisions. |
| **DISPOSED/REVOKED** | Must not be used as an active resource | Never resurrect via caches, replays, or restores. |

**Sensitivity labels do not determine deletion dates.** Retention triggers come from record classes, purposes, and obligations. Conversely, reaching `dueAt` does not grant operators permission to run DELETE if legal holds or other purposes remain unresolved.

### Retention worker permissions

Retention workers should hold **dedicated identities**, permitted only to select candidates, read required metadata, and execute approved actions within specific scopes. Never grant “full DB admin” merely because the job runs overnight. Before deleting, re-check triggers, holds, policy versions, source revisions, and copy-handling outcomes.

### Privacy requests are a separate workflow

Users may submit access/correction/deletion requests; the right to submit a request **differs** from permission to edit the SoR directly or delete all records. Systems must verify scope, obligations, and authorized executors under applicable rules; never tie legal/retention conditions to an arbitrary client-set flag.

## 25. Policy versioning and safe change deployment

A new rule can loosen or tighten access across thousands of resources. Changes must pass through review, staging, regression tests, and controlled rollout.

### Version types to keep separate

| Artifact | Purpose of versioning | Changes to watch |
| --- | --- | --- |
| **Access policy version** | Rules and decision-combining logic | Adding grants, changing denies, break-glass. |
| **Label vocabulary version** | Meaning of labels/categories | New sensitivity tiers or deprecated tiers. |
| **Classification assignment revision** | Current label on each asset | File upgraded in protection tier. |
| **Relationship revision** | Assignments/teams/tenants | Ticket reassigned or customer moved groups. |
| **Purpose policy version** | Approved processing purposes | Reuse or purpose termination. |
| **API/schema contract version** | Supported fields and actions | DTO adds PII fields, bulk endpoints. |
| **Retention policy version** | Triggers/holds/disposition rules | Retention or deletion rules take effect. |

**Deploy under deny-by-default for incompatibilities**, while designing appropriate availability. If a PEP does not recognize a new label or action, never silently grant permissions equivalent to `READ_PUBLIC`. Maintain compatibility matrices, canary tests, and record which version executed on each request/consumer.

### Rollback does not mean reopening old permissions

If rolling back an application to an older version that lacks new restrictions, continuing to serve under a broader policy may be unacceptable. Rollbacks must preserve **security invariants** or lock affected operations until the engine/PEP are compatible. Never treat policy rollback as a substitute for new approvals.

## 26. Auditing, decision explainability, and log minimization

An access control system must explain **why it permitted or denied** without building a repository of sensitive data in logs.

### Illustrative audit metadata

~~~json
{
  "event": "access_policy_evaluated",
  "principalRef": "support-agent-17",
  "resourceRef": "ticket-T204",
  "action": "READ_TICKET_CONTENT",
  "purposeRef": "SUPPORT_CASE_RESOLUTION",
  "policyRef": "SUPPORT_SCOPED_DATA_ACCESS@3.0",
  "labelRevisionRef": "rev-8",
  "assignmentRevisionRef": "rev-11",
  "decision": "DENY",
  "reasonCode": "RESTRICTED_FIELD_SCOPE",
  "correlationRef": "req-331"
}
~~~

Never log raw contacts, file contents, secrets, request bodies, or detokenization outputs just to prove policies ran. **Even `resourceRef` and `actorRef` remain linkable**, requiring audit permissions, retention, and export limits.

### Two types of explanations

- **Internal audit:** includes reason codes, policy versions, and verification evidence for authorized investigators.
- **External/user response:** returns only information needed for UX or valid requests, avoiding revealing that a sensitive record in another tenant exists.

Logs should reflect **both decisions and enforcement outcomes**. A PDP returning PERMIT while the PEP fails to mask is a serious incident; never log `SUCCESS` if obligations failed or export files were mishandled.

## 27. Matrix-based policy condition test suite

| Scenario | Expected result |
| --- | --- |
| Valid logged-in employee not assigned to ticket | DENY `READ_CONTENT`; do not disclose contents. |
| Same role in a different tenant | DENY across LIST/GET/SEARCH/attachments/exports. |
| Agent assigned to ticket in right tenant, valid support purpose | PERMIT exact field scope; apply masking. |
| Agent requests `EXPORT_RAW` citing existing READ | DENY if separate export grant is missing. |
| UI hides field while API returns plaintext | Test fails; requires server-side projection. |
| Assignment revoked after token issuance | New requests cannot read under stale rights. |
| File label upgraded from INTERNAL to RESTRICTED | PEP stops using lower-tier handling policy. |
| Classification/assignment unreachable | Never return sensitive data; UNKNOWN handled safely. |
| Client changes `purposeRef` to `MARKETING_APPROVED` | Does not widen rights unless registry/workflow approves. |
| Client spoofs `tenantId` in headers/query | Cannot view other tenants’ records. |
| Contact relay token used for unrelated order | DENY by scope/resource; do not treat token like a password. |
| Partner A supplies Partner B’s `deliveryRef` | Receives no data; does not leak existence. |
| Step-up authentication missing when requesting document reveal | DENY or prompt additional verification per policy. |
| PDP timeout | Never fail-open on sensitive data. |
| Masking obligation fails | Never return raw data; outcome safely audited. |
| Policy v3 deployed while consumer runs v2 | Compatibility gate or deny unsupported actions. |
| New PII field appears in DTO | Does not leak into allowlisted responses. |
| Search index ACL unrefreshed | Cannot bypass current authorization. |
| Queue retries after grant/order expires | Consumer revalidates and emits no out-of-scope data. |
| Grant revoked mid-bulk export | Stop/recheck strategy enforced; old approval not eternal. |
| Retention `dueAt` reached while hold active | Does not execute out-of-scope deletion. |
| DISPOSED record restored from old backup | Never treated as ACTIVE before reconciliation. |
| Break-glass used inside vs. outside valid conditions | Scope, approver, expiry, and audit enforced; out-of-scope blocked. |
| GraphQL relation returns customer object | Nested resolvers do not leak fields. |
| BI role allowed to read aggregates | Cannot open direct connections to download raw PII. |
| Test/sandbox data | Synthetic or approved test rights/labels; no auto-copied production. |

### Creating meaningful test fixtures

Do not test only one happy path. Build **contrast pairs** differing by a single attribute: same tenant vs. cross-tenant; assigned vs. unassigned; active vs. expired grant; confidential vs. restricted; valid purpose vs. missing purpose; raw export vs. masked read; current revision vs. stale revision.

Tests must pass through **real enforcement points**, including database/query layers, APIs, and export channels—not merely unit-testing an `isAllowed()` helper before data is returned.

## 28. Metrics for access control and minimization

| Metric | What it reflects | Signals requiring investigation |
| --- | --- | --- |
| **Policy coverage** | Share of assets/actions with approved policies and active PEPs | New endpoints lacking policies. |
| **Unknown decision rate** | Rate of missing/stale required attributes | Spikes from PIP errors or incomplete data maps. |
| **Cross-tenant denials** | Requests blocked for wrong tenant | BOLA attempts or client bugs. |
| **Assignment mismatch denials** | Requests outside assigned relationships | Queries/UIs fetching wrong cases or misuse. |
| **Sensitive plaintext readers** | Humans/services actually permitted to fetch raw data | Growth despite unchanged business needs. |
| **Reveal/detokenize events** | Volume of privileged operations by purpose | Unusual spikes or off-hours/off-case activity. |
| **Obligation compliance** | How many PERMITs were masked/filtered properly | PEP failures or bypasses. |
| **Policy version drift** | Consumers/PEPs running non-approved policy versions | Unsynchronized rollouts/rollbacks. |
| **Revocation effectiveness** | Whether revoked rights take effect across read points | Caches/long-running exports remaining active. |
| **Field exposure trend** | Sensitive fields leaving trust boundaries | DTO/schema changes leaking new fields. |
| **Third-party scope violations** | Egress wrong on recipient/purpose/field/row | Missing contract filtering. |
| **Audit safety** | Whether logs store unneeded payloads/sensitive info | Debug mode leaking PII. |
| **Copy/access alignment** | Copies sharing needed labels/permissions/retention | Search/indexes/tests/backups omitted. |

**DENY counts alone are not a quality metric.** A system can have very few DENYs simply because roles were granted too broadly; in that case, plaintext reader counts, field exposure, and scope-bypass ability are the telling evidence.

## 29. Scenario exercise: support ticket viewing policy

An e-commerce platform has:

~~~text
support-service:
  ticketRef, tenantRef, assigneeRef, status, issueType
  customerMessage, contactPhone, attachmentRefs, dataLabel

identity-service:
  principalRef, tenantRef, role, accountState, authStrength

order-service:
  orderRef, assignedCarrierRef, deliveryStatus

policy-registry:
  roles and grants, purpose registry, label vocabulary

other-channels:
  support UI, search index, CSV export, AI summarization tool
  notification queue, external carrier portal, backup/test

observed-issues:
  - SUPPORT_AGENT role currently can GET any ticket in the tenant
  - UI masks phone but backend JSON still returns plaintext
  - GET /tickets/{id} does not check assigneeRef
  - export endpoint reuses the READ_TICKET role
  - cache stores PERMIT for 30 minutes without assignment revision
  - document labels can change after OCR review
  - vendor AI receives full ticket object for summaries
  - support leads sometimes need exceptional reveal
~~~

Business requirements: assigned agents need to handle tickets effectively; team leads can assist within approved scope; delivery partners need only info on active assigned orders; analytics needs weekly ticket-type counts; the AI summarizer should receive only approved content. Security objective: **never grant raw access beyond purpose while preserving the ability to complete business tasks**.

### Tasks

1. Build a **subject–resource–action–context matrix** for agents, leads, carriers, and analytics.
2. Define conditions combining **role, tenant, assignment, purpose, label, workflow state, and action**.
3. Separate **READ_STATUS, READ_MASKED, REVEAL_CONTACT, DETOKENIZE, EXPORT_RAW, SHARE_PARTNER** permissions.
4. Design PDP/PEP/PIP/PAP and identify enforcement points for API, search, CSV, queues, and AI tools.
5. Specify decisions for **UNKNOWN classification**, stale assignments, or incompatible policy versions.
6. Design **response projection, masking, relay**, and a time-bound reveal exception mechanism.
7. Handle revocation during long-running requests/exports and re-check before sensitive actions.
8. Build a **test matrix**, audit fields, and metrics proving plaintext access actually decreased.

### Guided solution

**Question 1 – Scope matrix.** Agents require role, same tenant, assigned ticket, and support purpose; leads view team/case scope after policy checks. Carriers handle only assigned `deliveryRef`s and never view support messages. Analytics defaults to approved aggregates instead of raw data; AI tools use input allowlists and approved recipients per purpose.

**Question 2 – Policy conditions.** `READ_TICKET_CONTENT` can require an `ACTIVE` authenticated principal, fitting role, matching tenant and assignment, supported ticket status, valid purpose, and handleable sensitivity. `READ_RESTRICTED_ATTACHMENT` requires separate controls; unknown labels or missing assignments must not allow full content.

**Question 3 – Action split.** `READ_STATUS` usually returns only status and reference. `READ_MASKED` omits the original phone. `REVEAL_CONTACT` needs a dedicated grant, justification, and step-up if policy requires. `EXPORT_RAW` must not be inferred from READ; `SHARE_PARTNER` uses dedicated recipient/field/row scope.

**Question 4 – Enforcement.** PAP manages versioned policies; PIP fetches roles/assignments/labels/SoRs from trusted sources; PDP decides; PEPs at REST, search, export, notification consumers, and AI tool routes enforce obligations before data leaves trust boundaries. DB RLS can provide an extra layer.

**Question 5 – Safe fallback.** UNKNOWN labels/permissions or policy mismatches route to `DENY`/`PENDING_REVIEW` with an owner. Never reuse cached ALLOW decisions when assignments or sensitivities change. Audit `reasonRef` without recording raw tickets.

**Question 6 – Data reduction.** Return minimal fields; mask phones server-side; prefer contact relays for outbound messages. Bind reveal rights to the ticket, user, purpose, and time window; never create tenant-wide grants.

**Question 7 – Revocation.** Design event invalidation, short-lived grants, source revisions, or pre-export/download/send re-checks. Never use step-up auth as an excuse to skip tenant/assignment checks.

**Question 8 – Verification.** Test cross-tenant, guessed `ticketId`, wrong assignee, policy label upgrades, stale caches, bulk exports, hidden JSON phones, nested GraphQL fields, search indexes, and queue retries. Measure plaintext reader counts, PII fields leaving services, reveal/detokenize counts, and obligation compliance rates.

## 30. Common mistakes

| Mistake | Why it is insufficient or risky | How to improve |
| --- | --- | --- |
| Logged in means resource is viewable | AuthN is not AuthZ | Verify action/resource/context on the server. |
| Holding `SUPPORT_AGENT` reads every ticket | Ignores assignment and purpose | Combine RBAC with ABAC/ReBAC. |
| Comparing `tenantId` from query string only | Tenants can be spoofed | Trusted subject/resource binding. |
| Using only CONFIDENTIAL label to grant access | Misses purpose and field needs | Evaluate role + purpose + action + label + owner. |
| READ role equals EXPORT | Bulk exports carry different risk surfaces | Action-specific permissions and approvals. |
| UI hiding phone numbers suffices | API/JS/SDK still receive plaintext | Server-side field projection/masking. |
| Unreadable tokens can be shared broadly | Tokens can be linkable or detokenized | Scoped tokens and `USE_FOR_ACTION` rights. |
| Unknown labels treated as PUBLIC | Under-classification widens access | UNKNOWN → safe deny/review. |
| PDP returning ALLOW finishes the job | PEP obligations may remain unexecuted | Enforce and audit actual outcomes. |
| Long-lived ALLOW caches by role | Assignments/revocations/labels change | Version-aware caching and live/revalidation. |
| API protected so queues/jobs need nothing | Background flows still leak raw data | PEPs on every access path. |
| Skipping object-level authz on GET by ID | IDOR/BOLA despite authentication | Row/resource authorization on every endpoint. |
| RLS always protects every user | Bypass roles and wrong session contexts occur | Check DB roles/pools and bypass paths. |
| Client-supplied `purposeRef` suffices | Callers can self-assert purposes | Verify workflows and registries. |
| Step-up auth replaces need-to-know | MFA does not prove ticket assignment | Pair AuthN strength with business authorization. |
| Partner has TLS/NDA so gets full records | Payloads still carry unneeded fields | Recipient/field/row/time scoping. |
| Break-glass equals unbounded `ADMIN_ALL` | Hard to control and audit | Scoped, time-bound, approved exceptional grants. |
| Old policy runs when deployment fails | May reopen newly prohibited access | Compatibility gates, fail-safe rollbacks. |
| One policy covers both reading and deletion | Retention/holds/rights differ from read rights | Separate workflows and per-action permissions. |
| Writing full responses into authz audits | Creates new sensitive data copies | Log metadata, `policyRef`, and outcomes. |

## 31. Self-assessment checklist

- Do I clearly explain **how policy conditions differ from authentication, roles, policy effects, obligations, and data minimization**?
- Have **subject, resource, action, and context** been modeled with trusted attribute sources?
- Is **RBAC combined with ABAC/ReBAC** when tasks require tenant, assignment, and purpose checks?
- Do **READ, MASKED_READ, REVEAL, DETOKENIZE, EXPORT, SHARE, DELETE** have separate permissions?
- Does every request check **tenant and object-level authorization** without trusting client IDs/attributes?
- Does the policy have **default deny, UNKNOWN/INDETERMINATE handling**, and clear conflict-combining rules?
- Do I know what **PAP, PIP, PDP, PEP** do and which paths contain PEPs?
- Are **classifications/categories and active handling policy versions** sourced authoritatively?
- Do unknown labels or missing assignments avoid defaulting to `PUBLIC` access?
- Is there an **authenticated `purposeRef`**, not just a client-asserted string?
- Are field projections and masking **enforced before data leaves the protection boundary**, not only in the UI?
- Are **task APIs, tokenization, or aggregates** preferred over plaintext when sufficient?
- Do search, GraphQL, file downloads, webhooks, queues, background jobs, and exports enforce matching conditions?
- Have database RLS/ORM/session contexts been checked for **bypasses, tenant binding, and pool isolation**?
- For dynamic attributes, are **freshness, revisions, revocation, and pre-action revalidation** implemented?
- Are **mandatory obligations** verified rather than merely attached to PDP responses?
- Does break-glass have **scope, approval, justification, time bounds, and audits**?
- Does third-party scope restrict **recipients, purposes, fields, rows, actions, time, and onward sharing**?
- Are retention/hold/disposition states evaluated under **separate policies** rather than inferred from labels?
- Do policy/schema/label changes have **versioning, compatibility tests, and safe rollbacks**?
- Do audits record **decisions, reasonCodes, policyRefs, and outcomes** without logging raw payloads?
- Do tests cover **cross-tenant, IDOR, stale assignments, unknown labels, caches, exports, AI, and queue retries**?
- Do metrics prove **plaintext reader counts, PII fields, and sensitive copies actually decreased**?
- Do test environments use **synthetic data** where suitable instead of copying production dumps by default?

**Expected learning outcome:** learners can design authorization conditions based on subject, resource, action, and context; combine roles, business relationships, tenants, purposes, and sensitivity labels; distinguish policy decisions from masking/filtering obligations; build enforcement across APIs, databases, search, events, exports, and third parties; manage missing/stale attributes, policy versions, revocations, and data lifecycles; and demonstrate that **least privilege and data minimization** are enforced in practice rather than existing only on paper.
