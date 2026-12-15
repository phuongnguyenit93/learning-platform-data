# Fallback Policy — Safe Backup Policy When Normal Permission Decisions Cannot Be Made

## Learning Objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization decisions must rely on **principal, action, resource, and context**. The **Fail-safe** chapter focuses on keeping the system secure when permission data, services, or evaluation workflows fail. The **Fallback policy** lesson explains which policy applies when the primary authorization path cannot yield a trustworthy result, and why keeping operations running does not mean granting permissions automatically.

After this lesson, you can:

1. Distinguish **fallback policy**, **deny by default**, **fail closed**, **default rules**, **technical failover mechanisms**, and **break-glass**.
2. Classify PDP/PIP outages, missing policies, identity errors, connection errors, and stale permission data to pick the right response.
3. Design fallbacks by **action**, **resource**, **tenant**, **sensitivity**, and **validity window**, preserving RBAC, ABAC, and object-level boundaries.
4. Implement server-side fallback execution without turning timeouts, policy failures, or unverified data into default **ALLOW** access.
5. Measure, audit, test degraded fallback modes, and plan recovery back to the primary authorization path without leaking data or expanding privileges.

## 1. What Is a Fallback Policy?

A **fallback policy** is a **pre-designed rule or ruleset** defining how the system handles authorization requests when the primary decision path is unavailable or cannot supply a trustworthy result. It may decide to **deny**, **pause functionality**, **switch to a sufficiently trusted backup evaluator**, or **continue a narrow, explicitly approved subset of features**.

Example: A system has a documents API using **authorization-service** as its PDP. When the PDP disconnects, the application can:

- Deny all operations requiring dynamic permissions, such as editing or deleting private documents.
- Continue serving selected **confirmed-public** articles via a local public policy, provided local metadata and config remain trustworthy, fresh enough, and require no dynamic permission decisions.
- Use a **local PDP** carrying verified policies, if the architecture distributes policies and permission data while guaranteeing required safety invariants.

Core point: **losing the primary evaluation path does not equate to granting access**. A permitting fallback must be **another trustworthy decision path**, with pre-defined scope and constraints, never a default boolean `true`.

~~~text
request (principal, action, resource, context)
          |
          v
     Primary policy path
          |
    +-----+---------------------+
    |                           |
Trustworthy result         Cannot evaluate
    |                           |
Enforce exact result       Approved fallback policy
                               |
                    +----------+-----------+
                    |                      |
             Sufficient ALLOW         Conditions unmet
             proof per backup rule    -> DENY / unavailable
                    |
             Execute strictly within scope
~~~

A fallback policy is not merely setting a timeout or picking a backup server. Technical configuration chooses where to call the PDP; **policy** decides which actions are permitted in that state.

## 2. Distinguishing Easily Confused Concepts

| Concept | Question answered | Key point |
| --- | --- | --- |
| **Default decision** | When no allow rule applies, what is the outcome? | For protected resources, no valid ALLOW means **DENY** |
| **Fail closed** | When evaluation fails or trusted evidence is missing, what executes? | Never perform a permissioned action when valid access cannot be determined |
| **Fallback policy** | When the primary authorization path is unavailable, which backup rule applies? | May deny, switch to backup PDP, or grant narrow access under a vetted separate policy |
| **Fail open** | When the safeguard fails, does the system allow automatically? | Highly dangerous for private APIs; never turn errors into default ALLOW |
| **Circuit breaker** | When a dependency fails, do we keep calling it? | Purely a technical overload guard; does not decide user permissions |
| **Cached decision** | Do we reuse a previous result? | Only while valid for the exact inputs, policy version, and freshness rules |
| **Break-glass** | Who may use emergency privileges under what conditions? | Controlled exception grant workflow, not opening the whole system by default |

**Distinguishing example:** When no rule exists for delete, that is **default DENY**, not a trigger to invoke a fallback hoping to allow deletion. When the PDP returns **DENY**, the PEP must enforce the denial; never call a more permissive fallback to "retry until ALLOW."

