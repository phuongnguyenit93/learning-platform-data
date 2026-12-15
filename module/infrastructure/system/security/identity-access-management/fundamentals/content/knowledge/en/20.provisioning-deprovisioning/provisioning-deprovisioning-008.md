# Account disable on exit: disabling accounts when personnel leave the organization

## 1. Objectives of disabling accounts

In the identity lifecycle, **account disable on exit** is transitioning accounts associated with a departing person to a state where they can no longer be used, at the effective departure time. This is part of deprovisioning: revoking access capabilities when employment, a contract, or an authorization ends.

Suppose Lan holds corporate accounts for email, source code repositories, VPN, and the finance system. When Lan leaves, changing one attribute in an HR profile does not prove those four systems have blocked Lan. Each system may hold its own accounts, permissions, login sessions, and credentials.

Objectives should be stated as observable outcomes:

- In-scope accounts cannot be used to establish new access.
- Active sessions and credentials are handled according to each system's capabilities.
- Provisioning sources do not continue creating, re-enabling, or re-granting permissions for departed personnel.
- Unresolved items have an accountable owner, access-containment measures, and tracking evidence.
- Data and trails requiring retention are handed over or preserved per policy.

Account locking is typically an early access-blocking measure; deleting accounts and data can happen later. A sound process separates these two moments clearly.

## 2. Distinguishing disable, revoke, remove, and delete

Exit-related operations may appear together yet cannot fully substitute for one another.

| Operation | Primary effect | What still needs checking |
| --- | --- | --- |
| Disable account | Places the account in a blocked state per target system mechanics | Can open sessions, tokens, and other access paths still be used? |
| Revoke sessions | Terminates or invalidates sessions within supported scope | Do apps maintain standalone sessions outside the revoked system? |
| Revoke credentials/tokens | Revokes credentials, grants, or tokens the system can revoke | Are self-contained access tokens or credentials in other systems still valid? |
| Remove entitlements | Strips roles, groups, direct grants, or delegated permissions | Will another sync source re-grant those permissions? |
| Delete account | Deletes the account object per system policy | How are data, resource ownership, and audit trails handled? |

Changing a password alone is not proof of completed exit processing. It may fail to end existing sessions, revoke API keys, or affect local accounts in other apps.

Similarly, removing a user from an SSO group does not implicitly lock every previously provisioned account. Relationships between groups, app accounts, and access sessions must be determined explicitly.

## 3. Identifying the right exit event

### 3.1. Issuing authority and effective timing

An exit order must originate from an authoritative source, such as HR systems and defined approval workflows. A freeform email or absence from one sync batch is insufficient to infer someone has left.

The event should provide at minimum:

| Data | Purpose |
| --- | --- |
| Stable personnel identifier | Identifies the right person, avoiding errors from name collisions or email changes |
| Work relationship identifier | Distinguishes two contracts, two roles, or a rehire |
| Event ID and version | Detects duplicate deliveries, updates, and out-of-order events |
| Effective timestamp with timezone | Determines when access blocking must begin |
| Exit type and urgency level | Selects orchestration, notifications, and priority |
| Confirmation source, approval reference | Supports authority checks and traceability |

Do not use email addresses as the sole identification key. Emails can change or be reassigned to someone else. Workflows must correlate stable identifiers with linked target account IDs.

### 3.2. Scheduled exits vs. immediate exits

For scheduled exits, systems can prepare account lists and handover recipients before the departure date. At effective time, access-blocking actions execute. End-of-workday cutoffs must be explicitly defined rather than letting each app interpret "end of day" differently.

For immediate-effect exits, authorized teams trigger priority flows to shrink the remaining access window. Notifications to the departing person, manager, or support units must coordinate under approved procedures.

Extended leave, department transfers, ending one contract among several, and full separation are distinct scenarios. If a person keeps a valid work relationship, revocation scope must follow permissions granted from the ended relationship. Do not automatically conclude all of that person's accounts must be locked.

## 4. Scoping accounts and access paths

One identity can link to many accounts. Before execution time, the process must assemble the target list from provisioning records, application catalogs, and existing ownership data.

Categories typically needing review include:

- User accounts in directories and identity providers (IdPs).
- SaaS accounts, internal applications, and apps with standalone user databases.
- Admin accounts, cloud accounts, VPN, and remote access portals.
- Accounts accessing source repositories, CI/CD, and operational platforms.
- Login sessions, refresh tokens, personal access tokens, API keys, and personal SSH keys.
- Permissions granted directly, via groups, via roles, or via delegation.
- Connections authorized by the user for third-party applications, if any.
- Resources where the user is the owner or sole administrator.

A list of "IAM-provisioned" items may miss manually created or legacy accounts. Therefore, inventory reconciliation must be an ongoing activity, not started only when someone leaves.

One person may own a service account powering an application. That service account does not automatically become a personal account to lock simultaneously. Identify its function, transfer ownership, strip the departing person's personal access, and rotate secrets when needed. Blindly locking a workload identity can cause service outages while still leaving personal access gaps.

## 5. Execution flow from event to verification

The general workflow can be modeled as:

```mermaid
flowchart TD
    A["Receive authoritative exit event"] --> B["Verify identity, scope, and effective time"]
    B --> C["Record anti-reprovisioning state and plan"]
    C --> D["Block central accounts and priority access"]
    C --> E["Lock app accounts, revoke sessions and credentials"]
    D --> F["Read back state and reconcile results"]
    E --> F
    F --> G{"Remaining access or unclear outcome?"}
    G -- Yes --> H["Additional containment, retry, or assigned human handling"]
    H --> F
    G -- No --> I["Finalize revocation evidence; handover and retention per policy"]
```

Branches may run in parallel or in each system's dependency order. Never let a low-priority failing app delay locking administrative or remote access that is ready to execute.

### Step 1: Record desired state

Upon confirming the event, the identity management system records that the relationship has ended or will end. This state must feed provisioning decisions so routine syncs stop re-creating accounts or permissions.

For future exits, anti-reprovisioning controls must respect effective timing; do not lock early outside policy. At the same time, exclude the person from new provisioning waves exceeding still-permitted scope.

### Step 2: Block at primary control points

At effective time, lock central accounts and priority accounts per plan. At the IdP, address both new logins and existing SSO sessions via supported mechanisms.

If a federated app allows local-account login, locking the IdP is insufficient. That local account or login path requires a dedicated action.

### Step 3: Process accounts and permissions in target systems

Each connector applies the designated action for its app: disable, deactivate, remove assignments, or equivalent. Identical action names across two products do not guarantee identical effects.

A successful API response only proves the request was accepted at some layer. If the application processes asynchronously, track the job and read back state once processing finishes.

### Step 4: Revoke sessions and credentials

The workflow revokes sessions, grants, and credentials by category. Record items that cannot be revoked immediately, remaining validity windows, and containment measures for residual access.

### Step 5: Verify and handle remaining gaps

Read back account state at target systems, reconcile permissions, and check session state within observability limits. Do not use the departing user's password or tokens to test logging in; use admin tools, logs, and authorized checks.

If an item cannot be verified, its status remains unclear or in-progress rather than flipping to complete.

## 6. Why locking an account may not end access

### 6.1. App sessions independent of SSO sessions

In SSO models, the IdP may authenticate the user and the application subsequently issues its own session cookie. The app may keep accepting that cookie without re-querying the IdP on every request.

Thus, revoking IdP sessions and blocking new authentications may not destroy app sessions. Apps must support their own session revocation, receive session-termination notices, or check account state at appropriate intervals.

Across identity federation protocols like SAML or OIDC, never assume every application supports identical logout or session-revocation mechanics. Actual capabilities must be determined per integration.

### 6.2. Access tokens and refresh tokens have different lifecycles

Revoking refresh tokens can block acquiring new access tokens within supported revocation mechanics. However, already-issued access tokens may still be accepted by resource servers.

In particular, if a resource server checks only the signature and expiry of a self-contained token without checking revocation state, disabling the account does not alter that token. Short lifetimes, status checks, denylists, or gateway controls can shrink this exposure window; each option has its own deployment preconditions.

Never equate "called revoke API" with "all tokens are invalid." Reports must specify token types, revocation reach, and remaining limits.

### 6.3. Keys and tokens outside the login flow

Source-repository personal access tokens, SSH keys, personal API keys, or credentials stored in automation tools may not depend on SSO passwords.

When a secret was shared, merely deleting the copy off the departing person's machine does not revoke it. Rotate or revoke it at the authenticating service while updating valid consumers to preserve continuity.

