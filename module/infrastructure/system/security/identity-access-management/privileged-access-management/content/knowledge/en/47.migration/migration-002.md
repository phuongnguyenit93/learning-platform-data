# Migrate Shared Account: Moving Shared Accounts into PAM

## 1. Objectives and Scope

A shared account is an account used by multiple people or multiple components under the same identity on a target system. Common examples are a server's local administrator account, a network device's management account, a support account on an application, or a database administrative account whose password is known to multiple teams.

Moving that account into Privileged Access Management (PAM) is not just creating a record in a vault. The goal is to transfer credential control, privilege granting, access paths, and activity evidence to a process that has ownership, controls, and verifiability.

After this lesson, learners can:

- Determine whether a shared account serves human operations, workloads, or both.
- Map users, credentials, target systems, and dependencies before changing passwords.
- Choose between eliminating the shared account, keeping it as a target account behind PAM, or temporarily isolating it under an exception.
- Plan pilot, cutover, first rotation, testing, and access recovery.
- Define the evidence required to declare an account migration complete.

This lesson focuses on privileged shared accounts within system administration, applications, and sensitive infrastructure. Configuration samples and runbooks in this lesson are vendor-neutral design examples, not direct import syntax for a specific PAM product.

## 2. What Must Change After Migration?

### 2.1. Distinguish Three Identity Layers

An administrative session through PAM may involve three distinct identities:

| Layer | Example | Question to Answer |
|---|---|---|
| Requester | Individual user `ops.an` | Who is authenticated and requesting access? |
| PAM session or request | `REQ-4821`, `SESSION-771` | Under which policy and time window was access granted? |
| Target system account | `ops_shared` on `app-prod-07` | Which account executes operations on the target? |

Keeping `ops_shared` as the target account does not mean continuing to let the whole team share one PAM login account. Every person must have an individual identity at the request layer; only then does PAM have a basis to bind users to target account usage.

If the target application supports individual accounts and appropriate authorization, eliminating the shared account can provide stronger accountability. If a legacy system only supports one administrative account, that account can be kept behind a managed session-brokering or credential-checkout mechanism.

### 2.2. Compare Before and After States

| Aspect | Before Migration | Target State |
|---|---|---|
| Login | Whole team knows the same password | Users authenticate individually, usually with MFA |
| Authorization | Knowing the password grants use | Access granted on the right object, at the right time, for the right purpose |
| Credential storage | Notes, files, sharing tools, or memory | Vault controls storage, retrieval, and lifecycle |
| Access paths | Multiple poorly monitored direct paths | Approved and explicitly controlled paths |
| Rotation | Manual, lacking dependency checks | Mechanism to change and verify post-change login |
| Investigation | Logs only show `ops_shared` | Links user, request, PAM session, and target events |
| Revocation | Hard to revoke because users still know the password | Revoke individual access; handle credentials and active sessions |

Adding MFA at the PAM portal does not automatically protect an SSH, RDP, console, or API path that still permits direct use of the old password. Actual access paths on the target must also be verified.

### 2.3. Two Usage Patterns Require Different Controls

**Session brokering via proxy or broker:** the user requests a session to the target; PAM may use the credential without revealing it directly to the user. Credential masking, video recording, or command logging capabilities depend on the product, protocol, and deployment, and must be verified through testing.

**Credential checkout for use:** the user views or retrieves the credential for an allowed duration. Checkout expiration only ends issuance entitlement in PAM; a static password already revealed does not automatically become invalid on the target unless changed or disabled via an appropriate mechanism.

When credentials must be revealed, consider exclusive checkout if supported by the system, short durations, and rotation after use. Check the impact on active sessions and workloads before applying. Password rotation typically does not automatically terminate all previously issued sessions or tokens.

## 3. Choose the Migration Target Before Choosing the Tool

### 3.1. Shared Accounts Do Not Always Need to Be Kept

Classify each account by function and system capability:

| Situation | Preferred Approach | Points to Verify |
|---|---|---|
| Multiple admins share an account, but target supports individual identities | Create individual entitlements, apply least privilege, eliminate shared need | Do not mass-create accounts with privileges as broad as the old account |
| Device only has one suitable administrative account | Keep target account, place behind PAM, and control access paths | Ability to bind users to sessions, handling concurrent sessions |
| One account is used by multiple applications | Split into workload identities by application or responsibility boundary | Dependencies, ability to reload new credentials, and rollback |
| Humans and services share the same account | Separate the two flows before applying user-oriented rotation policies | Services do not suffer unscheduled password changes |
| Account is no longer needed | Disable or delete via approved process | Observe sufficient operational cycles and retain appropriate recovery path |
| Account serves emergency access | Manage via dedicated break-glass process | Usable during expected failures of PAM or IdP components |

Do not move an entire team into a single shared PAM identity just to preserve old habits. That destroys the basis for individual authorization right at the new control layer.

### 3.2. Least Privilege and JIT/JEA in the Plan

If the legacy account has full system administrative privileges while operators only need to view logs or restart a service, simply placing those same privileges into a new vault only changes how the password is stored. Consider role separation, Just Enough Administration (JEA), and Just-in-Time (JIT) access if supported by the system and product.

The plan must specify what expires: request privilege, credential retrieval privilege, access session, or execution privilege on the target system. A TTL in PAM does not automatically turn a static administrative account into an expiring privilege on the target.

Migration can be split into two milestones: bring credentials and access paths under control first, then reduce privileges in a separate change. If choosing this approach, document the remaining broad privileges, risk acceptor, and remediation deadline; do not mark the least-privilege goal complete until verified.

## 4. Account and Dependency Inventory

### 4.1. The Inventory Unit Is an Account Within an Authentication Scope

Two hosts sharing the username `admin` do not necessarily share an identity. Conversely, a domain account or centralized application account can impact many systems.

Each record should include an identifier consisting of authentication scope, affected system or system group, and username. Local accounts, domain accounts, database accounts, and application accounts must be distinguished before determining rotation blast radius.

Important inventory fields:

- Account ID, username, target system, environment, and authentication scope.
- Business owner, technical owner, and change decision authority.
- Current privileges, usage purpose, data and service sensitivity.
- People, groups, tools, and workloads using the account.
- Authentication method: password, SSH key, certificate, token, or other mechanism.
- Known credential storage locations and how users currently retrieve credentials.
- Access paths: protocols, connection sources, consoles, and out-of-band management paths.
- Credential change capability, format constraints, maintenance windows, and login testability.
- Active sessions, connections, or tokens independent of password state.
- Recovery mechanisms, account administration, and lockout handling.

The inventory file stores references to protected secrets only. Do not put passwords, private keys, tokens, or credential copies into migration sheets, tickets, or test logs.

### 4.2. Dependencies Must Be Collected from Multiple Sources

Administrator interviews are one source, but usually insufficient. Cross-check authentication logs, service configurations, schedulers, pipelines, monitoring tools, configuration stores, and information from application owners within authorized scope.

For each dependency, know where the credential is retrieved, when it is used, caching behavior, reload method, and how to test success. A weekly backup job may not appear during a two-hour observation window.

Distinguish three dependency groups:

1. **Interactive:** administrators, support vendors, on-call teams.
2. **Non-interactive:** services, jobs, backup tasks, pipelines, monitoring, or automated scripts.
3. **Recovery:** recovery jobs, password-reset accounts, console paths, and break-glass procedures.

The observation window must cover relevant usage cycles or have equivalent testing evidence. Absence of logs does not prove the account has no remaining dependencies.

### 4.3. Secret-Free Inventory Sample

```yaml
# Design example, not a PAM product import schema.
account_id: pam-mig-002
identity:
  username: ops_shared
  authority: local-app-prod-07
  target: app-prod-07
environment: production
owners:
  business: application-owner
  technical: platform-operations
usage:
  interactive:
    - platform-oncall
  non_interactive:
    - nightly-health-check
    - monthly-export
credential:
  type: password
  location_reference: approved-secret-record
  value: OMITTED
access_paths:
  - approved-management-network
  - approved-recovery-console
migration:
  target_pattern: individual-request-to-shared-target
  dependency_review: pending
  first_rotation: blocked-until-dependencies-verified
  change_reference: CHG-4821
```

