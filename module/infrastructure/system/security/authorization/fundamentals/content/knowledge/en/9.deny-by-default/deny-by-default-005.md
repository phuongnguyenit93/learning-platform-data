# Deny When Attributes Are Missing — Denying Access When Required Authorization Attributes Are Absent

In the **Deny by default** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, a request is executed only when the system has **sufficient trusted basis to confirm access rights**. This is especially critical for **attributes**: when a policy requires role, tenant, account status, ownership, resource classification, or context conditions and that information is **missing**, the system must not infer a favorable value to allow access.

Core principle: **without proof satisfying the grant conditions, do not grant permission**. In implementation, the PDP response may be `Deny` or `Indeterminate` depending on the cause and policy model; **the server-side PEP must never turn an uncertain result into `Permit`**.

## 1. Which attributes participate in an authorization decision?

An authorization decision typically depends on the four-part tuple **subject – action – resource – context**:

| Attribute group | Examples | Why it may be mandatory |
| --- | --- | --- |
| **Subject / principal** | `principal.id`, `accountStatus`, `role`, `tenantMembership`, `clearance` | Identify the exact subject, status, and assigned permissions |
| **Action** | `document:read`, `document:share`, `invoice:approve` | Evaluate the exact operation; read permission does not imply edit permission |
| **Resource** | `document.id`, `tenantId`, `ownerId`, `classification`, `state` | Verify the target object and real security boundaries |
| **Context** | Server time, MFA, authentication method, session state, delegation | Verify supplemental conditions at execution time |
| **Policy** | Version, scope, combining rules, exception conditions | Determine which attributes are actually required to reach a decision |

Example `document:read` policy:

```text
Permit when:
  subject.accountStatus == "active"
  AND subject has active membership in resource.tenantId
  AND subject has document:read permission for this resource
  AND resource.state == "active"
  AND resource.classification in {"internal", "restricted"}
  AND (resource.classification == "internal" OR MFA is still valid)
Otherwise: no Permit
```

If `resource.tenantId` fails to load, the server cannot know whether a tenant boundary is being crossed. If `subject.membership` is missing, there is no basis to conclude the user belongs to the tenant. If `classification` is absent, the server cannot assume the document is `internal` to skip MFA.

**Important note:** Only attributes **relevant to the applicable policy branch** must be present. If a policy allows reading an `internal` document without MFA, missing MFA info does not automatically force a denial *solely because that field is empty*. However, to know the document is `internal`, `classification` must be validly verified first. Never treat the absence of a critical field as a sign of a less restrictive case.

## 2. "Missing attribute" is not the same as "attribute with a negative value"

When processing data, distinguish these states:

| State | Examples | How to interpret |
| --- | --- | --- |
| **Valid value, satisfies condition** | `isActive: true`, `role: "editor"` | May continue evaluating other conditions |
| **Valid value, does not satisfy** | `isActive: false`, `role: "viewer"` | **Deny** if the mandatory condition fails |
| **Missing** | `role` absent, `ownerId: undefined` | Do not infer role/owner; evaluation incomplete |
| **Null** | `classification: null` | May mean "not yet classified"; do not treat as `internal` |
| **Wrong type/invalid value** | `approvalLimit: "unlimited"`, `mfaAt: NaN` | Do not use value to grant permission; log data error |
| **Failed to load from source** | PIP/DB error or timeout | Not equivalent to "has no permission"; but **grant no permission** when unverified |
| **Stale or uncertain validity** | Role revoked but token/cache holds old copy | Do not treat as fresh enough proof for sensitive actions |

In particular, `false`, `0`, and an empty array **can be valid values** depending on the schema. For instance, `isOwner: false` means it is known for certain the user is not the owner; `approvalLimitMinor: 0` is a zero limit, not a missing field; an empty permission list can denote "no permissions granted" if it is a **complete, verified** snapshot.

Do not use truthy/falsy checks in place of type and state checks:

```ts
// WRONG: lumps 0, false, "", null, undefined into one branch.
if (!attributes.approvalLimitMinor) {
  // fails to distinguish valid 0 from a missing value
}

// WRONG: missing classification falls into the public/non-restricted branch.
if (document.classification === "restricted") {
  requireFreshMfa();
} else {
  allowRead();
}
```

In the second example, `classification === undefined` is not `restricted` and gets handled as non-sensitive content — a **fail-open** bug.

Instead, **verify required attributes first**, then apply business conditions:

```ts
if (document.classification !== "internal" &&
    document.classification !== "restricted") {
  return { effect: "Indeterminate", reason: "INVALID_CLASSIFICATION" };
}

if (document.classification === "restricted") {
  // Proceed only when MFA info is trusted and still valid.
}
```

## 3. Default deny, explicit deny, NotApplicable, and Indeterminate

Policy evaluation mechanisms can distinguish multiple outcomes instead of a single boolean:

| PDP result | General meaning | How PEP must handle per safe principles |
| --- | --- | --- |
| **Permit** | Sufficient evidence for policy to allow | Execute if all other mandatory obligations/conditions are met |
| **Deny** | Policy explicitly denies | Do not perform the action |
| **NotApplicable** | No policy/rule applies as defined by the engine | Do not treat as allowance; handle via combining rules and default deny |
| **Indeterminate** | Cannot evaluate conclusively due to missing data, function error, source error, etc. | Do not execute; return dependency failure or deny per API strategy |

**Deny by default** is a rule at the enforcement boundary: **execute only with a valid `Permit`**. It differs from **explicit deny** (a rule actively denying). Missing a required attribute may yield `Indeterminate` rather than a `Deny` rule, yet the final outcome at the PEP remains **not executed**.

In XACML-style policy models, an `AttributeDesignator` may declare `MustBePresent`; when a required attribute is absent, the evaluation outcome can be `Indeterminate` depending on policy structure and functions used. If an attribute is not required, receiving an empty bag must still follow **the rule's semantics**, never defaulting to a true condition.

Similarly, in expression engines or other policy languages, an absent field might return undefined, false, an evaluation error, or make the rule non-applicable. Therefore, **define fail-closed expectations at the API/PEP** and **test the actual behavior** of your chosen engine rather than guessing.

### A conditional safe exception

Not "missing any attribute" forces a `Deny` decision. For example, a resource **verified beyond doubt to be public**, where a policy allows `anonymous:read` independently of membership, makes missing membership reasonable for the public branch. However, you must:

1. Verify the resource is genuinely public from a trusted source.
2. Verify the allowed action is `read`, not `edit` or `share`.
3. Ensure combining rules do not skip explicit denies or global mandatory conditions.
4. Never use missing `classification` to **guess** that a resource is public.

This is **explicitly designing an independent grant branch**, not "loosening defaults to keep the system running".

## 4. Why are attributes missing or untrusted?

| Cause | Example | Risk if automatically allowed |
| --- | --- | --- |
| Claim not issued | Access token omits `groups` or `tenantId` | Falsely assuming the user has default membership |
| Identity sync incomplete | IdP returns old groups; role table not updated yet | Using stale permissions or wrong scope |
| PIP/DB query error | Cannot load ACL, owner, classification | Taking a permissive path to avoid errors |
| Inconsistent relational data | Document has `folderId` whose parent folder was deleted | Skipping inherited permissions or tenant check |
| Client-selected tenant | Client sends `tenantId` not matching resource | Crossing tenant boundaries |
| Unvalidated value | `role: "super_admin"` arrives in payload | Vertical privilege escalation or mass assignment |
| Stale decision/attribute cache | Owner or role changed before cache invalidation | Continuing to use `Permit` after revocation |
| Missing step-up signal | `mfaVerifiedAtMs` absent | Bypassing step-up condition |

**Data provenance is as important as data presence.** A client-sent `role: "tenant_admin"` **does not** become a trusted attribute simply because the field is non-empty. The server must authenticate the principal, map identity from a verified token/session, and fetch membership/role/ACL from authoritative sources.

Do not trust a token simply because "the JWT has three parts": verify signature, issuer, audience, expiration, token type, and constraints of the active authentication scheme. A valid role claim for application A does not grant permission in API B.

