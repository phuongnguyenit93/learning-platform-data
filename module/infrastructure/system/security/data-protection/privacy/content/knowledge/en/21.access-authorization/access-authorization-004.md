# Purpose- and context-aware authorization

A support agent on a learning platform has permission to open learner profiles to resolve login errors. They may also access certain progress reports. Yet if they pull a list of low-scoring learners to hand to a marketing team, is that valid simply because the account was granted `read` permission? If an enterprise manager can view their team's course completion rate, does that permit viewing submissions, health data in uploaded documents, or progress of employees at another company?

This is the limit of authorization based solely on **user roles**. In a system processing personal data, the right question is not merely **"Who may open the resource?"** but **"Who may perform which action on which category of data, for which purpose, in which context, and under which privacy conditions?"**

**Purpose- and context-aware authorization** combines technical access permissions with real-world data usage boundaries. It can leverage RBAC, ABAC, subject–resource relationships, and purpose-based policies to govern each request, even when roles and accounts remain valid.

This lesson belongs to the **Access and Authorization** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, tied to protecting privacy across the entire personal data lifecycle: **purpose specification, collection minimization, transparency and subject rights, Privacy by Design, sharing governance, retention, data deletion, and privacy impact assessment**.

> **Legal Boundary:** Granting application permissions **does not create a lawful basis** to collect, use, disclose, or retain personal data. Rights, processing bases, special conditions, exceptions, and each party's obligations depend on law, contracts, activities, and affected subject groups. The rules and code snippets below are **illustrative technical models**, and do not conclude that an activity is legally permitted or fully complies with any specific regulation.

## 1. Learning Objectives

After completing this lesson, you can:

1. Distinguish **authentication**, **authorization**, **lawful basis**, **business approval**, and **data subject choices/rights**.
2. Understand the roles and limits of **RBAC, ABAC, ReBAC**, and **purpose-bound policies** in systems managing personal data.
3. Construct decisions based on **principal – action – resource – purpose – context – privacy constraints**.
4. Design **policy decision** and **policy enforcement** components at the points where data is actually retrieved, used, or exported.
5. Define boundaries by learner, role, organization/tenant, teaching relationship, sensitivity level, session, environment, and action.
6. Distinguish **view**, **edit**, **bulk export**, **generate inferred data**, **send to partner**, and **delete**, even when targeting the same data table.
7. Handle purpose changes, applicable consent states, objections, processing restrictions, deletion requests, and multi-purpose data scenarios.
8. Ensure decisions remain valid across **async jobs, queues, caches, warehouses, backups, partner APIs, and AI**.
9. Test cross-tenant access, BOLA/IDOR, privilege escalation, and purpose misuse, and monitor without collecting excess personal data.

## 2. Five decision layers often collapsed into one

### 2.1. Authentication

Authentication answers **"Who or which system is making the request?"** For example, employee A logs in via a corporate account using an appropriate authentication method.

Successful authentication does not tell you which data A may read, which customer A serves, or for what purpose results may be used.

### 2.2. Authorization

Authorization answers **"Which action may that identity perform on which resource under current conditions?"** For instance, an instructor may view progress for the class they teach, not all classes on the platform.

### 2.3. Lawful basis and processing conditions

This is the privacy/legal question: **"Is this processing activity permitted and which conditions must it satisfy?"**

An `analytics_reader` role may technically read the lesson-results table; that **does not automatically allow** using results for marketing profiles or workforce ranking. Basis must be established per activity and applicable legal framework, not from a role or a single checkbox.

### 2.4. Business approval

A product owner, data owner, or manager may approve a specific task. However, **"approved by team lead" does not replace legal obligations**, nor does it technically guarantee only the right scope is granted.

### 2.5. Data subject rights and choices

Data subjects may hold rights to access, rectify, erase, object, withdraw consent, or other rights when conditions are met. Rights status can **change whether a flow may continue using data**, yet does not replace all processing conditions.

### 2.6. Summary table

| Layer | Sample question | Must not infer |
| --- | --- | --- |
| Authentication | Is the logged-in user truly instructor B? | B can view all profiles. |
| Authorization | Does B have `view_progress` for class X? | B can use info for advertising. |
| Legal/privacy | What basis and conditions govern class reporting? | An app role creates a lawful basis. |
| Business approval | Did the class owner assign B to support class X? | Approval for X covers all classes and purposes. |
| Individual rights/choices | Do processing restrictions apply to learner C? | All rights are absolute or identical across purposes. |

**A permitted request must satisfy relevant checks at each layer; never use one layer to bypass another.**

## 3. Why is role-based access control insufficient?

**RBAC (Role-Based Access Control)** binds actions to roles such as `support_agent`, `teacher`, `company_admin`, or `security_analyst`.

RBAC is useful for clear accountability and steady operations. Yet in personal data governance, roles **fail to fully express**:

- Which learner's ticket a support agent is actively handling.
- Whether an instructor is currently assigned to teach a specific class.
- Which enterprise a report belongs to and whether it contains other tenants' users.
- Whether a user requests viewing one record, bulk exporting, or generating inferences.
- Whether processing purpose shifts from "learning support" to "staff evaluation".
- Whether data is sensitive or files include third parties.
- Whether data subject choices or rights currently restrict the activity.
- Whether access is needed only within a defined time window or work session.

A role like `support_read_all` may serve convenience yet **creates access beyond need**.

### 3.1. Adding more roles does not always solve it

Creating roles `teacher_class_A`, `teacher_class_B`, `teacher_class_C` for every class causes lists to explode as classes change. Organizations need to evaluate **instructor–class–learner relationships** at query time.

### 3.2. Roles can still be used out of purpose

An HR staffer and an instructor may both view completion status for appropriate tasks, yet **actions, granularity, usage context, and legal bases** may differ. Never grant a shared "read progress" role allowing arbitrary data use.

## 4. RBAC, ABAC, ReBAC, and processing purpose

| Model | Based on what? | Learning platform example | Note |
| --- | --- | --- | --- |
| **RBAC** | Roles and permission groups. | `teacher` accesses class management features. | Needs actual class and data-type limits. |
| **ABAC** (*Attribute-Based Access Control*) | Attributes of person, data, action, and environment. | Access results only when tenant, assignment status, and purpose match. | Attributes must be trusted and kept fresh. |
| **ReBAC** (*Relationship-Based Access Control*) | Relationships between principal and resource. | Instructor currently teaches class containing that learner. | Relationships need expirations and authoritative sources. |
| **Policy/Context-aware** | Contextual rules and conditions. | Tech support sees only diagnostic fields in an open ticket. | Rules do not decide statutory obligations on their own. |
| **Purpose-bound** | Approved data usage purpose. | Learning events serve lesson resumption, not auto-flowing to marketing. | Must block in data flows, not merely label purposes. |
| **JIT/PAM** | Task- and time-bound privileged access. | Engineer views sync status during an error-handling window. | Solves access duration, not purpose checks. |

These models **can work together**. A sound design may start with role, filter by tenant and relationship, verify purpose and privacy rights status, and then apply record and column restrictions.

### 4.1. Do not equate "policy-based" with "lawful"