Copies of data downloaded earlier also do not disappear upon locking accounts. Handling device data and recovering hardware belong to related workflows with their own authority and policies.

## 7. Preventing unintended re-activation

A dangerous bug happens when exit workflows and provisioning workflows mutate the same account concurrently.

Example:

1. IAM locks the account at 17:00.
2. A sync job captured a data snapshot at 16:55.
3. That job runs at 17:05 and writes the account back to active.
4. The exit dashboard still shows the initial lock step as succeeded.

To prevent this, relationship termination must constrain provisioning flows rather than being an isolated single write.

Common safeguards include:

- Attaching event or state versions to every lifecycle change.
- Checking the latest authoritative state before applying enable or grant tasks.
- Invalidating pending provisioning requests tied to ended work relationships.
- Disallowing routine profile updates from reversing exit states.
- Running reconciliation to catch locked accounts that flipped back on.
- Requiring a separate authoritative decision for exit cancellations or rehires.

If a worker returns, the process must verify the new relationship and required approvals at that time. Re-enabling all old permission groups can restore privileges no longer appropriate.

## 8. Idempotency, retries, and outcome states

HR events may be re-delivered; connectors may time out even after apps executed commands. Systems must handle these without corrupting state.

**Idempotency** in this context means re-processing the same lock request causes no unintended side effects. Operation keys can combine event ID, target system, account ID, and action type.

For instance, requesting to disable an already-disabled account can be treated as reaching desired state after verifying the right object. However, "account not found" requires reconciliation: the account may have been deleted, or the mapping may be wrong. Never blindly convert all lookup errors into success.

A per-action state model might be:

| State | Meaning |
| --- | --- |
| PENDING | Action not yet sent to target system |
| IN_PROGRESS | Processing started, no final result yet |
| APPLIED_UNVERIFIED | Signs indicate applied, insufficient readback evidence yet |
| VERIFIED | Desired state verified for the right target object |
| RETRY_REQUIRED | Transient error, still within retry policy |
| MANUAL_REQUIRED | Human handling or authoritative info needed |
| FAILED | Did not meet requirements after policy handling |

Retries need caps, backoff, and risk-aligned resolution deadlines. Waiting for a connector to recover does not permit privileged access to linger unmonitored.

Connector execution accounts also need scoped permissions: enough to perform assigned actions and read required state, never a single blanket system-wide admin across all apps by default.

## 9. Illustrative stateful workflow example

The snippet below is pseudocode conveying orchestration logic, not a product API. Operations are durably persisted so restarts do not drop pending work.

```text
handleExit(event):
    requireTrustedSource(event)
    requireStableIdentityAndRelationship(event)

    current = lifecycleStore.read(event.identityId, event.relationshipId)

    if isOlderThanAcceptedDecision(event, current):
        recordIgnoredEvent(event, reason = "stale decision")
        return

    decision = acceptOrLoadSameDecision(event)

    if now() < decision.effectiveAt:
        scheduleDurably(decision)
        return

    plan = buildOrLoadPlan(decision)
    plan.requireCurrentDecisionBeforeAnyChange()

    recordEntitlementSourceAsEnded(decision)
    preventNormalProvisioningFromReenabling(decision)

    for action in plan.actionsReadyToRun():
        operation = operations.loadOrCreate(
            decision.id, action.targetAccountId, action.kind
        )

        if operation.isVerifiedForThisDecision():
            continue

        if not lifecycleStore.isCurrentDecision(decision):
            stopAndReconcile(plan)
            return

        try:
            applyDesiredState(action, operation.idempotencyKey)
            observation = readTargetState(action)
            recordResult(operation, observation)
        catch TemporaryFailure:
            scheduleBoundedRetry(operation)
        catch PermanentOrAmbiguousFailure:
            assignOwnerAndContainRemainingAccess(operation)

    reconcileAccountsSessionsCredentialsAndEntitlements(plan)
    publishActualProgress(plan)
```

Two points to note:

First, recording event state and recording action outcomes are separate. Ingesting an event does not mean target systems finished processing.

Second, verifying desired state must cover each action type. Reading a disabled account is insufficient to mark an API-key revocation task complete. An action inapplicable to a given account needs an explicit reason rather than silent skipping.

## 10. Exit example with one disrupted application

Company policy terminates employee An's access at 18:00 in the event's timezone. An holds accounts in the IdP, VPN, source repositories, and a financial SaaS. The financial SaaS is rejecting administrative requests.

