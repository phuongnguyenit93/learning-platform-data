# Label-Based Access Policy: Controlling Data Access Using Data Labels

> **Chapter:** Label-Based Controls  
> **Scope:** Designing read, write, display, share, and export permissions based on classification labels, data categories, purposes, and context; applied across inventory, masking, retention, deletion, and copies in APIs, events, logs, backups, and test environments.

## Learning Objectives

After this lesson, learners can:

1. Explain **label-based access policy** and distinguish between **data labels**, **access subjects**, **authorization decisions**, and **enforcement mechanisms**.
2. Combine **RBAC** (role-based access), **ABAC** (attribute-based access), object relationships, environment, processing purpose, and sensitivity labels to determine least-privilege access.
3. Design **read metadata, read masked, read raw, update, export, share, delete** operations with distinct conditions, instead of collapsing them into a single generic read permission.
4. Build a **PAP/PDP/PEP/PIP** architecture, avoid trusting client-supplied labels, and prevent paths that bypass policy.
5. Apply labels at **system, table, row, field, JSON path, file, image/OCR, API response, event, derived asset**, and other copy layers.
6. Handle missing, unapproved, or conflicting labels, policy engine failures, sensitive data in emergency situations, and permission changes over time.
7. Write pseudo policy-as-code, authorization evaluation pseudocode, minimal API contracts, and label-based end-to-end test suites.
8. Demonstrate that **proper authorization does not replace minimization**: unnecessary data should still not be collected, replicated, or retained past its due date.

## 1. What Is a Label-Based Access Policy?

A **label-based access policy** is a set of rules that determines **who or which service may perform what action on which data asset, under what conditions**, based in part on **labels attached to the data**.

For example, an ordering system labels recipient phone numbers as **Confidential**. The delivery dispatch service may need the contact number while an order is out for delivery; regular support staff only need to see the last few digits; the analytics service only needs area codes or order counts. All of them work with data originating from the same source, yet they **do not share the same need to see the raw value**.

A label such as **Restricted** by itself **is not an allow or deny decision**. It is an **input** to governed rules, combined with the actor, task, data category, record state, and destination.

### 1.1. Questions the Policy Must Answer

- **Who?** Which person or service is accessing the data, and has their identity been authenticated from a trusted source?
- **What?** Which asset, field, record, file, or derived data?
- **Why?** What specific approved processing purpose applies?
- **Which action?** Raw read, masked view, update, export, share, delete, or status-only check?
- **When/where?** Which environment, tenant, workflow, session, and validity window?
- **Under what obligations?** Is masking, metadata auditing, a time limit, two-step approval, or another additional condition required?
- **How verified?** Is there evidence of both the decision and actual enforcement behavior?

A policy can yield **DENY**, **ALLOW**, or a conditional outcome; if it permits reading only a masked version, that is not raw read permission accompanied by a UI hint to mask on the client.

## 2. Data Labels and Access Permissions Are Different Layers

| Concept | Question Answered | Example | Common Mistake |
| --- | --- | --- | --- |
| **Data category** | What kind of content is the data? | personal.contact.phone; health.measurement | Treating data category as a role |
| **Classification level** | What is the impact if the data is disclosed, altered, or misused? | Public, Internal, Confidential, Restricted | Treating a high label as a "block all access" command |
| **Purpose** | Why does the data need to be processed? | delivery, document verification | Trusting raw purpose strings sent by the client |
| **Legal/policy basis** | Which condition permits or requires processing? | Reference to an approved assessment record | Inferring a legal basis solely from classification |
| **Role/subject attributes** | What roles and attributes does the actor hold? | Support agent assigned to the case | Granting a broad role access to every record |
| **Resource relationship** | Does the actor have a valid relationship to the specific record? | Employee assigned to the order | Checking role only while omitting tenant/owner |
| **Action** | What operation is requested? | read_masked, export, update | Merging read and export into one permission |
| **Retention rule** | When is the data no longer needed for storage? | Approved record lifecycle schedule | Assuming read permission also governs retention duration |

An asset can simultaneously carry the labels **health data**, **Restricted**, and **purpose = approved_care**. There is no conflict among these three orthogonal attributes.

Conversely, two systems assigning **Internal** and **Restricted** to **the same field, same version, and same taxonomy** create an issue that requires label reconciliation before granting new access.

### 2.1. A Conceptual Formula

~~~text
ALLOW(actor, action, resource, context)
  only when:
    actor identity is trusted
    AND policy grants capability for action
    AND actor <-> resource relationship is valid
    AND purpose is approved for that activity
    AND label, data category, and granularity satisfy policy
    AND tenant, workflow, time, and recipient are valid
    AND no unresolved blocking condition or exception exists
~~~

This is a conceptual expression; real-world policies must also distinguish how to **return masked representations**, **audit**, **approve**, and **deny when information is missing**.

## 3. Foundational Principles

### 3.1. Least Privilege and Need-to-Know

**Least privilege**: an actor is granted the minimum permissions required to complete a task. **Need-to-know**: within the permitted dataset, the actor sees only the information truly necessary for the confirmed purpose.

For example, order support may need the **status** and **last four digits of the phone number**, without reading the full address and payment history. Belonging to the company or being authenticated does not replace per-record evaluation.

### 3.2. Least Data and Purpose Limitation

If a service only needs an **isVerified** flag, it is better to pass the flag with an appropriate reference ID rather than transferring document images and asking the service to mask them itself. **Not collecting or not transmitting unneeded fields** takes precedence over any mechanism for protecting excess data.

