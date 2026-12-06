# Controlling Read and Write Jackson Fields and Preventing Mass Assignment

## 1. Problem and Objectives

In the **INTEGRATION_API_REST** module, an endpoint with valid resources, URIs, HTTP methods, statuses, and JSON schemas can still suffer vulnerabilities if the server **lets clients modify properties they are not authorized to control**. With Java/Spring MVC, Jackson turns request JSON into Java objects and Java objects into response JSON. Combining convenient binding with multi-field JPA entities easily leads to **mass assignment** (also called *over-posting*).

Running scenario: a SaaS system has members with properties **id, tenantId, displayName, bio, role, active, creditLimit, passwordHash, revision**. Users are only allowed to edit **displayName** and **bio** on the profile update endpoint. An attacker adds **role: "ADMIN"** or **tenantId** to the JSON, hoping the server persists those out-of-scope fields.

After this lesson, you will be able to:

- Distinguish Jackson **JSON reading/deserialization** from **JSON writing/serialization**.
- Understand **`@JsonProperty(access)`**, **`@JsonIgnore`**, **`@JsonIgnoreProperties`**, **`@JsonView`**, and their security limits.
- Use **allowlist** request/response DTOs instead of binding directly to entities.
- Separate validation from **object-level, tenant-level, and field-level permissions**.
- Prevent over-posting in nested objects, associations, collections, and PATCH.
- Map HTTP errors properly, write OpenAPI 3.1, and test what actually gets stored in the DB.

**Invariant:** requests may come from valid users, yet every field in a request remains **untrusted data**. A JSON property name being valid does not grant permission to update that property.

## 2. Which Direction Do Jackson Read and Write Go?

In Jackson terminology, **Read** means *deserializing JSON into a Java object*, not HTTP GET or DB SELECT. **Write** means *serializing a Java object out to JSON*, not HTTP POST/PUT or DB UPDATE.

~~~mermaid
flowchart LR
    C[JSON request from client] --> J[Jackson deserialize/read]
    J --> DTO[Request DTO]
    DTO --> V[Validate + authorize]
    V --> S[Domain service]
    S --> DB[(Database)]
    DB --> R[Response DTO]
    R --> O[Jackson serialize/write]
    O --> C
~~~

| Stage | Role | Does Not Perform by Itself |
| --- | --- | --- |
| **Jackson deserialize** | Maps JSON → request DTO | Tenant verification, field-level permissions |
| **Bean Validation** | `@NotBlank`, `@Size`, basic structure | Checking caller authorization |
| **Service authorization** | Verifies principal, tenant, target, and operation | DB atomicity if transactions are omitted |
| **Persistence** | Writes valid fields to DB inside transaction | Controlling JSON contract if entity is bound directly |
| **Jackson serialize** | Response DTO → JSON | Ensuring secrets were already filtered beforehand |

Jackson annotations control the binding direction of a **logical property** within an `ObjectMapper` context. They do not replace business permissions, DB constraints, transactions, or role-based output control.

## 3. Mass Assignment: From Valid JSON to Unauthorized Changes

Example internal entity:

~~~java
@Entity
public class MemberEntity {
    @Id
    private UUID id;

    private UUID tenantId;
    private String displayName;
    private String bio;
    private String role;
    private boolean active;
    private BigDecimal creditLimit;
    private String passwordHash;

    @Version
    private long revision;

    // Constructor, getters, setters...
}
~~~

**Anti-pattern, shown only to recognize the flaw:**

~~~java
@PutMapping("/api/v1/members/{id}/profile")
public MemberEntity unsafeUpdate(
        @PathVariable UUID id,
        @RequestBody MemberEntity body) {

    body.setId(id);
    return memberRepository.save(body);
}
~~~

A client can send:

~~~http
PUT /api/v1/members/11111111-1111-4111-8111-111111111111/profile HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "displayName": "An",
  "bio": "New bio",
  "role": "ADMIN",
  "active": true,
  "creditLimit": 999999999,
  "tenantId": "22222222-2222-4222-8222-222222222222"
}
~~~

