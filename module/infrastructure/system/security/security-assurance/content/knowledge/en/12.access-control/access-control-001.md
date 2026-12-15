# Access control assurance

**Access control assurance** is the activity of building and verifying evidence to establish confidence that **only legitimately authorized subjects can perform permitted actions on the right resources, in the right context and at the right time**, while invalid access attempts are prevented, detected, and handled according to security objectives.

In the **Access Control** chapter, what matters is not only knowing **authentication** and **authorization**, but also knowing how to answer: **Have the access control mechanisms been designed correctly? Are they actually enforced on every access path? Do they remain effective after the system changes? What evidence is sufficient to reach a conclusion?**

For example, an online learning platform may use SSO, MFA, and the roles TEACHER, STUDENT, and ADMIN. However, a signed-in instructor still must not arbitrarily download grades for another class. If the API only checks the TEACHER role and skips per-class authorization, the organization still faces a data exposure risk even though authentication appears complete.

In the **SECURITY_SECURITY_ASSURANCE** module, access control assurance connects **risk analysis → security requirements → access controls → testing → evidence → assessment → findings and remediation → residual risk**. Concluding that a control passes must be based on evidence matching the system, accounts, functions, data, and assessment period—not solely on a single policy document, configuration screenshot, or isolated test result.

## 1. Learning outcomes

After completing this lesson, you will be able to:

1. Distinguish **access control**, **access control assurance**, authentication, authorization, accounting/audit, and identity governance.
2. Identify subject, object, action, context, trust boundary, policy, and enforcement points in distributed systems.
3. Understand the roles of DAC, MAC, RBAC, ABAC, ReBAC, and combined mechanisms without confusing model names with enforcement assurance.
4. Formulate security invariants and pass criteria for user, service account, privileged, and third-party access.
5. Design tests for **object-level**, **function-level**, **tenant-level**, and **workflow-level authorization**, including asynchronous side effects.
6. Verify provisioning, modification, review, revocation, and dynamic permission changes across the access lifecycle.
7. Collect and evaluate evidence for **design effectiveness**, **implementation effectiveness**, and **operating effectiveness**.
8. Express Claim–Argument–Evidence and manage evidence gaps, findings, remediation, retesting, and residual risk.
9. Design continuous assurance for cloud IAM, APIs, sessions, tokens, workers, storage, and privileged access.
10. Read or build a control record and assurance report sufficient for a risk owner to make an informed decision.

## 2. Scope of access control assurance

### 2.1. What is access control?

**Access control** is the set of policies, rules, and technical/administrative measures that decide and enforce which **actions** a **subject** may perform on which **resources**, under which **conditions**.

An authorization decision can be described conceptually:

~~~text
Decision = Authorize(
    subject = "teacher-42",
    action  = "export-learners",
    object  = "class-43",
    context = {time, tenant, session, purpose, policy-version}
)
~~~

This is a conceptual model, not a mandatory standard programming interface. In practice, authorization may depend on verified information from an identity provider, business database, role groups, ownership relationships, resource state, time, device, or business obligations.

A system **having** access control does not automatically mean it **has adequate assurance**. Assurance requires evidence that policies are **translated into the right controls, enforced at every critical path, and remain effective within the assessment scope**.

### 2.2. Components to distinguish

| Concept | Question answered | Example on the learning platform |
|---|---|---|
| **Identity** | Who is the subject identified as? | teacher-42, learner-17, report-worker |
| **Authentication (AuthN)** | By what mechanism does the system verify identity/session? | SSO, MFA, workload authentication |
| **Authorization (AuthZ)** | What is the subject allowed to do with this object? | Is the instructor allowed to edit grades for class 42? |
| **Policy** | How are allow/deny conditions defined? | Only the currently assigned instructor may export the roster |
| **Policy Decision Point (PDP)** | Which component decides allow/deny? | Authorization service/policy engine |
| **Policy Enforcement Point (PEP)** | Which component enforces the decision? | API handler, service, gateway, worker, storage |
| **Provisioning** | Who/which mechanism grants access and under what approval? | Assigning a class to an instructor, assigning a cloud role |
| **Review/recertification** | Is the current access still needed and valid? | Class owner and admin review access rights |
| **Revocation** | When conditions no longer hold, how is access revoked? | Revoking class assignment, invalidating sessions as appropriate |
| **Accounting/audit** | Can sensitive decisions and actions be traced? | Who exported the file, when, and for which class |
| **Assurance** | What basis proves those requirements are being met? | Tests, logs, policy exports, approvals, deployment evidence |

**AuthN does not replace AuthZ**: a user with a valid account can still be the actor of privilege abuse. **Logging does not replace prevention**: detecting that a file was taken does not automatically recover exposed data.

### 2.3. What scope is examined?

Access control assurance must look across layers:

- **Business:** learners, instructors, administrators, support staff, and class states.
- **Application:** web/mobile, APIs, read/edit/delete/export functions, caches, batch jobs.
- **Data:** records, database rows, files, object storage, databases, backups.
- **Infrastructure:** IAM roles, cloud resources, networks, secrets, pipelines, and production privileges.
- **Non-human accounts:** service/workload identities, job runners, automation.
- **Third parties:** SSO, SaaS, OAuth applications, API keys, remote support.
- **Lifecycle:** provisioning, modification, usage, review, revocation, incidents, and offboarding.

An assessment that only inspects the IAM console without testing application business authorization is **incomplete** if the claim covers learner data access.

## 3. Access control principles that must be proven

### 3.1. Least privilege

A subject holds only the permissions necessary for approved duties, within the appropriate scope and duration. **Effective permissions actually usable** must be evaluated, not just role names.

For example, `report-worker` only needing to read data for one pipeline but granted write/delete access to the entire database is a sign of excessive privilege. Assurance needs to compare **granted** permissions, **effectively executable** permissions, and **approved** duties.

### 3.2. Deny by default and fail closed

When no valid allow policy exists, the action must be denied according to defined rules. If an authorization component is unavailable, the system must not inadvertently **allow everything**. Error-handling decisions must consider resilience and availability, but cannot turn a check failure into broad access.

**Critical tests:** if the policy service fails, permission data is missing, the tenant is not found, the token is invalid, or the authorization decision is indeterminate, does behavior comply with policy?

### 3.3. Complete mediation

Every path that performs an action must check authorization at the appropriate point, rather than checking only on initial UI display. Access paths may include controllers, GraphQL resolvers, queue consumers, batch jobs, storage URLs, and admin endpoints.

This does not mean every component must call the exact same authorization service in every case; however, the entire path must **preserve permission invariants** and create no bypass paths.

### 3.4. Separation of duties

One person/account should not unilaterally execute a sensitive sequence of operations when policy requires segregation: for example, a person requesting a production permission change does not self-approve all of their own changes, or a person editing grades out of term cannot unilaterally delete the audit trail.

Assurance must examine the **effective ability to combine roles/permissions**, including accumulated roles and fallback accounts, rather than just an appealing RACI diagram.

### 3.5. Need-to-know, minimization, and time-bounded access

