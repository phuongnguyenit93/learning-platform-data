# Security in the Development Lifecycle

## 1. Security Is Part of Product Development

A feature may meet business requirements yet still leak data, allow privilege escalation, or make the system difficult to recover after an incident. These issues often start from early decisions: failing to identify which data needs protection, failing to clarify who is allowed to perform which actions, or failing to set verification criteria for security objectives.

In the software development lifecycle, security requirements turn information security objectives and threat models into concrete system behaviors, operational conditions, and verifiable evidence. Requirements are maintained from ideation through design, implementation, testing, release, operations, change, and all the way to service decommissioning.

For example, the objective “protect customer invoices” must be clarified into requirements such as:

- Users may read only invoices belonging to their own organization and must have invoice read permission.
- Every denied invoice access attempt must generate an audit event per the logging policy.
- The invoice export download path must be subject to the same authorization rules as the invoice view API.
- Backups containing invoices must have restricted access and be recoverable within the agreed time.

Each requirement also needs an owner, scope of application, verification method, and pass criteria. This enables the team to align around a testable contract throughout development.

After this lesson, learners can:

1. Explain the role of security requirements at each stage of development.
2. Link risks, threat models, requirements, architectural decisions, and tests.
3. Write acceptance criteria for authentication, authorization, data protection, logging, and recovery.
4. Track requirements as the system changes, when exceptions arise, and during decommissioning.

## 2. Concepts to Distinguish

### 2.1. Objectives, Threats, Requirements, and Controls

| Concept | Question to answer | Example in an invoice management system |
|---|---|---|
| Security objective | What needs to be protected? | Maintain invoice data confidentiality between organizations |
| Threat | What could cause harm and how? | A user alters the invoice ID to retrieve another organization’s invoice |
| Security requirement | What must the system strictly do? | Verify the principal’s permission for the organization and invoice at every access path |
| Security control | How will the requirement be fulfilled? | Centralize authorization policy, filter queries by organization, check permissions at the service layer |
| Acceptance criteria | What is observed to conclude the requirement is met? | User A cannot obtain the contents or download copy of an invoice belonging to B |
| Evidence | What basis proves verification occurred? | Test results linked to the corresponding code version and configuration |

One control can satisfy multiple requirements. One requirement can also need multiple coordinated controls. For instance, setting up authentication does not by itself prove per-invoice authorization is right.

### 2.2. Requirement Lifecycle and Product Lifecycle

The product lifecycle describes creating, operating, and retiring a system. The requirement lifecycle describes how a requirement is proposed, agreed upon, designed, implemented, verified, and updated.

In practice, these two lifecycles intertwine. A live product still gains new requirements when adding APIs, integrating partners, changing collected data, or experiencing incidents. Every significant change should be evaluated as an appropriately scoped development cycle.

A requirement’s “implemented” status only indicates code or config work exists. A “verified” status requires additional evidence. When policies, architecture, or configurations change, old evidence may need to be regenerated.

### 2.3. Forms of Security Requirements

To make work assignment and verification easier for the team, three common forms can be recognized:

- **Functional behavior:** checking invoice read permission, revoking login sessions, recording administrative operations.
- **Quality attributes and operability:** recovery time limits, anomaly detection capability, availability of the authentication flow.
- **Constraints:** using an organization-approved key management mechanism, restricting data storage locations per applicable obligations, following privileged access approval procedures.

Regardless of form, a requirement must be concrete enough to define pass criteria. Words like “secure,” “fast,” “complete,” and “appropriate” must be explained using scope and metrics.

## 3. An End-to-End Traceability Thread Across the Lifecycle

The basic information flow can be represented as follows:

```text
Assets + business objectives + applicable obligations
                    |
                    v
Data flows + trust boundaries + threat model
                    |
                    v
Prioritized risks
                    |
                    v
Requirements with IDs and acceptance criteria
                    |
                    v
Architectural decisions + implementation tasks
                    |
                    v
Tests + evidence + release decision
                    |
                    v
Monitoring + response + recovery + change feedback
                    |
                    +----> Update threat model and requirements
```

Links must be traceable in both directions. From a risk, the team finds the requirements addressing it. From a failed test, the team finds the violated requirement and the risk that may materialize.

For example:

| Element | Identifier and content |
|---|---|
| Risk | RISK-01: cross-organization invoice exposure via direct resource ID access |
| Requirement | SEC-AUTHZ-01: verify read permission on resources belonging to the right organization |
| Design decision | ADR-07: organization context is established from authenticated identity and trusted membership |
| Task | DEV-143: add policy enforcement to the detail API and export download path |
| Test | TEST-21: verify cross-organization access on the detail API |
| Additional test | TEST-22: verify export download permission after permission loss |
| Evidence | Test report tied to application version, configuration, and environment |
| Operational monitoring | Alert on anomalous denied-access patterns; protect data within events |

The IDs are illustrative only. What matters is storing relationships where the team works and updating them alongside changes.

## 4. Inception Phase: Defining What Needs Protection

### 4.1. Starting from Business Operations and Assets

Before picking technology, the team must understand whom the system serves, what data it processes, and the consequences of confidentiality loss, corruption, or disruption.

For a multi-organization invoice service, assets may include invoice contents, attachments, payment data, user identities, integration keys, audit events, and backups. The ability to issue invoices on time is also an operational asset.

Information to clarify includes:

- Principal types: regular users, organization admins, support staff, service accounts, and partners.
- High-impact actions: permission changes, bulk exports, data deletion, backup restoration.
- Sensitive data, storage locations, retention periods, and deletion needs.
- Trusted external systems and the degree of dependency on them.
- Contracts, policies, and regulatory obligations actually applying to the product.
- Levels of disruption and data loss acceptable to the business.

Product, data, and operations owners must participate because they hold the information to determine impact and priority. Security teams help translate these into risks and verifiable requirements.

### 4.2. Setting Clear Scope and Assumptions

A requirement is useful only when readers know where it applies. “Every data access must check permissions” needs scope clarified across public APIs, admin tools, background jobs, caches, data exports, and partner integrations.

Assumptions must also be documented. For example: “The organization identity in the processing context is constructed solely from server-verified data.” If a later design lets the browser send an arbitrary organization ID to decide permissions, that assumption is broken and related requirements must be revisited.

Outputs of this phase are protection scope, asset inventory, initial objectives, and owners. Unknowns must have an owner assigned for clarification before dependent decisions are made.

## 5. Analysis Phase: Turning Risks into Requirements

### 5.1. Using Threat Modeling to Find Abuse Cases

A threat model describes components, data flows, trust boundaries, and ways the system can be abused. Detail level should match the scale and risk level of the change.

For an invoice download feature, scenarios may include:

- A user guesses or harvests invoice IDs belonging to another organization.
- A file download path bypasses permission checks present in the detail API.
- A background export job runs with overly broad permissions or uses the wrong organization context.
- Cached results are returned to a user from another organization.
- A temporary download URL stays usable too long after access permission is revoked.

Each scenario must be assessed for impact, likelihood, exploitation conditions, and existing controls. The team uses these results to prioritize requirements and decide risk treatments.

### 5.2. Writing Verifiable Requirements

A simple practical template:

```text
ID:
Related objective and risk:
Principal, resource, action:
Scope and trigger conditions:
Mandatory behavior:
Denied or error handling cases:
Acceptance criteria:
Verification method and evidence:
Owner:
Assumptions, dependencies, and version:
```

For example:

```text
ID: SEC-AUTHZ-01
Risk: RISK-01 - Cross-organization invoice data exposure.
Scope: Detail read API, file download, and invoice export.

Mandatory behavior:
The server may return invoice data only when the authenticated identity
has an active membership with the organization owning the invoice and holds
corresponding invoice read permission. Permission context must be derived
from a trusted source.

If permission cannot be established, the system must refuse to supply data.
Returned errors must not contain invoice contents or sensitive internal details.

Acceptance criteria:
- Authorized user in organization A can read valid invoices of A.
- User A cannot read or download invoices belonging to organization B.
- Users whose permissions were revoked do not receive data via access paths
  in scope, per the agreed permission effective-time policy.
- Export jobs and caches adhere to the same organization scope.

Evidence:
Integration test results and design checks for each access path,
tied to code version, configuration, and permission effective-time policy.

Owner: Invoice service team.
```

The permission effective-time policy needs an explicit time limit if the system uses tokens or caches that can hold stale permission data. A phrase such as “revocation takes effect within a reasonable time” is insufficient for implementation and verification.

### 5.3. Locking Criteria Before Implementation

