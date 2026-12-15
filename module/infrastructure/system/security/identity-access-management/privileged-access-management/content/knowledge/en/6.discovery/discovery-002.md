# Hidden Privilege Discovery

## Lesson Objectives

In the **Discovery** chapter of Privileged Access Management (**PAM**), hidden privilege discovery is the process of finding capabilities that an identity can exercise but are not yet fully reflected in the permission inventory under review. Targets include administrative accounts, service accounts, workloads, and access paths to sensitive infrastructure.

Hidden privileges commonly form from nested groups, inheritance, trust relationships, credentials, or the ability to control a component running under a stronger identity. They can exist within valid configurations; they are not necessarily backdoors or indicators of compromise.

After this lesson, you will be able to:

- Distinguish directly assigned permissions, effective privileges, and indirect privileged capabilities.
- Trace privilege acquisition paths across groups, roles, secrets, workloads, and operational tools.
- Document conditions, evidence sources, and observability limits for each privilege path.
- Verify findings without performing disruptive actions in production.
- Turn findings into inputs for least privilege, JIT/JEA, vaulting, credential rotation, and session monitoring.

## 1. What Is a Hidden Privilege and Who Is It Hidden From?

**A hidden privilege is a capability not clearly visible from the current management perspective, even though it may be created by one or more access relationships.** The word "hidden" describes a visibility gap, not a distinct permission type across platforms.

For example, a PAM inventory lists account `ops-minh` as having no database admin role. However, this account can edit a backup job that runs under a service account with database admin privileges. If editing allows changing the executed command and lacks adequate control boundaries, this is an indirect privilege path requiring investigation.

The same privilege may be obvious to an operations team yet missed during an IAM team review. Therefore, hidden privilege discovery requires correlating multiple data layers instead of merely searching for a flag named "admin".

### Three Concepts to Separate

| Concept | Question to answer | Example |
|---|---|---|
| Assigned permission | What did configuration grant to the subject? | Member of the operations group |
| Effective privilege | In a specific context, what does authorization actually permit? | Permitted to edit service A configuration after evaluating scope and conditions |
| Indirect privileged capability | Through intermediaries, what privilege can the subject influence or use? | Editing a workload running under a stronger account |

Effective privilege must be evaluated under target system rules. Indirect capability further requires examining data, workflows, credentials, and boundaries between systems.

## 2. Commonly Overlooked Forms

| Privilege source | Why it is easily missed | What to inspect |
|---|---|---|
| Nested groups or inheritance | Only direct members or child resources are inventoried | Group chains, parent scopes, and inheritance rules |
| Eligible roles | Only currently active roles are listed | Who can activate, who approves, conditions, and duration |
| Trust relationships | Looking only at target roles without checking who can assume them | Source principals, trusts, and permissions on relevant sides |
| Resource-based policies | Permissions do not appear in the user's role list | Which principals the resource allows and under what conditions |
| Local accounts or direct access | Reside outside central identity directories | Servers, databases, network devices, and dedicated admin paths |
| Vaults and secrets | Counting only vault access permissions | Which secrets are retrieved and how powerful those credentials are at targets |
| Workloads, pipelines, scheduled tasks | Config editor identity differs from execution identity | Who can edit code, parameters, artifacts, or runtime identity |
| Admin tools or runners | Interface looks like a narrow task | Target scope, inputs, command execution capability, and underlying credentials |
| Issued credentials and sessions | Current assignment lists do not reflect all existing state | Distributed tokens, keys, passwords, and active sessions |

Not every relationship in the table leads to privilege. Each case requires checking specific capabilities and the conditions that block or enable the path.

## 3. Modeling Privilege Paths by Capability

A single line saying "user has role X" is rarely enough to describe a hidden privilege. Use a model comprising **subject, action, object, conditions, and evidence**.

```text
Subject A
   | can modify configuration of
   v
Job B
   | executes under identity
   v
Service account C
   | permitted to write to
   v
Sensitive resource D
```

This path only becomes a practical capability of A when the relevant links actually connect. For example:

- A can edit content that affects execution behavior, not just a descriptive label.
- The modified configuration is used in a valid run.
- There is a way to trigger the job or wait for it to run under available conditions.
- Approval steps, artifact verification, or execution boundaries do not block that change.
- C's permissions are effective on the exact resource D.

