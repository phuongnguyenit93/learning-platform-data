# Avoid Using Conversion as a Guarantee of Deep Copying or Business Validation

Jackson can convert a Java value to another type using ObjectMapper.convertValue. This API is very convenient when turning a request DTO into another model, converting a POJO into a Map, or mapping an intermediate structure to a DTO. Because the operation often takes a single line of code, people sometimes treat it as a way to copy objects or as a step confirming data validity.

Both assumptions are unsafe. convertValue is a conversion operation governed by Jackson's serialization/deserialization rules. It builds an intermediate token representation and maps that representation to the target type. It does not promise a deep copy of the entire object graph, preservation of all reference relationships, or full enforcement of application business rules.

To perform deep copying, define explicitly which objects must be copied, which are shared, and how reference cycles are handled. To confirm data validity, perform validation at the right layers: JSON structure, DTO constraints, domain invariants, and use-case business rules. Conversion can be one step in a pipeline, but it does not replace those responsibilities.

## 1. What does convertValue do?

ObjectMapper.convertValue takes a source value and converts it to a target type using Jackson metadata:

```java
UserDto dto = mapper.convertValue(userEntity, UserDto.class);
```

Or converts into a map:

```java
Map<String, Object> values = mapper.convertValue(
    userEntity,
    new TypeReference<Map<String, Object>>() {}
);
```

And converts a collection with a specific element type:

```java
JavaType targetType = mapper.getTypeFactory()
    .constructCollectionType(List.class, UserDto.class);

List<UserDto> users = mapper.convertValue(sourceUsers, targetType);
```

convertValue is useful when source and target structures can be represented through Jackson's rules. It generally incurs less overhead than generating a JSON string and reading that JSON string back, because Jackson uses an internal token buffer instead of producing a full textual JSON string.

### 1.1. Execution model

Conceptually, the process resembles:

```text
Source Java value
       |
       v
Jackson serializer
       |
       v
TokenBuffer
       |
       v
Jackson deserializer for target type
       |
       v
Target Java value
```

This has an important consequence: the outcome depends on how Jackson sees the source object during serialization and how it instantiates the target object during deserialization. Getters, custom serializers, annotations, mix-ins, modules, naming strategies, and mapper configuration can all affect the intermediate representation.

convertValue is not a direct field-to-field assignment between two objects. Nor is it a general-purpose Java cloning mechanism.

### 1.2. DTO conversion example

```java
public record CreateUserRequest(String username, String email) {}

public record UserProfile(String username, String email) {}

CreateUserRequest request =
    new CreateUserRequest("an", "an@example.test");

UserProfile profile =
    mapper.convertValue(request, UserProfile.class);
```

In this simple example, property names and types are compatible so conversion is convenient. However, successfully constructing UserProfile only proves Jackson can map the request's representation to the target type. It does not prove the email belongs to the current user, the username is not already taken, or the caller is authorized to create an account.

## 2. Why convertValue is not a deep copy guarantee

Deep copying generally means producing a new object graph in which mutable objects are independent of the source graph. However, this concept must be defined by the domain:

- Must copies be made of every mutable child object?
- Should shared aliasing be preserved when two properties point to the same object?
- Should reference cycles be preserved?
- Should immutable objects be copied or shared?
- Should resources like streams, sockets, file handles, or entity proxies be copied?
- Should identity, caches, lazy-loading state, and internal state be preserved?

convertValue provides no general contract for these questions. It converts the representation Jackson serializes, then constructs the target type per the current deserializer and configuration.

### 2.1. Ignored fields can disappear

Example:

```java
public class User {
    private String username;
    private String passwordHash;
    private String internalNote;

    @JsonIgnore
    public String getPasswordHash() {
        return passwordHash;
    }

    // Other getters and setters
}
```

When serializing User, the passwordHash property is omitted from the representation. When converting to a type with a matching field, Jackson cannot recover a value that was never written into the buffer.

Other mechanisms can also cause data loss:

- JsonIgnore or JsonIgnoreProperties.
- JsonInclude excluding null or empty values.
- JsonView when a writer uses a restricted view.
- JsonFilter or custom property filters.
- Custom serializers writing only part of an object.
- Unrecognized getters or properties renamed by naming strategies.
- Write-only/read-only properties or asymmetric access configuration.

Therefore, a successful conversion does not prove every source field was copied.

### 2.2. Reference relationships can change

Suppose two properties point to the same object:

```java
Address shared = new Address("Da Nang");

Customer customer = new Customer();
customer.setBillingAddress(shared);
customer.setShippingAddress(shared);
```

In the source Java graph, both properties share the same reference. A normal JSON representation describes each property's value; it does not automatically express that two properties point to the same heap address.

During deserialization, Jackson may instantiate two independent Address instances. Then:

```java
copy.getBillingAddress() != copy.getShippingAddress()
```

even though both objects contain identical data. If the application needs to preserve aliasing or object identity, configure and test an appropriate identity/reference mechanism, such as JsonIdentityInfo in supported graphs. Do not assume a normal conversion preserves graph topology.

### 2.3. Reference cycles and complex graphs

A Java graph can contain cycles:

```java
Department department = new Department();
Employee employee = new Employee();

department.setManager(employee);
employee.setDepartment(department);
```

Tree-shaped JSON cannot directly represent reference cycles without an identity/reference mechanism. Default serializers may fail with self-reference or recursion errors; identity configuration may represent references via IDs. If conversion is not configured for this graph, do not treat convertValue as a cloning solution.

### 2.4. Immutable types and external resources

Strings, enums, certain immutable value types, or cached values can be safely shared among multiple objects. Conversely, resources like InputStream, Socket, EntityManager, lazy proxies, threads, or file handles cannot meaningfully be cloned simply by converting a JSON representation.

A custom serializer may skip the resource, write an ID, or write replacement metadata. The target object then lacks the same resource state as the source.

## 3. When does convertValue resemble a deep copy?

For simple POJOs having only data fields, no complex references, a default serializer writing all properties, and a target using standard bean deserializers, convertValue(source, Source.class) often creates a new object with the same data. Ordinary child objects may also be recreated from tokens.

Example:

```java
User source = new User();
source.setUsername("an");
source.setAddress(new Address("Da Nang"));

User copy = mapper.convertValue(source, User.class);
```

In a typical configuration, copy and source can be two distinct instances, and the inner Address can also be two distinct instances. This can be helpful in certain scenarios, but it is only an artifact of a specific model and configuration.

If the application relies on this behavior, write tests checking the exact attributes and reference relationships that must be preserved. Do not generalize from one simple POJO to all object types in the system.

### 3.1. Testing data and testing identity are two different things

```java
assertEquals(source.getUsername(), copy.getUsername());
assertNotSame(source, copy);
```

These two assertions only check scalar data and root reference. If deep copying is required, also verify mutable child objects:

```java
assertNotSame(source.getAddress(), copy.getAddress());

source.getAddress().setCity("Hue");
assertEquals("Da Nang", copy.getAddress().getCity());
```

If two properties must continue sharing the same object inside the copy, test that relationship as well:

```java
assertSame(copy.getBillingAddress(), copy.getShippingAddress());
```

A test that only checks equals() does not prove objects are reference-independent. A test that only checks assertNotSame at the root also does not prove child nodes were deep-copied.

## 4. convertValue is not business validation

Jackson can verify certain conditions during binding:

- JSON has valid syntax.
- Tokens can be converted to the target Java type.
- Required creator properties are present per configuration.
- Custom deserializers accept the structure and values.
- Constructors or factories called during object creation can guard invariants.

Those checks are not equivalent to business validation.

For example, the following conversion may succeed:

```java
CreateTransferRequest request =
    mapper.convertValue(input, CreateTransferRequest.class);
```

Yet it does not confirm:

- The source account belongs to the current user.
- The destination account is active.
- Balance is sufficient for the transfer.
- Daily limits have not been exceeded.
- Currencies are permitted between the two accounts.
- The command has not been submitted twice.
- The caller is authorized to perform the operation.

These are conditions depending on system state, user identity, stored data, or use case context. Jackson has no built-in knowledge of those rules.

### 4.1. Validation annotations do not run automatically just from convertValue

Example DTO:

```java
public record CreateAccountRequest(
    @NotBlank
    @Size(max = 40)
    String accountName,

    @Email
    String contactEmail
) {}
```

Bean Validation annotations describe constraints, but calling mapper.convertValue(...) does not automatically invoke Validator.validate(...). Successfully creating the record does not prove the constraints above were checked.

In Spring MVC, @Valid can trigger validation at the request boundary when methods/controllers are configured properly. If calling convertValue manually in a service or background job, explicitly invoke the validator when Bean Validation is required.

### 4.2. Constructor validation has a different scope

If a constructor checks that accountName is not blank, errors can surface immediately when Jackson constructs the target. This protects object invariants and holds across every object creation path.

