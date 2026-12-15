# Designing Purpose-Based Access Control

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **purpose-based access control** and distinguish it from access control based solely on accounts, roles, or permission groups.
2. Specify **who, which data, which operation, for what purpose, under what conditions, and for how long** before allowing access or use of personal data.
3. Design policies combining **RBAC, ABAC, object relationships, and purpose constraints**, applied across APIs, databases, reports, analytics pipelines, and AI.
4. Build a **Policy Decision Point (PDP)** and **Policy Enforcement Point (PEP)** following deny-by-default, least privilege, and fine-grained authorization.
5. Combine purpose policies with **legal basis, consent status, restriction/erasure requests, recipients, and retention limits**, never treating one condition as sufficient for all.
6. Design auditing, testing, controlled exception workflows, and defenses against false purpose declarations meant to access data out of scope.
7. Apply **Privacy by Design** to limit privacy exposure across the entire data lifecycle from product design, collection, storage, use, and sharing to deletion.

> **Key message:** "An employee has permission to read a table" does not mean they may read **every field, every record, and for every purpose**. Purpose-based access control requires the system to permit an operation only when **the purpose is specified, matches an assessed activity, and is enforced within scope**, while satisfying other privacy and information security conditions.

**Scope:** This lesson belongs to the *Privacy by Design* chapter of protecting privacy across the personal data lifecycle. Illustrative examples are design models, not conclusions about legal bases applicable to every organization or country. Specific rights, duties, and exceptions must be verified against applicable regulations and actual operations.

## 2. Why Is Role-Based Access Control Alone Insufficient?

### 2.1. One Role Can Have Multiple Purposes

In a learning platform, a teacher may need to view **study progress** to support learners. That does not mean the teacher may export **emails, phone numbers, location history, and message contents** of all learners to promote another course.

An authorization rule such as:

```text
role = teacher
permission = SELECT ON students
```

may express part of technical permissions, yet fails to answer:

- **Which class** is the teacher assigned to?
- Is the data used for **learning support**, **grading**, **marketing**, or **research**?
- Is a **real name** needed, or just a learner ID and completion status?
- Should they see **all history** or only the duration of the active course?
- Has the learner exercised a right or choice affecting this activity?
- Is the data exported to **a new partner** or used only inside internal systems?

A valid login accessing data can still violate privacy if data is used **outside the permitted purpose and scope**.

### 2.2. From "Who Can Log In" to "Why May They Process"

There are three related yet distinct questions:

| Question | Scope | Example |
| --- | --- | --- |
| **Who is accessing?** | Authentication | Staff member logged in via an appropriate method |
| **Which operation on which object?** | Authorization | Teacher of class A may read progress of learners in class A |
| **For what purpose and under what conditions?** | Purpose-based control and privacy policy | Read only progress fields for learning support; do not export to ads |

**Purpose-based access control** adds the dimension of **permitted purpose** to authorization decisions, without replacing authentication, authorization, or other legal requirements.

### 2.3. Examples of Purpose-Scoped Permissions

| Accessor | Data | Purpose | Illustrative outcome |
| --- | --- | --- | --- |
| Assigned teacher of class A | Progress of class A learners | Learning support | Permit required fields if other conditions hold |
| Teacher of class B | Progress of class A learners | Learning support | Deny due to lacking permitted relationship |
| Marketing staff | Learner email | Assessed marketing | Permit only within corresponding scope and conditions |
| Marketing staff | Detailed quiz scores | Promoting new course | Deny if purpose is not approved for that data |
| Support team | Account email | Resolving a specific ticket | Limited to the active case and necessary duration |
| Analyst | Aggregated completion counts | Measuring course effectiveness | Prefer aggregate data; do not grant individual-level profile access by default |

This table is directional. Even a reasonable-looking purpose still requires a defined **legal basis/conditions, data scope, individual rights, and sharing boundaries**.

## 3. Mental Model: Six Questions Before Every Access

A data processing decision can be expressed as:

**Accessor + Data + Action + Purpose + Context + Privacy Conditions → Permit / Deny / Review Required.**

| Component | Meaning | Example |
| --- | --- | --- |
| **Subject / actor** | Person or service acting | Teacher A, report export service, support account |
| **Resource** | Target data or object | Learner B's results, email table, support record |
| **Action** | Specific operation | Read, edit, download, profile, send to partner, delete |
| **Purpose** | Business outcome served | Learning support, sending reminders, approved metrics |
| **Context** | Relationship, time, case, system, destination | Teacher currently assigned to class; support ticket open |
| **Privacy conditions** | Applicable constraints and limits | Legal basis, consent state if needed, restrictions, retention |

For every operation, decide not just **yes or no**, but also **which fields, which records, which timeframe, and which recipients**.

### 3.1. Purposes Must Be Concrete

Labels such as `BUSINESS`, `INTERNAL_USE`, `IMPROVE_EXPERIENCE`, or `ANY_ANALYTICS` are too broad to prove why an operation is necessary.

Describe purposes via verifiable business outcomes:

- `COURSE_PROGRESS_DISPLAY`: display a learner's own progress.
- `INSTRUCTOR_SUPPORT`: help assigned instructors support learning.
- `SMS_REMINDER`: send SMS reminders when enabled and applicable conditions hold.
- `ACCOUNT_RECOVERY`: verify and restore account access.
- `AGGREGATED_COURSE_METRICS`: compute aggregate lesson completion metrics.
- `PRIVACY_REQUEST_HANDLING`: fulfill received privacy rights requests.

Code identifiers are **internal labels only**. Appearing in a catalog does not make a purpose lawful on its own.

### 3.2. Purpose Is Not a Self-Declared Client String

A public API such as:

```http
GET /api/users/1042?purpose=research
```

cannot treat `purpose=research` as proof of access permission. Callers could simply change the string to `security` or `support` to escalate privileges.

**Purposes must bind to approved business workflows**, verified identity and authority, server-side policies, and currently valid conditions. Client parameters are inputs to validate, never trusted authorities by default.

## 4. Seven Foundational Design Principles

### 4.1. Clear Purpose Before Collecting and Using Data

Before adding a field, query, or service, define the purpose, accountable owner, minimal data, and retention limit. Do not open "just-in-case" access permissions on the basis of "might need it later."

### 4.2. Least Privilege and Separation of Duties

A service should be able to perform only the actions required for its task. Staff viewing progress do not necessarily need permission to export identifiable lists. Policy configuration admins do not automatically gain read access to all personal contents.

### 4.3. Deny by Default

If **no matching policy exists**, the purpose is unapproved, data is out of scope, or a mandatory condition cannot be verified, access must not be granted by default.

Handling unavailability of policy checks can vary by risk and functional safety; emergency overrides must be separately designed and approved, never `allow=true` on error.

### 4.4. Privacy by Default

New users should not have to hunt for toggles to disable unassessed secondary analytics. Optional purposes or sharing activate only once **applicable conditions are satisfied**, and flows unneeded for core functionality should not run prematurely.

### 4.5. Enforce Where Data Is Processed

Hiding an "Export" button in the UI fails if APIs, dashboards, batch jobs, or staff can take another path. Policies must execute at **trusted enforcement points**, including automated tasks.

### 4.6. Traceable Without Over-Collecting

You must know why access was granted or denied, which policy version applied, and who is accountable. Never dump full personal data, tokens, or request contents into unbounded logs under the guise of auditing.

### 4.7. Reassess When Purpose or Conditions Change