A fallback may simply return **DENY**. Even that is valuable: it explicitly defines safe behavior during outages and how the system responds to users.

## 3. In Which Situations Does a Fallback Apply?

Never lump every error into a single **PDP unavailable** bucket. Classification directly determines whether fallback activation is allowed.

| Scenario | Nature | Safe handling |
| --- | --- | --- |
| PDP returns valid **PERMIT** | Primary decision available | Execute within evaluated scope, apply obligations |
| PDP returns **DENY** | Explicit refusal | Block; **never** switch to a permissive fallback |
| PDP returns **NOT_APPLICABLE** | No applicable rule | **Deny by default**, unless part of a defined policy-combining algorithm |
| PDP returns **INDETERMINATE** | Rule could not evaluate or facts insufficient | **Fail closed**; never apply an arbitrary permissive fallback |
| Determinable PDP timeout/disconnect | Primary decision path unavailable | Consider **approved** backup path if preconditions hold; otherwise block |
| PDP connection has wrong cert/identity | Result origin unverified | Block, report incident; never trust an unauthenticated substitute |
| Unauthenticated principal or invalid token | No trusted identity when action requires auth | Deny; never treat token errors as signals to open anonymous mode |
| Resource's true tenant cannot be determined | Missing proof of data boundary | Deny for protected resources |
| Backup policy snapshot expired or corrupted | Backup permission source no longer trustworthy | Deny; never extend validity indefinitely just because system is failing |
| Only metadata for public articles remains trusted | May use separate approved public rule | Allow only defined public actions; never open private data |

**Note:** If a PDP response has a bad schema, missing request binding, or signs of tampering, this may be a security incident rather than a plain outage. Conservative design **denies immediately**, raises an alert, and never switches to an allow fallback.

## 4. Safety Principles That Must Not Be Broken

A fallback policy must preserve the semantics of permission decisions:

1. **Deny by default:** Without a decision path returning a **valid PERMIT**, never execute the protected action.
2. **Least privilege:** Fallbacks never grant broader actions, broader tenants, or larger resource sets than approved rules allow.
3. **Trustworthy data:** Principal, tenant, resource owner, classification, public state, and grants must be verified at authoritative sources; never trust client-supplied bodies/headers.
4. **Exact action:** Read access never turns into edit, delete, share, export, or policy modification.
5. **Exact tenant and object:** Decisions granted for tenant A are invalid in tenant B; rights on resource X do not implicitly apply to Y.
6. **Freshness and revocation:** Use snapshots/cached decisions only within defined time windows and revocation rules. If mandatory safety conditions cannot be proven, deny.
7. **Never override explicit DENY:** A denial from the primary path must never be overwritten with PERMIT by a fallback.
8. **Audit and observability:** Records must separate primary decisions, fallback decisions, activation triggers, and execution outcomes.

In some applications, **pausing operations** reduces availability. That is a tradeoff to design and communicate upfront, rather than accepting unauthorized access to avoid error notices.

## 5. Common Fallback Models

### 5.1. Deny-All Fallback for Sensitive Operations

The safe default without a PDP is **blocking** actions needing personal or dynamic permissions.

Examples: **document.update**, **document.delete**, **invoice.export**, **tenant.admin**, **policy.publish**, **secret.read** must never auto-open when the PDP fails.

~~~text
If PDP is unavailable
AND action belongs to the set requiring dynamic authorization
THEN refuse execution and return an appropriate error
~~~

This is usually the right choice when membership, owner, ACL, legal hold, token revocation, or policy freshness cannot be guaranteed.

### 5.2. Failing Over to a Trusted Backup PDP

If multiple trusted, policy-synced PDP instances exist, the PEP may call a backup instance. Preconditions require authenticating the identity and integrity of the responder; policy version, tenant data, and decision sync must satisfy the contract.

