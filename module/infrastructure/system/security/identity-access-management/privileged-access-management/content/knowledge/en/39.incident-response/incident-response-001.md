# Lock a Compromised Privileged Account

## 1. Objectives and Initial Scenario

A compromised privileged account is more than just a leaked password. An attacker may hold an administrative session, API token, SSH key, or access to a secret vault. Locking an account is a measure to prevent further use of an at-risk identity; to contain the incident, the response team must also address permissions and sessions granted previously.

This lesson focuses on the account-locking action in the PAM incident response process, from receiving a credible signal to deciding whether to keep the account locked, replace it, or reopen it under controlled conditions. After this lesson, learners can:

- Accurately identify the identity to lock and distinguish human user accounts from service accounts.
- Select containment measures appropriate to the severity of the threat and operational impact.
- Distinguish login locking, session revocation, credential invalidation, and JIT entitlement revocation.
- Coordinate execution through a clean administrative path with clear ownership and evidence.
- Verify effectiveness on target systems rather than relying solely on a success message from PAM.
- Define conditions for restoring privileged access after the root cause of compromise is under control.

Consider this scenario: SOC detects that the administrative account `ops-an` accessed a production database server from a previously unseen device, followed by actions granting additional permissions. This account is managed through PAM, but the database still has a direct login path. If the on-call team only blocks checkout permissions in the vault, the open session and direct login path may remain active.

The question to answer is not just "did we click Disable?", but rather: **what privileged actions can this identity still perform, through which paths, and what evidence confirms they have been blocked?**

## 2. Distinguishing Actions Commonly Grouped Together as "Locking"

### 2.1. Locking Login Differs from Terminating Existing Privileges

| Action | Primary Purpose | What Cannot Be Assumed Resolved |
| --- | --- | --- |
| Disable account at identity source | Prevent new authentication under that system's mechanism | Existing sessions, still-valid tokens, other identities already created |
| Block entitlement or checkout in PAM | Prevent retrieving secrets or obtaining new administrative access via PAM | Previously retrieved credentials and direct access to targets |
| Revoke JIT/JEA grant | Remove temporary permissions or granted execution rights | Sessions that already hold privileges, credentials existing outside the grant |
| Terminate administrative session | Stop an identified connection or execution context | Background tasks, other connections, new login attempts |
| Invalidate credential | Prevent continued use of a specific key, password, or certificate | Other credentials of the same account, previously created sessions |
| Rotate secret | Replace old secret with a new value | Ability of an attacker to re-read the new secret from a compromised host |
| Isolate device or workload | Restrict attack source and lateral movement paths | Identity being used from a different device |
| Revoke permissions on target resource | Prevent administrative actions on the resource | Other resources and permissions granted via other paths |

These actions complement one another. A containment plan typically requires multiple actions, but the same bulk operation should not be applied indiscriminately to every identity type.

### 2.2. Incident-Response Lock State Differs from Account Lockout

Account lockout is typically an automatic state triggered by too many failed authentication attempts. That state may expire automatically or be unlocked via standard helpdesk procedures. In an account compromise incident, the response team needs an intentional disabled state tied to an incident ID that is only lifted by decision of an authorized person.

Do not induce lockout by intentionally entering wrong passwords. This approach is hard to control, may trigger automatic unlock mechanisms, and muddies forensic traces. Likewise, do not treat immediate account deletion as the default option: deletion can destroy identity attribution, break dependencies, and complicate privilege tracing.

### 2.3. A Compromised Account Does Not Mean Every Action Is Illegitimate

An account may be used simultaneously by the legitimate administrator and an attacker. Therefore:

- Tie conclusions to each specific session, device, credential, and timestamp.
- Preserve records of the legitimate owner, authorized users, and access grant schedules.
- Do not use display names as the sole identifier; prioritize stable account IDs and identity sources.
- Do not equate the login identity with the effective identity: a session may have switched to another role or account.

The immediate goal is to stop ongoing harm. Determining who performed which action should be based on evidence once the situation is stabilized.

## 3. Scoping Before Locking

### 3.1. Build a Minimum Identity Map

In the first few minutes, the responder needs to gather enough information to avoid locking the wrong target or leaving gaps:

| Information Category | Details Needed |
| --- | --- |
| Identity | Stable ID, authoritative source, account name, local vs. centralized account |
| Account type | Individual, shared, service, workload, emergency, or PAM admin |
| Privileges | Admin groups, cloud roles, JIT grants, sudo rights, database privileges |
| Credentials | Passwords, SSH keys, API keys, certificates, tokens, MFA methods |
| Existing access | PAM sessions, direct sessions, federation sessions, background tasks |
| Dependencies | Consuming services, owner, critical systems, recovery paths |
| Indicators of compromise | Alerts, timestamps, access sources, high-risk actions, confidence level |
| Replacement options | Clean accounts, out-of-band admin channels, tested emergency access |

This information set supports decision-making; it is not a prerequisite to complete every field before acting. If data destruction is actively occurring, the response team must stop the harmful action immediately under emergency authority while recording unknown details.

### 3.2. Look Along the Privilege Chain Instead of a Single Username

A typical chain may look like:

```text
Admin identity at IdP
  -> request JIT
  -> receive entitlement on PAM
  -> check out target account
  -> open session to server
  -> switch to root or database admin role
```

Locking the identity at the start of the chain does not automatically prove that privileges at the end of the chain have been lost. Conversely, locking the target account while leaving the compromised IdP identity active may allow the attacker to request access to other resources.

If the compromised account has created additional API keys, new administrative accounts, or other access mechanisms, those are part of the scope to investigate and contain further. Do not end the incident at one username simply because that username has been disabled.

### 3.3. Verify Signals and Determine Urgency

An out-of-hours login alone is insufficient to confirm an account compromise. It can be cross-checked against on-call schedules, approved changes, device sources, authentication factors, and post-login behavior. However, signals such as unauthorized admin creation, disabling logging, or accessing secrets outside job duties must be handled according to their corresponding severity.

Contact the account owner through an independent trusted channel if verification is needed. Avoid sending confirmation requests solely through a mailbox or chat session that may already be within the compromised scope. Never ask users to send passwords, tokens, or MFA codes to "verify."

## 4. Choosing Containment Based on Real Risk

### 4.1. Balancing Security Harm and Operational Harm

| Situation | Containment Priority | Critical Checkpoints |
| --- | --- | --- |
| Individual admin account with active unauthorized session | Block new access, terminate dangerous session, and disable account per plan | Responder still has a clean admin path for follow-up actions |
| Service account suspected of exposure with no harmful activity observed | Restrict access paths, prepare replacement identity, invalidate old secret sequentially | Dependencies and ability to deploy the new credential |
| Service account actively used for destruction | Immediately isolate the harmful scope, including pausing the service under emergency decision | Incident commander records impact and service continuity plan |
| PAM or IdP admin account compromised | Protect the control plane and use a verified independent admin channel | Do not rely entirely on a system that may have lost trustworthiness |
| Break-glass account exposed | Invalidate exposed credential, activate a controlled alternate emergency path | Avoid losing all backup administrative access |
| Shared account compromised | Block related credentials and sessions, identify dependent users and tasks | Do not treat continued access by legitimate users as proof of safety |

There is no single correct sequence for every situation. If a session is actively deleting data, terminating the session or isolating the network may need to happen before gathering full records. If it involves a mission-critical service with no destructive activity observed, a replacement identity may need to be prepared before a full lock.

What must be avoided is indefinite delay out of "fear of impacting production." Every decision to wait must have an accountable owner, interim risk-mitigation controls, conditions that trigger immediate action, and a review timestamp.

### 4.2. Verify the Recovery Path Before Acting

The response team must confirm a clean administrative identity with sufficient privileges to perform necessary actions. The clean identity must be used from an appropriate device and channel, not simply another account on the same suspected compromised machine.

For critical resources, determine in advance:

- Who has authority to execute and who decides on service impact.
- Which channel can administer the target once the primary account is locked.
- Who holds emergency access and how its usage is controlled.
- Conditions for falling back to an alternate plan if containment actions fail.

A fallback plan does not mean reopening the compromised account. It may require failing over the service to another instance, using a replacement identity, or temporarily pausing a function to keep the rest safe.

## 5. Procedure for Locking a Compromised Privileged Account

### Step 1 — Open the Incident and Assign Coordinators

