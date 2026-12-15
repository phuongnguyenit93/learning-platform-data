# Strengthening Access Control and Auditing for Children's and Sensitive Data

In an educational, healthcare, digital service, or customer support system, children's data may be accessed by many people: the child themselves, parents or legal representatives, teachers, specialists, administrators, and service providers. A valid login **does not equal** permission to view all information about all children. In particular, health data, location, family circumstances, psychological support details, or child-protection records can cause severe harm if viewed or shared out of context.

**Strengthening access control and auditing** means designing two coordinated capabilities: (1) **permitting only actions that are grounded, properly scoped, purpose-aligned, and timely**; and (2) **recording sufficient evidence to detect, explain, investigate, and remediate access** without turning logs into a duplicate store of sensitive data. This is part of the **Children and Sensitive Data** chapter in the **SECURITY_DATA_PROTECTION_PRIVACY** module, tied to Privacy by Design, collection minimization, controlled sharing, transparency, retention, deletion, and safeguarding data subject rights across the lifecycle.

> **Legal scope:** Children's rights, representative rights and duties, child-protection exceptions, sensitive-data processing conditions, and retention periods depend on applicable law, context, and actual relationships. Do not assume everyone labeled "parent" can view every record type, or that every deletion request must execute instantaneously.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **authentication**, **authorization**, **lawful/appropriate processing conditions**, and **auditing**.
2. Design role-based (RBAC), attribute-based (ABAC), and relationship-based (ReBAC) access controls for children's records and sensitive attributes.
3. Apply **least privilege**, **need-to-know**, **default deny**, object/field-level checks, and step-up authentication for high-risk actions.
4. Design emergency access (*break-glass*) with time bounds, scoped privileges, and independent review.
5. Design audit events that are minimal, tamper-evident, access-controlled for queries, and retention-bounded.
6. Test cross-child access, cross-site/tenant access, expired representative authority, third-party sharing, and privilege abuse.

## 2. Why Are Stronger Controls Needed?

Risks surrounding children's and sensitive data frequently stem from **the ability to join multiple pieces of info** and **power asymmetry between accessors and data subjects**.

| Data Example | Risk If Accessed Improperly | Additional Considerations |
|---|---|---|
| Full name, DOB, student ID | Identifies or links multiple records. | Reduce identifiers shown on each screen and in logs. |
| Timetable, pickup schedule, location | Infers where the child is at specific times. | Enforce time-bounded and role-assigned access controls. |
| Health or psychological support records | Exposes sensitive conditions, stigma, long-term harm. | Authorize by care purpose and specific data fields. |
| Family details, custody disputes | Sharing with the wrong party can endanger the child. | Verify **active representative authority** and safety exceptions. |
| Photos, videos, voice, documents | Copying, redistribution, off-purpose recognition. | Limit downloads, sharing, and retention. |
| Disciplinary records, evaluations, sensitive notes | Exposes adverse details, unfair labeling. | Classify sensitivity and review who may view. |
| Pseudonymous IDs and access histories | Links behavior to infer identity. | Scope IDs, audits, and reverse-lookup permissions. |

**An API checking only "logged in" can leak data** simply by changing `child_id` in the URL. A technical admin managing infrastructure does not inherently need psychological counseling notes. A staff member assigned to care for a child this month may lose access rights once that assignment ends.

### 2.1. Four Distinct Layers of Questions

- **Authentication:** Is the caller truly the logged-in account subject? Is MFA or re-authentication required?
- **Authorization:** Is this caller permitted to perform this *specific* action on this *specific* record/field in the current context?
- **Lawful / appropriate processing:** Have purpose, legal basis, notice, consent, or representative conditions been satisfied?
- **Auditability:** Can we tell who/which app made the request, whether it was allowed or denied, what scope of data was involved, and whether controls worked?

A "consented" checkmark does not automatically authorize every operation. Conversely, an account holding a valid role does not prove using data for a new purpose is lawful.

## 3. Modeling Actors, Resources, Actions, and Context

Authorization design begins with a **clear model**, rather than scattering `if (role === "admin")` checks across endpoints.

| Component | Examples | Notes |
|---|---|---|
| **Actor (accessing user / app)** | Child, representative, teacher, clinician, support staff, service account. | Identity must be authenticated; distinguish human users from automated workflows. |
| **Resource (object)** | Student profile, counseling note, prescription, photo, schedule, report. | Tag data subject, tenant/site, sensitivity tier, and owner. |
| **Action** | `view_summary`, `read_sensitive`, `update`, `export`, `share`, `delete`, `grant_access`. | Read permission does not imply export, share, edit, or delete rights. |
| **Relation** | Verified representative, currently assigned teacher, care-team member. | Requires verified source, validity window, and revocation; never trust client-sent labels. |
| **Purpose** | Care, teaching, safety protection, account support, compliance. | Purpose must be grounded and predefined; avoid unbounded `other` values. |
| **Context** | Timestamp, shift, MFA status, managed device, risk level, emergency flag. | Use only trustworthy, verified signals. |
| **Decision** | Allow, deny, require step-up auth, or additional approval. | **Default deny** whenever required evidence is missing. |

