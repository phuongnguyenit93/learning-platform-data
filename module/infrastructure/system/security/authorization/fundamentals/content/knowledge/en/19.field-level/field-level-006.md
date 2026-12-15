# Request field filtering — Server-side permission filtering for input fields

> **Chapter:** Field-level  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Focus:** Protecting every property submitted in data-creation/update requests; allowing only fields matching **subject – action – resource – context**, even when field names exist in the database and the caller is logged in.

An employee is allowed to change their display name via an API:

~~~http
PATCH /api/tenants/t1/profiles/p17
Content-Type: application/json

{"displayName":"An Nguyen"}
~~~

If the backend takes JSON and writes all properties to the entity:

~~~ts
// UNSAFE: the caller decides which columns are modified.
await profileRepository.update(request.params.id, request.body);
~~~

the user can try:

~~~json
{
  "displayName": "An Nguyen",
  "role": "tenant_admin",
  "tenantId": "t2",
  "isAdmin": true,
  "emailVerified": true
}
~~~

If the ORM accepts these properties, a profile edit request becomes a path for **self-escalation of privileges, modifying tenant scope, or spoofing verification status**. Checking that the user has `profile.updateSelf` permission is necessary but **insufficient**: policy must also restrict **the specific fields editable**, based on the real object and context.

**Request field filtering** is the process of identifying, validating, and restricting which input fields may be processed. It works alongside **input validation, field-level authorization, object-level authorization, tenant isolation, and write guards**. This lesson sits within the module covering RBAC/ABAC authorization, server-side enforcement, policy management, auditing, and access-control vulnerability testing.

After this lesson, learners will be able to:

- Distinguish endpoint permissions from per-property write permissions.
- Understand **mass assignment**, **overposting**, and **Broken Object Property Level Authorization (BOPLA)**.
- Choose **strict allowlist** strategies, reject/strip behavior, and explicit DTO mapping.
- Handle disallowed fields in nested objects, arrays, JSON Patch, JSON Merge Patch, GraphQL, and gRPC.
- Distinguish omitted fields, `null`, empty strings, `false`, and default values.
- Build TypeScript examples and SQL with owner/tenant/version conditions; write anti-bypass tests.
- Separate input field write permissions from output field read permissions.

## 1. Where does field filtering sit in the request lifecycle?

An update request has multiple dimensions:

~~~text
subject: u17
action: profile.updateSelf
resource: profile p17 in tenant t1, userId u17
context: active t1 membership, active profile
requestedFields: displayName, role
~~~

Policy may **PERMIT** the rename action on this object while **DENYING** the `role` field. Never treat an entire `PATCH` as a single blanket write permission.

Logical formula:

~~~text
MAY_APPLY(request) =
  authenticated(subject)
  AND canPerformAction(subject, action)
  AND canAccessObject(subject, action, resource, tenant)
  AND allRequestedFieldsAllowed(subject, action, resource, context)
  AND allValuesMeetSchemaAndBusinessInvariants
~~~

Only afterward can changes be applied with appropriate DB guards.

| Layer | Question | Check |
|---|---|---|
| Authentication | Who is calling? | Subject is authenticated |
| Function-level | Which action permission? | `profile.updateSelf` |
| Object-level | May edit this profile? | `profile.userId=subject.id`, right tenant |
| Field-level | Which fields may be edited? | `displayName`/`timezone`, not `role` |
| Validation | Are values valid? | Length, type, enum, structure |
| Data-layer guard | Do permissions still hold at write time? | Membership, resource state, version |

Checks **complement one another**; missing one layer can suffice to create a vulnerability.

## 2. Mass assignment, overposting, and BOPLA

**Mass assignment** is automatically assigning properties from a payload into a model/ORM without explicitly restricting which fields the client is allowed to write.

**Overposting** emphasizes the client sending extra properties outside the API's intended purpose, such as sending `isAdmin` alongside `displayName`.

**BOPLA (Broken Object Property Level Authorization)** is an authorization flaw at the **property level**. It covers both allowing unauthorized property edits and **returning sensitive fields** the user lacks permission to read.

