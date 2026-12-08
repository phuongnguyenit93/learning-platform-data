# Hiding Internal Fields from Response Serialization

In the **Property authorization** chapter of the `SECURITY_API_SECURITY` module, property-level data protection does not stop at checking whether a caller may access an object. The API must also decide **which fields of that object are allowed to appear in the response**. A user may have permission to view an employee profile, yet must not view salary, internal notes, recovery tokens, or operational metadata. If the server serializes the entire entity and returns it, those fields can leak even if the UI does not display them.

Response serialization is the final boundary before data leaves the service. Secure design selects the data permitted for each use case and principal, then converts it into a dedicated response model. Do not rely on the frontend to hide fields, do not treat obscure field names as protection, and do not assume persistence entities can serve as API responses.

## 1. Why must response fields be controlled?

An object in the database usually contains more information than the client needs. For example, `UserEntity` might include:

| Field | Storage purpose | Should it be returned to a regular client? |
|---|---|---|
| `id` | User identifier | Possibly, if needed by the use case |
| `displayName` | Display name | Usually yes |
| `email` | Email address | Depends on permissions and purpose |
| `passwordHash` | Password verification | Never |
| `resetTokenHash` | Account recovery flow | Never |
| `mfaSecret` | Multi-factor authentication secret | Never |
| `tenantId` | Internal data scope | Only when required by contract and permissions |
| `roleAssignments` | Role relationships | Return only permitted representation |
| `riskScore` | Anti-fraud signal | Authorized internal flows only |
| `createdAt` | Creation timestamp | Depends on contract |
| `deletedAt` | Soft-delete state | Usually not returned directly |

Even fields that are not authentication secrets can be sensitive. `tenantId`, moderation flags, investigation status, internal notes, version numbers, data sources, or operational metadata can allow callers to infer system structure or another party's information.

An overly broad response causes several problems:

- **Information disclosure:** leaking personal data, secrets, tenant information, or internal state.
- **Property-level authorization failure:** a user allowed to view an object can also view properties they are not authorized to access.
- **Expanded attack surface:** clients learn extra IDs, states, configurations, or relationships useful for probing other endpoints.
- **Unintended compatibility coupling:** when a field is added to an entity, the API accidentally publishes it without a contract review.
- **Inconsistent data control:** multiple endpoints serialize the same entity differently, causing inconsistent policies.

The principle to apply is **response allowlisting**: each use case includes in the response only explicitly defined fields. If a field is not published in the response contract, it is not serialized by default.

## 2. Classify fields before designing responses

Before writing DTOs or serializers, catalog fields and classify them by purpose, sensitivity, data subject, and authorized reader roles.

| Field group | Examples | Recommended handling |
|---|---|---|
| Public | Product name, public description | Return per contract |
| Personal | Email, phone number, address | Return only with proper purpose and permission; consider masking |
| Authentication secrets | Password hash, API key, refresh token, MFA secret | Never serialize into API responses |
| Internal business | Internal note, risk score, moderation state | Return only to authorized roles and use cases |
| Technical / operational | Stack trace, SQL, internal host, debug flag | Never return in public responses |
| Administrative metadata | Tenant ID, owner ID, audit actor, soft-delete marker | Publish only if required by contract and permissions |

Classification must account for nested fields, collections, maps, and referenced objects. An `OrderResponse` might not expose `customer.passwordHash` at the top level, yet accidentally serialize the entire `customer` inside a nested object.

Specify for each endpoint:

- Which fields are returned to any principal authorized to read the object.
- Which fields require additional permissions or specific roles.
- Which fields must be masked, such as showing only part of a phone number.
- Which fields must never appear in responses.
- Which fields are computed by the server rather than taken directly from the entity.
- Which fields are returned only in specialized flows, such as admin screens or data exports.

Avoid a blanket label like "admin sees everything." Administrative roles also require explicit scope and purpose. Permission to read a profile does not automatically include permission to read credentials, integration secrets, or investigation data.

