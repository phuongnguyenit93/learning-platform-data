# Break-glass account

## 1. Why does IAM need an emergency access path?

An identity and access management (IAM) system may be protected by single sign-on (SSO), multi-factor authentication (MFA), just-in-time privilege elevation, and device compliance policies. Those controls reduce risk in daily operations. However, if the authentication service or privilege-granting workflow itself fails, administrators can lose the ability to fix the very system protecting them.

For example, an enterprise federates identities with an Identity Provider (IdP). After a configuration change, all admin logins redirect to a broken IdP. Operations staff know which setting needs fixing, yet cannot sign into the admin portal to fix it. This is an administrative lockout scenario.

A **break-glass account** is an account prepared specifically to restore administrative access during defined emergencies. The name evokes breaking glass to reach rescue equipment: use only when needed, leave a clear audit trail, and restore ready state afterward.

This account is part of an **emergency access** mechanism encompassing identity, credentials, permissions, authorized users, authenticators, monitoring, and operational procedures. Simply creating a high-privilege account and stashing a password does not constitute a reliable recovery mechanism.

After this lesson, learners should be able to:

- Recognize emergency access scenarios and define recovery scope.
- Analyze dependencies that could cause both primary and backup admin paths to fail together.
- Design governance for accounts, MFA, permissions, and credential custodians.
- Execute a bounded usage workflow and attribute actions to the human operator.
- Terminate access, revoke generated artifacts, and return the account to a ready state.

## 2. Distinguishing the account from emergency access rights

### 2.1. Three layers to consider separately

Using a break-glass account involves at least three layers:

| Layer | Question to answer | Example |
| --- | --- | --- |
| Authentication | Who is proving the right to use this identity? | Authorized operator using a security key registered to the emergency account |
| Authorization | What is that identity permitted to fix? | Restoring identity federation settings or sign-in policies |
| Resulting sessions and credentials | Until when and where does access persist? | Admin sessions, access tokens, refresh tokens, or keys created during the incident |

Successful sign-in does not guarantee holding the required recovery permissions. Conversely, an account assigned admin rights remains useless if it cannot pass MFA or reach the admin endpoint.

Break-glass also does not automatically bypass every deny rule in RBAC, ABAC, organizational policies, or network layers. If the backup path is blocked by a policy, a platform-supported exemption or recovery mechanism must be designed beforehand.

### 2.2. Relationship to other identity types

| Concept | Primary purpose | Point to distinguish |
| --- | --- | --- |
| Standard admin account | Day-to-day system operations | Uses normal privilege-granting and authentication workflows |
| Just-in-time (JIT) privileges | Grant high privileges for a needed duration | May depend on PAM services, approvers, or the IdP |
| Break-glass account | Restore access when normal admin paths cannot handle an emergency | Must verify independence from failing components |
| Root or platform owner account | Perform special tasks defined by the platform | Serves as an emergency path only if designed and governed accordingly |
| Workload identity | Let apps, processes, or pipelines access resources | Never use human emergency accounts as routine runtime credentials |

A JIT workflow can handle urgent incidents while the IAM system remains healthy. However, if JIT requires the IdP and the IdP is down, that workflow fails in an IdP-recovery scenario. Organizations may need multiple recovery paths for different failure classes.

## 3. When may it be used?

Usage criteria must tie to impact and recoverability rather than just a requester's sense of urgency.

| Scenario | Assessment | Handling direction |
| --- | --- | --- |
| Federated IdP outage prevents all admins from signing in | May qualify for break-glass | Confirm emergency account authenticates directly on target system and retains recovery rights |
| Access policy change locks out all standard admin paths | May qualify for break-glass | Revert the lock-inducing change via a tested backup path |
| PAM workflow fails to elevate rights during a severe incident | May qualify for break-glass | Use a recovery path independent of the failing PAM service |
| One admin loses a phone while peers can assist via standard workflows | Insufficient basis | Use factor recovery procedures or delegate to authorized peers |
| Wanting to deploy faster because approval takes time | Does not qualify merely for speed | Follow change processes or pre-approved emergency elevation |
| Platform control plane is completely unresponsive | Break-glass account may not help | Activate business continuity, DR, or vendor support plans |

Organizations should specify who may declare an emergency, who is authorized to retrieve authenticators, and who monitors active sessions. For unreachable approvers, define a pre-agreed escalation branch with mandatory notifications and post-use review. Operators must never unilaterally invent exemptions mid-incident.

