# Select — Choosing Controls to Form Verifiable Security Requirements

## 1. Objective of Select in security requirements design

A team may know the system stores sensitive data, have drawn data flows, and listed numerous threats, yet still lack agreement on which protections to build. Saying "we need better security" does not tell developers what conditions to enforce, testers what counts as passing, or accountable owners what risk remains.

**Select** is the control-selection step. In this lesson, the term follows the NIST Risk Management Framework (RMF): choosing and tailoring controls suited to risk, then documenting the protection plan. This is the meaning applied to the "Select" topic in the **Risk management and compliance** chapter. [NIST describes the purpose of the Select step on the RMF Select Step page](https://csrc.nist.gov/Projects/risk-management/about-rmf/select-step).

Within the **Security Requirements** module of security design, the lesson focuses on translating information security objectives and threat models into concrete requirements. Outputs must connect risk with authentication, authorization, data protection, logging, recovery, architecture, and test criteria across the development life cycle.

After this lesson, learners can:

- Distinguish protection objectives, requirements, controls, and implementation solutions.
- Select a control set grounded in risks and identified obligations.
- Explain decisions to apply, tailor, inherit, or substitute a control.
- Allocate responsibilities across shared platforms, applications, and external providers.
- Write requirements with conditions, expected outcomes, and verification methods.
- Hand off a versioned plan with open questions and a monitoring approach.

Risk IDs, requirement IDs, roles, and thresholds in the examples below are created by this lesson. They are not NIST control identifiers or mandatory levels of any standard.

## 2. Distinguishing decision layers

### 2.1. From objective to evidence

| Layer | Question to answer | Example in a customer record service |
| --- | --- | --- |
| Protection objective | What must be preserved? | Tenant A's records must not be read or exported by tenant B |
| Risk | What could cause the objective to fail? | The export worker trusts a client-supplied tenantId |
| Requirement | What behavior must the system exhibit? | Every export must verify permissions against the real tenant and record set |
| Control | Which risk management mechanism is chosen? | Enforce access control at data-usage points |
| Implementation design | How is that mechanism realized? | API and worker invoke the permission decider; queries bind to the tenant |
| Evidence | On what basis do we conclude it works? | Cross-tenant test results, actual config, and filtered decision logs |

One control can satisfy multiple requirements; one requirement can also need multiple coordinated controls. For instance, preventing unauthorized record exports may require authentication, authorization, query-scope limits, download-link management, and audit.

Do not substitute a product name for a requirement. "Use identity provider X" does not specify how the service validates tokens, handles disabled accounts, or assigns responsibility when identity integration config changes.

### 2.2. A plan is not a verified outcome

At a minimum, distinguish these internal states:

| State | What can be asserted |
| --- | --- |
| Proposed | A candidate option exists for discussion |
| Selected and approved in plan | A decision exists on what will be implemented |
| Implemented | Code or configuration exists in a defined scope |
| Assessed | An assessment activity ran with concrete scope and results |
| Monitored | A way exists to detect changes or degradation post-assessment |

A line in a document does not move the system to "implemented." A planned test case is not a test execution report.

For this lesson, Select ends with a plan clear enough to implement and assess. Conclusions on actual effectiveness must await evidence from those corresponding activities.

## 3. Position in RMF and the tasks of Select

RMF Revision 2 includes Prepare, Categorize, Select, Implement, Assess, Authorize, and Monitor. Select receives prepared context and categorization results; system changes may return the team to earlier decisions. [NIST SP 800-37 Revision 2](https://csrc.nist.gov/pubs/sp/800/37/r2/final).

Per Section 3.3 of that publication, Select comprises six tasks:

| RMF ID | Task |
| --- | --- |
| S-1 | Control selection |
| S-2 | Control tailoring |
| S-3 | Control allocation |
| S-4 | Documentation of control implementation |
| S-5 | System-level continuous monitoring strategy |
| S-6 | Plan review and approval |

Task names in the table are summarized from [NIST SP 800-37 Revision 2, Section 3.3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-37r2.pdf). Requirement templates and record layouts in later sections are application examples created for this lesson.

```mermaid
flowchart LR
    A["Context, data, and risk"] --> B["Select initial control set"]
    B --> C["Tailor to the system"]
    C --> D["Assign duties and enforcement points"]
    D --> E["Requirements and verification plan"]
    E --> F["Reviewed plan"]
    F --> G["Implement and assess"]
    G --> H["Evidence and operational changes"]
    H --> A
```

The diagram expresses the workflow in the example. A Select decision must be revisited if architecture, data, threats, or key assumptions change.

## 4. Preparing inputs with a running example

### 4.1. Hypothetical system

A customer record management service serves multiple organizations, each organization being a tenant. Users can read records, update information, and request report exports. Report generation runs asynchronously.

Components include:

- Shared identity provider for login.
- API receiving requests and checking permissions.
- Worker reading data, generating files, and recording job status.
- Database and export file storage.
- Key management service, audit pipeline, and backup system.
- Operations support team holding certain dedicated administrative privileges.

Within the example scope, external platforms may still provide part of the protection. However, interfaces, configurations, and integration duties with those components must all be examined.

### 4.2. Information needed before selecting

| Input | Information needed | Consequence if missing |
| --- | --- | --- |
| System scope | API, worker, file store, admin tools, and related environments | Protects the UI while leaving backend paths exposed |
| Data and processing purpose | Record types, sensitive fields, authorized users, life cycle | Wrong storage, logging, or deletion choices |
| Impact categorization | Consequences of losing confidentiality, integrity, or availability | Choosing protection sets by gut feel |
| Threat model | Actors, entry points, trust boundaries, abuse scenarios | Missing paths that bypass controls |
| Applicable obligations | Clauses, policies, confirming authorities, and scope | Applying a compliance label without knowing what must be met |
| Architecture and shared services | Enforcement locations, interfaces, and out-of-the-box parts | Assuming another team already handled it |
| Operational capability | Storage, monitoring, incident response, and recovery capacity | Choosing mechanisms that cannot be sustained |

If an input is unknown, record who must confirm it and its impact on decisions. Do not fill in a categorization level or retention period just to complete a form.

For instance, if record retention duration is undecided, deletion requirements may remain pending decision. The team can still describe life-cycle mechanisms without claiming an approved specific duration.

### 4.3. Working risk list

| Internal ID | Scenario | Primary impact |
| --- | --- | --- |
| R-01 | Tenant A user swaps ID to export tenant B records | Record disclosure outside allowed scope |
| R-02 | Disabled account continues using a still-valid session | Access continues after privileges should have ended |
| R-03 | Download link or export file shared outside scope | Data disclosure after export job finishes |
| R-04 | Sensitive operations lack trustworthy trails | Cannot determine who accessed or exported what |
| R-05 | Copies retained too long or deleted inconsistently | Data persists beyond decided life cycle |
| R-06 | Primary data and access permissions corrupted after incident | Unable to restore service with proper protection state |

This is a starting point for the example, not a complete list for every service. Consider insiders, misconfigurations, accidental actions, and dependency failures.

## 5. Selecting an initial control set

### 5.1. Record exact sources and versions

You can start from an organization-approved baseline, a well-governed custom selection method, or controls mandated within project scope. What matters is that readers know on what basis the plan was formed.

When using NIST publications, distinguish:

| Document | Role in selection |
| --- | --- |
| SP 800-37 | Describes the RMF process |
| SP 800-53 | Provides the control catalog |
| SP 800-53B | Provides baselines and tailoring guidance |

SP 800-53B provides three security baselines by impact level (low, moderate, high) and one privacy baseline not chosen by those same three levels. Do not use exploit-likelihood scores in place of impact categorization. [Baseline information in NIST SP 800-53B](https://csrc.nist.gov/pubs/sp/800/53/b/upd1/final).

For projects applying another reference system, preserve that system's exact names, versions, and rules. Do not call a system "moderate" under NIST just because the team considers the data important.

Minimum selection records should show:

- Source documents or policies and exact versions used.
- Why those sources fit the system scope.
- Relevant categorization results or input decisions.
- Adjustments and assumptions requiring continued tracking.
- Authorized role confirming the plan.

### 5.2. Cross-checking obligations and risks bidirectionally

A list starting only from risks can miss mandatory obligations. A list starting only from compliance checklists can miss architecture-specific attack paths.

In the example, suppose the organization has internal policy O-01 requiring every sensitive record export to have traceable evidence. This is an internal policy invented by this lesson, not a specific statute.

The team must check both directions:

1. Which requirement and accountable owner does each applicable obligation lead to?
2. Which protection plan addresses each risk worth treating?
3. What rationale and scope support each selected control?
4. Are there named requirements lacking an implementing component?

Do not conclude an obligation is met merely because a matching keyword appears in a design document.

### 5.3. Do not optimize by control count

Selecting many items does not guarantee covering all harm paths. Three mechanisms stacked in front of the API still fail to stop a worker from querying across tenants.

Walk through end-to-end scenarios:

- Authenticated caller lacks permission on the target object.
- Permissions change while a job sits queued.
- API denies access, yet a direct path to the file store remains open.
- Audit pipeline fails while the worker creates the file.
- Backup restore resurrects deleted data or revoked permissions.

The goal is a coordinated set of safeguards suited to risks and obligations within the defined scope.

## 6. Tailoring controls to context

### 6.1. Tailoring requires rationale

Tailoring adjusts the selected set to a concrete context. SP 800-53B guidance covers identifying common parts, scoping, selecting compensating controls, filling assignment/selection parameters, and adding controls. Removal or modification decisions require defensible rationale. [NIST SP 800-53B, Section 2.4](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53B.pdf).

In project records, separate four questions:

- Does the control apply to this system?
- If applicable, who implements it and where?
- Which parameters must be locked?
- If the standard approach cannot be used, what is the alternative and what residual risk remains?

A control performed by a provider does not thereby become "not applicable." It can still apply and be satisfied partly or wholly through a shared mechanism.

### 6.2. Example tailoring decision log

| Internal decision | Example | What must be recorded |
| --- | --- | --- |
| Keep objective as-is | Every access request must check permissions | Scope across API, worker, and file store |
| Specify parameters | Disabled account sessions must lose access within chosen deadline | Deadline, measurement start, state source, test method |
| Add safeguard | Re-check permissions when worker starts exporting | Queue scenario making initial decision stale |
| Inherit partially | Use platform authentication mechanism | Committed scope and what the app must still do |
| Replace with compensating measure | Legacy component lacks expected mechanism | Compensated objective, limits, evidence, approver, review date |
| Confirm not applicable | An access method does not exist in approved architecture | Evidence of scope and conditions invalidating the decision |

"No time yet," "hard to test," or "bought a product" does not prove a control is not applicable.

### 6.3. Filling parameters so requirements are actionable

These statements are not ready for handoff:

> "Revoke permissions promptly."  
> "Retain logs per rules."  
> "Recover within a reasonable time."

Add concrete values or decision rules. For instance, the project might choose:

| Illustrative parameter | Hypothetical value | Points to clarify |
| --- | --- | --- |
| Block deadline for disabled accounts | No more than 5 minutes | Measured from durable recording of disable event at identity source |
| Export download link validity | Maximum 10 minutes | Link still checks user and permissions on every download |
| RPO for primary records | No more than 1 hour | Maximum data loss relative to appropriate recovery point |
| RTO for priority record read flow | No more than 4 hours | Measured from defined outage marker until flow and controls are verified |

These values are learning assumptions. They must be evaluated against architecture, cost, state-source reliability, and business needs before use in an actual project.

Do not write a value while letting implementation make it impossible to achieve. For instance, long-lived self-contained tokens with no account-status check must be reconsidered if a short revocation deadline is required.

## 7. Allocating controls and responsibilities

### 7.1. Separating shared and system-specific parts

In the example, the team can allocate as follows:

| Allocation type | What is implemented | Example |
| --- | --- | --- |
| Common | Mechanism provided for shared use across systems | Organizational identity management platform |
| System-specific | Mechanism specific to the system under design | Checking record read permissions per tenant |
| Hybrid | Shared portion plus application-completed portion | Platform handles login; app verifies tokens and enforces business permissions |

Allocation type does not tell whether a control is effectively implemented. Tie it to accountability and evidence within the concrete scope.

### 7.2. Do not let responsibility vanish at interfaces

| Objective | Shared provider | Application team | Expected evidence |
| --- | --- | --- | --- |
| Terminate disabled account access | Provide status and revocation interface per contract | Poll or refresh status frequently enough; handle cache | Test from disablement until API and file download deny |
| Protect export files | Provide storage and encryption mechanisms | Set object permissions, limit life cycle, check downloads | Inspect config and test cross-tenant access |
| Investigable audit | Operate collector and evidence store | Emit proper events, protect buffer, reflect true status | Reconcile business effects with queryable events |
| Recover service | Provide backup storage and infrastructure recovery | Restore app data, keys, configs, and permissions | Drill business flow post-recovery |

A provider report can support assessing what they supply. It does not prove the application is configured properly or lacks bypass paths.

Each inherited part should have a confirming owner recording: which service, version or config tier, usage conditions, customer duties, and when to re-check.

## 8. Turning selections into concrete requirements

### 8.1. Statement template

A requirement can follow this structure:

> Under defined **scope and conditions**, the **responsible component** must produce **behavior or outcome** per **parameters**, including on **related error paths**; verified by **method and pass criteria**.

Not everything must cram into one long sentence. Normative statements, parameters, and acceptance criteria can live in linked fields.

The examples below are a learning requirement set; they are not a complete baseline for a system.

### 8.2. Authentication and session termination

> **SR-01:** After an account-disablement state is durably recorded at the identity source, all record-read, export-request, and file-download endpoints must deny access using that account's sessions within 5 minutes maximum.

Specify further:

- Which session and token types are in scope.
- Which state source is authoritative.
- How timing is calculated with caching or sync delay.
- Behavior when sufficiently fresh status cannot be retrieved.
- How to stop a file download path from honoring stale permissions longer than the API.

**Intended verification:** create a valid session, disable the account, and measure at each access point. Record cases with stale cache, unexpired tokens, and temporarily unresponsive identity source.

Logging out in the browser does not prove this requirement. Test reuse of session credentials within the defined scope.

### 8.3. Tenant authorization in both API and worker

> **SR-02:** Every record read or export operation must check the subject's permissions against the actual tenant and dataset. Client-supplied tenantId or objectId values must not by themselves grant access.

For asynchronous work, decide permissions at intake and when the worker begins execution. In this example, the worker must re-confirm current permissions before creating files; if permissions cannot be determined, produce no new output.

**Intended verification:**

- Swap record ID to another tenant.
- Keep job ID unchanged while switching the status-querying user.
- Revoke permission after request queuing and before worker processing.
- Call download or related admin paths directly.

Pass criteria must confirm no data is returned and no unauthorized export side effect occurs. Checking HTTP status codes alone is insufficient.

### 8.4. Protecting outputs and keys

> **SR-03:** Export files may be downloaded only through a checkpoint verifying identity, permissions, and file status on every download; reference links expire after 10 minutes maximum and must not act as standalone bearer authority.

Design must protect data at rest, in transit, and key-management permissions per approved configuration. Do not grant end users direct read access to the file store if that bypasses per-download verification.

**Intended verification:** test downloads with expired links, revoked permissions, cross-tenant files, and direct storage access paths. Inspect key-management permissions and verify denial when required keys are unavailable.

Enabling storage encryption alone does not stop an overly broadly permissioned decryption principal from reading the wrong file.

### 8.5. Audit tied to actual effects

> **SR-04:** Every export file creation must link to the actor, tenant, export scope, permission decision, and outcome state using stable identifiers; a success event is recorded only when defined completion conditions are met.

For example, the architecture might durably record job intent and state, then forward audit via a retryable mechanism. If mandatory evidence cannot be assured, do not create new side effects per this business policy.

When a file is created yet audit forwarding temporarily fails, preserve true status and existing evidence. Do not assume logger errors erase the file or justify recording a false outcome.

**Intended verification:** inject failures before and after file creation; restart worker; reconcile jobs and audit; verify sensitive data never appears outside allowed schema.

### 8.6. Data life cycle

> **SR-05:** Each group of records and export files must have a life-cycle policy defining copy scope, retention conditions, deletion conditions, confirming owner, and handling of valid deletion holds.

Specific durations are locked only once obligations and retention purposes are confirmed. Until decided, Select records must mark this as an open item with an owner.

**Intended verification:** trace synthetic data across primary store, export files, backups, and recovery. Confirm data slated for deletion does not return to service merely by restoring an old backup; reconciliation must honor active legal/policy holds.

Do not promise instant deletion from all backups if backup architecture cannot support it. Accurately describe limits, timelines, and corresponding management controls.

### 8.7. Recovery preserving security conditions

> **SR-06:** In a drill scenario losing the primary data store, the service must meet max RPO of 1 hour and max RTO of 4 hours for the priority record-read flow, while restoring the authentication, authorization, and audit mechanisms required for that flow.

The lesson assumes RTO starts when disruption is recorded by the incident test harness. It ends when the priority flow works and mandatory protection conditions are verified, not merely when the database process starts up.

**Intended verification:** restore into an isolated environment with test data, keys, and required configs; measure actual data loss; test cross-tenant access; test operations using a disabled account.

Having a backup copy does not prove recovery succeeds. You need to know whether it is readable, has suitable keys, and preserves consistency between data and permissions.

## 9. Recording a selection decision

### 9.1. Readable and handoff-ready record template

The YAML sample below describes a design decision. This is illustrative lesson content, not a mandatory RMF schema or directly deployable config.

```yaml
selectionId: SEL-02
title: Tenant-based export authorization
revision: 1
state: PLANNED
scope:
  - export-api
  - export-worker
  - download-endpoint
riskRefs:
  - R-01
  - R-03
requirementRefs:
  - SR-02
  - SR-03
decision:
  selected: true
  rationale: >
    API, worker, and download paths can each create or serve
    data, so each point must enforce appropriate permissions.
allocation:
  type: system-specific
  accountableRole: system-owner
  implementationRoles:
    - application-team
    - platform-storage-team
parameters:
  downloadLinkMaxAgeMinutes: 10
  workerAuthorization: recheck-before-file-creation
failureBehavior:
  policyUnavailable: do-not-create-new-export
  tenantMismatch: deny-without-returning-data
verificationPlan:
  - cross-tenant-export-denied
  - revoked-permission-in-queued-job-denied
  - direct-storage-access-denied
monitoringPlan:
  - detect-storage-policy-drift
  - observe-authorization-decision-failures
reviewTriggers:
  - new-export-path
  - tenant-model-change
  - storage-access-policy-change
```

The `state` field tracks the illustrative decision state. The `verificationPlan` list names intended activities, not evidence those checks have run.

When adopted in a project, link check names to specs and actual results. Roles must map to concrete teams or individuals per organizational governance.

### 9.2. Scenario traceability matrix

| Risk | Requirement | Primary enforcement points | Expected evidence |
| --- | --- | --- | --- |
| R-01: cross-tenant | SR-02 | API, worker, query layer, download point | Swap IDs, revoke while queued, inspect side effects |
| R-02: stale session usable | SR-01 | Identity integration and all data access points | Measure window from disablement to denial |
| R-03: export file exposed | SR-03 | Download point, file store, key management | Test expired links, wrong permissions, direct store access |
| R-04: missing audit trail | SR-04 | Job state, audit store, forwarding | Reconcile files, states, and events after failure |
| R-05: wrong life cycle | SR-05 | Retention/deletion policy, data stores, backups | Trace test data through deletion and recovery |
| R-06: unguarded recovery | SR-06 | Backups, configs, identity, application flows | Recovery drill and re-test security invariants |

Matrices reveal gaps, yet should not become link-counting exercises. A populated row means nothing if "evidence" is a screenshot failing to show required protective behavior.

## 10. Planning assessment and monitoring from Select

### 10.1. Planning appropriate evidence

Combine multiple activity types instead of relying on a single tool run.

| Intended activity | What it clarifies | Limitations |
| --- | --- | --- |
| Review docs and configs | Scope, parameters, design locations | Does not prove behavior on all execution paths |
| Interview operators | Duties, failure handling, dependency conditions | Descriptions must be checked against reality |
| Test behavior | Outcomes under specific inputs, permissions, or states | Bound to tested data, environment, and timing |
| Incident drills | Coordination and recovery across components | Requires clear scenario, timing marks, and conditions |
| Operational observation | Changes, latency, drift, dependency states | Missing observability can create blind spots |

Each requirement should state initial conditions, action, expected outcome, and pass criteria. Later evidence must bind to system version, config, and assessment timestamp.

Do not use real customer data simply to make examples easier to see when synthetic data satisfies test goals.

### 10.2. Setting monitoring strategy by what can change

For the example service, monitoring plans might include:

| Monitored subject | Change or degradation to detect | Intended response |
| --- | --- | --- |
| Identity config | Trust source changed or account state freshness fails | Re-assess SR-01 and block unassured paths |
| File store policy | Read access beyond intended scope | Revoke wrong permissions, scope impact, review SR-03 |
| New export path | Worker or endpoint outside allocation | Update scope and verify before use |
| Audit pipeline | Backlog, missing events, or inconsistent state | Enforce SR-04 policy and reconcile |
| Backup mechanism | Test restore fails or misses targets | Investigate, fix approach, re-assess SR-06 |

Every signal needs a recipient and an action. Having a dashboard is insufficient if nobody acts when protective conditions stop holding.

Check frequency should reflect change velocity and gap consequences. Scheduled checks pair well with checks triggered by config, release, contract, or architecture changes.

### 10.3. Do not turn metrics into false promises

For instance, a low average revocation latency does not prove every account is blocked within 5 minutes. When a requirement sets a maximum bound, measurement and violation handling must match that statement.

Similarly:

- Zero alerts may mean the signal source broke.
- High audit event counts do not prove every action left evidence.
- One fast restore does not prove every disaster scenario meets RTO.
- One clean scan report does not prove tenant permissions are right.

Record these limitations in the plan to prevent misusing evidence.

## 11. Reviewing the plan and handling open items

### 11.1. Perspectives that must participate

A Select plan can be technically sound yet lack an owner capable of operating it. It can also tick off an obligation list without protecting real business workflows.

In the example, review requires these roles:

- System owner confirms scope and resources.
- Data owner confirms purpose, usage rights, and life cycle.
- Architect and development team confirm enforcement locations.
- Platform team confirms shared components and responsibility interfaces.
- Tester or assessor confirms intended methods can distinguish pass from fail.
- Risk or compliance owner confirms how unmet parts are handled.

This is an illustrative assignment. When applying a formal RMF process, use roles and authorities established by the organization.

### 11.2. Residual risk and exceptions

Suppose a legacy file-storage component lacks per-download permission checks. The team cannot simply write "accept risk" and mark SR-03 met.

Records must separate:

1. Which requirement or objective remains unmet.
2. Which harmful scenario remains possible.
3. What alternative measure is proposed and its limits.
4. Who holds authority to decide within that scope.
5. Deadline, remediation owner, and review conditions.
6. Whether applicable obligations allow the proposed handling.

If this is only a design-based projection, label it accurately as expected assessment. Without tests, never claim a compensating measure has proven effectiveness.

System owner agreement does not alter an applicable obligation. Resolve the issue through proper authority and procedures.

### 11.3. Approved plans still need deployment conditions

For instance, a plan might note "SR-05 selected, retention duration undecided for one record group." State clearly which parts may proceed and which lack prerequisites for completion.

Before treating the plan as handoff-ready, verify:

- Confirmed scope and versioned inputs exist.
- Key obligations and risks map to requirements.
- Parameters are locked or open items have assigned owners.
- No applicable control is marked not applicable solely due to external services.
- Every enforcement point has an accountable owner.
- Verification methods, monitoring, and expected evidence limits exist.
- Tailoring decisions, unmet items, and authorizing officials are clearly recorded.

These are plan handoff criteria. They are not a conclusion that the system is safe to operate.

## 12. Bringing Select outputs into the development life cycle

### 12.1. Handing off in actionable units

A requirement like SR-02 should break into concrete tasks: API updates, query constraints, worker re-checks, download path protection, and test data preparation. Tasks may span teams yet must trace back to the same protective outcome.

Handoff records should preserve the chain:

```text
Risk or obligation
    -> Parameterized requirement
    -> Control selection and tailoring decision
    -> Components and accountable owners
    -> Implementation tasks
    -> Verification specification
    -> Future actual evidence
    -> Monitoring and review conditions
```

Avoid duplicating full descriptions everywhere. Use stable links across records so builders and assessors can trace exact versions.

### 12.2. Changes requiring a return to Select

In the record service, these changes can invalidate prior decisions:

- Adding new data types or processing purposes.
- Adding a new tenant model, role, or access channel.
- Moving from synchronous processing to queues.
- Letting a new provider enter the data flow.
- Changing key management, backups, or export storage.
- Discovering bypass paths via testing or incidents.
- Changes in obligations, contracts, or evidence capability.

The team must identify which risks, requirements, and allocations are affected; neither rewrite everything by default nor leave all decisions untouched.

### 12.3. Confusions to avoid

| Confusion | Why it misleads | How to clarify |
| --- | --- | --- |
| Pick a product first and treat its features as the whole requirement | Misses objectives the product does not cover | Write protection outcomes and verification before locking implementation |
| Copy baseline without tailoring | Retains assumptions false for this system | Record context and rationale for every key decision |
| Call provider-owned parts not applicable | Drops accountability and inherited evidence | Record shared scope and integration duties |
| Test only the API | Misses workers, download paths, and admin tools | Follow scenarios across all execution boundaries |
| Mark met upon plan approval | Confuses intent with effectiveness | Track selected, implemented, and assessed states separately |
| Pick arbitrary thresholds | Produces unworkable or under-protective requirements | Tie parameters to need, capability, and measurement method |

A useful Select output lets developers know what to build, operators know what to sustain, and assessors know what evidence is needed. When those links are missing, even a long control list falls short of turning security objectives into verifiable engineering work.
