# Permission Bundles: Packaging Permissions in an Authorization Model

## 1. What Is a Permission Bundle?

A **permission bundle** is a **named collection of granular permissions that can be reused and managed as a single unit**. Instead of repeatedly assigning `document:read`, `document:comment:create`, and `document:update-content` individually across many roles or user groups, the system defines a bundle containing the permissions tailored to a job function.

For example, in a document management SaaS:

```text
bundle document-reader:
  document:read

bundle document-reviewer:
  document:read
  document:comment:create

bundle document-editor:
  document:read
  document:update-content
```

A bundle makes a permission model **easier to express, reuse, review, and evolve under control**. However, **having a permission inside a bundle does not mean a request is allowed**: policies must still evaluate subject, action, specific resource, tenant, and context.

**Permission bundles are not a mandatory standard component of every RBAC model.** They are a design pattern for packaging permission sets; products and frameworks may call them *permission sets*, *capability sets*, *permission groups*, or use different structures. Do not assume all systems share the same syntax, inheritance mechanisms, or grant semantics.

Within the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this concept connects the **subject – action – resource – context** model, RBAC/ABAC, object-level and tenant permissions with server-side enforcement, policy governance, auditing, and privilege-escalation testing.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **permission**, **bundle**, **role**, **role binding**, **entitlement**, and **policy decision**.
2. Design compact job-based bundles without bundling sensitive privileges beyond need.
3. Handle nested bundles, duplicate permissions, conflicts, tenant scopes, and versioning.
4. Combine holding a permission with ABAC conditions, ACLs/ownership, and server-side `default deny`.
5. Test bundle changes, revocation, caching, and behavior on missing data or evaluation failures.

## 2. Placing Bundles in the Authorization Chain

Suppose employee An holds the `reviewer` role in tenant `T1`. This role references the `document-reviewer` bundle, containing read and comment permissions. When An tries to comment on document `D42`, the backend must verify multiple layers:

```mermaid
flowchart TD
    A["Subject An"] --> B["Role binding: reviewer in T1"]
    B --> C["Role reviewer"]
    C --> D["Bundle document-reviewer v2"]
    D --> E["Permission document:comment:create"]
    E --> F["Policy: tenant, state, classification, ACL"]
    F --> G{"Final decision PERMIT?"}
    G -->|Yes| H["PEP allows creating comment"]
    G -->|No| I["PEP does not execute"]
```

To be clear, distinguish:

| Concept | Question it answers | Example |
| --- | --- | --- |
| **Permission** | Which specific action can be granted? | `document:comment:create` |
| **Bundle** | Which permissions commonly go together? | `document-reviewer = {read, comment:create}` |
| **Role** | Which permission sets does a business duty require? | `reviewer` uses bundle `document-reviewer` |
| **Role binding** | In what scope is a subject assigned a role? | `An -> reviewer@T1`, active |
| **Entitlement / grant** | What effective rights are granted to the subject via which source? | Grants from roles, groups/IdP, or direct grants per design |
| **Policy** | What conditions allow or deny a request? | Must be same tenant, document in `review`, not denied |
| **Decision / PEP** | Can this request execute right now? | `PERMIT`/`DENY` and API enforcement |

One system may let a role reference multiple bundles; another may assign bundles directly to users. Both approaches require clear **scope, provenance, lifecycle, approval, and auditing**. Do not conflate bundles with roles or treat holding a bundle as an automatic `PERMIT` on all objects.

### Permissions Differ from HTTP Actions

Actions should be named by business semantics, not inferred from HTTP methods:

| Illustrative endpoint | Specific permission | Why not use only `GET`/`PATCH`? |
| --- | --- | --- |
| `GET /documents/{id}` | `document:read` | Object read permission, does not automatically allow file download |
| `POST /documents/{id}/comments` | `document:comment:create` | Commenting differs from editing content |
| `PATCH /documents/{id}/content` | `document:update-content` | Does not allow modifying `tenantId`, `ownerId`, ACL |
| `POST /documents/{id}/share` | `document:share` | Modifies others' access permissions |
| `POST /documents/{id}/export` | `document:export` | Data export carries distinct risk |

If using a vague permission like `document:manage`, define precisely what it encompasses. Do not let newly added endpoints automatically become new privileges for every role holding `manage`.

## 3. Benefits and Limitations of Permission Bundles

| Benefit | Practical significance |
| --- | --- |
| **Reusability** | Multiple roles share `document-reader` instead of duplicating action lists |
| **Easier review** | Business owners see permission groupings aligned with tasks |
| **Fewer granting mistakes** | Co-occurring permissions are packaged intentionally |
| **Change management** | Can be versioned, diffed, and tested before release |
| **Traceability** | Know which bundle/role/binding contributed an effective permission |
| **Policy alignment** | Can reference bundles in role models while still enforcing resource/context conditions |