Access follows data access need, purpose, state, and time; reduce the scope of data retrieved or exported to lower impact. Temporary privileges should have time limits per policy, and renewal must be controlled.

Do not assume every permission must expire after a fixed interval across all systems. Durations must reflect risk, workflows, and applicable obligations.

### 3.6. Accountability and traceability

It must be possible to identify the subject, action, resource, timestamp, outcome, and approval source when investigation is needed. Logs must be **sufficiently useful and protected**, without putting unnecessary tokens or sensitive data contents into monitoring systems.

## 4. Access control models and their limitations

| Model | Decision basis | Example | Risks to verify |
|---|---|---|---|
| **DAC – Discretionary Access Control** | Resource owner can grant access per rules | Instructor shares permitted materials | Over-sharing, permission propagation, owner no longer valid |
| **MAC – Mandatory Access Control** | Centrally managed classification/label rules | Data access by label/compartment | Wrong labels, bypass, uncontrolled level transitions |
| **RBAC – Role-Based Access Control** | Roles and permission sets bound to roles | STUDENT, TEACHER, SUPPORT | Overly broad roles, role accumulation, ignoring objects |
| **ABAC – Attribute-Based Access Control** | Subject, object, action, environment attributes | Download allowed only with class relation and valid state | Stale/wrong attributes, untrusted attribute sources |
| **ReBAC – Relationship-Based Access Control** | Relationships between subject and object | Instructor currently assigned to class 42 | Stale relationships, unintended transitive paths |
| **Policy-based/combined approach** | Policy combining multiple conditions | Role TEACHER + assigned class + export action allowed | Inconsistency across PEPs, policy caches, and data sources |

No model guarantees safety by itself. **Role TEACHER** is usually insufficient to determine whether an instructor may view **class 42**. Even an expressive ABAC engine can make wrong decisions if `teacherOfClass` data is inaccurate or not updated upon revocation.

### 4.1. From role to object-level permission

The rule:

> “TEACHER may export learner data”

is easily misinterpreted as access to all classes. A better rule is:

> “A subject with the TEACHER permission and a valid active assignment to the requested class, within the right organization/tenant, is permitted to export the data fields allowed by policy.”

Many systems need to combine **RBAC to restrict functions** and **ReBAC/ABAC to determine object scope**. An organization’s requirements framework must specify exact conditions rather than stopping at model names.

### 4.2. Multi-layer authorization

~~~mermaid
flowchart TD
    U["User or workload"] --> A["Authentication / session"]
    A --> G["Gateway or edge checks"]
    G --> P["PEP at API/service"]
    P --> D{"PDP: policy + attributes + relationships"}
    D -->|"Deny"| X["Deny, create no unauthorized side effect"]
    D -->|"Allow"| S["Service logic enforces scope"]
    S --> W["Queue / worker / downstream"]
    W --> O["DB / file / object storage"]
    D --> L["Policy decision telemetry"]
    S --> L
    W --> L
~~~

The diagram illustrates a flow, not a mandatory requirement to have a separate PDP. For smaller systems, authorization decisions may live inside the service. What must be ensured is that **enforcement points match each trust boundary**, policies are consistent, and input data is trustworthy.

## 5. Translating risk into verifiable access control requirements

### 5.1. Risk scenario

**Assets:** learner profiles, grades, submissions, export files, and access tokens.

**Objective:** each learner views only data within their own scope, instructors manage only assigned classes, and admins act only within authorized duties.

**Scenario:** an authenticated user modifies `classId`/`learnerId` in an API call to fetch unauthorized data; the system may have omitted object-level authorization.

### 5.2. Writing a security invariant

A **security invariant** is what must always hold true for actions in scope:

> Every read or export of learner records must check authorization by **subject, action, object, tenant, and permission state** at the appropriate enforcement point; unauthorized requests must neither return data nor create side effects that produce unauthorized accessible files/jobs.

This can lead to multiple requirements:

| Requirement ID | Requirement criteria | Related control | Primary tests/evidence |
|---|---|---|---|
| AC-REQ-01 | Subject is authenticated via a trusted mechanism before accessing protected data | Session/token validation | Login/session tests, config, audit |
| AC-REQ-02 | Action and object are authorized server-side | Object-level authorization | Negative tests for unauthorized classes/learners |
| AC-REQ-03 | Tenant A data must not leak to tenant B actors | Tenant isolation | Cross-tenant tests, query/worker review |
| AC-REQ-04 | Revoked permissions must take effect per lifecycle policy | Revocation/invalidation | Revocation tests, session/cache tests |
| AC-REQ-05 | Batch/worker/export jobs do not exceed verified scope | Async job authorization | Queue/job/file side-effect tests |
| AC-REQ-06 | Support/admin privileges are provisioned, controlled, and reviewed per authority | Privileged access management | Approvals, role exports, access reviews |
| AC-REQ-07 | Sensitive activities have a useful, protected audit trail | Audit/monitoring | Synthetic events, log pipeline, alert tests |
| AC-REQ-08 | Workload and vendor privileges are limited by purpose | Least privilege and supplier controls | IAM exports, secret/scope reviews, negative tests |

A requirement must have a **clear scope and criteria**. “Protect all data” is an objective; to test, you need to know **who, what operation, which object, and under what conditions**.

## 6. Access control assurance across three effectiveness layers

A control can be assessed across three layers:

| Layer | Question | Illustrative evidence | Limitations |
|---|---|---|---|
| **Design effectiveness** | Does the designed policy/rule properly prevent abuse and bypass paths? | Threat model, use/abuse cases, policy design, architecture review | Does not yet prove actual code/config is right |
| **Implementation effectiveness** | Have the rules been implemented accurately across all in-scope points and environments? | Actual code/config, API tests, IAM policies, deploy mapping | A point-in-time test snapshot does not prove the whole operating period |
| **Operating effectiveness** | Are privileges provisioned/revoked, monitored, and enforced consistently over the assessment period? | Access reviews, joiner–mover–leaver records, audit logs, periodic retests, drift history | Does not automatically extrapolate to untested assets or periods |

For example, a policy requiring MFA for admins is evidence of a **requirement**, a screenshot showing MFA enabled is partial point-in-time implementation evidence, while concluding “all production admin accounts were protected by MFA throughout the quarter” requires **complete population, login paths, exceptions, and relevant historical data**.

### 6.1. Scoping claims accurately

**Overly broad claim:** “All accounts in the company are secure.”

**Better claim:** “During the defined assessment period, human accounts on the production administrative privilege list were reconciled against provisioning/revocation requirements and applicable authentication methods; unverified paths and exceptions are reported separately.”

**Limitations:** A claim does not automatically cover workload identities, vendors, or other environments without evidence. Conditions for reaching a conclusion must be defined before collection.

## 7. Verifying the full identity and access lifecycle

### 7.1. Joiner – Mover – Leaver

A large share of access control risk lies outside application code: **permissions granted wrongly or not revoked on time**.