## 4. Designing around failure scenarios and dependency chains

### 4.1. A differently named account is not automatically independent

Suppose the normal admin path is:

```text
Admin workstation → VPN → SSO/IdP → MFA → PAM → Admin role → Target system
```

A second account still traversing the same VPN, IdP, MFA phone, and secret vault merely adds another account. When one shared link fails, both accounts fail together.

Check both direct and indirect dependencies. For instance, an emergency account skips SSO, yet its password lives in a vault opened only via SSO. When SSO fails, operators still cannot retrieve the password.

### 4.2. Building a dependency matrix

The table below is a design analysis example to adapt to real systems:

| Component that may fail | Impact on normal path | Question for the emergency path |
| --- | --- | --- |
| IdP or identity federation | Cannot issue login assertions | Does a native identity exist that authenticates directly at the target? |
| Identity sync | Accounts disabled or stripped of attributes | Is the emergency account synced or modified from that same source? |
| PAM/JIT service | Cannot activate roles | Are recovery permissions pre-positioned or still PAM-dependent? |
| Secret vault | Cannot fetch passwords or recovery materials | Is there a protected, tested alternative custody mechanism? |
| MFA service or auth device | Cannot complete authentication challenge | Are strong factors suited to the failure scenario available? |
| VPN, DNS, or network path | Cannot reach the admin console | Is an authorized alternate admin connectivity path available? |
| Device compliance policy | Admin devices blocked | How are recovery workstations prepared, and do they rely on failing services? |
| Internal notification channels | Cannot reach approvers or monitors | Are backup contact lists and channels available? |
| Centralized logging platform | Cannot observe real-time activity | Does the target still record local audit logs, and how are they collected later? |

You do not need to eliminate every dependency. The goal is defining a set of failure scenarios the backup path withstands, alongside limitations it does not cover.

A cloud-native account avoids external IdP dependencies yet still depends on the cloud provider's authentication and control plane. If those services themselves fail, alternatives beyond switching login accounts are required.

### 4.3. Avoid creating a new single point of failure

Emergency paths may require redundancy across on-call staff, authenticators, storage locations, or network paths. Account counts must align with risk and platform traits; more accounts also increase protection and inventory overhead.

Microsoft Entra ID specific example: Microsoft recommends maintaining at least two cloud-only emergency access accounts, independent of identity federation, using phishing-resistant authentication, and tested at least every 90 days. This is product-specific guidance; verify against actual configuration before applying. [Source: Microsoft Learn — Manage emergency access accounts](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access).

## 5. Identity, credentials, and MFA

### 5.1. Clear ownership without single-person dependency

Emergency accounts must have an owner accountable for configuration and lifecycle. The owner can be an IAM team with clearly assigned accountable individuals rather than an unmonitored group alias.

Separate responsibilities:

- **Account owner:** accountable for permissions, scope, testing, and replacement decisions.
- **Credential custodian:** manages security keys, recovery documents, or secret carriers.
- **Authorized operator:** uses the account during incidents under defined conditions.
- **Monitor or reviewer:** checks alerts, action scope, and post-use evidence.

One person may cover multiple duties in smaller organizations, yet that concentration must stay visible and managed. If only one person knows where the key sits and is unavailable, the account fails availability objectives.

There are two ways to tie the identity to the operator:

1. Dedicated emergency accounts per designated person: aids traceability, yet requires full offboarding and independence from daily work accounts.
2. Controlled shared emergency accounts: requires recording handoff, usage window, recipient, witness, and matching session. If the platform logs only the shared account name, audit logs alone are insufficient to identify the acting human.

Never share credentials among standard admin accounts, emergency accounts, and workload identities.

### 5.2. Maintain strong authentication and reduce common-mode failures

Emergency paths must balance incident usability against compromise risk. Hardware security keys or other platform-supported factors may be chosen depending on failure scenarios and recovery mechanisms.

Check specifics:

- Does the factor require a personal phone, cellular signal, or remote validation service?
- Are keys or devices stored where responsible staff can reach them?
- Are there PINs, drivers, certificates, or expiration dates overlooked?
- Does the backup factor share the same synced account or device as the primary?
- If one authenticator is lost, is there a tested admin path to replace it?

