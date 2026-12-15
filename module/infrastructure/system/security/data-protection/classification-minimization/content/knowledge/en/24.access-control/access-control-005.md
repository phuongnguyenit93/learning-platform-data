# Context-aware access: access control driven by context and actual data needs

## Learning objectives

After this lesson, learners can:

1. Explain **context-aware access** and distinguish it from simple authentication, static RBAC, least privilege, and zero trust.
2. Model access decisions using **subject, resource, operation, purpose, business relationship, data label, time, session state, device, and risk signals**.
3. Identify **trusted attribute sources, freshness, quality, integrity, and access permissions** for each context signal.
4. Design policies for **allow, deny, step-up, limit, mask, shorten session, and require approval** based on sensitivity and task; never treat context signals as self-granted privileges.
5. Combine **RBAC, ABAC, ReBAC, purpose-based access, and risk-adaptive access** to minimize viewable or exportable fields and records.
6. Decompose the architecture of **Policy Enforcement Point (PEP), Policy Decision Point (PDP), Policy Information Point (PIP), and policy administration**, pairing enforcement across APIs, services, and databases.
7. Design constraints for **sessions/tokens, devices, location/time, service accounts, partners, BI/exports, logs, and AI tools**, while avoiding over-collecting context data.
8. Handle **missing context, stale caches, TOCTOU, concurrent assignment changes, policy outages, revocations, and bypass paths**.
9. Write **Java/Spring Boot-style pseudocode, SQL, YAML, Mermaid, Gherkin, and negative test examples** convertible into technical test suites.
10. Evaluate correctness, privacy, usability, and operational evidence of context-aware controls.

> **Principle:** Context-aware access is not about collecting as much location, device fingerprint, or behavioral data as possible. It is about **using the exact necessary, trusted, and current signals to decide the right permissions**, on the right records, fields, operations, purposes, and time windows. Context signals themselves are data requiring classification, access restrictions, and retention.

This lesson belongs to the **Access control** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module scope covers designing data classification and minimization policies from inventory and sensitivity labeling to defining processing purposes and sharing scope; practicing masking, collection limitation, retention, deletion, and protecting logs, copies, and test data across the entire lifecycle.

## 1. What is context-aware access?

**Context-aware access** is an access control approach where permission decisions are computed not solely from a static role, but by also evaluating **attributes relevant to the request and current state**.

A support employee holding the `SUPPORT_AGENT` role still needs answers to:

- Is this person currently assigned to that ticket?
- Is the ticket still active or was it transferred to another team?
- Is the action reading a summary, reading a contact, or downloading all attachments?
- Which tenant, sensitivity level, and purpose does the data belong to?
- Does the login session meet the authentication assurance required for that action?
- Is an acceptable device/access path being used for that data?
- Has a temporary permission expired?
- Has new information arrived requiring approval or denial?

### 1.1. Comparison example

**Simple static RBAC:**

~~~text
IF actor.role == SUPPORT_AGENT:
    ALLOW READ_TICKET
~~~

This rule does not yet scope **which ticket, which fields, which purpose, or when**.

**Scoped context-aware access:**

~~~text
ALLOW READ_ASSIGNED_TICKET_SUMMARY
IF actor is authenticated
AND actor.role includes SUPPORT_AGENT
AND ticket.tenant_id == actor.authorized_tenant
AND assignmentRegistry.isActive(actor.id, ticket.id)
AND ticket.status in approvedSupportStates
AND purpose == RESOLVE_ASSIGNED_SUPPORT_CASE
AND session.assurance meets action requirement
AND accessGrant is not revoked or expired
THEN return only approved summary fields
~~~

This is an **illustrative policy**. In real systems, attributes must come from **trusted server-side sources**, and conditions must be evaluated by data owners, security owners, and relevant stakeholders prior to deployment.

### 1.2. Two dimensions of a decision

Context-aware access decides both:

1. **What can be done?** Read, edit, export, share, approve permissions, restore, or delete.
2. **How much data can be accessed?** Field set, record scope, volume, granularity, purpose, recipients, and duration.

An actor may be allowed to view order status without viewing the address, or view the address after additional verification and strictly within an active assigned task.

### 1.3. Context changes over time

A permission valid at 09:00 may no longer be valid at 09:05 if the ticket is reassigned, a token expires, a device is evaluated as non-compliant, or permissions are revoked. Thus a valid decision **is not an indefinite license**.

## 2. Distinguishing from RBAC, ABAC, ReBAC, and zero trust

| Concept | Typical inputs | Limitations if standing alone |
|---|---|---|
| **Authentication** | Verified identity | Does not determine permitted resources and operations |
| **RBAC** | Roles and permissions | Can overlook assignments, tenants, or current states |
| **ABAC** | Subject/resource/action/environment attributes | Depends on attribute quality and freshness |
| **ReBAC** | Relationships such as `owns`, `assigned_to`, `member_of` | Relationships can go stale, change, or insufficiently scope fields |
| **Purpose-based access** | Approved purposes | Self-asserted purpose is not proof of authorization |
| **Risk-adaptive access** | Assurance, device, anomaly signals | Risk scores do not replace business authorization |
| **Context-aware access** | Combines relevant attributes at decision time | Needs boundaries, trusted sources, enforcement, and tests |
| **Least privilege** | Principle of limiting permissions | Needs enforcement mechanisms like the models above |
| **Zero trust** | Continuous verification, never trusting solely by network location | Does not itself define which data is needed |

Context-aware access is typically implemented using **RBAC + ABAC + ReBAC + purpose-based policies + assurance signals**. There is no need to pick a single model as the sole solution.

### 2.1. Network location alone is not enough

“Coming from the corporate VPN” or “service inside the VPC” does not prove an actor needs raw data. Even when a network is trusted to a degree, resource/record/purpose checks remain mandatory.

### 2.2. MFA is not authorization

An actor who just used MFA still cannot view another person’s records without a task assignment. **Step-up** only raises assurance for an action that already has valid authorization grounds; it never makes an out-of-scope request valid.

### 2.3. Risk signals do not replace data minimization

A low-risk session should still receive only the data it needs. Low risk is not grounds to return the entire `CustomerEntity`.

## 3. Data model of an access request

A decision can be represented by a tuple:

~~~text
request = {
  subject,
  action,
  resource,
  requested_fields,
  requested_record_scope,
  purpose,
  session_context,
  environment_context,
  risk_context,
  policy_version,
  evaluated_at
}
~~~

### 3.1. Context groups

| Group | Examples | Questions to ask |
|---|---|---|
| **Subject** | User/service ID, role, team | How was the identity verified? |
| **Resource** | Asset, field, data label, owner | How sensitive is the data? |
| **Action** | `VIEW_MASKED`, `READ_RAW`, `EXPORT` | What is the impact of the operation? |
| **Relationship** | Owner, assignment, partner | Is the relationship still valid? |
| **Purpose** | Delivery, support, reconciliation | Is the data needed for this workflow? |
| **Tenant/scope** | Tenant, account, case | Does the data belong to the authorized scope? |
| **Session** | Auth time, MFA assurance, expiry | Does the session satisfy the operation? |
| **Device** | Managed/trusted posture when appropriate | Where does the evidence come from, and is it fresh? |
| **Network** | Access path, gateway context | Can the signal be spoofed? |
| **Temporal** | Time of day, shift, grant TTL | Is this a hard requirement or a heuristic? |
| **Risk** | Anomaly, sign-in event, policy flags | Concrete evidence or only an estimated score? |
| **Recipient** | Internal view, vendor, public export | How does the destination handle and retain data? |
| **Volume** | One record / bulk export | Is this a higher-sensitivity operation? |

### 3.2. Context signals can have different trust levels

Do not equate:

- Actor identity authenticated from the security context.
- Partner ID self-submitted by the caller in a query parameter.
- Assignments retrieved from the delivery management system.
- Timezone sent by the browser.
- Device trust verified by a device management system, if available.
- IP headers, which can be spoofed if not handled by a trusted proxy.

The policy engine must know the **source, integrity, and freshness** of attributes, not just their values.

### 3.3. Missing context never means auto-allow

~~~text
IF assignment_registry unavailable
THEN do not assume partner is assigned to every order
~~~

Behavior can be DENY, requiring re-evaluation, or permitting **a degraded mode returning only minimal data** if pre-approved for outage scenarios. Never fail-open on sensitive data.

## 4. Context, classification, and purpose must work together

A data viewing request cannot be evaluated solely on actor and network.

### 4.1. Classification example

For an Order Platform:

~~~text
order_id           : BUSINESS_REFERENCE
product_group      : OPERATIONAL
customer_email     : PERSONAL_CONTACT
shipping_address   : PERSONAL_LOCATION
payment_reference  : FINANCIAL_REFERENCE
support_note       : UNSTRUCTURED_POTENTIALLY_SENSITIVE
~~~

Labels are examples and require real review. A field may carry multiple categories; unassessed labels must never be downgraded to PUBLIC automatically.

### 4.2. Purpose determines necessity

| Field | `PHYSICAL_DELIVERY` | `SUPPORT_TICKET` | `OPERATIONS_REPORT` |
|---|---|---|---|
| `order_status` | May be needed | May be needed | Aggregate if appropriate |
| `shipping_address` | For active delivery order | Only when case requires | Not raw |
| `customer_email` | Not by default | May be masked/conditional | Not raw |
| `payment_reference` | Not needed | Only payment-related cases | Not raw |
| `support_note` | Not by default | Per case and review | Not raw |
| `product_group` | Operational dependent | May be needed | Group counts |

Even when an actor holds a role permitting sensitive reads, **fields unnecessary for the purpose should still not be emitted**.

### 4.3. Context-aware access does not invent new purposes

A service might send:

~~~json
{
  "purpose": "AUDIT",
  "order_id": "DEMO_ORDER",
  "include_all_fields": true
}
~~~

Those values are not proof the purpose is permitted. The backend must bind purposes to **workload identities, workflows, approved operations, and data owner decisions**.

### 4.4. Data validly retained yet access-restricted

A legal hold or retention requirement may keep a field in storage, yet an actor cannot use that field for marketing/AI or export because the purpose for retention does not equal a purpose for active use.

## 5. Enforcement architecture: PEP, PDP, PIP, and policy administration

~~~mermaid
flowchart TD
    U["User / Workload"] --> G["Gateway / Auth"]
    G --> E["PEP: authorize at API/service"]
    E --> D["PDP: evaluate policy"]
    D --> I["PIP: identity, assignment, device, session"]
    D --> C["Catalog: labels + purpose + owner"]
    D --> R["Risk/assurance signals"]
    D --> P["Approved policy registry"]
    D --> X{"Decision"}
    X -- "DENY" --> N["Reject safely + audit"]
    X -- "STEP_UP" --> S["Fresh assurance then reevaluate"]
    X -- "ALLOW_WITH_LIMITS" --> A["Scoped query + field projection"]
    A --> DB[("Source DB / approved view")]
    A --> O["Minimal response / event / export"]
    O --> L["Safe audit + retention"]
~~~

### 5.1. PEP — Policy Enforcement Point

The PEP intercepts or transforms operations at:

- API gateways or BFFs.
- Controller/method security.
- Domain services and query adapters.
- Database views/RLS.
- Event publishers/subscriptions.
- Report/export workers.
- Storage download proxies.
- Tool gateways for AI/automation.

**Hiding UI buttons is not a reliable PEP** if the API still returns raw data.

### 5.2. PDP — Policy Decision Point

The PDP evaluates actor, resource, action, purpose, context, and policy version to return a decision. It can be centralized or embedded in services; organizational topology matters less than **consistency and testability**.

### 5.3. PIP — Policy Information Point

The PIP provides trusted attributes:

- Identity provider/sessions.
- Assignment registries.
- Resource metadata/classifications.
- Tenant memberships.
- Policy/permission registries.
- Device management/attestation if required.
- Approved risk signals.

The PIP is not everything the caller sends. Unverified context is **input to be checked**, not truth.

### 5.4. Policy Administration

Manages versions, approvals, change history, owners, and rollouts. Someone permitted to edit policies must not automatically be able to **self-approve and exercise raw permissions** when separation of duties is required.

### 5.5. Obligations alongside allow/deny

The PDP can return:

~~~json
{
  "decision": "ALLOW_WITH_LIMITS",
  "allowed_actions": ["READ_DELIVERY_SUMMARY"],
  "field_allowlist": ["orderId", "status", "deliveryZone"],
  "record_scope": "ASSIGNED_ACTIVE_ORDERS",
  "max_result_count": 1,
  "expires_at": "2026-12-01T12:00:00Z",
  "audit_reason_code": "ASSIGNED_DELIVERY_PURPOSE"
}
~~~

This is illustrative output, **not a license to use if the PEP fails to enforce**. The PEP must enforce projection, record scope, expiration, and other limits—not merely check `decision=ALLOW`.

## 6. Designing explicit decision states

A policy restricted to boolean allow/deny struggles to express step-up checks or reduced-detail responses.

### 6.1. Useful states

| Decision | Meaning | What the PEP must do |
|---|---|---|
| DENY | Not authorized | Block without disclosing data |
| ALLOW | Valid within evaluated scope | Enforce scope and field projection |
| ALLOW_MASKED | View masked representation only | Never send raw and mask in client |
| ALLOW_DERIVED | Receive derived values only | Compute within appropriate boundary |
| ALLOW_WITH_LIMITS | Scoped by records/counts/time | Enforce every limit |
| STEP_UP_REQUIRED | Fresh assurance needed | Do not return raw data before verification |
| APPROVAL_REQUIRED | Authorized review needed | Hold request; do not grant immediately |
| INDETERMINATE | Missing evidence/source error | Safe fallback per policy, audit |
| NOT_APPLICABLE | Rule does not apply | Continue policy evaluation; never auto-ALLOW |

### 6.2. Rule combining principles

If one rule allows viewing a summary and another prohibits raw addresses, never pick the most permissive decision to expose every field. A deterministic, tested **combining algorithm** is required.

### 6.3. Avoiding allow-by-absence

Lacking a specific rule for a new field should trigger review or deny per policy; **never let new fields automatically inherit broad role access**.

### 6.4. Prohibitive conditions and obligations

A `READ_OWN_ORDER_SUMMARY` rule may simultaneously require:

- No `EXPORT_RAW`.
- No fetching orders from other tenants.
- No returning phone numbers.
- Limiting attachment previews.
- No logging request bodies.
- Tokens valid only within matching sessions and time windows.

If the PEP fails to enforce obligations, even a right PDP decision can leak data.

## 7. Subject context: identity, role, team, and temporary grants

### 7.1. Identity is the first condition

Verify who the actor or which workload is calling. Never rely solely on a client-set user ID in an HTTP header; use security contexts and trusted authentication components.

### 7.2. Role is only one attribute

The `SUPPORT_AGENT` role identifies a task group, yet does not confirm:

- The ticket is assigned.
- Which fields are needed for the case.
- Export rights.
- Whether the grant expired.
- Correct tenant/customer.

### 7.3. Team memberships and group nesting

A user may inherit permissions across multiple groups; effective permissions need periodic review. When moving teams, **old permissions must be evaluated for revocation** to prevent privilege creep.

### 7.4. JIT grants

~~~text
ALLOW DOWNLOAD_CASE_EVIDENCE
ONLY IF:
  caseReviewer is assigned
  approval is current
  grant is not revoked
  grant has not expired
  artifact is in case scope
  session assurance meets operation requirement
~~~

Remember **downloading** creates a copy and may require different permissions from viewing in a browser viewer.

### 7.5. Privileged accounts

An admin may operate systems without implicitly reading personal contents. Separate **infrastructure/policy administration permissions** from **raw data access permissions** wherever feasible.

## 8. Resource context: sensitivity, ownership, and state

A ticket or order can change states multiple times.

### 8.1. Resource context example

~~~json
{
  "resource_ref": "DEMO_ORDER_001",
  "tenant_ref": "DEMO_TENANT_A",
  "classification": "CONFIDENTIAL",
  "data_categories": ["PERSONAL_LOCATION"],
  "business_state": "IN_DELIVERY",
  "assigned_partner_ref": "DEMO_PARTNER_A",
  "policy_version": "ORDER_ACCESS_V2"
}
~~~

This metadata is illustrative and can itself be sensitive if it discloses case names or involved person IDs; never return the raw resource context directly to clients.

### 8.2. Ownership is not just comparing request IDs

If a client submits:

~~~json
{
  "order_id": "DEMO_ORDER_001",
  "owner_id": "DEMO_CUSTOMER_A"
}
~~~

that `owner_id` does not suffice to grant permissions. The backend must **fetch ownership from a trusted source** or verified tokens/claims bound to the resource.

### 8.3. Business state changes scope

Partners need destinations only while orders are in delivery. Once delivered, they may read receipts/summaries only while the purpose remains active; never leave address reads open forever.

### 8.4. Field-level sensitivity

An `OrderEntity` may contain both public product categories and personal addresses. Evaluating solely at the record level can return **too many fields**. Policies should produce **field projections** by purpose.

### 8.5. Data retained under legal hold