A policy engine returning `allow` only means **the configured rule set permits the request**. If rules omit children's data protections or an unassessed processing basis, `allow` may remain insufficient. Govern **policy sources and versions** with appropriate legal/business accountability.

### 4.2. Combine in order without skipping constraints

A helpful mental checklist:

1. **Valid identity?**
2. **Processing activity and basis/conditions approved within scope?**
3. **Principal holds matching role, relationship, and task?**
4. **Resource, tenant, data, and action within scope?**
5. **Access context and individual rights permit execution right now?**
6. **Obligations for data reduction, field masking, auditing, or time limits?**

Outcomes need not be binary `allow/deny`. They may **grant partial data, require extra verification, hide specific fields, or route to review**, depending on system capabilities.

## 5. Decision model: principal – action – resource – purpose – context

An authorization request should be modeled into distinct components.

### 5.1. Principal: who is acting?

- Authenticated learner.
- Assigned instructor.
- Support agent handling a ticket.
- Enterprise training manager.
- SRE engineer handling an incident.
- Service account running reports.
- Support vendor or partner API.

**Principal is a verified identity**, never a client-chosen `user_id` string. For machine services, define workload identity and accountable owners.

### 5.2. Action: what do they want to do?

Distinguish:

- `view_summary`: view aggregate metrics.
- `view_record`: view individual record.
- `view_sensitive_content`: view sensitive files or contents.
- `edit_progress`: alter lesson status.
- `download_export`: create a data copy.
- `send_to_vendor`: transmit data to a recipient.
- `build_profile`: generate inferred profiles/labels.
- `delete_data`: delete or handle per rights/retention.
- `grant_access`: grant permissions to others.

**Read access does not automatically include export or sending to AI.** Both move data out of the system and are harder to revoke than on-screen viewing.

### 5.3. Resource: which resource?

A resource may be an API, course, learner cohort, record, uploaded file, report, dataset, or model. It should carry:

- `resource_id` and resource type.
- `tenant_id` or relevant legal entity.
- `data_subject_ref` within needed scope.
- Data category and evaluated sensitivity level.
- Purpose policy, retention, and applicable constraints.
- Ownership/assignment relationship.
- Potential presence of third-party data.

A submitted assignment file may contain info **of multiple subjects**. Never assume everyone in a file shares identical rights or that the uploader holds full rights over all contents.

### 5.4. Purpose: why is the data used?

Purposes must be specific enough to verify:

- `account_access`: create and operate accounts.
- `learning_progress`: help learners track progress.
- `teacher_feedback`: instructors provide feedback in assigned classes.
- `support_case_resolution`: resolve a specific support case.
- `aggregate_course_reporting`: appropriate group-level statistics.
- `optional_course_marketing`: course marketing within relevant scope and conditions.
- `personalized_learning_recommendation`: personalized recommendations when evaluated.
- `security_incident_response`: system incident response.

Purpose should not be a catch-all string like `any_business_purpose` or `other` passing every gate. Maintain a **registry and owners**, conditions, permitted data, and appropriate recipients.

### 5.5. Context: current conditions

Context comprises attributes relevant at **request time**:

- Tenant and relationship to data subjects.
- Active ticket, incident, class, or program.
- Assignment, contract, or representative delegation status.
- Production/staging environment and device/session assurance where appropriate.
- Timestamps and temporary grant windows.
- Record sensitivity and data status.
- Purpose processing status and relevant choices/rights.
- Operation risk level: single record view vs bulk export.
- Active configuration and policy version.

**Context does not mean "collect whatever info you want".** Signals like device location, IP, or employee behavior history can also be personal data; use only when needed, under appropriate conditions, with limited retention.

## 6. Context must be trustworthy

### 6.1. Attributes never to trust from the client

Sample request:

~~~json
{
  "userId": "employee-42",
  "role": "super_admin",
  "tenantId": "company-A",
  "purpose": "privacy_review",
  "consent": true,
  "isEmergency": true
}
~~~

Clients can arbitrarily populate these values. **Never treat them as proof of authorization.**

The backend must verify identity from the authentication system, roles and relationships from governance sources, purpose from approved workflows, privacy status from authoritative stores, and emergencies from designed procedures.

### 6.2. Source-of-truth table

| Attribute | Potentially trustworthy source | Mistake to avoid |
| --- | --- | --- |
| Principal identity | IdP, workload identity, verified auth session. | Trusting `user_id` in request body. |
| Role | Versioned, governed IAM/role service. | Trusting client-sent `role=admin` string. |
| Class–instructor relation | Assignment system with owner and effective dates. | Instructor self-declaring they teach a class. |
| Resource tenant | Metadata stored with resource or trusted store. | Using query-string tenant to decide ownership. |
| Approved purpose | Processing/purpose registry and matching workflow. | Letting callers pick arbitrary strings. |
| Relevant rights/choices | Authoritative decision store per purpose and scope. | Using one `consented=true` flag for all activities. |
| Temporary grant expiry | Grant service/PAM holding current state. | Trusting only a token issued hours ago. |
| Data sensitivity | Classification/metadata and appropriate content review. | Labeling every nameless table "non-personal". |

### 6.3. Attributes can become stale

An instructor switches classes at 10:00, yet the relationship cache updates at 12:00. Without freshness checks, they may continue viewing the old class's progress.

Define **acceptable freshness**, invalidation, and behavior when policy sources are unavailable. Never default to trusting stale attributes for high-risk actions.

## 7. Boundaries by tenant and work relationship

In multi-tenant learning platforms, tenant isolation is a mandatory layer of system access control.

### 7.1. Cross-tenant access

A manager in organization A enters a URL for a profile in organization B. If the API only checks role `company_manager` and returns data, that is an **object-level control failure** commonly called *Broken Object Level Authorization* (BOLA/IDOR).

**Never substitute unpredictable IDs or hidden frontend buttons for backend checks.**

### 7.2. Teaching relationships

Instructors should see **learners belonging to classes they currently teach within assigned scope**, not everyone in the same tenant. Relationships change when courses end, instructors change, or learners transfer.

### 7.3. The "super admin" role

Infrastructure admin accounts may need system configuration rights, yet do not necessarily need access to learner profile contents. Consider separating:

- Infrastructure/configuration admin rights.
- Account and metadata management rights.
- Personal data viewing rights.
- Sensitive content viewing rights.
- Data export and sharing rights.

**System admin is not automatically admin of every processing purpose.**

### 7.4. Aggregate queries and small groups

A dashboard returning completion rates for a tiny group may indirectly reveal an individual's progress despite hiding names. Authorization must evaluate **granularity and re-identification risk**, not just a table name like `aggregated_reports`.

## 8. Binding purpose into data and processing flows

### 8.1. Purpose at activity and data-product level

A piece of data may serve multiple appropriate purposes, yet **should never be labeled "usable for everything"**.

Examples:

| Data | Candidate purposes to evaluate | Boundaries needed |
| --- | --- | --- |
| Email | Login, account notices, separate marketing where appropriate. | Recipients/channels and conditions per purpose. |
| Lesson progress | Personal display, instructor support, group reporting. | Granularity and who views each scope. |
| Quiz results | Learning feedback, certification. | Never auto-use for employment decisions. |
| Usage events | Bug diagnostics, feature analytics where appropriate. | Do not retain raw detail indefinitely or build new profiles. |
| Assignment files | Feedback/grading within defined purpose. | Do not auto-route to unassessed AI/partners. |
| Security logs | Incident detection/investigation. | Do not repurpose for advertising. |

