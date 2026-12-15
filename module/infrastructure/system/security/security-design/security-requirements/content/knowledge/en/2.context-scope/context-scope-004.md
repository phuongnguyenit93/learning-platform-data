# Identifying Privileged Actors

## 1. Who Is a Privileged Actor and Why Identify Them Early?

A **privileged actor** is a principal capable of performing privileged actions on assets or systems within a specific scope and set of conditions. These actions can exceed normal usage permissions, affect multiple people, alter protection mechanisms, or create new permissions.

That principal may be a human, a service, a workload, a deployment pipeline, or a vendor system. Consequently, merely searching for a role named `ADMIN` in an application is insufficient to identify all privileged actors.

For example, an engineer without permission to read customer data in the UI may still be able to edit the deployment pipeline. If the pipeline is permitted to push arbitrary code into a service that does have permission to read that data, the engineer may have an indirect path to affect the data. Conversely, an account named “reporting admin” that only reads public metrics within a narrow scope does not inherently possess system administration privileges.

Identifying privileged actors is part of clarifying the **context and scope of security requirements**. The output needs to answer:

- Which principal can affect which assets, through which actions?
- Within which tenants, environments, and timeframes are permissions effective?
- Is the privilege granted directly or formed through a chain of influence?
- Who owns, approves, uses, revokes, and audits that privilege?
- How must the system prevent, record, and recover if the privilege is abused?

The goal is to turn privileged paths into concrete, measurable, and verifiable requirements. A list of account names is only part of the input, not a complete result.

## 2. Distinguishing Principals, Accounts, Roles, and Permissions

Terms that are easily conflated must be separated clearly:

| Concept | Meaning | Example |
|---|---|---|
| Actor | Entity performing or initiating an action in the context under review. | Support staff, indexing service, deployment pipeline. |
| Account | Identity record managed by a system. | An engineer's enterprise identity account. |
| Principal | Identity that an access control point uses to decide allow or deny. | Authenticated user, service account, workload identity. |
| Role | A way of grouping permissions or responsibilities in an authorization model. | Tenant admin, technical support, deployment approver. |
| Permission | Ability to perform an action on a resource under conditions. | Granting roles to members within tenant A. |
| Credential | Means checked by an authentication or authorization mechanism to prove identity or access. | Access key, certificate, session token. |
| Session or grant | Access context with specific time limits and conditions. | A support session granted for 15 minutes for an incident response request. |

One person can use multiple accounts. One account can hold multiple roles. One service can use multiple identities across different environments. A token does not necessarily reflect all current permissions if permissions have changed or the token is narrowly scoped.

When an employee triggers a job and the job runs under a service account, the **initiating principal** should be distinguished from the **executing identity**. If only the fact that the service account read data is known—without linking the run to the initiator when a human is involved—accountability will be limited.

Fields like `role=admin`, `actorId`, or `tenantId` self-supplied by a client must also never be treated as proof of privilege. Policy enforcement points must rely on identity sources and policies verified according to the system's trust relationships.

## 3. Identifying Privileges by Capability and Impact

### 3.1. Questions to Spot a Privileged Actor

A principal warrants consideration as a privileged actor if it can:

1. Grant, revoke, expand, or delegate access to others or to itself.
2. Cross tenant boundaries, data tiers, or normal management scopes.
3. Read sensitive data in bulk or access keys, secrets, and backups that open paths to data.
4. Modify, delete, or restore data with broad impact or outside normal business workflows.
5. Alter security policies, authentication configurations, authorization enforcement points, or related network configurations.
6. Modify code, build processes, artifacts, or deployment configurations of high-privilege components.
7. Stop services, exhaust resources, disable alerts, or tamper with investigation trails.
8. Use emergency mechanisms to perform actions disallowed in normal flows.

These questions are a way to find candidates, not an automatic labeling rule. Effective constraints must also be examined: independent approvals, deny policies, resource scopes, environments, encryption keys, identity restrictions, and time bounds.

### 3.2. Privilege Is Always Relative to Assets and Scope

Permission to manage members in tenant A does not imply permission to manage tenant B. Permission to deploy to a test environment does not automatically create permission to deploy to production. However, if the test environment contains copies of real data or shares secrets with production, that impact path must be documented rather than concluding the test environment carries no privilege risk.

