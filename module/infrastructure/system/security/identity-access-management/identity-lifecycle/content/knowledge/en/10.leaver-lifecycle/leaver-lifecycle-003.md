# Account Locking in the IAM Leaver Lifecycle

> **Chapter: Leaver lifecycle.** When an employee, contractor, or subject is no longer eligible for access, the **Leaver** workflow must prevent continued use of related accounts. **Account locking** is a set of access-control actions at target systems, not merely changing an identity status in the IAM database. Effective locking requires combining a trusted event source, effective timestamp, IdP/SSO, SCIM, authorization policies, sessions, tokens, credentials, and actual-state verification.

## Learning Objectives

After this lesson, you can:

1. Distinguish **account lock, disable, suspend, deprovision, delete**, and **revoke session/token/credential** in the identity lifecycle.
2. Identify the Leaver event, locking timestamp, and set of accounts belonging to the same identity that the workflow must process.
3. Design a locking flow from HR or contract sources to the IdP, SaaS applications, internal systems, and privileged accounts.
4. Explain why **locking SSO login** does not guarantee immediate removal of previously issued sessions, tokens, or access keys.
5. Implement retries, reconciliation, protection against reactivation by stale events, and auditing of revocation results.
6. Safely handle exceptions for business handover, service accounts, break-glass accounts, and valid access restoration.

## 1. What Does Account Locking Mean?

In IAM (**Identity and Access Management**), an account is a user or principal record in a specific system, such as an IdP, email, Git, CRM, VPN, cloud, or HR application. One business identity can link to multiple accounts. **Leaver** is the stage where an employment or usage relationship ends, requiring unauthorized permissions to be revoked.

**Account locking** in a Leaver context means executing controls so that **the account can no longer establish or maintain access in violation of policy** as of the effective timestamp. Depending on target system capabilities, measures may include disabling the account, stopping authentication, removing memberships, stripping privileges, revoking sessions, or invalidating credentials.

Before implementation, distinguish terminology because products use the word **lock** for different behaviors:

| Operation | Typical meaning | Limitations to check |
| --- | --- | --- |
| **Lock account** | Blocks a login method, potentially due to wrong passwords or admin lock. | May be temporary only; API tokens, SSO, or old sessions may still work depending on the app. |
| **Disable / deactivate** | Marks the account inactive, preventing access forms controlled by the product. | Behavior with sessions, tokens, and API keys varies by product. |
| **Suspend** | Temporarily suspends access, restorable upon a valid decision. | May differ from disable regarding data handling, licensing, and sessions. |
| **Deprovision** | Removes the account from managed scope or revokes links/permissions per provisioning workflow. | Does not necessarily delete the record completely in the target application. |
| **Delete** | Deletes the account/record or requests deletion per system functionality. | May impact ownership, evidence, business data, and recovery capability. |
| **Revoke sessions/tokens** | Terminates or invalidates previously issued access artifacts. | Self-contained tokens may expire only by lifetime or dedicated checking mechanisms. |
| **Revoke credentials** | Invalidates keys, certificates, passwords, API keys, or related login methods. | Must identify who owns the credential and whether other systems share it. |

**Do not treat an API name as proof of secure locking.** An endpoint named "lock" might only disable password login while the system continues accepting API tokens or already-logged-in sessions. The design must describe **expected security behavior and how to verify it** in each system.

### Identity Locking, Account Locking, and Access Revocation

Three layers are related but not identical:

1. **Identity lifecycle state:** IAM records that a person has left the organization, e.g., **TERMINATED** per HR source. This is an identity governance decision.
2. **Account state:** IdP, Git, CRM, VPN, or cloud accounts must transition to a state that no longer permits terminated access.
3. **Effective access:** sessions, tokens, nested groups, local permissions, credentials, and direct access paths must actually no longer grant policy-violating access.

An account may be marked "disabled" while an old session remains valid. Conversely, removing a single role might remove data permissions without preventing login. **The ultimate goal is actual access state**, not a status field updated successfully.

## 2. When Must an Account Be Locked?

