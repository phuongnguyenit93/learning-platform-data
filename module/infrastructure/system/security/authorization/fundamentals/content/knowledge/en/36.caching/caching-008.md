# Cache PDP Response: Policy Decision Point Decision Caching

## 1. Context and objectives

In the **Caching** chapter of module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, the topic **Cache PDP response** explains how to temporarily store authorization policy evaluation results to reduce latency, system load, and query counts, **without corrupting authorization decisions when policies or permission data change**.

The **Policy Decision Point (PDP)** is the component that evaluates whether a **subject** is allowed to perform an **action** on a **resource** in a specific **context**. The **Policy Enforcement Point (PEP)** is where the decision is mandatorily enforced, typically inside the API, service, or data access layer. A PDP may return PERMIT, DENY, NOT_APPLICABLE, or INDETERMINATE along with obligations and data scope depending on the contract.

Example: Alice logs into tenant A, holds the Analyst role, and is granted ACL access to report R17. Every time Alice runs the report, the API asks the PDP which departments Alice is allowed to view. If one evaluation takes 15 ms and the report endpoint has high traffic, caching the result reduces response time. The problem: if Alice's permission was just revoked, **may the old PERMIT in cache continue to be used?**

This is a problem of **correctness, freshness, and permission revocation guarantees**, not merely picking Redis or a TTL. Caching is not permanent proof of permission, does not replace server-side authorization, and cannot turn an identity authentication result into an authorization decision. With **RBAC**, permissions depend on roles and grant versions; with **ABAC**, permissions also depend on subject, resource, and context attributes; with **ACL/object-level** and **tenant** permissions, decisions can differ even when two users hold the same role.

After this lesson, learners can:

1. Distinguish PDP response caches, policy caches, attribute caches, and data caches.
2. Design cache keys matching subject, action, resource, context, tenant, policy, and dependency revisions.
3. Calculate validity periods, TTLs, invalidation, and acceptable stale permission bounds.
4. Properly handle PERMIT/DENY/NOT_APPLICABLE/INDETERMINATE, scopes, and obligations.
5. Implement caching at the PEP with fail closed and zero cross-tenant data leakage.
6. Design tests for revocation, cache poisoning, concurrency, multi-region, and TOCTOU.

## 2. What exactly is being cached?

Not everything named authorization cache is the same:

| Cache type | What does it store? | Primary risk |
| --- | --- | --- |
| **Policy cache** | Compiled rules/policies | Using old rules after policy changes |
| **Attribute cache** | Roles, group memberships, device posture | Using stale attributes |
| **Relationship/ACL cache** | Per-object permissions, owners, shared groups | Using revoked permissions |
| **PDP decision cache** | Evaluation result for a specific set of inputs | Another subject/tenant/context's PERMIT gets reused |
| **PEP-local cache** | Decision copy inside API instance | Instances have inconsistent state |
| **HTTP/data response cache** | Report content or API responses | Returning private data to unauthorized users |
| **Authentication/session cache** | Authenticated principal, session, token metadata | Mistaking authentication results for resource permissions |

**This lesson focuses on the PDP decision cache.** An entry may contain:

~~~json
{
  "decision": "PERMIT",
  "decisionId": "dec-204",
  "policyVersion": "policy-v17",
  "reasonCode": "REPORT_ACL_AND_SCOPE_GRANTED",
  "effectiveScope": {
    "departmentIds": ["D1"],
    "visibleFields": ["reportId", "summary"]
  },
  "obligations": [
    { "type": "AUDIT_ACCESS", "level": "sensitive" }
  ]
}
~~~

**Never store only PERMIT while dropping scope and obligations.** If policy allows viewing only D1 and the summary field, yet the PEP returns D2 and customer emails on a cache hit, the system has an access control vulnerability even though the PDP evaluated correctly.

A response indicating **REQUIRE_STEP_UP** or an unsatisfied MFA obligation also does not mean execution permission has been granted. Caching can only store the policy requirement; step-up completion state must be verified for the current request per policy.

## 3. Threat model and security invariants

Common vulnerabilities that require breaking no cryptography:

- **Cross-user:** key omits subject; Bob uses Alice's PERMIT.
- **Cross-tenant:** key omits active tenant; permission in tenant A is used in B.
- **Cross-action:** PERMIT for `report:view` is reused for `report:export`.
- **Cross-resource:** resource IDs collide across entity types or tenants; key lacks namespace.
- **Stale permit:** role or ACL revoked while cache TTL hasn't expired.
- **Stale policy:** new rule denies, old cache still holds PERMIT.
- **Stale context:** time, risk score, device state, or network origin changed.
- **Obligation bypass:** cached PERMIT persists while a one-time challenge, approval, or JIT grant has expired.
- **Cache poisoning:** untrusted component injects or alters decisions in cache.
- **Multi-instance/multi-region lag:** one node invalidated, another still holds an old copy.

**Mandatory invariants:**

1. A cache hit is valid only when **all inputs affecting the decision** remain compatible with the evaluation-time inputs.
2. Principal, tenant, action, resource, and context are retrieved/verified from trusted server sources.
3. Policy, ACL, attributes, relationships, and resource state meet the freshness required by the policy.
4. The PEP still enforces row/column scope, step-up, approvals, auditing, and all corresponding obligations.
5. Cache errors, missing trusted revisions, or indeterminable PDP decisions must never become PERMIT.
6. Actions requiring immediate permission revocation must never rely solely on TTL as the final guarantee.

