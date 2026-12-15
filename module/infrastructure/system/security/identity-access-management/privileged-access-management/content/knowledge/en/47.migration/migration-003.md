# Migrate Local Admin

## 1. The Challenge of Moving Local Admin Accounts into PAM

An organization may have used local administrator accounts for years before deploying Privileged Access Management (PAM). Passwords were set during machine provisioning, shared among technicians, or stored in deployment tools. Some accounts also run services, scheduled tasks, or backup tools. Therefore, bringing them into PAM is not just creating records in a vault.

Migrating local admin accounts means moving accounts with administrative privileges on individual machines into a controlled mechanism: accurately identifying accounts and assets, assigning accountable owners, managing credentials, controlling users, verifying rotation, and preserving recovery capability. The transition is only meaningful when legacy access methods are also addressed.

For example, a vault record named `APP-021\support-admin` does not yet prove that:

- It points to the right machine and the right account.
- The credential in the vault still matches the credential on the machine.
- The rotation policy is actually in effect.
- Technicians are using individual identities and approval workflows.
- Legacy scripts have stopped using the shared password.
- Access can be recovered if the connector or management network fails.

The goal of this lesson is to build a transition process applicable across machine groups, detect dependencies early, and stop at the right point when evidence is lacking. The primary scope is operating-system local administrator accounts; domain accounts, dedicated service accounts, and SSH keys require corresponding approaches and must not be assumed to be the same credential type.

## 2. Distinguish Accounts, Privileges, and Access Paths

### 2.1. A Local Account Is Not Equivalent to All Admin Privileges on a Machine

On a Windows machine, an account in the local account database is a different object from a domain account added to that machine's Administrators group. Both can confer administrative privileges, but identity and credential management locations differ.

On Linux, administrative privileges can come from root login or from an account granted privileges via sudo. Changing the root password does not address all SSH keys, sudo policies, group memberships, or other privilege-escalation paths.

Three layers must be separated:

| Layer | Question to Answer | Example |
|---|---|---|
| Identity | Which object is being managed, on which asset? | A local account with a specific SID on a Windows machine |
| Credential | Which system manages the password or authentication factor? | The selected local password management mechanism |
| Privileges and usage path | Who can access, through which channel, and do what? | Brokered session, emergency console, temporary elevation |

A change at the credential layer does not automatically fix configurations at the other two layers. If all support staff remain standing local admins, vaulting a shared account has not met the least-privilege objective.

### 2.2. Credential Management and Privilege Reduction Are Two Separate Outcomes

For a legacy account, an organization may choose one of the following directions:

| Condition | Approach |
|---|---|
| Needed for machine recovery when centralized identity connectivity is lost | Keep recovery account with managed credential and restricted retrieval access |
| Used routinely for interactive support | Move work to individual identities and appropriate authorization mechanisms |
| Used by services or scheduled tasks | Decouple dependency onto a workload identity if feasible |
| No owner or no proven need | Investigate and process lifecycle before treating as an account to retain |
| Duplicates functionality of another account | Consolidate or eliminate under a verified plan |

JIT provides timely privilege, JEA limits executable tasks, and a vault manages secrets—each serving different needs. Choose a combination suited to the platform; do not assume enabling one PAM feature automatically achieves all three.

## 3. Define the Target State Before Moving

A clear target design prevents each operations team from interpreting "migrated" differently.

For each account to be retained, define at minimum:

1. Verified target asset and account identifier.
2. Business owner and operations team.
3. Intended purpose: interactive support, recovery, or temporary dependency.
4. Authority permitted to decide and update the credential.
5. Normal access path and recovery path.
6. Personnel permitted to request, approve, use, or reveal the credential.
7. Rotation, verification, and out-of-sync remediation procedures.
8. Conditions for removing legacy access methods.
9. Evidence to retain and acceptance sign-off owner.

Example target state:

> Each server has one approved local recovery account. Unique credentials per machine are managed by a single mechanism. Regular operations staff use individual identities through a controlled access path. Retrieving the recovery password requires dedicated authorization, justification, and an audit trail. Legacy shared accounts are handled once dependencies are decoupled and recovery capability is tested.