However, constructors normally cannot verify balances, permissions, or account status from a database without injecting dependencies and side effects into the model. Those conditions belong in application services/domain services and must be checked within the use case.

Do not place database queries, API calls, or external transactions inside constructors just to make convertValue appear like a complete validation step.

## 5. Distinguishing types of validation

A data pipeline may have multiple layers of checks:

| Layer | Question answered | Examples |
|---|---|---|
| Parser | Is JSON syntactically valid and within resource limits? | Brackets, nesting depth, token length |
| Binding | Can tokens map to Java types? | String, integer, enum, required creators |
| DTO validation | Does the request satisfy input constraints? | NotBlank, Size, Email |
| Domain invariant | Can the object validly exist? | Positive amount, non-empty list |
| Use-case/business rule | Is the action permitted at this moment? | Sufficient balance, right owner, limits |

convertValue primarily performs binding/conversion. It may invoke constructors or custom deserializers, but it does not replace the remaining validation layers.

## 6. Using convertValue safely for DTO mapping

If two types share the same meaning and compatible structures, convertValue can reduce mapping boilerplate:

```java
public record CustomerInput(String name, String email) {}
public record CustomerView(String name, String email) {}

CustomerView view = mapper.convertValue(input, CustomerView.class);
```

Use it when:

- Mapping is a straightforward structural transformation.
- Property naming and type rules are clear.
- No external state checks are required.
- Reference identity preservation is unneeded.
- Dropping fields outside the target representation is intentional.

Avoid it if mapping requires business rules, complex normalization, data lookups, access checks, or conditional decisions based on system state.

### 6.1. Using TypeReference or JavaType for generics

Because of Java type erasure, if the target is a generic type like Map<String, UserView> or List<UserView>, supply the complete type:

```java
Map<String, UserView> result = mapper.convertValue(
    source,
    new TypeReference<Map<String, UserView>>() {}
);
```

Or:

```java
JavaType mapType = mapper.getTypeFactory()
    .constructMapType(
        Map.class,
        String.class,
        UserView.class
    );

Map<String, UserView> result = mapper.convertValue(source, mapType);
```

If only Map.class or List.class is passed, Jackson lacks static element type information and may produce generic map/list/scalar values instead of the desired domain types.

### 6.2. Handling conversion errors

If source cannot map to target, convertValue typically throws a runtime IllegalArgumentException wrapping the underlying mapping cause. Translate this error into an appropriate input error at the API boundary while preserving the cause for internal logging.

Do not catch all exceptions and return an empty or null target. Doing so turns an invalid payload into a seemingly valid state and makes bugs harder to trace.

## 7. Configuration factors that can change the outcome

Because convertValue passes through serialization and deserialization machinery, results depend on mapper configuration.

### 7.1. Annotations and visibility

JsonProperty, JsonIgnore, JsonAlias, JsonInclude, access modes, and visibility rules can change which properties are written or read. A source with a serialized getter while the target lacks a matching setter/creator can cause fields to be ignored or trigger errors depending on configuration.

Do not assume every Java field is transferred simply because two classes share identically named fields. Jackson operates on the property model it discovers, not solely on raw field reflection.

### 7.2. Naming strategies

If the mapper uses snake case:

```java
mapper.setPropertyNamingStrategy(
    PropertyNamingStrategies.SNAKE_CASE
);
```

then displayName may be represented as display_name. Mapping depends on JSON property names and source/target metadata. If two types use different names, JsonProperty, aliases, or a dedicated mapper may be necessary.

### 7.3. Custom serializers and deserializers

Custom serializers may write only part of the source; custom deserializers may construct targets under custom rules. When convertValue uses a mapper with those components registered, they may be invoked during conversion.

This can be useful, yet it also leads to unpredictable conversion behavior if serializers/deserializers have side effects, read global state, or rely on request context. Serializers should focus on representation; deserializers should convert data and check appropriate structure/invariants, not execute external business operations.

### 7.4. Filters and views

If writers/filters/views apply along the serialization path, some properties may be absent from the intermediate representation. Do not use a mapper configured with public filters to make internal copies if those filters intentionally strip fields.

When serving multiple purposes, create separate mapper/writer configurations named clearly per use case. Do not mutate a shared mapper's configuration per request.

## 8. Side effects during conversion

Although convertValue is typically used as a data transformation, it can still execute application code:

- Source getters may compute values or trigger lazy loading.
- Custom serializers may invoke services, log output, or mutate state if written with improper responsibilities.
- Target constructors/setters may alter state or throw errors.
- Custom deserializers may access context or invoke auxiliary logic.

Getter example:

```java
public String getDisplayName() {
    auditCounter.increment();
    return firstName + " " + lastName;
}
```

When Jackson serializes the object, the getter may be invoked. If conversion runs repeatedly in a loop or on a hot path, side effects can cause confusion and poor performance.

Keep getters, serializers, and constructors as side-effect-free as possible. Operations like writing audits, sending messages, updating databases, or checking permissions should happen explicitly in application services.

## 9. convertValue is not a way to update or merge objects

Some code uses convertValue to turn a patch/request into an existing entity:

```java
User updated = mapper.convertValue(request, User.class);
```

This snippet builds a target from the request's representation. It does not automatically know that missing fields mean keep old values, explicit null means delete, and empty means set empty. If the request only contains a subset of fields, the remaining fields may become null/defaults or fail depending on constructors/configuration.

To update an existing object, define update semantics explicitly:

- PUT usually represents a complete representation per contract.
- PATCH usually represents only requested changes.
- Missing and explicit null must be distinguished if they carry different meanings.
- Nested objects and collections need explicit replace, merge, or append policies.

Jackson provides update APIs like readerForUpdating/updateValue and the JsonMerge annotation for certain merge cases. Those APIs have their own semantics per property type and configuration; they also do not perform business validation or guarantee deep merges across arbitrary object graphs. Write explicit domain update logic whenever data mutation semantics are critical.

Patch DTO example:

```java
public record UpdateProfileRequest(
    JsonNullable<String> displayName,
    JsonNullable<String> phone
) {}
```

A presence wrapper such as JsonNullable (from OpenAPI/nullable support libraries) can distinguish unsent properties from properties sent as null. Without a library, you can create your own FieldUpdate<T> type carrying a presence flag.

Then the service applies the meaning:

```java
if (request.displayName().isPresent()) {
    profile.changeDisplayName(request.displayName().get());
}

if (request.phone().isPresent()) {
    profile.changePhone(request.phone().orElse(null));
}
```

This example only illustrates presence semantics; the real API must clarify whether null is allowed, and domain methods are responsible for enforcing invariants.

## 10. When is a real deep copy needed?

Before writing copy logic, clarify the goal:

| Goal | Appropriate approach |
|---|---|
| Create a response DTO with a different shape | Explicit mapper or convertValue if mapping is simple |
| Create an immutable snapshot | Copy constructor/factory and immutable collections |
| Detach mutable graph from source | Intentional deep-copy logic per node type |
| Clone entities with identity/persistence state | Dedicated domain clone design; do not blindly copy ID/version/proxies |
| Store or transmit data | Serialization per contract; do not call that cloning |
| Preserve graphs with shared references/cycles | Copy algorithm with an identity map or explicit reference mechanism |

### 10.1. Copy constructor

For small models, a copy constructor is readable and clearly expresses policy:

```java
public final class ProfileSnapshot {
    private final String displayName;
    private final AddressSnapshot address;
    private final List<String> tags;

    public ProfileSnapshot(Profile source) {
        this.displayName = source.getDisplayName();
        this.address = source.getAddress() == null
            ? null
            : new AddressSnapshot(source.getAddress());
        this.tags = List.copyOf(source.getTags());
    }
}
```

Here:

- String is shared because it is immutable.
- Address is copied into a dedicated snapshot type.
- List is newly created and unmodifiable.
- Rules for not copying entity IDs or internal resources can be expressed explicitly in the constructor.

### 10.2. Deep-copying graphs with an identity map

If a graph has shared references or cycles, the copy algorithm needs a map from source objects to copied objects:

```java
IdentityHashMap<Object, Object> copies = new IdentityHashMap<>();
```

When visiting a node:

1. If the node is already in the identity map, return the already-created copy.
2. If not, allocate/initialize an appropriate empty object.
3. Register source → copy before recursing into child nodes.
4. Copy properties and collections per policy.

Registering the copy before recursing handles cycles. Use IdentityHashMap rather than HashMap when recognition must rely on object identity instead of equals().

There is no single generic algorithm safe for every Java class. Each node type may require its own policy for immutable values, entity identity, resources, proxies, and collections.

### 10.3. Serialization round-trip only fits when the contract allows it

Some applications use:

```java
byte[] bytes = mapper.writeValueAsBytes(source);
Target copy = mapper.readValue(bytes, Target.class);
```

