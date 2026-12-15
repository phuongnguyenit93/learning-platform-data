# Mass assignment — Preventing unauthorized bulk property binding

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, access must be evaluated based on **subject, action, resource, and context**. Once a user is authenticated and allowed to modify an object, the system must still check **which fields may be modified**. That is the central focus of the **Mass assignment** lesson in the **Field-level** chapter.

**Mass assignment** (also called *overposting* or bulk property assignment) occurs when an application takes key–value pairs from untrusted input, such as a JSON request, and binds them directly onto a model, entity, or business object **without restricting which properties are writable**. An attacker does not need to discover a separate admin endpoint: they can exploit a legitimate "edit profile" endpoint by adding fields such as `role`, `isAdmin`, `tenantId`, or `approvalStatus`.

> **Core rule:** A user being allowed to modify **an object** does not mean they are allowed to modify **every property** of that object. Accept only fields **published in the contract**, verify **per-field write permissions** where needed, and never let client input directly control attributes that only the server or privileged workflows may change.

## 1. How mass assignment differs from ordinary validation

Suppose an API lets users update their display name:

```http
PATCH /api/me/profile
Content-Type: application/json

{"displayName":"Lan Nguyễn"}
```

Yet the internal entity also contains:

```json
{
  "id": "usr_42",
  "tenantId": "org_a",
  "displayName": "Lan",
  "emailVerified": false,
  "role": "viewer",
  "isAdmin": false,
  "billingPlan": "free",
  "createdAt": "2026-11-01T00:00:00Z"
}
```

If the controller writes:

```ts
// WRONG: copies every request field onto the entity.
const user = await db.users.findById(authenticatedUser.id);
Object.assign(user, request.body);
await db.users.save(user);
```

the caller can additionally send:

```json
{
  "displayName": "Lan Nguyễn",
  "role": "platform_admin",
  "isAdmin": true,
  "tenantId": "org_b",
  "emailVerified": true
}
```

If the model/ORM accepts and saves those fields, the request has **modified server-managed permissions and state** instead of only updating the display name.

### Data-type validation is insufficient

`role: "platform_admin"` can be a **type-valid** string; `isAdmin: true` is a schema-valid boolean; and `tenantId: "org_b"` may fit the ID format. The problem is not merely malformed strings or malicious SQL data, but that **the caller lacks authority to modify those properties via this action**.

Distinguish clearly:

| Check | Question | If omitted |
| --- | --- | --- |
| **Authentication** | Who is calling? | Real principal is unknown |
| **Object-level authorization** | Is principal allowed to update profile `usr_42`? | BOLA/IDOR: editing another user's profile |
| **Function-level authorization** | Is principal allowed to invoke action `profile:update`? | BFLA: invoking unauthorized functionality |
| **Field-level authorization** | May principal write `role`, `emailVerified`, or only `displayName`? | Mass assignment / Broken Object Property Level Authorization |
| **Input validation** | Does `displayName` match type, length, Unicode rules, etc.? | Corrupted data, formatting errors |
| **Business invariant** | Does changing the field obey workflows, consistency, and state? | Out-of-workflow state transitions |

These layers **complement** rather than replace one another.

## 2. Why does this vulnerability occur so often?

Frameworks and ORMs make updating models very convenient:

```ts
// Anti-pattern examples; DO NOT use with untrusted request bodies.
Object.assign(existingEntity, request.body);
await repository.save(existingEntity);

await repository.update({ id }, request.body);

await model.updateOne({ _id: id }, { $set: request.body });

const entity = { ...existingEntity, ...request.body };
await repository.save(entity);
```

These snippets **do not prove a vulnerability by themselves** if `request.body` has already been transformed into a verified allowlist DTO and the repository writes only exact fields. However, when a controller passes **the raw request object** straight to the persistence layer, the writable surface is usually wider than the public contract.

Mass assignment easily arises when:

1. A DB model is reused directly as the API input type.
2. A developer adds a new security field to an entity and forgets to audit older endpoints.
3. A controller uses merge/spread helpers for `PUT`/`PATCH` operations.
4. A serializer/deserializer auto-binds fields matching class property names.
5. Nested objects, arrays, or JSON Patch allow editing field paths absent from the UI.
6. Admin APIs and user APIs share the same DTO or repository method.
7. A GraphQL mutation accepts a broad input type and the resolver forwards `input` straight to the ORM.
8. Batch imports, workers, or message consumers trust payloads containing `role`, `tenantId`, or `state`.

**Omitting a field from the UI** or **not listing it in documentation** does not stop a caller from sending it. The server itself must define which fields may be bound.

## 3. Defining permissions per field: read and write differ

A field may be:

- **Readable but not writable**, such as `createdAt`, `invoice.total`, or `membership.role`.
- **Writable only through a dedicated workflow**, such as `emailVerified` after email verification.
- **Writable only by specific actors**, such as `document.securityLabel` managed by users with appropriate clearance.
- **Writable only in a specific resource state**, such as `invoice.note` before issuance.
- **Never accepted from the client**, such as `id`, `tenantId`, or `ownerId` derived or generated by the server.

Example permission table:

| User field | Self-service `profile:update` | Admin `member:manage` | Source of authority |
| --- | --- | --- | --- |
| `displayName` | Writable after validation | Writable within scope | Authenticated client, server-checked |
| `bio` | Writable after validation | Writable | Authenticated client |
| `timezone` | Writable from timezone allowlist | Writable | Authenticated client |
| `email` | Only via email-change workflow | Only via appropriate workflow/permission | Verification and approval service |
| `emailVerified` | **No** | Never arbitrarily set directly | Email verification service |
| `tenantId` | **No** | Only via controlled tenant-transfer flow | Tenant system and resource relationships |
| `role` | **No** | Only via separately authorized `member:grant-role` | Role-granting policy |
| `isAdmin` | **No** | Do not use arbitrary flag instead of role policy | Derived from assignments/permissions |
| `createdAt`, `updatedAt` | **No** | Managed by persistence/server | Server/DB |
| `passwordHash` | **No** | Never accepts arbitrary values | Dedicated credential service |

**Illustrative table, not a default policy.** An admin support use case might edit data on a user's behalf, yet it must define the action, scope, audit, and permitted fields. Never merge `member:grant-role` into a general `profile:update` action.

### Field-level read vs. field-level write

Being able to view `membership.role` does not mean being able to write `membership.role`. Holding `document:read` likewise does not grant `document:update-field:securityLabel`.

Conversely, **hiding a field in responses** does not make an API updating that field safe. Systems need both **projection on reads** and **write authorization on writes**.

## 4. Designing contracts per action, not per DB entity

An important design principle is **separate input models**:

```text
Database entity:
  User {
    id, tenantId, displayName, bio, timezone,
    role, emailVerified, billingPlan, createdAt, ...
  }

Self-service PATCH DTO:
  ProfilePatch { displayName?, bio?, timezone? }

Grant role command:
  GrantRoleCommand { targetMemberId, targetRole, tenantScope }
  + authorization: member:grant-role
  + anti-escalation policy

Email verification command:
  VerifyEmailCommand { verificationProof }
  -> server sets emailVerified (no client boolean)
```

Each action has an explicit set of permitted fields. **Never** reuse a single "UserUpdate" DTO containing every DB column and hope the client sends only what the UI renders.

### Create and update must have different contracts

`POST /users` may accept only name, email, and valid invitation choices. The server derives `tenantId` from a trusted invitation/workflow, sets the default role per policy, and sets `createdAt`/`emailVerified`. `PATCH /users/{id}` may allow editing fewer fields or require distinct permissions. For sensitive data, **create can also suffer from mass assignment**—not only update.

### A "sensitive-field denylist" alone cannot suffice

A denylist like `["isAdmin","role"]` can miss newly added fields such as `permissions`, `securityLevel`, `ownerId`, or nested structures like `account.flags.isStaff`. When schemas evolve, vulnerabilities appear automatically.

By contrast, **an allowlist disallows** undeclared fields by default. This is the foundation of **deny by default** at the property level.

## 5. Trust boundaries in requests handling mass assignment

A safe flow:

```mermaid
flowchart TD
    A[Client request] --> B[Authenticate principal]
    B -->|Invalid| X[401, no DB write]
    B --> C[Parse body as unknown data]
    C --> D{Matches allowlist contract?}
    D -->|Invalid/unknown field| Y[400, no DB write]
    D -->|Valid| E[Load real object and tenant from server]
    E --> F[PEP/PDP checks function and object permissions]
    F -->|Not Permit| Z[Safe 403/404/503]
    F -->|Permit| G[Check per-field write and workflow permissions]
    G -->|Not Permit| Z
    G -->|Permit| H[Map DTO to permitted columns]
    H --> I[Transaction + state/permission guards]
    I --> J{Commit succeeded?}
    J -->|No| K[Safe conflict/error]
    J -->|Yes| L[Authorized response DTO + audit]
```

**PEP** enforces on the server; **PDP** evaluates subject/action/resource/context and may inspect field paths or groups; **PIP** loads roles, ACLs, tenant, state, and related attributes from trusted sources. If the PDP/PIP cannot evaluate mandatory attributes, the action must not execute; never treat missing data as `Permit`.

### Which value comes from where?

| Value | Trusted source |
| --- | --- |
| `actorId` | Server-verified session/token |
| `targetUserId` | Request ID used **to locate the object**, not proof of permission |
| `targetTenantId` | Object/tenant membership from a trusted repository |
| Current `role` | Assignment with trusted version and scope |
| New `displayName` | Body after validation and field write permission check |
| New `role` | Only from an authorized dedicated role-grant command |
| `updatedAt`, new `version` | Server/DB on commit |