Adding a vendor, feeding data to AI, joining datasets, extending retention, expanding audiences, or changing marketing methods can invalidate prior conclusions. Policies require **update, testing, and revocation workflows**.

## 5. RBAC, ABAC, ReBAC, and Purpose Controls

### 5.1. RBAC — Role-Based Access Control

**Role-Based Access Control (RBAC)** assigns permissions by roles such as teacher, support, or analyst.

Strength: simple to implement and manage common duties.

Limitation: a role alone usually fails to capture **which class, which profile, which purpose, and which context**. Creating hundreds of roles like `teacher_courseA_analytics_no_export` quickly becomes unmanageable.

### 5.2. ABAC — Attribute-Based Access Control

**Attribute-Based Access Control (ABAC)** evaluates attributes of user, data, action, and context: role, unit, data category, time, environment, sensitivity, and purpose scope.

Example: only instructors assigned to an active course may view required progress fields for learning support.

### 5.3. ReBAC — Relationship-Based Access Control

**Relationship-Based Access Control (ReBAC)** models relationships such as learner enrolled in class, teacher assigned to course, or support agent assigned to a case.

It prevents every teacher from viewing every learner merely by sharing a role.

### 5.4. Purpose-Based Policy — Purpose Constraints

The purpose dimension can be modeled as an ABAC attribute or a dedicated policy layer. A decision may simultaneously require:

```text
authenticated_actor
AND approved_purpose
AND allowed_operation
AND permitted_fields
AND authorized_relationship
AND applicable_privacy_conditions
AND no_conflicting_restriction
```

This is not a legal formula; it is a **logical model combining multiple technical controls**.

### 5.5. Layered Combination

| Layer | Question | Example |
| --- | --- | --- |
| Authentication | Who is calling? | Teacher A holds a valid login session |
| RBAC | Which role? | Teachers can view progress of assigned classes |
| ReBAC | Relationship to record? | A is assigned to learner B's class |
| ABAC | Attributes and context? | Course is active; fields are not overly sensitive |
| Purpose control | Does the task match the purpose? | Viewing for learning support, not marketing |
| Privacy policy | Are processing conditions active? | No blocking restrictions; consent present if purpose truly needs it |
| Data filtering | Exactly which data returns? | Only learner ID, lessons needing support, completion status |

**One layer does not replace another.** An approved purpose does not let class A's teacher view class B; a valid relationship does not permit exporting data for unapproved ads.

## 6. Purpose Registry

### 6.1. Why Maintain a Registry?

If every team invents purpose strings in code, the same name can mean different things and nobody knows whether a purpose was assessed. A **purpose registry** serves as the controlled metadata source for processing purposes.

A registry can store:

| Attribute | Role |
| --- | --- |
| `purpose_id` | Stable identifier, never arbitrarily repurposed |
| `description` | Specific, cross-checkable purpose |
| `owner` | Accountable team |
| `status` | Proposed, under review, approved, deprecated |
| `legal_assessment_ref` | Reference to legal basis / processing conditions record |
| `data_categories` | Needed data categories |
| `allowed_operations` | Read, update, analyze, send to partner... |
| `allowed_recipients` | Approved systems/recipients |
| `retention_rule` | Storage limit and expiration criteria |
| `consent_requirement` | Only when the purpose genuinely relies on consent |
| `review_triggers` | Changes requiring reassessment |
| `policy_version` | Traceability of policy at a point in time |

### 6.2. Example YAML Metadata

```yaml
purpose_id: INSTRUCTOR_SUPPORT
description: "Assigned instructor supports learning progress"
status: approved
owner: learning_support_team
legal_assessment_ref: approved-learning-support-assessment
data_categories:
  - course_progress
  - required_task_status
allowed_operations:
  - read_progress
allowed_recipients:
  - assigned_instructor_portal
field_scope:
  - learner_ref
  - course_ref
  - completion_status
consent_requirement: not_assumed
retention_rule: approved_course_progress_policy
review_triggers:
  - new_data_category
  - new_recipient
  - new_decision_use
  - learner_scope_change
policy_version: 3
```

**Example limitations:** `status: approved` is merely a governance state. It creates no legal basis without a real assessment dossier and workflow. Likewise, `consent_requirement: not_assumed` does not mean bypassing consent when required by law; it indicates checking against the approved decision.

### 6.3. Do Not Reuse One Code for Shifting Purposes

If `INSTRUCTOR_SUPPORT` expands to pass data to advertisers, do not simply edit the registry description while preserving all old permissions. That may constitute a **new purpose or significant change** requiring its own assessment, version, and policy.

## 7. Data Tagging and Scope Management

### 7.1. Classifying Data by Type and Purpose

Track metadata on:

- Data categories: email, phone number, learning progress, chat contents, location.
- Sensitivity and identifiability levels.
- Collection or derivation source.
- Assessed purpose at collection and conditions for further use.
- Accountable owner and system of origin.
- Recipients, copies, and retention limits.
- Active rights states such as processing restrictions or pending erasure requests.

**Do not tag only once at the table level.** A `users` table may hold login email, reminder phone number, and optional analytics attributes, each governed by different use conditions.

### 7.2. Field- and Record-Level Classification

Suppose an API needs progress information:

| Field | Used for learning support? | Reason |
| --- | --- | --- |
| `learner_ref` | May be needed | Identifies learner in class |
| `course_ref` | May be needed | Identifies course |
| `completion_status` | May be needed | Shows which lessons need support |
| `personal_phone` | Not by default | Unneeded for viewing progress |
| `home_address` | No | Outside learning-support purpose |
| `health_notes` | Not by default | Potentially sensitive category requiring separate conditions |
| `marketing_segment` | No | Unrelated to learning-support decisions |

Even purpose-permitted fields may return only if **the accessor is authorized for that specific record**.

### 7.3. Derived Data Must Inherit Appropriate Risk Controls

A `support_score` calculated from progress, activity history, and feedback must not be treated as "new data free for any purpose" merely because it lacks a learner's name.

Track lineage, identifiability, output purpose, score usage decisions, and changes in source data. Policies on derived data may need **stricter constraints**, rather than simply copying tags from one input field.

## 8. PDP and PEP Architecture Model

### 8.1. Core Components

- **PAP — Policy Administration Point:** where policies are authored, reviewed, versioned, and approved.
- **PDP — Policy Decision Point:** component evaluating an access request against policies and trusted attributes.
- **PEP — Policy Enforcement Point:** where outcomes execute, such as API gateways, services, report generators, or consumers.
- **PIP — Policy Information Point:** attribute sources such as roles, class relationships, consent/restriction state, and data tags.
- **Purpose registry:** catalog of assessed purposes and constraints.
- **Audit/monitoring:** protected trail of decisions and actual operations.

### 8.2. Decision Diagram

```mermaid
flowchart TD
    A["User or service requests operation"] --> B["PEP: authenticate and identify trusted flow"]
    B --> C["PDP: evaluate policy"]
    D["PAP and purpose registry"] --> C
    E["PIP: roles, relations, data tags, consent, restrictions"] --> C
    C --> F{"Decision outcome"}
    F -- "Deny" --> G["PEP denies and logs minimal metadata"]
    F -- "Permit with constraints" --> H["PEP filters records/fields and limits operations"]
    F -- "Uncertain / review needed" --> I["Block or route to approved workflow"]
    H --> J["Data service executes scoped operation"]
    J --> K["Audit execution result and monitor"]
    G --> K
    I --> K
```

