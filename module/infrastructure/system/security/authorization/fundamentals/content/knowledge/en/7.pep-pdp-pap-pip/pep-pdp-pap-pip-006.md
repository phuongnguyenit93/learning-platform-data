# PDP Fetching Attributes from PIP: Collecting Data for Authorization Decisions

In an authorization architecture, the **Policy Decision Point (PDP)** needs to know more than whether a user is logged in. To decide whether a request may execute, the PDP must evaluate attributes of the **subject**, **action**, **resource**, and **context** against active policies. The source providing those required attributes to the PDP is called the **Policy Information Point (PIP)**.

This lesson belongs to the **PEP PDP PAP PIP** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. It focuses on how PDP retrieves, validates, and uses attributes from PIP when enforcing RBAC, ABAC, object-level, and tenant permissions on the server; while also addressing data failures, cache validity, auditing, and testing access vulnerabilities.

> **Key message:** PIP supplies facts; PDP applies policies to reach a decision; PEP enforces the decision on the actual request. Untrustworthy or insufficient data for policy evaluation must never serve as a basis for granting access.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the role of PIP in the PEP → PDP → PIP flow and its relationship with PAP.
2. Identify the attribute categories PDP needs to fetch from trusted sources to evaluate RBAC, ABAC, ownership, and tenancy.
3. Design query and response contracts between PDP and PIP, including data types, provenance, completeness, versions, and validity windows.
4. Handle missing data, query errors, timeouts, stale caches, and resource mutations under the **fail closed** principle.
5. Implement and test an auditable server-side authorization flow.

## 2. Roles of PDP and PIP in an Authorization Architecture

| Component | Responsibility | Example |
|---|---|---|
| **PEP – Policy Enforcement Point** | Intercepts requests on the server, sends request details to PDP, enforces the decision | API middleware or handler protecting `PATCH /reports/:id` |
| **PDP – Policy Decision Point** | Evaluates policies with verified attributes; decides `Permit`, `Deny`, or evaluation error | Checks whether a user may edit a locked report |
| **PIP – Policy Information Point** | Retrieves/supplies attributes from authoritative source systems | Looks up tenant membership, roles, report owner, classification level, lock status |
| **PAP – Policy Administration Point** | Manages, approves, distributes, and versions policies | Configures rule "do not allow editing finalized reports" |

PIP **does not mean a single database**. It is an architectural role: PIP may be an adapter calling a database, a directory/identity service, a document classification system, an entitlement service, a session store, or a context service. A system may have multiple PIPs, each responsible for a distinct attribute group.

**Authentication** confirms who the subject is, e.g., `subjectId = u-17` via login session. **Authorization** answers whether that subject may perform `report:update` on `report-42` at this moment. An authenticated `subjectId` is an input, not yet a `Permit` conclusion.

### Typical Flow

```mermaid
sequenceDiagram
    autonumber
    participant U as Client
    participant E as PEP / API server
    participant D as PDP
    participant I as PIP
    participant S as Trusted data sources
    participant A as PAP / Policy store

    U->>E: PATCH /reports/R42
    E->>E: Verify session, extract subjectId, action, resourceId
    E->>D: evaluate(subjectId, action, resourceId, sessionId)
    D->>A: Fetch active policy/version (may be cached)
    A-->>D: Rules and version
    D->>I: Fetch attributes required for rules
    I->>S: Read membership, roles, report, session
    S-->>I: Data from authoritative sources
    I-->>D: Normalized attributes or error
    D->>D: Validate scope + evaluate policy
    D-->>E: Permit / Deny / Indeterminate + reason code
    alt Permit and execution conditions satisfied
      E->>E: Verify write-time constraints and execute action
      E-->>U: Success response
    else Deny or Indeterminate
      E-->>U: Reject (403/404 per API policy)
    end
```

The diagram illustrates **PDP actively pulling attributes** (*PDP pull*). Another architecture lets PEP gather attributes from PIP first and pass a bundle to PDP (*PEP push*). Both are valid provided data sources are authenticated, contracts are clear, and PDP never trusts client-asserted data. With PAP, a PDP may also hold pre-distributed policies rather than querying PAP on every request.

## 3. Which Attributes Should Be Fetched from PIP?

Suppose Alice wants to read report `R42` in tenant `acme`. Alice is validly logged in with role `analyst` in this tenant; the report is labeled `restricted`. PDP needs enough facts to evaluate all relevant policies.