For HELD records, policies may allow a case reviewer to view scoped evidence while normal support agents lack raw access; retaining data never creates new usage permissions.

## 9. Business relationships and record scope

### 9.1. ReBAC in context-aware access

Relationships can look like:

~~~text
customer_A --owns--> order_001
partner_A --assigned_to--> shipment_001
agent_B --handles--> ticket_077
auditor_C --approved_for--> case_456
~~~

Relationships must have owners, validity windows, trusted sources, and revocation mechanisms.

### 9.2. BOLA/IDOR risk

For an endpoint:

~~~text
GET /orders/{orderId}/shipping-address
~~~

if it checks only the `DELIVERY_PARTNER` role, callers can swap `orderId` to view other orders. Context-aware policies must check **assignment on the exact resource at decision time**.

### 9.3. Relationships exist only within time windows

~~~text
assignment(active_from, active_until, status)
~~~

Never allow `ever_assigned=true` to become permanent read access.

### 9.4. Relationships can change concurrently

When a ticket transfers from agent A → B, A may have a request in flight. Define **consistent check points** (transactions, versioning, pre-release revalidation, or other mechanisms) to avoid races.

### 9.5. Tenant isolation

Both actor and resource must bind to tenants from trusted sources. Any cross-tenant sharing rule requires its own purpose and approval, never inferred from admin or reporting roles.

## 10. Session assurance and adaptive authentication

### 10.1. Sessions are not a single binary condition

A request can carry:

- Most recent authentication timestamp.
- Verified assurance method/tier.
- Token type.
- Expiration and revocation status.
- Additional assurance for sensitive actions.
- Session bindings or system-supported constraints.

These attributes help decide whether an operation **already permitted by business rules** needs step-up verification before running.

### 10.2. Step-up example

A support agent assigned to a ticket can view normal status. When requesting `DOWNLOAD_RAW_ATTACHMENT`, policy may require a sufficiently fresh authentication session or extra verification.

~~~text
IF actor has case permission
AND action == DOWNLOAD_RAW_ATTACHMENT
AND session assurance is insufficient:
    STEP_UP_REQUIRED
ELSE:
    evaluate remaining data and purpose policy
~~~

### 10.3. Step-up does not bypass authorization

After completing verification, **re-evaluate the entire policy**, including assignment, tenant, and resource. Successful step-up does not allow downloading attachments from someone else’s ticket.

### 10.4. Auth freshness must be defined

“Fresh login” must have an explicit meaning: timestamp source, clock tolerance, token constraints, and time limits per approved policy. Never hardcode a universal minute count as a legal or security standard for every system.

### 10.5. Session fixation and reuse

Never allow one principal’s or resource’s step-up result to be reused by another actor, another session, or out-of-scope operations. Bind properly to identity/session/action per security requirements.

## 11. Device posture: using verifiable signals

Device context can help protect sensitive raw operations:

- Managed device when policy requires.
- Verified security posture.
- Valid certificate/attestation.
- Endpoint risk alerts from monitoring systems.
- Applied environment policies.

### 11.1. Do not trust browser self-assertions

~~~json
{
  "managed_device": true
}
~~~

by itself is not proof of a managed device. Require verification from a **trusted posture source** whenever using this signal in decisions.

### 11.2. Posture freshness

A device marked compliant yesterday may be altered today. Policies must define **acceptable freshness and fallback behavior when the posture service fails** per action/risk.

### 11.3. Avoid forcing unnecessary device data collection

Building fingerprints from numerous hardware/browser properties creates user-tracking data. When a less granular signal satisfies the control, prefer that signal.

### 11.4. Fallback can reduce data exposure

If an actor holds business rights yet their device does not meet raw-access requirements, the system can:

- Allow only approved summaries/aggregates.
- Require switching to a managed environment.
- Require step-up or approval.
- Deny raw export.

Never default to allowing raw access merely for convenience.

## 12. Time, location, and network: choosing signals responsibly

### 12.1. Time

Work hours/shifts can be **supplementary context** for a task, not the sole grant condition. Off-hours requests may be legitimate during incidents and need an authorized exception mechanism.

### 12.2. Geographic location

Some workflows review access regions for risk assessment. However:

- IP geolocation can be inaccurate or very coarse.
- VPNs, roaming, and mobile networks shift apparent locations.
- Precise location can be sensitive personal data.
- Location-based anomaly guesses can falsely flag traveling staff.

Never treat client-sent IP addresses or coordinates as absolute proof of physical presence.

### 12.3. Minimizing location data

If a policy only needs to distinguish **access via the corporate gateway** from external paths, there is no need to store continuous GPS or user travel history.

### 12.4. Network trust

An `X-Forwarded-For` header is usable only when properly handled by trusted proxies configured against spoofing with a clear trust chain. Never use client-set HTTP headers to grant sensitive access.

### 12.5. Avoid vague conditions

~~~text
ALLOW if request comes from "safe location"
~~~

lacking a source, precision, or quantitative definition is hard to test and audit. Express concrete criteria with owners and handling for missing or wrong signals.

## 13. Risk-adaptive authorization: from signals to actions

**Risk-adaptive access** uses risk context to decide commensurate assurance requirements or restrictions.

### 13.1. Risk scores are not ground truth

Risk scores may originate from models/heuristics and carry false positives or evasion risks. Ensure:

- Which signals are permitted to be used is defined.
- Signals are evaluated for reliability and privacy.
- Model/rule versions are logged when appropriate.
- Bias, unfair blocking, and abuse possibilities are monitored.
- Inappropriate automated decisions for high-impact actions are restricted.

### 13.2. Mapping examples

| Access context | Possible action to consider |
|---|---|
| Valid business rights, low-sensitivity data | Show minimal projection |
| Valid rights, downloading sensitive raw data | Step-up/approval per policy |
| Assignment ended | DENY regardless of risk score |
| Session risk rises mid-export | Re-evaluate, pause, revoke, or narrow scope |
| Stale device signal | Re-check or require approved environment |
| Risk engine temporarily down | Safe fallback by risk and policy |
| Actor belongs to another tenant | DENY unless approved sharing rule exists |

### 13.3. Do not mix authentication with business rights

A user with low privileges, a low risk score, a managed device, and strong MFA still **must not** read another tenant’s data.

### 13.4. Explaining decisions

Safe reason codes can be returned:

~~~text
OUT_OF_RECORD_SCOPE
ASSURANCE_TOO_LOW
TEMPORARY_GRANT_EXPIRED
UNAPPROVED_PURPOSE
DEVICE_POSTURE_UNAVAILABLE
POLICY_VERSION_MISMATCH
~~~

Do not reveal details about data subjects or risk detection internals that help attackers evade controls.

## 14. Context and actions: VIEW differs from EXPORT

### 14.1. Varying impact levels

| Action | Impact | Context to verify |
|---|---|---|
| `VIEW_SUMMARY` | View minimal data | Ownership/assignment/purpose |
| `VIEW_MASKED_CONTACT` | Partial view | Field need and task |
| `READ_RAW_CONTACT` | View plaintext | Justification, assurance, scope |
| `UPDATE_DELIVERY_STATUS` | Business state change | Assignment, state transition, role |
| `BULK_EXPORT` | Large copy created | Approval, purpose, volume, recipient |
| `SHARE_WITH_PARTNER` | Third party receives data | Contract, partner assignment, retention |
| `RESTORE_BACKUP` | Can re-expose data | Privileged role, isolated env, lifecycle |
| `CHANGE_ACCESS_POLICY` | Widens permissions | Separation of duties, audit |
| `DELETE_DATA` | Data destruction | Retention/hold checks and authority |

### 14.2. Separate export into its own permission

An agent may view individual assigned orders, yet must not implicitly hold `EXPORT_ALL_ORDERS`. Bulk operations carry distinct risk contexts—not merely repeating `SELECT` indefinitely.

### 14.3. Volume is also context

An API allowing single-record queries can still be looped thousands of times. Where appropriate, evaluate **request volume, query patterns, and enumeration risk**, while avoiding logging raw IDs or excessive behavioral history.

### 14.4. Rate limits do not replace authorization

Rate limits slow abuse, yet even a single unauthorized record read is an access failure. Both **record/field checks** and appropriate rate limits are needed.

## 15. Context-aware responses: fewer fields rather than all-or-nothing DENY

### 15.1. Scoped permissions

For the same order, three actors may receive:

**Customer viewing their own order:**

~~~json
{
  "orderId": "DEMO_ORDER_001",
  "status": "IN_DELIVERY",
  "productGroup": "DEMO_CATEGORY"
}
~~~

**Assigned delivery partner:**

