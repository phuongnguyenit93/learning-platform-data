# Separating Configuration and Operational Permissions

## Lesson Objectives

In the **Least privilege** chapter, separating configuration and operational permissions means designing permission sets so that **changing how a system behaves** and **performing approved tasks on the system** do not by default reside in the same general administrative permission.

Within **Privileged Access Management (PAM)**, this separation applies to administrative accounts, service accounts, and sensitive infrastructure components. Actual permissions, usage paths, credentials, grant duration, and evidence must be controlled, rather than merely creating two differently named roles.

After this lesson, you can:

- Distinguish configuration permissions from operational permissions by actual capability.
- Identify paths that turn operational permissions into configuration modification or arbitrary execution.
- Design roles, change workflows, and automated tasks according to least privilege.
- Combine JIT/JEA, vault, credential rotation, and session monitoring.
- Define evidence for auditing, investigating, and handling out-of-process changes.

## 1. How Do the Two Permission Types Differ?

### Configuration Permissions

Configuration permissions allow altering rules, parameters, or components that determine system behavior.

Examples:

- Editing service definitions, executables run, or startup parameters.
- Changing IAM policies, ACLs, or trust relationships.
- Modifying network settings, log destinations, and backup policies.
- Altering deployment structures, workflows, or management code.
- Choosing secrets, identities, or keys a workload can use.

### Operational Permissions

Operational permissions allow executing tasks within an established framework.

Examples:

- Viewing status of an assigned service.
- Restarting a service under allowed conditions.
- Running a controlled maintenance task.
- Triggering a backup job with a defined scope.
- Monitoring and confirming deployment results.

This boundary depends on architecture and tasks. A "rerun job" button can be a narrow operational action if it only runs a fixed definition; it can also be equivalent to configuration permission if the caller can change the program, identity, or execution target.

Therefore:

> Classify permissions by what a subject can cause to change, not merely by button names, commands, APIs, or user titles.

## 2. Why Separate Them?

### 2.1. Reduce the Blast Radius of Operational Accounts

On-call operators may need to observe and handle routine incidents without needing to modify security policies or change code running with high privilege.

If the same account holds all capabilities, a mistake or compromise can affect both service state and the mechanisms governing what the service is permitted to do.

### 2.2. Keep Changes Reviewable and Traceable

Changing configuration through a versioned flow helps reconcile intent, acceptance decisions, and actual state.

Conversely, if everyone can edit production directly using the same credential used for operations, actual configuration may diverge from reviewed configuration without clear evidence.

### 2.3. Limit Self-Expansion of Privileges

Someone permitted to operate a tool who can also modify that tool's policy or code can defeat the initial boundaries.

For example, an interface allowing "restart service A" is no longer a narrow boundary if the user can edit service A's definition to run any program.

### 2.4. Support Response and Recovery

Knowing which configuration was accepted and who performed which operation gives responders a basis to:

- Distinguish expected changes from out-of-process changes.
- Isolate affected permissions and credentials.
- Choose a recovery state.
- Confirm unauthorized change paths have been addressed.

Separating permissions does not guarantee accepted configurations are always correct. Change content still needs review commensurate with impact.

## 3. Separate Capabilities, Not Necessarily Split into Two Teams by Default

One team may both develop configurations and own operations. Separating permissions does not force every task through two independent departments.

Distinguish three layers:

| Layer | Question | Example |
| --- | --- | --- |
| Permission-set separation | Which capabilities does the system allow? | Operational role cannot edit service definition |
| Usage-condition separation | When and in what context can permissions be used? | Configuration permission activated only for a time-bounded change |
| Decision-accountability separation | Who proposes, accepts, and executes? | Sensitive changes require another reviewer per policy |

Two accounts owned by the same person can separate context, but do not inherently create independent review. If policy requires an approver different from the proposer, switching accounts does not satisfy that requirement.

Conversely, having two separate teams may still fail to create real separation if both share an admin account and can edit all policies.

## 4. Map Actions Before Designing Roles

Do not start with two very broad roles named "Config Admin" and "Operator." First list actions, resources, parameters, and consequences.

| Action | Initial classification | What to clarify |
| --- | --- | --- |
| View service A status | Operational | Does output expose secrets or sensitive data? |
| Restart service A | Impactful operational | Can program, parameters, or execution identity be altered? |
| Edit service env vars | Configuration | Does it change credentials, targets, or security behavior? |
| Change service replica count | Configuration or operational per design | What are scope, limits, cost, and availability impacts? |
| Run fixed maintenance job | Operational | Can out-of-scope targets be chosen or arbitrary input passed? |
| Change job definition | Configuration | Who reviews and which identity runs the new definition? |
| Restore backup | Sensitive operation needing separate control | Does it overwrite data or create copies in less protected places? |
| Edit audit policy | Security configuration | Can it blind observability or alter evidence? |
| Grant permissions to others | Permission admin | Can it self-expand scope or bypass separation of duties? |

