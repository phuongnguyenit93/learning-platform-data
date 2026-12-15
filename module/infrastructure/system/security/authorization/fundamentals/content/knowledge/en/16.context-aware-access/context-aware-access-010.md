# Context Changing Between Sessions: Never Fix Permissions at Login Time

Lan logs into the document management system at the office at 09:00. At that moment Lan is an `editor` in tenant `T1`, using a verified device and having just completed MFA. At 10:00, an administrator revokes the `editor` role; at 10:05, Lan reopens a document in an unclosed tab. If the API still assumes **“logged in at 09:00 means permitted to edit for the entire session”**, the revoked permission remains effective.

**Context-aware access** requires evaluating authorization decisions using information **valid at request time**, not solely the state at session creation. Context can change **across different sessions** (corporate laptop vs personal phone, yesterday's session vs today's session), and **within a single open session** (MFA loses freshness, document gets locked, membership is revoked). Without a new login event, a different authorization decision may still be needed.

The **Context Changing Between Sessions** lesson belongs to the **Context-aware access** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It applies the **subject – action – resource – context** model, distinguishing identity authentication from permission granting; combining RBAC, ABAC, object/tenant permissions, server-side enforcement, policy management, auditing, and access vulnerability testing.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **authentication session**, **login-time context**, **per-request context**, and **authorization decisions**.
2. Classify which factors can change between or within sessions: role/tenant, resource, MFA timing, device state, risk level, policy, and revoked permissions.
3. Design RBAC + ABAC rules checking **the right time, right tenant, and right resource** using trustworthy data.
4. Handle **step-up authentication**, caching, revocation, long-running requests, background jobs, and TOCTOU scenarios without granting access by default.
5. Write illustrative checks in TypeScript, construct audits, and test context changes across sessions.

## 2. What Is a Session and What Does It Not Prove?

An **authentication session** represents the user's authenticated state per the application's mechanism, typically linked to a session cookie, access token, or server-side session record. A session may hold `subjectId`, `sessionId`, login timestamp, expiration timestamp, revocation status, and evidence of strengthened authentications.

A session **is not itself a permanent license** to read/edit any resource. Authorization answers more specific questions:

```text
Is the session still valid?                => Tells us who may be requesting
Has document:update permission in tenant?  => Must evaluate against active grants
May edit specific document DOC-42?         => Must check object/context/policy
Do current conditions still hold?          => Must verify when request runs
```

For example, a user holds a valid token yet was removed from tenant `T1`: authentication may remain valid, yet requests to access `T1` data must be denied once the permission change takes effect under the revocation policy.

### 2.1. Three Timestamps Never to Confuse

| Milestone | Easily Available Info | Meaning for Permissions |
| --- | --- | --- |
| **Login (`t_login`)** | Identity, session, initial auth method, device at login | Authenticates session; does not guarantee context stays unchanged |
| **Request (`t_request`)** | Action, tenant/resource, current membership, risk signals, MFA freshness | Evaluates authorization conditions for the requested operation |
| **Execution/commit (`t_execute`)** | Resource state and permissions may have changed since check time | Must guard writes, exports, and jobs against stale decisions |

A request may start at 09:59 and commit at 10:01, right when a role is revoked or document ownership transfers. Checking at `t_request` **does not automatically guarantee** conditions at `t_execute` still hold; transactions, conditional updates, or re-evaluation are needed where appropriate.

### 2.2. “Between Sessions” vs “Within the Same Session”

| Case | Example | Why Can the Decision Differ? |
| --- | --- | --- |
| **Two sessions of the same user** | S1 on managed laptop, S2 on personal phone | Device/MFA evidence and risk states differ |
| **Two sessions at different times** | S1 yesterday, S2 today | Roles, policies, tenants, or data changed |
| **Two requests in the same session** | Export report right after MFA, then export again 30 minutes later | “MFA within 10 minutes” condition no longer met |
| **Permission changes while session is open** | User stripped of `editor` role while cookie remains unexpired | Permissions must update/revoke outside login lifecycle |
| **Resource changes while session is open** | Document moves from `draft` to `published` | `update` operation may be forbidden in the new state |