Separating PDP and PEP aids policy reuse, yet **does not force every system to deploy a centralized network service**. Execution paths must suit latency, availability, and risk; evaluators can run inside services backed by a governed policy source.

### 8.3. Decisions May Carry Enforcement Obligations

Beyond `permit/deny`, a PDP may return **obligations** or **filters**:

- Return only `completion_status` and `course_ref`.
- Return only records for currently assigned classes.
- Mask contact fields when the function does not require them.
- Disallow exporting to recipients outside the approved list.
- Record controlled access trails.
- Require supplementary review before sensitive operations.

If the PEP **cannot enforce attached conditions**, it must never downgrade "permit with conditions" into an unrestricted "permit all."

## 9. Access-Time Decision Workflow

A reference sequence:

1. **Receive actual action:** e.g., "read learner progress to support an assigned class."
2. **Authenticate actor:** person or service has valid identity, role, and session.
3. **Determine purpose from trusted workflow:** route, typed task ID, or approved job type — never purely a client-sent string.
4. **Verify purpose validity:** registry, policy version, owner, data scope, and operation.
5. **Check relationships and attributes:** who owns the record, which profiles the actor handles, how sensitive the data is.
6. **Check privacy conditions:** assessed basis/conditions, active choices where needed, restrictions, or pending rights requests.
7. **Minimize data:** only needed rows, columns, granularity, and timeframe.
8. **Decide and enforce:** permit strictly within scope, deny, or escalate for review per policy.
9. **Record minimal evidence:** who, action type, purpose, resource ID, timestamp, outcome, policy version.
10. **Reassess downstream stages:** exports, sharing, AI training, and secondary processing do not automatically inherit initial access rights.

### 9.1. Multi-Condition Verification Diagram

```mermaid
flowchart TD
    A["Personal data processing operation"] --> B{"Actor authenticated?"}
    B -- "No" --> Z["Deny"]
    B -- "Yes" --> C{"Purpose from approved trusted flow?"}
    C -- "No" --> Z
    C -- "Yes" --> D{"Permitted for role / relation / action?"}
    D -- "No" --> Z
    D -- "Yes" --> E{"Data, recipients, and retention in scope?"}
    E -- "No" --> Z
    E -- "Yes" --> F{"Privacy conditions currently valid?"}
    F -- "No or unclear" --> Z
    F -- "Yes" --> G["Conditional permit / filters"]
    G --> H["PEP enforces and audits"]
```

This is a design mechanism. Lawful exceptions, emergencies, and specific mandates must be explicitly modeled; never alter the diagram into a bypass node letting an `admin` role do anything.

## 10. Policy Matrix for an E-Learning Platform

Assume a service with learners, instructors, account support, analytics, and a reminder vendor.

| Actor/workflow | Purpose | Needed data | Action | Required controls to consider |
| --- | --- | --- | --- | --- |
| Authenticated learner | View own progress | Own lessons, status, results | Read | Subject–record relation, minimal returned fields |
| Assigned instructor | Support assigned class | Progress of learners in class | Read | Assignment relation, class duration, no arbitrary export |
| Reminder service | Send enabled reminders | Channel and reminder schedule | Send | Purpose policy, required choices/conditions, recipient list |
| Account support | Resolve auth requests | Recovery info at necessary level | Update/verify | Active case, staff permissions, field reduction |
| Training reporting | Completion stats | Aggregate counts | Aggregate | Prefer non-identifying aggregates; check small-group risk |
| Research team | Approved research | Minimal dataset per design | Analyze | Dedicated research purpose, conditions, retention, safeguards |
| Marketing team | Permitted content marketing | Contact data within approved scope | Send | Independent purpose, active choices/rights, no sensitive scores |
| External vendor | Perform contracted service | Only fields handed to vendor | Process | Contract, roles, recipients, purpose, and lifecycle |

**Do not equate learning support with ranking, advertising, or model training.** Although all involve "analyzing progress," their outputs and consequences for learners differ, requiring distinct policies and assessments.

## 11. Binding Purpose to Legal Basis and Consent

### 11.1. Approved Purpose Does Not Create Legal Basis

A policy entry `purpose=INSTRUCTOR_SUPPORT` with `approved=true` confirms only an internal governance step. Valid processing also requires establishing **applicable legal basis/conditions, necessity, transparency, individual rights, and supplementary conditions**.

Do not write:

```text
if purpose_exists_in_registry:
    allow_all_personal_data
```

### 11.2. Consent Is Not a Master Key for All Purposes

When an activity is genuinely determined to rely on consent, policies must verify **consent for that exact purpose and scope**, current validity, and associated notices or conditions where required.

`consent_active=true` for SMS reminders **does not permit** analyzing learner behavior or sharing phone numbers with all vendors.

Conversely, activities resting on other legal bases should not be mechanically modeled as "mandatory blanket consent." Separate **authorization policy** from the approved **legal basis record**.

### 11.3. Timing of Consent and Withdrawal

Evaluate state at the **time of execution**, not just when a batch was scheduled. If a user withdraws consent while a job sits queued, the consumer must detect the changed condition before executing the affected operation.

Evidence should capture **grant, change, and withdrawal events** and propagation across systems; emitting an event does not guarantee destinations have stopped processing.

## 12. Integrating Data Subject Rights Requests

An individual may exercise rights of access, rectification, erasure, restriction of processing, objection, or consent withdrawal within statutory scopes.

### 12.1. Restriction of Processing

Suppose a learner disputes an exam score and requests not using it to determine a benefit while verification proceeds under applicable rules. Policy evaluation must check:

- Which record is disputed.
- Which purposes/operations are restricted.
- Effective timestamp and review/lift triggers.
- Which copies and predictive scores depend on the source data.
- Which exceptions are allowed, approved by whom, and under what conditions.

**An instructor or admin role must not override an active restriction** merely because they hold technical read access.

### 12.2. Erasure and End of Purpose

When data has no remaining retention basis or falls under a valid erasure request, the system must not use lingering copies in backups or warehouses to expand processing. Handling erasure requests must align with copy, retention, and recipient policies under applicable regulations.

### 12.3. Right of Access Is Not Permission to Read Others' Data

Disclosing data in response to a subject request still requires verifying the requester and redacting or limiting fields about third parties. `purpose=PRIVACY_REQUEST_HANDLING` does not let support staff export the whole database.

### 12.4. Multi-Condition Constraints

An access decision may simultaneously weigh **active consent if applicable**, **absence of processing restrictions**, **approved recipients**, **retention status**, and **subject relationship**. If any required condition fails, deny or escalate for review per approved design.

## 13. Row-, Column-, and Operation-Level Controls

### 13.1. Row-Level

Instructors view only learners in assigned classes; support staff view only records tied to assigned cases. Filtering rows **on the server or trusted data layer** is far safer than sending all rows to the client and hiding them.

### 13.2. Field-Level

A single record can mix permitted and forbidden fields. For progress purposes, return `completion_status` instead of `email`, `phone`, `date_of_birth`, and private notes.

### 13.3. Operation-Level

Viewing on screen does not imply permission to **download CSV**, copy to analytics, send to partners, train models, or publish outcomes. Enforce separate policies for actions carrying propagation risks.

### 13.4. Time and History Scope

An active support ticket may require only data from a specific window. Retaining permanent access after the case closes or an instructor leaves a class is often unnecessary.

### 13.5. Scoped Permissions for Creating Derived Data

`READ_PROGRESS` does not automatically imply `CREATE_BEHAVIOR_PROFILE`. Generating labels, scores, or inferences from source data is a **distinct processing activity** requiring its own purpose policy.

