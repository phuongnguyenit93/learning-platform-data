# Testing Generics, Records, and Immutable Models

Jackson can serialize and deserialize many kinds of Java types, but generics, records, and immutable models impose specific requirements on the binding process. Generic types can lose type information when only a raw `Class` is passed due to Java type erasure; records have no setters and are instantiated through canonical constructors; immutable POJOs typically rely on constructors or builders rather than default instantiation followed by field assignment.

A test that merely calls `writeValueAsString()` and then `readValue()` is insufficient to prove these models behave properly. You need to verify that Jackson understands generic type parameters, instantiates the exact element types inside nested collections, maps record component names, invokes the right constructor, enforces invariants, and handles null/missing values according to the contract.

This lesson focuses on designing meaningful tests for those three model groups. Examples use JUnit 5 and Jackson Databind; mapper configuration must match your actual application.

## 1. Why Generics Require Dedicated Testing

Java generics provide compile-time type safety. However, because of type erasure, full type parameter information is typically unavailable on a `Class` object at runtime.

Example:

~~~java
public class ApiResponse<T> {
    private boolean success;
    private T data;
    private List<String> errors;

    public ApiResponse() {
    }

    public boolean isSuccess() {
        return success;
    }

    public void setSuccess(boolean success) {
        this.success = success;
    }

    public T getData() {
        return data;
    }

    public void setData(T data) {
        this.data = data;
    }

    public List<String> getErrors() {
        return errors;
    }

    public void setErrors(List<String> errors) {
        this.errors = errors;
    }
}
~~~

When reading JSON with:

~~~java
ApiResponse response =
    mapper.readValue(json, ApiResponse.class);
~~~

Jackson receives only `ApiResponse.class`. It has no idea whether `T` should be `UserDto`, `OrderDto`, or another concrete type. The `data` property is typically bound as an untyped structure such as `LinkedHashMap`, `List`, or a scalar matching the JSON.

Therefore, generic tests must supply the full target type to Jackson.

## 2. TypeReference for Generics Known at Coding Time

Jackson provides `TypeReference` to preserve generic type information through an anonymous subclass.

Example reading `ApiResponse<UserDto>`:

~~~java
ApiResponse<UserDto> response = mapper.readValue(
    json,
    new TypeReference<ApiResponse<UserDto>>() {}
);
~~~

For collections:

~~~java
List<UserDto> users = mapper.readValue(
    json,
    new TypeReference<List<UserDto>>() {}
);
~~~

For nested generics:

~~~java
ApiResponse<List<UserDto>> response = mapper.readValue(
    json,
    new TypeReference<ApiResponse<List<UserDto>>>() {}
);
~~~

`TypeReference` enables Jackson to receive the complete type structure instead of just a raw class.

### 2.1. Testing a Generic Container Has Elements of the Right Type

Suppose `UserDto`:

~~~java
public record UserDto(long id, String name) {}
~~~

JSON fixture:

~~~json
{
  "success": true,
  "data": {
    "id": 42,
    "name": "An"
  },
  "errors": []
}
~~~

Test:

~~~java
@Test
void readsGenericResponseWithConcretePayloadType() throws Exception {
    String json = """
        {
          "success": true,
          "data": {
            "id": 42,
            "name": "An"
          },
          "errors": []
        }
        """;

    ApiResponse<UserDto> response = mapper.readValue(
        json,
        new TypeReference<ApiResponse<UserDto>>() {}
    );

    assertTrue(response.isSuccess());
    assertInstanceOf(UserDto.class, response.getData());
    assertEquals(42L, response.getData().id());
    assertEquals("An", response.getData().name());
}
~~~

Asserting the instance type helps catch a common bug: `data` being bound as a `Map` instead of `UserDto`. Asserting fields then confirms semantics.

### 2.2. Testing Generics Wrapping a Collection

JSON:

~~~json
{
  "success": true,
  "data": [
    {"id": 1, "name": "An"},
    {"id": 2, "name": "Binh"}
  ],
  "errors": []
}
~~~

Test:

~~~java
@Test
void readsGenericResponseContainingList() throws Exception {
    ApiResponse<List<UserDto>> response = mapper.readValue(
        json,
        new TypeReference<ApiResponse<List<UserDto>>>() {}
    );

    assertEquals(2, response.getData().size());
    assertInstanceOf(UserDto.class, response.getData().get(0));
    assertEquals("Binh", response.getData().get(1).name());
}
~~~

Tests must inspect elements inside the collection. Checking only that `data` is non-null or has size 2 does not prove the generic element type was preserved.

### 2.3. Testing Maps Containing Nested Generics

A payload may contain a `Map` whose values are collections:

~~~java
Map<String, List<UserDto>> groups = mapper.readValue(
    json,
    new TypeReference<Map<String, List<UserDto>>>() {}
);
~~~

Or a generic wrapper containing a `Map`:

~~~java
ApiResponse<Map<String, UserDto>> response = mapper.readValue(
    json,
    new TypeReference<ApiResponse<Map<String, UserDto>>>() {}
);
~~~

When testing, assert keys, entry counts, and value types. This catches cases where Jackson binds into a nested `Map<String, Object>` rather than the expected concrete type.