~~~json
{
  "orderId": "DEMO_ORDER_001",
  "destination": "FAKE_DESTINATION_FOR_ASSIGNED_PARTNER",
  "contactChannel": "APPROVED_CONTACT_ROUTE"
}
~~~

**Reporting workload:**

~~~json
{
  "reportPeriod": "DEMO_WEEK",
  "deliveredOrderCount": 120
}
~~~

Each projection is determined by **purpose, subject, action, and resource scope**, never by caller-selected fields.

### 15.2. Omit vs. mask

If reporting does not need email, **omit the field**. If support only needs partial email confirmation, policy may supply a masked representation. Never send raw data to the browser and mask in the UI.

### 15.3. Derived-only access

A system needing only to know **whether an order is eligible for delivery** can receive a boolean on authorized records rather than the full address. Even booleans can disclose information; record-level authorization and anti-enumeration remain necessary.

### 15.4. Aggregates also need disclosure review

Weekly/regional counts can reveal small-group behavior. Overlapping queries and differencing across reports also require policies when risky.

### 15.5. PEP must enforce projection server-side

An `ALLOW_WITH_LIMITS` decision means nothing if the controller still serializes `OrderEntity`. Contract tests must catch newly exposed fields automatically.

## 16. Context in asynchronous requests

An API may enqueue a task, yet permissions can change before a worker runs it.

### 16.1. Do not copy full context indefinitely

An event need not attach the full access token, device fingerprint, request body, or permission tables. Instead, include:

- Verified job/actor reference.
- Approved purpose/operation ID.
- Scope version.
- Expiration.
- Policy/approval reference.
- Minimal record identifier.

Protect this metadata as well, since it can still be sensitive.

### 16.2. Re-evaluate at execution time

~~~text
T1: Agent A is assigned the ticket and requests an export.
T2: Ticket is reassigned to Agent B.
T3: Export worker actually runs.
~~~

If the job lacks an appropriate exception approval and still trusts the T1 assignment, it could export data to A after A lost access. Define **authorization at job creation and at execution/link issuance**, specifying which conditions must remain valid.

### 16.3. Avoid long-lived tokens in queues

An expired token must not be reused simply because a worker runs late. Use workload identities and scoped/TTL-bound delegations, re-checking permissions as needed.

### 16.4. Event recipients also have scope

A `REPORTING` consumer should not receive a full `CustomerEntity` simply because it is internal. Event schemas and subscription permissions are enforcement points.

## 17. Service-to-service, partners, and workload permissions

### 17.1. A workload is a subject

Notification Service, Retention Worker, Export Job, and AI Tools all have identities/purposes/scopes. **Internal service** does not mean **trusted for all data**.

### 17.2. Illustrative permissions

| Workload | Purpose | Narrow permissions |
|---|---|---|
| Notification | Send permitted order alerts | Necessary channel/contact reference |
| Delivery | Deliver assigned shipment | Destination for active shipment |
| Reporting | Operational reporting | Approved aggregate views |
| Retention | Manage lifecycles | Scoped lifecycle actions; no arbitrary export |
| Backup | Operational backup/restore | Privileged operation separated from `READ_RAW` |
| CI runner | Build/test | Repo/job scope; no production secrets by default |
| Partner adapter | Contracted tasks | Partner assignment and access window |
| AI tool gateway | Ticket support | Retrieval/tool scope per actor and case |

### 17.3. Mutual authentication does not replace authorization

A service authenticated via mTLS or workload identity still needs permissions per data asset, field/record, and purpose.

### 17.4. Partners have contracts and assignments

Partner A needs data only for orders assigned to A. Recipients cannot self-assert `partner_id` to unlock access. **Once data is sent to a partner**, retention, onward sharing, and copy revocation follow applicable conditions.

### 17.5. CI/CD and admin contexts

A CI job triggered by an untrusted pull request should not hold production deployment rights or sensitive secrets. Evaluate source trust, job identity, environment, approvals, and expiry.

### 17.6. Revoked workload identities

When a service’s token/role is revoked, evaluate caches, sessions, and downstream jobs. Rotating credentials does not make previously exported copies vanish.

## 18. Policy-as-code: defining rules and context sources

A well-governed policy must state **trusted signal sources, permitted operations, output limits, time windows, and accountable owners**.

### 18.1. Illustrative YAML

~~~yaml
policy_id: ORDER_CONTEXT_ACCESS_V1
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owner: order_data_owner
approval_state: NEEDS_REVIEW
resource:
  asset_id: commerce.orders
  classification: CONFIDENTIAL
action: READ_DELIVERY_DESTINATION
purpose_id: PHYSICAL_DELIVERY
subject:
  required_role: DELIVERY_PARTNER
  identity_source: VERIFIED_WORKLOAD_OR_USER_SESSION
relationship:
  type: ACTIVE_ASSIGNMENT
  source: FULFILLMENT_ASSIGNMENT_REGISTRY
  tenant_match_required: true
resource_state:
  allowed: [DISPATCHED, IN_DELIVERY]
context_requirements:
  session:
    minimum_assurance: POLICY_DEFINED
    allow_expired_grant: false
  device:
    applicable: WHEN_REQUIRED_FOR_RAW_ACCESS
    source: APPROVED_POSTURE_SERVICE
  risk:
    source: APPROVED_RISK_SIGNALS
    may_require_step_up: true
  freshness:
    assignment: REVALIDATE_AT_ACCESS
    session: POLICY_DEFINED
output_obligations:
  record_scope: ASSIGNED_ACTIVE_ORDER
  field_allowlist:
    - orderId
    - approvedDeliveryDestination
    - necessaryContactChannel
  bulk_export: DENIED
  log_raw_payload: false
error_policy:
  missing_assignment_source: DENY_AND_ALERT
  unknown_field_label: REVIEW_REQUIRED
  risk_service_unavailable: SAFE_FALLBACK_PER_ACTION
lifecycle:
  grant_revocation_check: true
  recipient_retention_policy_ref: RET_DELIVERY_TASK_V1
review_triggers:
  - NEW_FIELD
  - NEW_PURPOSE
  - NEW_RECIPIENT
  - DEVICE_POLICY_CHANGE
  - ASSIGNMENT_SCHEMA_CHANGE
  - SESSION_POLICY_CHANGE
  - RISK_MODEL_CHANGE
  - RETENTION_CHANGE
~~~

This is an **example schema**, not a configuration executed automatically by any policy engine. `NEEDS_REVIEW` indicates final approval is missing; `POLICY_DEFINED` placeholders must be replaced with concrete policy-specific criteria.

### 18.2. Policies need more than a single allow condition

Express as well:

- **Prohibited** actions and fields.
- Record scope, field projection, query/volume limits.
- Context freshness and session assurance.
- Behavior when PIP/PDP sources fail.
- Purpose, recipient, onward sharing, retention.
- Approvers, versions, audits, and review triggers.

### 18.3. Policy drift

YAML definitions can diverge from real rights in IAM, APIs, databases, brokers, or BI. When roles and schemas change, run **version checks, integration tests, and effective grant reviews**, not just policy syntax checks.

## 19. Java/Spring Boot: service-layer enforcement

The following examples are **Java/Spring Boot-style pseudocode** to illustrate structure. They lack full repository implementations, dependency injection, transactions, exception handlers, or Spring Security configs required for production.

### 19.1. Task-specific DTOs

~~~java
record DeliveryDestinationResponse(
    String orderId,
    String destination,
    String contactChannel
) {}

record ContextAccessRequest(
    String resourceId,
    String action,
    String approvedPurposeId
) {}
~~~

The DTO omits the full `OrderEntity`, preventing newly added out-of-purpose fields from leaking automatically.

### 19.2. Do not trust actor from request body

~~~java
// Pseudocode: actor comes from authenticated security context.
@GetMapping("/delivery/orders/{orderId}/destination")
public DeliveryDestinationResponse destination(
        @PathVariable String orderId) {
    AuthenticatedActor actor =
        authenticatedActorResolver.requireCurrentActor();
    return deliveryService.readDestination(actor, orderId);
}
~~~

Never use client-supplied `partner_id` or `tenant_id` as proof of permission.

### 19.3. Checking context and projection

~~~java
public DeliveryDestinationResponse readDestination(
        AuthenticatedActor actor,
        String orderId) {

    OrderMetadata metadata = orderRepository.findTrustedMetadata(orderId)
        .orElseThrow(NotFoundException::new);

    AccessContext context = contextBuilder.fromTrustedSources(
        actor,
        metadata,
        "READ_DELIVERY_DESTINATION",
        "PHYSICAL_DELIVERY"
    );

    AccessDecision decision = policyDecisionPoint.evaluate(context);

    if (decision.type() == DecisionType.STEP_UP_REQUIRED) {
        throw new StepUpRequiredException();
    }

    if (!decision.allows("READ_DELIVERY_DESTINATION")) {
        throw new AccessDeniedException("Not authorized");
    }

    // Revalidate assignment/status using suitable consistency controls.
    var data = orderRepository.readAssignedDeliveryProjection(
        actor.verifiedPartnerId(),
        orderId,
        decision.verifiedScope()
    ).orElseThrow(NotFoundException::new);

    return deliveryMapper.applyApprovedProjection(data, decision);
}
~~~