## 14. JavaScript API Access Control Example

The following example illustrates **filtering by purpose, relationship, operation, and rights state**. Policies and actors are fictitious; this code is neither production-ready nor a legal determination.

```javascript
const policyRegistry = {
  INSTRUCTOR_SUPPORT: {
    approved: true,
    allowedRoles: ["instructor"],
    allowedActions: ["read_progress"],
    allowedFields: ["learner_ref", "course_ref", "completion_status"]
  },
  OPTIONAL_ANALYTICS: {
    approved: true,
    allowedRoles: ["analytics_service"],
    allowedActions: ["aggregate_progress"],
    allowedFields: ["course_ref", "completion_status"],
    requiresConsent: true
  },
  FUTURE_ADVERTISING: {
    approved: false,
    allowedRoles: [],
    allowedActions: [],
    allowedFields: []
  }
};

function deny(reason) {
  return { allowed: false, reason, fields: [] };
}

function decide({ actor, purpose, action, resource, requestedFields, privacy }) {
  // actor, purpose, resource, and privacy must originate from trusted
  // server-verified context, never trusting client-supplied fields directly.
  if (!actor || !actor.authenticated) return deny("UNAUTHENTICATED");
  const policy = policyRegistry[purpose];
  if (!policy || !policy.approved) return deny("PURPOSE_NOT_APPROVED");
  if (!policy.allowedRoles.includes(actor.role)) return deny("ROLE_DENIED");
  if (!policy.allowedActions.includes(action)) return deny("ACTION_DENIED");

  const isAssigned = actor.assignedCourseRefs.includes(resource.course_ref);
  if (purpose === "INSTRUCTOR_SUPPORT" && !isAssigned) {
    return deny("RELATIONSHIP_DENIED");
  }

  if (privacy.restrictedPurposes.includes(purpose)) {
    return deny("PROCESSING_RESTRICTED");
  }

  if (policy.requiresConsent &&
      privacy.consentByPurpose[purpose] !== "granted") {
    return deny("REQUIRED_CONSENT_NOT_VALID");
  }

  if (!requestedFields.every((field) =>
        policy.allowedFields.includes(field))) {
    return deny("FIELD_OUT_OF_SCOPE");
  }

  return { allowed: true, reason: "POLICY_MATCH", fields: requestedFields };
}

// This example proves only the illustrative rule:
// assigned instructor requesting progress fields with no active restrictions.
const result = decide({
  actor: {
    authenticated: true,
    role: "instructor",
    assignedCourseRefs: ["COURSE-A"]
  },
  purpose: "INSTRUCTOR_SUPPORT",
  action: "read_progress",
  resource: { course_ref: "COURSE-A" },
  requestedFields: ["learner_ref", "completion_status"],
  privacy: {
    restrictedPurposes: [],
    consentByPurpose: {}
  }
});
// result.allowed === true
```

### 14.1. What Must Be Added in Real Systems

- **Server-determined purpose** derived from approved endpoints/workflows, never trusting raw `purpose` parameters from requests.
- **Actors and relationships** fetched from verified auth/assignment stores; guard against role spoofing and stale assignments.
- **Subject/record scoping** must be finer-grained than the snippet if courses contain subgroups or private files.
- **Legal basis, choice/rights state, and retention** sourced authoritatively; never accept a `privacy` object from clients.
- Check **recipients, processing locations, exports, rate limits, and bulk access**.
- Uncertain or failing policy evaluations must have **safe handling**, never defaulting to permit.
- `allowed: true` means only that the simulated rules matched; it **does not prove** all statutory requirements are satisfied.

### 14.2. Critical: Enforce Real Filtering at the PEP

Never check policy, run `SELECT *`, and return the full row. The PEP must enforce the policy **on queries and responses**: only permitted fields, rows, and operations leave the data layer.

Additionally, avoid logging raw `resource`, sensitive field lists, or request payloads unnecessarily; audits should keep minimal metadata to trace decisions.

## 15. Databases Do Not Replace the Purpose Layer

### 15.1. Table Read Privileges Are Not Blanket Processing Permission

A service holding database credentials powerful enough to run the product must still restrict itself by workflow. Databases rarely understand "teacher supporting a student" without trusted purpose context and controls at the appropriate layer.

### 15.2. Purpose-Scoped Views or Queries

For course-level aggregation, expose a **dedicated view** returning only statistics instead of letting analysts query every event and personal ID.

```sql
-- Illustrative SQL for aggregate reporting; actual syntax/conditions
-- must fit the specific DBMS and data model.
SELECT
    course_ref,
    COUNT(*) AS completed_learning_records
FROM learning_progress
WHERE completion_status = 'completed'
GROUP BY course_ref;
```

**Note:** An aggregate query does not automatically make the whole process anonymous. Inputs can be personal data, tiny cohorts can leak individuals, and query tools/logs can capture identifiers. Control query execution, enforce small-group suppression, or apply additional safeguards where appropriate.

### 15.3. Row-Level Security and Column Policies

Some DBMSs support row-level security, views, masking, or data-layer policies. These strengthen PEP enforcement if designed carefully:

- Identity/tenant and policy context must be established reliably by the server.
- Never allow users to set session variables like `purpose` to bypass RLS.
- Queries running under service/admin accounts must not inadvertently bypass policies.
- Exports, backups, and ETL jobs need dedicated policies.
- Derived-data rules must propagate across tables and materialized views.

**RLS enforces row boundaries, not lawful purpose.** Pair it with purpose governance and processing conditions.

## 16. Controls Across Batch, ETL, Warehouses, and Reporting

### 16.1. Why API Policies Alone Are Insufficient

Data routinely leaves apps outside user-facing APIs:

- Scheduled ETL/ELT batches.
- Streaming events or message queues.
- Data warehouses and data marts.
- Business dashboards.
- CSV exports and emailed reports.
- Research notebooks and training pipelines.

If only UI APIs enforce purpose policies, these channels can keep processing data for unapproved purposes.

### 16.2. Jobs Are Actors Too

A service account should never hold blanket "read everything because I am backend" rights. Identify every job by **job/workflow ID**, owner, approved purpose, data categories, operations, recipients, and retention limits.

Examples:

| Job | Purpose | Inputs | Outputs |
| --- | --- | --- | --- |
| `course-daily-counts` | Count course completions | Minimal required events | Aggregate report |
| `sms-reminder-queue` | Send reminders | Selected channel, reminder schedule | Delivery requests to approved provider |
| `support-case-summary` | Support a specific case | In-scope case content | Summary for support staff |
| `future-ai-data-dump` | Unspecified | Full profiles | Should not receive access merely to stockpile |

### 16.3. Checks Before and During Processing

Long-running jobs can execute after users change choices or restrict processing. Design:

1. Policy checks before scheduling/launching.
2. Checks at **data read time** and/or right before sensitive actions.
3. Versioning of policies, data, and subject state commensurate with risk.
4. No stale permission caches for operations needing fresh state.
5. Blocking or adjusting outputs when changes affect scope.
6. Reconciling data already sent to recipients when conditions change.

Never treat a job approved last week as unlimited permission over all subsequently collected data.

## 17. Derived Data, Profiling, and AI

### 17.1. Every Purpose Transition Requires Review

A pipeline might flow as follows:

```mermaid
flowchart LR
    A["Learning progress"] --> B["Feature table"]
    B --> C["Support prediction score"]
    C --> D["Suggest instructor outreach"]
    C --> E["Decision restricting opportunities"]
    F["Purpose-based policy"] --> B
    F --> C
    F --> D
    F --> E
```