Bundles also introduce risks if poorly designed:

- **Privilege amplification:** adding `document:export` to a widely used bundle potentially gives every referencing role export access.
- **Overly broad bundles:** `all-document-operations` gives read-only duties share/delete permissions.
- **Overly complex nested bundles:** hard to see which permissions are inherited, risking cycles or unintended privileges.
- **Missing scope:** `document-reviewer@T1` gets treated as system-wide permission.
- **Stale caches:** the bundle changed, yet PDPs/PEPs still use permissions from an older version.
- **Rubber-stamp reviews:** reviewers see only the bundle name without seeing the full expanded permission set.

Thus, **a bundle is a permission governance tool, not an automatic security mechanism**. Always verify the effective permission set, ownership, scope, and proper enforcement policies.

## 4. Designing the Permission Catalog Before Creating Bundles

Quality bundles start with a stable **permission catalog**:

| Permission | Resource | Meaning | Sensitive? | Common conditions |
| --- | --- | --- | --- | --- |
| `document:read` | Document | Read permitted fields | Depends on classification | Same tenant; ACL if restricted |
| `document:comment:create` | Document | Add comment | Medium | Document in review state, readable |
| `document:update-content` | Document | Edit content | Medium/High | Owner, `draft`, right tenant |
| `document:export` | Document/export | Export data | High | `published`, permitted classification, MFA |
| `document:share` | Document/ACL | Grant permissions to others | High | Share management permission, target in scope |
| `document:delete` | Document | Delete or move to deleted state | High | Separate workflow/approval |

Before adding members to a bundle, know **which operations** a permission guards and **which operations it excludes**. Read does not automatically include export; updating content does not include modifying owner/tenant; sharing does not automatically grant modifying admin roles.

### Defining Bundle Types by Job Function

A clear naming pattern:

| Bundle | Suggested permissions | Excluded |
| --- | --- | --- |
| `document-read-basic` | `document:read` | Comment, update, export, share |
| `document-review-basic` | `document:read`, `document:comment:create` | Update, export, share |
| `document-edit-own` | `document:read`, `document:update-content` | Change owner/tenant, export |
| `document-export-approved` | `document:export` | Delete, share, change policy |
| `document-share-manager` | `document:share` | `user:grant-admin`, delete audits |

Not every bundle must contain `read`: for instance, `document-export-approved` may strictly express *eligibility to be evaluated for export*, while runtime policy still enforces data conditions. If export requires `read`, document that dependency explicitly in policy or require both permissions per agreed design.

## 5. Bundles and Tenant, Object, and Field Boundaries

**A bundle is a permission set; bindings/grants and policies determine enforcement scope.** An `editor` role with the `document-edit-own` bundle in tenant `T1` cannot edit documents in `T2`, even if permission names make no mention of tenants.

| Granularity | Example | Policy question |
| --- | --- | --- |
| **Global** | Platform configuration rights | Who can administer the entire system, and is independent approval required? |
| **Tenant** | `reviewer@T1` | Does subject still have an active membership in `T1`? |
| **Project/workspace** | Project `P8` only | Does the document actually belong to this project? |
| **Object** | Document `D42` only | Are owner/ACL or sharing relationships still valid? |
| **Field** | Edit `document.content` | Can `ownerId`, `classification`, or `tenantId` be modified? |
| **Context** | Requires MFA, `draft` state | Are access-time conditions satisfied? |

**Granting a bundle at the tenant level does not replace object-level authorization.** Even if `document:read` is a tenant-scoped permission, policy can still require that the document is not deleted, belongs to the same tenant, and that `restricted` documents have an explicit ACL plus MFA.

One design question to clarify is **whether bundles contain conditions or only permissions**. Both approaches work:

1. **Pure permission bundles:** bundles hold lists of actions; PDP/policies evaluate tenant, owner, state, and MFA.
2. **Constrained bundles:** bundles pair permissions with custom conditions/scopes.

This lesson favors **pure permission bundles** to separate permission packaging from ABAC/ACL evaluation. If a system chooses constrained bundles, it must define combination semantics across bundle, role, grant, and global policies—never letting a looser constraint bypass global guardrails.

## 6. End-to-End Example: Permission Bundles for a Document SaaS

Suppose the product has `Tenant T1/T2` and roles `viewer`, `reviewer`, `editor`, `data_exporter`. Documents have `id`, `tenantId`, `ownerId`, `status`, `classification`, `version`, and ACL.

### Business Policies