Create an incident ID, record the detection timestamp with time zone, alert source, initial scope, and incident commander. Assign the identity operator, target system operator, service monitor, and evidence custodian. In a small team, one person may wear multiple hats, but it must still be clearly recorded who decides and who executes.

Tag emergency changes with the incident ID so the helpdesk does not automatically unlock the account under a routine password ticket. Support workflows must recognize when an account is held due to a security incident.

### Step 2 — Preserve Necessary Evidence Without Delaying Harm Prevention

Capture evidence that may be lost upon locking or terminating sessions: session ID, creation time, requester, effective role, source device, and related command logs if available. Record the status of PAM session recordings prior to termination.

Store evidence in an access-restricted location, preserving source information and collection timestamp. If exporting files, compute hashes to verify integrity later. A hash does not by itself prove source trustworthiness or replace the chain of who collected and accessed it.

Do not copy raw secrets into tickets, chat threads, or screenshots. Identify credentials by ID or non-sensitive fingerprint where appropriate.

When destructive actions are underway, prioritize containment; record which evidence could not be captured and why. Never keep a dangerous session active just to complete documentation.

### Step 3 — Prevent New Privilege Issuance

Depending on architecture, apply appropriate measures:

- Disable or block logins for the compromised source identity.
- Suspend the identity's ability to request, approve, and receive JIT grants.
- Revoke unexpired grants at the privilege enforcement point.
- Block secret checkout and read permissions in PAM.
- Cancel pending access requests that an attacker could exploit.
- Block direct access paths if they bypass the PAM layer used for containment.

Specifically check for self-approval, policy modification, or receiving privileges through other groups. A block applied only to the user interface may not cover APIs, agents, and federation.

Record the outcome of each measure separately. "Blocked in PAM" and "blocked on target system" are two distinct pieces of evidence.

### Step 4 — Handle Active Sessions and Granted Privileges

List sessions in PAM while cross-checking independent sources at the target, IdP, cloud, or database. Distinguish between:

- Sessions proxied by PAM that can be terminated through PAM.
- Direct sessions bypassing the proxy.
- Sessions that have switched privileges to another identity.
- Application connections or connection pools still holding authentication context.
- Background tasks spawned from earlier sessions.

Terminate sessions within the containment scope and verify at the target. If PAM reports termination but a privileged session or task still exists on the target machine, handle the remaining artifact using the target's appropriate mechanism.

Do not assume "session revocation" equals killing every process. Nor should you kill every process of a service account without evaluating in-flight data, failover mechanisms, and consistency impact.

### Step 5 — Invalidate Credentials and Persistence Mechanisms

Inventory known credentials for the account, not just secrets managed in the vault. For each type, determine the actual invalidation action:

| Type | Action to Consider | Additional Verification Needed |
| --- | --- | --- |
| Password | Reset or rotate at authoritative source | Copies at target, dependencies, old sessions, and re-read access from vault |
| SSH key | Remove acceptance of exposed key on relevant targets | Other keys, SSH certificates, open sessions, and config distribution paths |
| API key | Disable/revoke exposed key, inventory remaining keys | Short-lived tokens issued from the key and accessed resources |
| Refresh token | Revoke per issuing system mechanism | Issued access tokens and separate application sessions |
| Certificate | Revoke or block acceptance per system mechanism | Whether verifying components check revocation |
| MFA method | Remove or temporarily disable untrusted method | Whether the attacker added a new method or recovery codes |
| Application secret | Issue new value to clean components and invalidate old value | All consumers have migrated and old environments cannot read the new value |

If not all credentials are known, explicitly record the uncovered portion and apply resource-level or network-level blocks while inventorying continues. Do not declare full containment by assuming the vault credential list represents all real-world credentials.

### Step 6 — Check Re-provisioning Mechanisms and Blast Radius

An account can be re-synced by an identity management system, an automation job can re-add groups, or a deployment task can redistribute an old key. Therefore, locate the authoritative source rather than fixing only a local copy.

Inspect changes made during the suspected compromise window:

- Newly added administrative accounts, groups, or roles.
- Newly registered credentials, MFA methods, or applications.
- Modified access policies and approval rules.
- Created scheduled tasks, services, or automation mechanisms.
- Reduced logging, session recording, or alerting configurations.
- Modified secret vault access permissions and credential sync paths.