## 4. PDP outcomes and caching implications

| Decision | Meaning | Caching approach |
| --- | --- | --- |
| **PERMIT** | Authorized within computed scope and conditions | Can cache briefly with version/expiry if policy permits |
| **DENY** | Policy explicitly disallows | Can cache, but must account for newly granted permissions |
| **NOT_APPLICABLE** | No rule applies | Under default deny, reject; invalidate when policy changes |
| **INDETERMINATE** | Unable to evaluate due to error, missing data, PDP timeout | Never return a PERMIT; typically do not cache as a permission decision |

Some PDPs return **CHALLENGE**, **REQUIRE_APPROVAL**, or PERMIT with **obligations**. The PEP must know clearly when a result permits execution and when it only permits starting an obligation-fulfillment flow.

**PERMIT differs from successful authentication.** Alice being validly logged in does not ensure she has permission to export report R17. Never use authentication cache results for evaluating actions/resources.

**INDETERMINATE differs from grounded DENY.** Both prevent execution, though logs and HTTP responses may differ. A PDP timeout cannot be recorded as an ordinary policy denial, let alone treated as "no forbidding rule so allow."

## 5. Cache key design: Where vulnerabilities arise most easily

Suppose PDP input consists of:

~~~json
{
  "subject": {
    "id": "alice",
    "tenantId": "tenant-a",
    "roleVersion": 9,
    "membershipVersion": 14
  },
  "action": "report:run",
  "resource": {
    "type": "report",
    "id": "R17",
    "tenantId": "tenant-a",
    "aclVersion": 22,
    "dataVersion": 7
  },
  "context": {
    "environment": "production",
    "assurance": "standard",
    "purpose": "monthly-review"
  },
  "policyVersion": "policy-v17"
}
~~~

A logical cache key can be expressed as:

~~~text
key = HMAC(cacheKeySecret, canonicalEncode({
  namespace: "authz-decision-v1",
  policyDomain: "reports",
  policyVersion: "policy-v17",
  subjectId: "alice",
  activeTenantId: "tenant-a",
  subjectRolesRevision: 9,
  groupMembershipRevision: 14,
  action: "report:run",
  resourceType: "report",
  resourceId: "R17",
  resourceTenantId: "tenant-a",
  resourceAclRevision: 22,
  resourceDataVersion: 7,
  contextFingerprint: "canonical-relevant-context"
}))
~~~

HMAC here is a design choice to avoid directly exposing guessable data in keys; it is not mandatory in every system. Key digests are still sensitive metadata needing access control. Never treat plain hashes of `userId`/`tenantId` as anonymized.

| Component | Why is it important? | Vulnerability if missing |
| --- | --- | --- |
| Subject ID | ACL/ownership and per-person permissions | Bob uses Alice's permissions |
| Active tenant ID | One person may belong to multiple tenants | Tenant A PERMIT used in B |
| Action and variants | View, export, delete are distinct permissions | View becomes export |
| Resource type/ID/tenant | IDs may collide across entities and tenants | Report 42 confused with Invoice 42 |
| ACL/owner/relationship version | Object-level permissions change | Accepts revoked ACL |
| Role/group/grant version | Group memberships and roles can be revoked | Uses old roles |
| Policy version/epoch | Rules modified or retired | Applies old policy result |
| Authentication assurance | MFA may be a policy condition | Strong session's permission used in weak session |
| ABAC attributes | Time, device, classification, purpose, risk | Skips contextual conditions |
| Delegation/JIT grant | Scope and expiry of temporary permissions | Uses expired grants |

Keys must reflect **the exact set of dependencies that actually affect the decision**, not merely stuffing as many fields as possible. Extra fields inflate cardinality; missing fields create vulnerabilities. If all dependencies cannot be identified, bypass the decision cache or redesign the PDP contract.

### Do not use role as key instead of subject when object permissions exist

Alice and Bob are both Analysts in tenant A. Only Alice has ACL share access to R17. If the cache key is just **Analyst:R17**, Bob can receive Alice's PERMIT. Whenever decisions depend on the subject, include the subject along with appropriate relationships/versions.

## 6. Canonicalization and rapidly changing context

Fingerprints must be deterministic and free of format collisions:

- Distinguish `resourceType`, tenant namespace, and actual ID.
- Respect ID case-sensitivity rules; do not blindly lowercase case-sensitive IDs.
- Normalize numeric types, nulls, absent fields, timestamps/timezones, Unicode, and set ordering.
- Take tenant, principal, and permission revisions solely from server-verified context.
- Version the key schema, bound key size and input fields to prevent DoS.
- If decisions rely on a set of groups, list ordering must not arbitrarily change the digest.

**Dynamic context** can render standard TTLs insufficient:

~~~text
allow if:
  localTime < 18:00
  AND devicePosture == compliant
  AND requestRisk < threshold
  AND temporaryGrant.expiresAt > now
~~~

A PERMIT created at 17:59 with a 5-minute TTL **must not be used until 18:04** if the policy expires at 18:00. Three options exist:

1. **Do not cache** decisions with rapidly changing context or no way to learn new states.
2. Compute an **effective expiry** not exceeding meaningful boundaries like grant expiry, policy boundary, or credential freshness.
3. Bind trusted context/versions into the key and verify changes before use.

