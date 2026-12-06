# Controlling Creators, Setters, and Custom Code with Side Effects

When Jackson reads JSON into a Java object, it can invoke constructors, static factories, setters, builder methods, field mutators, or custom deserializers. Each of these points is application code triggered by input data. If they do more than construct and assign data, a JSON request can inadvertently trigger unintended behavior such as writing to a database, emitting events, loading resources, mutating shared state, or calling external services.

This is an input security issue, not merely a class-design issue. A JSON property can alter sensitive fields if the model lets Jackson assign them directly; a setter with side effects can fire right during deserialization; a custom deserializer can run code with higher privileges than the request sender holds. Therefore, clearly govern which constructors, factories, and setters Jackson is allowed to call, and keep binding simple, bounded, and predictable.

The core principle is to deserialize only into types designed for that boundary. Use request DTOs with field allowlists, keep constructors and setters pure, validate data before creating domain commands, and leave authorization and business execution to the application service. Never treat annotations or custom deserializers as a standalone authorization barrier.

## 1. What Code Can Jackson Invoke During Deserialization?

Jackson does not simply write values straight into memory. Depending on the model and configuration, it can trigger multiple extension points:

| Mechanism | How Jackson Uses It | Risk If Code Has Side Effects |
|---|---|---|
| Default constructor | Instantiates object before assigning properties | Constructor may open resources or mutate external state. |
| Parameterized constructor | Collects creator properties then invokes constructor | May execute actions before the full request is validated. |
| Static factory with JsonCreator | Invokes factory to construct instance | Factory may query, write data, or select implementations from input. |
| Setter with JsonProperty/JsonSetter | Invokes setter as each property is read | Setter may publish events, call repositories, or update other objects. |
| Builder | Invokes builder methods then build() | Builder methods or build() may run extra logic. |
| Field mutator | Assigns fields directly if visibility/config allows | Can bypass validation and setter guards. |
| Custom JsonDeserializer | Runs application-defined code | Can access dependencies, resources, or perform actions beyond binding responsibility. |
| Polymorphic type resolution | Selects subtype by type ID | Overly broad config can allow instantiating unintended types. |

Simple setter example:

```java
public class UserRequest {
    private String displayName;

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

This setter only assigns data to the object, making it predictable. By contrast, the following setter behaves differently:

```java
public void setEmail(String email) {
    this.email = email;
    emailService.sendVerificationEmail(email);
}
```

As soon as Jackson reads the email property, the setter can send an email immediately. If a later field is invalid and causes the whole deserialization to fail, the email may still have been sent. If a client sends duplicate properties, the setter can even run multiple times.

Therefore, setters invoked by Jackson should only update local state on the DTO/model. Side effects must happen only after the entire input has been validated and the use case has verified authorization.

## 2. Separate Binding from Business Execution

Deserialization should answer questions about the data:

- Is the JSON structurally valid?
- Which properties are allowed?
- Are values of the right types and within bounds?
- Are required fields present?
- Does the object satisfy basic invariants needed to exist?

The application service/domain layer answers:

- Does the caller have permission to modify this resource?
- Does current state allow the operation?
- Should database writes, events, or external service calls occur?
- Is the operation valid within the current transaction?

Never invoke actions from the second group inside constructors, setters, or custom deserializers. Those hooks are called by Jackson during data conversion and can run before validation or authorization finishes.

A clean processing flow:

```text
HTTP request
    |
    v
Jackson parser / databinding
    |
    v
Request DTO (data only)
    |
    v
DTO validation
    |
    v
Application service
    |
    +--> Authorization
    |
    +--> Domain rules
    |
    +--> Database / events / external services
    |
    v
