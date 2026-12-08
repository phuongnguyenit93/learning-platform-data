# Unknown fields, polymorphic types, and mass assignment

An API contract defines which data structures clients are permitted to send and how the service will interpret those structures. Three issues frequently overlooked during JSON deserialization are undeclared fields (*unknown fields*), polymorphic data types (*polymorphic types*), and mapping request data onto internal properties (*mass assignment*). If the contract leaves these unspecified, clients may send unexpected data, instantiate out-of-scope object types, or overwrite attributes they have no right to modify.

In API Security, a schema does more than verify that JSON is syntactically valid. The schema forms part of the trust boundary: it constrains the accepted data shape, clarifies which fields are client-controlled, and enables testing inputs that could alter system data or behavior.

## 1. Distinguishing the three issues

| Issue | What happens? | Typical risks |
|---|---|---|
| Unknown field | Request contains properties absent from the endpoint's published schema or DTO | Client sends a mistaken field, attempts to pass internal attributes, or exploits parser discrepancies |
| Polymorphic type | A property can represent multiple subtypes, and JSON specifies which type to deserialize | Attacker selects an unexpected type, triggering dangerous object instantiation or bypassing type-specific validation |
| Mass assignment | Server automatically copies multiple properties from the request onto an object/domain entity | Caller alters `role`, `ownerId`, `tenantId`, `approved`, `balance`, or state they are not permitted to control |

These three issues are related but distinct. Rejecting unknown fields constrains request structure, but does not automatically prevent mass assignment if the DTO still includes sensitive fields. Polymorphic deserialization might use only known fields yet still be dangerous if clients are allowed to choose an unsafe subtype. Conversely, an endpoint accepting a simple DTO can still suffer mass assignment if that DTO is mapped directly onto an entity with broader attributes.

## 2. Building schemas on an allow-list principle

For every data-writing endpoint, decide upfront which fields the client genuinely needs to send. The schema should clearly describe:

- Required and optional fields.
- Data types, formats, lengths, value ranges, and item counts.
- Valid enum value sets.
- Nested structures and limits for each element.
- Which fields may appear multiple times or contain extensible properties.
- Which fields are server-generated and must never be part of the request contract.

For example, a profile update feature only needs to allow changing the display name and phone number. The client does not need to send user ID, tenant, role, or account status:

```json
{
  "displayName": "Nguyen An",
  "phoneNumber": "+84901234567"
}
```

A JSON Schema can describe this contract as follows:

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["displayName"],
  "properties": {
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    },
    "phoneNumber": {
      "type": "string",
      "maxLength": 20
    }
  }
}
```

`additionalProperties: false` specifies that the object must not contain properties outside the declared `properties` list. It helps detect requests containing out-of-contract fields. Apply the same rule to nested objects if they also have a fixed structure; locking `additionalProperties` on the outer object does not automatically close inner objects.

If a field is genuinely a map with dynamic keys, declare the value data type and bounds explicitly instead of opening the entire object. For example, `labels` might allow arbitrary keys while accepting only short strings and capping key count via application validation. Do not set `additionalProperties: true` on the whole request just to support one extensible field.

## 3. Deciding how to handle unknown fields

Two policies are commonly used:

| Policy | Behavior | Suitable when |
|---|---|---|
| Reject | Reject the request if undeclared fields are present | Write commands, sensitive operations, well-structured schemas where clients need contract errors caught |
| Ignore | Ignore undeclared fields and continue processing valid ones | Contracts requiring forward compatibility or controlled extension mechanisms |

For endpoints that modify state, accounts, permissions, or transactions, rejecting unknown fields catches client mistakes or attempts to manipulate out-of-contract properties. Errors can return `400 Bad Request` with a stable error code such as `UNKNOWN_FIELD`, without reflecting the entire client-supplied value in the error message.

An ignore policy can also be safe if the server deserializes into an allow-list DTO and never maps requests directly onto entities. However, clients may mistakenly believe a sent field took effect when the server silently ignored it. Therefore, the contract must document this behavior clearly, and tests must confirm ignored fields cause no unintended changes.

Do not choose a policy based solely on a global Jackson setting. An application may receive payloads from multiple sources with different compatibility requirements. If enabling unknown field rejection globally, assess the impact on webhooks, message consumers, and existing integrations. Validators or mapper settings can be applied per boundary, provided this does not create hard-to-reason-about variations in JSON parsing.

Beyond unknown fields, standardize handling of ambiguous inputs:

- **Duplicate property names in JSON:** some parsers take the first value, others take the last. Enable duplicate-key detection in the parser if supported by the stack and reject payloads with duplicate keys.
- **Wrong types:** do not coerce strings to numbers or numbers to booleans outside the contract. Reject invalid types instead of guessing client intent.
- **Null values:** distinguish omitted fields from fields present with `null`, especially in partial update operations.
- **Inconsistent field names:** avoid supporting multiple aliases or spelling variants if they can map onto the same sensitive attribute.

Components across the gateway, validator, application, and downstream services must interpret requests consistently. If the gateway checks one form while the service deserializes under different rules, attackers can exploit discrepancies between layers.

## 4. Unknown fields in OpenAPI

OpenAPI helps publish request contracts for clients, generate documentation, and support compatibility checks. With OpenAPI 3.1, schemas build on JSON Schema; closed objects can be described with `additionalProperties: false`:

```yaml
openapi: 3.1.0
info:
  title: Profile API
  version: 1.0.0