## 3. Separate persistence entities from response DTOs

### 3.1. Do not serialize entities directly

The following example creates risk because the response depends on every field of the entity:

```java
@RestController
@RequestMapping("/v1/users")
class UserController {
    private final UserRepository users;

    @GetMapping("/{id}")
    UserEntity getUser(@PathVariable UUID id) {
        return users.findById(id).orElseThrow();
    }
}
```

If the entity contains `passwordHash`, `mfaSecret`, `internalNote`, or fields added later, the serializer may output them in JSON. Annotations may hide current fields, but the entity still combines persistence concerns, ORM relationships, and API behavior in a single type. That makes review and change control harder.

Create a dedicated response DTO instead:

```java
public record UserSummaryResponse(
        UUID id,
        String displayName,
        String avatarUrl
) {}
```

The controller or service maps the entity to the chosen DTO:

```java
@GetMapping("/{id}")
UserSummaryResponse getUser(@PathVariable UUID id) {
    UserEntity user = users.findById(id).orElseThrow();
    return new UserSummaryResponse(
            user.getId(),
            user.getDisplayName(),
            user.getAvatarUrl()
    );
}
```

The DTO acts as a reviewable allowlist: only the three declared fields are emitted in the response. When new fields are added to the entity, the response does not automatically change.

### 3.2. Create DTOs per use case

An entity does not have to map to just one response DTO. The same `User` can have different representations:

```java
public sealed interface ProfileResponse
        permits PublicProfileResponse, OwnProfileResponse, SupportProfileResponse {
}

public record PublicProfileResponse(
        UUID id,
        String displayName,
        String avatarUrl
) implements ProfileResponse {}

public record OwnProfileResponse(
        UUID id,
        String displayName,
        String email,
        String phone,
        String avatarUrl,
        Instant createdAt
) implements ProfileResponse {}

public record SupportProfileResponse(
        UUID id,
        String displayName,
        String emailMasked,
        String accountStatus
) implements ProfileResponse {}
```

`PublicProfileResponse` serves public profiles; `OwnProfileResponse` is used when users view their own data; `SupportProfileResponse` is for authorized support use cases and returns only needed information. Do not build one giant DTO containing every field and rely on each controller remembering to strip sensitive fields.

DTO names should reflect the use case or audience, not just the database table name. That helps reviewers understand why each field appears and which endpoints are allowed to use that representation.

### 3.3. Explicit mapping

Explicit mapping makes it obvious which data leaves the entity:

```java
public final class UserResponseMapper {
    private UserResponseMapper() {}

    public static PublicProfileResponse toPublicProfile(UserEntity user) {
        return new PublicProfileResponse(
                user.getId(),
                user.getDisplayName(),
                user.getAvatarUrl()
        );
    }

    public static OwnProfileResponse toOwnProfile(UserEntity user) {
        return new OwnProfileResponse(
                user.getId(),
                user.getDisplayName(),
                user.getEmail(),
                user.getPhone(),
                user.getAvatarUrl(),
                user.getCreatedAt()
        );
    }
}
```

With automated mapping frameworks, configure them to ignore undeclared fields by default or map only explicitly permitted fields. Avoid "map all matching field names" configurations that rely on developers remembering to exclude sensitive fields. If using MapStruct, consider `unmappedTargetPolicy = ERROR` and explicit mappings; intentional mappings and target DTOs still need review.

## 4. Apply property authorization before serialization

Allowlist DTOs prevent entities from leaking fields automatically, but some fields may only be returned to certain principals. In those cases, check permissions before building the representation.

For example: any user may view a public profile; the profile owner may view their full email; a support agent with a specific grant may view only a masked email.

In the example below, `principal.tenantId()` must be a tenant context verified by the server from the token/session and membership. Never take this value directly from query parameters, path variables, or the request body and attach it to the principal.

