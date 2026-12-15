# Integrated Practice: Writing Authorization Requirements

## 1. Objectives and Deliverables

**Authorization** determines whether a principal is permitted to perform an action on a resource in a specific context. Successful login establishes only part of identity information; the system must still decide permissions for every protected action.

This practice exercise requires turning business goals and threat scenarios into an implementable, measurable, and verifiable set of authorization requirements. The focus is on clearly stating allow conditions, deny conditions, authoritative sources of truth, and decision evaluation timing.

Required deliverables:

1. Scope, assumptions, and list of undecided business questions.
2. Model of principals, resources, actions, and context.
3. Permission matrix with conditions by organization, relationship, and state.
4. Requirement set with IDs, risk sources, scope, and acceptance criteria.
5. Valid, denied, time-boundary, permission-change, and dependency-failure cases.
6. Traceability from risks to requirements, enforcement points, and verification evidence.

Learners should draft an initial version before reading the sample requirements. The rules and numbers below are chosen assumptions for the exercise, not a mandatory permission model or thresholds for every system.

## 2. Problem Statement: Multi-Organization Learning Platform

### 2.1. Business Context

The platform serves multiple independent organizations. Each organization has cohorts, learners, and instructors. One person may belong to multiple organizations with different roles. A role in organization A does not confer corresponding permissions in B.

System capabilities:

- Learners view their own learning progress within organizations where they hold active membership.
- Instructors view learner progress in cohorts where they hold an active assignment.
- Organization administrators view progress within the organization and manage certain permitted roles.
- Instructors and administrators generate reports within the data scope they are permitted to export.
- Workers process export jobs and write files; a content-delivery point returns results to users.
- Support staff may be granted temporary read access to a cohort under separate approval.

### 2.2. Finalized Decisions for the Exercise

| Item | Rule used in the exercise |
| --- | --- |
| Membership | Permissions rely on active membership in the right organization, except for separately granted support paths |
| Instructor | Read and export progress only for cohorts currently assigned within the right organization |
| Organization admin | Read and export progress within the organization; role-management API may assign only `instructor` or `learner` |
| Learner | Read own progress record only; cannot export group reports |
| Support | Read progress only for the cohort specified in the grant; cannot export or modify roles via that grant |
| Support approval | Approved by an administrator of the target organization; approver principal must differ from requester and grantee |
| Support duration | Maximum 30 minutes; valid when `startsAt <= now < expiresAt` |
| Export reports | Only the original requester, while still holding sufficient export permissions for the report scope, may view status and download |
| Active revocation | Effective for new requests within at most 60 seconds from when the change is recorded at the permission source |
| Natural expiration | Disallow using a grant starting right at `expiresAt`; do not add 60 seconds to this duration |
| Progress data fields | Only `learnerId`, `displayName`, `cohortId`, `progressPercent` within the permitted record scope |
| Changing higher admin roles | Outside the functionality being designed; must not open a path to assign such roles via the general API |

Fields such as internal notes, support metadata, and authentication data are not part of the progress API data. Permission to read a record does not automatically grant permission to read every field of related profiles.

### 2.3. Scope to Examine

Scope covers read, list, and search APIs, export job creation, workers, status viewing, file download, role changes, and support grants. If an administrative path or direct download provides the same data, it must also be included in the evaluation.

This exercise does not redesign the entire authentication system. However, requirements must state which identity data is verified and must not treat caller-asserted data as the final basis for permissions.

## 3. Identifying Risks Before Writing Rules

| Risk | Abuse scenario | Protection goal |
| --- | --- | --- |
| R-AZ-01 | User in A references a cohort, learner, or report of B | Maintain organization boundaries at every data-serving point |
| R-AZ-02 | Instructor changes cohort ID to read an unassigned cohort | Check relationship to the resource, not just role name |
| R-AZ-03 | User modifies role or organization fields in a request | Prevent self-privilege-escalation and unauthorized security-attribute assignment |
| R-AZ-04 | Old jobs or URLs continue serving data after permission loss | Respect permission changes within finalized limits |
| R-AZ-05 | Support staff use a grant outside the cohort or after expiration | Constrain purpose, resource, action, and time |
| R-AZ-06 | Worker uses broad technical permissions to execute an invalid request | Separate service privileges from delegated business permissions |
| R-AZ-07 | Lists, caches, or secondary APIs return out-of-scope records or fields | Enforce permissions consistently across read paths and derived data |
| R-AZ-08 | Cannot identify who granted permissions or downloaded data | Preserve sufficient trail for investigation and targeted revocation |
| R-AZ-09 | Restoring old configurations reactivates revoked permissions | Restore service while respecting current permission state |