| Phase | Control scenario | Evidence to examine |
|---|---|---|
| **Joiner – onboarding** | Create identity, verify owner, grant roles per valid request | Request, approval, role mapping, provisioning timestamp |
| **Mover – role change** | Change class, department, or project; remove unneeded old permissions | Before/after assignment state, access review, permission tests |
| **Leaver – offboarding** | Revoke permissions, sessions, keys/APIs, VPN, in-scope accounts | Deprovisioning logs, IdP/IAM exports, revocation tests |
| **Periodic recertification** | Owners confirm access remains valid for purpose | Population, review decisions, actions, and retests |
| **Emergency/break-glass** | Grant emergency access with conditions, expiry, audit, and post-review | Approval or emergency basis, session logs, post-incident review |
| **Non-human identities** | Create/rotate/revoke workload identities and secrets | Service inventory, IAM scopes, owner, usage and rotation evidence |

### 7.2. Defining the population before testing

To prove “all admins have valid access,” you must define the **denominator**:

- IdP accounts; local accounts; cloud IAM principals.
- Privileged groups and inherited permissions.
- Privileges arising from temporary elevation or role chaining.
- Vendor support accounts and emergency accounts.
- API keys, service accounts, or machine identities with equivalent privileges, assessed under their respective mechanisms.
- Production environments across multiple accounts, projects, or regions.

An export from **a single IAM system** may miss permissions existing in legacy applications or other cloud accounts. Reconcile inventories and relevant sources, and document justified exclusions.

### 7.3. Permissions are often the result of multiple grant paths

For instance, a user may hold ADMIN via direct assignment, group membership, role inheritance, or a support system. Assessment must examine **effective permissions**, not just one row in a role table.

A good entitlement review asks:

1. Does the permission have an owner?
2. Are scope and purpose still valid?
3. Is there a corresponding approval or decision?
4. Are there excessive permissions or separation-of-duties conflicts?
5. If revocation is required, has the change been executed and verified?

### 7.4. Revocation must account for caches and sessions

Revoking a role in a database may not remove access immediately if tokens still carry old claims, decision caches retain entries, workers hold queued jobs, or signed download links have not expired.

Assurance standards must define **acceptable revocation latency based on risk and policy**, then test against live flows. Neither assume every system must revoke every permission in 0 seconds, nor treat a still-valid token as proof that business permission remains valid if policy requires time-of-use rechecks.

## 8. Authorization in APIs and business logic

### 8.1. Function-level authorization

Does the system verify whether the actor is allowed to **invoke the function**? For example, a STUDENT must not call the grade-modification API, even if they know the exact URL and request schema.

Testing must cover **HTTP methods, alternate routes, GraphQL operations, bulk APIs, admin endpoints, and mobile interfaces** in scope. Hiding a UI button is not server-side access control.

### 8.2. Object-level authorization

A user allowed to invoke a general function is not necessarily allowed to access every object.

For example, an instructor for class 42 calls export with `classId` 43; simply checking the `TEACHER` role is insufficient. The backend must bind authorization to the exact object/dataset.

**Negative test:** an unassigned actor attempts to operate on real IDs belonging to another actor. Verify no data leaks in responses, files, caches, or jobs.

### 8.3. Property-level authorization and data minimization

An actor allowed to view a learner profile may only be allowed to see name and progress, not sensitive details or private support notes. Access control must examine **data fields** and bulk exports, not only object-level access.

**Verification:** test response serialization, hidden fields, CSV/PDF exports, logs, and event payloads. Data not appearing in the UI does not prove the backend withheld those fields.

### 8.4. Tenant isolation

Multi-tenant applications require boundary checks:

- Which tenant does the actor belong to according to a trusted source?
- Does the resource have a verified tenant owner?
- Do all queries, cache keys, job messages, and object storage paths preserve tenant scope?
- Do cross-tenant admin privileges have separate workflows and auditing?
- Are there sync/analytics/batch paths that merge data across tenants?

Do not test only a few screens. A missing tenant `WHERE` clause or a tampered `tenantId` in a job can mix data even when the frontend API looks right.

### 8.5. Workflow and business-logic authorization

Permissions can change based on **resource state**: grades can only be edited before term lock; only active class leads may approve; refunds require proper workflow and separation of duties.

Tests must verify:

- Actions in valid and invalid sequence.
- Resources in closed, archived, revoked, or transferred-owner states.
- Actors with multiple roles and changing relationships.
- Concurrent requests or retries when permission conditions change.
- Privileged operations with separate approval mechanisms.

An authorization mechanism that checks roles accurately but implements the wrong **business policy** still creates a security finding.

## 9. Asynchronous paths, workers, and file downloads

### 9.1. Why an HTTP 403 is not enough

Typical export flow:

~~~mermaid
flowchart LR
    A["Instructor"] --> B["Export API"]
    B --> C["Authorization decision"]
    C --> D["Scoped queue job"]
    D --> E["Worker reads data"]
    E --> F[("Private file storage")]
    F --> G["Download authorization"]
    G --> H["Authorized recipient receives file"]
~~~

Failures can occur: the API returns 403 after already enqueuing a job, the worker blindly trusts `classId` in the message, or the file is stored privately yet its download link is reused without authorization checks.

**Assurance must examine side effects:**

- Does a denied request still create a job?
- Is the job payload built from a trusted scope with integrity protection?
- Does the worker use overly broad privileges or skip business constraints?
- When actor permissions change between queueing and execution, what policy does the system enforce?
- Can the file be read via an invalid URL/reference or after conditions expire?
- Is data cleaned up/expired per policy?
- Can logs correlate request → job → file → download?

### 9.2. TOCTOU: permissions changing between check and use

**Time-of-check to time-of-use (TOCTOU)** in authorization occurs when permission conditions change between the time of check and the time of resource use. This is especially critical for batch exports, long-running jobs, signed URLs, and caches.

The design may choose to **re-check at time of use**, or preserve a **tightly scoped authorization** for an approved job according to policy. The choice must reflect objectives and revocation scenarios rather than assuming one universal solution for every business case.

### 9.3. Signed URLs and object storage

Signed URLs can distribute files with time limits, but **do not by themselves replace recipient authorization** if a URL can be shared or stolen and still used within its lifetime. Examine:

- Who receives the URL and which file is it bound to?
- Are TTL and usage scope aligned with policy?
- What happens when the user’s access is revoked?
- What are the bucket/object ACLs and related workload permissions?
- Are file types, scopes, and sensitive info in URLs/logs restricted?
- Can the download path be revoked or cut off when needed?

Assurance conclusions must clearly state which properties are guaranteed by the URL and which require additional controls.

## 10. IAM and infrastructure/cloud access

### 10.1. Human privileged access

Cloud admin, database admin, deployment admin, secret manager, and IAM policy modification privileges typically carry high impact if abused.

Controls under review may include:

- Appropriate authentication, MFA, and session controls per baseline.
- Individual accounts with owners; avoiding shared admin accounts outside controlled exceptions.
- Least privilege, separation of duties, and temporary elevation where appropriate.
- Authorized approval before granting or modifying privileges.
- Periodic access reviews and reviews upon role transfers.
- Logging/alerting for critical actions and response procedures.
- Controls on break-glass paths and post-use reviews.
- Reviewing the impact of groups, inherited roles, and wildcard permissions.