A Restricted label does not create a new basis for an analytics pipeline or model training. Each new purpose must be evaluated independently.

### 3.3. Defense in Depth

- Permissions at the **API** do not replace database or object storage permissions.
- A UI that masks a value does not guarantee the API response excludes the raw value.
- Disk encryption and TLS do not prevent a service that has already decrypted data from writing the raw body to logs.
- Database RLS does not govern CSV/export files or event consumers.
- Accurate labeling in a catalog does not prove runtime paths are compliant.

**Multiple coordinated enforcement points** must be built and bypass paths must be tested.

### 3.4. Deny-by-Default with Provisions for Essential Operations

Unapproved sensitive data egress paths should not be open by default. However, **unconditionally blocking all access** in safety-critical systems can also cause harm when information is needed for an emergency task.

Therefore, policy needs **emergency procedures, fallback paths, time-bounded access, and monitoring** designed, approved, and tested before an incident occurs.

## 4. RBAC, ABAC, ReBAC, and Label-Based Access

These models can be combined together:

| Model | Decision Based On | Strengths | Gaps If Used Alone |
| --- | --- | --- | --- |
| **RBAC** | Roles assigned to the actor | Easy functional organization and job-role control | Roles are often broad and ignore record/tenant/purpose |
| **ABAC** | Attributes of actor, resource, action, and environment | Flexible across labels, state, and time | Requires trusted attribute sources and well-governed policies |
| **ReBAC** | Relationship between actor and object | Fits assigned cases and resource ownership | Requires relationship verification and timely revocation |
| **Label-based rules** | Sensitivity label, category, purpose, and data characteristics | Ties permissions to sensitivity and content | Labels may be wrong, stale, or lack context |
| **Contextual authorization** | Workflow, session, expiration, recipient, operation type | Restricts access strictly to when needed | Depends on accurate state; must avoid TOCTOU |

A common design: **RBAC defines the set of actions an actor may request**, **ReBAC determines which records the actor may act upon**, **ABAC uses labels and purpose to determine the data visibility level**, and enforcement at the API/DB/object storage layers ensures the decision takes effect.

### 4.1. Do Not Equate an Actor's Label with the Data's Label

In some classification-based access control models, subjects have a **clearance** and assets have a **classification**. However, a person with clearance equivalent to Restricted **does not automatically get to view all Restricted data**: **task, purpose, relationship, and processing conditions** must still be evaluated.

Similarly, **Public** in a taxonomy only describes the publication level of content; an API may still require authentication to prevent abuse or comply with business constraints.

## 5. Policy Input Attributes

To keep decisions auditable, the request model should clearly separate attribute groups.

| Group | Typical Attributes | Trusted Source |
| --- | --- | --- |
| **Subject** | actor ID, role, unit, session state, service identity | Identity provider, service auth, task assignment system |
| **Resource** | asset ID, record ID, tenant ID, classification, data categories, version | Catalog, database, governed metadata service |
| **Action** | read_metadata, read_masked, read_raw, update, export, share, delete | Server-side endpoint/workflow determination |
| **Purpose** | purpose and approval status | Purpose registry and verified task |
| **Relationship** | owner, assigned handler, case/incident participant | Trusted business system |
| **Environment/context** | production/test, tenant, time, case status, emergency request | Infrastructure and controlled state sources |
| **Recipient** | consumer ID, storage region, partner, transfer contract | Recipient registry and service identity |
| **Policy metadata** | policy version, taxonomy version, validity, exceptions | Change-controlled registry |

**Do not trust client-asserted headers** such as role, clearance, classification, approved purpose, or emergency override. The client can submit a **request**, while the server must verify data and permissions against trusted sources.

### 5.1. Context-Aware Asset Identification

An **email** field in production differs from a synthetic **email** field in test data. A source column differs from a copy in an event or export even when derived from the same data.

Illustrative identification model:

~~~text
environment / tenant-scope / system / object / field-path / version

prod / tenant-A / commerce / orders / recipient_phone / schema-v4
prod / tenant-A / broker / OrderCreated / recipientPhone / event-v2
test / sandbox / commerce / orders / recipient_phone / fixture-v1
~~~

An asset ID is only a metadata reference. You must verify whether a copy still contains real data; **renaming something to test** does not automatically lower its sensitivity.

## 6. PAP, PDP, PEP, and PIP Architecture

To avoid scattered authorization logic, a policy-based access control architecture can be used.

- **PAP (Policy Administration Point):** where policies are authored, approved, versioned, and published.
- **PDP (Policy Decision Point):** the component that evaluates a request and returns a decision based on policies and attributes.
- **PIP (Policy Information Point):** trusted sources providing attributes such as roles, labels, relationships, and purposes.
- **PEP (Policy Enforcement Point):** the point that **enforces** the decision, such as an API gateway, service method, query adapter, export worker, or object access layer.
- **Audit/monitoring:** records decision metadata and verifies actual enforcement.

~~~mermaid
flowchart TD
    A[Actor / Service calls API] --> B[PEP: authenticate and check operation]
    B --> C[PDP: evaluate policy]
    D[PAP: approved policy/version] --> C
    E[PIP: label, role, purpose, relationship] --> C
    C --> F{Decision}
    F -->|DENY| G[Return no data, minimal audit]
    F -->|ALLOW with obligations| H[PEP filters row/field, masks, limits export]
    H --> I[Resource / DB / object store]
    I --> J[Response matching contract and permissions]
    J --> K[Authorized consumer]
~~~