Context including location/IP/device/risk can change without explicit invalidation events. Without proving freshness, never claim a short TTL equals immediate revocation.

## 7. TTL, revocation bounds, and risk classification

**TTL (time to live)** bounds how long an entry can exist. TTL must be chosen based on sensitivity and the system's **revocation SLA**, with no single default safe for every action.

| Action | Consequence of stale decision | Caching approach |
| --- | --- | --- |
| Reading low-sensitivity data | Lower risk if revocation lag is acceptable | Bounded TTL and policy version checks |
| Reading sensitive data with ACLs | Exposure of resource whose access was just revoked | Keys with ACL version, invalidation, and proper TTL |
| Bulk data export | Data hard to recall once file is issued | Usually bypass or fresh check at job creation/execution |
| Granting roles, editing policies | Privilege escalation | Fresh authorization at commit time |
| Deleting resources, transferring funds | Irreversible consequences | Never use cached Permit as final proof |
| JIT/break-glass/step-up | Short-lived grant/proof bound to transaction | Can skip caching; at most never exceed obligation lifetime |

For example, a 30-second TTL only illustrates an operational parameter—it does not guarantee 30-second revocation if multi-tier caches, replica lag, or metadata update delays exist. If policy requires revoking admin permissions immediately, **using a 30-second-old Permit is inappropriate**.

A conceptual validity bound:

~~~text
effectiveExpiresAt = min(
  createdAt + configuredTtl,
  policyValidUntil,
  grantExpiresAt,
  resourcePermissionValidUntil,
  nextKnownContextBoundary
)
~~~

Only factor in boundaries with genuinely reliable data. If dependencies can change before those boundaries, the system needs revisions/invalidation or bypassing. **Never use sliding TTL to infinitely extend cached Permits** merely due to repeated requests.

### Stale-while-revalidate

Returning an old Permit first and re-evaluating later can allow unauthorized access during the PDP wait window. Only apply if there is an **explicit policy accepting stale Permits**, bounded risk, and provable time limits; for privileged operations, fail closed or bypass. Never treat stale-while-revalidate as a safe default for authorization.

## 8. Invalidation, versioning, and consistency points

When permissions change, the cache must recognize the change. Complementary approaches exist:

~~~mermaid
flowchart LR
    R[Role/group grants] --> S[Authorization revisions]
    A[Resource ACL + owner] --> S
    P[Policy versions] --> S
    G[JIT/delegation grants] --> S
    X[Context/attribute sources] --> S
    S --> E[Decision cache key + validation]
    E --> C{Cache entry still valid?}
    C -- Yes --> F[PEP applies scope and obligations]
    C -- No --> D[Fresh PDP evaluation]
~~~

**Event-driven invalidation:** When an admin changes roles, ACLs, memberships, or policies, the system emits events with subject/tenant/resource and new version. Cache consumers delete or mark related entries invalid. Limitation: messages can be delayed, duplicated, or lost in outages; pub/sub alone **does not prove** every instance has updated.

**Versioned keys:** Include `policyVersion`, `entitlementsRevision`, `resourceAclRevision`, `tenantPolicyEpoch`, and dependency revisions in the key. When versions change, requests use new keys and stop accessing old entries. Old entries merely occupy memory until TTL/eviction.

**Version validation on read:** Before using cache, fetch the current revision from a trusted source with required consistency. On mismatch, treat as miss. If mandatory revisions cannot be fetched, **never use a cached Permit** to process sensitive actions.

**Bypass cache:** For operations requiring fresh authorization, call the PDP freshly and re-check permissions close to execution/commit time, rather than relying on fast invalidation.

### TOCTOU: Time-of-check to time-of-use

Scenario:

1. PEP reads revision=8, sees a valid cached PERMIT.
2. Admin revokes role and writes revision=9.
3. PEP executes the operation using the revision=8 Permit.

If policy demands **strictly preventing commits after permission revocation**, checking revisions a few milliseconds beforehand is insufficient. Mechanisms consistent with the operation are needed, such as transactions/locks/version CAS or protocols with explicit guarantees. You cannot claim "immediate revocation" if permission data is read from eventual-consistent replicas.

## 9. Scope and obligations must not be lost on cache hit

A response may contain:

~~~json
{
  "decision": "PERMIT",
  "effectiveScope": {
    "departmentIds": ["D1", "D2"],
    "visibleFields": ["date", "amount"]
  },
  "obligations": [
    { "type": "AUDIT_ACCESS", "level": "sensitive" },
    { "type": "REQUIRE_STEP_UP", "maxAgeSeconds": 300 }
  ],
  "policyVersion": "v22"
}
~~~

The PEP must still:

1. Apply exact **row/column filters** to queries or serialization.
2. Verify step-up for the **current request**, bound to subject, session, action, resource, expiration, and content.
3. Verify independent approvals/temporary grants remain valid if policy requires.
4. Write audit records for **each corresponding execution**, never substituting an old PDP evaluation log as an audit record.
5. Preserve data restrictions when handing off from APIs to workers, exports, search, or GraphQL resolvers.

A single-use challenge already CONSUMED must not be reused just because cache remembers PERMIT. Never store client-sent **mfaPassed=true** flags as proof of permission. If an obligation is unmet, the PEP must disallow execution even when `decision.kind` is PERMIT.