### 10.2. Workload identities and service accounts

A service account does not log in with MFA like a human user, yet still requires assurance around:

- Defined owner and purpose.
- Execution identity originating from the right source workload or service.
- Minimal necessary permissions and environment separation.
- Protected credentials, rotated/revoked and monitored as appropriate.
- Avoiding static or unnecessarily shared secrets when stronger mechanisms fit.
- Permission reviews when workloads/business logic change.
- Out-of-scope behavior denied and detectable.

**Do not mark a service account “MFA fail” simply because it cannot run a human login flow.** Apply requirements appropriate to workload identities and verify actual credential types/permissions. Conversely, do not omit service accounts from the inventory just because they are non-human.

### 10.3. Vendor and CI/CD privileges

A vendor token granted read access to all learner data or a CI/CD runner able to modify IAM policies are high-impact subjects. Assess shared responsibility, OAuth scopes, secret storage, contracts/owners, webhook authentication, temporary privileges, and incident revocation capability.

Vendor certifications or a pipeline’s RBAC feature **do not prove by themselves** that the customer’s tenant configuration and permissions are right.

## 11. Building an access-control assurance plan

A verification plan should link from claim to tests and evidence.

### 11.1. Minimum fields

| Field | Content to define |
|---|---|
| **Claim ID and security objective** | What is claimed to be assured? |
| **Risk scenarios** | Which abuse paths are being controlled? |
| **Scope** | Applications, APIs, tenants, accounts, user groups, regions, environments, period |
| **Population** | Total population of accounts/permissions/access paths to verify |
| **Access policy** | Allow/deny rules and valid exceptions |
| **Control owner** | Who is responsible for operating and fixing the control? |
| **Evidence owner/reviewer** | Who collects, and who independently reviews by role? |
| **Methods** | Inspection, testing, observation, sampling, automated checks |
| **Expected outcomes** | Criteria for pass, fail, insufficient evidence, N/A |
| **Evidence** | Sources, builds, configs, role exports, logs, approvals, timestamps |
| **Frequency/triggers** | When must evidence be re-collected or re-evaluated? |
| **Findings and risk owner** | How issues are opened, remediated, retested, and residual risk decided |

### 11.2. Sample plan by control

| Control | Design evidence | Implementation evidence | Operating evidence |
|---|---|---|---|
| Per-class authorization | Role–class policy and threat model | Code review, endpoint/worker tests | Release regression results, audit/logs, and access reviews |
| Cloud admin access | IAM baseline, duty separation | Config export, role & MFA policies | Access reviews, grant/revoke records, break-glass records |
| Tenant isolation | Data flow and logical isolation design | Query/config checks, cross-tenant tests | Drift/history, incidents, repeated tests |
| Workload least privilege | Data/access requirements and IAM design | Runtime policies, negative permission tests | Permission reviews, key/role usage, changes |
| File download | Data classification and sharing policy | Storage ACL/URL controls, tests | Download audits, incident/revocation reviews |
| Logging sensitive access | Audit schema and detection use cases | Log configuration and event tests | Pipeline health, alert routing, triage records |

## 12. Test matrix: not only allowed cases

An **authorization test matrix** combines actor, action, object, state, and expectation.

| Test ID | Actor | Object and state | Action | Expectation |
|---|---|---|---|---|
| AUTHZ-01 | Instructor of class 42 | Class 42, active assignment | Export learners | Allow within scope and audit per policy |
| AUTHZ-02 | Instructor of class 42 | Class 43, unassigned | Export learners | Deny; create no file/job exposing data |
| AUTHZ-03 | Learner of class 42 | Another learner’s grades | View grades | Deny by object-level permission |
| AUTHZ-04 | Instructor whose access was revoked | Class 42 | Export learners | Deny per revocation policy |
| AUTHZ-05 | Tenant A actor | Tenant B data | Read or update | Deny across all in-scope routes |
| AUTHZ-06 | Unauthenticated user | Protected endpoint | Read data | Deny per AuthN/AuthZ mechanism |
| AUTHZ-07 | Support staff without approval | Grade change function | Perform exception | Deny or require proper workflow |
| AUTHZ-08 | Out-of-scope job | Message/export task | Process job | Generate no unauthorized data |
| AUTHZ-09 | Actor with valid role but archived resource | Expired class per policy | Edit grades | Deny unless a valid exception exists |
| AUTHZ-10 | Read-only service account | API/DB write | Update | Deny; retain least-privilege evidence |
| AUTHZ-11 | Privileged admin | Operation in approved scope | Administer | Allow and record audit trail per policy |
| AUTHZ-12 | User no longer authorized to download | Previously exported file | Download file | Behavior matches revocation/URL policy |

**A test matrix is only valid when fixtures and permissions are set up accurately.** If the “unauthorized actor” actually holds an inherited role granting class 43 access, a test returning 200 does not by itself mean the code is buggy; effective permissions must be verified.

### 12.1. Negative, positive, and post-condition testing

- **Positive tests:** legitimate actors complete granted functions without policy falsely blocking them.
- **Negative tests:** unauthorized actors are denied even when knowing URLs, IDs, or request formats.
- **Boundary tests:** role switches, expiration, tenant changes, resource states, just-in-time grants.
- **Side-effect tests:** denied requests do not modify the DB, create files, queue jobs, or send unauthorized notifications.
- **Cross-channel tests:** web/mobile, APIs, batch, GraphQL, workers, and downloads matching scope.
- **Failure tests:** policy source unavailable, missing authorization data, stale caches.
- **Audit tests:** log necessary events without leaking tokens or full sensitive records.

### 12.2. 401, 403 outcomes and practical meaning

An HTTP API may use **401 Unauthorized** when valid authentication is required and **403 Forbidden** when an identified subject lacks permission; usage should follow protocol/API contracts and design policy. Do not treat a status code alone as sufficient proof of authorization, because internal side effects may have occurred or responses may contain sensitive details.

### 12.3. When is full-population testing needed?

Testing every possible object/path can be expensive. You can combine:

- **Automated coverage** for all testable route/role/resource patterns in the framework.
- **Risk-based testing** for critical paths and privileged accounts.
- **Sampling** for access reviews, changes, and approval records using clear population methods.
- **Runtime monitoring** to detect drift and new paths.
- **Focused retesting** when incidents or findings arise.

No universal sample rate such as 10% is always enough. State methodology, exclusions, and conclusion scope; if testing omits a legacy export path, do not claim all exports are safe.

## 13. Java example: verifiable authorization enforcement points

### 13.1. Anti-pattern: checking only a general role

A problematic design pattern:

~~~java
// Anti-pattern: checks role TEACHER but ignores classId.
public ExportJobId createExport(User actor, long classId) {
    if (!actor.hasRole("TEACHER")) {
        throw new AccessDeniedException("Forbidden");
    }
    return exportJobs.submit(actor.id(), classId);
}
~~~