~~~ts
// Wrong: applies all client data, including internal properties.
Object.assign(existingProfile, request.body);
await repository.save(existingProfile);
~~~

An application using UUIDs for profiles, hiding the "Change role" button, or having login middleware **can still suffer from BOPLA** if field updates bypass an allowlist.

### Field categories

| Property type | Example | Handling |
|---|---|---|
| User-editable | `displayName`, `timezone` | Granted via profile update action |
| Role-restricted | `departmentId`, `managerId` | Separate action, appropriate role and tenant |
| Workflow-derived | `approvedAt`, `approvedBy` | Server writes upon valid approval |
| Security-critical | `role`, `isAdmin`, `tenantId` | Not accepted via profile PATCH |
| Server-managed | `id`, `createdAt`, `version` | Managed by server/DB |
| Derived | `totalAmount`, `riskScore` | Computed by system from trusted sources |
| Readonly | `lastLoginAt` | Readable, not writable |
| Write-only input | `currentPassword` | Used solely for verification; never returned |

**A field existing in the entity does not create permission to update that field.** One database schema serves many workflows; an input schema must serve **one specific action**.

## 3. First rule: separate schema/DTO per action

A secure API does not directly accept an entity containing every property; instead, it uses constrained **request DTOs**:

~~~text
profile.updateSelf:
  displayName
  timezone

profile.updateManaged:
  displayName
  timezone
  departmentId

tenant.membership.changeRole:
  targetRole, via dedicated command and role-grant policy

document.updateDraft:
  title
  content
  only while draft, unlocked, and matching owner

document.approve:
  confirmation/note if permitted;
  status and approvedAt/approvedBy set by server
~~~

If a client sends `role` in `profile.updateSelf`, whether `"editor"` matches the enum does not matter: that field **does not belong to the authorized action**.

### Allowlist based on effective permissions

~~~text
allowedFields(subject, action, resource, context)
~~~

The permitted set can depend on:

- Subject's permissions/roles within **the exact tenant**.
- Resource type and owner/project relationship.
- Status such as draft/locked/approved.
- Classification or data protection level.
- Policy version and separation of duties.
- Fields that are server-managed or admin-only.

A static allowlist is a good starting point. For sensitive fields, **per-action dedicated permissions** are typically clearer and safer than a list that expands automatically by role.

## 4. Should unauthorized fields be rejected or stripped?

Two handling approaches:

| Approach | Behavior | Advantages | Caveats |
|---|---|---|---|
| **Reject** | Return error, write no fields | Transparent, easy to detect overposting | Requires coordinating API/client versions |
| **Strip** | Drop disallowed fields, write only allowlisted ones | Can preserve compatibility for some APIs | Client may think the operation succeeded |

For `role`, `tenantId`, `approvedBy`, `amountMinor`, or other security fields, **rejecting the request** is usually the simplest and most auditable contract.

If intentionally designing for stripping, you must:

1. Strip **before any mapper, ORM, or side effect**.
2. Ensure dropped fields are never used to compute business decisions.
3. Define how the response indicates which fields were ignored.
4. Never turn a request containing solely unauthorized fields into an ambiguous "update succeeded."
5. Track audits/metrics to detect repeated attempts on sensitive fields.

**Note:** An unknown field is not necessarily an attack, yet fields outside the action contract **must never enter persistence**.

## 5. Input validation differs from field authorization

Three scenarios:

~~~json
{"displayName":42}
~~~

Permitted field name, wrong value type.

~~~json
{"role":"tenant_admin"}
~~~

Name and value may be valid against the entity schema, yet **cannot be written in action `profile.updateSelf`**.

~~~json
{"displayName":"An"}
~~~

Valid field and valid value; still must check whether the subject has permission on **that specific profile**.

Therefore:

- **Validation:** checks type, format, length, enum, structure, and business invariants.
- **Field filtering/authorization:** checks whether the field belongs to the writable set for the action/context.
- **Object authorization:** checks exact resource, tenant, owner, and relationship.
- **Enforcement:** writes only checked fields, never from the raw body.

