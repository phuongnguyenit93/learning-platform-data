# Role change propagation

## 1. A role change is complete only when effective permissions have changed

In the identity lifecycle, an employee may switch departments, take a temporary assignment, finish an approval term, or adjust their scope of responsibility. That person's identity persists, yet the permission set fitting their job has changed. This is a **mover** scenario: new permissions must be granted and old ones revoked without deleting the account by default.

**Role change propagation** is the process of carrying a role change from the governing source to every place that decides or enforces access. Those places can include directory groups, SaaS applications, authorization databases, policy engines, caches, login sessions, and background job services.

A "role updated successfully" banner on an admin page proves only that one data write succeeded. It does not prove target apps revoked access, nor that active access tokens or open sessions lost the old permissions.

Example: Lan moves from invoice approval to purchasing. HR already recorded the new department, yet the payment app still lets Lan approve invoices using a morning login session. The organizational change was saved; the access change was not yet fully enforced.

In the provisioning and deprovisioning chapter, a role change usually runs in both directions:

- **Provisioning:** creating or updating newly approved permissions.
- **Deprovisioning:** removing permissions that no longer have a business basis.

The goal is bringing effective access to the desired state under least privilege, within defined timeframes, with verifiable evidence.

## 2. Roles, role bindings, and effective permissions

### 2.1. More than just a role name

A role binding typically needs more information than the string `approver`:

```text
subjectId: person-1842
tenantId: company-a
role: invoice_approver
scope: business-unit-south
validUntil: null
```

Switching scope from South to North is also a permission change even if the role name stays identical. Processes comparing only role names will miss revoking access in the old scope.

Relevant changes include assigning or removing roles, changing scope, binding expiration, and editing role definitions. Modifying a shared role's definition can affect many people at once, so policy or role-definition versions must be tracked separately; a per-user binding version alone cannot cover that case.

### 2.2. Distinguishing desired data from enforced permissions

**Desired state** is the set of role bindings and permissions approved by governance. **Observed state** is the state read back from target systems. **Effective access** is the actual permissions a target allows at a moment in time, accounting for conditions, denies, scopes, and active sessions.

These three states can diverge during propagation. Directory removed group membership while an app has not synced is one example. The app updated its permission table while caches remain stale is another.

In a simple additive model, this can be expressed as:

```text
OldPermissions = permissions derived from all still-valid old bindings
NewPermissions = permissions derived from all newly approved bindings

ToRevoke = OldPermissions − NewPermissions
ToGrant  = NewPermissions − OldPermissions
ToKeep   = OldPermissions ∩ NewPermissions
```

This illustrates the delta, not a complete formula for all systems. With ABAC, deny-overrides, inherited permissions, or resource conditions, apply the corresponding policy evaluation rules.

In particular, do not remove a permission solely because one role was removed if another valid binding still grants it. Targets managing role memberships should sync justified memberships; targets managing direct entitlements must recompute the desired entitlement set.

### 2.3. Duty-transfer example

Assume all roles below are scoped to the same business unit:

| Role binding | Before change | After change |
| --- | --- | --- |
| `finance_reader` | Yes | Yes |
| `invoice_approver` | Yes | No |
| `procurement_editor` | No | Yes |

Assume `finance_reader` allows viewing invoices, `invoice_approver` allows viewing and approving invoices, and `procurement_editor` allows viewing and editing purchase orders. Required outcomes are:

| Action | Expected outcome |
| --- | --- |
| View invoices in assigned unit | Continues permitted via `finance_reader` |
| Approve invoices | Denied |
| View and edit purchase orders in assigned unit | Permitted after approval and application |
| Access data in another unit | No unintended access arises |

Checking only that the new role exists is insufficient. Verify both lost capabilities and scope boundaries.

## 3. Places that must receive the change

