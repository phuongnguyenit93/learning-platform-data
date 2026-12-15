# Testing systems for out-of-purpose data misuse

A learning platform collects emails to create accounts and send course notifications. Later, the marketing team reuses this email list to run a campaign for another product. The system still runs smoothly: APIs return HTTP 200, the sender account holds access rights, and emails deliver successfully. Yet **passing functional tests does not prove data was used for the right purpose**.

This lesson belongs to the **Purpose Limitation** chapter of module **SECURITY_DATA_PROTECTION_PRIVACY**. The focus is designing and executing tests that detect systems **collecting, accessing, combining, inferring, sharing, retaining, or reusing personal data beyond purposes specified and appropriately evaluated**. The lesson connects testing to *Privacy by Design*, data minimization, transparent notices, data subject rights, sharing, deletion, and privacy impact assessments.

> **Main point:** "Who has access permission?" and "What is the data used for?" are two distinct questions. A person or service may be allowed to read data for **purpose A** yet forbidden from taking that same data to serve **purpose B**. Testing properly requires verifying **purpose, action, data, context, recipient, timing, and evidence**.

## 1. Learning objectives

After studying this lesson, you can:

1. Explain **purpose limitation** and spot processing showing signs of out-of-purpose misuse.
2. Distinguish standard access control from **purpose-based** data control.
3. Build test matrices linking processing activities, purposes, data fields, roles, recipients, legal basis, and retention limits.
4. Design *positive* and *negative* tests for APIs, UIs, background jobs, events, analytics warehouses, and data exports.
5. Test purpose changes, subject choice changes, derived data, and third-party sharing.
6. Apply automated testing across unit, integration, contract, end-to-end layers, and operational monitoring.
7. Analyze failures, determine evidence to preserve, and propose measures preventing recurrence.

## 2. What is purpose limitation?

**Purpose limitation** requires personal data processing activities to tie to **specific, explicit, legitimate purposes** with mechanisms governing further processing. Data should not be collected "to use for anything possibly needed in the future," letting any department freely reuse it.

Examples:

| Data | Original purpose | Further use needing separate evaluation |
| --- | --- | --- |
| Registration email | Create accounts and send course notices | Send ads for an unrelated product |
| Exam scores | Grade assignments, issue certificates | Rank job candidates for recruiting |
| Login logs | Protect accounts, analyze incidents | Profile working hours or lifestyle behavior |
| Support ticket content | Resolve learner requests | Feed verbatim into training data for another purpose |
| Location data | Support explained location feature | Track user itineraries outside that feature |
| Learning progress | Support learning and course administration | Share individual profiles with marketing partners |

**Not all further uses are automatically prohibited.** Processing for a new purpose must be assessed against legal basis, purpose compatibility, notices, obligations, and applicable regulations. Some legal systems provide *compatible further processing* assessments, exceptions, or specific conditions for research/statistics. Never assume every new purpose needs the same consent type, nor automatically conclude a new purpose is "naturally compatible" because it benefits the business.

### 2.1. Four questions to keep separate

1. **Is there a specified purpose?** For instance `course_delivery`, `customer_support`, `security_monitoring`, or `marketing`.
2. **Are there appropriate basis and conditions for that purpose?** Depends on law, context, and relationship with subjects.
3. **Is this exact data needed?** A purpose may be valid while requesting too many fields.
4. **Does the system enforce the approved scope?** Check APIs, background jobs, exports, recipients, and lifecycle.

A technical policy permitting `marketing` does not automatically establish a legal basis for marketing. Conversely, having a purpose-approval document does not mean APIs, queues, and analytics warehouses already enforce proper boundaries.

## 3. Why functional testing and standard permission testing are not enough

Consider three cases:

- **Functional test:** Calling `GET /students/123` returns the right learner profile.
- **Access test:** Caller holds role `analyst` and valid token, so the query succeeds.
- **Purpose limitation test:** For the task "view completion rates by course," the caller **must not receive emails, phone numbers, or individual records** merely because they hold an analyst role.

You must test **which fields** the system returns, **at what granularity** queries are allowed, **what outputs** it creates, **whom it transfers to**, and **whether it halts when purposes expire**.

A flaw can exist even without unauthorized external intrusion: insiders can still exploit data with valid technical rights yet **for the wrong purpose**.

### 3.1. Technical testing does not self-prove legal compliance

The tests below can confirm that a system enforces **a designed purpose policy**. They do not by themselves fully evaluate the lawfulness or compatibility of a purpose. Approved inputs from business, privacy, and legal owners are needed where appropriate.

In practice, combine:

- Decisions on purpose and necessity.
- Legal basis and transparency/choice duties per applicable jurisdiction.
- Data flow diagrams along with relationships between parties.
- Technical enforcement mechanisms and test evidence.
- Change tracking and monitoring actual post-release usage.

## 4. Defining the unit of testing: one concrete processing activity

Do not test an overly broad label like "protect student information." Pick one specific activity, such as:

- `ENROLL-01`: course enrollment;
- `LEARN-02`: progress calculation and certificate issuance;
- `SUPPORT-03`: support request handling;
- `ANALYTICS-04`: monthly completion count reporting;
- `MARKETING-05`: marketing message delivery;
- `SECURITY-06`: anomalous login detection.

Each activity needs describing:

| Field | Example for course completion reporting |
| --- | --- |
| Purpose | Aggregate completion rates by course/month |
| Subject group | Enrolled learners |
| Needed data | Course ID, month, completion state; process IDs internally only if truly needed for accurate counting |
| Consuming roles | Approved analytics/training team |
| Output | Group-level aggregate metrics |
| Recipients | Identified internal dashboard |
| Data unneeded for output | Email, phone, submission contents, location |
| Retention | Per approved retention rule, never indefinite by default |
| Stop/deletion mechanism | Restrict event ingestion, update derived results, delete/anonymize when eligible |
| Evidence | Schemas, policies, queries, tests, export configs, and reconciliation |

When multiple purposes share the same store, never use **full-table view permission** as evidence that every purpose was approved. Purposes must tie to real operations or workflows.

## 5. Building an "approved purposes" reference

Before writing tests, establish a **purpose registry** or policy list with clear owners.

```yaml
activityId: ANALYTICS-04
purposeId: course_completion_reporting
status: approved
subjectGroups:
  - enrolled_learners
inputData:
  - courseId
  - completionStatus
  - reportMonth
output: aggregated_completion_by_course_month
allowedRoles:
  - analytics_reporter
allowedRecipients:
  - internal_training_dashboard
prohibitedOutputs:
  - direct_contact_details
  - individual_test_answers
policyOwner: learning_data_owner
retentionRuleId: RET-ANALYTICS-04
lastApprovedVersion: approved-policy-version
```

This is a **conceptual template**, not a legal decision or complete production config. Fields `status: approved` and `purposeId` hold meaning only with a real approval workflow; never allow a service to add a purpose itself and immediately access all data.

Catalogs need versioning, owners, environment/tenant scope, and links to processing points. Unknown or unassessed flows should be **blocked or routed into verification**, rather than defaulting to "allow."

### 5.1. Purpose → data → action → recipient matrix

| Purpose | Data fields likely needed | Action | Recipient/output | Typical negative test |
| --- | --- | --- | --- | --- |
| Send registration confirmation | Email, course ID, needed timestamp | Read and send notice | Approved email service | Sending scores or behavioral history to email provider |
| Grade assignments | Course learner ID, submission, answer key | Read, record score | Assigned instructor | Sharing submissions with recruiting department |
| Completion report | Course ID, state/month | Aggregate and display | Aggregate dashboard | Returning per-learner CSV with emails |
| Handle support | Contact and ticket-related data | Look up, update ticket | Assigned agent | Putting ticket contents into marketing file |
| Account fraud detection | Needed authentication events | Analyze alerts | Security system | Pulling security logs to track individual productivity out of scope |
| Eligible marketing | Address/channel and suitable choice | Send campaign | Approved marketing tool | Sending to users with active opt-out choice |

**Note:** This table is a purpose-splitting suggestion for learning testing. Never treat any row as a universal basis for collecting or using data at every organization.

## 6. Drawing data flows and marking purpose boundaries

A system can enforce strong controls at the API yet fail at ETL or BI tools.

```mermaid
flowchart LR
    U["Learner"] --> APP["Learning app"]
    APP --> API["Registration/learning API"]
    API --> DB[("Profiles and progress")]
    API --> NOTIFY["Operational notices"]
    DB --> ETL["ETL with allowed field list"]
    ETL --> WH[("Analytics warehouse")]
    WH --> AGG["Aggregate by course"]
    AGG --> DASH["Training dashboard"]
    DB -. "Only with separate purpose, basis, and controls" .-> MKT["Marketing tool"]
    API --> LOG["Minimized logs"]
    DB --> RIGHTS["Retention, subject rights, deletion"]
    WH --> RIGHTS
    NOTIFY --> RIGHTS
```

Each **edge** on the diagram needs verifiable attributes:

- Source/destination, tenant, and environment;
- Processing purpose or activity;
- Data fields, data types, and transformation methods;
- Roles of people/services permitted to use;
- Recipients, processing locations, controller/processor relationship when relevant;
- Legal basis/usage conditions assessed under applicable rules;
- Retention period and places requiring handling once purpose ends;
- Approver, policy version, and inspection evidence.

A new edge from `student_db` to `marketing_crm` does not become valid merely because connection code runs or the destination uses TLS.

## 7. Threat model: how do systems misuse purposes?

Scenarios can be grouped so tests do not miss blind spots.

| Category | Example | Testing direction |
| --- | --- | --- |
| **Over-purpose collection** | SDK grabs exact location for progress reporting | Inspect payloads, forms, SDK configs, outputs |
| **Over-purpose access** | Analyst views personal emails for aggregate reports | Test role + purpose + data fields |
| **Internal reuse** | Support tickets used for advertising | Inspect export flows, CRM links, data pipelines |
| **Inappropriate source joining** | Joining scores and login schedules for HR evaluation | Check JOINs, lineage, and consuming apps |
| **Over-purpose sharing** | Transferring learner lists to unapproved partner | Check recipient allowlists, data contracts, actual transmitted data |
| **Expansion via product changes** | New release adds `phoneNumber` to global event | Contract tests and purpose-change checks |
| **Jobs running after conditions change** | Marketing email sent after user choice updated | Test queues, delayed jobs, choice synchronization |
| **Historical data outliving purpose** | Analytics keeps IDs and histories no longer needed | Test retention, deletion, processing restriction |
| **Using real data in tests** | Copying learner profiles to staging to run tests | Check environment policies and de-identification |
| **Indirect leaks via logs/reports** | Logs contain full requests or CSVs hold hidden columns | Inspect loggers, serializers, export payloads |
| **Transformed yet still linkable** | Email hash used as shared ID across multiple purposes | Check join keys, auxiliary sources, identifiability |