**Important:** A PDP can return **ALLOW + obligations** such as **mask phone number**, **limit to 50 records**, **disallow download**, or **must audit**. The PEP must understand and fully execute those obligations; if the PEP ignores a masking obligation, a simple boolean ALLOW is insufficient.

### 6.1. Which Paths Need a PEP?

Not only read endpoints. Check all of the following:

- Synchronous APIs and GraphQL;
- database queries and object/file access;
- CSV/PDF exports and reporting jobs;
- event producers, consumers, and replays;
- background workers, cron jobs, and data warehouses;
- admin consoles and support tools;
- debug/observability, logs, and APM;
- test copy generators and backup restores.

If only the gateway enforces policy while a batch job reads the database directly with a privileged account, the system still has a bypass path.

## 7. Control Matrix by Classification Level

Example of an internal taxonomy:

~~~text
Public < Internal < Confidential < Restricted
~~~

This is only an **example**, not a mandatory ordering or definition for every organization. Some systems have more levels or incomparable labels. The requirements below must be adapted to business context, risk, and applicable regulations.

| Level | Read/Display | Export/Share | Additional Controls |
| --- | --- | --- | --- |
| **Public** | May be broadly viewable once published | According to publication rights and purpose | Integrity protection, abuse rate limiting if needed |
| **Internal** | Actors/services with internal duties | Verify recipient and scope | Authentication, metadata logging, user management |
| **Confidential** | Need-to-know, record and field filtering | Restrict export; role-based masking | Granular permissions, transit/storage protection, audit, clear retention |
| **Restricted** | Strict task/case-based access, may require extra approval | Do not expand recipients without review | Raw value controls, temporary access, copy minimization, periodic verification |

**Category still plays an independent role.** Data belonging to health, identity, or privileged secret categories may carry specific handling requirements regardless of internal level naming. Do not rely solely on sensitivity level to conclude lawfulness, purpose validity, or data sufficiency.

### 7.1. Impact of Labels by Action Type

A user authorized to view a **masked address** is not necessarily authorized to **export the raw address**. Use an action matrix:

| Action | Description | Typical Conditions |
| --- | --- | --- |
| **read_metadata** | View status, record type, processing date | Permission on the specific resource, no raw content exposure |
| **read_masked** | View masked version | Valid workflow and role; server-side masking |
| **read_raw** | View original value | Need-to-know, relationship, purpose, time limit |
| **update** | Modify values/labels | Write permission, integrity checks, change history |
| **bulk_read** | Read multiple records | Scope limits, row cap, and audit; separate from single-read |
| **export** | Create a file or persistent output | Recipient, purpose, format, approval, file lifecycle |
| **share_external** | Transfer outside the organization | Legal/sharing conditions, recipient, and data contract |
| **delete** | Delete/restrict/execute lifecycle | Owner, retention, obligations, and exceptions; not a read permission |
| **change_label** | Change classification or scope | Governance authority, evidence, version |

## 8. Field-Level and Record-Level Policies

Two accounts with the same **support** role may only view **assigned** orders within their respective tenant. Within those orders, they may only need a masked contact number.

### 8.1. Row-Level Authorization

Check whether an actor is allowed to view a **specific record** based on tenant, owner, assigned group, or business relationship. Do not allow a user to swap an **orderId** in the URL to view someone else's record.

A query properly constrained to business logic might look like:

~~~sql
-- Illustrative: principal and tenant come from server-side identity,
-- not accepted directly from client-supplied claims.
SELECT order_ref, status, delivery_window
FROM orders
WHERE tenant_id = :trusted_tenant_id
  AND order_ref = :requested_order_ref
  AND EXISTS (
    SELECT 1
    FROM order_assignments a
    WHERE a.order_ref = orders.order_ref
      AND a.actor_id = :trusted_actor_id
      AND a.active = TRUE
  );
~~~

The example query must be adapted to the schema. **Permissions must be checked even when record IDs are hard to guess**, because ID secrecy is not authorization.

### 8.2. Field-Level Authorization

A table may have columns with different labels. If an API executes `SELECT *` and serializes the entire entity, table-level permissions may expose unnecessary fields.

Example of two different outputs:

~~~json
{
  "orderRef": "ORDER-DEMO-104",
  "status": "IN_DELIVERY",
  "recipientPhoneMasked": "******1234"
}
~~~

~~~json
{
  "orderRef": "ORDER-DEMO-104",
  "status": "IN_DELIVERY",
  "recipientPhone": "DEMO-PHONE-ONLY",
  "accessContext": "ACTIVE_DELIVERY_ASSIGNMENT"
}
~~~

The second version is reserved strictly for workflows that genuinely require raw contact details, after the server verifies the actor and relationship. All values shown are synthetic. **Never send the real number and hide it only with CSS**: the browser has already received the raw data.

### 8.3. Row-Level and Field-Level Must Combine

**Access to a record** does not mean permission to read every field. **Permission to read a field category** does not mean permission to read every record. Conditions must intersect at the query/response boundary or across verified PEPs.

## 9. Purpose-Aware Access: Controlling by Purpose

Purpose is a decision condition, not merely a decorative string in metadata.

Example for the same phone number:

| Purpose | Actor/Consumer | Potentially Sufficient Data Form | Limits |
| --- | --- | --- | --- |
| Delivery | Assigned delivery team | Contact number if task genuinely requires it | Assigned orders only, during task window |
| Support status view | Assigned support agent | Partially masked number + status | Do not expose full phone if unneeded |
| Operational metrics | Approved analytics | Counts by area code or period | Do not receive full contact details |
| Error diagnostics | SRE/technical support | Correlation ID and error code | Do not write raw body to logger |
| Testing | QA | Synthetic data with matching format | Do not copy production without assessment |
| Marketing | Campaign service | Requires separate purpose/processing condition review | Do not self-justify from delivery purpose |

