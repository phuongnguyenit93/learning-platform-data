# Response filtering without returning internal fields

An API response is a security boundary: any field sent to a client can be read, stored, shared, or inspected using the recipient's tools. The UI not displaying a field does not mean that field remains private. If a server directly serializes entities, database records, or internal objects, attributes such as `passwordHash`, `resetToken`, `internalNote`, `riskScore`, permission flags, or another tenant's data can accidentally appear in JSON.

Response filtering is the process of selecting the exact fields permitted to be returned for a specific endpoint, recipient type, and object. The safe approach is to construct a response DTO or projection using an allowlist, enforce read authorization at both object and property levels, and then serialize that DTO. Never rely on deleting a few known sensitive fields from a full object, because models evolve and add new fields that old filters do not know about.

This lesson falls within the scope of protecting untrusted data entering and leaving an application. The focus is preventing internal field leakage via APIs, handling nested objects and collections, applying field-level authorization, and testing actual responses across all data-output paths.

## Learning outcomes

After this lesson, developers will be able to:

- Explain why a response body is a security boundary.
- Distinguish database entities, domain models, and response DTOs.
- Use allowlists to select fields permitted for return.
- Apply authorization at the object and property levels.
- Filter nested objects, collections, and expanded data.
- Avoid directly serializing ORM entities or internal objects.
- Tailor responses by role, owner, and tenant.
- Prevent leaks via error responses, debug metadata, GraphQL, and caches.
- Test that forbidden fields are absent across every response path.

## 1. Why must responses be filtered?

An internal object typically holds more data than the client needs. For example, a user record might contain:

~~~json
{
  "id": "usr_1042",
  "displayName": "An",
  "email": "an@example.test",
  "passwordHash": "$argon2id$...",
  "resetToken": "opaque-secret",
  "role": "admin",
  "riskScore": 87,
  "internalNote": "Manual review required",
  "createdAt": "2026-10-03T08:00:00Z"
}
~~~

A public profile page may only need `id`, `displayName`, and avatar. The user's own profile endpoint may be permitted to return `email`. An admin endpoint may also need account status. There is never a reason to send `passwordHash`, `resetToken`, or `internalNote` in any response.

If the server returns the entire object and relies on the frontend to render only a few fields, the data has already left the server. Users can inspect the Network panel, call the API with an HTTP client, or read application state.

### 1.1 What consequences can leaking internal fields cause?

- Exposing credential hashes or tokens can aid account takeover.
- Exposing permissions, roles, or internal flags helps attackers map out authorization mechanisms.
- Exposing `internalNote`, `riskScore`, or moderation status can compromise decisions or privacy.
- Exposing `tenantId`, `ownerId`, or internal metadata can assist in resource enumeration.
- Exposing personal data beyond its intended purpose violates data minimization principles.
- Exposing internal relationships or nested objects can expand the attack surface.
- Exposing stack traces, query metadata, or deployment paths helps fingerprint system architecture.

Response filtering must be treated as a security control, not merely payload optimization or UI formatting.

## 2. Entities, domain models, and response DTOs

These three object types serve different purposes:

| Type | Purpose | Should it be serialized directly to the API? |
|---|---|---|
| Database entity | Maps records, relations, and persistence state | No |
| Domain model | Represents business rules and internal state | Usually no |
| Response DTO | Describes the exact data an endpoint is permitted to return | Yes, after checking permissions and schema |

A DTO is the endpoint's output contract. A DTO should contain only fields required for the specific use case and audience.

Example:

~~~ts
type PublicUserResponse = {
  id: string;
  displayName: string;
  avatarUrl: string | null;
};

function toPublicUserResponse(user: UserEntity): PublicUserResponse {
  return {
    id: user.id,
    displayName: user.displayName,
    avatarUrl: user.avatarUrl
  };
}
~~~

The mapper constructs a new object containing only permitted fields. Other attributes on the entity are never copied into the response.

### 2.1 Use allowlists instead of denylists

A dangerous approach is copying every field and deleting those known to be sensitive:

~~~ts
// Unsafe: the entity may gain new internal fields in the future.
const response = { ...user };
delete response.passwordHash;
delete response.resetToken;
delete response.internalNote;
~~~

This pattern easily misses new fields like `recoveryCode`, `mfaSecret`, or `fraudSignals`. When the model evolves, the response can expand inadvertently.

Use an explicit allowlist:

~~~ts
const response = {
  id: user.id,
  displayName: user.displayName,
  avatarUrl: user.avatarUrl
};
~~~

If the entity gains a new field, the mapper does not automatically expose it. This provides a fail-safe property when internal schemas change.

### 2.2 Do not rely on innocent-looking field names

A field does not need a secret-sounding name to be sensitive in a given context. For example:

- `accountStatus` may reveal an internal investigation.
- `lastLoginAt` may reveal activity patterns.
- `organizationId` may expose tenant structure.
- `isUnderReview` may influence user behavior.
- `featureFlags` may expose unreleased features.

Each endpoint must define its purpose, audience, and truly necessary field set. There is no universal public field list applicable across every API based solely on field names.

## 3. Object-level and property-level authorization

Response filtering must answer two separate questions:

1. Is the caller permitted to read this object?
2. If permitted to read the object, which properties is the caller permitted to read?

For instance, a user may be allowed to view a colleague's profile, yet not their personal email or support notes. Administrators may view additional fields needed for their duties. Permission to read an object does not automatically grant permission to read all of its properties.

### 3.1 Check the object first

Before constructing a response, verify the caller has permission to read the resource:

- Verify identity.
- Check tenant or organization scope.
- Check owner, relationship, or policy.
- Check resource state.
- Enforce permissions per endpoint and action.

Do not check only whether the user is logged in. An authenticated user may still request an object belonging to another tenant or person.

### 3.2 Filter properties according to policy

Once the object is authorized for reading, select fields according to permissions:

~~~ts
type Viewer = {
  userId: string;
  tenantId: string;
  permissions: Set<string>;
};

type AccountResponse = {
  id: string;
  displayName: string;
  email?: string;
  accountStatus?: "active" | "suspended";
};

function toAccountResponse(
  account: AccountEntity,
  viewer: Viewer
): AccountResponse {
  const isOwner = viewer.userId === account.userId;
  const canReadEmail =
    isOwner || viewer.permissions.has("account:read-email");
  const canReadStatus =
    viewer.permissions.has("account:read-status");

  const result: AccountResponse = {
    id: account.id,
    displayName: account.displayName
  };

  if (canReadEmail) {
    result.email = account.email;
  }

  if (canReadStatus) {
    result.accountStatus = account.status;
  }

  return result;
}
~~~

This example illustrates property-level policy. In production systems, verify tenant scope and object-read permission before calling the mapper. Permissions must be evaluated from verified server-side identity and policy, never from roles or permissions sent by the client.

### 3.3 Hidden, `null`, or rejected fields?

The contract must define how to represent properties a caller is not permitted to read:

- Omit the field from the response.
- Return `null` if `null` carries clear business semantics and leaks no information.
- Return an error if the endpoint requires that field to complete the operation.
- Use a separate DTO for a different audience or permission tier.

Do not arbitrarily alternate between missing and `null`. Clients may interpret those two states differently; sometimes knowing a field exists while masked already leaks metadata. For sensitive fields, omitting the field entirely is usually preferable if the contract allows it.

Do not return placeholders like `"***"` for secrets if the client has no need to know the secret field exists. Do not return masked values that still reveal length or partial content unless explicitly required by the product.

## 4. Nested objects and collections must also be filtered

A response may hide sensitive fields at the root yet leak them through nested objects.

Example:

~~~json
{
  "id": "order_100",
  "status": "paid",
  "customer": {
    "id": "usr_1042",
    "displayName": "An",
    "email": "an@example.test",
    "internalRiskScore": 87
  },
  "items": [
    {
      "productId": "prd_7",
      "name": "Keyboard",
      "supplierCost": 42
    }
  ]
}
~~~

An order details endpoint may need the customer `displayName` and product `name`, yet neither `internalRiskScore` nor `supplierCost`.

Rules:

- Every nested object has its own DTO.
- Every element in a collection must pass through the corresponding mapper/policy.
- Never auto-serialize ORM relations.
- Never return an entire child entity simply because the parent was authorized for reading.
- Inspect fields inside pagination metadata, aggregates, and expanded relations.
- Limit depth and the number of expandable relations.

### 4.1 Mapper for nested responses

~~~ts
type OrderResponse = {
  id: string;
  status: string;
  customer: {
    id: string;
    displayName: string;
  };
  items: Array<{
    productId: string;
    name: string;
    quantity: number;
  }>;
};