**Decision cache differs from data cache.** When PDP returns scope D1, if the report query still pulls D2, the bug is in the PEP; a cache hit can never excuse dropping scope.

## 10. Multi-tier architecture: L1, L2, and PDP

~~~mermaid
flowchart TD
    A[Request] --> B[Authenticate principal and active tenant]
    B --> C[Resolve scoped resource and current authz context]
    C --> D{High-risk or uncacheable?}
    D -- Yes --> P[Fresh PDP evaluation]
    D -- No --> E{L1 decision valid?}
    E -- Yes --> H[Validated decision]
    E -- No --> F{L2 decision valid?}
    F -- Yes --> H
    F -- No --> P
    P --> G{Cacheable and trusted?}
    G -- Yes --> I[Store bounded decision with versions]
    G -- No --> J[Do not cache as permit]
    I --> H
    H --> K[PEP enforces scope and obligations]
    J --> K
    K --> L{Allowed to execute now?}
    L -- Yes --> M[Execute with authorization + audit]
    L -- No --> N[Deny or fail closed + audit]
~~~

**L1 (in-process)** is very fast, but each instance maintains separate state. Appropriate TTLs/epochs and monitoring of invalidation propagation to nodes are required.

**L2 (Redis/centralized cache)** can serve multiple PEPs, yet becomes a network dependency needing ACLs, workload identity, and key/value protection. An existing Redis key does not by itself prove a decision remains valid.

**PDP** remains the policy evaluation source on miss or bypass. If the PDP lacks a valid decision, the PEP must halt the protected action. Cache failures/unavailability may cause misses and fresh PDP calls, **never a default Permit**.

**HTTP/CDN response caching is a separate concern.** Even when PDP decision caching is correct, a CDN can still serve private bodies to others if HTTP caching lacks user/tenant/scope. For sensitive data, configure proper `Cache-Control` and design response caching independently.

## 11. TypeScript example: Decision caching with revisions and bypass

The example below illustrates a **backend contract**, not a complete library. It assumes middleware already authenticated the principal, backend loaded the resource in tenant scope, and a reliable service reads current revisions.

~~~typescript
type Principal = {
  userId: string;
  tenantId: string;
  sessionId: string;
};

type Target = {
  type: "report";
  id: string;
  tenantId: string;
  version: number;
};

type RequestContext = {
  purpose: string;
  assuranceLevel: "standard" | "strong";
  riskTier: "low" | "high";
  deviceRevision: string;
};

type Decision =
  | {
      kind: "PERMIT";
      decisionId: string;
      policyVersion: string;
      scope: {
        departmentIds: string[];
        visibleFields: string[];
      };
      obligations: Array<{ type: string; value?: string }>;
    }
  | {
      kind: "DENY";
      reasonCode: string;
      policyVersion: string;
    }
  | {
      kind: "NOT_APPLICABLE";
      policyVersion: string;
    }
  | {
      kind: "INDETERMINATE";
      reasonCode: string;
    };

type AuthzSnapshot = {
  policyRevision: string;
  subjectEntitlementsRevision: string;
  groupMembershipRevision: string;
  resourceAclRevision: string;
  tenantPolicyRevision: string;
  contextRevision: string;
  validUntilEpochMs: number;
};

type CacheableDecision = Exclude<
  Decision,
  { kind: "INDETERMINATE" }
>;

type CacheEntry = {
  schemaVersion: 1;
  keyDigest: string;
  decision: CacheableDecision;
  snapshot: AuthzSnapshot;
  createdAtEpochMs: number;
  expiresAtEpochMs: number;
};

