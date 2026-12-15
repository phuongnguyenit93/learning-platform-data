# Domain Administrator Rotation

## 1. Objectives and Scope

Domain administrator rotation is rotating the password of an account with domain administrative privileges through a controlled process. In this lesson, the reference environment is Active Directory Domain Services (AD DS). Other identity management systems have their own account models, privileges, and protocols; do not apply the AD DS process verbatim to every platform.

In a Privileged Access Management (PAM) system, rotation must maintain consistency across the vault, the domain identity, and components permitted to use the account. With domain-level privileges, one mistake can impact numerous servers, management mechanisms, and recovery paths, so blast radius must be determined beforehand.

Practical goals include:

- Reducing the window during which a shared, known, or suspected-compromised password remains usable.
- Avoiding exposing plaintext to operators when connectors or brokers can act on their behalf.
- Ensuring the right account is changed and the vault holds a credential accepted by the domain.
- Verifying legitimate usage across necessary administrative paths.
- Handling dependencies, temporary privileges, sessions, and related tokens per policy.
- Preserving evidence of requester, approver, executor, outcome, and unverified portions.

Changing a password does not automatically turn a privileged account into a low-privilege account. Rotation must accompany permission inventory, least privilege, JIT/JEA where appropriate, and restricted administrative access paths.

## 2. Identifying the Exact Target to Rotate

"Domain administrator" can refer to the domain's built-in Administrator account, a member of domain admin groups, or an account holding strong privileges via other delegation mechanisms. Record actual identity and effective privileges rather than inferring from login names alone.

| Object | Distinctions to Make |
|---|---|
| Built-in domain Administrator account | May have been renamed; requires stable identifier and exact domain rather than searching only for `Administrator` |
| Personal account with domain admin rights | Should be separated from daily work accounts and accountable per individual |
| Shared account via PAM | Must link each session to an individual identity, with usage policies and concurrency controls |
| Service account holding domain admin rights | Requires dependency inventory and evaluation for privilege reduction; rotation does not legitimize excessive privilege |
| Local admin account on member machines | Not the same object as a domain account; has separate lifecycle and management mechanisms |
| Special recovery accounts/credentials | Have distinct purposes and workflows; do not merge into domain admin account passwords |

Domain directory accounts replicate across domain controllers via AD DS mechanisms. Do not design password changes for the same account as a set of independent passwords to reset sequentially on each domain controller.

A domain admin account password also differs from domain Kerberos authentication material or domain controller recovery credentials. When compromise occurs, assess which components were truly affected; rotating one account cannot be treated as recovering the entire domain.

### Required Account Profile

Management records should include SID/ID or appropriate stable identifier, domain, current login name, owner, effective groups/delegations, vault secret ID, connector, authentication paths, consumers, recovery paths, and task history. Do not record password values in profiles or tickets.

## 3. Inventorying Dependencies and Access Paths

Before planned rotation, know where the account is used. An account thought to be used solely for administration may actually run services, scheduled tasks, scripts, or legacy pipelines.

| Dependency or Access Path | What to Check |
|---|---|
| Broker/session proxy | How new credential versions are fetched, permission profiles, and behavior with open sessions |
| Administrative workstations or dedicated tools | Whether passwords are saved, old auth sessions used, or auto-logon configured |
| Windows services or background tasks | Whether they run under this account; how configuration is updated |
| Infrequent scheduled tasks/jobs | When they re-authenticate, whether representative checks and owners exist |
| Scripts and CI/CD | Whether credentials reside outside the vault or are injected by an overly broad identity |
| Standby/recovery systems | Whether they hold stale configuration and remain usable when domain or PAM degrades |
| Administrative tools outside PAM | Whether direct login paths exist using previously known passwords |

Combine input from system owners, authorized configuration inspection, and authentication traces. One day of logs does not prove no job runs only monthly or during recovery.

If a domain admin account is found running an application needing narrow permissions, record this as an excessive-privilege issue. For planned changes, migrate dependencies to a lower-privilege identity beforehand or under a separate controlled plan. On suspected compromise, balance isolation and service recovery under incident procedures without delaying indefinitely because dependencies are hard to handle.

### Do Not Use "Service Still Running" as Evidence

A service, administrative session, or connection pool may continue operating after a password change thanks to established authentication state. It may fail only when creating a new session or restarting. Therefore, verification plans must include an appropriate fresh authentication path rather than just observing live processes.

## 4. Designing Permissions for the Rotation Connector

The connector needs an AD DS-permitted mechanism to change the target account's password. Distinguish two forms of operation:

- **Password change with current credential:** relies on the account's own authentication and change permissions under supported protocols.
- **Password reset by a delegated identity:** uses a separate permission, often critical when the current credential is no longer valid or reconciliation is needed.

Usability, permission requirements, and error semantics depend on the connector, policy, and account. Do not grant Domain Admin to every connector merely to avoid dealing with permission errors.

Authority to reset the password of a domain admin account is itself a very powerful privilege: whoever holds it can control that account's credential. Even if scoped to one account, protect the reset identity commensurately with the target account's impact.

| Control Layer | Requirements to Define |
|---|---|
| Account scope | Connector operates only on onboarded and assigned accounts |
| Domain/environment scope | Do not use development identities to change production credentials |
| Connection and protocol | Use supported and properly protected auth/password-change paths; verify exact target |
| Policy and approval | Callers cannot arbitrarily pick any account and request a reset |
| Connector configuration | Restrict permissions to edit endpoints, domain mappings, plugins, or executable code |
| Execution identity lifecycle | Has its own owner, credential protection, rotation, and recovery method |

Protection mechanisms on administrative accounts/groups in AD DS can prevent ordinary delegation from working as on standard accounts. Inspect effective permissions and relevant protection mechanisms; do not widen ACLs or disable protections en masse just to make rotation tasks run.

For powerful admin accounts, protect the connector host, deployment pipelines, runtime permissions, and anyone able to modify code. Lacking vault API read access does not preclude observing or abusing credentials inside components actively using them.

## 5. Choosing Preconditions and Execution Timing

Rotation may arise from policy schedules, post-sensitive-use triggers, personnel changes, emergency processes, or suspected credential exposure. This lesson prescribes no universal time cadence; cadences must fit organizational risk, account type, and execution capacity.

For planned rotation, confirm:

1. Exact account, exact domain, privileges, and verified mapping.
2. Business/infrastructure owner and approvals within scope.
3. Needed domain controllers, connectivity, and directory state ready for changes.
4. Password policies applying to the account and connector compatibility in generating/submitting passwords.
5. Consumers, sessions, and jobs inventoried; clear impact window and verification method.
6. No other rotation/reconciliation currently modifying the same account.
7. Feasible reconciliation, recovery plan, and emergency path.
8. Evidence storage, alerting, and tracking for incomplete portions.

New passwords must be generated by an appropriate random mechanism and satisfy the account's effective policy. Do not pick an arbitrary length or character set and assume every domain and connector accepts it. History, password age, fine-grained policies, and protocol constraints must be verified in integration design.

If a password is suspected compromised, priority objectives may be blocking unauthorized use and handling live privileges. Incident plans must define these steps along with evidence preservation; do not simply run routine scheduled rotation and report done.

## 6. Controlled Rotation Workflow

```mermaid
sequenceDiagram
    participant O as Operator or orchestrator
    participant P as PAM / policy
    participant V as Vault
    participant C as Connector
    participant D as AD DS
    participant U as Broker / consumer
    O->>P: Request rotation for exact account
    P->>P: Verify permissions, approvals, and dependencies
    P->>V: Record task and expected revision
    P->>C: Execute change within scope
    C->>D: Change or reset password per permitted mechanism
    D-->>C: Outcome or indeterminate state
    C-->>P: Report task
    P->>V: Sync version per supported workflow
    C->>D: Verify fresh authentication and related state
    P->>U: Issue new version / update consumers
    U-->>P: Verification outcome
    P->>P: Reconcile, handle old state, and record evidence
```

This is a logical flow; it does not require every product to write to the vault after changing AD DS. Some designs store a pending version before making the change. What is mandatory is knowing which credential may be valid at each milestone and never issuing an unverified version to consumers.

### Critical Execution Gates

- **Identification:** use stable IDs and managed domain mappings; do not trust arbitrary display names or hostnames from requesters.
- **Coordination:** task identifiers and conflict control on the same real account, even when multiple secret IDs point to it.
- **Mutation:** execute only via authorized connectors, over protected paths, against the exact target.
- **Synchronization:** update vault with revision checks or equivalent controls to avoid overwriting newer tasks.
- **Verification:** check fresh authentication at the right target and relevant operational capability.
- **Closure:** do not close the task while indeterminate results, un-updated consumers, or privileges remain to be handled.

There is no need to return the password to approvers or operators for them to know rotation succeeded. Connectors and brokers can provide verification results and evidence references without outputting plaintext.

## 7. Domain Controllers and Replication

A password change is accepted via an appropriate domain controller and propagated via AD DS mechanisms. This is an operational factor that must enter verification, especially across multiple sites, degraded links, or replication failures.

Distinguish:

| Milestone | What Can Be Concluded |
|---|---|
| One domain controller accepts the change | Evidence exists that the operation was accepted at that point per protocol |
| Fresh authentication succeeds over one test path | Credential is accepted on that path at the time of testing |
| Administrative/consumer paths verified | Tested paths can use the new credential per recorded results |
| Replication state and dependencies meet criteria | Basis exists to close verification within defined scope |

Do not equate a single successful login with convergence across all domain controllers and consumers. DC locator mechanisms, authentication forwarding, caching, and replication can make actual results differ from tester assumptions.

The PDC emulator role plays a part in certain AD DS password/authentication behaviors, yet it is not a guarantee that the whole domain instantaneously shares identical state or that every check need only hit one endpoint. Design must rely on actual paths used by connectors and consumers.

Do not try to "sync" by resetting the same account sequentially across every DC as if they were independent accounts. When replication anomalies occur, resolve infrastructure causes per procedure, limit retries, and keep unverified status where evidence is lacking.

For read-only domain controllers or specialized cache configurations, review policies and capabilities of related authentication paths; do not push powerful admin credentials to a location merely to make testing more convenient.

## 8. Post-Change Verification

Verification must produce evidence of the new credential without relying on a previously authenticated session. Testing methods must align with the account's policy and protocols; do not disable protections just to make an old test method work.

A verification plan may include:

1. Confirming the change task has a clear outcome or was reconciled via supported mechanisms.
2. Establishing a fresh authentication context using the managed credential on the exact domain/account, over an authorized path.
3. Recording observable endpoint/DC or authentication path details, timestamp, and outcome.
4. Checking a minimal, harmless administrative action within authorized scope if needed to prove usability; do not run destructive tasks to test permissions.
5. Verifying brokers, admin tools, and relevant consumers after receiving the new version.
6. Assessing replication state and critical paths against finalized criteria.

Successful authentication proves only part of the picture: it does not prove all admin rights are right, all jobs updated, or the old password is no longer accepted in every context. Reports must preserve these boundaries.

### Limiting Old-Password Testing

Do not repeatedly test the old password across all DCs or tools looking for a rejection. Such attempts can trigger alerts, increment bad-password counters or lock out the account per configuration, and increase the number of places handling the credential.

If policy requires verifying the old value is no longer usable, define permitted methods, attempt limits, timing, and test paths. Interpret results according to protocol, replication, and system transition behavior; do not impose a blanket assumption that everywhere must reject simultaneously immediately after the operation.

### Avoiding Credential Exposure During Testing

Do not put passwords into tickets, history-logged commands, process arguments, URLs, or diagnostic logs. If recording maintenance sessions, verify authentication steps do not inadvertently capture credentials in evidence. Result reviewers can read status and test references without seeing the password.

## 9. Remaining Sessions, Kerberos Tickets, and Privileges

Password rotation is not a mechanism for revoking all already-authenticated activity. In AD DS, consider login sessions, administrative connections, authentication contexts, and issued Kerberos tickets.

An account may have established sessions before the password changed. Those sessions or tickets should not be considered invalidated merely because the vault switched to a new version. Remaining validity depends on protocol, lifetimes, session state, and resource mechanisms.

| Persisting Object | What to Evaluate |
|---|---|
| Sessions via PAM proxy | Does the proxy actually close connections upon check-in/revocation? |
| Direct sessions outside PAM | Are they detected, attributed to a subject, and handled per procedure? |
| Issued Kerberos tickets | Lifetimes, continued usability, and mitigation measures in specific scenarios |
| Tool or application sessions | Are they holding old auth state or reusing connections? |
| JIT privileges | Groups/roles removed, yet do sessions/tokens still hold prior privileges? |
| New access paths created by account | Any unexpected users, keys, scheduled tasks, or policy changes? |

For periodic rotation, policy may allow some legitimate sessions to end as scheduled. On suspected compromise, blocking new issuances, closing sessions, addressing endpoints, and inspecting occurred changes may be needed. Behavior must be predefined and enforced where authority actually exists to stop access.

Do not use rotating one domain admin account to conclude all domain authentication material has been changed. If an incident shows deeper impact to the directory, keys, or ticket-issuing mechanisms, scope investigation/recovery under separate incident procedures.

## 10. Timeouts, Partial Failures, and Reconciliation

Rotation traverses at least the vault, connector, and AD DS; parties do not share an automatic atomic transaction. Tasks can lose response after the password has already changed in the domain.

