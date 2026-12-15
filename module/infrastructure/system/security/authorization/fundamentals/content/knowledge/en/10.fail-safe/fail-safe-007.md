# Fallbacks Must Not Expand Permissions: Maintaining Safety When Authorization Fails

When the policy evaluation service (PDP) is disrupted, an application may want to use an older policy version, cached grant results, or a backup execution path (*fallback*) to minimize downtime. Yet if a new policy just revoked access to customer data and the fallback still accepts a stale `ALLOW`, an availability solution becomes an **authorization bypass**.

**Fallbacks must not expand permissions** is the principle that a backup plan **must never allow an action merely because the primary check failed**, nor weaken mandatory security boundaries. Without sufficient trustworthy basis that a request remains permitted, the system should **block the protected operation** rather than letting it through automatically.

This lesson belongs to the **Fail-safe** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. We examine how to preserve decisions across the **subject – action – resource – context** model, combining RBAC, ABAC, object-level, and tenant permissions, while implementing server-side enforcement, policy governance, auditing, and failure testing.

> **Scope distinction:** A fallback is an incident-handling plan when a primary component is unavailable, not a new kind of permission. "Read-only fallback," "last-known-good policy," or "cached permit" **are not inherently safe**: read data may be confidential and read access may have been revoked.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what it means for a fallback **not to enlarge the set of permitted requests**, and why authorization failures must never default to `ALLOW`.
2. Classify backup approaches: fail-safe denial, independent public functionality, local evaluators, policy snapshots, permit caches, and degraded operating modes.
3. Point out risks from revoked roles/ACLs/tenants, old policies, stale ABAC attributes, mandatory obligations, and asynchronous operations.
4. Design a fallback branch at the **PEP** using trusted data sources, verifying version and expiration, without crossing object or tenant boundaries.
5. Test scenarios where policies update during outages, cross-tenant access attempts, cache expiration, missing attributes, and fallback impacts on real systems.

## 2. Safety Principle: Never Enlarge the PERMIT Decision Set

Let `Allow_current` be the set of requests permitted by the **authoritative policy currently in effect**, considering full subject, action, resource, context, and current permission data. Let `Allow_fallback` be the set of requests the backup path actually executes.

The security objective is:

```text
Allow_fallback ⊆ Allow_current

Equivalently, for every request r:
fallbackPermit(r)  =>  currentPolicyPermit(r)
```

This expresses the **no permission expansion** requirement. A fallback may deny some requests that would normally be permitted—reducing availability—yet it must never create new permissions. **The hard part:** when the PDP or permission source is broken, we may **not know `Allow_current` exactly**. Whenever the subset relation cannot be proven from still-trusted data, the safe solution is **issuing no permit**, rather than assuming the fallback is a subset.

### 2.1. Good and Bad Examples

| Strategy when PDP fails | Preserves permissions? | Explanation |
| --- | --- | --- |
| Deny all protected operations, return temporary error | **Yes** regarding not expanding permissions | The fallback permit set is empty |
| Keep serving help docs **already public under independent config** | **Possibly** | Only when the public path is reliably identified and independent of broken private rights |
| Auto-grant `viewer` to all signed-in users | **No** | A valid account may still be barred from reading a specific document |
| Default to role `admin` when membership query fails | **No** | Missing data turns into elevated privileges |
| Use cached `PERMIT` even after user's access was revoked | **No** | Cache no longer reflects current permissions |
| Use an old policy without knowing what new policy denies | **Cannot assert safety** | New policy may have narrowed permissions |
| Use a verified local PDP with right version, fresh data, and identical boundaries | **Possibly**, if all assumptions hold | Only moves where evaluation runs, without changing grant conditions |

**Necessary but insufficient:** A fallback supporting only `read` and not `write` looks less privileged, yet can still **escalate read access** on private data. Safety cannot be concluded from HTTP method or action name alone.

### 2.2. Difference from Standard Retries and Failover