**Never assume break-glass means turning off MFA.** Exempting a context-evaluation policy and dropping strong authentication are two separate decisions. Mandatory platform authentication requirements can still apply to emergency accounts.

Secrets must never appear in runbooks, tickets, logs, or illustrative docs. Operational guides may state storage location IDs and contacts; access to open that storage is governed separately. For offline copies, control physical access, integrity, versioning, and actual recoverability.

## 6. Recovery permissions and policy exemptions

### 6.1. Apply least privilege to the recovery mission

Least privilege still applies to emergency accounts: grant rights sufficient to restore defined capabilities and constrain scope where the platform allows.

For example, if the task is fixing one application's SSO config, evaluate whether app-config admin rights suffice rather than org-wide admin rights. Never automatically unlock business data reading or global system admin merely because an account is labeled emergency.

However, some recovery missions require very high roles. In those cases, document:

- Why narrower roles cannot fulfill the mission.
- Which resources and environments suffer impact if compromised.
- Corresponding credential protection and monitoring measures.
- Permitted changes during a single usage.
- How newly created rights, keys, or secondary identities are detected.

An account may require broad technical permissions yet remain constrained to a narrow approved action scope during an incident. These two scopes differ: process rules do not automatically narrow broad technical permissions.

### 6.2. Standing permissions or on-demand activation?

JIT shrinks the standing lifetime of high privileges, yet activation must not depend on the exact component the account exists to repair. Needing PAM to receive rights to repair PAM creates a circular dependency.

Different designs may be selected:

| Design | Fits when | Problem to solve |
| --- | --- | --- |
| Temporary emergency rights via JIT | Privilege-granting systems still work in target scenarios | Grant latency, expiration, and reaching approvers |
| Standing recovery permissions | Must handle failures disabling normal privilege elevation | Protecting standing-privilege identities and detecting every use |
| Layered recovery | Facing both app outages and IAM infrastructure outages | Choosing the right path per failure, managing account counts and dependencies |

A standing account can remain login-capable on standby while human usage windows and admin sessions stay bounded. Never equate incident resolution duration with the backup account's expiration date.

### 6.3. Scoped and documented exemptions

When sign-in policy exemptions are needed, document which policy, which account, which failure is avoided, and compensating controls. Exemptions are implemented via platform-supported features; an account name or `emergency` attribute does not inherently bypass authorization engines.

Protect permissions to edit the exemption list too. If any administrator can add themselves to that list without alerts, the list becomes an unintended privilege escalation vector.

## 7. Lifecycle of a break-glass account

### 7.1. Two related yet distinct lifecycles

Within the Account lifecycle chapter, distinguish:

- **Standby identity lifecycle:** create, assign owner, configure, test, maintain, rotate/replace, and retire.
- **Single-usage lifecycle:** declare incident, authorize access, retrieve authenticators, operate, terminate sessions, and review.

An account may exist for years, while each usage serves only one specific incident or drill. Closing an incident does not necessarily mean deleting the account.

### 7.2. Operational state model

The diagram below depicts governance states. These states do not automatically correspond to platform enable/disable flags.

```mermaid
stateDiagram-v2
    state "Prepared" as Prepared
    state "Ready" as Ready
    state "InUse" as InUse
    state "Reviewing" as Reviewing
    state "Isolated" as Isolated
    state "Retired" as Retired

    [*] --> Prepared
    Prepared --> Ready: Configuration and testing passed
    Ready --> InUse: Incident or drill recorded
    InUse --> Reviewing: Recovery actions completed
    Reviewing --> Ready: Temporary rights closed and readiness verified
    Ready --> Isolated: Signs of exposure or lost custody
    InUse --> Isolated: Unauthorized usage detected
    Isolated --> Ready: Remediated and re-tested
    Isolated --> Retired: Replaced by verified path
    Ready --> Retired: No longer needed and replacement ready
    Retired --> [*]
```

### 7.3. Creation and onboarding to ready state

Before transitioning to Ready, require:

1. Identity in the right system, environment, and recovery scope.
2. Owner alongside the list of authorized operators.
3. Recovery permissions verified, not merely role names on paper.
4. Authenticators and custody plans matching failure scenarios.
5. Runbook accessible when normal auth paths fail.
6. Alerts for sign-ins, permission changes, and credential changes.
7. Test evidence of login path and a safe admin operation.

