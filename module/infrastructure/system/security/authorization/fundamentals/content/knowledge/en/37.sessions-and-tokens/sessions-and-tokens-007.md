# Session privilege change — handling sessions when access privileges change

## Learning objectives

After this lesson, you can:

- Explain why an active login session or unexpired access token does not prove a user still holds previously granted permissions.
- Distinguish **privilege changes** (roles, permissions, tenants, ACLs) from **authentication assurance changes** (re-login, multi-factor authentication, step-up authentication).
- Design permission updates, invalidation of stale sessions, and session ID/token re-issuance when privileges increase or decrease.
- Enforce authorization checks on the server and test permission revocation, tenant switching, concurrency, and session fixation scenarios.

## 1. What is a session privilege change?

A **session privilege change** occurs when the set of permissions or privilege level applied to an access session changes while the user remains logged in. Changes may be triggered by the user, an administrator, or automatically by the system.

Examples:

- An employee is granted payment approval permission, then has it revoked upon transferring departments.
- A standard user is assigned the `admin` role or downgraded to `viewer`.
- A member is removed from tenant `org-a` while still keeping open browser tabs and old tokens.
- A user completes MFA for a sensitive transaction, and then the elevated assurance window expires.
- A document owner revokes edit permission from a collaborator.

When handling these events, separate three concepts:

| Concept | Question answered | Example |
| --- | --- | --- |
| **Authentication** | Who is making the request? | Session belongs to user `u-17`, who just completed MFA |
| **Authorization** | What can the subject currently do to which resource? | `u-17` can `invoice:approve` in `org-a` but cannot approve invoices they created |
| **Session/token lifecycle** | Is the login credential still valid, and does it need rotation or revocation? | New session ID after privilege elevation; old refresh tokens revoked |

**A valid login does not mean every action is permitted.** A session can remain active while `invoice:approve` permission has been revoked. Conversely, assigning a new role does not automatically prove the current session meets the authentication assurance required to exercise that role.

## 2. Why do privilege changes create risk?

Consider an order management application:

| Time | Event | What must happen |
| --- | --- | --- |
| 10:00 | Binh logs in with `order:refund` permission in tenant `shop-a` | Binh can issue refunds per current policy |
| 10:05 | Administrator revokes Binh's `order:refund` permission | Permission store is updated; all new requests must see updated permissions |
| 10:06 | Binh submits a refund request using the cookie or JWT issued at 10:00 | Server rejects despite cookie/JWT not having expired |
| 10:10 | Binh accesses the order history page, which remains readable | Server allows only actions still permitted |

If the backend checks a `role` embedded in the 10:00 JWT and ignores the current permission source, Binh can continue issuing refunds until the token expires. If the backend caches `ALLOW` decisions or the session holds a stale permission snapshot, the same issue occurs.

A privilege change event can lead to:

1. **Stale privileges:** session/token continues reflecting old permissions after revocation.
2. **Session fixation:** a session ID existing prior to login or privilege elevation remains usable afterward; anyone knowing the old ID can exploit the elevated session.
3. **Unintended privilege escalation:** new permissions are usable immediately without MFA, approval, or separation-of-duties checks.
4. **Cross-tenant access:** user switches tenants while tokens, cookies, or caches retain the previous tenant context.
5. **Race condition:** a sensitive operation is authorized before permission revocation, but finishes executing after permissions changed.

## 3. Categorizing privilege change scenarios

Not every change requires identical session handling.

| Event | Goal | Typical appropriate handling |
| --- | --- | --- |
| **Privilege increase** (member → admin) | Prevent hijacking of old sessions; ensure strong enough authentication assurance | Step-up/re-authentication when needed; issue new session ID; evaluate new permissions on server; revoke old sessions or tokens per policy |
| **Privilege reduction or revocation** (admin → viewer) | Terminate old permissions within committed revocation lag | Update permissions in trusted source; invalidate permissions tied to old sessions/tokens; re-check before sensitive operations |
| **Account lock, forced logout** | Halt all access | Revoke all related sessions and refresh tokens; block unexpired access tokens via server/revocation checks if immediate effect is needed |
| **Tenant switch or membership change** | Maintain tenant data isolation | Verify new tenant, update session binding/permission version; check tenant permissions on every request |
| **Object ACL/ownership change** | Prevent old sessions from bypassing object-level permissions | Re-evaluate resource permissions; invalidate cached authorization decisions |
| **MFA completed or expired** | Require strong enough authentication assurance for sensitive actions | Record assurance level and timestamp on server, rotate session ID upon elevation; deny when step-up has expired |