Teams should agree on open numbers and conditions before dependent work begins. Examples: session lifetime, permission revocation latency, alerting thresholds, or log retention duration.

A requirement awaiting a decision may exist in the backlog, yet must clearly indicate it is not ready for sign-off. Example values in this lesson must be replaced with decisions suited to the specific system.

## 6. Design Phase: Allocating Requirements to Architecture

### 6.1. Specifying Enforcement Points and Trust Scope

Design must answer: which component enforces the requirement, which data is trusted, how errors are handled, and which paths might bypass controls.

For authorization requirements, identify at least:

- Source establishing identity and organization membership.
- Where permissions are evaluated before reading or modifying resources.
- How identity context is propagated to background jobs.
- How data is isolated in queries, caches, and export files.
- How errors or unresponsiveness from the permission decision service are handled.
- Permission validity and revocation policy across tokens, sessions, download links, and stored results.

UI controls improve user experience; data access permissions must still be enforced server-side and at components capable of returning data.

### 6.2. Weighing Requirements Alongside Trade-offs

A requirement can affect performance, availability, and user experience. For instance, checking latest permissions on every request lowers revocation latency yet can increase dependency on the authorization service. Using a cache requires specifying expiration time, invalidation methods, and acceptable staleness.

Architectural decisions must record the choice, rationale, residual risk, and conditions requiring review. If a design fails to meet agreed requirements, the team must resolve the discrepancy via design changes or an authorized risk-acceptance process.

### 6.3. Designing Failure Cases Too

Security requirements must cover cases where dependencies fail:

- How are cases handled when identity or permission cannot be verified?
- Which flows halt if the secret store or key management service is unavailable?
- Where and for how long are audit events buffered if the dispatch channel is disrupted?
- If data restoration fails midway, is an inconsistent state prevented from serving traffic?

Decisions to halt, retry, queue, or degrade functionality must rely on the risk of each business process. Failure behavior must have specific test criteria.

## 7. Implementation Phase: Embedding Requirements in Daily Work

### 7.1. Linking Every Task to Requirements

An implementation task should clearly indicate the requirement ID, scope of change, and accompanying verification. When developers modify the invoice download path, they must know it falls under the same policy as the detail view API.

During code review, the team examines directly relevant questions:

- Which input data can be user-controlled?
- Does permission checking happen before sensitive operations or after data has already been read?
- Do background jobs preserve the proper principal and organization context?
- Do logs, error messages, and diagnostic tools contain prohibited data?
- Do default configurations and missing-configuration behavior satisfy requirements?

Shared rules reduce divergence across features, yet enforcement sites still require verification. A solid authorization library works only when every protected access path actually uses it properly.

### 7.2. Protecting Source Code, Dependencies, and Release Pipelines

The development lifecycle also creates assets needing protection: source code, CI/CD credentials, dependency packages, build artifacts, and release permissions.

Teams can specify these as requirements such as:

- Code modification and release permissions are granted by responsibility and revoked when no longer needed.
- Secrets used in pipelines are supplied via a secrets management mechanism with narrow permission scopes.
- Releases trace back to the code version and configuration that built them.
- Risk findings in dependencies are handled according to impact severity and agreed deadlines.
- Security configuration changes are reviewed and recorded with the same rigor as code changes of equivalent impact.

These are requirements for the process of building and shipping software. They complement product behavior requirements.

## 8. Verification Phase: Collecting Targeted Evidence

### 8.1. Choosing Methods Based on Requirement Nature

| Requirement category | Example verification method | Evidence to retain |
|---|---|---|
| Authentication | Test login, session termination, revocation, and account recovery flows in scope | Tested scenarios, outcomes, and session configurations |
| Authorization | Matrix testing across roles, resources, organizations, and permission states | Allowed and denied cases across access paths |
| Data | Inspect storage, transit, access permission, and export data configurations | Data scope, verified configs, and check results |
| Logging | Trigger sample events, verify data fields and log read permissions | Events with sensitive data masked and collection channel check results |
| Recovery | Recovery drills in an isolated environment | Timestamps, recovered data points, and integrity check results |
| Release pipeline | Inspect pipeline permissions, build provenance, and release configurations | Version trails, approvals, and configuration evidence |

Unit tests fit certain local rules. Integration tests are necessary when permissions, data, or context span multiple components. Design reviews, configuration inspections, and operational drills provide evidence for requirements that cannot be fully verified merely by calling a function.