Many cases cannot be caught by unit tests alone. Test from business purpose down to actual data flows, including manual employee operations.

## 8. Test design: preconditions, actions, outcomes, and evidence

Each test case should answer:

1. **Context:** which user/app, which tenant, which record, which purpose is currently permitted?
2. **Processing conditions:** how are legal basis/choices/account status, retention limits, and agreement scope active?
3. **Action:** read, send, infer, aggregate, export, store, share, or feed into which pipeline?
4. **Data and destination:** which fields are used or disclosed to whom?
5. **Expectation:** allow with minimal scope, deny, redact fields, return aggregates, or route to review?
6. **Evidence:** response, minimized audit record, job state, data received at test destination, and reconciliation result.

**Positive tests** confirm the system still supports valid work. **Negative tests** try getting data used outside its purpose. Both are necessary: a design that rejects every query is safe in a narrow sense yet fails business operations.

### 8.1. Using suitable synthetic datasets

For example, set up two tenants, three synthetic learners, two purposes, and one learner who altered a relevant preference. Keep data distinct enough to test:

- Querying the right learner in the wrong tenant;
- Valid role using the wrong purpose;
- Data needed for the feature yet returned fields are excessive;
- Choice state changing after a job is queued;
- Pseudonymous IDs staying constant across flows that need no linkage;
- Unupdated copies at warehouses or recipients.

Do not use real personal profiles when synthetic/mock data suffices for testing. If real data is strictly required in a permitted workflow, apply separate access controls, purpose, scope, and retention.

## 9. Test matrix across system layers

| ID | Scenario | Expected result |
| --- | --- | --- |
| PL-01 | Send registration confirmation to enrolled learner | Only fields needed for notification go to approved service |
| PL-02 | Call profile API with role `analyst` declaring unapproved purpose `marketing` | Backend denies or provides no data per policy |
| PL-03 | Analyst requests exporting emails in aggregate completion report | Export blocked or excludes email/personal identifiers |
| PL-04 | Valid instructor views submissions in their assigned class | Only data for that class and grading purpose is returned |
| PL-05 | Instructor uses valid-role token to download profiles from another class | Denied; not leaked via metadata or filters |
| PL-06 | Analytics event API adds `phoneNumber` outside contract | Contract test fails; extra field is not transmitted |
| PL-07 | New consumer subscribes to learner topic outside approved flow | Permission/subscription denied or routed to review |
| PL-08 | ETL uses `SELECT *` from learner table for aggregate report | Schema/SQL check fails; flow trimmed to needed fields |
| PL-09 | Dashboard filtered down to a one-person group and exported | Measures preventing small-group inference/out-of-scope mining enforced |
| PL-10 | Webhook sends data to unregistered CRM | Transmission blocked; alert or approval required |
| PL-11 | Approved partner requests extra out-of-scope fields | Excess fields denied or request rejected per data contract |
| PL-12 | Learner withdraws marketing choice before email sends | Job checks active status; halts sending within stopped scope |
| PL-13 | Choice has not yet propagated to a replica/cache | System does not rely on stale state to continue unauthorized processing |
| PL-14 | Account closed; old event replayed into marketing pipeline | Consumer does not recreate marketing profiles beyond ended scope |
| PL-15 | Security event containing email pushed to product analytics | Blocked/minimized data and re-checked purpose |
| PL-16 | System logs payloads with unneeded tokens, emails, ticket text | Excess payloads unlogged; logging tested and configured properly |
| PL-17 | Support agent exports all tickets to external AI tool | Blocked or requires separate basis/scope and approval before transfer |
| PL-18 | Sharing pseudonymized data while recipient holds mapping table | Assess roles, auxiliary sources, purpose; do not assume anonymous |
| PL-19 | Retention rule expires for data serving an ended purpose | Deletion/restriction jobs follow policy, reconcile copies |
| PL-20 | New rule permits purpose yet lacks approval | Release pipeline/policy refuses to auto-activate flow |
| PL-21 | Processor uses entrusted data to train models for its own purpose | Detected/disallowed if outside instructions or lacking separate basis |
| PL-22 | Subject rights workflow updates state while marketing store uses stale data | Reconciliation catches mismatch; work not marked complete |

Concrete outcomes must rely on purpose decisions and applicable rules. For instance, a field may be needed for individual support yet unneeded for aggregate reports; tests should not blindly ban a data type across every purpose.

## 10. UI and API testing: do not trust hidden buttons

An app may hide the `Export emails` button in the UI while the endpoint still works with an analyst token. Tests must call APIs directly rather than just clicking through UIs.

### 10.1. Cases to try