```mermaid
flowchart TD
    A[Business change] --> B[Approval and desired-state calculation]
    B --> C[Persist change version and event]
    C --> D[Directory and groups]
    C --> E[Connectors to applications]
    C --> F[Policy store and authorization caches]
    C --> G[Session and token management]
    D --> H[Authorization enforcement points]
    E --> H
    F --> H
    G --> H
    H --> I[Readback and allow/deny verification]
    I --> J[Reconcile and close change]
```

Each branch may run at a different speed. Directory uses push, a SaaS pulls updates via connector, and a legacy app syncs periodically. Thus, know specifically which systems hold permission copies and which access paths rely on each copy.

| Component | Questions to answer |
| --- | --- |
| Business source | Which change is authoritative, and when does it take effect? |
| Directory or IdP | Have new groups and attributes been written? |
| Application permission store | Were old permissions removed from the target account? |
| Cache | How long can stale permission entries still be served? |
| Tokens and sessions | Which permission claims are requests relying on for acceptance? |
| Background jobs | Do jobs use permissions captured at creation or re-check at run time? |
| Logs and reconciliation | Is there evidence confirming each target enforces the new state? |

SSO facilitates logging in across applications, but does not ensure every app updates permissions or terminates local sessions when roles change at the IdP.

## 4. Controlled propagation workflow

### 4.1. Identify stable identity and authoritative sources

Changes must attach to a stable identifier and the right tenant. Emails or display names can change; using them as sole keys risks updating the wrong account.

Clarify which source decides which attributes and permissions. HR can confirm department, while large disbursement approval still requires business-owner approval. Connectors must not treat every department change as sufficient basis to auto-grant privileges.

Minimum request fields typically include identity, old and new roles or scopes, effective time, justification, approvers, and a traceable change ID.

### 4.2. Compute target state and check conflicts

Recompute desired state from still-valid bindings, including direct grants and governed exceptions. Temporary permissions should carry explicit expirations rather than persisting indefinitely across team transfers.

Before granting new permissions, check separation of duties. For instance, purchase request creator and approver may not be the same person. If new and old roles conflict, "grant first, revoke later" can open an invalid permission window.

Effective timing matters too. A change effective tomorrow should be scheduled and re-checked at execution time; do not emit events today that inadvertently grant access early.

### 4.3. Persist changes and emit events reliably

A common risk is committing new state to the database while event publication fails. The admin UI shows the new state while targets remain unaware of the update.

A common pattern is the **transactional outbox**: persist desired state and event records in the same database transaction. Another process reads the outbox and delivers events to consumers. This couples data persistence with emission intent; it does not by itself guarantee exactly-once delivery or successful consumer handling.

Events may carry a desired-permission snapshot or instruct consumers to fetch the current snapshot. Illustrative example:

```json
{
  "eventId": "evt-8421",
  "changeId": "chg-619",
  "subjectId": "person-1842",
  "tenantId": "company-a",
  "authorizationVersion": 28,
  "desiredBindings": [
    {"role": "finance_reader", "scope": "business-unit-south"},
    {"role": "procurement_editor", "scope": "business-unit-south"}
  ]
}
```

This is an illustrative structure, not a mandatory protocol schema. Role lists carry meaning only within the agreed management scope. A connector managing two groups must not use that snapshot to wipe groups outside its ownership.

### 4.4. Apply in risk-appropriate order

No single order fits every scenario:

- For sensitive access or conflicting roles, prioritize blocking old permissions and verifying revocation before allowing new ones.
- For non-conflicting roles, organizations may accept a brief approved, time-bounded overlap.
- For apps supporting atomic permission-set replacement, update the full set in one transaction inside that app.

Atomicity inside one app does not create an atomic transaction across directories, SaaS, and internal services. If one target fails, record partial completion and continue resolving the remainder.

Do not restore old roles just to make all targets "consistent" when adding a new role fails. Restoring baseless access introduces extra risk; recovery should follow current desired state and business policy.

### 4.5. Read back and confirm effective access

A connector response saying "request accepted" is not proof permissions are enforced. After updating, read back target state and, where appropriate, test authorization decisions via test identities or non-destructive checks.

Close a change only once mandatory targets meet completion criteria. Unverified targets stay in waiting or error states with an assigned owner and resolution deadline.

