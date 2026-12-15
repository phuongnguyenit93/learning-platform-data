# Separating Read and Write Permissions

## 1. Why Separate Read and Write Permissions?

In Privileged Access Management (PAM), **separating read and write permissions** means defining and granting capabilities to observe information, modify data, change configuration, and administer permissions independently. The goal is to let an identity complete its task with an appropriate blast radius, rather than holding full privileges by default just because it needs to inspect a system.

For example, an on-call engineer needs to view application status and logs to diagnose an incident. That need does not justify allowing the engineer to edit production configuration, update the database, or delete logs. Once the root cause is found and a change is needed, write permissions can be requested separately for a specific task, resource, and duration.

In the Least privilege chapter, separating read and write is a task-based permission design step. It must be implemented where actions are actually enforced: operating system, application, database, API, or infrastructure platform.

This lesson helps learners:

- Classify read, write, delete, and permission-administration actions.
- Build permission matrices by resource, data, and task.
- Constrain sensitive read permissions and detect indirect privilege-escalation paths.
- Separate diagnostic workflows from controlled change workflows.
- Combine roles, JIT, JEA, vault, and evidence to manage write permissions.
- Verify both legitimate and out-of-scope actions.

## 2. Read and Write Must Be Classified by Actual Behavior

Role names like `Viewer` or `Editor` are merely labels. Examine the operations behind the label and the resources they affect.

| Action group | Example | Considerations |
| --- | --- | --- |
| List and view metadata | List hosts, view resource names, service status | Metadata may reveal system architecture or sensitive info |
| Read content | Read logs, query records, download files | May expose data and secrets even without modifying the source |
| Create | Create records, files, or resources | May incur cost, invalid data, or objects with new permissions |
| Update | Edit configuration, content, or state | Scope of fields, records, and conditions must be bounded |
| Execute operations | Restart service, run maintenance job | May alter state without being named "write" |
| Delete or disable | Delete data, stop service, remove configuration | May cause data loss or outage |
| Permission admin | Grant roles, edit policies, change owners | May open paths to both read and write |
| Evidence management | Change log config, delete or export session recordings | Affects investigation capability and protected data |

A "view report" action might simultaneously update access metadata or generate an audit event. In design, distinguish accepted system side effects from the ability to alter business data or protected configurations.

Conversely, an operation name that sounds like a read does not guarantee it leaves state unchanged. If an application calls a task or function with write effects, authorization must reflect that behavior.

### 2.1. Further Separate Actions with Different Impact Levels

Do not lump create, update, delete, and permission-granting into a single "write" category if requirements allow finer separation.

For example:

- Support staff can update handling notes without changing transaction amounts.
- A log collector service can send new records without editing or deleting history.
- Operations staff can restart a service without modifying authentication configuration.
- Data stewards can adjust records per workflow without creating admin users.

These limits must be supported by the enforcement mechanism. If a system only provides a very broad permission, document the technical limitation and select compensating controls.

### 2.2. Read Permission Does Not Automatically Imply Write and Vice Versa

Some systems support write-only accounts to a destination without reading back content, such as an event ingestion channel. However, actual behavior depends on the interface and platform.

An update task may also need to read metadata, version, or related data beforehand. Analyze the read portion actually needed and grant it within the right scope, rather than adding full data-read permissions to fix a permission error.

## 3. Read Permissions Are Still Sensitive Permissions

Separating read and write reduces unauthorized changes, but read permissions can still have major security impact.

### 3.1. Reading Data and Exporting Data

Someone who can only read customer information can still take screenshots, copy, or use data outside business intent. Write restrictions at the source system do not prevent all forms of data exposure.

It may be necessary to combine data scoping, masking sensitive fields, device conditions, export controls, and appropriate monitoring. These controls have varying coverage; do not assume disabling a download button eliminates the ability to copy content a user has already viewed.

### 3.2. Reading Secrets Can Lead to Other Privileges

Permissions to read passwords, private keys, or tokens may allow using the privileges of the identity owning the secret. A role granted only "vault read" that can read admin credentials can create impact far beyond observation.

Logs, backups, config files, and session recordings can also contain secrets. Permission to view them must be evaluated by actual content, with measures to avoid collecting or displaying unnecessary secrets.

### 3.3. Broad Reads Create Risk Even Without Secrets

Metadata can reveal hostnames, network topology, data locations, and relationships between systems. Diagnostic data may contain business or personal information.