This table describes **candidate purposes requiring evaluation**, and does not assert all purposes are lawful or implemented.

### 8.2. Purpose does not live in the database naturally

The same `learning_events` table may be accessed by multiple services. To bind purpose, an organization needs:

1. A **purpose registry** with owners, scopes, and policies.
2. Data flows, APIs, datasets, and vendors linked to approved purposes.
3. Checks where data is **granted, queried, exported, or reused**.
4. Constraints on analytics jobs and downstream systems.
5. Purpose-tracked auditing with minimal data.
6. Detection of unpurposed flows or data contract drift.

A `purpose_id` label is organizational evidence, **not a preventive control if every service can ignore it**.

### 8.3. Preventing function creep

When a team wants to use learning history to score staff productivity, assess whether it is a **new purpose**, whether data is necessary, and what basis/conditions and impacts apply. Never simply create an `HR_READ` role to reuse the table.

## 9. Policy decision point and policy enforcement point

An architecture typically separates:

- **PEP (Policy Enforcement Point):** actual point blocking/allowing queries, masking fields, or applying conditions, e.g., API gateway, service, database access layer, export worker.
- **PDP (Policy Decision Point):** component evaluating policies and returning decisions.
- **PIP (Policy Information Point):** source supplying attributes/relationships such as IAM, tenant registry, purpose registry, subject rights.
- **PAP (Policy Administration Point):** place managing, reviewing, versioning, and publishing policies.

This is a **reference architectural model**; smaller systems may enforce within a single service, provided decisions stay consistent, verifiable, and hard to bypass.

~~~mermaid
flowchart TD
    A["Authenticated user / workload"] --> B["API / Data service: PEP"]
    B --> C["PDP: role + relation + resource + action + purpose + context"]
    D["IAM / auth session"] --> E["PIP: trusted attributes"]
    F["Tenant, class, data classification"] --> E
    G["Purpose registry, scoped rights/choices"] --> E
    H["Grant, time, risk/incident context"] --> E
    E --> C
    I["PAP: reviewed and versioned policies"] --> C
    C --> J{"Decision"}
    J -- "Deny" --> K["Return no data; appropriate response"]
    J -- "Review" --> L["Additional assessment/approval"]
    J -- "Allow with obligations" --> M["PEP filters rows/columns, action, export, and audits"]
    M --> N["Permitted data store / report / downstream"]
~~~

### 9.1. Obligations accompanying decisions

Beyond `allow`, a policy can return **obligations**:

- Return only `sync_status` and `last_updated_at`.
- Include only learners in assigned classes.
- Mask email/phone if unneeded for the task.
- Disallow export; render only in support UI.
- Require an active ticket.
- Log minimal audit metadata.
- Access valid only until grant expiration.
- Restrict results when third-party data is present.
- Require second-person confirmation before high-impact operations where designed.

If the PDP returns `allow with restrictions` yet the PEP **fails to enforce restrictions**, actual control fails.

### 9.2. Policies should default to deny when conditions are missing

For personal data requests, missing identity, tenant, policy version, or approved purpose typically requires **denying data** or routing to review. Never fall back to `allow_all` on PDP timeouts.

Emergency mechanisms, if needed, must be **separate conditional, protected, and post-reviewed paths**, never disabling privacy checks system-wide.

## 10. Rule model: from role to contextual decision

A well-formed rule statement:

> **An instructor currently assigned to class X** may **view progress** of **learners in class X** for the **purpose of learning feedback**, within minimal necessary data; **does not include viewing sensitive files, bulk export, or using results for employment evaluation**.

Another rule:

> **Support staff** may view only **account status and sync errors** for **learners tied to open tickets**, within the **handling window**, with appropriate auditing; no access to submissions unless separately assessed and decided.

### 10.1. Rule components

| Component | Example | Verification question |
| --- | --- | --- |
| Principal condition | Role `teacher` and active status. | Does the role come from a trusted source? |
| Relationship | Teacher assigned to class X. | Is the relationship still valid? |
| Resource condition | Record belongs to class X and tenant A. | Are tenant/record verified from DB? |
| Action | `view_progress`. | Does the endpoint block other `export` actions? |
| Purpose | `teacher_feedback`. | Is the purpose registered and approved? |
| Privacy constraints | Processing restrictions/related purposes on data? | Is the decision source fresh and properly scoped? |
| Context | Session, time, ticket, environment where appropriate. | Is context server-verified or client-sent? |
| Obligation | Mask unneeded fields, metadata audit. | Does the PEP actually enforce it? |

### 10.2. Never rely solely on role for column authorization

If an instructor may see `progress_percent` but not `medical_note`, controls must constrain **returned data**, even if both fields sit in the same record or JSON object.

## 11. Purpose-based policy registry sample

The following YAML illustrates a **governance record**, not a production-ready configuration.

~~~yaml
policy_id: learning-purpose-access-v1
policy_status: illustrative_pending_review
policy_owner: learning-privacy-and-data-governance
processing_activity_ref: learning-course-delivery
legal_and_privacy_assessment_ref: pending_context_review
purposes:
  - purpose_id: teacher-feedback
    description: Provide feedback for assigned learners
    allowed_data_categories:
      - learning_progress
      - assessment_summary
    allowed_actions:
      - view_progress
      - view_assessment_summary
    allowed_principal_relationships:
      - assigned_teacher_of_learning_group
    prohibited_actions:
      - bulk_export
      - send_to_external_ai
      - use_for_hr_ranking
    retention_rule_ref: pending_context_review
    rights_handling_ref: pending_context_review

  - purpose_id: support-case-resolution
    description: Diagnose a specific support case
    allowed_data_categories:
      - account_status
      - sync_error_metadata
    required_context:
      - authenticated_support_agent
      - active_case_link
      - approved_access_window
    allowed_actions:
      - view_diagnostic_fields
    prohibited_actions:
      - view_unrelated_assessment_content
      - export_personal_records
    retention_rule_ref: pending_context_review

  - purpose_id: aggregate-course-reporting
    description: Report course completion at appropriate group level
    allowed_data_categories:
      - completion_aggregates
    allowed_actions:
      - view_group_report
    extra_checks:
      - small_group_reidentification_risk
      - tenant_scope
    prohibited_actions:
      - infer_unapproved_individual_scores

change_triggers:
  - new_data_category
  - new_purpose_or_recipient
  - new_ai_feature
  - changed_subject_rights_handling
  - changed_retention_or_export
release_gate: not_approved
~~~

This sample intentionally leaves `pending_context_review`. **Never flip everything to `approved` without assessing basis, necessity, impact, rights, data flows, and real controls.**

### 11.1. Distinguish permitted data from necessary data

`allowed_data_categories` is the **upper bound of the policy**; endpoints should still return **only fields needed for the specific operation**. Allowing progress views does not mean returning full historical event streams.