## 3. Limitations of TypeReference Inside Generic Methods

`TypeReference` works well when concrete types are written directly at the anonymous subclass instantiation site:

~~~java
new TypeReference<ApiResponse<UserDto>>() {}
~~~

However, if you construct a `TypeReference` inside a generic method:

~~~java
static <T> ApiResponse<T> readResponse(
        ObjectMapper mapper,
        String json) throws IOException {

    return mapper.readValue(
        json,
        new TypeReference<ApiResponse<T>>() {}
    );
}
~~~

`T` is a method type variable. Type erasure means the runtime cannot tell whether `T` is `UserDto` or `OrderDto`. This `TypeReference` cannot resolve the concrete type simply because the caller declares a variable of type `ApiResponse<UserDto>`.

For generic helpers, accept `Class<T>` or `JavaType` from the caller to construct the exact target type.

## 4. JavaType and TypeFactory for Dynamic Generic Types

When target types are known only at runtime, use `TypeFactory` to build a `JavaType`.

Example:

~~~java
JavaType responseType = mapper.getTypeFactory()
    .constructParametricType(ApiResponse.class, UserDto.class);

ApiResponse<UserDto> response =
    mapper.readValue(json, responseType);
~~~

`JavaType` represents the type model Jackson uses internally in databind. It can describe nested generics, collections, maps, and complex parameterized types.

### 4.1. Generic Helper Accepting `Class<T>`

~~~java
static <T> ApiResponse<T> readResponse(
        ObjectMapper mapper,
        String json,
        Class<T> payloadClass) throws IOException {

    JavaType responseType = mapper.getTypeFactory()
        .constructParametricType(ApiResponse.class, payloadClass);

    return mapper.readValue(json, responseType);
}
~~~

Caller:

~~~java
ApiResponse<UserDto> response =
    readResponse(mapper, json, UserDto.class);
~~~

This helper has the runtime type metadata needed to construct `ApiResponse<UserDto>`.

### 4.2. Generic Helper Accepting `JavaType`

`Class<T>` cannot describe every type. For example, the payload type might be `List<UserDto>` or `Map<String, UserDto>`. In that case, accept `JavaType`:

~~~java
static <T> ApiResponse<T> readResponse(
        ObjectMapper mapper,
        String json,
        JavaType payloadType) throws IOException {

    JavaType responseType = mapper.getTypeFactory()
        .constructParametricType(ApiResponse.class, payloadType);

    return mapper.readValue(json, responseType);
}
~~~

Constructing `List<UserDto>`:

~~~java
JavaType userListType = mapper.getTypeFactory()
    .constructCollectionType(List.class, UserDto.class);

ApiResponse<List<UserDto>> response =
    readResponse(mapper, json, userListType);
~~~

Constructing `Map<String, UserDto>`:

~~~java
JavaType userMapType = mapper.getTypeFactory()
    .constructMapType(
        Map.class,
        String.class,
        UserDto.class
    );
~~~

`JavaType` avoids writing a dedicated helper for every generic combination.

### 4.3. Using constructParametricType for Nested Generics

You can compose `JavaType` instances layer by layer:

~~~java
TypeFactory typeFactory = mapper.getTypeFactory();

JavaType userType = typeFactory.constructType(UserDto.class);

JavaType userListType = typeFactory.constructCollectionType(
    List.class,
    userType
);

JavaType responseType = typeFactory.constructParametricType(
    ApiResponse.class,
    userListType
);
~~~

Building layer by layer keeps code readable when types have multiple nesting levels. When generic types are fixed in source code, `TypeReference` is usually more concise.

## 5. Testing Raw Types to Expose Generic Type Loss

A useful test demonstrates why raw classes should not be used:

~~~java
@Test
void rawResponseClassDoesNotPreservePayloadType() throws Exception {
    ApiResponse response = mapper.readValue(
        json,
        ApiResponse.class
    );

    assertInstanceOf(Map.class, response.getData());
}
~~~

This test documents untyped behavior in the sample configuration. For scalar or array payloads, the runtime type of `data` will differ. The point is proving that raw `ApiResponse.class` does not preserve `UserDto`.

In production code, avoid unchecked casts:

~~~java
UserDto user = (UserDto) response.getData();
~~~

Casts can fail only at runtime or hide wrong binding. Provide the full `JavaType` or `TypeReference` upfront.

## 6. Serialization of Generic Types

Serialization can usually inspect the runtime value of a property, yet the generic root type can still matter—especially with polymorphic type metadata, custom serializers, or declared-type-specific configuration.

Example creating a writer with `JavaType`:

~~~java
JavaType responseType = mapper.getTypeFactory()
    .constructParametricType(ApiResponse.class, UserDto.class);

ObjectWriter writer = mapper.writerFor(responseType);

String json = writer.writeValueAsString(response);
~~~

Or using `TypeReference` when the type is known:

~~~java
ObjectWriter writer = mapper.writerFor(
    new TypeReference<ApiResponse<UserDto>>() {}
);
~~~

Serialization tests should check:

- Property names against the contract.
- Whether `data` payload has the expected shape.
- Collections written as arrays.
- Null/missing/inclusion per configuration.
- Type discriminators if polymorphism is used.
- Whether custom serializers receive the expected declared type.

