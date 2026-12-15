# Detecting Missing Accounts in IAM Account Reconciliation

## Learning Objectives

After this lesson, learners can:

1. Explain **missing accounts** in **account reconciliation**, distinguishing them from orphan accounts, disabled accounts, unlinked accounts, and missing permissions/groups.
2. Determine **expected/desired accounts** from HR sources, IAM policies, and Joiner–Mover–Leaver (JML) states rather than assuming everyone needs an account in every application.
3. Collect **observed/actual accounts** from IdP, directories, SaaS, internal apps, and SCIM/API targets with clear timestamps and scope.
4. Link identities and accounts using reliable IDs; handle email/name changes, duplicate accounts, multiple tenants, asynchronous provisioning, and incomplete inventory data.
5. Design detection, classification, verification, and remediation algorithms for missing accounts with guardrails against over-provisioning and duplicate account creation.
6. Build alerting, auditing, SLA, post-remediation reconciliation workflows, and quality metrics.
7. Explain differences between remediating missing accounts on Joiner, changing accounts on Mover, and intentionally having no account on Leaver.

## 1. What Is Account Reconciliation?

In **Identity and Access Management (IAM)**, **account reconciliation** is the process of collecting actual state from target systems, comparing it with the account/permission state the organization desires per policy, and identifying discrepancies requiring investigation or action.

For instance, employee Lan starts work and is approved to use the HR portal and task management system. IAM created an internal identity, yet checking the task management app finds no corresponding account. This **may** be a missing account; it could also be that the app has not synced yet, the account exists under another ID, or access is only provisioned upon first login.

**Detecting missing accounts** is the problem of answering:

> **Must an account exist for this identity in the target system at this time, yet no valid account satisfying that requirement is currently found?**

Answering accurately requires two independent sides:

- **Desired state:** which account is needed, in which tenant/system, for which identity, at what time, and under what conditions.
- **Actual state:** which account is currently observed at the target, in what status, mapped to which identity, and whether inventory data is reliable.

Merely inspecting an account inventory and counting "people without accounts" creates many false alerts if eligibility policies and JML states are ignored.

### 1.1. Commonly Confused Objects

| Concept | Signal | Meaning | Initial handling |
|---|---|---|---|
| **Missing account** | Policy requires an account, yet no valid account is seen in a trusted target inventory | Provisioning likely missed or failed | Verify source, mapping, timing, and target state |
| **Unlinked account** | Account exists at target but cannot be linked to desired identity | Missing or faulty account correlation | Investigate IDs and sources; do not create new account right away |
| **Orphan account** | Account at target has no valid linked identity/owner/need | Potential residual access or unmanaged account | Verify owner, evaluate disable/revoke per policy |
| **Disabled account** | Account exists yet is disabled | Not necessarily "missing" in existence; may lack usability | Compare against desired lifecycle/access state |
| **Missing entitlement** | Account exists yet lacks roles, groups, or permissions | Authorization discrepancy, not a missing account | Reconcile entitlements separately |
| **Pending account** | Provisioning request is queued or within sync window | May not be overdue yet | Track deadline, avoid creating duplicates |
| **Dormant account** | Account exists yet unused for a long time | Not necessarily wrong; may be used periodically | Verify business need and owner |
| **Unknown / incomplete snapshot** | Cannot retrieve complete inventory from app | Cannot conclude an account is missing | Fix collection and mark `UNKNOWN` |

An account disabled after Leaver may be retained for audit and retention. It must not be treated as "missing" and reactivated just because a historical HR record still appears.

### 1.2. "Not Found" Differs from "Definitely Does Not Exist"

Suppose an app API times out or the integration account can only read the first 100 users. A query failing to find Lan is **not reliable proof that Lan's account does not exist**.

To conclude, the system must verify inventory scope, pagination state, snapshot timestamp, connector permissions, queried tenant, and error handling. Some applications only allow searching by email or return delayed data, so cross-checking with IDs and provisioning evidence is needed.

## 2. Problem Scope and Data Sources

One identity may correspond to multiple accounts across applications, environments, or privilege tiers. Therefore, reconciliation should occur at the **`identity × target system × account purpose`** level rather than assuming an organization-wide one-to-one mapping.

| Component | Role in reconciliation | Example |
|---|---|---|
| **HRIS / contractor source** | Confirms HR relationship, subject type, effective dates | `personId`, active status, start date |
| **IAM / identity registry** | Manages identity ID, correlation, and lifecycle | `identityId`, `lifecycleState` |
| **IGA / policy engine** | Computes required accounts/roles, approvals, and exceptions | Birthright access, job-based entitlements |
| **IdP / directory** | Provides authentication accounts, groups, and actual status | Object ID, enabled/disabled, groups |
| **SCIM / provisioning connector** | Creates, updates, searches accounts, and syncs target data | `User.id`, `externalId`, `active` |
| **SaaS / internal apps** | Ultimate actual source of accounts and app permissions | Local account ID, app role |
| **PAM / cloud IAM** | Manages privileged accounts and specialized principals | Privileged account, service principal |
| **Audit / observability** | Records evidence, discrepancies, retries, and remediation progress | Correlation ID, readback status |

