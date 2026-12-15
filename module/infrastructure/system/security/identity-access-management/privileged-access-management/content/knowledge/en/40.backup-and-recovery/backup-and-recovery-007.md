# Recovery order: restoration sequence for PAM systems

## Lesson objectives

A backup may contain complete data yet still fail to return a Privileged Access Management (PAM) system to a usable state. A password vault starting cleanly does not prove decryption keys are right, user identities remain trustworthy, access rights remain active, or credentials in the vault match credentials on target systems.

**Recovery order** is the sequence for restoring components and re-enabling capabilities based on dependencies, business priority, and safety conditions. In PAM, the target outcome is not merely "services are running", but that:

- The right people receive the right privileges for the right duration.
- Credentials used are current and remain unexposed during recovery.
- Privileged sessions can be controlled, terminated, and traced.
- Old components can no longer write or issue permissions in parallel.
- Every reopened capability has verification evidence and an accountable owner.

This lesson belongs to the **Backup and Recovery** chapter and focuses on designing a restoration sequence for vaults, access policies, authentication, credential rotation, target connectivity, and session monitoring. Illustrated sequences are design models; physical restore steps and consistent datasets must follow the actual system's architecture, encryption mechanisms, and runbooks.

## 1. Distinguishing data restore order from privilege reopening order

During a PAM incident, at least three related yet non-identical processes occur.

| Process | Question to answer | Examples |
|---|---|---|
| Data restore | Which data must be brought into the recovery environment? | Vault copy, configuration database, session recordings, encryption metadata |
| Capability restoration | Which capability has all prerequisites to operate? | Decrypting a test item, authenticating recovery users, checking policies |
| Reopening for use | Which groups may use that capability and within what scope? | Recovery team only, pilot group, then production groups incrementally |

An encrypted database may be restored before restoring access to decryption keys. However, services depending on that data must not open to users until decryption, integrity checks, and key-source verification finish.

Similarly, historical session data may continue restoring in the background while new sessions already use a dedicated evidence pipeline. That is valid only when the new pipeline is verified and temporary absence of history is approved for that scope. Never allow new sessions without evidence logging simply because historical storage is still restoring.

### 1.1. Restoring data does not restore current reality

Suppose:

- 01:00: vault backup contains credential version 18.
- 01:20: system rotates target credential to version 19.
- 01:40: PAM suffers an outage.
- 02:10: vault is restored from the 01:00 backup.

The vault can read version 18, yet the target accepts version 19. Checking only service health could lead the recovery team to reopen a technically working credential store that fails in use.

Similar risk applies to permissions:

- A user's access is revoked at 01:15.
- Policy backup was taken at 01:00.
- Restoring as-is can reinstate the old privilege.

Therefore, recovery order must include **reconciling state newer than the backup** before opening privileges: credential changes, revocations, access approvals, emergency exceptions, and service identities.

### 1.2. Recovery order must express conditions, not just sequence numbers

A list like "database → vault → connector → users" omits crucial details. It does not explain when the database is trustworthy, when connectors may run automated tasks, or when users may receive privileges.

A useful recovery step must specify:

1. Verified input dependencies.
2. Scoped recovery operation.
3. Output verification evidence.
4. Gate conditions to advance.
5. How to hold the system in a restricted state if checks fail.

A service may be restored yet remain **isolated** or **recovery-team only**. That is an intentional operational state, not proof that recovery is finished.

## 2. Building the dependency graph

Recovery order derives from a dependency graph. Each node should represent a capability small enough to verify; each edge denotes "B requires verified output of A".

Conceptual example:

~~~text
Recovery authority approval + clean toolkit
                    |
                    v
Isolated recovery env + management network + trusted time
          |                    |                  |
          v                    v                  v
Verified backup data      Key material     New evidence pipeline
          |                    |
          +----------+---------+
                     v
        Vault / consistent data state
                     |
                     v
      Current policies + recovery authentication
                     |
                     v
      Isolated connectors + target reconciliation
                     |
                     v
       Controlled pilot access and session logging
                     |
                     v
       Expand by prioritized service groups
~~~

This diagram does not imply every product requires identical components or identical physical restore orders. For instance, an external HSM architecture differs from one using separately protected key recovery bundles. What remains invariant is that **capability to use sensitive data requires valid key sources and necessary checks before opening**.