Do not assert only that JSON is non-empty. Parse it back into `JsonNode` and compare against fixtures or assert key properties.

## 7. Generic Records

Records can declare type parameters just like regular classes:

~~~java
public record ApiResult<T>(
    boolean success,
    T data,
    List<String> errors
) {}
~~~

Jackson can deserialize generic records when given the full target type:

~~~java
ApiResult<UserDto> result = mapper.readValue(
    json,
    new TypeReference<ApiResult<UserDto>>() {}
);
~~~

With lists:

~~~java
ApiResult<List<UserDto>> result = mapper.readValue(
    json,
    new TypeReference<ApiResult<List<UserDto>>>() {}
);
~~~

Records do not eliminate type erasure. `TypeReference` or `JavaType` is still required when reading generic records.

### 7.1. Testing Generic Records

~~~java
@Test
void readsGenericRecordWithConcreteType() throws Exception {
    ApiResult<UserDto> result = mapper.readValue(
        """
        {
          "success": true,
          "data": {"id": 7, "name": "Lan"},
          "errors": []
        }
        """,
        new TypeReference<ApiResult<UserDto>>() {}
    );

    assertTrue(result.success());
    assertEquals(7L, result.data().id());
    assertEquals("Lan", result.data().name());
}
~~~

Records expose accessors matching component names, such as `data()` instead of `getData()`. Tests should invoke the proper accessors and verify the actual element types.

## 8. Which Jackson Version Supports Records?

Jackson Databind supports Java records starting from the 2.12 release line. Records require a Java runtime/compiler supporting records; records became a stable language feature in Java 16. Earlier Java versions offered preview support, which should not be used as a baseline for new applications.

When a project uses records:

- Check the `jackson-databind` version.
- Check Java source/target/release compilation levels.
- Align `jackson-core`, `annotations`, and `databind` versions.
- Check additional modules such as `JavaTimeModule`.
- Run tests on the exact production JDK and dependency set.

If you are on a Jackson version older than record support, upgrade to a compatible version or use an immutable POJO with `@JsonCreator`. Do not assume records behave identically across all Jackson versions.

## 9. Binding Records via Canonical Constructors

Records are structurally immutable: components are declared in the header, fields are `final`, and there are no conventional setters.

Example:

~~~java
public record UserRecord(
    long id,
    String name,
    boolean active
) {}
~~~

Jackson instantiates the record via its canonical constructor:

~~~java
new UserRecord(id, name, active)
~~~

No default constructor or setter is needed. Jackson reads component names and their values, then invokes the constructor.

Test:

~~~java
@Test
void deserializesRecordThroughCanonicalConstructor() throws Exception {
    UserRecord user = mapper.readValue(
        """
        {
          "id": 10,
          "name": "An",
          "active": true
        }
        """,
        UserRecord.class
    );

    assertEquals(10L, user.id());
    assertEquals("An", user.name());
    assertTrue(user.active());
}
~~~

If the record defines a compact constructor or custom canonical constructor, any validation or normalization logic inside that constructor also runs when Jackson creates the object.

### 9.1. Record Components and JSON Property Names

`@JsonProperty` can be placed on record components:

~~~java
public record UserRecord(
    @JsonProperty("user_id") long id,
    @JsonProperty("display_name") String name,
    boolean active
) {}
~~~

JSON:

~~~json
{
  "user_id": 10,
  "display_name": "An",
  "active": true
}
~~~

Test both write and read directions to protect contract names:

~~~java
@Test
void usesExplicitRecordPropertyNames() throws Exception {
    UserRecord user = new UserRecord(10L, "An", true);

    JsonNode json = mapper.readTree(
        mapper.writeValueAsString(user)
    );

    assertTrue(json.has("user_id"));
    assertTrue(json.has("display_name"));
    assertFalse(json.has("id"));
}
~~~

If the mapper uses a naming strategy, test the final resulting names when annotations and the strategy both apply.

### 9.2. When Is @JsonCreator Needed?

For standard records on a Jackson version supporting records, the canonical constructor is usually detected automatically. You do not need to add `@JsonCreator` solely to enable record deserialization.

`@JsonCreator` may be needed when multiple constructors/factories exist or you want to select a specific creator. When using property-based creators, declare property names explicitly with `@JsonProperty` if Jackson cannot infer them reliably.

Avoid unnecessary annotations when canonical record mapping is already clear; keeping models simple prevents conflicting creator configurations.

## 10. Compact Constructors and Record Invariants

Records can validate data directly in a compact constructor:

~~~java
public record PageRequest(int page, int size) {
    public PageRequest {
        if (page < 0) {
            throw new IllegalArgumentException("page must be non-negative");
        }
        if (size < 1 || size > 200) {
            throw new IllegalArgumentException("size must be between 1 and 200");
        }
    }
}
~~~

Jackson calls the canonical constructor during deserialization. Therefore, payloads with invalid `page` or `size` cause binding to fail. Jackson normally wraps instantiation errors in an exception under `ValueInstantiationException`/`JsonMappingException`.

Valid test:

~~~java
@Test
void createsPageRequestWithValidValues() throws Exception {
    PageRequest request = mapper.readValue(
        "{\"page\":0,\"size\":20}",
        PageRequest.class
    );

    assertEquals(0, request.page());
    assertEquals(20, request.size());
}
~~~

Invalid test:

~~~java
@Test
void rejectsInvalidPageRequest() {
    assertThrows(JsonMappingException.class, () ->
        mapper.readValue(
            "{\"page\":-1,\"size\":20}",
            PageRequest.class
        )
    );
}
~~~

If you want to distinguish JSON binding errors from business validation errors, consider avoiding overly complex business exceptions inside constructors. Constructors should guard fundamental value-object invariants; validation that depends on databases, user permissions, or system state belongs in the service/domain layer.

## 11. Null and Missing in Records

Record components can be reference types or primitives:

~~~java
public record UserInput(
    String nickname,
    Integer age,
    boolean active
) {}
~~~

For reference components, JSON `null` can become Java `null`. For primitive components, `null` cannot be stored directly; Jackson may apply a primitive default or fail depending on configuration.

You can enable:

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
    .build();
~~~

Null primitive test:

~~~java
@Test
void rejectsNullForPrimitiveRecordComponentWhenStrict() {
    assertThrows(JsonProcessingException.class, () ->
        strictMapper.readValue(
            """
            {"nickname": null, "age": 20, "active": null}
            """,
            UserInput.class
        )
    );
}
~~~

Missing components and explicit nulls also need separate consideration. If a reference component is absent, the value passed to the constructor may be `null` or a creator-binding default. If business logic must distinguish the two states, use a wrapper/presence model or custom deserializer rather than assuming a record preserves the distinction on its own.

### 11.1. Required Properties and Primitives

If a component is required, `@JsonProperty(required = true)` can be used in suitable creator-based binding cases, though you should test behavior on your specific version and configuration. Do not treat this annotation as a blanket replacement for validation.

Another option is checking inside a compact constructor:

~~~java
public record CreateUser(String name) {
    public CreateUser {
        Objects.requireNonNull(name, "name is required");
    }
}
~~~

Test payloads missing `name` and payloads with `name: null` to verify errors are caught as expected.

## 12. Nested Generic Records

A record can contain generic records or collections:

~~~java
public record Page<T>(
    List<T> items,
    int page,
    int size,
    long totalElements
) {}
~~~

~~~java
public record ApiResult<T>(
    boolean success,
    T data
) {}
~~~

Reading `ApiResult<Page<UserRecord>>`:

~~~java
ApiResult<Page<UserRecord>> result = mapper.readValue(
    json,
    new TypeReference<ApiResult<Page<UserRecord>>>() {}
);
~~~

Tests should check:

~~~java
assertEquals(2, result.data().items().size());
assertInstanceOf(UserRecord.class, result.data().items().get(0));
assertEquals("An", result.data().items().get(0).name());
~~~

Combining generics and records brings together two independent concerns: records require proper constructor binding; generics require full type information. Tests should verify both rather than only asserting that the root object was instantiated.

## 13. Immutable POJOs with Final Fields

Not every project uses records. Immutable classes may be required when:

- Supporting Java versions without records.
- Needing inheritance or an existing class API.
- Requiring custom construction logic.
- Needing compatibility with specific libraries or frameworks.
- Controlling object instantiation closely.

Example:

~~~java
public final class Money {

    private final BigDecimal amount;
    private final String currency;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public Money(
        @JsonProperty("amount") BigDecimal amount,
        @JsonProperty("currency") String currency
    ) {
        this.amount = Objects.requireNonNull(amount);
        this.currency = Objects.requireNonNull(currency);

        if (amount.signum() < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
        if (currency.isBlank()) {
            throw new IllegalArgumentException("currency is required");
        }
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public String getCurrency() {
        return currency;
    }
}
~~~

There are no setters. Jackson invokes the constructor marked with `@JsonCreator` and passes values according to parameters named with `@JsonProperty`.

### 13.1. Why Are @JsonCreator and @JsonProperty Needed?

For an immutable class with multiple constructors or no default constructor, Jackson needs to know which constructor/factory instantiates the object and which JSON property maps to each parameter.

`@JsonCreator(mode = PROPERTIES)` specifies that constructor parameters are bound by property name. `@JsonProperty` supplies explicit names.

Do not rely on Java parameter names unless your build guarantees parameter-name metadata and the mapper registers the matching module. Explicit annotations make the contract far more reliable.

### 13.2. Testing Constructor Binding

~~~java
@Test
void deserializesImmutablePojoThroughCreator() throws Exception {
    Money money = mapper.readValue(
        """
        {
          "amount": 125.50,
          "currency": "VND"
        }
        """,
        Money.class
    );

    assertEquals(new BigDecimal("125.50"), money.getAmount());
    assertEquals("VND", money.getCurrency());
}
~~~

The test verifies not only that the JSON parses, but also that the constructor produces the expected state.

### 13.3. Testing Immutable Class Invariants

~~~java
@Test
void rejectsNegativeMoneyAmount() {
    assertThrows(JsonMappingException.class, () ->
        mapper.readValue(
            """
            {"amount": -1, "currency": "VND"}
            """,
            Money.class
        )
    );
}
~~~

If the constructor throws `IllegalArgumentException`, Jackson typically wraps it in a mapping exception. When checking a specific cause, inspect the root cause while avoiding brittle dependencies on internal message wording.

## 14. Constructor Parameter Names and ParameterNamesModule

Some applications prefer using constructor parameter names instead of annotating every parameter with `@JsonProperty`. Jackson can leverage parameter-name metadata when classes are compiled with parameter names retained and the matching module/configuration is registered.

Example module:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new ParameterNamesModule())
    .build();
~~~

The build must also preserve parameter-name metadata, typically via the `-parameters` compiler option for the Java compiler. Exact setup depends on Maven/Gradle and your toolchain.

Although this reduces annotations, relying on parameter names couples mapping to build configuration. For public contracts or critical immutable models, explicit `@JsonProperty` annotations are usually easier to review and less prone to surprises.

Tests should run against artifacts compiled with the exact production compiler settings. Tests running inside an IDE with different metadata settings can mask failures that only happen after packaging.

## 15. Immutable Models Using Builders

Some immutable classes use a builder instead of a long constructor. Jackson can deserialize via a builder using `@JsonDeserialize` and `@JsonPOJOBuilder`.

Example:

~~~java
@JsonDeserialize(builder = ServerConfig.Builder.class)
public final class ServerConfig {