~~~mermaid
flowchart TD
    E["PEP receives request"] --> A["Primary PDP"]
    A -->|"Valid PERMIT or DENY"| ENF["PEP enforces decision"]
    A -->|"Cannot connect"| B["Authenticated backup PDP"]
    B -->|"Valid result, policy/data fresh enough"| ENF
    B -->|"Error, missing data, unsuitable version"| NO["DENY / unavailable"]
~~~

Switching endpoints is **failover**, which does not automatically prove correctness. A running backup PDP using a revoked policy can still produce wrong decisions.

### 5.3. Local PDP with Controlled Policy Snapshot

The PEP can run a policy engine in-process or as a sidecar using a pre-distributed policy bundle. Enforce constraints:

- **Source and integrity:** policy bundles come only from trusted publishers, versioned and integrity/signature-checked when needed.
- **Expiration:** snapshots have a max validity window; once expired, reject or run another approved backup procedure.
- **PIP data:** attributes, groups, memberships, or ACLs needed by the policy must come from sources with matching freshness. Correct policies on stale data still cause wrong grants.
- **Scope:** which actions/resources can be evaluated offline; never equate being able to read a policy file with having enough data for dynamic decisions.
- **Rollback:** procedure to purge defective or revoked snapshots.

A local policy engine **does not bypass fail closed**. It only relocates evaluation and improves availability while keeping full safety constraints intact.

### 5.4. Intentional Public / Restricted-Feature Mode

A website may keep serving publicly published articles from trusted local metadata while locking edit/delete/private-read APIs. This is an example of **degraded mode**: remaining functionality is bounded by explicit rules.

~~~text
PERMIT only if:
  action == article.read
  AND article.visibility == public
  AND article.publicationStatus == published
  AND article.exposureHold == false
  AND metadata source and local policy remain trustworthy and fresh enough
  AND returned projection contains only public fields
~~~

Never apply this model to private resources just because the client tags them **public**. Any transition from public to private must reflect within required freshness bounds; if that cannot be guaranteed, fallback must block.

### 5.5. Enqueueing Instead of Executing

For business-critical writes needing dynamic authorization, you may **accept the request as a deferred intent**, rather than executing while the PDP is down. However:

- **Accepting a job** does not mean the final action is authorized.
- The job must record actor, authenticated principal, action, resource, tenant, request ID, and needed context without widening scope.
- When running later, the worker must re-check current permissions and state per policy, or verify a purpose-built valid authorization token.
- The client must receive a clear **request accepted** status rather than **executed successfully**.

If enqueueing itself touches protected resources or risks data leaks, intake must still carry appropriate security controls.

## 6. Example Risk-Based Fallback Matrix

Suppose a SaaS system has tenants **alpha** and **beta**, a private documents API, and a public news API.

| Action | Resource | Condition when primary PDP fails | Fallback decision |
| --- | --- | --- | --- |
| **article.read** | Public, published article | Trusted metadata and valid local policy, returns public projection | May **PERMIT** per explicit fallback rule |
| **article.update** | Any article | Requires dynamic ACL/role | **DENY** |
| **document.read** | Tenant private document | Cannot verify current owner, membership, ACL | **DENY** |
| **document.update** | Private document | Mutates data and has object-level constraints | **DENY** |
| **document.delete** | Private document | Hard-to-reverse consequences, possible legal hold | **DENY** |
| **invoice.export** | Financial data | Cannot confirm membership/scope and current state | **DENY** |
| **tenant.admin** | Tenant admin policy | Needs elevated rights and can affect many resources | **DENY** |
| **report.generate** | Pending job | Stores only authenticated intent without disclosing data | May **queue pending**, yet worker must still authorize before running |

**Illustrative nature:** This is a conservative design choice, not a universal table for every product. Even `article.read` gets PERMIT only with an **independent public policy** and trustworthy status source. Otherwise, deny or report unavailable.

## 7. Fallbacks and RBAC, ABAC, Object-Level, and Tenant Permissions