1. Every request requires an **active membership** of the subject in the current server-verified tenant.
2. The real resource must belong to the same tenant and not be deleted.
3. `internal` documents are readable when the subject has `document:read` in the tenant.
4. `restricted` documents are readable only if the subject has `document:read`, a read ACL for that exact object, **and** a valid MFA session.
5. `document:comment:create` requires read permission on the same object, and only when the document is in `review` state.
6. `document:update-content` is permitted only on `draft` documents owned by the subject.
7. `document:export` executes only on `internal`, `published` documents with valid MFA.
8. Undeclared actions, including `document:delete`, are **disallowed by default**.

### Role -> Bundle Matrix

| Assigned role in tenant | Bundle | Candidate permissions |
| --- | --- | --- |
| `viewer@T1` | `document-read-basic@v1` | Read |
| `reviewer@T1` | `document-review-basic@v2` | Read, comment |
| `editor@T1` | `document-edit-own@v1` | Read, update-content |
| `data_exporter@T1` | `document-export-approved@v1` and `document-read-basic@v1` | Read, export |

**"Candidate permissions" are not the final decision.** An editor in `T1` is still denied editing `D42` if owned by someone else. A data exporter without MFA is still blocked even though the role includes `document:export`.

### Requests to Distinguish

| Request | Bundle has permission? | Other conditions | Final result |
| --- | --- | --- | --- |
| Reviewer T1 reads internal doc in T1 | Has `read` | Same tenant, not deleted | `PERMIT` |
| Reviewer T1 comments on doc in `review` | Has `comment:create` | Has `read`, right tenant, state | `PERMIT` |
| Reviewer T1 edits `draft` doc | **Lacks** `update-content` | Even in same tenant | `DENY` |
| Editor T1 edits own draft doc | Has `update-content` | Owner/status/tenant valid | `PERMIT` |
| Editor T1 edits someone else's doc | Has `update-content` | Owner mismatch | `DENY` |
| Viewer T1 reads restricted doc without ACL | Has `read` | Missing ACL | `DENY` |
| Data exporter T1 exports published internal, MFA verified | Has `export` | Conditions satisfied | `PERMIT` |
| Data exporter T1 exports restricted | Has `export` | Policy forbids exporting restricted | `DENY` |
| Admin T1 tries viewing T2 doc via bundle | May have `read` in T1 | Resource in different tenant | `DENY` |
| Any role calls `document:delete` | Lacks matching permission | Action ungranted | `DENY` |
| Valid role, yet PIP times out loading membership | Cannot determine trusted rights | Evaluation error | Not executed; may return `INDETERMINATE` |

## 7. Bundle Data Structure and Versioning

A bundle should carry metadata for explainability and governance:

| Field | Purpose |
| --- | --- |
| `id`, `version` | Uniquely identify bundle contents |
| `purpose`, `owner` | Business rationale and accountable owner |
| `permissions` | Atomic actions included |
| `includes` | Other reused bundles, if nesting is allowed |
| `scopePolicy` | Assignable scope types: tenant/project/global |
| `riskLevel` | Signal for reviews, does not auto-grant access |
| `status` | Draft, approved, published, retired per workflow |
| `digest`, `reviewEvidence` | Links approved content to the published release |

Illustrative YAML **pseudocode** (not an engine-specific schema):

```yaml
bundles:
  - id: document-read-basic
    version: 1
    purpose: Read documents under the applicable policy
    scopePolicy: tenant
    status: published
    permissions:
      - document:read

  - id: document-review-basic
    version: 2
    purpose: Read and comment on review-stage documents
    scopePolicy: tenant
    status: published
    includes:
      - id: document-read-basic
        version: 1
    permissions:
      - document:comment:create

  - id: document-export-approved
    version: 1
    purpose: Export approved internal documents
    scopePolicy: tenant
    status: published
    permissions:
      - document:export

roles:
  - id: reviewer
    bundleRefs:
      - id: document-review-basic
        version: 2

bindings:
  - subjectId: u17
    roleId: reviewer
    tenantId: T1
    active: true
```

The `purpose` field only describes intent. Rules like "only comment in `review`" and "only export `published` `internal` docs" **must be enforced by the PDP/PEP**, never arising automatically from the `purpose` string.

### Distinguishing Version, Status, and Effectiveness

- **Draft:** under edit; PDPs must not use it automatically.
- **Approved:** content passed review, not necessarily deployed yet.
- **Published:** released artifact; confirm PDPs have loaded the exact version.
- **Effective:** the version actually in use by a PDP in an environment.
- **Retired:** no longer selectable for new grants/roles; old references need a migration plan.

Upgrading `document-review-basic@v2` to `v3` must undergo a **permission diff**. If `v3` adds `document:export`, every binding referencing `v3` potentially gains broader permissions. That is a security change, not a harmless description tweak.