If a link lacks evidence, record a **candidate privilege path**, along with what remains unverified. Do not turn speculation into a conclusion that "A already has full privileges."

### Graph Connectivity Does Not Equal Execution Capability

Graphs help locate relationships but can combine incompatible conditions. A permission applying only in a test environment does not automatically connect to a production resource. Two permissions existing at different times also do not prove a usable chain at the same moment.

Moreover, allow and deny models differ across platforms. Do not apply a single naive role-union formula to every system. Evaluate scope, conditions, authorization boundaries, and precedence rules applied at the target.

## 4. Starting from Scope and Stable Identifiers

Before collecting, clearly define:

1. Systems and environments in discovery scope.
2. Sensitive resources to protect.
3. Identity groups to examine: users, services, workloads, third parties, and emergency accounts.
4. Configuration snapshot timestamp and audit observation window.
5. Which sources are covered and which are inaccessible.
6. Accountable owners for confirming systems, identities, and findings.

Display names are not reliable identifiers for joining data. Two accounts with the same name may belong to different hosts, domains, or tenants. A deleted account name may be reused for a new subject.

Records should store stable platform-provided identifiers along with their context, such as directory/domain/tenant, host, or target system. When mapping one person to multiple admin accounts, keep each account's technical identifier separate.

If an owner has not been identified, record an undetermined status. Do not assign ownership based solely on account prefixes or group names.

## 5. Collecting from Relevant Control Layers

### 5.1. Identity and Grant Layer

Collect group memberships, role assignments, eligible privileges, trust relationships, and resource policies. For inherited structures, identify where permissions originate and how far they propagate.

Check permissions to manage those relationships as well. Someone without a sensitive role who can edit membership of a group holding that role may have a self-elevation path.

### 5.2. Operating System and Platform Layer

Examine local accounts, admin groups, privileged task execution rights, service modification rights, and permissions on files or configs used by privileged processes. The goal is to determine who can alter the behavior of components running with higher privileges.

Do not treat every file write permission as an administrative path. Check whether the file is actually read or executed, when it is used, and whether integrity checks or protection boundaries exist.

### 5.3. Workload and Deployment Chain Layer

Check who can modify pipelines, job definitions, artifact references, deployment parameters, workload identities, and runners. Distinguish editing permissions from merging, approving, running, and releasing.

Someone allowed to edit code in a personal branch cannot necessarily alter production deployment content. Conversely, permission to modify shared runner configuration can impact more workloads than a single release permission.

### 5.4. Secrets and Credential Layer

Examine who can read, export, sync, reset, or rotate credentials; who can modify vault policies; and what capabilities the target account has.

Do not pull secret values into the discovery inventory. Use secret reference IDs, credential types, owners, target usage, and needed lifecycle metadata. If technical verification is needed, use a controlled flow and avoid writing secrets into logs or records.

### 5.5. Audit and Session Layer

Audit logs show how privilege paths have been used, but do not replace reading configurations. Privileges can exist without being used during the observation window.

When a PAM broker or session recording mechanism exists, correlate the initiating identity, credential used, and target principal. A recorded session does not by itself prove all direct access paths to the target are covered.

## 6. Tracing in Both Directions

**Starting from a subject** answers what an account can do. **Starting from a sensitive resource** answers who can impact that resource.

Example with a production database:

```text
Production database
    ^
    | account with administrative privileges
    |
Service account db-maint
    ^                         ^
    | uses credential         | can reset or rotate credential
    |                         |
Maintenance job           Credential management group
    ^
    | can modify execution logic
    |
Job operations group
```

Exporting only the list of users with direct admin roles on the database misses the subjects controlling the job or managing the credential.

For each branch, ask further:

- Who can modify the group or policy allowing this action?
- Are there local access paths or credentials outside PAM?
- Which other services share the intermediate principal?
- Which conditions restrict resource, time, or access source?
- Is there evidence of boundaries preventing permissions from combining?

Prioritize paths ending at sensitive resources and capabilities to alter policies, identities, or audit evidence. In large systems, traversal depth limits must be recorded as coverage limits; do not interpret "not found within scanned depth" as "does not exist."