Permissions in many systems combine roles and attributes; fallbacks must preserve those boundaries.

### 7.1. RBAC

An **editor** role in tenant alpha does not grant **document.update** in beta. If the primary PDP fails and current roles cannot be retrieved, never allow simply because the client sends **role=editor** or an old token contains that role.

If signed role snapshots exist, clearly specify maximum age and how **role revocation** propagates. For high-risk rights, stale role data is usually insufficient to authorize.

### 7.2. ABAC

A permission may be blocked by classification, legal hold, authentication assurance, account status, contract expiration, or context conditions. Fallbacks must never evaluate missing attributes as if the condition passed.

For example, **document.delete** cannot ignore **legalHold=true** or unverified attributes. If the PIP supplying legal hold is unavailable, the safe choice is denying deletion.

### 7.3. Object-Level Permissions

A user with **document.read** on doc-A cannot automatically read doc-B. Cache/decisions from object A must never be reused for B. Any fallback based on ACL snapshots must bind **resourceId**, action, principal, tenant, and timestamp appropriately.

### 7.4. Tenant Isolation

A tenant chosen by the client via URL/header is **input**, not permission. The server must load the resource's real tenant from a trusted source. If true tenant cannot be verified, never allow fallback based on path **/tenants/alpha/**.

For systems permitting cross-tenant sharing, those rights require explicit policies; a connection failure is no excuse to open system-wide sharing.

## 8. PEP–PDP Contract and Fallback Selection

**PEP (Policy Enforcement Point)** intercepts requests and enforces decisions. **PDP (Policy Decision Point)** evaluates policies. **PIP** supplies trusted attributes; **PAP** manages and distributes policies.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as PEP: API server
    participant D as Primary PDP
    participant L as Local fallback policy
    participant R as Resource store
    C->>E: Request + credentials
    E->>E: Authenticate and normalize principal/action
    E->>R: Load trusted resource metadata
    R-->>E: Metadata and version
    E->>D: Request decision bound to inputs
    alt Primary PDP responds validly
        D-->>E: PERMIT / DENY / NOT_APPLICABLE / INDETERMINATE
        E->>E: Enforce result with exact semantics
    else PDP connection interrupted
        E->>L: Evaluate approved fallback rules
        L-->>E: Narrow PERMIT or DENY
    end
    E->>R: Access only on valid PERMIT
    E-->>C: Response per API contract
~~~

**Never route around a primary PDP `DENY`.** Fallbacks are not a tool to "try another PDP until a favorable answer shows up." Separate activation conditions for infrastructure faults and clear response contracts are required.

The PDP caller must authenticate the **caller service**, and the PEP must verify **results from a trusted PDP**. Transport protection (TLS/mTLS, workload identity, or appropriate tokens) does not replace checking business attributes.

## 9. TypeScript Example: Fallback Only for Approved Public Reads

The example below assumes the server authenticated the request per endpoint requirements, normalized the action, and loaded article metadata from a trusted datastore. Local policy is deployed through an internal release pipeline; **never** take fallback policies or metadata from client request bodies.

Illustrative configuration: when the PDP hits a **verified connection error**, the PEP only allows reading **public + published** articles, provided the local policy has not expired and metadata age is within acceptable bounds. Anything else is blocked.

~~~typescript
type Action = "article.read" | "article.update" | "article.delete";
type Decision = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type VerifiedPrincipal = {
  kind: "user" | "anonymous";
  id: string | null;
};

type TrustedArticle = {
  id: string;
  tenantId: string;
  visibility: "public" | "private";
  publicationStatus: "published" | "draft";
  exposureHold: boolean;
  version: number;
  // Timestamp when metadata was confirmed from authoritative source.
  verifiedAtMs: number;
};

type TrustedFallbackConfig = {
  // Loaded via trusted config/policy bundle, never from request.
  active: boolean;
  validUntilMs: number;
  maxMetadataAgeMs: number;
  allowedAction: "article.read";
};