HR sources have authority over **whether a person has a valid employment relationship**, not necessarily over account IDs in each app. Conversely, the target application has authority on **whether the account actually exists and is usable there**.

### 2.1. Do Not Equate Desired State with Sent Requests

A system might record a `CREATE_USER` command sent successfully while the account still does not exist because the connector only accepts the request and processes asynchronously. **Desired state**, **provisioning request state**, and **observed state** must be stored separately.

```mermaid
flowchart LR
    HR["HRIS / HR source"]
    IAM["IAM / IGA<br/>policy + desired accounts"]
    JOB["Provisioning jobs<br/>requested / applied"]
    IDP["IdP / Directory"]
    APPS["SaaS / Apps / Cloud"]
    REC["Reconciliation<br/>actual snapshot + correlation"]
    AUD["Exception / Audit"]
    HR --> IAM
    IAM --> JOB
    JOB --> IDP
    JOB --> APPS
    IAM --> REC
    IDP -->|"Readback"| REC
    APPS -->|"Readback"| REC
    JOB -->|"Job evidence"| REC
    REC --> AUD
```

Comparing only data inside IAM against IAM's own `"provisioned"` flag can miss execution failures at the target. **Reconciliation must observe target systems**, not merely trust workflow status.

## 3. How to Decide Whether an Account "Must Exist"

Not everyone needs an account in every app. To compute **expected accounts**, policies must consider at least:

1. **Valid identity:** ID linked to the proper HR/sponsor source for the subject.
2. **Lifecycle state:** is the Joiner eligible, does the Mover have a fitting role, or has the Leaver lost access?
3. **Effective time:** is the account required immediately, or only when work starts?
4. **Identity type:** employee, contractor, partner, privileged account, or workload.
5. **Application need:** is the app part of birthright access, or is there a valid request/approval?
6. **Identity proofing:** has assurance reached the level required by policy to create/activate the account?
7. **Environment and tenant constraints:** correct legal entity, organization, project, production/test.
8. **Provisioning mode:** pre-provisioned, event-driven, or **JIT** upon sign-in?
9. **Time-bound exceptions:** deferred access, suspension, hold, or approved temporary grants.

### 3.1. Target State Matrix

| Context | Desired account | Reason |
|---|---|---|
| Joiner before start date, non-pre-provisioned app | **Not required immediately** | Effective milestone not reached |
| Eligible Joiner, approved birthright app | **Must exist** per SLA | Must be ready for work |
| Joiner missing mandatory proofing | **PENDING/HOLD** per policy | Do not activate access before assurance is met |
| Mover no longer working with app A | **Active account no longer allowed**, or deprovision per policy | Prevent privilege accumulation |
| Mover approved for app B | **Must exist** once effective and approved | New job requirement |
| Leaver past effective date | **No active-access account remaining** | Revoke access; disabled record may be kept |
| App uses JIT provisioning | **Need not exist prior to first sign-in** | Application design |
| Contractor with expired contract | **No active account** | Sponsor/validity expired |
| System experiencing inventory outage | **UNKNOWN** | Insufficient evidence to confirm discrepancy |

Specifically, distinguish **account existence** from **active account**. A policy may require retaining a disabled account for audit without permitting access.

### 3.2. Example Desired Account Record

The following schema is **only an illustrative internal data model**, not a SCIM standard:

```json
{
  "identityId": "IDN-2048",
  "sourcePersonId": "HR-4182",
  "targetSystem": "TASK_PORTAL",
  "targetTenant": "corporate-vn",
  "accountPurpose": "STANDARD_USER",
  "desiredExistence": "PRESENT",
  "desiredEnabled": true,
  "effectiveFrom": "2026-12-01T00:00:00+07:00",
  "requiredBy": "2026-12-01T09:00:00+07:00",
  "eligibilitySource": "birthright-task-portal",
  "policyVersion": "iam-reconcile-v3",
  "approvalId": null
}
```

In this example, `desiredExistence=PRESENT` represents the account creation target; `desiredEnabled=true` is the usability requirement. Both attributes should stay separate to catch "created yet disabled" cases.

## 4. Collecting Actual Accounts from Target Systems

Reconciliation must retrieve **actual state** per declared scope instead of inspecting only accounts previously provisioned by IAM.

Common methods:

- Call User list/search APIs of the IdP or application.
- Use SCIM `/Users` API if supported by the target system.
- Read account statuses and memberships via directory connectors.
- Cross-check account registries of apps lacking SCIM support.
- For legacy systems, use controlled data exports with clear timestamps and completeness verification.
- For cloud/PAM, use APIs listing principals, roles, and credentials within granted permission scopes.

### 4.1. A Snapshot Must Include Quality Metadata

Example inventory record:

```json
{
  "snapshotId": "SNAP-TASK-20261201-01",
  "targetSystem": "TASK_PORTAL",
  "targetTenant": "corporate-vn",
  "capturedAt": "2026-12-01T09:05:00+07:00",
  "coverage": {
    "paginationCompleted": true,
    "connectorAuthorized": true,
    "tenantVerified": true,
    "isComplete": true
  },
  "accounts": [
    {
      "targetAccountId": "APP-U-7781",
      "externalId": "IDN-2048",
      "userName": "lan@example.org",
      "active": true
    }
  ]
}
```

This is an illustrative schema. In practice, large inventories should be processed via paging/streams or staging stores rather than embedded wholesale in JSON.

If `isComplete=false`, **never auto-conclude mass missing accounts** solely from incomplete data. Generate an `INVENTORY_INCOMPLETE` event and fix the collector error.

### 4.2. Freshness and Latency

Evaluate:

- Was the snapshot taken **before or after** the account needed to be ready?
- Does the application have **eventual consistency** or sync delays?
- Does the connector have sufficient permissions to read all accounts in the proper tenant?
- Are snapshots or API responses cached?
- Was the final page of results loaded successfully?
- Did any filter accidentally exclude disabled, guest, or differently grouped accounts?

An incident where an API returns an empty result may be an **inventory failure**, not thousands of accounts vanishing simultaneously.

## 5. Identity–Account Correlation: The Most Error-Prone Step

Before flagging "missing," you must know which identity an actual account could belong to. Prioritize **stable, trusted-source** keys, e.g.:

| Key | Role | Reliability and notes |
|---|---|---|
| `identityId` | Internal governance key | Trusted only when target mapping is validly established |
| `sourcePersonId` | HR/contract key | Used to link identity sources; not the target account ID by default |
| `targetAccountId` | User ID at app/SCIM server | Preferred for querying known account status |
| `externalId` (SCIM) | ID set by provisioning client | Meaningful only when connector guarantees proper write logic and uniqueness scope |
| `idpObjectId` | ID inside IdP | Do not infer IDs of other apps from it |
| `userName` or `email` | Login/display attribute | Can change, be reused, or collide; should not be the sole correlation key |
| `tenantId`/`realm` | System scope | Must combine with account ID to avoid tenant mix-ups |

### 5.1. Correlation States

Distinguish:

1. **MATCHED:** evidence shows an actual account maps to the right identity and purpose.
2. **NO_MATCH:** no valid account seen in a reliable snapshot.
3. **AMBIGUOUS:** multiple candidates or inconsistent data; undecided.
4. **UNTRUSTED_MATCH:** only name/email matched; insufficient evidence to merge.
5. **UNOBSERVABLE:** cannot verify due to collector/API error or insufficient permissions.

Only in **`NO_MATCH` after all conditions are met** should a missing account conclusion be formed. With `AMBIGUOUS`, creating a new account immediately risks spawning duplicates and mixing up another person's data.

### 5.2. Example of Email Collision After Rehire

Employee An left last year; the app retained the disabled account for data preservation. This year An returns with the same email, and HR issues a new contract. Before creating a new account, IAM must:

- Determine whether it is the same identity per organizational policy.
- Inspect the old account's state and why it was disabled.
- Check roles, owned data, old sessions/tokens, and retention.
- Verify Joiner/rehire eligibility and required proofing.
- Compute new permissions per current policy instead of re-enabling the account with all old permissions.

An email lookup can surface candidates, **never replace verified correlation decisions**.

## 6. Missing Account Detection Algorithm

The set problem can be written simply:

```text
ExpectedAccountKeys = accounts that must exist, are eligible, and are due
ObservedAccountKeys = inventoried accounts with trusted matches
MissingCandidates = ExpectedAccountKeys - ObservedAccountKeys
```

In practice, however, disabled accounts, accounts not yet due, ambiguous mappings, and incomplete snapshots must be handled. Build a **discrepancy classifier**, not merely set subtraction.

### 6.1. Decision Table

| Desired state | Actual state | Snapshot | Result |
|---|---|---|---|
| Account not required | Not seen | Complete | No issue |
| Account required, due | No match seen | Complete and reliable mapping | **MISSING_ACCOUNT_CANDIDATE** |
| Account required, due | Right account exists, properly active | Complete | **IN_SYNC** |
| Account required, due | Exists yet disabled | Complete | **ACCOUNT_STATE_MISMATCH** |
| Account required, due | Account exists yet unlinked | Complete | **UNLINKED_ACCOUNT_REVIEW** |
| Account required, due | Multiple suspect accounts | Complete | **AMBIGUOUS_CORRELATION** |
| Account required yet SLA not reached | Not seen yet | Complete | **PROVISIONING_PENDING** |
| Account required | Not seen | Incomplete/expired | **INVENTORY_UNKNOWN** |
| Leaver effective | Active account | Complete | **RESIDUAL_ACTIVE_ACCOUNT** |
| Leaver effective | Disabled account retained | Complete | Per retention policy, usually not missing |