Depending on the entity, accessors, constructors, ObjectMapper, and JPA save/merge, **unintended properties** can be deserialized and persisted. Even if the current implementation happens not to write a particular field, binding entities remains fragile whenever new properties or settings are added.

Distinguish two flaws:

- **Mass assignment:** caller modifies **unauthorized fields** such as role, active, creditLimit.
- **BOLA/IDOR:** caller modifies an **unauthorized object** by changing the member ID or tenant ID.

**Blocking `role` in JSON does not replace checking permissions on the target ID. Checking the target ID does not replace controlling which individual fields may be edited.**

## 4. Designing Separate DTOs by Contract, Not by Entity

### 4.1. Request DTO Contains Only Editable Fields

~~~java
public record UpdateMemberProfileRequest(
        @NotBlank @Size(max = 120) String displayName,
        @Size(max = 500) String bio
) {}
~~~

A valid request:

~~~http
PUT /api/v1/members/11111111-1111-4111-8111-111111111111/profile HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "displayName": "An Nguyễn",
  "bio": "Java Developer"
}
~~~

There is no **role, tenantId, active, creditLimit, or passwordHash** in the request DTO. When the entity gains a new column, the input contract **does not expand automatically**.

### 4.2. Response DTO Exposes Only Permitted Data

~~~java
public record MemberProfileResponse(
        UUID id,
        String displayName,
        String bio,
        Instant updatedAt
) {}
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "11111111-1111-4111-8111-111111111111",
  "displayName": "An Nguyễn",
  "bio": "Java Developer",
  "updatedAt": "2026-11-18T10:00:00Z"
}
~~~

**Never return entities directly** and let Jackson decide every exposed field. Response DTOs are public contracts; JPA entities carry internals meant strictly for persistence/domain logic.

| Approach | Assessment |
| --- | --- |
| **Allowlist Request DTO** | Easy input validation, clear field-level rules |
| **Allowlist Response DTO** | Reduces accidental exposure of newly added data |
| **Entity for request/response** | Less code initially, but risks over-posting, lazy proxies, and output leaks |
| **One DTO for every operation** | Easy to confuse required, null, and permissions across create/update/response |

For an endpoint updating only two fields, **two explicit setters** are more transparent and auditable than a generic mapper copying dozens of fields.

## 5. `@JsonProperty(access)`: READ_ONLY, WRITE_ONLY, and READ_WRITE

Jackson offers these access modes:

| Mode | JSON Request → Java | Java → JSON Response |
| --- | --- | --- |
| **AUTO** | Per accessor/visibility | Per accessor/visibility |
| **READ_ONLY** | Do not deserialize this field | Serialize this field |
| **WRITE_ONLY** | Deserialize this field | Do not serialize this field |
| **READ_WRITE** | Deserialize | Serialize |

Example **illustrating direction**, not recommending a single multi-purpose DTO for all business flows:

~~~java
public record AccessDirectionExample(
        @JsonProperty(access = JsonProperty.Access.READ_ONLY)
        UUID id,

        @JsonProperty(access = JsonProperty.Access.READ_WRITE)
        String displayName,

        @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
        String temporarySecret
) {}
~~~

- **id** can appear in output, yet Jackson ignores its value from requests.
- **temporarySecret** can arrive in requests, yet is omitted from ObjectMapper output.
- **displayName** flows in both directions.

**Important:** `READ_ONLY` may let clients send `id` while Jackson **silently ignores it** rather than returning an error. If the API wants **400 for disallowed fields**, configure strict binding/validation and test behavior; `READ_ONLY` alone is not a rejection policy.

`WRITE_ONLY` on passwords/secrets **does not** replace hashing, storage encryption, permissions, or omitting raw requests from logs. Leaving secrets out of response DTOs altogether is safer still.

### 5.1. `@JsonIgnore` and `@JsonIgnoreProperties`

~~~java
public class InternalExample {
    @JsonIgnore
    private String internalNote;

    // Accessors...
}
~~~

**`@JsonIgnore`** generally hides a logical property in both directions. When mixing fields, getters, setters, and creators, annotating only part of the accessors can create subtle interactions; test with your actual `ObjectMapper`.

~~~java
@JsonIgnoreProperties(
        value = {"internalState"},
        allowGetters = true)