| Attribute Group | Examples | Recommended PIP Source | Usage in Decision |
|---|---|---|---|
| Subject | `subject.id`, `subject.active`, `subject.clearance` | Authoritative user directory or HR profile | Is the account active? Does it hold sufficient clearance? |
| Roles/permissions | `rolesByTenant[acme] = ["analyst"]` | Role/entitlement service | Does it grant RBAC permission for the requested action? |
| Membership | `memberTenantIds = ["acme", "beta"]` | Tenant membership service | Does the subject actually belong to the active tenant? |
| Resource | `report.tenantId`, `report.ownerId`, `report.classification`, `report.locked` | Report service/database | Cross-tenant violation, wrong owner, sensitive label, or locked status? |
| Session/context | `activeTenantId`, `mfaVerified`, `sessionExpiresAt` | Verified session service or identity gateway | Which tenant is the user operating in? Are MFA conditions met? |
| Environment | Current time, internal network, operating region | Server clock/context, trusted network gateway | Are time or location restrictions satisfied? |

**Actions (`report:read`, `report:update`)** are normally determined on the server from route and business logic. `resourceId` may come from a client-supplied URL, yet the **resource's real attributes** must be looked up from trusted sources using that ID. Never take `resource.tenantId`, `ownerId`, `classification`, or `roles` directly from a JSON body to grant access.

### Distinguishing Attributes and Claims

A JWT may contain claims such as `sub`, `roles`, `tenant_id`. However, not every claim remains valid at request time: a user may have lost a role, lost membership, or had their account disabled after token issuance. Signed claims verify integrity, whereas **data freshness** depends on system design. High-risk permissions often require PIP reading current state or using caches with revocation invalidation.

## 4. Selecting Attributes by Applicable Policy

Sample policy set:

```text
P1 (Tenant boundary): Deny if subject does not belong to activeTenant
                      or resource.tenantId differs from activeTenant.
P2 (Inactive subject): Deny if subject.active == false.
P3 (Restricted read): Deny report:read if report.classification == restricted
                      and subject.clearance != restricted.
P4 (Locked update):   Deny report:update if report.locked == true.
P5 (Role/ownership):  Permit report:read if role has read permission;
                      Permit report:update if owner or valid editor.
P6 (Default):         Deny if no Permit matches.
```

PDP must know which attribute keys are referenced by applicable rules. For `report:read`, `report.locked` may be unnecessary if lock policy only governs `report:update`; for `report:update`, tenant, account, ownership/role, and `locked` must still be checked. This enables **selective retrieval**, avoiding loading entire user profiles or full resource records for every evaluation.

The data-retrieval process should follow these steps:

1. **Receive authenticated request:** subject/session retrieved by PEP from auth middleware; action mapped server-side; resource ID is a lookup key, not yet a trusted attribute.
2. **Determine policies and data dependencies:** PDP retrieves the active policy version and identifies attributes needed by relevant rules. Multiple requirements may be batched into one PIP query.
3. **Call PIP with trusted identifiers and context:** fetch subject's memberships and roles, real resource metadata, session info, and contextual signals.
4. **Normalize and validate attributes:** verify types, status, tenant, provenance, and freshness; distinguish nonexistence from retrieval failure.
5. **Evaluate policy:** evaluate `Deny`/`Permit` using verified facts; define combining rules for multiple policies, such as deny-overrides.
6. **Return decision to PEP:** include reason codes, policy version, and required audit data; PEP rejects without a valid permit decision.

Occasionally PDP calls PIP across multiple rounds: after reading `resource.type`, PDP learns it must also fetch `resource.classification` or group memberships. Bound the number of rounds to avoid latency spikes and prevent policies from never finishing evaluation.

## 5. Designing the Data Contract Between PDP and PIP

A PIP API should accept **verified identifiers and an allowlisted set of attributes to retrieve**, rather than an open API letting callers read arbitrary fields. Illustrative contract:

```json
{
  "requestId": "req-381",
  "subjectId": "u-17",
  "resource": { "type": "report", "id": "R42" },
  "sessionId": "verified-session-id",
  "requiredAttributes": [
    "subject.active",
    "subject.rolesByTenant",
    "subject.memberTenantIds",
    "resource.tenantId",
    "resource.classification",
    "context.activeTenantId"
  ]
}
```

Here `sessionId` is an internal identifier originating from auth middleware, **not a value trusted raw from the client**. The PDP ↔ PIP channel must authenticate services and restrict query permissions. If PIP spans multiple tenants, return only the minimal attributes needed for the decision with enforced scope controls.