async function evaluateWithPdpCache(
  actor: Principal,
  action: "report:run" | "report:export",
  target: Target,
  context: RequestContext
): Promise<Decision> {
  if (actor.tenantId !== target.tenantId) {
    return {
      kind: "DENY",
      policyVersion: "server-current",
      reasonCode: "TENANT_SCOPE_VIOLATION"
    };
  }

  // Exports and high-risk contexts require fresh evaluation.
  const bypassCache =
    action === "report:export" || context.riskTier === "high";

  // Snapshot must come from an authority with required consistency.
  // When mandatory revisions cannot be fetched, do not use old Permits.
  const snapshot = await authzAuthority.getCurrentSnapshot({
    actor,
    action,
    target,
    context
  });

  const keyDigest = hmacCanonicalDecisionKey({
    namespace: "authz-decision/v1",
    actorId: actor.userId,
    activeTenantId: actor.tenantId,
    sessionId: actor.sessionId,
    action,
    resourceType: target.type,
    resourceId: target.id,
    resourceTenantId: target.tenantId,
    resourceVersion: target.version,
    context,
    snapshot
  });

  const now = clock.epochMilliseconds();
  if (!bypassCache) {
    try {
      const cached: CacheEntry | null =
        await decisionCache.get(keyDigest);

      if (
        cached !== null &&
        cached.schemaVersion === 1 &&
        cached.keyDigest === keyDigest &&
        cached.expiresAtEpochMs > now &&
        snapshot.validUntilEpochMs > now &&
        sameAuthorizationSnapshot(cached.snapshot, snapshot) &&
        isValidCacheDecisionSchema(cached.decision)
      ) {
        return cached.decision;
      }
    } catch (cacheError) {
      // Bypass cache, fall back to real PDP; NEVER default to allow.
      metrics.recordCacheReadFailure(
        classifySafeError(cacheError)
      );
    }
  }

  const decision = await pdp.evaluateFresh({
    actor,
    action,
    target,
    context,
    snapshot
  });
  if (!isValidPdpResponse(decision)) {
    return {
      kind: "INDETERMINATE",
      reasonCode: "INVALID_PDP_RESPONSE"
    };
  }

  // If dependencies changed while PDP ran, do not write
  // a decision for an outdated version into cache.
  const revisionStillMatches =
    await authzAuthority.isSnapshotCurrent(snapshot);
  if (!revisionStillMatches) {
    return {
      kind: "INDETERMINATE",
      reasonCode: "AUTHORIZATION_STATE_CHANGED"
    };
  }

  if (
    !bypassCache &&
    decision.kind !== "INDETERMINATE" &&
    isAllowedToCache(decision, context)
  ) {
    const expiresAtEpochMs = Math.min(
      clock.epochMilliseconds() +
        ttlForRiskAndDecision(action, decision),
      snapshot.validUntilEpochMs
    );

    const remainingMs =
      expiresAtEpochMs - clock.epochMilliseconds();
    if (remainingMs > 0) {
      const entry: CacheEntry = {
        schemaVersion: 1,
        keyDigest,
        decision,
        snapshot,
        createdAtEpochMs: now,
        expiresAtEpochMs
      };
      try {
        await decisionCache.put(keyDigest, entry, remainingMs);
      } catch (cacheError) {
        metrics.recordCacheWriteFailure(
          classifySafeError(cacheError)
        );
        // PDP decision can still be used per policy;
        // cache optimization error does not grant extra permissions.
      }
    }
  }
  return decision;
}

async function runReportEndpoint(
  actor: Principal,
  target: Target,
  context: RequestContext
) {
  const decision = await evaluateWithPdpCache(
    actor,
    "report:run",
    target,
    context
  );

  if (decision.kind !== "PERMIT") {
    throw mapDecisionToPublicError(decision);
  }

  // PEP always checks obligations for the current request.
  await enforceCurrentRequestObligations(
    actor,
    target,
    decision.obligations
  );

  return reportRepository.queryWithinAuthorizedScope({
    tenantId: actor.tenantId,
    reportId: target.id,
    departmentIds: decision.scope.departmentIds,
    visibleFields: decision.scope.visibleFields
  });
}
~~~

**Limitations to understand before applying the pattern:**

1. **`getCurrentSnapshot`**, **`isSnapshotCurrent`**, and **`evaluateFresh`** must use trusted data sources with appropriate consistency. Two revision reads do not by themselves guarantee permissions stay still through the end of the request.
2. For sensitive mutating operations, there must be **permission/version re-checking within the commit boundary**. Bypassing cache does not automatically solve TOCTOU.
3. Cache key includes **`sessionId`** in the sample because some policies depend on session assurance; if policies do not depend on session, smaller inputs can be chosen once equivalence is proven.
4. **`context`** must be verified; client-asserted `purpose` or `riskTier` must never dictate granting access or skipping fresh checks.
5. In practice, **schema validation** is required on both PDP responses and cached entries, potentially attaching source identity/signatures or restricting cache write permissions.
6. Snapshot has **`validUntilEpochMs`** only when the authority knows the real validity limit. Never fabricate false safety deadlines if time or dependencies change by other rules.
7. Cache read/write failures and PDP/authority failures must be classified separately. If the PDP produces no valid decision, there is no default-allow path.

The example illustrates **conditional coding practices**, not proof of immediate permission revocation. Stronger requirements such as serializable authorization, grant locking, or version-bound tokens must be designed at the system level.

## 12. Managing revisions in the database

To avoid deleting individual keys, a design can track revisions of subjects, objects, and policies. Illustrative tables:

~~~sql
CREATE TABLE subject_authorization_revision (
  tenant_id UUID NOT NULL,
  subject_id UUID NOT NULL,
  entitlements_revision BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, subject_id)
);

CREATE TABLE resource_acl_revision (
  tenant_id UUID NOT NULL,
  resource_type TEXT NOT NULL,
  resource_id UUID NOT NULL,
  acl_revision BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, resource_type, resource_id)
);
~~~

When revoking Alice's role, update the grant and increment revision **in the same transaction**:

~~~sql
BEGIN;

-- Authenticated and authorized admin performing revoke.
DELETE FROM subject_role_grants
WHERE tenant_id = $1
  AND subject_id = $2
  AND role_id = $3;

UPDATE subject_authorization_revision
SET entitlements_revision = entitlements_revision + 1
WHERE tenant_id = $1
  AND subject_id = $2;

-- Service must check updated row count or use UPSERT
-- ensuring revision always exists and increases monotonically.
-- Write audit/outbox in the same transaction when required.
COMMIT;
~~~

Systems using **group inheritance**, multiple org levels, sharing relationships, or delegation must ensure **all decision-affecting dependencies** are versioned. When changing permissions of a group with 10,000 members, use a group revision or tenant policy epoch instead of incrementing 10,000 individual revisions; still include the relevant group revision in the snapshot.

**Never use client timestamps as permission versions.** Revisions should increase monotonically and update alongside source data. When invalidation events arrive out of order, version 8 must never overwrite state that already saw version 9.