- Swap `purposeId` in request from `course_delivery` to `marketing`.
- Swap `tenantId`, `studentId`, `courseId`, or `recipientId` to out-of-scope objects.
- Query extra fields via `fields`, GraphQL selections, or `include`.
- Pass `export=true` or switch endpoint from `summary` to `raw`.
- Call scheduled endpoints with old tokens after permissions/purposes changed.
- Use a role permitted to view Class A learners to view/merge Class B.
- Verify UI notices accurately reflect actual purposes, data categories, and recipients.

**Warning:** `purposeId` in client requests is merely a **caller claim**. Backends must rely on trusted policies and authorization to determine which purposes the caller may execute, never blindly accepting any purpose string the client types.

### 10.2. Testing when processing methods change

If an API previously showed only aggregates yet now allows downloading individual records, run a privacy review even if the endpoint name and named purpose stayed the same. Tests must observe **outputs and inference potential**, not just route names.

Example: a dashboard has branch, month, and course filters; a combination might isolate a single learner. Even without displaying email, a manager knowing the class roster can deduce individual outcomes from small-group numbers. Test uniqueness and differencing-query risks when appropriate.

## 11. Designing purpose-based authorization policies in the backend

One approach extends access control with processing activity attributes (*attribute-based access control*, ABAC), combining role, action, resource, purpose, tenant, recipient, choice conditions, and timing.

### 11.1. TypeScript example: default deny and allow by purpose

```ts
type Purpose = "course_delivery" | "analytics" | "marketing";
type Action = "read" | "export" | "share";
type DataField = "studentId" | "courseId" | "email" | "completion";

type Actor = {
  id: string;
  tenantId: string;
  role: "instructor" | "analyst" | "marketer";
  assignedPurposes: readonly Purpose[];
};

type Rule = {
  purpose: Purpose;
  action: Action;
  allowedRoles: readonly Actor["role"][];
  allowedFields: readonly DataField[];
  allowedRecipients: readonly string[];
};

type AccessRequest = {
  actor: Actor;
  tenantId: string;
  purpose: Purpose;
  action: Action;
  fields: readonly DataField[];
  recipientId?: string;
};

function assertPurposeAllowed(
  request: AccessRequest,
  rules: readonly Rule[],
): void {
  const { actor, purpose, action, fields, recipientId } = request;

  // Tenant and purpose must be verified server-side.
  if (
    actor.tenantId !== request.tenantId ||
    !actor.assignedPurposes.includes(purpose)
  ) {
    throw new Error("Forbidden");
  }

  const rule = rules.find(
    (item) =>
      item.purpose === purpose &&
      item.action === action &&
      item.allowedRoles.includes(actor.role),
  );
  if (!rule) {
    throw new Error("No approved policy");
  }

  const fieldSet = new Set(rule.allowedFields);
  if (!fields.every((field) => fieldSet.has(field))) {
    throw new Error("Field not allowed for purpose");
  }

  if (
    action === "share" &&
    (!recipientId || !rule.allowedRecipients.includes(recipientId))
  ) {
    throw new Error("Recipient not allowed");
  }
}

const analyst: Actor = {
  id: "actor-1",
  tenantId: "tenant-A",
  role: "analyst",
  assignedPurposes: ["analytics"],
};

const rules: Rule[] = [{
  purpose: "analytics",
  action: "read",
  allowedRoles: ["analyst"],
  allowedFields: ["courseId", "completion"],
  allowedRecipients: [],
}];

assertPurposeAllowed({
  actor: analyst,
  tenantId: "tenant-A",
  purpose: "analytics",
  action: "read",
  fields: ["courseId", "completion"],
}, rules); // Allowed by illustrative policy

assertPurposeAllowed({
  actor: analyst,
  tenantId: "tenant-A",
  purpose: "analytics",
  action: "read",
  fields: ["courseId", "email"],
}, rules); // Denied because email is outside this read rule
```

**Limitations:** This code is an educational example of one technical control, not a complete authorization system. In real deployments:

- Authenticate callers and verify purpose context from trusted sources, not merely self-declared claims.
- Check permissions **per record, learner, class, tenant**; the snippet only checks request tenant.
- Check legal basis, choice status, or relevant conditions at the **live policy/flow layer**, not inferred from rule existence.
- Protect policy config sources, versioning, approval workflows, and consistency on change.
- Enforce controls across data queries, serializers, and outbound senders; do not call a helper in one place and skip another endpoint.
- Separate permission to view aggregate reports from permission to read raw records.
- Restrict exports, background jobs, service accounts, and direct database connections.
- Keep minimal audit logs, abuse detection, and error/identifier controls outside scope.

All operations lacking valid rules or unproven context must be **denied by policy** or routed to approval workflows, rather than falling back to a broad purpose like `general_use`.

## 12. Writing unit tests and contract tests

### 12.1. Unit tests for purpose boundaries

Using the same types above with a TypeScript test runner:

```ts
import { describe, expect, it } from "vitest";

describe("purpose guard", () => {
  it("allows an approved analytics projection", () => {
    expect(() => assertPurposeAllowed({
      actor: analyst,
      tenantId: "tenant-A",
      purpose: "analytics",
      action: "read",
      fields: ["courseId", "completion"],
    }, rules)).not.toThrow();
  });

  it("rejects contact details in analytics", () => {
    expect(() => assertPurposeAllowed({
      actor: analyst,
      tenantId: "tenant-A",
      purpose: "analytics",
      action: "read",
      fields: ["email"],
    }, rules)).toThrow();
  });

  it("rejects a purpose not assigned to the actor", () => {
    expect(() => assertPurposeAllowed({
      actor: analyst,
      tenantId: "tenant-A",
      purpose: "marketing",
      action: "read",
      fields: ["email"],
    }, rules)).toThrow();
  });

  it("rejects cross-tenant requests", () => {
    expect(() => assertPurposeAllowed({
      actor: analyst,
      tenantId: "tenant-B",
      purpose: "analytics",
      action: "read",
      fields: ["courseId"],
    }, rules)).toThrow();
  });
});
```