### 3.1. Classify Resources Down to Field Level

A profile can be tiered instead of placing all data behind one `read_profile` permission:

| Info Tier | Examples | How to Structure Permissions |
|---|---|---|
| **Coordination info** | Profile ID, class group, general academic status. | Visible minimally to those needing coordination. |
| **Contact info** | Valid contacts, notification channels. | Strictly staff needing contact for approved workflows. |
| **Health info** | Allergies, medications, diagnoses. | Clinical scope; essential safety info may be shared limitedly with assigned caregivers. |
| **Intensive support info** | Counseling notes, sensitive family circumstances. | Designated team, specific purpose, potentially requiring approval or step-up auth. |
| **Specially protected records** | Safety-risk files, child-protection info. | Tight controls and disclosure exceptions governed by safeguarding duties and applicable rules. |

**Example:** Shuttle staff only need the authorized-pickup list and handoff confirmation; they never need full health records or psychological notes.

## 4. How Do RBAC, ABAC, and ReBAC Work Together?

### 4.1. RBAC — Role-Based Access Control

**RBAC** assigns baseline capabilities by role: teacher, clinician, site manager, security staff.

Strength: easy to explain and manage groups. Limitation: role `teacher` does not answer **teacher of which class** or **allowed to read intensive support files**.

### 4.2. ABAC — Attribute-Based Access Control

**ABAC** adds conditions like site, data classification, processing purpose, active shift, time, MFA status, and contract status.

Example: a clinician with `assigned_to_case = true` can view care-relevant items while on duty and properly authenticated.

### 4.3. ReBAC — Relationship-Based Access Control

**ReBAC** determines access from active relationships between actors and subjects/resources, such as:

- Teacher **assigned** to a specific class.
- Specialist **on the care team** of a specific child.
- **Verified representative** holding appropriate rights over the requested information.
- Auditor **assigned to review** audit events, without reading raw content outside duty scope.

Relationship data must be governed as security data: verified provenance, start/end dates, approvers, change logs, and revocation mechanisms. Real-world family relationships can be complex; holding another parent's login credentials **does not prove representative authority**.

### 4.4. Combined Decision Rules

An authorization decision can be expressed as:

```text
ALLOW if and only if:
  identity is authenticated
  AND belongs to the right tenant/site (or validly delegated)
  AND role permits the action type
  AND relationship to subject/resource is active
  AND processing purpose is valid
  AND requested field scope is necessary
  AND contextual conditions are sufficiently secure
  AND no overriding restriction / revocation / protection rule applies
If any required condition is missing: DENY or require appropriate verification/approval.
```

**Never let the UI make the final access decision.** Hiding a "View Profile" button does not prevent direct API calls. Backends must verify authorization at every data access point and impactful operation.

## 5. Centralized Authorization Architecture and Per-Boundary Protection

```mermaid
flowchart TD
    A["User / service account"] --> B["Authenticate identity and session"]
    B --> C["API / Policy Enforcement Point (PEP)"]
    C --> D["Policy Decision Point (PDP)"]
    D --> E["Sources: roles, relations, classification, purpose"]
    E --> D
    D -->|"ALLOW + scope"| C
    D -->|"DENY / step-up"| C
    C -->|"Only when ALLOW"| F["Data store / business service"]
    C --> G["Audit collector: minimal event"]
    F --> G
    G --> H["Access-controlled, retention-bounded audit store with anomaly detection"]
```

- **PEP** enforces decisions at APIs, queries, or export flows.
- **PDP** evaluates policies from verified roles, relationships, classifications, and context.
- **Relationship sources** must update promptly when teachers rotate, shifts end, care duties shift, or representative rights are revoked.
- **Audit collector** logs key request/allow/deny events per schema, isolated from the read record's contents.

Services must avoid caching **ALLOW** results indefinitely: permissions can change while a token remains valid. For sensitive data, keep decision cache TTLs short, invalidate on revocation, and re-verify before critical actions.

### 5.1. Resource-Level and Field-Level Authorization

When querying lists, filter by authorization **before** returning results or computing total counts. Filtering after loading all rows to the client leaks data over the network or into app memory.

Examples requiring simultaneous protection:

- `GET /children/{childId}`: authorized to view this exact subject?
- `GET /children?classId=...`: list contains only children within assigned scope?
- `GET /children/{childId}/support-notes`: caller authorized for the note's **special classification**?
- `POST /children/{childId}/export`: authorized to export to a specified recipient for a valid purpose?
- `PATCH /children/{childId}/guardian-relations`: actor modifying relationships is authorized and subject to independent checks?