Leaver must be triggered by a trusted event with a clear **subject, source, effective timestamp, and scope**.

| Event | Potential authoritative source | What IAM must do |
| --- | --- | --- |
| Scheduled employee departure | HRIS/HCM | Schedule revocation for effective time; verify schedule is not superseded. |
| Contractor contract end | Contract system, authorized sponsor/owner | Terminate accounts and access at expiration; do not rely on the sponsor remembering to notify. |
| Immediately effective departure | HR or authorized party per emergency workflow | Prioritize blocking access and inspect all active access paths. |
| Temporary access suspension | Security/HR per approved process | Apply scoped temporary state; preserve evidence and reopening conditions. |
| Partner relationship termination | Contract/partner organization owner | Identify identities and accounts belonging to that relationship. |
| Workload or service retirement | Service registry, technical owner, deployment system | Revoke service identity, credentials, roles, and trust relationships per machine lifecycle. |

Do not rely on a **departure notice email** as the sole source without verifying sender authority and effective time. Required fields include durable identifier, relationship type, new status, effective timestamp, event ID, source record version, and correlation ID.

### Key Timestamps

- **Notification:** when HR records or publishes the Leaver event.
- **Effective:** when the relationship/access must end per policy.
- **Execution start:** when the locking workflow starts.
- **Per-target completion:** when account, permissions, sessions, and credentials are processed in one system.
- **Verification:** when the system reads back and proves target state meets revocation conditions.

Do not confuse **webhook receipt time** with **effective time**. If a Leaver took effect before the system received the event, IAM must handle it with priority and record the latency. If a future Leaver is already known, target lists can be prepared and data validated in advance, while ensuring lock timing complies with policy.

### Timezones, Effective Dates, and Access Boundaries

For example, HR source specifies **2026-12-01T17:00:00+07:00**. A scheduler running in UTC must process the exact absolute instant while retaining the business timezone for reconciliation. A calendar date without time or timezone must be interpreted via an approved rule, never defaulting to 00:00 UTC.

If a contract ends right before a night shift, timing rules must be precise enough to avoid both premature lockouts causing valid disruption and late lockouts creating residual access.

## 3. Identifying All Accounts That Must Be Locked

Before or as soon as a Leaver takes effect, IAM must link **one source identity to every actual account and access path**. Reading only the IdP group list is rarely enough.

~~~mermaid
flowchart TD
    HR["HR / contract source<br/>Effective Leaver"] --> IAM["IAM Identity<br/>Durable ID + mapping"]
    IAM --> IDP["IdP User<br/>SSO and groups"]
    IAM --> SAAS["SaaS accounts<br/>CRM, Git, email"]
    IAM --> LOCAL["Local accounts<br/>VPN, servers, DB"]
    IAM --> PRIV["Privileged / PAM<br/>admin roles and sessions"]
    IAM --> KEY["Direct credentials<br/>API keys, SSH keys, certs"]
    IDP --> AUD["Reconcile status and permissions"]
    SAAS --> AUD
    LOCAL --> AUD
    PRIV --> AUD
    KEY --> AUD
~~~

### Inventorying by Source and Durable Identity

Each account should include:

| Attribute | Illustrative example | Purpose |
| --- | --- | --- |
| IAM Identity | ID-8F31 | Links all accounts of one business subject. |
| Source key | HRIS-A:EMP-2041 | Verifies the exact person upon receiving Leaver. |
| Target system | Corporate IdP, Git, CRM | Identifies where execution must occur. |
| Local account ID | idp-u728, git-u310 | Acts on the exact account in the target namespace. |
| Account type | Workforce, admin, local, service | Selects the appropriate disable method. |
| Effective entitlements | Roles, groups, policies, scopes | Identifies permissions to revoke and remaining access paths. |
| Credential/session references | Key IDs, session handles when available | Traces channels needing separate revocation. |
| Owner and actual state | Resource owner, ENABLED | Routes failures to the right handler and reconciles. |

**Email and display name are not reliable unique keys**: emails can change or be reassigned to someone else. When mapping is unclear, conduct controlled investigation to avoid locking the wrong person while reducing risk across paths verified to belong to the target subject.