| Failure Point | Possible State | Handling to Design |
|---|---|---|
| Change request not yet sent | No evidence domain credential changed | Stop, record cause, and clean up staged data |
| Domain rejects change | Password/policy/privileges or state unmet | Classify error; do not publish unaccepted version |
| Timeout after sending | Domain may or may not have changed | Keep indeterminate outcome, reconcile before retry |
| Domain changed, vault not updated | Broker/consumers may continue fetching old value | Restore consistency via protected workflow |
| Vault has newer revision than expected | Another task or out-of-band change occurred | Do not overwrite blindly; check state and coordination authority |
| Vault and domain match, consumer fails | Consumer config/cache/auth path may be wrong | Keep consumer item incomplete and remediate |
| Cannot verify on a critical path | Insufficient evidence to close overall | Report verified scope and pending items |

Retries must not generate a different password on each loop and lose track of the effective version. Task IDs, state, and retry semantics matching the connector are required. An orchestrator's distributed lock also does not automatically stop a stale runner from operating on the target after losing its lease; this limit must be addressed in execution design.

### When Reconciliation Is Needed

If the vault credential no longer works or change outcomes cannot recover via normal paths, reconciliation via an independent authorized reset privilege may be needed. Before resetting further, rule out wrong mapping, network errors, lockout states, and unclear replication.

Reconciliation usually does not mean reading the current password from AD DS. It may establish a new credential and bring vault, domain, and consumers back to consistency per product capabilities.

Reconciliation authority for domain admin accounts must be protected like a privilege capable of controlling those accounts. Do not use an uninventoried full-privilege reset account as a quick fix for all rotation failures.

## 11. Recovery Plans and Emergency Paths

Runbooks must specify who decides to halt, who executes recovery, valid privilege sources, and how to verify results. Do not wait until administrative access is lost to look for where emergency credentials are kept.

Distinguish:

1. **Unchanged in domain:** task can stop and retain old state if still safe, valid, and verified.
2. **Changed in domain:** reverting vault/consumer config may not restore authentication.
3. **Unknown outcome:** do not treat a submitted rollback action as proof of recovery.

Recovery may require setting a different new password and re-syncing rather than reusing the old password. History policies, exposure status, or connector mechanisms may make reverting to the old value unsuitable.

### Avoiding Circular Dependencies

If PAM performs administrative logins using the very account being rotated, the connector uses that credential, and the emergency path is accessible only after authenticating through the same domain, one failure can break both normal operations and recovery paths.

Analyze these dependencies and design suitable rescue paths: protected identities, accessibility when required components fail, minimal feasible scope, multi-party conditions where mandated, and usage evidence.

Do not keep a shared domain admin password in documentation "just in case." Do not automatically fail over brokers/consumers to a full-privilege backup account when rotation fails. Break-glass paths must be governed mechanisms with notifications and post-use reconciliation.

If an emergency scenario permits authorized personnel to receive the credential, record it as a separate disclosure path with corresponding authorization and post-use handling. Permission to open a broker session does not imply permission to view passwords.

## 12. Evidence, Acceptance States, and Monitoring

A "password changed" event alone does not prove rotation completed operationally. Correlate decision, domain operation, vault version, verification, and consumers.

| Evidence Group | Content to Consider |
|---|---|
| Identity | Account/stable ID, domain, secret ID, resources, and related mappings |
| Decision | Rotation reason, requester/approver, policy, and change window |
| Execution | Task ID, connector, executing identity, send timestamp, and result/timeout |
| Synchronization | Vault revision/version, pending or published state, conflict errors |
| Verification | Observable auth path/endpoint, timestamp, fresh context, and outcome |
| Consumer | Updated components, functional checks, and open items |
| Revocation/recovery | Session/privilege handling, reconciliation or break-glass, and confirmation results |

Do not log old/new passwords, full tokens, or connector credentials. Metadata, admin accounts, and session records can also be sensitive and require appropriate read permissions, integrity, and retention.

Outcomes can be separated into clear milestones:

- Change operation confirmed at directory.
- Vault credential verified via fresh authentication path.
- In-scope administrative paths and consumers verified.
- Residual sessions/privileges handled per policy or covered by clear exceptions.
- Unverified items, errors, or open investigations assigned accountable owners.

These milestones are a reporting model, not a mandatory state schema. Do not report "fully complete" when a critical job or administrative path remains untested.

Monitoring should detect rising authentication errors, overdue rotations, indeterminate tasks, password changes outside PAM, consumer version drift, and account usage over unexpected paths. Signals must be classified; rising logon errors may stem from network or policy, not always a reason to reset again.

## 13. Illustrative Scenario

An organization uses account `adm_ops_prod` with domain admin rights for tasks approved via a broker. The vault holds revision `rev-27`. During inventory, operations also discovers a legacy scheduled task using the same account and an admin tool at a standby site.