Response
```

Placing side effects after authorization prevents unauthorized users from triggering actions merely by submitting a property.

## 3. Use Request DTOs Instead of Deserializing Directly into Entities

A common mistake is binding JSON directly into a JPA entity or domain aggregate:

```java
@PostMapping("/users/{id}")
public User update(
        @PathVariable Long id,
        @RequestBody User user) {
    return userRepository.save(user);
}
```

If the entity has properties like role, enabled, ownerId, balance, passwordHash, or internalStatus and Jackson can bind them, a client can send extra fields to alter unintended state. This is mass assignment / over-posting.

Create a DTO containing only the fields the endpoint allows:

```java
public record UpdateUserRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @Email
    String contactEmail
) {}
```

The controller passes the DTO to the service:

```java
@PutMapping("/users/{id}")
public UserView update(
        @PathVariable Long id,
        @Valid @RequestBody UpdateUserRequest request,
        Authentication authentication) {

    return userService.updateProfile(
        id,
        authentication,
        request
    );
}
```

The service loads the entity, verifies authorization, and calls domain methods:

```java
public UserView updateProfile(
        Long id,
        Authentication actor,
        UpdateUserRequest request) {

    User user = userRepository.findById(id)
        .orElseThrow(UserNotFoundException::new);

    authorization.requireCanEditProfile(actor, user);
    user.changeProfile(request.displayName(), request.contactEmail());

    return userMapper.toView(userRepository.save(user));
}
```

In this example, the client cannot set role or ownerId because they are absent from the request DTO. The service decides which resource is updated and under what conditions. If an endpoint truly allows changing roles, provide a dedicated command and separate authorization for that action.

## 4. Controlling Creators with JsonCreator

Jackson can use constructors or static factories annotated with JsonCreator. This is a good pattern for creating immutable objects, yet creators remain code invoked by input data.

Example:

```java
public final class Money {
    private final BigDecimal amount;
    private final String currency;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public Money(
            @JsonProperty(value = "amount", required = true)
            BigDecimal amount,
            @JsonProperty(value = "currency", required = true)
            String currency) {

        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (currency == null || !currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("invalid currency code");
        }

        this.amount = amount;
        this.currency = currency;
    }

    public BigDecimal getAmount() { return amount; }
    public String getCurrency() { return currency; }
}
```

The creator receives values mapped by Jackson, validates local invariants, and constructs the object. The constructor does not query a database, emit events, or call external services. Thus, the object is constructed only once basic conditions hold.

### 4.1. Choose an Explicit Creator Mode

JsonCreator has main modes:

| Mode | Meaning |
|---|---|
| PROPERTIES | Parameters are bound from named JSON properties. |
| DELEGATING | The entire JSON value is bound into a single creator parameter. |
| DEFAULT | Jackson infers interpretation from metadata and creator rules. |

For objects with multiple properties, PROPERTIES is typically explicit and clear:

```java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public SearchRequest(
    @JsonProperty("query") String query,
    @JsonProperty("page") Integer page) {
    // Validate and assign.
}
```

For value objects representing a scalar, DELEGATING can be suitable:

```java
public final class CountryCode {
    private final String value;

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public CountryCode(String value) {
        if (value == null || !value.matches("[A-Z]{2}")) {
            throw new IllegalArgumentException("invalid country code");
        }
        this.value = value;
    }
}
```

An explicit mode avoids ambiguity when a class has multiple constructors/factories. Always supply explicit property names via JsonProperty; do not rely on Java parameter names unless compiler settings or the parameter-names module guarantee that metadata.

### 4.2. Creators Must Validate Data Before Establishing State

A creator should:

- Check nulls and required values.
- Validate local ranges and formats.
- Normalize values if specified by the contract.
- Assign all final fields.
- Never leave an object in a half-initialized state.

A creator should not:

- Write to a database or send messages.
- Call external APIs.
- Inspect the current user/session to decide permissions.
- Insert objects into global caches.
- Perform operations requiring rollback if a later property fails.

Constructors can throw IllegalArgumentException when invariants fail; Jackson typically wraps construction failures in mapping exceptions. At the API boundary, translate them into suitable validation errors without leaking internal stack traces to clients.

### 4.3. Controlling Missing and Null Creator Properties

For creator-based binding, you can enable:

```java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
    .enable(DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES)
    .build();
```

- FAIL_ON_MISSING_CREATOR_PROPERTIES rejects creator properties that are absent.
- FAIL_ON_NULL_CREATOR_PROPERTIES rejects creator properties receiving explicit null.

These two states differ. Mapper-level settings can affect many DTOs, so enable them only when that mapper's contract truly requires all creator properties to be mandatory. When only a single field must be required, use validation/creator checks tailored to that type.

JsonProperty(required = true) primarily serves as metadata for creator properties; do not treat it as general validation across all mutable fields or setters. For mutable fields, confirm presence via validation or custom deserializers.

## 5. Controlling Setters and JsonSetter

Setters are hooks Jackson can call while reading each property. Good setters only check and assign values on the current object:

```java
public class ProfileRequest {
    private String displayName;