**MISSING_ACCOUNT_CANDIDATE** is a signal requiring re-verification, not an immediate command to create a user.

### 6.2. Safe Reconciliation Pseudocode

```text
function reconcileAccount(identity, target, now):
    source = loadVerifiedLifecycleSource(identity)
    desired = computeDesiredAccount(identity, target, source, now)

    if desired.status == HOLD_OR_NOT_APPLICABLE:
        return recordNoMissingAlert(desired.reason)

    snapshot = readTargetAccountInventory(target)
    if not snapshot.complete or snapshot.stale or snapshot.wrongTenant:
        return openCollectorException("INVENTORY_UNKNOWN")

    matches = correlateWithVerifiedKeys(
        identity,
        target,
        snapshot.accounts
    )

    if matches.status == AMBIGUOUS:
        return openReviewCase("AMBIGUOUS_CORRELATION")

    if matches.status == UNTRUSTED_ONLY:
        return openReviewCase("UNLINKED_ACCOUNT_REVIEW")

    if matches.status == MATCHED:
        return compareEnabledStateAndEntitlements(
            desired, matches.account
        )

    if now < desired.requiredBy:
        return recordPending("PROVISIONING_PENDING")

    if provisioningJobIsStillProcessing(identity, target):
        return recordPendingWithDeadline("PROVISIONING_IN_PROGRESS")

    if not lifecycleVersionStillCurrent(identity, source.version):
        return retryWithLatestSource()

    candidate = recordMissingAccountCandidate(
        identity, target, desired, snapshot
    )
    return routeToSafeVerificationAndRemediation(candidate)
```

This is illustrative pseudocode. Real implementations require transactions/optimistic locking, API limits, event ordering, multiple valid accounts per identity, and race-condition prevention. **Never use "empty API result" as a basis to bulk-create accounts without knowing whether the API returned complete data.**

### 6.3. Separating Existence State from Usability

An account can be:

- **Exists = true, active = false:** record exists, but login is locked.
- **Exists = true, active = true, permission = missing:** account is ready, but group/role permissions are missing.
- **Exists = true, active = true, login blocked:** MFA/conditional access policy or contract status denies access.
- **Exists = false:** account not found within a reliable observation scope.
- **Exists = unknown:** no inventory evidence available.

Only the fourth case is a **missing account in terms of existence**, and only when desired state actually requires it. The other cases require separate account-state, entitlement, or authentication remediation workflows.

## 7. How Does SCIM Support Inspection?

**SCIM 2.0 (System for Cross-domain Identity Management)** can provide user/group management APIs from IdP/IAM to applications. In SCIM:

- `User.id` is the ID assigned by the service provider within the target scope.
- `externalId` is the value supplied by the provisioning client to aid correlation.
- `userName` is the user identifier at the service provider, which should not be assumed immutable.
- `active` reflects the active status per the service provider's semantics.

Example account lookup if target ID is already known:

```http
GET /scim/v2/Users/{targetUserId}
Authorization: Bearer <redacted>
Accept: application/scim+json
```

If the connector supports filtering, you can search via a reliably assigned `externalId`:

```http
GET /scim/v2/Users?filter=externalId%20eq%20%22IDN-2048%22
Authorization: Bearer <redacted>
Accept: application/scim+json
```

The query part is URL-encoded for illustration. A SCIM server may restrict filter capabilities, searchable attributes, or tenant scope. Zero results, 404, 403, and timeouts must be handled **differently**:

| Response | Possible interpretation | Action |
|---|---|---|
| `200` and one mapped user found | Account exists | Inspect status/entitlements |
| `200` and `totalResults=0` on a reliable query | Potentially no match | Check query type, tenant, and sync data |
| `404` for a known target ID | Account may no longer exist at target or ID is wrong | Check timing, mapping, inventory source |
| `401/403` | Connector lacks authentication/access rights | Do not conclude account is missing |
| `429` | Rate limited | Backoff, controlled retry |
| `5xx`, timeout | Service/connection failure | Mark `UNKNOWN`, retry/alert |
| Multiple results or correlation collision | Unclear which account is right | Manual review, block duplicate creation |

### 7.1. SCIM `active=false` Is Not a Missing Account

A `User` with `active=false` is still an existing resource. If the identity is a Leaver, this may be the desired outcome. If a Joiner is approved for an active account, classify it as **`ACCOUNT_DISABLED_UNEXPECTEDLY`**; do not create a new account simply because the user cannot sign in.

### 7.2. SCIM Groups and Application Permissions Are Also Separate Layers

Even when a `User` exists, the application may lack `Group` memberships, app-local roles, or entitlements. That is **missing access/entitlement**, not necessarily a missing account. Some apps manage access via SCIM groups; others receive roles via SSO tokens or separate APIs.

Key distinctions:

```text
Account existence   → Does the User resource exist?
Account activation  → Is the User allowed to authenticate?
Group membership    → Which groups does the User belong to?
Entitlement         → Which actions does the App actually permit?
Session/token       → Are issued access paths still valid?
```

Each layer has its own policy and evidence; account reconciliation must not claim full authorization verification when only checking `User`.

## 8. Missing Accounts in Joiner–Mover–Leaver

### 8.1. Joiner: Typical Scenario

A new hire has a valid identity and is eligible for baseline apps, yet the provisioning connector fails. Past SLA, a reliable target snapshot lacks the account.

Handling workflow:

1. Check HR source and identity proofing per policy.
2. Determine whether the target app is birthright or approved access.
3. Verify the deadline by which the account must be ready.
4. Search for accounts via trusted IDs; if a candidate account exists, review the mapping.
5. Inspect failed, pending, or duplicated provisioning jobs.
6. If truly missing and still eligible, trigger **controlled re-provisioning**.
7. Read back the account at the app, verify active status/roles per policy.
8. Log audit and alert if incomplete.

**Do not grant elevated privileges just to compensate for an uncreated account.** Remediation still requires least privilege and valid approvals.

### 8.2. Mover: May Need a New Account in Another Application

When Lan transfers from Sales to Finance, CRM access may need removal while an account in the financial app is granted.

If the Finance app lacks an account after the approved Mover effective time, that may be a **missing account** at the new target. Meanwhile, the old CRM account remaining active is **residual access**, not a missing account. Both discrepancies can coexist simultaneously.

```text
Desired post-Mover (illustrative):
  CRM/Sales: no active access remaining
  Finance App: active account per approved role
  HR Portal: account remains active

Actual:
  CRM/Sales: account still active             → RESIDUAL_ACCESS
  Finance App: no account yet                 → MISSING_ACCOUNT_CANDIDATE
  HR Portal: active account, valid mapping    → IN_SYNC
```

Do not handle department transfers by copying all Sales groups to Finance. Recompute desired accounts/roles and revoke old permissions.

### 8.3. Leaver: Absence Is Right, Active Is Wrong

When an employee leaves, policy typically requires no active accounts remain. If an app returns 0 accounts because it was deleted on schedule, that is **not a missing account needing recreation**. If the app retains a disabled account for data preservation, that may be right.

Conversely, an account remaining active after the Leaver cutoff is a serious anomaly. Remediation must prioritize **revoking access**, not "restoring desired data" from an earlier state.

Prevent old Joiner/Mover events from being replayed after Leaver and automatically reactivating or re-creating revoked accounts.

### 8.4. Rehire and Old Accounts

For rehires, IAM may choose to reuse a disabled account or create a new one depending on policy, app capability, and retention needs. Before deciding:

- Verify person–identity correlation, the new contract, and proofing.
- Inspect the old account, prior permissions, and data to preserve.
- Revoke old sessions/tokens and control how reactivation occurs.
- Compute desired access from current policy; **do not auto-restore all old roles**.

If correlation is unclear, do not treat it as a "missing account" to spawn duplicate users.

## 9. JIT Provisioning and Valid Exceptions

Some applications create an account only upon the user's first successful sign-in (**Just-in-Time / JIT provisioning**). In that case, **not seeing an account before first login** may be right by design.

Thus, expected state should carry a `provisioningMode` attribute:

| Mode | Meaning | How to evaluate missing account |
|---|---|---|
| `PREPROVISIONED` | Account must be ready prior to start time | Can alert when overdue |
| `EVENT_DRIVEN` | Account provisioned by Joiner/Mover/approval event | Reconcile after event and SLA |
| `JIT_ON_FIRST_LOGIN` | Account created on first login | Do not flag missing solely for not having logged in yet |
| `MANUAL_APPROVAL` | Human approval required prior to creation | Required only once approval is valid |
| `NOT_APPLICABLE` | Identity does not need this app | Do not create expectation |
| `RETAIN_DISABLED` | Keep locked account for audit/retention | Do not treat disabled as missing |

Another issue is an **app allowing accounts with IdP-assigned roles**, yet lacking an inventory API prior to JIT. In such cases, reconciliation can check **eligibility/assignment** instead of asserting account existence. Observation limitations must be clearly reported.

## 10. Safe Detection, Verification, and Remediation

A workflow can be structured as:

```mermaid
flowchart TD
    A["Compute desired account from HR, IAM, policy"]
    B{"Identity eligible<br/>and due?"}
    C["Read actual inventory from target"]
    D{"Snapshot complete,<br/>right tenant, and fresh?"}
    E["Identity-account correlation"]
    F{"Trusted account<br/>match found?"}
    G["Compare active status, permissions"]
    H["Check pending jobs, SLA,<br/>latest source version"]
    I{"Confirmed truly missing?"}
    J["MISSING_ACCOUNT_CANDIDATE"]
    K["Review or reprovision<br/>under controlled policy"]
    L["Readback + audit + close exception"]
    X["Do not report missing / wait for eligibility"]
    Y["Collector incident / UNKNOWN"]
    Z["Manual correlation review"]
    A --> B
    B -->|"No"| X
    B -->|"Yes"| C
    C --> D
    D -->|"No"| Y
    D -->|"Yes"| E
    E --> F
    F -->|"Yes"| G
    G --> L
    F -->|"Ambiguous"| Z
    F -->|"No"| H
    H --> I
    I -->|"Not yet"| X
    I -->|"Yes"| J
    J --> K
    K --> L
```