This is a design target, not a mandate to create additional recovery accounts on every machine. If a suitable account already exists and can be managed safely, evaluate adopting it rather than creating a duplicate object.

## 4. Build an Account-Per-Asset Inventory

### 4.1. Do Not Use Only Hostname and Account Name as Identity Proof

Machines can be renamed, rebuilt, reuse IP addresses, or be restored from images. Accounts can be renamed or deleted and recreated with the same display name. A record that looks like the old one is not guaranteed to be the same security object.

Inventory must link asset-management data with on-host observations:

| Information Group | Required Data | Purpose |
|---|---|---|
| Asset | Asset ID, environment, owner, application group | Identify object undergoing change |
| OS identity | Host identity and platform-specific rebuild indicators | Detect PAM records pointing to wrong target |
| Account | Current name, account identifier, enabled/disabled state | Distinguish rename from newly created account |
| Privileges | Group memberships, logon rights, elevation mechanisms | Know effective privileges after authentication |
| Credential | Current management location, verification date, reference version | Assess reliability without recording secrets |
| Usage | Users, services, tasks, automation tools | Uncover dependencies |
| Operations | Management connectivity, online schedule, console, change windows | Select migration wave |
| Decision | Keep, replace, disable, or exception | Avoid mechanically onboarding every account |

Account names are not secrets like passwords, yet inventory remains sensitive infrastructure data. Access permissions and retention for inventory must align with operational purpose.

Do not collect password hashes, export secret databases, or guess passwords to "complete inventory." Unverified fields must carry an unverified status along with next actions and an assignee.

### 4.2. Inventory Both Accounts and Principals Holding Admin Privileges

A machine may have a local account already in the vault while still having:

- A second local account with the same privileges.
- A broad domain group added to Administrators.
- An unexpired vendor account.
- Remote management tools capable of executing with privileges.
- Images or configuration automation that can recreate the old account.

Therefore, the list of accounts planned for migration must be reconciled against the actual privilege surface. Privileges outside this wave's scope still require a handling decision or exception; do not ignore them and report the machine as comprehensively controlled.

## 5. Find Dependencies Before Changing Passwords

### 5.1. Commonly Missed Dependencies

An account named "admin" may simultaneously be the identity running workloads. Changing a password usually does not stop running processes immediately. Failures may only surface when a service restarts, the machine reboots, or a scheduled task triggers.

| Dependency | Signal to Investigate | Meaningful Test |
|---|---|---|
| OS services | Configured to run under the target local account | Controlled restart and functional check |
| Scheduled tasks | Credentials stored with the task | Run in a manner forcing re-authentication in an authorized environment |
| Backup tools | Agents or jobs using legacy credentials | Test representative operation and confirm planned restore |
| Deployment tools | Pipelines or agents using shared admin account | Run a representative job post-transition |
| Operational scripts | Account name references, credential storage locations | Switch to approved credential retrieval then test |
| Outbound connections | Accessing shares, databases, or auxiliary services | Check actual identity used at the receiving end |
| Legacy password management tools | Agents or policies still able to write passwords | Prove only one mechanism retains update authority |

Do not conclude "no dependencies" from the absence of recent logins. Logs may be missing, retention short, or tasks running only at month-end. Combine configurations, operational schedules, system owner confirmation, and observation over an appropriate window.

### 5.2. Handle Workloads Before Closing Legacy Access Paths

If a service is running under local admin, a sound plan usually decouples it to an appropriate identity with only the required privileges. When immediate decoupling is not possible, explicitly document:

- Which service still depends on it and why.
- Which component updates credentials for the service after rotation.
- How to verify fresh authentication instead of relying on an already-running process.
- Who is responsible for handling failures and the exception expiration date.
- Remaining risks of using a shared administrative account.

Do not simultaneously change the service account, password, and filesystem permissions in a single step where root causes cannot be separated. Split into observable, independently testable changes within an agreed operational window.

## 6. Choose a Single Authority Permitted to Update Credentials

