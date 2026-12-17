# How Privacy and Security Relate

## Learning Objectives

After this lesson, learners can:

- Distinguish **privacy (personal data protection)** from **security (information safety and security)** and explain why the two fields are closely related yet not identical.
- Identify scenarios where a system is technically well-protected yet still violates privacy, or has reasonable privacy policies yet weak security controls.
- Analyze data flows from collection to deletion, identifying **trust boundaries**, processing purposes, and who can access data at each step.
- Combine least privilege, secure defaults, defense in depth, and fail-safe error handling with the principles of privacy by design, privacy by default, and data minimization.
- Propose requirements, controls, and test evidence to evaluate a design prior to deployment.

**Module Context:** *Secure Design Principles* aims to identify trust boundaries, reduce the attack surface, and verify architectural decisions before release. In the **Privacy by design** section, the question does not stop at "Is the data protected from attackers?" but also asks "What data is truly needed, for what purpose is it used, by whom, for how long, and what impact does it have on people?". This lesson presents both perspectives within a single system design process.

## 1. Two Concepts with Overlapping Areas but Different Goals

### 1.1. Security Protects Assets, Systems, and Operations

Security focuses on protecting information, services, and resources against unauthorized actors or actions. A familiar approach is the triad:

- **Confidentiality:** preventing unauthorized parties from reading data.
- **Integrity:** preventing data or decisions from being modified without authorization or altered undetected.
- **Availability:** keeping resources and services usable by legitimate principals when needed.

Additional security goals often include identity authentication, access control, accountability/traceability, and abuse prevention. For example, a medical records system must verify staff identities before granting record access, log changes, and keep the service running during incidents.

Security typically asks:

- Who or what is attempting access?
- Is the action authorized and authenticated?
- Could data be read, altered, or destroyed without authorization?
- Can the system withstand failures, abuse, or attacks?

### 1.2. Privacy Focuses on How Data Tied to People Is Processed

Privacy concerns the ability of individuals to be protected from the collection, use, sharing, combination, inference, or retention of data about them beyond an appropriate scope. Privacy also considers transparency, data subject choice or rights, fairness, purpose control, and the impact on people's lives.

An organization may be **technically authorized** to read data yet **still use that data inconsistently with the disclosed purpose or applicable legal basis for processing**. Therefore, "authorized access" and "appropriate use of data" are two conditions that must be evaluated separately.

Privacy typically asks:

- Is it necessary to collect this data field to provide the feature?
- Do the individuals concerned know what the data is used for and have appropriate rights mechanisms?
- Is data reused or joined with other sources to make sensitive inferences?
- Who can view, export, analyze, or share the data; what are the purpose and retention period?
- Does the system support fulfilling access, rectification, restriction, or deletion requests when required by law and policy?

**Privacy is not just keeping secrets.** A public fact can still lead to privacy impacts if aggregated, profiled, tracked, or used outside an appropriate context. Conversely, not every security asset is personal data: for example, deployment keys, software integrity, and DDoS resilience remain security concerns even though they do not directly describe an individual.

### 1.3. Comparison from a Design Perspective

| Question | Security | Privacy |
| --- | --- | --- |
| What needs protection | Data, systems, services, assets, and processes | People and their rights/interests related to processing data about them |
| Typical risks | Unauthorized access, data tampering, key theft, service disruption | Over-collection, off-purpose surveillance, excessive retention, inappropriate inference or sharing |
| Who can cause harm? | External attackers, compromised accounts, over-privileged insiders | Both attackers and organizations/users accessing data with valid permissions but for the wrong purpose |
| Control question | "Is this principal authorized to perform this operation?" | "Is it necessary and permitted to process this data for this purpose, in this context?" |
| Typical measures | Authentication, authorization, encryption, integrity checks, recovery | Minimization, purpose limitation, transparency, lifecycle controls, retention limits, and data subject rights |
| Appropriate evidence | Authz test results, protection configurations, incident logs, recovery drills | Data inventory, purpose descriptions, data flows, retention decisions, rights testing, and impact assessments |