    @JsonSetter("displayName")
    public void setDisplayName(String displayName) {
        if (displayName != null && displayName.length() > 80) {
            throw new IllegalArgumentException("displayName is too long");
        }
        this.displayName = displayName;
    }
}
```

Do not perform actions such as sending email, recording audit events, calling repositories, or updating other objects inside a setter. If a setter is invoked twice due to duplicate properties in input, side effects can also repeat.

### 5.1. JsonSetter and Null Policies

JsonSetter allows controlling how explicit null values are handled:

```java
public class CreateUserRequest {
    private String username;

    @JsonSetter(
        value = "username",
        nulls = Nulls.FAIL
    )
    public void setUsername(String username) {
        this.username = username;
    }
}
```

Commonly used null policies:

| Policy | Behavior |
|---|---|
| SET | Assigns null to the property for the target type. |
| SKIP | Skips assignment when input is null. |
| FAIL | Fails when encountering explicit null. |
| AS_EMPTY | Uses the empty value provided by the target type's deserializer. |
| DEFAULT | Uses Jackson's default policy. |

You can use contentNulls to control null elements inside collections/maps. Example:

```java
@JsonSetter(contentNulls = Nulls.FAIL)
public void setTags(List<String> tags) {
    this.tags = tags;
}
```

This rejects null elements inside the collection when Jackson applies that setter. Distinguish a null property from null elements inside a collection. A null list and a list containing a null element are two different inputs.

### 5.2. Missing Is Not the Same as Explicit Null

JsonSetter null policies apply only when a property appears with JSON null. If the property is omitted, the setter is usually not called and the field keeps its initial/default value. Therefore:

- Missing: no setter invocation.
- Explicit null: setter/deserializer receives null per the null policy.
- Empty string: setter receives an empty string.

For PATCH endpoints, use a dedicated presence representation if you need to distinguish all three states. Never infer from a final null value whether the client omitted the property or sent null.

### 5.3. Setters Should Not Depend on Field Order

Jackson reads properties in input token order. One setter can be invoked before or after another depending on the JSON. Do not write setters assuming another field has already been assigned:

```java
public void setEndDate(LocalDate endDate) {
    if (endDate.isBefore(startDate)) {
        throw new IllegalArgumentException("endDate precedes startDate");
    }
    this.endDate = endDate;
}
```

If startDate appears after endDate, the value seen by the setter may not be populated yet. Collect fields first and validate cross-field relationships in constructors, creators, or post-binding validation.

## 6. Builders Are Also Code Invoked by Jackson

With @JsonDeserialize(builder = ...), Jackson calls builder methods for each property and then calls build():

```java
@JsonDeserialize(builder = UserCommand.Builder.class)
public final class UserCommand {
    private final String username;
    private final String displayName;

    private UserCommand(Builder builder) {
        this.username = builder.username;
        this.displayName = builder.displayName;
    }

    @JsonPOJOBuilder(withPrefix = "")
    public static class Builder {
        private String username;
        private String displayName;

        public Builder username(String value) {
            this.username = value;
            return this;
        }

        public Builder displayName(String value) {
            this.displayName = value;
            return this;
        }