    private final String host;
    private final int port;

    private ServerConfig(Builder builder) {
        this.host = Objects.requireNonNull(builder.host);
        this.port = builder.port;
    }

    public String getHost() {
        return host;
    }

    public int getPort() {
        return port;
    }

    @JsonPOJOBuilder(withPrefix = "")
    public static class Builder {
        private String host;
        private int port;

        public Builder host(String host) {
            this.host = host;
            return this;
        }

        public Builder port(int port) {
            this.port = port;
            return this;
        }

        public ServerConfig build() {
            if (port < 1 || port > 65535) {
                throw new IllegalArgumentException("Invalid port");
            }
            return new ServerConfig(this);
        }
    }
}
~~~

`@JsonDeserialize(builder = ...)` specifies the builder used for reading. `@JsonPOJOBuilder(withPrefix = "")` indicates that builder methods named `host()` and `port()` correspond to properties `host` and `port`, rather than looking for the default `with`-prefixed methods.

If your builder uses `withHost()`/`withPort()`, configure the prefix accordingly or keep the default convention.

### 15.1. Testing Builder-Based Deserialization

~~~java
@Test
void deserializesImmutableModelThroughBuilder() throws Exception {
    ServerConfig config = mapper.readValue(
        """
        {"host":"localhost","port":8080}
        """,
        ServerConfig.class
    );

    assertEquals("localhost", config.getHost());
    assertEquals(8080, config.getPort());
}
~~~

Failure test:

~~~java
@Test
void rejectsInvalidBuilderState() {
    assertThrows(JsonMappingException.class, () ->
        mapper.readValue(
            """
            {"host":"localhost","port":70000}
            """,
            ServerConfig.class
        )
    );
}
~~~

Verify builder method mapping, default values, required fields, and validation inside `build()`. If the builder sets defaults for missing fields, tests must verify that matches the intended semantics.

## 16. Protecting Collections in Immutable Models

A `final` reference does not make a collection immutable. Example:

~~~java
private final List<String> roles;
~~~

The `roles` reference cannot be reassigned to another `List` after the constructor finishes, yet the underlying `List` can still be mutated if the caller retains a mutable reference.

The constructor should make a defensive copy:

~~~java
public UserPermissions(List<String> roles) {
    this.roles = List.copyOf(roles);
}
~~~

Records need this consideration too:

~~~java
public record UserPermissions(List<String> roles) {
    public UserPermissions {
        roles = List.copyOf(roles);
    }
}
~~~

`List.copyOf()` produces an unmodifiable collection and rejects `null` collections/elements according to its API contract. If `null` or `null` elements are permitted, use an appropriate copying policy.

Test:

~~~java
@Test
void immutableModelDefensivelyCopiesList() {
    List<String> source = new ArrayList<>(List.of("READ"));

    UserPermissions permissions = new UserPermissions(source);
    source.add("ADMIN");

    assertEquals(List.of("READ"), permissions.roles());
    assertThrows(
        UnsupportedOperationException.class,
        () -> permissions.roles().add("WRITE")
    );
}
~~~

This test verifies Java model immutability, complementing Jackson tests. Successful deserialization alone does not prove collections were defensively copied.

## 17. Generic Immutable Classes

Generic types can combine with immutable constructors:

~~~java
public final class Result<T> {

    private final T value;
    private final String requestId;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public Result(
        @JsonProperty("value") T value,
        @JsonProperty("requestId") String requestId
    ) {
        this.value = value;
        this.requestId = requestId;
    }

    public T getValue() {
        return value;
    }