Both domains care about access control, data protection, and accountability. However, a shared control does not eliminate the requirement to evaluate against both objectives.

## 2. Security Is an Important Condition, but Not Sufficient for Privacy

Consider three scenarios:

**Scenario A — A highly secure system that over-collects.** A learning application uses TLS, encryption at rest, MFA, and RBAC; however, its analytics SDK continuously records precise location, the exact content learners read, and granular behavior, retaining everything indefinitely "in case we can analyze it later." There is not necessarily a security breach, yet the design creates privacy risks from collecting and retaining data beyond need.

**Scenario B — Good privacy policy, weak security.** A service asks only for the required name and email, clearly states its purpose, and enforces a deletion schedule after expiry; however, the data table is accessed via an API missing tenant-level authorization checks. Another party can read users' emails. A legitimate processing purpose cannot rescue a security design lacking access controls.

**Scenario C — Authorized insider with the wrong purpose.** Support staff have permission to read part of an account's information to resolve tickets. If they export full behavioral history for an unauthorized marketing campaign, the access may not exceed existing technical permissions, but the **use of data** has exceeded the legitimate purpose.

From this, three relationships emerge:

1. **Security supports privacy:** preventing unauthorized parties from reading or altering personal data.
2. **Privacy sets requirements for security:** who needs access, which data gets logged, where isolation is needed, retention periods, and deletion methods are all shaped in part by privacy goals.
3. **Privacy requires controls beyond security:** designing consent experiences when appropriate, purpose limitation, rights-fulfillment mechanisms, retention limits, and impact reviews cannot be replaced solely by encryption or firewalls.

### 2.1. Distinguishing "Authorized to Access" from "Authorized to Use"

Example of a customer support system:

- Support staff are allowed to view an email address to reply to an open ticket.
- The system verifies that the staff member belongs to the support group and is assigned to the ticket.
- A query by that staff member retrieving the email to resolve the ticket can be appropriate.
- Using the same email to join with advertising datasets or export an external list must be evaluated as a **new processing purpose**.

Security can state that the query is `allow`, whereas privacy requires additional context: **purpose, necessity, data category, retention, sharing**. This policy must be concrete across product design, data usage permissions, operations, and organizational agreements. A client-supplied `purpose=research` field is insufficient to prove a valid purpose.

## 3. Privacy by Design Principles Connected to Secure Design

**Privacy by design** means embedding privacy requirements into architectural, development, and operational decisions from the beginning, rather than addressing them only after a leak is discovered or a deletion request arrives. **Privacy by default** steers default configurations toward the level of data processing necessary for the functionality.

| Principle | Design Question | Connection to Secure Design Principles |
| --- | --- | --- |
| Data minimization | Does the feature need data at this level of granularity? | Reduces attack surface and blast radius in a breach |
| Purpose limitation | Is the data being used for the defined purpose? | Controls access by operation, purpose, and context |
| Security and integrity | Who is allowed to read or modify the data? | Least privilege, authorization, encryption, defense in depth |
| Storage/retention limitation | When does the justification to retain the data end? | Reduces stale data accumulation and theft impact |
| Transparency and individual rights | What do individuals know and what can they request? | Verifiable APIs/workflows, accountability |
| Privacy by default | Which fields are collected or disclosed by default? | Secure defaults, deny by default across data processing paths |
| Accountability and verifiability | What evidence does the organization use to prove compliance? | Audits, threat modeling, automated testing, and architecture reviews |

A principle can be implemented in multiple ways. **Encryption** is a critical control, but it does not make over-collection appropriate. **Hiding a field from the UI** also does not remove it from the database, logs, analytics, or backups.

### 3.1. "Collect Only What Is Needed" Does Not Mean "Log Nothing"

A system still needs to record security events to detect intrusions, handle fraud, or perform legitimate audits. The minimum data supporting this purpose must be clearly defined. For example, counting failed authentication attempts and logging controlled session IDs can be more useful than logging full `Authorization` headers, mistyped passwords, or raw request bodies.

