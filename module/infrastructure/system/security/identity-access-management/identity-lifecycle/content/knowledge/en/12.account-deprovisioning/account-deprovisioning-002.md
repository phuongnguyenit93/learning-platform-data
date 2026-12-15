# Disabling Accounts in the IAM Account Deprovisioning Process

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **account disablement**, and distinguish it from temporary suspension, entitlement revocation, session revocation, account deletion, and data archiving.
2. Determine the timing, event sources, and conditions for disabling an account in the **Joiner–Mover–Leaver (JML)** model.
3. Design an account disablement flow across **IAM/IGA, IdP, SSO, SCIM, directories, and target applications** with reconciliation mechanisms.
4. Identify access paths that still persist after an account is disabled: sessions, refresh tokens, API keys, local accounts, group permissions, or privileged credentials.
5. Apply least privilege, RBAC/ABAC, separation of duties, and exception governance to deprovisioning operations.
6. Design idempotent handling for late-arriving events, connector failures, asynchronous states, and rehires.
7. Build audit evidence and criteria to confirm that an account is actually disabled, not merely that a request was sent.

## 1. What is Account Disablement?

In **Identity and Access Management (IAM)**, **disabling an account** is the operation of transitioning an account in a system to a state where it is no longer permitted to be used for authentication or access according to applicable policy. The target of the operation is a **specific account on a target system**, such as an IdP, SaaS, directory, server, database, or internal application account.

This is a central step of **account deprovisioning** when an employee, contractor, or identity is no longer eligible for access. During the **Leaver** phase, the operation is typically triggered by an employment or contract termination event from an authoritative source.

For example: when HR confirms employee An's resignation effective at 17:00, IAM identifies An's accounts, instructs the IdP and target applications to disable them, and checks for sessions/tokens that might still be usable after that timestamp.

**A disabled account does not mean all access has been revoked.** An application may still accept a session established prior to disablement, a token may remain valid until expiration, or a local account not synchronized with the IdP may still function.

### 1.1. Distinguishing Easily Confused Operations

| Operation | Primary Impact | Reversible? | Notes |
|---|---|---|---|
| **Disable account** | Blocks the account from being used per the system's mechanism | Usually yes, depending on platform | Must check sessions, tokens, and alternate login paths |
| **Temporary lock / suspend** | Temporarily restricts access due to risk or operational reasons | Usually yes | Not always the end of the lifecycle |
| **Revoke entitlement/group** | Removes roles, permissions, or memberships | Usually yes | Account may still log in if baseline access remains |
| **Revoke session/token** | Invalidates supported sessions/credentials | Depends on token type | Some tokens cannot be revoked instantaneously |
| **Delete account** | Removes the account record or resource | Potentially no | May affect data, audit, ownership, and retention |
| **Transfer ownership** | Transfers business resources to another owner | Depends on resource | Never transfer old passwords/tokens |
| **Archive/retain data** | Retains data per policy | Does not mean login is permitted | Must separate data retention status from an active account |

Therefore, disabling an account is **one specific step** in deprovisioning; deleting the account may come later once data retention, legal, and audit requirements have been resolved.

### 1.2. Disabling an Account Differs from Disabling an Identity

A single **identity** can have multiple **accounts**. For instance, the same person may have accounts at the IdP, CRM, email, VPN, cloud, and a separate administrative account. An identity is governed at the organizational level; each account has its own ID, credentials, and state.

```mermaid
flowchart TD
    HR["Authoritative Source<br/>HRIS / Contractor Management"]
    I["Identity IDN-1042<br/>lifecycleState = TERMINATED"]
    A["IdP Account"]
    B["SaaS Account"]
    C["Local / VPN Account"]
    D["Privileged Account"]
    E["Sessions / Tokens / API Keys"]
    HR -->|"Leaver event"| I
    I -->|"Reconcile mapping"| A
    I -->|"Reconcile mapping"| B
    I -->|"Reconcile mapping"| C
    I -->|"Reconcile mapping"| D
    A --> E
    B --> E
    C --> E
    D --> E
```

An identity with `TERMINATED` status **does not automatically cause every target account to be disabled** without synchronization or enforcement verification mechanisms. The goal of deprovisioning is to bring the **actual state** across all relevant systems to the safe state defined by policy.

## 2. When Must an Account Be Disabled?

### 2.1. Leaver as the Primary Case