This code can let instructor A export instructor B’s class unless another control layer stops it. **Having a valid role does not imply permission on every object.**

### 13.2. Server-side control sketch

~~~java
// Illustrates the principle. Types/services depend on the system.
public ExportJobId createExport(
        AuthenticatedPrincipal actor,
        long classId) {

    if (!accessPolicy.canExportLearners(actor.userId(), classId)) {
        throw new AccessDeniedException("Export not permitted");
    }

    // Create the request from the authenticated identity; do not take actorId from client.
    // Workers and download paths must continue preserving the permission boundary.
    return exportJobs.submitAuthorizedScope(actor.userId(), classId);
}
~~~

This supports object-level authorization at job creation, but is **not yet sufficient for an end-to-end safety conclusion**. Examine:

- **Relationship source:** where does `accessPolicy` get permission info, and could caches be stale?
- **Tenant:** does `classId` belong to the actor’s active tenant?
- **Race/revocation:** what if permissions change between check time and job completion?
- **Worker:** does it verify scope from a trusted source or blindly trust the message?
- **Storage/download:** can the file be downloaded outside authorization?
- **Audit:** can requests and jobs be reconciled for who did what and when?
- **Error path:** do job creation errors or denials produce side effects?

### 13.3. Java test pseudocode example

The snippet below expresses **test intent**, not a complete runnable test; fixture and service names must match the project.

~~~java
@Test
void teacherCannotExportAnotherClass() {
    // Given: instructor A manages class 42, does not manage class 43.
    var actor = fixtures.teacherAssignedOnlyTo(42L);

    // When/Then: request to export class 43 must be denied.
    assertThrows(
        AccessDeniedException.class,
        () -> exportApi.createExport(actor, 43L)
    );

    // Post-condition: no job/file exists for class 43 data.
    assertFalse(exportJobs.existsFor(actor.userId(), 43L));
    assertFalse(exportFiles.wasCreatedFor(actor.userId(), 43L));
}
~~~

**Warning on evidence limits:** unit test mocks may be configured to return deny so the test still passes even when production policy is wrong. Add **integration/e2e tests using equivalent real policies and permission data**, verifying deployed artifacts and external side effects.

### 13.4. Policy tests must also include positive cases

If all requests are denied because the policy service is broken, negative tests may pass while the application fails legitimate functions. Also test that an assigned instructor can export **the right data**. Assurance must prove **correct control**, not merely that the system always denies.

## 14. Evidence standard for access control

### 14.1. What attributes does evidence have?

| Attribute | Question | Bad example |
|---|---|---|
| **Relevance** | Which exact policy/requirement does the artifact prove? | Using an MFA screenshot to prove object-level authorization |
| **Scope** | Does it cover relevant accounts, roles, resources, environments, and routes? | Testing web only, skipping mobile/API |
| **Completeness** | Is the population complete, without missing local, emergency, or service accounts? | IAM export from only one account |
| **Freshness/period** | Does evidence reflect the concluded point in time or period? | Old config screenshot after IdP change |
| **Provenance** | Who/what created it, from which system, by which method and version? | A file named “audit-final” with unknown origin |
| **Integrity** | Are stored records protected from unauthorized edits and verifiable against source? | Hand-editing row counts to match ratios |
| **Reliability** | Are tools, log pipelines, and tests functioning properly? | A scanner lacking permissions reports zero findings |
| **Representativeness** | Does the sample fit population and risk? | Picking only clean-looking access reviews |

A “Access controls configured: Yes” answer on a questionnaire only supports an **attestation**; it does not prove runtime behavior. Choose evidence according to claim, impact, and uncertainty.

### 14.2. Minimum metadata

An evidence record should contain:

1. **Evidence ID** and claim/control/requirement IDs.
2. Asset, environment, tenant, application, and examined access path.
3. Population, test data, sample size, exclusions.
4. Event time, collection time, assessment period, timezone.
5. Source system, extraction query/script, tool/test version.
6. Commit/build/artifact/deployment if tests relate to a release.
7. Owner, collector, reviewer, and concluding authority.
8. Expected result, actual result, negative/positive outcome.
9. Links to logs, audit trails, entitlement records, approvals, findings/retests.
10. Data classification, storage location, integrity checks, retention.
11. Assumptions, limitations, and confidence of conclusion.

Not every field must be entered manually. CI/CD, IAM, and log platforms can export data automatically, though **automation pipelines also require quality checks**.

### 14.3. Sample YAML evidence record

The sample below uses illustrative IDs, periods, and values only; **it is not evidence executed on a real system**.

~~~yaml
evidence_id: EVD-AC-LEARNING-EXPORT-001
claim_id: CLAIM-AC-EXPORT-01
requirement_ids: ["AC-REQ-02", "AC-REQ-03", "AC-REQ-05"]
control_id: CTRL-APP-AUTHZ-01
scope:
  service: "Learning Platform API"
  environment: "production"
  paths: ["export-api", "export-worker", "file-download"]
  tenant_groups: ["Tenants included in approved assessment"]
  excluded: ["Legacy batch path pending separate assessment"]
assessment_period: "Defined internal assessment period"
source:
  test_suite: "authorization-integration-tests"
  build_reference: "actual-build-id-when-executed"
  deployment_reference: "actual-deploy-record-when-verified"
  method: "Positive/negative and side-effect checks"
owner:
  control: "Backend API Team"
  evidence: "QA/Platform"
  reviewer: "Security Assurance"
expected:
  - "Unauthorized actor cannot create export"
  - "Denied request creates no unauthorized data or file"
  - "Job and file access preserve scope"
observed:
  - "Record actual results after testing"
limitations:
  - "No conclusion for untested batch path"
quality:
  provenance: "Needs verification"
  completeness: "Needs verification"
status: "Pending assessment"
retest_after_change: "Required when authorization path changes"
~~~

**Note:** Never fabricate a passing test or write “production safe” before verifying sources and deployments. If batch export has not been tested, **narrow the claim or mark insufficient evidence**.

## 15. Claim–Argument–Evidence for access control

### 15.1. A sample assurance claim

**Claim:** “Within the defined production learner data export paths, only actors authorized for the corresponding class/dataset can create and download export files in accordance with policy.”

**Argument:**

1. Export paths and trust boundaries have been inventoried and reviewed.
2. APIs enforce object-level authorization from trusted entitlement sources.
3. Export jobs are bound to approved scope and workers do not exceed it.
4. File download paths enforce appropriate authorization and lifecycle policies.
5. Negative tests for unauthorized actors and side effects run against production-linked builds.
6. Runtime logging supports monitoring, traceability, and exception review.

**Evidence:**

- Data flows, endpoint inventory, policy specification.
- Code reviews and integration/end-to-end test results.
- Token/role/relationship fixtures, expected/actual outcomes.
- Queue/job/file traces and download authorization tests.
- Deployment records, IAM/storage runtime configs.
- Audit log/alert checks, access reviews, incident/finding history.
- Exception reports and untested paths.

**Limitations:** If batch, support admin, or special tenant paths have not been tested, conclusions must not extend to them. A realistically scoped claim with explicit limits is more trustworthy than an unsubstantiated “100% secure” statement.