One requirement may address multiple risks, and one risk often requires multiple requirements. Do not force tables into a one-to-one mapping if doing so omits important parts of the flow.

## 4. Modeling Decisions: Principal, Resource, Action, Context

### 4.1. Four Elements to Clarify

| Element | Examples | Authoritative source to trust |
| --- | --- | --- |
| Principal | User, support staff, worker identity | Verified identity and managed membership relationships |
| Resource | Progress record, cohort, job, report file, grant | System-managed ownership and resource links |
| Action | `progress.read`, `export.create`, `export.download`, `role.assign` | Action determined by the handler, not caller-selected to evade policy |
| Context | Timestamp, assignment relation, active grant, permission state | Authoritative permission source, time source, and state |

Role names are an input, not the entire decision. `instructor` grants access only on cohorts with an active assignment relationship. `tenant_admin` has rights only within the corresponding organization and within the permitted action set.

### 4.2. A General Rule for Reading Progress

```text
Allow progress.read when:
  - Identity is valid; and
  - Resource is resolved via system-managed relationships; and
  - At least one policy-permitted authorization path exists:
      + Learner has active membership and reads own progress;
      + Instructor has active membership, role, and cohort assignment;
      + Admin has active role in the right organization;
      + Support staff has an active grant for the right cohort and action;
  - No mandatory deny condition applies.

If no valid allow path is established: deny.
```

This is a logical description, not a complete implementation. Concrete rules must cover state, data fields, and timing of permission changes. When multiple authorization paths exist, expiration of one grant does not automatically remove another independent valid right; the system must accurately evaluate the active permission set.

### 4.3. Do Not Trust Organization IDs in Requests Alone

A path containing `tenantId=A` does not prove the referenced resource belongs to A. The owning organization must be resolved or bound from system data, then the principal checked against that organization.

Role, owner, requester, or grant fields sent in the request body must also not self-create permissions. If modifying an attribute is allowed, a dedicated action and policy are required for that change.

## 5. Permission Matrix and Accompanying Conditions

### 5.1. Business Matrix

| Action | Learner | Instructor | Organization admin | Support staff |
| --- | --- | --- | --- | --- |
| Read individual progress | Self only within organization with active membership | Learners in assigned cohorts | Within managed organization | Within cohort with active read grant |
| Read cohort progress list | No | Currently assigned cohorts | Cohorts in managed organization | Exact granted cohort |
| Create export report | No | Within assigned cohort scope | Within managed organization | Not granted via support grant |
| View status or download report | Not in exercise scope | Self-requested reports while still holding permissions for that scope | Self-requested reports while still holding permissions for that scope | Not granted via support grant |
| Assign roles via general API | No | No | Assign permitted roles to members of the right organization | Not granted via support grant |
| Approve support grant | No | No | Right organization, different from requester and grantee | Not granted via support grant |

Cells describe only the corresponding authorization path. If a person simultaneously holds multiple roles, evaluate every valid path; do not rely on an arbitrary "primary role" label to drop or grant access.

### 5.2. Service Accounts Have a Separate Matrix

The worker needs to read/write data to run valid jobs. It is not a user permitted to export arbitrary data at will. Requirements must bind jobs to the initiator, organization, data scope, and required permission state.

Worker identity, technical permissions, and delegated business permissions must be documented separately. Do not use a "service = allow all" column to settle all internal calls.

### 5.3. Matrices Do Not Replace Specifications

A cell saying "instructors may export assigned cohorts" still lacks evaluation timing, behavior when losing assignment, rules for old reports, and permission-source failure cases. Those parts must be written in requirements and acceptance criteria.

## 6. Template for Writing an Authorization Requirement

A requirement record should contain:

- Identifier, version, and protection goal.
- Business origin, assumptions, and related risks.
- Principal, action, resource, and data scope.
- Allow conditions and mandatory deny conditions.
- Authoritative information source and evaluation timing.
- Behavior when data is missing, dependencies fail, or state changes.
- Acceptance criteria, verification method, and evidence to retain.

A sentence pattern you can use:

> When [principal] requests [action] on [resource], [enforcement point] must verify [conditions] from [source], at [timing]. If conditions are not met, it must [denial outcome and allowed side effects]. Verify by [test cases or review].