### Resource version is insufficient if permissions live elsewhere

Keeping `report.version` unchanged does not prove the report ACL remained the same. If ACLs live in a separate sharing table, track **`aclRevision`** or relationship revision. Conversely, resource state like classification, owner, or workflow state can affect ABAC without ACL changing; add corresponding dependencies.

### How are old cache keys handled?

Versioned keys move new requests to a different namespace, while old entries occupy memory until TTL/eviction. Thus **cardinality, capacity, max TTL, and eviction policy** must be controlled. Cache deletion must only cause cache misses, never broader permission grants.

## 13. Caching DENY, NOT_APPLICABLE, and INDETERMINATE

### DENY can be cached but also requires freshness

Caching DENY reduces load when identical unauthorized requests repeat frequently. However, if an admin just granted Bob permission, **stale DENY** can leave Bob unable to access even though the new policy permits it. Therefore:

- Include full subject/tenant/action/resource/context/dependency revisions just like PERMIT.
- Have TTL/invalidation when grants, ACLs, or policies change.
- Record clear `reasonCode` so legitimate DENY is never confused with PDP outages.
- Never use DENY caching as a substitute for rate limiting or DoS protection.

### NOT_APPLICABLE under default-deny principle

If no rules apply, a default-deny model refuses execution. Cached NOT_APPLICABLE must be invalidated when new policies add rules for that case. Never treat "no forbidding rule" as a Permit.

### INDETERMINATE when PDP or attribute sources fail

PDP timeouts, ACL read failures, or malformed schemas are not permission grant results. Typically:

1. Return an appropriate infrastructure error and **do not execute the action**.
2. Log an operational code such as `POLICY_EVALUATION_UNAVAILABLE` alongside `requestId`.
3. Retry with bounds/circuit breaker if design permits; never execute before determining permissions.
4. Never fall back to PERMIT simply because cache just expired or PDP is overloaded.

A very short operational negative cache can be kept to limit retries to a failing service, yet **it must never be turned into a policy decision** and must never grant access. For stale Permits, any exception permitting use after PDP failure must be an **explicitly approved risk policy**, never a default catch-all fallback.

## 14. Protecting the cache store and isolating tenants

A PDP cache can disclose sensitive metadata: who has permission on which object, policy IDs, ACLs, data scopes, elevated grant states, or resource existence.

**Mandatory mitigations per threat model:**

- Cache keys have tenant and resource namespaces; never ambiguously combine `userId` and `resourceId`.
- Only trusted PEPs/PDPs can read/write entries; authenticate service identities and restrict cache ACLs.
- Never accept a browser-sent cached decision and allow immediately.
- Never use raw bearer tokens, OTPs, secrets, or entire request bodies as keys/logs.
- Never log raw cache payloads containing PII into unprotected telemetry.
- For centralized caches, protect transport channels, snapshots/backups, and operator permissions.
- Maintain separate namespaces across dev/staging/prod; never share production environments with tests.
- When needed, encrypt keys/values, though encryption does not replace read/write permissions and isolation.

### Cache poisoning and key confusion

If a client declares `tenantId` in the body and the server uses it directly as a key, **one tenant's entry could be written into another tenant's namespace**. Derive tenant from authenticated principal, resource from tenant-scoped queries, and PDP inputs from trusted services.

Store entry metadata such as `schemaVersion`, `inputDigest`, `policyVersion`, and source/authority where helpful. PEPs must reject entries with invalid schemas, mismatched namespaces, mismatched revisions, or untrusted origins.

### Response caches are a separate data leak channel

An API that checked PDP properly on the first request still has a vulnerability if a CDN/shared HTTP cache subsequently serves the body to another user. For tenant-scoped personal data, pick proper `Cache-Control` like **private/no-store** based on response nature, and key response caches by subject/scope when caching content.

## 15. Concurrency, cache stampede, and multi-region

### Cache stampede

When an entry expires and hundreds of requests miss simultaneously, the PDP can overload. Use:

- **Singleflight/request coalescing** strictly scoped to the **exact same full key**.
- **TTL jitter** to prevent simultaneous expiration.
- Rate limits and concurrency caps to PDP, bounded retries.
- Circuit breakers for infrastructure dependencies without creating Permit fallbacks.

Never coalesce Alice's and Bob's evaluations simply because they share a role. Requests sharing an evaluation must still verify obligations and data scope for the current execution.

### Race between cache write and revoke

Scenario:

1. Request A reads `entitlementsRevision=9`.
2. A calls PDP while response is still in flight.
3. Admin revokes permission and increments revision to 10.
4. A receives revision 9 PERMIT and writes to cache.

If all PEPs fetch the **latest trusted** revision before accepting cached entries, the revision 9 entry will not be used by new requests. However, request A (which started before revocation) may still execute unless commit-time checks exist. Distinguish **preventing wrong cache reuse** from **ensuring transactions do not commit post-revocation**.

Measures that can be combined: versioned keys, conditional cache writes, invalidation broadcasts, near-execution revision checks, and transactions/locks for sensitive operations.

### Multi-region/replica lag

Region B may not yet see a revocation committed in region A. Reading revisions from an eventual-consistent replica can still return 9 even though the source is at 10. If an action mandates immediate revocation, do not use that replica as sole proof of freshness. For low-risk actions, organizations can define a **bounded stale window** and monitor lag.