### 11.2. Use stable IDs and versioning

Every purpose, action, and policy should have an ID and owner. Rule edits require **versioning**, approvers, effective dates, rollback plans, and verifying which version systems run.

## 12. Purpose- and context-aware authorization pseudocode

The TypeScript snippet below illustrates combining multiple conditions. Attributes must be **fetched by the backend from trusted sources**; this is not an automated legal decision engine.

~~~typescript
type Action =
  | "view_progress"
  | "view_diagnostics"
  | "export_records"
  | "send_to_ai";

type Decision =
  | { effect: "deny"; reasonCode: string }
  | { effect: "review"; reasonCode: string }
  | {
      effect: "allow";
      purposeId: string;
      allowedFields: string[];
      maxRecords: number;
      audit: "metadata_only";
    };

type TrustedRequest = {
  principalId: string;
  principalRoles: string[];
  principalTenantId: string;
  resourceId: string;
  resourceTenantId: string;
  dataCategory: string;
  action: Action;
  approvedPurposeId: string | null;
  assignedLearningGroup: boolean;
  activeSupportCase: boolean;
  supportGrantActive: boolean;
  subjectRestrictionForPurpose: boolean;
  processingConditionsMet: boolean;
  policyVersionCurrent: boolean;
};

function decideAccess(req: TrustedRequest): Decision {
  // All attributes must be verified by backend/PIP;
  // never accept consent, tenant, or approved flags directly from client.
  if (!req.processingConditionsMet || req.subjectRestrictionForPurpose) {
    return { effect: "deny", reasonCode: "processing_not_permitted" };
  }
  if (!req.policyVersionCurrent || req.approvedPurposeId === null) {
    return { effect: "review", reasonCode: "policy_or_purpose_unverified" };
  }
  if (req.principalTenantId !== req.resourceTenantId) {
    return { effect: "deny", reasonCode: "tenant_boundary" };
  }

  if (
    req.action === "view_progress" &&
    req.approvedPurposeId === "teacher-feedback" &&
    req.principalRoles.includes("teacher") &&
    req.assignedLearningGroup &&
    req.dataCategory === "learning_progress"
  ) {
    return {
      effect: "allow",
      purposeId: req.approvedPurposeId,
      allowedFields: ["lesson_id", "progress_percent", "updated_at"],
      maxRecords: 1,
      audit: "metadata_only"
    };
  }

  if (
    req.action === "view_diagnostics" &&
    req.approvedPurposeId === "support-case-resolution" &&
    req.principalRoles.includes("support_agent") &&
    req.activeSupportCase &&
    req.supportGrantActive &&
    req.dataCategory === "sync_error_metadata"
  ) {
    return {
      effect: "allow",
      purposeId: req.approvedPurposeId,
      allowedFields: ["sync_status", "error_code", "updated_at"],
      maxRecords: 1,
      audit: "metadata_only"
    };
  }

  // Export and AI transmission need specific policies, never inherited from read.
  return { effect: "deny", reasonCode: "no_matching_authorization_rule" };
}
~~~

**Limitations of the illustration:** The function uses aggregate booleans like `processingConditionsMet`. Real systems must bind check logic to **processing activities, bases/conditions, data categories, permission scopes, and effective timestamps**. No single Boolean flag replaces a multi-purpose privacy record.

### 12.1. Why does the result return a field list?

The PEP needs to know not just `allow`, but also **how to filter output**. If the API query returns both `email` and `assessment_note` and only the frontend hides them, data has reached the client and can be inspected via network responses.

### 12.2. Verify object-level permissions too

`assignedLearningGroup=true` is meaningful only when verified **for the exact requested resource**. Having a relationship with *some* arbitrary class does not justify viewing a learner in another class.

## 13. API PEP: never trust client-selected object identifiers

### 13.1. BOLA/IDOR in an endpoint

Sample API:

~~~text
GET /api/learners/{learnerId}/progress
~~~

Insufficient if checking only:

~~~text
if user.role == "teacher":
    return progress(learnerId)
~~~

Check the requester's relationship to that exact learner, the record's tenant, purpose, and applicable restrictions.

### 13.2. Recommended processing flow

~~~mermaid
sequenceDiagram
    participant U as User/Client
    participant A as Learning API (PEP)
    participant I as Identity/Relationship
    participant P as Policy Decision
    participant D as Data service
    U->>A: Request progress for learner X
    A->>I: Verify principal, tenant and class relationship
    I-->>A: Trusted attributes
    A->>P: Action + resource + approved purpose + context
    P-->>A: Decision, allowed fields and limits
    alt Allowed
        A->>D: Query restricted resource/fields
        D-->>A: Filtered result
        A-->>U: Minimum necessary fields
    else Denied or review required
        A-->>U: No personal data; appropriate response
    end
~~~

### 13.3. Rule against broad fetch followed by arbitrary filtering

Where possible, apply restrictions **before data leaves privileged layers**. Fetching 10,000 records and returning one can still create risks in logs, caches, debuggers, job memory, and downstream paths.

Especially in multi-tenant systems, **placing tenant and relationship predicates directly in queries** reduces the risk of frontend omissions.

### 13.4. Do not leak data in errors

When denied, responses should exclude record contents, tokens, sensitive reasons, or partial results prior to checking. Consider **hiding object existence** from unauthorized callers where appropriate.

## 14. Database row-level security and column restrictions

### 14.1. Using the database as a defense-in-depth layer

Row-level security (RLS) can restrict which rows a database principal sees, particularly when multiple query paths exist.

Conceptual SQL illustration (exact syntax and session mechanics must be evaluated per DBMS):

~~~sql
-- EDUCATIONAL EXAMPLE: do not use directly in production.
-- Tenant condition must come from server-verified context.
CREATE POLICY tenant_isolation_policy
ON learner_progress
USING (
  tenant_id = current_setting('app.tenant_id', true)
);
~~~

**Important warning:** A session variable like `app.tenant_id` is trustworthy only if the application and database control **who can set it**, properly reset it when using connection pools, and prevent roles from bypassing RLS unchecked. If a client can set arbitrary values, the policy creates no real tenant boundary.

### 14.2. RLS does not prove purpose

RLS restricts rows, yet **does not determine why a user may view data**. The same row may be legitimately viewed for a support task yet inappropriate for advertising. Combine with purpose policies at API, data service, or data access layers.

### 14.3. Avoid granting `SELECT *` for every job

Restricting by **views/columns** avoids transmitting unneeded data. For example, a diagnostic view exposes only `sync_status`, `error_code`, and `updated_at` instead of the full profile.

Never rely solely on the frontend hiding fields in display tables.

### 14.4. Stored procedures and service identities

Highly privileged stored procedures or service accounts can bypass controls regular APIs follow. Inspect **actual execution paths of jobs, migrations, reports, exports, and admins**, not just one user-facing endpoint.

## 15. Purpose-based permissions in reporting and data analytics

### 15.1. Dashboard viewing does not equal source-data viewing

A training manager may need group completion rates to adjust schedules. They may **not need** minute-by-minute video watch times or individual answer contents.

### 15.2. Separating data products

Separate into:

- **Operational progress:** data helping learners resume lessons.
- **Teacher feedback:** datasets scoped to assigned classes.
- **Aggregate analytics:** group figures aligned with purpose.
- **Support diagnostics:** technical fields for specific errors.
- **Security monitoring:** bounded system-protection data.
- **Research/AI data products:** only after evaluating purpose, basis, rights, recipients, and risk.

A data warehouse holding everything does not mean every warehouse principal may query every data product for every purpose.

### 15.3. Small-group reporting

A column showing "incomplete count = 1" in a two-person team can let a manager infer identity. Controls must evaluate **re-identification risk, group sizes, joinable fields, and repeated queries**, rather than automatically labeling aggregates "anonymous".

### 15.4. Data export permissions

Exports create new copies potentially outside the main system. Maintain a separate action, volume/sensitivity limits, recipient authorization, minimal logging, and copy-handling rules. `view_report` does not imply `export_raw_records`.

## 16. Purpose-based permissions in AI and inference

### 16.1. A new processing path is more than one API call

When an AI recommender receives learning history, it may involve:

- Prompts/inputs containing personal data.
- Context retrieval from vector stores or databases.
- Tool logs and session memory.
- Embeddings or inferred labels linked to individuals.
- External providers or subprocessors.
- Outputs fed back into profiles or decision-making.
- Retention, deletion, and related rights scopes.

**Permission to read data for search does not automatically grant permission to send that same data to external AI.**

### 16.2. Checking at retrieval time

A model may retrieve documents from a shared store. If the system checks permissions only at indexing time without checking **principal, resource, purpose, and context at retrieval time**, documents from other tenants/classes can enter prompts or answers.

### 16.3. Permissions over inferred data

Labels like `likely_to_drop_out` or `engagement_score` attached to learners can constitute personal data. Determine who may view them, for which purpose, accuracy, contestability/rights, and retention; never treat them as "AI-generated so free to use arbitrarily".

### 16.4. Lower-data alternatives

Before enabling recommendations, consider using **topics the learner just selected** rather than full submission history; or compute internally on reduced-granularity data if still fit for purpose.

## 17. Data subject choices and rights in authorization

An access policy does not look solely at caller identity. It may also need **decisions concerning the data subject**.

### 17.1. Do not use a single "consented" flag

A `consent=true` status does not describe:

- Consent for which purpose?
- Which notice and choice version?
- Who holds authority to consent, especially for children?
- Which data fields and recipients?
- From when does withdrawal take effect?
- Which activities rely on consent and which on another basis?

**Not all processing relies on consent**, and a withdrawal must be evaluated against actual scope/basis under applicable law.

### 17.2. Objection or restriction of processing

A user may object to an activity where conditions apply. Policies should **halt affected flows specifically**; neither turning that state into a blanket ban on validly based activities, nor letting marketing flows continue merely because a role still holds read access.

### 17.3. Access, rectification, and erasure

Rights fulfillment workflows may require staff to view data to locate sources, yet granted scope must fit the request. Rectification/erasure also requires evaluating **third-party data, valid exceptions, copies, and derived data**.

### 17.4. Per-purpose rights rather than whole-record switches

For example, an email may remain needed for login while marketing is halted. Policies must block `send_marketing_message` under relevant conditions without **deleting account-login emails by default** if a valid basis remains.

## 18. Authorization and retention limits

Purpose-based access must align with **per-purpose retention rules**.

### 18.1. When a purpose ends

A data product may retire while data remains in the system for another validly based purpose or retention obligation. The system must:

1. Halt actions belonging to the ended purpose.
2. Restrict recipients and further use.
3. Evaluate deletion/anonymization/restriction appropriate to each source.
4. Preserve minimal evidence and valid exceptions where applicable.
5. Block jobs/replays from recreating halted flows.

Never treat "data is still in the database" as proof that all processing purposes remain active.

### 18.2. Data under legal hold

If data is retained for a valid basis such as preserving evidence, do not use it for advertising or AI training merely because it exists. Policy may permit **defined preservation/inspection operations** while prohibiting other consumption flows.

### 18.3. Backup restoration

After a restore, legacy grants or stale choice/rights states may reappear. Establish mechanisms to **reapply latest effective decisions** before resuming data processing within affected scope.

## 19. Access in async jobs, queues, and caches

### 19.1. Enqueue-time checks are insufficient

A report export task is created at 09:00 while the manager is still assigned; at 09:30 their access changes; the worker starts at 10:00. Checking only at enqueue time allows exporting data **after access expired**.

Define policies for **execution-time re-checks**, especially for high-risk actions or data subject to updated rights decisions.

### 19.2. Jobs need identity and purpose

Jobs must not run with `data_platform_superuser` credentials bypassing all controls. Record request source, purpose, tenant, scope, and grant status, and use a least-privilege service identity.

### 19.3. Caching decisions carries risk

PDP caching cuts latency yet can serve **stale roles, relationships, rights, or purposes**. Implement TTLs, invalidation, versioning, or source re-checks for sensitive actions.

Some operations may use appropriately evaluated caches, yet **never apply identical staleness tolerance universally**.

### 19.4. Event replay and retries

An old event stating "permitted to share for marketing" may be replayed after a user changes their choice. Workers must rely on **current state and valid versions**, rather than treating historical payloads as perpetual grants.

### 19.5. Permission signals in data pipelines

Data traverses multiple tiers: API → queue → analytics store → report → export. Each step needs **purposes, recipients, and policies for its own activity**, never inheriting an initial `allow` to do anything downstream.

## 20. Authorization and third-party data

Learners may upload screenshots containing classmates' names and chats. An instructor permitted to view submissions for grading **does not gain permission to use third-party contents in those images for other purposes**.

Measures to consider:

- Instruct users to minimize data before upload.
- Scope access to grading/feedback purposes, not marketing or research by default.
- Mask unneeded info on display/extraction.
- Restrict who can download originals.
- Evaluate rights of other data subjects and indirect collection sources.
- Track file copies, retention, and recipients.

**Relationship to the uploader does not imply rights over every individual appearing in the data.**

## 21. Access during emergencies and temporary access

### 21.1. Emergency context is not a default bypass

An incident-response engineer may need temporary access to operational data. Conditions should include **specific incident, scope, action, expiry, owner, and post-review**.

If a **break-glass** mechanism exists for when normal IAM fails, it must be pre-arranged, bounded, and verifiable—not a client-supplied `isEmergency=true` flag bypassing all policies.

### 21.2. Separate config access from content access

Recovering a service via network config or fixing a job may require **zero access to lesson results**. Authorization should enable technical recovery without creating unneeded access to personal content.

### 21.3. Never use tickets to mint a new lawful basis

An emergency ticket may prove operational need, yet **does not waive statutory/contractual conditions**. When an activity demands separate privacy/legal assessment, appropriate mechanisms apply even in emergencies.

### 21.4. Post-review does not replace upfront controls

Logging for "review later" is inadequate when narrower permissions could be granted upfront. Post-review supplements designed scenarios, never legitimizing out-of-scope access.

## 22. End-to-end scenario: multi-tenant learning platform

### 22.1. Context and user groups

The platform serves multiple enterprises. Each enterprise manages its own training classes. Stakeholders include:

- Learners viewing personal progress.
- Instructors assigned to classes.
- Training managers per enterprise.
- Platform support staff.
- Security and operations teams.
- A new content recommendation service.
- Each enterprise's HR department.
- Storage or AI vendors where integrated.

Data includes emails, classes, progress, quiz results, uploaded assignments, access events, and inferred data if generated.

### 22.2. Typical requests

| Request | Caller | Illustrative authorization check |
| --- | --- | --- |
| View own progress. | Learner A. | Check subject–record relation, exact account, needed fields. |
| View class X progress. | Instructor B assigned to class X. | Only learning data for feedback, bounded objects and fields. |
| View class Y progress. | Instructor B unassigned to Y. | Deny despite valid `teacher` role. |
| View group completion rate. | Tenant A manager. | Filter tenant, authorize report, check small groups. |
| Export all individual submissions. | Tenant A manager. | Not inherited from report viewing; needs dedicated purpose and conditions. |
| View account error codes for ticket. | Support C with valid ticket. | Diagnostic fields only, time window, audit, and ticket link. |
| Generate productivity score from learning history. | Tenant A HR. | New purpose needs separate assessment; HR role alone does not permit. |
| Send assignments to external AI. | Recommendation service. | Not inferred from read permission; check purpose, vendor, data/conditions. |
| Access Tenant B via URL. | Tenant A manager. | Deny on backend before returning data. |

### 22.3. Risk point 1 — Instructor switches classes

B taught class X last month and now moved to class Z. The `teacher` role did not change. If the API caches relationships too long, B continues viewing class X learners.

**Design:** authoritative relationship source, effective windows, invalidation, and query-time class checks.

### 22.4. Risk point 2 — Support has a ticket yet opens wrong person

A ticket describes a login issue for learner C, yet the support agent changes `learnerId` in the URL to D. If the system checks only for *an* open ticket without checking **whether the ticket pertains to D**, a vulnerability arises.

**Design:** policy checks **ticket–subject–resource** binding, not merely having any open ticket.

### 22.5. Risk point 3 — Small-group reporting table

A manager needs completion rates, yet one team has two people. Aggregate outputs combined with work schedules can reveal who failed to complete.

**Design:** evaluate granularity and re-identification risk; rather than just labeling data "aggregate", check query filters and outputs.

### 22.6. Risk point 4 — Using learning data for HR

A training manager wants to grant HR access to rank engagement using video watch time. This may be a **distinct purpose**, impacting employee rights and opportunities.

**Design:** do not open new roles or data products until purpose, basis/conditions, necessity, transparency, accuracy, rights, and impact assessment (where needed) are clear. Consider **lower-data group stats**.

### 22.7. Risk point 5 — AI retrieves cross-tenant documents

The recommendation service uses a shared vector search; Tenant B's assignment data appears in Tenant A learners' results because ACL filters were omitted at retrieval.

**Design:** check tenant, permissions, and purpose **before placing content into model context**, test for leakage, and reconcile indexes with current permissions.

### 22.8. Risk point 6 — Learner rights/preferences change

A learner changes an optional choice for personalized recommendations. The recommender already enqueued a job; showing an off toggle in the UI does not necessarily stop the job.

**Design:** per-purpose decision sources, versioned change events, execution-time worker checks, recipient coordination, and replay safety.

### 22.9. Scenario conclusion

No single role ensures all activities above behave properly. **Authorization must bind to specific resources, relationships, tenants, actions, purposes, rights/choices, and currently valid context.**

## 23. Purpose- and context-aware test cases

Test suites must combine **positive cases, negative cases, and boundary checks**, using synthetic test data rather than needlessly copying real profiles.

| Test case | Expected result |
| --- | --- |
| Learner views own progress record. | Only data and actions in valid scope returned. |
| Learner swaps ID to someone else's. | Returns no data belonging to others. |
| Tenant A manager accesses Tenant B ID. | Denied at backend. |
| Instructor no longer assigned to class X. | Cannot continue viewing class X via cache/old access. |
| Support holds ticket C yet queries D. | Denied because ticket–resource mismatch. |
| Support requests `view_diagnostics`. | Only diagnostic fields, no excess submissions/emails. |
| Support changes action to `export_records`. | Does not inherit read rights for export. |
| API receives client-sent `purpose=marketing`. | Untrusted input ignored; uses approved purpose from trusted source. |
| Resource holds sensitive data outside purpose. | Masked/restricted or routed to appropriate review. |
| Purpose rights state changes. | Affected flows reflect decision per conditions. |
| Optional consent absent while other purpose has basis. | Do not lump processing; evaluate per purpose. |
| Data restricted under legal hold. | Not auto-used for marketing/AI or other purposes. |
| Old token still holds revoked role. | Sensitive decisions re-checked appropriately. |
| Queue job runs after grant expires. | Checks validity at execution time, not solely enqueue. |
| Policy source timeout. | No fallback auto-allowing everything. |
| PEP receives `allow with fields`. | Never exposes fields outside allowlist. |
| Database connection pool reuses session. | Tenant/role context reset, no prior user bleed. |
| Valid export for Tenant A. | Only Tenant A sources, permitted volume/fields, and recipient. |
| Very small group report. | Evaluated for identifiability prior to output. |
| AI retrieval for Tenant A learner. | Tenant B documents excluded from prompt/context. |
| Restore old permission snapshot. | Current permissions/restrictions reapplied before serving. |
| Policy version or purpose registry updated. | Triggers review and staged rollout. |
| User holds multiple roles. | Do not inadvertently combine into out-of-scope permissions per purpose. |
| Run tests with synthetic accounts. | No production data access needed just to test controls. |

### 23.1. Testing goes beyond HTTP status codes

An API returning `403` at the main endpoint while still pushing an event to a queue before evaluation, or logging sensitive data, still poses risk. Inspect **network, backend, caches, queries, data flows, and recipients**.

### 23.2. Test group-inherited permissions too

A principal may receive rights directly, via groups, inherited roles, or service tokens. Testing must examine **combined policies and delegation paths**, not just the simplest-configured account.

### 23.3. Test relationship and data changes

Instructor swaps, tenant transfers, class closures, account status updates, profile edits, or purpose changes can all require **re-evaluating permissions**.

## 24. Policy logging and accountability

### 24.1. What to log

A decision may need to store:

- Principal identity reference and workload type.
- Action, resource, and tenant at appropriate granularity.
- Evaluated purpose/processing activity.
- Policy ID/version and outcome.
- Timestamp, check source, applied obligation types.
- Ticket or grant where relevant.
- Denial/review reason codes.
- Signals of export, scope violation, cache errors, or missing attributes.

### 24.2. Never log raw sensitive data in audits

Do not copy submission contents, emails, prompts, tokens, or children's statements into decision logs if accountability is met using IDs, metadata, and protected references.

### 24.3. Illustrative JSON

~~~json
{
  "decision_id": "AUTHZ-DEMO-004",
  "occurred_at": "2026-11-30T09:00:00+07:00",
  "principal_ref": "demo-teacher-01",
  "action": "view_progress",
  "resource_ref": "demo-learner-02",
  "tenant_ref": "demo-tenant-A",
  "purpose_ref": "teacher-feedback",
  "policy_id": "learning-purpose-access-v1",
  "result": "allow_with_field_restrictions",
  "obligations": ["limit_to_progress_fields", "metadata_audit"],
  "personal_data_payload_logged": false,
  "example_only": true
}
~~~