## 5. Tokens, sessions, and caches: where old permissions linger

### 5.1. Access tokens hold permissions captured at issuance

If an access token embeds role claims and services check only signature and expiry, updating roles in the database does not alter tokens sitting on user devices. Old tokens remain accepted until expiry or rejection by an extra check.

Design options include short-lived tokens, live status lookups, authorization-version checks, revocation lists, or re-authentication before sensitive actions. Each choice must execute on actual access paths; merely embedding a version field in a token does not invalidate old access.

For instance, a token carries `authorizationVersion=27` while current state is `28`. A service spots the mismatch only if it fetches a sufficiently fresh version and compares before deciding. If it reads a stale version cache, cache TTL still sits inside the revocation window.

Revoking refresh tokens blocks using that refresh token for subsequent tokens where revocation is supported. It does not automatically invalidate issued access tokens or terminate standalone sessions across every app.

### 5.2. Application sessions can cache copies of roles

An app may copy roles into a server session at login and reuse that copy throughout the session. When roles change, the app needs ways to refresh sessions, flag sessions for re-evaluation, or terminate sessions per risk level.

Logging out of the IdP may not close local app sessions lacking corresponding coordination. Thus, revocation design must inventory both IdP sessions and target app sessions.

### 5.3. Caches require proper scope keys and staleness bounds

Authorization caches should key on every dimension affecting decisions: tenant, subject, resource, action, and policy version. Keying solely by `userId` risks reusing wrong decisions across tenants or scopes.

Combine event-driven invalidation with bounded TTLs. Events speed updates; TTLs cap exposure if events drop. Account for both "allow" decision caches and version caches relied upon by checks.

If revocation strictness exceeds token or cache lifetimes, architecture must add explicit checks or blocking controls. Instant revocation cannot be promised simply by shrinking directory sync intervals.

### 5.4. Running and queued jobs

An export job queued while the user held access might execute after the role was stripped. Systems must define where permissions re-check: intake, execution start, before sensitive steps, or before delivering results.

In long flows, checking at one point does not protect subsequent steps. Conversely, revoking access cannot reclaim data already downloaded. Distinguish blocking future access from handling consequences of past access.

## 6. Handling duplicate, out-of-order, and dropped events

### 6.1. Idempotency

Infrastructure may deliver the same event multiple times. Re-applying a version must not duplicate memberships, accidentally extend temporary grants, or repeat side effects.

`eventId` helps deduplicate events, though designs must also cover crashes occurring after target writes before local result persistence. Desired-state "converge to set" operations are generally easier to make idempotent than unconditional add/remove commands.

### 6.2. Versioning and ordering

Suppose version 28 removes approval rights, while version 27 arrives late and re-grants them. Deduplicating by `eventId` will not stop this because they are two distinct events.

With full snapshots inside managed scope, adapters can discard older versions and converge on the latest. With delta-only events, intermediate versions must not be skipped indiscriminately: needed changes could be lost. When detecting gaps, reload the snapshot or replay missing changes per chosen contract.

Version checks and writes must coordinate. If two workers both read "current version 26" and write 28 then 27, an initial check alone lets stale data overwrite newer state. Depending on target support, use conditional updates, per-identity-and-tenant serialization, or a single writer adapter. Also guard against out-of-band writers; reconciliation remains necessary to detect drift.

### 6.3. Retries and reconciliation

Retries should distinguish transient failures, like timeouts or rate limits, from configuration issues, like bad account mappings or missing connector privileges. Backoff and caps prevent overloading targets.

Timeouts create uncertainty: the target may have applied the change despite the lost response. Reading back or retrying idempotent operations is safer than assuming the call never ran.

Error queues retain unapplied changes, but do not replace alerting and ownership. Never mark the entire workflow complete merely because a failed event moved to a dead-letter queue.

Periodic reconciliation compares desired state against observed state to catch dropped events, direct out-of-band grants, or lingering old access. When remediating drift, separate connector-managed permissions from approved exceptions; never mechanically delete out-of-scope permissions.