```java
public UserProfileResponse getProfile(UUID targetUserId, CurrentPrincipal principal) {
    UserEntity target = users.findByIdAndTenantId(targetUserId, principal.tenantId())
            .orElseThrow(() -> new ResourceNotFoundException("User not found"));

    boolean isOwner = target.getId().equals(principal.id());
    boolean canViewSupportContact = policy.canViewMaskedContact(principal, target);

    String email = null;
    if (isOwner) {
        email = target.getEmail();
    } else if (canViewSupportContact) {
        email = maskEmail(target.getEmail());
    }

    return new UserProfileResponse(
            target.getId(),
            target.getDisplayName(),
            email
    );
}
```

This example illustrates per-field decisions; the actual contract must define whether unauthorized fields are omitted, returned as `null`, or trigger an error. Do not let individual endpoints choose conflicting semantics.

### 4.1. Omit, null, or mask?

The three representations carry different meanings:

| Handling | Response | When appropriate |
|---|---|---|
| Omit | Key `email` is absent | The field is outside the principal's representation, or existence/permission should not be revealed |
| Null | `"email": null` | The contract defines the field as present but no value is provided |
| Mask | `"email": "a***@example.test"` | The caller is permitted partial information for verification or support |

Do not use `null` carelessly: clients may interpret `null` as genuinely missing data. Do not use masking as a substitute for authorization when even partial data must not be disclosed. Omitting fields can make the schema role-dependent; in that case, OpenAPI should clearly document the variants or use separate response schemas.

For sensitive fields, default-deny is the right approach: add a field only when policy allows it. Never return fields by default and attempt to delete them when an unauthorized principal is detected.

### 4.2. Checking permissions on nested fields

Example order response with `customer` and `payment`:

```json
{
  "id": "ord_123",
  "status": "PAID",
  "customer": {
    "displayName": "An Nguyen"
  },
  "payment": {
    "method": "CARD",
    "last4": "4242"
  }
}
```

Do not put entire `CustomerEntity` or `PaymentEntity` instances inside nested properties. Create dedicated nested DTOs and check permissions on each field group. For example, an order viewer may see the recipient's name and payment method, but must not see the billing address, internal transaction reference, or authentication data.

Collections must also be filtered by permission. If a response includes a list of comments, map only the comments the principal is allowed to view; never fetch all of them and hide some in the frontend. If filtering changes the count or pagination, the contract must define totals based on the dataset visible to the caller.

## 5. Controlling Jackson and Spring mechanisms

Java/Spring commonly uses Jackson for JSON serialization. Jackson offers several mechanisms to hide or select fields, each with its own semantics. They should support DTO design, not replace it.

### 5.1. `@JsonIgnore`

Fields can be marked to prevent serialization:

```java
public class UserEntity {
    private UUID id;
    private String displayName;

    @JsonIgnore
    private String passwordHash;

    @JsonIgnore
    private String mfaSecret;
}
```

This is a useful defense-in-depth layer for secrets that must never appear in JSON. However, annotations on an entity do not guarantee that every serializer, mapper, log, or export respects them. Moreover, `@JsonIgnore` can also affect deserialization depending on configuration and placement. Never use it as the sole mechanism to produce different representations per role.

For password hashes, secrets, token hashes, and private keys, it is best never to include them in any response DTO at all. You may keep `@JsonIgnore` as an extra safeguard in case an entity is accidentally serialized.

### 5.2. `@JsonView`

`@JsonView` allows selecting groups of properties:

```java
public class UserViews {
    public interface Public {}
    public interface Owner extends Public {}
}

public class UserResponse {
    @JsonView(UserViews.Public.class)
    public UUID id;

    @JsonView(UserViews.Public.class)
    public String displayName;

    @JsonView(UserViews.Owner.class)
    public String email;
}
```

A controller can select a view for an endpoint:

```java
@GetMapping("/{id}/public")
@JsonView(UserViews.Public.class)
UserResponse publicProfile(@PathVariable UUID id) {
    return service.getProfile(id);
}
```