    public String getRequestId() {
        return requestId;
    }
}
~~~

When deserializing, supply the type parameter:

~~~java
Result<UserDto> result = mapper.readValue(
    json,
    new TypeReference<Result<UserDto>>() {}
);
~~~

If raw `Result.class` is used, `T` becomes `Object` and an object value may bind as a `Map`.

Tests for generic immutable models should verify both constructor binding and concrete payload types:

~~~java
@Test
void readsGenericImmutableResult() throws Exception {
    Result<UserDto> result = mapper.readValue(
        """
        {
          "requestId": "req-1",
          "value": {"id": 9, "name": "Mai"}
        }
        """,
        new TypeReference<Result<UserDto>>() {}
    );

    assertInstanceOf(UserDto.class, result.getValue());
    assertEquals(9L, result.getValue().id());
}
~~~

## 18. @JsonProperty, @JsonAlias, and Naming Strategies

Generics, records, and immutable models are still governed by property naming rules.

Example:

~~~java
public record CustomerRecord(
    @JsonProperty("customer_id") long id,
    @JsonAlias("displayName") String name
) {}
~~~

`@JsonProperty` defines the primary name used in mapping. `@JsonAlias` allows accepting legacy names during deserialization; aliases are not necessarily emitted during serialization.

If the mapper uses `SNAKE_CASE`, test the final resulting names. Do not assume annotations, aliases, and global naming strategies always interact intuitively.

Test both new and legacy payloads:

~~~java
@Test
void acceptsLegacyAliasAndWritesCanonicalName() throws Exception {
    CustomerRecord customer = mapper.readValue(
        """
        {"customer_id": 1, "displayName": "An"}
        """,
        CustomerRecord.class
    );

    JsonNode output = mapper.readTree(
        mapper.writeValueAsString(customer)
    );

    assertTrue(output.has("customer_id"));
    assertTrue(output.has("name"));
    assertFalse(output.has("displayName"));
}
~~~

Expected names in tests must match the actual mapper configuration. If a naming strategy is active, adjust the expected contract according to the published final names.

## 19. Generic Types and Polymorphism

Generic containers can hold base types or interfaces:

~~~java
public interface DomainEvent {}

public record UserCreated(String userId) implements DomainEvent {}
public record UserDeleted(String userId, String reason) implements DomainEvent {}
~~~

A container:

~~~java
public record EventBatch<T>(
    String batchId,
    List<T> events
) {}
~~~

If `T` is `DomainEvent`, consumers need type metadata or an explicit way to select subtypes. You can use logical type IDs with `@JsonTypeInfo` on the base type and declare a subtype allowlist.

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "eventType"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = UserCreated.class, name = "user-created"),
    @JsonSubTypes.Type(value = UserDeleted.class, name = "user-deleted")
})
public interface DomainEvent {}
~~~

Test:

~~~java
EventBatch<DomainEvent> batch = mapper.readValue(
    json,
    new TypeReference<EventBatch<DomainEvent>>() {}
);
~~~

Assert each subtype:

~~~java
assertInstanceOf(UserCreated.class, batch.events().get(0));
assertInstanceOf(UserDeleted.class, batch.events().get(1));
~~~

Generic type information tells Jackson the collection holds `DomainEvent`; polymorphic metadata identifies which concrete subtype each element represents. The two mechanisms complement each other.

Do not enable broad default typing just to solve generic polymorphism. Prefer logical type IDs and explicit subtype allowlists, especially for untrusted inputs.

## 20. Optional and Generic Wrappers

If a model uses `Optional<T>`, Jackson needs the JDK 8 module:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new Jdk8Module())
    .build();
~~~

Example:

~~~java
public record UserPreferences(Optional<String> nickname) {}
~~~

Tests must verify the semantics of `Optional.empty()`, `Optional.of(value)`, missing fields, and explicit `null`. Depending on inclusion and deserialization configuration, these cases can behave differently.

For generic `Optional` directly:

~~~java
Optional<UserDto> user = mapper.readValue(
    json,
    new TypeReference<Optional<UserDto>>() {}
);
~~~

Use a module version compatible with your Jackson version and test with the production mapper. Do not assume `Optional` works out of the box like a nullable `String` without registering the module.

## 21. Independent Serialization and Deserialization Testing

A round-trip test:

~~~java
T source = sample();

String json = mapper.writeValueAsString(source);

T restored = mapper.readValue(json, targetType);

assertEquals(source, restored);
~~~

can catch basic errors, yet is insufficient on its own. Serializer and deserializer can fail consistently in the same way.

Maintain separate tests:

1. Serialize models to JSON and compare against contract fixtures.
2. Deserialize independent JSON fixtures into models and assert values.
3. Test invalid payloads and invariants.
4. Test that generic types resolve accurately.
5. Test that immutable models cannot be mutated unexpectedly.

Independent fixtures should live under `src/test/resources` and not be auto-generated from the DTO under test on every test run.

## 22. Comparing JsonNode to Verify JSON Contracts

Do not compare JSON strings verbatim when whitespace and object property order are not part of the contract:

~~~java
assertEquals(expectedJson, actualJson);
~~~

Instead, parse both:

~~~java
JsonNode expected = mapper.readTree(expectedJson);
JsonNode actual = mapper.readTree(actualJson);

assertEquals(expected, actual);
~~~