## 8. Nested Bundles, Effective Permissions, and Conflicts

If bundles can reference other bundles:

```mermaid
flowchart BT
    Reader["document-read-basic v1: read"] --> Reviewer["document-review-basic v2: comment"]
    Reader --> Editor["document-edit-own v1: update-content"]
    Reader --> Exporter["document-export-workflow v1: export"]
```

In the diagram, an edge `Reader -> Reviewer` means `Reviewer` **includes** `Reader`'s permissions. Bundles can be expressed via set union:

```text
effectivePermissions(bundle) =
  directPermissions(bundle)
  UNION effectivePermissions(each included bundle)

effectivePermissions(subject, tenant) =
  UNION of valid bundles from active roles/grants
  in the EXACT tenant (and exact other supported scopes)
```

Union only builds the set of permissions **eligible for evaluation**. If the system supports explicit `DENY`, ABAC conditions, or ACLs, combine them per defined policy and algorithm; never simply `PERMIT` just because a permission is in the set.

### Four Common Pitfalls

1. **Cycles:** `bundle A -> B -> A` sends resolvers into infinite loops or fails evaluation.
2. **Unpinned versions:** `includes: latest` injects permissions outside the approved process.
3. **Missing bundles:** engine cannot find a dependency, yet code swallows the error and evaluates partial data.
4. **Privilege explosion:** widely used roles inherit a sensitive bundle after an unreviewed impact change.

Duplicate permissions across multiple bundles can be **deduplicated** when computing the effective set, yet audits should still know **which grant source** contributed each permission. Upon revoking one binding, a permission may still persist via another binding/ACL; never report that all access disappeared without checking.

## 9. TypeScript Example: Expanding Bundles with Version and Cycle Checks

The snippet below focuses on **packaging and expanding permissions**. Supported permission types are explicitly enumerated so unknown actions are never auto-granted; external data sources must still pass runtime schema checks.

```ts
const PERMISSIONS = [
  "document:read",
  "document:comment:create",
  "document:update-content",
  "document:export",
  "document:share",
] as const;

type Permission = (typeof PERMISSIONS)[number];
type BundleRef = { id: string; version: number };
type BundleDefinition = {
  ref: BundleRef;
  permissions: readonly Permission[];
  includes: readonly BundleRef[];
  status: "published" | "retired";
};

type BundleCatalog = ReadonlyMap<string, BundleDefinition>;

function bundleKey(ref: BundleRef): string {
  // ID/version must be validated in adapters before use as keys.
  return JSON.stringify([ref.id, ref.version]);
}

function expandBundle(
  root: BundleRef,
  catalog: BundleCatalog,
  visiting = new Set<string>(),
  memo = new Map<string, ReadonlySet<Permission>>(),
): ReadonlySet<Permission> {
  const key = bundleKey(root);
  const cached = memo.get(key);
  if (cached) return cached;
  if (visiting.has(key)) throw new Error("bundle-cycle");

  const bundle = catalog.get(key);
  if (!bundle || bundle.status !== "published") {
    throw new Error("bundle-version-unavailable");
  }
  if (bundleKey(bundle.ref) !== key) {
    throw new Error("bundle-identity-mismatch");
  }
  visiting.add(key);
  try {
    const expanded = new Set<Permission>();
    for (const permission of bundle.permissions) {
      // Runtime allowlist: store data does not automatically match TS types.
      if (!PERMISSIONS.includes(permission)) {
        throw new Error("unknown-permission");
      }
      expanded.add(permission);
    }
    for (const childRef of bundle.includes) {
      for (const permission of expandBundle(childRef, catalog, visiting, memo)) {
        expanded.add(permission);
      }
    }
    memo.set(key, expanded);
    return expanded;
  } finally {
    visiting.delete(key);
  }
}
```

This resolver intentionally **throws if a bundle is missing, unpublished, identity-mismatched, or cyclic**. The PEP must not catch that exception and return `ALLOW`. In large systems, validate the entire dependency graph prior to release and cache expansion results keyed by **verified immutable version** rather than expanding per request.

**Governance note:** a published bundle version should be immutable. If `v2` is mutated in-place in the store, `memo` may hold the old set while other PDPs load the new set. Use digests/versions and atomic activation.

## 10. Combining Bundles with Object-Level Authorization Decisions

Expanding bundles only determines **effective permissions from grants**. Making a decision requires verified subject, action, resource, and context.