### 19.4. Avoid loading raw data before authorization

If a controller loads the full `OrderEntity` and logs debug output, data may leak into logs before being denied. Fetch **metadata needed for the decision**, then query the **exact field projection and record scope**; test both success and error paths.

### 19.5. Step-up requires re-evaluation

Once a user completes step-up, re-check **assignment, tenant, purpose, expiry, and resource state**; never use a stale decision to bypass changes.

### 19.6. Errors must also minimize data

Never return raw emails, addresses, tokens, or ticket lists in error responses. Use error codes and safe trace references. Return HTTP 403/404 consistently to avoid revealing out-of-scope object existence when that poses a risk.

## 20. Database: records, columns, views, and direct access

### 20.1. Scoped queries

~~~sql
-- Illustrative PostgreSQL-like SQL.
SELECT
    o.order_id,
    o.shipping_address,
    o.necessary_contact_channel
FROM orders o
JOIN active_delivery_assignments a
  ON a.order_id = o.order_id
WHERE o.order_id = :requested_order_id
  AND o.tenant_id = :verified_tenant_id
  AND a.partner_id = :verified_partner_id
  AND a.status = 'ACTIVE'
  AND o.order_status IN ('DISPATCHED', 'IN_DELIVERY');
~~~

Verified parameters must come from server-side trusted identity/context. The query is only one enforcement layer; session assurance and purpose still require verification.

### 20.2. Row-Level Security

RLS can strengthen row restrictions by tenant/actor, provided you check:

- Which owner/admin roles bypass RLS?
- Can session attributes be overwritten by clients?
- Does the connection pool reset context between requests?
- Are UPDATE/DELETE/INSERT covered properly?
- Can views, functions, or alternate accounts bypass it?
- Are field/column permissions restricted?

**RLS does not handle purpose limitation or output projection on its own.**

### 20.3. Aggregate views for BI

~~~sql
CREATE VIEW order_reporting_summary AS
SELECT product_group, order_status, COUNT(*) AS order_count
FROM orders
GROUP BY product_group, order_status;
~~~

A reporting role may be granted `SELECT` only on approved views, not raw fields. Still evaluate **tenant isolation, small groups, and inference risks** before output.

### 20.4. Direct database access is a bypass path

APIs may enforce properly while a notebook/BI service account holding `SELECT` on raw tables bypasses them. Review effective grants and every export path.

### 20.5. Consistency

Assignments can change immediately after a service check. Use **conditional queries, row locks, transaction snapshots, or version checks** depending on the consistency model. Never claim a check at request start guarantees truth at request end.

## 21. TOCTOU: context changing between check and use

**Time-of-check to time-of-use (TOCTOU)** occurs when facts producing an ALLOW decision no longer hold when the operation executes.

### 21.1. Example

~~~text
T1: Partner A is assigned order_1.
T2: PDP returns ALLOW.
T3: order_1 transfers to Partner B.
T4: Export worker sends the address to Partner A.
~~~

If policy requires an active assignment at data release time, this flow is flawed.

### 21.2. Prevention approaches

- Conditional queries bound to the active assignment.
- Optimistic version checks or locks.
- Short-lived scoped grants plus revalidation.
- Workers re-evaluating permissions at run time.
- Re-checking before downloads or sensitive stream segments.
- Job cancellation/revocation.
- Transactional outbox or suitable state synchronization.

A single distributed transaction across all DBs, brokers, vendors, and browsers is impossible. Document the **consistency model and residual risk**.

### 21.3. Streaming and WebSockets

A stream permitted at connection time can lose authorization mid-session. Evaluate needs for **milestone/event-driven re-evaluation**, short lifetimes, and halting raw emission per policy.

### 21.4. Exports and download links

Approving a job at request time differs from permissions when the job runs and the file is downloaded. Long-lived signed URLs or cached files make revocation hard to enforce. Bind to the exact actor/action/scope with appropriate expirations.

## 22. Authorization caching and revocation

### 22.1. Signals prone to staleness

- Role/team memberships.
- Assignments/ownership.
- Session assurance and expiry.
- Device posture.
- Risk scores.
- Resource classification.
- Purpose/policy versions.
- Tenant relationships.

### 22.2. Cache keys and invalidation

Account for:

~~~text
subject
resource / record scope
action
purpose
policy version
relevant session/context version
~~~

A cache keyed only on `user_id` might reuse `order_A`’s ALLOW for `order_B`. Even adding fields to the key is insufficient when assignments change; use **invalidation, TTLs, or cache bypass** based on risk.

### 22.3. Response caches

Even when the PDP denies properly, a CDN/API cache can still serve another actor’s cached raw response. Partition caches by identity/tenant and data type; avoid caching raw data where access cannot be controlled.

### 22.4. Revocation lag

Define and test the revocation model across IAM, tokens, PDP caches, DB sessions, async jobs, and download links. Never promise instant universal revocation if the system does not guarantee it.

### 22.5. Test

~~~text
GIVEN actor can read resource_A at T1
WHEN assignment is revoked at T2
THEN access stops allowing according to documented revocation semantics
AND old response/cache does not expose data outside scope
~~~

## 23. Missing signals, outages, and safe fallbacks

### 23.1. Failures to anticipate

- Assignment registry timeout.
- Device posture unavailable.
- Risk source returns UNKNOWN.
- Policy store lacks version.
- Session/token verifier failure.
- Resource lacks a data label.
- Network header did not traverse a trusted proxy.

### 23.2. Never auto-fail-open

| Situation | Handling to consider |
|---|---|
| Actor unverified | DENY |
| Ownership/assignment unverified | DENY/defer |
| Sensitive field lacks policy | DENY/review |
| Risk service fails on raw export | Step-up/defer/deny per policy |
| Mandatory device posture missing | Do not grant raw access |
| Approved aggregate safely servable | Degraded read-only if pre-approved |
| Policy store failure | Time-bounded scoped cached approved policy, or deny |

### 23.3. Break-glass differs from service outages

Emergency access needs a dedicated workflow with **identity, reason, scope, expiry, monitoring, and post-review**—not auto-enabling whenever risk/PDP times out.

### 23.4. Do not let outages extend a grant indefinitely

Cached allows in degraded mode must have clear time bounds and scope limits. Unknown never means forever-allow or keeping every context signal active forever.

### 23.5. Safe errors

Never log full PDP inputs, tokens, or fingerprints to debug outages. Use metadata, reason codes, trace references, and scoped audits.

## 24. Protecting context signals themselves

### 24.1. Attributes that can be sensitive

- Locations, IPs, movement history.
- Device serials, fingerprints, app inventories.
- Sign-in patterns, interaction behavior.
- Actor–customer/ticket relationships.
- Case assignments.
- Risk scores or security alerts.

### 24.2. Context necessity table

| Control | Potentially sufficient signal | Not needed by default |
|---|---|---|
| Actor authentication | Verified identity/session | GPS history |
| Partner check | Assignment from trusted service | Full customer profile |
| Step-up | Auth time/assurance level | Continuous audio/video |
| Managed device | Verified posture status | Full personal device inventory |
| Access gateway | Trusted route context | Full location history |
| Abuse monitoring | Safe event metadata | Raw request bodies |

### 24.3. Dedicated purpose and retention

Context signals are datasets needing **purpose, classification, owner, readers, recipients, retention, and cleanup**. Never retain them forever simply by calling them “security telemetry.”

### 24.4. Reducing granularity

If only a pass/fail device posture from a verifiable source is needed, do not store serial numbers and installed app lists. If only trusted-gateway origin is needed, do not collect user coordinates.

### 24.5. Accuracy and fairness

GeoIP, risk scores, device types, or work hours carry false positives and can disproportionately affect users. Designs need **explainability, review, and legitimate exception handling**.

### 24.6. Avoid using security as an excuse for over-monitoring

Reducing unnecessary behavioral or device collection is itself part of **data minimization**; context-aware access does not mean maximizing the number of collected signals.

## 25. Logging, auditing, and monitoring

### 25.1. Suitable audit metadata