paths:
  /api/me/profile:
    patch:
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/UpdateProfileRequest'
      responses:
        '204':
          description: Profile updated
        '400':
          description: Request does not match the contract
components:
  schemas:
    UpdateProfileRequest:
      type: object
      additionalProperties: false
      required:
        - displayName
      properties:
        displayName:
          type: string
          minLength: 1
          maxLength: 80
        phoneNumber:
          type: string
          maxLength: 20
```

A schema serves as a contract and verification tool; it does not guarantee runtime enforcement on its own. Verify that the validation framework, JSON deserializer, and mappers behave accordingly. With OpenAPI 3.0, JSON Schema dialect differences can affect how tools behave; verify against the exact OpenAPI version and validator in use.

## 5. Polymorphic types: why type selector fields must be controlled

Polymorphism is useful when an endpoint accepts multiple variants with distinct structures. For example, a payment command might use a tokenized card or a bank transfer. A discriminator such as `kind` indicates which variant the JSON represents:

```json
{
  "kind": "card",
  "tokenizedCardId": "card_tok_123"
}
```

or:

```json
{
  "kind": "bank_transfer",
  "bankAccountReference": "acct_ref_456"
}
```

Risk arises when the server lets clients supply arbitrary class names, package names, or type identifiers and uses that value to instantiate classes. Certain polymorphic deserialization mechanisms can instantiate objects with unexpected behaviors or side effects. Successful deserialization does not imply that the type fits the business logic or that the caller is permitted to use it.

Safe principles:

1. Use a discriminator with fixed business values, such as `card` or `bank_transfer`.
2. Map the discriminator through an allow-list of known subtypes in both code and the API contract.
3. Reject undeclared type identifiers; never fall back to arbitrary classes.
4. Never enable automatic class deserialization by request-supplied names, such as broad default typing or type metadata containing fully qualified class names.
5. Validate each subtype's fields separately and check permission to use that subtype.
6. Keep sensitive decisions—such as price, account owner, payment status, and execution permissions—on the server side.

A discriminator only selects structure. It is not proof of authority, identity, or data trustworthiness.

## 6. Declaring safe polymorphism in OpenAPI

With OpenAPI 3.1, `oneOf` can be combined with a discriminator and closed schemas for each variant:

```yaml
components:
  schemas:
    PaymentRequest:
      oneOf:
        - $ref: '#/components/schemas/CardPaymentRequest'
        - $ref: '#/components/schemas/BankTransferPaymentRequest'
      discriminator:
        propertyName: kind
        mapping:
          card: '#/components/schemas/CardPaymentRequest'
          bank_transfer: '#/components/schemas/BankTransferPaymentRequest'

    CardPaymentRequest:
      type: object
      additionalProperties: false
      required:
        - kind
        - tokenizedCardId
      properties:
        kind:
          type: string
          const: card
        tokenizedCardId:
          type: string
          minLength: 1
          maxLength: 100

    BankTransferPaymentRequest:
      type: object
      additionalProperties: false
      required:
        - kind
        - bankAccountReference
      properties:
        kind:
          type: string
          const: bank_transfer
        bankAccountReference:
          type: string
          minLength: 1
          maxLength: 100