function toOrderResponse(order: OrderEntity): OrderResponse {
  return {
    id: order.id,
    status: order.status,
    customer: {
      id: order.customer.id,
      displayName: order.customer.displayName
    },
    items: order.items.map((item) => ({
      productId: item.product.id,
      name: item.product.name,
      quantity: item.quantity
    }))
  };
}
~~~

This example returns neither `supplierCost`, customer `email`, nor internal fields. If certain callers are allowed to view additional fields, use explicit policies and clearly named DTO variants rather than serializing entities.

### 4.2 Collections and pagination

List responses must filter every item before serialization. Never filter only a sample record or root fields.

Beyond `items`, evaluate:

- Does `totalCount` reveal the count of another tenant's resources?
- Does `nextCursor` contain internal IDs or metadata?
- Do facets and aggregates reflect data the caller is not authorized to view?
- Do error items in bulk responses contain raw inputs or internal keys?
- Does `include`/`expand` expand relations outside authorization?

Pagination queries and aggregates must apply the exact same tenant/authorization scope as the item list. Never filter items after computing `totalCount` across the entire dataset if that count itself is sensitive.

## 5. Never directly serialize ORM entities

Many ORMs or frameworks automatically serialize enumerable properties, relations, getters, or fields marked as exposed. Behavior depends on the library and configuration.

Risks:

- New fields appear automatically when entities are extended.
- Lazy relations trigger unexpected queries or leak additional objects.
- Getters execute computations or access internal data.
- Decorators or serialization groups are misconfigured.
- Entities contain circular references or ORM metadata.
- Fields can be injected into JSON via `toJSON` or custom serializers.
- Object spreads copy unintended attributes.

The safe pattern is mapping to an explicit DTO before calling the response serializer. If using a serializer framework with groups/expose decorators, treat that configuration as a security policy and test it at runtime. Never rely on isolated decorators without checking inheritance, nested transformations, and default exposure.

### 5.1 Database-level projection

If an endpoint needs only three fields, select just those three fields in the query:

~~~ts
const user = await prisma.user.findUnique({
  where: { id: userId },
  select: {
    id: true,
    displayName: true,
    avatarUrl: true
  }
});
~~~

Projection reduces internal data loaded into the response layer and reduces the risk of accidentally returning other fields. However, query projection does not replace authorization. Query conditions must still restrict tenant/owner, and the caller must be authorized to read the resource.

Never select sensitive fields hoping a mapper will always drop them unless there is a business need. Data minimization across the database, service, and response layers reduces mistakes.

## 6. Field-level authorization is more than a role check

A single role can encompass many distinct permissions. If code checks only `role === "admin"`, policies become coarse and hard to scale.

Prefer action-based or policy-based permissions:

- `account:read-public-profile`
- `account:read-email`
- `account:read-security-state`
- `order:read-financial-details`
- `support:read-internal-note`

Permission names are illustrative; the actual model should fit your system. Permissions may depend on:

- Role.
- Ownership.
- Tenant or organization.
- Relationship between viewer and object.
- Resource state.
- Purpose of use.
- Authorized support or investigation context.
- Duration and scope of temporary access.

Never let clients pass `permissions` or `roles` to govern responses. The server derives identity from verified sessions/tokens and evaluates policy from trusted sources.

### 6.1 Avoid overly broad privileges for admin endpoints

Admin endpoints may need internal fields, yet that does not mean every administrator needs every field. Divide permissions by duty and return the minimum necessary fields.

Examples:

- Support agents can view shipping status and masked emails.
- Fraud analysts can view risk indicators for assigned cases.
- System administrators can manage configurations without viewing private content.
- Auditors can inspect audit metadata without accessing secrets or credentials.

Separate permission to view a field from permission to modify a field. Having permission to update status does not necessarily entail permission to read all sensitive metadata.

## 7. Response filtering in multi-tenant systems

In multi-tenant systems, every object and property may belong to a tenant scope. Leaks often occur when responses pull relations or aggregates outside the current tenant.

Ensure:

- Queries filter by the authenticated tenant scope.
- Nested relations are also tenant-scoped.
- `tenantId` from a request is never treated as proof the caller belongs to that tenant.
- DTOs omit internal tenant metadata if clients do not need it.
- Search results, counts, exports, and bulk responses enforce the same policy.
- Cache keys and ETags do not mix data across tenants.
- Background jobs and webhooks also apply output filtering.