These indicators expand the response scope. Initial account locking does not replace removing unauthorized access paths after necessary evidence has been captured.

### Step 7 — Verify Effectiveness and Monitor Post-Lock

Use independent observation sources to answer each question:

1. Does the disabled state appear at the identity source and required enforcement points?
2. Are new privilege requests from that identity denied per incident policy?
3. Can the invalidated credential still be used via any known access path?
4. To what extent have old sessions and target-side privileges been revoked?
5. Do any privileged actions continue to appear after the containment timestamp?
6. Do legitimate services continue operating according to established criteria?

Testing must be clearly scoped, authorized, and must not leak secrets. It can rely on denial logs, credential status, controlled tests, or enforcement-point evidence. There is no need to repeatedly attempt logins with a suspected compromised credential to prove lock status.

If activity continues, investigate surviving sessions, unexpired tokens, secondary identities, sync delays, or a still-compromised issuing source. Escalate containment based on evidence rather than repeating the Disable action.

## 6. Platform-Specific Differences

This section guides inspection scoping. Specific operations must use validated runbooks for the deployed platform; do not treat a button name or command in one system as equivalent to another.

### 6.1. Windows and Centralized Identity Sources

Disabling an account in a directory can prevent new authentications once the change takes effect, but it does not guarantee immediate closure of interactive logon sessions, remote sessions, or already authenticated connections. Existing tickets or authentication contexts must be evaluated according to the environment's mechanisms and policies.

The response team must check change propagation, reachable target hosts, surviving administrative connections, and tasks running under that account. A compromised domain admin account also raises the question of whether other identity components or credentials have been affected.

Do not bulk-lock every account sharing the same name. Local accounts on individual machines and domain accounts can be distinct identities; identify the exact source and ID.

### 6.2. Linux and SSH

Locking a password or changing a login shell is not enough to assume all SSH authentication methods are blocked. The outcome depends on authentication configuration, account management mechanisms, and how the server enforces policy. Public keys, certificates, centralized identity logins, and existing sessions must be checked separately.

An authenticated SSH connection may still hold open channels. Removing a key from accepted locations does not automatically close existing connections. After blocking the key, inspect sessions, sudo privileges, root accounts accessed via the session, and background tasks launched from it.

If key configuration is distributed by another system, fix the authoritative distribution source or block re-provisioning within the incident scope. Editing a single file on the target alone may be overwritten by synchronization later.

### 6.3. Cloud, Federation, and Tokens

Cloud administrative identities may receive privileges via federation, roles, or temporary tokens. Disabling the upstream identity does not automatically prove issued tokens are invalidated across all services.

In particular, systems that validate self-contained access tokens locally may continue accepting tokens until expiration unless another rejection mechanism exists. Revoking a refresh token typically prevents issuing further tokens; the ability to invalidate existing access tokens and resource sessions must be verified separately.

Additional controls may reside in resource authorization policies, access conditions, intermediaries, or the network, depending on the platform. Do not assume a deny policy applies to all tokens and all services; verify enforcement scope.

### 6.4. Databases and Applications

Locking a database account can affect open connections differently. Application connection pools may hold connections for extended periods. The response team must check session termination mechanisms, running transactions, and how applications obtain new credentials.

For applications maintaining their own sessions, logging out at the IdP does not necessarily terminate application sessions immediately. Determine where sessions are managed, their lifetimes, and actual revocation actions.

If an account is used for both interactive administration and application connections, the incident exposes a dangerous dependency. Immediately contain based on reality; afterward, separate identities and permissions to reduce the impact of future responses.

## 7. Dedicated Handling for Service Accounts

### 7.1. Why Immediate Locking Can Complicate an Incident

A service account may be used by multiple consumers: applications, backup jobs, deployment agents, or monitoring collectors. Locking the account at the source may break subsequent connections while old connections remain active, causing scattered, hard-to-diagnose failures.

Do not take a service remaining "green" immediately after an action as proof that everything is stable. Observe through token refresh cycles, instance restarts, and reconnections.

### 7.2. Controlled Replacement Sequence

In situations permitting migration before full locking, organize as follows:

1. Identify the service owner and the actual consumer list from configs and usage logs.
2. Restrict permissions and network paths usable by the exposed credential during transition.
3. Create a replacement identity with least privilege and time bounds if appropriate.
4. Provision the new secret to clean consumers via a controlled secret management channel.
5. Migrate consumers, verifying critical business operations and re-authentication cycles.
6. Invalidate the old credential and terminate connections within the containment scope.
7. Verify no legitimate consumers or unauthorized activity remain on the old identity.
8. Retain the old identity in a disabled state for investigation per retention policy rather than rushing to delete it.

If the environment does not support overlapping credentials, plan an appropriate cutover or accept a coordinated outage. Do not assume two keys can always coexist or that a password can be rotated without restarting services.

If destructive activity is underway or clear risk exceeds mitigation capability, do not use a lengthy transition sequence to delay containment. The incident commander decides on stopping or restricting the service under emergency authority.

### 7.3. Do Not Deliver New Secrets to Untrusted Environments

Suppose a workload has been compromised. Rotating the password in the vault while still allowing that workload to read the new secret may merely trade one exposed credential for a newly exposed credential.

The plan must combine handling the runtime environment: isolating, rebuilding from a trusted source or replacing the workload, reviewing vault read permissions, and restricting bootstrap credentials. Determine when an environment is sufficiently trusted before issuing new credentials.

## 8. PAM Admin, IdP Admin, and Break-Glass Accounts

### 8.1. When the Control Plane Is Also Within Compromised Scope

If a PAM admin account is compromised, logs and operation results reported by PAM may not be sufficient as the sole source of confirmation. An attacker may have been able to modify policies, create users, export secrets, or alter session recording configurations depending on privileges held.

The response team must use a pre-prepared independent admin channel and cross-check against evidence on targets or a separate log collector. It may be necessary to isolate network connectivity of affected PAM components, preserve data, and prevent further credential distribution until trust is restored.

Rotation scope cannot be determined solely from the PAM admin account name: assess which secrets it could read, approve, or retrieve during the incident window.

### 8.2. Compromised Emergency Accounts

Break-glass accounts must be treated as high-risk privileged identities. Do not exempt them from locking simply because they serve emergency scenarios. At the same time, before disabling the last path, confirm a clean alternate path or appropriate out-of-band access option.

After using an emergency credential during incident handling, the organization must evaluate secret replacement, session revocation, user attribution, and returning the account to normal custody. Having multiple witnesses present does not replace technical evidence of actions taken.

## 9. Decision and Evidence Record Template

The template below illustrates operational data only; it is not a configuration for any PAM product and contains no executable commands. All IDs are synthetic data.

```yaml
incident:
  id: IR-DEMO-042
  state: CONTAINMENT_IN_PROGRESS
  detectedAt: "2026-11-27T09:10:00+07:00"
  commander: ir-lead-demo
  trigger: "Off-schedule administrative session and unapproved privilege change"
identity:
  authority: corporate-directory-demo
  stableId: user-demo-7f31
  accountName: ops-an
  kind: HUMAN_PRIVILEGED
scope:
  knownTargets:
    - db-prod-demo-01
  credentialRefs:
    - vault-item-demo-221
  activeSessionRefs:
    - session-demo-908
decision:
  approvedAction: DISABLE_AND_REVOKE
  approvedBy: ir-lead-demo
  reason: "Ongoing risk of unauthorized privilege changes"
  operationalImpact: "Temporary pause of administrative operations for one user"
  cleanRecoveryPathRef: recovery-path-demo-03
actions:
  - type: BLOCK_NEW_ACCESS
    targetRef: user-demo-7f31
    result: CONFIRMED
    evidenceRef: evidence-demo-101
  - type: TERMINATE_SESSION
    targetRef: session-demo-908
    result: CONFIRMED_AT_TARGET
    evidenceRef: evidence-demo-102
  - type: INVALIDATE_CREDENTIAL
    targetRef: vault-item-demo-221
    result: IN_PROGRESS
verification:
  accountState: DISABLED
  knownActiveSessions: 0
  directAccessChecked: true
  downstreamTokens: UNKNOWN
  containmentConclusion: PARTIAL
next:
  owner: identity-responder-demo
  action: "Verify tokens and privileges granted prior to lock timestamp"
```

Notably, `accountState: DISABLED` yet the conclusion remains `PARTIAL` because downstream tokens are unverified. A good record surfaces gaps; it does not turn "unknown" into "safe."