### Commonly Missed Accounts

1. Internal accounts not using SSO, including manually created application accounts.
2. Dedicated administrative accounts a user operates separately from their daily work account.
3. Cloud access via IAM roles/groups, nested groups, or trust relationships.
4. Personal API tokens, SSH keys, client certificates, source-control PATs, and self-issued tokens.
5. Credentials stored in automation tools or on issued devices.
6. VPN sessions, web apps, admin tools, or devices still holding valid sessions.
7. Accounts in apps lacking SCIM integration that rely on manual revocation workflows.
8. Data viewing permissions based on reporting hierarchy, project groups, or stale ABAC attributes.

If an account may serve **multiple subjects or a shared service**, do not delete or lock it indiscriminately and cause outages. Identify users, owners, permission scope, and a plan to **transfer ownership or rotate credentials** to remove the departing person's access.

## 4. End-to-End Account Locking Workflow

A Leaver workflow can comprise seven linked phases:

### Phase 1 — Receive and Verify Leaver

Check authoritative source, source identity, status, effective date, version, and caller authority. If the same event ID arrives again, the workflow must be idempotent. If the event conflicts or identity is ambiguous, escalate based on risk rather than locking a similarly named account.

### Phase 2 — Identify Target Accounts and Permissions

Map the IAM identity to each target's local account ID, identify non-IdP access paths, and prioritize by tier: privileges, sensitive data, VPN/cloud, business apps, onboarding channels, or machine services.

If the organization prepared the Leaver prior to the effective date, targets can be inventoried early to reduce execution time, but the **latest state must still be read** at locking time.

### Phase 3 — Block Access at Effective Time

At the permitted timestamp, disable or suspend login capability in the IdP and target systems. Simultaneously apply deny policies or role revocations at direct access paths if supported. High-risk cases may require coordination across IAM, Security, system owners, and incident response workflows.

Locking must ensure **no reactivation by stale Joiner/Mover jobs**. An active Leaver workflow must take precedence in the identity lifecycle; schedulers, connectors, and retries must check current state before writing.

### Phase 4 — Terminate Sessions and Credentials

Check capabilities to revoke refresh tokens, sessions, access tokens, API keys, SSH keys, certificates, VPN sessions, and local credentials. Separate actions may be needed at the IdP, applications, endpoints, or secrets management systems.

In particular, **unexpired self-contained bearer tokens** may continue to be accepted by applications until expiration if apps do not check a revocation list or session state at use time. Actual enforcement mechanisms, token lifetimes, and appropriate mitigations must be determined.

### Phase 5 — Remove Permissions and Handle Related Resources

Revoke roles, group memberships, ACLs, privileges, project permissions, and other access links. Identify assets owned by the account—such as repositories, scheduled jobs, business mailboxes, reports, tickets, licenses, automations, and integration keys—and hand them over per policy.

**Do not reopen a departed person's account so another employee can keep working.** Data or task handover must use administrative mechanisms, the successor's valid account, and proper approval evidence.

### Phase 6 — Read Back and Reconcile Target State

Each system must return or be queried to determine:

- The account is matched to the exact local ID and its login state is no longer valid.
- Related roles/groups/permissions have been removed or disabled across the right scope.
- Sessions, tokens, and credentials have been handled per target capabilities; items not immediately revocable have expiration limits and compensating controls.
- Direct-access systems, admin accounts, and data within Leaver scope have no access paths outside policy.
- Changes have clear **VERIFIED**, **FAILED**, **PENDING**, or **EXCEPTION** results; never record merely "request sent."

### Phase 7 — Audit and Handle Remainders

Record each action, executing actor or system, timestamp, result, failure reason, and assigned remediation owner. Unverified targets must be retried or routed to manual handling per workflow; never declare full revocation complete while unverified access paths remain.