### 6.1. Avoid Two Systems Rotating the Same Password

Suppose an existing local password management mechanism still changes passwords on the machine while the new vault also runs a rotation schedule. The two sides may overwrite each other alternately. The vault record will sometimes work and sometimes fail, even though each system individually reports success.

The operational principle is that for a credential at any given time, a single authority permitted to generate and update the current value must be clearly defined.

Options include:

| Model | Conditions to Clarify |
|---|---|
| PAM directly manages and rotates | Connector, update rights, verification, and recovery must support the exact account type |
| Existing local password manager remains authoritative | PAM only retrieves or brokers via supported integration; does not run a separate change schedule |
| Transfer management authority in waves | Revoke write authority of the legacy mechanism for the exact machine set before activating the new mechanism |
| Platform does not yet support needed integration | Keep as an owned exception; do not declare completion |

Windows LAPS is an example of a local account password management mechanism. Coordinating it with PAM depends on architecture and supported integration capabilities. Do not simply copy passwords into a second vault and assume the two copies will stay synchronized automatically.

### 6.2. Separate Change, Read, and Recovery Rights

A connector with password-change privileges does not need bulk secret export rights for operators. A technician allowed to open a session does not need to view the password. Rights to use reconcile or resynchronize functions should also not automatically belong to everyone with checkout rights.

Build an operation-based permission matrix:

| Operation | Illustrative Role | Evidence |
|---|---|---|
| Request admin session | Assigned support staff | Individual identity, target host, reason |
| Approve | System owner or delegated role | Decision tied to specific request |
| Update credential | Authorized management component | Target, result, reference version |
| Retrieve recovery credential | Restricted emergency role | Emergency justification and post-event review |
| Modify management config | PAM platform administrator | Config change and actor |
| Audit | Evidence-reader role | Log access without needing to view secrets |

Do not use the local account being migrated as the sole identity to administer the vault itself or decrypt recovery packages. That creates a circular dependency when rescuing the system.

## 7. Group Waves by Risk and Representativeness

Do not choose a pilot consisting only of always-online machines with no applications. A pilot must be small enough to recover yet representative of traits that cause migrations to fail.

Useful grouping criteria include:

- Operating system and remote management capability.
- Servers, workstations, offline devices, or constrained networks.
- Physical platforms, virtual machines, and console access availability.
- Machines serving critical applications or having narrow maintenance windows.
- Shared-password prevalence.
- Service and scheduled-task dependencies.
- Current password management mechanism.
- Newly rebuilt machines or machines with frequent reprovisioning cycles.

Before each wave, define continue criteria and stop criteria. For example, if one machine succeeds in changing its password yet loses both the PAM path and the committed recovery path, halt expansion and investigate the underlying mechanism. Do not wait for a failure rate threshold to be breached before addressing a severe administrative lockout incident.

Thresholds for counts, observation duration, or success rates are environment-specific decisions. No fixed ratio replaces impact assessment.

## 8. Transition Lifecycle per Account

Progress can be represented by the following operational states. This is an illustrative model for a migration tracker, not mandatory state names of a PAM product.

```mermaid
flowchart TD
    A["Inventoried"] --> B["Identity and dependencies verified"]
    B --> C["Access and recovery paths prepared"]
    C --> D["Onboarded into management mechanism"]
    D --> E["New credential changed and verified"]
    E --> F["Access and workloads verified"]
    F --> G["Legacy paths closed per plan"]
    G --> H["Accepted and handed over"]
    D --> X["Investigation or recovery needed"]
    E --> X
    F --> X
    X --> B
```

Each state requires evidence and observation timestamps. Do not jump directly from "vault record created" to "completed." If a machine rebuild alters the target object, return to the identity verification gate even if the account had previously been accepted.

## 9. Preparation Before the Change Window

### 9.1. Verify Independent Management Paths

Recovery paths must work under expected failure types. An already-open admin session can help with immediate fixes, but is not proof of fresh login capability after a reboot. An emergency account is also useless if its secret can only be retrieved through the very connector that is broken.