Environments, resources, data fields, and time ranges must all be bounded. An engineer who only needs error logs of one application does not automatically need all production logs of the organization.

## 4. Starting from Tasks and Permission Matrices

### 4.1. Write Requirements in a Verifiable Form

Instead of requesting "need read and write access to the payment system," describe:

> On-call engineers may view status and sanitized logs of the payment application. When an approved change exists, engineers may update the specific configuration parameter of the application within the allowed window.

This description still needs further detail: which parameter, which log data, activation conditions, and what evidence proves the change stayed in scope.

### 4.2. Illustrative Permission Matrix

| Identity or role | What can be read? | What can be changed? | Restrictions |
| --- | --- | --- | --- |
| Diagnostic on-call | Allowed application status and logs | No config changes granted from this role | Right application, environment, and necessary data |
| Configuration changer | Current configuration within task scope | Defined parameters | Activated by time-bounded request |
| Business support staff | Fields needed for support | Allowed notes or statuses | Scoped by record and function |
| Log ingestion service | Minimal info to confirm delivery | Send new records | No inherent permission to edit or delete history |
| Evidence reviewer | Assigned records and reports | Cannot modify evidence from this role | Restrict export and protect sensitive data |
| Policy administrator | Info needed to manage permissions | Policies within authority | Separate approval, usage, and evidence deletion |

Roles in the table represent a business model. Actual behavior must be mapped to each platform's permissions and verified at the target.

### 4.3. Examining Combined Permissions of the Same Person

One person may simultaneously be diagnostic on-call and eligible to request changes. That does not necessarily conflict with least privilege if only necessary permissions are activated in each context.

However, if both roles are permanently assigned and active at the same time, separating role names creates no real boundary. Determine when a user gets write permissions, how, and how they end.

Additionally, permissions to edit policies or add oneself to a write group can defeat the separation. Permissions controlling authorization itself must also be managed.

## 5. Enforcing at Every System Layer

### 5.1. Applications and APIs

Applications must check permissions on the request-handling side, tied to specific actions and resources. Hiding an edit button in the UI only helps user experience; API endpoints or other tools must obey the same limits.

Classifying solely by HTTP method is usually insufficient. The business semantics of an endpoint and its implementation determine whether it is a read, state-changing, or administrative operation.

For narrow updates, control which fields can be modified, which objects, and under what conditions. Permission to update notes should not also allow changing owners or amounts merely because those fields reside in the same record.

### 5.2. Databases

Permissions to query, create, update, delete, execute, and administer can be separated per DBMS mechanisms. Controlled access layers or data objects can also expose only required fields and records.

Examine effective permissions, group permissions, ownership, execute-as mechanisms, and invoked functions or procedures. A query path can lead to modifications if the DBMS and execution context allow calling a component with write side effects.

An account name like `report_reader` does not prove the account is read-only. Actual permissions and execution paths must be checked.

### 5.3. Operating Systems and Files

Read, modify, create, delete, and execute permissions interact differently depending on the filesystem and authorization model. Do not infer the ability to delete or replace a file solely from permissions on the file's content; permissions on the directory or parent object may also apply.

Configuration files, scripts, or components used by privileged services need separate protection. Write access to them can become control over the service's behavior.

### 5.4. Cloud and Infrastructure Platforms

Distinguish viewing resource status, changing configuration, performing operational tasks, reading data, and administering IAM. Resource administration permissions can create a path to data if a user can alter policies, attach identities, or edit workload code.

Inherited permissions at organization, project, or parent scopes must be evaluated alongside resource permissions. A read role at the application level does not restrict broad write permissions already held from another source.

### 5.5. Log Stores and PAM Systems

Evidence viewers, log store operators, and those allowed to alter log deletion policies have different needs. If one person can both modify production and alter or delete related evidence, investigations lose credibility.

Reading session recordings is also sensitive because recordings may contain data and administrative details. Read/write separation must apply to PAM evidence itself.

## 6. Checking Indirect Paths and Hidden Permissions

Effective permission sets depend on many sources: direct grants, groups, inheritance, role switching, resource policies, and credentials an identity can obtain.

| Visible permission | Actual capability to verify |
| --- | --- |
| Read config file | Can it read credentials that write data? |
| View backups | Can it extract sensitive data or auth secrets? |
| Edit app config | Can it inject code or directives making the app write elsewhere? |
| Edit pipeline | Can it control jobs using a stronger identity? |
| Edit resource labels | Can it pull resources into granted permission scope? |
| Manage groups | Can it add itself to write or admin groups? |
| Write to a directory | Can it replace a component a privileged process will run? |