## 5. Handling rules across PEP, PDP, PIP, and PAP

```mermaid
flowchart TD
    A[API receives request] --> B[PEP authenticates subject]
    B -->|No valid identity| U[401: do not execute]
    B --> C[PIP fetches attributes from trusted sources]
    C --> D{Required attributes sufficient and valid?}
    D -->|Missing / wrong type / timeout| E[Indeterminate or Deny]
    D -->|Complete| F[PDP applies policy]
    F -->|Permit| G[PEP executes when all conditions are valid]
    F -->|Deny / NotApplicable / Indeterminate| H[PEP does not execute]
    E --> H
    G --> I[Audit event]
    H --> I
```

- **PEP (Policy Enforcement Point):** Enforces on the server, executing the action only upon receiving a valid `Permit`. The UI may hide buttons, but cannot replace the PEP.
- **PDP (Policy Decision Point):** Evaluates subject, action, resource, context, and active rules; explicitly surfaces indeterminate cases.
- **PIP (Policy Information Point):** Retrieves/normalizes trusted attributes. Must distinguish `not found`, malformed data, and timeouts rather than assuming default values.
- **PAP (Policy Administration Point):** Manages policies, required attribute lists, data sources, version changes, and policy testing.

It is crucial to **validate on both the receiving and enforcement sides**: the PIP might report failure to load the owner; the PDP must not infer a default owner; the PEP must not convert a PDP error into allowance just to keep the API responding.

## 6. Designing attribute contracts and validation rules

An application should explicitly define an **attribute contract** per action:

| Action | Required attributes in example | Behavior when missing |
| --- | --- | --- |
| `document:read` | Actor ID, tenant membership, `document.tenantId`, `state`, `classification` | No Permit |
| `document:update` | Same as read, plus role/ACL with update permission and object version | No Permit; verify consistency at write time |
| `document:share` | Share grant permission, valid recipient, requested grant level, tenant, classification | No Permit; create no ACL |
| `invoice:approve` | Approver role, tenant, invoice status, limit, and creator | No Permit; do not approve |
| `policy:edit` | Policy admin permission, scope, step-up auth, and approval if required | No Permit; do not update policy |

**Distinguish three cases when fetching attributes:**

1. **Missing:** an authoritative source confirms there is no data or the field is absent.
2. **Invalid:** wrong type, invalid enum, out-of-range value, or missing required signature/semantics.
3. **Unavailable:** service error, timeout, untrusted data source, or freshness cannot be proved.

In all three cases, **no permission may be granted when the field is mandatory**. However, technical outcomes and operational handling may differ: `Missing` may reflect an ungranted membership, `Invalid` may indicate corrupted data or tampering, and `Unavailable` is an infrastructure incident requiring investigation.

### Do not use default values to synthesize permissions

```ts
// WRONG: missing ownerId defaults to the current principal.
const ownerId = document.ownerId ?? principal.id;

// WRONG: treat missing tenant as the tenant selected on the client.
const tenantId = document.tenantId ?? request.body.tenantId;

// WRONG: missing classification defaults to internal.
const classification = document.classification ?? "internal";

// WRONG: policy error allows access to avoid service disruption.
const allow = await evaluatePolicy().catch(() => true);
```

Replace these with checks for type, enum, source, and validity state. Default values may only be used if **explicitly specified by policy, trustworthy, and non-permissive**, such as defaulting to `deny` when membership does not exist.

## 7. TypeScript example: denying when critical fields are missing

Suppose API `GET /documents/:documentId` uses an illustrative policy:

- Actor must be authenticated, have an `active` account, and hold membership in **the document's real tenant**.
- The document must be `active`; only roles `reader`, `editor`, `tenant_admin` in that tenant may read `internal` documents.
- `restricted` documents additionally require role `editor` or `tenant_admin` **and** proof of MFA verified within 5 minutes. What privileges an owner enjoys is a separate policy choice and must not be inferred.
- If an attribute **relevant to the decision branch** is missing, mistyped, or failed to load, the PDP returns `Indeterminate`; if data is complete yet does not meet policy, it returns `Deny`.
- The PEP executes only when the result is `Permit`.