Therefore, never use a client-side variable like `const canEdit = true` computed once at login as the **security source of truth** for the whole usage period.

## 3. Context Attributes That Commonly Change

ABAC (*Attribute-Based Access Control*) evaluates info on **subject, action, resource, environment**. Attributes differ widely in stability:

| Attribute | Group | What Can Change? | Typical Trusted Source |
| --- | --- | --- | --- |
| `subject.active` | Subject | User is disabled | IAM/directory |
| `membership.role` | Subject/tenant | Downgraded from `editor` to `viewer` | Membership/RBAC system |
| `membership.tenantId` | Subject/tenant | Joins/leaves another tenant | Membership store |
| `resource.ownerId` | Resource | Document ownership transferred | Server repository |
| `resource.status` | Resource | `draft` → `published`/`archived` | Business database |
| `resource.classification` | Resource | `standard` → `restricted` | Data classification process |
| `devicePosture` | Environment | Device loses policy-compliant status | MDM/verified device |
| `networkRisk` | Environment | IP, network, risk assessment change | Trusted gateway/risk engine |
| `lastMfaAt` | Session/context | MFA grows older | Verified session/IdP |
| `policyVersion` | Policy | New rules or revocation rules published | PAP/policy registry |

**Not every attribute must be re-fetched from scratch on every request.** Caching or tokens can be used within approved bounds. However, you must know which attributes strictly require **freshness**, how invalidation works, and the **maximum window stale permissions remain effective** after a change.

### 3.1. Relatively Stable vs Dynamic Attributes

`subject.id` or `session.id` generally remain stable during a session. `role`, `tenant membership`, `resource.status`, MFA freshness, and policies can change. Never conclude “because `subject.id` has not changed, every `ALLOW` result stays unchanged.”

Even a slow-changing attribute like `department` requires a trusted source if used in permission decisions, because a department transfer can alter access between two logins.

### 3.2. Do Not Rely on Easily Spoofed Information

Never use client-provided fields like `X-Trusted-Device: true`, `risk=low`, `mfaFresh=true`, `role=admin`, or `tenantId=T1` to **self-attest** security conditions. IP addresses must come from trusted proxy configurations; `X-Forwarded-For` headers must never be trusted unconditionally. MFA timestamps must come from the IdP or verified session; device state needs evidence with appropriate authentication/inspection mechanisms.

Signals like location, IP, or risk score can be imprecise, shift abruptly, or be affected by VPNs. Use them according to designed policy without claiming any single signal proves a user holds or lacks business permissions.

## 4. Scenario: Same User, Two Sessions, Four Decisions

Suppose Lan is an `editor` in tenant `T1`, and also holds `document:export` permission via an explicit role grant. Illustrative policy:

```text
ALLOW document:update WHEN
    session is still valid
    AND T1 membership active, role includes document:update
    AND resource.tenantId = T1
    AND resource.ownerId = subject.id
    AND resource.status = draft AND NOT resource.locked

ALLOW document:export WHEN
    all document read permission conditions hold
    AND role includes document:export in tenant
    AND resource.classification = standard
    AND device posture passes
    AND risk level = low and assessment is fresh
    AND MFA verified within the last 10 minutes
```

| Time | Session / Device | Current Context | `update` | `export` |
| --- | --- | --- | --- | --- |
| 09:00 | S1, corporate laptop | `editor` role, Lan's draft, fresh MFA, compliant device, low risk | **ALLOW** | **ALLOW** if holding separate export right |
| 09:30 | S1, same laptop | MFA 30 minutes old, resource still draft | **ALLOW** | **DENY/STEP-UP** because MFA is no longer fresh |
| 09:35 | S2, personal phone | Fresh login/MFA yet device posture fails | May ALLOW if update policy omits device; per rules | **DENY** because device fails |
| 10:00 | S1 or S2 | Admin removes `editor` role | **DENY** | **DENY** if export permission also revoked |
| 10:05 | S1, unexpired cookie | `DOC-42` is now `published` | **DENY** | Depends on current export permissions and conditions |