Someone allowed to view **summary info** does not automatically get rights to download **raw full records**. Returning `403` vs `404` for unauthorized access should be designed consistently to avoid leaking a specific child's existence; denied responses must omit names, birthdates, or record contents.

## 6. Step-Up Authentication and Session Management

High-risk operations typically require safeguards beyond passwords:

1. **Appropriate MFA** for specialists, permission admins, data exporters, and audit handlers.
2. **Step-up authentication** when viewing sensitive record sets, running bulk exports, changing representative rights, or taking high-impact actions.
3. **Time-bounded sessions:** idle timeouts, absolute lifetimes, and revocation upon role change or offboarding; avoid long-lived, broad-scope tokens.
4. **Device posture:** policies for managed devices, device health, and unfamiliar networks based on risk; never rely on a single signal as absolute proof.
5. **Time-limited privileges:** granted per task, auto-expiring, requiring approval and audit upon elevation.
6. **Segregation of duties:** someone creating permissions or editing policies should not automatically self-approve or delete their own audit trails.

For children, **authentication UX must suit their capabilities and usage context**; avoid demanding extra sensitive data from children just for an auth step when less intrusive options work.

## 7. Rights of Children, Representatives, and Assigned Staff

Managing permissions around children cannot be reduced to an `is_parent: true` boolean.

### 7.1. Representative Authority Must Bind to Specific Scope

A relationship record might contain:

```json
{
  "subject_ref": "child_demo_01",
  "representative_ref": "adult_demo_07",
  "relation_type": "verified_representative",
  "effective_from": "2026-09-01T00:00:00Z",
  "effective_until": "2027-08-31T23:59:59Z",
  "allowed_actions": ["view_schedule", "view_general_updates"],
  "verification_state": "active",
  "verification_reference": "restricted_verification_record"
}
```

This is **purely synthetic data** illustrating the contract. Action lists must reflect actual duty and valid basis; never use this relationship to auto-grant access to psychological files or records carrying special disclosure restrictions.

Where regulations and context require independent child decision rights for certain activities, encode that in policies and flows. Systems may need to restrict disclosure to a representative where child harm risk or legal orders apply; such situations require specialist handling, never automated inference from an account flag.

### 7.2. Revocation Must Take Real Effect

When representative relationships or assignments change:

- Disable view/lookup rights server-side and invalidate authorization decision caches.
- Revoke share links or permissions granted through the prior relationship.
- Review tokens, sessions, offline cached data, and sync behavior.
- Log the permission change event with approver/method metadata.
- Notify appropriate parties within safety bounds and applicable rules.

Files already downloaded or shared externally may be impossible to fully recall. Therefore limit exports, apply watermarks or recipient controls when appropriate, and avoid overbroad sharing from the start.

## 8. TypeScript Pattern for Authorization Decisions

The snippet illustrates **policy logic** using **server-verified** actor/context/relationship inputs. It is neither a legal engine nor a full IAM system and does not execute data queries itself.

```typescript
type Action = "view_summary" | "read_sensitive" | "export";
type Purpose = "education" | "care" | "family_support";
type Role = "teacher" | "clinician" | "representative" | "support";

type VerifiedContext = Readonly<{
  actorId: string;
  tenantId: string;
  role: Role;
  mfaRecent: boolean;
  onDuty: boolean;
}>;

type Resource = Readonly<{
  childRef: string;
  tenantId: string;
  classification: "general" | "sensitive";
}>;

type VerifiedRelation = Readonly<{
  actorId: string;
  childRef: string;
  kind: "assigned_teacher" | "care_team" | "legal_representative";
  active: boolean;
  disclosurePermitted: boolean;
}>;

type AccessRequest = Readonly<{
  action: Action;
  purpose: Purpose;
  resource: Resource;
}>;

type Decision = Readonly<{
  effect: "allow" | "deny";
  reasonCode: string;
}>;

const deny = (reasonCode: string): Decision => ({
  effect: "deny", reasonCode
});

function decide(
  ctx: VerifiedContext,
  relation: VerifiedRelation | null,
  req: AccessRequest
): Decision {
  // ctx, relation, and resource must be verified/fetched from trusted sources.
  if (ctx.tenantId !== req.resource.tenantId) return deny("TENANT_SCOPE");
  if (!relation || !relation.active) return deny("NO_ACTIVE_RELATION");
  if (relation.actorId !== ctx.actorId ||
      relation.childRef !== req.resource.childRef) {
    return deny("RELATION_MISMATCH");
  }

  // Example grants very narrow permissions. No "admin bypass".
  if (req.action === "view_summary" &&
      req.resource.classification === "general" &&
      ctx.role === "teacher" &&
      relation.kind === "assigned_teacher" &&
      req.purpose === "education") {
    return { effect: "allow", reasonCode: "ASSIGNED_TEACHER" };
  }

  if (req.action === "read_sensitive" &&
      req.resource.classification === "sensitive" &&
      ctx.role === "clinician" &&
      relation.kind === "care_team" &&
      req.purpose === "care" &&
      ctx.onDuty && ctx.mfaRecent) {
    return { effect: "allow", reasonCode: "ACTIVE_CARE_TEAM" };
  }

  if (req.action === "view_summary" &&
      req.resource.classification === "general" &&
      ctx.role === "representative" &&
      relation.kind === "legal_representative" &&
      relation.disclosurePermitted &&
      req.purpose === "family_support") {
    return { effect: "allow", reasonCode: "REPRESENTATIVE_SCOPED" };
  }

  return deny("POLICY_NOT_SATISFIED");
}
```