`@JsonView` is a serializer-layer field selector, not an authorization engine. The view must be chosen only after the server has verified the principal and policy. Jackson's default behavior for unannotated fields must also be understood; under certain configurations, fields without a view annotation are still serialized. Do not place secrets in an object assuming views will always hide them.

When roles and field conditions become complex, explicit DTOs are usually easier to review than nested views. If using views, write tests verifying the exact fields emitted by each view.

### 5.3. `@JsonFilter` and custom serializers

Jackson filters or custom serializers can be useful when fields are selected dynamically by policy. However, dynamic logic must be default-deny, thoroughly tested, and independent of client-supplied headers. Avoid building a generic filter that lets clients pass arbitrary field lists like `?fields=passwordHash,tenantId`; if field selection exists, the server must intersect the requested list with the allowlist and the principal's permissions.

Custom serializers must also check nested objects, collections, and subtypes. A serializer that is safe at the parent level may accidentally invoke the default serializer for a nested entity and expose fields.

### 5.4. `@Transient` is not a response security control

In JPA, `@Transient` typically means a property is not persisted by the persistence provider. It does not mean Jackson will omit that property. Likewise, Java's `transient` keyword, `@JsonIgnore`, and persistence annotations have distinct semantics. Never infer serialization behavior from database annotations.

## 6. Beware of leak sources beyond direct fields

### 6.1. Getters and computed properties

Jackson can serialize properties through getters. A getter such as `getInternalStatus()` or `isPrivileged()` can expose data even when the backing field is not public. Review getters, record components, field/method annotations, and `ObjectMapper` visibility settings.

Computed properties must also be reviewed. For instance, `getCanRefund()` may reveal internal policy or state not meant for the client. Expose computed fields only when required by the contract and permitted by policy.

### 6.2. Maps and dynamic attributes

A `Map<String, Object> metadata` field or `@JsonAnyGetter` can inject uncontrolled key/value pairs into responses. Do not pass raw internal metadata directly to JSON. Filter by a key allowlist, data types, size, and policy; better yet, convert to a structured DTO if the schema is known.

If dynamic data comes from plugins or partners, treat it as untrusted. Limit depth, key count, and size; prevent metadata from overriding standard fields such as `id`, `tenantId`, or `permissions`.

### 6.3. ORM relationships and lazy loading

Serializing an entity with JPA relationships can pull in nested entities, lazy proxies, circular references, or unintended queries. Using DTO projections or use-case-specific fetches prevents the serializer from traversing the entity graph. Never enable serialization of entire relationships merely to work around lazy-loading exceptions.

### 6.4. Polymorphism and subtypes

If a response contains a base type with multiple subtypes, control which subtypes are serialized along with subtype-specific fields. Do not allow input data to select arbitrary internal classes or type names. Use an allowlist of subtypes and dedicated response DTOs for public variants.

### 6.5. Error responses and headers

Internal fields can leak through error objects, headers, or metadata rather than only the main response body. Never return stack traces, raw exception messages, SQL, file paths, internal hostnames, access tokens, or configurations. Headers like `Server`, debug headers, and diagnostic details must follow deployment security policy.

## 7. Full example: role-based profile response

Suppose an API has three use cases: viewing a public profile, viewing one's own profile, and customer support. The entity may hold broad data:

In this example, `principal.tenantId()` is the tenant verified in the security context; the repository uses this tenant to scope the object before policy decides which fields are returned.

```java
@Entity
public class UserEntity {
    @Id
    private UUID id;
    private String displayName;
    private String email;
    private String phone;
    private String avatarUrl;
    private String passwordHash;
    private String mfaSecret;
    private UUID tenantId;
    private String internalNote;
    private String accountStatus;
    private Instant createdAt;
    private Instant deletedAt;
}
```

Use the three response DTOs defined in section 3.2 to keep representations separated by audience.