Common scenarios include:

- An employee terminates employment.
- A contractor or partner's contract expires.
- A participant granted access under a temporary program concludes participation.
- Secondary accounts or privileged accounts no longer have a valid owner or duty.
- An identity no longer belongs within the organization's scope or has its access eligibility revoked.

For Leaver events, the authoritative source is typically the HRIS, contract management system, or an authorized sponsor. **Do not infer a Leaver simply because Department is blank, there are no recent logins, or the user does not reply to emails.**

### 2.2. Suspension or Incident Differs from Leaver

An account may also be locked due to suspected compromise, lost device, investigation request, or employee leave of absence. In those cases, the technical operation may look similar, but the **reason, scope, reactivation conditions, and retention** differ.

| Scenario | Typical Action | Additional Conditions |
|---|---|---|
| Planned Leaver | Disable at HR effective time; revoke related access paths | Hand over data, ownership, and assets |
| Urgent Leaver | Priority access block, potentially immediate | Coordinate HR/Security/Legal; preserve evidence |
| Leave of absence / suspended | Temporary block or restriction per policy | Reactivation process and authority |
| Account compromise | Lock, revoke sessions, rotate credentials, investigate | Do not treat merely as an employee departure |
| Mover | Remove no-longer-appropriate permissions; may disable a specialized account | Do not disable the entire identity by default |
| Retired workload | Disable unused principal/service account | Evaluate service dependencies and owner |

### 2.3. Effective Time

An HR event may be recorded days in advance. For example:

```json
{
  "eventId": "HR-LV-2026-7421",
  "eventType": "LEAVER",
  "sourceSystem": "HRIS",
  "personId": "P-1042",
  "sourceVersion": 31,
  "recordedAt": "2026-11-20T10:00:00+07:00",
  "effectiveAt": "2026-11-30T17:00:00+07:00",
  "reasonCategory": "CONTRACT_ENDED"
}
```

This is an illustrative event, not a standard HR format. IAM must distinguish between **recorded date** and **effective date**. For scheduled Leavers, account lists and scripts can be prepared ahead of the effective date, but the disable action must follow policy and the approved timestamp. For urgent Leavers, policy may dictate immediate blocking.

The HR source may change the termination date or cancel the event; the workflow must detect the latest version. Never use a stale event to mistakenly lock someone whose extension has been confirmed.

## 3. Identifying the Right Accounts to Disable

Often the hardest problem is not calling the disable API, but **knowing the complete set of accounts belonging to the identity that require processing**.

### 3.1. Identity–Account Mapping Table

| Key | Function | Principle |
|---|---|---|
| `identityId` | Governed internal identifier | Stable, not arbitrarily reused |
| `sourcePersonId` | Link to HRIS or contract source | Has source provenance and correlation evidence |
| `idpAccountId` | Account at the IdP | Retrieve actual ID from IdP, do not infer from email |
| `appAccountId` | Account in SaaS/application | Maintain independent mapping per system |
| `privilegedAccountId` | Separate administrative account | Linked to owner and privileged policy |
| `servicePrincipalId` | Service/workload account | Not equated with personal accounts |
| `owner/sponsor` | Accountable person or team | Essential for exception accounts and NHIs |

Email addresses, usernames, and full names can change or collide. Searching solely by email can miss old accounts, misattribute someone else's account, or cause data exposure by automatically disabling the wrong account.

### 3.2. Account Inventory Scope to Scan

Upon a Leaver event, IAM/IGA can build an inventory from:

1. IdP/directory accounts (interactive login).
2. Accounts managed via SCIM or SaaS application connectors.
3. Local accounts in applications that do not use the IdP.
4. VPN, Wi-Fi, VDI, servers, and network services.
5. Cloud IAM accounts, privileged accounts, project permissions, and groups.
6. Personal access tokens, API keys, SSH keys, app passwords, and related credentials.
7. Data access accounts, databases, source control systems, and CI/CD.
8. Exception accounts without automated integration and user-managed delegated accounts.

**Account inventory must be reconciled against target systems**, because a manually created account may not appear in IAM's initial provisioning records.

### 3.3. Shared Accounts and Service Accounts

A shared account should not be disabled just because one team member leaves if it still serves others, but the departing person must no longer know or be able to use the credential. Evaluate **secret rotation, session management, accountability, and ownership transfer**.