Not every operational task is low risk. Terminating sessions, failing over, restoring, or mass-restarting can heavily impact the business.

Some operations can be bounded by scope and conditions instead of requiring the same process as every configuration change. Handling must be based on actual capability and impact.

## 5. Paths That Erode Authorization Boundaries

### 5.1. Operating While Also Editing What Runs

Someone might only be allowed to start a service, yet have write access to:

- The service's program file or script.
- Configuration files determining the program and arguments.
- Directories allowing replacement of components loaded by the service.
- Artifacts or repositories pulled at startup.

Then, starting the service can trigger content modified by that very person. Check write permissions across the entire related path, not just one obvious file.

### 5.2. Overly Flexible Operational Parameters

A "run job" API may accept resource names, paths, commands, or execution identities supplied by the caller.

If parameters are not properly constrained, the API becomes a configuration or arbitrary-execution interface. Design accepted actions and value sets around the task, rather than relying on a "maintenance" label.

### 5.3. Modifying Control Mechanisms

Boundaries weaken if users can:

- Edit their own role or add themselves to stronger groups.
- Alter approval policies.
- Edit code of high-privilege admin tools.
- Change the principal used by a pipeline.
- Alter vault credential issuance conditions.
- Disable auditing or redirect logs somewhere they fully control.

These capabilities must be inventoried as indirect privilege paths.

### 5.4. General Admin Paths Going Out-of-Band

A narrow operational UI is insufficient if the same user still holds credentials to open an admin shell, call broad APIs, or connect directly with a strong account.

Equivalent access paths must be controlled and exceptions managed. Hiding configuration edit buttons in the UI is not a complete authorization mechanism.

### 5.5. Configuration Copies Containing Secrets

Permission to read configuration may simultaneously grant reading credentials. If those credentials have system-modification rights, a "read-only" permission can open another admin path.

Separate secret values from non-sensitive configuration where appropriate, constrain secret retrieval, and evaluate permissions of referenced credentials.

## 6. A Capability Separation Model

Consider application service A in production. Roles can be designed with the following intent:

| Role | Intended capability | Limits to enforce |
| --- | --- | --- |
| Configuration proposer | Author changes in version control | Cannot edit production directly or bypass acceptance |
| Appropriate reviewer | Evaluate changes per authority | Do not treat a click-approve as a substitute for content review |
| Configuration applier identity | Push accepted version to right resource | Cannot take arbitrary content or targets from untrusted callers |
| Operator | View status, run allowed task set | Cannot modify definitions, programs, identities, or permissions |
| Security manager | Manage assigned policies | Control self-granting and audit impact |
| Evidence viewer | Reconcile requests, changes, and actions | Restrict reading sensitive data and modifying evidence |

This is a reference model, not a requirement that every system have exactly six roles.

One person may hold multiple responsibilities if policy allows. However, specify when each permission needs activation and which cases require independent decisions.

### The Configuration-Applier Identity Is Also a Privileged Identity

Separating configuration authors from production usually leads to pipelines or automated services holding permissions to apply changes. Privileges do not disappear; they move to a subject that must be managed.

Protect:

- Pipeline code and configuration.
- Allowed artifact sources or versions.
- Conditions for receiving credentials.
- List of target resources.
- Ability to modify check and approval steps.
- Execution runtime and parties able to run code within it.

If a user can edit the pipeline to bypass all checks, withholding direct production credentials from them does not create an adequate boundary.

## 7. End-to-End Example: Configuring and Restarting Service A

### Initial Design

The on-call operations group uses a shared admin account to:

- View status.
- Edit configuration.
- Replace startup scripts.
- Restart the service.
- Change access permissions and log destinations.

This design makes it difficult to bound the impact of a single login. The need to restart the service brings along permissions to change both execution mechanisms and evidence.

### Narrowed Design

An improved direction:

1. Each person uses a personal identity in the request flow.
2. The operational role only has assigned tasks on service A.
3. Configuration and scripts are version-controlled with separate edit permissions.
4. An automated identity applies accepted versions to production.
5. Operators cannot edit programs, files, or directories determining execution content.
6. Higher-impact permissions go through a separate request or appropriate emergency flow.
7. Audits link person, task, session, and active configuration version.

### Intent-Level Policy Description

The following example **is not a configuration to load into a specific product**:

```yaml
operation_access:
  actor: application-a-operator
  target: production/application-a
  allowed_actions:
    - view-approved-status
    - restart-fixed-service-definition

operation_constraints:
  executable_definition: protected
  runtime_identity: fixed-by-approved-configuration
  caller_supplied_command: not-accepted
  target_selection: limited-to-application-a

configuration_access:
  source: version-controlled-configuration
  apply_identity: application-a-config-applier
  accepted_revision: required
  production_write: limited-to-apply-workflow

evidence:
  correlate:
    - access-request-id
    - personal-or-workload-identity
    - operation-session-id
    - applied-configuration-revision
    - action-result
```

Values in the example only express requirements. On implementation, map them to permissions and conditions the system actually supports, then check direct edit or invocation paths.

### What Still Needs Control

Even without editing configuration, an operator can still cause disruption by restarting too frequently or at inappropriate times.

Rate limits, scope, operational conditions, or procedures for bulk operations may be needed. Separating configuration permissions does not make operational actions harmless.

## 8. Controlled Configuration Change Flow

A conceptual flow:

```text
Propose change
       |
       v
Check scope and content
       |
       v
Acceptance decision per authority
       |
       v
Select exact version / artifact
       |
       v
Authorized identity applies to exact resource
       |
       v
Confirm actual state and operational outcome
       |
       v
Retain evidence, handle drift or roll back
```

Protect continuity between reviewed content and actually applied content. If after acceptance someone can still swap artifacts or change targets without re-checking, the initial decision may no longer cover the real operation.

Signatures, hashes, or version identifiers can help verify content and origin depending on the mechanism used. They do not by themselves prove the configuration is functionally correct or outage-free.

### Drift Between Desired and Actual Configuration

Direct changes during incidents can leave actual configuration different from the managed version.

Actions needed:

- Detect drift.
- Determine whether the change was authorized.
- Record reason and performer.
- Evaluate whether to keep, formalize into configuration, or revert.
- Avoid blind synchronization that wipes out an emergency change still needed.

Drift management is part of lifecycle control, not just finding and overwriting every difference.

## 9. JIT/JEA and Credentials per Flow

### 9.1. JIT: Granting Permissions per Task

Configuration permissions can be activated only during a change window. Some operational permissions may also need incident-based granting rather than permanent existence.

Requests should state:

- Person or workload.
- Resource and environment.
- Action, content, or relevant version.
- Reason and duration.
- Termination conditions and session handling.

Expiration in the PAM system does not implicitly close all sessions or revoke all target tokens. Understand the target system's behavior.

### 9.2. JEA: Limiting the Action Set

JEA helps turn a generic "need admin" request into sufficiently narrow tasks. For example, allowing only fixed operations on service A instead of a full shell.

However, verify:

- Who can edit task definitions?
- Do parameters allow escaping scope?
- Under which identity does the task run?
- Can content loaded by the task be modified?
- Is there a path using credentials to bypass the task interface?

JEA here is the principle of constrained administration; implementation mechanisms depend on the platform.

### 9.3. Vault and Rotation

Credentials for operations, configuration application, and security management should be governed along appropriate boundaries. If every flow still uses the same all-powerful credential, UI separation may not hold at the target system.

Vaults help protect and distribute secrets, but do not automatically narrow a credential's permissions. Manage:

- Owner and purpose.
- Parties permitted to retrieve or use the credential.
- Permission scope at target.
- Copies and dependents.
- Rotation, revocation, and verification methods.

Changing operational credentials does not fix an open direct configuration-edit path. Conversely, removing config-edit permissions does not automatically revoke admin credentials that were already copied.

## 10. Evidence for Audit and Incident Response

Distinguish evidence of **configuration changes** from evidence of **operational actions**, then correlate them when needed.

| Evidence group | What to clarify |
| --- | --- |
| Permission request | Subject, purpose, scope, timing, decision |
| Configuration change | Content or version identifier, proposer, acceptance decision |
| Application | Execution identity, target resource, actual version, time, and result |
| Operation | Human or workload, task, safe parameters, session, and result |
| Permissions and credentials | Granted permissions, credential issuance path, change or revocation events |
| Drift and exceptions | Out-of-band changes, reason, accountable person, remediation deadline |
| Evidence protection | Who views, edits, deletes, or changes log collection config |

For instance, after restarting a service, one may need to know which configuration version the service used. Knowing only "user A restarted" is insufficient if configuration was edited beforehand.

Conversely, an accepted change does not prove it was applied to the right target or operates successfully.

### Do Not Turn Evidence into a Secret Leak

Configurations, command lines, environment variables, and task outputs may contain sensitive data. Choose appropriate detail levels, mask where feasible, and restrict viewers.