```ts
type RoleBinding = {
  subjectId: string;
  tenantId: string;
  bundleRefs: readonly BundleRef[];
  active: boolean;
};

type DocumentResource = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "review" | "published" | "deleted";
  classification: "internal" | "restricted";
  readerAclIds: readonly string[];
};

type AuthorizationInput = {
  subjectId: string;
  activeTenantId: string;
  membershipActive: boolean;
  bindings: readonly RoleBinding[];
  action: string;
  document: DocumentResource;
  mfaVerified: boolean;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function evaluateDocumentAccess(
  input: AuthorizationInput,
  catalog: BundleCatalog,
): Decision {
  const deny = (reasonCode: string): Decision => ({ effect: "DENY", reasonCode });
  const d = input.document;

  // Tenant and membership come from authoritative sources, never the client.
  if (input.membershipActive !== true) return deny("inactive-membership");
  if (d.tenantId !== input.activeTenantId || d.status === "deleted") {
    return deny("tenant-or-resource-denied");
  }

  const permissions = new Set<Permission>();
  for (const binding of input.bindings) {
    if (!binding.active || binding.subjectId !== input.subjectId ||
        binding.tenantId !== input.activeTenantId) continue;
    for (const ref of binding.bundleRefs) {
      for (const permission of expandBundle(ref, catalog)) {
        permissions.add(permission);
      }
    }
  }

  if (!PERMISSIONS.some(p => p === input.action) ||
      !permissions.has(input.action as Permission)) {
    return deny("no-granted-permission");
  }

  const isRestricted = d.classification === "restricted";
  if (isRestricted &&
      (!d.readerAclIds.includes(input.subjectId) ||
       input.mfaVerified !== true)) {
    return deny("restricted-access-conditions");
  }
  if (d.classification !== "internal" && !isRestricted) {
    return deny("invalid-classification");
  }

  switch (input.action) {
    case "document:read":
      return { effect: "PERMIT", reasonCode: "read-allowed" };
    case "document:comment:create":
      if (permissions.has("document:read") && d.status === "review") {
        return { effect: "PERMIT", reasonCode: "review-comment-allowed" };
      }
      break;
    case "document:update-content":
      if (d.status === "draft" && d.ownerId === input.subjectId) {
        return { effect: "PERMIT", reasonCode: "own-draft-update-allowed" };
      }
      break;
    case "document:export":
      if (!isRestricted && d.status === "published" &&
          input.mfaVerified === true) {
        return { effect: "PERMIT", reasonCode: "approved-export-allowed" };
      }
      break;
  }
  return deny("policy-conditions-not-met");
}
```

### Intentional Limitations of the Example

- Input records must be **type-validated by adapters at runtime**. Malformed inputs like `status="something"`, wrong tenant, `mfaVerified="true"`, or unloadable roles/grants **must never yield `PERMIT`**.
- The illustrative model uses `DENY` for evaluated rejections and explicit `PERMIT` branches. When catalog/PIP fails, the function may **throw** so the PEP treats it as an evaluation failure (or `INDETERMINATE` in engines supporting it), rather than conflating it with `DENY` for missing permissions.
- `RoleBinding` holds bundles directly to keep the code easy to follow. In a more standard RBAC system, bindings point to `roleId`, and role definitions point to bundles. Expansion must then go through **published roles at exact version/scope**.
- Conditions are illustrative and handle only the four actions listed. `document:share` exists in the catalog yet **has no permit branch**, because it is a sensitive operation requiring a dedicated policy.
- If **explicit deny** rules or global constraints like suspended-account blocks exist, apply them per combining policy before any final decision. Holding a permission in the set must never override those guardrails.

## 11. Server-Side PEP: Never Grant Access When Bundle/PIP Fails

The enforcement point (**PEP**) must invoke evaluation logic with data loaded from trusted sources and execute the operation only upon receiving a valid final decision.

```ts
async function readDocument(request: Request, documentId: string) {
  const session = await requireValidSession(request); // Authentication.
  const tenantId = await resolveVerifiedTenant(session, request);

  let decision: Decision;
  let document: DocumentResource;
  try {
    // Adapters must validate schema, scope, and data version.
    const data = await loadAuthorizationData({
      userId: session.userId,
      tenantId,
      documentId,
    });
    document = data.document;
    decision = evaluateDocumentAccess({
      subjectId: session.userId,
      activeTenantId: tenantId,
      membershipActive: data.membership.active,
      bindings: data.bindings,
      action: "document:read",
      document,
      mfaVerified: await getVerifiedMfaState(session),
    }, data.publishedBundleCatalog);
  } catch (error) {
    await recordEvaluationFailureBestEffort({
      event: "authorization.bundle_evaluation_failed",
      resourceId: documentId,
      action: "document:read",
    });
    throw new ServiceUnavailableError();
  }

  if (decision.effect !== "PERMIT") throw new ForbiddenError();

  await auditAuthorizationDecision({
    subjectId: session.userId,
    tenantId,
    resourceId: documentId,
    action: "document:read",
    effect: decision.effect,
    reasonCode: decision.reasonCode,
  });

  // Do not re-read by bare ID if data could change tenant or state.
  return readAuthorizedDocumentView({ documentId: document.id, tenantId });
}
```

