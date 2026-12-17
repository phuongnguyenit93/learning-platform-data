# Unknown fields, mass assignment, and field overposting

APIs often accept JSON, form data, or XML from clients and convert that data into application objects. If the server binds all input directly into an entity or persistence model, a client can send additional fields not displayed in the UI, such as `role`, `tenantId`, `ownerId`, `isAdmin`, `balance`, `status`, or `verifiedAt`. When those fields are updated without proper controls, callers can unintentionally alter permissions, ownership, or business state.

**Mass assignment** is a bulk-assignment vulnerability where an application automatically maps multiple fields from a request onto an internal object or entity without properly restricting which fields may be modified. **Field overposting** is the client behavior of sending extra or out-of-scope fields/values beyond the permitted operation, typically to exploit mass assignment. An **unknown field** is a field not defined in the endpoint's API contract; it differs from a known field that the client is simply not authorized to modify.

Effective control requires defining explicit schemas per operation, specifying how unknown fields are handled, mapping requests through allowlisted DTOs/commands, enforcing resource-level and field-level authorization, and only then updating entities. Never treat a UI-hidden field, valid JSON Schema, or a request passing an API gateway as proof that the client is permitted to modify that data.

## 1. Distinguishing unknown fields, forbidden fields, and mass assignment

These related concepts are not identical:

| Concept | Meaning | Example |
|---|---|---|
| Unknown field | Field name not belonging to the current endpoint/version schema | A create-profile request includes `debugMode` when the API does not define this field |
| Known but non-writable field | Field exists in the domain or response, but the client cannot write to it | `createdAt`, `tenantId`, `role`, `ownerId` |
| Field-level authorization failure | Field is writable in some scenarios, but the current principal is not permitted to modify it | Only managers can change `accountStatus`; users can only edit `displayName` |
| Mass assignment | Automatic binding mechanism allowing a request to affect more properties than intended | `Object.assign(entity, request.body)` overwrites `role` or `isAdmin` as well |
| Overposting | Client sends extra or privileged fields outside the operation's intent | An address update request includes `ownerId` and `approved=true` |

Unknown fields may be rejected or ignored per the API contract. However, regardless of the unknown-field policy, known non-writable fields must still be excluded from the write path or explicitly rejected. A schema allowing `role` because a response needs to return it does not mean an update request is permitted to accept that field.

## 2. Why binding requests directly to entities is dangerous

Entities usually contain far more attributes than clients are permitted to change. Beyond user-entered fields, an entity may contain:

- Server-managed fields: `id`, `createdAt`, `updatedAt`, `createdBy`, `tenantId`, `ownerId`.
- Authorization fields: `role`, `permissions`, `isAdmin`, `isVerified`, `mfaEnabled`.
- Business state fields: `status`, `approvedBy`, `approvedAt`, `lockedAt`.
- Financial or limit fields: `balance`, `creditLimit`, `price`, `discountRate`.
- Internal fields: version, audit metadata, soft-delete flags, risk scores, or moderation state.

If a request is merged into an entity, a client can attempt to send these fields even when the UI has no corresponding inputs. Every API must be treated as a trust boundary: any caller can craft requests, alter JSON, or invoke endpoints directly.

### 2.1. Mass assignment example

```ts
// Unsafe: any property in body can overwrite the entity.
async function updateAccount(accountId: string, body: any) {
  const account = await accountRepository.findById(accountId);
  Object.assign(account, body);
  await accountRepository.save(account);
}
```

A client can send:

```json
{
  "displayName": "Mai",
  "role": "admin",
  "tenantId": "another-tenant",
  "isVerified": true,
  "balance": 999999
}
```

If the entity has these properties and the ORM persists the entire object, privileged fields can be overwritten. The UI only displaying `displayName` does not restrict client-crafted requests.

### 2.2. The spread operator can cause the same bug

The following concise patterns still carry overposting risk:

```ts
// Unsafe if request contains fields outside the allowlist.
const updated = { ...existingEntity, ...request.body };

// Unsafe if the input object contains unexpected properties.
await repository.update(id, request.body);
```

`Object.assign` or spread syntax itself is not the sole root cause. The underlying issue is letting a client-controlled object dictate which attributes are written into the domain model or database.

## 3. Handling unknown fields according to the API contract

An API needs an explicit policy for undefined fields. Two common options are strict rejection and tolerant handling.

### 3.1. Rejecting unknown fields