**Distinguish the two streams of change:** role/ACL changes typically come from permission administration; authentication level changes come from identity verification. A request like transferring funds may require **both current permission and recent MFA**.

## 4. Secure handling principles

### 4.1. Server holds the authoritative permission source

Applications should store current permissions in an authoritative place: membership database, role assignments, policy store, ACLs, or authorization service. Sessions and tokens may carry identifiers and routing metadata, but **previously issued permission claims must never be assumed current by default**.

For example, a token containing `{"roles":["admin"]}` can still carry a valid signature after the `admin` role is revoked. The signature proves the token was created by a trusted issuer and not altered; it **does not** prove the permissions inside remain unchanged.

For sensitive operations, the enforcement point must rely on current authorization decisions evaluating all of:

- **Subject:** which user or service account; whether still active.
- **Action:** specific operation such as `invoice:approve` or `role:assign`.
- **Resource:** specific invoice/account/document, its current state and owner.
- **Tenant:** which organization; whether the subject is still a member of that tenant.
- **Context:** time, authentication level, MFA, device, risk level, and applicable conditions.

Apply **deny by default** and enforce server-side checks at every critical execution point; hiding buttons on the frontend only improves UX.

### 4.2. Versioning permissions to detect stale sessions

A useful pattern is maintaining a **privilege version** or **security epoch** in a trusted data store. When roles/memberships change, increment the corresponding version **in the same transaction as the permission change**.

~~~text
User u-17, tenant shop-a:
  database.membershipVersion = 42  (updated when permission revoked)
  session.membershipVersion  = 41  (snapshot at session creation)

  Sensitive request:
    41 != 42 → session has stale permission context → reject or require refresh
~~~

A multi-tenant system may use a **per user–tenant** version, combined with a global version for account locks and relevant policy or ACL versions. Versions are only useful if updated accurately whenever a relevant authorization factor changes, and if requests read a sufficiently fresh version. Querying a high-lag replica to verify versions defeats this mechanism.

There are two approaches when detecting a stale session:

1. **Require session recreation:** reject the request, revoke or replace the session, then fetch permissions from current sources and require re-authentication when needed.
2. **Re-evaluate permissions directly:** verify the session remains valid, ignore the stale permission snapshot, load current permissions, and make a fresh decision.

Which option to choose depends on security and product experience requirements. In both cases, never return `ALLOW` using stale permissions simply because the session has not expired.

### 4.3. Regenerate session ID when privilege level increases

After login, re-authentication, or **session privilege elevation**, change the session ID to defend against session fixation. For apps using session cookies, trigger server-controlled ID regeneration:

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as API server
    participant S as Session store
    participant P as Policy/identity store
    U->>A: Request administrative action
    A->>P: Check current permissions and auth level
    P-->>A: Permitted, fresh MFA required
    A->>U: Prompt for step-up MFA
    U->>A: Complete MFA
    A->>P: Verify MFA and current permissions
    P-->>A: Valid
    A->>S: Revoke old ID, create secure new ID
    S-->>A: New Session ID
    A-->>U: Set-Cookie new ID; proceed with action
~~~

Understand the difference between two cases:

- **Administrator assigns a new role to another user:** must update the permission source, invalidate stale permissions, and force affected sessions to re-evaluate. Do not automatically upgrade old sessions into high-assurance sessions.
- **The user themselves completes MFA and elevates session authentication level:** rotate the session ID and update assurance metadata, such as `auth_time`/`mfa_verified_at`, in the trusted session store.