`authority` in the example distinguishes this local account from identically named accounts elsewhere. The `OMITTED` value emphasizes that this is a planning document; actual secrets must go through the vault's approved ingestion mechanism.

### 4.4. Signals to Stop Before Rotation

Do not change credentials when an active dependency lacks an accountable owner, when account recovery is unknown, or when impact scope is not properly determined. Similarly, if onboarding a credential into PAM automatically triggers rotation, dependencies must be resolved before enabling that mechanism.

Inventory cleanup, entitlement design, and connector testing in an appropriate environment can continue while waiting. What must stop are changes that could sever access, not all preparation activities.

## 5. Designing Ownership and PAM Policies

### 5.1. Separate Usage Rights from Vault Administration Rights

Someone allowed to open a session to an account should not necessarily be able to view the password, modify policies, change owners, or delete records. The PAM administration team should also not automatically be allowed to use all business accounts simply because they operate the platform.

| Role | Responsibility in Migration |
|---|---|
| System owner | Confirms need, dependencies, and operability after cutover |
| Application owner | Validates business flows and workloads using the credential |
| PAM team | Creates records, connectors, policies, and PAM operational evidence |
| IAM team | Ensures individual identities, access groups, and revocation flows |
| Network/OS team | Implements and tests approved management paths |
| Monitoring team | Ingests events, verifies alerts, and ensures traceability |
| Change coordinator | Makes go/no-go decisions, records cutover milestones, and triggers recovery |

One individual may hold multiple roles in a small organization, but who approves and who executes must still be clearly specified. For sensitive accounts, consider separation of duties and independent approval per policy.

### 5.2. Decisions to Finalize

Before cutover, answers must be established for the following questions:

- Who can request use of the account, and from which source is that group managed?
- Who can approve, under what conditions, and how are after-hours requests handled?
- Is credential checkout allowed, session-only allowed, or both?
- Are concurrent sessions permitted, and how does concurrency affect attribution?
- How are request, session, and retrieval durations configured?
- Does rotation occur periodically, after reveal, after session, or event-driven?
- When rotation or credential verification fails, what state does the account transition to?
- Who is permitted to perform reconcile/reset, and how is that privilege protected?
- How are logs, recordings, and sensitive in-session information accessed and retained?

Do not turn on all new control features simultaneously without test criteria. Every control must have expected behavior, a verification method, and failure handling.

### 5.3. Credentials Used to Manage Credentials

A connector may require password-change privileges or a dedicated recovery account to fix state drift. Those privileges are also privileged access and must be included in inventory, authorization, and monitoring scope.

Do not design a circular dependency where only the broken account can fix itself. At the same time, a reconcile account with broad privileges across many targets increases blast radius; scope it tightly and test only the minimum privileges required by the management mechanism.

## 6. Planning Migration Waves and Go/No-Go Criteria

### 6.1. Group Waves by Dependency

A migration wave should be a unit that can be tested and recovered independently, not simply a count of usernames. Multiple accounts sharing one connector, belonging to one application cluster, or sharing one secret-update pipeline can create correlated risks.

A pilot should have limited blast radius yet represent real integration patterns. A lab account with no workloads does not prove that changing a production account with scheduled jobs will be safe.

Example wave breakdown:

1. Interactive administrative accounts on low-dependency systems.
2. Administrative accounts on production systems with maintenance windows and on-call owners.
3. Accounts with workloads after identity separation or secret integration is complete.
4. Sensitive accounts, legacy systems, and cases requiring time-bounded exceptions.

This is an illustrative organization; actual priority also depends on credential exposure risk, sensitivity, outage tolerance, and emergency handling needs.

### 6.2. Gate Before the First Change

Only decide "go" when wave conditions have been verified:

- Right account and right system; owner confirms impact scope.
- Current credential safely ingested and validated per procedure.
- Dependencies have owners, update plans, and tests.
- Connector has suitable connectivity, privileges, and credential format support.
- Authorization, MFA, approval, and duration policies tested.
- Independent recovery path suited to expected failures.
- Logging and evidence correlation working.
- Decision maker, incident responder, maximum duration, and rollback conditions defined.