type PdpOutcome =
  | { kind: "DECISION"; decision: Decision }
  | { kind: "UNAVAILABLE" }
  | { kind: "INVALID_RESPONSE" };

type EvaluationResult = {
  allowed: boolean;
  source: "primary" | "fallback" | "deny";
  reason: string;
};

function localPublicFallback(
  action: Action,
  article: TrustedArticle,
  config: TrustedFallbackConfig,
  nowMs: number
): boolean {
  if (!config.active || nowMs >= config.validUntilMs) return false;
  if (action !== config.allowedAction) return false;
  if (article.visibility !== "public") return false;
  if (article.publicationStatus !== "published") return false;
  if (article.exposureHold) return false;
  if (article.version < 1) return false;

  const ageMs = nowMs - article.verifiedAtMs;
  if (ageMs < 0 || ageMs > config.maxMetadataAgeMs) return false;
  return true;
}

function decideWithFallback(
  principal: VerifiedPrincipal,
  action: Action,
  article: TrustedArticle,
  primary: PdpOutcome,
  config: TrustedFallbackConfig,
  nowMs: number
): EvaluationResult {
  // principal must be constructed by a trusted auth layer.
  if (principal.kind === "user" && !principal.id) {
    return { allowed: false, source: "deny", reason: "invalid_principal" };
  }

  if (primary.kind === "DECISION") {
    // DENY/NOT_APPLICABLE/INDETERMINATE are all blocked.
    return primary.decision === "PERMIT"
      ? { allowed: true, source: "primary", reason: "primary_permit" }
      : { allowed: false, source: "deny", reason: "primary_not_permit" };
  }

  if (primary.kind === "INVALID_RESPONSE") {
    return { allowed: false, source: "deny", reason: "invalid_pdp_response" };
  }

  // Only consider narrow fallback when PDP is genuinely UNAVAILABLE.
  if (localPublicFallback(action, article, config, nowMs)) {
    return { allowed: true, source: "fallback", reason: "approved_public_read" };
  }
  return { allowed: false, source: "deny", reason: "fallback_not_permitted" };
}
~~~

**Remaining production requirements:**

- **PdpOutcome** must come from a trusted, service-authenticated PDP client that accurately classifies timeouts/response errors; HTTP callers must never supply **UNAVAILABLE** themselves.
- The primary **PERMIT** path still needs PEP checks binding the response to the right principal, action, resource, tenant, version, and obligations. The code above intentionally isolates fallback handling and assumes the PDP client handles those verifications.
- **TrustedArticle** must be server-fetched and runtime-validated; TypeScript types **never make JSON trustworthy on their own**.
- When reading articles, the API returns only an approved **public projection**, never raw records holding private fields. If you cannot guarantee the returned content is still public at use time, do not serve via fallback.
- **TrustedFallbackConfig** needs a release pipeline, integrity protection, validity bounds, and revocation capability. The example uses only a local timestamp, without implementing bundle signatures or config sync.
- If a request presents invalid credentials, authentication must reject it—**never** silently downgrade to anonymous to use a public fallback.
- **article.update** and **article.delete** are always blocked on this fallback path. Other actions need dedicated policies, never reusing a PERMIT just because it targets the same resource.

### 9.1. Examples Guarding Against Fail Open

~~~typescript
// WRONG: PDP errors -> treated as permitted.
async function unsafeGuard(): Promise<boolean> {
  try {
    return await remotePdpAllow();
  } catch {
    return true;
  }
}

// WRONG: permits even when decision is NOT_APPLICABLE/INDETERMINATE.
function unsafeDecision(decision: Decision): boolean {
  return decision !== "DENY";
}

// RIGHT for sensitive actions: only a valid PERMIT allows.
function enforceSensitiveAction(decision: Decision | null): boolean {
  return decision === "PERMIT";
}
~~~

**Illustrative functions are standalone snippets**, not complete real APIs. When the PDP fails, a sensitive API must record the reason and **not execute the operation**, even though client messages may vary by scenario.