public class ReadOnlyExample {
    private String internalState;

    // Accessors...
}
~~~

**`allowGetters = true`** allows serializing the getter of an ignored property, giving a **Jackson read-only** effect; **`allowSetters = true`** allows setter input while hiding it during serialization. These annotations work, though separate DTOs are easier to review when input and output permissions diverge substantially.

**`@JsonIgnoreProperties(ignoreUnknown = true)`** silently drops unrecognized properties. It helps tolerate certain clients/JSON sources, yet also silently discards an unexpected **`role`** property. On sensitive endpoints, rejecting unknown fields is generally better than relying on `ignoreUnknown` as a security control.

### 5.2. Easily Misunderstood Annotations

- **`@JsonInclude(NON_NULL)`** changes how null fields are written to JSON; it **does not** restrict input.
- **`@JsonView`** splits views during serialization/deserialization; misconfigured views or default inclusion can leak fields. Never use it as a primary authorization boundary.
- **`@JsonAlias`** adds accepted JSON property names during deserialization; can widen the input surface.
- **`@JsonAnySetter`** captures unknown properties into a map; if used, bound keys, values, counts, and permissions.
- **`@JsonProperty(access=READ_ONLY)`** affects JSON binding only; it does not stop services/persistence from updating entities from other sources.

## 6. Spring MVC: `@RequestBody` Differs from `@ModelAttribute`

| Input | Spring Mechanism | Must Be Restricted Using |
| --- | --- | --- |
| **@RequestBody** JSON | HttpMessageConverter/Jackson | DTOs, ObjectMapper, validation, service authorization |
| **@ModelAttribute** form/query | WebDataBinder/BeanWrapper | Allowed fields, DTOs, validation, authorization |
| **@PathVariable/@RequestParam** | ConversionService | Type checking and target authorization |
| Multipart JSON part | Part's converter | Separate DTO/schema, quotas, and authorization |

**`WebDataBinder#setAllowedFields`** mainly governs DataBinder binding (such as `@ModelAttribute`). **`@InitBinder` `allowedFields` does not filter JSON deserialized by Jackson via `@RequestBody`.** Never assume adding `@InitBinder` to a controller locks down JSON body fields.

### 6.1. Unknown Fields and Ignored Fields Must Be Distinguished

Spring Boot may configure Jackson to ignore unknown properties by default. If your contract specifies closed objects, enforce an explicit policy.

Application-wide configuration example:

~~~yaml
spring:
  jackson:
    deserialization:
      fail-on-unknown-properties: true
~~~

Or a customizer:

~~~java
@Bean
Jackson2ObjectMapperBuilderCustomizer strictJson() {
    return builder -> builder.featuresToEnable(
        DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
}
~~~

**This is an illustrative configuration**; test and evaluate compatibility before enabling application-wide. Properties **explicitly ignored** can be governed by **`FAIL_ON_IGNORED_PROPERTIES`** and other annotation rules, not always caught by `FAIL_ON_UNKNOWN_PROPERTIES`. Write dedicated tests sending **`id, role, tenantId`** to prove the API rejects or ignores them per contract rather than guessing.

### 6.2. Jackson Coercion and JSON Types

Some settings coerce strings to numbers/booleans, read enums from aliases, or handle empty strings specially. For security- or finance-sensitive fields, test wrong-type payloads, nulls, unexpected arrays/objects, and coercion rules for your library version. **`@NotNull` does not prove the original JSON had the right type**.

## 7. Controller, Domain Service, and Explicit Mapping

~~~java
@RestController
@RequestMapping("/api/v1/members")
public class MemberProfileController {
    private final MemberProfileService profiles;

    public MemberProfileController(MemberProfileService profiles) {
        this.profiles = profiles;
    }

    @PutMapping(
        path = "/{id}/profile",
        consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<MemberProfileResponse> replaceProfile(
            @PathVariable UUID id,
            @Valid @RequestBody UpdateMemberProfileRequest body,
            Authentication authentication) {

        MemberProfileResponse updated =
            profiles.replaceAuthorized(id, body, authentication);
        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
            .body(updated);
    }
}
~~~

The service must derive the tenant from the **verified principal**, never from the request body:

~~~java
@Service
public class MemberProfileService {
    private final MemberRepository members;
    private final AccessPolicy access;

    public MemberProfileService(
            MemberRepository members, AccessPolicy access) {
        this.members = members;
        this.access = access;
    }

    @Transactional
    public MemberProfileResponse replaceAuthorized(
            UUID id,
            UpdateMemberProfileRequest body,
            Authentication principal) {

        UUID tenantId = access.requireTenant(principal);
        MemberEntity member = members
            .findByIdAndTenantId(id, tenantId)
            .orElseThrow(MemberNotVisibleException::new);

        access.requireCanEditProfile(principal, member);

        // Explicit allowlist: update only these two fields.
        member.setDisplayName(body.displayName());
        member.setBio(body.bio());

        return new MemberProfileResponse(
            member.getId(), member.getDisplayName(),
            member.getBio(), member.getUpdatedAt());
    }
}
~~~

**`MemberRepository`/`AccessPolicy`/`MemberNotVisibleException` must be defined in the real application; this code is a skeleton, not a standalone compiling project.** If **`updatedAt`** is updated solely by a DB trigger on flush, refresh or manage timestamps in the application so stale timestamps are not returned. Spring transactions typically commit before the controller receives the result from the service proxy; handle commit errors properly.

### 7.1. Why Are Generic Mappers Prone to Bugs?

~~~java
// Never copy broadly from untrusted input onto an entity:
BeanUtils.copyProperties(request, memberEntity);
~~~

If a developer adds a matching field name to both DTO and entity, a broad copy can start overwriting a previously protected field. **MapStruct** supports controlled mapping, yet requires reviewing annotations, generated code, and target property policies. For two profile fields, explicit setters are easiest to audit.

### 7.2. Admin Endpoints Must Be Separate

If admins are permitted to change roles, use a dedicated endpoint such as **`PATCH /api/v1/admin/members/{id}/role`** with a DTO containing only `role` and service checks on scope/role/tenant. An `/admin` path prefix does not grant authorization by itself; never trust a client-supplied **`isAdmin`** flag. Audit who changed which role in which tenant, and consider optimistic concurrency/idempotency per business rules.

## 8. Mass Assignment via Nested Objects and Associations

Even a top-level request with a clean DTO can be dangerous if child fields bind directly to entities or accept someone else's IDs:

~~~json
{
  "displayName": "An",
  "addresses": [{
    "id": "another-user-address-id",
    "ownerId": "victim-user-id",
    "isPrimary": true
  }]
}
~~~

**Never attach/save an entire entity graph deserialized from JSON.** If a client chooses an `addressId`, the service must verify **`addressId + parent member ID + tenantId`**; a valid UUID does not prove permission to use that association. Every nested object requires an allowlist DTO, field-level authorization, and `maxItems`/depth/body-size limits. With JPA, be especially careful with `MERGE`/`ALL` cascades on entity graphs built from untrusted data.

Flags like `ownerId`, `tenantId`, `isPrimary`, and `priceCalculated` must be determined by the service or via a **dedicated operation** with appropriate permissions. Checking permission once on the parent object is insufficient if a nested reference points to another tenant.

## 9. PUT/PATCH: Missing, Null, and Explicit Values

These three bodies have different meanings:

~~~json
{}
~~~

~~~json
{"bio":null}
~~~

~~~json
{"bio":"Updated"}
~~~

A **`String bio`** field in a DTO usually cannot distinguish an **absent field** from an **explicit null** after Jackson binding.

- With **PUT**, the contract must specify whether an omitted `bio` clears it, keeps it, or is rejected. The example service in Section 7 **sets null** when `bio` is omitted.
- With **`application/merge-patch+json` (RFC 7396)**, **absent** means keep unchanged; **null** means **remove the member** from the target JSON object.
- With **`application/json-patch+json` (RFC 6902)**, requests contain operations; **remove** deletes a field, **replace** can write null if allowed by schema.

~~~http
PATCH /api/v1/members/11111111-1111-4111-8111-111111111111/profile HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/merge-patch+json
If-Match: "member-profile-r12"

{"bio":null}
~~~

Never merge JSON Patch/Merge Patch directly into **`MemberEntity`**, as clients could supply `role` or paths into sensitive nested objects. You can accept a **`JsonNode`** to preserve presence vs null and enforce an allowlist:

~~~java
private static final Set<String> PATCHABLE =
    Set.of("displayName", "bio");

void checkPatchFields(JsonNode patch) {
    if (!patch.isObject()) {
        throw new InvalidPatchException("Object required");
    }
    Iterator<String> names = patch.fieldNames();
    while (names.hasNext()) {
        if (!PATCHABLE.contains(names.next())) {
            throw new InvalidPatchException("Field not patchable");
        }
    }
}
~~~

This is **only the name check**. Afterward, validate type/null/length, per-field permissions, and atomicity. JSON Patch must allowlist **`op`, `path`, `from`, and `value`**, checking nested JSON Pointers. When using `If-Match` against lost updates, the DB still needs **`@Version` or `UPDATE WHERE revision=?`**, not just checking the ETag before an unconditional write.

## 10. Validation Does Not Replace Authorization

**`@Valid @RequestBody`** triggers Bean Validation when properly configured, yet DTO annotations validate data only—they never grant authorization.

- **`@NotBlank`** blocks null, empty, and whitespace-only strings.
- **`@Size(max=500)`** allows null while capping length when present.
- **`@Email`** checks email syntax, not whether the caller owns the email.
- **`@Positive`/`@Min`** checks numbers, not permission to modify a credit limit.
- **`@NotNull`** checks the bound Java value and does not always prove the raw JSON had the right type if Jackson coercion is enabled.
- **Immutable records** still deserialize every field in their constructor; if you put `role` in a request record, immutability does not block `role`.

A schema-valid payload can still yield **403/404** when the target belongs to another tenant, **409** when state forbids editing, or **412** when `If-Match` fails. Do not collapse those into 400.

## 11. HTTP Errors and Problem Details

| Condition | HTTP Status |
| --- | --- |
| Invalid JSON syntax, wrong type, disallowed extra field | **400 Bad Request** |
| `displayName` fails validation | **400** or 422 per contract |
| Missing valid credentials | **401 Unauthorized** |
| Insufficient user/tenant permission | **403**, or 404 per privacy policy |
| Member does not exist in scope | **404 Not Found** |
| Business state blocks modification | **409 Conflict** |
| `If-Match` unsatisfied | **412 Precondition Failed** |
| Missing required `If-Match` | **428 Precondition Required** |
| DB timeout/system failure | Appropriate **5xx**, never disguised as 400/412 |

Structured error per **RFC 9457**:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/forbidden-field",
  "title": "Invalid request field",
  "status": 400,
  "code": "FIELD_NOT_ALLOWED",
  "violations": [
    {"field": "role", "message": "Field is outside the profile contract"}
  ]
}
~~~

Never echo raw passwords, tokens, rejected secrets, or personal payloads in errors. For Bean Validation errors, Spring supports **`ProblemDetail`**:

~~~java
@RestControllerAdvice
public class ApiErrorAdvice {
    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> invalidInput(
            MethodArgumentNotValidException ex) {
        ProblemDetail pd =
            ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        pd.setTitle("Request validation failed");
        pd.setProperty("code", "VALIDATION_FAILED");
        return ResponseEntity.badRequest().body(pd);
    }
}
~~~

Real apps also need mappings for **`HttpMessageNotReadableException`**, unknown/ignored fields, domain errors, and security filters. **`@RestControllerAdvice` does not automatically handle all 401/403 errors from Spring Security filters or gateways**. Apply the same error policy across every layer.

## 12. OpenAPI 3.1: Separate Request and Response Schemas

~~~yaml
openapi: 3.1.0
info:
  title: Member Profile API
  version: 1.0.0
paths:
  /api/v1/members/{id}/profile:
    parameters:
      - in: path
        name: id
        required: true
        schema: { type: string, format: uuid }
    get:
      operationId: getProfile
      security: [{ bearerAuth: [] }]
      responses:
        '200':
          description: Accessible profile
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProfileResponse'
        '401': { description: Unauthenticated }
        '403': { description: Forbidden }
        '404': { description: Not found }
    put:
      operationId: replaceProfile
      security: [{ bearerAuth: [] }]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/UpdateProfileRequest'
      responses:
        '200':
          description: Updated
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProfileResponse'
        '400':
          description: Malformed JSON or out-of-contract field
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '401': { description: Unauthenticated }
        '403': { description: Forbidden }
        '404': { description: Not found }
        '409': { description: Business conflict }
components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer, bearerFormat: JWT }
  schemas:
    UpdateProfileRequest:
      type: object
      required: [displayName]
      additionalProperties: false
      properties:
        displayName: { type: string, minLength: 1, maxLength: 120 }
        bio: { type: [string, 'null'], maxLength: 500 }
    ProfileResponse:
      type: object
      required: [id, displayName, updatedAt]
      additionalProperties: false
      properties:
        id: { type: string, format: uuid, readOnly: true }
        displayName: { type: string }
        bio: { type: [string, 'null'] }
        updatedAt: { type: string, format: date-time, readOnly: true }
    ApiProblem:
      type: object
      required: [type, title, status]
      properties:
        type: { type: string }
        title: { type: string }
        status: { type: integer }
        code: { type: string }
        detail: { type: string }
        violations:
          type: array
          items:
            type: object
            required: [field, message]
            properties:
              field: { type: string }
              message: { type: string }
