# Account disable

## 1. Objectives and scope

In the account lifecycle, **account disable** is the operation of transitioning an account to a state where it is no longer permitted to access the system. The account typically remains present to preserve links to business data, change history, ownership, and audit evidence.

The core takeaway of this lesson is: **changing account status in one place is not sufficient proof that every access path has been blocked**. A person may still hold an active application login session, access token, refresh token, API key, or long-lived connection. Disabling effectiveness depends on how each component checks status and revokes use of those artifacts.

After this lesson, learners will be able to:

- Distinguish disabling from temporary login lock, account deletion, and permission removal.
- Design a disable flow covering new sign-ins, existing sessions, tokens, and accounts on target systems.
- Handle scenarios of employee offboarding, suspected account compromise, and ownership changes.
- Measure when access is genuinely blocked, record exceptions, and verify outcomes.
- Re-enable an account through a controlled process without accidentally restoring old permissions or sessions.

This lesson sits within IAM fundamentals: disabling must coordinate with authentication, session management, SSO, OAuth/OIDC, authorization, and auditing. The content focuses on user accounts; notes on workload identities address only related dependencies when disabling those accounts.

## 2. What does disabling change?

### 2.1. Account existence does not equal access permission

An account record may still retain identifiers, display name, groups, roles, and data links after being disabled. Account status must participate in access decisions so retained attributes do not remain active permissions.

Simple mental model:

```text
Permit access when:
    identity and credentials are valid
    AND account status permits access
    AND session or token is still accepted
    AND policy permits the action on the resource
```

This is a conceptual model, not a requirement that every system query the account database on every request. Systems may use distributed status data or equivalent revocation mechanisms, provided latency bounds are clear and no access path is missed.

RBAC answers which roles an account holds; ABAC can evaluate status, unit, device, or other conditions. Regardless of model, a `DISABLED` status must result in denial across access paths within the disable scope. Having an `admin` role remaining in the data store must not override this condition.

### 2.2. Distinguishing closely related operations

Exact terminology varies across products. When integrating, inspect actual behavior rather than inferring from UI button labels.

| Operation | Primary purpose | Key point to remember |
|---|---|---|
| Account disable | Halt ability to use an account per administrative or policy decision | May retain records, data, and history; must also handle existing access |
| Lock due to failed logins | Curb password guessing or handle anomalous auth signals | May auto-expire; usually does not replace the disable workflow |
| Remove group or role | Revoke a set of permissions | Account may still sign in and use permissions from another source |
| Revoke session or token | Terminate one or more access artifacts | If the account remains active, the user can re-authenticate to get new ones |
| Account deletion | Remove records per data lifecycle policy | Does not prove tokens, target accounts, or access keys are invalidated |
| Archive account | Retain data for lookup or retention | Must separately specify whether the account is still allowed to access |

For example: a 15-minute login lock after repeated wrong passwords is not appropriate for handling an employee departure. Changing a password is also not equivalent to disabling: existing sessions, tokens, or other authentication methods may keep working depending on design.

## 3. Scenarios requiring account disable

### 3.1. Offboarding or contract termination

Accounts are disabled at the effective time confirmed by HR workflows and authorized decision-makers. Systems must distinguish request receipt time, scheduled time, and when access blocking must begin.

Someone leaving at 17:00 is not satisfied by a sync worker running the next morning. Conversely, with an approved future departure date, disabling immediately upon receiving the event may prevent them from finishing authorized work.

### 3.2. Suspected account compromise

Organizations may need emergency disabling to block new sign-ins, revoke sessions, and limit damage. Handling scope must include potentially exposed access artifacts along with preserving evidence for investigation.

Revoking only one observed session is insufficient if an attacker holds a refresh token or API key. After containing access, responders continue determining what data was accessed, what permissions were altered, and which credentials require replacement.

### 3.3. Accounts no longer needed

Expired contractor accounts, finished test accounts, or ownerless accounts are candidates for disabling. Decisions must rely on confirmed owner, expiration, and policy; an old login timestamp does not fully reflect whether an account is being used via API or background jobs.

Team transfers or role changes typically call for permission adjustments. Only disable the entire account when business decisions or security requirements genuinely call for stopping all access for that account.

