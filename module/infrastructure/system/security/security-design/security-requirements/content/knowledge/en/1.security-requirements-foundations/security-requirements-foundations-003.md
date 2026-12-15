# Functional and Non-Functional Requirements

## 1. Why Distinguish the Two Requirement Types?

A system with a login screen does not necessarily protect accounts. An API that returns results very quickly does not necessarily prevent users from reading someone else’s data. When specifying security, two questions must be answered simultaneously:

- What behavior must the system perform to protect assets?
- What quality, scale, and assurance level must that behavior achieve under specific operating conditions?

**Functional requirements** describe behaviors or capabilities the system must provide: verifying identity, checking permissions, masking data fields, generating audit events, or revoking sessions.

**Non-functional requirements** describe quality attributes and constraints applying to the system or its behavior: response time, processing capacity, recoverability, observability, deployment conditions, and assurance levels to demonstrate.

In security, this boundary can overlap. “Only the owner may read an invoice” expresses a security property while also being specifiable as a concrete authorization behavior. Therefore, one should not treat all of security as one generic non-functional item named “the system must be secure.”

In this lesson, we use the convention:

- Label **FR** for protective behaviors with observable inputs, decisions, or side effects.
- Label **NFR** for qualities, limits, or constraints applying to that behavior.
- If a statement contains multiple ideas, split it into linked requirements instead of forcing the entire statement under one label.

The goal of classification is to clarify design responsibilities and sign-off evidence. Category names do not replace requirement content.

## 2. Running Context: Invoice Management Service

Suppose a service allows multiple organizations to manage invoices together. Each organization is a **tenant**, meaning a separate data and access-control scope.

The main entities include:

| Entity | Meaning in the example |
| --- | --- |
| Regular user | Reads invoices within their granted scope |
| Approver | Approves invoices when holding the corresponding permission |
| Tenant administrator | Manages members within their own tenant |
| Invoice service | Verifies identity, permissions, and executes business logic |
| Data store | Stores invoices, account info, and permission policies |
| Audit system | Records actions requiring traceability |
| Backups | Supports restoring defined data and configuration |

Assets to protect include invoice contents, personal data on invoices, approval permissions, and action history.

Initial risks include:

| ID | Threat scenario | Consequence to prevent or reduce |
| --- | --- | --- |
| R-01 | Attacker uses exposed credentials | Acting under the victim’s identity |
| R-02 | User alters invoice ID or tenant ID in a request | Reading or modifying invoices outside permission scope |
| R-03 | User with revoked permission continues using an old session or stale permission data | Approving invoices after revocation time |
| R-04 | Software defect writes sensitive info into logs | Data exposure via observability systems |
| R-05 | Authorization check service experiences an outage | Bypassing checks or disrupting business operations |
| R-06 | Data or configuration is lost or corrupted | Unable to restore business operations safely |

This list sets the context for writing requirements. It is not yet a complete requirement set: each risk still must be translated into protective behaviors, acceptance limits, and verification methods.

**All numbers in this lesson are illustrative assumptions.** When applying them, the development team and business owners must select thresholds based on risk level, actual load, cost, and operational capability. Do not copy example thresholds as a blanket policy for every system.

## 3. Identifying Functional Requirements

### 3.1. Signs of a Functional Requirement

A functional requirement typically answers:

1. Who or which component initiates the behavior?
2. When does the behavior occur?
3. What must the system check or perform?
4. What are the allowed and denied outcomes?
5. Which data or state is modified?
6. Are error cases allowed to produce partial side effects?

For example, “have authorization” is too brief for sign-off. It can be made concrete as:

> **FR-AUTHZ-01:** For every request to read invoice details via the API, the service must verify that the authenticated identity has read permission for the target invoice within the invoice’s tenant. If permission is absent or cannot be determined, the service must deny the request and must not return invoice contents.

This requirement specifies the target resource, allow condition, deny condition, and observable outcome. However, it does not yet define permission check latency, permission data scale, or effective time after revocation. Those belong to related requirements.

### 3.2. Common Security Behaviors

| Area | Example functional requirement | Additional details to specify |
| --- | --- | --- |
| Authentication | Create a login session only after completing mandatory authentication steps | Which accounts require additional verification, failure handling |
| Authorization | Check permission against the exact resource and operation before execution | Tenant, business state, revoked permissions |
| Data protection | Exclude payment account fields from exports for read-only roles | Field list, export formats, allowed viewer scope |
| Session management | Invalidate session after logout | Current session or all sessions, impact on issued tokens |
| Auditing | Record permission changes and invoice approvals | Mandatory fields, write point, log read permissions |
| Recovery | Restore data from a selected backup point into a recovery environment | Data scope, consistency verification, handling permissions and keys |