For write endpoints—especially operations involving permissions, state transitions, money, or personal data—a strict schema is usually the better choice. The server returns a validation error when the request contains undefined fields.

Advantages:

- Catches clients sending misspelled field names or targeting the wrong API version.
- Surfaces overposting attempts early rather than silently ignoring them.
- Reduces divergence across services or schema versions.
- Helps contract tests and operational logs pinpoint out-of-contract requests.

The trade-off is that schema changes can impact legacy clients or clients sending unsupported metadata. Therefore, version management, API documentation, and compatible rollout processes are required.

### 3.2. Controlled ignoring of unknown fields

Some APIs choose to ignore unknown fields to support backward or forward compatibility. This approach is only safe if the server still binds using an explicit allowlist and never merges the entire input into an entity.

If ignoring unknown fields:

- Record metadata such as endpoint, client version, ignored field names, and request ID; do not log full payloads or sensitive data.
- Do not pass unknown fields into commands, entities, caches, or events.
- Alert on or reject sensitive field names such as `role`, `tenantId`, `ownerId`, or `isAdmin` if disallowed by the contract.
- Document the behavior so clients do not mistakenly assume those fields were saved.
- Monitor frequency to detect buggy clients or probing behavior.

No single policy fits every API. What matters is that the choice is documented and enforced on the server. For sensitive endpoints, rejecting unknown fields typically makes discrepancies easier to catch.

### 3.3. Unknown fields vs. known forbidden fields

A request containing `role` when the profile update schema does not define `role` can be rejected as an unknown field. If a shared API schema accepts `role` for a separate admin endpoint, then within the profile endpoint, `role` is a non-writable or contextually disallowed field. Permissions and allowlists must be enforced per operation rather than relying solely on a shared schema.

## 4. Designing dedicated DTOs per operation

Never use database entities as request models. Create a DTO or command containing only the fields the endpoint allows clients to send.

For example, a profile creation endpoint that only permits a display name and bio:

```ts
import { z } from 'zod';

const CreateProfileInput = z.object({
  displayName: z.string().trim().min(1).max(80),
  bio: z.string().max(500).optional()
}).strict();

type CreateProfileInput = z.infer<typeof CreateProfileInput>;

async function createProfile(rawBody: unknown, principal: Principal) {
  const parsed = CreateProfileInput.safeParse(rawBody);
  if (!parsed.success) {
    throw new BadRequestError('request fields do not match this operation');
  }

  const command = {
    displayName: parsed.data.displayName,
    bio: parsed.data.bio ?? '',
    tenantId: principal.tenantId,
    ownerId: principal.subjectId
  };

  return profileService.create(command);
}
```

In this example, `.strict()` requires rejecting undeclared keys. `tenantId` and `ownerId` are taken from the authenticated principal rather than the request. Only fields declared in the DTO are transferred into the command. Production APIs must use authentication middleware and framework-appropriate error handling.

### 4.1. Allowlists by endpoint and operation

Each operation should have its own input schema:

| Endpoint/command | Client-sendable fields | Server-determined fields |
|---|---|---|
| Create account | `email`, `displayName`, permitted registration details | `id`, `tenantId`, initial role, `createdAt`, verification state |
| Update profile | `displayName`, `bio`, permitted contact preferences | `ownerId`, `tenantId`, `role`, `isVerified`, `updatedAt` |
| Change password | `currentPassword`, `newPassword` | `passwordHash`, change timestamp, session revocation |
| Create order | `items`, selected shipping address, notes | `customerId`, final price, tax, status, ownership |
| Approve | Minimal business data or reason if policy permits | `approvedBy`, `approvedAt`, decision outcome |

Do not reuse a single DTO for create, update, admin update, and responses merely because the objects share many fields. A field permitted in one operation may be forbidden in another.

### 4.2. Explicit mapping to command/domain models

After parsing and validation, map each permitted field explicitly:

```ts
const command: UpdateProfileCommand = {
  displayName: input.displayName,
  bio: input.bio,
  actorId: principal.subjectId,
  tenantId: principal.tenantId
};
```

Do not spread `input` into an entity. Explicit mapping enables reviewers to see exactly which data can change and which data is supplied by the server.

## 5. Field-level authorization and server-owned fields

Allowlisting determines whether an endpoint accepts a field. Authorization determines whether the current principal is permitted to modify that field in the specific context. Both controls must be combined.

For instance, `accountStatus` may be a valid field in an admin API, yet only administrators are authorized to change it. Regular users can update `displayName`, but cannot self-transition their account status to `active`, `suspended`, or `verified`.