~~~mermaid
flowchart TD
    A["HR / authoritative source<br/>Leaver effectiveAt"] --> B["Validate identity, version<br/>and account scope"]
    B --> C["Block auth/login<br/>at IdP and target accounts"]
    C --> D["Revoke groups, privileges,<br/>sessions, tokens, credentials"]
    D --> E["Read back each system<br/>desired vs observed"]
    E --> F{"All mandatory targets<br/>verified?"}
    F -->|Yes| G["LEAVER_ACCESS_REVOKED<br/>store evidence"]
    F -->|No| H["PARTIAL_FAILURE<br/>alert, retry/owner"]
    H --> E
~~~

*Illustrative diagram. Depending on API capabilities and incident requirements, locking, token revocation, and permission removal may execute in parallel or in another order; always prioritize blocking risky access and verifying results.*

## 5. IdP, SSO, SCIM, and Limitations of Account Locking

### IdP and SSO

An **IdP (Identity Provider)** typically handles authentication and federated login services. **SSO (Single Sign-On)** lets users access federated apps through a trusted login mechanism, usually OIDC or SAML.

When an IdP User is disabled, **new login attempts via the IdP** can be blocked per policy. However:

- Applications may hold previously established local sessions.
- Issued access tokens may still be unexpired and not contact the IdP on every request.
- Applications may allow direct login via separate passwords or API keys.
- Some systems maintain cookies, sessions, or permission caches independent of the IdP.

Therefore, **locking the IdP is an important step but insufficient** to prove a Leaver has lost all access.

### SCIM and Application Accounts

**SCIM (System for Cross-domain Identity Management)** is commonly used to create, update, and disable Users/Groups at service providers. For example, if a target supports updating the **active** attribute, the provisioning engine can send a request changing **active** from **true** to **false**.

Illustrative SCIM PatchOp update payload (illustrative only; the target must support the corresponding method and schema):

~~~http
PATCH /scim/v2/Users/target-user-42 HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer [REDACTED]

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "replace",
      "path": "active",
      "value": false
    }
  ]
}
~~~

**Note:** This is only an example of how a request is structured; it does not apply verbatim to every product. SCIM manages accounts/groups and **does not guarantee** automatic revocation of all sessions, access tokens, keys, or local entitlements. Before marking success, check responses and read back state according to each application's contract.

### RBAC/ABAC Permissions Still Require Control

| Component | Role in Leaver | What to verify |
| --- | --- | --- |
| **IdP** | Blocks new auth, manages groups and IdP-controlled sessions. | Account disabled; how session/token mechanisms apply. |
| **SSO / OIDC / SAML** | Federates login into applications. | Whether app sessions created from prior SSO still work. |
| **SCIM/API provisioning** | Transitions target account/groups to the appropriate state. | Target applied change; no partial failure or residual local permissions. |
| **RBAC** | Removes roles and role-bound permissions. | Whether permissions inherited from other groups or direct roles remain. |
| **ABAC** | Denies operations by attributes, e.g., employment status. | App uses sufficiently fresh attributes from a trusted source at enforcement time. |
| **PAM** | Revokes privileged access and admin sessions. | No JIT/admin sessions or privileged credentials remain usable. |
| **Audit/monitoring** | Proves actual state after revocation. | Complete logs and alerts on non-compliant targets. |

**RBAC/ABAC do not replace account locking.** A User may lose business roles yet still log in and use other functions; conversely, a disabled account may retain old tokens in an app that does not check user status. Designs must layer controls according to risk.

## 6. Orchestration, Idempotency, and Reactivation Prevention

Leaver workflows typically span multiple systems without a single atomic transaction. Some commands will time out, fail transiently, or return ambiguous results. To prevent **residual access**, workflows must be stateful and reconciled.

### Suggested State Model

| Internal state | Meaning | Next action |
| --- | --- | --- |
| **LEAVER_SCHEDULED** | Future termination event recorded. | Prepare inventory, wait for effective timestamp, monitor updates. |
| **LEAVER_EFFECTIVE** | Source confirms termination is now effective. | Launch prioritized revocation controls. |
| **BLOCKING_ACCESS** | Blocking logins and permissions across systems. | Track per-target results. |
| **REVOKING_CREDENTIALS** | Revoking sessions, tokens, keys, and access paths. | Reconcile across issuers and consumption points. |
| **VERIFYING** | Reading back actual access state. | Evaluate completion criteria. |
| **PARTIAL_FAILURE** | One or more targets not proven revoked. | Alert, retry, assign owner, apply compensating controls. |
| **REVOKED_VERIFIED** | Mandatory conditions verified. | Handover, archival, exception review. |
| **EXCEPTION_TRACKED** | An issue cannot be resolved immediately and has separate governance. | Track deadline, risk, mitigation, and accountable owner. |