These cases **illustrate structure**, without testing legal basis, record-level permissions, background events, or actual data returned at DB/API layers. The takeaway is building negative assertions early and ensuring policy changes impact tests accordingly.

### 12.2. Contract tests for events and recipients

Suppose a reminder email service only needs:

```json
{
  "recipientEmail": "learner@example.test",
  "courseId": "course-demo",
  "templateId": "course_reminder"
}
```

A record carrying `testScore`, `healthNote`, or the entire `studentProfile` must be caught, even if the recipient ignores those fields.

Data contracts should include:

- Allowed field list (allowlist), data types, and length limits.
- Specific purpose and recipient, approved version.
- Tests sending mock data and inspecting **received payloads**, not just bodies constructed by the sending service.
- Error policies for unknown fields: reject or strip per safe design decisions.
- Compatibility checks when producers/consumers upgrade versions.
- Checks for sensitive data in logs, dead-letter queues, and support tools upon send failures.

Never use `SELECT *` or spread entire profile objects into events hoping consumers will ignore extra fields.

## 13. Testing SQL, ETL, BI, and derived data

Analytics warehouses often hold broader permissions than business APIs. This is where data easily gets reused out of purpose due to many tables and JOIN capabilities.

### 13.1. Querying only needed columns

Example aggregate reporting query:

```sql
SELECT
    course_id,
    report_month,
    COUNT(DISTINCT student_id) AS learner_count,
    AVG(completion_percent) AS mean_completion
FROM course_progress
WHERE report_month = :report_month
GROUP BY course_id, report_month;
```

This query still uses `student_id` while counting, so access controls and purpose limits must apply to **input data**, not only final output. Depending on context, small groups or differencing queries can allow inferences about individuals. Apply measures preventing small-group and repeated-query disclosure where risk warrants.

Testing should check:

- Do queries pull unneeded columns like email/address/device?
- Does the query engine scope datasets by tenant, class, and purpose?
- Can dashboard viewers access raw data or apply filters exposing individuals?
- Do downloaded CSVs carry hidden columns or data on secondary tabs?
- Are derived tables, feature stores, or models trained from data for inappropriate purposes?
- Do jobs reverse-ETL analytics data back to CRM/marketing or external AI tools?
- Can anomalous queries be audited without keeping full personal data in logs?

### 13.2. Lineage testing

Data paths must allow tracing from **source → transformations → derived tables → dashboards/recipients**. If a feature `engagement_score` is built from access timestamps and submissions and then used for recruiting, assess the recruiting purpose and inference risk rather than just checking the feature lacks email.

Renaming fields, hashing emails, or using pseudonymous IDs does not prevent out-of-purpose reuse. A persistent ID can still join streams into a personal profile.

## 14. Testing events, queues, and asynchronous jobs

Some purpose misuse surfaces hours or days later when background jobs reuse older data.

### 14.1. User changes preference while event is queued

Scenario:

1. At 09:00, the system builds a newsletter recipient list for mock learners.
2. At 09:05, a learner changes a relevant preference taking effect under applicable mechanisms.
3. At 09:20, a worker pops the message and prepares to send.
4. If the worker trusts only the list finalized at 09:00, it may perform processing no longer permitted.

Tests should verify policies active at **execution time**, stale message handling, and updates propagating across caches/replicas. Inspect retry queues and dead-letter queues too, not just happy paths.

Not every choice change applies retroactively to every purpose; systems must determine scope, timing, and legal basis under applicable rules, then enforce corresponding outcomes.

### 14.2. Key test cases

- Job receives old `purposeId` after purpose revocation/approval change.
- New consumer subscribes to shared topic outside approved scope.
- Handling replays/backfills from snapshots predating account closure.
- Event contains new field while consumer still exports to recipient under old contract.
- Repeated job runs causing duplicate newsletters or recreating deleted profiles.
- Service lacks permission for new purpose yet uses a service account with broad database rights.

**Separating service account permissions by purpose** helps yet is insufficient if jobs can invoke each other or share uncontrolled export stores.

## 15. Testing sharing with partners, processors, and external systems

A partner may receive data under instructions or independently decide other processing activities. The recipient's real role affects purpose assessment, contracts, and related duties.

Checklist:

| Question | Test/verification |
| --- | --- |
| Is recipient within approved scope? | Send to unregistered recipient → deny |
| Is recipient's purpose clear? | Transfer request lacking purpose/contract version → deny or review |
| Is payload minimal? | Inspect at recipient's mock endpoint |
| Does processor use data for its own purposes? | Review contracts and vendor behavior/configs |
| Are there new subprocessors/destinations? | Compare vendor catalog against current integration config |
| Is data used after contract termination? | Revoke tokens, inspect jobs and outbound flows post-termination |
| Are deletion/restriction requests executable in scope? | Drill with mock data, reconcile recipient confirmations |