For **service accounts / workload identities**, the employee who created a job is not always the sole principal using that account. If the service still needs to run, ownership must be transferred to an accountable team and permissions reviewed; disable it only when the workload is genuinely retired or upon an appropriate security decision.

## 4. Account Disablement Flow Across IAM, IdP, and Applications

```mermaid
sequenceDiagram
    participant HR as HRIS / Authoritative Source
    participant IAM as IAM / IGA
    participant IDP as IdP / Directory
    participant APP as SaaS / App / VPN
    participant PAM as PAM / Privileged systems
    participant AUD as Audit / Reconciliation

    HR->>IAM: Leaver event + personId + effectiveAt + version
    IAM->>IAM: Validate event, identity, and account mapping
    IAM->>IAM: Determine desired disabled state and priority order
    IAM->>IDP: Disable account and handle sessions per capability
    IAM->>APP: Disable app account / revoke access
    IAM->>PAM: Revoke privileged accounts and sessions
    IDP-->>IAM: Request result
    APP-->>IAM: Connector / API result
    PAM-->>IAM: Privileged handling result
    IAM->>IDP: Read back account / session state
    IAM->>APP: Read back account, tokens, roles
    IAM->>PAM: Read back principal/credential
    IAM->>AUD: Record VERIFY or exceptions requiring handling
```

The diagram illustrates logical responsibilities; in practice, operations may execute in parallel. For high-risk Leavers, prioritize cutting immediately exploitable access paths rather than waiting on asset handover tasks.

### 4.1. Operational Steps

1. **Ingest trusted event:** verify source, person ID, business reason to the necessary extent, version, and effective timestamp.
2. **Confirm identity:** correlate the event to the right identity, detecting duplicates or ambiguity.
3. **Account inventory:** retrieve all existing accounts/principals across relevant systems.
4. **Determine policy:** which accounts to disable, when, in what priority order, any exceptions, and which owner approves.
5. **Execute disablement:** invoke IdP/directory/app/PAM/SCIM via supported APIs or procedures.
6. **Revoke other access paths:** sessions/tokens/credentials, app-local logins, roles/groups, and trusts where needed.
7. **Read back state:** verify the account is actually disabled and related permissions have been cut per target capability.
8. **Record audit and remediate discrepancies:** create tickets for errors or exceptions; store rationale and evidence.
9. **Handover/data retention:** manage ownership, retention, and post-disable deletion conditions via a separate process.

### 4.2. Suggested Orchestration States

| Illustrative State | Meaning |
|---|---|
| `PENDING_EFFECTIVE_DATE` | Prepared but effective disablement time not yet reached |
| `READY_TO_DISABLE` | Identity, accounts, and policy verified |
| `DISABLE_REQUESTED` | Request sent, target state not yet confirmed |
| `DISABLED_APPLIED` | Target system reported processing complete |
| `DISABLED_VERIFIED` | Readback confirms account can no longer be used per policy |
| `ACCESS_REVOKE_PENDING` | Account disabled, but tokens/sessions/entitlements still in progress |
| `DEPROVISIONED_VERIFIED` | All steps within deprovisioning scope verified |
| `RETRYABLE_ERROR` | Transient error requiring retry |
| `REVIEW_REQUIRED` | Mapping/exception/state conflict requiring authorized human review |
| `FAILED` | Cannot complete; requires escalation and risk mitigation |

These states are only an **illustrative internal workflow schema**, not a mandatory standard in any IdP or SCIM implementation.

Point to remember: `DISABLED_APPLIED` does not equal `DEPROVISIONED_VERIFIED`. **Account status** must be separated from **overall access state**.

## 5. Disabling Accounts in IdP/Directory

The IdP is typically the centralized authentication point managing accounts, MFA policies, and token issuance for SSO. When disabling an account, the expected outcome is usually **blocking new logins/authentications** through the IdP per product behavior.

However, verify:

- Is the account actually `disabled`, or was it merely removed from one application group?
- Do active SSO sessions still remain?
- Have refresh tokens been revoked, and is refresh capability blocked?
- Do apps have local logins, independent sessions/cookies, or fallback paths?
- Are there separate administrative accounts with different credentials?
- Do conditional access policies rely on device trust or cached groups?

### 5.1. Disabling an Account Does Not Replace Credential Revocation