Depending on design, prepare console, out-of-band management channel, endpoint management mechanism, or recovery credential retrieval procedure. Verify authorization to use that channel, availability, and operator readiness; do not merely list a tool name in documentation.

Test the recovery path within authorized scope before closing legacy access methods. If testing could impact production, design lab tests and an appropriate operational check rather than arbitrarily disconnecting shared infrastructure.

### 9.2. Lock Baseline and Assignments

Baseline should include account identifier, current privileges, access paths, application owner, and dependency configurations. Do not put passwords into change tickets, screenshots, terminal transcripts, or reconciliation files.

During the execution window, clearly assign:

- Coordinator authorized to continue or halt the wave.
- Operating system administrator.
- PAM operator.
- Application representative for business checks.
- Approver and post-change reviewer.
- Recovery point of contact on failure.

Change scope should be locked to a specific asset set. A dynamic query returning "all machines named APP-*" could expand the target set mid-run. Use a verified list for the execution wave and re-verify identity immediately before any write operation.

## 10. Single-Machine Transition Runbook

### Step 1: Verify Target and Readiness Conditions

Reconcile the approved asset against the actual machine. Confirm account, platform identifier, status, and privileges. If the name matches but the object changed after a machine rebuild, stop and update the plan; do not write credentials to an unverified target.

Check change window, application contacts, management channel, and recovery capability. Do not arbitrarily pick another account when the expected account does not exist.

### Step 2: Confirm Credential Management Authority

Prove the legacy mechanism will not continue updating the same credential during transition. Revoking management must be scoped accurately and verifiable on the endpoint or from the management system.

If two products must coordinate, proceed only according to a designed and tested integration model. Do not solve conflicts by increasing rotation frequency on the new side.

### Step 3: Onboard Account into PAM

Create or link the properly scoped record, applying policy, owner, and access permissions. If ingesting an existing credential, pass it through an approved channel. If no current credential exists, use only authorized set or reconcile mechanisms.

Do not capture hashes in place of passwords, do not try multiple old passwords, and do not embed credentials in command lines or documents. When no valid initialization method exists, status must be unready.

### Step 4: Verify Manageability Before Rotation

Confirm the management component reaches the exact endpoint and can execute the designed operation. Check PAM authorization so test users do not receive rights outside their assigned machines and roles.

A "credential saved" response only confirms the vault accepted the data. It does not prove authentication on the target machine or actual administrative privileges.

### Step 5: Perform Controlled Rotation

Instruct the selected mechanism to generate a new credential for the exact account. Afterward, verify the current credential is stored securely and can authenticate via the permitted path.

In practice, changing the password on a machine and updating state in the management system is not always an atomic transaction. A timeout can occur after the endpoint has already changed the password. In that case, the result is indeterminate until reconciled; do not assume nothing changed and rerun with old data.

Do not display the new password to compare visually. Use authentication results, reference versions, and supported reconciliation functions.

### Step 6: Test a Fresh Authenticated Session

Open a new administrative session using the designed procedure. Verify the right machine, right target account, right privileges, and right linkage to the requester. Distinguish "authentication succeeded" from "sufficient privileges to perform the approved task."

A session already open prior to rotation is not a test of the new credential. On Windows, UAC, logon rights, and remote access policies can affect outcomes. Do not disable those mechanisms in bulk just to make a test pass.

### Step 7: Test Dependencies and Re-Authentication

The application owner performs agreed functional checks. For services or tasks still dependent on the account, tests must force use of the current credential at an appropriate time: controlled restart, representative task run, or scheduled cycle check.

Do not mark "PASS" for a month-end task just because a web service responds. If unable to test yet, keep the verification item open and handle per agreed acceptance criteria.

### Step 8: Address Legacy Access Paths

Once prior gates pass, implement approved changes: revoke rights for users who no longer need access, stop distributing shared passwords, remove references in legacy tools, or disable obsolete substitute accounts.

Rotation does not automatically close existing sessions or revoke all tokens. If the goal requires terminating old sessions, perform a separate action accounting for operational impact.