An action can also be privileged in one circumstance and ordinary in another. A user editing their own profile is usually a normal function. An employee editing everyone's profiles without owner involvement is a capability requiring privileged control.

Privileges can be described along multiple dimensions:

| Assessment Dimension | Examples to Distinguish |
|---|---|
| Data scope | One document, one tenant, all tenants. |
| Action type | Read, modify, delete, export, grant permissions, alter policies. |
| Control layer | Application, database, operating system, cloud platform, identity, CI/CD. |
| Duration | Standing privileges, task-activated privileges, emergency privileges. |
| Acquisition path | Direct assignment, group membership, delegation, configuration change, or taking over another identity. |
| Impact | Data confidentiality, business integrity, service availability, investigation and recovery capability. |

There is no need to collapse everything into a single score. A profile specifying scope and impact paths is usually more useful for design than an unexplained “high risk” label.

## 4. Example Context: Multi-Tenant Document Management Service

Suppose an internal document storage service serves multiple organizations. Users read or edit documents according to granted permissions. Organization administrators manage members within their tenant. Support teams handle incidents. The platform team operates infrastructure. A deployment pipeline pushes new versions to production. Another service creates and restores backups.

Core assets include document contents, metadata, memberships and permissions, service secrets, encryption keys, deployment configurations, audit logs, and backups. Metadata such as titles, owner names, or paths can also be sensitive and must not be assumed public.

An initial list of privilege candidates might be:

| Candidate | Capabilities to Survey | Limits and Questions Still Needing Clarification |
|---|---|---|
| Tenant administrator | Manage members, groups, and certain roles within the tenant. | Can they grant themselves document-read permissions? Can they grant roles higher than their own or affect other tenants? |
| Support staff | View diagnostic information, run certain support actions. | Can they view document contents, download files, or impersonate users? Who authorizes it and for how long? |
| Platform engineer | Edit runtime configurations, manage workloads, and handle incidents. | Can they read secrets, run commands inside workloads, or attach high-privilege identities? |
| Deployment pipeline | Release artifacts and update production services. | Who can edit workflows, source code, artifacts, configuration variables, and deployment identities? |
| Backup/restore service | Read source data, store copies, execute restores. | Does it have decryption permission? Can it overwrite production or restore expired access permissions? |
| Integration vendor | Call APIs or perform operational access per contract. | Do actual permissions sit in APIs, support accounts, or admin channels? Is there an access cut-off mechanism? |
| Emergency access identity | Act when normal administrative paths are unavailable. | Who may use it, how is it authenticated, who is notified of usage, and how is access terminated post-incident? |

This table does not assert that every candidate possesses all listed capabilities. It is a set of questions to verify. Unknown capabilities must be marked unverified and assigned an owner, not assumed to exist or not exist.

## 5. Process for Identifying Privileged Actors

### Step 1: Identify Sensitive Assets and Actions

Start from business and operational capabilities: who can grant permissions, read in bulk, modify data out-of-band, alter configurations, deploy, or restore? For each action, record the asset, impact, and boundaries that could be crossed.

Do not start solely from HR job titles. “Operations engineer” is a job description; “can change the runtime identity of the document service in production” is the capability that helps write security requirements.

### Step 2: Find Identities Able to Perform the Actions

In a real project, evidence sources may include authorization models, identity configurations, service account lists, infrastructure policies, deployment workflows, backup configurations, and vendor procedures. Interviewing system owners alone without cross-checking configurations can miss residual permissions; reading configurations alone without understanding procedures can miss manual support paths.

This lesson describes the method; examples are not inventory results of a live operating system.

### Step 3: Expand to Indirect Privilege Paths

For each identity, ask further: who can control that identity, alter its execution conditions, or grant it additional permissions? For example:

```text
Person with permission to edit workflow
        |
        v
Pipeline with permission to deploy to production
        |
        v
Code running under service identity
        |
        v
Resources the service identity is permitted to access
```

This path exists only if conditions at every step genuinely allow it. Branch protection, independent approvals, artifact verification, or identity restrictions may block some paths. Conditions and evidence must be documented rather than assuming everyone who edits code automatically can read all data.

### Step 4: Determine Scope and Effective Conditions

Record tenant, environment, resources, action types, duration, activation conditions, and constraints. For temporary privileges, also record how permissions are invalidated across APIs, sessions, caches, background jobs, and related file download paths.