Responses may attach metadata to support safe evaluation:

```json
{
  "requestId": "req-381",
  "attributes": {
    "subject.active": true,
    "subject.rolesByTenant": { "acme": ["analyst"] },
    "subject.memberTenantIds": ["acme"],
    "resource.tenantId": "acme",
    "resource.classification": "restricted",
    "context.activeTenantId": "acme"
  },
  "sources": {
    "subject.rolesByTenant": "entitlement-service",
    "resource.classification": "report-service"
  },
  "resourceVersion": "report-rev-28",
  "retrievedAt": "2026-11-28T10:00:00Z"
}
```

This is an example contract, not a mandatory standard. In practice, also specify `schemaVersion`, data types, attribute access rights, maximum staleness, and error codes. Source metadata, `retrievedAt`, and `resourceVersion` aid traceability, though **a timestamp alone does not prove data was verified**.

### Distinguishing Four Easily Confused Cases

| PIP Response | Meaning | What Should PDP Do? |
|---|---|---|
| `roles = []` from authoritative source, valid schema | Lookup succeeded and subject holds no roles | Do not grant role-based access |
| `resourceId` does not exist | No resource exists to authorize | Do not grant access; PEP picks appropriate error response |
| Missing `resource.classification` when policy requires it | Insufficient data to evaluate safely | `Indeterminate` and deny execution |
| Timeout or connection failure to entitlement service | No trustworthy evidence of current roles | `Indeterminate` and deny execution |

Never replace missing attributes with favorable defaults like `classification = public`, `roles = [admin]`, or `active = true`. In ABAC, distinguishing **"valid value failing the condition"** from **"lacking a trustworthy value to evaluate"** determines system safety.

## 6. TypeScript Example: PDP Calling PIP and Deciding

The snippet below depicts the main path of an authorization service. PIP-implemented read functions are assumed to authenticate sources, validate schemas, and return exact types. `VerifiedIdentity` is constructed by server auth middleware, never passed directly by clients.

```ts
type Action = "report:read" | "report:update";
type Effect = "Permit" | "Deny" | "Indeterminate";
type Role = "analyst" | "editor";

type VerifiedIdentity = { subjectId: string; sessionId: string };
type AuthzRequest = {
  identity: VerifiedIdentity;
  action: Action;
  resourceId: string;
};

type SubjectAttributes = {
  id: string;
  active: boolean;
  memberTenantIds: string[];
  rolesByTenant: Record<string, Role[]>;
  clearance: "standard" | "restricted";
};

type ResourceAttributes = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "public" | "restricted";
  locked: boolean;
  version: string;
};

type SessionAttributes = {
  subjectId: string;
  activeTenantId: string;
  mfaVerified: boolean;
  valid: boolean;
};

interface PIP {
  getSubject(subjectId: string): Promise<SubjectAttributes | null>;
  getResource(resourceId: string): Promise<ResourceAttributes | null>;
  getSession(sessionId: string): Promise<SessionAttributes | null>;
}

type Decision = {
  effect: Effect;
  reasonCode: string;
  policyVersion: string;
  resourceVersion?: string;
};

const policyVersion = "report-policy-v3"; // loaded from deployed policy bundle

async function authorize(request: AuthzRequest, pip: PIP): Promise<Decision> {
  const deny = (reasonCode: string, resourceVersion?: string): Decision => ({
    effect: "Deny", reasonCode, policyVersion, resourceVersion,
  });

  let subject: SubjectAttributes | null;
  let resource: ResourceAttributes | null;
  let session: SessionAttributes | null;
  try {
    [subject, resource, session] = await Promise.all([
      pip.getSubject(request.identity.subjectId),
      pip.getResource(request.resourceId),
      pip.getSession(request.identity.sessionId),
    ]);
  } catch {
    // Includes network errors, timeouts, or attribute normalization failures.
    return { effect: "Indeterminate", reasonCode: "pip_error", policyVersion };
  }

  if (!subject || !resource || !session) return deny("missing_entity_or_session");

  // Do not rely solely on ID lookup results; verify identity consistency too.
  if (subject.id !== request.identity.subjectId ||
      session.subjectId !== subject.id || !session.valid || !subject.active) {
    return deny("invalid_subject_or_session", resource.version);
  }

  const tenantId = session.activeTenantId; // from session store, not request body
  if (!subject.memberTenantIds.includes(tenantId) ||
      resource.tenantId !== tenantId) {
    return deny("tenant_boundary", resource.version);
  }

  const roles = subject.rolesByTenant[tenantId];
  // If required roles data for the active tenant is missing: fail closed.
  if (!Array.isArray(roles)) {
    return { effect: "Indeterminate", reasonCode: "missing_roles",
             policyVersion, resourceVersion: resource.version };
  }

  if (request.action === "report:read") {
    if (resource.classification === "restricted" &&
        subject.clearance !== "restricted") {
      return deny("insufficient_clearance", resource.version);
    }
    const canRead = roles.includes("analyst") || roles.includes("editor") ||
                    resource.ownerId === subject.id;
    return canRead
      ? { effect: "Permit", reasonCode: "read_granted", policyVersion,
          resourceVersion: resource.version }
      : deny("no_read_grant", resource.version);
  }

  if (request.action === "report:update") {
    if (resource.locked) return deny("resource_locked", resource.version);
    const canUpdate = roles.includes("editor") || resource.ownerId === subject.id;
    return canUpdate
      ? { effect: "Permit", reasonCode: "update_granted", policyVersion,
          resourceVersion: resource.version }
      : deny("no_update_grant", resource.version);
  }

  return deny("unsupported_action", resource.version);
}
```