~~~

**OpenAPI `readOnly`/`writeOnly` are contract metadata; they do not configure Jackson or authorization.** **`additionalProperties: false`** also does not make Spring reject unknown fields if the runtime is ignoring unknown properties.

**Note:** OpenAPI **`minLength: 1`** does not forbid whitespace-only strings, whereas Java **`@NotBlank`** does. If exact parity is required, add matching constraints or tested schema validation; do not assume they are equivalent.

## 13. Anti-Mass-Assignment Test Matrix

| ID | Test | Expected Outcome |
| --- | --- | --- |
| M01 | PUT valid displayName/bio | 200, only those two fields modified |
| M02 | Send `role=ADMIN` | 400 and DB role remains unchanged |
| M03 | Send spoofed `tenantId` | 400, tenantId unchanged |
| M04 | Send `active`/`creditLimit` | 400, protected fields unchanged |
| M05 | Send `passwordHash` or `id` in body | Not bound, secrets not logged |
| M06 | Invalid JSON syntax, wrong type, or unknown key | 400 per strict contract |
| M07 | `displayName` null/blank/over 120 chars | 400 |
| M08 | `bio` null or omitted | Matches published PUT semantics |
| M09 | Tenant A edits member B | 403/404, DB unchanged |
| M10 | User edits profile without role permission | No privilege escalation |
| M11 | Nested `address`/`ownerId` from another tenant | Rejected; each association checked |
| M12 | PATCH `/role` or Merge Patch `role` | Rejected per allowlist |
| M13 | `@JsonProperty` READ_ONLY/WRITE_ONLY | Binding/serialization matches config |
| M14 | Response hides `tenantId`, `role`, `passwordHash` | Matches DTO allowlist |
| M15 | Entity gains new column | Does not open input/output automatically |
| M16 | Errors/logs/traces | No tokens or plaintext secrets exposed |