For each operation, record the actor, start and confirmation timestamps, affected target, returned result, independent evidence, errors, and observed impact. Evidence references should point to protected storage; never place raw credentials in the record.

## 10. Example Progression and Conclusions

### 10.1. Example: Individual Account with Direct Access Path

| Illustrative Time | Observation or Action | Accurate Conclusion at That Time |
| --- | --- | --- |
| 09:10 | Alert for unauthorized privilege change from admin account | Event requiring response exists; scope still under verification |
| 09:12 | Commander decides to contain; clean admin path confirmed | Authority and means to execute are established |
| 09:13 | Login and new JIT grants blocked | Ability to establish new access via those blocked points is reduced |
| 09:14 | PAM confirms closing proxy session | Need to verify at target and check for direct sessions |
| 09:16 | Target still holds a direct session for the same identity | Containment is not yet complete |
| 09:18 | Direct session terminated, temporary privileges revoked, exposed credential invalidated | Known paths handled; continue checking secondary privileges |
| 09:22 | No ongoing actions observed; discovered an API key created during incident window | Must expand response to cover the key; do not close incident |
| 09:28 | Key invalidated and effectiveness checks pass | Containment of identified scope can be recorded; investigation continues |

These timestamps are for exercise purposes, not universal SLAs. Response speed and evidence capture depth must match actual threat severity.

### 10.2. Example: Service Account in a Payment Application

An application uses a service account to call a reconciliation system. The account's API key appears in an unauthorized location. There is no evidence of destruction yet, but access from an unfamiliar source is observed.

Locking the entire account immediately could halt reconciliation. Merely rotating the key while letting the suspected compromised workload keep vault read permissions could allow the new key to be stolen again.

A viable plan may include: blocking the unauthorized source at an appropriate enforcement point, preparing a clean consumer, issuing a new identity with only required permissions, shifting traffic under control, invalidating the old key, and monitoring both business errors and signs of continued use of the exposed key. Source restriction is only a mitigation layer; it does not make an exposed key safe again.

If data deletion behavior appears later, the decision criteria change: the response team may need to immediately block the harmful privilege and accept downtime under emergency authority.

## 11. Conditions to Maintain Lock, Restore, and Close Containment

### 11.1. When to Keep the Lock in Place

Keep the account locked if a clean operating environment has not been established, unauthorized activity persists, credential issuance mechanisms are not yet controlled, or significant gaps remain in session revocation. Business needs of the account owner do not automatically override these conditions.

If the legitimate user must continue work, consider a temporary, narrowly scoped replacement identity under monitoring rather than restoring all prior privileges.

### 11.2. Reopening an Account Is a Separate Recovery Decision

Before restoring access, appropriate evidence must satisfy the following conditions:

- The user identity and required privileges have been verified.
- The root cause of compromise has been addressed sufficiently to reuse the identity.
- Old credentials and untrusted authentication methods have been invalidated.
- The device or workload receiving new access meets trust requirements.
- Unauthorized privileges or access mechanisms have been remediated.
- Restored privileges have been reviewed for least privilege, preferring JIT/JEA where appropriate.
- An approver, execution time, and heightened post-recovery monitoring are in place.

Do not restore as-is simply because the password was changed. If the old identity cannot be proven safe or retaining it is inappropriate, the organization may choose to replace the identity through a separate workflow.

### 11.3. Criteria for Closing the Containment Phase

Containment may be recorded as achieved when access paths within the identified scope are blocked or controlled by authorized decision, effectiveness evidence is preserved, and remaining risks have assigned owners and review timestamps.

That does not mean the entire incident is closed. Root cause investigation, data impact assessment, system recovery, and control improvements may still continue.

If an access token remains that cannot be invalidated yet, document its expiration, accessible resources, and interim restrictions. Never record "fully contained" while a potentially harmful path remains unaddressed.

## 12. Common Mistakes and Fixes