## 4. Access layers that must be handled

Suppose a user has an account at an identity provider, signs in via SSO to an internal portal, holds a separate session in a SaaS app, and uses an API key for an automation tool. Disabling the account at the identity provider only directly affects decisions controlled by that system.

```mermaid
flowchart TD
    A[Authorized disable decision] --> B[Central account state]
    B --> C[Block authentication and new session issuance]
    B --> D[Revoke sessions and refresh artifacts]
    B --> E[Sync account on target applications]
    B --> F[Block API paths and privileged access]
    D --> G[Enforce at applications and resource servers]
    E --> G
    F --> G
    C --> H[Verify and store evidence]
    G --> H
```

The diagram shows responsibilities requiring coordination. Specific execution order can run in parallel, but final outcomes must be confirmed for each system.

| Layer | Outcome to achieve | What not to assume |
|---|---|---|
| Identity store or IdP | Reject authentication and new grants for disabled accounts | Changes at the IdP automatically close every app session |
| IdP session | Stop using the IdP session for further SSO within required scope | App sessions end immediately when the IdP session is deleted |
| Application session | Existing sessions can no longer perform protected actions | Browser cookie disappearance is the only proof needed |
| Refresh tokens and related grants | Prevent obtaining new tokens via revoked paths | Blocking password login simultaneously blocks all refresh flows |
| Access tokens | Resource servers reject within committed blocking SLA | A valid signature proves the account is currently active |
| Target system account | Disabled or blocked by equivalent controls | SSO is the target system's only login path |
| API keys, PATs, SSH keys, personal certs | No longer open access within revocation scope | All key types are managed by the IdP |
| VPN, PAM, long-lived connections | Block new connections and handle existing ones | Blocking new logins automatically terminates open connections |

This checklist must be tailored to the actual architecture. Not every system has all of these access artifact types.

### 4.1. SSO does not remove application session management duties

An application may authenticate users via an IdP and then create its own multi-hour session. If the app does not receive revocation notices, does not re-check status, and has no session termination mechanism, the user can still operate using the created session.

Additionally, target applications may allow login with local passwords, recovery codes, or other methods. Workflows must identify these paths and ensure they also obey the disable decision. Disabling an SSO link alone may leave a local account usable.

### 4.2. OAuth/OIDC: stopping new issuance and stopping current use are distinct

With OAuth/OIDC, inspect the behavior of the authorization server and resource servers regarding:

1. New authentication or token issuance requests after the disable timestamp.
2. Previously issued refresh tokens, including related token families per the system's token-management model.
3. Issued access tokens that have not yet expired.
4. Application sessions created from earlier sign-ins.

An ID token describes an authentication event at a point in time; do not use it instead of an access token to call APIs, nor treat it as continuous proof that the account remains active.

For JWT access tokens where resource servers only check signature and expiration, account changes at the IdP may go unobserved until the token expires. Systems need additional mechanisms if that window exceeds business requirements: status checks, security version checks, revocation lists, or another suitable approach.

Opaque tokens paired with introspection can support centralized validity checks, but only help here when results reflect disabled status and caches do not retain allow responses too long. Token format alone does not guarantee instant revocation.

### 4.3. Retained permissions vs. effective permissions

Sometimes organizations retain group or role data for investigation or reconciliation. This is only safe when every access path enforces account status. An application ignoring status could keep interpreting old groups as access permissions.

Removing groups is an added layer, not a substitute for blocking the account and handling sessions. For privileged or no-longer-needed permissions, revoke them per policy rather than relying solely on retained state.

## 5. Minimal state and data model

Separate **account access-permission state** from **disable workflow progress**. Using a single field for both can cause an "in-progress" state to be misinterpreted as still permitting access.

Illustrative internal data example:

```json
{
  "accountId": "usr-7f42",
  "accessState": "DISABLED",
  "disabledAt": "2026-11-26T10:00:00+07:00",
  "reasonCode": "EMPLOYMENT_ENDED",
  "requestId": "offboard-4821",
  "securityVersion": 18,
  "propagationState": "IN_PROGRESS"
}
```