A self-verifying access token verified by signature may remain valid until `exp`, depending on architecture. If the target API does not check account status on every request, disabling the IdP may not immediately affect already-issued tokens.

Credential types to distinguish:

| Type | Impact When IdP Account is Disabled | Additional Remediation |
|---|---|---|
| Password / interactive login | Usually cannot perform new authentication via IdP | Check fallback logins, local passwords |
| IdP session | Depends on product's sign-out/revoke mechanism | Revoke sessions / force sign-out where supported |
| Refresh token | May be blocked on refresh or require separate revocation | Use revoke mechanism and read back |
| Issued access token / JWT | May remain valid until `exp` | Limit TTL, introspection/denylist where feasible |
| App-local session cookie | Not necessarily dependent on IdP after SSO | Revoke at app, shorten TTL, or check authorization |
| Personal access token / API key | Usually managed in the application | Revoke directly at issuer/target |
| SSH key / client certificate | Can operate independently of IdP | Remove authorized key, revoke cert/trust |
| Passkey / MFA factor | Credential bound to account or device | Deregister per policy and protect account |

No single universal command guarantees disabling all credentials across all products. Determine the actual assurance level and execution steps for each system.

### 5.2. Account Disabled While Data Remains Retained

Disabling an account is usually chosen before deletion because the organization still needs to:

- Preserve logs and audit trails.
- Retain mailboxes, documents, or business records.
- Transfer resource and workflow ownership to an authorized person.
- Enforce retention or legal hold.
- Settle assets and remaining entitlements.

Keeping an account record in a disabled state **does not mean retaining login permission**. Distinguish **data ownership, data read access**, and **login capability of the former principal**.

## 6. Disabling Accounts via SCIM

**SCIM 2.0 (System for Cross-domain Identity Management)** is a protocol that can be used to provision, update, and manage `User`/`Group` resources between IAM/IdP and target applications. An important attribute is the User's `active` flag.

For example, if an application supports updating accounts via SCIM PATCH:

```http
PATCH /scim/v2/Users/{targetUserId}
Content-Type: application/scim+json
Authorization: Bearer <redacted>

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
```

`targetUserId` is the User resource ID assigned by the **target SCIM server**. Never automatically use email or internal `identityId` as the path ID without an accurate mapping.

Under general SCIM semantics, `active: false` indicates the User is no longer active according to the provider's rules; **the specific way a target blocks login, preserves data, handles sessions, and handles entitlements may vary**. Therefore:

1. Verify the SCIM server supports PATCH and the `active` attribute as expected.
2. Validate the mapping between internal identity/account and `targetUserId`.
3. Send the update command via an authorized connector.
4. Check error codes, especially permission, conflict, or mapping errors.
5. Call `GET /scim/v2/Users/{targetUserId}` or an equivalent API to verify `active=false`.
6. Separately check app sessions, local auth, API keys, and app permissions if access paths remain.
7. Record actual state; do not treat HTTP 2xx alone as proof that all permissions have been cut.

### 6.1. Disabling a User Does Not Equal Removing Group Memberships

An app may retain groups or roles on a disabled account to preserve history. If the account is reactivated in the future, old permissions **may return** if not recomputed from current policy.

Therefore, deprovisioning needs clear policies on:

- Retaining group information for audit only, without granting active permissions.
- Removing memberships/entitlements on Leaver per least privilege requirements.
- Avoiding simply re-enabling a disabled account with old roles intact in rehire scenarios.
- Reviewing direct permissions, nested groups, and app-local ACLs.
- Reconciling all actual access paths rather than looking solely at the `active` flag.

### 6.2. SCIM Is Not SSO

SSO handles login authentication; SCIM handles account management and certain attributes/groups. An application may use SSO without supporting SCIM, or support SCIM while still having local login. When implementing, understand the **update order across IdP, applications, sessions, and target resources**.

## 7. RBAC, ABAC, and Account Disablement

At the application layer, **authorization** must evaluate account and lifecycle state, not just remaining groups/roles.

Illustrative policy example:

```text
ALLOW(principal, action, resource) WHEN
    principal.accountState == ENABLED
    AND principal.identityState == ACTIVE
    AND principal.token.isValidForAudience
    AND principal.hasRequiredRole(action, resource)
    AND resource.scopeMatches(principal)
    AND request.context.meetsSecurityPolicy
```

