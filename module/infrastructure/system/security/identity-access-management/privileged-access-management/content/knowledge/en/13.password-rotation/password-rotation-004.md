# Local Administrator Rotation

**Local administrator rotation** is the process of changing the password of a local administrative account on a machine, synchronizing the managed credential, and verifying the outcome according to policy. In Privileged Access Management (PAM), the goal is to reduce the window during which a copied password remains usable, eliminate shared credentials across machines, and preserve traceability during privileged usage.

This lesson belongs to the **Password rotation** chapter, within the scope of protecting administrative accounts, service accounts, and sensitive infrastructure. The content integrates permission inventory, least privilege, JIT/JEA, vaulting, credential injection, session monitoring, and evidence for auditing and incident response.

The focus is local administrative accounts on standard Windows machines. The principles of inventory, synchronization, verification, and error handling also apply to local privileged accounts on other systems, though password change mechanisms, execution permissions, and recovery methods must be designed per platform.

After this lesson, you will be able to:

- Identify the exact local account and distinguish it from domain or cloud identities.
- Design a rotation workflow with clear state, execution permissions, and evidence.
- Handle dependencies, offline machines, and uncertain password-change outcomes.
- Distinguish verifying the new password from terminating sessions, revoking permissions, and handling a compromised machine.
- Propose tests before rolling rotation out broadly into operations.

## 1. Identifying the Exact Target to Rotate

A machine may have several identities allowed to administer it: built-in accounts, additional local accounts, domain users placed into administrative groups, and platform-managed identities. Not all of them have passwords stored and changed on that machine.

| Object | Where Identity or Credential Is Managed | Approach |
|---|---|---|
| Local administrative account | Machine's local account mechanism | Rotate per machine and account |
| Domain user with local admin rights | Domain identity system and permissions on machine | Do not treat local password change as changing domain credential |
| Cloud resource managed identity | Cloud IAM system | Has separate role, token, or key lifecycle |
| Service account running tasks on machine | Depends on actual account type | Inventory dependencies before changing credential |
| Emergency identity | Per recovery design | Has separate protection, usage, reconciliation, and rotation procedures |

The name `Administrator` is not a reliable unique identifier. Accounts may be renamed or have different display names across environments. Link asset IDs to the platform-provided local account identifier while retaining the current name to support operations.

When performing authentication checks, explicitly specify local account context per the mechanism used, avoiding accidental validation against a same-named domain account. Machines with specialized identity roles or appliances may not fit playbooks for ordinary member machines.

### A Unique Credential per Machine

If multiple machines share the same local admin password, exposing one machine increases access risk across other machines accepting that credential. Rotation must generate unique credentials per managed object rather than changing them en masse to a single new shared password.

Separating credentials does not replace restricting network paths, logon rights, and privilege escalation paths. It reduces one vector of privilege reuse within a defense-in-depth model.

## 2. What Rotation Solves and Does Not Solve

Rotation can help:

- Reduce the time an old password copy remains useful for new authentications, depending on actual target behavior.
- Eliminate shared or long-lived uncontrolled credentials.
- Place password changes into workflows with owners, schedules, and audits.
- Coordinate with checkouts or admin sessions to handle credentials after use.
- Detect drift when passwords are changed outside PAM.

Rotation does not automatically:

- Reduce privileges of the local administrative account.
- Terminate all existing sessions, logon tokens, or running processes.
- Revoke access of someone who can still request the new credential via PAM.
- Remove accounts, scheduled tasks, or persistence mechanisms created by an attacker.
- Return an already-compromised machine to a trusted state.

If a machine remains under attacker control, the new password can continue to be stolen or abused. During incident response, coordinate isolation, investigation, and trust recovery with credential rotation timing.

## 3. Inventory Before Enabling Automation

A minimal management record should include:

| Information Group | Content to Define |
|---|---|
| Asset | Stable ID, hostname, environment, owner, sensitivity level |
| Account | Local ID, current name, status, and effective privileges |
| Change mechanism | Agent, remote connector, or platform-supported management mechanism |
| Management authority | Component authorized to change passwords and storage for current version |
| Consumers | Administrators, proxies, services, scheduled tasks, and automation |
| Policy | Triggers, time limits, issuance conditions, and exceptions |
| Recovery | Emergency path, handler, and conditions for using repair privileges |
| Evidence | Change, verification, sync, issuance, and outstanding error events |

### 3.1 Single Authoritative Rotator

Do not let two independent management engines change an account's password without coordinated design. For example, a platform-native local management mechanism and a PAM connector might each run properly on their own schedule while continuously outdating the other's data.

Choose the authoritative source per account, define how other parties receive or use the credential, and verify state. Creating multiple vault records for the same target account can also cause conflicts if each record has its own worker.

### 3.2 Inventorying Infrequent Dependencies

Local administrative accounts may have been used for services, scheduled tasks, backup tools, or scripts. Some jobs run only weekly or monthly and thus do not appear during a short observation window.

Changing the password can affect the next logon or startup while existing processes continue running. Therefore, a system not failing immediately after rotation does not prove no dependencies exist.

If a service routinely uses a full-privilege local admin account, evaluate separating it into an appropriately scoped service identity. This migration requires its own plan; do not change account types inside a password-change operation without understanding impacts.

## 4. Choosing Mechanisms and Limiting Execution Privileges

### 4.1 On-Machine Agent

An agent can perform changes through supported local mechanisms. Protect the agent's identity, control channel, update packages, and permissions of who can send commands to the agent.

A high-privilege agent is a sensitive component. Limit tasks, validate managed resources, and avoid letting a password-change interface become an arbitrary execution channel.

### 4.2 Remote Management Connector

The connector must connect to management interfaces matching the operating system and network policy. Do not open all management protocols from everywhere just to make rotation work.

Verify the exact machine, protect the channel, and grant change permissions only over the managed asset set. Required permissions depend on protocol and authorization mechanisms; do not treat domain-wide admin accounts as a default requirement.

### 4.3 Changing via Current Credential vs. Repair Identity

One mechanism may use the current credential to change the account's own password. Another uses an authorized identity to reset the credential. The two flows have different privilege requirements and failure conditions.

If the vault password has drifted, the current-credential flow may no longer work. In that case, use designed reconciliation or repair paths. Do not switch to an out-of-policy broad-privilege identity.

### 4.4 Protecting Target Mapping

A worker should not accept an arbitrary endpoint and send admin credentials there. Hostnames, addresses, asset IDs, trust, and accounts must be mapped through controlled data.

If verifying machine identity or channel certificates fails, stop and investigate. Do not disable trust checks just to keep rotation running.

## 5. Password Generation Policy and Vault Ingestion

New passwords must be generated using an appropriate cryptographic random source, meet actual machine policy, and be compatible with every component that handles them. Do not use a rule derived from hostname, date, or previous password.

Check supported constraints such as length, character sets, history, and related password-change conditions. Connectors or applications that mishandle special characters can alter the string during transmission.

Do not solve errors by degrading secrets into predictable patterns. Fix transmission methods, compatibility, or choose a properly designed and evaluated profile.

### Protecting Values During Changes

- Do not place passwords into logs, tickets, command-line arguments, or error messages that may be broadly collected.
- Restrict components allowed to read or use the new value.
- Store the candidate and recovery data in a protected location before causing non-recoverable effects at the target, per solution design.
- Do not issue the candidate to users as a confirmed credential if the workflow has not met release conditions.
- Keep version references and job states for reconciliation rather than writing password values or hashes into audit logs.

How candidates are stored, previous versions retained, and current versions switched differs across products. What matters is not losing a newly set password simply because a worker crashes, while not exposing versions to unauthorized parties.

## 6. Stateful Rotation Workflow