The rows in the table are directions for writing requirements, not complete specifications by themselves. For instance, “record events” still requires defining which events, when recording is considered successful, and how to behave if the event receiver is unavailable.

### 3.3. Specifying Both Allowed and Denied Behavior

Security requires verifying both valid paths and prohibited paths.

For an invoice approval operation, specify at least:

- Authorized identity, in the right tenant, and eligible invoice: approved.
- Logged-in identity without permission: denied.
- Identity from another tenant: denied, even if the exact invoice ID is known.
- No valid identity: operation must not be executed.
- Permission cannot be determined due to dependency failure: denied per the chosen policy.
- Denied request: invoice state is not updated and no payment or approval notification is triggered.

The clause “no business side effects occur” must be verified across both stored data and asynchronous jobs. Seeing only an HTTP error code is not enough to prove an operation was completely blocked.

## 4. Identifying Non-Functional Requirements

### 4.1. Quality Must Be Tied to Behavior and Context

Statements such as “fast login,” “complete logs,” or “high recoverability” set no boundary for pass or fail.

A verifiable non-functional requirement typically needs:

> **Measured object + attribute + threshold + load/environment conditions + observation window + measurement method.**

For example:

> **NFR-AUTHZ-01:** In the described performance test environment, at 200 invoice read requests per second for 30 minutes, the latency of the authorization evaluation step in the invoice service must have a p95 of no more than 50 ms. The measurement includes dependency call time and queuing within this step; every request must yield the correct authorization decision against the test dataset.

Here, **p95** is the 95th percentile of observed latencies: roughly 95% of samples do not exceed that value. p95 is not the maximum time, nor does it mean 95% of decisions may be right or wrong. Authorization correctness must be evaluated separately.

To make measurements repeatable, the test plan must also describe machine resources, network configuration, tenant count, record count, ratio of allowed/denied requests, cache state, and sample collection method.

### 4.2. Security-Related Non-Functional Categories

| Category | Question to answer | Example statement needing concretization |
| --- | --- | --- |
| Performance | How long does a protective measure take under defined conditions? | Authorization check latency under selected load |
| Capacity / throughput | At what scale does the system maintain protective properties? | Number of requests, sessions, or events handled over a period |
| Availability | At what service level can legitimate users use the function? | Proportion of valid requests handled successfully within the measurement window |
| Recoverability | How fast can recovery occur, and what maximum data loss is accepted? | RTO, RPO, and post-recovery verification conditions |
| Observability | Are there sufficient evidence and timely alerts to detect incidents? | Latency for audit events to become queryable in the audit store |
| Maintainability | How are policy changes or protective component updates applied? | Change rollout time and allowable disruption scope |
| Technical or operational constraint | Which mandatory decisions must the system follow? | Only designated services have permission to use decryption keys |

Not every case is classified identically. For example, log retention duration may be managed as a data constraint; deleting expired logs is a functional behavior. Both parts can be separated so each has clear verification criteria.

### 4.3. Do Not Forget the Denominator and Failure Cases

A “99.9% success” requirement is incomplete without defining:

- Success of which behavior?
- Which requests belong in the denominator?
- Measured per month, per day, or per test run?
- How are dependency errors, timeouts, and retries counted?
- What are the measurement source and aggregation rules?

For instance, API availability may be calculated over valid requests eligible for service. Requests denied properly by policy must be reported separately—neither mixed in as operational errors nor used to inflate the success rate.

For authorization decision timing measurements, timeouts and errors must be recorded per published rules. Slow or failed cases must not be silently dropped to meet a p95 threshold.

## 5. Separating Objectives, Requirements, Solutions, and Evidence

These four concepts are related but do not substitute for one another:

| Information layer | Question | Example in the invoice service |
| --- | --- | --- |
| Objective | What do we want to protect? | Keep invoice confidentiality across tenants |
| Requirement | Which behavior or property must the system exhibit? | Return an invoice only when the identity has read permission within the invoice’s tenant |
| Design decision | Which mechanism is chosen to meet the requirement? | Enforce permission checks in the service and scope data queries by tenant |
| Evidence | Based on what do we conclude compliance? | Cross-tenant API tests, query inspection, and observation results |

“Use tokens,” “add a gateway,” or “encrypt data” are mechanism choices lacking context. They do not state which asset the system protects, against which scenario, or how it is accepted.