### Eviction must not affect permissions

An evicted entry only triggers a fresh evaluation or safe error; it must never cause the PEP to skip checks. A slow cache miss is far less dangerous than a cache hit granting wrong permissions.

## 16. Logging, auditing, and observing the cache system

Reducing PDP calls must not erase audit trails of **permission enforcement**. When a PEP uses a cached PERMIT to return sensitive data, an event tied to the current request/action/resource is still needed.

~~~json
{
  "eventType": "AUTHORIZATION_ENFORCEMENT",
  "requestId": "req-918",
  "actorId": "alice",
  "tenantId": "tenant-a",
  "action": "report:run",
  "resourceType": "report",
  "resourceRef": "R17",
  "decision": "PERMIT",
  "decisionSource": "PDP_CACHE",
  "cachedDecisionId": "dec-204",
  "policyVersion": "policy-v17",
  "entitlementsRevision": "9",
  "resourceAclRevision": "22",
  "scopeRef": "scope-d1",
  "outcome": "AUTHORIZED_FOR_EXECUTION"
}
~~~

**`cachedDecisionId`** links back to the earlier PDP evaluation, not an ID proving the PDP just re-evaluated. Maintain a separate enforcement event ID and an outcome event after the business operation finishes. Cache-sourced events must obey redaction, tenant isolation, and retention rules like any other audit record.

| Metric | Used to detect |
| --- | --- |
| Decision cache hit/miss by action and risk tier | Performance benefit and bypass rate |
| Miss reason: TTL/version/bypass/invalid-schema | Why cache could not be used |
| PDP latency, error rate, timeout | Policy evaluation failures |
| INDETERMINATE and fail-closed count | Protection behavior during dependency failures |
| Invalidation lag, epoch mismatch | Delay for new/revoked permissions reaching PEPs |
| Cache hit yet obligation unmet | Signs of abuse/missing proof |
| Cached PERMIT after revoke | Signs of dangerous stale windows |
| Audit events from PDP and PEP | Verifying complete trails and avoiding double-counting |

Avoid putting unbounded `userId`/`resourceId` in high-cardinality metric labels. Restricted-access logs/audits can hold identifiers, while metrics use normalized action, decision, riskTier, and reasonCode.

**High hit rate does not prove a cache is safe.** Far more important are revocation correctness, scope enforcement, consistency, obligation validity, and the rate at which sensitive actions are freshly evaluated when needed.

## 17. PDP response cache testing matrix

Tests should exercise **API/PEP, PDP, cache, and source of truth**. Create at least two principals, two tenants, and two resources with differing ACLs; verify both responses and real side effects.

| Scenario | Expectation |
| --- | --- |
| Alice has `report:run` on R17 tenant A | Can PERMIT and cache hit with right scope |
| Bob has same role but no ACL on R17 | Does not receive Alice's PERMIT |
| Alice has view but not export | View PERMIT does not grant export |
| Alice switches active tenant to B | Does not use tenant A entry |
| Different resource types with colliding ID | No key collision across resource types |
| ACL on R17 changes from Permit to Deny | Revision/invalidation prevents reusing old entry |
| Alice's role is revoked | Does not use PERMIT past revocation SLA |
| Bob is granted new permission | Stale DENY refreshes per policy |
| Policy v17 updated to v18 | Keys/revisions do not use v17 responses |
| Resource changes owner/classification/state | Cache miss or fresh evaluation |
| Time crosses policy disallow threshold | Does not use PERMIT past `validUntil` |
| Device posture or risk changes | Does not use Permit from old context |
| Step-up challenge expired/consumed | Cache does not bypass fresh verification |
| Approval revoked | Sensitive operation does not commit on old decision |
| PDP times out on miss | Fail closed, never default PERMIT |
| Revision authority fails | Never use cached Permit if freshness cannot be verified |
| Redis returns bad schema/tampered entry | Untrusted data rejected; safe miss/error |
| Client injects spoofed decision or tenant | Backend rejects |
| Two concurrent requests after eviction | Singleflight on exact key, no cross-user/tenant |
| Invalidation event arrives late/duplicated/out of order | Never restores old revision |
| Multi-region replica lags | Behavior meets revoke SLA; high-risk fails closed |
| PERMIT scope D1 | Query never returns D2 |
| Audit obligation in response | Proper audit recorded on every execution |
| List/search/export/background jobs | Proper PEP checks and fresh checks when needed |
| Cache process restart/eviction | Affects performance only, never widens permissions |

### Illustrative integration test

~~~typescript
it("does not reuse Alice's permit for Bob", async () => {
  await fixture.report({
    id: "R17",
    tenantId: "tenant-a",
    acl: ["alice"]
  });

  const first = await api.runReportAs("alice", "R17");
  expect(first.status).toBe(200);

  const second = await api.runReportAs("bob", "R17");
  expect([403, 404]).toContain(second.status);
  expect(await fixture.countUnauthorizedDataExposures()).toBe(0);
});

it("does not reuse a permit past revocation visibility", async () => {
  await fixture.allowAction("alice", "report:run", "R17");
  await api.runReportAs("alice", "R17"); // Warm cache

  await adminApi.revokeAction("alice", "report:run", "R17");
  await fixture.waitForRevocationVisibilityRequiredByPolicy();

  const response = await api.runReportAs("alice", "R17");
  expect([403, 404]).toContain(response.status);
  expect(await fixture.countPermitsAfterRevocation()).toBe(0);
});