Each row is a question to verify in the specific environment. Do not conclude that every read or write permission leads to full system administration; nor should impact paths be ignored simply because a role name sounds narrow.

A read-only data replica or reporting endpoint can help offload traffic and restrict source modifications. It still requires its own read authorization and data protection. If the same identity can modify the source or alter access-routing configuration, those permissions must also be counted.

## 7. Separating Diagnostic and Change Flows in PAM

### 7.1. Read Flow for Diagnostics

Users authenticate with a personal identity and access the dataset serving the task. Read scope may include status, metrics, and content-restricted logs.

Read permissions need an owner, usage conditions, and a review method. For highly sensitive data, even reads may need to be granted on demand and time-bounded.

### 7.2. Write Flow Once the Task Is Identified

When diagnostics show a change is needed, the request must describe the resource, action, allowed values or scope, timing, duration, and verification method.

A typical flow includes:

1. Link the request to a task or ticket.
2. Check whether the user is allowed to request that type of change.
3. Approve per policy, with an independent approver when separation of duties is required.
4. Activate just-enough write permissions or broker a constrained task.
5. Record the operation and result at the resource.
6. Terminate permissions, handle related sessions, and reconcile evidence.

```mermaid
flowchart TD
    A[Access scoped diagnostic data] --> B{Change needed?}
    B -->|No| C[End read task]
    B -->|Yes| D[Describe write task and target resource]
    D --> E[Check and approve per policy]
    E --> F[Grant narrow time-bounded write permission]
    F --> G[Execute and verify result]
    G --> H[Revoke permission and handle session]
    H --> I[Store completion evidence]
```

JIT helps limit how long write permissions are available. JEA helps narrow actions. Vault protects credentials used in the flow. Monitoring and logs support accountability. Each mechanism must connect to enforcement at the target system.

### 7.3. Switching Roles or Opening a Separate Session

A separate write session or role can prevent accidental operations in a diagnostic context. Interfaces should show the user which permissions are active, on which environment, and when they expire.

However, different UI colors or account names only help if effective permissions actually differ. If both sessions share broad admin rights from an inherited group, the read/write boundary is not enforced.

### 7.4. Permission Termination Must Be Verified Where Used

Removing role assignments or reaching activation timeout does not always invalidate open tokens, sessions, or spawned processes immediately. Understand the target system's behavior and handle remaining state.

If a token type cannot be revoked early, document the remaining lifetime and compensating controls. A "request closed" status in PAM does not by itself prove write capability is gone.

## 8. Example: Changing a Service Operational Parameter

### 8.1. Context

Engineer Huong is on call for `report-worker`. Diagnostic permissions allow viewing status, queue length, and sanitized logs. Through investigation, operations determines `maxConcurrentJobs` should change from 2 to 3 within an approved window.

Values in this example illustrate a hypothetical change, not a configuration recommendation for real systems. Changes must be evaluated against resources, throughput capacity, and application behavior.

Huong does not need permissions to edit all config files, manage system accounts, or delete logs to perform this task.

### 8.2. Separating Three Capabilities

| Capability | Data or action | Scope |
| --- | --- | --- |
| Diagnose | View allowed status, metrics, and logs | `report-worker` service in production |
| Change | Update parameter `maxConcurrentJobs` | Approved task and value |
| Verify | Re-read config and resulting metrics | Information needed to confirm change |

Verification reads may accompany the write task, requiring only appropriate data. It creates no reason to grant full database read permissions or all service secrets.

### 8.3. Policy Intent Description

The JSON below is an **illustrative design model**, not a configuration to load directly into a PAM product. The implementation mechanism must enforce limits on fields, values, and resources.

```json
{
  "requestId": "CHG-2408",
  "subject": "admin-huong",
  "target": {
    "environment": "production",
    "service": "report-worker"
  },
  "readScope": [
    "approvedHealthMetrics",
    "approvedDiagnosticLogs",
    "maxConcurrentJobs"
  ],
  "change": {
    "action": "updateApprovedConfiguration",
    "field": "maxConcurrentJobs",
    "expectedCurrentValue": 2,
    "requestedValue": 3
  },
  "activation": {
    "mode": "justInTime",
    "maxDurationMinutes": 15,
    "requireApprovedChange": true
  },
  "evidence": [
    "decision",
    "beforeState",
    "changeResult",
    "afterState",
    "revocationOutcome"
  ]
}
```