## 7. Contexts Prone to Misinterpretation

The examples below are questioning guides, not automatic conclusions for every configuration.

| Context | Discovery question | Hasty conclusion to avoid |
|---|---|---|
| Windows or directory | Who can modify group membership, task config, services, or admin-related objects? | Every attribute write right equals full domain admin |
| Linux or Unix | Who can run privileged tasks and who can modify programs, scripts, or configs those tasks use? | Permission to run one command means ability to run any command |
| Kubernetes | Who creates or edits workloads, which service account do workloads use, and what controls restrict them? | Pod creation rights always mean cluster admin |
| Cloud IAM | Who can assume roles, attach identities to workloads, or modify policies and trusts? | One-sided permission is enough to assume any role |
| CI/CD | Who can alter executed content, artifacts, runners, or release credentials? | Repository read access equals production release capability |
| Vault | Who can retrieve or rotate secrets of a stronger principal? | Having a vault means credentials have no direct usage path |
| Databases or network devices | Are there local accounts, inherited roles, or auth integrations outside the central directory? | IdP lists reflect full target permissions |

Confirmation must rely on configuration and behavior of the specific system. For conditional permissions, record both the conditions and who can modify those conditions.

## 8. End-to-End Example: Account Without Direct Production Roles

In the initial inventory, account `ops-lan` belongs only to `automation-maintainers`. The review team assumes this account has no production privileges because it holds no database role assignments.

Discovery gathers the following illustrative evidence:

1. `ops-lan` is a valid member of `automation-maintainers`.
2. This group can edit the contents of maintenance task `inventory-maint`.
3. The task runs on a schedule under identity `svc-inventory-maint`.
4. The task retrieves credentials from a vault to access the production database.
5. The corresponding database account currently holds broad administrative privileges.

This is still a candidate chain. The analyst must confirm:

- Does task edit permission cover the command or executable code?
- Is there an independent review step before changes take effect?
- Can the job use the credential for arbitrary actions or only through a restricted interface?
- What permissions does the target account actually hold?
- Are there source, network, time, or runtime constraints breaking the chain?

Suppose configuration evidence confirms the group can modify execution logic, the job runs automatically on schedule, and there is no independent approval for that change. Then there is grounds to record an indirect privilege path from `ops-lan` to the database.

### How to Describe the Finding

> At the configuration snapshot time, members of `automation-maintainers` can alter the logic of task `inventory-maint`. This task uses credentials of a production database admin account. The privilege path was not reflected in the group members' permission inventory; business need must be confirmed, capabilities narrowed, and associated credentials managed.

This description states the mechanism and scope. It does not claim the account abused privileges or read data when evidence is lacking.

### Impact of the Finding on PAM

The remediation team may consider separating task editing rights from approval rights, restricting service account actions, and using separate identities per task. If occasional operational needs exist, appropriate JIT or JEA can be designed.

Simply vaulting the credential does not address the permission to edit the job using that credential. Simply recording user account sessions may also fail to cover automated runs under the service identity.

## 9. Verifying Without Creating Unintended Impact

Discovery needs to substantiate privilege paths with an appropriate level of evidence. It is not necessary to log in with sensitive credentials or perform destructive actions just to prove risk.

A verification sequence can be:

1. **Configuration correlation:** confirm each relationship, identifier, scope, and timestamp.
2. **Condition evaluation:** check approvals, durations, source restrictions, deny policies, and relevant execution boundaries.
3. **Use platform evaluation features:** if available, use permission checkers or simulators and note their supported scope.
4. **Confirm with owners:** clarify how the component actually operates and steps not visible in data.
5. **Execution checks when needed:** use safe environments, data, and actions within authorized scope.

Simulators may not fully model applications, current sessions, external policies, or credential retrieval flows. Results for a single API call also do not automatically prove an entire application chain.

### Certainty Classification

| Status | Meaning |
|---|---|
| Candidate / Suspected | Partial relationships observed, but missing links or conditions |
| Supported by configuration | Configuration evidence exists for evaluated links and conditions |
| Observed in use | Audit shows the privilege path was used in a defined context |
| Blocked in tested context | Verified boundaries prevent the path under specific conditions |
| Insufficient data | Sources or coverage do not permit a conclusion |