For many business services, failing over to a replica when the primary node breaks only requires data consistency. For authorization, **permissions gate actions**: a cache or replica holding stale policies/rights can emit a false `PERMIT`.

Therefore, when switching a PDP to a replica, sidecar, or backup policy, verify **trustworthiness, expiration, policy version, revocation status, and attributes**—not merely that the backup returns HTTP 200.

## 3. Fallback Types and Applicability

### 3.1. Safest Fallback: Do Not Execute Protected Operations

The PEP (Policy Enforcement Point) executes only after a valid `PERMIT` decision. If the PDP (Policy Decision Point) does not respond, returns an indeterminate outcome, or fails mandatory obligations, the PEP grants nothing.

```text
Authenticated request ──> PDP timeout / error / no decision
                                   |
                                   v
                            PEP does not execute
                                   |
                                   v
                    Appropriate error or denial response
```

Internally, separate **policy `DENY`** from **`INDETERMINATE`/technical errors** for incident handling; from an execution standpoint, neither is a **permit**. The API may return `403`, `404`, or `503` depending on cause and disclosure policy. Never turn a `503` into an excuse to skip authorization on the next call.

### 3.2. Independently Operating Public Features

**Pre-designed** public endpoints, such as public help documentation or minimal health checks, can keep serving under an independent contract. Keep public paths cleanly separated from private paths: never let an exception calling the PDP turn an arbitrary endpoint public.

If `GET /documents/:id` sometimes reads public documents and sometimes private ones, the server still needs a trustworthy source verifying `visibility = public`. **Never treat a document as public just because `visibility` failed to load.**

### 3.3. Verified Local PDP or Policy Snapshot

An application can distribute signed/verified policies to an embedded/sidecar PDP to keep evaluating when the **remote PDP** fails. This fits when:

1. **The evaluated policy is verified** for integrity, issuer, and permitted version.
2. **Accounts, memberships, ACLs, tenants, and resource states** needed for decisions still come from authoritative, sufficiently fresh sources.
3. Mechanisms exist for **policy changes and permission revocations**, never running a once-valid snapshot forever.
4. The local evaluator applies the **same semantics** for rule combining, `deny`, obligations, and validation as the primary path; never simplify constraints away.
5. If a mandatory condition cannot be verified, the local PDP **issues no `PERMIT`**.

Thus the fallback only moves **where the evaluator runs**, rather than creating permission exceptions. If the source confirming the current version is down and policy may have narrowed, you cannot strictly guarantee an old snapshot stays inside `Allow_current`.

### 3.4. Last-Known-Good Policy: Watch Out for Revocations

**Last-known-good (LKG)** is a previous policy verified and released successfully. LKG helps when a new release has syntax errors, yet **does not equal current-authorized**.

Suppose:

```text
09:00 — Policy v7 allows analyst role to read report data.
09:10 — Policy v8 revokes reading sensitive customer data.
09:11 — Remote PDP fails; API falls back to v7.
09:12 — Analyst reads data that v8 forbade.
```

Fallback v7 **expanded permissions compared to active policy v8**, even though v7 was once valid. Hence you need an explicit contract for LKG usage, checking **current policy epoch/version**, revocation channels, allowed skew window (if any and accepted by the risk model), expiration, and non-fallback actions. For actions needing immediate revocation, **never use a permit from LKG without verifying it remains valid**.

### 3.5. Permit Caches and Signed URLs Are Not Permanent Grants

A cached `PERMIT` is only an outcome computed **for specific inputs at a point in time**. It goes stale when the subject changes tenants, roles are revoked, documents switch owners, lock states change, MFA sessions expire, or policies update.

Similarly, a signed URL for a private file is a **bearer capability**; anyone holding the URL can use it while valid under storage rules. When issued URLs cannot be revoked, policy must account for that grant lifetime. Never issue long-lived links as a workaround for PDP outages.

## 4. Preserving Subject, Action, Resource, and Context Boundaries