**A field may be valid for multiple purposes**, but each path must be verified independently and have its own retention. A user sending a **purpose=delivery** header does not create authorization; the server verifies the purpose against the active workflow.

### 9.1. When the Purpose Ends

Once an order is delivered or an employee is no longer assigned to the case, policy must evaluate **revoking raw access**, stopping sharing, invalidating caches, and limiting data storage. A record may still need to be retained for a valid obligation, yet **read access for delivery** has ended.

## 10. Decision Model and Obligations

A sound design does not return only **true/false**. The following decision types can be used:

| Decision | Meaning | How PEP Handles It |
| --- | --- | --- |
| **DENY** | Operation not permitted | Do not read/return values, audit if needed |
| **ALLOW** | Permitted under specified policy | Return only contract-approved fields |
| **ALLOW_WITH_OBLIGATIONS** | Permitted after applying obligations | Masking, field allowlist, row cap, audit, TTL |
| **REVIEW_REQUIRED** | Insufficient evidence/authority for operation | Do not release data; route to approved workflow |
| **INDETERMINATE** | Cannot decide due to missing attributes/error | Temporary behavior per risk policy, do not fail open by default |

Status encoding may vary by engine, but **risky operations should not automatically open** when PDP/PIP lacks labels or authorization evidence. If an essential safety function is affected, an approved fallback path is required—not a client-triggered emergency override.

### 10.1. Sample PDP Response

~~~json
{
  "decision": "ALLOW_WITH_OBLIGATIONS",
  "policyRef": "customer-data-access-v3",
  "resourceRef": "ORDER-DEMO-104",
  "action": "read_masked",
  "allowedFields": [
    "orderRef",
    "status",
    "recipientPhoneMasked"
  ],
  "obligations": [
    "SERVER_SIDE_MASKING",
    "AUDIT_METADATA_ONLY"
  ],
  "expiresWithWorkflow": true
}
~~~

This example carries decision metadata only. The PEP must **validate and filter output on the server**; do not rely on the client to enforce obligations.

## 11. Label-Based Pseudo Policy-as-Code

Below is YAML illustrating the concept. **It is not directly executable syntax for a specific engine**, nor does it independently define legal or retention requirements.

~~~yaml
policy_id: customer_delivery_data_access
version: 3
taxonomy_ref: company-classification-v2
resources:
  category: personal.contact
  sensitivity_levels: [internal, confidential, restricted]
subjects:
  identity_source: trusted_identity_provider
  assignment_source: trusted_order_workflow
decisions:
  - action: read_metadata
    require:
      - authenticated
      - same_tenant
      - assigned_or_owner
    fields: [order_ref, status, delivery_window]
  - action: read_masked
    require:
      - authenticated
      - same_tenant
      - assigned_support_task
    fields: [order_ref, status, recipient_phone_masked]
    obligations: [mask_at_server, audit_metadata]
  - action: read_raw
    require:
      - authenticated
      - same_tenant
      - active_delivery_assignment
      - approved_delivery_purpose
      - classification_rule_allows_raw
    fields: [order_ref, recipient_phone]
    obligations: [audit_metadata, limit_to_current_task]
  - action: export
    require:
      - explicit_export_permission
      - approved_recipient
      - approved_purpose
      - field_allowlist
      - export_lifecycle_policy
    obligations: [audit_export, control_download]
  - action: read_raw_for_analytics
    effect: deny
  - action: copy_to_test
    effect: deny_by_default
defaults:
  unknown_label: review_required
  unauthenticated_actor: deny
  unapproved_recipient_expansion: deny
  missing_purpose: deny_new_processing
governance:
  label_change_requires_approval: true
  retain_decision_provenance: true
~~~

### 11.1. Explaining the Blocks

- **taxonomy_ref** specifies the exact sensitivity scale version; do not equate **Restricted** at source with **Sensitive** at destination if mapping is not approved.
- **identity_source** and **assignment_source** point to trusted sources, avoiding trust in browser-set headers.
- **read_masked** and **read_raw** use distinct conditions, avoiding granting raw access to all support staff.
- **export** is a distinct action requiring recipient and file lifecycle checks, not directly inherited from read.
- **unknown_label** routes to review to avoid treating unidentified data as Public.
- **read_raw_for_analytics** is blocked in the sample policy; this does not mean all analytics are unlawful—derived/aggregated data may have a separate policy.
- **copy_to_test** is restricted by default; prefer synthetic or simulated data with sufficient characteristics.

## 12. Evaluation and Obligation-Enforcement Pseudocode

~~~text
function handleRead(actorToken, resourceRef, action, requestContext):
    actor = verifyIdentityAndSession(actorToken)
    if actor is invalid:
        return DENY

    resource = resolveAssetAndRecord(resourceRef)
    if resource is missing:
        return NOT_FOUND_OR_DENY_WITHOUT_LEAKING_EXISTENCE

    labels = loadApprovedLabels(resource.assetId, resource.version)
    relation = loadTrustedAssignment(actor, resource.recordId)
    purpose = resolveApprovedPurposeFromWorkflow(actor, resource, action)

    decision = policyEngine.evaluate({
        subject: actor,
        resource: resource.metadata + labels,
        action: action,
        relation: relation,
        purpose: purpose,
        context: trustedServerContext()
    })

    if decision is DENY or REVIEW_REQUIRED or INDETERMINATE:
        auditMinimalDecision(actor, resourceRef, action, decision)
        return safeRejection()

    # Do not fetch the entire entity unnecessarily.
    selectedFields = intersection(
        decision.allowedFields,
        apiContractFor(action),
        fieldsNecessaryFor(purpose)
    )

    data = repository.readAuthorizedFields(resource, selectedFields, actor)
    if decision requires SERVER_SIDE_MASKING:
        data = applyApprovedMasking(data)

    enforceObligations(decision, actor, resource, data)
    auditMinimalDecision(actor, resourceRef, action, decision)
    return data