Here, `Promise.all` illustrates three independent lookups executing in parallel to reduce latency. In real systems, PIP may aggregate from multiple sources or lazily fetch unused attributes. `Promise.all` **does not give data from three sources a single transactional snapshot**; where high consistency is required, use versioning, transactions, or additional verification steps.

Points to note:

- PDP does not trust client-sent roles or `tenantId`. It reads `memberTenantIds`, `rolesByTenant`, `resource.tenantId`, and active tenant from trusted sources.
- RBAC roles (`analyst`, `editor`) only provide a basis for access after passing account, login session, and tenant boundary gates.
- ABAC uses `classification`, `clearance`, and `locked`; object-level access uses `ownerId`. Multiple policies can apply simultaneously while final outcomes still obey deny rules.
- PIP lookup errors yield `Indeterminate`; **PEP must treat `Indeterminate` as blocking execution**. This pattern uses `Deny` for missing subject/resource/session, and `Indeterminate` for lookup errors or missing required role data.
- Pseudocode assumes PIP has validated schemas. If a system returns arbitrary JSON, validate types and completeness before running policies; never use TypeScript casts (`as`) instead of runtime validation.
- The example omits MFA checks; `session.mfaVerified` can be added for sensitive operations if business rules require it.

### PEP Must Check Results Under Deny-by-Default

```ts
// API handler pseudocode; not a complete immediately runnable application.
async function updateReportHandler(req: HttpRequest, pip: PIP) {
  const identity = requireVerifiedIdentity(req); // server-side auth
  const resourceId = req.params.reportId;

  const decision = await authorize({
    identity,
    action: "report:update", // mapped server-side from route
    resourceId,
  }, pip);

  await auditAuthorizationDecision(identity.subjectId, resourceId, decision);
  if (decision.effect !== "Permit") return forbiddenResponse();

  // Prevent TOCTOU: match resourceVersion / locks and re-check safe conditions
  // right inside the data-writing transaction.
  return updateReportConditionally(resourceId, decision.resourceVersion!, req.body);
}
```

Functions `requireVerifiedIdentity`, `auditAuthorizationDecision`, `forbiddenResponse`, and `updateReportConditionally` are illustrative placeholders. Updates must be protected against state transitions after PDP reads data: the report might just have become `locked`, changed ownership, or switched tenants between steps. Conditional writes using `resourceVersion` or evaluating/writing inside an appropriate transaction mitigate **time-of-check to time-of-use (TOCTOU)** risk. If distributed stores lack shared transactions, specify acceptable consistency bounds and re-check controls.

## 7. Choosing a Query Strategy: PDP Pull vs. PEP Push?

| Criterion | PDP Pulls from PIP | PEP Pushes Attributes to PDP |
|---|---|---|
| Who gathers data? | PDP (directly or via PIP adapter) | PEP gathers from PIP and attaches to request |
| Source consistency | PDP controls attribute-fetching logic | PEP must ensure data is authenticated and schema-valid |
| Optimizing call counts | PDP can fetch only attributes referenced by policy | PEP can forward already-loaded business data, avoiding duplicate queries |
| Coupling | PDP needs connectivity to PIPs | PEP must know the attribute contract PDP requires |
| Common risks | Added latency and dependency fan-out at decision time | Sending untrusted, incomplete, or stale data |