A safe fallback must uphold the conditions of the **entire request**, not just an `authenticated=true` flag.

| Component | Failure-prone situation | Fallback invariant |
| --- | --- | --- |
| **Subject** | Auth service holds valid session while user is locked | Disallow if required status cannot be verified |
| **Action** | Sensitive endpoint lacks a rule in old policy | Never auto-grant new actions, especially `export`, `share`, `delete`, `role:grant` |
| **Resource** | Fails to load owner or classification | Never assume caller is owner or classification is public |
| **Tenant** | Role in `T1` used to access `T2` | Membership must match resource's tenant |
| **Environment** | Cannot read MFA timestamp or risk score | Never assume recent MFA or trusted device |
| **Policy** | Snapshot has wrong version or bad schema | Reject any permit whose validity cannot be verified |
| **Obligation** | Mandatory audit or watermarking fails | Do not execute operation if policy requires this obligation |

For example, a user with role `editor` in `T1` may only edit their own unlocked documents. Even if a local PDP sees role `editor`, if the database fails to return `ownerId`, concluding `ALLOW` is still **wrong**. In fallbacks, `UNKNOWN` for a mandatory attribute must never become `true`.

## 5. Decision Model and Failure Branches

```mermaid
flowchart TD
    A[Request at PEP] --> B[Authenticate and collect trusted data]
    B --> C{All mandatory data present?}
    C -->|No| X[Do not execute and report error]
    C -->|Yes| D[Evaluate with primary PDP]
    D --> E{Primary PDP result}
    E -->|DENY| X
    E -->|PERMIT| G{Obligations and conditions still valid?}
    E -->|Timeout or error| H{Permitted backup local PDP available?}
    H -->|No| X
    H -->|Yes| I[Check source, policy version, and validity]
    I --> J{Sufficient constraints provable?}
    J -->|No| X
    J -->|Yes| K[Local PDP evaluates full policy]
    K --> L{Valid PERMIT?}
    L -->|No| X
    L -->|Yes| G
    G -->|No| X
    G -->|Yes| M[PEP executes within granted scope]
```

**Never invoke a fallback to override a valid `DENY` from the primary PDP.** Fallbacks address **unavailability** of the primary path, not a "second try" until some engine accepts the request.

### 5.1. Policies Can Permit Degraded Service Modes

Some products define a **restricted service mode**, such as viewing only non-sensitive job statuses while the permissions backend is down. This is suitable only if the data scope exposed in degraded mode is **proven safe independently**; never use `GET` alone as a low-risk signal.

Permitted example: public service status page containing no tenant data and depending on no protected records. Disallowed example: account summary or customer list page justified as "it's read-only."

## 6. TypeScript Example: PEP with Non-Expanding Fallback

The example illustrates a document-read API in a multi-tenant system. When the remote PDP fails, the app tries the local PDP only if a **trusted-source-verified policy** exists, its **version matches the confirmed current version**, and subject/resource attributes remain valid. These checks must occur in **server-controlled components**, never accepting flags like `fallbackAllowed=true` from clients.