### 15.2. Traceability chain

~~~mermaid
flowchart TD
    A["Objective: authorized access only"] --> B["Risk: wrong class/tenant access"]
    B --> C["Requirement: object + tenant authorization"]
    C --> D["Policy/PEP/PDP and control owners"]
    D --> E["Test design: allow, deny, state change, side effects"]
    E --> F["Evidence: code, config, build, job, log"]
    F --> G{"Assessment sufficient and passing?"}
    G -->|"Yes"| H["Scoped/period claim, residual risk"]
    G -->|"Fail"| I["Finding, remediation, retest"]
    G -->|"Insufficient"| J["Evidence gap / additional tests"]
    I --> E
    J --> E
    H --> K["Monitoring, access review, reassessment"]
    K --> B
~~~

One requirement can be supported by multiple controls; one control can satisfy multiple requirements. The goal is **verifiable relationship traceability**, not filling a mapping table with IDs lacking tests.

## 16. Continuous access control assurance

### 16.1. One-time testing is not enough for the entire lifecycle

Permissions and policies change when staff leave, instructors switch classes, new tenants are onboarded, tokens expire, new APIs ship, caches/workers change behavior, or vendors modify integrations.

A continuous assurance program can combine:

| Signal | Control mechanism | Useful evidence |
|---|---|---|
| Joiner/mover/leaver | Automated reconciliation between HR and IAM in scope | Approvals, assignments, deprovisioning/revocations |
| IAM role drift | Diff effective permissions against baseline | Runtime policy exports, drift alerts/tickets |
| Application API or endpoint changes | Authorization tests in CI/CD within scope | Per-build test results and coverage inventory |
| Adding tenants, roles, or business rules | Threat modeling, policy tests, and reviewers | Risk assessments, negative tests |
| Worker/batch path changes | End-to-end permission and side-effect tests | Job traces, file access, deployment mapping |
| Privileged access usage | Privileged access reviews, logs/alerts | Session/action logs and post-use reviews |
| Anomalous denied events | Contextual detection and investigation | Log integrity/health, alert cases |
| Vendor app OAuth scope changes | Reauthorization reviews, token inventory | Consent records, API scope exports |
| Incident or finding | Control failure analysis and retesting | Incident reports, fixes, tests, residual risk |

**Continuous** means maintaining visibility that controls work amid change, not necessarily running every check every minute. Critical API permissions can be tested per release and monitored continuously; authority-to-provision reviews can be periodic, provided cadence matches risk and obligations.

### 16.2. Checking telemetry health

If all audit logs stopped arriving the night before, a dashboard showing “0 unauthorized accesses” **does not prove** low risk. Check:

- Are inventoried event sources actually sending logs?
- Is there ingest latency, data loss, schema drift, or timezone mismatch?
- Are alert rules/routing tested with controlled events?
- Can on-call staff receive, triage severity, and respond?
- Are logs protected from unauthorized modification/deletion; does retention meet requirements?

Do not indiscriminately dump learner record contents into logs to “increase evidence.” Logs must suffice for investigation while protecting sensitive data per policy.

### 16.3. Detecting excessive privileges via historical analysis

An account not using admin privileges for 90 days can be a signal for review, yet **does not prove** the privilege is definitely unused/excessive: emergency accounts are meant to be used rarely. Evaluate **purpose, owner, obligations, impact level, activation conditions, and scoping options**.

Usage data informs decisions; it does not replace approved access reviews.

## 17. Assessment process and handling deviations

### 17.1. Assessment statuses

| Status | Condition | Next step |
|---|---|---|
| **Pass / supported** | Control meets criteria in scope/period with sufficient evidence | Report scoped claim and continue monitoring |
| **Fail / unsupported** | Evidence shows control permits policy-violating actions or fails requirements | Log finding, assess impact, contain, remediate |
| **Insufficient evidence** | Status undetermined due to missing population/tests/logs or untrusted sources | Gather evidence, narrow claim, consider exposure reduction |
| **Not applicable** | Control/criterion does not apply to scope with justification | Document reason, owner, review trigger |
| **Exception / risk acceptance** | Approved internal deviation with conditions/expiry under proper authority | Monitor separately; do not convert a failed test into a pass |

Internal statuses are an **illustrative model**; audits and compliance programs may require specific terminology and criteria.

### 17.2. Example finding on cross-class access

**Finding:** When an actor from class 42 submits an export request for class 43, the backend returns an error, yet the worker still generates a file from class 43 data and saves it to storage with an insufficiently restricted access path.

**Evidence:** request/test fixture, job trace, file metadata, storage permission check, application version, and discovery timestamp.

**Impact:** risk of learner data exposure. Must verify whether anyone accessed the real file; neither conclude a breach occurred nor conclude no incident occurred if logs are missing.

**Actions:**

1. Restrict or pause the export flow based on authority and risk level.
2. Preserve evidence, investigate impact scope and incident obligations if needed.
3. Fix logic: enforce scope prior to job creation, validate in worker, protect storage/download.
4. Add positive/negative and side-effect tests across similar export paths.
5. Deploy through a controlled process and retest on the appropriate build/environment.
6. Assess residual risk and update assurance conclusions.
7. Maintain regression tests and data-flow change triggers.

### 17.3. Risk acceptance does not alter test outcomes

If a control fails but the organization temporarily restricts access and approves residual risk within authority, the control record must still **reflect the technical deviation**; acceptance/exceptions are tracked separately with owner, conditions, expiry, monitoring, and remediation. Internal decisions do not waive statutory or contractual mandates.

## 18. Comprehensive case study: assurance for a grade export system

### 18.1. Context

An online learning platform runs a Java backend, PostgreSQL, a queue, and object storage. An instructor can export the grade roster for their class; the data contains personal information and academic results. The flow consists of:

1. Frontend sends an export request by `classId`.
2. API authenticates the session and checks permissions.
3. Backend enqueues a job.
4. Worker queries the database and writes a file.
5. Requester downloads the file through a controlled path.
6. Audit log records the export activity.

The security owner wants evidence that **unauthorized actors cannot obtain the file**, including via the worker and download paths. This is an **assurance claim**, not merely a functional requirement.

### 18.2. Risk scenarios

| Risk ID | Scenario | Impact |
|---|---|---|
| R-AC-01 | Actor TEACHER exports another class because API checks only role | Exposure of grades and learner profiles |
| R-AC-02 | Job payload contains `classId` without proper scope binding | Worker extracts out-of-scope data |
| R-AC-03 | Exported file is downloadable via shared URL or unauthorized reference | Data exposure after file creation |
| R-AC-04 | Permissions are revoked yet cache/token/job remains usable contrary to policy | Prolonged access outside conditions |
| R-AC-05 | Broadly privileged support/service accounts are unreviewed | Privilege abuse or large blast radius |
| R-AC-06 | Missing logs or inability to trace exports | Difficulty detecting/investigating events |

### 18.3. Controls and ownership