| Mistake | Why Insufficient or Harmful | Fix |
| --- | --- | --- |
| Only blocking checkout in the vault | Already retrieved secrets and direct access may still work | Handle credentials, sessions, and enforcement points at targets |
| Only changing the password | Old tokens, keys, and sessions may remain unaffected | Inventory each credential type alongside granted privileges |
| Trusting a single "session terminated" message from PAM | Target may still have other connections or tasks | Cross-check independent sources at the resource |
| Locking the wrong account due to name collision | Local and centralized accounts may differ | Use stable IDs and authoritative sources |
| Deleting the account for a quick fix | Loses attribution relationships and can break dependencies | Prioritize disabling, preserving identity and evidence |
| Delivering new secrets to an unclean workload | Attacker can immediately read the new secret | Remediate environment and vault access before issuance |
| Unlocking via routine helpdesk requests | Can reopen the path for the attacker | Tie lock hold status to incident ID and recovery authority |
| Waiting to collect full logs during active destruction | Increases harm and incident blast radius | Prioritize containment, log uncollected evidence gaps |
| Re-enabling old account when new credential causes outage | Reactivates compromised access | Use clean fallback plan and commander decision |
| Writing the new password into a ticket | Creates additional secret exposure and wider access | Record only reference IDs, use proper secret distribution channels |
| Treating absence of new logs as definitive proof | Log pipeline may be delayed, dropped, or tampered with | Check log pipeline health combined with target state |
| Ignoring privilege synchronization sources | Old groups or credentials may be re-provisioned | Block or fix authoritative source within incident scope |

## 13. Self-Check Exercises

### Scenario 1 — Disabled Yet Operations Continue

SOC confirms the admin account is disabled at the IdP. Ten minutes later, database logs still show privilege-altering queries under the same target account.

Identify at least four hypotheses and the evidence to check.

**Analysis hint:** An authenticated database connection may still exist; a direct session outside PAM may be active; the target credential may differ from the IdP identity; or a service sharing the account may still be running. Also check log latency and timestamps so ingestion time is not confused with event time. For each hypothesis, retrieve the corresponding session ID, authentication timestamp, connection source, and privilege-granting source.

### Scenario 2 — Exposed Backup Account

A backup account holds broad privileges across many systems. The service owner requests waiting until after the weekend to change the password out of fear of job failures.

Propose how to make a decision while keeping risk under control.

**Analysis hint:** Identify ongoing behavior, privilege scope, next backup schedule, and fallback options. If a controlled transition is allowed, require interim access restrictions, owners per consumer, an explicit deadline, and triggers for immediate containment. Do not accept waiting solely for convenience. Avoid assuming backups are safe if the same identity can modify or delete them.

### Scenario 3 — Key Locked Yet Tokens Remain Valid

A cloud admin key has been disabled. The response team knows the key was previously used to obtain temporary privileges.

Explain why full containment cannot yet be concluded.

**Analysis hint:** Identify issued temporary tokens or sessions, effective permissions, lifetimes, and revocation capability at target services. If immediate revocation is not possible, restrict privileges or access paths using mechanisms effective against those tokens and monitor until risk expires. Also check for newly created identities or keys during the incident window.

### Scenario 4 — Urgent Reopen Request

The legitimate administrator confirms they changed their password and wants full privileges reopened to troubleshoot production. Their workstation is still under investigation.

Propose an interim recovery approach.

**Analysis hint:** Keep the untrusted identity or access path locked, arrange a clean administrative device and temporary least-privilege replacement access. Record approval, monitor sessions, and set revocation conditions. Account owner confirmation is one data point, not a substitute for checking the environment and credentials.

## 14. Short Operational Checklist

Before recording completion of the locking action, the coordinator should be able to answer:

- Have the exact account ID, identity source, and effective roles been identified?
- Is a clean administrative path established along with an operational impact decision-maker?
- Has new privilege issuance been blocked across IdP, PAM, JIT, and in-scope direct paths?
- To what extent have open sessions, credentials, and granted privileges been handled?
- Have service dependencies been checked and re-provisioning of exposed credentials prevented?
- Has effectiveness been verified with evidence at enforcement points and independent observation sources?
- Are gaps, accountable owners, and containment expansion conditions clearly documented?
- Have routine helpdesk workflows been prevented from automatically unlocking an incident-held account?
- Has the decision to reopen the account been separated from completing the Disable operation?

Locking a privileged account is effective when it removes the ability to cause ongoing harm within the identified scope, has verifiable evidence, and provides a controlled recovery path. The locked state is the starting point for verifying actual privileges, not self-sufficient proof that the incident is over.