This log is synthetic data. Real audit records can also be personal data of employees/vendors; they require defined purposes, read permissions, and retention limits.

### 24.4. Monitor denied decisions

High denial rates may reflect attacks, integration bugs, or overly strict policies relative to valid needs. Analyze **root causes and trends**, rather than loosening rules just to lower `deny` rates.

## 25. Policy governance and accountability allocation

| Role | Primary responsibility | Evidence |
| --- | --- | --- |
| Product/business owner | Define features, purposes, and needed data levels. | Business requirements, action and user lists. |
| Data owner/steward | Classify data, relationships, tenants, data products, and lineage. | Inventory, schemas, mappings, sharing rules. |
| Privacy/Legal | Determine basis, conditions, rights, and statutory purpose limits. | Processing records, conditions, expert opinions, impact assessments where needed. |
| Security/IAM | Ensure identity, roles, ABAC, JIT, PAM, and policy safety. | IAM configs, privilege-escalation tests, credential management. |
| Backend/data engineering | Implement PEP/PDP/PIP, row/column limits, APIs/jobs. | Policy tests, API contracts, queries, dataflow evidence. |
| Analytics/AI team | Enforce permissions and purposes for pipelines, derived data, and models. | Data product scopes, model inputs/outputs, retrieval checks. |
| UX/Support/DSR | Explain rights accurately, handle intake and responses. | Notices, rights records, UX testing. |
| Compliance/QA | Verify rules work, monitor drift and changes. | Coverage, test logs, audits, and CAPA. |
| Hierarchical approver | Decide scope/release and residual risks within authority. | Decision logs, conditions, approvers, expirations. |

### 25.1. Separate policy authors from approvers

An engineer or system owner can propose rule changes. For sensitive data or broad access changes, require review/approval per risk and proper authority. Never let someone wanting to export data **add `allow export_all` and self-confirm**.

### 25.2. Policy as code still needs content review

Putting policies in Git, CI/CD, or policy engines aids testing and traceability, yet **does not ensure rules are right on purpose**. Require specialist review, testing on live flows, and rollback paths when errors surface.

### 25.3. Resolving policy conflicts

If a role allows while a purpose policy denies, establish **clear conflict-resolution rules**. Mandatory protective constraints generally cannot be overridden by a broader role. Never adopt a blanket "any allow beats all denies" rule.

## 26. When must impact be assessed or designs changed?

Authorization is a protective layer, not a cure-all for every data activity. In-depth assessment may be needed when:

- Adding data uses outside initial expectations.
- Creating individual scores, inferred profiles, or high-impact decisions.
- Combining learning and HR data.
- Using children's data, sensitive info, or vulnerable groups.
- Sharing with new recipients/AI or transferring data into new legal contexts.
- Experiencing difficulty fulfilling access, correction, erasure, or objection rights.
- Authorization depends on unverifiable relationship sources.
- Enabling large-scale export, publication, or re-identification.
- Extending retention or reusing data after its purpose ends.

**Do not assume a single trigger mandates a DPIA everywhere.** Examine applicable law and actual risk. Often the best solution is **not performing the processing activity** or using aggregated/less detailed data rather than piling on authorization rules.

## 27. KPI/KRI: measuring purpose-aware authorization effectiveness

| Metric | Meaning | Limitation |
| --- | --- | --- |
| % of personal-data endpoints with tested PEP. | API control coverage. | Having a PEP doesn't prove rules are right. |
| Count of data products without purpose owners. | Purpose governance gap. | Registry may lag actual data flows. |
| Count of roles with export or `read_all`. | Broad permission surface. | Must check actual usage and scope. |
| % of queries verifying tenant/object. | Cross-tenant access risk. | Must test API/service and direct query paths. |
| Access persisting after assignment changes. | Stale relationship attributes or caches. | Track tokens/sessions and downstream systems. |
| Jobs using expired purposes. | Risk of using data post-purpose. | Distinguish activities with independent bases. |
| Out-of-scope exports detected. | Uncontrolled copy risk. | Rising detections may reflect better monitoring. |
| % of PDP decisions with version/evidence. | Investigation/accountability readiness. | Does not equal full user transparency. |
| Excess fields in API responses. | Unenforced data minimization. | Inspect payloads, not just UI. |
| Cross-tenant AI retrieval incidents. | Retrieval ACL effectiveness. | Never rely solely on user complaints. |
| Restores reviving stale permissions. | Access-state controls during recovery. | Requires proper drills. |
| % of rule changes reviewed and tested. | Governance discipline. | Approval count does not replace review quality. |

Never optimize by **increasing allows** to improve business throughput or **logging everything** for more evidence. Balance purpose alignment, data minimization, and operability.

## 28. Common misconceptions and errors

| Misconception | Why dangerous? | Fix |
| --- | --- | --- |
| "Logged in means allowed access." | Authentication does not replace authorization. | Check action/resource/purpose/context. |
| "Teacher role can view all learners." | Ignores class and tenant relationships. | ReBAC/ABAC per specific resource. |
| "Read access allows export." | Export creates new propagating copies. | Separate action and policy. |
| "Client-sent Purpose ID suffices." | Purposes can be spoofed. | Trusted registry and workflow source. |
| "One consent flag covers all processing." | Wrong scope and differing legal bases. | Evaluate per purpose/conditions. |
| "RLS enabled means privacy compliant." | RLS does not solve purpose and rights. | Combine legal, API, and downstream layers. |
| "Admins can read all content." | Infrastructure rights differ from profile viewing. | Separate roles, tasks, and data. |
| "Frontend field hiding is enough." | Data remains in API responses. | Filter at PEP/data layer. |
| "Aggregated data never identifies." | Small groups enable re-identification. | Assess granularity and linkable sources. |
| "Checked at job enqueue means no re-check." | Permissions or purposes may change. | Re-check at execution by risk. |
| "Allow by default on policy timeout." | Infra errors open control bypasses. | Fail secure and dedicated emergency path. |
| "Token expiry alone is enough." | Caches/sessions may remain alive. | Revoke and re-verify when needed. |
| "AI only gets internal context so it's safe." | May retrieve wrong tenant or reuse data. | Policies at retrieval and recipients. |
| "More detailed logs are always better." | Audits create sensitive data copies. | Log metadata sufficient for purpose. |
| "Legally approved means all queries valid." | Conditions may be narrower than actual actions. | Evidence testing scope and data flows. |
| "Legal hold lets us use data for anything." | Preserving evidence creates no new purpose. | Restrict usage to hold purpose. |
| "New purpose just needs a new role." | May need basis and impact assessment. | Privacy review before new data flows. |
| "One policy edit lasts forever." | Roles, relationships, partners, and rights shift. | Versioning and re-assessment triggers. |

## 29. Self-check questions

**Question 1.** Is successful authentication enough for an instructor to view all learners' progress?