When security and privacy requirements are in tension, the design must document the purpose, access conditions, retention limit, de-identification approach, and protective measures. Never default to keeping all logs "just in case."

## 4. Identifying Personal Data and Trust Boundaries

### 4.1. Directly or Indirectly Identifiable Data

Personal data is not limited to full names, phone numbers, or emails. Depending on context, values such as internal account IDs, cookie IDs, IP addresses, device IDs, location history, behavioral profiles, or combinations thereof can identify an individual.

| Data Type | Examples | Design Notes |
| --- | --- | --- |
| Direct identifiers | Full name, email, national ID | Collect strictly by necessity; limit read access and retention |
| Indirect identifiers | Device ID, IP, internal user ID, session linkage | Assess linkability, combinability, and re-identification risk |
| Contextually sensitive data | Health, financial data, precise location, communication content | Requires commensurate controls; may carry specific legal obligations |
| Inferred data | Interest predictions, risk scoring, attrition likelihood | Can still impact privacy even when not directly entered by users |
| Context-bound data | Course participation records, system usage activity | Assess who can infer an individual's habits, capability, or status |

**Pseudonymization** replaces direct identifiers with a code or token. It reduces risk if mapping keys are protected and access is separated, yet the data can still relate to an individual when re-linkable. **Anonymization** requires evaluating re-identification risk given current data and technical capabilities; merely dropping an email column or hashing email addresses does not automatically yield anonymous data.

Do not judge solely by field names. An "event id" may look harmless in isolation yet become sensitive when joined with an identity table; a search query string may inadvertently contain health or financial information.

### 4.2. Data Flow Diagram

Example learning platform:

```mermaid
flowchart LR
    L["Learner / device"] -->|Login, progress| G["Gateway"]
    G --> A["Learning API"]
    A --> D[("Learning data store")]
    A --> Q["Event queue"]
    Q --> N["Analytics pipeline"]
    N --> R[("Aggregated reports")]
    A --> O["Security telemetry"]
    O --> S[("Controlled logs")]
    A --> P["Email provider"]
```

At minimum, mark the following boundaries on the diagram:

1. **Device → gateway:** client-sent data is not a trusted source for asserting identity, roles, or privacy choices unless properly authenticated.
2. **Gateway/API → data store:** the API must control writable fields, service account privileges, and tenant isolation.
3. **Business logic → analytics:** data used for a new purpose or profiling may require separate assessment; do not automatically copy every domain event.
4. **System → provider:** data leaves direct organizational control; purpose, dataset scope, safeguards, and recipient obligations must be clarified.
5. **Application → telemetry:** logs and traces represent a potential copy of data with their own access scope and retention period.

**Observability paths are not exempt from privacy review.** An application that deletes an email from its database while still recording that email in traces, error tracking, dashboards, and backups has not truly controlled that data's lifecycle.

## 5. Threat Modeling: Combining Security and Privacy Perspectives

Security threat modeling typically asks what an attacker can spoof, tamper with, read without authorization, or disrupt. Privacy threat modeling extends to the risks of **linking behaviors, identifying individuals, unexpected observation, sensitive inference, off-purpose use, or lack of intervention/accountability**.

A single data flow diagram serves both analyses, while each analysis records different actors, impacts, and evidence.

| Data Flow or Feature | Security Threat | Privacy Threat | Design Decision |
| --- | --- | --- | --- |
| Learning score read API | Cross-tenant access | Outsiders learn results and study habits | Enforce authz in service and query; return only authorized fields |
| Analytics events | Tampering or unauthorized event reads | Overly granular behavior tracking, excessive retention | Collect minimal fields, separate identifiers, purpose and retention policies |
| Admin console | Admin account takeover | Legitimate staff view data outside job duties | MFA, RBAC/ABAC, task-scoped access, audit, and review |
| Email integration | API key leak, webhook spoofing | Excessive user list sharing | Secret manager, webhook verification, payload minimization, and agreements |
| Backups | Backup theft or tampering | Data persists past expiry | Encryption, restricted access, deletion schedule, recovery, and request handling |
| Analytics dashboards | Query API exploitation | Very small cohorts re-identified via reports | Access isolation, aggregation thresholds, and differencing query tests |