The two approaches are not mutually exclusive. PDP can accept subject ID and action from PEP alongside some verified info, then query PIP itself for sensitive attributes. Either way, maintain a **clear contract specifying source, timing, and verification ownership for every attribute**.

## 8. PIP Freshness, Caching, and Availability

Every decision depends on PIP data. Caching lowers cost, yet poorly keyed or stale caches can create authorization vulnerabilities.

### Scope- and Version-Aware Caching

For example, `rolesByTenant` must be cached by **subject ID + tenant ID + permission/source version**, never by `subjectId` alone to reuse one role list across tenants. Resource metadata must key on resource ID plus proper source/tenant; never let two tenants collide on cache entries due to overlapping internal IDs.

Rapidly changing attributes directly governing access require tight control: account status, memberships, revoked roles, classification labels, `locked` status, session expiry, and MFA. Common options include risk-aligned short TTLs, event-driven invalidation, version/revision checks, and always reading authoritative sources for sensitive actions.

**Cache bug example:** Alice holds role `editor` at 09:00, gets revoked at 09:05, yet PDP keeps serving cached `editor` until 10:00. A `Permit` at 09:10 fails to reflect current permissions. If the system promises near-instant revocation, invalidation or fresher lookups are required. No single default TTL fits every domain.

### Timeouts, Retries, and Circuit Breakers

- Enforce bounded timeouts so PIP never hangs request threads indefinitely. Use limited retries with backoff and an overall decision deadline for transient errors.
- For mandatory attributes, when retrieval fails, **never reuse stale permissions lacking validity guarantees to auto-allow**; PDP returns `Indeterminate` and PEP denies per safe policy.
- Circuit breakers shed load when PIP fails, while open states must yield safe denials for evaluations needing those attributes.
- Safe caching is possible under verified rules for freshness, scope, and validity; such choices must be designed, documented, and tested against business requirements.

### Do Not Ignore Consistency

In distributed systems, subject PIP and resource PIP may update at different instants. A result combining fresh `rolesByTenant` with stale `resource.ownerId` does not form a consistent snapshot. For high-risk actions, consider version constraints, locks, write-time re-checks, or placing critical checks inside the authoritative transaction.

## 9. Data Security and Tenant Boundaries When Calling PIP

**PIP typically holds broader read access to sensitive data than end users**, because it serves authorization decisions. Architecture must therefore limit risk on both query and response sides:

1. **Authenticate internal services:** PDP calls PIP using service identity; restrict methods, attribute types, and retrieval scopes under least privilege.
2. **Use authoritative sources:** fetch resources from official metadata stores; memberships/roles from appropriate permission services; sessions from trusted session stores or identity components.
3. **Reject client overrides:** prevent `?tenantId=...`, `X-Role: admin`, or JSON bodies from becoming authorization attributes. Clients may select a resource by ID, never define its permissions or metadata.
4. **Preserve tenant context:** always cross-check active tenant, membership, and resource tenant; never infer global rights from a tenant-scoped `admin` role.
5. **Minimize returned data:** PIP outputs only attributes PDP needs, avoiding full personal profiles, tokens, or sensitive document content unless policy requires it.
6. **Control error disclosure:** clients receive appropriate responses (`403`, or `404` if policy hides existence); do not expose internal reasons like tenant names, other users' roles, or policy rules.

Watch out for a common **IDOR/BOLA** pattern: an API receives `reportId=R43`, PEP only checks Alice has role `analyst`, and returns the report without looking up `resource.tenantId`. In a PIP-backed design, PDP fetches metadata for `R43` itself and denies if it belongs to another tenant. Checks must target the **exact requested object**, not merely the subject's general role.

## 10. Auditing the Decision Flow and Diagnosing Failures

A structured audit record typically needs:

| Field | Purpose |
|---|---|
| `requestId`, timestamp | Correlate PEP, PDP, and PIP logs |
| `subjectId`, `activeTenantId`, `action`, `resourceId` | Identify the evaluated action scope |
| `decision`, `reasonCode` | Capture result and reason category, including `pip_error`, `tenant_boundary`, `no_grant` |
| `policyVersion` | Reproduce decision logic at event time |
| `attributeSource`, `attributeVersion` or cache age | Investigate which data drove the decision |
| Lookup latency and PIP error code | Distinguish data-dependency failures from valid denials |