Distinguish active permissions, permissions that can be requested for activation, and permissions that can be self-granted. Someone who has not yet activated high privilege yet can self-approve its activation remains an item requiring analysis.

### Step 5: Assign Ownership and Accountability

Every privileged identity needs an owner responsible for its purpose, scope, and lifecycle. For machine identities, the owner is typically a designated team or organizational role, not “the system manages itself.”

Separate requester, approver, executor, and reviewer in activities requiring separation of duties. Consider whether one person uses multiple accounts or can control a service account; different account names do not prove independent decision-makers.

### Step 6: Verify and Document Gaps

Each statement should have a basis and status, such as verified, proposed, or unverified. For instance, “backup account cannot read plaintext” requires checking data-retrieval permissions, key-usage permissions, and recovery paths, not merely the role name.

If it is unknown who can alter identity provider configurations, record the gap along with an owner and target clarification date. Gaps can affect conclusions about the trustworthiness of all application permissions.

### Step 7: Maintain as Context Changes

Inventorying is not something done only before the initial release. Adding integrations, changing pipelines, using real data in new environments, opening support features, or changing recovery mechanisms can all create new privileged actors or expand privileges of existing ones.

## 6. Profiling Privileged Actors for Use in Specifications

### 6.1. Required Fields

A useful profile needs enough information for designers and testers to understand the same scope:

| Field | Content to Record |
|---|---|
| Actor ID and type | Stable ID; human, workload, pipeline, or third party. |
| Purpose and owner | Why the privilege is needed, who is accountable, and who confirms the need still exists. |
| Identity binding | Identity source, linked accounts, executing identity, and how the initiator is identified if applicable. |
| Actions and assets | Specific operations, data objects, configurations, or systems affected. |
| Scope | Tenant, environment, resource set, volume, or impact limits. |
| Privilege paths | Direct permissions, groups, delegation, and identified indirect paths. |
| Conditions and duration | Activation method, authentication requirements, approval, expiration time, and usage conditions. |
| Restrictions and separation of duties | Disallowed actions, prohibited permission combinations, independent decision-maker requirements. |
| Lifecycle | Provisioning, modification, review, revocation, handling on team transfer or system decommissioning. |
| Trail | Events to log, how sessions/jobs are linked, and where evidence is protected. |
| Dependencies and failure modes | Dependencies on identity, authorization, logging, and how to handle inability to verify conditions. |
| Basis and status | Evidence source, verification date, verifier, assumptions, and open questions. |

Do not store passwords, secret keys, or active tokens inside actor profiles. Profiles should contain only identifiers and appropriate management references; the privilege list itself also requires access restriction because it describes high-impact paths.

### 6.2. Excerpt of an Illustrative Catalog

The rows below are a hypothetical model for learning how to write specifications, not a verified state of a real deployment:

| ID | Actor | Assumed Capability | Expected Scope | Control Points |
|---|---|---|---|---|
| PA-H-01 | Tenant administrator | Manage members and assignable roles. | One tenant. | Do not grant above delegated ceiling; inspect self-escalation via groups. |
| PA-H-02 | Support staff | Read a defined set of diagnostic info. | One tenant and documents in the support ticket. | Task-scoped, time-bound grant; excludes document content. |
| PA-W-01 | Deployment pipeline | Update service with accepted artifacts. | Specific service and production environment. | Control who edits workflows, artifact sources, and runtime identity binding permissions. |
| PA-W-02 | Recovery service | Restore data per approved task. | Designated dataset and target environment. | Do not reopen access from old copies; protect keys and log tasks. |
| PA-E-01 | Emergency access identity | Separately defined emergency actions. | Resources in an incident scenario. | Authentication, accountability, alerting, and privilege termination per emergency procedure. |

A row in the catalog does not replace detailed policy. For example, PA-W-01 must connect to who can edit workflows and the conditions for artifacts to be accepted. Without those links, specifications might protect the pipeline account while overlooking the people controlling the pipeline.

## 7. Reviewing Effective Permissions and Escalation Paths

### 7.1. Assigned Permissions Differ from Actionable Permissions

**Effective permissions** are the result of policies, identity relationships, and actual conditions when evaluating an action. They can be affected by direct roles, nested groups, delegation, resource policies, organization limits, environmental conditions, and deny rules.