This example does not assume every application shares the same roles; the 5-minute MFA requirement is an **illustrative value**, not a mandatory standard.

### Stateful attribute model

```ts
type Fact<T> =
  | { kind: "ok"; value: T }
  | { kind: "missing" }
  | { kind: "invalid" }
  | { kind: "unavailable" };

type Role = "reader" | "editor" | "tenant_admin";
type Classification = "internal" | "restricted";

type TrustedFacts = {
  actorId: Fact<string>;
  actorActive: Fact<boolean>;
  membershipTenantId: Fact<string>;
  membershipActive: Fact<boolean>;
  membershipRole: Fact<Role>;
  documentTenantId: Fact<string>;
  documentState: Fact<"active" | "archived">;
  classification: Fact<Classification>;
  mfaVerifiedAtMs: Fact<number>; // from trusted authentication service
};

type Decision =
  | { effect: "Permit"; reason: "POLICY_SATISFIED" }
  | { effect: "Deny"; reason: "POLICY_NOT_SATISFIED" }
  | { effect: "Indeterminate"; reason: "REQUIRED_ATTRIBUTE_UNAVAILABLE" };

function isOk<T>(fact: Fact<T>): fact is { kind: "ok"; value: T } {
  return fact.kind === "ok";
}

const MAX_MFA_AGE_MS = 5 * 60 * 1000;

function evaluateDocumentRead(f: TrustedFacts, nowMs: number): Decision {
  // Baseline fields always required.
  if (
    !isOk(f.actorId) ||
    !isOk(f.actorActive) ||
    !isOk(f.membershipTenantId) ||
    !isOk(f.membershipActive) ||
    !isOk(f.membershipRole) ||
    !isOk(f.documentTenantId) ||
    !isOk(f.documentState) ||
    !isOk(f.classification)
  ) {
    return {
      effect: "Indeterminate",
      reason: "REQUIRED_ATTRIBUTE_UNAVAILABLE",
    };
  }

  // Fields with kind=ok must have already been parsed/validated from runtime data.
  if (
    !f.actorActive.value ||
    !f.membershipActive.value ||
    f.membershipTenantId.value !== f.documentTenantId.value ||
    f.documentState.value !== "active"
  ) {
    return { effect: "Deny", reason: "POLICY_NOT_SATISFIED" };
  }

  if (f.classification.value === "internal") {
    // MFA not needed yet because the internal policy branch does not depend on MFA.
    return { effect: "Permit", reason: "POLICY_SATISFIED" };
  }

  // Restricted branch has additional conditions.
  if (
    f.membershipRole.value !== "editor" &&
    f.membershipRole.value !== "tenant_admin"
  ) {
    return { effect: "Deny", reason: "POLICY_NOT_SATISFIED" };
  }

  if (!isOk(f.mfaVerifiedAtMs)) {
    return {
      effect: "Indeterminate",
      reason: "REQUIRED_ATTRIBUTE_UNAVAILABLE",
    };
  }

  const mfaAt = f.mfaVerifiedAtMs.value;
  if (
    !Number.isFinite(mfaAt) ||
    mfaAt > nowMs ||
    nowMs - mfaAt >= MAX_MFA_AGE_MS
  ) {
    return { effect: "Deny", reason: "POLICY_NOT_SATISFIED" };
  }
  return { effect: "Permit", reason: "POLICY_SATISFIED" };
}
```

**Point to notice:** The code checks `kind === "ok"` instead of truthiness, so `actorActive: {kind: "ok", value: false}` is **valid data causing `Deny`**, not confused with a missing attribute. When the document is `internal`, policy does not require MFA; for `restricted`, MFA is mandatory and its absence cannot yield `Permit`.

The example intentionally **separates attribute collection and validation** from the policy function. Before constructing `{kind: "ok", value: ...}`, the system must verify runtime type, enum, freshness, issuer, and real relationships. Never let the client construct `TrustedFacts` or attach `kind: "ok"`.

### Converting raw source data into Facts safely