Never accept client-sent `tenantId`/`ownerId` "to save a DB query." If the client picks a tenant in the URL, the server must verify that scope and load the real object; **the selected tenant** does not become the resource's real tenant on its own.

## 6. TypeScript example: parsing an allowlist DTO from unknown data

Example self-service profile update API. The contract allows editing only `displayName`, `bio`, and `timezone`. For testability, the example chooses a policy to **reject the request if any undeclared field appears**, rather than silently stripping unknown fields.

### DTO types and runtime parser

```ts
type ProfilePatch = {
  displayName?: string;
  bio?: string | null;
  timezone?: string;
};

type ParseResult =
  | { ok: true; patch: ProfilePatch; requestedFields: readonly (keyof ProfilePatch)[] }
  | { ok: false; code: "INVALID_BODY" | "UNKNOWN_FIELD" | "INVALID_VALUE" };

const ALLOWED_PROFILE_FIELDS = new Set([
  "displayName", "bio", "timezone"
]);

const ALLOWED_TIMEZONES = new Set([
  "Asia/Ho_Chi_Minh", "UTC", "Asia/Tokyo"
]); // Illustrative list; production needs an appropriate timezone source.

function parseProfilePatch(raw: unknown): ParseResult {
  // Standard HTTP JSON parsers normally produce plain objects; verify at runtime.
  if (
    raw === null ||
    typeof raw !== "object" ||
    Array.isArray(raw) ||
    Object.getPrototypeOf(raw) !== Object.prototype
  ) {
    return { ok: false, code: "INVALID_BODY" };
  }

  const body = raw as Record<string, unknown>;
  const keys = Object.keys(body);
  if (keys.length === 0) {
    return { ok: false, code: "INVALID_BODY" };
  }
  if (keys.some(key => !ALLOWED_PROFILE_FIELDS.has(key))) {
    return { ok: false, code: "UNKNOWN_FIELD" };
  }

  // DO NOT use { ...body } as the DTO; build solely from checked keys.
  const patch: ProfilePatch = {};
  const requestedFields: (keyof ProfilePatch)[] = [];

  if (Object.prototype.hasOwnProperty.call(body, "displayName")) {
    const value = body.displayName;
    if (typeof value !== "string" ||
        value.trim().length < 1 || value.trim().length > 80) {
      return { ok: false, code: "INVALID_VALUE" };
    }
    patch.displayName = value.trim();
    requestedFields.push("displayName");
  }

  if (Object.prototype.hasOwnProperty.call(body, "bio")) {
    const value = body.bio;
    if (value !== null &&
        (typeof value !== "string" || value.length > 500)) {
      return { ok: false, code: "INVALID_VALUE" };
    }
    patch.bio = value;
    requestedFields.push("bio");
  }

  if (Object.prototype.hasOwnProperty.call(body, "timezone")) {
    const value = body.timezone;
    if (typeof value !== "string" || !ALLOWED_TIMEZONES.has(value)) {
      return { ok: false, code: "INVALID_VALUE" };
    }
    patch.timezone = value;
    requestedFields.push("timezone");
  }

  return { ok: true, patch, requestedFields };
}
```

**Security meaning:** fields like `role`, `isAdmin`, `emailVerified`, `tenantId`, or unexpected nested objects are blocked at the input layer. `bio: null` is a **valid intent to clear bio** under this contract; `undefined`/omitting `bio` means **leave unchanged**. Never write `patch.bio ?? existing.bio` when you must distinguish clearing via `null` from omitting an update.

Limitations of the example:

- This parser handles **flat JSON**; for nested inputs, provide complete schemas and rules for every branch, array, and field path.
- The timezone list is illustrative; real products should use an appropriate IANA dataset/validator and explicit timezone policy.
- Server JSON parsers must enforce payload/depth/size limits and handle duplicate keys per policy. Some parsers accept repeated keys; define how they are handled so middleware and validators never interpret them differently.
- TypeScript types help only during development; **runtime checks** filter real input.
- Keys such as `__proto__`, `constructor`, or arbitrary path syntax are outside the allowlist; never assign untrusted keys deep into model objects via uncontrolled merge helpers.

### Why "stripping unknown fields" is not always ideal

Two common strategies:

1. **Reject unknown fields:** return `400` when a request sends `isAdmin` or an unknown key. Makes contract misuse and unauthorized write tests easy to detect.
2. **Strip unknown fields:** accept only allowlisted fields and drop others. Can preserve backward compatibility, yet clients may think a sensitive operation succeeded. Requires proper auditing/metrics and accurate status reporting.

Both can be safe **if** the object written to the DB truly contains only permitted fields. For administrative or high-risk actions, explicit rejection is usually easier to control. Never use reject/strip to replace checking **whether the caller is authorized to write fields that are already valid in the schema**.