Time limits, error thresholds, and retry counts must be decided in the system's plan. Illustrative figures in documentation do not replace those limits.

## 7. Migration Procedure from Preparation to Cutover

### Step 1 — Lock Baseline and Change Authority

Record current account state, privileges, credential references, access flows, open sessions, and service status. Store configurations needed for recovery in a protected location; backups containing secrets must be handled as secrets.

Identify who currently holds credential-change authority. During the cutover window, prevent the legacy team and PAM from changing the password independently at the same time. An unplanned change can leave the vault holding a different credential from the target.

### Step 2 — Decouple Unsuitable Dependencies

If the account is used by both humans and an automated task, create or move the task to a separate identity where possible. Workloads need separate privileges and credential lifecycles; do not use human checkout privileges as a secret-delivery mechanism for background services.

If decoupling is not yet possible, list all consumers and coordinate updates. It may be necessary to stop consumers, rotate during a change window, load the new credential, and restart them. Do not assume the system supports two simultaneous passwords; only use parallel transition if the target truly supports and has been tested with it.

### Step 3 — Onboard into PAM in Appropriate Control Mode

Create exactly one managed record for the identity within the defined scope, assigning owner, permission groups, and policies. Ingest the credential via an approved method, avoiding secret exposure in command history or logs.

If the product supports an onboarding stage without automatic credential change, use it to verify mapping and reachability before enabling rotation. If onboarding automatically rotates the credential, treat that as part of cutover and apply all pre-change gates.

Do not let two PAM systems or two rotation jobs act as active management sources for the same credential. When migrating from a legacy tool, establish a clear management handoff point and stop legacy jobs before the new tool takes responsibility.

### Step 4 — Test Request Flow and Pilot Session

An operator uses an individual identity, performs MFA, and requests access per policy. The approver checks scope and purpose, then the user opens a session or retrieves the credential as designed.

Select a low-impact verification operation agreed upon by the owner. Verify target account, effective privileges, and target system events. If write or special administrative functions must be tested, use test objects and approved rollback conditions.

End the session and check behavior when the request expires. Verify denial cases as well; testing only success is insufficient to prove policy enforcement.

### Step 5 — Perform First Rotation and Re-Verify

The first rotation is a critical test: it proves PAM can change the credential on the target, store the accurate value, and use the new value. Simply writing a secret into the vault proves none of those things.

Required logical sequence:

1. Confirm change window, workload status, and recovery path.
2. Execute rotation via the chosen mechanism.
3. Check operation status and PAM record status.
4. Perform a fresh authentication from the approved flow.
5. Verify non-interactive consumers and related functions.
6. Confirm the old credential is no longer accepted via a controlled test, if included in the plan.
7. Handle old sessions and tokens according to system-specific mechanisms.

Testing the old credential can increment failed-login counters or lock the account. Limit test attempts and coordinate with lockout policies; do not loop credential attempts to guess state.

### Step 6 — Switch Access Paths and Handle Legacy Channels

Once the new path is verified, apply changes so regular users only access through the approved path. This may require coordinating network rules, protocol settings, OS privileges, source groups, and operational procedures.

Any out-of-PAM recovery path retained must have an owner, privilege restrictions, credential controls, and dedicated monitoring. A managed exception differs from a backdoor left open because no one checked.

Revoke access on legacy credential stores and handle known copies per policy. Deleting a shared file does not prove everyone forgot the password; rotation is the step that invalidates old credential copies, provided no alternative authentication mechanism remains with the same privileges.

### Step 7 — Hypercare Monitoring and Handover

During post-cutover monitoring, watch for authentication failures, rotation errors, unusual denied requests, direct access, scheduled jobs, and operations team feedback. Observe enough business cycles to evaluate identified dependencies.

Hand over to the operations team when runbooks, on-call staffing, alerts, evidence, and active exceptions list are in place. Do not indefinitely extend special support status to mask missing ownership or missing standard operational procedures.

## 8. Illustrative Scenario: Administrative Account with Hidden Dependencies

### 8.1. Current State

`ops_shared` is a local administrator account on `app-prod-07`. Six operators know the password. A `nightly-health-check` task and a `monthly-export` task also use this account. The manager initially listed only the six people and planned to enable rotation after every session.