Do not deliberately log full passwords, tokens, or keys to aid investigations. Use reference identifiers and safe correlation data.

Interactive session recordings also do not necessarily cover APIs or automated tasks. Supplement with auditing suited to each execution path.

## 11. Emergency Cases and Small Teams

### Emergency Changes

Incidents may require fast configuration changes to restore service. An emergency flow can allow stronger permissions under defined conditions, instead of leaving permissions open indefinitely.

Clarify:

- Who can activate it and under what circumstances.
- Scope, duration, and credentials used.
- Alerts and evidence.
- Session handling and post-use revocation.
- Review and bringing actual configuration back under management.

The emergency procedure must remain available when primary components fail. Do not depend entirely on the exact component needing recovery without a suitable fallback.

### Small Teams

One person may both author configurations and handle on-call operations. Risk can still be reduced via:

- Task-narrow roles.
- Activating configuration permissions only when needed.
- Versioning and evidence.
- Restricting apply paths and resource scope.
- Independent review for changes of necessary impact level.
- Documenting exceptions with owner and expiration.

If desired separation cannot be met, describe limitations and compensating controls. Do not call self-approval using another account an independent approval.

## 12. Implementing Separation While Preserving Operability

An approach may include:

1. **Inventory actual actions.** Identify routine tasks, configuration changes, and high-impact operations.
2. **Find dependencies and indirect paths.** Include files, code, workflows, principals, and credentials.
3. **Design task-based permission sets.** State resources, parameters, duration, and delegation rights.
4. **Establish the configuration flow.** Protect content, acceptance decisions, applier identity, and targets.
5. **Establish the operational flow.** Allow required tasks without enabling edits to the control boundaries themselves.
6. **Confirm allowed and restricted capabilities.** Test that legitimate tasks work and unwanted config paths are addressed.
7. **Transition credentials and revoke old permissions.** Plan for dependent tools, services, and active sessions.
8. **Track exceptions, drift, and new needs.** Update permissions via process rather than permanently expanding them after each incident.

When validating the design on real systems, useful scenarios include:

| Scenario | Expected design outcome |
| --- | --- |
| Operator views status of assigned service | Succeeds within allowed data scope |
| Operator runs fixed task | Succeeds when conditions are met |
| Operator edits definition or execution identity | Restricted if task does not allow it |
| Operator selects out-of-scope resource | Restricted |
| User edits pipeline to bypass acceptance decision | No unauthorized path exists |
| Task completes | Permissions, credentials, and sessions handled per policy |
| Emergency change detected | Has evidence, owner, and drift handling plan |

This table is a practice guide for learners, not an assertion that all systems share identical enforcement mechanisms.

## 13. Self-Assessment Scenario

A team creates an "Operator" role only allowed to invoke the restart task for service A. However:

- Members of the role can edit the startup script.
- The task has a parameter selecting the script path.
- The configuration-apply pipeline uses a full-privilege credential.
- The same person can edit the pipeline and change-acceptance policy.
- Logs only record "restart succeeded," without configuration identifier.

### Analysis

**Permission to edit executable content:** users can change what runs even though the operational API has a narrow name.

**Out-of-scope parameters:** choosing an arbitrary path means the task is no longer tied to a fixed definition.

**Overly broad automated identity:** full-privilege credentials increase impact if the pipeline is modified or the runtime compromised.

**Unprotected decision boundary:** someone editing content can also alter the mechanism requiring acceptance.

**Context-missing evidence:** not knowing which version ran makes reconciling intent with reality difficult.

### Improvement Direction

- Protect scripts, configs, and locations that can alter executable content.
- Constrain the task to fixed definitions and required parameter sets.
- Narrow the apply identity's permissions by resource and action.
- Protect workflows, version sources, and acceptance policies.
- Control direct admin paths and out-of-band credentials.
- Correlate request, subject, config version, task, and result.
- Have procedures for emergency changes, revocation, and recovery.

If an operational task genuinely requires editing configuration, create a task with clear scope and conditions for that need, instead of quietly opening all permissions on the operational role.

## 14. Key Takeaways

- Configuration permissions alter how a system works; operational permissions execute tasks within a defined framework.
- Classify by actual capability. A task with editable parameters or executable content can become an indirect configuration permission.
- Role separation must accompany controls over files, workflows, principals, policies, and direct access paths.
- An automated identity applying configuration is a privileged identity needing least privilege, managed credentials, and evidence.
- JIT limits time; JEA limits actions; vault and rotation manage access media.
- Evidence must correlate **who changed what config, who ran which task, on which version and resource, with what permissions, and with what outcome**.