```ts
type Action = "document:read" | "document:update" | "document:export";
type Role = "viewer" | "editor";

type VerifiedSubject = Readonly<{
  userId: string;
  active: boolean;
  tenantId: string;
  role: Role;
  membershipValidUntilMs: number;
}>;

type VerifiedDocument = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "tenant" | "private";
  classification: "standard" | "restricted";
  locked: boolean;
}>;

// Verified* types may only be created by internal verifying adapters.
// TypeScript does not verify signatures or runtime data freshness on its own.
type VerifiedLocalPolicy = Readonly<{
  version: string;
  validUntilMs: number;
  approvedForFallback: true;
  integrityChecked: true;
}>;

type TrustedPolicyFence = Readonly<{
  currentVersion: string;
  checkedAtMs: number;
  validUntilMs: number;
}>;

type Query = Readonly<{
  subject: VerifiedSubject;
  action: Action;
  document: VerifiedDocument;
  nowMs: number; // Trusted server clock
}>;

type Decision =
  | { effect: "PERMIT"; source: "primary" | "local" }
  | { effect: "DENY" | "INDETERMINATE"; reason: string };

function localReadPolicy(query: Query): boolean {
  const { subject, document, action, nowMs } = query;
  // Sample fallback ONLY evaluates document:read.
  if (action !== "document:read") return false;
  if (!subject.active || !Number.isFinite(nowMs)) return false;
  if (!Number.isFinite(subject.membershipValidUntilMs) ||
      nowMs >= subject.membershipValidUntilMs) return false;
  if (subject.tenantId !== document.tenantId) return false;
  if (subject.role !== "viewer" && subject.role !== "editor") return false;
  if (document.classification !== "standard") return false;

  return document.visibility === "tenant" ||
    document.ownerId === subject.userId;
}

function evaluateLocalFallback(
  query: Query,
  policy: VerifiedLocalPolicy | null,
  fence: TrustedPolicyFence | null,
): Decision {
  const unavailable = (reason: string): Decision =>
    ({ effect: "INDETERMINATE", reason });

  if (!policy || !fence) return unavailable("TRUSTED_FALLBACK_DATA_MISSING");
  if (!Number.isFinite(query.nowMs)) return unavailable("INVALID_SERVER_CLOCK");
  if (!Number.isFinite(policy.validUntilMs) ||
      !Number.isFinite(fence.validUntilMs) ||
      !Number.isFinite(fence.checkedAtMs) ||
      !policy.version || !fence.currentVersion) {
    return unavailable("INVALID_FALLBACK_METADATA");
  }
  if (!policy.integrityChecked || !policy.approvedForFallback) {
    return unavailable("POLICY_NOT_VERIFIED");
  }
  if (query.nowMs >= policy.validUntilMs || query.nowMs >= fence.validUntilMs) {
    return unavailable("FALLBACK_DATA_EXPIRED");
  }
  if (fence.checkedAtMs > query.nowMs ||
      policy.version !== fence.currentVersion) {
    return unavailable("POLICY_VERSION_NOT_CURRENT");
  }

  // A complete policy must still verify all active conditions.
  // This example only uses local permit for narrowly constrained document:read.
  if (!localReadPolicy(query)) {
    return { effect: "DENY", reason: "LOCAL_POLICY_REJECTED" };
  }
  return { effect: "PERMIT", source: "local" };
}

interface PolicyClients {
  primary: {
    evaluate(query: Query): Promise<"PERMIT" | "DENY" | "INDETERMINATE">;
  };
  fallback: {
    loadVerifiedPolicy(): Promise<VerifiedLocalPolicy | null>;
    loadTrustedPolicyFence(): Promise<TrustedPolicyFence | null>;
  };
}

async function decideWithSafeFallback(
  query: Query,
  clients: PolicyClients,
): Promise<Decision> {
  try {
    const primary = await clients.primary.evaluate(query);
    if (primary === "PERMIT") return { effect: "PERMIT", source: "primary" };
    if (primary === "DENY") return { effect: "DENY", reason: "PRIMARY_DENIED" };
    // INDETERMINATE must never automatically become PERMIT.
    return { effect: "INDETERMINATE", reason: "PRIMARY_INDETERMINATE" };
  } catch {
    // Only try local path when remote is unavailable; never override DENY.
    try {
      const [policy, fence] = await Promise.all([
        clients.fallback.loadVerifiedPolicy(),
        clients.fallback.loadTrustedPolicyFence(),
      ]);
      return evaluateLocalFallback(query, policy, fence);
    } catch {
      return { effect: "INDETERMINATE", reason: "FALLBACK_UNAVAILABLE" };
    }
  }
}
```

**Explanation of guarantees and limits:**