### 7.4. Maintenance and personnel changes

Rarely used accounts must be distinguished from neglected ones. Dormant-account cleanup workflows could mistakenly disable rescue paths unless managed exemptions are recognized.

Exemption from cleanup does not mean exemption from inventory. Review owners, key holders, permissions, recovery factors, and last test dates.

When an authorized operator leaves or changes roles:

- Revoke custody vault access and reclaim handed-out authenticators.
- Remove invalid authentication methods or contact info.
- Rotate secrets that person knew per risk assessment.
- Update on-call and backup rosters.
- Re-test the recovery path after changes.

If it is an organization-owned shared account, do not treat it like an employee account and auto-delete via HR feeds. If it is an individual emergency account, process per personal lifecycle while verifying the system retains sufficient backup paths.

### 7.5. Retirement

Retire only after confirming need ended or a replacement path works. The sequence must include dependency checks, session and permission revocation, disabling credentials, updating custody storage, and storing evidence per organizational policy.

If compromise is suspected, execute appropriate incident response while ensuring responders keep a trustworthy admin path. Never delay stopping unauthorized access merely to preserve the old design; use an alternate backup path or provider recovery mechanism if needed.

## 8. Incident usage runbook

Runbooks must be concrete enough for on-call operators under stress. URLs, contacts, and account IDs are managed in controlled operational docs; never embed secrets in guides.

### Step 1 — Confirm situation and open record

Record affected systems, which access path failed, impact, and why emergency access is needed. Use an incident ID to correlate evidence. If ticketing is unavailable, log via designated backup means and sync later.

### Step 2 — Confirm usage authorization and monitor

Identify the operator, workflow authorizer, and observer. Verify the identity of the authenticator recipient via agreed methods; avoid relying solely on a chat message claiming to be an admin.

When two-person custody control is required to open storage, test off-hours availability and backups. A process existing only on paper can block timely recovery.

### Step 3 — Retrieve authenticators and enter the right environment

Record account ID, authenticator asset ID, handoff timestamp, and recipient. Use prepared admin workstations, verifying admin URL, target tenant or organization, and production vs. test environment.

Notify the monitoring team that authorized usage is starting. Notice helps them triage alerts; activity must still be logged and monitored.

### Step 4 — Sign in and verify needed permissions

Complete authentication via prepared methods. Confirm acting under the right account with needed recovery rights. If permissions or paths fail to behave per the runbook, take the pre-defined fallback branch rather than arbitrarily expanding rights.

### Step 5 — Make the minimal change to recover

Save current config evidence, pinpoint the faulty change, and prepare rollback where possible. Prefer fixing the broken component or reverting to a known-good config instead of disabling protective controls wholesale.

Log key actions and outcomes. If recording screens or sessions, protect sensitive data appearing in recordings; session recordings do not replace target-system audit logs.

### Step 6 — Verify normal admin path works

Perform a fresh login through the standard admin path to test. Test both authentication and permissions for a needed task. An old open session may rely on pre-incident credentials and fails to prove the new config works.

During recovery, keep one working admin path open until the other is verified. Avoid accidentally locking yourself out again by closing the last accessible session.

### Step 7 — End usage rights and clean up

Revoke temporary permissions, end or invalidate sessions per platform capability, handle generated tokens and secrets, return authenticators, and verify alerts arrived.

### Step 8 — Review and re-establish readiness

Cross-check operator, timing, and approved scope against actual logs. Confirm no unintended rights or identities remain. After handling secrets needing rotation and re-testing, update ready status alongside remediation items.

## 9. Post-use revocation: check multiple layers

Changing a password addresses only one credential type. Depending on the platform, issued sessions or tokens may persist. Closing an incident therefore requires checking layer by layer:

| Object | What to verify | Easy to overlook |
| --- | --- | --- |
| Temporary permissions | Remove added roles, memberships, or exemptions | Leftover rights in an intermediate group or another environment |
| App sessions | End admin and target app sessions if supported | IdP logout may not end all app sessions |
| Refresh tokens | Revoke or invalidate per platform mechanism | Closing a browser tab still leaves ability to mint new tokens |
| Access tokens | Determine lifetimes and effective revocation at target resources | Locally verified tokens may remain accepted until expiry or revocation propagation |
| Disclosed passwords and secrets | Rotate if opened, copied, shared, or suspected exposed per policy | Copies sitting in clipboards, temp files, or handoff channels |
| Security keys or certificates | Inventory, confirm custodian, unregister if custody lost | Newly registered auth methods added during the emergency session |
| New API keys, SSH keys, identities, rights | Inventory, verify purpose, revoke unneeded ones | Emergency session creating an access path outliving the session itself |
| Dependent workload sessions | Evaluate separately if app credentials were modified | Keeping stale tokens or keys after altering human account config |