This is an illustrative model, not a mandatory format or contract of a specific IAM product.

- `accountId` is a stable identifier; email should not serve as the sole correlation key because emails can change or be reassigned.
- `accessState` determines whether the account may continue accessing.
- `disabledAt`, `reasonCode`, `requestId` link the decision to timestamp, reason, and processing record.
- `securityVersion` is one way to model validity generations; it only works if enforcement components actually check and reject older versions.
- `propagationState` describes progress across dependent systems, without turning partial results into complete.

Workflow progress can be managed using states like:

```text
REQUESTED -> CENTRAL_BLOCK_APPLIED -> PROPAGATING -> VERIFIED
                                  -> ACTION_REQUIRED
```

`ACTION_REQUIRED` means a component has not been blocked yet or lacks confirmation evidence. It is not a reason to automatically reopen the central account. Per-target results must be stored separately to know exactly which targets are failing.

## 6. Controlled disable procedure

### Step 1: Confirm the right account, authority, and time

The request must specify account ID, initiating person or system, reason, effective time, and authorized decision-maker. For HR events, cross-check HR IDs with IAM IDs to avoid disabling the wrong person with a similar name.

Permission to invoke account disable must follow least privilege. Support agents should not implicitly be allowed to disable any administrator; automated services also need specific target scopes and actions. Emergency procedures may let on-call security personnel act immediately under defined authority, accompanied by records and post-review.

### Step 2: Identify access paths and dependencies

From the application catalog, provisioning data, and granted permissions, list places requiring action:

- IdP, identity directories, and applications with local accounts.
- Application sessions, grants, tokens, and personally owned keys.
- VPN, admin tools, PAM systems, servers, and source repositories if in scope.
- Scheduled jobs or integrations running under the personal identity.
- Resources needing ownership transfer, such as documents, job queues, or deployment configs.

In emergency incidents, do not wait for a perfect inventory before applying known blocks. Block known paths immediately while continuing to discover missing paths and recording unverified scope.

### Step 3: Block at the authoritative source

Set the account to an access-denied state at the IAM coordination source and update related validity mechanisms. Session-issuance, token-issuance, and authentication paths must check this status before completing.

Handle logins racing with the disable operation. For example: a user starts authenticating while the account is active, but finishes after an administrator disabled it. Checking status only at the start of the flow can still issue a new session from a stale decision.

One approach is re-checking status or security version when issuing sessions/tokens, combined with rejecting stale versions at usage points. The design must also cover sessions created during that race window.

### Step 4: Revoke existing access

Apply appropriate actions to each access artifact:

- Destroy or invalidate sessions at the IdP and applications.
- Revoke refresh tokens, grants, or related scopes per policy and system capability.
- Render existing access tokens unaccepted within required timeframes.
- Revoke personal keys or access artifacts independent of interactive sign-in.
- Terminate or isolate privileged and long-lived connections if needed.

Do not ask the user to log themselves out as a primary control. Revocation must take effect server-side; clearing cookies in one browser does not prevent using copied cookies or tokens elsewhere.

If the individual knew shared secrets, evaluate rotating those secrets when there is risk of continued use. Long term, reducing shared secrets makes per-identity revocation more accurate.

### Step 5: Sync to target systems

Connectors may use admin APIs, provisioning protocols like SCIM, or operator-executed tasks. Verify the operations a target supports: whether changing status blocks authentication, destroys sessions, and affects previously issued keys.

For example, a connector using an `active` attribute to represent account status must check how the target system interprets that value. Never infer that an attribute update automatically revokes all sessions and access artifacts.

A "request received" response only proves task intake. For asynchronous processing, track completion status or read back target state and verify actual impact.

### Step 6: Handle data and ownership

Disabling does not automatically decide to delete emails, documents, or business data. Retention, handoff, or deletion must follow separate ownership and retention policies.

If a deployment pipeline uses a departing employee's token, do not reopen their account just to keep the pipeline running. Migrate the job to an owned workload identity with minimum permissions, replace related credentials, and re-verify the job. Emergency situations must have an approved, time-bounded, and tracked handling plan.

### Step 7: Verify before closing the request