"Observed in use" does not mean abused. "Blocked" also does not prove no other path exists. Always include context, timestamps, and limits of the conclusion.

## 10. Do Not Overlook Existing Credentials and Sessions

Current grant state is only part of discovery. Distinguish:

```text
Permission to get credential or activate role
                  |
                  v
Issued credential / token
                  |
                  v
Active session or connection
                  |
                  v
Permission changes or newly created credentials
```

For example, an account lost secret read permission in the vault, yet previously retrieved a long-lived key. If the key remains valid on the target system, current vault permissions do not reflect remaining capabilities.

Questions to document include:

- Is there evidence credentials were distributed, copied, or used elsewhere?
- Are there accounts or keys at the target outside expected management mechanisms?
- Are there active sessions holding privileges granted prior to a change?
- Can credentials be used directly, bypassing the broker or session recording?
- Were principals, keys, or permission changes created by prior privileges that need further investigation?

Do not assume every token retains privileges until expiration. Permission evaluation, revocation, and session termination depend on the platform. Record what was verified and what remains to be checked.

Information about credentials and sessions must be protected as sensitive data. Discovery records store needed references, not usable passwords, private keys, or tokens.

## 11. Writing a Finding So Others Can Act on It

A useful finding needs enough detail for someone else to reconstruct the reasoning without guessing from role names.

| Field | Content to store |
|---|---|
| Finding ID | Stable identifier for tracking |
| Source subject | ID, identity type, and system scope |
| Owner | Accountable person or team; record undetermined if missing |
| Target capability | Sensitive action and resource that could be impacted |
| Privilege path | Each intermediate relationship, direction, and scope |
| Conditions | Approvals, duration, source, environment, and applicable boundaries |
| Evidence | Snapshot, policy, audit references, and timestamps |
| Verification level | Candidate, supported by configuration, observed, or insufficient data |
| Limitations | Missing sources, unchecked conditions, remaining inferences |
| Next action | Owner, priority, due date, and how to verify remediation |

The following example is an **illustrative record model**, not configuration for a product:

```yaml
finding:
  id: pam-discovery-example-002
  source_identity: directory-A/ops-lan
  owner: automation-operations
  target: production/inventory-database
  capability: indirect-database-administration
  path:
    - relation: member-of
      target: automation-maintainers
    - relation: can-edit-executable-task-content
      target: inventory-maint
    - relation: executes-as
      target: svc-inventory-maint
    - relation: uses-credential-reference
      target: vault/inventory-maint-db
    - relation: authenticates-as
      target: database/inventory-maint-admin
  verification: supported-by-configuration
  evidence_ref: protected-evidence/example-snapshot
  limitations:
    - historical-credential-copies-not-fully-inventoried
  next_action: confirm-need-and-design-reduced-privilege
```

Each relationship in a real record must link to corresponding evidence. If data was captured at different times, check whether the links coexisted during the conclusion window.

## 12. Prioritizing and Handing Off Findings

Prioritization should be based on impact, feasibility of the privilege path, and control strength—not merely edge count in a graph.

Findings that typically require early review include:

- Paths to managing IAM, trusts, credentials, or other principals.
- Ability to modify audit logs, backups, or recovery mechanisms.
- Standing production privileges held by subjects with broad access origins.
- Shared credentials or those lacking clear ownership.
- Paths bypassing JIT, vaults, approvals, or session recording.
- Ability to create persistent privileges from a short-lived privileged session.

Severity and certainty are distinct attributes. A candidate path with very high impact still warrants priority verification, though it should not yet be reported as a proven path.

Discovery does not automatically mean immediate revocation. Handoff must account for business owners, legitimate need, and operational dependencies. If signs of active abuse appear, escalate to incident response and appropriate evidence preservation instead of waiting for periodic reviews.

### Mapping to PAM Controls

