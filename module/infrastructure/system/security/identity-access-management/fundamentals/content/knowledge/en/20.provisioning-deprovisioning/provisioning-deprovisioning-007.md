# Just-in-time deprovisioning

## 1. Revoking access when eligibility no longer holds

An employee may receive an account on their very first sign-in to an application. Yet when that employee leaves the company, they rarely sign in again to give the system a chance to discover the account needs disabling. If an application checks identity only at login time, open sessions and granted permissions can continue persisting.

**Just-in-time deprovisioning** in this lesson refers to revoking access close to when access conditions terminate: upon receiving an identity-change event or when handling an access request that requires re-checking those conditions. This describes an access-lifecycle design pattern, not the name of a single protocol or a guarantee that every system revokes instantaneously.

The target outcome is: once a revocation decision takes effect, the identity can no longer perform revoked actions within the latency bounds the system publishes and measures.

Examples:

- Departing employee: block new sign-ins, terminate terminable sessions, and revoke permissions tied to employment.
- Team transfer: drop old team's permissions while retaining the account and still-valid permissions.
- Contractor reaching contract end: permissions expire at the defined timestamp even without another login attempt.
- Retired workload: disable the service identity or related credentials strictly within that workload's ownership scope.
- Suspected compromised account: temporarily suspend access and revoke related access mechanisms before completing investigation.

Deprovisioning therefore does not equate to immediately deleting a user record. The foremost immediate outcome is **terminating unauthorized access capability**; data archiving, transfers, and account deletion can follow afterward.

## 2. Distinguishing from easily confused operations

| Mechanism | What triggers it? | Primary outcome | Points to note |
|---|---|---|---|
| Just-in-time provisioning | A valid first login or usage | Creates accounts or maps identity in the app | Does not by itself solve revoking existing accounts |
| Scheduled-sync deprovisioning | A periodic sweep | Synchronizes account status and permissions | Introduces lag between sweep intervals |
| Just-in-time deprovisioning | Revocation event or access request needing re-evaluation | Blocks expired permissions and enforces revocation | Depends on event intake, status checks, and per-target enforcement |
| Logout | User or system ends a session | Closes session within supported scope | Does not implicitly revoke all tokens, API keys, or accounts in other apps |
| Account deletion | Admin workflow or retention policy | Removes account or corresponding data | May be too slow or unsuitable as the primary immediate access block |

Practical designs typically combine event-driven reaction, request-time checks, and periodic reconciliation. Those three mechanisms close different gaps.

## 3. Two complementary execution paths

### 3.1. Proactive event-driven revocation

Lifecycle sources emit changes, such as employment termination or contract expiration. The IAM system verifies the change, determines affected permission scope, and dispatches commands to target systems.

```mermaid
flowchart TD
    A[Identity source records change] --> B[Determine effective time and scope]
    B --> C[Persist revocation decision in IAM]
    C --> D[Block new access at control points]
    C --> E[Dispatch commands to each target system]
    E --> F[Disable account or remove permissions]
    E --> G[Revoke appropriate sessions and credentials]
    F --> H[Read back target state]
    G --> H
    H --> I[Reconcile and close task]
```

This path's strength is not waiting for the subject to make another request. It fits terminations, project closures, contract expirations, and incident response.

However, a command sent successfully does not prove all permissions lost validity. An app may receive an account-disable command yet still hold local sessions, standalone credentials, or cached permissions. Track outcomes for each access type accordingly.

### 3.2. Blocking at permission usage time

Applications or control gateways additionally check current access state before permitting actions. For instance, a suspended subject is denied on their next request even if background account-sync tasks have not finished.

An access decision may depend on:

```text
Allowed =
    valid credential
    AND identity accurately resolved in tenant
    AND access state remains active
    AND current policy permits action
    AND mandatory contextual conditions satisfied
```

A valid token signature satisfies only part of these conditions. It does not prove the account was not revoked after the token was minted.