## 10. Is a Permission Cache a Safe Fallback?

Caching reduces latency and preserves some availability, yet a **permit cache** is a major risk source if permissions can be revoked or resources change.

At a minimum, a cache key should capture **principal, actor/delegated scope (if any), action, resourceId, tenant, context attributes affecting policy, and necessary policy/resource versions**.

~~~text
Unsafe:
  cache["doc-72"] = PERMIT

Scope-bound needed:
  cache[principalId, action, resourceId, tenantId,
        resourceVersion, policyVersion, relevantContext] = result
~~~

Even a good key is not enough. Stale decisions become invalid when:

- User is locked, membership/role is revoked, or grant is withdrawn.
- Resource changes tenant, switches owner, becomes private, or gets a legal hold.
- Role permissions change, a new policy adds a DENY rule, MFA/session expires.
- A delegated token is revoked or a job's authorization expires.

**Design recommendation:** for deletion, policy modification, sensitive data export, or admin permissions, never use stale cached PERMITs when revocation effectiveness cannot be guaranteed. For low-sensitivity reads, the system still needs an **approved risk policy** covering TTL, revocation, and acceptable staleness; never apply this broadly to every API.

Safe recovery cannot be achieved merely by cranking TTL way up. When an offline permit cache serves as a fallback, scope, duration, and impact on revocations must be controlled design decisions.

## 11. Fallbacks, Write Operations, and TOCTOU

Even after the PDP returns PERMIT, resource state or permissions can change between check and execution (**time-of-check to time-of-use**). During fallback mode, the risk grows because some data sources are unavailable.

For **document.delete**, for example:

1. PEP authenticates principal.
2. Normal PDP checks tenant, delete permission, legal hold, document state.
3. PDP/PIP disconnects; active legal hold cannot be verified.
4. If the PEP uses a stale PERMIT and deletes, the document may be destroyed against policy.

Safe handling: **do not delete** when mandatory data is missing; report unavailable and allow retrying later. If business workflows support async deletion, you can enqueue a **delete intent**, yet never execute before obtaining a trustworthy authorization decision and state verification.

When performing writes, continue using transactions, suitable locks, versioning, or conditional writes so concurrent changes cannot violate policy.

## 12. Process for Designing a Fallback Policy

### Step 1 — Define Business Goals and Protected Assets

List endpoints, actions, resource types, tenants, and sensitivity tiers. Specify where degraded functionality is acceptable and where operations must halt to protect data. Never start with a requirement that "every API must always return 200."

### Step 2 — Threat Model Failure Scenarios

Examine PDP outages, PIP failures, bad ACL data, version drift, network drops, expired certificates, client-induced timeouts, and concurrent permission revocations.

Ask explicitly: **If an attacker knocks the PDP offline, can they force the system to open a permission normally denied?** If yes, the fallback introduces a bypass path.

### Step 3 — Define Exact Triggers

Activate the backup path only in **approved states**, such as the remote PDP being unreachable after a controlled timeout. Never treat DENY, NOT_APPLICABLE, invalid tokens, or tampered responses as triggers for a fallback PERMIT.

### Step 4 — Bound Actions and Conditions

Build an action/resource table as in section 6. Every fallback PERMIT must specify policy source, tenant/object scope, ABAC conditions, expiration, required facts, and enforcement obligations. If those conditions cannot be guaranteed, the outcome is DENY.

### Step 5 — Manage Fallback Policy Lifecycle

Fallback policies must be approved, tested, and published by the **PAP** with versions. Only trusted PEPs/PDPs may fetch that configuration. Include TTL, integrity/signatures where fitting, rollbacks, safe kill switches, and revocation of faulty policies.

### Step 6 — Design Responses and User Experience

Separate **403 Forbidden** for insufficient permission, **404 Not Found** when hiding resources, **503 Service Unavailable** for broken dependencies, and **202 Accepted** when merely queueing requests unexecuted. Not every system must use identical codes, yet **returned statuses must never assert success when an operation has not completed**.