The policy service determines which representation is allowed:

```java
@Service
public class UserProfileService {
    private final UserRepository users;
    private final UserAccessPolicy policy;

    public UserProfileService(UserRepository users, UserAccessPolicy policy) {
        this.users = users;
        this.policy = policy;
    }

    public ProfileResponse getProfile(UUID targetId, CurrentPrincipal principal) {
        UserEntity user = users.findByIdAndTenantId(targetId, principal.tenantId())
                .orElseThrow(() -> new ResourceNotFoundException("User not found"));

        if (policy.isOwner(principal, user)) {
            return new OwnProfileResponse(
                    user.getId(),
                    user.getDisplayName(),
                    user.getEmail(),
                    user.getPhone(),
                    user.getAvatarUrl(),
                    user.getCreatedAt()
            );
        }

        if (policy.canViewSupportProfile(principal, user)) {
            return new SupportProfileResponse(
                    user.getId(),
                    user.getDisplayName(),
                    maskEmail(user.getEmail()),
                    user.getAccountStatus()
            );
        }

        if (policy.isPublicProfileVisibleTo(principal, user)) {
            return new PublicProfileResponse(
                    user.getId(),
                    user.getDisplayName(),
                    user.getAvatarUrl()
            );
        }

        throw new ResourceNotFoundException("User not found");
    }

    private String maskEmail(String email) {
        int at = email.indexOf('@');
        if (at <= 1) {
            return "***";
        }
        return email.charAt(0) + "***" + email.substring(at);
    }
}
```

This is a simplified example illustrating DTO selection after policy checks. The response records implement `ProfileResponse` so the service returns a strongly typed contract instead of `Object`. The contract must document the allowed JSON variants. For stable public APIs, separating endpoints or response schemas per use case generally simplifies client integration and code review. Additionally, reading entities must be bounded by tenant and object authorization; this example focuses on field-level responses and omits those parts.

## 8. Client-requested field selection

Some APIs support sparse fieldsets, for example:

```http
GET /v1/users/usr_123?fields=id,displayName,email
```

This feature can reduce payload size, but it must never become an authorization mechanism. The server must determine the fields requested by the caller, the fields permitted by the contract, and the fields the principal is allowed to read; the response may contain only the intersection of those sets.

```text
requestedFields = {id, displayName, email}
contractFields  = {id, displayName, email, phone}
permittedFields = {id, displayName}

responseFields = requestedFields
                 INTERSECT contractFields
                 INTERSECT permittedFields
```

If the client requests an unauthorized field, the contract must specify whether to return an error or ignore the field. For sensitive data, rejecting explicitly helps detect clients relying on unauthorized fields; ignoring may fit if the API documents those semantics. Never reflect arbitrary field names into reflection or invoke getters by string name without an allowlist.

Field selection must never allow fetching `passwordHash`, `internalNote`, `tenantId`, or any field existing solely on the entity. The allowlist must be derived from the public response schema, not from the entity's property list.

## 9. Caching and permission-scoped representations

If responses vary by principal, role, tenant, or policy, caches must reflect those dimensions. Caching solely by URL can cause an owner's full response to be served to a public viewer when the same endpoint produces different representations.

Options:

- Separate endpoints or URLs for public versus personal representations.
- Include tenant, principal, or policy version in cache keys when responses depend on them.
- Set `Cache-Control: private` or `no-store` for responses containing personal/sensitive data as required.
- Avoid shared CDN caching for personalized responses without safe cache keys and variation configuration.
- Invalidate caches when permissions, memberships, shares, or field policies change.

The `Vary` header helps only when caches genuinely distinguish the relevant request headers. Do not treat `Vary: Authorization` as a universal solution for all cache types; verify CDN, reverse proxy, and browser cache behavior. For high-risk authentication or secret data, `no-store` is usually clearer.

## 10. Response schemas and API contracts

