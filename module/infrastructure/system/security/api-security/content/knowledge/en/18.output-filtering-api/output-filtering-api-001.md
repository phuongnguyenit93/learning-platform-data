# Response schemas only return permitted fields

An API can authenticate the caller properly and authorize reading the object properly, yet still leak data if the response returns too many attributes. For example, a profile endpoint only needs to return a display name and avatar, yet serializes the entire `User` entity, including private email, phone number, verification status, internal notes, or administrative information. Clients can read these fields even when the UI does not display them.

**Output filtering** is the process of restricting the data included in a response according to the API contract, the caller's permissions, and the business context. The response schema must clearly describe which fields are permitted to appear; the server must construct responses using an allowlist and include only the necessary data. Hiding fields on the frontend or relying on the client to ignore unused fields should not be treated as a protection control.

In API Security, protecting output is part of property-level authorization and data minimization. Permission to read an object does not mean permission to read every attribute of that object. Each endpoint must define which fields are returned, to which principal, in which situation, and over which channel.

## 1. Why is response filtering needed?

Many frameworks can automatically convert objects into JSON or XML. If a controller returns an internal entity or model directly, the serializer may expose every public attribute, including fields not designed for the consumer.

For example, an account entity might contain:

```java
public class UserAccount {
    private UUID id;
    private String username;
    private String displayName;
    private String email;
    private String phone;
    private String passwordHash;
    private String mfaSecret;
    private String role;
    private UUID tenantId;
    private boolean verified;
    private String internalNote;
    private Instant createdAt;
}
```

The `GET /api/me` endpoint may only need `id`, `username`, and `displayName`. If the entity is returned directly, future internal changes such as adding `mfaSecret` or `internalNote` can accidentally expand the response. This is an overexposure risk, commonly associated with Broken Object Property Level Authorization (BOPLA).

Output filtering helps:

- Reduce the amount of personal data, secrets, and internal data exposed.
- Prevent clients from inferring information through fields they are not permitted to read.
- Keep responses stable when entities or databases change.
- Establish a clear contract for consumers and client generation tools.
- Reduce data transmitted over the network, caches, logs, analytics, and downstream systems.
- Support field-level authorization by role, tenant, ownership relationship, and access purpose.

## 2. Classify fields before designing the response schema

Before creating a response DTO, determine the sensitivity level and which actors are permitted to read each field. One field may be allowed for the account owner but hidden from public profile viewers; another field may only be allowed for support staff or administrators with specialized permissions.

| Data group | Examples | Response handling |
| --- | --- | --- |
| Public | Display name, public avatar, product description | Return according to the defined public schema. |
| General personal | Email, phone number, address | Return only when the consumer and principal have an appropriate purpose/permission; may be partially masked. |
| Sensitive | Government ID number, financial data, transaction history, precise location | Restrict by specific permissions and business need; audit log when required. |
| Authentication secrets | Password hash, MFA secret, refresh token, API key | Do not return in normal API responses. |
| Internal | Risk score, staff notes, policy decision, debug metadata | Use internally only or in dedicated operational endpoints with access controls. |
| Administrative | Role, permission, lock status, tenant ownership | Return only through administrative functions and strictly within the granted scope. |

Do not decide based solely on the field name. For example, `status` might be a public order status, whereas `accountStatus` could reveal internal investigation information. Consider the meaning, the recipient, and the consequences if the data is exposed.

### 2.1. Separate field read permissions from object read permissions

Object-level authorization answers whether the caller is allowed to view a record. Property-level authorization answers which attributes of that record the caller is allowed to view.

For example:

| Principal | Object | Fields allowed to read |
| --- | --- | --- |
| Account owner | Own profile | Name, email, phone number, and personal preferences needed for the application. |
| Public viewer | Public profile | Display name and public avatar. |
| Support staff | Profile within assigned scope | Necessary contact information; do not by default view authentication secrets or financial data. |
| Tenant administrator | Members belonging to the tenant | Member management fields according to granted permissions; do not view data outside the tenant. |

A principal may be allowed to read an object yet only view a subset of its fields. If the endpoint returns every field and relies on the UI to hide some, actual read access has been granted too broadly.

## 3. Use allowlist-based response DTOs