### Step 7 — Audit and Observe

Record decision source as **primary**, **fallback**, or **deny due to error**. Measure activation frequency, time spent in degraded mode, actions executed via fallback, and block rates. Alert whenever fallbacks trigger unexpectedly or persist too long.

### Step 8 — Test Recovery and Learn

Test cutting PDP connections, breaking token services, expiring policy bundles, switching tenants, and revoking roles while fallback is active. Once the primary path recovers, return to normal operation without dropping audits or leaving backup policies active past expiration.

## 13. Auditing Fallback Decisions

Illustrative record:

~~~json
{
  "requestId": "authz-284",
  "actorPrincipalId": "svc-content-api-prod",
  "principalId": "usr-42",
  "action": "article.read",
  "resourceId": "article-71",
  "tenantId": "alpha",
  "decisionSource": "fallback",
  "decision": "PERMIT",
  "reason": "approved_public_read",
  "policyVersion": "fallback-v3",
  "resourceVersion": 8,
  "fallbackTrigger": "primary_pdp_unavailable",
  "enforcementOutcome": "public_projection_returned"
}
~~~

Distinguish:

- **Authorization decision:** PERMIT/DENY issued by primary or fallback.
- **Enforcement/execution outcome:** whether the request was actually blocked, returned filtered public data, or succeeded writing.
- **Failure reason:** PDP timeout, PIP unavailable, invalid response, expired policy snapshot, or insufficiently trusted data.

Never log access tokens, API keys, private keys, or confidential document contents. Permission metadata itself can be sensitive, so logs and dashboards require read access controls.

## 14. Testing Fallback Policies

Set up two tenants **alpha** and **beta**, two principals, one private document per tenant, and two public/non-public articles. Have a primary PDP, a fallback config permitting only public **article.read**, and controls over PDP health.

| Scenario | Expected outcome |
| --- | --- |
| PDP returns **DENY** for a private document | PEP denies; never tries fallback to find PERMIT |
| PDP returns **NOT_APPLICABLE** for delete action | Default DENY |
| PDP returns **INDETERMINATE** | Fail closed, never grants automatically |
| PDP times out when user edits/deletes private doc | Not executed, suitable error response |
| PDP disconnected, reading public published article with valid local policy | May PERMIT exact public projection if preconditions pass |
| PDP disconnected, public article flipped to private while metadata unverified | Not served via fallback |
| PDP disconnected, fallback policy expired | DENY |
| PDP returns response missing request binding or invalid schema | Block, report contract error |
| Client spoofs userId/role/tenant headers | Does not alter principal's actual rights |
| Alpha admin tries deleting beta doc in degraded mode | DENY, never crosses tenants |
| User with cached PERMIT for doc-A tries reading doc-B | Does not apply wrong-resource decision |
| Grant revoked while cache still holds PERMIT | Obeys freshness/revocation policy, never used past allowed validity |
| Worker uses delegated read scope to attempt delete | DENY |
| Client sends bad credential requesting public doc | Never silently turns bad credential into anonymous if endpoint requires auth or token policy requires denial |
| Delete job queued during PDP outage | Does not run deletion before verifying permission at runtime |
| PDP recovers after outage | System stops fallback per trigger, resumes primary path with full audit |

Test on the **server**, not just UI. Extend to list APIs, file downloads, GraphQL, batch operations, signed URLs, background jobs, and service-to-service connections. Deliberately trigger timeouts to exercise fallback paths; this is critical to prevent infrastructure failures from turning into authorization flaws.