Never use a broad JSON schema with `additionalProperties: true` and assume safety simply because all values parse.

## 6. The client is not an authoritative source

A client may declare:

~~~json
{
  "userId":"u17",
  "tenantId":"t1",
  "role":"admin",
  "ownerId":"u17",
  "status":"active"
}
~~~

This information is **request data**, not proof that the caller is an admin or the resource owner.

Trusted sources:

| Fact | Trusted source |
|---|---|
| Subject ID | Authentication middleware |
| Role/membership | Verified database or membership service |
| Resource's tenant | Real record from DB |
| Owner/status/locked | Resolved resource data |
| Business action | Determined server-side by route/service |
| Policy/allowed fields | Server-side PAP/PDP/registry |
| Approval timestamp | Server clock |
| Approver | Authenticated and authorized subject |

Even when the client passes `tenantId=t1` in the URL, the server must still verify **the resource truly belongs to t1** and the actor's role is active in t1. Field filtering **does not replace tenant isolation**.

## 7. Implementation flow across PEP/PDP/PIP/PAP

~~~mermaid
flowchart TD
    A[Client sends PATCH with field list] --> B[Authentication identifies subject]
    B --> C[PEP identifies action and resource ID]
    C --> D[PIP loads resource membership tenant status]
    E[PAP manages policy/version and field rules] --> F[PDP evaluates permission]
    D --> F
    F --> G{Final PERMIT?}
    G -- No --> H[Block, do not write]
    G -- Yes --> I[Validate schema and field allowlist]
    I --> J{All fields valid?}
    J -- No --> K[Reject/strip per contract]
    J -- Yes --> L[Map explicit DTO]
    K --> M{Valid part remains?}
    M -- No --> H
    M -- Yes --> L
    L --> N[Guarded update or transaction]
    N --> O[Audit decision and outcome]
    H --> O
~~~

The flow may parse the schema before calling the PDP to avoid expensive lookups; exact ordering depends on the application. Never **execute side effects before all mandatory conditions pass**.

An `ALLOW` for an action must never be used to apply **fields outside the checked list**. For multi-step workflows, define permission checks on **every step that actually modifies data**.

## 8. TypeScript: strict DTO and explicit field mapping

Illustrative example for `profile.updateSelf`, accepting only `displayName` and `timezone`:

~~~ts
type ProfilePatch = {
  displayName?: string;
  timezone?: "UTC" | "Asia/Ho_Chi_Minh" | "Asia/Singapore";
};

type ParseResult =
  | { ok: true; value: ProfilePatch }
  | { ok: false; reason: string };

const allowedFields = new Set(["displayName", "timezone"]);

function isPlainObject(value: unknown): value is Record<string, unknown> {
  if (typeof value !== "object" || value === null ||
      Array.isArray(value)) return false;
  const prototype = Object.getPrototypeOf(value);
  return prototype === Object.prototype || prototype === null;
}

function parseProfilePatch(input: unknown): ParseResult {
  if (!isPlainObject(input)) {
    return { ok: false, reason: "INVALID_OBJECT" };
  }

  const keys = Object.keys(input);
  if (keys.length === 0) {
    return { ok: false, reason: "EMPTY_PATCH" };
  }
  for (const key of keys) {
    if (!allowedFields.has(key)) {
      return { ok: false, reason: "FIELD_NOT_ALLOWED" };
    }
  }

  // Build new DTO field-by-field; never spread input.
  const changes: ProfilePatch = {};

  if (Object.prototype.hasOwnProperty.call(input, "displayName")) {
    const v = input.displayName;
    if (typeof v !== "string" || v.trim().length === 0 ||
        v.length > 120) {
      return { ok: false, reason: "INVALID_DISPLAY_NAME" };
    }
    changes.displayName = v.trim();
  }

  if (Object.prototype.hasOwnProperty.call(input, "timezone")) {
    const v = input.timezone;
    if (v !== "UTC" &&
        v !== "Asia/Ho_Chi_Minh" &&
        v !== "Asia/Singapore") {
      return { ok: false, reason: "INVALID_TIMEZONE" };
    }
    changes.timezone = v;
  }

  return { ok: true, value: changes };
}
~~~