OpenAPI should describe the actual response DTOs rather than database entities. If responses differ by role, consider separate schemas per use case or `oneOf` with an explicit discriminator where appropriate.

Example:

```yaml
openapi: 3.1.0
paths:
  /v1/users/{id}/public-profile:
    get:
      operationId: getPublicProfile
      responses:
        '200':
          description: Public profile
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/PublicProfileResponse'
        '404':
          description: Profile not found
components:
  schemas:
    PublicProfileResponse:
      type: object
      additionalProperties: false
      required: [id, displayName]
      properties:
        id:
          type: string
          format: uuid
        displayName:
          type: string
          maxLength: 120
        avatarUrl:
          type: string
          format: uri
```

`additionalProperties: false` specifies that the published schema does not accept response fields outside the list when enforced by validators/clients; it does not by itself stop the server from serializing extra fields. Implementation and contract tests must verify that actual responses contain no properties outside the schema.

When adding a new field, review its data classification, read permissions, cache behavior, and compatibility impact. Do not automatically publish every new DTO field just because the serializer can handle it.

## 11. Testing response serialization

Tests must verify the data that actually appears on the wire. Unit tests on mappers are helpful but insufficient, because Jackson configuration, getters, nested serializers, controller advice, or filters can alter the response compared to the expected DTO.

### 11.1. Allowlist and denylist checks

For each response type, verify the allowed keys and ensure forbidden fields never appear:

```java
@Test
void publicProfileMustNotExposeInternalFields() throws Exception {
    UserEntity user = userWithSensitiveFields();
    PublicProfileResponse response = UserResponseMapper.toPublicProfile(user);

    String json = objectMapper.writeValueAsString(response);
    JsonNode body = objectMapper.readTree(json);

    Set<String> fieldNames = new HashSet<>();
    body.fieldNames().forEachRemaining(fieldNames::add);
    assertThat(fieldNames)
            .containsExactlyInAnyOrder("id", "displayName", "avatarUrl");

    assertThat(body.has("passwordHash")).isFalse();
    assertThat(body.has("mfaSecret")).isFalse();
    assertThat(body.has("internalNote")).isFalse();
    assertThat(body.has("tenantId")).isFalse();

    assertThat(json)
            .doesNotContain("passwordHash")
            .doesNotContain("mfaSecret")
            .doesNotContain("internalNote")
            .doesNotContain("tenantId");
}
```

This illustrative test uses AssertJ and Jackson; imports and helpers are omitted. In real projects, assert JSON structure using JSONPath or `JsonNode` rather than only substring matching, and inspect nested objects and arrays recursively.

### 11.2. Testing by principal and role

Create a test matrix against the same object:

| Principal | Permission | Expected fields |
|---|---|---|
| Public viewer | `profile:read-public` | `id`, `displayName`, `avatarUrl` |
| Profile owner | `profile:read-own` | Additionally `email`, `phone`, `createdAt` |
| Support agent with grant | `support:read-contact-masked` | Masked email and permitted status |
| Agent without grant | General support role only | No email and no internal note |
| Out-of-tenant principal | No object permission | Denied per policy; object not returned |

Do not test only roles; test tenant, ownership, membership, grants, state, and expiration. Tests must verify fields stay hidden even if the client adds `?fields=email` or sends a debug header.

### 11.3. Checking nested objects and secondary response paths

Verify:

- Nested DTOs, collections, maps, and dynamic metadata.
- Getters/computed properties, polymorphic subtypes, and custom serializers.
- Error responses, validation errors, pagination metadata, and exports.
- Responses through caches, gateways, GraphQL resolvers, and background downloads.
- Whether logs, traces, and audit events capture request/response bodies.
- Actual JSON after passing through the full HTTP stack.

Regression tests should use recognizable synthetic secret values such as `SECRET_TEST_VALUE_...` and verify they never appear in captured bodies, headers, or logs. Never use production secrets in tests.

### 11.4. Schema contract checks