Creating a new ID is insufficient if the old ID stays usable: invalidate or transition the session securely while controlling concurrent operations. Session cookies need `Secure`, `HttpOnly`, appropriate `SameSite`, and tight `Path`/`Domain` scoping; privilege-changing endpoints need CSRF protection. These configurations help protect sessions but do not replace authorization checks.

### 4.4. Privilege revocation must apply to all affected sessions

A user may be logged in across multiple browsers, mobile apps, or devices. When revoking high privileges or locking an account, define the blast radius: current session only, all sessions of the user in the tenant, or all sessions across all devices.

Do not merely clear cookies in the active browser: cookies on other devices and issued refresh tokens can still work. Nor should you just publish a "clear cache" event and consider revocation done: an instance may receive the event late or temporarily lose connectivity.

A resilient workflow can combine:

1. Writing the permission change and bumping the security version in the trusted data store.
2. Updating the list of sessions/refresh tokens to revoke or marking sessions stale.
3. Emitting cache-refresh and UI-change events via a reliable outbox; events serve as an optimization, **not the sole safety barrier**.
4. Ensuring sensitive endpoints check current version/permissions, even if events arrive late.
5. Storing audit events for permission grants/revocations and post-revocation denials.

## 5. How server-side sessions, JWTs, and refresh tokens handle changes differently

| Mechanism | What changes when permissions change? | Implementation notes |
| --- | --- | --- |
| **Server-side session** | Update, delete, or recreate session in store; can compare security epoch | Fast revocation depends on all servers querying the store/version consistently |
| **Self-contained JWT access token** | Claims signed at issuance **do not update** when roles change | For immediate revocation, query current permissions/epoch, introspection, or denylist at enforcement points; waiting for `exp` is insufficient |
| **Refresh token** | Token can be exchanged for a new access token | Revoke or rotate refresh tokens within the proper scope; on refresh, check current account and permissions |
| **Opaque access token + introspection** | Status is looked up at the authorization server | Can stop token validity quickly if backends actually introspect and meet consistency requirements |

**Example:** A JWT issued at 09:00 expires at 09:15 and carries `scope: "invoice:approve"`. The role is revoked at 09:02. If the resource server checks only signature and `exp`, stale privileges can be used for nearly 13 more minutes. Short-lived access tokens **reduce exposure**, not guarantee immediate revocation.

One approach is comparing the token's `securityVersion` against the current server-side version. Another is querying a fresh authorization decision right when executing sensitive actions. Design must account for lookup cost, caching, cross-region replication lag, and network failures.

**Refresh token rotation** limits reuse of stolen refresh tokens, yet does not replace revoking associated refresh tokens when an account is locked or security privileges change. When revoking, identify affected token families/devices; global revocation is often appropriate when session hijacking is suspected.

## 6. Sample implementation flow

Suppose a user holds a server-side session bound to an active tenant. Two operations must coordinate:

**A. Changing roles:** update membership and increment version via a reliable transaction.

**B. Handling requests:** compare session version against current permissions before permitting the operation.

The TypeScript code below is **pseudocode describing component responsibilities**, not a drop-in runnable library:

~~~ts
type Session = {
  id: string;
  userId: string;
  tenantId: string;
  membershipVersion: number;  // Recorded at session creation/refresh
  mfaVerifiedAt?: number;     // Recorded by server, in milliseconds
};

async function changeRoles(
  actorSession: Session,
  targetUserId: string,
  tenantId: string,
  newRoles: string[]
) {
  await db.transaction(async tx => {
    // Check the actor's own permissions using current data,
    // within the tenant context and appropriate transaction locks.
    const decision = await tx.policy.evaluateFresh({
      subjectId: actorSession.userId,
      action: "membership:update_roles",
      tenantId,
      resourceId: targetUserId
    });
    if (decision !== "ALLOW") throw new ForbiddenError();

    await tx.memberships.replaceRoles(targetUserId, tenantId, newRoles);
    // Bump version in the same transaction so new requests detect changed permissions.
    await tx.memberships.incrementSecurityVersion(targetUserId, tenantId);
    await tx.outbox.enqueue("membership.changed", {
      userId: targetUserId,
      tenantId
    });
  });
}