**Limitations to address in real deployments:**

- Never accept `role`, `tenantId`, `relation.active`, `mfaRecent`, or `disclosurePermitted` from client request bodies. All must be authenticated or retrieved from trusted sources at decision time.
- Never determine permission solely from a client-supplied `childRef`; verify both relationship and resource classification server-side.
- The example deliberately **does not grant export**, nor cover all roles, exceptions, or legal cases; those policies require dedicated design and testing.
- Returning `allow` from a policy is insufficient if queries or serializers expose more fields than allowed. Enforce object/field filtering along the data path.
- Centralize policy evaluation with versioning, testing, and live update propagation.

### 8.1. Serving Multiple Sensitivity Tiers

A service can split endpoints into projections:

```text
GET /children/{id}/summary           -> approved coordination fields
GET /children/{id}/health-alerts     -> essential safety alerts by role
GET /children/{id}/care-records      -> care team with valid purpose
POST /children/{id}/export           -> separately approved export workflow
```

Add projections only for valid use cases, avoiding a single `GET /children/{id}` returning the whole record and hiding tabs in the UI.

## 9. What Must Auditing Prove?

An **audit trail** is evidence showing how the system handled data-related operations. It supports investigating unauthorized access, reviewing permission changes, scoping incidents, and demonstrating accountability for controls.

For children's and sensitive data, audits must answer:

- **Who or which service** requested access, under which authentication mechanism?
- **What action** on **what resource type**, and for which object scope?
- **When**, via which service/endpoint, and with what **allow/deny/error** result?
- What **purpose and specified operational basis** applied? Which relationships or permissions were checked?
- Which **policy version** made the decision; were privilege-escalation approvers recorded?
- Was data **exported or shared** externally? What category of recipient?
- **Who read or exported audit logs**, and was approval obtained?

Audits **do not need to contain the contents of the record the user just read**. Usually only event codes, action types, protected reference IDs, and scope are needed.

### 9.1. Example Minimal Audit Schema

```json
{
  "event_type": "sensitive_record.access_decision",
  "schema_version": 1,
  "time": "2026-11-30T03:30:00Z",
  "event_id": "evt_demo_42",
  "request_id": "req_demo_17",
  "service": "care-record-api",
  "actor_ref": "staff_ref_demo_5",
  "subject_ref": "child_ref_demo_8",
  "resource_type": "care_record",
  "resource_classification": "sensitive",
  "action": "read_sensitive",
  "purpose_code": "care",
  "decision": "denied",
  "reason_code": "NO_ACTIVE_RELATION",
  "policy_version": "policy-2026-11",
  "tenant_ref": "site_demo_1",
  "break_glass": false
}
```

IDs here are **synthetic**, containing no real child IDs, clinical details, or staff names. In production, `actor_ref` and `subject_ref` can still be **linkable** personal data. Restrict reverse lookups, protect mapping tables/keys, and set retention limits.

### 9.2. What Should and Should Not Be Logged?

| Log When Needed for Audit | Never Log in Routine Audits |
|---|---|
| Event code, timestamp, status, action. | Counseling text, lab results, chat transcripts, verbatim health info. |
| Controlled actor ref / subject ref, resource type. | Full names, addresses, ID numbers, photos, precise coordinates unless needed. |
| Coded purpose, checked role/relation, policy version. | Access tokens, refresh tokens, cookies, passwords, OTPs, secret keys. |
| Access or export scope, approved recipient category. | Full request/response bodies, URLs/query strings containing personal data. |
| Bounded error/deny codes. | Exception messages that might carry document content or sensitive data. |
| Trace of permission granters and exception approvers. | Uncontrolled free-text notes containing details of a child's private life. |

**Trade-off:** investigating abuse by a specific person requires references stable enough to correlate accesses. Yet stable IDs in logs can build behavioral profiles; restrict purpose, linkage windows, and who may query them.

## 10. From Request to Audit Event: Do Not Skip Failure Paths