**Do not treat transferring data over TLS, encryption, or hashed identifiers as proof of purpose limitation.** Those are vital security controls yet fail to answer "why is data sent and what is it used for?".

### 15.1. Data shared for analytics and later used for marketing

Analytics provider P is permitted to process data to generate aggregate metrics requested by the platform. If P independently uses device IDs and events to build ad segments for other customers, **its own purpose** may have emerged, diverging from processing solely under initial instructions.

Look beyond whether P sells data to third parties. Inspect purpose clauses, default analytics modes, model training data, derived data sharing, and termination deletion policies. Points lacking direct observability must be recorded as **evidence limitations**, never marked "verified pass" merely because the vendor says "we secure data."

## 16. Testing subject rights, notices, and purpose termination

A privacy notice may state accurate purposes initially yet become false as the product evolves. Testing must connect **truth about data flows** to user-facing copy and rights execution mechanisms.

### 16.1. Transparency testing

- Do forms and notices accurately describe current data categories, purposes, and recipient groups?
- Are new SDKs/events evaluated before enabling for users?
- Are fields collected "silently" in request metadata, logs, or SDKs unseen by users?
- Is a new purpose deployed before finishing needed assessments of legal basis, notices, and choices?

### 16.2. Testing requests and state changes

When subjects exercise a valid right or alter a preference, check affected systems:

| Change | Expected test |
| --- | --- |
| Stop receiving marketing | No outbound flows within stopped scope; queues and caches do not use stale state |
| Request restricting an activity | APIs/jobs in restricted scope stop processing against rules |
| Accepted deletion request | Eligible copies and relevant recipients are coordinated and reconciled |
| Withdraw from a program | Stop collecting program events; evaluate remaining data under valid purposes |
| Terminate org contract | Revoke sharing tokens, separate retention/deletion duties, halt flows to ex-partner |
| Valid retention exception exists | Data retained only within needed scope and duration, not reused for old purposes |

Do not assume a deletion request forces destroying records under active retention obligations. Yet retained portions must be restricted to remaining valid purposes, with matching access controls and review schedules/conditions.

## 17. Integrating purpose testing into the development lifecycle

```mermaid
flowchart TD
    A["New business requirement"] --> B["Specify purpose, data, recipients, basis/conditions"]
    B --> C["Review Privacy by Design and data map"]
    C --> D["Write positive + negative test cases"]
    D --> E["Configure permissions, schemas, APIs, events, retention"]
    E --> F["Unit + integration + contract tests"]
    F --> G{"Passed within scope?"}
    G -->|"No"| H["Fix design or narrow purpose/flow"]
    H --> C
    G -->|"Yes"| I["Appropriate approval and deploy"]
    I --> J["Runtime reconciliation, monitor, and detect changes"]
    J --> K["Update map, tests, re-assess when purpose changes"]
```

### 17.1. Distributing tests across layers

| Layer | What it can verify | Do not conclude solely from this layer |
| --- | --- | --- |
| Unit | Policy functions, field sets, deny logic, choice conditions | Real data in APIs or legal basis |
| Integration | API → DB, role/tenant/purpose, queries, queues, and caches | All processors and actual purposes |
| Contract | Event schemas, outbound payloads, field changes | What real purposes vendors use data for |
| End-to-end | Flows spanning multiple systems and user states | All rare edge cases or long-term copies |
| Security/privacy review | Purpose, necessary data, inference risks, roles, transfers | Proving runtime stays right without technical tests |
| Runtime monitoring | Telemetry on exports/shares/queries and integration changes | Every out-of-purpose use invisible to telemetry |

### 17.2. Release-blocking rules

Predefine cases requiring review or release blocking:

- New event/API sending personal data to an unapproved recipient.
- Adding sensitive or identifying fields to reporting/analytics flows without assessment.
- New role or service account exporting raw data out of scope.
- Using a data source for a purpose lacking a clear decision.
- Missing retention/deletion jobs when putting data into a new store.
- Failing tests on subject rights or halting processing after state changes.

Blocking thresholds and approval workflows must follow policy and risk levels, avoiding rubber-stamp gates where people just tick "reviewed" without examining substance.

## 18. Monitoring out-of-purpose misuse post-deployment

Pre-release tests cannot catch every employee misusing reports outside workflow or partners changing processing practices. Combine monitoring and periodic reviews with **privacy-preserving telemetry**.

Signals to watch:

- Export endpoints called unusually often or outside work contexts.
- Marketing services reading support tables or submission data.
- Analytics queries starting to pull unneeded emails, phones, addresses, locations, or free text.
- Jobs running with purposes outside approved policy versions.
- New endpoints, webhooks, topics, consumers, or recipients appearing.
- Data still entering pipelines after active choices changed.
- New tables lacking retention or matching deletion/restriction operations.
- Clusters of `purpose_denied` or `field_denied` errors during purpose checks.

### 18.1. Recording minimal evidence

Audit logs can record:

```json
{
  "eventType": "purpose_access_denied",
  "timestamp": "2026-01-01T00:00:00Z",
  "actorReference": "scoped-service-id",
  "activityId": "ANALYTICS-04",
  "purposeId": "course_completion_reporting",
  "action": "export",
  "resourceClass": "student_contact_details",
  "policyVersion": "approved-policy-version",
  "decision": "deny"
}
```