A mechanism can become a binding requirement when there is a mandatory reason, such as integrating with the organization’s identity management system. In that case, document the rationale and scope of application; do not infer that merely using that mechanism satisfies all security requirements.

### 5.1. Conversion Chain from Risk to Testing

You can build a traceability chain:

**Asset → threat scenario → consequence → requirement → design → verification evidence.**

Example for R-02:

1. **Asset:** invoice contents of tenant B.
2. **Scenario:** a tenant A user alters the invoice ID in an API request.
3. **Consequence:** the service returns tenant B data to the tenant A user.
4. **Functional requirement:** check permission on the target invoice and deny out-of-scope access.
5. **Non-functional requirement:** the check must meet the latency budget at defined load while preserving correct decisions.
6. **Design:** extract identity from the authenticated context; match the resource’s tenant; enforce authorization server-side.
7. **Evidence:** send valid and cross-tenant requests directly to the API, inspecting responses, returned data, and system side effects.

Hiding a button in the UI only changes user experience. Authorization checks must still be enforced where the operation executes, because the API can be called directly.

### 5.2. A Compact Traceability Table

| Risk | Related requirements | Responsible components | Expected evidence |
| --- | --- | --- | --- |
| R-01: exposed credentials | FR-AUTHN-01: require additional authentication step for approver accounts | Identity service, login flow | Login tests with complete, missing, wrong, and expired steps |
| R-02: cross-tenant access | FR-AUTHZ-01; NFR-AUTHZ-01 | Invoice service, data layer | Resource-level authorization tests and latency measurements under load |
| R-03: stale permissions remain effective | FR-REVOKE-01; NFR-REVOKE-01 | Permission management service and all permission state stores | Reusing an old session before and after revocation |
| R-04: data leaked in logs | FR-LOG-02 | Application, middleware, log collector | Inspecting success, error, and retry paths with dummy data |
| R-05: authorization dependency failure | FR-AUTHZ-02 | Invoice service, authorization evaluator | Inducing timeouts or connection errors; confirming no approval occurs |
| R-06: loss of data or configuration | FR-REC-01; NFR-REC-01 | Data store, backup system, operations | Recovery drill and post-recovery permission verification |

One risk often requires multiple requirements. Conversely, one requirement can help mitigate multiple risks. A traceability table shows what is missing, yet does not by itself prove all threats are covered.

## 6. Set of Verifiable Requirement Examples

The specifications below extend the invoice context. They illustrate how to write requirements clear enough for design and testing, rather than a complete production security policy.

### 6.1. Authentication: Both Mechanism and Completion Conditions

**FR-AUTHN-01 — Additional Authentication for Approver Accounts**

> When an account with approval permission starts a new login session, the service must require completing the registered additional authentication step before issuing a session permitted to perform business actions. A state awaiting additional authentication must not be usable to call approval APIs.

Acceptance criteria:

- Completing all mandatory steps properly yields a session with corresponding permissions.
- Completing only the first step does not permit approving invoices.
- Wrong or expired additional authentication proof does not create a complete session.
- Failure of the additional authentication component does not result in skipping the mandatory step.
- Account recovery flows have their own policy and do not implicitly become an authentication bypass path.

“Support multi-factor authentication” does not explain which accounts must use it, when it is checked, or what state counts as a successful login. Those details determine whether the requirement is verifiable.

### 6.2. Authorization: Right Object, Right State

**FR-AUTHZ-02 — Approve Invoice When Authorization Is Established**

> Before recording an approval decision, the service must determine that the actor has permission to approve the target invoice within the invoice’s tenant and that the invoice is in an approvable state. If these conditions cannot be determined, the service must deny the request; it must not update state and must not trigger business side effects of approval.

The words “before” express ordering and decision consistency requirements. The design must handle cases where permissions or invoice state change while the operation is in flight. Checking only in the UI or checking once at login does not satisfy this condition.

Example acceptance criteria in a precondition – action – outcome structure:

| Precondition | Action | Mandatory outcome |
| --- | --- | --- |
| Authorized, right tenant, invoice pending approval | Send approval request | Record approval per business rules |
| Lacks approval permission | Call API directly | Deny; invoice and business side effects remain unchanged |
| Authorized in tenant A, invoice belongs to tenant B | Swap invoice ID in request | Deny; do not leak invoice B contents |
| Authorization evaluation service times out | Send approval request | Do not approve; return error per API contract |
| Invoice transitioned to a non-approvable state | Send request against stale data | Do not record an invalid decision |