**Key distinction:** role, permission, device, and MFA are **separate conditions**. Fresh MFA does not grant `document:export`; a valid role does not make a device compliant. Being logged into S1 does not let S2 inherit S1's risk or MFA check results, unless the system has an explicitly designed evidence-sharing mechanism.

### 4.1. Step-Up Authentication Does Not Self-Grant Permissions

When an export request fails the MFA freshness threshold, the PEP may return a **step-up required** outcome, guiding the user through MFA and then **re-evaluating the entire request**. While waiting for step-up, **do not export data**.

```mermaid
flowchart TD
    A[User requests export] --> B[PEP determines subject, action, resource]
    B --> C[PDP checks membership, ACL, and tenant]
    C --> D{Has business permission?}
    D -->|No| X[Do not execute]
    D -->|Yes| E{Device, risk, MFA still pass?}
    E -->|Yes| F[PEP executes per policy]
    E -->|MFA not fresh| G[Request step-up, do not execute yet]
    E -->|Device fails / error| X
    G --> H[MFA completes and is verified]
    H --> I[Re-evaluate entire request]
    I --> D
```

Never take an old `ALLOW` result plus “MFA succeeded” and allow by default if the role or resource changed during step-up.

## 5. Where and When Is Authorization Evaluated?

The **PEP (Policy Enforcement Point)** in the API/worker enforces decisions; the **PDP (Policy Decision Point)** evaluates policy; the **PIP (Policy Information Point)** provides current attributes; and the **PAP (Policy Administration Point)** manages policies and versions.

```mermaid
flowchart LR
    A[Session cookie / token] --> B[Server-side authentication]
    B --> C[PEP: action and resource]
    D[PIP: membership, object, device, MFA, risk] --> E[PDP]
    F[PAP: policy/version] --> E
    C --> E
    E --> G{Valid PERMIT?}
    G -->|No or error| H[PEP blocks and audits]
    G -->|Yes| I[PEP executes and checks conditions at commit]
```

Points where re-evaluation is typically needed:

1. **Every request to a protected resource** under an appropriate freshness policy; never blindly reuse a previous request's permit.
2. **After changes to role, membership, policy, or ACL**; open sessions must not keep old permissions by default.
3. **Upon significant context changes** such as device posture, risk signals, or stale MFA before sensitive operations.
4. **At asynchronous execution points**, e.g., a worker running an export after a delay; must re-check or use a validly scoped/time-bounded delegation.
5. **Close to write commit**, if owner, tenant, state, and permissions could change between check and write.

### 5.1. Authenticated Session and Permission Decisions Are Two Distinct States

You may allow a user to keep their session to continue reading authorized resources while **immediately losing** `document:update` after a role change. Not every policy change must force global logout; what matters is that the PEP never uses stale permission claims to execute requests.

Conversely, if a session is revoked due to account compromise, all requests relying on that session must be blocked under the defined authentication/revocation model. Depending on business needs, implement session revocation lists, short-lived access tokens, introspection, or server-side session checks. No single TTL design fits every system.

### 5.2. Freshness Limits and Caching

| Information | Example Strategy | Risk to Control |
| --- | --- | --- |
| Role/membership | Read from authoritative store or cache with invalidation/TTL | User leaves tenant yet retains old role |
| Policy | Use published version; check version/epoch | PDP/sidecar retains pre-revocation policy |
| MFA | Read timestamp from trusted session/IdP and compute age on server clock | Very old MFA still treated as “fresh” |
| Device/risk | Verified signals with operation-appropriate TTL | Device becomes non-compliant or risk rises |
| Resource/ACL | Query within tenant and check current object permissions | Owner/status/visibility changed after caching |

For example, if policy requires **revoking permissions within seconds**, relying on access tokens carrying roles for hours without re-checking will fail that requirement. If permission propagation relies on a 60-second TTL, acknowledge the **designed maximum stale-permission window** rather than claiming instant revocation.

## 6. TypeScript Example: Context Changes While Session Remains Valid

The code below illustrates a policy evaluator for tenant documents. `VerifiedSession`, `Membership`, `Document`, and `ContextSignals` must be constructed from **verified server sources**. This models decision logic, not a full identity/risk/MDM system.