### 8.2. Testing Both Allowed and Denied Paths

For invoice authorization, you can use this matrix:

| Principal | Resource or state | Expected outcome |
|---|---|---|
| User A with read permission | Invoice belonging to A | Returns only allowed data |
| User A with read permission | Invoice belonging to B | Denies, leaks no invoice data |
| User A lacking read permission | Invoice belonging to A | Denies |
| User whose permission was just revoked | Invoice belonging to A | Denies within the agreed permission effective-time limit |
| Unauthenticated request | Any invoice | Returns no protected data |
| User A’s data export job | Data from multiple organizations | Exports only data within A’s permission scope |
| User B after A populates cache | Same query pattern | Does not receive A’s private contents |

Applicable cases must cover APIs, file downloads, exports, and real access paths. Using hard-to-guess resource IDs only reduces guessing; authorization rules must still be verified.

### 8.3. Evidence Must Be Tied to a Version

A passing report on an earlier version may no longer apply after changing session mechanisms, data queries, or permission policies. Evidence must record at least the tested requirement, code version, relevant configuration, environment, timestamp, and outcome.

Code analysis tools, dependency scanners, or dynamic tests provide different signals. A clean scan result is not enough to conclude all requirements are met. Teams must cross-check directly against acceptance criteria and unverified scopes.

## 9. Release Phase: Deciding Based on Agreed Criteria

### 9.1. Setting Risk-Based Release Gates

Before releasing, the team must know which requirements are mandatory gates, what evidence is needed, and who holds decision authority when residual risks remain.

For example, the product team may agree that cross-organization access bugs block release. Less severe requirements might be resolved under an approved plan if organizational policy permits.

Release gates should verify:

- Requirements applicable to the change have appropriate verification results.
- Target environment configuration, deployment permissions, and secrets are prepared.
- Monitoring, response plans, and on-call owners are clear.
- Safe rollback or roll-forward options have been evaluated for data changes.
- Active exceptions have an owner and a review date.

Automation in CI/CD helps execute repetitive checks. Decisions requiring risk judgment or business sign-off still require authorized humans.

### 9.2. Verifying Configuration in the Target Environment

The same application build can exhibit different protection levels across environments. Data store access permissions, session settings, log destinations, and backup policies must be verified in the actual deployment environment.

A release with complete source code yet missing logging configuration or overly broad permissions can still violate requirements. Responsibilities between development and operations must be divided specifically per requirement.

## 10. Operations Phase: Sustaining Requirement Effectiveness

### 10.1. Authentication and Authorization Keep Changing

In operations, users join or leave the organization, roles change, service accounts are created, and login sessions persist across releases. Requirements must cover granting, adjusting, reviewing, revoking, and handling orphaned accounts.

Signals to monitor may include anomalous spikes in denied accesses, out-of-process privilege usage, or bulk operations diverging from normal patterns. Each alert must specify the recipient and expected action, avoiding collecting abundant events without response capacity.

### 10.2. Logging Must Serve Investigation While Protecting Data

Logging requirements can specify required events, timestamps, principal, action, resource, outcome, and correlation ID. They must also define prohibited data, log read permissions, retention period, and how collection disruptions are detected.

For example:

```text
SEC-LOG-01:
Every administrative permission change must generate an audit event containing
timestamp, acting principal, target object, change type, and outcome.

Do not write passwords, session tokens, or invoice contents into events.
Only approved roles may access the audit store.

Verification:
Perform both successful and failed permission changes; verify events,
access permissions, and behavior when the event dispatch channel is disrupted.
```

If a requirement needs maximum recording latency or log retention duration, those values must be finalized with investigative needs, operational capacity, and applicable obligations.

### 10.3. Backups Must Be Paired with Recoverability

Two common metrics:

- **RPO:** acceptable data loss limit, usually expressed as the time interval between the recoverable data point and the outage time.
- **RTO:** target time to restore a service to an agreed operating level after an incident, with clearly defined start and end milestones.

Illustrative example: a service sets RPO at no more than 15 minutes and RTO at no more than 2 hours. These numbers must be business-approved and demonstrated via drills matching selected incident scenarios.

Having backups does not by itself prove RPO or RTO is achieved. Teams must test restoration, verify integrity, check data across components, and confirm service functionality. If data was corrupted prior to detection, the latest clean restore point may be much older than the newest backup.