```mermaid
sequenceDiagram
    participant U as Requester
    participant API as API/PEP
    participant POL as Policy service
    participant DB as Data store
    participant AUD as Audit sink
    U->>API: Request to read resource
    API->>POL: Verified actor + resource + action + context
    POL-->>API: ALLOW/DENY + reason/policy version
    API->>AUD: Access decision event (minimal)
    alt ALLOW
        API->>DB: Query resource within scope
        DB-->>API: Approved fields
        API->>AUD: Retrieval result / scope
        API-->>U: Authorized data
    else DENY
        API-->>U: Suitable generic error
    end
```

Have a clear strategy when **the audit sink is unavailable**. For extremely sensitive actions, you may require durable audit recording before completing or temporarily reject the action; for other paths, use secure buffering queues with bounded loss limits and replay. Never dump PII-laden logs to uncontrolled fallback channels just to "avoid losing audits."

For incident handling and tracing, maintain reliable clock synchronization, unique event IDs, safe correlation IDs, missing-event detection, and retry deduplication. An audit event on a request does not prove all content copies are safe: still audit caches, app logs, traces, exports, and downstream systems.

## 11. Controlled Emergency Access (Break-Glass)

In healthcare or child-safety emergencies, urgent access beyond normal permissions may arise. **Break-glass is not unlimited admin access**; it is a tightly monitored exception workflow.

Reference flow:

1. Confirm the user is identified and eligible to request an exception under policy.
2. Requester provides an **emergency reason code** and narrow resource scope. Avoid entering sensitive clinical/family narratives in free-text reason fields.
3. Require step-up auth or pre-approval based on risk and feasibility; where immediate action is vital, workflows may allow access upfront with mandatory post-hoc review.
4. Grant **short-lived, field/resource-bounded** access—never bulk export rights by default.
5. Thoroughly log exception activation, usage, closure, and impactful operations.
6. Alert responsible teams and perform **independent review** within policy-defined timelines.
7. Notify appropriate parties when safety, legal obligations, and specialist workflows allow; never auto-notify someone who could endanger the child.

```text
Normal access:
  role + relation + purpose + context -> ALLOW or DENY

Emergency exception:
  auth + emergency condition + minimal scope + TTL
  -> temporary access + audit + monitoring + post-event review
```

**Never use break-glass** to browse records out of curiosity, bypass access disputes, or skip routine approvals. Monitor exception usage frequency and outliers.

## 12. Protecting the Audit Store Itself

Audit logs record who read which child's file and when; this too is highly sensitive personal data. Audit protection must match the sensitivity of the purposes it serves.

| Control | Implementation |
|---|---|
| **Role- and need-based access** | Only assigned investigators/compliance teams query raw audits; dashboards normally show aggregates only. |
| **Segregation of duties** | Operational system admins cannot arbitrarily edit or delete their own audit history. |
| **Integrity** | Append-only/immutable storage per policy, cryptographic signing or hash chaining; monitor config changes. |
| **Transit and storage security** | TLS, encryption at rest, separate key management, limit third-party integrations. |
| **Content minimization** | Allowlisted schemas, block bodies/secrets, controlled pseudonymous refs; never log sensitive content. |
| **Retention** | Duration per audit type, obligations, risk, investigative need; policies to purge indexes, archives, backups. |
| **Auditing the audit** | Log who searches, views, exports, edits retention, or changes audit permissions. |
| **Recoverability / verification** | Test missing events, clock sync, integrity, backups, and investigative query workflows. |

**There is no rule saying "keep audits forever."** Over-retention increases behavioral profiling risks. Retention should derive from applicable laws, grounded investigative needs, and specific purposes; even immutable logs must be architected with expiration policies.

### 12.1. Restricting Audit Exports

When furnishing evidence to regulators, inspectors, or investigators:

- Export only relevant events and required fields.
- Verify recipient, basis, purpose, and scope.
- Mask/reduce identifiability of uninvolved children or staff outside the incident.
- Log the export, timestamp, count, and recipient at an appropriate level.
- Set file lifespan, access permissions, and secure transfer channels.

An audit CSV emailed or sent in chat creates an uncontrolled duplicate of sensitive data.

## 13. Monitoring Abuse Without Over-Surveilling Children

Monitoring detects anomalies in how **staff/systems** access data. Avoid turning monitoring into excessive surveillance of children's behavior.

| Signal | Example Alert Condition | Reducing False Positives |
|---|---|---|
| Repeated `DENY` across resources | One actor probes many different `child_ref` IDs in a short span. | Compare against assigned duties, potential UI or integration bugs. |
| Out-of-scope access | Staff frequently views records outside assigned cohort. | Verify updated assignments and rosters. |
| Large exports | Exporting many records in a short span. | Check valid justification, approvals, and role. |
| Anomalous login/read context | Unusual device/hours paired with sensitive actions. | Avoid concluding from IP/location alone; evaluate aggregate risk. |
| Anomalous break-glass | Repeated invocations or overdue reviews. | Distinguish genuine emergencies from misuse. |
| Broad permission changes | One account grants access to many actors or alters many representative links. | Require independent approval; correlate with business activity. |
| Anomalous audit reads | Someone runs audit queries outside assigned scope. | Tie to investigation/ticket justification and grant window. |