Request-time checks only protect paths passing through that control point. Direct management APIs to targets or background jobs that skip re-checking access can bypass that enforcement.

### 3.3. Why is periodic reconciliation still necessary?

Events can arrive late, connectors can drop, tasks can fail, or administrators can grant permissions directly inside applications. Reconciliation compares desired state against actual state to surface these discrepancies.

Reconciliation is a recovery and gap-detection mechanism. It does not replace fast access blocking when security needs demand low latency.

## 4. Identifying the right identity and revocation scope

### 4.1. Use stable, tenant-scoped keys

Emails and usernames can change or be reassigned. Relying on them as the sole revocation key lets delayed commands hit new accounts by mistake.

Locating data should capture stable mappings, for example:

```text
tenantId + source subjectId + targetSystemId + targetAccountId
```

In a specific system, a subset of fields may suffice if its identity model guarantees uniqueness. What is mandatory is that revocation commands pinpoint the exact object and never cross tenant boundaries.

### 4.2. Separate identity suspension from single-permission revocation

If an employee moves from accounting to operations, the right decision may be dropping expense-approval rights. Disabling the entire identity destroys access still needed.

| Business change | Typical required handling scope |
|---|---|
| Departure / termination | End employment-tied permissions, block sign-in, and handle related access mechanisms |
| Department transfer | Drop permissions arising from old duties, evaluate retained permissions |
| Special permission expiration | Revoke that permission and associated elevated sessions |
| Workload retirement | Revoke workload's dedicated identity or credentials, handle resource permissions |
| Suspected credential exposure | Disable or rotate affected credentials, evaluate extra sessions and permissions to revoke |

If an account holds multiple valid relationships—such as both employee and partner in another tenant—process each relationship per policy. Never infer from one termination event that every account sharing the same email must be deleted.

### 4.3. Distinguish detection sources from authoritative sources

Not every event carries authority to suspend an account. An app reporting login errors is not equivalent to an HR termination decision.

Systems must specify which sources decide which states. Revocation messages require authentication, sender authorization checks, and restrictions by tenant, subject, permission type, and target system.

## 5. What else must be considered beyond accounts

### 5.1. Identity provider sessions and local sessions

Users may simultaneously hold an SSO session, web sessions in individual apps, and mobile sessions. Ending one session does not implicitly end all remaining ones.

For each application, determine:

- Where are sessions stored and which identifier are they bound to?
- Does the app support administrative or event-driven session termination?
- After the account is disabled, are old sessions still accepted?
- Are there local login paths bypassing SSO?

If an app cannot terminate sessions immediately, session-lifetime policies and usage-time status checks must account for that limitation.

### 5.2. Access tokens and refresh tokens

Self-contained access tokens can be verified locally by APIs using signatures and expiry. If an API does not consult revocation state, locking the account at IAM does not alter already-issued tokens. Tokens may stay accepted until expiry depending on authentication and authorization design.

Revoking refresh tokens prevents using those refresh tokens to obtain new tokens within supported mechanisms. Do not infer this always invalidates every issued access token at every API; verify actual behavior of token issuers and target resources.

Design options include:

- Access token lifetimes sized to the risk budget.
- Online token-status or subject-status checks where needed.
- Revocation lists or access-state versions at enforcement points.
- Change events to refresh status and permission caches.

No single option fits all cases. Online checks add dependency on status services; local verification reduces that dependency while requiring a strategy for revocation lag.

### 5.3. API keys, credentials, and direct grants

A user locked out of SSO may still hold app-level API keys, SSH keys, database credentials, or direct resource grants. Processes must inventory these mechanisms rather than monitoring interactive login accounts alone.

Shared credentials need dedicated plans: rotate credentials and update still-valid consumers, or migrate to individual identities. Never blindly disable shared credentials and disrupt systems outside the revocation scope.

### 5.4. Data and in-flight jobs