Do not log secret attribute values or full payloads. Use IDs, reason codes, and versions for tracing. Operationally, monitor `Indeterminate` rates, PIP timeouts, abnormal cache hit/miss ratios, cross-tenant lookup errors, and per-source evaluation latency. These metrics distinguish bad policies from degraded PIPs.

## 11. Testing: Does PDP Use the Right Attributes from PIP?

Tests must exercise the **PIP source**, not merely mock pre-baked `roles` on requests. Verify outcomes before and after changing roles, memberships, or resource state.

| Scenario | Critical PIP Response | Expected Outcome |
|---|---|---|
| Same-tenant read, valid role, `public` report | `memberTenantIds` includes tenant, role `analyst`, `resource.tenantId` matches | `Permit` |
| Read `restricted` report, low clearance | Has read role but `classification = restricted`, `clearance = standard` | `Deny` |
| Read another tenant's object | Subject is tenant A `analyst`, resource in tenant B | `Deny` |
| Role present but membership revoked | `rolesByTenant` holds old role, `memberTenantIds` lacks tenant A | `Deny` |
| Owner edits locked report | `ownerId` matches, `locked = true` | `Deny` |
| No permissions after valid lookup | `rolesByTenant[A] = []`, subject does not own report | `Deny` per default deny |
| Missing mandatory field | PIP omits `rolesByTenant[A]` or `classification` | `Indeterminate` then PEP denies |
| PIP timeout | Mandatory attribute source unreachable | `Indeterminate` then PEP denies |
| Invalidated session | Session PIP returns `valid = false` | `Deny` |
| Role revoked after cache populated | Role revoked in authoritative source | Decision obeys committed freshness/revocation policy |
| Resource mutates between check and write | `resource.version` differs at write time | Write fails or re-checks safely |

Example unit test for PIP contract consistency, in pseudocode:

```ts
const pip = createFakePip({
  subject: activeAnalystInTenant("acme"),
  resource: publicReportInTenant("acme"),
  session: activeSession("acme"),
});

expect((await authorize(requestFor("report:read"), pip)).effect)
  .toBe("Permit");

pip.setResource(restrictedReportInTenant("acme"));
expect((await authorize(requestFor("report:read"), pip)).effect)
  .toBe("Deny");

pip.setResource(publicReportInTenant("other-tenant"));
expect((await authorize(requestFor("report:read"), pip)).effect)
  .toBe("Deny");

pip.failNextLookup(new Error("PIP unavailable"));
expect((await authorize(requestFor("report:read"), pip)).effect)
  .toBe("Indeterminate");
```

Helpers `createFakePip`, `requestFor`, and the fixtures above illustrate testing strategy rather than fully declared test code. Beyond unit tests, integration tests must prove the service reads official role/tenant and resource sources; multi-tenant tests must cover distinct object IDs as well as colliding IDs across namespaces if the architecture permits them.

## 12. Case Study Exercise

A system stores documents per tenant. Mai holds role `editor` in tenant `alpha`. After Mai logs in, an admin revokes that role and locks document `D-12`. Mai's JWT still contains `roles = ["editor"]` and expires in 30 minutes. Mai calls `PATCH /documents/D-12` immediately after revocation.

**Design the decision flow:**

1. What can PEP establish from the login session? Which fields must never be read directly from the request body?
2. Which attributes should PDP fetch from PIP to determine the current role and lock state of `D-12`?
3. If the role was just revoked yet PDP cache still holds the old role, what must happen per the system's revocation-effectiveness commitment?
4. If document PIP times out, how must PDP and PEP behave?
5. If an admin unlocks the document right after PDP checks, is state control still needed at write time?

**Suggested Answers:** PEP authenticates the subject and establishes request context; PDP retrieves current roles/memberships, document tenant, and `locked` from authoritative PIPs. Role revocation must reflect within the designed freshness bound rather than blindly trusting stale claims. When PIP fails to deliver mandatory attributes, PDP returns `Indeterminate` and PEP denies. Writes should verify tenant constraints, resource version, and state inside an appropriate transaction or conditional write.

## 13. Key Takeaways

**PDP fetching attributes from PIP** is the step of gathering essential facts to evaluate access. Every attribute needs a trustworthy source, clear data type, exact tenant scope, and appropriate freshness. PDP combines those facts with PAP-managed policies to compute a decision; server-side PEP executes only on a valid permit. When PIP sources fail or lack mandatory data, the system must deny safely while retaining sufficient audit details to explain and troubleshoot issues. This structure lets RBAC, ABAC, ownership, and tenant boundaries work together without turning login into default access.