### 5.1. Three Questions per Boundary

**Who are the principals?** Not only "user" and "admin": also support staff, batch jobs, ETL pipelines, service accounts, third parties, monitoring systems, and customers in other tenants.

**Where do permissions and purposes come from?** Roles must be grounded in verified identity. Processing purposes and privacy settings must be evaluated by authoritative server-side policy—never trust client-supplied `x-purpose` headers or `baggage: consent=true` verbatim.

**Does data cross into a different context?** Moving from delivering lessons to building commercial profiles, from operational support to public reporting, or from per-user records to partner-shared tables can introduce new risks even without an attack.

### 5.2. Assessing Risk by Impact on Affected Individuals

For example, leaking an email address and leaking detailed learning history are both security incidents, yet their privacy impacts differ. Evaluate:

- Likelihood of identifying or linking an individual.
- Sensitivity and context of the data.
- Scale, duration, and affected population.
- Potential for inference, discrimination, harassment, surveillance, or loss of control.
- Existing mitigations and post-incident remediation capability.

This assessment must involve architecture, data owners, and applicable legal/policy requirements; it cannot rely solely on technical vulnerability severity scores.

## 6. Integrating Privacy Requirements Across the Data Lifecycle

### 6.1. Collection: Limit at the Source

Start with the purpose and ask: "For this feature to work, what are the minimum fields required?" For example, a certificate issuance system may need the display name for the certificate and completion status, but does not by default need precise GPS location or full browsing history.

A simple inventory table:

| Data Field | Primary Purpose | Source | Authorized Users/Processes | Intended Retention |
| --- | --- | --- | --- | --- |
| `learner_id` | Associate progress with account | Verified identity service | Learning API, authorized support services | Per account lifecycle and related obligations |
| `lesson_completion` | Display progress/certificates | Learning service | Learner, authorized administrators | Per defined certification needs |
| `device_location_precise` | Not needed for core feature | Client | Not collected by default | Not applicable if not collected |
| `security_event_id` | Incident investigation | Security pipeline | Authorized operations team | Per approved security monitoring policy |

This is a **decision template**, not a universal legal retention schedule. Actual retention depends on purpose, individual rights, retention obligations, and applicable policies.

### 6.2. Processing: Only the Right People and Right Purpose

Suppose the Learning API returns a full object:

```json
{
  "learner_id": "u_042",
  "display_name": "Learner A",
  "course_progress": 0.8,
  "contact_email": "example@invalid.test",
  "billing_reference": "bill_opaque_7",
  "support_notes": "Internal-only example",
  "last_seen_location": "not-collected"
}
```

A typical progress dashboard only needs `display_name` and `course_progress`. Returning the entire object and letting the frontend "hide" the remaining fields still sends that data over the network and into client memory. **Minimization must happen at the API and data layers**, based on authenticated permissions and purposes.

### 6.3. Storage: Least Privilege and Data Separation

- Clearly define data owners, data classifications, and authoritative storage systems.
- Separate identifiable identity from analytics data where business logic permits; protect mapping keys as sensitive assets.
- Encrypt in transit and at rest, apply proper key management, and restrict access to production data.
- Separate production from test environments; generate synthetic or suitably transformed test data instead of broadly cloning real data for convenience.
- Enforce record-level and field-level authorization where needed, scoped by tenant, task, and data category.
- Avoid granting "every admin can view all data" when business operations do not require it.

### 6.4. Sharing and Exporting Data: A New Boundary

Every export to an email provider, data warehouse, partner dashboard, or analytics model is a flow requiring dedicated design. Check:

1. Are the purpose and basis for processing/sharing appropriate?
2. Which fields must be sent and at what level of granularity?
3. Can aggregated or pseudonymized data replace direct identifiers?
4. How long may the recipient retain the data, and may they onward-share or use it for their own purposes?
5. Are corresponding security controls, access limits, logging, incident handling, and deletion/rectification mechanisms in place?

When using data for model training or profiling, memorization, inference, and re-identification risks must be evaluated separately; engineering access to data does not automatically authorize every processing purpose.

### 6.5. Retention and Deletion: Account for All Copies

A `DELETE FROM users WHERE id = ...` statement does not necessarily complete the data lifecycle. Data may exist in caches, exported files, search indexes, object storage, logs, queues, analytics, backups, and partners.

```mermaid
flowchart TD
    D["Deletion request or retention expiry"] --> V["Verify and check conditions"]
    V --> P["Identify relevant data and copies"]
    P --> A["Delete / anonymize / restrict processing per policy"]
    A --> E["Dispatch jobs to cache, index, analytics, partners"]
    E --> C["Track outcomes and retry failures"]
    C --> F["Retain minimal processing evidence"]
```

Workflows must distinguish: immediate deletion in active systems, processing restriction when retention obligations apply, and deletion aligned with backup lifecycle rotation. Do not promise "deleted everywhere immediately" if backups or partners legitimately retain copies under valid procedures. Designs must explicitly document limits and verification mechanisms.

## 7. Combining Secure Design Principles with Privacy

### 7.1. Least Privilege

Least privilege should apply to **both access and data scope**. Making a service account read-only is insufficient if it can still read every table across every tenant.

A query retrieving learning progress should restrict by verified identity:

```sql
-- Illustrative; @verified_learner_id must be verified server-side.
SELECT course_id, completion_percent
FROM course_progress
WHERE learner_id = @verified_learner_id;
```

To support organization admin roles, add tenant scoping and per-resource authorization policies. **Never** rely on client-asserted learner IDs or tenant IDs as authorization proof.

### 7.2. Secure Defaults and Privacy by Default

- Optional behavioral analytics features should only be enabled according to privacy states aligned with policy and processing basis.
- Do not make learner profiles or course progress public by default unless required by the feature.
- Do not automatically enable data sharing with all partners simply because a user signed in.
- When authorization to read sensitive data cannot be verified, deny; when sufficient basis for optional collection has not been established, do not collect.
- When receiving updated privacy settings, validate values and origin, logging changes at the minimum necessary level.

**Secure defaults** do not mean denying all processing by default: the system must still process data essential for operation. What matters is that processing scope is clearly defined and matched to each purpose.

### 7.3. Defense in Depth

A policy such as `Do not send email to analytics` must span multiple layers:

1. **Application:** never emit an email field in analytics events.
2. **Gateway/collector:** enforce a schema allowlist, rejecting unknown or sensitive fields.
3. **Storage:** restrict readers, prevent unauthorized identity joins, and enforce retention limits.
4. **Dashboard/export:** filter data server-side; prohibit out-of-scope queries.
5. **Testing and monitoring:** detect schema drift, unexpected tokens/emails, large exports, or newly granted privileges.

Hiding email on the dashboard while the pipeline still retains that field leaves leakage exposure intact at upstream layers.

### 7.4. Reducing Attack Surface by Reducing Data Surface

Less data means fewer assets to protect. A location field never collected cannot accidentally appear in databases, logs, caches, backups, or reports of that system. Reasonable retention periods also reduce the volume of data at risk during a breach.

However, "data deletion" must be designed alongside fraud detection, investigation, retention obligations, and recovery. Policies may require de-identification, aggregation, or access restriction rather than blindly purging all records immediately.

### 7.5. Fail-Safe Error Handling (Fail Securely)

If the privacy configuration service is unavailable, never silently enable optional data sharing. If the policy engine loses connectivity, never turn a deny outcome into an allow. If a third-party deletion job fails, record the failure state, retry with controls, and notify responsible owners; never mark it complete without evidence.

