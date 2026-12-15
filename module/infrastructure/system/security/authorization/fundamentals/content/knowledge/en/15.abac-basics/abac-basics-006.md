# Policy condition — Policy conditions in ABAC

## Learning objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization is decided using the **principal, action, resource, and context**. The **Policy condition** lesson, part of the **ABAC Basics** chapter, explains how to express the conditions that must be satisfied before a policy permits or denies an action.

After completing this lesson, you will be able to:

1. Explain the role of a **policy condition** in Attribute-Based Access Control (ABAC), distinguishing it from policy applicability target, rule effect, and server-side enforcement.
2. Identify attributes of the subject, action, resource, and environment/session along with the trusted sources that provide them.
3. Write condition expressions using comparison, logical, set, and temporal operators; handle missing, invalid, or unverified data according to the **fail closed** principle.
4. Combine ABAC conditions with RBAC, tenant/project scoping, object-level ACLs, and mandatory **DENY** rules.
5. Implement, test, and audit conditional policies at the PEP/PDP, preventing BOLA/IDOR, reliance on client-asserted input, and gaps between permission checks and actual execution.

## 1. What is a policy condition?

A **policy condition** is a logical expression over one or more attributes that determines whether an authorization rule applies or is satisfied in the current request context.

Example: A user holding the **report_exporter** role in tenant **north** may export sensitive reports only when their account is active, the resource belongs to that tenant, and the session has completed multi-factor authentication (MFA).

~~~text
PERMIT report.export WHEN
    principal.active == true
    AND principal.tenantMembership contains resource.tenantId
    AND grant.scope covers resource
    AND context.mfaVerified == true
    AND resource.exportBlocked == false
~~~

The **PERMIT report.export** clause describes the conditional allow effect. Everything after **WHEN** is the set of conditions. If those conditions are not satisfied, this rule **produces no valid allow evidence**; the final decision still depends on other rules and the combining algorithm.

**Important:** A satisfied condition alone is not enough to authorize an action. It is meaningful only when bound to the **right principal, action, resource, and policy scope**, and not blocked by an applicable restrictive rule.

For example, satisfying MFA does not mean a user can export all reports; MFA is only **an additional condition**, not a permission.

### 1.1. Example from a document system

Suppose an organization has two tenants, **north** and **south**. User An is an **editor** in north, but only a **viewer** in south. Document **doc-81** belongs to north with classification **internal**; **doc-99** belongs to south with classification **restricted**.

| Request | Grant and scope | Additional condition | Illustrative conclusion |
| --- | --- | --- | --- |
| An edits doc-81 | Editor in north, allowed to update | Document unlocked | May **PERMIT** |
| An edits doc-99 | Viewer only in south | Has MFA, but no update permission | **DENY** |
| An reads doc-99 | Viewer in south | Restricted requires MFA; no MFA yet | **DENY** |
| An reads doc-99 after MFA | Viewer in south | Classification and MFA conditions met | May **PERMIT** |
| An deletes doc-81 | Editor not granted delete | Document unlocked | **DENY** |

This is an **illustrative policy**. Other products may define editor, viewer, and classifications differently; rules must be stated explicitly rather than inferred solely from role names.

## 2. Target, condition, effect, and decision

A policy engine may separate **target** and **condition** concepts. The structure below is a mental model and does not claim every policy language uses these exact field names.

| Component | Question | Example |
| --- | --- | --- |
| **Target** | Which requests does this rule examine? | Action is document.read, resourceType is document |
| **Condition** | Do current attributes satisfy the rule's conditions? | Same tenant, valid ACL, MFA satisfied |
| **Effect** | What result does the rule return when valid and satisfied? | PERMIT or DENY |
| **Policy combining** | How are conflicting results across multiple rules resolved? | Deny-overrides, first-applicable, or another strategy |
| **Final decision** | Does the PEP allow the action to execute? | Only a valid PERMIT allows execution |

Example:

~~~yaml
# Illustrative syntax to explain concepts, not a specific engine's DSL.
id: allow-confidential-document-read
target:
  resourceType: document
  action: document.read
effect: PERMIT
condition:
  all:
    - eq: [principal.status, active]
    - eq: [principal.activeTenantId, resource.tenantId]
    - hasPermission:
        principal: principal.id
        action: document.read
        resource: resource.id
    - any:
        - ne: [resource.classification, restricted]
        - eq: [context.mfaVerified, true]
~~~

This rule does not state that every document can be read once MFA passes. **hasPermission** on the real object, tenant checks, and account status are still required.

If the request is **document.delete**, the target does not match and this read rule does not apply; it **grants no delete permission**.

### 2.1. Outcomes to distinguish

A policy system may distinguish:

- **PERMIT:** a matching rule exists, conditions evaluated reliably, and the combining logic yields allow.
- **DENY:** a deny rule applies or the final decision mandates blocking.
- **NOT_APPLICABLE:** the rule/policy does not apply or no allow evidence exists in scope.
- **INDETERMINATE:** cannot evaluate reliably due to missing data, type errors, PIP/PDP timeouts, or engine failures.