This is pseudocode, not the standard syntax of any specific policy engine. Someone who still has the `FinanceReviewer` role while their identity is `TERMINATED` must be denied under this logic.

**RBAC** uses roles/groups to determine role-based permissions. **ABAC** uses principal, resource, and context attributes such as lifecycle state, department, time, operation type, and authentication level.

Know whether the source of attributes is trustworthy: `identityState` is governed by IAM/HR, not taken from client-supplied headers. Data can be stale in tokens or caches; sensitive operations may require checking the latest policy.

### 7.1. Least Privilege and SoD After Leaver

Deprovisioning not only blocks login, it must also prevent **residual access** from returning through secondary accounts, credentials, or accidental restoration. Special administrative privileges should be independently reviewed through PAM, including permissions to create tokens, reset other accounts, assign roles, or open sessions.

A separate privileged account may still remain operational after the regular account is disabled. IAM must map identities to privileged accounts and confirm each state.

## 8. Handling Urgent and High-Risk Leavers

When there is a risk of privilege abuse or a security incident, execution order usually prioritizes **cutting access paths quickly**:

1. Confirm the emergency decision from the authorized source/unit.
2. Disable interactive and privileged accounts; block login/SSO.
3. Revoke sessions, refresh tokens, API keys, VPN/SSH, and high-risk credentials per capability.
4. Block use of local accounts and fallback access paths.
5. Evaluate devices, credentials stored on endpoints, and shared accounts.
6. Preserve logs and evidence for Incident Response or legal requirements.
7. Read back each target's state and record exceptions where not yet completed.

**Do not wait for a departing employee to return a laptop or complete document handover before disabling the account** once the revocation effective time is reached. Asset handover, data handover, and account management are coordinated activities with separate criteria.

### 8.1. Disable First or Delete First?

When data retention or audit conditions are unclear, **disable is typically a reversible operation that preserves records for investigation**. Permanent deletion is a separate action subject to retention and approval conditions; do not automatically delete immediately just to "clean up" every Leaver account.

This does not replace the obligation to handle data or delete per policy at the appropriate stage.

## 9. Idempotency, Event Ordering, and Safe Recovery

In integrated systems, events can arrive duplicated, late, or out of order. A connector may time out after already processing a request. If handled carelessly, the system may mistakenly disable a legitimately restored account or re-grant permissions by replaying a Joiner event.

### 9.1. Desired-State Processing Model

```text
onLifecycleEvent(event):
    validateTrustedSource(event)
    identity = correlateByStableSourceId(event.personId)

    if identity is ambiguous:
        openReviewCase()
        return

    if event.sourceVersion < identity.lastAcceptedLifecycleVersion:
        auditStaleEvent(event)
        return

    desiredState = evaluateLifecyclePolicy(event, identity)

    if desiredState == DISABLED:
        for account in discoverOwnedAccounts(identity):
            setDesiredAccountState(account, DISABLED, event.version)
            applyDisableWithRetry(account)
            verifyAccountStateAtTarget(account)

        reconcileSessionsTokensAndEntitlements(identity)
        auditOutstandingExceptions(identity)
    else:
        routeToAuthorizedLifecycleWorkflow(event)
```

This is pseudocode. Real implementations require version synchronization, transactions, race-condition protection, event producer authorization, and handling late callbacks.

### 9.2. Retrying on Timeout

Suppose a SCIM PATCH times out; we do not yet know whether the target processed it. Before resending:

- Read the current state using the verified account ID.
- If the account is already disabled, confirm the outcome; do not create a new account.
- If still active and the event remains valid, perform controlled retry.
- Limit retry attempts, use backoff, and escalate to an exception if failures persist.
- Log error codes, timestamps, and correlation IDs for investigation.
- Do not let an old callback flip a newer state back to active.

### 9.3. Mover and Rehire Differ from Automatic Re-enable

If someone transfers from Sales to Finance, IAM typically needs to **revoke Sales permissions and grant approved Finance permissions**, not necessarily disable the entire account. If a specialized account is no longer needed, it can be disabled separately.

For a **rehire**, check the HR source, identity correlation, current proofing requirements, old accounts, policy, and approvals. Never automatically restore groups, sessions, tokens, or special permissions that existed prior to Leaver simply because the email matches. Re-establish **desired access** and ensure old sessions are not revived.

## 10. Reconciliation: Where Must Disablement Be Verified to Be Enough?