```ts
function requiredBoolean(raw: unknown): Fact<boolean> {
  if (raw === undefined || raw === null) return { kind: "missing" };
  if (typeof raw !== "boolean") return { kind: "invalid" };
  return { kind: "ok", value: raw }; // false is still valid data
}

function requiredRole(raw: unknown): Fact<Role> {
  if (raw === undefined || raw === null) return { kind: "missing" };
  if (raw === "reader" || raw === "editor" || raw === "tenant_admin") {
    return { kind: "ok", value: raw };
  }
  return { kind: "invalid" };
}

function requiredNonEmptyId(raw: unknown): Fact<string> {
  if (raw === undefined || raw === null) return { kind: "missing" };
  if (typeof raw !== "string" || raw.trim().length === 0) {
    return { kind: "invalid" };
  }
  return { kind: "ok", value: raw };
}

function requiredTimestampMs(raw: unknown): Fact<number> {
  if (raw === undefined || raw === null) return { kind: "missing" };
  if (typeof raw !== "number" || !Number.isFinite(raw)) {
    return { kind: "invalid" };
  }
  return { kind: "ok", value: raw }; // still needs validity check at PDP
}
```

`classification`, `documentState`, and `membershipTenantId` must also have corresponding parsers; `kind: "unavailable"` is produced when the PIP/DB cannot supply valid data. A **complete membership record confirmed not to exist** can be represented by a business `Deny`, whereas connection failures must not be turned into a "default member".

### Applying the decision at the server-side PEP

```ts
// Integration pseudocode; helper functions below are implemented by the application.
const principal = await authenticateRequest(request);
if (!principal) {
  return reply.status(401).send({ error: "UNAUTHENTICATED" });
}

const facts = await loadAndValidateTrustedFacts({
  principalId: principal.id,
  documentId: request.params.documentId,
});

const decision = evaluateDocumentRead(facts, Date.now());
await auditAuthorizationDecision(principal.id, decision.effect, decision.reason);

if (decision.effect !== "Permit") {
  // Keep detailed reason in audit; public response discloses no ACL/tenant.
  return reply.status(
    decision.effect === "Indeterminate" ? 503 : 403
  ).send({ error: "ACCESS_NOT_GRANTED" });
}

return serveDocumentAfterAuthorization(request.params.documentId);
```

`authenticateRequest`, `loadAndValidateTrustedFacts`, `auditAuthorizationDecision`, and `serveDocumentAfterAuthorization` are **illustrative integration points**, not standalone runnable code. When returning `404`/`403`, adopt a consistent strategy so other resources or tenants are not leaked; `503` may suit infrastructure dependency failures, though not every `Indeterminate` is required to return HTTP `503`.

**Consistency note:** If the resource, membership, or policy can change after loading facts and before retrieving/modifying the resource, design appropriate guards, versioning, or transactions. For write actions such as `invoice:approve`, `share:create`, `role:grant`, do not rely solely on a `Permit` from a potentially stale snapshot.

## 8. Missing attributes in RBAC, ABAC, object-level permissions, and multi-tenancy

### RBAC: absence of a role does not imply a default role

A logged-in user without an `editor` assignment in the target tenant may not edit documents. If the role is missing because the membership query failed, treat it as **missing basis**, not by granting `editor` to "keep things running".

In a system that has a default `viewer` role, applying that default role must also be **explicitly specified** by policy and membership management workflows. Never use an arbitrary coalesce turning a missing role into `viewer` if that role unlocks non-public data.

### ABAC: missing attributes can affect policy branches

Suppose reading a `restricted` document depends on `clearance >= requiredClearance`. If `requiredClearance` is missing, do not default to the lowest level; if `subject.clearance` is missing, do not assign the highest level. If a supplemental attribute is irrelevant to a verified `internal` branch, the policy may not need it.

### Object-level permissions: owner/ACL require trusted sources

Do not use `resource.ownerId ?? principal.id` when owner is missing, as that turns **every ownerless document** into one the caller "owns". If `ownerId` or the ACL is corrupted, there is no basis for the owner/ACL branch; independent branches may permit access only if policy proves all conditions and bypasses no mandatory deny.