Do not delete an account just because it was renamed or placed in the vault. Deleting and recreating can create a different security object, affecting permissions tied to the old object.

### Step 9: Monitor and Test Subsequent Operations

Monitor after reboot, task runs, and the next rotation according to machine characteristics. One successful manual password change does not prove automated schedules or offline-machine handling are working.

Verify that images, configuration tools, or repair processes do not recreate the old account or overwrite credentials. If machines are frequently reprovisioned, the re-onboarding flow must be part of the target design.

### Step 10: Evidence-Based Acceptance

The system owner and PAM operations confirm completion conditions. Record active exceptions, deadlines, and owners. Move the account to the accepted group only when all mandatory conditions pass; vault record count does not substitute for this result.

## 11. Windows-Specific Notes

### 11.1. Built-in Administrator and Other Local Accounts

An account with display name `Administrator` should not be identified by name alone. The built-in account has distinct identifier characteristics; a self-created account bearing the same name on another machine still needs independent verification.

If the built-in account has been renamed, inventory must reflect its current name and verified identifier. Merely renaming is not a substitute control for unique credentials, access policies, and monitoring.

Other local accounts inside Administrators must also be inventoried. Managing only the built-in account may leave other administrative accounts using weak or shared passwords.

### 11.2. Domain Controllers Are a Different Case

Do not put domain controllers into the same local SAM account runbook used for member servers or workstations. Domain controller account and recovery models differ; DSRM credentials must be handled in an appropriate separate process.

A scope query filtering only by "Windows Server" is insufficient to identify the machine set eligible for the same local admin procedure.

### 11.3. Do Not Fix Access Failures by Arbitrarily Expanding Privileges

An account may authenticate yet lack an appropriate remote logon right. Conversely, broadly adding user groups to Administrators may make a test session succeed while breaking the privilege-reduction goal.

Classify failures by authentication, authorization, logon rights, and connection channel. Modify relevant controls only after understanding the root cause and obtaining approved scope. Do not use disabling UAC, opening broad network access, or granting domain admin as a default migration step.

## 12. Applying Principles to Linux and Mixed Systems

For Linux, explicitly determine whether you are migrating the root password, a local account with sudo, or another administrative access path. Do not apply Windows assumptions to Linux simply because both are called "local admin."

For example, putting the root password in a vault does not address technicians sharing SSH keys to log in as root. Changing the password also does not automatically revoke authorized keys or change sudo rights. Other credentials and access paths must have separate handling items tied to the same asset.

If moving operational tasks to individual accounts with sudo, verify both task completion capability and granted limits. Overly broad sudo privileges can equal root privileges even if nobody knows the root password.

For machines using cloud-init, images, or configuration tools, check what happens on reboot and when provisioning new machines. Account creation processes must enroll new machines into the credential management model; do not reintroduce shared passwords via images.

## 13. Error Handling and Stop Decisions

| Symptom | What to Check | Appropriate Action |
|---|---|---|
| Vault stores value, but endpoint fails authentication | Target, account, credential, or synchronization state | Keep unverified status and reconcile |
| Rotation timeout | Endpoint may have received change | Stop blind retries; use approved verification or reconcile mechanism |
| Credential reverts after a few minutes | Legacy mechanism, agent, or config tool still has write rights | Resolve management-authority conflict before continuing |
| Old session works, new session fails | New credential, logon rights, or connection channel | Perform limited test with fresh session; do not use old session as proof |
| Service fails after reboot | Stored credential for workload or related privileges | Coordinate with service owner; update exact dependency |
| Machine offline at scheduled time | Reachability and offline-endpoint policy | Track backlog; retry per designed mechanism |
| Hostname matches, but identifier differs | Rebuild, reprovision, or wrong asset mapping | Re-verify before any write operation |
| Connector lacks privileges | Minimum operational privileges and actual scope | Adjust authorization under control; do not grant domain-wide privileges |
| Account locked due to repeated checks | Lockout policy and retry loop | Stop retry loop; investigate before recovery |
| Access works without user-attributed logs | Path bypassing broker or audit config | Do not accept access control |
| Recovery path works only when PAM is healthy | Circular dependency between systems | Redesign and retest recovery capability |
| Legacy tool still issues passwords | Legacy access permissions and operational procedures | Complete cutover before closing work |