        public UserCommand build() {
            return new UserCommand(this);
        }
    }
}
```

Both builder methods and build() execute during deserialization. Therefore, they must also avoid side effects. You can check formats/ranges inside build() and construct an immutable object once all properties have been gathered.

Do not publish messages or save to a database inside individual builder methods. If build() causes side effects, an error during binding/response handling can leave unintended state changes. Keep builders as data collectors and let the application service execute business logic.

## 7. Avoid Field Mutators That Accidentally Widen the Write Surface

Jackson can discover properties through getters/setters, field visibility, annotations, and mapper features. Having a private field with no setter does not always guarantee it cannot be assigned: annotations, mix-ins, or visibility configuration can alter accessibility.

Do not configure a mapper to expose all private fields on every class without a clear need. For boundaries receiving untrusted data:

- Expose only permitted properties on request DTOs.
- Avoid binding directly into entities/domain aggregates.
- Audit mix-ins and visibility overrides.
- Never allow setters/field mutators to let clients modify IDs, owners, roles, or internal state.
- Use separate commands for sensitive actions.

### 7.1. JsonProperty.Access

JsonProperty.Access can express access direction:

```java
public class AccountView {
    @JsonProperty(access = JsonProperty.Access.READ_ONLY)
    private String accountId;

    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    private String newPassword;
}
```

- READ_ONLY: the property is used during serialization but ignored from input during deserialization.
- WRITE_ONLY: the property is accepted during deserialization but omitted from output.
- READ_WRITE: the property participates in both directions.

These are mapping rules, not authorization. READ_ONLY can prevent clients from setting a field via standard databinding, yet the service must still enforce who is allowed to change that field via a use case. WRITE_ONLY fits inputs like a new password, yet the application must still hash/validate the password in the service before saving.

If a property is exposed via a custom deserializer or another binding path, verify actual behavior with tests. Do not rely solely on annotations on entities to guard sensitive data.

## 8. Unknown Properties and Duplicate Properties

For request commands, unrecognized fields can signal client typos or attempts to probe internal properties. Keep strict unknown-property handling enabled:

```java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();
```

In vanilla Jackson Databind, this feature is typically enabled by default; frameworks or application configs may disable it. Verify the actual mapper in use rather than assuming defaults.

If newer fields must be ignored on response/event consumers, enable unknown-ignoring only on the specific DTO with JsonIgnoreProperties(ignoreUnknown = true) or on a dedicated mapper. Do not disable strict mode globally if commands rely on rejecting unknown fields.

Duplicate properties are a distinct case:

```json
{
  "role": "user",
  "role": "admin"
}
```

If the parser accepts duplicates, a setter may be called multiple times and a later value can overwrite an earlier one. Enable strict duplicate detection:

```java
JsonFactory factory = JsonFactory.builder()
    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

Parser-level duplicate detection catches repeats early and consistently before setters/creators process conflicting values. In custom deserializers, maintain seen flags to report errors citing the exact field name.

## 9. Controlling Custom Deserializers

Custom deserializers are application-written code invoked whenever Jackson encounters the corresponding type. They can do anything Java code with those permissions can do; therefore, constrain their responsibilities tightly.

A deserializer should:

- Read tokens per the contract.
- Validate token types, presence, and ranges.
- Bound strings, collections, and nesting as needed.
- Construct DTOs/value objects via pure constructors/factories.
- Throw JsonMappingException with helpful field context on invalid input.
- Use DeserializationContext to reuse nested deserializers and Jackson settings properly.

A deserializer should not:

- Write to databases or update existing entities.
- Send emails, messages, or webhooks.
- Call external APIs.
- Read arbitrary files from client-supplied paths.
- Perform authorization based on self-declared client data.
- Access mutable singletons to hold state across requests.

Example of a pure custom deserializer:

```java
public final class PositiveAmountDeserializer
        extends JsonDeserializer<BigDecimal> {

    @Override
    public BigDecimal deserialize(
            JsonParser parser,
            DeserializationContext context) throws IOException {

        if (!parser.currentToken().isNumeric()) {
            throw JsonMappingException.from(
                parser, "amount must be a JSON number"
            );
        }

        BigDecimal value = parser.getDecimalValue();
        if (value.signum() <= 0 || value.scale() > 2
                || value.precision() > 14) {
            throw JsonMappingException.from(
                parser, "amount is outside the allowed range"
            );
        }

        return value;
    }
}
```

The deserializer only checks representation and returns the value. It does not know whether an account has sufficient balance; the service checks that when running the use case.

### 9.1. Do Not Store Mutable Request Context in Shared Deserializers

Jackson can cache serializers/deserializers and reuse them across reads. Never keep mutable fields such as currentUser, currentTenant, or currentRequest in a shared deserializer instance:

```java
// Unsafe if the deserializer is shared across requests.
private User currentUser;
```

Concurrent requests can overwrite each other's context. If contextual configuration is needed, use ContextualDeserializer to construct immutable instances configured from property metadata. When actor/tenant info is needed, pass it into the application service after the DTO is constructed and validated—never embed request state inside a singleton deserializer.

## 10. Polymorphic Deserialization and Safe Subtype Selection

Polymorphic JSON can include a discriminator so Jackson selects a subclass. Overly broad configuration can let input choose Java types the application never anticipated.

Prefer logical IDs with an allowlist:

```java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = BankTransfer.class, name = "bank-transfer")
})
public abstract class PaymentCommand {
}
```

Clients can only pick subtypes from the registered list. Never use client-supplied type IDs to load arbitrary classes.