async function authorizeRequest(
  sessionId: string,
  action: string,
  resourceId: string
) {
  const session = await sessions.load(sessionId);
  if (!session) throw new UnauthorizedError();

  // Must read version from a source strongly consistent with role updates.
  // If unreadable, deny sensitive requests rather than passing them through.
  const currentVersion = await db.memberships.getSecurityVersionConsistent(
    session.userId,
    session.tenantId
  );
  if (session.membershipVersion !== currentVersion) {
    await sessions.revoke(session.id);
    throw new UnauthorizedError("SESSION_PRIVILEGES_CHANGED");
  }

  const decision = await policy.evaluateFresh({
    subjectId: session.userId,
    tenantId: session.tenantId,
    action,
    resourceId
  });
  if (decision !== "ALLOW") throw new ForbiddenError();

  return session;
}
~~~

In a real application, standardize errors and implement checks for locked accounts, session expiration, CSRF, required MFA levels, policy/ACL versions, role assignment constraints, and role-granting authority. Membership version checks **cannot replace** those validations. Especially if the actor's own role changes concurrently with a role-update request, locking/transactional conditions must prevent executing operations with revoked permissions.

After detecting a stale session, the system may require re-login, or re-issue a session through an approved flow after authenticating the right user and loading fresh permissions. Never silently create an elevated session solely because an old cookie remained valid.

### Requiring recent MFA for a sensitive operation

The `payment:approve` permission is insufficient if policy requires MFA verification within the past 5 minutes:

~~~ts
function requireRecentMfa(session: Session, now = Date.now()): void {
  const verifiedAt = session.mfaVerifiedAt;
  const maxAgeMs = 5 * 60 * 1000; // Policy example, not a universal constant

  if (
    verifiedAt === undefined ||
    verifiedAt > now ||
    now - verifiedAt > maxAgeMs
  ) {
    throw new StepUpRequiredError();
  }
}

// Upon MFA success, the server records the verification timestamp and
// securely regenerates the session ID; the client must never set mfaVerifiedAt.
~~~

Beyond `requireRecentMfa`, the endpoint must still verify role, tenant, resource, and business rules (e.g., approver is not the creator). Having "fresh MFA" does not itself grant additional permissions; it only satisfies an authentication assurance condition.

## 7. Permissions changing while tasks are running

A subtle issue is **time-of-check to time-of-use (TOCTOU)**: the server checked `ALLOW`, then permissions were revoked before the operation actually completed.

Example: a user clicks "export all data" at 11:00 and the job is queued; at 11:01 an admin revokes permissions; at 11:10 a worker begins exporting the file. If the worker trusts the 11:00 check, the decision is stale.

For sensitive asynchronous tasks:

- Check permissions upon receiving the request **and** right before the worker executes.
- Persist requester identity, tenant, action, resource, and relevant policy details to re-evaluate, rather than storing a permanent `isAuthorized=true` flag.
- Define handling if permissions are revoked mid-flight: halt the task, cancel uncommitted side effects, or use pre-defined scoped, time-bounded, revocable delegation mechanisms.
- For updates to funds, roles, or critical data, combine permission checks and updates inside transactions or appropriate concurrency controls to block concurrent changes.

Long-lived connections such as WebSockets, subscriptions, or streams must also have mechanisms to re-evaluate or disconnect when permissions change. Checking only at initial connection time is inadequate for sensitive data.

## 8. Common design mistakes