| Unclear statement | Issue | How to clarify |
| --- | --- | --- |
| Only authorized users may access | Fails to define permission, resource, or timing | State specific relationships and conditions |
| Admins can do everything | Lacks organization, action, and data boundaries | List permissions by scope and constraints |
| Token with role is sufficient | Ignores current permission source and revocation | Specify validity, source, and permission-change limits |
| Using an authorization library | States an implementation choice only | State behaviors that must be allowed and rejected |
| Hiding buttons blocks access | Fails to protect server-side invocation paths | Test at APIs and data-serving points |

## 7. Sample Requirement Set for Comparison

### AZ-01 — Allow Only per Defined Policy

Every in-scope action must be evaluated against an identified, versioned policy. Allow only when a valid authorization path is established and all mandatory conditions of that path are met. States lacking an allow rule or yielding an indeterminate decision must be denied per the error contract.

Criteria: undeclared actions, principals missing required attributes, and decision-retrieval failures do not result in default allow. Valid permissions per the matrix still work when conditions are met.

### AZ-02 — Maintain Organization Boundaries and Resource Relationships

The API, worker, and content-delivery point must determine the resource's owning organization from system-managed relationships and check corresponding permissions. A principal's role in another organization must not serve as permission for the target resource.

Criteria: swapping organization, cohort, learner, job, or file IDs does not permit out-of-scope access. Must test with real existing out-of-scope resources, not solely non-existent IDs.

### AZ-03 — Constrain Records by Business Relationships

Reading progress must follow finalized relationships: learners read themselves; instructors read assigned cohorts; admins read within their organization; support reads the exact granted cohort. Lists, search, aggregations, and pagination must preserve the same record scope.

Criteria: no out-of-scope records in results, counts, or aggregated data not permitted for disclosure by the contract. Changing pages or filters creates no permission bypass.

### AZ-04 — Restrict Returned Data Fields

In-scope progress and report read paths may return only the finalized field set for the function. Record-level access must not expose internal notes, support metadata, or authentication data via field selection, nested objects, or error messages.

Criteria: valid responses match the exact field set; field-expansion requests do not return out-of-contract data. Data served from caches or exported reports must also satisfy corresponding limits.

### AZ-05 — Control Role Changes

The role-assignment API allows only active admins of the target organization to assign `instructor` or `learner` to members of that organization. Caller-submitted fields must not change owning organization or open assignment of higher admin roles.

For bulk operations in this exercise, every change must be permission-checked; if one item is unauthorized, the entire operation is rejected and no roles change. Denial events per audit requirements may still be recorded.

Criteria: self-modifying roles via profile APIs, adding out-of-contract fields, assigning for another organization, and mixing valid items with unauthorized items create no unauthorized changes.

### AZ-06 — Scoped and Time-Bounded Support Grants

Support grants must specify grantee, organization, cohort, read action, business justification, approver, and validity interval. The approver must be an active admin of the target organization and differ from both the requester and the grantee. Duration must not exceed 30 minutes.

Disallow using the grant before `startsAt` or starting right at `expiresAt`. Grants do not confer export, role-change, or grant-approval rights. When mandatory conditions cannot be verified, do not grant access via that grant.

Criteria: self-approval, wrong cohort, wrong action, missing approval, duration over limit, and usage at expiration boundaries produce rule-compliant outcomes. If a user holds another independent right, tests must separate paths so results are not conflated.

### AZ-07 — Denials Create No Unauthorized Business Side Effects

Rejected requests must not create export jobs, issue download paths, alter permissions, or return out-of-scope data. Responses and side effects must follow the contract without containing sensitive content of out-of-scope resources.

Decision auditing and specified protective side effects are intentional exceptions to creating no business side effects. Do not write a blanket prohibition against all data changes that would treat logging a denial as an error.

### AZ-08 — Permission Checks for Asynchronous Jobs

Export jobs must be bound to the requester, organization, data scope, and action verified at the API. Before reading data, the worker must evaluate execution conditions against the authoritative permission source and finalized permission-change limits; worker technical permissions do not substitute for the requester's business permissions.

Before publishing results, publication conditions must be confirmed per specification. Disqualified jobs must transition to the appropriate state and leave no unauthorized downloadable files.

Criteria: hold a job in the queue, revoke permissions or assignments, then let processing resume; results must honor timing rules and revocation limits. Messages with altered organization or scope cannot use worker privileges to read other data.

### AZ-09 — View and Download Permissions for Reports