Confirm each target blocked access as required, recording evidence, timestamps, and remaining exceptions. A request should only be marked complete when scope completion criteria are met.

If an application cannot revoke sessions immediately, the record must reflect how long access may persist, mitigations, and who owns follow-up. Never record "fully disabled" based solely on a single status field at the IdP.

## 7. Safe automation: retries, out-of-order events, and partial failures

Administrative operations often traverse queues, connectors, and network APIs. Timeouts do not always mean the action did not occur: the target may have applied the change while the response was lost.

### 7.1. Designing idempotent operations

Resending the same disable request must not produce contradictory actions or erase initial history. `requestId` can be used to identify requests and lock operations per account.

```text
function disableAccount(command):
    authorize(command.actor, "account.disable", command.accountId)
    requireValidReasonAndEffectiveTime(command)

    transaction:
        account = loadAccountForUpdate(command.accountId)

        if alreadyApplied(command.requestId):
            return existingJob(command.requestId)

        account.accessState = DISABLED
        account.securityVersion = account.securityVersion + 1
        save(account)
        saveAuditEvent(command, account.securityVersion)
        enqueueDurablyAfterCommit(
            account.id, account.securityVersion, DISABLED, command.requestId
        )

    return jobReference(command.requestId)
```

This pseudocode illustrates the concept. `enqueueDurablyAfterCommit` requires a mechanism that does not lose events between account update and job dispatch, such as a transactional outbox or equivalent guarantee. It does not mean an ordinary network call can participate atomically in a database transaction.

Actual access paths must still enforce status or security version. Incrementing a number in a database does not automatically revoke tokens at services that do not read that number.

### 7.2. Prevent stale events from reopening accounts

Suppose three consecutive changes occur: disable version 18, reopen version 19, then disable version 20. If the reopen event for version 19 reaches a target after version 20, blind application could make the account active again.

Connectors must control ordering or compare change generations per account. When targets do not support versions, the orchestration layer must avoid conflicting jobs and reconcile current desired state against actual state. Deduplicating `requestId` handles repeats of the same request; it does not solve out-of-order delivery across different requests.

### 7.3. One target's failure must not hide other targets

Track outcomes per target, set deadlines, and retry per policy. Persistent failures must escalate to an owner with enough context to intervene.

While one SaaS app is failing, continue blocking other independent paths. Never reverse central state just to make all targets look uniform. If manual action on a target is needed, record the outcome so the next reconciliation does not accidentally restore stale state.

## 8. Revocation latency and when access actually ends

"Immediately" only has meaning when translated into measurable criteria. Record at least:

- `T0`: when the decision takes effect, or when a valid emergency request is received per operational SLA.
- `Tcentral`: when the central account blocked access.
- `Ttarget[i]`: when target `i` has evidence of blocking per requirements.
- `Teffective`: when all access paths in scope meet blocking requirements.

Within a fully inventoried and verified scope:

```text
Teffective = latest confirmed blocking timestamp across access paths
Effective disable latency = Teffective - T0
```

If even one target remains unverified or one access path uninventoried, there is insufficient basis to claim `Teffective` is known for the entire scope.

### Example: IdP state is right yet API access remains

Suppose the request takes effect at 09:00:00:

| Time | Development |
|---|---|
| 08:59:50 | User receives an access token with a 15-minute lifetime |
| 09:00:00 | Disable request begins |
| 09:00:08 | IdP blocks new logins and token issuance, revoking related refresh artifacts |
| 09:00:30 | Internal portal destroys app session |
| 09:02:00 | SaaS app confirms account blocked |
| Around 09:14:50 | Old token expires; API verifying only signature and expiration finally starts rejecting this token |

If the API allows clock skew, the actual acceptance window may extend further per that configuration. If any token was issued in the window before blocking new issuance took effect, consider the expiration of the latest-issued token, not just the example token.

Conclusion: blocking at the IdP took 8 seconds, but that does not prove effective access blocking latency is 8 seconds. If organizational requirements demand at most 60 seconds, the API path above falls short and requires changing enforcement mechanisms or adding blocking controls.

Common latency sources include state caches, introspection caches, sync intervals, queues, manual tasks, and token lifetimes. Do not naively add every number: sequential steps accumulate, whereas parallel branches depend on when the slowest branch completes.