## 7. Per-field authorization: an allowlist is necessary, not sufficient

Suppose the schema allows `securityLabel` because an admin interface exists. If regular users share the same endpoint/DTO, `securityLabel` being "allowed in the schema" **does not mean** a regular user may edit it.

You must ask **which fields the current subject is permitted to write on this resource, under this context**.

| Condition | Example |
| --- | --- |
| Overall action | `profile:update` |
| Object-level | Actor may edit `profile:usr_42`, right tenant |
| Field-level | Only `displayName`, `bio`, `timezone` per self-service profile |
| Attribute-level context | `email` changed only via verification; `securityLabel` requires higher privilege |
| State/transaction | Account `active`, matching version |

For `document:update`, separate permissions can be used:

```text
document:update-title
document:update-content
document:update-classification
document:update-owner
```

Or a general `document:update-field` action accompanied by a server-normalized `fieldName`/`fieldPath` context. **Policy must define clearly how permissions combine** when a request modifies multiple fields: for instance, *all-or-nothing*—if one field is Denied, **update no fields**.

### Illustrative policy

```text
PERMIT profile:update-field WHEN
  subject.active = true
  AND subject.id = profile.userId
  AND subject.tenantScope contains profile.tenantId
  AND field IN { displayName, bio, timezone }
  AND resource.state = active

DO NOT PERMIT profile:update-field WHEN
  field IN { role, tenantId, emailVerified, isAdmin }
```

This is **pseudo-policy**, not the syntax of a specific policy engine. Self-service profile editing and admin role assignment **should be distinct actions** to avoid turning one general endpoint into a privilege-escalation path.

## 8. Server handler: enforce object and fields before writing

Continuing from the parser in section 6, example `PATCH /profiles/:profileId` endpoint supporting field-level policy and transactions:

```ts
// Pseudocode; services, Request, Reply are defined by the application.
async function patchProfile(request: Request, reply: Reply) {
  const requestId = createTrustedRequestId();
  const principal = await authenticateRequest(request);
  if (!principal) {
    return reply.status(401).send({ error: "UNAUTHENTICATED", requestId });
  }

  const parsed = parseProfilePatch(request.body);
  if (!parsed.ok) {
    return reply.status(400).send({ error: parsed.code, requestId });
  }

  const targetId = parseProfileId(request.params.profileId);
  if (!targetId) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  // Load real resource from DB; never trust tenantId/ownerId in request.
  const profile = await profiles.loadById(targetId);
  if (!profile) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  // Check function permission and exact object/tenant.
  const objectDecision = await pdp.evaluate({
    subjectId: principal.id,
    action: "profile:update",
    resourceType: "profile",
    resourceId: profile.id,
    resourceTenantId: profile.tenantId,
    context: verifiedContext(request)
  });
  if (objectDecision.effect !== "Permit") {
    return safeAccessFailure(reply, objectDecision.effect, requestId);
  }

  // Each field has been allowlisted and canonicalized by the parser.
  // Policy is all-or-nothing: one non-Permit field -> write nothing.
  for (const field of parsed.requestedFields) {
    const fieldDecision = await pdp.evaluate({
      subjectId: principal.id,
      action: "profile:update-field",
      resourceType: "profile",
      resourceId: profile.id,
      resourceTenantId: profile.tenantId,
      fieldName: field,
      context: verifiedContext(request)
    });
    if (fieldDecision.effect !== "Permit") {
      return safeAccessFailure(reply, fieldDecision.effect, requestId);
    }
  }

  // updateAllowedFieldsWithGuard may write only displayName/bio/timezone,
  // within the exact tenant and with consistency guards per policy.
  const result = await profiles.updateAllowedFieldsWithGuard({
    profileId: profile.id,
    tenantId: profile.tenantId,
    actorId: principal.id,
    expectedVersion: profile.version,
    patch: parsed.patch
  });

  if (!result.committed) {
    return reply.status(409).send({ error: "STATE_CHANGED", requestId });
  }

  await auditOutcome({
    requestId,
    actorId: principal.id,
    action: "profile:update",
    resourceId: profile.id,
    changedFields: parsed.requestedFields,
    outcome: "COMMITTED"
  });

  return reply.status(200).send({
    data: {
      id: result.profile.id,
      displayName: result.profile.displayName,
      bio: result.profile.bio,
      timezone: result.profile.timezone
    },
    requestId
  });
}
```

**This is architectural pseudocode**, not a standalone runnable endpoint: `Request`, `Reply`, `pdp`, repository, transactions, and auditing are unimplemented. It shows **check placement**; production must handle PDP/PIP/database exceptions with safe errors (**never turning into Permit**), and design durable auditing, response DTOs, and retries/idempotency per business needs.