If deployed immediately, an administrator's session ending could change the password before the next job run. Because `monthly-export` did not run during a short pilot, the outage could surface days after the deployment team declared success.

### 8.2. Resolution Design

- Create separate workload identities for the two tasks per application capabilities, with privileges needed for each task.
- Update secret retrieval and verify credential reloading for each consumer.
- Test the jobs using a representative scenario approved by the owner rather than merely waiting for the schedule.
- Keep `ops_shared` as an interactive account behind PAM for the current phase.
- Each person uses an individual identity, time-bounded requests, and opens sessions via the approved administrative path.
- Place privilege reduction or removal of `ops_shared` into the next target milestone if supported by the system.

If separate identities cannot be created immediately, treat the two tasks as formal dependencies of the account: use a coordinated rotation schedule, limit blast radius, and record a time-bounded exception. Rotation after every session cannot be applied yet if that behavior disrupts consumers.

### 8.3. Illustrative Timeline

```text
Preparation     : identify owners, consumers, secret reload method, and recovery path
Pilot           : test equivalent account, privileges, connector, and evidence
Pre-cutover     : separate two workloads; verify jobs with new identities
Cutover         : onboard, open test session, rotate, fresh authentication
Lock old path   : restrict direct access per tested plan
Monitor         : observe jobs, subsequent rotation, and after-hours flows
Handover        : owner sign-off, close change, and record remaining exceptions
```

A milestone in the timeline is closed only when corresponding evidence exists. Completing a subsequent step does not compensate for an unresolved failed test in an earlier step.

## 9. Acceptance Testing Matrix

Expected results and evidence sources must be defined beforehand. Testing in production must stay within the approved change scope, especially regarding lockouts, session termination, and access-path changes.

| Group | Scenario | Required Outcome | Evidence |
|---|---|---|---|
| Valid access | Authorized user opens session within window | Uses right account and right target | Request, session ID, and target events |
| Denied access | Out-of-group user requests access | Not granted privilege or credential | Policy decision event |
| Approval | Request requiring approval | Executed only after authorized approval | Approver, timestamp, scope |
| Expiration | Request or retrieval right expires | Cannot reuse expired right per design | Denial decision and request status |
| Active session | Duration ends during active session | Terminates or continues strictly per defined policy | Termination log, duration, and target event |
| Rotation | PAM changes credential then authenticates fresh | Managed value and target synchronized | Rotation result, fresh authentication |
| Old credential | One controlled attempt post-rotation | Old credential rejected if fully replaced | Redacted test log |
| Consumers | Run inventoried workloads | Functions properly with new credential or identity | Job result and business check |
| Legacy path | Connect from unapproved source | Blocked per design | Corresponding network or auth log |
| Revocation | Remove one user's entitlement | No new access or sessions violating policy | IAM/PAM logs and test result |
| Recovery | Simulate selected failure | Recovers per runbook under tested conditions | Timeline and test record |
| Attribution | Select a known test action | Links user, request, session, and target | Correlated event chain |

Revocation testing must distinguish new session creation rights from active sessions. If existing sessions persist by design, the runbook must specify how to detect and terminate them when needed.

If multiple concurrent sessions share one target account, target logs may not suffice to attribute every command to an individual based solely on username. Session metadata, connection source, timing, and appropriate correlation data must be used; explicitly note limitations when evidence cannot distinguish users.

## 10. Common Failures and Recovery Plans

### 10.1. Failure States Are Not Equivalent

| Symptom | Possibilities to Check | First Action |
|---|---|---|
| PAM cannot connect to target | Network, DNS, protocol, connector, or target health | Check connectivity and service health before resetting password |
| Rotation errors, current credential still works | Change operation rejected or did not occur | Verify state on target and failure reason |
| PAM fails to authenticate post-rotation | Drift, target changed but storage failed, account lock, or other error | Stop uncontrolled retries, determine state, and use recovery runbook |
| User opens session, but job fails | Unupdated dependency or consumer using stale cache | Contact consumer owner, check secret loading mechanism |
| Vault correct, but session fails to open | Broker/proxy error, policy, or session resource error | Separate session-brokering failure from credential error |
| Legacy path still works post-cutover | Rules do not cover source/protocol or overly broad exception | Identify actual path and remediate under approved change |