```ts
type Action = "document:read" | "document:update" | "document:export";
type Role = "viewer" | "editor" | "exporter";

type VerifiedSession = Readonly<{
  sessionId: string;
  subjectId: string;
  authenticated: boolean;
  revoked: boolean;
  expiresAtMs: number;
  verifiedMfaAtMs: number | null;
}>;

type Membership = Readonly<{
  tenantId: string;
  subjectId: string;
  active: boolean;
  roles: readonly Role[];
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "tenant" | "private";
  classification: "standard" | "restricted";
  status: "draft" | "published" | "archived";
  locked: boolean;
}>;

type ContextSignals = Readonly<{
  nowMs: number;               // Server clock
  devicePosture: "trusted" | "untrusted" | "unknown";
  deviceCheckedAtMs: number | null;
  risk: "low" | "high" | "unknown";
  riskCheckedAtMs: number | null;
}>;

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string }
  | { effect: "STEP_UP_REQUIRED"; reason: "FRESH_MFA_REQUIRED" };

const rolePermissions: Readonly<Record<Role, readonly Action[]>> = {
  viewer: ["document:read"],
  editor: ["document:read", "document:update"],
  exporter: ["document:read", "document:export"],
};

function recent(
  observedAtMs: number | null,
  nowMs: number,
  maxAgeMs: number,
): boolean {
  return observedAtMs !== null &&
    Number.isFinite(observedAtMs) &&
    Number.isFinite(nowMs) &&
    observedAtMs <= nowMs &&
    nowMs - observedAtMs <= maxAgeMs;
}

function authorizeDocument(
  session: VerifiedSession | null,
  membership: Membership | null,
  action: Action,
  resource: Document,
  signals: ContextSignals,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  const now = signals.nowMs;

  // Never treat a token-bearing session as proof it has not been revoked.
  if (!session || !session.authenticated || session.revoked ||
      !Number.isFinite(now) || !Number.isFinite(session.expiresAtMs) ||
      now >= session.expiresAtMs) {
    return deny("INVALID_OR_EXPIRED_SESSION");
  }
  if (!membership || !membership.active ||
      membership.subjectId !== session.subjectId ||
      membership.tenantId !== resource.tenantId) {
    return deny("NO_ACTIVE_TENANT_MEMBERSHIP");
  }

  const hasPermission = (permission: Action): boolean =>
    membership.roles.some(role =>
      rolePermissions[role]?.includes(permission) === true
    );

  if (!hasPermission(action)) return deny("ACTION_NOT_GRANTED");
  if (resource.status === "archived") return deny("ARCHIVED_RESOURCE");
  if (resource.classification !== "standard") {
    return deny("RESTRICTED_DATA_NEEDS_SEPARATE_POLICY");
  }

  // Allowed to read tenant-shared documents or own documents.
  const canReadObject = resource.visibility === "tenant" ||
    resource.ownerId === session.subjectId;
  if (!canReadObject) return deny("OBJECT_READ_DENIED");

  if (action === "document:read") return { effect: "ALLOW" };

  if (action === "document:update") {
    if (resource.ownerId !== session.subjectId ||
        resource.status !== "draft" || resource.locked) {
      return deny("DOCUMENT_NOT_EDITABLE_BY_SUBJECT");
    }
    return { effect: "ALLOW" };
  }

  if (action === "document:export") {
    // Device and risk must come from verified sources, not body/headers.
    const deviceOk = signals.devicePosture === "trusted" &&
      recent(signals.deviceCheckedAtMs, now, 5 * 60_000);
    const riskOk = signals.risk === "low" &&
      recent(signals.riskCheckedAtMs, now, 2 * 60_000);
    if (!deviceOk || !riskOk) return deny("CONTEXT_NOT_TRUSTED_OR_STALE");
    if (!recent(session.verifiedMfaAtMs, now, 10 * 60_000)) {
      return { effect: "STEP_UP_REQUIRED", reason: "FRESH_MFA_REQUIRED" };
    }
    return { effect: "ALLOW" };
  }

  return deny("UNKNOWN_ACTION"); // Guard for malformed runtime input.
}
```