This is an **illustrative design model**, not a standard SCIM or IdP state machine. Never transition the whole workflow to complete merely because one API returned a success status code.

### Leaver Processing Pseudocode

~~~text
processLeaver(event):
    assert sourceIsAuthorized(event.source)
    assert event.subjectKey has stableNamespace

    identity = resolveIdentity(event.subjectKey)
    if identity is ambiguous:
        openHighPriorityReview(event)
        return REVIEW_REQUIRED

    latest = loadCurrentAuthoritativeState(identity)
    if event.version is stale relative to latest:
        return SUPERSEDED
    if currentTime < latest.leaverEffectiveAt:
        scheduleWithVersionGuard(identity, latest)
        return SCHEDULED

    desired = computeLeaverAccessState(identity, latest)
    preventStaleJoinerMoverReactivation(identity, latest.version)

    targets = discoverAccountsAndCredentials(identity)
    for each target in targets:
        result = blockAndRevokeIdempotently(target, desired)
        recordTargetResult(identity, target, result)

    verified = readBackEffectiveAccess(targets)
    recordAudit(identity, latest, verified)

    if verified.allMandatoryTargetsPass:
        return REVOKED_VERIFIED
    alertOwnersAndReconcile(verified.failures)
    return PARTIAL_FAILURE
~~~

This snippet illustrates business requirements. Production implementations must handle caller authorization, concurrency, transactions, retry limits, timeouts, API design, and cases where token state cannot be fully inspected.

### Why Versioning and Idempotency Matter

Suppose:

1. HR sends **Joiner**; IAM starts creating a Git User, but the API times out.
2. HR sends an effective **Leaver**; IAM locks the IdP and Git User.
3. A worker retries the stale Joiner job and unexpectedly re-enables the Git User.

The bug lies in retrying **without checking current authoritative state**. Fixes:

- Every job carries identityId, source/version, and operation type.
- Every grant/enable command checks whether a Leaver has already taken effect.
- Use conditional updates or concurrency locks to prevent stale jobs from overwriting state.
- On timeout, read back target state before retrying; repeated lock operations must be safe.
- Reconciliation checks desired state of **no access** and continuously detects unintended reactivation.

**Do not rely solely on webhook arrival order**, as networks and queues can delay or reorder events. Use reliable versions or effective timestamps from the source.

## 7. Handling Active Sessions, Tokens, and Credentials

One of the most critical misconceptions is assuming that changing User status in the IdP immediately invalidates all existing access.

### Access Tokens and Refresh Tokens

- **Refresh tokens** generally allow obtaining new access tokens. Where supported, revoking them prevents session renewal, but does not inherently invalidate already issued access tokens.
- **Self-contained access tokens** can be validated by apps via signature and expiration without calling back to the IdP. Without status checks/denylists or appropriate token binding, such tokens can remain valid until expiration.
- **Opaque tokens** can be checked via introspection depending on architecture, allowing revocation state to be enforced at use time if properly implemented.
- **Session cookies** at an app or gateway may be independent of the original token and require separate logout/revocation mechanisms.

There is no universal "revoke all" command that works identically across all IdPs and SaaS apps. Workflows must document exact token lifetimes, where tokens are verified, how sessions are terminated, and the maximum residual window accepted by policy.

### Direct Access Credentials

Even when SSO is locked, the following paths can persist:

| Credential / access path | Example | Remediation approach |
| --- | --- | --- |
| **Personal API token (PAT)** | Git token, personal automation. | Revoke the departing user's token; verify related jobs have a new owner. |
| **API key** | Key used by employee scripts to call services. | Identify owner, revoke/rotate, and handle dependent integrations. |
| **SSH key** | Server or repository access key. | Remove authorized keys and account grants; check other access paths. |
| **Client certificate** | Certificate used for VPN or mTLS. | Revoke/untrust as needed; verify target products evaluate revocation status. |
| **Local password** | Non-SSO database/app account. | Disable account or rotate credential per policy and verify. |
| **Privileged session** | PAM/JIT admin session. | Terminate session and revoke elevated access; retain appropriate evidence. |

Revoking **shared** credentials requires a replacement plan, because abrupt revocation can take down critical applications. However, leaving shared credentials known to a departing employee is also a risk; transition to individual credentials, assigned owners, and controlled rotation.

## 8. Least Privilege, Data Handover, and Special Accounts

### Business Handover Is No Reason to Keep a Leaver's Account Active

Before departure, an organization may need to transfer:

- Ownership of repositories, CI/CD schedules, projects, or on-call rotations.
- Tickets, customer records, pending approvals, calendars, and business data.
- Owner roles for apps, groups, service accounts, or secrets vaults.
- Business contacts, contracts, documents, and records required by policy.

**Successors must use their own identities** and receive only the permissions required. Never use the Leaver's password or account to continue work on their behalf; doing so breaks accountability and can maintain unauthorized access paths.

### Service Accounts and Workload Identities

Do not automatically lock every service account created by an employee if it still serves valid systems. Instead:

1. Inventory service accounts/workloads created, managed, or credentialed by the departing person.
2. Confirm current owner and purpose of each machine identity.
3. Transfer ownership, right-size permissions to the job, revoke associated personal credentials, and rotate secrets known to the departing person.
4. Decommission service accounts no longer backed by valid workloads or contracts.
5. Verify applications continue running under proper identities and permissions without relying on departed personal accounts.

### Administrative and Break-Glass Accounts

A user may hold a daily account and a separate admin account. Both must be linked to the same person and handled in Leaver. Check cloud admin memberships, PAM/JIT roles, admin sessions, and non-SSO application permissions.

**Break-glass accounts** must be governed by dedicated policy, clear ownership, and auditing. If the departing person knew credentials or had admin rights over emergency accounts, apply appropriate revocation/rotation and transfer custody rather than arbitrarily deleting emergency accounts needed for recovery.

### Delete Account or Disable Only?

Access locking should be separated from **data deletion** decisions. Many systems must retain reference IDs, logs, accounting records, asset ownership, or audit evidence after a user can no longer log in.

The workflow can be split into:

1. **Stop access at the cutoff** via blocking, revocation, and verification.
2. **Handover/retention** based on business, legal, and data protection needs.
3. **Delete/anonymize** under a separate policy when due or justified, controlling impact on dependent systems.

Disabling an account may be a more appropriate immediate revocation step than deletion; however, policy and individual product behavior determine the final choice.

## 9. Common Failure Scenarios

### Scenario 1 — IdP Locked, CRM Session Still Active

HR emits a Leaver effective at 17:00. The IdP disables the User at 17:01, yet CRM still accepts a session cookie issued at 16:30.

**Issue:** Locking at the IdP did not affect the existing CRM session.

**Resolution:** Identify CRM's session termination mechanism, check token lifetime and per-request user-status validation. Enable appropriate revocation/deny controls, record the residual window, and verify via authorized means. Do not declare "fully locked" just because the IdP returned success.

### Scenario 2 — SCIM Reports Success, Local Account Still Active

An application receives `active=false` via SCIM, yet a local admin account linked to the same person remains active.

**Issue:** Provisioning scope does not cover local administrative accounts.

**Resolution:** Maintain an out-of-band account inventory linking owners and local user IDs; disable or revoke local admin separately, verifying credentials and sessions. Alert if inventory is incomplete.

### Scenario 3 — Locking API Fails Mid-Flight

IdP and Git succeed, but CRM times out. Retrying risks re-running the entire workflow.

**Issue:** Unreconciled partial state.