Only the system-recorded initiator, while still holding sufficient export permissions for the report scope, may view status and download in this exercise. Knowing a job ID, holding the same role, or belonging to the same organization is insufficient to read reports requested by others.

All content-delivery paths must enforce corresponding conditions, including previously issued paths. If a direct URL cannot meet conditions and revocation limits, the design fails requirements; unpredictable URLs do not count as authorization checks.

### AZ-10 — Effective Timing of Changes and Time Boundaries

Active revocation of membership, assignments, or permissions must take effect for all new in-scope requests within at most 60 seconds from successful recording at the permission source. This limit encompasses propagation, caches, and already-issued access credentials.

Natural grant expiration follows the boundary `now < expiresAt` with no added revocation delay. Behavior for open streams must be specified separately if needed; permission changes cannot reclaim already-downloaded data.

Criteria: measure from the true source to every enforcement point. Before the revocation deadline, early rejection is permitted; from the deadline onward, unpermitted paths must be rejected. For grant expiration, test before, at, and after the boundary at the chosen resolution.

### AZ-11 — Audit Sensitive Decisions

Role changes, grant issuance or revocation, full-cohort progress reads, report creation, and content delivery must record allow/deny decisions, initiating principal, executing identity if different, organization, resource, action, policy version, outcome, timestamp, and appropriate correlation ID.

In this exercise, successful operations in that group may publish data or finalize changes only after required events are durably written to the designed audit channel. If writing fails, reject the operation and raise operational signals per the agreed channel. Do not write tokens, secrets, or progress contents into events.

Criteria: test success, denial, background-job, and audit-channel-failure paths. Decision chains can be traced without prohibited data in logs.

### AZ-12 — Isolate Decisions and Data in Caches

Caches must not reuse decisions or data across different principals, organizations, resources, actions, or permission states in a way that expands access. Designs must account for every decision-affecting attribute, permission or policy version, and grant lifetime.

Criteria: warm the cache with an authorized principal, then access with an unauthorized principal; changing organization, resource, relationship, or state leaks no data. Caches must remain compatible with AZ-10 and behavior when permissions cannot be verified.

### AZ-13 — Recovery Does Not Reactivate Old Permissions

Before reopening data-serving functions after recovery, the system must reconcile permission state, grants, and access paths against the current authoritative source designed for that scenario. Permissions in an old backup must not suffice to continue allowing access.

Criteria: restore a backup created before a permission was revoked or expired; old permissions must not reactivate against current conditions. If permissions cannot be verified, deny the corresponding data-serving path.

## 8. Checking Requirements Across Synchronous and Asynchronous Flows

```mermaid
flowchart LR
    U[User] --> A[API resolves resource and authorization decision]
    A --> Q[Queue with bound job context]
    Q --> W[Worker evaluates execution conditions]
    W --> S[Unpublished results store]
    S --> P[Check publication conditions]
    U --> G[Status view and content-delivery point]
    G --> P
    A --> R[Authoritative permission source]
    W --> R
    P --> R
    G --> R
```

The diagram shows where evaluation is needed; it does not require every call to query the exact same service directly. Alternative mechanisms may be used if semantics, latency, and failure behavior are proven to satisfy the requirements.

A single check at job creation does not cover all subsequent states. Permissions may change while a job is queued, after the file is created, or before the user downloads. Evaluate at the right moments instead of assuming initial state stays valid forever.

When delegating business permissions across services, retain the initiator and delegated scope. Do not allow a broadly privileged service to become a path for executing out-of-scope caller requests.

## 9. Writing Acceptance Criteria and Test Cases

### 9.1. Core Test Catalog

| Test case | Condition | Result to prove |
| --- | --- | --- |
| TC-AZ-01 | Learner reads own progress then switches to another person | Valid path works, unauthorized path denied |
| TC-AZ-02 | Instructor reads assigned cohort and another cohort in same org | Role does not expand to all cohorts |
| TC-AZ-03 | User with role in A references real resource of B | No cross-organization traversal via ID swapping |
| TC-AZ-04 | Request list, next page, and nested out-of-contract fields | No out-of-scope records, fields, or aggregations leaked |
| TC-AZ-05 | Assign out-of-list role or edit security attributes via profile API | No unauthorized privilege escalation or scope shift |
| TC-AZ-06 | Bulk operation with one unauthorized item | No partial role changes, appropriate audit recorded |
| TC-AZ-07 | Grant for wrong cohort, self-approved, over duration, or expired | No access granted via invalid grant |
| TC-AZ-08 | Revocation while job is queued or before publication | Worker and publication point honor current conditions |
| TC-AZ-09 | Another user in same organization uses report ID | Cannot read status or download unless initiator per exercise rules |
| TC-AZ-10 | Download via old path at and after revocation deadline | All in-scope paths reject within limit |
| TC-AZ-11 | Warm cache with authorized user then switch principal or org | No stale decision or data reuse |
| TC-AZ-12 | Permission source or audit channel fails | Proper failure behavior, no unintended resources created |
| TC-AZ-13 | Restore old permission state | Does not revive revoked permissions or expired grants |