```

`oneOf` requires data to match exactly one schema in the list. `discriminator` helps tools understand how variants map, though it does not replace validation of `oneOf` and child schemas. Do not declare subtypes only in code while forgetting to update the contract, or publish subtypes in OpenAPI while runtime accepts a different set of types.

For each variant, restrict valid and required fields individually. For example, the `card` variant must not accept `bankAccountReference`; the `bank_transfer` variant must not accept `tokenizedCardId`. Sensitive fields like `amount`, `customerId`, or `paymentStatus` should be obtained by the server from trusted data rather than accepted from the payload if business rules do not require the client to supply them.

## 7. Java example: subtype allow-listing with Jackson

In Jackson, allowed subtypes can be declared using fixed logical names. The example below illustrates request structure; validation annotations and business rules must be added per application needs:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind")
@JsonSubTypes({
        @JsonSubTypes.Type(value = CardPaymentRequest.class, name = "card"),
        @JsonSubTypes.Type(value = BankTransferPaymentRequest.class,
                name = "bank_transfer")
})
public sealed interface PaymentRequest
        permits CardPaymentRequest, BankTransferPaymentRequest {
}

public record CardPaymentRequest(
        @NotBlank @Size(max = 100) String tokenizedCardId)
        implements PaymentRequest {
}

public record BankTransferPaymentRequest(
        @NotBlank @Size(max = 100) String bankAccountReference)
        implements PaymentRequest {
}
```

`JsonTypeInfo.Id.NAME` uses registered subtype names like `card`, rather than requiring clients to send Java class names. The `kind` value is not in the child records in this example because Jackson uses it to select the subtype. If the contract needs the discriminator exposed explicitly in the model or validated differently, design DTOs suited to the Jackson version in use.

Never enable broad `ObjectMapper` default typing for untrusted payloads. The allow-list configuration above must still be verified alongside the actual mapper configuration, registered modules, and loadable subtypes. Include tests proving that unknown types are rejected and no fallback instantiates unlisted objects.

After deserialization, proceed with subtype-specific validation and authorization. For instance, a merchant might be permitted to use bank transfers but not another payment type; that must be checked in the service against the principal and account policy.

## 8. Mass assignment: when requests control internal properties

Mass assignment occurs when an application automatically assigns a set of fields from a request onto an object that has more properties than the client is authorized to change. For example, a user entity might contain:

```java
@Entity
class UserEntity {
    UUID id;
    UUID tenantId;
    String email;
    String displayName;
    String phoneNumber;
    String role;
    boolean enabled;
    boolean verified;
}
```

If an endpoint accepts the entity directly or copies all JSON properties onto the entity, a caller could try sending:

```json
{
  "displayName": "An",
  "role": "ADMIN",
  "tenantId": "another-tenant-id",
  "enabled": true,
  "verified": true
}
```

Even if the UI only displays the `displayName` input, an attacker can send the other fields using an HTTP client. If a mapper automatically copies matching field names, the caller can alter roles, tenants, or account status.

High-risk properties typically include:

- Identifiers and ownership relationships: `id`, `ownerId`, `customerId`, `tenantId`.
- Permissions and account status: `role`, `permissions`, `enabled`, `verified`, `isAdmin`.
- Financial data or server-calculated values: `balance`, `price`, `discount`, `refundAmount`.
- Workflow states: `approved`, `paymentStatus`, `createdBy`, `reviewedAt`.
- Audit and concurrency attributes: `createdAt`, `updatedBy`, `version`.

## 9. Preventing mass assignment with request DTOs and explicit mapping

Create a dedicated DTO for each operation and include only the fields the client is allowed to control. After authentication and authorization, the service reads the entity within the caller's scope and sets each permitted field explicitly:

```java
public record UpdateProfileRequest(
        @NotBlank @Size(max = 80) String displayName,
        @Size(max = 20) String phoneNumber) {
}

@RestController
@RequestMapping("/api/me/profile")
@RequiredArgsConstructor
class ProfileController {
    private final ProfileService profileService;

    @PatchMapping
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void updateProfile(
            @AuthenticationPrincipal Jwt jwt,
            @Valid @RequestBody UpdateProfileRequest request) {
        profileService.update(jwt.getSubject(), request);
    }
}

@Service
@RequiredArgsConstructor
class ProfileService {
    private final UserRepository userRepository;

    @Transactional
    void update(String subject, UpdateProfileRequest request) {
        UserEntity user = userRepository.findByIdentitySubject(subject)
                .orElseThrow(UserNotFoundException::new);

        user.setDisplayName(request.displayName());
        user.setPhoneNumber(request.phoneNumber());
    }
}
```

This example assumes the token subject is safely mapped to an internal account. Real applications may need to check tenant, account status, and update permissions before assigning values. The key point is that the client does not pass a subject identifier for the server to trust; the service obtains identity from the authenticated security context and assigns only the two properties present in the DTO.

Avoid convenient yet dangerous patterns such as:

```java
// Do not use an untrusted request to update an entire entity.
objectMapper.updateValue(userEntity, requestBody);

// Do not map all identically named properties from a request onto a sensitive entity.
modelMapper.map(request, userEntity);
```

Automated mappers can still be used safely if configured with an explicit allow-list, ignoring all remaining fields and backed by verification tests. However, for sensitive operations, explicit mapping lets reviewers see the exact fields that can change.

## 10. Protecting nested objects and collections

Mass assignment does not happen only at the top-level object. Requests may contain child objects or relationship lists:

```json
{
  "displayName": "An",
  "addresses": [
    {
      "id": "address-owned-by-another-user",
      "isDefault": true,
      "ownerId": "another-user"
    }
  ]
}
```

If the service updates the entire entity graph from JSON, an attacker can attach an address belonging to another account, change the owner, or hijack default relationships. For nested objects:

- Declare child DTOs containing only updatable fields.
- Query child objects within the verified owner/tenant scope; do not trust client-supplied IDs.
- Check permissions on each child object before modifying or linking it.
- Clearly define whether a collection is replaced wholesale, appended to, or updated per item.
- Limit item counts, nesting depth, and payload size.
- Do not allow clients to assign internal relationships such as `owner`, `tenant`, `createdBy`, or access rights.

If the API allows adding a new address, the request should describe the address contents while the server sets owner and tenant from the principal. If the API allows editing an existing address, the path or command should identify the target object and the service must query that object under the caller's permissions.

## 11. PATCH and per-property update permissions

PATCH often makes mass assignment harder to spot because requests contain only partial data. Precisely define the meaning of omitted fields, `null` fields, and fields with new values.

For example, with JSON Merge Patch, omitted fields usually remain unchanged; fields sent as `null` may mean deleting the property. If the application does not permit clearing that field, it must reject the request or clearly define handling. Do not use an all-nullable DTO and blindly assign every property, as omitted fields could accidentally overwrite existing data with `null`.

If using JSON Patch with `add`, `remove`, `replace`, `move`, or `copy` operations, allow-list editable paths. Disallow paths such as `/role`, `/tenantId`, `/ownerId`, `/balance`, or nested paths reaching internal properties. For `move` and `copy`, validate both source and target paths. After applying the patch, validate the resulting state and check authorization for every change before persisting within an appropriate transaction.

A profile update endpoint might allow only these paths:

```text
/displayName
/phoneNumber
```

A valid path alone is not enough for every actor to use it. If an attribute may only be updated by support staff or administrators, enforce a separate policy for that actor and operation.

## 12. Unknown fields and API versioning

Rejecting unknown fields keeps contracts strict, but it can affect independent client and server deployments. For instance, a new client sends `preferredLanguage` while an older server does not yet support it. If the older server rejects unknown fields, the request fails; if it ignores them, the request may succeed without updating the language.

To manage compatibility:

- Add optional fields in a backward-compatible way when possible; older clients omitting the new field continue working.
- Have clients start sending a field only after the server supports it and publishes the updated schema.
- For breaking changes, use versioning or a controlled rollout process.
- Deploy servers that understand the new field first, and then release clients that send it.
- Maintain contract tests across supported client/server versions.
- Do not relax validation across all endpoints just so one new client can roll out early.

For security-sensitive data, rejecting unknown fields is usually easier to control. For endpoints needing intentional extensibility, create a dedicated extension section with bounded size, types, namespace, and usage permissions; never let extension properties map automatically onto domain entities.

## 13. Testing schemas, polymorphism, and mass assignment

Tests must prove both that valid data is accepted and that out-of-contract data is rejected or ignored according to policy. A baseline test suite should include:

| Category | Test input | Expected outcome |
|---|---|---|
| Unknown field | Add `isAdmin` to profile DTO | Rejected if contract is strict; if ignored by policy, no permission change occurs |
| Nested unknown field | Add `ownerId` inside child address object | Cannot change owner or tenant |
| Duplicate key | Send two `role` or `displayName` keys in JSON | Parser rejects per duplicate-key policy |
| Wrong type | Send object instead of string or string instead of number | Returns stable validation error without out-of-contract coercion |
| Polymorphic allow-list | Send undeclared `kind` | Deserialization fails; unlisted subtypes are never instantiated |
| Polymorphic field mix | Send fields from another subtype alongside current discriminator | Rejected per strict schema or ignored by processing |
| Mass assignment | Send `role`, `tenantId`, `enabled`, `verified` in profile update | Server-managed fields remain unchanged |
| Object ownership | Send an address ID belonging to another user | Cannot read, modify, or link that address |
| PATCH semantics | Test omitted fields, `null`, updated values, and forbidden patch paths | Behavior matches contract; disallowed paths are rejected |
| Version compatibility | Old and new clients send schemas per supported versions | Rollout causes no data loss or silent omission of critical changes |

Beyond unit tests for DTOs and deserializers, run integration tests through real HTTP endpoints. Inspect the database after requests to verify sensitive properties did not change; checking only the HTTP status code is not enough. For subtypes or patches with side effects, also verify the resulting messages, events, or service calls.

## 14. Logging and error responses

When a request violates a schema, logs may record the endpoint, correlation ID, authenticated actor, validation error code, and offending field name if policy allows. Do not log full payloads, tokens, payment data, or sensitive personal values solely for debugging.

Error responses should tell the client the request is invalid and how to fix it at an appropriate level of detail, for example:

```json
{
  "code": "UNKNOWN_FIELD",
  "message": "Request contains a field that is not supported.",
  "correlationId": "req-7f31"
}
```

Do not return stack traces, internal class names, Java packages, or deserializer configuration details. Technical details needed for investigation should be kept in access-controlled logs with secrets stripped.

## 15. Secure request contract design checklist

- [ ] Request DTOs contain only the fields clients genuinely need to control.
- [ ] Unknown fields have an explicit reject or ignore policy per endpoint.
- [ ] Nested objects and dynamic maps have dedicated schemas, limits, and rules.
- [ ] Duplicate keys and invalid type coercions are handled consistently.
- [ ] Polymorphic types use fixed discriminators and subtype allow-lists.
- [ ] Classes are never deserialized by client-supplied names, nor is broad default typing enabled for untrusted data.
- [ ] Each subtype is validated and authorized per actor/context.
- [ ] Requests are never bound directly onto entities or objects containing internal properties.
- [ ] Mappings update only permitted fields; owner, tenant, role, and sensitive states remain server-controlled.
- [ ] PATCH distinguishes absent fields, `null`, and new values; JSON Patch restricts paths.
- [ ] Contract and integration tests verify both responses and post-request data state.
- [ ] Logs and errors do not leak sensitive payloads or internal details.

## Conclusion

Unknown fields, polymorphic types, and mass assignment all concern how the server interprets client-controlled data. API contracts must close structures where appropriate, specify unknown-field policies, restrict subtypes via discriminator allow-lists, and separate request DTOs from domain entities. Services must continue verifying permissions at the object and property levels before making updates. When schemas, deserializers, mappers, and authorization enforce one consistent contract, APIs reduce the risk of clients manipulating data types or attributes beyond their authority.