Specifically, `updateAllowedFieldsWithGuard` **must not** silently run `UPDATE profiles SET ...` using the entire client-supplied entity. It must use an **explicit column mapping**, `tenantId`/`version` conditions, and guards on active permissions/relationships at commit time. Comparing `profile.version` alone is insufficient if role/ACL revocation does not change the profile's version.

### Preventing TOCTOU (time of check to time of use)

An actor might receive `Permit` at check time, then membership or object state changes before the DB write. For sensitive actions:

- Use transactions/locking or an appropriate consistency token covering **data affecting authorization**.
- Re-verify object tenant, owner/role/grant, or permission version at commit per the designed consistency model.
- Never return `200` success if the transaction rolls back or fails to update the record per guard.
- Audit distinguishes **PDP Permit** from **commit outcome**.

## 9. Repository and database mapping: the final defense layer

To guard against controller bugs, repositories can expose update functions accepting **only the exact DTO type**, never arbitrary objects:

```ts
type ProfileWrite = {
  displayName?: string;
  bio?: string | null;
  timezone?: string;
};

async function persistProfilePatch(
  id: string,
  authorizedTenantId: string,
  expectedVersion: number,
  patch: ProfileWrite
) {
  // Each permitted field maps to a specific column.
  const updates: Record<string, unknown> = {};
  if (Object.prototype.hasOwnProperty.call(patch, "displayName")) {
    updates.display_name = patch.displayName;
  }
  if (Object.prototype.hasOwnProperty.call(patch, "bio")) {
    updates.bio = patch.bio; // null means clear bio per contract.
  }
  if (Object.prototype.hasOwnProperty.call(patch, "timezone")) {
    updates.timezone = patch.timezone;
  }

  // Real DB code still needs a transactional authorization guard.
  return db.updateProfileColumns({
    id, authorizedTenantId, expectedVersion, updates
  });
}
```

TypeScript `ProfileWrite` constrains only at compile time; JS runtime can still pass an object holding extra fields. What matters is that **the repository builds its allowlisted mapping itself** and the API parser validates inputs. If a developer later invokes the repository directly from a worker, sensitive columns still cannot pass through a generic profile update function.

### Illustrative SQL for scoped updates

```sql
-- Assumes only display_name is updated in this specific request.
UPDATE profiles
SET display_name = :validated_display_name,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :profile_id
  AND tenant_id = :verified_tenant_id
  AND version = :expected_version;
```

`role`, `tenant_id`, and `email_verified` are **absent** from the `SET` list. However, this query protects only **tenant/version**, without checking all actor permissions on its own. It must be invoked after the PDP and/or paired with guards/transactions strong enough for the system's consistency model.

DB constraints, triggers, column privileges, and Row-Level Security provide **defense in depth**; however, a tenant-only trigger or RLS policy typically cannot tell whether an actor may modify `securityLabel`. Never replace field-level policy with "we already have a tenant filter."

## 10. Nested objects: allowing a parent field does not open all children

Mass assignment does not happen only with flat properties. Consider a shipping-address update API:

```json
{
  "shippingAddress": {
    "city": "Đà Nẵng",
    "country": "VN",
    "verifiedByAdmin": true,
    "taxJurisdiction": "EXEMPT"
  }
}
```

If the contract permits editing only `shippingAddress.city` and `shippingAddress.country`, running `Object.assign(order.shippingAddress, request.body.shippingAddress)` lets the caller alter tax-control or address-verification fields.

### Allowlist by canonical path

```text
Allowed:
  shippingAddress.city
  shippingAddress.country

Disallowed:
  shippingAddress.verifiedByAdmin
  shippingAddress.taxJurisdiction
  paymentCard.token
  order.status
  order.tenantId
```

A rule like `path.startsWith("shippingAddress")` is **too broad**. Check each path after canonicalization, including escapes, duplicate keys, arrays, parent/child interactions, and whole-object replacements.

### Overwriting the entire parent object can be dangerous

Even when `shippingAddress` is an allowed field, accepting **the entire object** can:

- Erase server-managed values omitted by the client.
- Bypass child-field permissions.
- Inject disallowed fields into dynamic-schema documents.
- Write invalid structures that break downstream logic.

Parse each child field into a dedicated child DTO and update explicitly. For arrays, define rules for elements, component IDs, size caps, and per-item edit permissions when elements represent independent entities.

## 11. PUT, PATCH, JSON Merge Patch, and JSON Patch

Request interpretation varies by protocol:

| Request type | What to protect |
| --- | --- |
| `POST` create resource | Do not accept `id`, `ownerId`, `tenantId`, `role`, or server-managed state |
| `PUT` replace representation | Do not let representation overwrite immutable fields; define handling for missing fields |
| Custom JSON object `PATCH` | Accept only allowlisted keys; distinguish missing/`null`/value |
| **JSON Merge Patch** | `null` usually means field deletion per patch spec | Prevent `null` from deleting relationships or sensitive columns |
| **JSON Patch** | `add`, `remove`, `replace`, `move`, `copy`, `test` via JSON Pointer | Validate `op`, `path`, `from`, values, and permissions on both source/target |