it("enforces scope even after a cache hit", async () => {
  await fixture.allowReportScope("alice", "R17", ["D1"]);
  await api.runReportAs("alice", "R17");
  const again = await api.runReportAs("alice", "R17");

  expect(again.status).toBe(200);
  expect(again.body.rows.every(
    (row: { departmentId: string }) => row.departmentId === "D1"
  )).toBe(true);
});
~~~

These tests use hypothetical helpers. In particular, **`waitForRevocationVisibilityRequiredByPolicy`** must reflect the committed SLA; if immediate revocation is required, never use `sleep` as proof of consistency. Add concurrency tests and failure injection across multiple PEP instances, replicas, and real Redis or an environment with equivalent semantics.

## 18. Practical scenario: Multi-tenant SaaS reporting

A system has two tenants **T-A** and **T-B**:

| Component | Details |
| --- | --- |
| Alice | Analyst in T-A, has ACL to view R17 but only D1 data |
| Bob | Analyst in T-A, has no ACL on R17 |
| Carol | Finance Manager in T-A, allowed to export R17 after step-up |
| Dave | Admin in T-B, has no permissions on T-A resources |
| Report R17 | Tenant A, ACL version 22, contains D1 and D2 |
| Policy | v17, with role, ACL, tenant, data scope, and assurance conditions |
| Cache | L1 TTL 30 seconds, L2 TTL 2 minutes, invalidation on ACL/policy |

The organization specifies an SLA for revoking sensitive read permissions; export permissions require **fresh authorization at initiation and at job execution if policy requires**.

**Questions:**

1. Alice runs R17 a second time with the same context. When may the cache be used?
2. Bob calls R17. If the key only contains `role=Analyst` and `reportId=R17`, what happens?
3. Alice switches to tenant B with the same account. May T-A's result be used?
4. ACL is revoked, L1 hasn't received the event yet, but the version source incremented 22 → 23. What must the PEP do?
5. Policy forbids viewing after 18:00. Alice gets PERMIT at 17:59 with a 5-minute TTL: can she cache-hit at 18:01?
6. Carol completes step-up for export E1 then tries using that proof for E2. Is that safe?
7. PDP times out when Carol requests a high-risk export. Can an old Permit be used?
8. Cache returns Permit restricted to D1, API queries both D1 and D2. Which component is at fault?
9. Alice loses permission after the server read the revision but before committing a sensitive change. Is TTL sufficient?
10. After updating policy v17 to v18, must every key be deleted immediately?

**Answers:**

1. Cache key matches exact user/tenant/action/resource/context/revisions and is unexpired; PEP enforces scope and obligations for the new request.
2. **Cross-user access:** Bob receives Alice's decision. Subject/ACL and relevant versions are needed.
3. **No.** Active tenant is an authorization input; T-A's decision must not be used for T-B.
4. Discard version 22 cache, recompute at revision 23. Late invalidation is never an excuse to use an old Permit.
5. **No.** Effective expiry must not exceed 18:00 if the rule carries that restriction.
6. **No** if the proof is single-use bound to transaction E1; a separate valid proof per policy for E2 is required.
7. **No.** Export requires fresh authorization; fail closed on errors.
8. **PEP enforcement bug.** Cached PERMIT never permits dropping row/column scope.
9. **No.** Permissions/versions must be checked inside the commit consistency boundary.
10. Trusted versions/epochs can be used so v17 keys are no longer accessed. Old keys still need TTL/eviction, and version freshness must be guaranteed.

## 19. Safe implementation checklist

- [ ] Clearly distinguish policy cache, attribute cache, PDP decision cache, and HTTP/data cache.
- [ ] Define the PDP contract by subject, action, resource, context, tenant, and all dependencies.
- [ ] Keys include namespace, tenant, subject, action, resource, policy, and relevant revisions.
- [ ] Canonicalization/fingerprinting is versioned and never trusts client-asserted context/decisions.
- [ ] Cache entries preserve complete decision, effective scope, obligations, policy version, and expiration.
- [ ] PEP verifies obligations for the current request, applies scoped data, and writes audits.
- [ ] Have a revocation SLA, TTL/`validUntil`, and invalidation aligned with risk level.
- [ ] Versions and dependencies come from trusted authorities; handle delayed/duplicate/out-of-order events.
- [ ] Sensitive actions freshly evaluate and recheck right before commit under appropriate consistency.
- [ ] DENY/NOT_APPLICABLE apply default deny; INDETERMINATE never becomes Permit.
- [ ] Cache/revision/PDP errors or malformed entries never cause fail-open.
- [ ] Cache keys/values are protected from cross-tenant access, poisoning, and info leaks.
- [ ] Have hit/miss metrics, PDP error counts, invalidation lag, stale Permits, and enforcement audits.
- [ ] Test cross-user/cross-tenant, role/ACL/policy changes, context boundaries, races/TOCTOU, and multi-region.

**Key takeaways:** A cached PDP response may only be reused when **the decision remains valid for the exact subject, action, resource, tenant, context, and permission/policy versions affecting it**, while the PEP fully enforces scope and obligations. Caching can make authorization faster; it **must never turn revoked permissions into active permissions** or turn policy evaluation outages into access grants.