| Control | Owner | Required evidence |
|---|---|---|
| Role and class authorization | Backend | Policy definition, negative tests, effective relationships |
| Job/worker scope | Backend + Worker | Job schema, integrity constraints, side-effect tests |
| Storage/download access | Platform | Runtime ACLs, URL/access tests, expiry behavior |
| Access lifecycle | IAM + Product | Class assignments, permission changes, revocation tests |
| Privileged/vendor access | Platform + Vendor owner | IAM exports, approvals, reviews, break-glass |
| Audit/detection | SecOps | Event schema, log health, synthetic events and triage |
| CI/CD release assurance | DevOps | Builds, security tests, deployment mapping |

### 18.4. Versioned assessment process

**Step A — Scope:** list web/mobile endpoints, queues/workers, storage, tenants, accounts, environments, and period. Note legacy batch paths if not yet tested.

**Step B — Policy:** write allow/deny decision tables for TEACHER, STUDENT, ADMIN, support, revoked actors, cross-tenant actors, and out-of-scope jobs. Confirm business owner approval of the rules.

**Step C — Design review:** diagram trust boundaries, identify PEP/PDP and class relationship sources; examine bypass paths, worker privileges, and storage.

**Step D — Implementation tests:** run negative/positive tests, side effects, permission failure cases, scope validation, file downloads, and permission state transitions.

**Step E — Evidence:** store per-build test results, runtime configs, IAM policies, deploy mappings, job/file traces, audit pipeline checks, and exceptions.

**Step F — Operating review:** reconcile access reviews, role changes, logs, incidents, and periodic test results.

**Step G — Conclusion:** pass/fail/insufficient per scope. Do not mark the entire system “pass” if legacy batch has not been proven.

**Step H — Residual risk:** risk owner decides actions, restrictions, or acceptance within authority; remediations require retesting.

### 18.5. An insufficiently evidenced claim

Suppose 20 negative tests pass, yet a new API lets admins trigger exports on others’ behalf via a batch worker omitted from the inventory. Do not write “all exports are safe.” An appropriate conclusion is **“tested paths meet criteria; insufficient evidence on admin batch, requiring testing and privileged access review.”**

Likewise, if staging tests pass while production runs a different build, deployment/config evidence is required before extending the claim.

## 19. Measuring access control assurance quality

| Metric | Purpose | Interpretation limitations |
|---|---|---|
| % of critical systems/paths with an access-control owner | Ownership clarity | Having an owner does not prove the control works |
| % of privileged identities inventoried and validly reviewed | Privileged coverage | Missing local/service accounts distorts ratios |
| % of new grants approved per criteria | Provisioning quality | Approval workflow may be bypassed elsewhere |
| Time to revoke access after trigger | Lifecycle capability | Must compare to SLA/risk policy, checking cache/session |
| % of sensitive APIs with negative authorization tests | Testing coverage | Test count does not prove bypass paths are covered |
| % of releases with authz regressions and deploy evidence | CI/CD integration | Skipped tests or mismatched deploys weaken claims |
| % of access controls with valid operating evidence | Assurance quality | Stale or wrong-scope evidence is insufficient |
| Number of open/overdue unauthorized access findings | Residual exposure | Do not close tickets merely to improve metrics |
| Number of overdue admin/break-glass exceptions | Emergency control | Few exceptions may mean under-recording |
| Time from anomalous access detection to triage | Monitoring/response effectiveness | Cannot measure events missed by logging |
| % of remediations with end-to-end retesting | Regression prevention | Controller-only tests may miss side effects |
| % of cloud/vendor grants reviewed on time | External integration coverage | Reviewing lists alone does not verify effective permissions |

**Do not equate the number of passing tests with probability of safety.** One high-impact cross-tenant flaw can outweigh hundreds of properly tested public-document reads.

### 19.1. What should an executive report contain?

A report for a CISO/risk owner should summarize:

- Objectives and key access controls.
- Scope and period: environments, assets, users, and tested paths.
- Pass/fail/insufficient control rates by **risk criticality**.
- Major findings, deadlines, remediations, and retests.
- Privileged access, vendors, and service accounts requiring attention.
- Evidence gaps, assumptions, and change risks.
- Residual risk and decisions requiring authority.
- Triggers that would require re-evaluating the conclusion.

Reports should not consist solely of a green box reading “access control compliant” without explaining methodology.

## 20. Common misconceptions

**“Logging in with SSO/MFA means data is properly authorized.”** False. AuthN does not determine permissions for `classId`, `learnerId`, or tenant.

**“Only the TEACHER role is needed to export data.”** Potentially too broad. Permissions for object, action, and business state are needed.

**“Hiding the button on the frontend is enough.”** No. Actors can call APIs directly or go through worker/mobile paths.

**“API returning 403 means no data leaked.”** Not necessarily. Check side effects, async jobs, storage, and logs.

**“RBAC/ABAC are model names so testing isn’t needed.”** Models express policy; attribute data, effective permissions, and enforcement points can still fail.

**“All access must be revoked instantaneously regardless of design.”** Revocation targets must be set by risk and business policy; test propagation, tokens/sessions/caches against commitments rather than assuming.

**“Zero incidents proves access control works.”** Not if logging/detection is unverified.

**“One IAM console screenshot suffices for the entire quarter.”** Does not prove entitlement history, alternate paths, special accounts, or operating effectiveness.

**“Service accounts don’t need reviews because they aren’t people.”** Workloads can hold broad privileges and long-lived secrets, requiring owners, purposes, least privilege, and corresponding evidence.

**“Having an automated IAM tool means no excessive privileges remain.”** Tools need complete inventories, accurate logic, trusted data sources, and exception handling.

**“Passing unit tests means production passes.”** Must verify test design, live policies, configs, deploy mappings, route coverage, and side effects.

**“Risk accepted means there is no finding.”** Acceptance does not alter technical deviation results and does not waive mandatory obligations.

**“More logs always means more assurance.”** Logs containing unnecessary PII/tokens introduce new risks. You need sufficient, sourced, integrity-checked, and properly protected data.

**“Assurance is a one-time pre-go-live activity.”** Permissions and policies evolve continuously; verification is needed across changes and assessment periods.

## 21. Implementing an access control assurance program

### Phase 1 — Define scope and control owners

List assets, APIs, user roles, workload identities, tenants, cloud accounts, admin paths, vendor connections, and data types. Identify business/risk owners, control owners, evidence owners, and reviewers.

**Outputs:** reconciled inventory, data flows, trust boundaries, list of critical accounts/privileges.

### Phase 2 — Write policies and security invariants

Build an access matrix by actor, action, object, and context; define deny/allow rules, exceptions, temporary grants, and revocation conditions. Align with product/business owners and risks to control.

**Outputs:** testable requirements, policy design, control register.

### Phase 3 — Check enforcement paths and coverage

Assess APIs, workers, files, databases, cloud/IAM, CI/CD, and vendors; run positive/negative tests, check side effects, dynamic privileges, and bypass paths.

**Outputs:** test matrix, code/config reviews, evidence gaps, and initial findings.

### Phase 4 — Establish the evidence standard