When effective status cannot be read, the system needs a clear failure policy. Lookup errors must never default to treating the account as active. For sensitive operations, denying when status cannot be confirmed is usually appropriate; if cached data is used to maintain availability, bound data age and count that delay against revocation commitments.

## 9. Practical scenario: operations engineer offboarding

An engineer has the following access paths:

- SSO login to the internal portal and incident tracker.
- VPN access and server admin sessions via PAM.
- A source repository PAT and registered SSH key.
- Ownership of a scheduled data sync using a personal token.

At the effective offboarding time, the IAM team performs:

1. Confirm HR ID, linked accounts, effective time, and approval records.
2. Disable the account at the identity source; block authentication and issuance of new access artifacts.
3. Revoke IdP sessions, internal portal sessions, and related refresh artifacts.
4. Disable the account in the incident tracker; confirm no usable local login paths remain.
5. Disconnect active VPN and privileged sessions per procedure; block new connections.
6. Revoke PAT, remove SSH key authorization on target hosts, and handle remaining provisioned artifacts.
7. Migrate the sync schedule to a managed workload identity with permissions only sufficient for the task; replace the personal token.
8. Transfer work ownership, retaining data and logs per policy.
9. Verify both new sign-ins and access using artifacts predating the disable.

If step 4 hits an API error, the central account stays blocked and remaining steps proceed. The record shows the incident tracker is incomplete, along with target-side blocking measures and an owner. Close the request only after obtaining adequate evidence.

This scenario highlights a key point of least privilege: personal identities must be separated from automated job identities so human lifecycle decisions do not cause unexpected outages or force the organization to retain no-longer-needed accounts.

## 10. Verification, logging, and completion evidence

### 10.1. Verify behavior, not just status flags

| Check | Expected result | Suggested evidence |
|---|---|---|
| New sign-in with enabled methods | Denied | Authentication event and account state |
| Using old IdP session to enter apps | Cannot create unauthorized new access | IdP and application logs |
| Calling protected features with old app session | Denied within required timeframe | App check results, hashed session ID, or reference ID |
| Using refresh token issued before disable | Receives no new tokens within revoked scope | Authorization server outcome |
| Calling APIs with old access token | Denied within committed SLA | Resource server logs |
| Local login on target application | Denied if within account scope | Target status and login events |
| Using related API keys, PATs, SSH, or privileged connections | No longer grants access within revocation scope | Corresponding target logs |
| Resending the same disable request | No contradictory outcomes produced | Same processing record or equivalent outcome |

Checks using old tokens or sessions should be designed beforehand with test accounts in authorized environments. Never copy a departing employee's real secrets to test. For real accounts, combine governance records, revocation events, and execution logs via organization-approved mechanisms.

Exact HTTP status codes depend on API contracts. An app returning a login page or an API returning an error does not alone prove the whole system blocked access; evidence must tie to the tested access path and check timestamp.

### 10.2. What should be logged?

Records should answer:

- Who or which system requested, who had authority to decide, and which account was affected?
- What were the reason and effective time?
- What were the before/after states and change version?
- Which tasks were dispatched to targets, with what outcomes and retry counts?
- Which sessions or access artifact types were revoked?
- Where, when, and by what method was verification performed?
- Which exceptions, remediation deadlines, or work owners remain?

Use account IDs, request IDs, and correlation IDs to link events across systems. Never log passwords, access tokens, refresh tokens, session cookies, or secret keys. Governance logs themselves require access controls and protection against unauthorized tampering.

Useful operational metrics include central blocking latency, effective blocking latency, overdue target counts, and requests with incomplete evidence. Inspect the slowest or overdue tail cases too; good averages can mask accounts that still retain access.

## 11. Re-enabling an account after disabling

Re-enabling is a new decision, not an undo button for the entire workflow. Before acting, confirm:

1. There is a valid reason and an authorized approver grants access again.
2. The account matches the exact identity to reopen, especially when someone returns to work or an email was reassigned.
3. Security causes leading to the disable have been sufficiently resolved to allow operation.
4. Groups, roles, privileged permissions, and app links are reviewed against current needs.
5. Credentials and MFA factors are handled per risk; compromise cases require proper identity recovery procedures.
6. Previously revoked sessions and tokens remain unusable even after status returns to active.