**Fail closed** is the handling rule of denying when authorization cannot be established. It protects resources but can reduce availability. Therefore, clearly describe which operations apply this policy, while designing recovery and monitoring mechanisms to minimize disruption.

### 6.3. Permission Revocation: Behavior and Time Limit Are Two Separate Parts

**FR-REVOKE-01 — Revoke Approval Permission**

> When a valid administrator revokes a member’s approval permission within their tenant, the system must persist the permission change and enforce that change for subsequent approval requests, including when the member uses a session created prior to revocation.

**NFR-REVOKE-01 — Limit How Long Old Permissions Remain Usable**

> Under normal connectivity conditions among components in the deployment scope, a permission revocation change must take effect at all authorization decision points within at most 60 seconds from when the revocation operation is recorded successfully. Every approval request initiated after this mark must be denied unless the permission is re-granted.

Handling of in-flight requests and connectivity loss must also be finalized. In this example:

- A request initiated after the 60-second mark must not rely on the old permission grant to approve.
- When permission state cannot be determined per policy, FR-AUTHZ-02 applies.
- Requests started before revocation require a separate consistency rule if the business requires canceling in-flight operations.

Design decisions may involve cache lifetimes, permission-carrying tokens, sessions, and change propagation mechanisms. A token with a valid signature is not enough to prove the permissions inside remain active.

Evidence must be collected from every point capable of deciding permissions, not only the admin UI. Measurements must define the start timestamp, observation points, and allowable clock skew.

### 6.4. Logging: Capture Events Without Recording Secrets

**FR-LOG-01 — Audit Events for Permission Changes and Approvals**

> The service must generate audit events for permission change operations and for invoice approval allow or deny outcomes. Events must include timestamp, principal identifier, tenant, operation type, appropriate resource identifier, outcome, reason code, and correlation ID.

“Appropriate identifier” must be defined in the log data contract. Do not dump the entire user object or entire invoice contents into the event by default.

**FR-LOG-02 — Exclude Sensitive Data from Logs**

> Logs and events for authentication, permission change, and approval flows must not contain passwords, one-time verification codes, access tokens, refresh tokens, or full invoice contents. This rule applies across success, denial, exception handling, and retry paths.

This is an output-data constraint behavior that can be tested using tagged dummy values in a test environment. It must cover logs produced by middleware, libraries, and error-recording mechanisms as well.

**NFR-LOG-01 — Event Query Latency**

> At 500 audit events per second for 30 minutes with normal connectivity to the audit store, the latency from when the service confirms the event is durably saved for dispatch until the event is queryable in the audit store must have a p95 of no more than 10 seconds.

Meeting a latency threshold does not prove no events were lost. Event IDs must be reconciled between producer and receiver, duplicate handling must be defined, and separate requirements are needed for disconnect intervals.

For critical operations, the contract must state explicitly whether success is returned only after a durable trail is saved, or whether continuation is allowed with an accepted risk. Do not leave this decision to chance based on whether the log collector happens to be up.

### 6.5. Recovery: Restore Both Data and Protection Conditions

**FR-REC-01 — Restore Required Datasets and Configuration**

> The system must provide a procedure to restore invoices, member data, and permission policies from a selected backup into a controlled recovery environment. Before reopening business operations, data consistency, access to required keys, and enforcement of authorization rules must be verified.

Two common concepts:

- **RTO — Recovery Time Objective:** target maximum time to restore defined service capability after an incident within the committed scope.
- **RPO — Recovery Point Objective:** target maximum acceptable data loss, expressed as the time interval back to the recoverable data point.

**NFR-REC-01 — Recovery Targets for Primary Data Store Loss Scenario**

> With the dataset and deployment configuration described in the drill plan, the recovery procedure must bring the service back to the defined service level within at most 60 minutes from the outage start time in the test scenario. The interval from the recoverable data point to the outage time must not exceed 15 minutes.

In this example, RTO is 60 minutes and RPO is 15 minutes. The plan must specify how the data point is determined, verification of transactions around the incident time, recovery resources, and measurement end criteria.

Backing up every 15 minutes does not by itself prove a 15-minute RPO is met: backups can fail, be inconsistent, or fail to restore. Stronger evidence is actual restoration and data reconciliation.

Restoration must also be prevented from resurrecting permissions revoked after the backup timestamp. The procedure must identify the latest source of permission changes, a reconciliation step, and conditions to reopen business operations. If a trusted permission state has not yet been restored, sensitive functions must remain blocked per policy.