Run contract tests to compare responses against OpenAPI/JSON Schema. Check required fields, data types, enums, constraints, and `additionalProperties`. Schema tests catch out-of-contract fields, while separate authorization tests are required to confirm each principal receives only their authorized representation.

## 12. Logging, tracing, and observability

A common mistake occurs when the API response filters fields properly, but the system logs the entire entity or DTO before serialization. Logs, traces, error reporting, and debugging endpoints can all become data leakage channels.

Principles:

- Never log passwords, password hashes, access/refresh tokens, MFA secrets, API keys, private keys, or reset tokens.
- Minimize logging of emails, phone numbers, addresses, and personal data; mask or pseudonymize where needed.
- Do not log raw request/response bodies by default on sensitive endpoints.
- Record minimal investigative metadata such as trace ID, actor ID, tenant ID, operation, resource type, and policy outcome.
- Restrict log access and enforce appropriate retention periods.
- Check whether APM/error-tracking SDKs automatically capture headers, bodies, exceptions, or local variables.

If you need to record which fields were redacted, log the field group name or policy decision code rather than the field value. For example, `response_redaction=CONTACT_FIELDS` aids investigation without storing real email addresses.

## 13. Common design mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Returning entities directly | New fields can leak automatically | Use per-use-case allowlist DTOs |
| Hiding fields only in the frontend | Clients can read full JSON | Filter on the server before serialization |
| One DTO containing all fields | Controllers easily return excess data | Create separate response models by audience/use case |
| Using `@JsonIgnore` as the sole control | Cannot handle dynamic permissions or other serializers | Use DTOs; keep ignore as extra defense for secrets |
| Trusting `@JsonView` to enforce permissions | Views are serializer selectors, not policy engines | Evaluate policy before choosing a representation |
| Allowing arbitrary client field selection | Can reach getters or internal fields | Intersect requested fields with schema allowlist and policy |
| Serializing nested entities | Leaks data through ORM relationships | Use dedicated nested DTOs/projections |
| Returning raw metadata maps | Internal keys/values slip into responses | Allowlist and constrain dynamic attributes |
| Caching without distinguishing representations | An owner's response can reach another user | Scope cache keys/headers or use `no-store` |
| Logging raw responses | Fields hidden in the API still leak in logs | Redact and control the log pipeline |

## 14. Pre-release review checklist

- [ ] Each endpoint has its own response DTO tailored to the use case and audience.
- [ ] Persistence entities are never serialized directly in public APIs.
- [ ] Fields are classified: public, personal, secret, internal, and operational.
- [ ] Password hashes, tokens, MFA secrets, and keys never appear in response models.
- [ ] Sensitive fields have explicit read policies per principal and object.
- [ ] Nested objects, collections, maps, and subtypes also use allowlists.
- [ ] Omit/null/mask semantics are published consistently.
- [ ] Getters, computed properties, `@JsonAnyGetter`, and custom serializers have been reviewed.
- [ ] Jackson annotations are not treated as replacements for authorization.
- [ ] Client field selection selects only within the public schema and authorized permissions.
- [ ] Caches do not share responses across wrong authorization scopes.
- [ ] OpenAPI reflects actual responses rather than internal entities.
- [ ] Contract tests verify no unexpected additional properties appear.
- [ ] Integration tests inspect actual JSON across multiple principals, roles, and tenants.
- [ ] Error responses, logs, traces, and exports do not expose sensitive fields.

## Conclusion

Hiding internal fields from response serialization is part of property-level authorization and data minimization. Define representations by use case, create allowlist DTOs, check permissions before adding fields, and test actual JSON after the full HTTP stack. Annotations such as `@JsonIgnore` or `@JsonView` can assist the serializer, but the decision of which fields may leave the system belongs to server-side policy. When response contracts are decoupled from entities and every field has an explicit reason to be published, accidental data exposure drops and APIs become easier to review, test, and maintain.
