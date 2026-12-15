# Disable Account: Disabling Accounts in Account Deprovisioning

In Identity and Access Management (**IAM**), **disable account** is the operation of transitioning an account to a state where it is **no longer permitted to be used for login or authentication according to the policy of the system managing that account**. This is an important step in **account deprovisioning**—the process of terminating or narrowing access rights when the business basis is no longer valid.

Account disablement commonly appears during the **Leaver** phase of the **Joiner–Mover–Leaver (JML)** model, such as when an employee resigns or a contractor's contract ends. It can also be used when an account is no longer needed in an application after **Mover**, or when emergency access blocking is required due to a security incident. However, **disabling an account does not necessarily disable all related sessions, tokens, permissions, or other accounts**. Therefore, the exact scope and effectiveness of this operation must be understood.

This lesson belongs to the **Account deprovisioning** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`. The content connects HR events, IdP, SSO, SCIM/API, RBAC/ABAC, service accounts, auditing, and reconciliation to reduce **residual access**. The goal is to answer three questions: **which exact account to disable, at what time, and based on what evidence to know that access blocking actually took effect?**

After this lesson, you will be able to distinguish disable, suspend, revoke, and delete; design safe disablement flows per system; handle duplicate or late-arriving events; check remaining active sessions/tokens; and define criteria to conclude that a deprovisioning task is complete.

## 1. What Does Disable Account Mean?

An **IAM identity** represents a governed subject, whereas an **account** is a specific account existing in an IdP, directory, or target application. A human identity may have multiple accounts: a primary IdP account, SaaS accounts, local accounts in legacy systems, and separate privileged accounts. Each account has its own status and disablement mechanism.

Suppose an employee has `identityId=iam-1042`, logs into systems through the IdP, and has a CRM account provisioned via SCIM. When the employee resigns:

- The IdP may be instructed to **block new logins** for that user.
- CRM may need to **transition the account to inactive status** within the application itself.
- Groups, roles, and business permissions that no longer have a basis must be **removed or invalidated**.
- Already-issued sessions or tokens may need to be **revoked via dedicated mechanisms**, if the infrastructure supports it.
- Results must be **reconciled** to detect remaining active applications or access paths.

Do not use a single flag `disabled=true` to infer that all of the steps above are complete. `disabled` must always be interpreted alongside **target system, account type, effective application time, and enforcement capability**.

### Related Operations That Are Not Identical

| Operation | Common Objective | Considerations |
| --- | --- | --- |
| **Disable account** | Block the ability to use the account per target system policy | Does not automatically terminate existing sessions/tokens across all apps |
| **Suspend / lock account** | Temporarily pause or lock an account per policy, sometimes auto-unlocking after a period | Must check platform states and recovery behavior; not all products distinguish identically |
| **Remove role / entitlement** | Remove one or a set of specific permissions | Account may remain active and retain other valid permissions |
| **Revoke session / token** | Prevent continued use of issued sessions or credentials within supported scope | Revocation capability and lifetime depend on token type and application |
| **Reset credential / rotate secret** | Invalidate old passwords, keys, certificates, or secrets | Does not automatically revoke all independent sessions or entitlements |
| **Delete account** | Delete account record per system capability | May affect data, audit links, and retention flows; should not be the default first step |
| **Full deprovisioning** | Bring all access paths of the identity to the expected state | Typically requires multiple operations and evidence across multiple systems |

In many systems, disablement is **recoverable**: the account is retained to support auditing, reconciliation, or data handling. However, the ability to re-enable does not mean re-enabling arbitrarily is permitted. **Re-enable** must be a new IAM decision with its own justification and approval.

## 2. What Triggers an Account Disablement Request?

The decision must originate from an **authoritative source or process**, not from someone arbitrarily sending a request to an admin API.

| Scenario | Trigger Signal | Handling Approach |
| --- | --- | --- |
| **Scheduled Leaver** | HRIS confirms employment termination date/time | Prepare ahead, disable account at effective time, reconcile each target |
| **Urgent Leaver** | Valid directive requiring immediate access blocking | Prioritize disabling critical access paths; complete inventory and cleanup afterward |
| **Contractor/partner expiration** | Contract or sponsorship no longer valid | Disable accounts and permissions originating from the ended relationship |
| **Mover no longer needing an app** | Role, project, or department changed | Remove invalid entitlements; disable the whole app account only when no access basis remains |
| **Security risk detected** | Anomalous behavior, suspected compromise, incident response directive | Lock/suspend per policy, investigate, verify before restoring |
| **Ownerless account** | Retired app, completed workload, or orphaned account | Verify owner and technical dependencies; revoke after safe handling |

**Leave of absence is not necessarily a Leaver.** Extended leave, contract status changes, or HR leave policies may only require restricting certain permissions. Disablement conditions must be defined by status type and account scope, avoiding blunt rules such as "any status other than `ACTIVE` deletes everything."

For personnel holding multiple valid engagements concurrently—such as being both an employee and having access to another organization under an independent contract—evaluate the **grant basis of each permission**. Ending one relationship does not necessarily justify deleting valid independent permissions; conversely, another status must not be used to keep permissions whose basis has expired.

## 3. Right Identity, Right Account, Right Time

A dangerous disablement error is **blocking the wrong person** by matching accounts using display name or email. Another error is **locking too early** or **leaving accounts active too long** due to using the wrong timestamp.

### 3.1. Identity Keys and Account Mapping

| Identifier | Meaning | Role in Disablement |
| --- | --- | --- |
| `sourceSystem` + `sourcePersonId` | Record at authoritative HR source | Confirms the event belongs to the right person or relationship to terminate |
| `identityId` | Stable internal key of the IAM identity | Links JML history and accounts of the same subject |
| `idpUserId` | Account object identifier at the IdP | Identifies the exact central account to block |
| `targetAccountId` | Account ID in each target application | Sends the disable command to the right object in SaaS or internal systems |
| `userName` / email | Login or contact attribute | Used for display/supporting correlation, should not be the sole long-term key |

When a target account cannot be uniquely mapped back to an `identityId`, the process should route to appropriately prioritized exception handling; **never automatically disable an account merely due to a matching full name**. When an application uses username as an internal key, check rename history and name reuse capability before execution.

### 3.2. Timestamps That Must Be Separated

| Timestamp | Meaning | Used to Verify |
| --- | --- | --- |
| `occurredAt` | When source recorded the business event | Did the source publish the change promptly? |
| `receivedAt` | When IAM received the request or event | Is there lag in the HR → IAM integration? |
| `effectiveAt` | When access eligibility ends per valid decision | From what milestone must the account be blocked? |
| `requestedAt` | When the disable command was sent to the target system | Did IAM process on schedule and priority? |
| `enforcedAt` | When the target system actually applied the change | What is the effective latency of the operation? |
| `verifiedAt` | When status was verified by an appropriate mechanism | Is there end-to-end evidence rather than just an API response? |

For example, HR emits a Leaver at 16:00 with `effectiveAt=17:00`. IAM can schedule ahead, but must not block at 16:00 if policy requires permissions to remain valid until 17:00. If the event only reaches IAM at 17:08, the system must process immediately, log the delay, and review access paths active during that window.

If the source sends only a date without a time, there must be a rule defining timezone and time of day before automating. Data and execution schedules must handle **departure date changes, decision cancellations, or new events** in a controlled manner.

## 4. End-to-End Account Disablement Flow

```mermaid
flowchart TD
    A[Receive authoritative HR event or security directive] --> B[Validate source, identity, and validity]
    B --> C{Sufficient grounds to execute?}
    C -- No --> X[Route to prioritized exception handling]
    C -- Yes --> D[Check version and current state]
    D --> E[Inventory accounts / access paths]
    E --> F{Effective time reached?}
    F -- No --> G[Persistently schedule and watch for changes]
    G --> F
    F -- Yes --> H[Block login at IdP / directory]
    H --> I[Disable account at each target application]
    I --> J[Revoke permissions, sessions, tokens per policy and target capability]
    J --> K[Read state and reconcile]
    K --> L{All targets meet requirements?}
    L -- No --> M[Retry, alert, and owner remediation]
    M --> K
    L -- Yes --> N[Record audit, evidence, and close task]