Revoking permissions cannot claw back previously downloaded data. Nor does it undo completed transactions or stop all running background jobs.

For long-running jobs, define re-authorization checkpoints, cancellation support, and handling of outcomes after permission expiry. Irreversible actions should check permissions as close to effective execution as possible, rather than only at queue submission.

## 6. Measuring revocation latency with evidence

Let:

- `t_effective`: time the revocation decision takes effect.
- `t_blocked`: time the examined access path actually blocks the revoked permission.
- `L = t_blocked - t_effective`: revocation enforcement latency on that path; if already blocked before effective time, record latency as 0.

Latency may arise from event intake, queue processing, target updates, caches, and still-accepted credentials or sessions. These stages may overlap in parallel, so they do not always sum directly.

Hypothetical example: an API validates access tokens locally without checking current state, and a token still has 12 minutes left when the account locks. Without extra revocation controls, that API path can keep accepting the token for the remaining window. An "account locked" notice does not prove API revocation finished.

When publishing targets like "block privileged access within 60 seconds," specify the access path, measurement start point, operating conditions, and violation detection. Example numbers here are illustrative design targets, not universal thresholds for all systems.

Useful milestones to record:

```text
Decision effective
→ IAM recorded
→ control point blocked
→ each target applied
→ actual state verified
```

## 7. Designing recoverable revocation flows

### 7.1. Record the decision first, track execution afterward

Separate desired access state from per-target execution status. An illustrative model:

```text
desiredAccessState = DISABLED

targets:
  expense-app:
    accountDisable = CONFIRMED
    sessionTermination = CONFIRMED
  analytics-app:
    accountDisable = RETRY_REQUIRED
    sessionTermination = UNSUPPORTED
```

Do not collapse everything into a single `done` flag upon queuing a message. `UNSUPPORTED` also does not mean revocation succeeded; it highlights a gap needing compensating controls or operational decisions.

### 7.2. Tolerate duplicate and out-of-order events

Distributed systems may redeliver events. Commands to "set account to disabled" should be idempotent: re-processing causes no unintended side effects.

Event arrival time does not guarantee business ordering. For instance, an old grant event arriving after termination could accidentally reopen access. Monotonic lifecycle versions per subject and relationship help detect stale events. Specify handling for version gaps, update sources, and permitted re-activations.

For future-dated events, persist effective time and schedule execution. If an event arrives past that time, apply revocation immediately upon validation and record accrued latency.

### 7.3. Bounded retries with clear ownership

If a target is temporarily unavailable, tasks may retry with exponential backoff. Distinguish transient errors from mapping or connector permission errors; retrying the same invalid request will not fix misconfiguration.

Beyond retry caps, route tasks to error queues or operational workflows with assigned owners. Meanwhile, central control points must continue enforcing the revocation decision within their scope.

### 7.4. Verify per target capability

Read back account status, memberships, and session termination results where APIs support it. When higher assurance is needed, verify access behavior via permitted test mechanisms in suitable environments.

"Request sent," "target confirmed account locked," and "access path denied" represent three distinct levels of evidence. Reports must clearly state which level was achieved.

## 8. Example access-time blocking decision

The snippet below illustrates only a check sequence, not a full IAM library or protocol contract:

```text
function authorize(request):
    credential = verifyCredential(request)
    subjectKey = mapVerifiedIdentityToTenantSubject(credential)

    snapshot = accessStateStore.get(subjectKey)
    if snapshot is unavailable:
        return applyDocumentedFailurePolicy(request)

    if snapshot.hasPendingChangeEffectiveNow:
        snapshot = applyOrLoadEffectiveState(subjectKey)

    if snapshot.accessState != ACTIVE:
        auditDenied(subjectKey, request, "ACCESS_DISABLED")
        return DENY

    if not currentPolicyAllows(snapshot, request.action, request.resource):
        return DENY

    return ALLOW
```