# Design example, not a complete program.
# Must handle race conditions, query-level authorization, export controls, and errors.
~~~

**Key point:** Guard against **TOCTOU** (time-of-check to time-of-use). If an employee's assignment is revoked between PDP approval and data query execution, the PEP may need to re-evaluate or enforce consistent constraints at access time. Actual controls depend on the platform.

## 13. Using Labels in Databases and ORMs

### 13.1. Do Not Use `SELECT *` Out of Habit

Even with a policy, querying an entire entity and filtering at the UI layer increases the risk of raw data appearing in memory, serializers, debuggers, logs, and errors. **Projection and authorization at the data layer** help narrow exposure.

If the database supports **row-level security (RLS)**, it can assist with tenant/record isolation. However, field-level policies, data from views, privileged-account queries, and paths outside the database still require controls.

### 13.2. Separate Read and Update Permissions

An employee with **read_raw** permission is not automatically allowed to **update** health data or authorized contacts. Write access may require authentication strength, workflow checks, integrity validation, versioning, and audit.

The **change_label** action is also a security-impacting governance operation. Do not let a regular application downgrade **Restricted -> Public** to enable export.

### 13.3. Avoid Trusting Stale Cached Labels

Catalog labels may be updated after schema changes, incidents, or reviews. If a PEP caches decisions or labels for too long, old permissions remain active. TTL policies, versioning, invalidation, and revocation mechanisms for critical changes are required.

## 14. APIs and GraphQL: Preventing Out-of-Contract Field Exposure

An endpoint should not simply check **role=SUPPORT** and return the entire **CustomerEntity**. To enforce field-level labels:

1. Verify the actor and permission for the exact **customer/order/tenant**.
2. Determine the purpose from the active business workflow.
3. Read approved labels or handle unknown states safely.
4. Choose a dedicated **DTO/projection** per action.
5. Apply server-side masking and control **serialization**.
6. Inspect nested fields, file attachments, error bodies, and pagination.
7. Audit metadata without logging full responses.

For GraphQL, enforce authorization on field resolvers and object relationships; merely specifying a field in a query does not grant permission to return it. Also inspect nested queries, batching, introspection where appropriate, and controls on total queried data volume.

### 14.1. Do Not Leak Record Existence

Sensitive endpoints must avoid clearly distinguishing **"ID exists but you lack permission"** from **"ID does not exist"** if that distinction leaks personal information. Error behavior must be designed according to risk while maintaining controlled diagnostics in metadata logs.

## 15. Events, Queues, Streams, and Service-to-Service

An event is **a copy with its own recipients and lifecycle**. When a producer emits an event, it should include only fields needed by evaluated subscribers—never serialize the full record simply for reuse convenience.

~~~mermaid
flowchart LR
    A[(Orders DB: labels)] --> B[Order Service]
    B --> C[PEP: select fields per consumer]
    C --> D[Shipping Event]
    C --> E[Analytics Event]
    D --> F[Authorized Shipping consumer]
    E --> G[Analytics uses aggregated data only]
    B --> H[Minimal metadata log]
~~~

Example status-sync event:

~~~json
{
  "eventType": "OrderStatusChanged",
  "orderRef": "ORDER-DEMO-104",
  "status": "DISPATCHED",
  "occurredAt": "2026-01-15T10:00:00Z"
}
~~~

Only services genuinely needing to contact the recipient should have a path to retrieve the phone number under explicit authorization and purpose. Analytics consumers do not receive raw phone numbers just because they subscribe to the topic.

### 15.1. Reviewing Asynchronous Copies

- Retries/DLQs may retain payloads longer than the primary topic.
- Replays may reprocess events generated before labels/policies changed.
- Consumers may store data in separate stores or add logs.
- Message headers and tracing baggage may contain identifiers.
- A service account may hold permissions overly broad for a single worker's purpose.

When policies change, **historical data** in queues, consumer stores, and export files must be evaluated. Updating a catalog does not erase copies already emitted.

## 16. Export, Download, and External Sharing

**Export** is a distinct high-risk action: it creates files that are hard to revoke and can be copied, emailed, or stored outside the system.

An export policy needs to clarify:

| Factor | Question |
| --- | --- |
| **Actor** | Authorized to export within the case/tenant scope? |
| **Purpose** | Why is export required; would an aggregated report suffice? |
| **Allowed fields** | Which fields, records, and time range are needed? |
| **Recipient** | Who receives it, their role, and onward-use conditions? |
| **Format** | Does CSV/PDF/object contain hidden data, metadata, or text layers? |
| **Protection** | Download permissions, TTL, transport channel, appropriate encryption |
| **Retention** | How are temporary files, object versions, email attachments, and partner copies handled? |
| **Audit** | What evidence is recorded without creating extra raw copies? |