Technical errors returned to users must also avoid leaking information: `Unable to complete request at this time` with a safe reference ID is usually better than printing raw SQL, table names, other tenants, or tokens. Detailed errors and investigative context should go to access-controlled internal channels with minimal data.

## 8. Designing APIs Around Access Permissions and Processing Purpose

### 8.1. Checking RBAC Alone Is Insufficient

Consider an endpoint exporting learner data for internal reporting. Knowing an actor has the `analytics_user` role does not answer:

- Is the actor authorized to process data for **this tenant**?
- Does the reporting purpose require personal identifiers?
- Should raw records be exported, or only aggregated metrics?
- Does the data fall within the defined notice or processing basis?
- May the report be downloaded, shared, and how long may it be kept?

These decisions belong in context-, permission-, and data-class-aware policies, rather than ad-hoc frontend logic.

### 8.2. Pseudocode: Selecting Fields Before Returning Data

The following example illustrates a service using a trusted policy evaluator. Function names are illustrative to describe architecture and are framework-agnostic:

```typescript
type VerifiedContext = {
  principalId: string;
  tenantId: string;
  roles: string[];
};

type RequestPurpose = "LEARNING_PROGRESS" | "AUTHORIZED_SUPPORT";

async function getLearnerSummary(
  context: VerifiedContext,
  learnerId: string,
  requestedPurpose: RequestPurpose
) {
  // Verify tenant, resource, and purpose-scoped permissions.
  // requestedPurpose is a claimed label: the server must evaluate
  // whether the actor is permitted for this purpose, never trusting it blindly.
  const decision = await policy.evaluate({
    principal: context.principalId,
    tenant: context.tenantId,
    resource: learnerId,
    action: "read_learner_summary",
    purpose: requestedPurpose
  });

  if (!decision.allowed) {
    // Do not disclose whether learnerId exists in another tenant.
    throw new PublicNotFoundError();
  }

  // Query scoped by tenant; select columns needed for business logic.
  const row = await db.findLearnerWithinTenant({
    tenantId: context.tenantId,
    learnerId
  });
  if (!row) throw new PublicNotFoundError();

  const result = {
    displayName: row.displayName,
    completionPercent: row.completionPercent
  };

  if (decision.allowedFields.includes("contact_email")) {
    // Include only when policy has verified specific need and permission.
    return { ...result, contactEmail: row.contactEmail };
  }

  return result;
}
```

Key considerations:

- `VerifiedContext` must be produced by server-side authentication/authorization; never read roles or tenants directly from untrusted request headers.
- `requestedPurpose` is not proof of data usage permission; policy must evaluate allowed purposes based on actor, action, data, task, and relevant constraints.
- `allowedFields` is the approved field set. Do not serialize the whole object and trust the client to hide extra fields.
- Handle policy changes, revoked permissions, and caches holding data from prior scopes; cache keys should reflect tenant and required permissions, paired with proper expiration/invalidation.
- Fields written to logs must be restricted separately; a secure endpoint does not automatically make telemetry safe.

### 8.3. Security Logging with Minimized Personal Data

Example of a schema-controlled event:

```json
{
  "event_type": "learner_summary.access",
  "event_time": "2026-12-03T08:45:00Z",
  "request_id": "req_opaque_72",
  "actor_ref": "staff_opaque_5",
  "tenant_ref": "tenant_opaque_9",
  "purpose_code": "AUTHORIZED_SUPPORT",
  "decision": "allow",
  "data_category": "learning_progress",
  "policy_version": "v7"
}
```

Recording real names, emails, response payloads, or access tokens is unnecessary to prove access occurred. Depending on investigative needs, a resource ID reconcilable in a restricted store or a pseudonymized reference may be needed. Indiscriminately adding high-cardinality fields to metric labels also increases cost and personal data exposure.

## 9. Common Misconceptions