### 2.1. Technical dependencies

Dependencies typically requiring inspection include:

- Domain names, name resolution, and routing between PAM components and targets.
- Time sources supporting certificates, tokens, JIT durations, and event ordering.
- Storage, databases, and consistent vault datasets.
- Keys, certificates, trust chains, and permissions to use key material.
- Identity services, MFA, or alternate recovery authentication mechanisms.
- Session brokers, gateways, agents, and connectors.
- Session stores, event queues, and log sinks.
- Applications depending on secrets distributed by PAM.

It is unnecessary to open the entire production network to verify a dependency. Verification can run over an authorized path, a test target host, and a narrowly scoped recovery identity.

### 2.2. Safety dependencies

A component may be unnecessary for a process to run yet mandatory to authorize use.

Examples:

- A broker can launch sessions when the recorder is down, but if policy mandates recording, sessions must remain closed.
- A vault can issue secrets before revocation review finishes, yet issuance could grant invalid access.
- Connectors can run before isolating the old cluster, yet both sides might rotate credentials concurrently and break consistency.
- Rotation jobs can log in successfully, yet must not run in bulk before knowing which applications hold old secrets.

Thus, dependency edges in recovery order must incorporate **authorization to use**, not just technical connectivity.

### 2.3. Business dependencies

Payment servers, infrastructure orchestration systems, and test hosts may share PAM yet have different recovery deadlines.

Business priority determines which branch of the graph goes first, never whether safety prerequisites for that branch can be skipped. A critical service still needs authentication, current credentials, and appropriate evidence before opening.

Describe recovery units by concrete capability, for example:

> On-call staff can open restricted admin sessions to three critical database servers through a recorded gateway, with JIT privileges expiring after the approved handling window.

This statement is far more testable than "production PAM is up".

## 3. Resolving circular dependencies before an incident

One of the hardest circular dependencies to handle is:

~~~text
Need PAM to retrieve identity-service admin account
          ^
          |
Identity service must work to log into PAM
~~~

Other loops can appear between the vault and key infrastructure, between PAM and virtualization platforms, or between backup storage and service accounts stored inside the broken vault itself.

If discovered only mid-incident, recovery teams are often forced to open overly broad privileges or retrieve credentials via uncontrolled channels.

### 3.1. Create a controlled independent starting point

Establish a recovery bootstrap path in advance, potentially including:

- A recovery identity not wholly dependent on the service being restored.
- Recovery material stored separately under designed protections.
- Runbooks accessible when PAM, the primary directory, or main doc systems are down.
- Approvers and recovery material custodians under separation of duties.
- Clean devices or environments for initial actions.
- Protected temporary evidence pipelines while centralized logging is incomplete.

An independent bootstrap path is not an always-open superuser account for every task. Usage must be bounded by recovery events, impact scope, duration, and post-event review.

Never place credential values, decryption keys, or recovery codes inside runbooks. Runbooks record storage locations, retrieval conditions, and authorized personnel; secret material remains in its dedicated protection mechanism.

### 3.2. Scope bootstrap privileges step by step

An account capable of initializing the vault does not inherently need admin rights on every target host. Someone authorized to fetch backups does not inherently get to decrypt all secrets. Someone verifying the session-recording pipeline does not need to read credential contents.

Recovery authorization design should specify:

| Role | Duties | Boundaries to maintain |
|---|---|---|
| Recovery commander | Define scope and authorize gate transitions | Does not arbitrarily substitute for technical check evidence |
| Backup custodian | Provide exact backup sets and provenance data | Does not grant rights to use vault secrets |
| Key custodian | Execute key recovery rituals | Never puts keys into tickets or logs |
| PAM engineer | Restore and verify PAM capabilities | Opens only approved groups |
| Target system owner | Confirm credentials and application impact | Does not mass-reset outside plan |
| Evidence monitor | Confirm events and sessions are stored | Detects gaps and time skew |

In small organizations, one person may hold multiple duties, yet sensitive privileges and exception decisions must still be clearly identified. Do not obscure accountability behind an untracked shared account.

## 4. A gated PAM recovery sequence