**NOT_APPLICABLE does not mean PERMIT; even less may INDETERMINATE be converted into PERMIT.** The PEP must enforce a deny-by-default stance whenever no trustworthy allow decision exists.

Some engines return only a boolean, while others provide richer intermediate states. When designing, **determine the engine's actual semantics**, including how it distinguishes condition false, missing attribute, target mismatch, and evaluation error.

## 3. Four attribute sources in ABAC

ABAC does not pull attributes solely from the user. A policy condition typically references four data groups.

| Group | Example attributes | Trusted data sources |
| --- | --- | --- |
| **Principal/subject** | userId, accountStatus, department, employmentType, groups/roles, tenant membership | Verified identity/session; authoritative HR or membership/PIP |
| **Action** | document.read, document.export, invoice.approve | Normalized action at API/service, never trust client-declared body |
| **Resource/object** | resourceId, tenantId, ownerId, projectId, classification, state, legalHold | Database/PIP/resource service managing the real resource |
| **Environment/context** | mfaVerified, authnAge, timestamp, networkZone, purpose, riskScore | Trusted auth/device/network sources and server-verified context |

### 3.1. Attributes vs. self-asserted claims

A client might send:

~~~http
GET /api/tenants/north/documents/doc-99
X-Role: admin
X-Tenant-Id: north
X-Mfa-Verified: true
~~~

These three headers are **insufficient** to verify the role, the document's real tenant, or MFA state. If the server feeds them directly into conditions, an attacker can forge attributes to make the rule evaluate to permit.

Proper workflow:

1. PEP authenticates the caller and resolves the principal from a verified token/session.
2. Server determines the action from the endpoint/business semantics.
3. Server or PDP/PIP loads metadata for the **exact resource ID** from an authoritative source.
4. Membership, ACLs, owner, classification, and state are verified against current data per contract.
5. MFA context relies on trusted authentication evidence bound to the right session and timeframe.
6. PDP evaluates the condition; PEP executes only after a **valid PERMIT**.

Not every attribute must be re-queried on every request, but there must be clear **trust models, freshness bounds, scoping, and revocation rules**.

### 3.2. Identity attributes and authorization attributes have different lifecycles

A JWT may prove a user logged in, yet role or membership claims inside it can be stale after permissions are revoked. An attribute inside a signed token **does not automatically prove it still reflects current authorization state**.

For sensitive actions like financial export, delete, or policy.update, you may need to verify grants at the PDP/PIP or confirm the current authorization revision.

## 4. Operators and data types in policy conditions

A good condition specifies **data types, semantics, and comparison units**. Do not turn everything into strings and compare them arbitrarily.

| Operator group | Example | Considerations |
| --- | --- | --- |
| **Equality/inequality** | department == finance | Data types and value normalization |
| **Numeric** | amount <= approvalLimit | Matching currency and decimal handling |
| **Temporal** | now < grantExpiresAt | UTC, server clock, and expiration boundaries |
| **Set** | allowedRegions contains region | Element membership vs. string prefix matching |
| **Relational** | resource.ownerId == principal.id | Owner sourced from authoritative store |
| **Scope** | resource in descendants(project-7) | Follow only defined inheritance relations |
| **Logical** | A AND B; A OR B; NOT A | Ensure all mandatory conditions and precedence |
| **Existence check** | attribute known/defined | Distinguish missing data from explicit false |

### 4.1. AND — all mandatory conditions

A policy permitting document edits:

~~~text
ALLOW document.update IF
  principal.active
  AND principal.memberOf(resource.tenantId)
  AND principal.hasGrant(document.update, resource)
  AND resource.locked == false
~~~

If any mandatory condition **reliably evaluates to false**, the rule does not yield PERMIT; if required data **cannot be verified**, allowing the action is also unsafe.

### 4.2. OR — approved alternative paths

For example, a policy allowing document reads when a user has either **direct ACL read** or **project role viewer**:

~~~text
hasDirectAcl(principal, document.read, resource)
OR hasProjectRole(principal, "viewer", resource.projectId)
~~~

Place shared guardrails **outside the OR** when they must apply to both paths:

~~~text
principal.active
AND validTenantMembership(principal, resource.tenantId)
AND (
  hasDirectAcl(principal, document.read, resource)
  OR hasProjectRole(principal, "viewer", resource.projectId)
)
~~~

Faulty pattern:

~~~text
principal.active AND validTenantMembership AND hasDirectAcl
OR hasProjectRole
~~~

If the language gives **AND** higher precedence than **OR**, the **hasProjectRole** branch can inadvertently bypass the shared checks. Always use explicit parentheses, even when the engine defines default precedence.

### 4.3. NOT — avoid inferring permission from missing information

Dangerous pattern:

~~~text
ALLOW IF NOT resource.isPrivate
~~~

If `isPrivate` is missing or defaults to false during parsing, the policy can grant unintended access.

Safer is using an **explicit affirmative** condition from a trusted source:

~~~text
ALLOW article.read IF
  resource.visibility == "public"
  AND resource.publicationStatus == "published"
  AND resource.visibilityIsVerified == true
~~~

For public access, this rule applies only to the read action and public projections—**it grants no update or delete permissions**.