**Alerts should be minimal:** e.g., "Actor in group X triggered 75 denied accesses in 10 minutes" suffices to start an investigation; never broadcast child names, health info, or record contents into general alert channels.

Whenever an alert could trigger disciplinary or human action, ensure **contextual checks and human review**, never automatically concluding misconduct from raw statistical flags alone.

## 14. Permission Changes, Deletion, and Fulfilling Subject Rights

### 14.1. Access Permission Lifecycle

```mermaid
flowchart LR
    A["Permission and purpose request"] --> B["Verify role / relationship"]
    B --> C["Risk-based approval"]
    C --> D["Grant scoped + expiring permission"]
    D --> E["Monitor access and audit"]
    E --> F["Periodic review or trigger on change"]
    F --> G["Justified renewal / revocation"]
    G --> H["Revoke tokens, caches, links, export rights when needed"]
```

Events that should immediately trigger revocation or review: assignment changes, contract termination, site transfer, delegation expiration, representative changes, anomalous access detection, and changes in a child's safety conditions.

### 14.2. Handling Requests from Children or Representatives

Upon receiving an access, correction, or deletion request:

1. Verify the requester's **identity and authority**, considering the child's capacity to exercise rights by age, context, and applicable law.
2. Identify relevant data and rights of other subjects who could be affected.
3. Check disclosure limits tied to child safety, professional duties, mandatory retention, or authority disputes; route complex cases to designated workflows.
4. Return data **within proper scope**, avoiding disclosing other children's records or protected reporters.
5. Execute edits/deletions/restrictions per assessment outcomes, including subsystems, logs, exports, and partners where appropriate.
6. Record **request-handling evidence** with minimal details; never copy whole sensitive records into ticketing systems.

**Audit events and raw data records have distinct lifecycles.** Deleting a profile does not mean all evidence of security controls must vanish. Grounds for retaining audits must be clearly documented and tightly protected, while addressing related rights and duties under applicable law.

## 15. Sharing Data with Partners, Services, and Internal Systems

Internal APIs can still act as data-sharing boundaries across purposes; service accounts are not "anonymous users." Evaluate:

- **Per-service scopes:** notification services need only suitable contact info; analytics systems may need only aggregated metrics.
- **Per-tenant/child authority:** tokens hold narrow `audience` and `scope`; never grant blanket access to all records just because a service is "trusted."
- **Response payloads:** send strictly needed fields; never ship entire records expecting consumers to filter.
- **Exports / shares:** cap batch sizes, approved recipients, link lifetimes, and monitoring levels.
- **Vendors:** specify purpose, protection duties, secondary collection, retention, incident controls, and post-contract deletion.
- **Sync / backups:** avoid propagating revoked permissions to caches, offline devices, or off-purpose analytics stores.
- **Transparency:** disclose processor categories within applicable scope; avoid claiming "internal only" if data reaches external vendors.

When a feature genuinely needs to share sensitive data to care for or protect a child, document the rationale and controls; minimization establishes **sufficient scope**, rather than replacing professional judgment.

## 16. Testing Authorization and Auditing

### 16.1. Functional Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Assigned teacher views general profile of their student. | Sees only approved overview fields; allow audit logged. |
| Teacher swaps `child_id` to a student in another class. | Backend denies; no sensitive data or metadata returned; deny audit logged. |
| On-shift clinician views sensitive data for valid purpose. | Allowed within scope after required auth steps; audited. |
| Clinician removed from care team. | Denied even if old token hasn't expired; permission cache invalidated. |
| Expired representative attempts viewing schedule. | Denied; coded reason does not leak family details. |
| Account from Site A queries Site B record. | Denied by tenant and object, including list/export APIs. |
| User allowed summary view passes `export=true`. | Cannot self-elevate to export; backend requires separate policy/approval. |
| User tampers with role in client payload or headers. | Has no effect; server verifies context from trusted sources. |
| Valid emergency break-glass access. | Grants minimal scope with TTL, audit, alert, and post-event review. |
| Unjustified or expired emergency access. | Denied; alerts per control rules. |
| Support / investigator queries audits. | Reads strictly approved scope; audit query itself is logged. |
| Audit sink unavailable. | System follows designed policy, never silently dropping critical evidence. |

### 16.2. Testing Authorization Coverage

Deliberately test these vulnerabilities:

1. **IDOR / BOLA:** swap child/teacher/tenant IDs in paths, queries, JSON bodies, and event IDs.
2. **Field-level leakage:** list APIs or GraphQL letting callers request fields hidden in normal UIs.
3. **Mass export:** batch endpoints, CSV/reports, and print features; verify export rights separately from read rights.
4. **Async jobs:** report queued before permission revocation completes afterward; verify authorization at execution/delivery.
5. **Cache / offline:** User A logs out, User B logs in on the same device—does A's data leak?
6. **Delegation:** changing representatives, assignees, or shifts—do stale permissions linger in sessions/tokens?
7. **Policy errors / missing data:** unknown relations, unclassified resources, PDP timeouts—default deny or fail closed safely.
8. **Audit integrity:** attempt editing/deleting logs with operational roles, dropping events, duplicate retries, clock skew—detected and handled?

In tests, use **synthetic data, test accounts, and fictitious children**, never real records to test privilege escalation. Assign scenario owners, authorized environments, and sensitive-free evidence capture.

### 16.3. Sample Policy Test Suite

```typescript
// Using the decide function from Section 8 with synthetic data.
const context: VerifiedContext = {
  actorId: "teacher_demo",
  tenantId: "school_demo",
  role: "teacher",
  mfaRecent: true,
  onDuty: true
};

const resource: Resource = {
  childRef: "child_demo",
  tenantId: "school_demo",
  classification: "general"
};

const assigned: VerifiedRelation = {
  actorId: "teacher_demo",
  childRef: "child_demo",
  kind: "assigned_teacher",
  active: true,
  disclosurePermitted: false
};

const ok = decide(context, assigned, {
  action: "view_summary",
  purpose: "education",
  resource
});
if (ok.effect !== "allow") throw new Error("Expected scoped access");

const wrongChild = decide(context, assigned, {
  action: "view_summary",
  purpose: "education",
  resource: { ...resource, childRef: "other_child_demo" }
});
if (wrongChild.effect !== "deny") throw new Error("Cross-child access allowed");

const sensitive = decide(context, assigned, {
  action: "read_sensitive",
  purpose: "education",
  resource: { ...resource, classification: "sensitive" }
});
if (sensitive.effect !== "deny") throw new Error("Sensitive access allowed");

const expired = decide(context, { ...assigned, active: false }, {
  action: "view_summary",
  purpose: "education",
  resource
});
if (expired.effect !== "deny") throw new Error("Revoked relation allowed");
```

These tests illustrate policy logic. For production sign-off, verify **HTTP APIs, database queries, caches, exports, traces, and audit events** per scenario; a passing unit test alone does not prove the entire data path is safe.

## 17. Governance Metrics and Periodic Reviews

| Metric | Meaning | Pitfall to Avoid |
|---|---|---|
| Share of permissions with owner, purpose, expiry, and approver | Measures provisioning quality. | Counting paper approvals without checking runtime enforcement. |
| Expired permissions or stale relationships | Prioritizes cleanup. | Automatically assuming misconduct when relation sync lagged. |
| Access denial rate by policy type | Spots integration bugs or probing. | Labeling behavior malicious without investigation. |
| Break-glass count and review latency | Measures exception control. | Counting invocations without assessing clinical/safety context. |
| Share of audit events with complete fields and zero forbidden data | Checks evidence quality. | Logging full payloads "for easier debugging." |
| Share of exports with approved justification and scope | Limits broad sharing. | Leaving internal exports unchecked by default. |
| Time to complete permission revocation | Measures exposure window after assignment/relation changes. | Overlooking caches, offline devices, and shared links. |

Reviews need clear owners: business managers confirm relationships and need, security checks technical controls, privacy/legal assesses bases and obligations, and audit/oversight independently verifies evidence. Review cadence should follow risk; sensitive relationship changes require event-driven handling rather than waiting for scheduled audits.

## 18. Common Mistakes

| False Claim | Why Insufficient | Fix |
|---|---|---|
| "Logged in means allowed to read records." | Authentication checks neither object, purpose, nor relation. | Actor–resource–action–context policies, default deny. |
| "Teachers can view every child in the school." | Role ignores class assignment and sensitivity tier. | Combine RBAC, ReBAC, ABAC, and field-level controls. |
| "Parent label grants access to all info." | Relationships, authority, and disclosure limits change. | Verify active status, scope, and safeguarding rules. |
| "Just hide the download button." | APIs remain directly callable. | Enforce permissions server-side and govern exports separately. |
| "More detailed audit logs are always better." | Logging verbatim records causes secondary exposure. | Log minimal metadata; isolate raw data stores. |
| "Admins bypass all checks." | Operational rights differ from reading sensitive records. | Segregation of duties, time-bounded privileges, controlled break-glass. |
| "Logs are encrypted so anyone needing them can read them." | Storage/transit encryption does not replace access and purpose controls. | Restrict raw audit access; audit audit queries and exports. |
| "Removing permission in UI revokes access." | Tokens/cached decisions/links and offline copies may stay valid. | Revoke across all access paths; run end-to-end tests. |
| "Audit logs are not personal data." | IDs and access trails link back to people/children. | Protect and lifecycle-manage audit logs themselves. |
| "One passing policy audit suffices." | Permissions shift with assignments, age, relations, and purposes. | Event-driven and periodic reviews; monitor drift. |