### Preparation

Resource owners confirm the purpose of each dependency. The scheduled task is evaluated for planned migration to a narrower-privilege identity; if not yet migrated, impacts and update methods must have accountable owners. The connector and rotation identity are checked for scope, effective privileges, and recovery paths.

The team agrees on verification criteria: new credential accepted via connector path, broker opens a fresh authentication context, standby-site tool checked, in-scope dependencies updated, and sessions requiring closure confirmed.

### Failure Mid-Task

The connector sends the password change request and times out. The broker has not received the new version, and an attempt to open a new session fails. A previously running session remains active.

Appropriate handling is:

1. Record an indeterminate change outcome; do not conclude the domain remained unchanged.
2. Prevent another task from modifying the same account within coordination scope.
3. Inspect mappings, connectivity, account state, connector evidence, and directory via supported mechanisms.
4. Restore vault-domain state via product workflow; if needed, use authorized reconciliation rather than guessing passwords.
5. Verify fresh login and update broker/dependencies per plan.
6. Check the standby site and related replication state; keep unverified status if site connectivity is down.
7. Handle live sessions per policy, preserve evidence, and investigate the timeout root cause.

The old session still running does not prove the vault password is still right. The broker successfully opening a new session on one path also does not prove the standby site is ready.

### Acceptable Report

An accurate report may state that vault-domain synced, the broker succeeded with fresh authentication, and the scheduled task was handled, while standby-site verification awaits a network item. Close the full scope only when finalized criteria are met or exceptions are clearly recorded per procedure.

## 14. Design Testing and Common Mistakes

The following cases are for planning tests in authorized environments and windows. Do not impact the production domain merely to test a failure branch.

| Scenario | Expected Outcome |
|---|---|
| Correct account and conditions met | Change within scope, no plaintext exposed to unnecessary parties |
| Duplicate account name in another domain | Mapping/ID prevents modifying the wrong object |
| Connector lacks sufficient privileges | Stops and reports clearly; does not grant Domain Admin or widen ACLs |
| Password fails policy | Does not publish unaccepted version; handled per connector |
| Timeout after sending | Keeps indeterminate outcome, reconciles before retry |
| Concurrent rotation/reconciliation | No conflicting changes outside designed semantics |
| Vault revision changes mid-task | Does not overwrite blindly |
| One site/auth path unverified | Reports open portion, does not extrapolate one test to whole domain |
| Consumer retains old configuration | Detected upon fresh authentication, with update/recovery steps |
| Revocation after suspected exposure | Handles sessions, tickets/tokens, and related access paths per incident scope |
| Emergency path needed | Accessible per scenario, with clear permissions and evidence |

Common mistakes include:

| Mistake | Consequence | Prevention |
|---|---|---|
| Selecting account solely by `Administrator` name | Changes wrong account or misses renamed account | Use stable ID and exact domain, verify before change |
| Forgetting services/jobs using the account | Disruption when they re-authenticate | Inventory dependencies, verify infrequent jobs, and reduce privileges per plan |
| Granting Domain Admin to connector to fix all errors | Sharply widens blast radius | Analyze required permissions and protect execution identity |
| Resetting same account sequentially on all DCs | Creates overlapping changes, hard to reconcile | Operate per AD DS mechanisms and verify replication/usage paths |
| Checking only an already-open session | Fails to detect wrong new credential | Use appropriate fresh authentication context |
| Treating timeout as unchanged | Retries can worsen desynchronization | Keep indeterminate state and reconcile |
| Restoring old vault as domain password rollback | Credentials can become mismatched again | Recover based on real states of all parties |
| Treating password change as revoking all privileges | Residual sessions/tickets or changes remain active | Separate revocation and response procedures per mechanism |
| Sharing password so multiple people verify | Increases copies and loses control | Broker/connector verifies, operators read evidence |

To self-check a design, answer:

1. Which identifier ensures the connector changes the right account in the right domain?
2. Through which groups, delegations, or mechanisms does the account hold strong privileges, and are they truly needed?
3. Which consumers re-authenticate only at startup, scheduled run, or site failover?
4. Which accounts can the rotation/reset identity affect, and who protects it?
5. If a timeout occurs after AD DS changed the password, how is the vault recovered without exposing the credential?
6. What does verification prove on each auth path, and what remains unverified?
7. Which sessions, tickets, and privileges can survive after rotation?
8. If both the domain and PAM degrade, is the emergency path still accessible per scenario?

Domain administrator account rotation must be operated as a high-scope privileged change. Reliable results come from accurate identification, controlled connector permissions, reconciled vault-directory state, verified usage paths, and evidence-backed handling of residual privileges.