An API-successful flow has not necessarily reached a safe state. The system should reconcile both **account status** and **actual access**.

| Finding | Possible Cause | Remediation |
|---|---|---|
| HR shows Leaver but IdP account still active | Dropped event, connector error, or wrong mapping | Emergency disable per policy, check version and resolve error |
| IdP disabled but SaaS account active | SCIM not synced or app has local login | Disable directly in app, verify login and tokens |
| SCIM User `active=false` but app session still active | Independent session or not yet revoked | Revoke session via app API/owner, check runtime behavior |
| Account disabled but privileged account still active | Inventory missed privileged account | Add mapping and handle via PAM |
| Account disabled but API key still works | Credential managed in separate app | Revoke key and check logs after departure time |
| Groups/roles still stored on disabled account | Retention policy or app keeps metadata | Confirm unusable and review upon rehire |
| Account not found at target | Deleted, wrong ID, or connector lost data | Reconcile ID/source, do not arbitrarily create new one |
| Old Joiner event reactivates account | Missing version guard or wrong policy | Block replay, fix workflow, and revoke again |
| Shared account still needed by team | Uncontrolled shared credentials | Rotate secret, remove departing person, improve accountability |
| IdP reports success but readback unchanged | Asynchronous sync or error | Track to VERIFIED or escalate |

### 10.1. Tiered Completion Criteria

**Level 1 — Request accepted:** the management system accepted the disable request.

**Level 2 — Account disabled verified:** direct data from the target system confirms the account is no longer active per product mechanism.

**Level 3 — Access revoked verified:** sessions, tokens, local accounts, roles/entitlements, and related access paths within defined scope are revoked or disabled per policy; unverifiable limitations are declared.

**Level 4 — Lifecycle closure:** data, ownership, assets, and retention have been handled or have an accountable exception.

Do not report `DEPROVISIONED_VERIFIED` if only Level 1 or 2 is achieved.

## 11. Audit Evidence and Exception Governance

An audit record may include:

```json
{
  "offboardingCaseId": "LV-2026-7421",
  "identityId": "IDN-1042",
  "sourcePersonId": "P-1042",
  "sourceEventId": "HR-LV-2026-7421",
  "sourceVersion": 31,
  "effectiveAt": "2026-11-30T17:00:00+07:00",
  "targetSystem": "CORPORATE_IDP",
  "targetAccountId": "USR-8382",
  "action": "DISABLE_ACCOUNT",
  "requestState": "APPLIED",
  "readbackState": "DISABLED_VERIFIED",
  "sessionRevokeState": "VERIFIED_WHERE_SUPPORTED",
  "policyVersion": "leaver-deprovision-v3",
  "correlationId": "IAM-JOB-8812"
}
```

This is an **illustrative schema**, not a standard audit schema. Beyond the fields above, a real system needs timestamps per operation, executing actor/service, target outcome, error codes, approvals, and controlled evidence links.

**Do not log access tokens, passwords, private keys, or excessive personal data in audit logs.**

### 11.1. Valid and Invalid Exceptions

Valid exceptions may include:

- An application does not support automated disablement, requiring a manual ticket with an SLA and owner.
- Resources must be held under legal hold, yet the departing person's account must still have access blocked.
- An app requires data ownership transfer; the old account must not be re-enabled just for convenience if another safe authorization mechanism exists.
- An offline system cannot have its state checked yet; requires blocking at another layer, monitoring, and later readback.

An exception is **invalid** if it only records "request sent" and marks complete, or leaves an account active indefinitely because no one picks up the ticket.

Every exception needs a reason, risk assessment, owner, remediation deadline, mitigated permissions, and closure evidence.

## 12. Operational Metrics

| Metric | Observation Target |
|---|---|
| **Account disable latency** | Time from effective timestamp until the target account is verified disabled |
| **Deprovisioning completion rate** | Percentage of Leaver identities with all in-scope accounts processed |
| **Residual active account count** | Number of accounts still active after identity eligibility ended |
| **Unrevoked credential count** | Number of tokens/keys/certificates or sessions still valid outside policy |
| **Connector failure rate** | Percentage of disable operations that fail, time out, or require manual action |
| **Orphan account rate** | Accounts without a valid identity/owner |
| **Reconciliation exception age** | Duration discrepancies remain unresolved |
| **Privileged account closure coverage** | Percentage of privileged accounts verified revoked |
| **Rehire privilege recertification** | Percentage of rehires whose permissions are recomputed rather than restoring old snapshots |