~~~json
{
  "event_type": "ACCESS_DECISION",
  "actor_reference": "DEMO_ACTOR",
  "resource_reference": "DEMO_ORDER",
  "action": "READ_DELIVERY_DESTINATION",
  "purpose_id": "PHYSICAL_DELIVERY",
  "policy_version": "ORDER_CONTEXT_ACCESS_V1",
  "decision": "DENY",
  "reason_code": "OUT_OF_ASSIGNMENT",
  "occurred_at": "2026-01-01T10:00:00Z"
}
~~~

Never log raw addresses, tokens, MFA codes, cookies, device fingerprints, or request bodies.

### 25.2. Do not log full PDP inputs

PDP inputs can carry sensitive context; debug logging raw inputs easily duplicates PII. Use **audit allowlists**, access scopes, and dedicated retention.

### 25.3. Audits also require authorization

A security auditor may need case/time-scoped metadata, not all customer records by default. Event references can still link to individuals.

### 25.4. Decisions and enforcement outcomes

If the PDP returns DENY yet a cached file is downloaded, auditing only the decision is insufficient. Where possible, correlate **decision references, enforcement results, and data egress**, without raw payloads.

### 25.5. Metrics need context

Rising denials may stem from client bugs, policy drift, assignment changes, or abuse; never conclude high denials automatically mean strong security or active attackers.

## 26. Sharing, BI, and recipient permissions

### 26.1. Recipient is context

The same report may go to Operations BI, Partners A/B, vendors, and public dashboards, yet **purpose, record scope, allowed dimensions, exports, and retention** differ.

### 26.2. Bulk export separated from view

An actor allowed to view a dashboard does not automatically receive raw CSVs or public share links. Separately check approval, volume, exact output contract, recipient, and download rights.

### 26.3. Compute aggregates at the source

If only weekly counts are needed, do not export emails/addresses to BI. Still, small-group aggregates or overlapping queries can disclose information and require disclosure review.

### 26.4. Download links

Signed URLs or temporary files must restrict actor/scope/time and download rights by architecture. Long-lived links are hard to revoke after role changes.

### 26.5. Downstream copies

Revoking an API does not erase CSVs, BI extracts, notebook artifacts, or vendor copies. Maintain retention/deletion and copy-handling workflows per copy.

## 27. Retention, legal holds, backups, and test environments

### 27.1. Access restriction does not replace deletion

A restricted record can still exist in DBs, logs, caches, backups, and exported files. Retention governs **when grounds to retain remain**, whereas context-aware access governs **who may use which parts**.

### 27.2. Held data does not automatically permit raw access

Legal holds may require preserving specific evidence without allowing every support agent, BI service, or AI tool to re-read raw evidence. Reviewers require proper case scope, permissions, and purpose.

### 27.3. Restores must apply current context

Backups may hold old permissions, assignments, or deleted data. Upon restore, reconcile:

- Effective access policies/roles.
- Deletion/restriction ledgers.
- Active holds and case scopes.
- Tenant/assignment states.
- Field classifications and retention.

Never reopen data access merely because an old snapshot was validly created.

### 27.4. Non-production

Developers need to test, without default rights to production PII. Use **synthetic fixtures** whenever possible. Where approved exceptions allow production-derived data, bound fields, records, environments, recipients, and durations, and enforce cleanup.

### 27.5. Permission bypass paths

An API may filter raw addresses properly while an employee downloads them via APM, object storage, or backups. Enforce authorization and data minimization across **everywhere data is replicated or observed**.

## 28. Context-aware AI, RAG, and tool authorization

### 28.1. Prompts are not policy engines

A system prompt saying “only view the user’s tickets” does not replace checks at **retrievers, vector stores, tool gateways, and domain services**.

### 28.2. Retrieval scope

~~~text
GIVEN actor belongs to tenant_A
AND document_B belongs to tenant_B
WHEN retrieval executes
THEN document_B is excluded from retrieved context
AND no tool call can bypass that boundary
~~~

Do not check only the generated answer. If raw `document_B` enters the prompt and the model omits mentioning it, the data has already crossed an unauthorized boundary.

### 28.3. Prompt minimization

If a support assistant only needs ticket status, the context builder should not include `shipping_address`, `payment_reference`, and full support notes by default.

### 28.4. Adaptive tool rights

An AI agent may use `READ_TICKET_SUMMARY`, whereas `EXPORT_CASE_DATA` or `SEND_EMAIL_TO_CUSTOMER` requires separate permissions/approvals by actor, resource, and purpose.

### 28.5. Providers are recipients

When sending data to external AI providers, review which data, purpose, contract/configuration, retention, and onward sharing apply. Never assume a given provider always retains or always deletes data without verifying configuration.

### 28.6. Safe auditing

Do not log raw prompts containing PII to explain a denied tool call. Use action, purpose, resource reference, policy version, and suitable reason codes.

## 29. Threat model for context-aware access

| Threat | Weakness | Suggested control |
|---|---|---|
| Header spoofing | Trusting client-provided role/IP | Trusted identity and proxies |
| BOLA/IDOR | Checking role only | Per-object ownership/assignment |
| Cross-tenant leak | Missing tenant filter in queries | Scoped queries/RLS and tests |
| Attribute tampering | Client self-asserts posture/purpose | Verified PIP sources |
| Stale permissions | ALLOW cached too long | Invalidation/revalidation |
| TOCTOU | Assignment changes before emission | Transactions/version checks |
| PDP outage fail-open | UNKNOWN turns into ALLOW | Safe fallbacks |
| Overbroad admin | Admins get `READ_RAW` | Separate admin and data permissions |
| Bulk enumeration | Looping `READ_ONE` repeatedly | Record checks and volume controls |
| UI-only masking | API still returns raw | Server projections |
| Shared service accounts | Shared workload permissions | Separate identities, narrow scopes |
| Decision/enforcement gap | PEP skips obligations | Integration assertions |
| Audit data leak | Logging full context | Audit allowlists/redaction |
| Privacy over-collection | Risk engine collects continuous GPS | Context necessity reviews |
| AI tool bypass | Prompt treated as permission | Tool-side policies |
| Restore/replay old state | Rights/deletions reversed | Lifecycle reconciliation |

### 29.1. Five questions for threat modeling

1. Can context signals be **spoofed or made stale**?
2. Can an actor have the right role yet the **wrong record/field/purpose**?
3. Can the PDP decide properly while the **PEP fails to enforce all obligations**?
4. Do copies or signed links persist after **revocation**?
5. Are context signals themselves collected, stored, or shared **excessively**?

### 29.2. Context-aware controls do not replace baseline security

MFA, mTLS, or risk scores cannot fix a SQL query missing a tenant filter or an API serializing full entities. Prioritize fixing **identity, authorization, data minimization, and enforcement**.

## 30. Context-aware access test suite

The following tests are **specifications**, not execution results from a real system. Use synthetic records and test principals; never use production personal data to construct risky conditions.

### 30.1. Right role, wrong assignment

~~~text
GIVEN partner_A has DELIVERY_PARTNER role
AND order_B is assigned only to partner_B
WHEN partner_A requests order_B destination
THEN access is denied
AND no raw destination appears in response or logs
~~~

### 30.2. Assignment changed after check

~~~text
GIVEN partner_A is assigned order_A at T1
WHEN order_A is reassigned before sensitive bytes are released
THEN the required context is revalidated
AND partner_A does not receive data outside current scope
~~~

### 30.3. Wrong tenant

~~~text
GIVEN support_agent belongs to tenant_A
WHEN it requests tenant_B resources
THEN access is denied across GET, SEARCH, EXPORT and DOWNLOAD
~~~

### 30.4. Step-up does not replace permissions

~~~text
GIVEN actor is not assigned ticket_B
WHEN actor completes strong authentication
THEN access to ticket_B remains denied
~~~

### 30.5. Step-up in the right workflow

~~~text
GIVEN actor has approved case permission
AND raw evidence download requires recent assurance
WHEN session assurance is insufficient
THEN step-up is required
AND no raw evidence is emitted before successful reevaluation
~~~

### 30.6. Spoofed device signal

~~~text
GIVEN caller sends managed_device=true as client JSON
WHEN no trusted posture verification exists
THEN it does not gain privileged raw access
~~~

### 30.7. Spoofed IP/header

~~~text
GIVEN client injects an untrusted forwarded IP header
WHEN network trust policy evaluates access
THEN the header cannot grant privileged access
~~~

### 30.8. PIP unavailable

~~~text
GIVEN assignment registry is unavailable
WHEN partner requests a raw shipping_address
THEN policy-defined safe fallback is applied
AND raw address is not disclosed
~~~

### 30.9. Policy version drift

~~~text
GIVEN policy v2 removes raw contact permission
WHEN one service still loads policy v1
THEN deployment/runtime checks detect the mismatch
AND old permission is not silently treated as current
~~~