| Mistake | Why it is dangerous | Improvement |
| --- | --- | --- |
| Treating `role` in long-lived JWTs as always current | Role revocation does not affect old tokens | Query permission source/epoch or introspect at sensitive points |
| Updating roles in DB without checking live sessions | Old sessions continue operating with permission snapshots | Version and invalidate/re-evaluate sessions |
| Elevating roles while keeping the same session ID | Amplifies impact of session fixation | Regenerate session ID after elevated authentication |
| Changing roles on one device and only clearing cookies there | Other devices retain live sessions | Revoke or mark stale all affected sessions |
| Trusting client-sent `tenantId`, `isAdmin`, or `mfaVerifiedAt` | Clients can self-assert escalated privileges | Read identity, membership, MFA, and tenant from server |
| Protecting actions only in the UI | APIs remain directly callable | Check on the backend, close to execution points |
| Caching permissions until token/session expires | Creates an access window with revoked permissions | Risk-based TTLs combined with versions and invalidation |
| Falling back to stale cache `ALLOW` when policy store fails | Turns infrastructure outage into privilege escalation | Fail closed for sensitive actions; log error |
| Checking only when enqueueing jobs | Workers act on stale decisions | Re-check right before executing side effects |

## 9. Testing and observability

Testing must prove that **permission changes while sessions/tokens are alive** are accurately reflected at every enforcement point.

### Minimum test scenarios

1. **Admin revocation:** log in with admin role, perform a valid request, revoke role, resend same cookie and access token; admin API must deny within the revocation latency target.
2. **Admin grant:** from a low-privilege session, assign admin role then attempt a privileged action; if policy requires MFA/new session, old session must not bypass that requirement.
3. **Session fixation:** retain a copy of the old session ID, perform login or step-up, attempt reusing the old ID; old ID must not access the newly elevated session.
4. **Multiple devices:** log in simultaneously on web and mobile, then lock the account; both devices and refresh tokens must honor the revocation policy.
5. **Tenant switch:** create session for `org-a`, remove membership from `org-a`, switch context to `org-b`; zero cross-tenant data or privilege leakage.
6. **ACL change:** document view permission revoked while session remains unexpired; document read API must evaluate the updated ACL.
7. **Distributed failures:** delay invalidation events, simulate cache errors and replica lag; sensitive operations must never be allowed with revoked permissions.
8. **Race condition:** concurrently run a role-update request and a sensitive action request; behavior must satisfy defined ordering/transactional rules.
9. **Async jobs:** enqueue export, revoke permissions before worker runs; worker must enforce execution-time policy.
10. **Expired MFA:** holding the proper role while elevated auth timestamp exceeded max age; API must require step-up.

### Operations and auditing

Events requiring audit trails: who changed whose permissions, affected tenant/resource, before/after permissions (at appropriate detail), timestamp, permission version, and allow/deny outcome. On sensitive requests, log safely **hashed or truncated** session/token identifiers, action, resource, decision, and denial reason; never log raw cookies, bearer tokens, refresh tokens, or OTP codes.

Measure **privilege revocation latency** from when a change commits until all enforcement points reject stale permissions. This metric matters more than whether cache-clear events appeared to send successfully.

## 10. Scenario exercise

A SaaS system issues 60-minute JWT access tokens and 30-day refresh tokens. JWT claims include `role` and `tenantId`. An administrator revokes the `billing-admin` role, yet the backend continues granting permissions from JWT claims. Additionally, when an employee completes MFA to approve payments, the app keeps the same session ID.

Answer the following:

1. For how long can the user continue making unauthorized payments if the backend only verifies signature and `exp`?
2. To make permission revocation effective immediately at the payment API, how would you change permission checking?
3. How should refresh tokens and sessions on other devices be handled?
4. Why must the session ID change after elevating authentication assurance?
5. List at least three test cases proving the new design works.

**Reference hints:** the access token can retain stale permissions until expiration (up to nearly 60 minutes from issuance, depending on when revocation occurs). Current permissions/epochs or token introspection must be checked at sensitive APIs, paired with policies revoking related refresh tokens and sessions, regenerating session IDs after MFA, and testing mid-session revocation, multiple devices, and reuse of old IDs.

## 11. Takeaways

A privilege change event must affect **subsequent authorization decisions**, even when sessions or JWTs have not expired. When privileges increase, enforce authentication assurance levels and rotate session IDs appropriately to prevent session fixation. When privileges decrease, revoke or re-evaluate stale permissions across all relevant enforcement points.

In distributed systems, session rotation, permission versioning, token revocation, policy evaluation, and execution-time checks work together; no single cookie deletion or claim update can replace the full mechanism.