### 5.1. Never trust identity and privilege fields in payloads

The following fields should generally come from server-side context or authoritative business workflows:

- `subjectId`, `userId`, `ownerId`, `tenantId` used to identify actors or resource scope.
- `role`, `permissions`, `isAdmin`, `isVerified`, `mfaEnabled` used for privileges and verification state.
- `createdAt`, `createdBy`, `approvedBy`, `approvedAt`, `updatedAt` used for auditing.
- `balance`, `price`, `discount`, `creditLimit`, `riskScore` calculated or governed by the server.
- `status`, `locked`, `deleted`, `published` tied to state machines or workflows.

If a client sends these fields, the server should reject or ignore them per the contract, and never write them directly into an entity. For legitimate administrative actions, create dedicated commands, verify roles/permissions, and write complete audit logs.

### 5.2. Checking permissions on the specific resource

Do not merely check whether the principal holds an `editor` role. The server must determine which tenant owns the resource, what ownership/sharing relationship the principal has, and whether the action is permitted on that specific resource.

```ts
async function updateDocument(
  input: UpdateDocumentInput,
  principal: Principal
) {
  const document = await documentRepository.findByIdAndTenant(
    input.documentId,
    principal.tenantId
  );
  if (!document) throw new NotFoundError();

  await authorization.requirePermission({
    principal,
    action: 'document:update',
    resource: document
  });

  const changes = {
    title: input.title,
    body: input.body
  };
  return documentRepository.update(document.id, changes);
}
```

`documentId` is used to locate the resource within the principal's tenant. Updated fields are mapped explicitly. Supplying another `tenantId` in the request cannot broaden the query scope because the tenant is derived from the authenticated principal.

### 5.3. Role-scoped permitted fields

If a field is editable by one group of principals but not another, perform explicit field-level authorization checks. For example, `supportNote` only for support staff; `accountStatus` only for administrators; `displayName` for the user themselves.

Do not permit a field solely because the principal holds a broad role if policy requires checking the resource, tenant, state, or dual approval. Authorization must bind to the actual action and resource.

## 6. Nested objects, arrays, and recursive mass assignment

Allowlisting fields only at the top level is insufficient. Requests may contain nested objects, arrays, or arbitrary maps. If the application deep-merges or binds recursively, privileged fields can be tucked inside a child object.

Example:

```json
{
  "displayName": "Mai",
  "preferences": {
    "theme": "dark",
    "security": {
      "mfaEnabled": false,
      "recoveryEmailVerified": true
    }
  }
}
```

If an endpoint only permits `preferences.theme`, do not bind the entire `preferences` object onto the entity. Nested schemas must explicitly declare allowed keys at each level and reject/ignore remaining keys according to policy.

```ts
const PreferencesInput = z.object({
  theme: z.enum(['light', 'dark', 'system']),
  locale: z.string().max(20).optional()
}).strict();

const UpdateProfileInput = z.object({
  displayName: z.string().trim().min(1).max(80).optional(),
  preferences: PreferencesInput.optional()
}).strict();
```

Nested schemas use `.strict()` to reject non-allowlisted keys at both the top level and the `preferences` level. Do not accept `Record<string, unknown>` or arbitrary maps unless the endpoint genuinely requires dynamic keys.

For arrays, validate every element, maximum count, and each object's fields. Do not simply validate that an array exists and merge every element into an entity. If a request updates multiple resources, verify permissions on each resource and ensure the entire operation behaves atomically per contract.

## 7. PUT, PATCH, and the semantics of missing fields

Update operations must clearly specify absent, `null`, and concrete values. Otherwise, a request might inadvertently erase data or overwrite fields with defaults.

| Operation | Missing field | `null` | Concrete value |
|---|---|---|---|
| POST create | Error if required; apply server-side default if optional per contract | Accepted only if nullable | Validate and map into command |
| PUT replace | Typically represents full new state per contract; missing fields may be rejected or reset as defined | Accepted only if nullable | Validate new representation |
| PATCH partial update | Typically means leave unchanged | May mean clear/delete if specified by the API | Validate and update permitted field |

Do not infer behavior blindly from the HTTP method. Document semantics explicitly in the API contract and test them. For PATCH, apply only keys that are actually present and in the allowlist; do not merge arbitrary payloads.

### 7.1. Non-overposting PATCH example