**Resolution:** Record results per target; before retrying, read CRM state to see if the prior command applied. Act only on missing parts, avoiding accidental creation or deletion. Keep **PARTIAL_FAILURE** status until verified.

### Scenario 4 — Joiner Retry Re-Enables the Account

An old Joiner job creates an account after HR has already emitted a Leaver.

**Issue:** The job ignored current effective version/lifecycle state.

**Resolution:** Every provisioning action must read the latest desired lifecycle state; an effective Leaver blocks activation. Use CAS/transactions and reconciliation to detect and remediate reopened paths.

### Scenario 5 — Shared Account on a Server

A departing employee knew the password to a service account used for backups.

**Issue:** Locking the employee's account does not change the service account's credential.

**Resolution:** Transfer ownership, rotate the secret under controlled change management, verify backups succeed with the new credential, and remove the departed employee's access paths. Prefer separating machine identities and using short-lived credentials where platforms support them.

### Scenario 6 — Contract End Without Timestamp

A contractor source sends only an end date without a timezone. One connector interprets it as start-of-day UTC, while another app interprets it as end-of-day local time.

**Issue:** Systems enforce two different lock timestamps, causing disruption or residual access.

**Resolution:** Specify how dates convert to timezone-aware timestamps from the source/policy, store absolute instants, and verify enforcement timestamps across all systems.

### Scenario 7 — Incomplete Work Handover

A manager asks to keep a departing employee's account active for three extra days to retrieve documents.

**Issue:** The Leaver's access extends past the effective time, increasing risk.

**Resolution:** Lock the account per policy and transfer documents via an approved administrative workflow that tracks the recipient. If a genuine exception exists, it must have authoritative approval, minimal scope, strict expiry, monitoring, and risk assessment; never silently extend all permissions.

## 10. Auditing, Metrics, and Completion Criteria

### Events to Record

An offboarding record may include:

| Data | Example | Audit role |
| --- | --- | --- |
| Identity and source key | ID-8F31, HRIS-A:EMP-2041 | Identifies the exact subject. |
| Event type, ID, and version | LEAVER, event-9021, version 43 | Proves business basis and ordering. |
| Effective timestamp | 2026-12-01T17:00:00+07:00 | Defines revocation deadline. |
| Target systems and accounts | CRM:crm-u310, Git:git-u205 | Shows scope processed. |
| Action | DISABLE_ACCOUNT, REVOKE_TOKEN, REMOVE_ROLE | Distinguishes lock commands, session revocation, and permission removal. |
| Post-readback status | VERIFIED, PENDING, FAILED, EXCEPTION | Proves actual target state. |
| Execution/verification times | executedAt, verifiedAt | Measures residual access duration. |
| Accountable actors/units | Workflow actor, owner, reviewer | Assigns accountability for resolving discrepancies. |
| Correlation ID | revoke-2041-v43 | Links logs across multiple services. |

Illustrative conceptual log:

~~~json
{
  "eventType": "LEAVER_ACCESS_REVOCATION",
  "identityId": "ID-8F31",
  "sourceKey": "HRIS-A:EMP-2041",
  "sourceVersion": 43,
  "effectiveAt": "2026-12-01T17:00:00+07:00",
  "state": "PARTIAL_FAILURE",
  "targetResults": [
    {
      "target": "CORPORATE_IDP",
      "accountId": "idp-u728",
      "status": "VERIFIED"
    },
    {
      "target": "GIT",
      "accountId": "git-u205",
      "status": "VERIFIED"
    },
    {
      "target": "CRM",
      "accountId": "crm-u310",
      "status": "PENDING_RETRY"
    }
  ],
  "correlationId": "revoke-2041-v43"
}
~~~

This is an illustrative schema, not a mandatory event standard. Never log passwords, full access tokens, private keys, or unnecessary personal data. Logs must be protected for read access, integrity, and retention period.

### Operational Metrics