In this example:

- Role `editor` can edit yet does not automatically get export; role `exporter` can export yet does not automatically get edit.
- `read` and `update` remain constrained by object/tenant; role and valid session alone are **insufficient**.
- `STEP_UP_REQUIRED` is a **non-executing outcome** until MFA completes and re-evaluation runs.
- `devicePosture` and `risk` must be fresh enough per the illustrative policy windows. The 5-minute/2-minute/10-minute thresholds are **examples only**, and must be designed around risk and real revocation capabilities.
- Checking `session.revoked` is meaningful only when this state is **checked freshly per revocation requirements**, not a frozen login-time flag.

### 6.1. Same Session, Different Outcomes Over Time

```ts
const t0 = Date.parse("2026-11-28T02:00:00Z");
const session: VerifiedSession = {
  sessionId: "S1", subjectId: "lan", authenticated: true,
  revoked: false, expiresAtMs: t0 + 60 * 60_000,
  verifiedMfaAtMs: t0,
};
const membership: Membership = {
  tenantId: "T1", subjectId: "lan", active: true,
  roles: ["editor", "exporter"],
};
const document: Document = {
  id: "DOC-42", tenantId: "T1", ownerId: "lan",
  visibility: "private", classification: "standard",
  status: "draft", locked: false,
};

authorizeDocument(session, membership, "document:export", document, {
  nowMs: t0 + 3 * 60_000,
  devicePosture: "trusted", deviceCheckedAtMs: t0,
  risk: "low", riskCheckedAtMs: t0 + 2 * 60_000,
});
// ALLOW: role, tenant, object, device/risk, and MFA all pass.

authorizeDocument(session, membership, "document:export", document, {
  nowMs: t0 + 15 * 60_000,
  devicePosture: "trusted", deviceCheckedAtMs: t0 + 14 * 60_000,
  risk: "low", riskCheckedAtMs: t0 + 14 * 60_000,
});
// STEP_UP_REQUIRED: session is still alive yet MFA is over 10 minutes old.

authorizeDocument(session, { ...membership, roles: ["viewer"] },
  "document:update", document, {
    nowMs: t0 + 16 * 60_000,
    devicePosture: "trusted", deviceCheckedAtMs: t0 + 16 * 60_000,
    risk: "low", riskCheckedAtMs: t0 + 16 * 60_000,
  });
// DENY: update role was revoked even though session S1 has not expired.
```

These are three **input snapshots for three distinct requests**; the server must re-fetch/verify membership and context for each request per policy. Testing the function with a fresh membership argument does not itself provide real role-synchronization outside the app.

### 6.2. PEP at the Export Endpoint

```ts
// Pseudocode: identity, directory, resources, riskService, and audit
// are implemented separately, all queried on the server.
app.post("/tenants/:tenantId/documents/:id/export", requireAuthentication,
  async (req, res) => {
    try {
      const session = await identity.loadVerifiedSession(req.auth.sessionId);
      const resource = await resources.findWithinTenant(
        req.params.tenantId, req.params.id,
      );
      if (!resource) return res.sendStatus(404);

      const membership = await directory.currentMembership(
        session?.subjectId, resource.tenantId,
      );
      const signals = await riskService.getVerifiedRequestSignals(
        req.auth.sessionId, req, Date.now(),
      );
      const decision = authorizeDocument(
        session, membership, "document:export", resource, signals,
      );
      await auditAuthorization(req.auth.userId, resource.id, decision);

      if (decision.effect === "STEP_UP_REQUIRED") {
        return res.status(403).json({ code: "MFA_REQUIRED" });
      }
      if (decision.effect !== "ALLOW") return res.sendStatus(403);

      // Create controlled export; if job runs late, must re-evaluate.
      const job = await exportJobs.createScopedJob({
        subjectId: session.subjectId, tenantId: resource.tenantId,
        resourceId: resource.id, operation: "document:export",
      });
      return res.status(202).json({ jobId: job.id });
    } catch (error) {
      reportAuthorizationDependencyError(error);
      return res.sendStatus(503); // Fail closed, do not create export.
    }
  });
```