```ts
const ProfilePatchInput = z.object({
  displayName: z.string().trim().min(1).max(80).optional(),
  bio: z.string().max(500).nullable().optional()
}).strict();

async function patchProfile(rawBody: unknown, principal: Principal) {
  const parsed = ProfilePatchInput.safeParse(rawBody);
  if (!parsed.success) throw new BadRequestError('invalid patch fields');

  const input = parsed.data;
  const changes: Partial<Profile> = {};

  if (Object.hasOwn(input, 'displayName')) {
    changes.displayName = input.displayName;
  }
  if (Object.hasOwn(input, 'bio')) {
    changes.bio = input.bio;
  }

  return profileService.updateOwnedProfile(principal, changes);
}
```

This example demonstrates mapping only schema-permitted fields while preserving field presence semantics. Clarify whether the schema/runtime preserves `undefined` properties; JSON on the wire cannot represent `undefined`. If `bio: null` means clear, the service must implement those exact semantics. `profileService` must still look up the resource within the principal's scope and check permissions before writing.

### 7.2. Do not apply defaults to overwrite missing fields in PATCH

A common bug is parsing a PATCH request with a DTO that specifies defaults, then merging the entire result onto the entity. Missing fields can then receive default values and overwrite existing data. For PATCH, defaults should only apply when explicitly defined by the contract; normally, absent means no change.

## 8. Unknown fields across JSON, forms, XML, and GraphQL

The allowlist principle applies regardless of transport format:

- **JSON:** use strict schemas or explicit mapping; never `Object.assign` the body onto an entity.
- **Form data:** bind only declared fields; reject duplicate names or unexpected fields per policy. Never trust hidden inputs.
- **XML:** XSD can define structure, yet DTO mapping and authorization are still required. A schema-valid element does not automatically become writable.
- **GraphQL:** input types constrain declared fields, yet resolvers must still enforce resource permissions and avoid mapping inputs directly onto entities containing privileged attributes.
- **Message queues/webhooks:** messages arriving from integrations remain untrusted input; verify source, schema/version, and field allowlists before updating data.

An API gateway may validate schemas or strip unknown fields, but the origin service must still enforce allowlists and authorization. The gateway is not the sole boundary because internal calls, background jobs, or other endpoints may bypass it.

## 9. ORMs, model binding, and persistence

ORMs map objects to databases, yet they do not inherently know which fields clients are permitted to modify. Features such as mass update, model binding, reflection mapping, or auto-mappers can turn a type-valid request into an overly broad update.

### 9.1. Never bind entities directly

Use request DTOs decoupled from persistence entities. Pass only validated and allowlisted fields into commands. Entities can hold server-owned fields that DTOs never expose.

In frameworks supporting attribute binding or field allowlists, such configurations can serve as an additional defense layer. However, understand framework semantics and do not rely on legacy annotations or global settings that could change. Dedicated DTOs with explicit mapping are generally easier to review.

### 9.2. Database constraints remain necessary

After mapping, the database should still enforce critical invariants using `NOT NULL`, `CHECK`, `UNIQUE`, foreign keys, and appropriate transactions. This does not replace API allowlists, but helps prevent malformed data via alternate write paths such as batch jobs, integrations, or internal services.

Never let clients directly control privilege or audit columns. If a legitimate operation must change `status` or `role`, route it through a dedicated command with authorization, workflow validation, and auditing instead of allowing arbitrary column updates.

### 9.3. Concurrency checks

If authorization or business rules depend on current state, checks and writes must occur within a transaction or via versioning/optimistic locking. If the resource changes state between validation and update, the request could otherwise write into an invalid state.

## 10. Distinguishing input overposting from output overexposure

Mass assignment is a write-side issue: clients can send unauthorized fields and modify internal data. A related read-side vulnerability is overexposure: the API returns more fields than the caller is authorized to view.

Never serialize an entire entity directly as a response. Use a dedicated response DTO allowlisting fields visible to the principal and endpoint. For example, an account response may include `displayName` and `email`, but never `passwordHash`, reset tokens, internal notes, or security metadata.

Request DTOs and response DTOs may differ. A field may be readable without being writable, or writable without being displayed to a given principal. Do not reuse a single entity/model across all operations just to write less code.

## 11. Testing mass assignment and unknown fields

Tests must prove that fields outside the allowlist cannot alter state, even when clients craft direct requests bypassing the UI.