Never assume all tokens invalidate instantly upon disabling an account or changing a password. Understand token-issuer and token-consumer mechanisms, verify propagation lag, and choose appropriate responses.

Using a non-exportable hardware key does not inherently expose the key after each sign-in. Key replacement decisions must rest on lost custody, compromise indicators, and organizational policy. For copyable secrets, opening or disclosing them must be evaluated separately.

For accounts designed with standing recovery permissions, closing an incident does not mean stripping those baseline recovery permissions. Revoke ad-hoc grants and operator custody access, returning the backup design to its approved state.

## 10. Monitoring and audit evidence

### 10.1. Events to observe

Emergency identity activity must be distinctly identifiable in monitoring systems. Observe at least:

- Successful logins, failed logins, and policy-blocked attempts.
- Changes to passwords, MFA methods, or recovery info.
- Changes to roles, memberships, and related exemption lists.
- Authenticator checkout or return, when custody systems emit logs.
- IAM policy edits, identity creation, key issuance, or in-session privilege grants.
- Logging and alerting config changes affecting account visibility.

Correlate using stable account identifiers whenever possible. Display names can change or collide, causing detection rules to miss activity.

### 10.2. Attributing the account to the operator

An illustrative secret-free record may look like:

```json
{
  "incident_id": "INC-IAM-042",
  "target_environment": "production",
  "emergency_principal_id": "emergency-admin-a",
  "operator_record_id": "operator-017",
  "approval_record_id": "approval-063",
  "custody_record_id": "custody-108",
  "purpose": "Restore the approved federation configuration",
  "started_at": "2026-11-26T02:15:00Z",
  "ended_at": "2026-11-26T02:38:00Z",
  "audit_reference": "audit-record-set-241",
  "cleanup_verified": true
}
```

These fields are an illustrative record model, not a vendor API. `operator_record_id` must be verified via handoff workflows or session management systems; it cannot be reliably inferred solely from an IP address or shared account name.

Similarly, `cleanup_verified: true` is only a post-check recorded value. That flag does not by itself revoke sessions or guarantee complete evidence. Records must link to actual verification outcomes and corresponding logs.

### 10.3. Preserving visibility when supporting systems fail

Alert delivery channels should be assessed for dependency on the primary IdP and collaboration tools. If on-call staff must sign in via the broken IdP just to read alerts, detection latency suffers.

If central log shipping breaks, identify which local source logs continue recording and how to retrieve them. Procedures for degraded monitoring must have approved conditions, alternate recording methods, and post-incident reconciliation; never treat missing logs as normal for emergency access.

## 11. Readiness testing

An account existing in a user directory does not prove the emergency path works. Testing must cover people, technology, and process.

| Item | Suitable check | Evidence to retain |
| --- | --- | --- |
| Identity and permissions | Cross-check owner, roles, scope, and status | Inventory records and permission review results |
| Authenticators | Designated operators access and complete authentication | Test logs, device condition, storage location |
| Recovery task | Execute a safe operation or drill in an appropriate environment | Result proving required permissions work |
| Independence from target failure | Simulate unavailability of relevant dependencies in controlled environments | Scenario, excluded dependencies, and results |
| Alerting | Confirm events reach on-call staff and receive acknowledgment | Timestamps from generation to receipt |
| End of usage | Rehearse closing sessions, removing temp rights, returning factors | Post-closure verification results |
| Operator substitution | Have another on-call staff follow the runbook | Friction points, execution time, doc updates needed |

Do not test independence by arbitrarily shutting down the production IdP or deploying policies locking out all admins. Start with architecture reviews, tabletop exercises, testing in equivalent environments, and expand under controlled change plans.

Testing cadence must match risk and platform guidance. Beyond periodic schedules, test after major changes to SSO, MFA, PAM, management networks, device policies, permissions, or custodian personnel.