The 15-minute duration is an example assumption. The current value is checked to avoid blindly applying a change when state has drifted since approval. Practical conflict control can use versioning or system-supported preconditions.

If the OS only provides write permission on the entire config file, a "single field only" restriction is not enforced by file permissions. An endpoint or task tool that constrains editable fields, validates inputs, and protects the execution component may be needed.

### 8.4. Expected Observations

The legitimate flow lets Huong view diagnostic data, apply the exact change, and read back the result. Other actions must be controlled:

- Modifying parameters outside the request.
- Changing configuration of another service.
- Modifying authorization policy for oneself.
- Reading unrelated secrets.
- Deleting session evidence or disabling logs.
- Performing new changes after permissions expire.

If rolling back to the previous value is needed, that is also a write operation. The process must define appropriate recovery conditions and permissions, rather than granting full permissions by default for every situation.

## 9. Service Accounts: Separating by Data Flow

Humans can request write permissions per task; automated services often need continuous operation. For services, analyze data flows and grant permissions per workload identity.

### 9.1. Read-Only Services

A reporting service may only need to read reporting fields and records. A constrained dataset or interface can be provided instead of all source data.

Check whether it can read write credentials, invoke updating components, or assume a broader role. A read-only role name is insufficient to conclude a service cannot alter data.

### 9.2. Result-Writing Services

A processing job may read an input area and write to a separate output area. Write scope should distinguish creating, updating, overwriting, or deleting; these capabilities should not be bundled unnecessarily.

If the job must read back to confirm results, grant the needed read portion. If the platform supports write-only ingestion channels, that model can suit some flows, with appropriate size, rate, and content limits.

### 9.3. Log-Writing Services

Separating log emission from log-store administration reduces the risk of a compromised workload altering history. However, flows allowed to create records still need protection against injecting false data, secrets, or exhausting storage.

An "append-only" label must be verified: can the identity delete objects, change retention config, or retrieve log-store admin credentials? History protection also depends on storage mechanisms and administration outside the sending identity.

### 9.4. Credential Management per Identity

Do not share one credential between a read-only service and a modifying job if two separate scopes must be managed. Vaults, short-lived credentials, and workload identity mechanisms aid management, but permissions at the target must remain separated.

Credential rotation must account for dependents, update order, and operational verification. Changing a service's secret does not automatically invalidate already open sessions or connections.

## 10. Phased Rollout and Boundary Verification

### 10.1. Implementation Roadmap

1. **Inventory effective permissions:** list identities, resources, groups, roles, credentials, and delegation paths.
2. **Classify tasks:** identify what content is read, what data is modified, and which actions are destructive or administrative.
3. **Confirm with owners:** cross-check regular needs, rare tasks, and recovery requirements.
4. **Design the permission matrix:** specify actions, data, resources, conditions, and duration.
5. **Choose enforcement points:** API, database, OS, platform, or controlled task.
6. **Verify within appropriate scope:** test allowed and out-of-scope scenarios.
7. **Transition to operations:** revoke old broad permissions after the new flow meets task needs.
8. **Monitor and adjust:** watch blocked requests, exceptions, residual permissions, and revocation outcomes.

Usage data supports design, but not seeing a permission used in a short window does not prove it is unnecessary. Check periodic tasks, recovery, and dependencies before removal.

### 10.2. Verification Scenarios

| Scenario | What to confirm |
| --- | --- |
| Diagnostic role views proper data | Succeeds without needing write access to view legitimate info |
| Diagnostic role calls update API directly | Blocked at enforcement side |
| Writer edits granted field | Succeeds and produces evidence |
| Writer edits another field or resource | Blocked by scope |
| Read-only user tries to fetch write credentials | Cannot obtain via vault, logs, or out-of-need configs |
| Write permission exists via another group or role | Effective permissions identified and handled |
| Write permission duration ends | Permissions, sessions, and tokens handled per design |
| Log-sending workload tries to delete history | Lacks capability if design requires send-only |
| Alternative access paths outside PAM | Also obey limits or are managed as exceptions |

This section describes verification criteria for an actual deployment, without requiring commands to be run from the lesson.

### 10.3. Transitioning with an Operational Plan

Removing broad permissions immediately before understanding dependencies can cause outages. Choose scope, roll out with control, and define how to handle legitimate tasks that get blocked.