| Test category | Request/condition | Expected outcome |
|---|---|---|
| Unknown field | Add `debugMode` or `unexpected` to request | Rejected or ignored per contract; not persisted |
| Privileged field | Add `role`, `isAdmin`, `permissions` | Cannot escalate privileges; rejected or ignored per policy |
| Ownership/tenant | Send a different `ownerId` or `tenantId` | Cannot transfer ownership or switch tenant |
| Audit fields | Send `createdAt`, `approvedBy`, `verifiedAt` | Server does not accept client values as authoritative |
| Financial fields | Send `balance`, `price`, `discountRate` | Values computed/verified server-side; not overposted |
| Nested object | Inject unknown field inside `preferences.security` or child object | Nested schema detects it; no arbitrary recursive merge |
| Array | Element with extra fields or cross-tenant resource | Validate each element and check permission on each resource |
| PATCH absent/null | Omit field, send `null`, send new value | Matches published preserve/clear/update semantics |
| Role boundary | Regular user sends admin-only field | Authorization rejects; entity unchanged |
| Direct API call | Craft request manually bypassing UI | Server enforces identical allowlist and authorization |
| API version | Legacy client sends new or deprecated field | Compatible behavior per version contract |
| Output DTO | Entity contains secrets/internal fields | Response contains only fields caller is permitted to view |
| Concurrency | Resource changes state mid-update | Transaction/version check blocks invalid state update |

### 11.1. Testing invariants before and after requests

For mass assignment tests, do not check only the HTTP status. Read back the entity or database after the request and verify server-owned fields are unchanged. For example, sending `role=admin` must leave the role untouched; sending another `tenantId` must not change the tenant; sending `approved=true` must not create an approval record.

Test both unknown-field rejection and contract-defined unknown-field ignoring. In both scenarios, verify the field is neither persisted, emitted in events, nor injected into caches.

### 11.2. Auditing and telemetry

You may log the endpoint, principal, request ID, rejected field names, and validation outcome. Do not log full payloads, passwords, tokens, payment details, or personal data. If attempts to submit privileged fields are detected, generate security events per operational policy without turning every client error into a critical alert.

## 12. Common implementation pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Binding body directly to entity | Client can overwrite internal fields | Use separate DTOs and allowlist mapping |
| Only hiding fields in the UI | Client crafts requests sending those fields | Enforce schemas and permissions on the server |
| Using one DTO for every endpoint | Fields valid in one operation leak into another | Per-command/version DTOs |
| Allowlisting only at top level | Nested objects/arrays still overpost | Recursively validate every object and element |
| Ignoring unknown fields while still merging body | Unknown fields can enter the entity | Parse schema then map fields explicitly |
| Letting clients supply `tenantId`/`ownerId` | IDOR or ownership transfer | Derive scope from principal and verify resource |
| Applying defaults for missing PATCH fields | Overwrites existing data | Keep absent/null/value semantics distinct |
| Serializing entities as responses | Leaks password hashes or internal metadata | Use response DTO allowlists |
| Relying solely on an API gateway | Alternate paths may bypass the gateway | Validate and authorize at the origin service |

## 13. Implementation checklist

- [ ] Each endpoint has its own operation-specific request DTO/schema.
- [ ] Unknown fields have a clear policy: reject or controlled ignore.
- [ ] Known non-writable fields are excluded from DTOs or rejected per contract.
- [ ] `Object.assign`, spread operators, or generic mappers are not used to merge requests into entities.
- [ ] Mapping from DTO to command/entity is explicit.
- [ ] Nested objects, arrays, and maps have recursive allowlists; counts and depth are bounded.
- [ ] `role`, `tenantId`, `ownerId`, audit fields, and privileged states come from server-side context/workflows.
- [ ] Authorization checks principal, action, resource, tenant, and field-level policy when needed.
- [ ] PUT/PATCH distinguish absent, `null`, and concrete values; defaults do not overwrite unintentionally.
- [ ] Database constraints and transactions protect critical invariants.
- [ ] Separate response DTOs prevent output overexposure.
- [ ] API gateway and origin service enforce compatible policies; never trust UI alone.
- [ ] Tests cover unknown fields, privileged fields, nested overposting, tenant boundaries, direct API calls, and concurrency.
- [ ] Logs record only necessary metadata, never payloads or secrets.

An unknown-field policy gives the server explicit handling for out-of-contract fields; field allowlisting defines exactly what data clients may submit; authorization governs whether a principal may act on specific resources and fields. By decoupling request DTOs from entities, mapping explicitly, validating nested objects, and keeping privileged fields server-side, applications prevent mass assignment and field overposting even when clients craft requests outside the UI.