## 7. Revocation deadlines and completion evidence

Operational requirements should specify "which permission must lose effectiveness at which target within how long." Setting targets only for event-emission latency is insufficient.

Define milestones:

```text
t0 = timestamp change must take effect
t1 = timestamp effective desired state was saved
t2 = timestamp target confirmed application
t3 = timestamp verification confirmed access path denies old permission

Verified revocation latency = t3 − t0
```

For scheduled changes, plans may be saved before `t0`; separate planning time from actual state-transition time. Where `t3` cannot be observed directly, report evidence limitations and staleness bounds of the mechanism used.

Requirements scale with risk. Admin or payment-approval access may need fast blocking on mandatory paths routed through that enforcer, while low-sensitivity read access may tolerate slower convergence. Central blockers do not cover direct access paths or offline services that bypass them.

Useful metrics include per-target revocation latency, overdue changes, excess permissions caught by reconciliation, open connector errors, and fully verified change rates. Track grant and revocation directions separately so fast provisioning never masks slow revocation.

Change logs should link business requests to per-target outcomes: requester and approver, identity and tenant, before/after role and scope, version, effective timestamp, attempts, and readback outcomes. Tokens or authentication secrets need not be logged to prove process integrity.

## 8. Example role transfer with a partial failure

Lan transfers duties at 09:00. New desired state keeps `finance_reader`, drops `invoice_approver`, and adds `procurement_editor`. Policy mandates revoking invoice approval before enabling the new role.

1. System saves version 28 and event in one transaction. Change status becomes applying.
2. Invoice app removes the approval binding; app sessions and caches update per design. Readback plus action checks confirm Lan can no longer approve.
3. Connector granting the procurement role calls the target and times out. Change remains incomplete; system lacks evidence the new role applied.
4. Adapter reads back the target, finds the earlier request actually succeeded, and records the applied version rather than creating a duplicate binding.
5. Final checks confirm Lan can view invoices, cannot approve invoices, can edit purchase orders in the right scope, and is denied in other units. Only after all mandatory targets pass does the change close.

If step 2 fails, do not proceed with granting conflicting roles just to finish fast. Hold in error status, alert against revocation deadlines, and apply designed containment controls. If step 4 confirms the new role is absent, retry under current desired state; never re-grant the old approval role.

## 9. Common mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Only add new roles | Movers accumulate privileges over time | Compute both permissions to remove and to keep |
| Only edit roles at IdP | SaaS permissions, sessions, or caches stay stale | Inventory permission copies and enforcement points |
| Compare role names, ignore scope | Users keep access in old scope | Sync full role and scope bindings |
| Assume JWTs auto-update after role changes | Old tokens remain accepted | Design lifetime bounds or live status checks |
| Deduplicate events only, ignore versions | Stale events re-grant removed permissions | Enforce versioning and application ordering |
| Mark success on API "accepted" | Target work may not have run yet | Distinguish acceptance, application, and verification |
| Restore old roles when adding new role fails | Baseless access reappears | Recover toward latest desired state |
| Reconcile only for missing permissions | Excess permissions go undetected | Check both missing and excessive access |

## 10. Design self-check

When reviewing a role-change propagation system, test these scenarios:

- A permission comes from two roles, then only one role is removed: is the still-justified permission preserved accurately?
- Role name stays the same while scope shifts to another unit: is the old scope revoked?
- User keeps calling APIs with a token or session created before the change: at what point are sensitive actions blocked?
- An event delivers twice, or a newer version arrives before an older one: is the final state right?
- Connector wrote successfully but lost the response: is the next run safe?
- A target stays down past the revocation deadline: who gets alerted and what containment applies on that access path?
- Admin directly grants an out-of-band permission: on what basis does reconciliation distinguish drift from a valid exception?

A reliable role change propagation mechanism must answer both: **which new permissions did the user receive** and **from what exact point can they no longer exercise old permissions**. Proof lives at authorization enforcement points, not solely in central role tables.