A handling plan might look like:

| Target | Action | Observed outcome | Interpretation |
| --- | --- | --- | --- |
| IdP | Disable and revoke sessions per supported mechanics | Read back disabled state; IdP session revocation evidence exists | Handled at IdP; does not represent all apps |
| VPN | Lock account, drop active connections | System reports account blocked and sessions closed | Verified for VPN within observation scope |
| Source repositories | Lock account and revoke related personal credentials | Lock status and revoked credential list recorded | Preserves commit-author attribution history per policy |
| Financial SaaS | Deactivate, end sessions, remove related permissions | Management API times out | Incomplete; containment and accountable owner required |

For the SaaS, blocking new SSO logins may provide partial containment, yet does not prove open sessions or local login accounts are blocked. The application owner must identify and execute remaining available mechanisms. Until access is terminated, reporting must stay incomplete and document residual access.

Do not re-enable the IdP account just to retrieve reports from the SaaS. Data handover should use authorized admin mechanisms with proper logging and scoped access.

## 11. Data, ownership, and retention

Locking accounts must coordinate with handover to prevent losing governance over organizational resources.

Items typically defined beforehand include:

- Who takes over documents, mailboxes, source repositories, and collaboration resources.
- Whether the account is the sole owner of a group, subscription, or automated workflow.
- Which data is retained, for how long, and who may access it.
- Whether evidence preservation or deletion holds are active.
- When accounts, licenses, and data may be deleted after the lock phase.

Do not turn a departing employee's account into a shared account to keep work going. Transferring ownership or granting access to handover recipients establishes clearer accountability.

Deleting accounts too early can hinder log correlation or impact data depending on the product. Therefore, deletion steps must follow retention policies and specific system capabilities after access-blocking requirements are met.

## 12. Evidence and completion criteria

Exit reports must let reviewers answer: who made the decision, which accounts were affected, when actions took effect, which parts remain incomplete, and who owns them.

An action record should contain:

- Event ID, personnel identifier, work relationship, and target account ID.
- Effective timestamp, dispatch timestamp, and verification timestamp.
- Target system, action type, result, and task reference ID.
- Human or automation identity that executed it.
- Readback evidence minimized for sensitive data.
- Errors, attempt counts, owner, and resolution deadline for remaining items.

Never include passwords, tokens, private keys, or unnecessary sensitive content in logs. Evidence must enable traceability without creating a new credential store.

You can measure the interval from exit effective time until each control point verifies blocked access. Also track time from when the authoritative source recorded the event until IAM received it; measuring only from when connectors start can hide delayed upstream events.

Do not look solely at average lock time. One missed admin account or long-lived lingering session can matter far more than many standard accounts processed quickly.

For outcomes, distinguish:

- **Access revocation verified:** in-scope accounts, permissions, sessions, and credentials were processed or proven inapplicable; observation limits explicitly stated.
- **Exceptions remaining:** items failed, unknown, or not yet terminated; exceptions have owners and mitigation plans, never described as "fully revoked."
- **Deprovisioning closed:** beyond access revocation, handover, retention, license, and deletion steps met corresponding criteria per policy.

## 13. Common mistakes

| Mistake | Consequence | Proper approach |
| --- | --- | --- |
| Lock only directory | Misses local accounts and app sessions | Inventory access paths and act per system |
| Change password only | Tokens, keys, and sessions stay usable | Revoke each credential and session type per supported mechanics |
| Treat API success response as done | Asynchronous tasks or target state unchanged | Track final outcomes and read back state |
| Auto-lock by email or display name | Locks wrong person or misses renamed accounts | Use stable identifiers and managed mappings |
| Let provisioning sources keep running unchanged | Accounts or permissions get re-granted | Feed exit status into provisioning decisions |
| Immediately delete all accounts and data | Loses handover capability or trail preservation | Separate early disable from policy-based delete |
| Lock all service accounts owned by leaver | Outages while potentially missing personal access | Classify identities, transfer ownership, handle secrets properly |
| Mark complete while connectors fail | Masks active residual access | Track exceptions, containment, and remediation evidence |

Account disable on exit achieves its goal when access-termination decisions become verifiable actual state across relevant systems. Preventing re-provisioning, handling sessions and credentials, and maintaining honest evidence on remaining gaps determine the process's effectiveness.