The foundational measure is not returning entities or persistence models directly from public endpoints. Create a dedicated response DTO that declares only the fields needed for the use case.

Example of a personal profile endpoint:

```java
public record MyProfileResponse(
    UUID id,
    String username,
    String displayName,
    String email
) {}

@GetMapping("/me")
public MyProfileResponse getMyProfile(
        @AuthenticationPrincipal Jwt jwt) {
    UUID userId = UUID.fromString(jwt.getSubject());
    UserAccount user = userService.getById(userId);

    return new MyProfileResponse(
        user.getId(),
        user.getUsername(),
        user.getDisplayName(),
        user.getEmail()
    );
}
```

This DTO contains only the fields published by the endpoint. When `passwordHash`, `mfaSecret`, `role`, or `internalNote` is added to the entity, the new attributes do not automatically appear in JSON.

The example assumes the JWT has been verified by the resource server and `sub` maps properly to the user identifier. If the system uses another claim or a custom principal, obtain the user ID from the authenticated principal through a trusted mapper. Do not accept an arbitrary `userId` from query/body parameters to replace the identity of the `/me` endpoint.

### 3.1. Separate DTOs by use case

Do not create one large DTO shared across personal profiles, public profiles, support screens, and admin screens. Different use cases have different purposes and are permitted to display different fields.

```java
public record PublicProfileResponse(
    String displayName,
    URI avatarUrl
) {}

public record MyProfileDetailsResponse(
    UUID id,
    String username,
    String displayName,
    String email,
    String phone
) {}

public record SupportProfileResponse(
    UUID id,
    String displayName,
    String maskedEmail,
    String maskedPhone,
    String accountStatus
) {}
```

Distinct DTOs clarify the contract and reduce the risk of an endpoint accidentally returning fields intended only for another endpoint. If an administrative response requires additional data, assign dedicated permissions to that endpoint and DTO.

### 3.2. Explicit mapping

Manual mapping can be suitable for sensitive responses because reviewers can clearly see which fields are emitted. If using MapStruct or a mapping library, configure an allowlist and avoid automatically copying all fields with matching names from the entity.

```java
public PublicProfileResponse toPublicProfile(UserAccount user) {
    return new PublicProfileResponse(
        user.getDisplayName(),
        user.getPublicAvatarUrl()
    );
}
```

Do not build a response from an entity and then try to strip sensitive fields at the final step. A denylist approach easily misses new fields added to the entity; an allowlist puts only approved fields into the response.

## 4. Filter fields by principal and context

Some endpoints vary their responses based on permissions. A mapper or projection can accept the principal and policy to decide which fields are included in the DTO.

For example, an internal profile screen might return a masked email to support staff, while returning the full email only to the account owner or staff authorized to view contact details:

```java
public record AccountView(
    UUID id,
    String displayName,
    String email,
    String accountStatus
) {}

public AccountView toAccountView(
        UserAccount account,
        ApiPrincipal actor) {

    boolean canReadEmail = accountPolicy.canReadEmail(actor, account);
    boolean canReadStatus = accountPolicy.canReadAccountStatus(actor, account);

    return new AccountView(
        account.getId(),
        account.getDisplayName(),
        canReadEmail ? account.getEmail() : null,
        canReadStatus ? account.getAccountStatus().name() : null
    );
}
```

This is an illustrative example. In a real API, clearly define whether `null` means the field is hidden or the value truly does not exist. If consumers need to distinguish the two cases, use separate response schemas, optional fields, or a structure that explicitly represents the state. Do not return `null` ambiguously if doing so reveals the existence of a field or causes confusion.

### 4.1. Fields permitted to read are not published in every response

A field may be permitted in one use case yet unnecessary in another. For example, support staff may be allowed to view an email address to resolve a ticket, while a user list for a dashboard does not need to return email addresses. Read permission does not obligate the API to return that field in every response.

Data minimization should be the default principle: return only the minimum data needed for the consumer to complete its task. If a consumer needs an additional field, determine the use case and corresponding permissions, then intentionally extend the contract.

## 5. Query data with the right projection

Filtering at the response DTO layer prevents excessive serialization, but sometimes the database still loads the entire entity and sensitive data into memory. For large list endpoints or reports, choose a projection that fetches only the required columns.

Example with Spring Data JPA:

```java
public interface PublicUserProjection {
    UUID getId();
    String getDisplayName();
    String getAvatarUrl();
}

public interface UserRepository extends JpaRepository<UserAccount, UUID> {
    @Query("""
        select u.id as id,
               u.displayName as displayName,
               u.publicAvatarUrl as avatarUrl
        from UserAccount u
        where u.id = :id
        """)
    Optional<PublicUserProjection> findPublicViewById(@Param("id") UUID id);
}
```

Projections reduce the data read from the database and help decouple read models from entities. However, projections do not perform authorization by themselves: queries must still restrict by tenant, ownership, or required policies. Do not reuse a public projection if an endpoint requires different fields or different permissions.

For list queries, avoid N+1 queries when mappers read nested relationships. Use projections, controlled fetch joins, or batch loading. Ensure performance optimizations do not cause queries to load more sensitive data than needed.

## 6. Control nested objects, collections, and pagination

Responses can contain nested relationships such as order/customer/items/payment, project/members/documents, or user/roles. Each child object may have its own read permissions and field allowlist.

For example, an order response for a customer might include:

```json
{
  "id": "order-123",
  "status": "PROCESSING",
  "items": [
    {
      "productName": "Keyboard",
      "quantity": 1
    }
  ],
  "shippingAddress": {
    "city": "Ho Chi Minh City",
    "district": "District 1"
  }
}
```

This response does not need to return `supplierCost`, `fraudScore`, `internalNote`, staff account information, or payment tokens. Do not serialize the entire entity graph and hope annotations automatically strip every sensitive field.

### 6.1. Every element in a collection must be filtered

Endpoints returning lists must ensure all elements fall within object authorization scope and are mapped through an appropriate schema. Do not check permission only on the parent collection and then return every child record.

For bulk responses or exports, apply the same policy as single-object read endpoints. A report can contain thousands of records; verify permissions per tenant/object and per field, and enforce limits on count, size, and processing time.

### 6.2. Pagination and metadata

Pagination metadata can also disclose information. For example, `totalElements` can reveal the number of accounts or orders belonging to another tenant if the count query does not share the same filters as the data query. `nextCursor` might contain internal IDs or query details.

Counts, cursors, and page tokens must be generated from the same authorization scope as the data. Cursors should be signed or encrypted if they contain protected information; the server must still verify permissions when the client sends the cursor back. Do not treat an opaque or hard-to-guess cursor as proof of authorization.

## 7. Response schemas in OpenAPI

The response schema is the public contract for consumers. It must list permitted fields, data types, nullability, formats, and semantics. With JSON Schema/OpenAPI 3.1, `additionalProperties: false` can be used to express that an object does not allow fields outside the schema.

For example:

```yaml
openapi: 3.1.0
info:
  title: Profile API
  version: 1.0.0
paths:
  /api/me:
    get:
      summary: Get the current user's public profile fields
      security:
        - BearerAuth: []
      responses:
        '200':
          description: Current user's profile view
          content:
            application/json:
              schema:
                type: object
                additionalProperties: false
                required: [id, username, displayName]
                properties:
                  id:
                    type: string
                    format: uuid
                  username:
                    type: string
                  displayName:
                    type: string
                  email:
                    type: string
                    format: email
                    description: Returned only when the caller is allowed to read it.
        '401':
          description: Missing or invalid access token
components:
  securitySchemes:
    BearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
```

The schema above illustrates a response allowlist. If `email` appears only for certain principals, the contract should document that condition clearly or split responses by use case/role. OpenAPI describes the contract but does not automatically filter responses at runtime; the implementation must produce the exact schema.

### 7.1. Strict schemas and compatibility

`additionalProperties: false` helps detect out-of-contract fields during testing and validation. However, evaluate how consumers handle the schema when the API evolves. For sensitive responses, strict field control is often useful to prevent unintended data exposure. When adding a new field, determine who may read it and whether a new version or permission is needed.

Do not include internal fields in public OpenAPI specs simply expecting consumers "not to use them". A published field can be stored or used by consumers later; removing it afterward can cause a breaking change and still fails to erase data that has already been collected.

## 8. Filtering approaches not to use as a primary defense

### 8.1. Hiding fields only on the frontend