One should not mechanically add up all roles and assume that is the effective permission. A deny policy or resource constraint can block an action. Conversely, looking only at an application role table can miss permissions in the database or deployment platform.

To analyze a privilege path, one can record:

```text
Starting point: actor's identity or capability
Transition step: action the actor can perform
Conditions: configurations, approvals, and limits that must hold
Destination: privilege or asset the actor can affect
Evidence: how each step and blocking point is confirmed
```

### 7.2. Commonly Overlooked Paths

| Initial Permission | Indirect Capability to Examine | Conditions Needing Verification |
|---|---|---|
| Modify groups or roles | Add oneself or a controlled identity to a high-privilege group. | Delegation limits, nested groups, approvals, and deny rules. |
| Reset credentials | Take control of an account with higher privileges. | Owner verification mechanisms, remaining authentication factors, and reset action limits. |
| Read service secrets | Use the service identity to call other resources. | Secret validity, scope, usage conditions, and actual permissions of the identity. |
| Modify workflows or artifacts | Swap code deployed into high-privilege zones. | Trusted source rules, artifact verification, approvers, and executing identity. |
| Create jobs or workloads | Attach a stronger identity to code one controls. | Identity selection permissions, admission policies, and runtime restrictions. |
| Restore database | Bring back old data, permissions, or accounts. | Restore scope, overwrite controls, and how current permission policies are applied. |
| Manage logs or alerts | Delete trails or conceal abuse. | Separation of write/read/admin permissions, retention periods, and independent storage. |

Not every path is a vulnerability: some capabilities are granted intentionally to operate the system. However, they must still appear in the threat model and security requirements because they can be abused or compromised.

**Permission combinations** must be examined. Someone allowed to edit workflows and also self-approve releases may possess a capability that neither role creates alone. When evaluating separation of duties, examine what that person can control, not merely what is directly assigned to the account currently in use.

## 8. Turning Identification Results into Security Requirements

### 8.1. Purposeful, Scoped, Lifecycle-Managed Grants

A statement like “only admins may administer” is still too vague. State which action, which admin, where, and under what conditions.

**REQ-PA-01 — Restrict Privilege Granting**

> The system shall allow delegated principals to grant only permissions within the permission set, tenant, resources, and duration permitted by policy. Checks shall apply to direct grants, group changes, and in-scope delegation paths. Exceeding limits by granting to an intermediate identity controlled by the requester shall not be permitted.

This requirement must be concretized with the list of assignable permissions and identity relationships to evaluate. Evidence includes valid grant cases, out-of-scope grants, group-based grants, and attempts at self-escalation. For paths that cannot be blocked by existing technical policies, clearly record the limit and accepted governance measures rather than claiming total prevention.

The lifecycle must also cover offboarding, team transfers, vendor contract termination, workload deletion, and credential revocation during incidents. Unowned or purposeless permissions are gaps to resolve, not default roles to retain.

### 8.2. Authentication Appropriate for Humans and Machine Identities

For humans, privileged operations may require multi-factor authentication and sufficiently recent authentication evidence. For workloads or pipelines, bind the identity to the workload, environment, and permitted purpose; credentials must have appropriate scope and lifecycle.

Do not copy-paste a requirement that “users must enter MFA” onto an automated job. Likewise, do not omit strong authentication for machine identities merely because no human logs in interactively. Requirements must target how the executing principal is verified and how misuse of that identity is prevented.

When using tokens or identity federation, specify trusted issuers, intended audiences, scopes, and acceptance conditions by design. A token being valid in one aspect does not by itself prove the principal is allowed to perform every action.

### 8.3. Separate Request, Approval, and Execution Where Needed

**REQ-PA-02 — No Self-Approval for High-Impact Operations**

> For the listed set of high-impact operations, the requester shall not simultaneously be the final approver, even when using different accounts linked to the same person. Execution permission shall be activated only after approval, scope, and duration conditions are all valid.

This operation set may include production-overwriting restores, opening broad access, or modifying privilege policies. There is no need to apply the same heavyweight workflow to every operation; controls must correspond to impact and operational need.

For vendors and service accounts, determine the extent to which identities can be linked and the limits of proving independence. Different account names do not suffice to establish different controllers.

### 8.4. Logging Must Support Accountability

**REQ-PA-03 — Record Privilege Lifecycle and Usage**