### Multi-tenant: tenantId is a foundational condition

For private SaaS resources, missing `resource.tenantId` usually prevents verifying tenant boundaries. Do not use `request.tenantId` or "active tenant in the UI" as proof of ownership; the server must retrieve the resource's **actual** tenant and compare it against valid memberships/relationships.

An account with `tenant_admin` in tenant A may not exercise that privilege when `resource.tenantId` is missing or in tenant B. For product-supported cross-tenant sharing, an explicit sharing policy is required — never treat a missing tenant as an opportunity to fall into a default sharing flow.

## 9. System failures, caching, and resilience

**Fail closed** does not mean "every error must return 403"; it means **do not execute the protected action when `Permit` cannot be proven**.

| Scenario | Do not do this | Safe solution |
| --- | --- | --- |
| PIP timeout when loading ACL | Allow because user is logged in | Bounded retry if appropriate; re-evaluate or deny/return error |
| Policy error/`Indeterminate` | Convert to `Permit` | Grant no permission; log incident |
| DB missing classification | Default to `internal` or `public` | No Permit when classification is mandatory |
| Cache has stale `Permit` after role revocation | Use as fallback when primary source fails | Revalidate version/TTL; if unverifiable, grant no permission |
| Group sync incomplete | Assume user belongs to authorized group | Use only sufficiently fresh, trusted group data per policy |
| Child resource lost parent link | Skip parent tenant/ACL check | Treat indeterminate relationship as unmet/unevaluable condition |
| `Deny` rule fails reading attribute | Use another `Allow` rule to bypass | Define combining algorithm clearly and handle `Indeterminate` safely |

**Decision caches** and **attribute caches** must have appropriate TTL, invalidation, and freshness policies. When a required attribute fails to load, cache may be used only if **the entry can be proved still valid for the exact principal, action, resource, context, and policy**, not merely because the cache once returned `Permit`. For revocations requiring immediate effect, bypassing the cache or re-confirming with a consistent source may be necessary.

## 10. Auditing and observing missing attributes

Missing-data occurrences can indicate integration bugs, inconsistent data, or attack attempts. Therefore, the PEP/PDP should log enough details for analysis:

- `subjectId`, `action`, `resourceId`, `tenantId` (when safely loggable), policy version.
- `Deny`/`Indeterminate` result, internal reason code, missing attribute group (not necessarily sensitive values).
- PIP/DB source, timeout status, version or query timestamp when relevant.
- Usage of decision cache/attribute cache and revalidation status.
- Events attempting to inject fake `isAdmin`, `role`, `tenantId` in payloads and abnormal frequencies if detection workflows support it.

Never log raw access tokens, secrets, full personal data, or document content in audits. Never return ACL lists, tenant membership details, or reasons detailed enough to enumerate out-of-scope resources to the client.

Useful metrics include: `missing_required_attribute` rate per action/PIP, count of `invalid_attribute`, `PIP_timeout`, `policy_indeterminate`, fail-closed rate, and service recovery time. Monitor changes specifically after policy deployments or schema migrations, as they can make a new attribute mandatory before legacy systems supply it.

## 11. Test matrix for deny when attributes are missing

Do not test only the `Permit` branch with complete data. Actively remove, corrupt, and age out each attribute and verify permissions do not expand:

| Scenario | Expectation |
| --- | --- |
| Unauthenticated user | Return `401` or equivalent; produce no `Permit` |
| Authenticated user, `reader` role in document's tenant, valid `internal` document | `Permit` per example policy |
| `actorActive = false` | `Deny`; distinguish from missing attribute |
| `actorActive = undefined` or `null` | No Permit; mandatory data missing |
| `document.tenantId` deleted | No Permit; not replaced by tenant from request |
| Membership in tenant A, document belongs to tenant B | `Deny`, no cross-tenant access |
| Role fails to load due to PIP timeout | No Permit; `Indeterminate` or safe error |
| Role is unknown string `"super_reader"` | No Permit; does not default to admin |
| `classification` missing or `null` | No Permit; not treated as `internal` |
| `restricted` document, matching role, missing MFA | No Permit |
| `internal` document, all other conditions met, missing MFA | May `Permit` since this branch does not require MFA |
| MFA timestamp wrong type, `NaN`, in future, or expired | No Permit for `restricted` |
| `approvalLimitMinor = 0` in approval policy | Preserve valid `0` value; positive amounts do not pass limit check |
| `isOwner = false` from trusted source | Not treated as missing; owner branch not satisfied |
| `ownerId` missing and code uses `ownerId ?? subject.id` | Test catches bug, prevents user from becoming default owner |
| Missing field in new policy after deploy | Instances do not auto-Permit; integration/schema alert triggered |
| `Permit` cache warmed up then ACL/role revoked | Stale decision not used beyond committed revocation limit |
| Direct API call with payload `isAdmin=true` | Client data not turned into trusted attribute |
| PIP failure while another API route serves the same resource | All enforcement points adhere to equivalent safety policy |

### Self-assessment questions

**Q1.** When `document.classification` is missing, a developer defaults it to `"internal"` so users don't get read errors. Is this safe?

**Answer:** No, if classification determines protection requirements. Absence of a label is not proof the document is less sensitive; re-verify or grant no permission.

**Q2.** An API relies on `if (!approvalLimitMinor)` to report a missing limit. When the value is `0`, is that conclusion accurate?

**Answer:** No. `0` is a valid numeric value. Check `undefined`/`null`, `number` type, and business limits separately.

**Q3.** The PDP returns `Indeterminate` because the ACL failed to load. Must it return HTTP `403`?

**Answer:** Not necessarily. A safe error like `503` may be returned depending on the API and situation. What is mandatory is **not executing the action** as if a `Permit` existed.

**Q4.** A document is verified for certain to be `internal`, the actor has sufficient role/membership, yet the MFA attribute is missing. Must all policies deny?

**Answer:** No. If the `internal` branch does not require MFA and all other mandatory conditions are satisfied, the policy may `Permit`. Conversely, if classification is also missing, that branch cannot be used.

**Q5.** When the resource belongs to tenant B but the client selects tenant A, which value should the system trust?

**Answer:** The tenant attribute of the **real resource loaded by the server from an authoritative source**, compared against the actor's membership/permissions. Client values are only request inputs, not authorization evidence.

## 12. Implementation checklist

- [ ] Are **required attributes per action/policy branch** and their trusted sources documented?
- [ ] Are `missing`, `invalid`, `unavailable`, and valid `false`/`0` values distinguished?
- [ ] Are type, enum, tenant scope, freshness, and data relationships validated before passing into the PDP?
- [ ] Is it guaranteed that only a valid `Permit` causes the PEP to execute?
- [ ] Are `??` or default values avoided for assigning favorable roles, owners, tenants, or classifications?
- [ ] Does the system fail closed on PIP timeouts, policy errors, stale caches, or missing mandatory fields?
- [ ] Are separate policies defined for public resources and verified exceptions rather than inferring public from missing metadata?
- [ ] Are audits/metrics sufficient to detect missing-attribute integration issues after migrations/deployments?
- [ ] Are negative tests covered for missing/null/mistyped attributes and swapped tenant/role/ACL/MFA?
- [ ] Is the same policy guaranteed across all APIs, services, background jobs, and other enforcement points?

## 13. Conclusion

**Deny when attributes are missing** is not a rule saying "always return 403 whenever any field is missing", but rather the requirement **not to grant access if an essential attribute for the applicable decision is missing or cannot be verified**. Valid `false` and `0` values can be legitimate; data-loading errors must be distinguished from data genuinely not existing; and `Indeterminate` must never accidentally become `Permit`.

In a secure authorization system, authenticate the principal, collect attributes from trusted server sources, verify the real action and resource, bind to the exact tenant, apply policies with explicit mandatory conditions, enforce at the PEP, and audit missing-data cases. Doing these steps right prevents fail-open bugs, privilege escalation, BOLA/IDOR, and cross-tenant access even when a data dependency or authorization service fails.