Someone with **read_masked** should not click "Export all" to obtain raw values. Likewise, an image covered by a CSS overlay is not genuinely redacted. For PDFs/images, verify pixels, text layers, thumbnails, and metadata of the **released artifact**.

## 17. Masking, Tokenization, Encryption, and Labels

These techniques address different problems:

| Technique | Goal | Not Equivalent To |
| --- | --- | --- |
| **Field filtering** | Exclude fields from output | Does not delete fields from source or other copies |
| **Display masking** | Limit displayed value | Does not protect if the client already received raw data |
| **Server-side redaction** | Remove values from released output | Does not automatically delete source data |
| **Tokenization** | Replace values with controlled-mapping tokens | Does not always produce anonymous data |
| **Hashing** | One-way representation for suitable cases | Can be brute-forced on small value domains |
| **Encryption** | Protect data at rest/in transit per design | Services authorized to decrypt can still expose data |
| **Aggregation** | Convert to group metrics | Small groups or external data may still permit inference |
| **Deletion** | End lifecycle of unneeded copies | Does not immediately erase immutable backups |

**Access policy** should decide **which output form** an actor receives, rather than asking an actor without raw permission to perform masking on the client side.

### 17.1. Raw Value Viewing as a Capability

A short-lived capability can be issued to view a sensitive value for a specific case, scoped by asset and audited. Still, the capability must bind actor, action, record, purpose, and expiration; never use static URLs or tokens shared among staff as permanent access.

## 18. Missing, Unapproved, or Conflicting Labels

In practice, labels may be:

- **Missing:** asset has not yet been labeled;
- **Proposed:** scanner suggested a label, owner has not confirmed;
- **Conflicting:** two sources assign Internal and Restricted to the same scope;
- **Stale:** copy carries an outdated taxonomy/model version;
- **Unmapped:** label name from another system is not yet mapped;
- **Coverage gap:** scanner cannot read the file or unsupported format.

These states must not automatically turn into Public.

| State | Reference Policy Response |
| --- | --- |
| Approved, complete label | Evaluate under current policy |
| Unapproved proposed label | Apply conservative risk-based protection; review for sensitive actions |
| Two comparable classifications at different levels | Do not auto-downgrade; may enforce stricter protection during verification |
| Conflicting category/purpose | Route to review on the relevant axis; do not "pick highest level" blindly |
| Unmapped taxonomy | Do not infer low sensitivity; log finding |
| Scan coverage gap | Record coverage gap; do not conclude safe |
| PDP/PIP failure | Defined fallback behavior based on risk and criticality |
| Outdated policy version | Deny new access openings/re-evaluate before use |

### 18.1. Recipient and Retention Conflicts

Do not merge **recipient allowlists** by union when two policies conflict: doing so can create unapproved new permissions. Do not mechanically use **max(retention)** or **min(retention)** to resolve keep/delete conflicts; examine each record type, copy, obligation, and trigger anchor.

Distinguish **approved label**, **temporary effective protection**, and **finding under review**. Do not overwrite and lose provenance just to clear dashboard alerts.

## 19. Revocation, Caching, and TOCTOU

Access rights can change while a workflow is still active:

- An employee transfers departments or is unassigned from a case.
- A user withdraws previously granted sharing permission under applicable conditions.
- A field's label is upgraded from Confidential to Restricted.
- An order's purpose or status ends.
- A client holds an unexpired signed token/URL.
- A consumer uses data in cache or an already-downloaded export file.

Therefore, you need:

1. Appropriate validity windows and invalidation for decision caches.
2. Versioned policies and labels; avoid deciding from overly stale snapshots.
3. Permission checks at actual read/write time, not only at URL creation time.
4. For large exports or long-running jobs, re-evaluate permissions and scope before release; handle mid-job permission changes.
5. Limit signed URLs, capability tokens, and download scopes; prevent URL leakage in logs.
6. Reconcile and handle copies that cannot be revoked immediately.
7. Test **race conditions**, label changes between requests, and old event replays.

### 19.1. Consistency Issues

The policy engine, catalog, database, and consumers may update at different times. You cannot claim **a label change** means every PEP has loaded the new policy. Monitor active versions at each PEP and track enforcement propagation lag.

## 20. Access Policy for Backups, Logs, Tests, and Copies

### 20.1. Logs and Observability

Diagnostic logs/traces do not inherently need raw values. A minimal audit log:

~~~json
{
  "event": "customer_data.access.denied",
  "actorRole": "support",
  "resourceRef": "ORDER-DEMO-104",
  "action": "read_raw",
  "policyRef": "customer-data-access-v3",
  "reasonCode": "NO_ACTIVE_ASSIGNMENT",
  "correlationId": "CORR-DEMO-010"
}
~~~

Even reference IDs can link back to individuals; audits require separate access controls and retention. Do not dump full request/response bodies, tokens, or addresses into loggers just because "access is internal". Check gateways, APM, exception trackers, metric labels, and DLQs.

### 20.2. Backup and Restore

Backups containing sensitively labeled data must not become a store where any operations engineer can read contents. Protect access, keys, lifecycle, and restore workflows. When restoring from an older snapshot, **labels/policies and deletion/restriction states** may have changed; the system must re-evaluate them before serving data externally.

### 20.3. Dev, Staging, and Test

A **test_only** label does not turn production data into fake data. Prefer synthetic fixtures; if an exceptional case requires real data, assess purpose, approver, data reduction, permissions, TTL, logs, and CI artifacts. Developer access in test environments **does not automatically justify viewing real customer data**.

### 20.4. Retention and Deletion Are Complementary Policies