### 9.2. Example Denial Case on an Existing Resource

```text
Given:
  - Instructor U belongs to organization A.
  - U is assigned to cohort C1, not assigned to C2.
  - C2 exists in A and has learners with progress data.

When:
  - U directly calls the API to read C2's progress.

Then:
  - Do not return C2 progress data or sensitive fields in errors.
  - Do not create unintended jobs or download paths.
  - Record denial decision if within audit scope.
  - U can still read C1 via the valid path.
```

Testing only a non-existent cohort may fail due to lookup failure rather than proving the authorization policy works.

### 9.3. Examples of Time Boundaries and State Changes

For grants, use a controllable clock to test right before, at, and after `expiresAt` at the contract's resolution. Do not rely on sleeps to try hitting a boundary in unit tests.

For revocation, track source recording timestamp and enforcement-point observation timestamps separately. If the requirement is 60 seconds max, an average result or one fast run does not prove all paths pass. Combine latency-bounding design, configuration, and relevant failure cases.

For background jobs, control ordering: create the job, hold the worker at a synchronization point, change permissions, then resume after the effective deadline under test. Observe temporary files, publication status, and download paths—not just the job-creation API response.

## 10. Tracing from Risks to Architecture and Evidence

A concise matrix for the exercise can be:

| Risk | Primary requirements | Enforcement points | Expected evidence |
| --- | --- | --- | --- |
| R-AZ-01, R-AZ-02 | AZ-02, AZ-03 | Read API, data queries, worker, and download point | Cross-scope resource tests and data-path reviews |
| R-AZ-03 | AZ-05, AZ-07 | Role-change API, profile update, bulk operations | Out-of-scope field and transaction-atomicity tests |
| R-AZ-04, R-AZ-06 | AZ-08, AZ-09, AZ-10 | Queue, worker, cache, and content-delivery point | Permission changes across states, measuring revocation effect |
| R-AZ-05 | AZ-06, AZ-10 | Grant issuance, approval, and usage | Scope, self-approval, and time-boundary tests |
| R-AZ-07 | AZ-03, AZ-04, AZ-12 | List, search, export, and cache | Record, field, pagination, and cache-isolation tests |
| R-AZ-08 | AZ-11 | Decision points and audit channel | Tracing success, denial, and failure events |
| R-AZ-09 | AZ-13 | Recovery procedure, permission source, and reopening | Drills restoring old permissions and verifying current permissions |

AZ-01 is an overarching decision principle. In a real matrix, add versions, owners, and links to detailed content rather than keeping object names only.

A test name in a table does not prove execution. Evidence must identify build, configuration, data, environment, timestamp, outcome, and uncovered scope. If only the API is tested without the worker, the overall requirement status cannot be reported as fully verified.

## 11. Questions to Resolve When Expanding the Problem

Exercise decisions may differ from real business needs. When changing decisions, update the related requirements and criteria instead of silently adding an allow branch in code.

| Extension question | Impact to evaluate |
| --- | --- |
| Can admins download reports created by others? | Modify AZ-09, shared data, audit, and unauthorized cases |
| Can instructors who lose assignment still read historical data? | Define historical relationship, data scope, and revocation effect |
| Does support need data export during emergencies? | Dedicated grant, authority, limits, data, and testing |
| How do permissions combine if one person holds multiple roles or grants? | Union rules, mandatory deny conditions, and permission source |
| Are there cross-organization admin permissions? | Separate permission path with clear scope, not inferred from local roles |
| Can bulk operations succeed partially? | Response contract, transactions, audit, and non-disclosable data |
| When the permission source is unavailable, which functions continue? | Cached-data limits, risks, and per-function failure behavior |
| Must active file transfers be aborted if permissions change? | Open-stream commitments, timing, and intervention capabilities |