The frontend might not display `internalNote`, yet if the response includes that field, users can still view it via browser devtools, proxies, or scripts. Every decision about readable data must be enforced on the server.

### 8.2. Returning entities and relying loosely on annotations

Annotations such as `@JsonIgnore`, `@JsonView`, or `@JsonProperty(access = READ_ONLY)` can assist with serialization, but they are easily misconfigured when an entity is reused across multiple endpoints or for both input and output. `@JsonIgnore` can affect deserialization as well; `READ_ONLY` does not replace principal-based authorization.

Annotations can be used as an extra defense layer for fields that must never be published, yet dedicated response DTOs should remain the primary boundary between domain/persistence and the API contract.

### 8.3. Removing fields after serialization

Do not serialize the entire object and then use regex, map mutation, or string filters to strip sensitive field names. This approach breaks easily with nested objects, duplicate field names, different data types, and other response formats. Data may also have already appeared in logs or intermediate memory before removal.

### 8.4. Using a denylist instead of an allowlist

A denylist like "return everything except password and secret" risks missing new fields such as `recoveryCode`, `riskScore`, `privateMetadata`, or `internalComment`. An allowlist emits only fields explicitly defined for the endpoint and principal.

## 9. Protect output outside the response body

Output is not just the JSON body. HTTP status codes, headers, cookies, file downloads, redirects, caches, and error messages can also leak information.

### 9.1. Error responses

Do not return stack traces, SQL queries, internal file paths, table names, secrets, or configuration details in error responses. Use a stable error schema containing a code, a safe message, and a correlation ID.

```json
{
  "code": "RESOURCE_NOT_AVAILABLE",
  "message": "The requested resource is not available.",
  "correlationId": "corr-01JXYZ8K"
}
```

Detailed debugging information should be written to controlled logs, tagged with a correlation ID, and free of raw credentials or intact sensitive payloads. For resources whose existence must be concealed, return the same error shape for both non-existent resources and unauthorized callers.

### 9.2. Headers and cookies

Do not place tokens, secrets, or personal data into unnecessary response headers. Session cookies need appropriate attributes such as `HttpOnly`, `Secure`, `SameSite`, and narrow `Path`/`Domain` scopes. Do not reflect arbitrary client-sent headers into the response.

The `Server` header, debug headers, or internal headers can expose versions and topology; publish them only when there is a clear operational reason. CORS is not output authorization: allowing a browser to read a response from a given origin does not determine which fields the caller is permitted to read.

### 9.3. Caching and user-specific data

Responses containing personal data or principal/tenant-dependent data require appropriate cache policies. `Cache-Control: no-store` can be used for sensitive data. If caching is permitted, cache keys and cache scopes must be partitioned by identity/tenant, and every read must still ensure authorization.

Do not rely on identical URLs to share cached responses across multiple users when the body depends on permissions. A misconfigured CDN or reverse proxy could return Alice's response to Bob even when the backend checks permissions properly.

### 9.4. File downloads and exports

File download endpoints must check permissions on the object and file contents before streaming or issuing a signed URL. Filenames, `Content-Disposition`, MIME types, and metadata must also be controlled so internal paths or sensitive data are not exposed. Exports must apply a field allowlist similar to API responses and enforce limits on file size, record count, and file retention time.

## 10. GraphQL and APIs with field selection

GraphQL allows clients to select fields in a query, yet the client requesting only specific fields does not replace authorization. Resolvers must check read permissions on sensitive fields and on each object. If a resolver returns a raw entity or an object with many attributes, the schema may accidentally expose fields when added to a query.

For GraphQL:

- Enforce authorization in resolvers or a shared policy/service layer, rather than merely hiding fields in the UI.
- Check permissions on objects and nested relations; do not allow querying node IDs to cross tenant boundaries.
- Limit query depth, complexity, aliases, and element counts to prevent resource exhaustion.
- DataLoaders must preserve the proper security context and not share cached results across incompatible principals/tenants.
- Prevent GraphQL errors from returning stack traces or internal resolver details to production clients.

For REST APIs with query parameters such as `?fields=id,name,email`, support field selection only if the server enforces an allowlist and checks permissions per field. Do not pass arbitrary field strings into reflection or serialize the entire entity by client-chosen property names.

## 11. Test response schemas and field leaks