A single failure may belong to just one endpoint, or it may indicate a systemic design flaw. Decisions to continue must rest on understood blast radius, not merely the count of machines remaining in the plan.

## 14. Recovering from a Failed Transition

### 14.1. Distinguish Timing of Failure

Before changing the password, management configuration can be restored or the wave deferred if the credential was not touched. Once the endpoint has changed its password, "rolling back" is no longer as simple as returning policies to their old state.

If the new credential is still managed and authenticates properly while the session path fails, prioritize fixing the session path or policy per plan. If vault and endpoint lose sync, use an authorized reconcile or reset mechanism, then store and verify the current credential.

If it is unclear which value the endpoint currently accepts, do not broadcast both old and new passwords to multiple teams to try. Limit operations, use the prepared recovery path, and maintain a single coordination point.

### 14.2. Do Not Treat the Old Shared Password as Default Recovery

Reverting all machines to the same old password may restore some scripts, but it also restores credential sprawl risk. It also invalidates updated management records.

A sound recovery plan defines a consistent end state between endpoint and management mechanism, with unique credentials per machine. If an emergency privilege must be used, record evidence, limit duration, and perform post-use review and rotation as designed.

### 14.3. Snapshots Do Not Equal Consistent Credential Recovery

Restoring a machine snapshot can revert account state to an earlier time while the vault still stores the newer version. Restoring vault data alone can create the opposite mismatch.

Therefore, machine recovery and PAM recovery procedures must specify how to verify target identity and reconcile credentials. A snapshot of one component does not prove the entire system has returned to a synchronized state.

If a secret recovery package exists, it must be encrypted, access-controlled, time-bounded, and tested for usability. Do not leave plaintext exports in shared folders or ticket attachments.

## 15. Example: Migrating a Group of 24 Servers

An application team has 24 Windows servers using local account `ops-local`. Credentials are currently distributed via a legacy operations tool. Four machines also have scheduled tasks using this account.

The team decides to keep one individually managed local administrator account per machine for recovery; routine support moves to access paths with individual identities. The four tasks must be decoupled or have a verified credential-update plan before acceptance.

Illustrative plan:

| Wave | Machine Set | Observation Goal |
|---|---|---|
| Pilot | 4 machines, including one with a task dependency | Verify model and recovery path |
| Expansion 1 | 8 machines meeting entry conditions | Validate repeatability and rotation operations |
| Expansion 2 | Remaining 12 machines after clearing backlog conditions | Complete approved scope |

The numbers only illustrate the scenario. If the final group carries different risks, re-split the wave instead of keeping numbers tidy.

In the pilot, three machines pass rotation and fresh sessions. The fourth machine has a task failure when forced to rerun. The team does not mark all four migrated just because the vault has four records.

Results recorded:

```text
Total pilot machines:                  4
Managed record created:                4
New credential verified:               4
Mandatory workload checks passed:      3
Transition accepted:                   3
Open for dependency resolution:        1
```

The team pauses expansion, verifies the task had cached the old credential, transitions it to an approved identity, and retests. Only after the remaining machine passes the gate and root cause is understood do they open the next wave.

If a machine is offline, it must stay in the backlog list. Being unable to act yet must not be turned into "done," nor should the machine disappear from the reporting denominator.

## 16. Evidence and Progress Metrics

### 16.1. What Must Evidence Answer?

| Acceptance Question | Recommended Evidence |
|---|---|
| Was the right account on the right machine modified? | Asset identifier, account identifier, and reconciliation result |
| Who has authority to manage the credential? | Policy, scope, and confirmation of write-authorized mechanism |
| Does the new credential work? | Fresh authentication result, timestamp, and reference version |
| Do operators have the right permissions? | Requester identity, authorization decision, and session result |
| Do dependencies still work? | Representative application, task, or service check |
| Were legacy paths handled? | Changes to permissions, tools, references, and system owner confirmation |
| Is recovery possible? | Clearly scoped test or drill result |
| Are any exceptions left? | Owner, risk, expiration, and remediation action |