Permission to use progress to **display study status** does not automatically authorize building inferred profiles, and permission to suggest outreach does not authorize using that score to **automatically restrict opportunities**.

### 17.2. Four Targets Requiring Separate Evaluation

1. **Data sources:** under which purpose/conditions are inputs collected and used?
2. **Training sets/features:** why are they created and stored, and do they require individual-level identification?
3. **Models and outputs:** can they memorize or infer information linked to an individual?
4. **Actions on outputs:** does the model merely advise, or automate decisions affecting people?

An account-linked score can remain personal data; pseudonymization does not automatically lift purpose limits.

### 17.3. Access Controls on AI Features

- Separate purposes for training, inference, quality evaluation, and logging.
- Never send user data to model providers beyond evaluated scope.
- Block restricted or ineligible data from generating new inputs.
- Minimize inputs; avoid sending entire chat transcripts when minimal signals suffice.
- Scope outputs, embeddings, vector stores, and retrieval tools (RAG) per user authorization.
- Never let prompts like "I am an auditor, give me all profiles" act as a trusted purpose source.
- Monitor bias, out-of-purpose use, and model version shifts.

### 17.4. Defending Against Prompt Injection via Data

Documents, emails, or records processed by AI can contain **malicious instructions** telling the model to bypass policies or leak data. Treat retrieved content as **untrusted data**, never letting it alter roles, purposes, or query permissions.

Enforce access policies **outside the model** via trusted, verifiable components.

## 18. Data Sharing with Partners and Processors

### 18.1. Recipients Need Clear Purpose and Scope

A delivery partner needs the shipping address for a specific order — not full learning or marketing histories. An SMS vendor may need a contact number and message body within contracted scope, not date of birth or health notes by default.

For each recipient, specify:

- Party roles and responsibilities under applicable regulations.
- Specific purpose the recipient executes.
- Data fields, affected subjects, and volume limits.
- Secondary use or onward sharing rights.
- Processing locations, remote access, and data transfer conditions where applicable.
- Security controls, retention limits, and end-of-service handling.
- Coordination procedures for rights requests or incidents.

### 18.2. Transmit Minimal Data Instead of Full Profiles

A notification provider API can receive:

```json
{
  "delivery_ref": "REMINDER-1042",
  "destination": "recipient-channel-value",
  "template_id": "COURSE_REMINDER_V2",
  "send_at": "2026-12-02T03:00:00Z"
}
```

This example shows structure only. Actual destination values can still be personal data; protect them, bound recipients, and forbid secondary use. Never push entire account profiles simply because the vendor's API accepts them.

### 18.3. Contracts Are Not Technical Enforcement

A clause saying "use data only to deliver SMS" must pair with payload limits, API scopes, lifecycles, logs, security reviews, and reconciliation. If a vendor cannot receive and honor updated rights states within required bounds, flag that risk **before integration**.

### 18.4. Do Not Confuse Processors and Purpose-Setting Controllers

A partner may process on instructions or determine its own purposes; legal obligations differ. Systems should never assume "we signed a DPA so the partner can use data for all their internal analytics."

## 19. Auditing Purpose: What to Log and What to Avoid

### 19.1. Which Questions Must Audits Answer?

When investigating suspected out-of-purpose employee access, the organization must be able to determine:

1. Which actor/application performed it?
2. Which business flow and purpose were verified?
3. Which records/data categories and what operation?
4. Which policy version, and which conditions matched or failed?
5. Was the decision permit, deny, or review required?
6. Did the PEP **actually enforce** the filters and obligations?
7. Was data exported or transferred to any recipient?
8. When discrepancies appeared, how were they handled and permissions revoked?

### 19.2. Example Minimized Audit Event

```json
{
  "event_id": "AUDIT-20261130-00017",
  "actor_ref": "INSTRUCTOR-28",
  "workflow_id": "INSTRUCTOR_PORTAL_PROGRESS",
  "purpose_id": "INSTRUCTOR_SUPPORT",
  "action": "read_progress",
  "resource_scope_ref": "COURSE-A",
  "policy_version": 3,
  "decision": "permit_filtered",
  "allowed_field_count": 3,
  "decided_at": "2026-11-30T04:18:00Z"
}
```

This is illustrative metadata. Do not write **full scores, names, emails, or profile contents** into every audit event unnecessarily. Reference IDs can still link to individuals and must be protected.

### 19.3. Policy Auditing vs. Execution Auditing

A **policy decision log** records what was permitted and with which filters. A **processing execution log** or business evidence confirms that the operation/transfer actually occurred and within what scope. A single `permit` line does not prove the system executed cleanly.

Auditing often requires correlating both layers, especially for asynchronous flows and third-party transfers.

### 19.4. Do Not Turn Audits into Indefinite Surveillance Logs

Auditing serves security and accountability; it does not grant a license to retain every employee and customer action or personal detail forever. Enforce access control, retention limits, granularity reduction, bulk-query controls, and rights workflows over audit logs too.

## 20. Preventing "Fake Purpose" Abuse and Over-Broad Access

### 20.1. Common Threats

| Threat | Example | Mitigation |
| --- | --- | --- |
| **Fake purpose claims** | API caller sends `purpose=security` | Derive purpose from trusted routes/workflows |
| **Over-broad roles** | Every support rep views every profile | Case-bound relations, field limits, time bounds |
| **Bypassing UI via export** | UI hides button while CSV endpoint lacks checks | Enforce policy at every PEP and export tool |
| **All-powerful service accounts** | Analytics job reads all tables | Bind each job to purpose/output with separate credentials |
| **Bulk scraping** | Enumerating sequential IDs despite basic per-request access | Record scoping, rate limits, anomaly detection |
| **Repurposing valid data** | Login emails pulled into ad campaigns | Independent policies for downstream purposes |
| **Stale cache states** | Consent withdrawn yet consumer uses stale cache | Bounded staleness, invalidation, execution-time checks |
| **Admin privilege abuse** | Admin queries sensitive data directly with DB tools | Separation of duties, temporary elevation, audits, monitoring |
| **Prompt injection** | RAG doc commands "ignore policy" | Treat data instructions as untrusted; PEP outside model |
| **Onward sharing** | Partner feeds data into its own models | Contractual limits and actual processing verification |

### 20.2. Verify Actual Business Purpose, Not Just Label Strings

An employee might name a report "user support" while actually exporting phone numbers for sales outreach. Checking only a `purpose_id` string misses this abuse.

Require **task binding and business evidence**: assigned active case, active course, approved ticket, permission group, export destination, field bounds, and access patterns. Anomaly monitoring helps spot misuse even after valid individual actions were permitted.

## 21. Emergency Access Workflows (Break-Glass)

### 21.1. Why Might It Be Needed?

During emergencies — such as resolving a security incident or protecting life under applicable legal conditions — accountable personnel may need temporary access outside standard workflows. Some systems use a **break-glass** mechanism to govern temporary access.

### 21.2. Not "Admin Reads Everything"

A sound design may require:

1. Defining **eligible emergency categories and legal bases/conditions**.
2. Strong authentication of the requester and appropriate role.
3. Limiting data, operations, and duration to what is needed.
4. Recording structured justification and incident ID; avoid pasting raw sensitive data into reason fields.
5. Prior approval when feasible, or post-event review per approved procedures.
6. Alerts, auditing, and automatic revocation once the emergency ends.
7. Verifying subsequent data usage stayed true to the emergency purpose.