**Not every missing-account candidate should be automatically created.** Auto-remediation policies must check:

1. Is the account still needed and properly approved at this time?
2. Are target system and tenant correct?
3. Is an old account ID soft-deleted or retained?
4. Are there unlinked accounts or colliding usernames/emails?
5. Is a previous provisioning request still in progress?
6. Does the connector have sufficient rights and can creation be safely rolled back?
7. Upon creation, will groups/roles exceeding policy be assigned?
8. Are there bulk-creation limits and alerts on sudden spikes?

### 10.1. Pre-Reprovision Checkpoints

A common mistake: a search API times out returning an empty list, and the system auto-creates hundreds of duplicate accounts. To prevent this, allow **reprovision** only when:

- The snapshot or query is verified reliable.
- Target ID and correlation are verified unambiguous.
- Desired state has not changed to Mover/Leaver/suspension.
- No account creation job is already running.
- Newly created access scope complies with policy and approvals if needed.
- An idempotency key or pre/post-write existence check is present.
- Rate/volume limits and a kill switch exist for faulty batches.

### 10.2. Discrepancy Handling States

| Internal status | Meaning |
|---|---|
| `DETECTED` | Initial discrepancy spotted |
| `VERIFYING` | Checking source data, inventory, correlation, and jobs |
| `WAITING_FOR_CONSISTENCY` | Within allowed sync window |
| `CORRELATION_REVIEW` | Mapping ambiguous or only untrusted matches exist |
| `CONFIRMED_MISSING` | Sufficient evidence account should exist yet does not |
| `REMEDIATION_REQUESTED` | Action requested |
| `REMEDIATION_APPLIED` | API/connector reported operation executed |
| `VERIFIED` | Readback confirms account and desired state |
| `EXCEPTION_OPEN` | Cannot fix yet; has owner and SLA |
| `CLOSED_NOT_APPLICABLE` | Concluded account need not be created per policy |

This is a **reference workflow model**, not standard SCIM statuses.

## 11. Retries and Out-of-Order Events

In multi-system integrations, a timeout error does not prove the request was not processed. If IAM calls create user again after a timeout without checking existence, the application may spawn a duplicate account.

### 11.1. Idempotency at the Identity–Target Level

Store a logical key composed of:

```text
(identityId, targetSystemId, targetTenantId, accountPurpose)
```

Combine `sourceEventId`, `sourceVersion`, `desiredStateVersion`, `provisioningJobId`, and `targetAccountId` to govern retries. If one identity can hold multiple accounts of the same purpose per policy, extend the logical key with a governed account slot/environment.

### 11.2. Reprovision Handling Pseudocode

```text
function remediateConfirmedMissing(caseId):
    case = loadCase(caseId)
    latest = loadCurrentDesiredState(case.identityId, case.target)

    if latest.version != case.desiredStateVersion:
        return REEVALUATE_FROM_NEW_STATE

    if latest.existence != PRESENT or not latest.eligibleNow:
        return CLOSE_AS_NOT_APPLICABLE

    if hasActiveProvisioningJob(case.accountKey):
        return WAIT_FOR_EXISTING_JOB

    target = fetchAccountStateWithVerifiedMapping(case)
    if target.status == FOUND:
        return reconcileStateAndCloseIfCorrect(target)

    if target.status in [UNKNOWN, AMBIGUOUS, UNTRUSTED]:
        return REQUIRE_REVIEW

    job = createProvisioningJobIdempotently(
        case.accountKey, latest.policyVersion
    )
    executeProvisioning(job)
    return waitAndReadBackTarget(job)
```

Pseudocode only illustrates the idea. Real implementations require transactions or locks, late-event handling rules, and connector privilege controls. **Never automatically treat a missing account as a reason to reactivate a Leaver identity.**

### 11.3. Eventual Consistency Windows

Suppose the system creates an account via SCIM at 09:00, yet the User list updates in the read API at 09:03. If reconciliation runs at 09:01, reporting "missing" is premature.

Define a **per-system grace period**, such as a few minutes if backed by SLA, rather than using one hardcoded wait time for all apps. After the allowed window, re-reconcile using direct queries and appropriate inventory.

Grace periods help avoid false positives, yet must not be used to delay **revoking accounts still active after Leaver**, which carries a different risk.

## 12. Auditing, Ticketing, and Privacy

To investigate a missing account, logs must answer: which identity, which target, which desired policy, which actual snapshot, which IDs drove correlation, where the error occurred, and what the conclusion was.

Illustrative audit event example:

```json
{
  "reconciliationCaseId": "REC-2026-3182",
  "detectedAt": "2026-12-01T09:07:00+07:00",
  "identityId": "IDN-2048",
  "targetSystem": "TASK_PORTAL",
  "targetTenant": "corporate-vn",
  "accountPurpose": "STANDARD_USER",
  "desiredAccountState": "PRESENT_ACTIVE",
  "desiredStateVersion": 18,
  "policyVersion": "iam-reconcile-v3",
  "snapshotId": "SNAP-TASK-20261201-01",
  "snapshotComplete": true,
  "correlationState": "NO_MATCH",
  "provisioningState": "FAILED",
  "classification": "CONFIRMED_MISSING",
  "ownerTeam": "IAM-PROVISIONING",
  "resolutionState": "REMEDIATION_REQUESTED"
}
```

Notes:

- Do not log passwords, access tokens, private keys, or unnecessary personal data.
- Protect identity/account lists and inventory evidence with role-based access control.
- Record timestamps and source versions; do not silently alter history when new policies are applied.
- If using SaaS user exports, apply retention and inventory deletion policies per regulations.
- A remediation action is marked **`VERIFIED`** only when valid state is read back at the target.

### 12.1. What Fields Should Automated Tickets Contain?

| Field | Why needed |
|---|---|
| Verified identity and HR source ID | Ensures fixing the right person |
| Target system/tenant and account purpose | Prevents creating accounts in the wrong system |
| Discrepancy type | Missing, unlinked, disabled, permission mismatch, or unknown |
| Policy/approval and effective date | Proves why the account must exist |
| Snapshot ID/time/quality | Proves actual data is reliable |
| Provisioning job or connector error | Traces root cause |
| Owner, severity, deadline | Accountability and remediation priority |
| Action taken and readback result | Confirms completion or remaining exception |

Avoid placing identity verification screenshots, detailed HR profiles, or token logs broadly into tickets unless strictly necessary.

## 13. Root Cause Analysis and Prevention

| Root cause | Symptom | Preventive measure |
|---|---|---|
| **Joiner event never reached IAM** | HR active yet desired provisioning never emitted | Sync sources, detect missing events, HR → IAM reconciliation |
| **Wrong identity–account mapping** | Account exists yet reported missing | Stable IDs, evidence-backed mappings, manual review |
| **SCIM/API failure** | Job failed, app lacks user | Idempotent retries, alerts, connector inspection |
| **Reduced connector permissions** | API returns incomplete users or 403 | Check permissions, distinguish `UNKNOWN` from `NO_MATCH` |
| **Wrong tenant/legal entity** | Searched tenant A while account is in B | Normalize target IDs and scope |
| **Async delay** | Read too soon after creation | Per-target SLA/grace period, readback |
| **Duplicate username/email** | Create conflicted or mis-linked | Check identity mapping and conflict resolution |
| **Account manually deleted** | IAM expects it, app suddenly loses it | Audit app-local changes, re-provision per verified policy |
| **JIT account not yet created** | No first login yet | `JIT_ON_FIRST_LOGIN` policy, avoid false alerts |
| **Dropped Mover event** | New app lacks account, old app stays active | Two-way JML reconciliation |
| **Wrong birthright policy** | Expects account for ineligible user | Review role/identity type, effective-date rules |
| **Out-of-order old/new Leaver events** | Locked account suddenly recreated | Version guard and lifecycle re-check before writes |

### 13.1. Do Not Use Auto-Remediation as an "Infinite Fix Loop"

If a flawed policy requires an account for a departed employee, a system may continuously recreate the account that deprovisioning just deleted. Set **guardrails**:

- Any create/re-enable command checks the latest lifecycle state.
- Account creation policies and Leaver policies must align by precedence.
- Detect anomalous discrepancy spikes to halt batch auto-remediation.
- Require owner approvals for broad group/app assignment policy changes.
- Every exception must be time-bound, never forgotten.

## 14. Reconciliation Quality Metrics

| Metric | Meaning |
|---|---|
| **Missing account candidate count** | Suspected cases detected before verification |
| **Confirmed missing account count** | Cases after ruling out snapshot/correlation errors |
| **False-positive rate** | Percentage of candidates turning out not to be genuinely missing |
| **Inventory completeness coverage** | Percentage of targets with right-tenant, complete, fresh snapshots |
| **Account correlation coverage** | Percentage of accounts with reliable identity mapping |
| **Time to detect missing account** | From when account should exist to detection |
| **Time to remediate and verify** | From confirming missing to readback reaching desired state |
| **Provisioning failure rate** | Percentage of account creation requests failing by system |
| **Duplicate-account incident count** | Duplicate accounts caused by faulty re-creation |
| **Residual access after Mover/Leaver** | Accounts remaining active contrary to policy |
| **Reconciliation exception age** | Time cases remain unresolved |
| **Rehire conflict rate** | Cases where old accounts/new identities cause ambiguity |