Access policy and retention policy are related but do not replace each other. Having read access does not mean indefinite storage is allowed. Having an obligation to retain certain records does not grant permission to use them for marketing. When deleting data or handling data subject requests, check obligation/exception sources and corresponding copies.

## 21. Break-Glass and Controlled Exceptions

Healthcare or safety-coordination workflows may need special access during emergencies. Yet **break-glass** is not a mechanism for creating shared accounts that bypass labels.

Minimum model:

- Strongly authenticated actor with verified authority and emergency duty.
- Scoped resource/action/field boundaries.
- Reason recorded by structured code and verification workflow, not just free-form client text.
- Time-bounded permission revoked once the event ends.
- Auditing, notification to responsible owners, and post-event review.
- Pre-approved handling plan for unavailable data.
- Do not automatically permit bulk export or out-of-purpose access simply because an emergency exists.

Policies and legal conditions for emergencies vary by framework and business context. **Do not infer a blanket legal exemption** from an emergency flag alone.

## 22. Testing Label-Based Access Policies

Tests must verify **actual behavior** at the PEP, not just PDP outputs.

| Scenario | Expected Result |
| --- | --- |
| Support views assigned order | Correct row/tenant, status and masked phone only |
| Unassigned support requests raw | DENY at server, no leakage in errors |
| Shipping service with active task | Only data needed for that order during the task window |
| Analytics requests raw contact | Denied without appropriate purpose/permission |
| Role with high clearance in different tenant | Cannot view other tenant's data |
| Client claims Restricted -> Public | Server ignores untrusted label |
| Scanner proposes unapproved downgrade | Does not auto-open raw access |
| Missing label or unmapped taxonomy | Review/fallback per policy, never default Public |
| GraphQL selects nested sensitive field | Field resolver blocks/filters properly |
| Export from masked screen | File contains no raw values without raw/export permission |
| Event sent to new consumer | Evaluates recipient/purpose and fields before emission |
| Debug logger enabled | No raw contact in logs/traces/APM |
| Label changed mid-session | Permissions re-evaluated per policy/version |
| Assignment revoked between requests | Raw access ends per revocation mechanism |
| Old backup restored | Does not restore expired permissions or sharing |
| Test snapshot from production | Does not auto-downgrade label or open access to all QA |
| Break-glass | Conditional, time-bounded, and audited |
| Retention job reaches due date | Deletes per lifecycle only after checking obligations/exceptions |

### 22.1. Given-When-Then Style Tests

~~~text
Given:
  - recipient_phone is approved Confidential
  - actor is support assigned to order A
  - actor lacks raw contact permission
When:
  - actor calls GET /orders/A/summary
Then:
  - response contains only orderRef, status, and recipientPhoneMasked
  - raw phone does not appear in response, errors, logs, or traces
  - order B or other tenant data is not returned

Given:
  - actor's shipping assignment has ended
When:
  - actor calls raw contact endpoint
Then:
  - PDP/PEP no longer permits read_raw
  - stale decision cache does not reopen access

Given:
  - new field lacks an approved label
When:
  - consumer requests export of this field
Then:
  - system does not infer Public and does not open export
  - records review/coverage state per policy
~~~

Test **happy paths, error paths, timeouts, retries, stale caches, pagination, bulk exports, event replays, and concurrency**. A unit test on a label-check helper does not prove DTOs and loggers won't leak values.

## 23. Operational Metrics and Evidence

| Metric | Proper Use |
| --- | --- |
| Percentage of assets with approved label, purpose, and owner | Measures metadata coverage; does not by itself prove enforcement |
| Percentage of PEPs running current policy version | Detects policy drift across services |
| Count of DENY/REVIEW_REQUIRED decisions by action | Detects risks and misconfigurations; avoid treating every DENY as an incident |
| Count of raw export paths blocked or requiring review | Tracks controls over high-impact operations |
| Count of roles/service accounts with raw Restricted access | Reviews privileges and necessity |
| Pass rate of row/field/tenant isolation tests | Verifies server and DB enforcement |
| Count of events/logs/exports with out-of-allowlist fields | Measures actual enforcement drift |
| Assignment/label revocation lag | Monitors lingering permissions |
| Count of conflicts, unknown labels, and coverage gaps | Tracks label source quality |
| Count of overdue test/backup/export copies | Links access to lifecycle |
| Break-glass and exception audit results | Detects abuse or unrevoked access |

**Do not optimize dashboards just to reach 100% labeled assets.** A properly labeled asset whose API still returns raw values to the wrong actor remains at risk. Reports must explicitly state **test scope, versions, observability gaps, and runtime evidence**.

## 24. End-to-End Scenario: Delivery Platform and Customer Records

A commerce platform has the following fields:

- **order_ref**, **status**, **delivery_window**;
- **recipient_name**, **recipient_phone**, **delivery_address**;
- **payment_reference**, support notes, and delivery proof files.

The catalog defines **recipient_phone** and **delivery_address** as Confidential; certain files containing identity documents may require Restricted upon assessment. The product team deploys a **GET /orders/{id}** endpoint returning the full **OrderEntity** to every actor with the support role. Analytics also receives events with full addresses; the logger writes raw responses on errors. QA uses production snapshots, and a batch job exports the entire CSV to report order counts by region.

Approved purposes in the example: order status support, active delivery, and regional count reporting. **There is no default reason for analytics to receive addresses or QA to hold real customer records**.

### 24.1. Defining Policy by Actor and Action