A query fetching an order by ID and serializing both customer and supplier can pull data from a cross-tenant relation if that relation goes unchecked. Authorization must traverse the entire object graph expanded by the response.

### 7.1 Do not turn field hiding into an existence oracle

Sometimes a caller must not know whether an object or property exists at all. If an API returns different errors for non-existent objects versus existing-but-forbidden objects, responses can create an oracle for enumerating IDs or states.

Depending on the threat model, use a uniform response such as `404` for resources that must not be disclosed. This decision must align with the API contract, auditing, and UX. Never apply a blanket rule across all systems without assessing what information is leaked.

## 8. Response schemas and API contracts

Every endpoint should have an explicit response schema. The schema describes fields, types, nullability, formats, and nested relations permitted in output.

Example:

~~~json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["id", "displayName"],
  "properties": {
    "id": {
      "type": "string"
    },
    "displayName": {
      "type": "string",
      "maxLength": 80
    },
    "avatarUrl": {
      "type": ["string", "null"],
      "format": "uri"
    }
  }
}
~~~

A strict schema with `additionalProperties: false` helps detect out-of-contract fields during testing or contract validation. However, a schema does not filter data by itself if the application still serializes entities and skips validation. Build the DTO first, then validate the response against the schema.

### 8.1 Versioning and response changes

When adding a new field:

- Determine whether the field is public to all callers or restricted to certain permissions.
- Update the DTO and schema per version.
- Assess backward compatibility.
- Avoid inadvertently expanding fields in shared responses.
- Test old and new clients.
- Do not add internal fields to a response merely because the database model gained a column.

New fields are not safe to expose by default. Security review should examine data classification, audience, and purpose.

## 9. Serialization is not response filtering

`JSON.stringify` or framework serializers convert objects into JSON. They do not inherently know which fields are authorized for disclosure.

Misleading mechanisms:

- `JSON.stringify` omits certain values like `undefined`, yet this is not a security policy.
- `toJSON` can customize representation, yet should not be the sole layer enforcing permissions.
- Exclude/expose decorators depend on configuration and inheritance.
- ORM `select` works only if the query genuinely restricts fields.
- `private` fields in TypeScript do not prevent data from existing on runtime objects.
- Minification does not remove fields from responses.

Proper order:

1. Authenticate the caller.
2. Fetch the object within tenant/owner scope.
3. Verify object-read permission.
4. Select fields per policy.
5. Construct a new DTO.
6. Validate against the response schema if applicable.
7. Serialize with a standard JSON serializer.
8. Send the response with appropriate headers and cache policies.

Never serialize an entity and then run a JSON string filter to strip field names. Filtering must happen on the data structure prior to serialization.

## 10. Leak paths outside the main response body

Internal fields can leak through many response paths:

- Error responses and validation details.
- Debug endpoints, health endpoints, or diagnostics.
- Headers such as `Location`, `Link`, or custom metadata.
- GraphQL resolvers and nested fields.
- WebSocket messages or server-sent events.
- CSV/PDF exports.
- Webhook payloads.
- Bulk operation results.
- Pagination cursors and aggregates.
- Cached responses, ETags, or metadata.
- Search suggestions and autocomplete.
- File metadata and `Content-Disposition` filenames.

Inventory every data egress path, not just REST JSON endpoints. The same DTO may be reused across multiple transports, yet audience policy must be evaluated for each destination.

### 10.1 Error responses

Never return stack traces, SQL, filesystem paths, tokens, or internal objects in errors.

Safe error response example:

~~~json
{
  "code": "request_failed",
  "message": "Unable to complete the request.",
  "requestId": "req_82b1d4"
}
~~~

Technical details are written to controlled internal logs tagged with `requestId`. Never embed raw exception objects in responses.

### 10.2 Exports and webhooks

Exports often contain more records and fields than screen APIs. Use dedicated export DTOs, enforce column-level permissions, and apply tenant scope before generating files.

Webhook payloads are also outputs sent to external systems. Send only fields agreed upon in the event schema. Never serialize raw database entities into webhooks merely because the consumer is an internal system or trusted partner.

## 11. GraphQL and field selection

GraphQL lets clients pick fields in queries, yet a selection set is not an authorization policy. If a resolver returns internal objects or nested resolvers omit permission checks, clients can query sensitive fields.

Requirements:

- Enforce permissions in resolvers or the data access layer at object/property levels.
- Never expose sensitive fields simply because they exist on the model.
- Check nested relations and individual field resolvers.
- Bound query depth, complexity, and item counts.
- Prevent aliases or fragments from bypassing policies.
- Maintain tenant scope inside data loaders and batch resolvers.
- Test introspection/schema exposure per policy.

If a field is admin-only, the resolver must verify the caller's permissions even when the client crafts a custom query. Hiding fields from the UI or omitting them from frontend queries is not a security control.

## 12. Caches, ETags, and response variation

Responses that vary by user, role, or tenant can leak if caches are not partitioned properly.

For example, user A is allowed to see `email`, while user B can only see `displayName`. If a CDN or reverse proxy caches A's response and serves it to B under the same URL without an appropriate cache key, `email` leaks.

Rules:

- Personalized or permission-dependent responses typically require `private` or `no-store` as appropriate.
- Never use shared caches for per-user data unless cache keys partition safely.
- `Vary` headers must reflect all factors that alter representation when shared caching is used.
- Do not rely blindly on `Vary: Cookie` without understanding cache/CDN behavior.
- ETags must bind to the appropriate representation and permissions.
- When permissions change, caches must be invalidated or expire per policy.
- Do not let conditional requests disclose a representation the caller is no longer authorized to read.

Test through your CDN/reverse proxy, not solely against the application server directly. Caching can become a leak path even when mappers are correct.

## 13. Logs, telemetry, and tracing are also outputs

Response filtering does not stop at the HTTP body. Data may be forwarded to logging, monitoring, analytics, or tracing.

Do not log by default:

- Passwords, password hashes, or reset tokens.
- Session cookies, bearer tokens, or API keys.
- Payment credentials or sensitive data.
- Internal notes or risk indicators unnecessary for operations.
- Full request/response bodies.
- Personal fields exceeding observability needs.

Use log field allowlists, redaction, and retention policies. Structured logging helps control individual attributes. Inspect trace attributes, exception contexts, and telemetry exporters as well.

Do not let clients send fields named like internal log metadata and write them straight into logs. Logged data also requires size limits and control-character handling.

## 14. Endpoint example using DTO allowlisting

Suppose an endpoint returns an account profile. The account owner may see `email`; public viewers may only see `displayName` and `avatarUrl`.

~~~ts
type UserEntity = {
  id: string;
  tenantId: string;
  displayName: string;
  avatarUrl: string | null;
  email: string;
  passwordHash: string;
  resetToken: string | null;
  internalNote: string | null;
};

type PublicProfileResponse = {
  id: string;
  displayName: string;
  avatarUrl: string | null;
};

type OwnProfileResponse = PublicProfileResponse & {
  email: string;
};

async function getProfile(
  targetUserId: string,
  viewer: AuthenticatedViewer
): Promise<PublicProfileResponse | OwnProfileResponse> {
  const user = await userRepository.findById(targetUserId);

  if (!user || user.tenantId !== viewer.tenantId) {
    throw new NotFoundError();
  }

  const canReadObject =
    viewer.userId === user.id ||
    viewer.permissions.has("profile:read");

  if (!canReadObject) {
    throw new NotFoundError();
  }

  const base: PublicProfileResponse = {
    id: user.id,
    displayName: user.displayName,
    avatarUrl: user.avatarUrl
  };

  if (viewer.userId === user.id) {
    return {
      ...base,
      email: user.email
    };
  }

  return base;
}
~~~

In this example:

- Tenant scope is checked before returning data.
- Object-level authorization is evaluated.
- Responses are constructed from allowlists.
- `passwordHash`, `resetToken`, and `internalNote` are never copied.
- `email` appears only in the account owner's response.

If an endpoint must return multiple response shapes, use separate mappers per audience. Never return a single oversized object and ask the frontend to hide fields.

## 15. Testing response filtering

Tests must prove that forbidden fields are absent at every level and across every response path.

### 15.1 Caller-by-field matrix

| Caller | Public profile | Email | Internal note | Security metadata |
|---|---|---|---|---|
| Anonymous | May view | No | No | No |
| Owner user | Yes | Yes if contract permits | No | Permitted fields only |
| Same-tenant user | Per policy | Usually no | No | No |
| Cross-tenant user | No | No | No | No |
| Support agent | Per duty | May be masked | Only when authorized | Per case |
| Security admin | Per dedicated permission | Per policy | Per policy | Per dedicated permission |

Actual matrices must be derived from product policy. Never rely on role names as the sole proof; test ownership, tenant, and resource state.