## 15. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Catch exception and return true | Any PDP error opens access | Fail closed; PERMIT only from valid policy |
| Fallback every action to hit uptime targets | Private reads/edits/deletes lose protection | Ultra-narrow allowlist by action and resource |
| Using PDP DENY as trigger to try another policy | Explicit DENY gets overridden | Separate refusal decisions from transport failures |
| Trusting old tokens/roles indefinitely | Revoked users retain access | TTL, revocation, freshness, and scope |
| Relying on `tenantId` in URL | Cross-tenant leakage | Verify true tenant and membership from trusted source |
| Allowing public from self-asserted fields | Private docs returned by mistake | Server-side metadata, status policy, public projections |
| Caching PERMIT by `resourceId` only | One user uses another's permission | Full key with principal/action/resource/tenant/context/version |
| Not distinguishing 202 from completed | Unexecuted job reported as deleted | Clear job status and permission checks before execution |
| Policy bundles without version/expiry | Stale or revoked rules stay active forever | Integrity, version, expiry, and rollout process |
| Dropping obligations from PERMIT | Sensitive fields leak even on conditional allow | PEP must enforce obligations or deny |
| Failing to audit fallbacks | Cannot detect bypasses or fake outages | Log decision source, trigger, version, and outcome |

## 16. Case Study Exercise: Maintaining Service Without Opening Permissions

**Context:** A reporting platform has two tenants **north** and **south**. The remote PDP is temporarily unreachable. APIs are handling:

- **GET /news/post-71**: publicly published article, metadata sufficiently fresh.
- **GET /documents/doc-81**: private document in north, user needs tenant-scoped role.
- **POST /reports/report-22/export**: exports financial data, requires export role and MFA.
- **DELETE /documents/doc-90**: deletes document that may be under retention hold.
- **POST /reports/jobs**: creates an async report-generation request.

The organization approved a fallback policy **only for reading public articles**, while dynamic rights must wait for the PDP. An engineer suggests returning `true` on PDP timeouts across all APIs to maintain uptime.

**Analyze:**

1. Why does **returning true** on PDP timeouts create a vulnerability? How could an attacker exploit failure conditions?
2. Which API may continue with the approved fallback? What data and conditions must be verified?
3. Can north's viewer role from an old JWT be used to read doc-81 if current membership cannot be checked?
4. Why must export and delete be blocked when permission/retention data is missing?
5. If queueing a report-generation job is accepted, when is the job allowed to execute?
6. If an article just switched to private, how do you protect against stale metadata caches?
7. What audits and metrics should be recorded for investigating if fallback mode lasts longer than expected?

**Solution hints:**

1. Timeouts become a permission-grant path; an attacker can deliberately induce overload or exploit outages to force the API into an unchecked mode.
2. **GET public article** may continue if the action and resource type are on the allowlist; public/published metadata is server-confirmed, policy snapshot is valid and fresh enough, and the API returns only a public projection.
3. No, unless a separate approved cache/offline grant model exists meeting all validity requirements. Under the scenario's policy, private document reads must be blocked.
4. They are sensitive actions with tenant boundaries, object-level rights, and ABAC conditions; those conditions cannot be skipped because PDP/PIP went down.
5. Only after obtaining a valid permission decision in execution-time context and confirming resource/tenant/status meet conditions. Queueing is not a PERMIT.
6. Use policies requiring sufficiently fresh metadata, invalidation, or versioning; if current state cannot be verified per risk level, stop serving content via fallback.
7. Log request/actor/principal/action/resource/tenant, decision source, trigger, policy version, bundle expiration, execution outcome, fallback rate, timeouts, and recovery time; avoid logging tokens or sensitive contents.

## Key Takeaways

**A fallback policy is not a self-granting mechanism when authorization fails.** It is a pre-approved backup rule, bounded by **principal, action, resource, and context**, using trustworthy data, expirations, and revocation capability. When the PDP returns **DENY**, when required attributes cannot be verified, or when fallback preconditions fail, the PEP must **deny**. Safe backup modes may halt sensitive actions, fail over to another trusted PDP, evaluate a valid local policy, or serve a narrow public feature. Maintaining both availability and safety requires tenant/object controls, RBAC/ABAC, server-side enforcement, complete auditing, and regular testing across both failure and recovery.