```

The diagram shows the conceptual sequence. In an **urgent scenario**, critical access-blocking steps may run immediately upon verifying identity/directive, concurrently with inventorying remaining targets. Do not wait for a perfect application inventory before disabling a privileged account that is being abused.

### Step 1 — Authenticate Source and Evaluate Request

Identify the authoritative HRIS, contractor manager, or incident response channel. Verify stable identifier, scope of relationship to terminate, effective timestamp, approval status, and event version. Attributes unrelated to the blocking decision should not become a reason to delay a fully verified urgent request.

### Step 2 — Inventory Accounts and Access Paths

IAM must know which systems have accounts linked to the identity: IdP, Active Directory or other directories, VPN, email, SaaS, internal applications, servers, developer tools, cloud infrastructure, local accounts, and separate administrative accounts. Also consider **direct permissions outside IdP groups** and credentials issued outside SSO.

If the inventory is incomplete, still block critical systems according to risk level while continuing reconciliation to find missed accounts. Absence of a record in IAM **does not prove** the target application has no account.

### Step 3 — Execute According to Each Target's Capability

Some systems use `enabled=false`, some use `active=false`, login lock, or `suspended` status. Use the **official API or administrative function** of each platform; do not directly edit an application's database if doing so bypasses controls or internal caches.

Target operations must have a request ID and retry capability; avoid creating redundant operations or accidentally re-enabling an account. When multiple linked accounts exist, **each account needs its own state** rather than an overly coarse aggregate flag.

### Step 4 — Verify State and Handle Incomplete Targets

After the disable command, read the account state at the target system and check remaining valid access paths within technical capability. A connector returning `200 OK` or `204 No Content` indicates only that the API responded successfully; it does not automatically prove the application terminated all sessions or all permissions.

If a system fails, store the error, perform controlled retries, alert per SLA, assign an accountable person, and consider appropriate temporary mitigating controls. Do not mark the entire workflow `COMPLETED` while critical targets remain unverified.

## 5. How Disabling at IdP, SSO, SCIM, and Target Applications Differs

### 5.1. IdP and Directory: Blocking New Authentication

Disabling a user in the **Identity Provider (IdP)** generally prevents the account from continuing to log in through IdP/SSO flows governed by policy. For example, an account marked disabled at the IdP will not be authenticated for a new SSO login per platform behavior.

However, **applications do not necessarily re-query the IdP on every request**. A previously created SaaS session, a local account, or an already-issued access token may continue to be accepted. Therefore, the IdP is the priority point for blocking the central login path, **not the sole evidence of complete deprovisioning**.

### 5.2. SCIM: Updating Account State in Target Applications

For systems supporting **SCIM 2.0** (*System for Cross-domain Identity Management*), the `active` attribute of the User object is commonly used to represent active status. A provisioning client can request changing this attribute to `false` per the protocol supported by the application.

Illustrative example of a SCIM PATCH request:

```http
PATCH /scim/v2/Users/7f4a HTTP/1.1
Authorization: Bearer <ACCESS_TOKEN_REDACTED>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    { "op": "replace", "path": "active", "value": false }
  ]
}
```

User ID and token in the example are fictitious. Real systems must use appropriately scoped connector credentials and protect them, never writing tokens to logs. **Not every application supports SCIM PATCH, `active`, or session synchronization identically**; verify the integration contract and actual behavior.

Items to confirm after the request:

1. The SCIM User ID is accurately linked to the target account and IAM identity.
2. `active=false` is persisted and enforced by the application per policy.
3. How disabling the account affects new logins, active sessions, and API permissions.
4. Whether directly granted roles/entitlements or other independent accounts remain usable.
5. Time required for the connector and application to reach a verifiable state.

### 5.3. Applications Not Using SSO or SCIM

A legacy application may have its own user store. Disabling an account at the IdP **does not change the local account's status** without integration. Dedicated admin APIs, controlled operational procedures, or support from the application owner are needed. Lacking automation, the offboarding checklist must still include manual tasks, accountable owners, deadlines, and evidence.

### 5.4. Role of RBAC and ABAC

**RBAC (Role-Based Access Control)** governs permissions by role; **ABAC (Attribute-Based Access Control)** additionally evaluates conditions such as `employmentStatus`, contract, unit, and resource. For a Mover, when only certain roles lose justification, **removing the relevant roles** is usually more appropriate than disabling the entire identity. For a Leaver, identity status may cause policies to deny access even if an entitlement has not finished syncing—**but only if the application/API actually enforces that check**.

Someone no longer in Accounting may have `finance.approver` removed while keeping their account to use the application under a new role. Calling this operation **disabling the entire account** would be inaccurate and could disrupt valid work.

## 6. Sessions and Tokens: Why a Disabled Account Can Still Have Access

After successful authentication, an application may issue **session cookies**, access tokens, or refresh tokens. Their lifetimes and verification mechanisms do not necessarily depend directly on real-time account status at the IdP.

| Access Path Type | Post-Disablement Risk | Control Direction |
| --- | --- | --- |
| Web session in SaaS app | Cookie/session remains active even though SSO disallows new logins | Revoke session at app if available; configure timeouts, recheck status where appropriate |
| Refresh token | May continue requesting new tokens depending on authorization server behavior | Revoke refresh tokens or block issuance per platform capability; verify outcome |
| Self-contained access token | An API may verify signature and expiration without checking latest account state | Short-lived tokens, status/denylist/session checks per risk and system capability |
| Separate API key or secret | Independent of user login session | Revoke, rotate, or disable credential in the managing system itself |
| Local account | Not governed by IdP | Disable directly in app or transfer admin rights per policy |
| Cached permissions | Role/group removed but cache still holds old decision | Refresh cache/session, cap TTL, and test actual time permissions take to expire |

**Example:** The IdP disables an employee at 17:00, yet the finance API continues accepting a JWT issued at 16:55 until 17:10 because the API only checks signature, audience, and expiration. In that case, the IdP disable operation succeeded, yet **the goal of preventing API access after 17:00 was not necessarily guaranteed**. Design teams need to understand how tokens are verified, revoked, and controlled at the resource itself.

Not every system supports immediate revocation of self-contained access tokens. When instant revocation is impossible, assess residual risk, limit token lifetimes/scopes, check access at the API, and apply appropriate compensating controls. Do not advertise a logout command as instantaneous protection across all devices and apps if the platform makes no such guarantee.

## 7. Safe State Design and Error Handling

A deprovisioning flow spanning multiple systems **has no shared atomic transaction**. A design with only `success=true` masks partial failures. Track identity, event version, effective time, desired state, and observed state per target account.

Illustrative state data example:

```yaml
eventId: hr-leaver-2026-0418
sourceSystem: HRIS_MAIN
sourcePersonId: EMP-0418
identityId: iam-1042
eventType: LEAVER
sourceVersion: 92
effectiveAt: "2026-11-30T10:00:00Z"
workflowStatus: IN_PROGRESS
targets:
  - system: idp
    accountId: idp-1042
    desiredState: DISABLED
    observedState: DISABLED
    verified: true
  - system: crm
    accountId: crm-541
    desiredState: DISABLED
    observedState: PENDING_RECONCILIATION
    verified: false
  - system: legacy-vpn
    accountId: vpn-148
    desiredState: DISABLED
    observedState: RETRY_REQUIRED
    verified: false