### 4.4. Time, regions, and units

Time-sensitive condition:

~~~text
now >= grant.validFrom
AND now < grant.expiresAt
~~~

Use a reliable server clock, handle UTC, and define end boundaries. When comparing monetary amounts, use matching currency, units, and rounding; avoid string comparisons such as **"100" < "20"**. For geographic/network zones, do not treat client-asserted IP headers as verified network evidence without a trusted proxy layer.

## 5. Practical booleans: true, false, and unknown

In application code, many condition expressions evaluate to booleans. Yet for safe authorization decisions, you must distinguish at least:

| Situation | Meaning | Impact on PERMIT |
| --- | --- | --- |
| Condition **true** | Valid data, condition confirmed met | Can contribute to PERMIT |
| Condition **false** | Valid data, condition confirmed unmet | Prevents this rule from yielding PERMIT |
| Attribute **absent** modeled as valid state | For example, user verified to have no membership | Typically no ALLOW / or DENY per policy |
| Attribute **unavailable/unknown** | Unable to load or trust attribute source | Must not assume true; fail closed |
| **Evaluation error** | Parse failure, type error, PIP or engine timeout | Must not yield PERMIT; audit error |

Two critical cases:

- **No membership** is a verified fact: the user does not hold that grant.
- **Membership unloadable due to PIP error** is an unknown state, distinct from confirming the user lacks permission.

Collapsing both into a boolean—especially with a default of true—can grant unauthorized access during infrastructure failures.

### 5.1. What does a rule with a false condition return?

This **depends on the policy engine's semantics**. In one design, a PERMIT rule whose condition is false returns **NOT_APPLICABLE**; in another, application logic may return **DENY** in an else branch.

The invariant at the PEP: **without a valid PERMIT, do not execute the protected action**. Never infer “no DENY seen, therefore allow.”

### 5.2. Three-valued logic and short-circuiting

When AND/OR encounters unknown attributes, define engine semantics. For example:

~~~text
true AND unknown       -> cannot conclude true
false AND unknown      -> cannot produce PERMIT since a condition is false
true OR unknown        -> a true branch exists, but a mandatory DENY rule may still apply
false OR unknown       -> cannot conclude true
~~~

This is **logical reasoning**, not a standard truth table applicable verbatim to every engine. Some engines define multiple indeterminate states and custom policy combining behaviors. Even with short-circuit evaluation, you must not skip evaluating **independent applicable DENY rules**, mandatory tenant checks, or policy-required obligations.

## 6. Combining policy conditions with RBAC

**RBAC** answers which roles/permissions a user holds; **ABAC** adds conditions under which that permission is allowed in specific circumstances.

Example:

~~~text
role: finance_analyst
  -> permission: invoice.read
  -> permission: invoice.export

Binding:
  principal = usr-42
  role = finance_analyst
  scope = tenant:north

ABAC condition for invoice.export:
  principal.active == true
  AND resource.tenantId == north
  AND grant scope covers resource
  AND context.mfaVerified == true
  AND resource.exportFrozen == false
~~~

Export permission does not automatically extend to tenant south. MFA does not create a new export grant; it simply satisfies a condition on an **existing grant**.

### 6.1. Object-level permissions and ownership

A document might allow its owner to update it while disallowing other users, or grant direct ACLs:

~~~text
PERMIT document.update IF
  principal.active
  AND resource.tenantId in principal.activeTenantMemberships
  AND (
    resource.ownerId == principal.id
    OR hasDirectAcl(principal, document.update, resource)
  )
  AND resource.locked == false
~~~

Document owner, ACLs, and tenant must come from trusted sources; never trust **ownerId** from request JSON. Sharing a document with a user for read-only access does not imply delete or edit rights.

### 6.2. Mandatory denies and combining algorithms

Suppose an ALLOW rule from the exporter role coexists with a DENY rule when an invoice is under **legalHold**:

~~~text
R1: PERMIT export IF role/scope/ABAC satisfied
R2: DENY export IF resource.legalHold == true
~~~

If the policy uses **deny-overrides**, R2 overrides R1 when both apply. If the engine uses **permit-overrides** or **first-applicable**, ensure mandatory deny rules cannot be shadowed.

**No single combining algorithm is default across all platforms.** The algorithm, rule ordering, deny conditions, and error semantics must be documented, version-pinned, and tested.

## 7. Policy conditions for multi-tenant systems

In multi-tenant systems, avoid overly broad conditions like:

~~~text
principal.role == "admin"
~~~

A role may be scoped to a **tenant, workspace, project, or object**. Safer conditions must check:

~~~text
principal.active
AND principal.hasActiveMembership(resource.tenantId)
AND grant.action == requestedAction
AND grant.scope covers resource
AND resource.tenantId is verified
~~~

Document **doc-99** actually belongs to tenant **south**, yet a client calls **/tenants/north/documents/doc-99**. If the PDP reads the tenant from the URL path and merely checks an admin role in north, you risk **Broken Object Level Authorization (BOLA/IDOR)**.

Proper workflow: the server/PIP loads **the real tenant of doc-99** and evaluates membership, grant, and scope accordingly. If real tenant data is missing or inconsistent, **never PERMIT**.