Do not repeatedly reset credentials before knowing whether the issue is network or password. Repeated retries can lock the account, introduce more changes, and destroy investigation evidence.

### 10.2. Rollback Does Not Necessarily Mean Restoring the Old Password

A valid rollback restores administrative capability and an acceptable operational state while maintaining appropriate controls. It may involve restoring access-path configurations, switching to a prepared emergency path, or setting a new credential and resynchronizing PAM and consumers.

Do not default to resetting back to the old password, especially if that password was exposed or distributed to many people. Some systems also block reuse via password history. If the incident involves suspected compromise, coordinate with incident response when choosing the recovery state.

Distinguish situations:

- **Before rotation:** cutover can be deferred and old state retained within change limits, if no controls were changed or credentials exposed.
- **After rotation:** determine which credential is currently valid and consumer status; do not guess whether vault or target is definitely right.
- **After locking legacy paths:** reopening must have scope, duration, owner, and monitoring; do not open the entire network to solve a local failure.
- **After revoking user privileges:** address new privileges, existing sessions, and revealed credentials according to system capability.

### 10.3. Decision Runbook Template

```text
When a cutover step fails:
  1. Halt new sessions and new credential changes within the incident scope.
  2. Maintain a single coordinator and a single active credential authority.
  3. Record timestamp, account ID, change ID, and error code; do not record secrets.
  4. Check target system, network, PAM, and consumer health.
  5. If the active credential cannot be determined:
       use the approved recovery plan;
       perform controlled reset/reconcile if appropriate;
       verify fresh login and synchronize consumers.
  6. If time or impact thresholds are exceeded:
       authorized decision-maker invokes rollback/recovery.
  7. Proceed only when state is clear and mandatory tests PASS.
```

The runbook must specify who executes and how recovery privileges are used. A note saying "contact admin" is insufficient when the admin account itself is the one losing access.

## 11. Evidence and Completion Conditions

### 11.1. Minimum Evidence Chain

For a sample session, it should be possible to link:

```text
Individual identity
  -> permission group and authentication decision
  -> request with purpose, target, and duration
  -> approval if required by policy
  -> target account and PAM session
  -> selected events/actions on target system
  -> session end and post-use credential handling
```

Time synchronization must be accurate enough for correlation, with log source timezones known. Preserve request, session, and account IDs rather than merely saving screenshots showing usernames.

Recordings may contain sensitive data. Viewing rights, retention, data protection, and recording exports must follow organizational policy. Do not use recordings as password storage or include secrets in acceptance documents.

### 11.2. Separate Management States to Avoid Over-Reporting

| Status | Meaning |
|---|---|
| Inventoried | Account, owner, and verified usage scope known |
| Onboarded | PAM record and related configuration exist |
| Access tested | Selected access flow functions |
| Rotation tested | Credential change and fresh login succeed |
| Cut over | Access paths and consumers transitioned per plan |
| Accepted | Meets criteria, evidence, handover, and exception handling |

"Onboarded" does not substitute for "accepted." If a direct path not meeting the design is retained, the record must reflect an exception or remaining work.

An account should only be counted as completely migrated when:

1. Identity and owner are accurate, and dependencies are verified.
2. Users use individual identities at the request layer.
3. Privileges and credential/session delivery meet selected policies.
4. Rotation or corresponding lifecycle mechanism is tested and verified.
5. Consumers operate normally, and old sessions or tokens are handled per plan.
6. Legacy paths are closed or converted into managed exceptions.
7. Traceability evidence, alerts, runbooks, and handover are in place.

### 11.3. Measure Progress with a Clear Denominator

Example: a wave has 24 accounts in scope. All 24 are onboarded, 21 have tested rotation, and 18 have completed cutover and acceptance. Then the onboard rate is 24/24, rotation-tested rate is 21/24, and acceptance rate is 18/24.

Do not report an overall 100% if only record creation is done. Also do not treat the six unaccepted accounts as uniform: some may be waiting on dependencies, some may have exceptions, and some may have failed tests.