**This is integration pseudocode**, not a standalone runnable application. Production systems must handle errors **before and after** job creation, idempotency, and cases where a job was already created before an error returned; never assume every exception implies zero side effects. Workers must re-check authorization at execution time or use evidence designed with proper scope/expiry/revocation, never treating a `202` code as permanent data-export authority.

## 7. Permission Revocation and Concurrent Sessions

A person can maintain multiple logged-in sessions across devices. When a role is revoked, an account locked, or an export-ban policy published, the system must define **how all affected sessions are impacted**.

### 7.1. Difference Between Session Revocation and Permission Revocation

| Event | What Changed? | Expected Behavior |
| --- | --- | --- |
| Admin removes Lan's `editor` role in `T1` | Grant in tenant `T1` | No longer has `document:update` in `T1`, across both S1 and S2 |
| Lan is removed from tenant `T1` | Tenant membership | No longer has access to `T1` resources even while session stays alive |
| Session S2 flagged anomalous and revoked | Session S2 | Requests from S2 blocked; S1 governed by its own policy |
| Account globally disabled | Identity state | All sessions blocked per global revocation mechanism |
| Document transitions to `published` | Resource state | `document:update` blocked on that document |
| Policy tightens MFA requirement for export | Policy/action | New requests must satisfy the newly effective MFA condition |

Do not apply a blanket “log out everywhere” mechanism to every change unnecessarily, yet **never let another session keep revoked permissions** merely because it has not refreshed its token.

### 7.2. Self-Contained Tokens and Stale-Permission Windows

If a JWT carries claim `roles:["editor"]`, issued at 09:00 and expiring at 11:00, and the server reads only this claim without checking whether the role was removed at 10:00, the old privilege can persist until token expiry. Mitigations can combine:

- Short-lived tokens matched to security requirements.
- Session or token introspection, revocation lists, or session versions.
- Looking up current membership/ACL from authoritative server sources.
- Caches with TTLs/invalidation and fallback rules when revocation channels fail.
- Policy epochs/versions allowing the PEP to reject decisions from superseded policies.

**No strategy guarantees instant revocation if the PEP still reads stale permission sources unable to detect changes.** For high-risk operations, missing revocation data or trusted context must result in **no permit**.

### 7.3. Replay, Refresh, and Session Switching

A refresh token minting a new access token is never an excuse to skip checking current account status or active grants. Conversely, having just completed MFA does not exempt a session from checks until the next login. When a session's security context changes, safely update/re-verify, guard against fixation/replay, and record timestamps of verified evidence. These details reinforce authorization protection, yet never replace resource-level policies.

## 8. Context Caching, Performance, and TOCTOU

### 8.1. Cache Keys Are Not Just `userId`

A decision cache like `canAccess[subjectId] = true` is far too broad. Decisions can depend on:

```text
(subjectId, sessionId/assurance, action, tenantId, resourceId,
 policyVersion, membershipVersion, ACL/resourceVersion,
 relevant time/MFA/device/risk attributes)
```

Not every raw field must sit in the cache key; the crux is that every mutation capable of altering a decision must **be reflected** via key, TTL, or invalidation. When freshness cannot be guaranteed, avoid caching `PERMIT` for sensitive operations. Caching `DENY` also requires care to avoid retaining denials after permissions are validly granted.

### 8.2. Time Is a Continuously Changing Attribute

If a policy uses `lastMfaAt`, no database event is needed for an `ALLOW` decision to expire: server time advances on its own. For example, `MFA_age <= 10 minutes`: a permit computed at 09:09 **must not be cached past 09:10** if MFA completed at 09:00.

Similarly, temporary permissions with `expiresAt` and sessions with `expiresAt` must use the **shortest** relevant validity limit; never round up or skip expiration checks in fallback branches.

### 8.3. TOCTOU and Long-Running Requests

Suppose the `document:update` check succeeds at 09:59:59, yet the document transitions to `published` at 10:00:00 prior to the DB update. If code checked an earlier-loaded object and then runs an unconditional update, the edit commits in violation of policy.