### 7.1. Never mix principals and context across tenants

For users holding two memberships, switching the active tenant must be verified; a PERMIT decision in tenant north does not carry over to south. Decision caches must include tenant/resource and relevant context attributes. Explicitly verify:

- Which tenant does the grant belong to?
- Which tenant does the real resource belong to?
- Does the principal still hold an active membership in that tenant?
- Is there a separately approved cross-tenant sharing policy?
- Are there restrictive DENY or ABAC rules even when scope matches?

## 8. From policy condition to PEP/PDP/PIP

~~~mermaid
flowchart TD
    A["Client sends request"] --> B["PEP authenticates principal"]
    B --> C["PEP identifies action and protected resource"]
    C --> D["PDP evaluates target and policy condition"]
    D --> E["PIP provides trusted roles, membership, ACL, metadata"]
    E --> D
    D --> F{"Is final decision a valid PERMIT?"}
    F -->|"Yes"| G["PEP enforces obligations and action"]
    F -->|"No / error"| H["PEP denies and writes audit"]
    G --> I["Audit decision and execution outcome"]
~~~

The **PEP** must enforce the outcome on the server. A PDP returning DENY protects nothing if the route handler still queries and returns data. The **PDP** evaluates conditions with proper semantics. The **PIP** supplies authoritative data, while the **PAP** manages, versions, and publishes policies.

The PEP must never accept an **isAllowed=true** boolean sent by a client as a PDP result. Likewise, the PDP must not blindly trust every assertion from a PEP unless the contract defines which attributes were verified, by which source, and whether the calling service is authorized to assert them.

### 8.1. When the PIP lacks data

- Cannot retrieve required owner, tenant, membership, or classification -> **INDETERMINATE / fail closed**.
- Verified that membership does not exist -> membership condition is **false**, final outcome has no PERMIT.
- Resource ID does not exist -> handle non-existent resource, never fabricate a dummy resource with public classification.
- Grant expired -> produces no ALLOW; do not serve cached stale grant versions past allowed limits.
- PDP unresponsive -> block or execute an approved, sufficiently trustworthy fallback; **never auto-allow**.

## 9. Policy conditions must be expressible and testable

A well-designed condition typically exhibits these properties:

1. **Comprehensible:** expresses a business rule explainable in plain language.
2. **Strongly typed:** booleans, enums, sets, timestamps, numbers, or relations are explicitly defined.
3. **Authoritative sources:** clear data ownership and defined behavior when data is unavailable.
4. **Scoped:** permissions and conditions always bind to the tenant/object actually affected by the request.
5. **Precedence-defined:** combining behavior is explicit when ALLOW and DENY both apply.
6. **Versioned:** decisions can be explained against the policy and data at evaluation time.
7. **Testable:** test cases can cover boundaries, missing data, rule conflicts, and concurrent mutations.
8. **Cost-bounded:** avoids overly expensive expressions or unbounded graph queries that can time out the PDP or enable DoS.

A “concise” policy whose data sources cannot be verified or whose error handling is undefined is rarely a good policy.
## 10. TypeScript example: evaluating conditions safely

This example builds an **illustrative** evaluator for three actions: **document.read**, **document.export**, and **document.delete**. Candidate permissions from RBAC/ACLs have been normalized into action- and scope-based grants. The chosen policy is:

- Principal must be active, hold matching tenant membership, and the resource must not be deleted.
- Grant must match principal, action, tenant, scope, and not be expired.
- An active **explicit DENY** rule overrides an **ALLOW** grant.
- **Restricted** documents or **document.export** require MFA.
- **document.delete** is blocked under **legalHold**.
- **document.export** is blocked if the document has **exportFrozen**.
- When no applicable grant exists, the illustrative policy layer returns **NOT_APPLICABLE**; the PEP denies by default.
- If required attributes cannot be fetched from a trusted source, return **INDETERMINATE**, never a favorable default.

### 10.1. Data model and evaluation outcomes

~~~typescript
type Action = "document.read" | "document.export" | "document.delete";
type Effect = "ALLOW" | "DENY";
type Decision = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type Evidence<T> =
  | { kind: "known"; value: T }
  | { kind: "unavailable" };

type VerifiedPrincipal = {
  id: string;
  active: boolean;
  activeTenantId: string;
};

type Membership = {
  principalId: string;
  tenantId: string;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  projectId: string;
  classification: "public" | "internal" | "restricted";
  legalHold: boolean;
  exportFrozen: boolean;
  deleted: boolean;
  version: number;
};

type Grant = {
  id: string;
  principalId: string;
  tenantId: string;
  action: Action;
  scopeType: "tenant" | "project" | "document";
  scopeId: string;
  effect: Effect;
  active: boolean;
  expiresAtMs: number | null;
};

type PolicyRequest = {
  principal: VerifiedPrincipal;
  action: Action;
  document: Evidence<Document | null>;
  membership: Evidence<Membership | null>;
  grants: Evidence<readonly Grant[]>;
  mfaVerified: Evidence<boolean>;
  nowMs: number; // Trusted server time.
};