Avoid Id.CLASS or permissive default typing for untrusted JSON. If the application genuinely requires default typing, configure PolymorphicTypeValidator with a proper base type/subtype allowlist and test disallowed inputs. Do not enable broad polymorphic typing merely to deserialize interfaces or abstract classes.

Even with Id.NAME, registered subtypes still have their own constructors, setters, and deserializers. Audit instantiation hooks of each subtype to confirm none perform unintended side effects when Jackson creates the object.

## 11. JacksonInject and Injected Data

Jackson can inject values from mapper configuration via JacksonInject:

```java
public class ImportRequest {
    private String fileName;
    private String tenantId;

    @JacksonInject("importPolicy")
    private ImportPolicy importPolicy;
}
```

Injected values come from InjectableValues or mapper configuration rather than normal JSON properties. This can supply configuration/context to certain models, yet you must distinguish server-trusted data from client-submitted data.

Do not inject side-effecting services into request DTOs and call them from setters/creators. Doing so couples deserialization to container state and complicates testing. Business dependencies belong in the service layer after binding.

When using JacksonInject, register only trusted values in the appropriate mapper scope. Never let clients dictate injectable values by submitting property names or type IDs.

## 12. Constructors, Setters, and Partial Failures

Another reason to avoid side effects during binding is that deserialization can fail partway through:

```json
{
  "displayName": "An",
  "email": "an@example.test",
  "age": "not-a-number"
}
```

Jackson may already have invoked the setters for displayName and email before failing on age. If a setter wrote to the database or emitted an event, partial side effects occurred even though the overall request failed to build an object.

If setters only assign local DTO fields, the failed object is never returned to the service and can be discarded cleanly. That is why binding code must stay free of side effects.

Do not try to roll back side effects inside a deserializer catch block. A deserializer is not a transaction coordinator and may not know every action that fired. Move actions out of binding so they only start once input is complete, valid, and authorized.

## 13. Resource Limits Are Also Part of Input Control

Even pure creators and setters can be abused to exhaust resources if inputs are oversized. Enforce limits across layers:

- HTTP servers/API gateways limit request body bytes and timeouts.
- Jackson Core limits nesting depth, string length, and number length via StreamReadConstraints.
- Custom deserializers limit element counts, map entry counts, or total nodes before allocating.
- Domain constructors enforce final ranges and invariants.

Jackson Core configuration example (StreamReadConstraints is available from Jackson Core 2.15):