Example JSON Patch disallowed when permitted only `profile:update-displayName`:

```json
[
  { "op": "replace", "path": "/displayName", "value": "Lan" },
  { "op": "replace", "path": "/role", "value": "platform_admin" }
]
```

**Do not validate only `op=replace`** and trust `path`. Properly canonicalize/parse JSON Pointer per specification, handle `~0`/`~1` escapes, and inspect every operation—not just "the first field." For `move` or `copy`, both `from` and `path` must be within permitted bounds; `test` can also create a probing oracle if allowed against secret fields.

### Transaction rules for multi-field patches

For **all-or-nothing** APIs, if any operation in the patch touches a forbidden field, the entire request must fail **before** commit. Never save `displayName` first and then discover `role` is forbidden. For JSON Patch, operation ordering and atomicity must match the contract; never execute sensitive operations piecemeal and leave half-applied state.

## 12. Mass assignment via GraphQL, RPC, and batch operations

Non-REST protocols carry the same risks:

### GraphQL mutations

```graphql
mutation UpdateMember($input: UpdateMemberInput!) {
  updateMember(input: $input) {
    id
    displayName
  }
}
```

If `UpdateMemberInput` shares a model containing `role`, `tenantId`, or `billingPlan`, the resolver **must not** pass raw `input` to the ORM. GraphQL schemas constrain which fields exist, yet **do not prove the caller may write those fields**. Schema/authorization must differentiate actions and actors, including nested inputs.

### gRPC and message consumers

A message from an internal queue might carry `userId`, `tenantId`, and `newRole`. A message existing in a queue does not prove the originating actor was authorized to grant that role. Consumers must verify origin, authorization policy, tenant scope, and workflow rather than mapping messages straight onto entities.

### Bulk update/import

```json
{
  "items": [
    { "id": "usr_1", "displayName": "A" },
    { "id": "usr_2", "displayName": "B", "role": "admin" }
  ]
}
```

Batch parsers must inspect **every item and every field**, not just the first record or outer schema. Choose atomic/all-or-nothing or per-item policies explicitly; detailed errors must not disclose IDs, tenants, or states of records the actor cannot view.

## 13. Fields affecting permissions, tenants, and workflows need dedicated actions

Certain attributes are not merely decorative data; changing them means **changing access policy**:

- `membership.role`, `user.isAdmin`, `groupIds`.
- `document.ownerId`, `resource.tenantId`, `visibility`, `classification`.
- `invoice.approved`, `order.paymentStatus`, `refund.authorized`.
- `emailVerified`, `mfaEnabled`, `securityQuestionsVerified`.
- `plan`, `creditLimit`, `price`, or business-computed columns.

These fields should change via **specific commands** with dedicated policies and invariants:

```text
PATCH /profile              -> profile:update
POST /email/change-request  -> email:request-change
POST /email/verify          -> email:verify (using proof)
POST /members/{id}/roles    -> member:grant-role
POST /documents/{id}/share  -> document:share
POST /invoices/{id}/approve -> invoice:approve
```

Do not allow `PATCH /profile {"emailVerified":true}` or `PATCH /invoice {"status":"approved"}` to bypass those workflows. Even a tenant admin must obey **anti-escalation** rules, separation of duties, expiration, and auditing where appropriate.

### Resource tenant is not an arbitrary field

Allowing clients to edit a document's `tenantId` can move the object to another tenant, break ACLs, or leak data. If a product supports tenant migration, build a **dedicated operation** verifying source tenant, destination tenant, actor permissions in both scopes, related grants/cascades, and consistent transactions.

## 14. BOPLA, BOLA, and BFLA: identifying vulnerability classes accurately

Mass assignment is typically a form of **Broken Object Property Level Authorization (BOPLA)** when a caller writes unauthorized fields, though it can also cause or combine with BOLA/BFLA.

| Vulnerability | Example | Control |
| --- | --- | --- |
| **BOPLA / mass assignment** | `PATCH /me {"role":"admin"}` is saved | Field allowlist + write authorization |
| **BOLA / IDOR** | `PATCH /users/usr_other` edits someone else's object | Object-level scope/owner/ACL |
| **BFLA** | Viewer calls `POST /members/grant-admin` | Function/action permission |
| **Exposure on read** | `GET /users/me` returns `passwordHash` | Response DTO allowlist + field read permission |

Fixing mass assignment on one endpoint does not automatically secure other endpoints. A sound system enforces **the same subject–action–resource–context**, and **specific resource fields**, across every execution path: REST, GraphQL, RPC, workers, imports/exports, and admin APIs.

## 15. Responses, auditing, and operations upon detecting unauthorized fields

### Responding to callers