If answers are missing, record assumptions and decision-makers. Do not report a requirement ready when missing parts could alter core allow conditions.

When changing architecture or permission models, re-evaluate related authentication, data, audit, operations, and recovery. Swapping an authorization library does not fix missing requirements or unguarded execution paths.

## 12. Submission Self-Evaluation Criteria

An illustrative rubric includes:

| Criterion group | Max points | Signs of a strong submission |
| --- | --- | --- |
| Scope and model | 20 | Complete principals, resources, actions, context, and trusted sources |
| Permission matrix | 20 | Conditions by organization, relationship, field, and state |
| Requirement quality | 25 | Specific, consistent, failure behaviors, and measurable limits |
| Criteria and testing | 20 | Covers valid, deny, timing, background jobs, and caches |
| Traceability | 10 | Connects risks, requirements, design, and evidence |
| Unknowns and residual risk | 5 | Discloses assumptions, missing decisions, and conclusion limits |

Total points do not override mandatory conditions. A submission allowing cross-organization access or letting workers serve any request using service privileges still has core flaws requiring correction regardless of extensive tables and tests.

Self-check with these questions: do developers know where to block, can testers determine pass/fail at boundaries, and do business owners understand the scope of granted permissions?

## 13. Common Mistakes in Authorization Requirements

| Symptom | What is missed | How to fix |
| --- | --- | --- |
| Listing roles only | Relationships to organizations, resources, and state | Write full conditions for each action |
| Trusting tenant in URL path | Resource may actually belong to another organization | Use system-managed ownership relationships |
| Valid token means allow | Token does not confer every business permission | Verify action and resource scope |
| Admin bypasses all checks | Organization boundaries and permissions opened too wide | Scope permissions by action and boundary |
| Blocking detail reads only | Lists, search, aggregations, or exports may still leak data | Cover all read paths and derived data |
| Checking permissions only at job creation | Permissions may change before reading or publishing | Specify re-evaluation timing and change effect |
| Treating URL knowledge as sufficient permission | Old download paths may continue serving content | Enforce permission conditions at all data-serving points |
| Adding cache time onto expired grants | Weakens finalized time boundaries | Separate natural expiration from active revocation delay |
| Properly rejecting yet still creating files | Unauthorized business side effects occur | Check state, resources, and clean up temporary data |
| Caching by resource without principal | Wrongly reuses results for another user | Isolate by all decision-affecting attributes |
| Audit contains tokens or report content | Creates extra secret and data exposure paths | Record only needed metadata with access controls |
| Restoring old config and opening immediately | May reactivate revoked permissions | Reconcile against current source and drill this case |

## 14. Practice Steps and Handover Conditions

### 14.1. Practice Steps

1. Summarize scope and transcribe business decisions into an identified list.
2. List principals, resources, actions, attributes, and required relationships.
3. Write the permission matrix, then test same-role cases across different organizations or relationships.
4. List abuse scenarios and check that every critical path has handling requirements.
5. Write the requirement set before selecting libraries or component layout.
6. For each requirement, write at least one valid path and one appropriate deny condition; add boundaries and states where needed.
7. Review the entire flow: API, worker, cache, publication, download, audit, and recovery.
8. Build traceability, assign owners to open assumptions, and plan evidence collection.
9. Compare against the sample set, explaining any differing choices via clear business decisions.

The exercise does not require implementing a real system. If doing an optional hands-on implementation, use test data and test identities in a permitted environment; implementation results must be evaluated against the finalized requirements.

### 14.2. Handover Checkpoints

- Verified identity is distinguished from action permissions.
- Roles are always scoped; resource owning organization comes from an authoritative source.
- Learner, instructor, admin, and support relationships are clearly expressed.
- Record, field, list, and derived-data limits exist.
- Role and security-attribute changes have dedicated policies preventing self-escalation.
- Grants specify approver, scope, action, and time boundaries.
- Workers do not use technical privileges in place of requester business permissions.
- Stale jobs, old URLs, caches, and permission changes are handled consistently.
- Denials create no resources or out-of-contract disclosures.
- Audit is sufficient for investigation and contains no secrets or prohibited data.
- Recovery does not revive old permissions outside current conditions.
- Requirements have criteria, test cases, traceability, and disclosed unknowns.

A good authorization requirement set states who may do what, on which data, under which conditions, and at which time. A complete submission enables implementing valid paths correctly, blocking unauthorized paths reliably, and gathering sufficient scoped evidence to verify both.