Testing must verify both fields that are permitted to appear and fields that are prohibited. A test checking only that `displayName` is present in JSON will not detect that the response also contains `passwordHash`.

| Case | Check | Expected result |
| --- | --- | --- |
| Personal profile | Account owner's response | Contains only fields in the personal schema and current permissions. |
| Public profile | Response for anonymous/public caller | No email, phone, tenant ID, or internal fields. |
| Support staff | Response within assigned scope | Contains only fields needed for support tasks; sensitive data is masked or removed. |
| Cross-tenant | Caller accesses another tenant's object | No body or fields disclosing out-of-scope data. |
| Nested object | Order/customer/payment/items | Each child object contains only permitted fields; no entity graph leakage. |
| Collection/count | Lists and pagination metadata | Data, counts, and cursors all obey the authorization scope. |
| Error | 4xx/5xx errors | No stack traces, SQL, paths, or secrets. |
| Cache | Two principals calling the same URL | Neither receives a cached response belonging to the other principal. |
| Export/download | File downloads or reports | Checks object/field authorization and does not leak internal metadata. |
| Schema drift | New field added to an entity | The new field does not automatically appear in responses. |

### 11.1. Example test ensuring sensitive fields are not exposed

```java
@Test
void publicProfileDoesNotExposePrivateFields() throws Exception {
    UUID userId = profileFixture.createUser();

    mockMvc.perform(get("/api/users/{id}/public-profile", userId))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.displayName").exists())
        .andExpect(jsonPath("$.avatarUrl").exists())
        .andExpect(jsonPath("$.email").doesNotExist())
        .andExpect(jsonPath("$.phone").doesNotExist())
        .andExpect(jsonPath("$.tenantId").doesNotExist())
        .andExpect(jsonPath("$.passwordHash").doesNotExist())
        .andExpect(jsonPath("$.internalNote").doesNotExist());
}
```

The illustrative test verifies both required fields and prohibited fields. For responses with permission-dependent fields, add tests for each principal/role and each object state. Responses can be compared against the OpenAPI schema in contract tests, while also checking sensitive fields with denylist assertions as an additional regression layer; runtime design should still rely on allowlist DTOs.

## 12. Logging, observability, and downstream data

Responses can be copied into access logs, tracing, analytics, caches, events, or customer support systems. Filtering the body in the controller while middleware logs the entire response can still leak data.

Operational principles:

- Do not log full response bodies by default; log only metadata or approved fields.
- Redact the `Authorization` header, cookies, and secret fields before tracing/logging.
- Control access to logs, traces, analytics, and exports; audit access to sensitive data.
- Propagate data classification or required metadata so downstream systems know which data may be stored/shared.
- Apply consistent retention and deletion policies for data copies, caches, and exports.
- Monitor response sizes, returned field types per endpoint, and schema errors to detect abnormal responses.

Do not place raw emails, user IDs, or resource IDs into high-cardinality metric labels. Use route templates, status classes, and appropriate data categories; store detailed identifiers in an access-controlled event store if needed for investigation.

## 13. Secure response schema design checklist

- [ ] Endpoints have dedicated response DTOs and do not serialize entities/persistence models directly.
- [ ] Every field is classified by sensitivity level and intended use.
- [ ] Field allowlists are defined by principal, object, action, and context.
- [ ] Object read permissions and per-property read permissions are checked separately.
- [ ] Mapping includes only approved fields in the response; new entity fields do not appear automatically.
- [ ] Nested objects, collections, counts, cursors, and exports follow the same authorization scope.
- [ ] OpenAPI/JSON Schema describes responses clearly and is verified in CI.
- [ ] Error responses, headers, cookies, caches, and file downloads do not expose internal data.
- [ ] GraphQL resolvers/field selection enforce authorization and appropriate query complexity limits.
- [ ] Logs, traces, and analytics do not record intact sensitive responses or credentials.
- [ ] Tests verify required fields are present and prohibited fields are absent for each principal group.
- [ ] Regression tests ensure entity/schema drift does not accidentally expand responses.

A secure response schema must make clear what data is permitted to leave the service for each use case. Using allowlist DTOs, explicit mapping, property-level authorization checks, and prohibited-field testing ensures the API returns only necessary data to the right principal, while limiting leaks through response bodies, errors, caches, logs, and other output channels.