> The system shall record grant requests, approval decisions, activations, usages, denials, expirations, and revocations for the defined set of privileges. Events shall allow linking initiating principal, executing identity, tenant, resource, action, outcome, session or job, and appropriate correlation IDs. Do not log passwords, secret keys, tokens, or document contents in these logs.

If events must be retrievable within a time limit, define the measurement starting point, query location, load, and threshold. “Logged at the process” differs from “retrievable at the investigation location.”

Log protection must be based on the threat model. If a person can perform an operation and simultaneously alter all trails within the same administrative domain, those logs cannot be assumed to prevent concealment by that person. The design must state mechanisms, independent administrative boundaries, or residual limitations.

### 8.5. Revocation and Recovery Must Cover Actual Execution Paths

Revocation requirements must consider open sessions, valid tokens, permission caches, background jobs, and download links. Distinguish new requests from operations already started; if stopping in-flight jobs is required, specify how to halt, state transitions, and side-effect handling separately.

Data recovery must not inadvertently reactivate revoked permissions or decommissioned identities. The procedure must reconcile current permission states and access conditions before reopening sensitive functions. Recovery evidence therefore needs to check data, permissions, key usability, and trails, rather than merely confirming the database starts up.

## 9. Complete Example: Time-Bound Diagnostic Support Privilege

### 9.1. Threat Model and Business Constraints

Support staff need to check why a document has not been indexed. In this example, the task requires only a set of diagnostic metadata comprising document ID, processing status, indexing status, and categorized error code. It does not require content, document title, owner name, access keys, or raw error messages.

Risks include cross-tenant access, expansion to other documents, using permissions after the support ticket closes, and inability to trace who actually acted. The support mechanism must not turn into standing read access for all support staff.

Distinguish technical permission scope from data usage restrictions: if the system lets a person read plaintext, merely hiding the download button cannot guarantee that person will not copy the read content. This example avoids granting content-read permission in the first place because the task does not need it.

### 9.2. Illustrative Privilege Grant Record

```text
Actor: support staff member with verified personal identity
Purpose: diagnose support ticket SUP-42
Tenant: T-A
Resource: document D-123
Action: document.diagnostic.read
Returned data: documentId, processingStatus, indexStatus, errorCategory
Approver: tenant representative authorized to approve support per policy
Duration: maximum 15 minutes from activation
Authentication: support staff MFA recent within 5 minutes at activation
Excluded: content, title, owner, export files, granting other permissions
Revocation: new requests from the time revocation takes effect must be denied
```

The 15-minute, 5-minute, and revocation bounds below are **hypothetical figures to illustrate requirements**, not universal standards. Projects must choose them based on risk, experience, and architectural capabilities.

### 9.3. Verifiable Requirements

**REQ-SUP-01 — Task-Scoped Grant**

> Activate diagnostic permission only after verifying employee identity, active support status, sufficiently recent MFA evidence, an approver authorized within the tenant, and a task record naming a specific resource. Support staff shall not self-approve. The permission applies only to the action and fields permitted in the grant record.

**REQ-SUP-02 — Scope Verification at Data Delivery Point**

> Every request to read diagnostic information shall check tenant, document, action, and grant validity on the server before returning data. Changing paths, parameters, caches, or calling the API directly shall not expand scope. This permission shall not allow reading document content or downloading exports via other paths.

**REQ-SUP-03 — Expiration and Revocation**

> Permission expires at the grant end time based on the system's trusted time source. When a revocation action is confirmed successful at t0, every new diagnostic request starting from t0 + 60 seconds shall be denied unless another independent valid grant exists. In-flight requests are handled per a separately published policy; this requirement does not by itself promise cancelling every running request.

This revocation bound permits a maximum delay in the example. It should not be described as “immediate revocation.” If the data or task cannot tolerate that delay, different requirements and architecture are needed.

**REQ-SUP-04 — Recording and Failure Modes**

> Grant, usage, denial, and revocation events shall link to SUP-42, employee identity, approver, grant instance, and resource. If valid support permission cannot be verified, the system shall not return diagnostic data. The design shall state how events are persisted per commitment and how failures in the log delivery path are handled; trails shall not be silently dropped.

### 9.4. Minimum Acceptance Criteria Set