**This is TypeScript pseudocode of hypothetical components**, not a specific library API. In real implementations, handle missing `document`, validate schemas in adapters, preserve policy equivalence on re-reads, enforce projection/field-level controls, and distinguish operational failures from missing permissions in audits. If auditing is a mandatory obligation for the action, audit writes must carry appropriate consistency guarantees.

In particular, **catalog errors, nonexistent bundle references, unloadable policy versions, PIP timeouts, or corrupted caches must never turn into `PERMIT`**. Preserve **default deny/fail-closed** while categorizing errors for operations and auditing.

## 12. Changing a Bundle Can Expand Permissions at Scale

Suppose `document-review-basic@v2` contains `document:read` and `document:comment:create`. Product proposes adding `document:export` in `v3`.

| Review point | Mandatory question |
| --- | --- |
| **Impact** | Which roles, tenants, groups, and subjects will receive `export`? |
| **Need** | Do reviewers truly need export, or only a separate group? |
| **Data risk** | Could export copy data outside the system? |
| **Context conditions** | Are MFA, classification, or time limits required? |
| **SoD** | Does the new bundle combine with other rights to create duty conflicts? |
| **Testing** | Are there unintended `DENY -> PERMIT` transitions? |
| **Approval** | Have business owners and security reviewers seen the exact diff? |
| **Release** | Which versions will PDPs load and activate, and how is rollback handled? |

**A better design in many cases:** keep `document-review-basic` narrow and create a dedicated `document-export-approved` bundle assigned only to the group needing exports. This follows **least privilege**, avoiding granting export rights to all reviewers.

### Two Common Versioning Strategies

1. **Pinned version:** roles reference `bundle@v2`; adopting `v3` requires changing the reference through review, testing, and release.
2. **Moving alias:** roles reference `current`; pointing the alias to `v3` affects every role using it, requiring controls equivalent to a policy/grant change.

Pinned versions are generally easier to trace for sensitive bundles. If using aliases, **do not treat changing an alias as a harmless config edit**. Log the exact active versions across every PDP.

### Recommended Governance Workflow

```mermaid
flowchart TD
    A["Propose new bundle / permission"] --> B["Create revision without altering running version"]
    B --> C["Validate permission catalog and dependency graph"]
    C --> D["Compute effective permission diff across roles, bindings, tenants"]
    D --> E["Test authorization: PERMIT, DENY, PIP/PDP errors"]
    E --> F{"Owner / security review approved?"}
    F -->|No| B
    F -->|Yes| G["Package immutable artifact"]
    G --> H["Controlled release/update of role references"]
    H --> I["Verify PDPs use exact version"]
    I --> J["Audit, monitoring, and rollback plan"]
```

The PAP (Policy Administration Point) or equivalent process handles authoring, approving, and publishing; the PDP (Policy Decision Point) evaluates access under effective policies; the PIP provides memberships, resource/ACL/context; and the server-side PEP strictly enforces outcomes.

## 13. Bundle Revocation, Effective Permissions, and Caching

A user might receive `document:read` through multiple paths:

```text
u17
  -> reviewer@T1 -> document-review-basic@v2 -> document:read
  -> viewer@T1   -> document-read-basic@v1  -> document:read
  -> Direct ACL on D42                      -> read access on D42 (if policy supports)
```

When `reviewer@T1` is revoked, the user may **still retain read access** via `viewer@T1` or the ACL. Therefore, distinguish:

- **Revoke binding:** remove one permission/grant source.
- **Revoke bundle from role:** change role definition, potentially affecting many subjects.
- **Retire bundle version:** prevent new references or publications per governance policy; does not automatically purge cached versions.
- **Effective permission check:** determine whether the user retains the permission via another path.
- **Actual authorization check:** evaluate on real object/context whether the PEP still returns `PERMIT`.

Revoke at the **authoritative source**, including group/IdP sources if bindings arrive via sync. Deleting only a local service copy lets the next sync cycle restore the grant.

### Caching and Freshness

| Cache type | Suggested key | Risk |
| --- | --- | --- |
| Bundle expansion | Bundle ID + immutable version/digest | In-place content mutation causes version drift |
| Role -> bundle mapping | Role ID + version + tenant/scope if customized | Role changes yet stale mapping persists |
| Subject binding | Subject ID + tenant + source/version | Revoked role still honored |
| Decision cache | Subject + action + resource + tenant + context/policy version | Stale `PERMIT`, misusing MFA or scope |