Recovery requirements must also specify who is authorized to restore, how decryption keys are protected and accessed, which environment data is restored into, and how serving unverified data is prevented.

### 10.4. Incidents Feed Into the Next Development Cycle

After an incident or drill, the team must identify which requirements were missing, which criteria were insufficient, which controls failed, and which assumptions proved wrong. Outcomes must become concrete updates to threat models, requirements, designs, tests, or operational procedures.

For example, if exporting data via a background job leaked invoices, fixing only the detail API leaves a risk path open. Requirement scope must be updated, job tests added, and organization context propagation reviewed.

## 11. Managing Changes and Exceptions Across the Lifecycle

### 11.1. When Must Requirements Be Revisited?

Changes that commonly create new requirements or invalidate old evidence include:

- Exposing new APIs, user types, roles, or administrative actions.
- Collecting additional data or changing storage locations, retention periods, or sharing partners.
- Moving processing to background jobs, adding caches, or integrating partners.
- Changing authentication mechanisms, tokens, session policies, or key management.
- Migrating infrastructure, data stores, or backup and recovery methods.
- Emerging relevant attack techniques, incidents, or obligations.

Change assessment starts with impact scope: which assets are affected, which trust boundaries shift, which requirements relate, and which verifications must rerun. Review scope scales with risk level and change blast radius.

### 11.2. Exceptions Need Expiration Dates and Owners

When a requirement cannot yet be met, an exception record must specify:

1. Unmet requirement and affected systems.
2. Reason, impact, and residual risk level.
3. Compensating controls along with evidence of their effectiveness.
4. Authorized risk-acceptance decision-maker.
5. Owner and remediation plan.
6. Expiration date or mandatory re-review trigger.

Technical teams must report unmet scope candidly. Risk acceptance must follow organizational authority and mandatory obligations; an internal exception record does not nullify external or legal obligations.

When an exception expires, the team must remediate or re-execute a decision per applicable process. Exception status should also be visible in relevant release and operational decisions.

## 12. Decommissioning Phase: Controlled Retirement

Retiring a feature or service can still leave behind data, identities, and access permissions. Requirements for this phase should cover:

- Transferring or exporting data to authorized parties within the agreed scope.
- Revoking unneeded service accounts, tokens, certificates, and integrations.
- Halting related access routes, scheduled jobs, and synchronization flows.
- Handling active stored data, replicas, logs, and backups per retention, deletion policies, and applicable obligations.
- Retaining required evidence and specifying who remains responsible for retained data.

Data in backups may have a retention cycle different from active data. Policies must define how to expire, delete, or restrict restoration of data requested for deletion, aligned with technical capabilities and applicable obligations.

Completion criteria must be checkable: which access paths were halted, which secrets were revoked, which data remains retained, and on what basis until when.

## 13. End-to-End Example: Adding an Invoice Export Feature

Suppose the system already supports viewing individual invoices and now adds file export via a background job. Exported files are stored temporarily for users to download. This change extends data lifetime and adds an access path outside the existing API.

### 13.1. Risk Analysis and Requirement Specification

| Risk or scenario | Requirement to specify | Typical verification criteria |
|---|---|---|
| Job runs under overly broad permissions | Export scope must be restricted to the organization, permissions, and allowed dataset | Trigger export as A; result data and file contain no invoices of B |
| User loses permission while job is running | Define when permissions are re-checked during processing and upon result download | Revoke permission between milestones; outcome matches agreed policy |
| File shared unintentionally | Download method, lifetime, and download permission revocation must be defined | Test access by others, expired links, and revoked-access cases |
| File contains unnecessary data | Include only approved fields in the export | Cross-check file contents against allowed-field list |
| Cannot investigate who exported data | Record requester, scope, timestamp, and outcome per logging policy | Locate export event without exposing invoice contents in logs |
| Temporary files persist too long | Set retention limit and monitored cleanup mechanism | Test expired files, download permission post-expiration, and cleanup job failures |

A download link usable by anyone holding it behaves like a bearer capability. If requirements mandate checking current permissions on every download, a design relying solely on such links may fall short. The team must choose a suitable file distribution mechanism and document revocation limitations.

### 13.2. Tracking Execution Across Phases