```java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(32)
    .maxStringLength(4_096)
    .maxNumberLength(64)
    .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

Example limits must be tuned to your contract and workload. StreamReadConstraints does not replace request body limits or array element count limits. Do not apply a single threshold across every endpoint if their profiles differ; configure separate factories/mappers for boundaries with special payloads.

## 14. Do Not Use Annotations as an Authorization Mechanism

Annotations such as JsonIgnore, JsonProperty.Access.READ_ONLY, JsonSetter(nulls = FAIL), and JsonIgnoreProperties control mapping behavior. They do not answer whether a user is authorized to perform an operation.

For example, READ_ONLY can prevent a property from being assigned via standard databinding, yet:

- Another endpoint might use a different DTO.
- A custom deserializer might handle the property differently.
- A service might update the field via another code path.
- Permission to change a field might depend on the actor, resource owner, or current state.

Therefore:

1. DTOs contain only the fields the endpoint permits clients to send.
2. Services authenticate the actor and authorize resource access before mutating state.
3. Domain methods enforce invariants.
4. Annotations merely support serialization/deserialization contracts.
5. Test authorization independently from Jackson mapping tests.

Do not let clients send role, ownerId, isAdmin, or internal state simply because a setter checks some values. Those fields require dedicated commands and separate permissions if they can ever be changed.

## 15. Testing Creators, Setters, and Custom Code

Tests should verify both bound values and that binding triggers no side effects.

### 15.1. Testing Creator Validation

```java
@Test
void rejectsInvalidMoneyDuringCreation() {
    String json = """
        {"amount":-10,"currency":"USD"}
        """;

    assertThrows(JsonMappingException.class, () ->
        mapper.readValue(json, Money.class)
    );
}
```

This test confirms constructor invariants apply when Jackson constructs the value object. Specific wrapper exceptions can vary by Jackson version; at the API boundary, verify mapping failures translate to suitable validation responses.

### 15.2. Testing That Setters Cause No Side Effects

Create a pure-setter DTO alongside a mocked service. Deserialize a request and verify the service has not been invoked. Only when the application service runs after validation/authorization should side effects occur.

Do not write tests that depend on setter invocation order unless property order is part of the contract.

### 15.3. Testing Disallowed Fields

Send a request containing fields such as role or ownerId:

```json
{
  "displayName": "An",
  "role": "ADMIN",
  "ownerId": "someone-else"
}
```

Verify the request DTO cannot alter internal values. If the endpoint uses strict unknown-property handling, verify unknown fields are rejected. If the endpoint deliberately ignores unknowns, verify those fields have zero effect on domain state.

### 15.4. Testing Nulls and Duplicates

Test:

- Missing required creator properties.
- Explicit null for required creator properties.
- Setters receiving explicit null with Nulls.FAIL.
- Missing properties skipping the setter and keeping contract defaults.
- Duplicate properties rejected by the parser.
- Collections containing null elements when contentNulls = FAIL.

### 15.5. Testing That Custom Deserializers Do Not Call Services

Use mock/fake services to verify deserialization does not invoke repositories, message publishers, or HTTP clients. Only after the DTO is created should the service perform the corresponding use-case operations.

### 15.6. Testing Polymorphic Allowlists

Verify:

- Valid type IDs instantiate the right subtype.
- Unregistered type IDs are rejected or routed to a defined fallback.
- Type IDs cannot select classes outside the allowlist.
- Each subtype's constructors/setters have no unintended side effects.

## 16. Common Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| JSON request sends email or emits events | Setter performs side effects | Move actions to application service after validation/authorization. |
| Client modifies role/owner/status | Deserializing directly into entity with writable properties | Use allowlisted request DTOs and dedicated commands for sensitive fields. |
| Setter checks fail when another field is unset | Dependency on JSON property order | Validate cross-field rules after gathering all data. |
| Object created despite missing crucial fields | Creator/defaults lack required policy | Use creator validation or appropriate missing/null creator features. |
| Explicit null unexpectedly accepted | Setter uses default null policy | Use JsonSetter(nulls = FAIL) or explicit validation. |
| Builder causes partial updates | Builder method/build() has side effects | Keep builders pure and build objects only from complete input. |
| Custom deserializer leaks context across requests | Mutable actor/tenant stored in cached instance | Use immutable/contextual instances; pass actor to service. |
| Input selects unintended subtype | Polymorphic typing too permissive | Use Id.NAME with allowlist; avoid Id.CLASS/permissive default typing. |
| Deserialization fails yet side effect already ran | Side effect executed before full JSON validated | Never run side effects in creators/setters/deserializers. |
| Annotations mistaken for authorization guarantee | Confusing mapping policy with access control | Enforce permissions in application service and test separately. |

## 17. Safe Design Checklist

1. Identify JSON ingress boundaries and create dedicated request DTOs per endpoint.
2. Expose only properties clients are allowed to submit; avoid binding directly into entities/aggregates.
3. Use JsonCreator with explicit modes for immutable value objects and enforce local invariants in constructors.
4. Keep setters/builder methods pure—no repository access, messaging, or API calls.
5. Use JsonSetter null policies to express explicit null handling; distinguish missing from null when required by contract.
6. Enforce required creator properties via constructors/validation and suitable features.
7. Restrict field mutators, visibility overrides, and mix-ins that widen writable properties unexpectedly.
8. Keep strict unknown/duplicate handling for sensitive commands; ignore unknowns only at intentional boundaries.
9. Write custom deserializers strictly for parsing, bounding, and mapping; never embed side effects or authorization.
10. For polymorphism, use stable subtype IDs and allowlists; never load arbitrary classes from input.
11. Set request/token/collection limits so binding cannot exhaust resources.
12. Perform authorization, business rules, and side effects only after DTOs are created and validated.
13. Test sensitive fields, setter/creator side effects, null/missing cases, duplicates, subtypes, and mid-stream failures.

Jackson can invoke constructors, factories, setters, builders, and custom deserializers right while reading input. Treat each of these hooks as part of the untrusted-input surface. When creation hooks strictly parse, validate structure, and construct local objects—leaving authorization and side effects to the application service—failed requests leave no partial changes behind and clients cannot abuse property binding to trigger unauthorized actions.