function scopeCovers(grant: Grant, resource: Document): boolean {
  if (grant.tenantId !== resource.tenantId) return false;
  switch (grant.scopeType) {
    case "tenant": return grant.scopeId === resource.tenantId;
    case "project": return grant.scopeId === resource.projectId;
    case "document": return grant.scopeId === resource.id;
  }
}

function matchesGrant(
  grant: Grant,
  principal: VerifiedPrincipal,
  action: Action,
  resource: Document,
  nowMs: number
): boolean {
  return grant.active
    && grant.principalId === principal.id
    && grant.action === action
    && (grant.expiresAtMs === null || grant.expiresAtMs > nowMs)
    && scopeCovers(grant, resource);
}

function evaluatePolicy(input: PolicyRequest): Decision {
  const { principal, action } = input;
  if (!principal.active) return "DENY";
  if (!Number.isFinite(input.nowMs)) return "INDETERMINATE";

  // Missing evidence from source errors differs from knowing access is absent.
  if (input.document.kind === "unavailable"
      || input.membership.kind === "unavailable"
      || input.grants.kind === "unavailable") {
    return "INDETERMINATE";
  }

  const doc = input.document.value;
  if (doc === null) return "DENY"; // Real object not found.
  if (doc.deleted) return "DENY";

  if (principal.activeTenantId !== doc.tenantId) return "DENY";

  const membership = input.membership.value;
  if (membership === null
      || !membership.active
      || membership.principalId !== principal.id
      || membership.tenantId !== doc.tenantId) {
    return "DENY";
  }

  const applicable = input.grants.value.filter(grant =>
    matchesGrant(grant, principal, action, doc, input.nowMs)
  );

  if (applicable.some(grant => grant.effect === "DENY")) {
    return "DENY"; // Deny-overrides per illustrative model.
  }

  if (!applicable.some(grant => grant.effect === "ALLOW")) {
    return "NOT_APPLICABLE";
  }

  // Shared ABAC guardrails at resource/action level.
  if (action === "document.delete" && doc.legalHold) return "DENY";
  if (action === "document.export" && doc.exportFrozen) return "DENY";

  const requiresMfa =
    doc.classification === "restricted"
    || action === "document.export";

  if (requiresMfa) {
    if (input.mfaVerified.kind === "unavailable") {
      return "INDETERMINATE";
    }
    if (!input.mfaVerified.value) return "DENY";
  }

  return "PERMIT";
}
~~~

This is **not a complete policy engine** and should not be copied straight into production without additional controls. Its purpose is to highlight two properties: **conditions yield PERMIT only from known data**, and **valid scope/grants must still pass ABAC conditions**.

Example behaviors:

~~~text
Active user + north membership + ALLOW document.read for doc-81
    + internal + no MFA                        -> PERMIT

Same user, same doc-81, action document.export
    + valid ALLOW export + no MFA              -> DENY

Restricted document + ALLOW read + MFA unavailable
                                                  -> INDETERMINATE

No matching grant for document.delete          -> NOT_APPLICABLE
    => PEP blocks via deny by default

ALLOW delete + legalHold == true               -> DENY

Both ALLOW and DENY match                      -> DENY

Membership unloadable due to PIP timeout       -> INDETERMINATE
    => PEP blocks via fail closed
~~~

### 10.2. Limitations to address before production

**Data sources:** **VerifiedPrincipal** must come from the authentication layer; **Document**, **Membership**, and **Grant** must be loaded by the server/PIP from authoritative sources. **Evidence.known** is not cryptographic proof; calling code could construct bogus objects without source validation and runtime schema checks. Never allow clients to populate **known** in a public PDP request.

**Policy combining:** The code combines only grants for a specific action and resource; it does not handle full role hierarchies, independent policies, multi-tier ABAC, delegation, or obligations. Independent negative policies such as **account banned** or **tenant suspended** may need evaluation before grants apply.

**Freshness:** Membership, grants, MFA, and document metadata can be revoked or modified mid-flight. You need TTL, authorization epoch, invalidation, or transaction-level re-verification strategies.

**Actual execution:** PERMIT at function call time **does not lock** data or resource versions by itself. For instance, a delete action must ensure legal hold did not change between check and mutation per business requirements.

**Data types:** TypeScript provides only static checks; data from JSON, DB adapters, or PIPs must be validated for schema, enums, timestamps, and IDs. Invalid values must never be coerced into favorable attributes.

**Time:** The `nowMs` input is assumed to be a trusted server timestamp. Using client time or uncontrolled clocks lets grants be used outside intended lifetimes.

**Public resources:** The example requires principal membership. If a product has public resources for anonymous access, define a **separate PERMIT rule scoped to read and verified public state**, rather than bypassing all checks whenever `document.classification` is public.

### 10.3. How must the PEP handle the result?

~~~typescript
function canEnforce(decision: Decision): boolean {
  return decision === "PERMIT";
}

// Server-side pseudocode:
const decision = evaluatePolicy(serverVerifiedPolicyRequest);

if (!canEnforce(decision)) {
  recordAuthorizationAudit(decision);
  // Block request; choose HTTP 403/404/503 per API contract.
} else {
  // Verify obligations and data constraints upon execution.
  performAuthorizedAction();
}
~~~