1. **Analysis:** add background job, temporary file store, and download path to the threat model; agree on permission policy and retention limit.
2. **Design:** define organization context provenance, permission check milestones, file store permissions, and expiration mechanism.
3. **Implementation:** create tasks with requirement IDs, add error handling and appropriate audit events.
4. **Verification:** run the access matrix, test permission revocation across stages, inspect files, and test cleanup failures.
5. **Release:** verify file store config, retention duration, service account permissions, and alert recipients.
6. **Operations:** monitor anomalous exports, failed jobs, overdue files, and permission changes; feed findings back into requirements.
7. **Decommissioning:** stop accepting export requests, finish/cancel remaining jobs, delete or retain files per policy, and revoke unneeded permissions.

This example shows how a UI-wise small feature can substantially alter authorization, data, logging, and operational requirements.

## 14. Ownership, Readiness/Completion Criteria, and Metrics

### 14.1. Assigning Responsibility per Requirement

| Role | Typical responsibilities |
|---|---|
| Product or data owner | Determine business impact, protection needs, and priorities |
| Architect and development team | Translate requirements into verifiable design, code, and configuration |
| Security team | Assist with threat modeling, requirement review, and residual risks |
| Testing team | Build and execute verification matching acceptance criteria |
| Operations team | Maintain configuration, monitoring, response, and recovery drills |
| Risk-acceptance authority | Decide on residual risks per organizational process |

One person may wear multiple hats in small teams. Each requirement still needs a clear owner and specific collaborators.

### 14.2. Embedding Requirements in Definition of Ready and Done

A work item can be considered ready when related requirements, protection scope, acceptance criteria, and open decisions are identified. Unresolved items directly affecting design must be settled before implementing dependent parts.

Definition of done may include reviewed code and config, passing verification, linked evidence, updated runbooks, and remaining risks handled per authority.

This integration fits both sequential and iterative workflows. In teams shipping in short cycles, security requirements are executed per change and reviewed whenever architectural impact is significant.

### 14.3. Measuring Coverage and Effectiveness

Useful metrics include:

- Proportion of mandatory requirements with evidence still valid for the release version.
- Number of critical requirements lacking an owner or acceptance criteria.
- Number of overdue exceptions and resolution time by risk severity.
- Recovery drill outcomes versus agreed RPO and RTO.
- Coverage of sensitive access paths in the authorization test matrix.
- Time to detect and handle events under selected monitoring scenarios.

Denominators and measurement scope must be explicit. “100% of requirements passed” means little if export paths were omitted or only requirements that already have tests were counted.

## 15. Common Pitfalls

| Pitfall | Consequence | Correction |
|---|---|---|
| Checking security only near release date | Late discovery of issues requiring architectural rework | Bring assets, threat models, and acceptance criteria into early stages |
| Writing “the system must be secure” | Team lacks agreement on pass criteria | Write by principal, action, resource, condition, and evidence |
| Equating login with authorization | Valid users still access out-of-scope data | Check permissions on resources and every access path |
| Testing only allowed behavior | Misses unauthorized access and error states | Add denied cases, permission changes, and dependency failures |
| Treating pipeline pass as sufficient | Misses business logic, configuration, and operations | Match each requirement to an appropriate verification method |
| Testing only backup creation | Unknown whether data can actually be restored | Run recovery drills and measure against agreed targets |
| Keeping exceptions indefinitely | Residual risk loses tracking | Attach owner, expiration date, and review condition |
| Retiring a service while leaving permissions and data intact | Leaves unmanaged access paths or assets | Define decommissioning requirements and completion evidence |

## 16. Practical Exercise

Choose either “account access recovery” or “customer report export” in a hypothetical system. Prepare the following deliverables:

1. List assets, principals, data flows, and at least two trust boundaries.
2. Describe three abuse scenarios with concrete impacts.
3. Write five requirements covering authentication, authorization, data, logging, and recovery; each with an ID, owner, and acceptance criteria.
4. Pick one requirement, link it to a design decision, and write tests for allowed, denied, and dependency-failure cases.
5. Specify evidence needed before release and how to sustain the requirement in operations.
6. Propose one change that would require revisiting old evidence.
7. Identify data and access permissions that must be handled upon feature retirement.

Self-check with this question: could someone else build, test, and operate the feature from the specification without having to guess the security policy? If guessing is still required, clarify the corresponding scope, behavior, or criteria.