The last point must be explicitly tested. If a system only checks `account.active`, unexpired old tokens might start working again the moment the account reopens. Security versions, revocation records, or equivalent mechanisms must preserve prior revocation effects; the user re-authenticates to receive fresh sessions per policy.

Never auto-restore all prior privileges. Someone returning in a different role needs permissions for their current role; old admin rights, delegations, and exceptions must be re-evaluated. Re-enable actions must also resist out-of-order events so they do not overwrite a newer disable decision.

## 12. Common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Setting only a disabled flag at the IdP | App sessions or old tokens still work | Inventory access paths and enforce revocation at every layer |
| Only changing the password | Other methods may still work | Disable account status and handle related access artifacts |
| Only removing one role | Permissions from other groups, policies, or old sessions remain | Evaluate full account status and all permission sources |
| Treating task-accepted responses as complete | Target is still pending or failed | Track final outcomes and read back required status |
| Syncing solely by email | Wrong account affected when emails change or get recycled | Correlate via stable identifiers and verify mappings |
| Keeping a departed person's account to run jobs | Identity without a valid principal keeps privileges | Migrate jobs to managed workload identities |
| Deleting accounts immediately to block access | May lose audit links while old access remains unblocked | Block access, handle sessions, and retain or delete per policy |
| Re-enabling by restoring full old state | Excess permissions and old artifacts reactivate | Review current permissions, preserve revocation, require fresh sessions |
| Marking complete while a connector still errors | Unverified access paths remain | Keep request in action-required status with clear ownership |

## 13. Self-check exercises

### Scenario 1: lingering SaaS session

An account is disabled at the IdP at 10:00. The user cannot start a new SSO login, yet continues editing documents in SaaS from a tab opened that morning. What is missing?

**Answer hint:** The SaaS app holds an independent session and has not enforced revocation. Check session destruction or account-blocking mechanisms at the SaaS app, including local login paths. IdP results prove only part of the flow.

### Scenario 2: unexpired JWT

An API only verifies token signature and expiration. Tokens have a 30-minute lifetime, while organizational policy requires blocking access within two minutes of a disable decision. Can compliance be claimed simply by blocking refresh tokens?

**Answer hint:** No. Blocking refresh tokens stops obtaining new tokens via the revoked path, but does not automatically invalidate already-issued access tokens. Enforcement mechanisms at usage points or token lifetime/status-distribution designs meeting the requirement are needed, accounting for last-issuance timing, caches, and clock skew.

### Scenario 3: reopening after an incident

After investigation, an account is re-enabled. An unexpired old access token suddenly succeeds in calling APIs. Is this acceptable behavior simply because the account is active again?

**Answer hint:** Re-enabling must not revive previously revoked artifacts. Maintain mechanisms distinguishing validity generations or old revocation records, re-review permissions, and require fresh authentication per policy. Also verify whether the API path actually enforces that mechanism.

### Scenario 4: an unresponsive target

Every system has confirmed except one admin application. The sync worker retried three times without a final result. Can the overall request be marked complete?

**Answer hint:** Not yet. Determine actual target state, apply appropriate blocking measures if needed, and escalate to an owner. Record completed parts, missing evidence, and overdue duration; never infer success from receiving no new errors.

## 14. Criteria for an acceptable account disable workflow

A workflow is considered operational when it demonstrates:

- Decisions affect the right identity, with proper authority, at the right effective time.
- The account cannot establish new access across paths within scope.
- Existing sessions, tokens, and access artifacts are blocked within committed SLAs.
- Target systems have individual results, reconciliation, and no ignored partial failures.
- Data, ownership, and dependencies are handled without maintaining invalid access.
- Logs provide sufficient traceability without containing access secrets.
- Re-enabling an account does not revive old sessions, tokens, or permissions outside new decisions.

The value of account disable is measured by the ability to halt access effectively and with evidence. Account status is the starting point for coordinating that decision across the entire IAM ecosystem.