The table below describes capability restoration order. Independent preparation tasks may run in parallel; advance a gate only once its dependencies pass.

| Phase | Core activities | Evidence to advance |
|---|---|---|
| 0. Incident containment | Scope impact, block unauthorized changes, fence old potential writers | Scope and commander confirmed; no old party can arbitrarily write to recovered resources |
| 1. Recovery foundation | Prepare clean env, restricted networking, time, recovery IDs, initial log sink | Entry paths, bootstrap rights, and evidence sink verified |
| 2. Input verification | Verify backups, key material, certs, and datasets to restore | Provenance, integrity, and compatibility checked per actual mechanisms |
| 3. Core data restore | Restore consistent dataset, bring vault up in isolated scope | Data readable, controlled decryption test passes, no unintended concurrent writes |
| 4. Access control restore | Load and reconcile policies, identities, approvals, revoked rights | Positive and negative tests pass; old rights do not auto-revive |
| 5. Session control restore | Verify broker, recorder, event pipeline, and new session storage | Test session produces full evidence tied to user and target |
| 6. Credential and connector reconciliation | Verify target state, connect by group, control automated tasks | Current credentials confirmed or safely reconciled; connectors active only in opened scope |
| 7. Pilot and phased opening | Open small group then expand by priority | End-to-end tests pass; service owners accept opened scope |
| 8. Recovery closure | Revoke bootstrap, close temp rights, reconcile backlog, update backups | Back under controlled ops; remaining exceptions have owners and expirations |

Phases 5 and 6 may have parallel workstreams. For example, the recorder team can verify session logging against a test target while the credential team checks metadata for a production group. However, opening a live production admin session must wait for both policy-required branches.

### 4.1. Gate 0: control old instances before activating the new one

If old PAM nodes, connectors, or rotation jobs could come back online on their own, starting the new instance can create split control.

Neutralize write privileges and access paths of old instances using architecture-appropriate measures: network isolation, privilege revocation, task disabling, or verified fencing mechanisms. Never rely solely on "the old server seems powered off".

Minimum checks:

- Can old instances still change credentials on targets?
- Do both environments share the same job queues or schedules?
- Can an old secret provider still issue credentials?
- Could a DNS or load-balancer route send users back to the old environment?
- Do old service accounts still hold write rights to recovery databases or storage?

Until concurrent writes are eliminated, keep the new environment isolated and continue investigating that scope.

### 4.2. Gates 1 and 2: establish a trusted base and pick the recovery point

Distinguish two questions:

1. Is the backup intact relative to when it was created?
2. Is the state inside the backup suitable for recovery?

Checksums help detect data changes when a trusted reference exists. They do not prove the backup predates compromise, nor that permissions inside remain appropriate.

Recovery-point selection must consider incident timing, backup provenance, consistency checks, and available forensic data. If impact scope remains unclear, never label a backup "clean" simply because restore succeeded.

Data, keys, and metadata must be cross-checked as a single unit:

- Which config version and data schema does this backup match?
- Which keys or encryption metadata are needed to read it?
- Were any keys revoked, suspected compromised, or disallowed?
- Which certificates and service identities must be reissued rather than restored as-is?
- What physical sequence does the supported recovery mechanism require?

Do not arbitrarily swap keys, mix snapshots, or copy individual database files just to "get the service up". Those shortcuts can break consistency or render data undecryptable.

### 4.3. Gate 3: prove the vault works within restricted scope

Once core services run, tests should verify capability rather than merely checking open ports.

Controlled check examples:

- Expected configurations and metadata are readable.
- A test item staged for recovery verification decrypts properly.
- Unauthorized users cannot read that item.
- Both an authorized action and a denied action generate audit events.
- New writes do not conflict with old nodes.
- No automated jobs run outside the permitted list.

Do not bulk-export secrets to verify decryption. Use minimal scope and keep secret values out of outputs or evidence screenshots.

### 4.4. Gate 4: restore current authorization state

Policies from backups are historical data. Before opening to users, reconcile against surviving authoritative sources:

- Departed or suspended personnel.
- Modified group memberships.
- Permissions revoked after the backup timestamp.
- Expired JIT requests and approvals.
- Break-glass exceptions opened or closed during the data-loss window.
- Replaced or revoked service identities.