To compare across targets, disclose **denominator, SLA, cadence, provisioning type (JIT/batch/event), inventory level, and `VERIFIED` criteria**.

Do not optimize for "creating as many accounts as possible." The goal is **the right account, for the right person, in the right app, at the right time, with the right permissions**.

## 15. Practice Scenario: Account Reported Missing Yet Actually Exists

**Context:** Employee Binh starts work at 09:00. IAM created the IdP account and sent SCIM provisioning to the task management app. At 09:03, reconciliation runs and reports Binh's account missing because querying email `binh@example.org` returned 0 results. An IT staffer plans to click "Create User" manually immediately.

Upon investigation, the IAM team discovers:

- The SCIM create at 09:01 was accepted by the app and returned `id=APP-2841`.
- The login username in the app is `binh.nguyen@example.org`, differing from the queried email address.
- The list-users API updates asynchronously with a lag of a few minutes.
- The connector stored `externalId=IDN-2048`, yet reconciliation searched only by email.
- Employee Binh belongs to a group needing app access after 09:00, and approval is valid.

### 15.1. Questions

1. Why is failing to find the account by email insufficient to conclude it is missing?
2. Which keys should be used to accurately find the provisioned user?
3. How should the system classify the event at 09:03?
4. If creating the user a second time is attempted, what risks arise?
5. When can the account be marked ready?
6. If HR subsequently announces Binh is no longer joining, how must the workflow change?

### 15.2. Suggested Solutions

**Step 1 – Do not create an account immediately.** Email search results are unreliable because email may differ from `userName`, while the create command already returned a target ID.

**Step 2 – Query by trusted IDs and mappings.** Use `APP-2841`, `externalId=IDN-2048`, and the right tenant; verify the actual account, active status, and roles.

**Step 3 – Check the sync window.** At 09:03, if the app has eventual consistency within SLA, classify as `PROVISIONING_PENDING` or `WAITING_FOR_CONSISTENCY`, do not conclude missing.

**Step 4 – Prevent duplicates.** Reprovisioning without idempotency can create duplicate users or conflicts, scrambling data and permissions. Check existing creation jobs and target IDs before calling again.

**Step 5 – Readback.** Once the target API confirms the account matches the right identity, status, and permissions per policy, mark `VERIFIED`. If the account is right yet lacks roles, route to entitlement discrepancy.

**Step 6 – Latest JML takes precedence.** If HR cancels Joiner or emits an effective Leaver, desired state must be recomputed. Do not continue creating/re-enabling; IAM must block access and revoke provisioned accounts/permissions per policy.

### 15.3. True/False Exercise

1. "Every active user in HR needs an account in every enterprise application."
2. "An incomplete snapshot is insufficient to assert an account does not exist."
3. "An existing yet disabled account must always be classified as a missing account."
4. "SCIM `User.id` and internal `identityId` must be identical."
5. "Email can serve as a search clue but should not be the sole correlation key."
6. "Accounts using JIT do not necessarily exist before first sign-in."
7. "After a user creation timeout, retry creation immediately without checking prior state."
8. "Mover can generate a missing account in a new app and residual access in an old app simultaneously."
9. "If an effective Leaver's account no longer exists, it must be recreated for reconciliation."
10. "Readback results from the target app matter more than the connector simply reporting the request was sent."
11. "A duplicate/ambiguous account candidate should be reviewed rather than immediately creating a new account."
12. "False-positive metrics help detect correlation bugs or sync delays."

**Answers:** 1 False; 2 True; 3 False; 4 False; 5 True; 6 True; 7 False; 8 True; 9 False; 10 True; 11 True; 12 True.

## 16. Key Principles to Remember

1. **A missing account is a discrepancy between when an account must exist and actual target state**, not simply a query returning zero results.
2. **Distinguish missing, unlinked, orphan, disabled, missing entitlement, and inventory unknown** to select the right remediation.
3. **Desired state must come from authoritative sources, JML, proofing, policies, approvals, and effective dates.**
4. **Read actual state directly from target systems**, verifying completeness, tenant, freshness, connector permissions, and pagination.
5. **Correlation uses stable IDs and evidence**, not solely names or emails.
6. **Sync windows, JIT, and running jobs are normal conditions** to check before concluding missing.
7. **Remediate via controlled, idempotent, properly scoped provisioning**, without auto-creating duplicates or activating Leavers.
8. **Check both missing and excess sides on Mover/Leaver**, as a needed account in a new app may be missing while the old account still holds access.
9. **Readback, auditing, and exception tracking are closure prerequisites**; API success does not equal verified state.
10. **The goal is the right account, right person, right target, right time, right permissions**—not creating the most accounts.

Detecting missing accounts is a crucial link in IAM **Account reconciliation**. Connecting HRIS, identity registries, IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing into a verifiable desired-versus-actual model enables organizations to fix provisioning failures without over-provisioning, reduce duplicate accounts, and curb **residual access** across the Joiner–Mover–Leaver lifecycle.