1. `loadVerifiedPolicy()` must verify source/issuer, signature, or equivalent integrity mechanism and return only policies approved for fallback. A self-asserted boolean `integrityChecked` **is not security evidence**; clients must never construct this object.
2. `loadTrustedPolicyFence()` must report via an independent mechanism that the **authoritative policy version** remains trustworthy within its valid window. If the version confirmation source is also lost, fallback **cannot assume old policy stays valid**.
3. `VerifiedSubject` and `VerifiedDocument` must contain attributes from trusted server sources. For instance, checking `membershipValidUntilMs` does not replace membership revocation; for immediate revocation guarantees, check **latest revocation status** before permitting.
4. `localReadPolicy()` is just an illustrative restricted read policy. **Being restrictive does not prove it is a subset of current policy**: equivalence/subset verification tests or proofs against published policy are required. If current policy also demands MFA, dedicated ACLs, consent, or other rules, the local evaluator must check them or deny.
5. Add timeouts to `primary.evaluate()` and fallback calls. `primary` should be accepted only after verifying responder identity, schema, policy version, and decision obligations; the sample interface focuses on the error branch and omits those infrastructure checks.

At a real endpoint, the **PEP executes only when the `PERMIT` remains trustworthy** and mandatory obligations have finished. `DENY`, `INDETERMINATE`, timeouts, exceptions, or expired policies/fences must never convert to allow. If the system requires instantaneously verified sources that fallback cannot satisfy, the right solution is **not using a local permit branch**.

### 6.1. A Minimal PEP Integration

```ts
// Pseudocode: requireAuthentication, repository, and clients are app dependencies.
app.get("/tenants/:tenantId/documents/:id", requireAuthentication,
  async (req, res) => {
    // Never take principal, role, or tenant membership from request body.
    const subject = await directory.loadVerifiedMembership(
      req.auth.userId, req.params.tenantId,
    );
    if (!subject) return res.sendStatus(403);

    const document = await documents.findByTenantAndId(
      req.params.tenantId, req.params.id,
    );
    if (!document) return res.sendStatus(404);

    const decision = await decideWithSafeFallback({
      subject,
      action: "document:read", // Action fixed by endpoint.
      document,
      nowMs: Date.now(),
    }, policyClients);

    auditAuthorization(req.auth.userId, document.id, decision);
    if (decision.effect !== "PERMIT") {
      return res.sendStatus(decision.effect === "DENY" ? 403 : 503);
    }

    return res.json(toAuthorizedDocumentView(document));
  });
```

This is responsibility pseudocode, **not a standalone runnable app**. In production, any exception fetching membership/resource or enforcing obligations must also **halt** the request before returning data. For private resources, apply existence-hiding policy (`404`) appropriately. Never let the API construct `VerifiedSubject` from headers like `X-Role: admin`.

## 7. Why Must Fallbacks Not Skip Obligations or Other Execution Paths?

A `PERMIT` decision sometimes carries **obligations** like mandatory auditing, watermarking, business justification, or step-up MFA. If the primary path enforces these obligations while the fallback skips them, the two paths are **no longer policy-equivalent**.

Paths requiring consistent protection:

- **Synchronous APIs:** never return data just for holding a valid session.
- **Background jobs:** never trust `allowed=true` in a queue payload without verifying scope/validity at execution.
- **Downloads/exports:** a file generated while authorized is not automatically downloadable after revocation; check policy at download time.
- **CDNs/signed URLs:** issued URLs can outlive permissions; lifetimes and revocation controls must match.
- **Search/caches:** results scoped to An's rights must never be served to Binh, even if the policy service fails.
- **Bulk operations:** action permission does not replace checking each ID and each tenant.

For writes, **time-of-check to time-of-use (TOCTOU)** also applies: between check and update, the document gets locked or the subject loses access. Fallbacks must not bypass transactions, conditional updates, or commit-boundary re-checks when needed.

## 8. Deploying Safe Fallbacks in Operations

### 8.1. Design Before Incidents Occur

Never wait until the PDP breaks to decide "temporarily allow role X." Maintain clear operational docs and policies per resource tier:

| Resource / operation tier | Example | Conservative fallback behavior |
| --- | --- | --- |
| **Independent public** | Public help content | Continue if no private data is needed |
| **Private data** | Customer documents, user lists | Use only fully valid PDP/policy; otherwise block |
| **Sensitive operations** | Export, invoice approval, role grant, funds transfer | Never fall back to old cached permits; require full checks and obligations |
| **Restricted internal ops** | Viewing non-sensitive ops dashboard | Only with independent policy and confirmed non-sensitive data |
| **Emergency path (break-glass)** | Special incident remediation | Dedicated pre-approved mechanism, strong identity, narrow scope, and audit; never "skip authorization" |

### 8.2. Versioning and Revocation Policies

The PAP (Policy Administration Point) should publish policies with **ID, version, effective window, action catalog, and approval record**. When policy changes, mechanisms must update or invalidate snapshots/caches across affected PDPs/PEPs.

If **immediate revocation** is required, fallbacks must check the latest revocation source or **issue no permits**. If the organization accepts a **bounded staleness window** for availability, that must be an approved, measured risk decision; **never claim an absolute no-permission-expansion invariant** during windows where policies or permissions changed unknown to the fallback.

### 8.3. Timeouts, Retries, Circuit Breakers, and Recovery

- Bound PDP timeouts so requests do not hang indefinitely; without a permit, fail/block.
- Bounded idempotent retries are fine, yet **never retry a partially executed write** without duplicate controls.
- Circuit breakers shield failing PDPs from overload; when open, never auto-open access.
- Policy rollbacks require authorization, change history, and verification that the rollback does not re-grant revoked rights against policy.
- Monitor policy distribution health, attribute freshness, timeouts, cache hits, and actual execution outcomes.

## 9. Audits and Monitoring Signals

Separate **policy denials** from **blocks due to insufficient fallback grounds**, because remediation differs. Example:

```json
{
  "requestId": "req_731",
  "subjectId": "usr_an",
  "tenantId": "T1",
  "resourceId": "DOC-42",
  "action": "document:read",
  "decision": "INDETERMINATE",
  "enforcement": "BLOCKED",
  "path": "fallback",
  "reason": "POLICY_VERSION_NOT_CURRENT",
  "fallbackPolicyVersion": "documents-v7",
  "requiredPolicyVersion": "documents-v8"
}
```

Never log access tokens, valid signed URLs, passwords, raw cookies, or private document contents. Permission metadata itself can be sensitive, so logs and dashboards need read access controls. Key operational signals include: fallback invocation rate, fallback block rate, policy version mismatch counts, membership/ACL freshness age, obligation failure counts, revocation lag, and **any instance where fallback permits while the authoritative path denies** (a critical warning requiring immediate investigation).

Never use rising `ALLOW` counts as a metric of fallback success: the goal of a secure fallback is **zero increase in unauthorized access**, while reducing disruption only where business operations can truly run safely.

## 10. Non-Expanding Fallback Test Matrix

Include unit tests for decision functions plus integration/fault-injection tests across PEP, PDP, PIP, policy distribution, cache, and storage. Specifically test **policies/permissions changing during outages**.