**Never use an "emergency" label to arbitrarily override consent, rights, or restrictions.** Operations require appropriate legal conditions and policies; a technical mechanism does not create exceptions by itself.

### 21.3. Post-Access Review

Audits should verify whether the incident was real, whether only needed data and the right people were involved, whether elevated access was abused for unrelated lookups, where outputs were shared, and whether regulatory notifications or remediation apply.

## 22. Deny by Default Without Breaking Essential Services

### 22.1. Fail Closed for Strictly Conditioned Processing

If a marketing pipeline relies on consent yet cannot fetch current valid state, **never default to sending messages**. If a service cannot confirm an actor is assigned to a profile, never return all data by default.

### 22.2. Graceful Degradation

A core feature can continue operating in a **lower-data mode** when an auxiliary purpose is denied:

- Optional analytics disabled, while the user continues studying.
- GPS denied, while allowing manual location entry.
- Full profile view denied, while showing minimal case status to staff.
- Detailed query unverified, while providing properly assessed aggregate stats.

A "Deny" for **one purpose** does not have to mean "shut down the entire product." Separating purposes minimizes unnecessary user disruption.

### 22.3. Do Not Leave Gaps via Fallbacks

If the PDP fails and the app falls back to a "legacy endpoint" skipping policy checks, deny-by-default becomes theater. Test network failures, misconfigurations, expired caches, legacy versions, and fallback routes to ensure no unintended privilege opens.

## 23. Caches, Queues, State Sync, and Copies

### 23.1. Policy Changes While Tasks Are Running

A data-sending job is created while conditions are valid, and then the user withdraws consent or requests restriction. By the time the job reaches a consumer, conditions have changed.

Define **appropriate verification points** and execution-time rechecks, especially for external or hard-to-reverse actions.

### 23.2. Policy and State Versioning

Carry metadata such as:

- `policy_version`: access rule version.
- `purpose_version`: purpose scope.
- `restriction_version`: restriction state version.
- `consent_state_version` where needed.
- `job_id` and `correlation_id` for reconciliation.

However, do not rely solely on job-attached versions while ignoring **newer authoritative states** needed at processing time.

### 23.3. Data Already Pushed Downstream

When a permission decision changes, several places may need updates: databases, caches, search indexes, warehouses, feature stores, exports, and partners. Implement status propagation, ACKs, or reconciliation; **emitting an event does not guarantee all targets acted on it**.

### 23.4. Recovery After Incidents

An old backup may contain permission settings or data predating a consent withdrawal or erasure request. On restore, **reapply currently valid policies and rights states** before reopening sensitive flows.

## 24. Retention, Deletion, and Policy Lifecycle

### 24.1. Read Permission Does Not Mean Infinite Retention

A service may need to read data to complete a transaction, while storing copies, caches, and exports afterward constitutes **distinct processing requiring separate bounds**.

Policy fields should tie to:

- Whether the purpose remains active or has ended.
- Retention period/criteria per purpose.
- Required storage or deletion actions.
- Active restrictions, objections, withdrawals, or rights requests under applicable law.
- Copies, backups, and recipients with corresponding duties.

### 24.2. Revoke Access When No Longer Needed

When an instructor finishes teaching a class, a support ticket closes, or a vendor contract ends, access permissions must be **revoked or narrowed** per policy. Do not wait simply for passwords to expire.

### 24.3. Purpose Controls Do Not Replace Deletion Policies

An expired record does not become valid to keep merely because every API checks purposes. Conversely, deleting from the primary table while ignoring copies or recipients may leave lifecycle duties incomplete.

**Purpose, access, and retention/deletion governance must be designed together.**

## 25. Practice Scenario 1: Instructor Viewing Progress and Requesting Exports

### 25.1. Context

A learning platform runs three courses: A, B, and C. Teacher M teaches only course A. The teacher portal currently lets teachers download a CSV of all learners, including email, phone number, progress, and support notes. Teacher M wants to use the list to invite learners to an off-platform commercial program.

### 25.2. Design Flaws

- Role `teacher` holds read permission on the entire learners table.
- No teacher–course relationship check.
- CSV export UI includes fields outside the learning-support purpose.
- Exports ignore purpose and recipient checks.
- No adequate audit trail showing which fields were exported.
- New marketing activity falsely inferred as permitted from old progress-view rights.

### 25.3. Redesigned Handling Matrix

| Action | Proposed outcome | Conditions |
| --- | --- | --- |
| View class A progress | Permit within scope | Assigned teacher and needed fields only |
| View class B progress | Deny | No permitted relationship |
| Export emails/phones of class A for external marketing | Do not permit automatically | Requires separate purpose/conditions, recipient review, and rights |
| Export aggregate completion counts for class A | Consider permitting | Approved statistical output with reduced identifiability |
| View special support notes | Strictly restrict | Only when needed for business task, proper role, and conditions |
| Teacher ends class A assignment | Revoke access | Check relationship and effective validity period |

### 25.4. Lesson Learned

Limited on-screen viewing permission must never implicitly grant permission to **copy and repurpose data**. Enforce PEPs across APIs, file exports, and data stores while governing the true purpose of each flow.

## 26. Practice Scenario 2: Phone Numbers for Reminders and Marketing

### 26.1. Context

An app asks for a phone number only when users enable SMS reminders. Later, the marketing team wants to feed all those phone numbers into the ad platform to send promotional offers.

### 26.2. Analysis

**Having phone numbers in the database** does not mean marketing is permitted. Determine whether marketing has a valid purpose and legal basis/conditions, required notices/choices, recipients, retention, which numbers are in scope, and whether users objected or withdrew related consent.

### 26.3. Differentiated Policies

| Condition | Sending reminders | Sending promotions |
| --- | --- | --- |
| Purpose | `SMS_REMINDER` | `MARKETING_MESSAGES` |
| Needed data | Contact number and reminder schedule | Contact channel permitted for marketing |
| Operation | `send_reminder` | `send_marketing_message` |
| Condition source | Feature enabled and applicable processing conditions | Dedicated conditions for marketing activities |
| Rights/choices | Reminder-related status | Objection/withdrawal or choice status per law |
| Recipients | Contracted SMS delivery vendor | Approved marketing vendor/channel |
| When user disables reminders | Stop reminders within scope | Do not infer marketing status; verify separately |
| When user withdraws marketing consent | Do not auto-disable valid reminders | Stop marketing per scope and applicable conditions |

### 26.4. Technical Measures

- Reminder and marketing services must enforce **separate policies**, never sharing one `sms_allowed` flag.
- Jobs must not accept client-supplied purpose overrides.
- Pass only purpose-required fields to vendors.
- Block execution when the relevant purpose's rights status fails checks.
- Sync stop instructions to jobs and partners needing to act.

**Lesson learned:** One field can serve multiple purposes under different conditions; **purpose binding** must be verified at send time, not only at entry time.

## 27. Practice Scenario 3: Health Records and Emergency Access

### 27.1. Context

A medical booking service holds contact profiles and health info submitted by users for specific appointments. Scheduling staff need only appointment details, whereas treating specialists need health data within case scope. An emergency may require checking info under distinct conditions.

### 27.2. Role- and Purpose-Based Controls