If full change logs cannot yet be retrieved, open only a small independently verified recovery subset. Never blindly accept all historical permission groups.

Specifically, never resurrect a JIT privilege simply because its approval record exists in the backup. Grant decisions must evaluate expiration, current time, revocations, and context. An expired approval must be treated as expired.

### 4.5. Gate 5: evidence must be ready before privileged sessions

For access paths requiring session recording, a test session must prove:

1. User and target identity map accurately.
2. Approval event or emergency reason links to the session.
3. Session recordings or command logs are saved per access type.
4. Recordings are searchable and readable with proper audit privileges.
5. Session termination or closure leaves a trail.
6. Session users cannot alter or delete their own evidence.

If centralized logging is not yet up, a protected local sink may serve as a temporary fallback under approved policy. Verify capacity, permissions, integrity, later sync, and behavior when storage fills.

Never treat "agent is running" as proof that sessions are actually being recorded.

## 5. Credential reconciliation is a dedicated phase

Credentials are where recovery order most often fails even after infrastructure recovers. The challenge is that secret data in backups and state on target systems can diverge.

### 5.1. Classify before acting

| Identified state | Appropriate action | Action to avoid |
|---|---|---|
| Vault and target match; no compromise suspected | Limited verification then allow corresponding group | Mass-rotating just to feel recovered |
| Vault lags behind target | Reconcile via supported mechanism or coordinated credential change | Overwriting target with old backup value |
| Unknown whether both match | Isolate group, investigate changes, test within lockout limits | Trying multiple secrets consecutively across all accounts |
| Credential suspected compromised | Execute replacement, revocation, and dependency checks | Treating restore as having eliminated secret exposure |
| Vault changed yet app uses old copy | Update via designed distribution flow and verify app | Checking only admin login while ignoring apps |
| Only expired tokens or certs remain | Reissue from current authority and policy | Assuming restore revives expired tokens or certs |

Some secrets cannot be read back from target systems. "Reconciliation" then does not mean comparing two strings. It may require verifying trusted versions, bounded authentication checks, or setting new credentials via authorized management channels.

Never log credential values in reconciliation sheets. Record only account ID, target system, verification source, status, timestamp, and operator.

### 5.2. Sequence for handling a credential group

A group should be small enough to bound incident blast radius—for example, admin accounts of one server cluster or one service identity and its secret consumers.

Illustrative sequence:

1. Identify account owners and credential consumers.
2. Block old rotation jobs and unscheduled automated retries.
3. Inspect post-backup change history from surviving trusted sources.
4. Choose how to verify or set current state.
5. Execute with least privilege and agreed impact bounds.
6. Verify the target host accepts the expected credential.
7. Verify applications or brokers use the credential on the live path.
8. Verify evidence logging and retire old state via supported mechanisms.
9. Only then re-enable automated rotation for that group.

If vault and target diverge due to an interrupted change, keep the group restricted. Use platform reconciliation workflows to converge; never assume password rollback is safe.

### 5.3. Do not confuse service rollback with secret rollback

A gateway config can roll back to a verified version. Credentials changed on targets cannot be treated like ordinary config files.

Resetting an old secret can:

- Reintroduce a previously exposed value.
- Violate password-history policies.
- Break applications already using the new value.
- Trigger account lockouts via retries with differing values.
- Destroy forensic evidence of credential state during the incident.

Therefore, rolling back an opening step usually means **closing the newly opened scope, revoking temporary rights, and preserving evidence**, not automatically reverting credentials to prior values.

## 6. Opening the system by service slices

A recovery slice includes enough components to deliver one useful end-to-end capability.

For example, the "critical database administration" slice may require:

- A verified on-call group.
- A JIT policy scoped to exact hosts and durations.
- Reconciled credential store for target groups.
- One working broker or gateway path.
- Tested session and event recording pipeline.
- Privilege termination workflow when the recovery window closes.

Restoring all gateways alone may still leave on-call staff unable to work. Conversely, one gateway with one accurate set of credentials and permissions can serve a priority slice before the entire system returns.

### 6.1. Selecting a pilot group

The pilot group should represent real paths while keeping blast radius controlled.

End-to-end testing should cover:

- Logging in with an authorized identity and expected authentication method.
- Requesting privileges for the intended purpose.
- Verifying approval and duration.
- Opening a session to the chosen target.
- Running a low-impact verification action.
- Confirming evidence is retrievable.
- Closing the session and confirming privileges revoke cleanly.
- Testing an out-of-scope request and confirming denial.

Testing only "allowed" flows misses overly broad grant policies. A privilege-opening gate needs evidence of both proper allowance and proper denial.

### 6.2. Phased expansion with stop conditions

Each wave must specify resource groups, approvers, pre-open checks, and stop conditions.

Stop conditions may include:

- Failure to save test session recordings.
- Credential mismatch with targets.
- Abnormal spike in authentication failures.
- Detection of old nodes still issuing privileges.
- Wrong policy denials or out-of-scope allowances.
- Secret consumers failing after cutover.
- Insufficient evidence-pipeline capacity for the next wave.

When triggered, halt the affected wave while keeping already-verified groups intact unless evidence shows the same defect affects them. There is no need for an all-or-nothing open/close decision if architecture supports safe isolation.

## 7. Using RTO and RPO properly in recovery order

**RTO** defines the time target to restore a defined service or capability. **RPO** defines the time-based data-loss target. Both evaluate plans; neither replaces verification.

For PAM, specify which capability an RTO applies to:

- Restricted emergency access path.
- PAM-brokered admin sessions for critical groups.
- Automated secret delivery to applications.
- Full credential rotation.
- Retrieval of complete audit history.

These capabilities may have different recovery timelines.

Vault RPO does not represent session-evidence RPO. Data RPO also never excuses skipping a critical permission change: a privilege revocation within the data-loss window must still be reconciled before reopening affected objects.

### 7.1. Measuring critical paths and parallel work

Suppose a hypothetical drill has these durations:

| Task | Hypothetical duration | Can start when |
|---|---|---|
| Prepare isolated environment | 20 min | Recovery starts |
| Verify backups and key material | 25 min | Team can access inputs |
| Restore vault core | 30 min | Environment and inputs ready |
| Verify session recording pipeline | 20 min | Suitable test env ready |
| Reconcile priority credential group | 25 min | Vault core and targets ready |
| End-to-end pilot | 15 min | Rights, credentials, session path, and evidence all pass |

If the first two tasks start together, the path "inputs → vault → reconciliation → pilot" alone takes 25 + 30 + 25 + 15 = 95 minutes in this assumption. Actual time also depends on when session recording and other conditions pass.

Do not add every row and call that RTO. Also do not treat vault startup as meeting administrative-access RTO. Measure until the service slice passes defined acceptance gates.

Numbers above illustrate planning; they are not benchmarks for any specific product or organization.

## 8. Example runbook with transition gates

A good runbook separates "component running" from "authorized to serve". Below is an illustrative data model, not a config directly loadable into a PAM product.

~~~yaml
recoveryPlan:
  id: pam-recovery-priority-access
  scope:
    - critical-admin-access
  initialState: isolated

  phases:
    - id: trusted-foundation
      requires:
        - recovery-authority-confirmed
        - previous-writers-fenced
        - clean-recovery-environment-ready
      evidence:
        - recovery-network-check
        - bootstrap-access-check
        - initial-audit-sink-check
      release: recovery-team-only

    - id: vault-core
      requires:
        - trusted-foundation-passed
        - backup-origin-and-integrity-checked
        - key-recovery-prerequisites-checked
        - consistent-restore-set-confirmed
      evidence:
        - supported-restore-result
        - controlled-decryption-check
        - unauthorized-read-denied
      release: isolated-vault

    - id: priority-access
      requires:
        - vault-core-passed
        - current-entitlements-reconciled
        - target-credentials-reconciled
        - session-evidence-path-verified
      evidence:
        - pilot-allowed-action
        - pilot-denied-action
        - session-record-found
        - temporary-access-expired
      release: approved-priority-group

  onGateFailure:
    releaseNextScope: false
    preserveEvidence: true
    requireOwnerReview: true
~~~

In real execution, every evidence item needs an identifier, timestamp, verifier, and outcome. A text string like "session-record-found" in a plan is not evidence until linked to a real verified record.