```mermaid
flowchart TD
    A[Receive rotation request or schedule] --> B[Check asset, dependencies, and execution rights]
    B --> C[Acquire handling lock for exact account]
    C --> D[Generate and protect new version]
    D --> E[Change password at target machine]
    E --> F{Is change result clear?}
    F -->|Yes| G[Verify new version]
    F -->|Unclear| R[Reconcile before retrying]
    G --> H[Update vault and consumer state]
    H --> I[Handle old version and remaining tasks]
    I --> J[Record outcome and release lock]
    R --> G
```

This diagram is a reference model, not a transaction specification of any single product.

### Step 1: Check Preconditions

Confirm the exact machine and account, connectivity state, effective policy, running jobs, admin sessions, and dependencies. Select a suitable window for tasks that may be impacted.

An unreachable machine must not be recorded as password changed. A disabled account must not be automatically re-enabled just so the workflow passes authentication checks.

### Step 2: Coordinate by Target Account

Ensure only the authorized party executes changes for that account. Persist job ID, prior version, new version, and step state via a durable mechanism.

If worker leadership transfers, prevent the old worker from continuing to modify passwords. Time-limited locks alone do not prove a hung process stopped; coordination or isolation mechanisms must consider effects at the target machine.

### Step 3: Stage and Apply New Version

Generate the candidate, protect it, and apply the change via a supported mechanism. Use only needed permissions and do not modify account attributes outside task scope.

Do not disable password policies or open remote login permissions to bypass errors. Such configuration changes require separate goals, controls, and evidence.

### Step 4: Verify and Reconcile

Test the new version using a bounded method on the exact local account. Distinguish successful authentication from authorization for remote administration.

If the password-change response is lost, the state may be changed at the target but unrecorded. Transition to reconciliation instead of immediately generating more random passwords and re-applying.

### Step 5: Sync and Complete

Update the active credential source, consumers, and necessary references per solution capabilities. Confirm remaining items, handle old versions, and record final outcome.

Do not treat successful command submission as equivalent to completion. Criteria must include target state, vault data, and dependencies within migration scope.

## 7. Verifying the New Password Properly

### 7.1 Right Machine and Local Identity

The test must bind to the verified asset and local account context. Logging in with a same-named domain account does not prove the newly changed local password is valid.

Where possible, compare the target-confirmed identity against the management record. Do not rely solely on display-name strings.

### 7.2 Authentication and Remote Privileges Are Two Layers

An account may authenticate successfully yet be denied login over a specific protocol. Logon policies, token restrictions, or remote administration conditions can affect results.

If authentication succeeds but administrative operations are denied, do not conclude the password is wrong and keep rotating. Classify privileges, access methods, and test objectives.

### 7.3 Controlling Attempt Counts

Every failed authentication can affect lockout counters. Multiple connectors, proxies, and services may share the account, so limiting one worker is insufficient to protect the whole account.

Use an attempt budget suited to actual policy, coordinate sources within management scope, and stop when investigation is needed. Do not assume a fixed attempt count is always safe across all machines.

### 7.4 Checking the Old Value

The goal is for the old credential to no longer be usable for new authentications per design, though not every workflow needs repeated login attempts with the old password. Negative checks also have impact and can trigger account lockout.

Combine change responses, new-version verification, and controlled negative checks when truly needed, per platform capabilities. Do not treat an old session still running as proof that password change failed; that session has its own lifecycle.

## 8. Service, Task, and Admin Session Dependencies

### 8.1 Services or Tasks Using Local Accounts

If consumers hold the old credential, errors may surface only when services restart, tasks reach their schedule, or new connections open. Update exact configuration locations and test at appropriate points.

Do not transmit new passwords via email, ad-hoc scripts, or tickets for uncontrolled manual updates. Use managed delivery mechanisms with clear accountability and audit trails.

If too many dependencies rely on a local admin account, consider separating identities and reducing privileges as a planned architectural change. More frequent rotation cannot fix excessive permissions on a service account.

### 8.2 Session Proxies and Credential Injection