Results:

~~~text
{"displayName":"An"}                       -> ACCEPT
{"timezone":"UTC"}                       -> ACCEPT
{"displayName":"An","role":"admin"}       -> REJECT
{"tenantId":"t2"}                        -> REJECT
{"displayName":null}                     -> REJECT
{"displayName":""}                       -> REJECT
{}                                       -> REJECT
~~~

Key points:

- Never accept every key present on the entity.
- Fields like `role`, `__proto__`, or `constructor` are not in the allowlist and are rejected.
- Never use raw input after parsing.
- Check **key existence**, not merely truthy values.
- Runtime validation remains necessary despite TypeScript types.
- Other actions must have their own parsers/DTOs and policies.

With libraries like Zod, Joi, JSON Schema, or class-validator, configure strict/whitelist modes explicitly rather than assuming every tool blocks unknown fields identically.

## 9. Endpoint: check action, object, tenant, then write DTO

~~~ts
async function updateOwnProfile(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return http(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const profileId = parseProfileId(request.params.profileId);
  if (!tenantId || !profileId) return http(400);

  const parsed = parseProfilePatch(request.body);
  if (!parsed.ok) return http(400, { code: parsed.reason });

  const [profile, membership] = await Promise.all([
    profiles.findByIdAndTenant(profileId, tenantId),
    memberships.findActive(actor.id, tenantId)
  ]);
  if (!profile || !membership) return http(404);

  const decision = await pdp.decide({
    subject: actor,
    action: "profile.updateSelf",
    resource: profile,
    membership,
    context: { tenantId }
  });
  if (decision.effect !== "PERMIT") return http(403);

  // Pass only the validated DTO, never request.body.
  const updated = await profiles.updateOwnWithGuard({
    actorId: actor.id,
    tenantId,
    profileId,
    expectedVersion: profile.version,
    changes: parsed.value
  });

  return updated ? http(204) : http(409);
}
~~~

This is architectural pseudocode. `http`, `Request`, `pdp`, and repositories are not concrete APIs. Production needs defined validation/transactions, PIP/PDP error handling, policy obligations, and audit durability.

**Some systems validate schemas before resolving resources; others check permissions before returning field errors.** Choose an ordering that avoids leaking data, and **never write fields from the request before checking permissions**.

## 10. SQL guarded update modifies only approved columns

Suppose the `profiles` table has:

~~~text
id, user_id, tenant_id, display_name, timezone,
role, status, created_at, updated_at, version
~~~

Action `profile.updateSelf` must never update `role`, `tenant_id`, or `status`.

~~~sql
-- $1 profileId, $2 tenantId, $3 authenticated actorId
-- $4 hasDisplayName, $5 validatedDisplayName
-- $6 hasTimezone, $7 validatedTimezone
-- $8 expectedVersion
UPDATE profiles AS p
SET display_name =
      CASE WHEN $4 THEN $5 ELSE p.display_name END,
    timezone =
      CASE WHEN $6 THEN $7 ELSE p.timezone END,
    updated_at = CURRENT_TIMESTAMP,
    version = p.version + 1
WHERE p.id = $1
  AND p.tenant_id = $2
  AND p.user_id = $3
  AND p.status = 'active'
  AND p.version = $8
  AND EXISTS (
    SELECT 1
    FROM memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.user_id = $3
      AND m.tenant_id = p.tenant_id
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
RETURNING p.id, p.version;
~~~

The `hasDisplayName` and `hasTimezone` flags must be **server-generated from the DTO**; clients must never supply those flags to drive SQL. Query builders can construct clauses from validated fields, yet column names must come from a static mapping rather than concatenating arbitrary `Object.keys(request.body)` strings.

This pattern protects:

1. Only `display_name`/`timezone` columns are written; security fields are absent from `SET`.
2. Correct profile, tenant, and actor.
3. Active membership and non-suspended subject.
4. Record version must match to detect concurrent edits.
5. Empty `RETURNING` means no update succeeded.

If the product prefers not bumping `version` when values do not actually change, check for no-ops per contract. For instant permission revocation or concurrent transactions, appropriate isolation/locking/versioning must be designed additionally.

## 11. Distinguishing absent, null, empty, and false

A PATCH request can carry these states:

| Request | Semantics to define |
|---|---|
| `{}` | No fields requested |
| `{"displayName":null}` | Intended to set null/clear field, or invalid? |
| `{"displayName":""}` | Intended to set empty string |
| `{"enabled":false}` | Intended to set boolean `false` |
| `{"quota":0}` | Intended to set number `0` |

Do not write:

~~~ts
// WRONG: false or 0 gets skipped too.
if (request.body.enabled) {
  entity.enabled = request.body.enabled;
}
~~~

Check **key presence** and **valid value** separately. `null` does not automatically mean "skip"; semantics must match request type and field.

- **PATCH** is a partial update per patch format.
- **PUT** typically carries representation replacement semantics per resource contract.

Whether using PUT or PATCH, per-field write permissions must still be checked. A PUT does not automatically let a client change `tenantId`, `createdAt`, or `role`.

## 12. Nested objects: filter paths all the way to the leaf field

Example:

~~~json
{
  "profile": {
    "displayName": "An",
    "preferences": {
      "timezone": "Asia/Ho_Chi_Minh",
      "notifications": true,
      "isAdmin": true
    }
  },
  "security": {
    "mfaEnabled": false
  }
}
~~~

Allowing only the top-level key `profile` is **insufficient** if the server freely merges the entire child object. Allowlists must follow semantic paths:

~~~text
ALLOW:
  profile.displayName
  profile.preferences.timezone
  profile.preferences.notifications

DENY:
  profile.preferences.isAdmin
  security.mfaEnabled
  profile.role
~~~

Validators must inspect **recursively**. Avoid `preferences: Record<string, any>` or `additionalProperties: true` accepting arbitrary attributes when the user may edit only a subset.

### Arrays and maps

~~~json
{
  "members": [
    {"userId":"u17","role":"viewer"},
    {"userId":"u18","role":"admin"}
  ]
}
~~~

An allowed `members` field does not mean the actor may edit the role of **every element in the array**. Check action, target user/tenant, assignable roles, SoD, and each element's state—or separate out a dedicated role-change API.

For client-keyed maps, check canonical paths and prevent dynamic keys from bypassing field-path allowlists.

## 13. JSON Patch: check op, path, and from

With `application/json-patch+json`:

~~~json
[
  {"op":"replace","path":"/displayName","value":"An"}
]
~~~

may be accepted under `profile.updateSelf`. However:

~~~json
[
  {"op":"replace","path":"/role","value":"admin"},
  {"op":"remove","path":"/security/mfaEnabled"}
]
~~~

must be blocked.

An easily verifiable policy permits only:

- Operation `replace`.
- Exact path `/displayName` or `/timezone`.
- Value valid under the corresponding schema.
- No ambiguous duplicate paths if unsupported by the contract.
- Atomic application or rollback if any operation is invalid.

If supporting `move`/`copy`, evaluate **both source `from` and destination `path`**. Copying from a secret field into a public field can leak data even when the destination is a valid field.

**Canonicalization:** JSON Pointer supports escapes `~0` for `~` and `~1` for `/`. Never compare unnormalized path text and let a library apply different semantics. Parse paths properly, decode accurately, and check every segment and resource state.

For array indexes, verify the actual element at the index and prevent reordering from causing policy to apply to the wrong object.

## 14. JSON Merge Patch: null can be a delete command

Example `application/merge-patch+json`:

~~~json
{
  "displayName": "An",
  "security": {
    "recoveryEmail": null
  }
}
~~~

In JSON Merge Patch, `null` usually expresses a request to **remove a member** from an object, not merely set a null value. If the server runs a generic recursive merge onto a security entity, a client can delete disallowed properties.

You must:

1. Clearly define the patch format and deletion semantics.
2. Check every path after interpreting the merge.
3. Distinguish **set** permission from **remove** permission if they differ.
4. Check business invariants after computing the prospective state.
5. Apply only to DTOs/entities covering the exact field set, never arbitrarily merging raw objects.
6. Never treat `null` as "do not update" unless the contract defines it that way.

## 15. GraphQL and gRPC do not solve field-level authorization automatically

GraphQL:

~~~graphql
input UpdateProfileInput {
  displayName: String
  timezone: String
}

type Mutation {
  updateProfile(id: ID!, input: UpdateProfileInput!): Profile!
}
~~~

A tight input schema reduces overposting, yet **a valid schema does not mean the user has permission on the specific object**. Resolvers still need PDP/PEP with actor, resource, tenant, and fields.

Risk arises when reusing a broad `UpdateUserInput` for both regular user and admin mutations, or when a resolver passes `input` straight to an ORM.

In gRPC, `FieldMask` can specify fields to modify:

~~~text
update_mask: "display_name,timezone"
~~~

A client-sent field mask is a **requested list**, not granted permission. If the mask contains `role`, `active`, or sensitive nested paths, the backend must DENY even though those fields exist in the protobuf schema.

Similarly for jobs, webhooks, or internal services: authenticating the service and enforcing action/resource/field policies remain mandatory—never blindly trust internal payloads.

## 16. Bulk updates: check each object and field pair

A request:

~~~json
{
  "memberIds": ["u17","u18","u20"],
  "changes": {
    "displayName": "Updated",
    "role": "admin"
  }
}
~~~

must be evaluated **on each object and each field**, not just checking permissions on the first item:

~~~text
for each member in batch:
  verify tenant/object scope
  verify action
  verify each requested field
  verify current state
  apply policy and transaction strategy
~~~

Two applicable contracts:

| Approach | Behavior |
|---|---|
| **All-or-nothing** | If one item/field is forbidden, the whole batch writes nothing |
| **Partial/per-item** | Process only valid items, return clear results without leaking out-of-scope objects |

Never use a role in tenant A to edit a tenant B user. Never use `ALLOW` on `u17` to update `u18`. Counts and detailed errors can also disclose existence of out-of-scope resources; responses must follow non-disclosure policies.

## 17. Workflow fields: only the server may set state

Some properties are **outcomes** of a business action:

~~~text
invoice.approvedBy
invoice.approvedAt
invoice.status = approved
payment.executedAt
document.publishedAt
user.emailVerified
~~~

Do not accept these fields directly in ordinary updates.

Example `invoice.approve`:

~~~text
Client sends invoiceId and permitted confirmation/note.
Server authenticates approver.
PDP checks invoice.approve, tenant, assignedApprover, SoD.
DB transitions submitted -> approved under guards.
Server sets approvedBy and approvedAt itself.
Audit logs decision and actual outcome.
~~~

If a client sends `approvedBy=u18`, that does not prove the approver is u18. Subject ID must come from authentication. For changing owners/roles or publishing, prefer **dedicated commands** with clear permissions, state transitions, and auditing rather than free-form entity PATCHes.

## 18. TOCTOU, policy caching, and permission sources

Even with accurate filtering, state can change between the PDP decision and DB write:

~~~text
T0: u17 is allowed to edit t1 profile.
T1: Membership is revoked or profile is locked.
T2: API writes allowlisted patch without guards.
~~~

That is a **time-of-check to time-of-use (TOCTOU)** flaw.

For critical writes:

- Check owner, tenant, and membership close to update time.
- Protect status/version with conditional UPDATE/transactions.
- Never update a resource different from the one evaluated by the PDP.
- Invalidate cached decisions/roles/field policies when grants or statuses change.
- If PIP data is missing or PDP errors, never default to ALLOW.
- For instant revocation requirements, design appropriate isolation/locking/synchronization mechanisms.

Field permissions can change when roles or workflows change. Caching solely by `userId` breaks when action, tenant, object, or policy version differs.

## 19. Input filtering and output projection are two separate problems

**Request field filtering** controls which fields the client may **write**.

**Response field filtering** controls which fields the client may **read**.

Example:

~~~text
User may send:
  displayName, timezone

User may read:
  displayName, timezone, profileStatus

User may not send:
  role, tenantId, emailVerified

User may not read:
  passwordHash, refreshTokens, internalRiskScore
~~~

If an update endpoint applies the right allowlist yet returns **the entire ORM entity**, the application can still leak secret fields. A serializer/response DTO matching read policy is required—never reuse one DB entity for input, logic, and output.

`profile.read` permission does not grant `profile.updateSelf`; likewise, a readonly field may be returned without being settable by request.

## 20. Auditing and testing request field filtering

An event can record **field names** and outcome without logging sensitive values:

~~~json
{
  "eventType": "authorization.field_filter",
  "requestId": "req-123",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "profile.updateSelf",
  "resourceType": "profile",
  "resourceId": "p17",
  "requestedFieldNames": ["displayName","role"],
  "rejectedFieldNames": ["role"],
  "effect": "DENY",
  "reasonCode": "FIELD_NOT_ALLOWED",
  "policyVersion": "profiles.v4"
}
~~~

Audits must distinguish **decision**, **filter result**, and **enforcement outcome**. A `DENY` log alone does not prove data was not written; integration tests must verify both DB state and side effects.

| Test | Expected result |
|---|---|
| `displayName` valid type | Accepted if actor/object valid |
| `timezone` in enum | Accepted |
| `displayName` + `role` | Reject entire request per strict contract |
| `tenantId`, `isAdmin` | Reject, no DB change |
| `__proto__` or `constructor` | Reject |
| Null/array/string payload | Reject |
| Empty object | Reject or no-op per contract |
| `displayName=null`/empty string | Reject per sample schema |
| `enabled=false` if supported | Not skipped due to falsiness |
| Someone else's profile | DENY object-level |
| Cross-tenant route | DENY tenant |
| Membership revoked | No write |
| Resource version changed | Conflict, no unauthorized write |
| JSON Patch edits `/role` | Reject |
| JSON Patch `move` from secret | Reject |
| Merge Patch deletes security field | Reject |
| Nested field `preferences.isAdmin` | Reject |
| Array edits another element's role | DENY if insufficient permission |
| Broad GraphQL input | Resolver still blocks |
| gRPC FieldMask contains `role` | Reject |
| Batch includes cross-tenant resource | No out-of-scope write |
| Output after update | Does not leak secrets |
| Policy/PIP failure | Does not execute |
| SQL `affectedRows=0` | Does not report false success |

### Unit tests for the parser

~~~ts
expect(parseProfilePatch({
  displayName: "An",
  timezone: "UTC"
}).ok).toBe(true);

expect(parseProfilePatch({
  displayName: "An",
  role: "admin"
}).ok).toBe(false);

expect(parseProfilePatch({ tenantId: "t2" }).ok).toBe(false);
expect(parseProfilePatch({ displayName: null }).ok).toBe(false);
expect(parseProfilePatch({ displayName: "" }).ok).toBe(false);
expect(parseProfilePatch({}).ok).toBe(false);
expect(parseProfilePatch([]).ok).toBe(false);
~~~

**Parser unit tests are insufficient.** Integration tests must confirm the real endpoint does not invoke the repository without authorization, modify sensitive fields, or return private data—including through GraphQL, batches, and workers.

## 21. Applied exercises

Given the system:

~~~text
Document:
  id, tenantId, ownerId, title, content,
  status, approvedBy, approvedAt, createdAt, version

Member:
  id, userId, tenantId, role, active

Actions:
  document.updateTitle
  document.updateContent
  document.approve
  document.changeOwner
  tenant.membership.changeRole
~~~

Assume `u17` is an editor in tenant `t1`, owner of draft `doc42`; `u18` is an assigned reviewer; `doc43` is a private document owned by someone else; `u19` is an editor in `t2` not belonging to `t1`.

**Questions:**

1. `u17` updates title while also sending `status=approved`. How to handle?
2. `u17` sends only title for `doc42`. What must be checked beyond the allowlist?
3. `u17` adds `ownerId=u17` to edit `doc43`. Does this grant permission?
4. Can `u19` use `editor@t2` role to edit `doc42@t1`?
5. Reviewer sends `approvedBy` and `approvedAt` when approving. Should the server trust them?
6. How do `null` and an absent field differ?
7. Why can `if(body.enabled)` be wrong?
8. Is JSON Patch `move` from `/secret` to `/title` safe if `/title` is allowlisted?
9. What must be checked when Merge Patch deletes `security.mfaEnabled`?
10. Why is filtering only top-level keys insufficient?
11. Which conditions might SQL with only `WHERE id = ?` be missing?
12. May a batch containing one cross-tenant resource auto-update everything?
13. Why is a GraphQL mutation using ORM mass assignment still dangerous even after REST is fixed?
14. What should audit log when a request contains `role`?
15. Why must responses still be filtered after request field filtering?

**Suggested answers:**

1. **Reject** per strict contract; `status` does not belong to `document.updateTitle`.
2. Authentication, role/membership, tenant, owner, status/locked, action, and DB/version guards.
3. **No**; owner must come from the real resource.
4. **No**; roles do not cross tenant boundaries.
5. **No**; server sets approver/timestamp from trusted identity and clock.
6. Absent can mean unchanged, while `null` means a value or deletion depending on format; requires an explicit contract.
7. `false` is a valid value yet gets skipped as falsy.
8. **No**, the source can also be a secret field; best not to support `move` if unneeded.
9. Check nested-field delete permission, action, business invariants, and Merge Patch semantics.
10. Nested security fields can pass through an allowed parent object.
11. Tenant, actor/owner, membership, status/lock, version/transaction.
12. No, evaluate each object/field or filter equivalently.
13. Every entry point requires the same policies/DTOs and enforcement.
14. Actor, action, resource, tenant, rejected field names, reason, policy version, and outcome; **never log secret values**.
15. Input write permission differs from output read permission; secrets may exist that must not be returned.

## 22. Implementation checklist

- [ ] Dedicated request DTO per action; never accept full DB entities.
- [ ] Clear strict schema/allowlist; unknown and unauthorized fields never reach ORM.
- [ ] Map only explicit validated fields; never spread request body into entity.
- [ ] Subject, membership, owner, tenant, and status come from trusted server sources.
- [ ] RBAC/ABAC and object/tenant authorization run before any side effect.
- [ ] Separate security/workflow/derived fields from regular PATCH.
- [ ] Field authorization may depend on role, object, status, and policy version.
- [ ] Define reject vs. strip; never report ambiguous success for wholly dropped requests.
- [ ] Distinguish absent, `null`, false, zero, and empty string fields.
- [ ] Nested objects/arrays/maps checked recursively.
- [ ] JSON Patch checks op, canonical path, source/target; Merge Patch checks field deletion.
- [ ] GraphQL resolvers, gRPC FieldMasks, batches, workers, and legacy APIs share equivalent policies.
- [ ] SQL updates only allowlisted columns, checking tenant, actor, membership, state, and version.
- [ ] Sensitive workflows (`changeRole`/`approve`/`publish`) are separate commands.
- [ ] Response projection prevents leaking readonly/secret fields.
- [ ] Audit decision/filter/outcome uses minimal data, never logging sensitive payloads.
- [ ] Test mass assignment, nested injection, extra fields, cross-tenant, changed state, cache, concurrency, and bypasses.
- [ ] New actions and fields default to deny until reviewed/authorized.

**Key takeaway:** **Being permitted to call an update API does not mean being permitted to edit every property of the object.** Request field filtering must be enforced **on the server** based on action, object, tenant, and context; accept only authorized fields, use explicit DTOs and mappings, validate nested data, and guard writes to prevent **mass assignment, overposting, and BOPLA**.