Real implementations must address `snapshot` freshness, tenant isolation, update ordering, scalability, and race windows between decision and action execution. Adding a status lookup function does not make these challenges vanish on its own.

For caches, define data TTLs, invalidation mechanics, and handling when updates are missed. Cache lifetime is part of the revocation latency budget, not merely a performance-tuning parameter.

## 9. When current state cannot be fetched

If the status service is unreachable, systems need an explicit policy. Never default "unknown" to "still permitted."

- For sensitive or privileged actions, typically deny or require a controlled verification mechanism.
- For lower-risk actions, previously confirmed state may be permitted for a bounded grace window if policy accepts that risk.
- Emergency access requires separate identities, approvals, scope, duration, and logging; an IAM service outage is no excuse to turn all requests into emergency access.

This balances security and availability. If stale state is allowed, acceptable durations and permitted operations must be measured, tested, and included in published revocation limits.

## 10. End-to-end scenario: departing employee

Suppose Lan holds an SSO account, a session in the expense app, and an access token for calling the reporting API. Employment termination takes effect at 17:00.

Before 17:00, the system ingests the effective-dated event, identifies Lan accurately via stable identifiers, and prepares target lists. Permissions continue working per policy until the designated timestamp.

At effective time, IAM transitions access state to disabled and blocks new logins. Control points receive the update to deny subsequent requests. Simultaneously, revocation tasks dispatch commands to lock the expense-app account, terminate sessions where supported, and handle related tokens or credentials.

If the expense-app connector fails, that task remains unconfirmed and enters retry. Complete revocation must not be reported merely because IAM locked the central account. If the reporting API validates tokens strictly locally, designed compensating revocation mechanisms must be used or the remaining token acceptance window explicitly recorded.

Afterward, reconciliation verifies target states and catches missed accounts or permissions. Lan's work data is handed over and retained under separate workflows. Account deletion, if needed, follows data policy rather than acting as a prerequisite to blocking access.

If Lan is rehired, re-activation is a fresh lifecycle decision. Never auto-restore all old permissions, nor allow replayed old grant events to re-open the account outside governance.

## 11. Logging and operational verification

A revocation record should answer who decided, who was affected, effective time, reach of enforcement, and remaining gaps.

Useful fields include event or correlation ID, tenant and subject identifier, decision source, revocation reason, lifecycle version, effective timestamp, target systems, per-action results, retry counts, and verification timestamps. Never log raw tokens, passwords, or secrets.

Verification cases should cover:

| Scenario | Behavior to observe |
|---|---|
| Revoked subject never logs in again | Event-driven or scheduled effective flows still execute revocation |
| Old session continues sending requests | Revoked actions are blocked within designed limits |
| Unexpired self-contained token | Actual behavior matches revocation mechanism and latency budget |
| Event delivered twice | No re-created accounts, permissions, or unintended side effects |
| Stale grant event arrives late | Does not re-open revoked access |
| One target disconnected | Task not marked complete; retries, alerts, and reconciliation active |
| Single permission revoked | Out-of-scope permissions remain intact |
| Email recycled | Old commands do not hit the new identity |
| Exact expiration time reached | Validity check does not wait for a new login |

Metrics should focus on blocking latency per access path, unconfirmed tasks per target, age of failed tasks, and drift found during reconciliation. Counting dispatched commands misses what matters most: whether unauthorized access has truly stopped.

## 12. Principles to uphold

Effective just-in-time deprovisioning requires trustworthy decision sources, accurate identity mapping, enforcement points covering all access paths, and outcome verification. Event reactions act when subjects stop logging in; usage-time checks block stale permissions; reconciliation finds and fixes drift.

What must be proven is not merely that an account's status field changed, but that unauthorized actions were blocked within committed timeframes. Sessions, tokens, credentials, direct grants, and running jobs must be addressed according to each system's actual capabilities. Data retention or deletion follows separately once access boundaries are secured.