| Finding | Suitable remediation direction | Post-remediation verification goal |
|---|---|---|
| Indirect group with broad privileges | Fix group relationships or narrow roles and scopes | No equivalent path remains via another group |
| Overly broad activation rights | Narrow conditions, duration, and approval authority | Subject cannot alter conditions to re-grant access |
| Task tool accepting arbitrary input | Design JEA with restricted actions, parameters, and targets | Inputs do not reopen out-of-scope execution |
| Secret leading to strong account | Reduce target privileges, separate identities, control issuance and rotation | Old credentials and direct usage paths are handled |
| Workloads sharing a broad identity | Separate identities and restrict who edits workloads | Workloads no longer share capabilities beyond need |
| Old sessions retaining sensitive capabilities | Handle sessions per platform mechanism | Privileges can no longer be used per revocation goal |

JIT reduces active duration, yet you must still examine who is eligible to activate and who controls approval. Vaulting controls credentials, yet target account privileges and permissions to edit workloads using those credentials still need evaluation.

## 13. Mistakes That Cause Missed or Inflated Findings

### Searching Only for Roles Named "Admin"

Role names may not reflect capabilities. Permissions to edit policies, rotate credentials, alter privileged code, or manage groups can create major impact without carrying an administrative name.

### Treating Every Graph Edge as a Guaranteed Escalation Step

Edges may lack conditions, cross incompatible scopes, or describe read-only visibility. Verify action semantics and boundaries between steps.

### Relying Solely on Usage Logs

Absence of events may mean unused so far, missing logs, or an observation window shorter than a task cycle. An unobserved privilege can still exist and pose risk.

### Treating Stale Snapshots as Current State

Group memberships, policies, secrets, and workloads can change. Findings must record timestamps and be re-verified before making critical changes.

### Double-Counting Multiple Paths to the Same Capability

One account can reach the same resource via several paths. Store both the end capability and each separate path. Removing one path is insufficient if another still grants the same capability.

### Treating Revocation of One Binding as Complete

Check alternative paths, issued credentials, and active sessions. Completing discovery of one path does not mean privilege reduction is complete.

## 14. Practice Analyzing a Small Dataset

Suppose a system provides the following information:

1. User `A` has no direct production roles.
2. `A` can edit the description of job `X`, but cannot edit commands, parameters, or artifacts.
3. `A` can add members to group `Y`.
4. Group `Y` is eligible to receive a production maintenance role after approval by an independent team.
5. `A` can read an old secret; it is unverified whether the secret still works at the target.
6. There are no usage logs for the maintenance role during the observation window.

### Sample Analysis

**Job `X`:** current data does not show `A` controls execution content. Do not conclude a path using the job's identity solely from description-edit rights. If other attributes have impact, gather additional evidence.

**Group `Y`:** `A` can alter the set of subjects eligible for the role. This is a sensitive capability to document. Independent approval is a condition of the privilege path; there is not yet basis to say `A` can self-activate the production role.

**Old secret:** there is a candidate path via credential. Verify the target account, privileges, and credential state through an appropriate workflow without copying the secret into the record.

**No logs:** reflects only the observation window and known coverage. It does not eliminate existing grant relationships.

### Additional Evidence Needed

- Exact identifiers and scopes for `A`, `X`, `Y`, and the target role.
- Evidence of permission to manage group `Y` membership.
- Approval mechanism and who can modify that mechanism.
- Credential reference, owner, and consuming system.
- Audit observation window, present and missing event types.
- Separate verification status for each privilege path.

## 15. When Is a Discovery Run Ready for Handoff?

A discovery run is ready for handoff when scope and results are clear enough for recipients to continue work:

- Identities and resources are identified within the right systems.
- Data sources used and uncovered gaps are explicitly recorded.
- Each finding states the end capability, intermediate path, and conditions.
- Evidence carries timestamps and corresponding verification levels.
- Owner or owner-undetermined status is indicated.
- No credential values are placed in records.
- Findings are linked to business-need confirmation, privilege reduction, or further investigation.

You cannot guarantee finding every hidden privilege in a single scan. Update discovery when groups, trusts, policies, workloads, credentials, or owners change. Tracking new and reappearing privilege paths helps sustain results after narrowing access.

The core principle is examining **who can control what, through which intermediaries, under what conditions, and based on what evidence**. This lens brings the PAM inventory closer to the real capabilities of admin accounts, service accounts, and sensitive infrastructure.