Useful metrics include time from incident declaration to access, time to restore normal admin paths, emergency path test pass rate, and unrevoked residual grants. Never optimize speed by skipping operator verification or required evidence.

## 12. End-to-end example: restoring identity federation configuration

An enterprise has an admin portal using SSO. After a federation config change, all new admin logins fail. The target admin service stays up, yet redirects to the IdP never complete.

Prior to the incident, the IAM team prepared:

- An emergency account authenticating directly on the target system, holding permissions to fix federation config per platform capability.
- Authenticators and admin workstations not requiring completion of the broken federation flow.
- A known-good config backup, runbook, and evidence repository reachable via a backup path.
- Authorized user roster, handoff procedure, and alerts keyed on account ID.

Incident sequence:

1. On-call confirms a widespread login outage, opens an incident, and notifies per runbook.
2. Authorizer approves emergency path use; authenticator handoff is logged.
3. Operator logs into the right target organization, saves the broken config, and restores federation settings to the known-good backup.
4. Another admin opens a fresh login via SSO and verifies standard admin rights.
5. Operations closes emergency use, handles sessions and tokens per system mechanisms, returns authenticators, and reconciles logs.
6. IAM verifies no excess roles, keys, or auth methods remain; re-tests backup path readiness.

If the emergency account's password sat only in a vault unlocked by that same SSO, step 2 or 3 would fail. If federation-editing permissions required PAM elevation after signing into that same IdP, the account might sign in yet fail to perform the task. Both failures show why the full recovery path must be tested.

The example's limits must also be clear: if the target admin service rejects all requests, switching to an emergency account will not bring the service back. That situation requires different recovery or vendor support plans.

## 13. Common mistakes

| Mistake | Consequence | Redesign direction |
| --- | --- | --- |
| Using emergency accounts for daily admin | Increases exposure and obscures abnormal use | Separate daily ops flows and activation criteria |
| Placing the entire backup path behind the same IdP or PAM | Cannot survive common-mode failures | Map and test dependency chains per scenario |
| Assuming an admin role bypasses every blocking policy | Sign-in or actions still get denied | Verify how platforms apply policies and exemptions |
| Storing keys or secrets where only one person can reach | Unavailable when that person is absent | Have alternates and suitable backup custody |
| Exempting all controls just because it's named break-glass | Creates a poorly protected privileged surface | Justify each exemption and apply compensating controls |
| Not alerting on failed logins or MFA edits | Delays detecting probing or compromise | Monitor both usage and identity changes |
| Changing passwords and considering access ended | Misses extra tokens, sessions, or created keys | Check every layer of permissions and credentials |
| Auto-disabling the account for inactivity | Backup path fails when needed | Manage lifecycle exemptions with inventory and testing |
| Stripping all rights post-incident when design needs standing recovery rights | Breaks the emergency path for next time | Revoke ad-hoc additions and restore designed baseline |
| Not reconciling configs after direct edits | Automation tools may overwrite with faulty config | Reconcile operational fixes with managed source configs |

Emergency access may also be needed to repair automation infrastructure. Google Cloud describes preparing break-glass paths for platform pipeline failures, scoping recovery to components requiring repair. This example shows deployment tools and config repositories belong in the dependency chain too. [Source: Google Cloud — Operations best practices](https://docs.cloud.google.com/architecture/blueprints/security-foundations/operation-best-practices#plan_for_breakglass_accounts).

## 14. Design completion criteria

A break-glass design can be evaluated using these operational questions:

- Are the systems requiring recovery and permitted usage scenarios clearly stated?
- Can on-call staff retrieve authenticators and runbooks when target dependencies fail?
- Does the account hold enough rights for the mission, with broad scopes justified?
- Do sign-in policies, strong auth, and exemption mechanisms work properly on the target system?
- Can you determine who received factors, who operated, when, and for what purpose?
- Are unplanned usages, permission edits, or authenticator changes detected?
- Post-recovery, was a fresh sign-in via the standard path verified?
- Is there a workflow to clean up sessions, tokens, temp rights, and generated credentials?
- Are personnel changes, dormancy cleanup, and config changes factored into the lifecycle?
- Has the emergency path been tested, with limits documented and a maintenance owner assigned?

Break-glass accounts help IAM maintain self-recovery when standard admin flows fail. Their value lies in a prepared access path with appropriate rights, clear accountability, and evidence from activation through return to readiness.