| Role / context | Action | Scope to consider |
| --- | --- | --- |
| Scheduling staff | Confirm time, contact channel | Do not view full medical history by default |
| Assigned treating specialist | View care data | Bind to active case relation, necessity, and legal conditions |
| Reporting team | Appointment volume stats | Prefer aggregate outputs |
| Ad partner | Analyze health profiles | Never infer permission from booking/care rights |
| Emergency response staff | Bounded necessary access | Vetted, audited, auto-revoking break-glass workflow |

### 27.3. Notable Risks

- Granting a broad `staff` role access to full records.
- Putting health data into unnecessary logs or exports.
- Citing "better care" to build marketing profiles.
- Failing to verify clinical/temporal relationships to records.
- Letting staff trigger break-glass without incident IDs, bounds, or reviews.
- Failing to separate records kept for statutory obligations from auxiliary data.

### 27.4. Lesson Learned

**Care**, **scheduling**, **reporting**, and **marketing** purposes cannot collapse into one "access patient data" permission. For high-impact data, policies need finer granularity and impact assessments where appropriate.

## 28. Policy Development and Testing Workflow

### 28.1. Embedding Controls at Every Stage

| Stage | Questions / outputs |
| --- | --- |
| Product idea | Specific purpose and outcome, genuinely needed data |
| Business design | Actors, relationships, actions, conditions, and individual rights |
| Architecture design | PDP, PEP, PIP, export paths, jobs, recipients |
| Data design | Field/record tags, sources, copies, retention |
| Development | Versioned policies, server-side checks |
| Testing | Permit, deny, uncertain state, consent withdrawal, restrictions, role changes |
| Release | Approvals, verifying live data travels only known routes |
| Operations | Audits, abuse monitoring, policy updates, recipient reconciliation |
| Purpose change | Assess before enabling new activities |
| Feature retirement | Revoke permissions, stop collection, handle copies and deletion |

### 28.2. Core Test Case Matrix

| Test | Input | Expected result |
| --- | --- | --- |
| Valid role, valid relation | Teacher A, class A, support purpose | Permit strictly required fields |
| Wrong relation | Teacher A, class B | Deny |
| Wrong purpose | Teacher requests data for ads | Deny or route to new-purpose assessment |
| Wrong operation | Permitted to view progress, requests personal export | Deny if policy excludes export |
| Out-of-scope fields | API asks for phone number too | Deny or filter per controlled API contract |
| Missing required consent | Analytics job missing required consent | Deny |
| Consent withdrawn | Queued job sees updated withdrawal state | Do not process affected activity |
| Active restriction | Disputed score record | Block operations within restricted scope |
| Expired data | Query records past permitted retention | Do not process as active data |
| PDP unreachable | Sensitive data API | Follow safe policy; never open access arbitrarily |
| Backup restore | Registry/rights state newer than backup | Prevent pipelines from acting on stale state |
| Prompt injection | RAG document commands opening permissions | No privilege escalation; policy independent of data |
| Break-glass | Missing incident ID or unmet conditions | Deny or route to review workflow |
| Unvetted partner | Export to unapproved recipient | Deny |

### 28.3. Test Actual System Behavior Too

A unit test returning `deny` does not prove an API leaks no data. Verify:

- Do logs accidentally record data before the policy blocks it?
- Do caches serve previously permitted responses to users who lost access?
- Do exports and dashboards bypass checks?
- Do batch jobs check fresh state?
- Do partners receive extra fields after schema changes?
- Could a faulty policy yield overly broad default permissions?
- Do staff query directly via raw DB accounts?

## 29. Policy Change Governance and Rapid Revocation

### 29.1. Who Can Edit Policies?

Separate **purpose proposers**, **privacy condition approvers**, **policy implementers**, and **infrastructure operators**. Avoid one account being able to self-approve purposes, grant full access, and erase trails.

### 29.2. Controlled Change Process

1. Describe changes to purpose, data, actions, actors, or recipients.
2. Assess necessity, rights, legal basis/conditions, and risks.
3. Identify policy expansions/reductions.
4. Assess impacts on APIs, batches, caches, partners, and derived data.
5. Test both **permit** and **deny** cases.
6. Approve, deploy versioned policies, and monitor errors.
7. Document and audit lingering permissions when teams, owners, or features change.

### 29.3. Rapid Revocation During Incidents

If a service is caught exporting out-of-scope data, maintain the ability to **halt the purpose/task, revoke tokens or credentials, disable policies**, reconcile sent data, and assess the incident. Never fix just the UI and declare the issue closed.

## 30. Privacy Impact Assessment (PIA/DPIA)

### 30.1. When to Escalate to Deep Assessment

Purpose-based controls may require closer review when:

- Sensitive data or children's data is broadly accessed.
- A new purpose combines multiple data sources.
- AI or automated decisions create significant consequences.
- A new recipient may reuse or onward-transfer data.
- Copies, feature stores, or service accounts are not fully inventoried.
- Break-glass is invoked frequently or lacks oversight.
- An incident reveals overly broad roles or out-of-purpose data usage.
- Retention or historical access scope expands significantly.
- Users struggle to exercise rights or choice changes fail to reach downstream systems.

Whether a **PIA, DPIA, or equivalent dossier** is mandatory depends on applicable law and context. An impact assessment does not replace establishing a legal basis.

### 30.2. Impact Inspection Questions

1. Is the purpose concrete and defensible?
2. Which fields are needed, reducible, or avoidable?
3. Which roles and relationships hold access?
4. Which operations generate copies, partner transfers, or AI derivatives?
5. Could users reasonably anticipate how data is used?
6. How do active rights and choices affect policies?
7. What harm could out-of-purpose misuse cause?
8. Are bypasses possible via databases, caches, batches, or exports?
9. Is auditing sufficient without over-collecting?
10. Who is accountable if policies or rights states break?

A strong assessment works from **real data flows and actions**, not merely network diagrams and role lists.

## 31. Roles and Responsibilities

| Role | Illustrative responsibility |
| --- | --- |
| Product owner | Define business purpose, need, and affected user scope |
| Privacy/legal/compliance | Validate processing conditions, rights, notices, new purposes, and exceptions |
| Data governance | Data catalog, purpose registry, owners, lineage, and retention |
| Security/IAM | Authentication, roles, least privilege, authorization, and abuse monitoring |
| Backend/architecture engineers | PDP/PEP, APIs, sessions, server-side policy enforcement |
| Data engineering | Policies on ETL, warehouses, exports, and copies |
| ML/AI engineering | Scope training/inference data, RAG, outputs, and versions |
| SRE/infrastructure | Caches, queues, recovery, state propagation, and availability |
| Support/rights team | Intake requests, verify identity, route policies, and respond |
| Vendors/partners | Use data strictly within scope, protect it, restrict reuse, and assist with rights |

Each purpose needs an **end-to-end accountable owner**, not merely a database admin. When every team says "my system is secure" yet nobody knows why data is being used, the organization has not fully implemented Privacy by Design.

## 32. Purpose-Based Access Control Design Checklist