Evidence may record version numbers or credential reference IDs, but must not record secret values. Migration logs must also avoid request bodies, command arguments, or screenshots that could expose passwords.

### 16.2. Separate Coverage from Control Effectiveness

A basic metric is:

```text
Acceptance rate =
    Accounts passing all mandatory conditions
    / Total accounts within locked scope
```

Additionally, track separately the counts of discovered, onboarded, rotated, and exception accounts. Where scopes have multiple accounts per machine, explicitly state whether the unit of measure is accounts or machines to prevent misinterpretation.

Signals to monitor post-migration include overdue rotation, unverifiable credentials, re-added admin rights, re-enabled legacy accounts, un-onboarded rebuilt machines, and out-of-process credential reveals.

A machine accepted yesterday can still develop drift today. Migration hands off into continuous operations, not an end to monitoring responsibility.

## 17. Secret-Free Plan Record Template

The example below illustrates information for one transition work item. It is not a configuration schema for direct import into a PAM product.

```yaml
assetRef: srv-app-021
environment: production
account:
  platform: windows
  name: ops-local
  identityEvidenceRef: inventory-evidence-021
purpose: recovery
ownerTeam: application-operations
credentialAuthority: selected-local-password-manager
normalAccessPath: approved-session-workflow
recoveryProcedureRef: recovery-runbook-021
dependencies:
  - ref: scheduled-task-reporting
    resolution: migrate-to-approved-workload-identity
    validationRef: task-validation-021
cutover:
  changeRef: change-021
  cohort: pilot
  stopOnUnverifiedCredential: true
evidence:
  rotationResultRef: rotation-event-021
  freshAuthenticationRef: access-test-021
  applicationValidationRef: application-test-021
  recoveryValidationRef: recovery-test-021
migrationState: pending-acceptance
```

All reference IDs are illustrative data. The record neither needs nor should contain fields for old passwords, new passwords, decryption keys, or administrative tokens.

If an automated job reads a record like this, add identity verification, scope restriction, and authorization checks before acting. Do not treat YAML content by itself as authorization to run changes.

## 18. Practice in an Authorized Environment

Prepare two lab machines with local administrator accounts, a credential management system or equivalent model, an independent management path, and a test task. Do not use production credentials or assets in the lab.

Proceed through the stages:

1. Build an inventory and record identifiers for each account on each machine.
2. Identify the single mechanism permitted to update passwords.
3. Place a test task dependent on the account on one machine.
4. Onboard the dependency-free machine, change the credential, and verify with a fresh session.
5. Transition the machine with the task, observing the difference between a running process and fresh authentication.
6. Handle the dependency per design, then retest.
7. Simulate a connectivity failure of one component in the lab and execute the recovery runbook.
8. Check a subsequent rotation and reconcile evidence.

Deliverables from the exercise are the inventory, decision table, runbook, fresh authentication results, task results, and recovery results. Do not include credentials in reports.

For self-assessment, be able to explain why a vault record is not completion evidence, why a rotation timeout requires reconciliation, and why snapshot restoration can desynchronize credentials. These three scenarios distinguish "having executed an operation" from "having established an operational state."

## 19. Conditions for Handover to Operations

An account is handed over when target identity is verified, credential management authority is clear, the current credential works, usage privileges are appropriate, mandatory workloads are verified, and recovery paths have evidence. Legacy access methods within scope must be handled or recorded as time-bounded exceptions.

The receiving team must know who handles rotation failures, who holds recovery rights, how to identify rebuilt machines, and how to prevent legacy tools from reintroducing shared credentials. Documentation must be thorough enough for an on-call operator to execute those steps without asking the migration engineer.

The desired outcome is not just having more accounts in the vault. It is that every local administrative account still needed has a reason to exist, an owner, managed credentials, restricted usage privileges, and an executable recovery procedure.