Common fixes: `UPDATE ... WHERE status='draft' AND version=:oldVersion` inside a transaction, checking affected row counts, or re-evaluating authorization right before commit depending on design. Concurrent membership revocation during writes may require **version/epoch fencing and consistency contracts** in the DB or control plane to achieve the promised revocation SLA.

## 9. Common Mistakes When Context Changes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Computing `canEdit` once at login | Removed roles still allow editing | PDP/PEP evaluate active grants per request |
| Using login MFA for all later exports | Long-lived session keeps `mfaFresh=true` | Store verification timestamp and compute age per request |
| Taking `deviceTrusted` from headers | Clients spoof trusted devices | Evidence from verified MDM/session/gateway |
| Applying active-tenant role to all docs | Cross-tenant access | Fetch true tenant of resource, match membership in that tenant |
| Failing to separate S1 and S2 | S1's MFA/device signals mistakenly used for S2 | Bind session, verified source, and lifetime |
| Treating risk engine error as low risk | Service outage turns into `ALLOW` | Unknown risk → block operations requiring risk |
| Caching only by user | Permit for resource A reused for resource B | Cache key/scope/invalidation by policy factors |
| Grant revoked while long-lived JWT role stays valid | Old privileges continue working | Revocation/introspection/TTL, check current membership |
| UI hides buttons without API checks | Direct HTTP calls still succeed | Server-side PEP across all endpoints and workers |
| Using old permit after step-up | Resource/policy changed during MFA | Re-evaluate entire request after step-up |
| Export job uses stale `allowed=true` flag | Exports data after user lost rights | Re-check in worker or use scoped/expiring/revocable evidence |

## 10. Auditing Context Changes

Audits must make clear **why the same user/action yielded different decisions** across requests/sessions. Record `subjectId`, **session identifier redacted/pseudonymized per log policy**, tenant, resource, action, policy version, contextual evidence types, evaluation timestamp, reason code, and PEP outcome.

```json
{
  "requestId": "req_844",
  "subjectId": "usr_lan",
  "sessionRef": "S1-redacted",
  "tenantId": "T1",
  "action": "document:export",
  "resourceId": "DOC-42",
  "policyVersion": "context-v5",
  "decision": "STEP_UP_REQUIRED",
  "reason": "FRESH_MFA_REQUIRED",
  "enforcement": "BLOCKED",
  "context": {
    "devicePosture": "trusted",
    "risk": "low",
    "mfaEvidenceFresh": false
  }
}
```

Never log access tokens, refresh tokens, cookies, MFA codes, secret keys, unnecessary detailed location/IP data, or document contents. If a session ID can act as a secret or overly link personal data, log only an un-replayable reference and restrict log access. Ensure retention, membership/policy change traceability, and sufficient clock synchronization for investigations.

Metrics worth monitoring include: `STEP_UP_REQUIRED` rate, PIP/risk failure counts, role revocation propagation lag until PEP blocks, `ALLOW` decisions from stale context, discrepancies across S1/S2 sessions, context-blocked exports, and writes committed after permission expiry.

## 11. Testing Matrix for Context Changing Between Sessions

Test **both comparing two sessions of the same user** and **consecutive requests in one session**, using verified attribute snapshots or fault-simulating services.