Never put secrets, keys, recovery codes, or tokens into runbooks. Sensitive references must obey organizational access controls.

### 8.1. States of a recovery unit

Operations can use the following state chain for shared clarity:

~~~text
PLANNED
   |
   v
RESTORED_ISOLATED
   |
   v
VERIFIED_RESTRICTED
   |
   v
PILOT_PASSED
   |
   v
RELEASED

If any gate fails:
hold or transition affected scope to HOLD, preserve evidence
~~~

"RELEASED" applies solely to the scope defined in that unit. One released account group does not mean all connectors, all applications, or all PAM modules have finished recovering.

## 9. Practice scenario: old vault, new targets

An organization operates PAM for admin teams and several automated services. At incident time:

- Latest vault backup is at 08:00.
- Server group A admin accounts rotated at 08:15.
- An engineer's admin rights were revoked at 08:20.
- Application B's service identity was updated at 08:25.
- Vault fails at 08:40.
- Recovery team restores the 08:00 backup into an isolated environment.

### 9.1. What happens if everything opens immediately?

Server group A may reject old secrets. Retries increase account-lockout risk. The engineer revoked at 08:20 may regain historical permissions inside the restore. Application B may receive old secrets if the restored secret provider automatically begins serving.

If rotation schedulers start simultaneously, states can mutate before the team knows baseline conditions, complicating reconciliation and investigation.

### 9.2. Reasonable handling sequence

**Step 1: control write sources and issuance paths.** Isolate old components; keep schedulers and providers restricted. Note systems still operating normally with new credentials.

**Step 2: verify foundation and vault core.** Inspect inputs, execute supported restore, verify decryption and read permissions inside the isolated environment.

**Step 3: update permission decisions.** Reconcile the 08:20 revocation from surviving authoritative sources before letting admin teams log into production. Never reopen access just because the restore still holds old memberships.

**Step 4: verify session and evidence paths.** Confirm a test session is recorded, retrievable, and bound to the exact identity. Block progress if no compliant logging path exists.

**Step 5: separate group A and application B.** Handle group A via controlled credential reconciliation. For B, first determine which version the app uses, from which source, and whether immediate change is truly needed. Never break a stable connection solely to make vault data look like the backup.

**Step 6: pilot each usage path.** An authorized person opens a session to a reconciled target; a request from the revoked user must be denied. Test application B through its secret-retrieval flow and live connection.

**Step 7: reopen automated tasks within bounds.** Only once credential state is clear and tests pass, enable schedulers for approved groups. Observe results before expanding.

### 9.3. What should completion evidence say?

A useful report does not just state "restore succeeded". It should document:

- Which backup was used and which core state was restored.
- How permissions revoked after the backup were handled.
- Which credential groups were reconciled and which remain restricted.
- Which test session proved access paths and evidence logging worked.
- Which applications were verified through real usage flows.
- How old components were prevented from writing.
- Which tasks were reopened, who approved, and when.

No secrets need appear in any evidence item.

## 10. Tailoring the sequence by incident type

### 10.1. Single-component loss with trusted foundation

If only one gateway failed, do not default to restoring the entire vault and database. Recovery scope may be limited to the gateway, trust settings, session recording path, and piloting affected groups.

The dependency graph still needs inspection, yet healthy verified nodes need not be restored.

### 10.2. Broad outage or suspected intrusion

When identity sources, keys, management hosts, or the PAM cluster may be affected, the sequence must prioritize building a clean recovery base and selecting verified inputs before reopening connectivity.

Restoring a backup predating disruption does not by itself prove the root cause was removed. Machine identities, certificates, and credentials may need reissuance and policies re-checked per investigation scope.

Recovery teams should document what is known, what is unknown, and current permitted scope bounds. Never call an environment "clean" merely because it passed startup checks.

### 10.3. Identity service unavailable

Open independent recovery paths only for policy-confirmed groups. When the identity service returns, verify identity sync, memberships, and revocation decisions before moving users back to normal auth paths.

Bootstrap privileges must have a closure and verification step; otherwise emergency paths easily linger as permanent unmonitored admin channels.

### 10.4. Historical evidence store not yet fully restored

Separate two problems:

- Ensuring new events and sessions are properly logged from the moment privileges open.
- Restoring and reconciling historical stores on a separate plan.

If temporary event queues are used, record source identifiers, sequence numbers if available, source time, and ingest time. On re-import, handle duplicate or missing records per system mechanisms.

Never alter old timestamps to create an illusion of a seamless timeline. Record clock skew and evidence gaps as part of the recovery record.

## 11. Common design mistakes

| Mistake | Why it causes issues | Improvement |
|---|---|---|
| Using one fixed checklist for every incident | Dependencies and blast radius vary | Build a graph; pick recovery branches per scenario |
| Treating vault startup as PAM recovered | Permissions, credentials, and sessions untested | Accept by end-to-end capability |
| Enabling rotation immediately after restore | Can mutate state before reconciliation | Keep restricted; open by verified groups |
| Setting old credentials back on targets | Can reuse leaked secrets or break apps | Reconcile via supported mechanisms with owners |
| Restoring permissions as-is | Can resurrect revoked rights | Reconcile changes made after backup |
| Using credentials inside the broken vault to restore the vault | Creates bootstrap circular dependency | Design and drill an independent starting point |
| Waiting for full history before addressing new logs | Recovery window lacks evidence | Prepare new logging pipeline early |
| Testing only permitted requests | Misses overly broad grants | Test allow, deny, and expiration |
| Failing to stop old cluster from writing | Can create split control | Verify fencing and write rights |
| Not revoking recovery privileges | Leaves lingering elevated access | Include bootstrap revocation in closure gate |

## 12. Drilling recovery order

Drills must occur within authorized scope with suitable data and targets. Drill value lies in proving dependencies and transition gates actually work.

A useful scenario should include at least one intentional discrepancy:

- A credential changed after the backup timestamp.
- A user whose privileges were revoked.
- A session-recording pipeline not yet ready.
- An old component attempting to reconnect.
- An application holding a different secret version.
- A time source or certificate failing requirements.

Executors must catch the discrepancy and hold the corresponding group in restricted state. A drill with only happy paths rarely shows whether verification gates actually block improper privilege opening.

### 12.1. Metrics to record

- Time to establish a trustworthy recovery environment.
- Time to verify vault core in isolated scope.
- Time until the first priority business slice passes acceptance.
- Accounts reconciled versus total scope needing opening.
- Historical privileges blocked before release.
- Time until the new evidence pipeline is verified.
- Groups halted due to failed gate checks.
- Temporary privileges still remaining after closure.

Do not improve metrics by shifting the definition of done mid-exercise. If only a restricted emergency path succeeded, report that exact capability and what remains unrecovered.

### 12.2. Self-check questions

**1. Why can the vault be decrypted yet all connectors still remain closed?**

Because current permissions, target credentials, old writers, and evidence paths still need reconciliation. Connectors could trigger changes or issue secrets before these states are confirmed.

**2. Should we wait to restore all historical session recordings before opening a priority admin group?**

It depends on that group's requirements and approved approach. Mandatory for a session-recorded path is having the new evidence pipeline verified before opening. If historical access is also a hard business or policy dependency, that group must wait for it.

**3. If the vault backup is older than target credentials, should targets be set to the backup credential?**

Do not do so automatically. Determine state, owners, and app dependencies, and run supported reconciliation. Restoring service does not mean reverting secrets to historical values.

**4. Why should PAM RTO tie to a specific capability?**

Because emergency access, recorded admin, secret delivery, and history retrieval have distinct dependencies. A single "PAM is up" milestone fails to reflect real usability.

**5. Which step ends bootstrap privileges?**

The recovery closure gate must revoke or close bootstrap paths as designed, expire temporary rights, handle credentials used during emergencies as needed, and retain post-review evidence. Returning the primary service does not automatically make those rights disappear.

## Conclusion

PAM recovery order is a **conditional capability restoration** plan. Dependency graphs determine what must be ready; business priorities determine which branch recovers first; verification gates determine when privileges may open.

A solid sequence begins with a trusted recovery foundation, verifies data and key material, restores permission and evidence controls, reconciles credentials, and opens service slices incrementally. It finishes only once privileged paths return to normal governance and temporary recovery privileges are closed.