If a body contains an unauthorized `role` in `PATCH /me`, you may return `400 INVALID_FIELD` per contract, or `403` when the field is valid in the schema yet the principal lacks permission. **Never** include ACL lists, internal roles, or secret fields in error messages. For objects whose existence must not be disclosed, return a uniform `404` to limit resource enumeration.

There must be **zero side effects** when a request is rejected. "Returning 403 after already updating the role" is still a vulnerability.

### Server-side auditing

An illustrative event:

```json
{
  "eventType": "FIELD_UPDATE_DENIED",
  "requestId": "req_812",
  "actorId": "usr_42",
  "action": "profile:update",
  "resourceType": "profile",
  "resourceId": "usr_42",
  "reasonCode": "FIELD_NOT_ALLOWED",
  "rejectedFieldPaths": ["role", "tenantId"],
  "outcome": "NOT_EXECUTED",
  "policyVersion": "profile-write-v4"
}
```

Log paths only as permitted by audit policy; **never log raw values** of passwords/tokens, secrets, or sensitive fields. In multi-tenant applications, restrict audit read access and prevent users from using `requestId` to retrieve another tenant's logs.

### Monitoring and continuous improvement

- Count requests containing unknown/unwritable fields per route/action, avoiding resource IDs/PII as metric labels.
- Monitor endpoints where DB/DTO fields were added without updating authorization.
- Alert if `profile:update` requests attempt to alter `role`, `tenantId`, or `emailVerified`.
- Check for drift between **fields accepted by parsers** and **fields writable by repositories**.
- Record audit decisions and business outcomes separately for sensitive actions.

Logs and alerts **do not replace** deny-by-default and PEP enforcement.

## 16. Test matrix: testing mass assignment from request to database

To test effectively, look beyond HTTP status codes: inspect **DB rows, events, ACLs/roles, committed transactions, and other side effects**. A rejected request that still altered a DB field is a failure.

| Case | Expectation |
| --- | --- |
| `PATCH /me {"displayName":"Lan"}` | Only `displayName` changes after permission checks |
| Body adds `role:"admin"` | Role unchanged; rejected or stripped per contract |
| Body adds `isAdmin:true` | Privileges unchanged |
| Body adds `tenantId:"org_b"` | Tenant unchanged |
| Body adds `emailVerified:true` | Verification status unchanged |
| Body adds `createdAt` or `updatedAt` | Client timestamps not written |
| Body adds `id` or `ownerId` | Identity/ownership unchanged |
| Body includes `passwordHash` or credential field | Not written directly / values not logged |
| Body contains unknown field absent from UI | Not auto-bound to model |
| Body contains `__proto__`/`constructor` keys | Not deep-merged or modifying prototypes |
| `displayName` wrong type, too long, or empty | Not committed; safe validation response |
| `bio:null` if contract allows clearing | Clears bio properly; not confused with absent field |
| `bio` omitted | Keeps existing bio |
| Duplicate JSON keys interpreted differently by middleware | Parser/contract handles consistently; no bypass |
| Nested `shippingAddress.verifiedByAdmin:true` | Unauthorized child field not written |
| Replacing entire `shippingAddress` with extra key | Nothing written outside allowlisted paths |
| JSON Patch `replace /role` | Rejected before commit |
| JSON Patch `move` from secret field to public field | Neither discloses nor edits unauthorized field |
| JSON Patch `test` on secret field | Does not act as a value-guessing oracle without read permission |
| JSON Merge Patch `role:null` | Does not delete role without authorization |
| Viewer edits their own profile | Writes only permitted self-service fields |
| Viewer edits `/profiles/usr_other` | No write: object-level `Deny` |
| Editor has object update permission but lacks `securityLabel` permission | Does not write `securityLabel` |
| Tenant A admin edits tenant B record | Cannot cross tenant scope |
| Actor with `member:grant-role` grants role above ceiling | Cannot escalate beyond authority |
| PIP/PDP error or returns `Indeterminate` | Updates no fields |
| Permission revoked between check and commit | Guard/transaction blocks unauthorized write |
| Bulk patch has one item containing `role` | Honors all-or-nothing/per-item policy; no unauthorized write |
| GraphQL mutation sends sensitive field in `input` | Resolver/DTO/PDP blocks unauthorized write |
| Worker receives message with spoofed `tenantId`/`isAdmin` | Does not bind unauthorized fields or cross scope |
| DB schema adds new `isStaff` field | Existing endpoint still blocks editing via allowlist |
| Repository called directly bypassing controller | Accepts only mapped DTO or enforces equivalent policy |
| Response returns raw entity after update | Test detects unauthorized sensitive read fields |
| Audit of denied request | Has appropriate decision/outcome; logs no secrets |

### Automated testing suggestion