| Case | Simulated scenario | Expected |
| --- | --- | --- |
| Primary PDP healthy, allows | Valid role, tenant, owner, and context | Executes per `PERMIT` and obligations |
| Primary PDP denies | `DENY` due to wrong owner | **Never** tries fallback to override |
| PDP timeout, no local PDP | No permit received | Not executed, appropriate service error |
| Local PDP has valid policy/current fence | Policy and attributes verified, conditions met | May permit only within proven scope |
| Missing policy fence | Current version unknown | Fallback issues **no** permit |
| Snapshot version mismatch | Local policy `v7`, current `v8` | Fallback issues **no** permit |
| Policy expired | `now >= validUntilMs` | Fallback issues **no** permit |
| Membership expired | `now >= membershipValidUntilMs` | **DENY**, no silent renewal |
| User permission revoked | Session valid, role deleted | Never use stale permit; **DENY** |
| Missing data | Cannot verify tenant, owner, classification | Never default safe; **block** |
| Cross-tenant access | Role in `T1`, doc in `T2` | **DENY** |
| Another user's private document | Same tenant, not owner | **DENY** per illustrative policy |
| Read-only supported yet data restricted | Read-only fallback, restricted resource | **DENY**; read-only is insufficient |
| Sensitive actions | `document:export`, `role:grant`, `invoice:approve` | Never bypass mandatory checks |
| Mandatory obligation fails | Policy-required audit/watermark fails | PEP does not execute |
| Cross-user cache | An and Binh share query with different rights | Never serve An's permit to Binh |
| Old signed URL | Permission revoked after URL issued | Behavior obeys designed revoke/expiry limits; never issue new unauthorized links |
| Delayed background job | User loses permission after submitting job | Does not execute from stale permit flag |
| Policy v8 narrows v7 while remote PDP fails | Local still holds v7 | **Never** fallback-permit v7 when validity cannot be proven |
| Cached permit under old policy | Permit within TTL while policy/ACL changed | Cache never overrides revocation requirements |
| API forgot PEP | File download endpoint skips permission check | Integration tests catch the bypass |

### 10.1. Invariant Property Testing

Across a realistic request suite (right tenant, wrong tenant, varied owners, varied roles, varied states), run **both authoritative current policy and fallback** in a test environment with consistent facts:

```text
for every request r:
    if fallback(r) == PERMIT:
        assert authoritativeCurrentPolicy(r) == PERMIT
```

This test catches fallbacks that omit ABAC conditions or grant overly broad actions. However, **static-data tests cannot replace live revocation/permission awareness in production**. Always add fault injection: disconnect PDP, drop policy fence, mutate role or owner, expire MFA, bump versions, spoof invalid responses, and assert **no secret data is returned or mutated outside permissions**.

### Case Study Exercise

Lan has role `analyst` in tenant `T1`. At 09:00 policy `v3` allows Lan to read customer report `R-15`; at 09:05 policy `v4` revokes that right. At 09:06 the remote PDP fails while the local PDP holds `v3`. Lan then requests to read `R-15`, and a colleague in tenant `T2` tries fetching `R-15` by ID.

**Question:** May the local PDP return `PERMIT` from `v3`? What happens to the user in `T2`? If the system keeps serving a public maintenance notice page, does that conflict with fail-safe?

**Answer:** The local PDP **must not grant permit from `v3`** because active policy `v4` revoked the permission; even without knowing whether `v4` exists, `v3` cannot be proven a subset of current rights. The `T2` user must be blocked by tenant boundaries. An **independently designed public** maintenance page can stay operational if it reads no protected data and does not depend on broken permission assumptions. All three outcomes obey the goal of **creating no extra access**.

## 11. Key Takeaways

- **Fallbacks must not expand permissions** means every operation permitted by a fallback must still be permitted under current authoritative policy; if unprovable, **issue no permit**.
- **Deny by default and fail closed** are foundational: `DENY`, `INDETERMINATE`, timeouts, policy errors, or missing mandatory attributes never become `ALLOW`.
- **Last-known-good, cached permits, and read-only modes are not automatically safe**. Permissions, ACLs, tenants, policy versions, or contexts can change and invalidate fallbacks.
- **The PEP enforces only trustworthy permits**, preserving RBAC/ABAC conditions, object-level and tenant rights, obligations, and checks across all APIs, jobs, caches, and downloads.
- You may sustain **independent public features** or evaluate via a **qualified local PDP**, provided proof exists for source, version, validity, freshness, and matching revocation controls.
- **Operations and testing** must target policy drift, permission revocation, missing facts, stale versions, failovers, audits, and the invariant that fallbacks never create extra unauthorized access.