### 15.2 Testing field absence

Do not verify only that allowed fields are present. Assert that forbidden fields are absent:

~~~ts
expect(response.body).toEqual({
  id: "usr_1042",
  displayName: "An",
  avatarUrl: null
});

expect(response.body).not.toHaveProperty("passwordHash");
expect(response.body).not.toHaveProperty("resetToken");
expect(response.body).not.toHaveProperty("internalNote");
~~~

For nested objects:

~~~ts
expect(response.body.customer).not.toHaveProperty("riskScore");
expect(response.body.items[0]).not.toHaveProperty("supplierCost");
~~~

Check `null`, `undefined`, newly added entity fields, and lazy-loaded relations as well.

### 15.3 Integration and contract tests

- Call actual endpoints with each role/owner/tenant.
- Inspect responses after middleware, interceptors, and serializers.
- Check error responses, pagination, exports, and bulk endpoints.
- Check GraphQL nested resolvers if applicable.
- Verify caches/CDNs do not mix representations.
- Validate webhook and event schemas.
- Compare responses against JSON Schema/OpenAPI contracts.
- Use fixtures containing dummy secrets to detect accidental exposure.
- Run tests whenever new fields are added to entities.
- Ensure no response contains tokens or credential patterns.

Snapshot tests can help, yet do not replace security assertions. Auto-updated snapshots can inadvertently accept newly leaked sensitive fields. Explicit field-prohibition tests and reviews of all schema changes are required.

## 16. Common implementation pitfalls

- **Directly serializing entities:** internal fields automatically appear in JSON.
- **Using denylists to delete a few fields:** misses newly added properties.
- **Hiding fields in the frontend:** data has already been sent to the browser.
- **Assuming `JSON.stringify` filters:** serializers only turn objects into JSON.
- **Checking only the root object:** nested relations still leak.
- **Allowing object reads then returning all properties:** omits field-level authorization.
- **Trusting client-sent roles:** callers can escalate their own privileges.
- **Filtering list items without filtering `totalCount`/facets:** aggregates can leak data.
- **Sharing one DTO between public and admin endpoints:** easily overexposes or lacks policy checks.
- **Relying on decorators without testing:** inheritance and nested serialization may behave unexpectedly.
- **Leaving GraphQL resolvers unrestricted:** clients can request hidden fields.
- **Failing to partition caches by permission:** one user's response can be served to another.
- **Logging full responses:** sensitive fields still leave the service.
- **Not testing errors/exports/webhooks:** secondary output paths can bypass main mappers.

## 17. Pre-release checklist

- [ ] Each endpoint has an explicit response DTO or projection.
- [ ] Database entities and domain objects are never serialized directly.
- [ ] Mappers use allowlists, never copy-all-then-delete.
- [ ] Object-level authorization is checked before returning data.
- [ ] Property-level authorization is enforced according to caller and purpose.
- [ ] Roles/permissions come from trusted server-side identity and policies.
- [ ] Nested objects, array items, and expanded relations have dedicated DTOs.
- [ ] Pagination metadata, aggregates, and cursors do not leak out-of-scope data.
- [ ] Query projections select only necessary fields where appropriate.
- [ ] JSON Schema/OpenAPI describes the response contract and is tested.
- [ ] Serializers, decorators, and `toJSON` do not automatically expand fields.
- [ ] Error responses contain no stack traces, SQL, tokens, or internal paths.
- [ ] GraphQL, WebSockets, exports, and webhooks have dedicated output policies.
- [ ] Caches/ETags/CDNs do not mix responses across users, roles, or tenants.
- [ ] Logs, tracing, and analytics use allowlists/redaction.
- [ ] Tests verify field absence at root and nested levels.
- [ ] Tests cover roles, owners, tenants, and resource states.
- [ ] Regression tests run when fields are added to entities/schemas.
- [ ] No credentials or internal fields appear in actual responses.

## Conclusion

Response filtering keeps internal data from leaving the server by explicitly selecting fields permitted for each endpoint and caller. Construct new DTOs using allowlists, check object- and property-read permissions, filter nested objects and collections, and only then serialize. Never serialize entities directly, never rely on the frontend to hide fields, and never use brittle denylists. Inspect secondary response paths such as errors, exports, GraphQL, webhooks, caches, and logs. Tests must confirm sensitive fields are absent at every level, even as models expand. Minimizing output by purpose reduces data leakage and keeps the API contract clear.