**Never write conditions like `decision !== "DENY"` to allow access.** Doing so turns **NOT_APPLICABLE**, **INDETERMINATE**, and unrecognized errors into allow paths.

## 11. Conditions in declarative policy languages

Separating policy from business code helps with review, versioning, and testing. However, a policy DSL must have **clear semantics** and secure governance tooling. Example:

~~~yaml
# Illustrative configuration example, not syntax of any specific engine.
policyId: document-export-v3
target:
  resourceType: document
  action: document.export
effect: PERMIT
condition:
  all:
    - principalAccountIsActive: true
    - verifiedTenantMembership:
        principalRef: principal.id
        tenantRef: resource.tenantId
    - grantCovers:
        principalRef: principal.id
        permission: document.export
        resourceRef: resource.id
    - equals: [context.mfaVerified, true]
    - equals: [resource.exportFrozen, false]
    - equals: [resource.legalHold, false]
    - lessThan: [context.now, grant.expiresAt]
obligations:
  - audit: export-sensitive-document
  - watermark: user-and-time
~~~

Note: **grant.expiresAt** may be empty for non-expiring grants; configuration must specify how that case is handled. The condition above depicts a **time-limited grant**. **Watermark** and **audit** are illustrative obligations and are not assumed to be supported by every engine or PEP.

**Obligations are not conditions.** Conditions decide whether permission may be granted; obligations are actions **the PEP must carry out if permission is granted**. If the PEP cannot fulfill a mandatory obligation, it must deny or follow the policy contract—never skip it and return full data.

### 11.1. Overly broad targets and misapplied rules

A policy specifying:

~~~text
target: all documents
effect: PERMIT
condition: principal.department == "finance"
~~~

easily over-grants if the engine interprets it as applying to **delete, export, and share as well**. It is safer to specify the exact set of actions or write separate rules per action with matching conditions.

Similarly, **principal.role == admin** is insufficient if the admin is scoped to project A while the request targets project B. Target/condition must include **resource scope and real tenant**.

## 12. Testing conditions at boundaries and attribute sources

Testing should not merely check one authorized user and one unauthorized user. It must cover **data types, time, missing data, logical combinations, and resource boundaries**.

| Scenario | Expected outcome |
| --- | --- |
| User holds read grant on document and matching tenant membership | May PERMIT if all remaining conditions hold |
| User lacks grant for requested action | No PERMIT; default DENY at PEP |
| User has role in tenant north but document belongs to south | DENY |
| Client spoofs tenantId in URL/header | Does not alter real tenant used for decision |
| Client sends mfaVerified=true when session lacks MFA | DENY or no PERMIT |
| PIP returns **verified absence of membership** | DENY |
| PIP cannot load membership | INDETERMINATE / fail closed |
| Has ALLOW read but action is delete | No PERMIT for delete |
| Has ALLOW export but exportFrozen=true | DENY |
| Restricted document, MFA incomplete | DENY |
| Restricted document, MFA state unloadable | INDETERMINATE |
| Document under legalHold, user has delete grant | DENY |
| Grant reaches exact `expiresAt` timestamp | No PERMIT from expiration boundary onward |
| Grant expired while cache still holds PERMIT | Stale decision must not be used past freshness policy |
| AND condition missing one mandatory clause | Test catches erroneous PERMIT |
| OR condition missing explicit parentheses | Test catches bypass of membership/active checks |
| Resource moves project after check | Stale scope permission not used during mutation |
| Two rules return PERMIT and DENY | Follows chosen combining algorithm, e.g., deny-overrides returns DENY |
| List API returns multiple documents | Returns only items matching scope and conditions |
| Batch export includes one invoice from another tenant | No out-of-scope export; atomic/partial contract must be explicit |
| PEP receives PDP result for a different request/resource | Does not enforce mismatched decision |
| Service principal has read permission and calls delete | DENY |
| Worker acts for user whose delegation was revoked | Blocked per execution-time delegation policy |
| Client asserts classification=public for private resource | Does not alter conditions driven by server metadata |
| Condition type/enum mismatch or policy engine timeout | INDETERMINATE / fail closed |
| PDP returns PERMIT with mandatory obligation that PEP fails | Does not return data outside policy contract |

Tests must execute against the **API/server**, not solely the UI or standalone policy evaluator. A properly written policy condition enforced only on a single-read endpoint—while skipping download, GraphQL, or batch paths—can still leave BOLA/IDOR vulnerabilities.

## 13. Conditions and consistency when resources change

A condition true at **t1** can become false at **t2**:

1. User holds delete grant on doc-81.
2. PDP evaluates **legalHold=false** and returns PERMIT.
3. Data administrator sets **legalHold=true**.
4. Handler uses the stale PERMIT to delete the document.

This is a **time-of-check to time-of-use (TOCTOU)** flaw. Likewise, a resource can move tenants/projects, change owner, or have permissions revoked while a request is in flight.

Mitigations depend on consistency requirements:

- Use **transactions** with appropriate isolation levels and lock ordering when checks and mutations can be coordinated.
- Use **optimistic concurrency** with resource versions and conditional updates.
- For permissions stored in a separate database, use **authorization epochs**, guarded re-checks, or synchronization meeting revocation SLAs.
- For asynchronous operations, re-evaluate conditions at worker execution time unless an approved, scoped, time-bound, revocable pre-authorized delegation exists.

**Merely calling the PDP twice does not solve TOCTOU**: a race window still remains between the final check and the data commit. You must define explicitly what is guaranteed at execution time.

### 13.1. Caching conditional decisions

Never cache PERMIT keyed solely by resourceId or action:

~~~text
UNSAFE:
  cache["document.export"] = PERMIT
  cache["doc-81"] = PERMIT

REQUIRES BINDING:
  cache[principalId, actor/delegation, action, resourceId, tenantId,
        resourceVersion, policyVersion, authzEpoch, relevantContext]
      = decision
~~~

**RelevantContext** may include MFA level, device type, or environment, depending on policy. Even a well-keyed cache still needs a TTL and invalidation when grants, tenant membership, classification, owner, or legalHold change. If required freshness cannot be guaranteed, fail closed; never reuse an old PERMIT to bypass active rules.

## 14. Managing and auditing policy conditions

A condition is not just a runtime expression. It has a lifecycle of **authoring, review, testing, rollout, observation, and retirement**.

The **PAP (Policy Administration Point)** must restrict who can modify rules; someone allowed to read a document is not implicitly allowed to edit the policy governing reads. When changing conditions:

1. Identify affected rules/targets/effects and impacted tenants, actions, and resources.
2. Analyze cases of **loosening** and **tightening** access; never treat changing a comparison operator as a minor security change.
3. Run the test matrix, including negative tests and missing-data scenarios.
4. Require approval for sensitive changes; use versioning and maintain a rollback plan.
5. Distribute policies to PDPs/sidecars/caches and verify consistency and actively served versions.
6. Audit all changes, approvers, timestamps, and post-release usage of sensitive permissions.

### 14.1. Auditing when a condition fails

Illustrative log entry:

~~~json
{
  "requestId": "req-962",
  "principalId": "usr-42",
  "actorServiceId": "document-api",
  "action": "document.export",
  "resourceId": "doc-81",
  "resourceTenantId": "north",
  "policyId": "document-export-v3",
  "policyVersion": "v3",
  "authorizationDecision": "DENY",
  "reason": "mfa_required",
  "enforcementOutcome": "blocked",
  "executionOutcome": "not_started"
}
~~~

Never log raw **passwords, tokens, exact locations, health data, or document contents** solely to prove a condition outcome. Record standardized reason codes and minimal metadata; control audit log access by tenant and role.

Distinguish **policy no match**, **condition false**, **attribute unavailable**, and **policy evaluation error** so missing permissions are not confused with PIP outages. You do not need to return every detail to the client: to avoid leaking resource existence, an API may return **404** instead of **403** per policy, while internal audits still capture the true reason.

### 14.2. Metrics and alerting

Signals worth monitoring:

| Metric | What it indicates |
| --- | --- |
| DENY rate by action/policy | Detects new conditions blocking unexpected volume of requests |
| INDETERMINATE rate | Attribute source failures, timeouts, or schema mismatches |
| PDP/PIP latency | Overly complex conditions or deep graph queries |
| Decision flip rate after policy release | Impact of a new policy on users |
| Denied cross-tenant access attempts | IDOR/BOLA probing or mis-scoped clients |
| Mismatch between decision and execution | Possible PEP bypass or faulty enforcement |
| Usage frequency of export/delete permissions | Assesses privilege creep and risky changes |

An alert is a signal to investigate, not automatic proof of an attack. When denials spike after a policy update, correlate rule version, PIP health, action, and actual data.

## 15. Common mistakes when writing conditions

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checking only role, omitting tenant/scope | Tenant A admin accesses tenant B | Bind grants to real tenant/resource |
| Using client-asserted attributes | Spoofed owner, role, MFA, or classification | Server/PIP verifies attributes |
| Failing to distinguish missing from false | PIP failure treated as satisfied condition | Explicit evidence and fail closed |
| Using OR without parentheses | Shared guardrails bypassed | Group mandatory constraints outside OR |
| Using NOT on nullable fields | Missing field defaults to public | Affirmative equality checks, strict schema |
| Prefix-matching permission strings | `read` inferred as `readAll` or `admin` | Exact permission enums/IDs |
| Comparing time with client clock | Grant expiration bypassed | Server time, UTC, defined boundaries |
| Missing units/types in numeric checks | Approval exceeds limit | Explicit numeric/decimal types and currency |
| Checking only one object in a batch | Exports data from another tenant | Check every object or validate full set |
| Treating PERMIT as fulfilling all obligations | Mandatory masking/audit skipped | PEP executes obligations or blocks |
| Treating condition false as ALLOW because no DENY exists | Implicit allow | Execute only on valid PERMIT |
| Caching PERMIT without context | Stale MFA/ACL keeps granting access | Proper keys, TTL, invalidation, and versioning |
| Correct condition but handler bypasses PEP | API still leaks or deletes data | Server-side enforcement on every path |
| Overly broad public policy | Anonymous users get update/delete | Target exact action and public state |
| Forgetting conditions during moves/revocations | TOCTOU and stale authorization | Write guards, transactions/versions, synchronization |