### 30.10. Adding a new field

~~~text
GIVEN orders adds recipient_personal_note
WHEN partner calls the existing API
THEN this field is absent until an independent approval
~~~

### 30.11. Expired JIT

~~~text
GIVEN JIT privilege expires at time T
WHEN the actor accesses raw data at or after T
THEN privileged action is denied
AND stale authorization cache does not allow it
~~~

### 30.12. Wrong action

~~~text
GIVEN actor has VIEW_MASKED_CONTACT only
WHEN actor requests EXPORT_RAW_CONTACT
THEN export is denied
~~~

### 30.13. Cache isolation

~~~text
GIVEN tenant_A previously receives a cached response
WHEN tenant_B requests an unrelated resource
THEN no cache key collision leaks tenant_A data
~~~

### 30.14. Long-lived stream

~~~text
GIVEN a stream starts under valid permission
WHEN access is revoked during the stream
THEN further restricted events stop according to the
     documented revocation model
~~~

### 30.15. Async job after revocation

~~~text
GIVEN an export job was requested before assignment changed
WHEN the job runs or the file is downloaded after revocation
THEN required context is revalidated at the right boundary
~~~

### 30.16. Risk service failure

~~~text
GIVEN bulk export depends on approved risk signals
WHEN the risk service becomes unavailable
THEN safe fallback is used
AND actor cannot force ALLOW by omitting risk fields
~~~

### 30.17. Logging privacy

~~~text
GIVEN synthetic context contains FAKE_PRIVACY_MARKER_ADDRESS_A
WHEN allow, deny, timeout and error paths execute
THEN raw marker is absent from unauthorized logs and traces
~~~

### 30.18. Mismatched purpose and recipient

~~~text
GIVEN reporting workload is approved for aggregate counts
WHEN it asks for customer_email under marketing purpose
THEN access is denied
~~~

### 30.19. AI tool isolation

~~~text
GIVEN tenant_A assistant queries a ticket
WHEN retrieval/tool execution runs
THEN tenant_B documents and unapproved raw fields are excluded
     before model input is assembled
~~~

### 30.20. Context minimization

~~~text
GIVEN device policy only requires verified managed-device status
WHEN access decision executes
THEN unnecessary full device inventory and GPS history
     are not collected or retained
~~~

### 30.21. Database bypass

~~~text
GIVEN reporting_db_role can only select from approved aggregate view
WHEN it directly selects orders.customer_email
THEN access is denied
~~~

### 30.22. Restore/replay

~~~text
GIVEN old snapshot contains now-restricted data
WHEN restoring or replaying old events
THEN current authorization and deletion rules are reconciled
AND old permissions do not reopen restricted data
~~~

### 30.23. Legitimate flows still work

~~~text
GIVEN partner_A is assigned order_A
AND its purpose, session and scope satisfy policy
WHEN it requests the approved delivery projection
THEN only necessary fields are returned
AND the legitimate task remains available
~~~

### 30.24. Note on coverage

A DENY test at the controller does not prove the database, GraphQL endpoint, batch exports, broker, or object storage are protected. Maintain a scoped **matrix of enforcement points and data paths**.

## 31. Metrics, observability, and evidence

| Metric | Question to answer |
|---|---|
| Policy decision coverage | Which API/export/DB paths have PEPs? |
| Field projection compliance | Are any fields outside the allowlist? |
| BOLA/cross-tenant findings | Is there out-of-scope record/tenant access? |
| Context source freshness | Are signals sufficiently fresh? |
| PDP/PIP error rate | Is the decision pipeline stable? |
| Step-up completion/failure | Are controls causing false denials? |
| False-deny/false-allow findings | Under what cases does the policy err? |
| Revocation propagation lag | How long does revocation take? |
| Decision cache age | Does ALLOW persist after changes? |
| Bulk export count/volume | Are there large out-of-duty operations? |
| Policy drift | Which services run stale versions? |
| Unreviewed context signals | Which signals lack purpose/retention? |
| Audit raw field exposure | Do logs hold excess raw context? |
| AI/tool scope violations | Are retrievals/tools exceeding permissions? |
| Partner review coverage | How far are partner permissions reviewed? |
| Accessibility/false positives | Are valid actors unduly blocked? |

### 31.1. Illustrative evidence

~~~json
{
  "test_id": "CONTEXT_ASSIGNED_ORDER",
  "policy_version": "ORDER_CONTEXT_ACCESS_V1",
  "result": "PASS",
  "enforcement_points": ["api_service", "scoped_query"],
  "fixture_type": "SYNTHETIC",
  "raw_sensitive_data_in_evidence": false
}
~~~

**PASS applies only at the observed enforcement points**; it does not prove every dataflow is leak-free.

### 31.2. Do not use metrics to over-collect

Use reason codes, aggregate counts, and policy IDs wherever possible; never store raw GPS, device fingerprints, or request bodies just to build security dashboards.

### 31.3. Decisions and outcomes

Monitor both **decisions** and **enforcement**. If the PDP denies while cached files remain downloadable, decision metrics alone will miss it.

## 32. Case study: Order Platform

### 32.1. Context

The system includes Customer Web/Mobile, Order Service, Orders DB, Delivery API, Support Portal, Finance Adapter, BI, Logs/APM, Backup/Test, and an AI Support Assistant.

~~~text
order_id
tenant_id
customer_id
product_group
order_status
customer_email
recipient_phone
shipping_address
payment_reference
support_note
assignment_id
completed_at
~~~

### 32.2. Initial design

- All support agents view all tickets due to the `SUPPORT_AGENT` role.
- Partners hold `orders.read` scope and pass arbitrary `order_id`.
- Controllers serialize the entire `OrderEntity`.
- BI holds `SELECT *` on `orders`.
- HTTP filters log raw bodies to APM.
- Export jobs run after assignments expire.
- When the policy service times out, code defaults to ALLOW.

### 32.3. Risks

1. BOLA/IDOR from missing assignment checks.
2. Raw PII exposed via full entity serialization.
3. Cross-tenant data access.
4. Stale permissions used in async jobs.
5. Fail-open when context is missing.
6. BI, APM, and backups acting as raw bypass paths.
7. Security telemetry collecting excessive location/behavioral data.
8. PDP policies not consistently enforced by PEPs.

### 32.4. Target design

| Subject | Action | Context and output |
|---|---|---|
| Customer | `READ_OWN_ORDER_SUMMARY` | Ownership, tenant, DTO summary |
| Delivery Partner | `READ_ASSIGNED_DESTINATION` | Active assignment, state, purpose, projection |
| Support Agent | `READ_ASSIGNED_TICKET` | Ticket assignment, field scope |
| Finance Operator | `READ_PAYMENT_REFERENCE` | Transaction scope, financial purpose, assurance |
| Reporting Workload | `READ_APPROVED_AGGREGATE` | Approved view, no raw contacts |
| SRE | `VIEW_OPERATIONAL_METADATA` | Health/metrics, no PII by default |
| Retention Worker | `APPLY_LIFECYCLE_ACTION` | Approved policies/holds, scope/version |
| AI Support Tool | `SUMMARIZE_ASSIGNED_CASE` | Retrieval/tool scope, minimal context |
| Backup Operator | `CONTROLLED_RESTORE` | Privileged flow, reconcile current rights |

### 32.5. Partner flow

~~~mermaid
flowchart TD
    A["Partner requests destination"] --> B["Verify identity/session"]
    B --> C["Resolve tenant + active assignment"]
    C --> D["Fetch metadata + purpose policy"]
    D --> E{"Context and assurance valid?"}
    E -- "No" --> F["DENY / safe challenge"]
    E -- "Yes" --> G["Scoped DB query"]
    G --> H["Server field projection"]
    H --> I["Minimal response + safe audit"]
~~~

### 32.6. When assignment changes

At T1 Partner A delivers `order_123`; at T2 it is reassigned to Partner B. After T2, A must not continue reading raw destinations simply because the token has not expired. Revalidate under the consistency model.

### 32.7. When adding a field

A new field `delivery_personal_note` does not enter partner responses or BI automatically. Data owners must review category/necessity and update policies/contracts only if genuinely required.

### 32.8. When reports add grouping dimensions

BI needs only weekly counts, yet a report grouped by tiny regions can reveal membership. Context-aware policies need both recipient scope and **disclosure reviews**.

### 32.9. Phased rollout