| Metric | Question it helps answer |
| --- | --- |
| **Time to block** | How long from Leaver effective time until critical authentication points are blocked? |
| **Time to verify revocation** | How long until mandatory targets verify no access remains? |
| **Residual access count** | How many access paths remain valid after the revocation cutoff? |
| **Partial failure rate** | What percentage of offboardings have incomplete connectors/accounts? |
| **Orphan account count** | How many accounts lack a valid identity/owner or remain active post-Leaver? |
| **Stale reactivation attempts** | How many stale Joiner/Mover jobs attempted to reopen revoked access? |
| **Credential rotation backlog** | How many credentials known to Leavers remain unrotated per policy? |
| **Exception overdue count** | How many revocation exceptions are past their deadline? |

Organizations should set timing criteria based on each system's sensitivity and risk. No single fixed SLA fits every account type or Leaver case.

### Account Locking Completion Criteria

A Leaver should only be considered **access-revoked within verified scope** when:

1. Source identity, effective timestamp, and all processed accounts are reliably correlated.
2. New login channels and revocable permissions are blocked across mandatory systems.
3. Sessions, tokens, API keys, local credentials, and privileged access are handled or explicitly documented with technical limits and owner-assigned compensating controls.
4. Account, group, and permission states are read back from target systems and compared against **desired: no unauthorized access**.
5. No stale job or other workflow is permitted to reopen permissions against the active Leaver state.
6. Partial failures and exceptions have statuses, owners, alerts, and deadlines; never masked by an overall success status.
7. Evidence is stored and business/audit data is handed over, retained, or deleted per dedicated policy.

Do not label an access path **VERIFIED** if the system provides no inspection mechanism. In that case, document indirect evidence, verification limits, and residual risk.

## 11. Self-Check Exercises

**Question 1.** An employee is disabled in the IdP, but a SaaS app still accepts an old session cookie. Can Leaver be considered complete?

*Hint:* Not yet. Verify session termination mechanisms in the SaaS app, local permissions, and unexpired tokens; track the discrepancy in the workflow and verify the result.

**Question 2.** Why should you not immediately delete every account upon receiving a Leaver?

*Hint:* Prioritize stopping access while preserving business data, assets, logs, and evidence per policy; deletion is a separate decision that can affect dependent systems.

**Question 3.** SCIM returns success for updating `active=false`. Does that prove old PATs and sessions are invalidated?

*Hint:* Not automatically. SCIM manages accounts/groups; how tokens, sessions, and credentials are revoked depends on the application.

**Question 4.** A departing employee shared an API key with a production job. How should this be handled?

*Hint:* Identify the owner and dependent workloads; perform controlled credential rotation/revocation, transition to an appropriate machine identity, and verify the system still operates.

**Question 5.** HR emits a Leaver while a Joiner retry has not finished. Can the retry proceed to create the account if it carries the old event ID?

*Hint:* No. Retries must check the latest lifecycle state and version; an active Leaver blocks reopening access.

**Question 6.** Locking the CRM account succeeded, but Git status could not be queried yet. Should overall offboarding status be reported as VERIFIED?

*Hint:* No. Record Git separately as PENDING/UNVERIFIED, alert, retry, and preserve evidence of the scope actually verified.

**Question 7.** Must an employee's separate admin account be processed when they leave, even if their regular account is already locked?

*Hint:* Yes. Inventory and revoke all accounts linked to the same person, including privileges, PAM/JIT, sessions, keys, and non-SSO access paths.

## Key Takeaways

- **Account locking** in Leaver is a control ensuring a departing person retains no policy-violating access; **disable, lock, suspend, delete, revoke token, and revoke credential** behave differently.
- **A trusted Leaver source, durable identifiers, and clear effective timestamps** are the foundation for locking the right person at the right time.
- **IdP/SSO** blocks federated logins; **SCIM/connectors** update target Users and groups; **RBAC/ABAC/PAM** govern permissions. No single layer guarantees every access path is terminated.
- Account for **sessions, access tokens, refresh tokens, API keys, SSH keys, local accounts, and privileged accounts**, including paths that bypass the IdP.
- **Idempotency, latest version/event checks, and reconciliation** prevent stale Joiner/Mover retries from reopening access after Leaver.
- Record revocation complete only for scope that has been **read back and verified in actual state**, backed by evidence, partial-failure owners, and residual-access controls.