## 7. Specification Template for Daily Work

Not every requirement needs a long form. For requirements affecting multiple components or hard to sign off, you can use this structure:

| Field | Content to record |
| --- | --- |
| ID and title | Stable identifier for linking to design and tests |
| Type | Functional, non-functional, or constraint per team convention |
| Risk and objective | Protected asset and related threat scenario |
| Scope | Endpoints, operations, data types, roles, tenants, or components in scope |
| Mandatory statement | Behavior or property to achieve, using “must” for obligations |
| Conditions and assumptions | System state, dependencies, load, and environment |
| Failure cases | Behavior on missing data, timeouts, disconnects, or invalid configuration |
| Acceptance criteria | Observable outcomes, thresholds, and pass criteria |
| Verification method | Testing, measurement, design/config inspection, or drill |
| Ownership and priority | Who clarifies, who implements, who accepts results |
| Links | Related requirements, design decisions, and evidence |

A short template for functional requirements:

~~~text
ID: FR-...
Related risk: R-...
When <actor> performs <operation> on <resource>,
the system must <mandatory behavior> if <allow condition>.
If <deny or error condition>, the system must <outcome>,
and must not <prohibited side effect>.
Evidence: <scenarios and observations to collect>.
~~~

A short template for non-functional requirements:

~~~text
ID: NFR-...
Applies to: FR-... or <specific scope>.
Under <environment, load, dependency state>,
<attribute> of <measured object> must achieve <threshold>
within <observation window>.
Measured from <start milestone> to <end milestone>,
including <components or sample types counted>.
Errors and timeouts are accounted in metrics per <rule>.
Evidence: <required tools, data, and reports>.
~~~

Avoid packing too many independent obligations into one ID. “Encrypt data, fast login, have logs, and good backups” has no unified sign-off criterion. You can keep a high-level requirement and split it into child requirements, each with clear evidence.

## 8. Choosing Verification Methods Based on Requirement Nature

FR/NFR classification helps organize work, but does not rigidly dictate test types. A functional behavior may require architectural inspection; a non-functional property may require running integration tests.

| What must be proven | Appropriate verification method | Limitations to understand |
| --- | --- | --- |
| Cannot read another tenant’s invoice | API tests across an identity, tenant, and resource matrix | Passing a few examples does not prove every endpoint is safe |
| Permission revoked within deadline | Integration tests with timestamps, old sessions, and multiple decision points | Testing one instance can miss caches on other instances |
| Authorization check latency | Load testing with defined dataset and measurement rules | Passing in test does not guarantee passing under all production configs |
| No tokens written to logs | Send identifiable dummy tokens through success and error branches; inspect all log sinks in scope | Searching only application logs can miss proxies or error collectors |
| Deny when authorization dependency fails | Induce controlled timeouts or errors; inspect both data and async side effects | Returning an error code is insufficient if side effects were already persisted |
| Meet recovery targets | Recovery drill from backup and reconciliation of data, permissions, and timings | A successfully created backup does not prove successful restoration |
| Only allowed components use keys | Inspect permission configs, access paths, and test with unauthorized identities | Architecture diagrams do not replace active configuration checks |

A universal requirement such as “every invoice read API must check permissions” should not be signed off with a single test case on a single API. Combine representative tests with evidence of endpoint coverage, control enforcement placement, and bypass prevention mechanisms.

Reports must clearly distinguish:

- **Property to guarantee:** the system’s obligation.
- **Verified scope:** environment, version, scenario set, and tested data.
- **Remaining assumptions:** conditions required for the conclusion to remain valid.

Do not turn an absolute protection requirement within a stated scope into “correct in 99% of cases” just to pass metrics easily. If the requirement is to prevent unauthorized access, every discovered unauthorized access case is a failure of that requirement.

## 9. Resolving Conflicts Between Requirements

### 9.1. Authorization and Latency

Suppose NFR-AUTHZ-01 sets a p95 budget of 50 ms, yet remote authorization evaluation calls are slow.

An approach that fails requirements is skipping permission checks upon timeout so the API still responds fast. That may improve latency metrics while violating FR-AUTHZ-01 or FR-AUTHZ-02.

Design options to evaluate include:

- Optimizing data and processing paths of the authorization evaluation step.
- Using a cache with a staleness limit matching revocation requirements.
- Reducing dependency calls while preserving sufficient permission context.
- Increasing capacity or adjusting architecture.
- Renegotiating the latency budget with the requirement owner if infeasible.