For sensitive actions (`export`, `share`, `manage-policy`), cache TTLs and revocation requirements may be tighter than for ordinary reads. Never reuse a cached `PERMIT` from tenant `T1` to grant access in `T2`, or reuse MFA verified in a prior session for a new session.

## 14. SoD, Sensitive Permissions, and Bundle Composition Limits

**Separation of Duties (SoD)** avoids permission combinations that let one person execute steps meant for independent verification.

| Permission combination | Risk | Control |
| --- | --- | --- |
| `invoice:create` + `invoice:approve` | Create and self-approve invoices | Separate roles/bundles or ban self-approval of own objects |
| `user:grant-role` + `policy:publish` | Self-elevate and alter policy | Independent reviewers, scope limits |
| `document:read-restricted` + `document:export` | Increases confidential data exfiltration risk | Do not auto-permit exporting restricted; MFA and dedicated actions |
| `audit:delete` + broad admin rights | Covering tracks | Restrict audit deletion, segregate privileges |

Composing bundles can create SoD conflicts **even when each individual bundle is valid**. Analyze the effective permission set across all bundles assigned to the same subject, including groups and inheritance. When exceptions are needed, enforce time limits, approvers, object limits, and logging.

When policies require **dynamic SoD**, such as preventing authors from approving their own documents, splitting bundles alone is insufficient: the PDP also needs `resource.createdBy` or equivalent relationships checked per request.

## 15. Auditing and Decision Explainability

A `DENY` or `PERMIT` decision is far more useful when traceable:

1. Which binding/role gave the subject the permission, and in which tenant?
2. Which bundle ID and version contributed the permission, directly or via includes?
3. Which policy ID/version evaluated the resource/context?
4. Why was the action permitted or blocked?
5. Were there bundle/PIP load errors or stale cache issues?

Illustrative internal audit event:

```json
{
  "event": "authorization.decision",
  "subjectId": "u17",
  "tenantId": "T1",
  "action": "document:comment:create",
  "resourceId": "D42",
  "effect": "PERMIT",
  "roleId": "reviewer",
  "bundleId": "document-review-basic",
  "bundleVersion": 2,
  "policyId": "document-access",
  "policyVersion": "v5",
  "reasonCode": "review-comment-allowed"
}
```

In systems with multiple grant sources, logs may need a list of permission sources or audit reference IDs, yet not every sensitive detail should be copied into logs. **Do not log tokens, MFA secrets, document content, or full ACLs** unnecessarily. Protect audit log read access by tenant and operational role.

Distinguish **bundle changed**, **role rebinding**, **grant revoked**, **policy published**, and **runtime decision** events. A "binding revoked" log does not prove an action is blocked if another permission path still exists.

## 16. Permission Bundle Test Suite

Test both bundle structure and real PEP behavior:

| Test case | Scenario | Expected |
| --- | --- | --- |
| B1 | Bundle `document-review-basic@v2` includes `document-read-basic@v1` | Effective permissions contain read + comment |
| B2 | Bundle includes same permission via multiple branches | Deduplicate permission while keeping provenance |
| B3 | Bundle A includes B, B includes A | Validation/resolver detects cycle, refuses invalid load |
| B4 | Bundle references nonexistent version | Clear error, no permission auto-granted |
| B5 | Unpublished draft bundle is referenced | Not used for authorization evaluation |
| B6 | Bundle contains permission absent from catalog | Validation blocks |
| B7 | Reviewer T1 calls `document:update-content` | `DENY`: lacks permission |
| B8 | Editor T1 edits draft document they own | `PERMIT` if other policies hold |
| B9 | Editor T1 edits someone else's draft | `DENY` despite editor bundle |
| B10 | User has role in T1, document belongs to T2 | `DENY`, no T2 resource leak |
| B11 | Viewer reads restricted doc without ACL/MFA | `DENY` despite bundle containing `read` |
| B12 | Exporter exports published internal doc with MFA | `PERMIT` when scope/conditions hold |
| B13 | Exporter exports restricted doc | `DENY`, no side effects |
| B14 | New action `document:delete` not yet handled by policy | Default deny |
| B15 | PIP fails to load membership | Not executed; evaluation error/`INDETERMINATE` |
| B16 | `document:export` added to bundle v3 | `DENY -> PERMIT` permission diff evaluated/approved |
| B17 | Reviewer binding removed while viewer binding remains | Read remains active; comment revoked unless another grant exists |
| B18 | T1 permission cache passed into T2 request | No cross-tenant access granted |
| B19 | Grant revoked while stale token/cache retains permission | Expires within approved consistency window |
| B20 | Update API only allows editing content, payload includes `ownerId` | Field-level check blocks mass assignment |
| B21 | Batch/export or background job uses bundle | Each resource and time-of-use permission checked |
| B22 | Bundle version changes mid-evaluation in PDP | Each decision uses consistent snapshot/version |