When reporting KPIs, state the number of systems covered, the denominator, sync windows, and the difference between **API success** and **actual verified state**.

A dashboard that measures only IdP accounts can miss SaaS systems that do not support SCIM and independently issued API keys.

## 13. Practical Scenario: Disabling Account Has Not Blocked All Access

**Context:** Minh resigns at 18:00. HR sends the Leaver event on time. IAM calls disable account on the IdP and receives a success response. However:

- CRM still has an active local account and has not received the SCIM change.
- Minh has a personal access token for the source code system stored on a personal laptop.
- An SSO session in the data analytics application remains active after the IdP disabled the account.
- Minh previously used a separate administrative account for the test environment.
- A background service built by Minh still uses the operations team's shared service principal.

### 13.1. Analysis Questions

1. Can the Leaver be declared fully deprovisioned just because the IdP is disabled?
2. Which accounts and credentials must be located before closing the case?
3. How should the locally active CRM account be handled?
4. Should the operations team's service principal be disabled immediately because Minh previously used it?
5. What evidence proves processing is complete?

### 13.2. Suggested Solution

**Step 1 – Determine actual state.** IdP disabled guarantees only part of the access paths. Local accounts and independent credentials may still operate.

**Step 2 – Reconcile accounts.** Use identity/account mapping and inventories from apps, repos, cloud, and PAM; do not search by email alone.

**Step 3 – Revoke credentials.** Revoke the personal access token, check application sessions and sign-out capabilities, and handle app-local login in CRM. Disable the separate privileged account and read back its state.

**Step 4 – Handle the service principal.** Check actual owner and dependent services. If still needed, transfer ownership, rotate credentials as needed, and remove Minh's personal admin permissions; do not break services through blind disablement.

**Step 5 – Verify.** Record target accounts disabled, tokens revoked, sessions handled per system capability, administrative permissions revoked, and open exceptions. Mark complete only within verified scope.

### 13.3. True/False Exercise

1. "Disabling an account in the IdP automatically deletes all issued tokens across all applications."
2. "SCIM `active=false` must be checked alongside the actual behavior of the target application."
3. "One person can have multiple accounts, including separate privileged accounts."
4. "Email is an immutable key, so it can be used to automatically select all accounts to disable."
5. "An old Joiner event arriving after a Leaver can automatically reactivate an account if sent from HR."
6. "Retaining data under legal hold does not mean keeping the account's login permissions."
7. "A service account still serving a workload must have its owner and credentials reviewed before deciding to disable."
8. "HTTP 2xx from a connector is sufficient to conclude full deprovisioning is complete."
9. "A Mover may revoke a specialized account without locking the primary account."
10. "Audit logs must show source event, target account, operation, result, and readback."

**Answers:** 1 False; 2 True; 3 True; 4 False; 5 False; 6 True; 7 True; 8 False; 9 True; 10 True.

## 14. Principles to Remember

1. **Account disablement is an operation on a target account**, whereas identity is the cross-system governed subject.
2. **Disable, revoke entitlement, revoke session, and delete are different actions** with separate completion criteria.
3. **Leaver requires an authoritative source, effective timestamp, and version**; do not infer solely from email or Department.
4. **Complete inventory/correlation is a prerequisite** to avoid missing SaaS, local, or privileged accounts.
5. **IdP, SSO, and SCIM address different layers**; updating `active=false` does not automatically block all sessions/tokens at targets.
6. **A disabled account can preserve data and history per policy**, but must not retain unintended access paths.
7. **RBAC/ABAC, least privilege, SoD, and PAM** must be evaluated both during revocation and upon account reactivation.
8. **Service accounts / workload identities have their own owners and lifecycles**; avoid inadvertently cutting services still needed in operation.
9. **Idempotent retry, late-event protection, and target readback** prevent re-granting permissions from stale events.
10. **Declare completion only on verified evidence**, transparently surfacing open exceptions to reduce residual access.

Proper account disablement is the linchpin of **Account deprovisioning** in IAM under the **Joiner–Mover–Leaver** model. Combining trusted HR sources, IdP/SSO, SCIM, RBAC/ABAC permissions, auditing, and reconciliation enables organizations to revoke access on time, curb orphaned accounts, and reduce residual access.