### 13.1. MockMvc and Database Fixture Test

~~~java
@Test
void rejectsRoleAndDoesNotAlterStoredRole() throws Exception {
    UUID id = UUID.fromString(
        "11111111-1111-4111-8111-111111111111");

    mvc.perform(put("/api/v1/members/{id}/profile", id)
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + testToken)
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "displayName": "An",
                  "bio": "Java",
                  "role": "ADMIN"
                }
                """))
        .andExpect(status().isBadRequest());

    assertThat(memberRepository.findById(id).orElseThrow()
            .getRole()).isEqualTo("MEMBER");
}
~~~

Requires a DB fixture with role `MEMBER` and an authorized token. A test with a mocked service returning 400 **does not prove mass assignment cannot alter the DB**. With Jackson unit tests, serialize `AccessDirectionExample` and assert **`temporarySecret` is absent**; deserialize a `READ_ONLY` `id` to confirm ignore/reject behavior on your actual `ObjectMapper`.

## 14. Schema Evolution and Observability

Adding a **`timezone`** field requires updating **request DTO, validator, mapper, OpenAPI, and tests** together. When admins need to update `active`/`role`, add a **dedicated operation and policy** rather than widening the general profile request.

- Switching from ignore-unknown to strict 400 can break older clients sending extension fields.
- Adding required fields can be breaking; adding optional fields still requires verifying defaults.
- **`@JsonAlias`/`@JsonProperty`** can widen accepted JSON names, affecting compatibility and input surface.
- Changing **`@JsonInclude`** can turn null responses into missing keys, impacting SDKs.
- Adding a property to a JPA entity must never change the public JSON contract.

Audit **actor, tenant, resource, action, outcome, and request ID** without logging plaintext tokens, passwords, or unnecessary sensitive data. Emit metrics by route template/error code instead of user ID/raw JSON to limit cardinality and prevent PII exposure.

## 15. Practice Exercise: SaaS Workspace Member

An entity has **id, tenantId, displayName, timezone, role, isSuspended, billingLimit, passwordHash, revision**. Users may only change `displayName`/`timezone`; workspace admins have a separate operation to change roles.

**Requirements (100 points):** (1) **Contract – 25:** separate request/response DTOs and OpenAPI 3.1 with `additionalProperties: false`. (2) **Spring – 30:** controller with `@Valid @RequestBody`, service extracting tenant from principal, mapper changing only two fields; explain `READ_ONLY`/`WRITE_ONLY`. (3) **Security – 25:** block `role=OWNER`, `billingLimit`, spoofed `tenantId`, nested `ownerId`; design an audited admin role endpoint. (4) **Tests – 20:** at least eight tests covering over-posting, cross-tenant, null/blank, unknown fields, PATCH paths, and responses hiding secrets.

**Solution guide:** request DTO holds only `displayName`/`timezone`, response DTO only public fields. Service loads member by `id + tenantId`, checks permissions, and sets only those two fields. Strict unknown-field policy returns 400 for unexpected `role`/`tenantId`; even if intentionally ignoring instead of rejecting, prove the DB does not change. The admin endpoint has its own DTO and policy.

## 16. Checklist and References

- [ ] Distinguish **Jackson read/deserialization** from **write/serialization**.
- [ ] Understand `READ_ONLY`, `WRITE_ONLY`, `@JsonIgnore`, `@JsonIgnoreProperties`, and `@JsonView`.
- [ ] Jackson annotations do not grant field/domain permissions by themselves.
- [ ] Request/response DTOs are per-operation allowlists.
- [ ] Never bind JPA entities or use generic `BeanUtils.copyProperties` from requests.
- [ ] Verify principal/tenant/target/field before modifying state.
- [ ] Associations/nested data have ownership validation.
- [ ] PUT/PATCH handle missing, null, and values per media type.
- [ ] Unknown/ignored field policies are tested with the real `ObjectMapper`.
- [ ] Validation and Problem Details match OpenAPI.
- [ ] `WRITE_ONLY` does not replace hashing; never log secrets.
- [ ] Integration tests prove protected fields **do not change in the DB**.

**Remember:** **mass assignment is a data-update authorization vulnerability**, not merely a parser quirk. Jackson annotations assist with read/write direction, yet durable defense comes from **DTO allowlists, service authorization, explicit mappers, transactions, and end-to-end tests**.

### Authoritative Sources

- **Jackson Databind:** `JsonProperty.Access`, `JsonIgnore`, `JsonIgnoreProperties`, `JsonView`, `DeserializationFeature`.
- **Spring Framework / Boot:** `@RequestBody`, `HttpMessageConverter`, `DataBinder`, `@RestControllerAdvice`, Spring Security.
- **Jakarta Bean Validation:** `@Valid`, `@NotBlank`, `@Size`.
- **OpenAPI 3.1 / JSON Schema 2020-12:** `readOnly`, `writeOnly`, `additionalProperties`.
- **RFC 9110, RFC 9457:** HTTP semantics, Problem Details.
- **RFC 7396, RFC 6902:** JSON Merge Patch and JSON Patch.