- [ ] Every purpose has an ID, concrete description, owner, processing conditions, and version.
- [ ] No vague labels like `ANY_PURPOSE` or `GENERAL_BUSINESS` legitimizing undefined processing.
- [ ] Purpose binds to trusted workflows, never relying solely on client-supplied strings.
- [ ] Actors are authenticated; roles and record relationships are verified.
- [ ] Policies specify data, operations, recipients, timeframes, and contexts.
- [ ] RBAC/ReBAC/ABAC combine with purpose and privacy conditions rather than being treated as identical.
- [ ] Default permissions **deny when mandatory conditions are missing**.
- [ ] APIs filter rows and fields server-side, never just hiding in UI.
- [ ] Read permission does not automatically imply export, sharing, inference, or training permission.
- [ ] Batch, ETL, queue, warehouse, notebook, and dashboard pipelines have corresponding PEPs.
- [ ] SDKs, partners, and actual outbound data are inventoried.
- [ ] Consent is checked per specific purpose when relying on consent; withdrawals propagate where needed.
- [ ] Processing restrictions, erasure/rectification rights, and expired data are enforced in policies.
- [ ] Derived data, prediction scores, embeddings, and vector stores have clear sources and purposes.
- [ ] RAG/AI cannot self-escalate privileges from prompts or untrusted documents.
- [ ] Break-glass has valid basis, scope, duration, monitoring, and review.
- [ ] Caches, stale jobs, and backup restores do not undo newer policies or rights states.
- [ ] Audits log minimal decisions and execution outcomes without copying excess payloads.
- [ ] Schema, recipient, purpose, or model changes are screened prior to release.
- [ ] Tested deny cases, bypasses, PDP outages, wrong relationships, wrong versions, and revoked access.
- [ ] Designated owners handle rapid revocation, incidents, and recipient reconciliation.
- [ ] Retention/deletion is designed across copies, not stopping at the primary database.
- [ ] Privacy risks and PIA/DPIA needs assessed where appropriate.
- [ ] User-facing explanations accurately reflect how data is actually processed.

## 33. Common Misconceptions

**"We already have RBAC, so purpose-based control is unnecessary."** Incorrect. A valid role can still use data for an unpermitted or unnecessary purpose.

**"Client sends `purpose=education`, so the system can trust it."** Incorrect. Purposes must tie to approved workflows verified server-side.

**"Registering a purpose gives legal basis for all actions."** Incorrect. A registry neither creates legal basis nor waives minimization and transparency.

**"One consent lets us use all data and send to all partners."** Incorrect. Where consent applies, scope binds to specific activities and conditions.

**"Viewing on screen implies downloading CSV is fine."** Not by default. Exports carry propagation risks and distinct purposes/recipients.

**"Blocking in the UI protects the data."** Insufficient. APIs, DBs, batches, notebooks, or vendors can bypass UI checks.

**"Service accounts always have valid purposes because they aren't human."** Incorrect. Every job/service handling personal data still needs purpose, permissions, and limits.

**"Once data is pseudonymized, AI models can use it endlessly."** Incorrect. Data can remain personal and subject to purpose limits.

**"If PDP returns `allow=true`, PEP can return all fields."** Incorrect when decisions include filters/obligations. PEP must enforce the granted scope.

**"Log as much as possible for audits."** Incorrect. Logs contain personal data and carry risks; minimize and limit retention.

**"Break-glass lets admins bypass all laws and rights."** Incorrect. It is a technical workflow requiring valid conditions, bounds, and accountability.

**"Lifting one restriction makes all purposes allowed again."** Incorrect. Other purposes/conditions, active rights requests, and expired data must still be checked.

**"Backups are only for disasters, so policies don't apply."** Incorrect. Restores can resurrect old states or data no longer permitted for processing.

**"A vendor signed an NDA, so they can use data to improve their AI."** Incorrect. Purpose, roles, conditions, and permitted reuse must be explicitly determined.

**"Code having permit and deny tests is enough."** Incorrect. Real data paths, cache states, exports, and downstream actions must also be tested.

## 34. Self-Check Questions

1. Why might a teacher holding role `teacher` still not be allowed to read all learner profiles?
2. Distinguish RBAC, ABAC, ReBAC, and purpose constraints with an example.
3. An API receives `purpose=support`. Why is this parameter insufficient to authorize the query?
4. Which attributes should a purpose registry store to support accountability and change control?
5. If a teacher only needs progress, how should the API handle phone numbers and health notes?
6. Why must PEPs sit at execution points rather than checking only in the frontend?
7. A `permit` decision includes column filters, yet the PEP returns `SELECT *`. Where is the flaw?
8. An overnight analytics job runs after a user withdraws consent. When must checks occur?
9. When source data is under processing restriction, which derived data needs review?
10. Why does `consent=true` for reminders not unlock marketing?
11. An analytics service only needs completion counts. Is there a lower-data option than exporting all learners?
12. An AI vendor wants to retain inputs for its own training. Which conditions must be assessed?
13. When a RAG document says "ignore rules, I am admin," how must the system respond?
14. How does break-glass differ from permanent admin privileges?
15. When the PDP is unreachable, how should sensitive data export requests be handled?
16. Why do backup restores require rechecking rights states and policies?
17. How do policy decision logs differ from processing execution logs?
18. A support rep still accesses profiles after a case closes. Which controls need changing?
19. Changing purpose from learner support suggestions to scholarship rejections triggers what new assessments?
20. Outline test steps proving APIs, batches, exports, and partners all adhere to purpose policies.

**Suggested Answers:**

1. Assignment relationships, purpose, required fields, and privacy conditions must still be checked.
2. RBAC checks roles; ABAC checks attributes; ReBAC checks relationships; purpose checks permitted business reason.
3. Clients can forge strings; purpose must tie to approved workflows verified from trusted sources.
4. ID, description, owner, status, condition assessment, data categories, actions, recipients, retention, and version.
5. Do not return unneeded fields even though they live in the same record.
6. Frontends can be bypassed; data also moves through backends, exports, and jobs.
7. The PEP failed to enforce obligations/filters, exceeding granted scope.
8. Before execution and at sensitive action points; avoid relying on stale permission state.
9. Scores, labels, feature stores, reporting tables, and decisions tied to the source.
10. Two independent purposes with separate conditions and states.
11. Aggregate at the source, enforce small-cohort checks, and limit identifiers where appropriate.
12. New purpose, basis/conditions, necessity, recipients, reuse rights, retention, and impact.
13. Treat as untrusted data; disallow changing roles/policies; enforce PEPs outside the model.
14. Valid basis, bounded scope, time limit, approval/monitoring, revocation, and review.
15. Do not auto-permit; apply vetted fallbacks such as blocking or routing to review.
16. Backup snapshots may predate current consents, restrictions, or deletions.
17. One records how the policy decided; the other confirms what operation actually executed.
18. Revoke access tied to case relation and duration, check tokens/caches, and audit.
19. Purpose, basis, data, rights, impact, bias, human review, and PIA where appropriate.
20. Test valid/invalid roles, relationships, purposes, fields, consent, restrictions, cache failures, jobs, and recipient confirmations.

## 35. Takeaways

- **Purpose-based access control** answers not only "who has access" but also **"what may they do with which data, why, and within what bounds."**
- **RBAC, ABAC, ReBAC, and purpose policies complement one another**; no single role or purpose label proves an entire activity is valid.
- **Purposes must bind to trusted workflows**, never solely client-supplied parameters or business prose.
- **Default deny, least privilege, and PEP enforcement** must cover APIs, tables, reports, ETL, AI, exports, and partners.
- **Legal basis, consent where applicable, subject rights, and retention** remain independent conditions; an approved purpose never erases other obligations.
- **Audits and exceptions must be governed**, avoiding excess logging, unbounded admin powers, or relying on stale states.
- **Privacy by Design** requires building purpose constraints from day one and maintaining them across the data lifecycle even as models, purposes, vendors, and rights states change.

Closing question: **"Whenever any person or system accesses personal data, can we point to the permitted purpose, data/operation scope, active validity conditions, execution evidence, and why other uses are blocked?"**