If using a 10-minute cache while NFR-REVOKE-01 requires old permissions to expire within 60 seconds, the design must include additional mechanisms to ensure the 60-second limit. Setting a 10-minute cache TTL alone does not satisfy the requirement.

### 9.2. Auditing and Availability

If every approval operation must have a durable audit trail, an audit receiver outage cannot automatically erase that obligation.

The design team must clarify the durable persistence confirmation point, how business changes link to events, buffering capacity, and behavior when buffers fill. Key questions include:

- Can the business change and the outbound event be recorded in the same consistent unit?
- If the application stops immediately after persisting the business change, can the event still be resent?
- When the system resends, how does the receiver handle duplicate events?
- If trail persistence can no longer be guaranteed, which functions must halt?

The result is concrete requirements on consistency, retention, and failure behavior—not merely adding a sentence “logs must be reliable.”

### 9.3. Recoverability and Revoked Permissions

Fast recovery from an old backup can restore permissions that are no longer valid. Thus, meeting restart time alone is insufficient to conclude the system recovered safely.

Conditions to reopen business operations must include checking permission state, configuration sources, required keys, and security changes made after the backup point. Partial service restoration may be allowed first if that scope is specified and sensitive operations are not reopened before protection conditions are met.

### 9.4. How to Decide When Both Cannot Be Achieved Simultaneously

When conflicts arise, document clearly:

1. Which two or more requirements conflict.
2. Scenarios and evidence showing the conflict occurs.
3. Impact on assets and business if one requirement is relaxed.
4. Design options, costs, and limitations of each option.
5. Authorized owner accepting the risk or revising the requirement.
6. Scope, duration, and review conditions if an exception is granted.

Implementation priority does not mean waiving a protection obligation. An unfulfilled requirement must be recorded as unmet or covered by an approved exception; do not reword it to make it look completed.

## 10. Common Specification Mistakes

| Unclear statement or conclusion | Problem | How to rewrite |
| --- | --- | --- |
| “The system must have good security” | Unknown obligations, scope, and sign-off criteria | Specify resource, identity, operation, and allow conditions |
| “Security is non-functional” | Misses protective behaviors that must be designed | Separate authentication, authorization, auditing, and related quality attributes |
| “Having a token grants access” | Equates authentication with resource-level permission | Check valid identity and permission for the target operation |
| “Administrators can view everything” | Unclear whether system admin or tenant admin | Define roles, tenant scope, and allowed actions |
| “Encrypt all data” | Lacks scope, data states, and key usage permissions | Specify protected data, storage/transit points, and authorized decryptors |
| “Log thoroughly for investigation” | Can lead to collecting secrets and excessive data | Define required events, required fields, and prohibited fields |
| “Revoke permissions immediately” | Lacks measurement milestone or rule for in-flight requests | Set time limit, start point, observation points, and failure policy |
| “API under 100 ms” | Unclear percentile, load, errors, or measurement points | Specify percentile or max limit, environment, and statistical rules |
| “Back up regularly” | Cannot infer recovery time or recoverable data | Set recovery targets and verify via drills |
| “Tested, therefore secure” | Generalizes beyond evidence scope | Tie conclusions to requirements and the actually verified scope |

## 11. Applying in the Development Lifecycle

During requirements elicitation, use assets and threat models to pick what needs protection. Write each obligation using observable behaviors or attributes, then link it to the consequences to prevent.

During design, allocate requirements to services, the data layer, the identity system, log storage, and operational procedures. Check cross-cutting decisions: permission caching vs. revocation, authentication vs. availability, backups vs. post-recovery permissions.

During implementation, keep requirement IDs in work items and verification evidence. For non-functional requirements, prepare datasets, load, and measurement milestones early to avoid discovering at the end that metrics cannot be collected.

Before release, evaluate each requirement against locked criteria. Clearly distinguish met, unmet, insufficient evidence, or active exception. Do not use good performance results to offset an authorization bug.

In operations, monitor attributes that shift with load, data, and configuration. A previously met requirement may require re-verification when changing the identity system, caching mechanism, log storage, or recovery procedure.

A specification ready for implementation must answer:

- Which risk does the requirement reduce and which asset does it protect?
- Who can do what with which resource, under what conditions?
- When denied or when a dependency fails, which side effects are prohibited?
- By which metric, threshold, and window is quality measured?
- Which component or team is responsible?
- What evidence is sufficient to confirm compliance within the stated scope?

When these questions have concrete answers, the distinction between functional and non-functional becomes a tool connecting information security objectives to architecture, implementation, testing, and operations.