Beyond counts, track high-risk account groups, exception age, rotation errors, dependencies without owners, and post-cutover direct access. This measurement clarifies remaining risk rather than merely counting vault entries.

## 12. Mistakes to Avoid

**Ingesting the credential and declaring completion.** This does not prove rotation, access-path control, or revocation. Bind statuses to specific acceptance evidence.

**Changing passwords before knowing consumers.** The consequence can be background jobs failing days later. Inventory full usage cycles, test consumers, or explicitly note unproven items.

**Enabling post-session rotation on accounts shared with services.** A policy suitable for humans can disconnect consumers. Separate identities or coordinate credential lifecycles first.

**Keeping all legacy privileges just because the account entered PAM.** A vault protects credentials; it does not automatically narrow privileges on targets. Have a separate least-privilege plan or integrate it into migration.

**Treating checkout expiration as password invalidation.** A revealed credential can still be used on the target until changed or revoked by an effective mechanism.

**Assuming rotation terminates all sessions.** Sessions and tokens have their own lifecycles. Explicitly determine each system's behavior and test when immediate revocation is needed.

**Letting two management systems change the same credential.** This is a source of state drift. Transfer management authority at a clear milestone and verify legacy jobs have stopped.

**Keeping an emergency path without testing it.** Recovery procedures may depend on the very component failing. Test representative failure scenarios and record limitations of each path.

**Using target account logs to definitively claim who acted.** With shared accounts and concurrent sessions, additional evidence correlation is needed; if insufficient, explicitly document attribution limits.

## 13. Migration Design Practice Exercise

A management device has account `netops_shared`. Four internal staff and an external support team know the password. A configuration backup tool connects nightly using this account. The device has a recovery console; the ability to create individual accounts is limited. The deployment team plans to put the account in the vault and change the password immediately.

### Requirements

1. List missing information needed before changing the credential.
2. Propose migration targets for users, the vendor, and the backup tool.
3. Identify at least one valid-access test, one denial test, and one recovery test.
4. State conditions for closing direct access paths.
5. Write verifiable completion criteria for the account.

### Reasoning Hints

First determine owner, account privileges, password-change mechanism, authentication scope, ability to create separate identities, vendor access source, and how the backup tool loads secrets. Also verify whether the console actually works when expected PAM or IdP paths fail.

Internal users and the vendor should have individual identities or managed external identities at the PAM request layer, role-based privileges, and appropriate durations. Vendor privileges require an owner and revocation mechanism when contracts or support sessions end.

The backup tool should have a workload identity and appropriate privileges if supported by the device. If sharing the target account is unavoidable, establish a credential update plan for the tool, test fresh authentication, and verify backup results before enabling routine rotation.

Close direct paths only after PAM flows and recovery paths are verified, consumers are operational, and authorized personnel accept the results. If a path must remain, record it as an exception with scope, duration, and monitoring.

## 14. Self-Check

**Is an account already appearing in the vault considered migrated?** Not enough. Credential lifecycle, privileges, access paths, consumers, and handover evidence must be verified against wave criteria.

**Is it mandatory to delete every shared account on target systems?** Not every system supports this. The target account may be kept, but individual identities must be enforced at the request layer with attribution limits documented. Whenever possible, prioritize eliminating sharing or reducing privileges.

**Why must a fresh login be tested after rotation?** Existing sessions may continue working even if the new credential was not synchronized properly. Fresh authentication tests the post-change credential usage path.

**What should be done if a job with an unknown owner is discovered during the cutover window?** Stop steps that could affect the job, record the dependency, and find an accountable owner before proceeding. Do not guess the job can be ignored simply because no error has appeared yet.

**When can rollback reopen a legacy path?** When that option is in an approved plan or accepted by an authorized decision-maker during an incident, has clear scope and duration, and does not lose credential control or evidence. Reopening a legacy path is a controlled change, not a default reflex.

A quality shared-account migration plan must answer four overarching questions: who uses it, via which path, how credentials change, and where evidence is retrieved. Only when those answers have been verified across the actual scope is the account ready to transition to steady-state PAM operations.