| Statement | Why It Is Inaccurate | Accurate Understanding |
| --- | --- | --- |
| "Having TLS and database encryption protects privacy." | Authorized parties can still over-collect, combine, or overshare data. | Encryption secures data; purpose and lifecycle controls are still required. |
| "Data without names is definitely anonymous." | IDs, behaviors, and external sources can link records and re-identify people. | Assess identifiability in context and apply anti-linkage controls. |
| "Once users consent, we can process data however we want." | Consent, when applicable, has scope and conditions; other principles still apply. | Establish an appropriate processing basis and maintain transparency over purpose, scope, rights, and limits. |
| "Admins have read permission, so viewing data is not an issue." | Broad technical access does not imply a valid business purpose for every access. | Scope privileges by task, tenant, field, and purpose; audit usage. |
| "Deleting the primary record deletes the data." | Caches, logs, indexes, exports, backups, and partners may retain copies. | Manage the entire data lifecycle with execution evidence and valid exceptions. |
| "Log every field to defend against attacks." | Logs become a new sensitive data store prone to abuse. | Collect sufficient data for security needs, filter secrets, and govern access/retention. |
| "Strong security means no privacy review is needed." | Privacy risks can arise from technically authorized workflows. | Perform both security and privacy reviews on the same data flows. |

### 9.1. Consent Is Not the Only Basis in Every Situation

Depending on law and context, processing may rely on different legal bases, such as contract performance or legal obligation. Do not mechanically apply a rule that "every processing activity requires a consent checkbox." Conversely, a blanket checkbox does not replace defining purposes, applicable conditions, and individual rights.

Specific obligations depend on the system, data subjects, jurisdiction, and relevant legal frameworks. In technical design, translate the requirements defined by the organization into verifiable policies and tests.

## 10. Reviewing Privacy and Security in a Single Architecture Review

A review session can share the same system diagram while grouping questions by evidence type.

### 10.1. System Description and Inventory

Include at minimum:

1. **Data flows:** sources, data categories, receiving services, vendors, data stores, caches, and export paths.
2. **Purposes:** which feature each data element is collected, processed, or shared for.
3. **Principals and permissions:** users, staff, service accounts, support systems, tenants.
4. **Lifecycle:** origin, retention periods, deletion conditions, derived data, and copies.
5. **Trust boundaries:** where data crosses between roles, tenants, operations teams, or organizations.

You do not need an overly long document to start, but every key decision must have an owner and a verification method.

### 10.2. Security Review

Verify authentication and authorization at enforcement points; ensure tenant A resources cannot be read from tenant B; confirm storage and transport protections; verify secure secret management; ensure audit logs are tamper-resistant; and verify the system fails securely when policies or dependencies malfunction.

### 10.3. Privacy Review

Verify every field has a clear purpose, recipient scopes are defined, defaults are appropriate, retention mechanisms operate, data subject rights and requests are supported where applicable, analytics and telemetry do not collect unneeded data, vendor sharing is controlled, and inference/re-identification risks have been assessed.

A privacy impact assessment may be required depending on processing nature and applicable rules. The goal is early detection of risks to people, not adding paperwork after the product ships.

### 10.4. Evidence Matrix

| Requirement | Review or Test Evidence | Who Signs Off |
| --- | --- | --- |
| Tenant isolation | Query and API tests with cross-tenant actors; data-layer condition checks | Service/security owner |
| Purpose and data minimization | Data inventory, field → purpose mapping, API schemas, and no-extra-field tests | Product/data owner/privacy |
| Support access rights | Role/attribute policies, unassigned-ticket negative tests, access audits | Security and operations |
| Retention | TTL configurations, deletion job schedules, deletion tests, and downstream checks | Data owner and operations |
| Third-party sharing | Exported field allowlists, applicable contracts/agreements, exporter configs | Integration owner and privacy |
| Safe telemetry | Canary tests ensuring no tokens/PII leak into logs, traces, or error trackers | Security and SRE |
| Fail securely | Fault tests for policy engine, collector, and deletion workers | Backend and operations |

## 11. Case Study: A Learning Platform Wants to Increase Completion Rates