| Test Case | Context Change | Expected Result |
| --- | --- | --- |
| Valid fresh session | S1 has editor role in T1, own draft doc | `document:update` **ALLOW** |
| Two sessions, two devices | S1 trusted, S2 untrusted, both have fresh MFA | S1 export may ALLOW; S2 **DENY** per device policy |
| MFA loses freshness | Same S1, MFA goes from 3 min to 15 min | Export shifts from ALLOW to **STEP_UP_REQUIRED** |
| Step-up completed | Fresh MFA, membership and resource still pass | Re-evaluate before **ALLOW** |
| Step-up incomplete | Client sends `mfaFresh=true` | Must not export data |
| Role removed mid-session | S1 cookie unexpired, membership now viewer | Update **DENY** |
| Permission removed across all sessions | S1 and S2 still logged in | Neither can use revoked permission |
| Left tenant | User membership removed from T1 | All protected requests in T1 **DENY** |
| Other tenant | Editor in T1, viewer in T2 | Cannot update T2 document |
| Resource changed | `draft` → `published` | Subsequent update **DENY** |
| Owner changed | `ownerId` no longer matches user | Update **DENY** |
| Restricted data | Document changes standard → restricted | Sample policy denies read/update/export |
| Risk rises | `risk=low` → `high` in S1 | Export **DENY** |
| Stale risk signal | `riskCheckedAt` older than 2 minutes | Export **DENY** |
| Stale device posture | `deviceCheckedAt` older than 5 minutes | Export **DENY** |
| Risk/MDM error | Unable to fetch mandatory data | **Fail closed**, no export |
| Session revoked | S2 `revoked=true`, token unexpired | Requests via S2 blocked |
| Session expired | `now >= expiresAtMs` | **DENY** |
| Spoofed tenant/role/header | Client sends role or trusted device | Does not alter server decision |
| Missing export permission | Editor role has update yet lacks export | **DENY** despite valid device/MFA |
| PEP bypassed | File download endpoint or GraphQL hits DB directly | Integration test catches bypass |
| Delayed background job | Grant revoked before worker exports | Must not execute unconditionally on old permit |
| TOCTOU | Resource locked after authorization, before commit | Conditional update/transaction blocks change |
| Cached permit outlives time | MFA moves from 9 min to 11 min | Cache must not return stale ALLOW |
| Policy version changes | New rule forbids action allowed by old token/cache | Never use `PERMIT` from superseded policy |

**Unit tests** verify the policy function across varying times/roles/resources. **Integration tests** traverse authentication, session store, PIP/risk engine, caches, APIs, jobs, and database. Denied test cases must assert not only HTTP `403`/`503`, but also **no private data returned or unauthorized records mutated**.

### Scenario Exercise

Lan has two sessions: S1 on a managed laptop, S2 on an unverified phone. Both sessions logged in validly at 09:00; Lan holds `editor` and `exporter` roles in tenant `T1`. Document `DOC-7` belongs to Lan, currently `draft`, unlocked, and `standard`. At 09:05, Lan completes MFA in S1, then exports `DOC-7`. At 09:20, Lan tries exporting again in S1. At 09:25, an admin removes the `editor` and `exporter` roles. At 09:30, Lan uses S2 to try editing `DOC-7`. At 09:40, the document transitions to `published`.

**Questions:** Which requests are allowed, and which are blocked? If Lan redoes MFA in S1 at 09:30, can she export again?

**Answer:** At 09:05, S1 export **may ALLOW** if device/risk pass and other conditions hold. At 09:20, MFA is 15 minutes old so **STEP_UP_REQUIRED** (no export without supplementary authentication). At 09:30, S2 **DENY** edit because `editor` was revoked in T1; a valid session does not replace permissions, and it is also on an unverified device. Redoing MFA in S1 **does not restore the revoked `exporter` permission**. Once the document is `published`, updates also fail the draft condition even if the editor role were re-granted.

## 12. Key Takeaways

- **Context changes between and within sessions**: a login session can remain valid while roles, tenants, resources, MFA, devices, risk, or policies have changed.
- **Authentication does not equal authorization**: each action on a specific resource requires a permit over verified subject, action, resource, and context at the appropriate moment.
- **RBAC provides base permissions; ABAC and object/tenant permissions constrain execution**. A valid role never bypasses owner, state, risk, or MFA conditions.
- **Step-up does not self-elevate permissions**: after completing MFA, re-evaluate the entire request; missing role or wrong tenant still results in denial.
- **Revocation and caching require explicit freshness contracts**. Never use expired tokens or cached permits after role/policy/ACL changes; when mandatory data cannot be verified, fail closed.
- **APIs, workers, exports, downloads, and commits** must all maintain authorization boundaries; test multiple sessions, revoked rights, differing devices/risks, PIP errors, TOCTOU, and zero unauthorized side effects.