Temporary or rollback plans for permissions must have an owner, scope, and expiration. Re-enabling full permissions indefinitely undoes the designed separation.

## 11. Exceptions and Emergency Operations

Some incidents require investigation with unknown root cause or operations outside standard permission sets. Those cases need an accountable exception request rather than quietly turning a read-only account into a permanent admin.

Exception details should include reason, resource, user, additional permissions, duration, termination conditions, and evidence to collect. When expanding scope, evaluate both sensitive data that may be read and state that may be modified.

If using break-glass or emergency access, define activation conditions, authentication that still works when primary components fail, and a post-incident review process. Emergency paths should not become regular write workflows.

Approval does not replace technical boundaries. An approver agreeing to a parameter change does not mean the system may grant permission to edit all resources without documenting the broader scope.

## 12. Evidence and Management Metrics

### 12.1. Linking Decisions to Actions

Evidence should connect:

**identity → task → granted read or write permission → resource → action → result → permission termination**.

For write operations, before-and-after state can be helpful if collected safely. Avoid dumping full data or secrets into logs just to prove a change.

For sensitive reads, record which data or scope was accessed within system logging capabilities. A "login succeeded" record does not describe what content was viewed.

The person making changes should not be able to arbitrarily delete related evidence. Permissions to read, export, administer, and retain evidence must also be separated by responsibility.

### 12.2. Tracking Effectiveness

| Metric | Interpretation |
| --- | --- |
| Identities holding permanent read and write per resource | Where continuous change capability needs review |
| Diagnostic tasks completed with appropriate read permissions | Degree of meeting needs without expanding permissions |
| Task-based write requests and renewal counts | Quality of scope and duration design |
| Out-of-need read permissions for sensitive data or secrets | Security risk and path to other privileges |
| Out-of-scope operations blocked | Evidence of control effectiveness; read alongside blocked legitimate tasks |
| Write permissions or sessions still active after task | Actual revocation effectiveness |
| Exceptions lacking owner or expiration | Lifecycle governance gap |
| Actions unlinked to an individual or workload | Accountability gap |

An increasing number of roles named `ReadOnly` does not prove write permissions decreased. Check users' effective permissions and change paths they still control.

## 13. Common Mistakes

| Practice | Issue | Better approach |
| --- | --- | --- |
| Treating read as low risk in all cases | Can expose data, secrets, or system architecture | Scope read content and conditions |
| Only hiding edit controls in the UI | APIs or other paths may still allow updates | Enforce authorization at request processing |
| Separating role names while keeping inherited write rights | Effective permissions still allow changes | Review groups, policies, and role-switching paths |
| Granting full write to edit one field | Impact scope exceeds the task | Narrow update endpoint or enforcement mechanism |
| Allowing reads of write account secrets | Bypasses initial read-only role | Separate vault permissions and protect secret sources |
| Bundling write with delete and permission granting | Increases risk of data destruction or privilege expansion | Classify actions by impact |
| Using only JIT for very broad permissions | During activation, permissions still exceed need | Combine duration with action and resource limits |
| Closing ticket and assuming write access ended | Sessions, tokens, or processes may remain active | Confirm revocation at target system |
| Letting writers delete their own logs | Undermines evidence trustworthiness | Separate operations and evidence administration |

## 14. Practice: Building a Permission Matrix

An application has three needs:

- Support staff view request status and add notes.
- Operations engineers read logs and occasionally change one service parameter.
- An automated job reads input data and writes results to a separate area.

For each need, identify:

1. Data and metadata actually needed for reading.
2. Fields, records, or resources created or modified.
3. Whether delete, execute, and admin permissions are needed.
4. Where limits are enforced.
5. Indirect permissions via credentials, groups, configs, or pipelines.
6. Write grant conditions and termination method.
7. Evidence for legitimate actions and denied actions.

Then choose one scenario where a read-only user could view secrets or a writer could modify a component running with high privileges. Describe how to narrow the impact path while still meeting the task.

The goal is an implementable and verifiable matrix. If the platform does not yet support a required limit, document the gap and compensating controls instead of labeling a broad permission "read-only" or "narrow write."

## 15. Takeaways

Separating read and write permissions starts from understanding what content is viewed, what state is modified, and permission administration capabilities. Read permissions can be sensitive; write permissions must be split by task, resource, and impact level.

In PAM, diagnostic flows and change flows can have different conditions, with just-enough write permissions and clear durations. Real effectiveness depends on enforcement points, indirect permissions, session termination, and evidence linking identity to action.