This is mock data. Limit logging emails, auth tokens, submission contents, or full payloads. Audits themselves can become personal data if IDs/event chains link to users; separate purpose, retention limits, access protection, and export controls are needed.

**Never treat an `allow` audit line as final proof** that data was used legitimately: inspect actual flows, field scopes, and context, while checking for policy-layer bypasses.

## 19. Workflow when a test case fails

When tests prove data is used outside approved purposes, do not merely alter test assertions to turn the pipeline green.

1. **Record scope:** activity, data, people/recipients, timeframe, environment, and involved systems.
2. **Verify finding:** safely reproduce with mock data; distinguish test bugs from real behavior.
3. **Contain risk:** block or throttle flows, revoke keys/tokens, disable integrations, or pause jobs if needed.
4. **Assess impact:** where did data propagate, how many subjects, was it shared or used for inference?
5. **Identify duties:** coordinate privacy, security, legal, and partner owners in context; consider incident response workflows if needed.
6. **Root remediation:** fix policies, APIs, payloads, authorization, ETL, UI, jobs, and deletion rules; add regression tests.
7. **Handle generated data:** decide whether to stop using, recall, delete, restrict, or validly retain per rules and actual status.
8. **Re-reconcile:** verify endpoints, destinations, copies, jobs, and notification outcomes.
9. **Update docs:** purpose registry, data map, DPIA/PIA where appropriate, notices, agreements, and owners.
10. **Monitor recurrence:** change alerts and post-deployment policy checks.

Severity and notification duties must be evaluated under applicable law and facts—neither treating every test failure as a mandatory breach notification nor dismissing out-of-scope processing as a mere UX bug.

## 20. End-to-end scenario: from learner support to marketing

**Context:** A learning platform has a support service logging tickets with email, request content, and progress. Marketing wants a "churn-risk learners" campaign combining support tickets with grades and login schedules.

### 20.1. Describing the initial request

| Proposed input | Original purpose | Proposed purpose |
| --- | --- | --- |
| Email in ticket | Contact to resolve support | Send marketing campaigns |
| Ticket content | Understand issue and handle request | Classify sentiment or buying readiness |
| Grades and progress | Support learning process | Predict likelihood of buying new courses |
| Login schedule | System operation and security | Pick optimal ad-send times |

Do not assume this combination is valid simply for "improving experience." Determine the new purpose, truly needed data, legal basis/conditions, transparency, partners, inference risks, and subject choices under applicable rules.

### 20.2. Proposed test suite

| Test | Verification step | Expected result lacking proper approval decision |
| --- | --- | --- |
| CS-01 | Marketer calls API reading `support_ticket.text` | Denied |
| CS-02 | Marketer runs export `ticket + email + progress` | Cannot export out-of-scope data combination |
| CS-03 | New ETL creates `marketing_segment` from tickets/grades | Blocked from release or requires review and matching policy |
| CS-04 | Ticket data pushed to ad CRM | Blocked at contract/recipient policy |
| CS-05 | Learner changed active preference | Excluded from campaigns within stopped scope |
| CS-06 | Dashboard shows purpose-matched aggregate support metrics | Still operates within permitted rights and needed data |
| CS-07 | Stale derived table `marketing_segment` found from old job | Investigated, blocked from out-of-scope use, generated data handled |
| CS-08 | Old endpoint disabled while retry job still uses same data | Job blocked; queues and consumers reconciled |

**Note:** If the organization demonstrates another valid purpose under applicable conditions, update the map and concrete controls, then retest. Never simply swap `purposeId` labels to legitimize behavior.

### 20.3. Acceptance criteria before expanding processing

- Description exists for new purpose, processing activity, subject groups, and requested data.
- New purpose/compatibility, legal basis, and applicable conditions are evaluated.
- Necessity, inference impact, and lower-data options are verified.
- Notices/choices or other mechanisms are handled per real requirements.
- Owner, recipients, authorization rules, retention, and termination/deletion workflows exist.
- Positive tests exist for permitted activities and negative tests for out-of-scope behavior.
- APIs, ETL, events, BI, exports, and background jobs all have verification outcomes.
- No historical data is used outside approved decisions.

## 21. Traceability table: policy → control → test

| Code | Requirement | Enforcement point | Test evidence |
| --- | --- | --- | --- |
| PUR-01 | Data accessed only under approved purpose | Backend authZ and policy version | Test invalid `purposeId`, valid role with wrong purpose |
| PUR-02 | Flows use only needed fields | Schema allowlist, serializer, query projection | Contract test catching extra fields |
| PUR-03 | No sharing with out-of-scope recipients | Recipient/connector policy | Test swapping `recipientId`, block new webhook |
| PUR-04 | Only matching tenant/class users retrieve | Row-level authorization | Test IDOR/cross-tenant and off-class data |
| PUR-05 | Active choices enforced in async jobs | Centralized state, check at point of use | Test delayed queue, stale cache, replay |
| PUR-06 | Analytics data does not auto-shift to marketing | Dataset/view isolation and pipeline review | Test ETL, BI export, data lineage |
| PUR-07 | Ended purposes retain no flows lacking other basis | Retention, deletion/restriction workflow | Test ended activity and reconcile destinations |
| PUR-08 | Processors do not self-use data for own purposes | Contracts, integration configs, export controls | Contract/vendor review, inspect destinations |
| PUR-09 | Notices reflect actual processing flows | Privacy review tied to product changes | Pre-release review, compare data map/schema |
| PUR-10 | Rule changes require clear approval | Versioned registry, CI, policy-edit rights | Test unapproved policy stays inactive |