Proxies must retrieve the exact current version when opening new sessions. If caching is used, define refresh rules and do not continue using old values beyond limits.

Users permitted to open sessions should not automatically be allowed to view passwords. Conversely, someone who previously received a password could retain a copy, so revoking vault read permissions does not invalidate that copy.

### 8.3 Active Sessions

Changing a password does not guarantee closing all RDP sessions, administrative connections, or running processes. If the requirement is to end user activity capability, handle new session creation rights and existing sessions, tokens, or tasks per target capabilities.

JIT limits when privileges exist; JEA or action-limiting mechanisms narrow operation scope. Rotation handles credential lifecycle. These controls complement one another.

## 9. Offline Machines, Clones, and Snapshot Restores

### 9.1 Unreachable Machines

Mark clearly that the job is not executed or unverified, with a retry schedule and an owner when overdue. Do not flip the vault version label to applied merely because a candidate was created.

For mobile machines or machines online only intermittently, agent mechanisms and update policies must match reality. When a machine returns, verify the exact asset and current state before resuming old jobs.

### 9.2 Cloned or Image-Deployed Machines

Do not allow a shared administrative password baked into an image to remain a long-term credential across clones. Provisioning must onboard each object into management and establish unique credentials by design.

Have a reliable way to identify each machine so two machines do not map to one account record. Hostnames or addresses can change or be reused, so trustworthy asset identification is required.

### 9.3 Restoring Snapshots or Backups

Restoring a machine can revert the local password to an earlier version while the vault holds the new one. Restoring the vault can cause the opposite drift.

Reconcile based on restore source and timestamp, verify target state, and handle temporary access. Do not blindly issue credentials from backups as if they were guaranteed current.

Backups and snapshots are also sensitive data. Access control and recoverability must consider risks involving privileged accounts.

## 10. Error Handling and Uncertain Outcomes

| Situation | Interpretation | Reference Handling |
|---|---|---|
| Unreachable before change | No evidence credential changed | Record pending or connection error, do not mark complete |
| Machine rejects candidate due to policy | Change preconditions unmet per confirmed response | Investigate profile and actual policy, do not relax protections |
| Timeout during application | Target may or may not have changed | Keep unknown state, reconcile before further attempts |
| Target changed but vault write failed | Risk of desynchronization | Protect needed version and recover workflow with authority |
| Vault has new version but target unchanged | Candidate not yet confirmed current | Do not issue as applied; complete missing step |
| Fresh authentication fails | Could be wrong version, wrong context, lockout, or other error | Classify first, limit attempt counts |
| Authentication works but remote admin denied | Likely privilege or protocol policy | Do not rotate repeatedly to fix permission errors |
| Consumer not updated | Credential and runtime config out of sync | Update per plan and check health |
| Two systems change password simultaneously | Authority conflict | Halt conflict, determine primary source, and reconcile |

### Do Not Assume Repeated Operations Are Safe

Resetting the same password may be handled differently by password history policies or target mechanisms. Generating a different password on each retry can also lose clarity on who holds the active value.

Design retries at the workflow level: job ID, versions, observed results, and execution authority. Do not merely repeat a network command on timeout.

### Rollback and Repair

Rollback does not always mean setting the previous password again. The prior version may be exposed, rejected by policy, or unsuitable for current state. Sometimes moving forward to a newly protected and verified version is better.

Repair paths require separate identities and permissions if needed, used under audited procedures. Do not delete accounts, disable policies, or open all management ports merely to make a dashboard report success.

## 11. Illustrative Policy and Result Record

The following example describes operational intent, not direct deployment configuration for a product:

```yaml
local_administrator_rotation_model:
  asset_reference: production-windows-app-07
  local_account_reference: managed-local-maintenance-account
  credential_owner: windows-platform-team
  authoritative_rotation_controller: designated-pam-controller
  password_profile_reference: local-admin-profile
  controls:
    unique_credential_per_asset: true
    target_identity_verification_required: true
    durable_workflow_state_required: true
    protected_candidate_required: true
    coordinate_with_active_jobs: true
    validate_new_credential: true
    bounded_authentication_attempts: true
  completion_requirements:
    target_change_confirmed: true
    vault_current_version_confirmed: true
    dependent_consumers_handled: true
    outstanding_cleanup_recorded: true
  failure_handling:
    uncertain_outcome_requires_reconciliation: true
    offline_asset_is_not_completed: true
    automatic_security_policy_relaxation: false
```

In implementation, each requirement needs an accountable component and observability method. A `true` field in a record does not prove the connector or target machine enforces it.

### Evidence for a Rotation

Record asset ID, account ID, job ID, prior/new versions by managed reference, trigger source, worker identity, step timestamps, change and verification outcomes, consumer status, and remaining items.

Do not store passwords, private keys, or password hashes to correlate versions. Verification results should state tested scope; do not turn one login into a claim that all privileges and services were verified.

## 12. Operating Example: A Group of Application Servers

A team has three Windows servers running an internal application. Each machine has a unique local maintenance account managed by PAM. Operators use a session proxy; a legacy task on the third machine still uses this account.

### 12.1 Preparation

The team reconciles assets, account IDs, permissions, and network paths. Passwords are managed uniquely per machine. The legacy task is logged as a dependency to handle rather than ignored because it has not run today.

They choose one representative machine for a pilot, verify emergency access paths, and ensure rotation jobs do not conflict with another management engine.

### 12.2 Execution

The worker acquires the handling lock, generates and protects the candidate, changes the pilot machine, verifies the exact local account, and syncs the active source. The proxy is tested on opening a new session with the managed version.

If all conditions pass, rollout expands in batches matching impact levels. The machine with the dependent task follows a separate update plan; they do not bulk-rotate before knowing how to keep the task running.

### 12.3 Errors Requiring Classification

After changing the second machine, the verification check times out due to a network glitch. The worker records an uncertain outcome and does not continue generating additional new versions. Once connectivity stabilizes, the workflow reconciles the staged version against the state accepted by the target.

Meanwhile, an old RDP session remains active. This is handled per session policy rather than treated as evidence that the new password is invalid.

### 12.4 Handover

The team retains evidence of change, verification, new sessions, task status, and exceptions. The dashboard distinguishes completed, waiting for machine online, uncertain outcome, and manual intervention required. Do not lump all states into success simply because the schedule ran.

## 13. Verification Practice and Continuous Operations

In an authorized lab environment, use test accounts and know the lockout policy. The following scenarios are learning guides, not actual test results of a specific system.

| Scenario | What to Confirm |
|---|---|
| Normal password change | Target, vault, and version references align |
| Renamed account | Management stays tied to the exact local identity, not confused with another account |
| Same-named domain account exists | Verification does not falsely succeed using domain identity |
| Machine offline before run | Does not produce false completion; plan exists to resume |
| Connection lost during change | Uncertain outcome reconciled before retry |
| Worker crashes after target changes | Protected data exists to recover state |
| Two workers pick up job | Only the authorized party modifies the account |
| Service or task uses old password | Dependency updated and observed at appropriate time |
| Old session persists after rotation | Handled separately per session revocation requirements |
| Snapshot or old vault data restored | Version drift detected and reconciled |
| Endpoint fails identity check | Does not send or use credentials on untrusted targets |
| Logs and diagnostic outputs | Contain no password values or sensitive authentication data |

Useful operational metrics include percentage of accounts with owners, remaining shared credentials, request-to-completion time, jobs with uncertain outcomes, overdue offline machines, consumer failures, and reconciliation completion times.

Also review newly appearing local admin accounts or changes made outside PAM. A workflow consistently succeeding on registered accounts does not prove every privileged account on machines is managed.

Rotation delivers value when unique credentials are changed and synchronized with verification, users receive appropriate access, dependencies are maintained, and failures are handled accountably. Those conditions must be maintained alongside least privilege, session monitoring, and evidence throughout the machine lifecycle.