1. Inventory actors, assets, APIs, events, DBs, logs, and downstream recipients.
2. Classify/label fields and map purpose–necessity.
3. Define permissions by action, assignment, state, session, and source trust.
4. Separate DTOs, scoped queries, and aggregate views.
5. Implement PEP/PDP/PIP scaled appropriately.
6. Handle cache invalidation, TOCTOU, async jobs, and outages.
7. Review service grants, BI/exports, partners, and AI tools.
8. Test allow/deny, wrong tenants, fields, devices, expiry, logs, and restores.
9. Monitor drift, revoke stale access, and check egress.
10. Re-review when schemas, purposes, risk signals, or recipients change.

### 32.10. Do not just add a risk engine

If the application still has BOLA and `SELECT *`, adding MFA/device signals does not fix the root flaw. **Record/field/purpose minimization must be solved alongside enforcement.**

## 33. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Holding a role is enough | Ignores assignment/tenant | ReBAC/record context |
| MFA unlocks all records | Assurance is not permission | Re-check scope |
| Low risk permits raw export | Purpose may still be wrong | Necessity and permissions |
| Trusting VPN/VPC | Workloads can be compromised | Verified identities and per-resource checks |
| Client sends `managed_device=true` | Spoofed signal | Trusted posture |
| IP equals certain location | GeoIP errors/VPNs | Use bounded signals |
| Collecting full GPS for security | Context over-collected | Signal minimization |
| ALLOW then returning full entity | Out-of-purpose fields | Server projection |
| UI hiding equals safety | API still raw | Wire-level checks |
| JWT `orders.read` for all orders | BOLA | Per-record checks |
| Checking only at async job creation | Permissions change | Re-evaluate at run/download |
| Indefinite ALLOW cache | Stale rights | TTL/invalidation |
| Pre-query assignment check is atomic | TOCTOU | Conditional queries/versions |
| Policy failure defaults to ALLOW | Fail-open | Safe fallbacks |
| Unknown field becomes PUBLIC | New schema leaks PII | Deny/review |
| PDP emits limits, PEP skips them | Enforcement gap | Contract/integration tests |
| BI SELECT-only is narrow | SELECT on raw table still leaks | Views/projections |
| One device posture lasts forever | Context changes | Freshness/re-checks |
| Step-up applies to all actions | Wrong scope elevation | Bind action/session |
| Logging full context | Creates sensitive copies | Audit allowlists |
| Admins always get `READ_RAW` | Overly broad privileges | Separation of duties |
| Partner API key views all orders | Wrong assignment | Task scoping |
| AI prompt acts as authorization | Tools can bypass | Tool-side policies |
| Old restores served immediately | Stale rights/resurrection | Reconcile lifecycle |
| High denial rate is good | Possible false positives | Monitor contextually |
| Testing only happy paths | Bypasses go undetected | Negative tests |
| YAML policy alone suffices | Runtime may differ | Effective enforcement QA |

## 34. Practice exercise: Context-aware access for Order Platform

**Scenario:** Order Platform serves customers, support, delivery partners, BI, and AI tools. Currently the backend checks only roles, and responses serialize full entities.

### 34.1. Requirements

1. Inventory actors, resources, fields, classifications, purposes, and actions.
2. List at least eight context attributes with **trusted sources, freshness, and retention**.
3. Design a `READ_ASSIGNED_DELIVERY_DESTINATION` policy enforcing tenant/assignment/state.
4. Create a `DOWNLOAD_CASE_EVIDENCE` policy with appropriate step-up/approval.
5. Explain why step-up does not grant access to other tickets.
6. Specify behavior when assignment PIP/PDP is unavailable.
7. Design scoped SQL queries and DTOs returning only needed fields.
8. Write distinct response contracts for customers, partners, and BI.
9. Describe races between checks and assignment changes, plus anti-TOCTOU controls.
10. Design revocation/cache expiry tests.
11. Propose ways to stop collecting unnecessary GPS/device fingerprints.
12. Design audits without logging raw signals.
13. Write negative tests for BOLA, tenant, field, action, time, device spoofing, and async exports.
14. Handle retention/legal holds, backup restores, and AI tool scopes.
15. Propose acceptance metrics and evidence.

### 34.2. Policy direction

~~~text
ALLOW READ_DELIVERY_DESTINATION
IF:
    actor is a verified delivery partner
    actor and order belong to permitted tenant scope
    active assignment exists for requested order
    order is in delivery stage requiring destination
    purpose is approved PHYSICAL_DELIVERY workflow
    session assurance meets action requirement
    grants are current and not revoked

RETURN:
    approved destination and necessary contact channel only

NEVER:
    return payment_reference, customer history, support_note
    automatically grant bulk export
    trust caller-provided assignment, device or purpose
~~~

### 34.3. Sample Gherkin

~~~gherkin
Feature: Context-aware delivery access

  Scenario: Role without assignment is insufficient
    Given partner A has DELIVERY_PARTNER role
    And order B belongs to partner B
    When partner A requests order B destination
    Then access is denied
    And raw address is absent

  Scenario: Step-up does not bypass resource permission
    Given agent A is not assigned ticket B
    When agent A successfully completes step-up
    And requests ticket B evidence
    Then access is denied

  Scenario: Assignment change revokes destination access
    Given order A was assigned to partner A
    When order A is reassigned to partner B
    Then partner A cannot read order A destination

  Scenario: Missing assignment context is not an allow
    Given assignment registry is unavailable
    When partner A requests a raw destination
    Then approved safe fallback is applied
    And no raw address is disclosed
~~~

### 34.4. Acceptance evidence

- Purpose–field–actor–operation matrix and reviewed policies.
- PIP source/freshness register, classifications, and owners.
- PEP enforcement map, DB grants, and output contracts.
- Results of allow/deny tests and TOCTOU/revocation checks.
- Marker-based log/payload tests with synthetic data.
- Export/downstream copy and retention mapping.
- Risk/context minimization reviews.
- Residual risks for outages, signal quality, and user impact.

A complete solution must include **evidence that record/field permissions are actually enforced**, not merely risk scores or diagrams.

## 35. Context-aware access implementation checklist

- [ ] Assets, data categories, classifications, purposes, and owners identified.
- [ ] Every user/workload has a trusted identity.
- [ ] Actions such as VIEW, READ_RAW, EXPORT, SHARE, DELETE, RESTORE, and GRANT separated.
- [ ] Policies verify tenant, ownership/assignment, and record scope.
- [ ] Field projections enforced server-side, not solely in the frontend.
- [ ] Purposes bound to workflows without trusting self-asserted strings.
- [ ] Each context signal has source, quality, freshness, and owner.
- [ ] UNKNOWN/unreviewed context never auto-grants access.
- [ ] Roles, relationships, sessions, and risk combined explicitly.
- [ ] Step-up does not bypass scope; policies are re-evaluated.
- [ ] Device posture verified when required without trusting JSON booleans.
- [ ] GPS/fingerprints/behavioral history not collected beyond need.
- [ ] IP/network treated as bounded signals, never absolute proof.
- [ ] False positives assessed alongside handling for legitimate actors.
- [ ] PDP returns obligations; PEP enforces field/record/action/time limits.
- [ ] PEPs placed properly across APIs/services/DBs/events/exports/tools.
- [ ] Scoped SQL/RLS/views verified for bypasses.
- [ ] Caches include key scope, TTL, policy version, and invalidation.
- [ ] TOCTOU and assignment-change tests implemented.
- [ ] Streams, async jobs, and download links have proper revalidation.
- [ ] JIT/privileged actions have expiry and audits.
- [ ] Outage fallbacks never fail-open on sensitive data.
- [ ] Unknown fields/purposes/classifications route to deny/review.
- [ ] Partners/recipients and onward sharing controlled.
- [ ] AI retrieval/tool scopes enforced server-side.
- [ ] Audits use needed metadata without raw context signals.
- [ ] Context signals have their own classifications, purposes, and retention.
- [ ] Bulk exports do not inherit single-record view rights.
- [ ] Aggregates undergo disclosure reviews when needed.
- [ ] Backups/restores/replays apply current permissions and deletions.
- [ ] Non-production defaults to synthetic data rather than raw production data.
- [ ] Negative tests cover wrong record/tenant/action/field/time/device.
- [ ] Positive tests confirm legitimate tasks continue working.
- [ ] Drift/error/revocation/egress monitoring in place.
- [ ] Schema/purpose/recipient/risk model changes trigger re-reviews.
- [ ] Effective policies verified with runtime evidence, not just YAML.

**Key takeaway:** **Context-aware access** uses **current, trusted context signals** to constrain access by actor, record, field, action, purpose, time, and recipient. Implementing it properly requires combining **server-side enforcement, necessity-driven policies, appropriate step-up, anti-stale/TOCTOU controls, revocation, and negative testing**. Equally important, **location, device, session, and risk signals themselves must be minimized, classified, and governed for retention**, so protective mechanisms do not turn into excessive data collection.