Describe sources, metadata, build/deploy mapping, population, period, owners, retention, integrity, sampling methods, and reviewers. Automate where trusted sources exist.

**Outputs:** evidence catalog, reporting format, and assessor reviews.

### Phase 5 — Remediate and make risk decisions

Create findings with impact and root cause; execute containment, remediation, and retesting; distinguish fail from insufficient evidence. Risk owners decide residual risk within authority.

**Outputs:** remediation history, retest evidence, risk decisions, and scoped assurance claims.

### Phase 6 — Maintain continuous assurance

Integrate access reviews, IAM diffs, CI/CD authorization tests, logging health, break-glass reviews, vendor scope reviews, and triggers when roles or tenants change.

**Outputs:** risk-based cadence, dashboards with clear denominators, updated control register, and scoped reports.

## 22. Practical exercises

### Exercise A — Distinguishing AuthN and AuthZ

A developer says: “The API uses valid JWTs and the TEACHER role, so it’s secure.” However, the grade-reading endpoint accepts `learnerId` and `classId` from the request.

Answer:

1. What has AuthN proven, and what has AuthZ not yet proven?
2. Which trusted sources must be used to check class/tenant ownership?
3. Write a security invariant for the grade-reading API.
4. Create three negative tests and one positive test.
5. Which side effects and logs must be checked?
6. If staging tests pass but production has a different config, how should the conclusion be phrased?

**Hint:** A valid token does not prove permission for a client-supplied `learnerId`. Actual permissions must be verified by actor, action, object, and tenant on the backend.

### Exercise B — Permission revocation and async export

Instructor A is assigned to class 42 and created an export job. One minute later, access to class 42 is revoked; the worker has not yet run and no file exists yet.

Design two policy options (e.g., re-checking at processing time or permitting a bounded job authorization fixed at creation time), then analyze:

- Risk level and business impact.
- Paths requiring control from API to worker and download.
- How to express policy, expiry, and revocation.
- Test cases before/after permission change.
- Evidence for conclusions and assumptions to state.

**Hint:** There is no single mandatory rule for all businesses. What is mandatory is that policy is explicit, enforcement paths are consistent, and residual risk is reviewed.

### Exercise C — Cloud admin privilege audit

The CISO needs evidence that human accounts with production administrative privileges were approved and protected by baseline authentication mechanisms over the past quarter. The IAM team sends an MFA screenshot from one IdP.

Build an assurance plan covering:

1. Specific scoped and period-bound claim.
2. Complete population: IdP, cloud, local/emergency, vendor accounts.
3. Design, implementation, and operating evidence.
4. How to reconcile approved privileges, provisioning/revocation, and effective permissions.
5. Testing out-of-policy login paths and break-glass management.
6. How to determine Pass/Fail/Insufficient evidence.
7. How to report risk when inventory is incomplete.

**Hint:** A screenshot does not prove full population or full-period history; sources and bypass paths must be verified.

### Exercise D — Creating a multi-tenant test matrix

A Java system has two tenants A and B, each with STUDENT, TEACHER, and ADMIN. The backend provides APIs to view grades, edit grades, and export rosters.

Design a test matrix of at least ten cases covering:

- Valid/invalid roles, different object owners, different tenants.
- Admin functional paths, class state changes, revoked permissions.
- Bulk exports, queues, object storage.
- Positive tests and negative tests.
- Expected responses, side effects, and logs.
- Environments, builds, and fixtures to preserve for re-verification.

**Hint:** Test both functional permissions and object/tenant relationships, not roles alone.

### Exercise E — Concluding a finding

Testing reveals the controller rejects unauthorized requests, yet export files are still created in object storage. The team merged a fix and marked the ticket Done.

Write a short report covering:

- The finding and initial attack path.
- Impact and unknowns regarding accessed data.
- Containment measures and owner.
- Tests/retests across API, worker, and storage/download.
- Build/deployment evidence and operating evidence.
- Criteria to close the finding and update residual risk.
- Which claims can be confirmed and which lack sufficient evidence.

**Hint:** Merging code does not prove production is fixed. Retest against the running artifact and end-to-end side effects.

## 23. Access control assurance review checklist

Checklists help verify program completeness, **not automatically prove every control passes**:

- [ ] Assets, data, user types, service identities, and environments to protect are identified.
- [ ] Risk scenarios exist for wrong role, object, tenant, state, and privilege access.
- [ ] Access policies and security invariants have owners and test criteria.
- [ ] AuthN, AuthZ, policy decision, enforcement, and audit are distinguished.
- [ ] Inventory of permissions, effective permissions, and grant paths exists.
- [ ] RBAC/ABAC/ReBAC or combined models are accurately documented against reality.
- [ ] API/worker/batch/storage/download paths have suitable coverage or documented evidence gaps.
- [ ] Least privilege, deny by default, complete mediation, and segregation of duties are verified.
- [ ] Tests cover function-, object-, tenant-, property-, and workflow-level authorization.
- [ ] Tests cover positive, negative, boundary, policy failure, revocation, and side effects.
- [ ] Methods verify JML, periodic reviews, break-glass, and vendor access.
- [ ] Non-human identities have owners, purposes, scopes, secret lifecycles, and tests.
- [ ] Test evidence includes exact build/config/deployment mapping, expected/actual, and period.
- [ ] Design, implementation, and operating effectiveness evidence aligns with risk.
- [ ] Logs/audits and telemetry health checks exist without leaking sensitive data.
- [ ] Evidence has clear provenance, scope, integrity, freshness, and sampling methods.
- [ ] Assessments distinguish Pass, Fail, Insufficient evidence, and N/A.
- [ ] Findings have owners, impact, remediation, retesting, and residual risk decisions.
- [ ] Exceptions/acceptances have authority, conditions, and do not mask control failures.
- [ ] Triggers exist to reassess after changes to permissions, APIs, tenants, vendors, or incidents.
- [ ] Reports to risk owners state scope, period, limitations, and unproven risks.

## 24. Key takeaways

- **Access control assurance is the process of generating verifiable evidence that access policies are genuinely enforced properly**, not merely the existence of MFA, roles, or IAM tools.
- **Authentication verifies the subject; authorization decides rights on the exact action and object.** Being signed in does not imply permission to read all data.
- **All access paths** must be checked, from frontend/APIs to queues/workers, data stores, object storage, admin paths, and vendor integrations.
- Access control must be viewed across the **identity lifecycle**, effective permissions, permission state, sessions/caches, and service/workload identities.
- A credible claim needs **objectives, scope, period, criteria, tests, and evidence**, while stating unverified paths.
- **Design**, **implementation**, and **operating effectiveness** are three distinct layers; a configuration snapshot or passing test does not automatically prove period-wide effectiveness.
- **Control failure** and **evidence gap** differ; neither may be reported as Pass without basis.
- Findings, remediation/retesting, and residual risk must bind to **owners and authorized decisions**, never using risk acceptance to cover deviations.
- A mature assurance program establishes the loop **risk → requirement → control → tests/evidence → assessment → decision → monitoring/reassessment** as the system evolves and operates.