```

The status values are lesson-defined, not the official schema of an IAM product. Even though the IdP is disabled, the workflow remains `IN_PROGRESS` because CRM and VPN have not finished verification.

### 7.1. Idempotency: Retrying Commands Must Not Open Permissions

If a connector times out after sending a disable command, the worker may retry. Tasks must be **idempotent**: disabling an already-disabled account again must continue converging toward the desired state, without creating duplicate records or re-enabling the account. Each event can carry an `eventId`, correlation ID, source version, and per-target task ID to guard against uncontrolled reprocessing.

### 7.2. Late-Arriving and Out-of-Order Events

Suppose IAM has processed Leaver version 92, and then receives Mover event version 90. If the system applies old events in arrival order, the account could be reactivated to assign new roles. Determine **current state from the authoritative source**, check versions, and reject stale decisions that would reverse a revoked state.

Do not compare `receivedAt` alone to infer business version: networks can deliver messages out of order. If the source lacks stable versions, implement current-snapshot verification or reliable per-identity event ordering.

### 7.3. Avoiding Accidental Mass Disablement

If HRIS sends a roster file missing half the employees due to a pagination bug, treating every missing person as a Leaver could lock massive numbers of valid accounts. Distinguish **valid termination events** from **incomplete data or broken connectors**.

For batch operations, apply identity checks, scope limits, anomalous-delta alerts, risk-based approvals, or appropriate safety thresholds. Anti-accidental-lock controls must be designed not to delay a verified emergency block directive for a high-risk individual.

### 7.4. Target System Failures and Mitigations

If a target application is offline or the admin API fails, mark the task `RETRY_REQUIRED`, cap retry counts, use appropriate backoff, alert, and assign an accountable person. If a critical target cannot be disabled yet, blocking at the authentication layer, gateway, network, PAM, or app-specific mechanism may be needed per practical capability. **Never assume an alternate block is certainly effective without verification.**

## 8. When Is Re-Enabling an Account Permitted?

An account may have been disabled due to resignation, suspected compromise, suspension, or data error. **Re-enabling** should not be an automatic "undo previous command" in all cases.

A reactivation process should verify:

1. **New business basis:** HR or an authoritative source confirms the identity is currently eligible; or security has authorized restoration after investigation.
2. **Matching the right subject:** use identity ID, account history, source, and rehire status; do not match purely by old username or email.
3. **Recomputing permissions as of the present time:** RBAC/ABAC, SoD, approvals, and actual needs must be re-evaluated; do not automatically return all pre-Leaver permissions.
4. **Checking authentication and devices:** MFA methods, passwords/secrets, and device status must meet current requirements; for compromise incidents, old credentials may need replacement.
5. **Post-enable reconciliation:** verify user, sessions, groups, and entitlements match exact scope and record the decision.

For example, a departing person rehired three months later may have the same username, yet their job role has changed. **Restoring login must not mean restoring old administrative rights**. Nor may an urgent termination decision be inadvertently reversed by a retry task or an outdated Joiner event.

## 9. Disabling Service Accounts and Application Identities

Non-human accounts—service accounts, service principals, workload identities, API keys, or automated job credentials—typically lack direct HR events. They must still have an **owner, purpose, environment, permission scope, and lifecycle termination conditions**.

| Scenario | Risk if Disabled Arbitrarily | Appropriate Handling |
| --- | --- | --- |
| Service account used for backup jobs | Halts backups or impairs recovery capability | Inventory dependencies, prepare replacement or transfer credentials before controlled revocation |
| API key created by departing employee | Key remains valid despite user disablement | Identify where used, new owner, rotate or revoke per risk level |
| Inactive workload | Residual API permissions and credentials without justification | Revoke roles, tokens/secrets, and disable identity per policy |
| Machine account with unknown owner | No one accountable for handling risk | Investigate, assign owner, or revoke after risk and operational impact assessment |

**Disabling the owner's account does not automatically disable all machine identities of applications they managed.** If a system administrator resigns, transfer operational responsibility, review permissions, and rotate secrets that person might have known. Do not keep privileged secrets indefinitely merely to ensure service continuity.

Where infrastructure supports it, prefer short-lived workload credentials or mechanisms without static stored keys. However, credential replacement must be tested and planned to avoid disrupting critical resources.

## 10. Auditing and Measuring Disable Account Effectiveness

A process reporting only `HTTP 200` does not provide sufficient evidence. Measure **processing latency**, **rate of compliant state**, and **remaining discrepancies**.

| Metric | Meaning |
| --- | --- |
| `receivedAt - occurredAt` | Latency in receiving events from HR source or management system |
| `enforcedAt - effectiveAt` | Gap from mandatory block time until the target account is actually disabled |
| `verifiedAt - effectiveAt` | Time until evidence confirms target state |
| On-time account disable SLA rate | Accounts verified on time out of total accounts requiring processing within SLA |
| Connector error/timeout rate | Targets experiencing technical issues or requiring manual intervention |
| Residual active accounts violating policy | Residual access discovered through reconciliation |
| Required sessions/tokens handled rate | Measures gap between disabling account and revoking other access paths |
| Ownerless service accounts | Technical identities posing risk from unmanaged lifecycles |

Break metrics down by target sensitivity, account type, and event type. An account with production admin rights still active after Leaver requires higher priority than a read-only account for internal public docs, even if system-wide average latency looks low. No single universal SLA fits every organization and system.

### Minimum Audit Trail

For each disable command, store event source, stable identifier, target account ID, account type, policy/approval, effective timestamp, requested timestamp, before/after state, technical response, verification evidence, and exception handler. Retain logs per access and retention policy; never log passwords, real tokens, API keys, or unnecessary HR data in audit logs.

## 11. Synthesis Scenario: One Employee and Multiple Accounts

Suppose employee `EMP-0418` ends employment at **17:00**. They have an IdP user, a CRM account via SCIM, VPN using internal directory, directly granted source-repo admin permissions, and an integration tool API key.

| Timestamp | Observed State | Assessment |
| --- | --- | --- |
| 16:30 | HRIS sends Leaver with `effectiveAt=17:00`; IAM resolves exact identity ID | Can schedule and prepare task list |
| 17:00 | IdP marks disabled and blocks new SSO | One authentication path handled, insufficient to close Leaver |
| 17:01 | CRM receives SCIM `active=false` | Must read back account and check CRM session termination capability |
| 17:03 | Directory/VPN confirms account disabled | Related VPN path handled per evidence |
| 17:05 | Repo still has directly granted admin permissions | **Discrepancy:** must revoke separate role and reconcile |
| 17:08 | Pre-existing CRM session still active | **Discrepancy:** must evaluate revoke mechanism and session timeout |
| 17:10 | Integration API key still valid | Determine whether personal or workload key; handle owner and credential |

**Scenario conclusion:** the `disable account` operation in the IdP succeeded, but **full deprovisioning is not complete**. IAM can close only targets with evidence; remaining discrepancies require a remediation plan, accountable owner, and deadline.

### Checklist Before Marking Task Complete

1. Did the disable event come from an authoritative source, mapped to the right person and right relationship to terminate?
2. Was `effectiveAt` distinguished from command-sent time and verification time?
3. Is there an account map across IdP, SaaS, local apps, VPN, and related privileged accounts?
4. Is each target actually in the appropriate disabled state, rather than merely returning API success?
5. Have groups, roles, and directly granted permissions without justification been addressed?
6. Are there mechanisms to revoke, limit, or govern residual risk for sessions, refresh tokens, access tokens, and API keys?
7. Is there protection against duplicate events, old Movers arriving after new Leavers, and misdirected disablements?
8. If a target fails, are there retries, alerts, handlers, and compensating evidence?
9. Are data/asset handover and service identity handling tracked separately?
10. Can the audit record explain why the account was disabled, by whom, and how it was verified?

## 12. Self-Check Questions

**Question 1.** Why does disabling a user in the IdP not guarantee they have lost all permissions in SaaS?

**Answer:** SaaS may retain independent sessions, access tokens, or local accounts; additionally, direct permissions may not be managed by the IdP. Revocation/reconciliation must occur at the targets themselves.

**Question 2.** An employee transfers departments but still needs to use an application in a new role. Should the entire application account be disabled?

**Answer:** Usually you should **recompute and adjust entitlements/roles** per the new basis, rather than disabling the entire account if the user still has valid access. Check SoD conflicts and residual access.

**Question 3.** SCIM PATCH setting `active=false` returns success. Can the entire Leaver be recorded as complete?

**Answer:** No. Verify target state, behavior with active sessions/tokens, other accounts, and all access paths within the Leaver's scope.

**Question 4.** An older-version Mover event arrives after a processed Leaver. Can the account be enabled to assign permissions per the Mover?

**Answer:** No. Verify the latest state from the authoritative source and block old events from reversing revocation decisions.

**Question 5.** An administrator resigns and is the owner of a backup service account. Is disabling the user enough, and should the service account be deleted immediately?

**Answer:** Not enough. Hand over the owner, inspect permissions and credentials the departing person might know, and rotate/revoke per risk. Disabling the machine identity must be based on actual operational needs and dependencies.

## Conclusion

**Disabling an account is the operation of disabling the ability to use an account at the system managing it**; it does not mean automatically deleting the identity, revoking all roles, or terminating all sessions. In Account deprovisioning, this operation must be orchestrated from a trusted business event, applied to the **right account at the right time**, combining IdP/SSO, SCIM/API, RBAC/ABAC, and corresponding session/credential management mechanisms. Evidence at each target system, error handling, reconciliation, and auditing are prerequisites to reducing residual access and concluding that a Leaver workflow has met requirements. Such a design simultaneously protects business continuity during Mover events, service identity handling, and account recovery upon valid decisions.