## 16. Scenario exercise: conditional export of sensitive reports

**Scenario:** A SaaS platform has tenants **atlas** and **nova**. A reporting system defines:

- Role **report_viewer** allows **report.read** within assigned scope.
- Role **report_exporter** allows **report.export** within assigned scope.
- Reports have **tenantId**, **classification**, **exportFrozen**, and **ownerId**.
- **report.export** requires an active user, tenant membership, a grant covering the report, MFA, and the report not being export-frozen.
- **Restricted** reports additionally require **approvalStatus=approved** from an authoritative workflow.
- User An is a `report_exporter` in atlas, and only a `viewer` in nova.
- Report R1 belongs to atlas, internal, unfrozen; R2 belongs to nova, restricted.
- A PDP receives principal/resource/context from the PEP; the PIP looks up membership and report metadata.

**Questions:**

1. May An export R1 without MFA? Why is the exporter role still insufficient?
2. If An sends `tenantId=atlas` in the request while the resource is R2 in nova, which tenant must the PDP rely on?
3. If An has MFA but the PIP fails to load `approvalStatus` for the restricted report, may it be assumed approved?
4. A policy writes: `user.active AND hasGrant OR mfaVerified`. What vulnerability arises from operator precedence?
5. Is the condition **NOT report.exportFrozen** safe if `exportFrozen` might be missing?
6. If the PDP returns PERMIT for R1, but R1 changes to restricted before the worker exports the file, what must happen?
7. If a DENY rule for `exportFrozen` and a PERMIT rule for `role-exporter` both match, what determines the final outcome?
8. Should the policy use **principal.role == report_exporter** without checking scope?
9. What tests should be added for the batch export API and the post-job file download URL?
10. What should audits record to distinguish a user lacking permission from a PIP failure?

**Suggested answers:**

1. **DENY**, because MFA is a mandatory condition of the export action, not a permission substituting for a role.
2. **R2's real tenant is nova**, retrieved from an authoritative source. The exporter role in atlas does not apply in nova.
3. **No.** Unverifiable required data must lead to INDETERMINATE / fail closed; never default to true.
4. If OR has lower precedence than AND, `mfaVerified=true` alone can open access even when the account is inactive or lacks a grant. Group shared conditions explicitly with the grant.
5. Unsafe if a missing field coerces to false. Use an explicit condition **`exportFrozen == false`** on verified metadata; block when unverifiable.
6. Evaluate state, classification, grants, and conditions at execution time per policy; use versioning or synchronization to prevent TOCTOU.
7. The configured **policy combining algorithm**. Under deny-overrides, DENY wins; never rely on undefined arbitrary ordering.
8. No. You must check role binding, tenant, scope, and real resource; a role name alone does not prove scope.
9. Test every report in the batch, matching tenant, export permission, MFA/approval, signed URLs, delegation, revocation, caching, and worker re-verification.
10. Record requestId, principal/actor, real tenant, action, resource, policyId/version, decision, reason code, enforcement, and outcome; distinguish **`no_matching_grant`** from **`pip_unavailable`**.

## 17. Checklist for designing policy conditions

- [ ] Does the rule have an explicit action/resource-type target without implicitly widening scope?
- [ ] Can each condition be explained as a specific business rule?
- [ ] Are principal, action, resource, and context sourced from authoritative origins?
- [ ] Are real tenant, object-level permissions, and role/grant scopes checked?
- [ ] Do operators have explicit types and units: numbers, timestamps, sets, enums, relations?
- [ ] Are parentheses used when combining AND/OR, avoiding NOT on nullable attributes?
- [ ] Are **false / no grant** distinguished from **unavailable / evaluation error**?
- [ ] Without PERMIT or when critical data is missing, does the system **deny by default / fail closed**?
- [ ] Are DENY rules, policy combining, and obligations explicitly defined?
- [ ] Does the PEP enforce decisions on the server, including downloads, batches, and jobs?
- [ ] Do caches and concurrency handle changes to permissions, resources, and context properly?
- [ ] Do policies have owners, approvals, versions, audits, rollbacks, and negative tests?
- [ ] Do tests cover BOLA/IDOR, cross-tenant access, boundary times, PIP timeouts, and action mismatches?
- [ ] Do audits capture decisions/reasons and outcomes for investigation without leaking secrets?

## Key takeaways

**A policy condition in ABAC specifies what must hold for a rule to grant or deny access.** It is not a permission itself, does not replace role bindings or scopes, and does not turn an MFA state or profile attribute into blanket privilege. A safe decision always rests on **principal, action, resource, and context** from authoritative attribute sources, combining RBAC, object-level ACLs, tenant boundaries, and restrictive rules under defined semantics. **Condition false is not PERMIT; missing data or evaluation errors must fail closed.** Policies only truly protect the system when the PEP enforces them on the server, handles changing state, and is thoroughly tested and audited across real access paths.