| Actor | Action | Potentially Sufficient Data Contract | Conditions |
| --- | --- | --- | --- |
| Customer | View own order | Order details within approved scope | Ownership and valid session |
| Assigned support | read_masked | Status, delivery window, masked phone | Exact order and active workflow |
| Assigned shipper | scoped read_raw | Name/address/contact needed for delivery | Assignment, tenant, purpose, time limit |
| Assigned finance | View required proof | Proof fields per verified obligation | Document policy and appropriate permissions |
| Analytics | Read report | Region code, period, and aggregated order counts | No raw contact data |
| QA | Test workflows | Synthetic fixtures | No unapproved production copying |
| SRE | Diagnose errors | Correlation ID, error type, status | Do not log raw entity |

### 24.2. Issues to Fix

1. **API:** replace full-entity serialization with action-specific DTOs/field projections; verify record/tenant on the server.
2. **Purpose:** verify delivery and support purposes rather than trusting client-sent headers.
3. **Events:** split Shipping and Analytics contracts; emit only fields each consumer needs.
4. **Logger:** use a metadata allowlist; remediate existing logs that accidentally captured contact info per policy.
5. **Export:** generate aggregated reports; `read_masked` does not grant raw export.
6. **QA:** use synthetic data or an approved exception workflow if real data is genuinely required.
7. **Retention:** caches, raw exports, proof files, backups, and logs each have separate schedules.
8. **Label changes:** when upgrading labels or resolving conflicts, prevent sync jobs from opening access; review and verify PEPs.

### 24.3. Illustrative Design Output

~~~json
{
  "orderRef": "ORDER-DEMO-104",
  "status": "IN_DELIVERY",
  "deliveryWindow": "2026-01-15 AM",
  "recipientPhoneMasked": "******1234"
}
~~~

This is a response for support authorized to view status, not a payload for every role. If the actor is not assigned to the order, the server returns no data; if the recipient does not need the phone number, omit **recipientPhoneMasked** from the output as well.

### 24.4. Acceptance Criteria

- Cross-ID and cross-tenant probes cannot read other users' information.
- Support receives masked fields only; raw values never reach the browser or logger.
- Shippers read contact details only for actively assigned orders, losing access when the task ends.
- Analytics, events, CSVs, and dashboards receive only approved field sets.
- Unlabeled/conflicting fields are never inferred as Public.
- Data in test copies, logs, DLQs, and backups is inventoried with appropriate access controls and retention.
- Policy changes are versioned, reviewed, tested, and evidenced from real endpoints/workers.
- No export permission is unintentionally "inherited" from view permission.

### 24.5. Self-Check Questions

1. Why does `classification=Restricted` neither grant nor forbid every actor from viewing data?
2. When is pure RBAC insufficient, requiring relationship/tenant checks?
3. Why should `read_masked`, `read_raw`, and `export` be three separate actions?
4. What should the PEP do if the PDP returns `ALLOW_WITH_OBLIGATIONS` but the masking module is unavailable?
5. Why is a client sending `purpose=delivery` insufficient to prove authorization?
6. If a field lacks a label or taxonomy mapping, should it default to Public?
7. Does someone authorized to view a record automatically have permission to update or transfer it?
8. Why doesn't updating a label in the catalog guarantee old event replays or logs are safe?
9. What can happen when a role is revoked while a decision cache remains valid?
10. What components might still leak from a PDF covered only with an overlay?

## 25. Typical Mistakes

**Mistake 1: "Once labeled, the system protects itself."**  
A label is only metadata; the PEP must enforce it and real data paths must be tested.

**Mistake 2: "Having an internal role allows viewing every record."**  
A role does not prove the actor has a valid task for that specific tenant, record, and time.

**Mistake 3: "Masking in the UI is enough."**  
If the API sends raw values, client-side masking does not prevent exposure via network/devtools.

**Mistake 4: "Read permission allows export."**  
Export creates a new copy with its own recipients and retention.

**Mistake 5: "Client-declared purpose is sufficient."**  
Purpose must be verified against trusted workflows and registries.

**Mistake 6: "Picking the highest label solves everything."**  
Only applicable to ordered classifications within the same taxonomy. Purpose, recipient, and retention carry distinct semantics.

**Mistake 7: "Test, tokenized, or hashed data is definitely Public."**  
You must examine origin, mapping tables, linkability, and whether real data remains.

**Mistake 8: "Encryption replaces authorization."**  
People or services able to decrypt must still obey least privilege, purpose, and audit controls.

**Mistake 9: "Changing the policy means everywhere uses the new policy."**  
Caches, workers, event schemas, backup restores, and PEPs may still run older versions.

**Mistake 10: "Keeping data longer is safer."**  
Excessive retention increases risk surface; retention must be determined by purpose/obligations for each specific copy.

## 26. Knowledge Summary

**Label-based access policy** turns classification labels and governance metadata into **enforceable conditions in access decisions**. A trustworthy decision must combine **an authenticated actor, a specific action, resource relationship, approved purpose, data labels, environment, time, and recipient**. Labels do not grant access by themselves or replace necessity checks.

The recommended implementation sequence is **trusted inventory and labels -> defined purpose/actor/action/relationship -> approved policy-as-code -> PDP/PIP/PEP enforcement -> projection, masking, and export limits -> API/event/log/backup/test/retention testing -> drift monitoring, review, and revocation**.

The ultimate goal is not a neat permission table, but ensuring **each component receives only the exact data it genuinely needs**, for the right task and duration, while data or copies with no remaining valid purpose are restricted, reduced in detail, or disposed of according to a verified lifecycle.