### Key Invariants

```text
Permission absent from subject/scope's effective set
  => No PERMIT from that permission.

Permission present in a bundle
  DOES NOT mean PERMIT on every resource/context.

If resource belongs to tenant T2 and subject only has rights in T1
  => Action is not executed on T2 resource.

If loading bundle or mandatory membership fails
  => Do not fall back to PERMIT.

After changing bundle/role or revoking a grant
  => Re-verify effective permissions and PEP outcomes.
```

For write endpoints, tests must re-read the DB to verify rejected requests **created no side effects**. For lists, search, signed download URLs, or exports, verify no unauthorized data/metadata is returned, not just HTTP status codes.

## 17. Exercise: Designing Bundles for Multi-Tenant Invoice Management

A SaaS has two tenants `A` and `B`, with actions:

```text
invoice:read
invoice:create
invoice:update-own-draft
invoice:approve
invoice:export
invoice:manage-sharing
```

Users may be `employee`, `finance_approver`, `finance_auditor`, or `tenant_admin`. Invoices have `tenantId`, `createdBy`, `status`, `amountMinorUnits`, and `version`. Business rules: approvers only approve `pending` invoices in the same tenant, not created by themselves, within monetary limits, and with MFA; auditors only view and export permitted summary data; tenant admins cannot cross tenant boundaries.

**Tasks:**

1. Propose 4–6 small bundles with IDs and versions, specifying included and excluded permissions.
2. Design role -> bundle mappings; a subject may hold multiple roles in a tenant, yet SoD must be enforced.
3. Explain why `invoice:approve` permission alone is insufficient: owner, status, limits, tenant, and MFA must be verified.
4. Describe how to handle `finance_approver@A` when a user switches to a read-only duty in tenant `B`.
5. Suppose `invoice:export` is added to a widely shared bundle: build an impact diff table for affected roles/bindings and propose how to limit privilege expansion.
6. Propose a versioning, review, approval, rollout, cache invalidation, and rollback workflow.
7. Write at least ten tests covering bundle include cycles, unknown permissions, wrong-tenant grants, cross-tenant resources, missing MFA, revoked permissions, and PDP/PIP timeouts.

**Reference hint:** avoid creating a `finance-everything` bundle if the duty only needs invoice approval. `invoice:approve` needs `invoice.createdBy != subject.id` and write-time data checks; `invoice:export` should be a separate conditional permission. Roles in tenant A do not grant rights in B. Revoking one bundle does not automatically strip a permission if the subject holds another grant path.

## 18. Permission Bundle Design and Operations Checklist

- [ ] Is there a permission catalog with clear actions and resources, unambiguous from HTTP methods?
- [ ] Do bundles have documented purpose, owner, version, supported scope, and complete permission lists?
- [ ] Are sensitive permissions (`export`, `share`, `delete`, `grant-role`) kept out of common bundles by default?
- [ ] Are include graphs free of cycles, unknown permissions, and nonexistent versions?
- [ ] Do roles/bindings carry accurate tenant or scope boundaries, never treating tenant scope as global?
- [ ] Can effective permissions be traced back to the exact binding, role, bundle, and version?
- [ ] Are ABAC, ACL/ownership, status, MFA, and field-level conditions checked **on the server**?
- [ ] Do non-`PERMIT` decisions or PIP/PDP/catalog errors prevent execution?
- [ ] Are bundle changes diffed across **all affected roles and bindings**, with risk-appropriate approvals?
- [ ] Are approved versions immutable, with a mechanism for PDPs to know which version is effective?
- [ ] Do caches include tenant, resource, context, and version keys, with a revocation strategy?
- [ ] When removing a grant, is revocation verified against **effective permissions**, not just one record?
- [ ] Are bundle combinations checked for SoD conflicts and over-privileging?
- [ ] Are object APIs, lists, exports, field updates, background jobs, and data-source failures tested?
- [ ] Do audits distinguish bundle changes, grant assignments/revocations, and authorization request decisions?

## 19. Key Takeaways

**A permission bundle is a packaging unit for permissions**, making RBAC easier to reuse, govern, and review. Yet a bundle **is not itself an authorization decision**: roles and bindings indicate which permissions a subject may exercise within a scope; the PDP must further evaluate **action, specific resource, tenant, and context**; and the PEP executes only on a valid final `PERMIT`. Good bundle design prioritizes **least privilege**, keeps sensitive permissions separate, tracks dependencies/versions explicitly, analyzes change impact, verifies revocation, and tests both denials and system failures.