A product team proposes a "smart study reminder" feature based on learner activity history. The current architecture includes a learning API, an analytics system, an instructor dashboard, and a notification service.

Proposal:

- Capture events every time a lesson is opened, a video is paused, replay is clicked, and active device duration is recorded.
- Send events directly with user email to an external analytics vendor.
- Show instructors a list of students "at risk of dropping out" based on inferred data.
- Retain event data indefinitely to train future models.
- Add only MFA and encryption because the team considers the data already protected.

**Analysis Tasks:**

1. Identify the distinct security and privacy issues in the proposal.
2. Which fields are genuinely needed for study reminders, and which should be dropped or reduced?
3. Where should control boundaries be placed between the learning system, analytics/vendor, and dashboard?
4. How can the risks of the inferred "dropout risk" label be mitigated?
5. What tests and evidence must be completed before enabling the feature?

### 11.1. Solution Hints

**Security:** enforce authentication and authorization for instructors scoped by class/school/tenant; authenticate event sources; restrict privileges and keys on the analytics system; encrypt, audit exports, and detect abuse. MFA reduces account takeover but does not govern pipeline data sharing.

**Privacy:** start from the goal "remind learners to continue lessons" and check whether `last_active_day`, `current_course_id`, and completion status suffice instead of second-by-second interactions, email, and device location. If precise location is unnecessary, do not collect it; if email is unnecessary in analytics, do not send it. Compute reminders inside an internal service and send only through required notification channels.

**Trust boundaries:** separate transactional flows from analytics flows; enforce a strict allowlisted event schema and keep identity mappings in a restricted environment. Dashboards must enforce instructor scoping to assigned learners, preventing bulk or cross-tenant queries. Vendors receive only agreed fields and purposes.

**Sensitive inference:** "at risk of dropping out" is an inference that can be wrong and affect how learners are treated. Define who can view it, what actions are permitted, when explanation or human feedback/correction applies, and evaluate impact across learner groups. Never treat model output as absolute truth.

**Operations:** define retention and deletion/adjustment handling for derived data; test that analytics never receives email, instructors cannot view out-of-class learners, new permissions do not expand logs, and permission service failures still deny unauthorized access. Specific transparency and rights requirements must reflect applicable policies and laws.

## 12. Pre-Deployment Checklist

- [ ] A data flow diagram clearly identifies sources, personal data types, recipients, and trust boundaries.
- [ ] Every collected field has a documented purpose, necessity rationale, and owner.
- [ ] Processing/sharing basis and notices align with defined policies and legal context.
- [ ] Default configurations avoid unnecessary processing/disclosure; optional features have appropriate mechanisms.
- [ ] Authentication, authorization, and tenant isolation are enforced at service/data layers; never trust client-asserted roles or purposes.
- [ ] APIs, analytics, telemetry, and exports include only approved fields; never hide excess data solely on the frontend.
- [ ] Support/admin staff and service account permissions are scoped to task, tenant, and data category.
- [ ] Retention limits, deletion, or processing restrictions cover caches, indexes, logs, backups, data warehouses, and vendors where applicable.
- [ ] Linkability, re-identification, and inferred data risks have been assessed in context.
- [ ] Tests cover authorization, excess fields, event schemas, retention, and dependency failures, with evidence archived.
- [ ] Procedures exist to respond to personal data requests and handle incidents per assigned responsibilities.
- [ ] Reviews and risk decisions are documented before data enters production or shifts to a new purpose.

## 13. Conclusion

**Security protects data and systems; privacy protects people from inappropriate processing of data about them.** Both disciplines must work together while answering distinct questions. A system resistant to intrusion can still over-collect or misuse data; a clear privacy policy still fails when APIs lack authorization checks.

Within Secure Design Principles, the practical approach is to **design from data flows and trust boundaries**, establish data needs at the source, apply least privilege and secure defaults across all paths, bound data lifecycles, implement defense in depth, and verify outcomes through testing. When these decisions are codified into architecture, schemas, policies, and operational workflows, privacy becomes a testable property of the product rather than a mere statement.