| Verification Case | Expected Observation |
|---|---|
| Valid employee, approved for T-A/D-123, within duration | Receives exact four permitted diagnostic fields; usage event recorded. |
| Change D-123 to another document | Receives no out-of-scope diagnostic data; receives contract-compliant denial. |
| Change tenant in request or use another tenant's resource | Cannot cross tenant boundary, even when client supplies a validly formatted tenant. |
| Call content-read or document-export API using same support session | Disallowed when relying solely on diagnostic permission. |
| Support staff approves own request using another linked account | Does not activate permission if violating approver independence policy. |
| Expired or new request sent after revocation bound | Denied on both cache hit and cache miss per timing contract. |
| Authorization dependency fails to establish valid result | Returns no diagnostic data; handles error and logs per requirement. |
| Trail reconciliation | Links actor, approver, task, grant, and outcome; contains no prohibited data. |

This set must be tailored to actual access paths. Passing all defined cases provides evidence for that scope, not proof that no possible abuse paths exist.

## 10. Privileged Actors in Emergency Scenarios

**Break-glass**, or emergency access, is a mechanism permitting defined actions when normal administrative flows are unavailable or cannot respond quickly enough to an incident. It is not an exemption to bypass security specifications.

Trigger conditions, authorized users, resources, operations, duration, authentication methods, and logging paths must be stated clearly. If the mechanism is built for use when the primary identity system fails, checking solely through that same system cannot be considered a complete emergency solution.

At the same time, emergency access means must be protected, users held accountable, usage detected, post-incident reviews conducted, and credentials disabled or rotated per policy. Normal recovery procedures must include terminating any remaining open emergency grants.

There may be cases where prior approval like normal workflows cannot occur. In such cases, requirements must clearly describe the exception, evidence, notifications, and post-event audit rather than leaving operators to improvise during incident response.

Drills must test that the mechanism actually works when primary dependencies are unavailable while not opening an unmonitored standing access path. This is where security and recovery requirements must be designed together.

## 11. Common Identification Errors

| Error | Consequence | Fix |
|---|---|---|
| Listing only roles containing the word `admin` | Misses pipelines, machine identities, groups, and infrastructure permissions. | Start from sensitive actions, assets, and execution paths. |
| Assuming all administrators have the same privileges | Overlooks tenant, environment, and control-layer differences. | Record each scope and effective condition. |
| Recording only directly assigned permissions | Misses nested groups, delegation, and self-escalation capabilities. | Examine effective permissions, permission combinations, and indirect paths. |
| Believing lack of app permission prevents impacting data | Misses permissions to edit runtime, code, secrets, or backups. | Analyze both management plane and data processing plane. |
| Having logs without knowing who initiated the job | Hard to assign accountability when machine identities are shared across flows. | Link initiator when available, executing identity, session, and run. |
| Treating two differently named accounts as two independent humans | Approval controls can be bypassed by the same person. | Examine identity links and account control permissions. |
| Temporary permission expires in UI yet API still works | Privilege has not actually ended. | Verify at APIs, caches, tokens, and related jobs. |
| Marking everything unknown as having no permission | Creates a false sense of complete scope while gaps remain. | Keep unverified status, owner, and clarification actions. |

## 12. Applied Exercise

A company adds a search indexing service for documents. The service reads content from the primary store, builds an index, and is deployed via a pipeline. The support team needs to re-run a failed job; an external vendor has support access to the search platform during certain incidents.

Perform the following steps:

1. List human and machine privileged actors, including those who can control the pipeline, service identities, and vendor support permissions.
2. Select at least three sensitive actions, recording assets, tenants, environments, and impacts on confidentiality, integrity, or availability.
3. Draw an indirect privilege path and pinpoint the conditions that must hold along with control points capable of blocking it.
4. Create a profile for one actor, including purpose, owner, scope, duration, approval, trail, revocation, and verification status.
5. Write requirements for re-running a job so it neither expands data scope nor uses revoked permissions; state the policy for in-flight jobs.
6. Propose allowed, denied, expired, and failed-dependency test cases. Specify observable evidence and questions that cannot yet be concluded.

A good result does not stop at naming high-privilege accounts. It explains what the actor can do, via which paths, under what conditions, and which mechanisms ensure privileges are used only for their intended purpose. From there, designers can place control points, testers gain acceptance criteria, and operations teams have clear accountability when permissions change or incidents occur.