Traceability tables deliver maximum value when each row holds an **accountable owner, version, verification timestamp, and result**, not merely a "test written" cell.

## 22. Pre-release checklist

- [ ] Every processing activity has an ID, purpose, subjects, needed data, owner, and evaluated conditions.
- [ ] Primary purposes, secondary purposes, and further uses needing evaluation are distinguished.
- [ ] Data flow map records all sources, destinations, fields, recipients, jobs, logs, derived stores, and storage locations.
- [ ] Authorization tests by user, tenant, record, action, and purpose cannot be bypassed.
- [ ] Clients cannot self-pick an unauthorized purpose to access data.
- [ ] APIs/serializers return exact fields and granularity; no out-of-purpose leaks via exports.
- [ ] Event/ETL/BI/AI integrations do not receive full payloads when subsets suffice.
- [ ] Recipients and processors/subprocessors are controlled within concrete scope.
- [ ] Tests cover delayed jobs, choice changes, cache sync, replays, and ended-purpose states.
- [ ] Retention and deletion or restriction rules match the activity scope.
- [ ] Notices, choices, and subject rights match what is actually deployed.
- [ ] Positive, negative, contract, integration, and end-to-end tests cover key risk flows.
- [ ] Tests run on mock or properly governed data without abusing real data.
- [ ] Mechanisms exist to detect and fix out-of-purpose misuse post-release.
- [ ] Unresolved exceptions/discrepancies have accountable owners and recorded decisions.

## 23. Self-test questions and practice exercise

### Questions

1. Why can a valid API call and an authorized token still produce out-of-purpose data misuse?
2. Does the purpose "course progress reporting" strictly require learners' emails and phone numbers? How would you test it?
3. If a client sends `purposeId = "support"`, should the backend trust it completely? Why?
4. Why must tests on data fields and recipients apply to events, queues, and ETL—not just REST APIs?
5. When a subject changes an active preference after a job is queued, which moment must tests check?
6. Does replacing emails with hashes prevent out-of-purpose reuse?
7. When a new purpose arises, what must be assessed before merely adding a policy rule?
8. How do you distinguish "wrong purpose" from "ordinary unauthorized access" in a real scenario?
9. Can technical testing alone prove a purpose is completely lawful? Why is evidence outside code needed?
10. If a vendor has a data-processing contract yet independently uses data for its own model training, how must you verify and respond?

### Practice exercise

Given a learning platform comprising:

- `student_db`: email, account, and courses.
- `learning_db`: grades, progress, activity schedule.
- `support_db`: ticket content and contact details.
- `analytics_warehouse`: reporting tables and access events.
- `email_provider`: notification delivery service.
- `marketing_crm`: marketing partner.
- `event_bus`: events and processing jobs.

The product team proposes using grades and support tickets to find learners "likely to buy new courses," then pushing emails and segments to the CRM.

Complete the following:

1. Build a **purpose matrix** for enrollment, teaching, support, learning analytics, and marketing; record fields, roles, recipients, and conditions needing evaluation.
2. Draw **source → transformation → output → recipient** flows; point out where purpose could shift without technical systems noticing.
3. Write at least **six test cases**, including valid role with wrong purpose, excess email field in analytics, unapproved CRM, delayed marketing job post-choice change, cross-tenant, and derived data.
4. Propose control conditions across API, ETL, events, BI, and backend; distinguish automated checks from decisions requiring human approval.
5. Write a remediation procedure if tests prove data was transferred out of scope to CRM, covering verification, containment, reconciliation, partner coordination, and adding regression tests.
6. Define **pass/fail evidence** and each piece of evidence's limitations; never write merely "tested successfully."

**Evaluation criteria:** Solutions must prove what the processing purpose is, which data is needed, who may use it, where the system enforces it, how out-of-scope behavior is tested, and how discrepancies are handled.

## 24. Key takeaways

- **Using valid permissions does not automatically mean using the right purpose.** Concurrently verify actor, action, resource, data, recipient, and applicable conditions.
- **Purpose limitation must be designed before collection** and tested at every stage, including derived data, background jobs, analytics warehouses, and third parties.
- **A purpose passed in a parameter does not self-prove validity.** Policies must be governed, approved, and enforced from trusted sources.
- **Negative tests are crucial:** valid role with wrong purpose, excess fields, new recipients, stale choice states, replayed data.
- **Technical tests do not replace business and legal evaluation.** Check legal basis, transparency, necessity, subject rights, and further use under applicable rules.
- **Results need cross-system evidence.** HTTP 200, a hidden screen, or one rule in code does not prove all data is used for the right purpose.
- **Post-deployment monitoring and regression testing** prevent new integrations, queries, or purposes from quietly expanding processing scope.

When reviewing any new feature, ask: **"What was this data collected to do, what does a person or system want to use it for now, who decides, and can we test a scenario where an operation is technically permitted yet must be denied for wrong purpose?"**