Object property order does not have to match; array element order still matters. For decimals, consider `JsonNode` numeric equality and `BigDecimal` scale according to the contract. If scale is required, assert `decimalValue().scale()` separately.

Example:

~~~java
assertEquals(
    new BigDecimal("12.50"),
    actual.path("amount").decimalValue()
);
assertEquals(2, actual.path("amount").decimalValue().scale());
~~~

If only numeric value matters, use `compareTo()` instead of `BigDecimal.equals()`:

~~~java
assertEquals(
    0,
    actual.path("amount").decimalValue()
        .compareTo(new BigDecimal("12.5"))
);
~~~

## 23. Testing Generic Collections and Maps with JavaType

When types are constructed dynamically, test `TypeFactory` helpers explicitly:

~~~java
@Test
void readsDynamicGenericType() throws Exception {
    JavaType listType = mapper.getTypeFactory()
        .constructCollectionType(List.class, UserDto.class);

    JavaType responseType = mapper.getTypeFactory()
        .constructParametricType(ApiResponse.class, listType);

    ApiResponse<List<UserDto>> response =
        mapper.readValue(json, responseType);

    assertEquals(2, response.getData().size());
    assertInstanceOf(UserDto.class, response.getData().get(0));
}
~~~

With `Map`:

~~~java
JavaType mapType = mapper.getTypeFactory()
    .constructMapType(Map.class, String.class, UserDto.class);
~~~

When testing helpers that accept `JavaType`, confirm callers supply accurate nested types. If a helper accepts only `Class<T>`, it cannot infer arbitrary nested generic structures.

## 24. Testing Unknown Properties and Version Compatibility

Generics, records, and immutable models can respond differently to unknown properties depending on mapper configuration and annotations.

If the mapper is strict, payloads with new fields may fail. If the mapper is tolerant, those fields may be ignored. If using an extension map or `@JsonAnySetter`, dynamic fields can be retained.

Test the policy explicitly:

~~~java
@Test
void rejectsUnknownFieldWhenStrict() {
    assertThrows(JsonProcessingException.class, () ->
        strictMapper.readValue(
            """
            {"id": 1, "name": "An", "newField": true}
            """,
            UserRecord.class
        )
    );
}
~~~

For models needing backward compatibility, consider `@JsonIgnoreProperties(ignoreUnknown = true)` or a separate mapper. Do not disable strictness globally just to make one DTO tolerant.

## 25. Testing Nulls, Missing Fields, and Constructor Invariants

These cases should have dedicated fixtures or tests:

| Case | What to verify |
|---|---|
| Present value | Constructor receives the exact value |
| Missing field | Default or failure per contract |
| Explicit `null` field | Whether `null` is accepted or rejected |
| Primitive `null` | Fails or applies default per configuration |
| `null` collection | `null`, empty, or rejected |
| Empty collection | Empty collection preserved |
| `null` generic payload | Whether `T` may be `null` per contract |
| Constructor invariant failure | Binding reports a clear error |
| Missing builder field | Builder defaults are accurate |

Do not let constructors silently apply undocumented defaults. For example, converting missing `size` to `20` may be convenient, yet consumers must know it is a contract default.

## 26. Testing Records and Immutable Models Across Mapper Configurations

An application may use multiple mappers:

- JSON mapper for REST APIs.
- CBOR/Smile mapper for messaging.
- `YAMLMapper` for configuration files.
- Strict mapper for external inputs.
- Tolerant mapper for legacy payloads.

Records and immutable models must be tested against the exact mapper that will handle them. The same DTO can behave differently if a mapper lacks `JavaTimeModule`, `Jdk8Module`, or uses a different naming strategy.

You do not need to duplicate every test across every mapper when contracts match and factory configuration is shared. However, every production mapper with distinct behavior needs tests guarding those differences.

## 27. Testing Constructor and Builder Failures

Jackson typically wraps exceptions thrown by constructors or builders in `JsonMappingException` or a subtype. Tests should confirm invalid payloads are rejected:

~~~java
@Test
void rejectsInvalidImmutableObject() {
    assertThrows(JsonMappingException.class, () ->
        mapper.readValue(
            """
            {"amount": -10, "currency": "VND"}
            """,
            Money.class
        )
    );
}
~~~

If you need to inspect the root cause:

~~~java
JsonMappingException exception = assertThrows(
    JsonMappingException.class,
    () -> mapper.readValue(json, Money.class)
);

assertNotNull(exception.getCause());
~~~

Do not assert entire exception messages unnecessarily; wording can vary across versions. At the API layer, map errors into stable error codes and field paths.

## 28. Sample Test Suite for Generics, Records, and Immutable Classes

A test suite can be divided by responsibility:

~~~text
src/test/java/
  GenericBindingTest.java
  GenericSerializationTest.java
  RecordBindingTest.java
  ImmutableCreatorTest.java
  ImmutableBuilderTest.java
  GenericRecordTest.java
  ContractFixtureTest.java
  MapperConfigurationTest.java

src/test/resources/
  contracts/
    api-response-user.json
    api-response-user-list.json
    page-of-users.json
    immutable-money.json
    invalid-money-negative.json
    record-missing-required-field.json
~~~

Test focus areas:

- `GenericBindingTest`: `TypeReference`, `JavaType`, raw-type failure modes.
- `GenericSerializationTest`: writer types and JSON shapes.
- `RecordBindingTest`: canonical constructors, component naming, null/missing.
- `ImmutableCreatorTest`: `@JsonCreator` and `@JsonProperty`.
- `ImmutableBuilderTest`: `@JsonDeserialize` and `@JsonPOJOBuilder`.
- `GenericRecordTest`: generic types nested inside records.
- `ContractFixtureTest`: independent fixtures.
- `MapperConfigurationTest`: modules, naming strategies, coercions, and unknown properties.

You do not have to mirror this exact list of test classes. Organize by domain and project size while keeping each test's goal clear.

## 29. Common Pitfalls

| Issue | Cause | Resolution |
|---|---|---|
| Generic payload becomes `LinkedHashMap` | Used raw `ApiResponse.class` | Use `TypeReference` or `JavaType` |
| Generic helper does not know `T` | Type erasure inside generic method | Pass `Class<T>` or `JavaType` |
| Collection elements become `Map` | Generic element type not supplied | Use `TypeReference<List<T>>` or `constructCollectionType` |
| Generic record binds incorrectly | Passed only raw record class | Supply full type parameters |
| Record fails to deserialize | Jackson version too old or wrong Java baseline | Use record-capable Jackson and check JDK |
| Record component has wrong name | Annotation/naming strategy mismatch | Use `@JsonProperty` and test JSON |
| Record primitive `null` becomes `0` | Null primitive policy | Use wrapper or `FAIL_ON_NULL_FOR_PRIMITIVES` |
| Immutable POJO cannot instantiate | Lacks suitable creator/default constructor | Use `@JsonCreator` and `@JsonProperty` |
| Constructor parameters miss names | Missing metadata or annotations | Declare explicit `@JsonProperty` |
| Builder ignores properties | Prefix mismatch | Configure `@JsonPOJOBuilder(withPrefix = ...)` |
| Final `List` gets mutated | Only `final` reference, no defensive copy | Use `List.copyOf()` or appropriate copy |
| Round-trip passes, contract fails | Both directions share the same assumptions | Test independent fixtures and `JsonNode` |
| `BigDecimal` test fails on scale | `equals()` checks scale | Clarify contract and use `compareTo()` if needed |
| `Optional` fails to bind | Missing `Jdk8Module` or configuration | Register compatible module |
| Polymorphic generics fail | Missing discriminator/subtype mapping | Logical type IDs and subtype allowlist |
| Tests diverge from production | Test mapper lacks production configuration | Use production mapper factory |

## 30. Workflow for Testing Generics, Records, and Immutable Models

1. Identify whether the model is a generic class, generic record, plain record, or immutable POJO.
2. Determine the full target type, including all nested generic parameters.
3. Use `TypeReference` when concrete types are known in source code.
4. Use `JavaType`/`TypeFactory` when types are constructed dynamically at runtime.
5. Never use raw `Class` for generic containers when concrete payload types are needed.
6. Verify record support for your Jackson version and Java baseline.
7. Test canonical constructors, compact constructors, and component annotations.
8. Use `@JsonCreator`/`@JsonProperty` for immutable POJOs needing property-based construction.
9. Use `@JsonDeserialize`/`@JsonPOJOBuilder` for builder-based models.
10. Defensively copy collections inside immutable models.
11. Test serialization and deserialization separately with independent fixtures.
12. Test null, missing, empty, unknown fields, and constructor invariants.
13. Assert runtime types of generic elements, not just the root object.
14. Test production mapper configurations and extra modules.
15. Run compatibility tests when upgrading Jackson or altering DTOs/annotations.

## 31. Core Principles to Keep

- Type erasure makes raw `Class` insufficient to describe generic targets.
- Use `TypeReference` for generic types known at compile time.
- Use `JavaType`/`TypeFactory` when generic types are constructed dynamically.
- Pass payload types into generic helpers; do not expect `T` to be recovered at runtime automatically.
- Verify the actual runtime type of elements inside nested `List`/`Map` structures.
- Generic records still require complete type information.
- Jackson Databind supports records starting from 2.12; verify your actual JDK and dependencies.
- Records are instantiated via canonical constructors, requiring no setters.
- Use compact constructors to guard fundamental invariants.
- Use `@JsonCreator(mode = PROPERTIES)` and `@JsonProperty` for immutable POJOs.
- Use builder annotations when models are instantiated via builders.
- A `final` reference does not make a collection immutable; create a defensive copy.
- Distinguish missing, explicit `null`, and empty.
- Use mappers configured identically to production.
- Test independent fixtures, JSON shapes, constructor behavior, and generic types.
- Round-trips are supplementary checks, not replacements for separate sender/receiver tests.

Testing generics, records, and immutable models must prove that Jackson preserves type information and instantiates objects using the model's intended mechanism. `TypeReference`/`JavaType` protects generic types; record tests protect canonical constructors and component mappings; immutable POJO tests protect creators or builders along with invariants. When combined with tests for null/missing, collection immutability, naming strategies, and independent JSON fixtures, the test suite catches binding bugs that simple round-trips routinely miss.