**Hint:** No. Requires role, assigned class relationship, tenant, action, purpose, and applicable conditions.

**Question 2.** RBAC helps, yet what is missing when a support agent only handles learner A's ticket?

**Hint:** Missing specific ticket–learner–resource relationship, duration, field types, and purpose.

**Question 3.** Is a client-sent `purpose_id` sufficient proof of a valid purpose?

**Hint:** No. Requires registry/flow/owner and conditions verified from a trusted source.

**Question 4.** Why shouldn't a `read_progress` role automatically grant `export_all`?

**Hint:** Export creates out-of-scope copies, increases recipients/reuse potential, and is hard to revoke.

**Question 5.** PDP returns `allow_with_restrictions`, yet the API returns all columns. Where is the bug?

**Hint:** The PEP failed to enforce obligations, leaving output data unconstrained.

**Question 6.** Someone authorized in Tenant A alters the URL to Tenant B. What must happen?

**Hint:** Backend checks ownership/tenant and denies before returning data, never relying on unpredictable IDs.

**Question 7.** If a manager views an aggregate dashboard for a two-person group, is it guaranteed free of personal data?

**Hint:** No. Assess re-identification risk from small groups and linkable sources.

**Question 8.** A learner withdraws consent for an optional purpose. Must all account data be deleted immediately?

**Hint:** Do not jump to conclusions; evaluate consent-dependent activities, rights, and other purposes with valid bases.

**Question 9.** Why is tenant-scoped RLS alone insufficient to govern marketing from learning data?

**Hint:** RLS limits rows/tenants, yet does not decide purpose, recipients, or downstream actions.

**Question 10.** A worker starts after export access expired, though the job was enqueued earlier. What should be checked?

**Hint:** Current permission and condition states at runtime, purpose/subject-restriction versions, and target data.

**Question 11.** Why might AI-inferred data need separate authorization?

**Hint:** Inferred labels can relate to individuals and impact evaluations/rights, even if not self-submitted.

**Question 12.** Does DPO/Legal approval of processing scope replace testing APIs/SDKs?

**Hint:** No. Legal evaluation and technical enforcement need separate evidence verified across data flows.

**Question 13.** An instructor may grade files uploaded by learners. Can they automatically use third-party photos in the files for marketing?

**Hint:** No. Relationship with the uploader grants no rights over third-party data or new purposes.

**Question 14.** The policy engine loses connectivity. Why is `allow_all` inappropriate?

**Hint:** Easily opens out-of-scope access; design fault tolerance and dedicated conditional emergency paths.

**Question 15.** When an employee transfers teams, is updating their role enough?

**Hint:** Update relationships, grants, tokens/sessions, data product access, vendors, and other access paths as relevant.

**Question 16.** Why shouldn't policy decision logs store full submission contents?

**Hint:** Accountability is met via metadata and references; logging full contents creates extra sensitive copies.

**Question 17.** When should you consider not processing data rather than adding more rules?

**Hint:** When data is unneeded, a new purpose lacks sufficient conditions, impact is high, or less data still achieves the goal.

## 30. Purpose- and context-aware authorization checklist

### A. Purpose, data, and obligations

- [ ] Defined features, processing activities, and specific `purpose_id`.
- [ ] Identified legal bases, conditions, notices, and rights per actual activity.
- [ ] Distinguished data needed for the purpose from other data in the same table.
- [ ] Assessed sensitive data, children, staff, and third-party data where relevant.
- [ ] Listed eligible data products and downstream/vendor flows.
- [ ] New purposes do not reuse permissions or bases from old purposes automatically.
- [ ] Defined retention, deletion/restriction, and inferred-data policies.
- [ ] Conducted impact assessments or specialist reviews when law/risk requires.

### B. Identity and trusted context

- [ ] Principals authenticated via appropriate sources; never trust client-sent IDs.
- [ ] Roles, relationships, tenants, scopes, purposes, and rights fetched from trusted sources.
- [ ] Assignments include effective windows and update/revocation mechanisms.
- [ ] Each action separates view, edit, delete, export, send to recipient, and profiling.
- [ ] Checked per specific resource/record, not merely app-wide roles.
- [ ] Tenant/cross-tenant constraints enforced at backend and data layer.
- [ ] Handled stale attribute caches and policy source unavailability.
- [ ] JIT/break-glass access uses separate conditional paths, not default bypasses.
- [ ] Do not use location, device, or employee behavior for access decisions unless needed and appropriately conditioned.

### C. Enforcement across data paths

- [ ] PEP enforces decisions and obligations before data leaves.
- [ ] Row/column, sensitive field, and volume limits match the task.
- [ ] Frontend field hiding does not replace backend checks.
- [ ] BOLA/IDOR tested with other users' and tenants' IDs.
- [ ] RLS or DB policies use trusted context sources and session resets.
- [ ] Stored procedures, service accounts, export workers, and admin paths reviewed.
- [ ] Purpose and rights checks enforced at key downstream steps.
- [ ] Queues/retries re-check current decisions at execution when needed.
- [ ] Caches and tokens do not keep revoked access alive out of scope.
- [ ] AI retrieval never injects unauthorized data into prompts/model context.
- [ ] Exports or vendor sharing have separate actions, policies, and data scopes.
- [ ] No fallback permitting all data when PDP/PIP fails.

### D. Monitoring and governance

- [ ] Policies have owners, versions, reviewers, and effective dates.
- [ ] Changes in purpose, roles, relationships, data, vendors, or AI trigger reviews.
- [ ] Unit/integration/negative tests exist for policies and data flows.
- [ ] Audits capture principal, resource, action, purpose, outcome, and version appropriately.
- [ ] No excess sensitive data copied into audits, tickets, or alerts.
- [ ] Metrics track cross-tenant access, broad roles, exports, and overdue grants.
- [ ] Processes exist to handle drift, incidents, and related subject rights.
- [ ] Restores and migrations do not revive revoked permissions/purposes.
- [ ] Releasers never bypass unproven conditions on their own.
- [ ] Engine `allow` results are never called "lawful" without full assessment.

This checklist supports control design and verification, **and is not a certification of legal compliance or zero privacy risk**.

## 31. Conclusion

**Purpose- and context-aware authorization** shifts from the simplistic question **"Which role does this person hold?"** to a precise decision: **"Which verified identity may perform which action on which data, for which evaluated purpose, under which currently valid conditions and context?"**

RBAC structures permissions, ABAC/ReBAC add relationships and attributes, and purpose-based policies prevent personal data from leaving its defined context. However, effectiveness requires **PEPs enforcing decisions on actual data**, from APIs, databases, and exports to queues, analytics stores, AI, and vendors—and when permissions, purposes, recipients, or deadlines change, systems **re-evaluate** instead of leaving `allow` open indefinitely.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, strong authorization pairs with **purpose limitation, data minimization, lawful basis, transparent notice, subject rights, Privacy by Design, sharing, retention, deletion, and risk governance**. A technically valid grant is only the starting line; using data **for the right purpose and within the right scope** is the goal.

**Before permitting a query or a new data flow, ask: "Who is asking, what do they want to do with whose data, which purpose was evaluated, which context and rights remain valid, and what will the system block and prove if the request exceeds scope?"**