## 19. Applied Scenarios

### Scenario A — Teacher Switches Classes

A teacher previously assigned to Class A had access to its student roster. After transferring to Class B, their token remains valid and the API still returns Class A details.

**Analysis:** Access depends on the active assignment relationship, which changed. Teacher role alone is insufficient. **Remediation:** update and revoke old relationships, invalidate authorization caches, re-verify list/query filters, and log revocation timestamps. If offline data sits on devices, handle per policy on next sync.

### Scenario B — Representative Requests Counseling Records

A "guardian" account requests all psychological counseling notes for a child. The system verified identity yet skipped checking disclosure scope.

**Analysis:** Authenticating the requester does not mean every record can be disclosed. **Remediation:** route through authority, statutory-condition, and child-safety verification; classify records; share only authorized portions; audit and protect third-party details.

### Scenario C — Emergency Clinician Access

A clinician not currently on the care team needs essential allergy info during an urgent medical situation.

**Analysis:** Absolute denial could impair safety, yet standing broad access is excessive. **Remediation:** authenticated break-glass flow, limited to essential safety info, short TTL, coded reason, alerting, and independent post-event review per policy.

### Scenario D — Audit Dashboard Exposes Info

An admin team adds child names, health record titles, viewer names, and free-text reasons to a dashboard open to all branch managers.

**Analysis:** Audits became a summary of sensitive data with unnecessary broad sharing. **Remediation:** use reference codes, coded reasons, and aggregated stats on dashboards; restrict raw audits to assigned investigators with query auditing and dedicated retention.

### Scenario E — Partner Reporting API

An analytics vendor needs activity participation counts by age bracket, yet the API currently sends full names, child IDs, schedules, and specialist notes.

**Analysis:** Statistical goals do not justify record-level profiles. **Remediation:** supply aggregated figures checked for small groups, restrict fields, recipients, and retention, evaluate re-identification risk, and log exports and sharing terms.

## 20. Pre-Production Checklist

- [ ] Resources and fields classified by sensitivity, purpose, and impact of exposure.
- [ ] Actors, roles, relations, actions, tenants, purposes, and contexts explicitly defined.
- [ ] All APIs, queries, lists, searches, exports, and async jobs enforce **default deny** with object/field checks.
- [ ] Representative, care-team, and assignment relations have verified provenance, validity windows, revocation, and safety exceptions.
- [ ] Read, export, share, delete, policy-change, and audit-access permissions cleanly separated.
- [ ] MFA/step-up and time-bounded privileges aligned with action risk.
- [ ] Break-glass enforces reason codes, minimal scope, TTL, auditing, alerts, and independent review.
- [ ] Audit events follow controlled schemas; no record contents, passwords, tokens, request bodies, or verbatim sensitive details.
- [ ] Audit store maintains integrity, retention limits, access control, viewer/export logging, and collector-failure handling.
- [ ] Abuse monitoring relies on necessary metadata with accountable human review.
- [ ] Service/partner sharing flows minimized and tied to purpose, retention, and appropriate legal conditions.
- [ ] Workflows assess rights of children, representatives, and involved parties per real context and applicable rules.
- [ ] Tested cross-child, cross-tenant, expired-authority, export, cache/offline, async, and zero-sensitive-payload auditing.
- [ ] Policy owners, periodic review workflows, permission-change alerts, and accountability records established.

## 21. Core Takeaways

**Protecting children's and sensitive data requires governing both access to the data and access to its usage history.** Valid login is never enough; verify **the right person – right relationship – right resource – right action – right purpose – right time**. Every significant access needs appropriate evidence, yet logs themselves must be minimized and protected like sensitive data.

When designing authorization and auditing, ask: **"If this person changes duties, if representative authority expires, or if a log is accidentally exported, does the system still protect the child?"** The answer must hold across policies, authorization code, operations, and real-world tests.

### Further Reading Guidance

- **NIST SP 800-53 — Access Control (AC) and Audit and Accountability (AU):** control families useful for authorization, logging, and event monitoring.
- **OWASP Application Security Verification Standard (ASVS):** verifying authentication, session management, authorization, and security logging in applications.
- **OWASP API Security Top 10:** risks such as broken object-level authorization, broken authentication, and excessive API data exposure.
- **NIST Privacy Framework:** managing privacy by processing purpose, risk, and accountability.

Technical guides provide methodological reference. Children's rights, representative authority, and data protection duties must be aligned with **applicable law, privacy impact assessments when required, and organizational specialist procedures**.