This is actual serialization followed by deserialization. It is useful when the goal is producing a JSON representation or verifying schema compatibility. Yet it remains bound by representation limits: ignored fields may be lost, identity may change, cycles need configuration, resource types cannot be cloned, and business validation does not run automatically.

If the goal is cloning, use a copy API defined for that model. If the goal is verifying the JSON contract, test serialize/deserialize round-trips as a dedicated test and name it accordingly.

## 11. Using explicit mappers for important transformation rules

When mapping requires renaming, normalization, or computation, an explicit mapper keeps code reviewable:

```java
public final class UserMapper {
    public UserProfile toProfile(User user) {
        return new UserProfile(
            user.getId(),
            normalizeName(user.getFirstName(), user.getLastName()),
            user.getEmail()
        );
    }

    private String normalizeName(String first, String last) {
        return (first + " " + last).trim();
    }
}
```

MapStruct can also generate static mapping code and reduce boilerplate. Even so, MapStruct or manual mappers are still just mapping; they do not enforce all business rules unless designed to invoke validation/domain methods.

For critical mappings, you should:

- Name methods after business intent (toPublicProfile, toPaymentCommand).
- Avoid using a single generic mapper across all boundaries.
- Control sensitive fields and omitted fields.
- Place validation in DTO/domain/use-case layers.
- Test both field mapping and invalid cases.

## 12. Validating DTOs with Bean Validation

Example:

```java
public record CreateTransferRequest(
    @NotBlank
    @Size(max = 34)
    String sourceAccount,

    @NotBlank
    @Size(max = 34)
    String destinationAccount,

    @NotNull
    @DecimalMin("0.01")
    @Digits(integer = 12, fraction = 2)
    BigDecimal amount
) {}
```

Invoke validation explicitly if the code does not run inside a Spring MVC request pipeline:

```java
Set<ConstraintViolation<CreateTransferRequest>> violations =
    validator.validate(request);

if (!violations.isEmpty()) {
    throw new ConstraintViolationException(violations);
}
```

Bean Validation fits input data conditions such as blank, length, range, format, and class-level relationships. It does not check databases or access permissions automatically.

Do not confuse JsonProperty(required = true) with Bean Validation. required primarily serves as metadata for creator properties in certain databinding paths; it does not fully replace validation across all mutable fields. When fields are required, use appropriate constructors/creators and/or explicit validators.

## 13. Checking business rules in the use-case layer

A transfer may have a structurally valid DTO yet still be invalid under business rules:

```java
public TransferReceipt transfer(
        AuthenticatedUser actor,
        CreateTransferRequest request) {

    validator.validate(request);

    Account source = accountRepository.requireByNumber(request.sourceAccount());
    Account destination =
        accountRepository.requireByNumber(request.destinationAccount());

    authorizationService.requireCanTransfer(actor, source);
    transferPolicy.validateAllowed(source, destination, request.amount());

    source.debit(request.amount());
    destination.credit(request.amount());

    return transferRepository.save(source, destination, request.amount());
}
```

This example illustrates the order of responsibilities:

1. Validate request data.
2. Load required domain state.
3. Verify the actor's permissions.
4. Check use-case rules.
5. Execute domain operations and persist results inside an appropriate transaction.

convertValue cannot replace these steps because they depend on the actor, database, timing, and transaction state.

## 14. Configuring separate mappers per boundary

A shared mapper may contain:

- Naming strategies.
- Custom serializers/deserializers.
- Mix-ins.
- Filter providers/views.
- Modules for date/time, money, or domain types.
- Coercion and unknown-property policies.

If the same mapper is used to convert internal entities into public DTOs, a serializer/filter configured for public output may drop fields during internal conversions. Conversely, an internal mapper might leak unintended fields into public DTOs if mappings are overly broad.

Create configurations per boundary when needed:

```java
ObjectMapper apiMapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .build();

ObjectMapper internalMapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .addModule(internalModule)
    .build();
```

This is a conceptual example. Multiple mappers are unnecessary if configurations match; the goal is preventing presentation- or security-specific settings from accidentally affecting another use case.

## 15. Performance and memory

convertValue generally saves overhead compared to creating an intermediate JSON string, yet still incurs serialization and deserialization costs:

- Source getters and serializers execute.
- Tokens are written into a buffer.
- Deserializers instantiate the target and required child objects.
- Collections/maps may be allocated.
- Custom serializers/deserializers can increase CPU usage or allocate auxiliary objects.