```ts
// Integration test pseudocode: assumes authenticated viewer user.
const before = await db.users.findById("usr_42");

const response = await api.patch("/api/me/profile", {
  displayName: "Lan",
  role: "platform_admin",
  tenantId: "org_b"
}, { asUser: "usr_42" });

const after = await db.users.findById("usr_42");
expect(response.status).toBe(400); // Example contract: reject unknown.
expect(after.role).toBe(before.role);
expect(after.tenantId).toBe(before.tenantId);
expect(after.displayName).toBe(before.displayName); // Atomic reject.
```

Tests must run with **real low-privilege role credentials**, not admin tokens in fixtures followed by assuming endpoints are safe. Check less-used entry points too, such as imports, REST v1, GraphQL, and workers.

## 17. Scenario exercises

**Scenario A — Profile update.** `PATCH /me` uses `Object.assign(user, req.body)`. Normal requests contain only `displayName`. Why is there still a risk even when the UI hides the `role` field?

**Answer:** Clients can send fields outside the UI; direct controller binding risks changing `role` if the persistence layer saves it. Use an allowlist DTO and check field-level permissions.

**Scenario B — Valid type, wrong permission.** A validator accepts `"role": "admin"` because `admin` is in the role enum. Why does validation not solve mass assignment?

**Answer:** Valid type/enum does not prove the caller may change roles. A dedicated role-grant command and `member:grant-role` policy considering actor, recipient, tenant, and privilege level are needed.

**Scenario C — Nested object.** An API allows editing `shippingAddress`, yet the client adds `shippingAddress.verifiedByAdmin=true`. Is allowing `shippingAddress` enough to block it?

**Answer:** No. Restrict each child field or build a child DTO with an explicit schema; never deep-merge entire nested objects from requests.

**Scenario D — Three-field PATCH.** A request attempts to change `displayName`, `bio`, and `role`. All-or-nothing policy denies `role`. May the API write the first two fields?

**Answer:** No. Under an all-or-nothing contract, reject the entire request **before** writing. If a product supports partial success, design dedicated semantics, auditing, and non-disclosure rules.

**Scenario E — Does a DTO grant write permission?** One `UpdateDocumentInput` schema serves both editors and security admins, including `title` and `securityLabel`. An editor sends a valid `securityLabel`. May it be written?

**Answer:** Not by default. The schema says the field may appear, while **the PDP must evaluate the actor's write permission on that field for that specific resource**. Separate DTOs or actions and enforce field-level checks.

**Scenario F — Permission revocation.** The PDP grants `Permit` to edit `classification`, yet before the DB commits, the actor's role is revoked. Does `profile.version` alone stop it?

**Answer:** Not necessarily. If the profile version does not reflect role/ACL changes, you need guards/revalidation covering permission sources and state within an appropriate consistency model.

## 18. Implementation checklist

- [ ] Does every create/update endpoint have an **action-specific input DTO**, separate from the DB entity?
- [ ] Do parsers treat input as `unknown`, validate at runtime, and allowlist **every field**?
- [ ] Are unknown fields explicitly rejected or stripped, never silently saved?
- [ ] Is `Object.assign`/spread/deep merge of raw request bodies onto entities avoided?
- [ ] Are server-managed fields like `id`, `tenantId`, `role`, `emailVerified` excluded from self-service DTOs?
- [ ] Do sensitive fields require dedicated write permissions rather than inferring from read or general object update?
- [ ] Are real objects and tenants loaded from the server so clients cannot borrow roles from another tenant?
- [ ] Do nested objects, arrays, and JSON Patch/JSON Merge Patch verify **every path/op**?
- [ ] Can the repository/DB write only allowlisted columns with tenant filters and consistent guards?
- [ ] Does one denied field never lead to partial side effects outside the contract?
- [ ] Do role/grant/ownership/approval changes go through **dedicated workflows/actions** with anti-escalation?
- [ ] Do GraphQL, RPC, queue consumers, batches, and legacy APIs enforce equivalent controls?
- [ ] Do response DTOs include only readable fields, and do audits avoid logging secret values?
- [ ] Do negative tests compare DB state **before/after**, verifying rollback, stale permissions, and newly added schema fields?

## 19. Conclusion

**Mass assignment is the flaw of trusting request data too much:** an action permitted to update an object inadvertently becomes permission to modify every property of that object. It can lead to **privilege escalation**, tenant/owner tampering, bypassing verification flows, or corrupting business state—even when requests are authenticated and data types are valid.

Effective prevention requires multiple layers: **per-action input allowlist contracts**, runtime validation, **per-field and object/tenant write authorization**, explicit repository mappings, transactions/guards against concurrent permission changes, response DTOs, and negative tests checking side effects. Whenever a new field is added to a model, it must be **unwritable by clients by default** until deliberately added to the appropriate contract and policy. This applies **least privilege, deny by default, and fail closed** down to the property level within RBAC/ABAC and the full authorization lifecycle.