Do not use convertValue inside large loops if explicit mapping is simpler and proven faster. Conversely, do not write manual mappers solely on the assumption they are faster; measure with realistic workloads.

For very large payloads or collections, prefer streaming or element-by-element processing. Avoid creating an extra full Map<String, Object>/JsonNode just to convert if the target can be read directly.

## 16. Common pitfalls

| Symptom | Cause | How to fix |
|---|---|---|
| Copy is missing fields | Serializers, annotations, or filters excluded properties | Inspect source representation before deserializing. |
| Child objects still share references | Assuming conversion always deep-copies graphs | Define a copy contract and test identity on every mutable node. |
| Shared reference splits into two objects | JSON trees do not preserve aliasing by default | Use identity/reference metadata or a copy algorithm with an identity map. |
| Conversion succeeds yet request breaks business rules | Confusing binding with business validation | Invoke DTO validators and use-case/domain checks separately. |
| NotBlank is not enforced | Only calling convertValue | Invoke Bean Validator or use the framework's validation pipeline. |
| Missing fields become null/defaults | Using conversion for partial updates | Use a patch DTO with presence semantics and apply updates explicitly. |
| Public mapper drops internal data | Shared filters/views/serializers | Separate mappers/writers by boundary and purpose. |
| Mapping triggers getters or unwanted side effects | Getters/custom serializers have side effects | Keep mapping code pure and move side effects into services. |
| Generic collection elements become Maps | Passing only List.class or Map.class | Supply full TypeReference or JavaType. |
| Conversion errors are hidden | Catching exceptions and returning empty/null objects | Translate errors into clear validation/mapping errors. |

## 17. Testing conversion for the right goals

No single test proves convertValue both deep-copies and validates business rules. Separate tests by contract.

### 17.1. Testing field mapping

```java
@Test
void convertsUserToProfile() {
    User source = new User("u-17", "an", "an@example.test");

    UserProfile result = mapper.convertValue(source, UserProfile.class);

    assertEquals("u-17", result.id());
    assertEquals("an", result.username());
    assertEquals("an@example.test", result.email());
}
```

### 17.2. Testing fields excluded by representation

Create a source with both public fields and internal fields. Run conversion using the exact mapper/filter used in production and verify fields are excluded or preserved per contract. This test catches mapper configurations that unexpectedly drop data.

### 17.3. Testing deep-copy requirements

If a use case genuinely needs deep copying, verify:

- The root object is a distinct instance.
- Each mutable nested node requiring independence is a distinct instance.
- Mutating the source does not mutate the copy.
- Shared references preserve the defined topology.
- Reference cycles are preserved or rejected per policy.
- Immutable values may be shared.

### 17.4. Testing validation independently

Invoke Bean Validator and domain factories with invalid data. Verify:

- DTO constraints catch invalid input.
- Constructors/factories reject broken invariants.
- Use cases reject invalid permissions or states.
- Successful convertValue does not cause validation tests to pass automatically.

### 17.5. Testing patch semantics

For PATCH DTOs, separately test:

- Unsent fields.
- Fields sent as null.
- Fields sent as empty string.
- Nested objects missing a property.
- Empty collections and null collections.

Assert that updates keep, delete, replace, or merge according to contract; do not infer semantics from default convertValue behavior.

## 18. Tool selection workflow

1. If you need simple shape conversion between two Jackson-compatible types, use convertValue.
2. If you need a generic target, pass a full TypeReference or JavaType.
3. If you need deep cloning, define a graph copy contract and use copy constructors/factories or a copy algorithm with an identity map.
4. If you need snapshots, prefer immutable DTOs/value objects and immutable collections.
5. If you need rule-based or computed mapping, use explicit mappers/MapStruct and write tests for each rule.
6. If you need request validation, use Bean Validation or custom validation at the boundary.
7. If you need to protect domain invariants, place checks in constructors/factories/domain methods.
8. If you need authorization or external state checks, perform them in use-case/application services.
9. If you need update/patch, clearly define missing/null/empty and merge semantics; do not use conversion as an implicit merge.
10. Test mapping, identity, validation, field loss, and update behavior as independent requirements.

ObjectMapper.convertValue is a convenient structural conversion tool, not a deep-copy contract and not a business validator. Use it when source and target representations are compatible while understanding the serializers/deserializers involved. When independent object graphs are required, define an explicit copy policy; when valid data is required, enforce constraints and business rules at the appropriate layers before executing the use case.
