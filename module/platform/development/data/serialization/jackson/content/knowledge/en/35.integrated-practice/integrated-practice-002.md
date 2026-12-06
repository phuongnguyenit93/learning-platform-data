# Mapping Immutable DTOs with Generics and Nested Objects

In a Java application, DTOs often have multiple nested layers: a response contains a page, a page contains a list of items, and each item contains an address, user info, or metadata. When DTOs need to be immutable, they lack setters and are typically created via constructors, records, or builders. When a class also has generic types like `ApiResponse<T>`, `Page<T>`, or `Envelope<T>`, Jackson needs to know the actual type parameters to deserialize the right objects at every level.

Three requirements must be solved simultaneously:

1. Jackson must know the full target type, including generic parameters and nested types.
2. Jackson must know how to instantiate immutable objects via canonical constructors, property-based creators, or builders.
3. The model must protect invariants and collection state after creation.

If only a raw class is passed for a generic wrapper, the payload part may become a `LinkedHashMap` instead of the desired DTO. If the constructor is not clearly described, Jackson may fail to find a creator or bind parameters incorrectly. If only `final` fields are used without defensively copying collections, the object can still be mutated from the outside.

This lesson explains how to design and map immutable DTOs with generics and nested objects using Jackson Databind, from simple types to multi-layered structures, and shows how to test data contracts independently of implementation.

## 1. Nested and Generic Data Models

A real-world API response typically looks like:

~~~json
{
  "requestId": "req-100",
  "success": true,
  "data": {
    "page": 1,
    "size": 20,
    "totalElements": 2,
    "items": [
      {
        "id": 101,
        "name": "An",
        "address": {
          "street": "12 Nguyen Trai",
          "city": "Ho Chi Minh City"
        }
      },
      {
        "id": 102,
        "name": "Binh",
        "address": {
          "street": "8 Le Loi",
          "city": "Da Nang"
        }
      }
    ]
  }
}
~~~

This structure has multiple layers:

~~~text
ApiResponse<Page<UserDto>>
    |
    +-- requestId: String
    +-- success: boolean
    +-- data: Page<UserDto>
                 |
                 +-- page: int
                 +-- size: int
                 +-- totalElements: long
                 +-- items: List<UserDto>
                               |
                               +-- id: long
                               +-- name: String
                               +-- address: AddressDto
~~~

The classes can be defined as follows:

~~~java
public record AddressDto(
    String street,
    String city
) {}

public record UserDto(
    long id,
    String name,
    AddressDto address
) {}

public record Page<T>(
    int page,
    int size,
    long totalElements,
    List<T> items
) {}

public record ApiResponse<T>(
    String requestId,
    boolean success,
    T data
) {}
~~~

Here `Page<T>` and `ApiResponse<T>` are generic; `UserDto` and `AddressDto` are nested objects. Jackson can bind this structure if given the full target type.

## 2. Why Raw `Class` Is Not Enough for Generics

Java uses type erasure. At runtime, a `Class` object like `ApiResponse.class` does not retain full information that `T` is `UserDto` or `Page<UserDto>`.

The following snippet cannot describe the concrete payload type:

~~~java
ApiResponse response = mapper.readValue(
    json,
    ApiResponse.class
);
~~~

Jackson only knows it is reading `ApiResponse`. For the `data` property of type `T`, without a concrete type parameter, Jackson typically treats it as `Object`. Nested JSON objects may become `LinkedHashMap`, arrays become `List`, and scalars become corresponding Java types.

Consequences:

- `response.data()` is not `UserDto` or `Page<UserDto>`.
- Manual casting at runtime is required.
- Nested generics may contain `Map`/`List` without concrete element types.
- Type mismatch errors only surface when code accesses deep into the payload.
- Compile-time type safety no longer reflects actual data.

Do not solve this by casting:

~~~java
UserDto user = (UserDto) response.data();
~~~

Casting does not provide type information to Jackson and can throw `ClassCastException`. The full target type must be supplied at deserialization time.

## 3. `TypeReference` for Known Generic Types

Jackson provides `TypeReference` to preserve generic information via an anonymous subclass.

Example:

~~~java
ApiResponse<UserDto> response = mapper.readValue(
    json,
    new TypeReference<ApiResponse<UserDto>>() {}
);
~~~

With nested structures:

~~~java
ApiResponse<Page<UserDto>> response = mapper.readValue(
    json,
    new TypeReference<ApiResponse<Page<UserDto>>>() {}
);
~~~

Jackson receives the type structure:

~~~text
ApiResponse
    T = Page<UserDto>
            T = UserDto
~~~

It can bind:

- `ApiResponse.requestId` to `String`.
- `ApiResponse.success` to `boolean`.
- `ApiResponse.data` to `Page<UserDto>`.
- `Page.items` to `List<UserDto>`.
- Each element to `UserDto`.
- `UserDto.address` to `AddressDto`.

### 3.1. Testing Elements at the Deepest Level

Do not just assert that `response` or `data` is non-null. Check elements inside collections and nested objects:

~~~java
@Test
void readsNestedGenericResponse() throws Exception {
    ApiResponse<Page<UserDto>> response = mapper.readValue(
        json,
        new TypeReference<ApiResponse<Page<UserDto>>>() {}
    );

    assertTrue(response.success());
    assertEquals("req-100", response.requestId());

    Page<UserDto> page = response.data();

    assertEquals(2, page.items().size());
    assertInstanceOf(UserDto.class, page.items().get(0));
    assertEquals(101L, page.items().get(0).id());
    assertEquals("An", page.items().get(0).name());
    assertEquals(
        "Ho Chi Minh City",
        page.items().get(0).address().city()
    );
}
~~~

This test confirms generic types were resolved properly at the `Page`, `List`, `UserDto`, and `AddressDto` levels.

### 3.2. Multi-Level Generics Do Not Change the Declaration Approach

Types such as:

~~~java
ApiResponse<List<UserDto>>
ApiResponse<Map<String, UserDto>>
ApiResponse<Page<List<UserDto>>>
Map<String, List<ApiResponse<UserDto>>>
~~~

can all be represented using `TypeReference` when concrete types are known at compile time.

Write target types matching the actual data structure. Do not simplify to raw `ApiResponse` or `Map` just to make code shorter.

## 4. `JavaType` and `TypeFactory` for Dynamically Constructed Types

`TypeReference` is convenient when concrete types are known in source code. However, some applications select DTOs by configuration, endpoint, event type, or schema version at runtime.

In those cases, use `JavaType` and `TypeFactory`:

~~~java
TypeFactory types = mapper.getTypeFactory();

JavaType userType = types.constructType(UserDto.class);

JavaType userListType = types.constructCollectionType(
    List.class,
    userType
);

JavaType pageType = types.constructParametricType(
    Page.class,
    userListType
);

JavaType responseType = types.constructParametricType(
    ApiResponse.class,
    pageType
);

ApiResponse<Page<List<UserDto>>> response =
    mapper.readValue(json, responseType);
~~~

`JavaType` is the type descriptor Jackson uses in databind. It supports:

- Generic parameters.
- Collection element types.
- Map key/value types.
- Nested generic types.
- Types selected at runtime.

### 4.1. Helper Accepting `JavaType` Instead of `Class`

A helper accepting only `Class<T>` cannot describe arbitrary nested generics. If an API must support complex payloads, accept `JavaType`:

~~~java
static <T> T read(
        ObjectMapper mapper,
        String json,
        JavaType targetType) throws JsonProcessingException {

    return mapper.readValue(json, targetType);
}
~~~

The caller constructs the type:

~~~java
JavaType targetType = mapper.getTypeFactory()
    .constructParametricType(
        ApiResponse.class,
        mapper.getTypeFactory().constructType(UserDto.class)
    );

ApiResponse<UserDto> result = read(mapper, json, targetType);
~~~

This helper preserves the type structure supplied by the caller. It does not have to guess generic parameters from the receiving variable.

### 4.2. Helper with `TypeReference`

If the caller can pass a `TypeReference`:

~~~java
static <T> T read(
        ObjectMapper mapper,
        String json,
        TypeReference<T> type) throws JsonProcessingException {

    return mapper.readValue(json, type);
}
~~~

Usage:

~~~java
ApiResponse<Page<UserDto>> response = read(
    mapper,
    json,
    new TypeReference<ApiResponse<Page<UserDto>>>() {}
);
~~~

This is a clean approach for statically typed code.

### 4.3. Do Not Create `TypeReference<T>` Inside a Generic Method Expecting `T` to Be Preserved

The following snippet does not solve type erasure:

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

`T` is a method type variable. Runtime does not automatically know whether the caller wants `UserDto`, `OrderDto`, or `Page<UserDto>`.

Pass `Class<T>`, `TypeReference<T>`, or `JavaType` from the caller. For nested generics, `JavaType` is usually the most flexible.

## 5. Mapping Immutable Records with Nested Objects

Records are a natural way to declare immutable DTOs:

~~~java
public record AddressDto(
    String street,
    String city
) {}

public record UserDto(
    long id,
    String name,
    AddressDto address
) {}
~~~

Records do not have conventional setters. Jackson constructs records via the canonical constructor, using components declared in the record header.

With Jackson Databind versions supporting records (2.12 and above) and a record-supporting JDK, direct deserialization works:

~~~java
UserDto user = mapper.readValue(json, UserDto.class);
~~~

If the child object is also a record, Jackson continues by invoking `AddressDto`'s canonical constructor.

### 5.1. Testing Nested Records

~~~java
@Test
void readsImmutableRecordWithNestedRecord() throws Exception {
    UserDto user = mapper.readValue(
        """
        {
          "id": 101,
          "name": "An",
          "address": {
            "street": "12 Nguyen Trai",
            "city": "Ho Chi Minh City"
          }
        }
        """,
        UserDto.class
    );

    assertEquals(101L, user.id());
    assertEquals("An", user.name());
    assertEquals("12 Nguyen Trai", user.address().street());
    assertEquals("Ho Chi Minh City", user.address().city());
}
~~~

If `address` is an object and the DTO declares `AddressDto`, Jackson must bind the child object before calling the `UserDto` constructor. If the JSON shape does not match, errors typically appear at the path of the `address` property.

### 5.2. Renaming JSON Properties

Use `@JsonProperty` when the wire name differs from the Java component name:

~~~java
public record UserDto(
    @JsonProperty("user_id") long id,
    @JsonProperty("display_name") String name,
    AddressDto address
) {}
~~~

JSON:

~~~json
{
  "user_id": 101,
  "display_name": "An",
  "address": {
    "street": "12 Nguyen Trai",
    "city": "Ho Chi Minh City"
  }
}
~~~

Verify both serialization and deserialization directions. Global naming strategies can affect property names if the contract does not declare them explicitly.

## 6. Immutable POJOs via Property-Based Creators

If not using records, an immutable class can use `final` fields and a constructor annotated with `@JsonCreator`.

~~~java
public final class AddressDto {

    private final String street;
    private final String city;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public AddressDto(
        @JsonProperty("street") String street,
        @JsonProperty("city") String city
    ) {
        this.street = Objects.requireNonNull(street);
        this.city = Objects.requireNonNull(city);
    }

    public String getStreet() {
        return street;
    }

    public String getCity() {
        return city;
    }
}
~~~

Jackson reads the properties and then calls the constructor. No setters or no-arg constructor are needed.

### 6.1. Nested Immutable Objects

~~~java
public final class UserDto {

    private final long id;
    private final String name;
    private final AddressDto address;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public UserDto(
        @JsonProperty("id") long id,
        @JsonProperty("name") String name,
        @JsonProperty("address") AddressDto address
    ) {
        this.id = id;
        this.name = Objects.requireNonNull(name);
        this.address = Objects.requireNonNull(address);
    }

    public long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public AddressDto getAddress() {
        return address;
    }
}
~~~

Jackson deserializes `AddressDto` before or while resolving creator arguments, then passes the child object into the `UserDto` constructor.

### 6.2. Why Use Explicit `@JsonProperty`?

Jackson needs to know which constructor parameter corresponds to which JSON property. Java parameter names are not always present in bytecode or enabled via compiler options.

Using explicit `@JsonProperty` makes mapping more stable across build tools, compilers, and deployment environments.

`ParameterNamesModule` can help extract parameter name metadata in suitable setups, but do not rely on it for critical contracts if builds do not guarantee metadata retention.

## 7. Combining Generic Wrappers with Immutable Constructors

An immutable generic wrapper:

~~~java
public final class ApiResponse<T> {

    private final String requestId;
    private final boolean success;
    private final T data;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public ApiResponse(
        @JsonProperty("requestId") String requestId,
        @JsonProperty("success") boolean success,
        @JsonProperty("data") T data
    ) {
        this.requestId = Objects.requireNonNull(requestId);
        this.success = success;
        this.data = data;
    }

    public String getRequestId() {
        return requestId;
    }

    public boolean isSuccess() {
        return success;
    }

    public T getData() {
        return data;
    }
}
~~~

Deserialization must pass the generic type:

~~~java
ApiResponse<Page<UserDto>> response = mapper.readValue(
    json,
    new TypeReference<ApiResponse<Page<UserDto>>>() {}
);
~~~

The two parts solve two distinct problems:

- `@JsonCreator` and `@JsonProperty` tell Jackson how to instantiate an immutable `ApiResponse`.
- `TypeReference` tells Jackson that `T` is `Page<UserDto>`.

If you have the right creator but pass raw `ApiResponse.class`, `data` can still become a `Map`. If you have `TypeReference` but Jackson cannot find a creator, the immutable class still cannot be instantiated.

## 8. Generic Superclasses and Inheritance

Some models use a generic base class:

~~~java
public abstract class BaseEnvelope<T> {

    private final String messageId;
    private final T payload;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    protected BaseEnvelope(
        @JsonProperty("messageId") String messageId,
        @JsonProperty("payload") T payload
    ) {
        this.messageId = messageId;
        this.payload = payload;
    }

    public String getMessageId() {
        return messageId;
    }

    public T getPayload() {
        return payload;
    }
}
~~~

A subclass can fix the type parameter:

~~~java
public final class UserEnvelope extends BaseEnvelope<UserDto> {

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public UserEnvelope(
        @JsonProperty("messageId") String messageId,
        @JsonProperty("payload") UserDto payload
    ) {
        super(messageId, payload);
    }
}
~~~

When a subclass fixes `T`, Jackson can infer the payload type from subclass metadata in typical cases. However, if the generic base type is used directly, full `JavaType`/`TypeReference` must still be supplied.

Do not declare two unnecessary creators when one suffices. With complex inheritance, specifically test constructors, property visibility, and type resolution on the exact Jackson version.

## 9. Immutable Collections in Nested DTOs

A record with `final` components does not automatically guarantee that inner collections are immutable:

~~~java
public record TeamDto(
    String name,
    List<UserDto> members
) {}
~~~

The passed `List` can still be modified by the caller after the record is created. To protect state, defensively copy in a compact constructor:

~~~java
public record TeamDto(
    String name,
    List<UserDto> members
) {
    public TeamDto {
        name = Objects.requireNonNull(name);
        members = List.copyOf(members);
    }
}
~~~

With an immutable POJO:

~~~java
public final class TeamDto {

    private final String name;
    private final List<UserDto> members;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public TeamDto(
        @JsonProperty("name") String name,
        @JsonProperty("members") List<UserDto> members
    ) {
        this.name = Objects.requireNonNull(name);
        this.members = List.copyOf(members);
    }

    public String getName() {
        return name;
    }

    public List<UserDto> getMembers() {
        return members;
    }
}
~~~

`List.copyOf()` creates a list that cannot be modified through the returned reference and rejects null collections or null elements. If the contract allows nulls, handle them explicitly before copying or use a different policy.

### 9.1. Testing Defensive Copies

~~~java
@Test
void immutableDtoDefensivelyCopiesNestedCollection() {
    List<UserDto> source = new ArrayList<>(
        List.of(sampleUser())
    );

    TeamDto team = new TeamDto("Engineering", source);

    source.clear();

    assertEquals(1, team.members().size());
    assertThrows(
        UnsupportedOperationException.class,
        () -> team.members().clear()
    );
}
~~~

This tests the immutability of the Java model, not just Jackson. It protects the object after deserialization and as it is passed across other layers.

## 10. Nested Generic Collections

A DTO can contain multiple collections:

~~~java
public record DepartmentDto(
    String name,
    List<TeamDto> teams
) {}

public record OrganizationDto(
    String organizationId,
    Map<String, DepartmentDto> departments
) {}
~~~

When reading `OrganizationDto`, Jackson knows the `Map` value type is `DepartmentDto` from the field declaration, so no `TypeReference` is needed at the root because the root class already declares concrete generic fields.

However, if the root itself is a generic collection or wrapper, pass the full target type:

~~~java
List<OrganizationDto> organizations = mapper.readValue(
    json,
    new TypeReference<List<OrganizationDto>>() {}
);
~~~

### 10.1. Multi-Level Nested Collections

Example:

~~~java
public record CatalogDto(
    Map<String, List<ProductDto>> categories
) {}
~~~

If `CatalogDto` is the root class, generic fields are explicitly declared so Jackson can resolve types. If the root is `Map<String, List<ProductDto>>`, use `TypeReference`:

~~~java
Map<String, List<ProductDto>> catalog = mapper.readValue(
    json,
    new TypeReference<Map<String, List<ProductDto>>>() {}
);
~~~

Tests must verify value types and element types, not just check that keys exist.

## 11. Map Keys and Generic Values in Nested Objects

JSON object keys are always strings. When binding into a `Map`, Jackson converts keys using the target type's key deserializer.

Example:

~~~java
public record PriceBook(
    Map<String, BigDecimal> prices
) {}
~~~

If the `Map` key is an enum:

~~~java
public enum Region {
    NORTH,
    CENTRAL,
    SOUTH
}

public record RegionalPrices(
    Map<Region, BigDecimal> prices
) {}
~~~

JSON:

~~~json
{
  "prices": {
    "NORTH": 100.50,
    "SOUTH": 95.00
  }
}
~~~

Jackson must convert text keys into `Region`. Invalid keys can cause mapping exceptions. Test both valid and invalid keys.

If a key is a complex type that cannot be naturally represented as a JSON property name, use an array of entries or a DTO with key/value fields instead of forcing a complex object to be a `Map` key.

## 12. Builders for Nested Immutable DTOs

Some immutable classes use a builder instead of a property-based constructor. Jackson supports this via `@JsonDeserialize` and `@JsonPOJOBuilder`.

Example:

~~~java
@JsonDeserialize(builder = UserDto.Builder.class)
public final class UserDto {

    private final long id;
    private final String name;
    private final AddressDto address;

    private UserDto(Builder builder) {
        this.id = builder.id;
        this.name = Objects.requireNonNull(builder.name);
        this.address = Objects.requireNonNull(builder.address);
    }

    public long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public AddressDto getAddress() {
        return address;
    }

    @JsonPOJOBuilder(withPrefix = "")
    public static class Builder {
        private long id;
        private String name;
        private AddressDto address;

        public Builder id(long id) {
            this.id = id;
            return this;
        }

        public Builder name(String name) {
            this.name = name;
            return this;
        }

        public Builder address(AddressDto address) {
            this.address = address;
            return this;
        }

        public UserDto build() {
            return new UserDto(this);
        }
    }
}
~~~

Jackson invokes the builder methods and then calls `build()`. Nested `AddressDto` is deserialized into an object before being passed to the builder.

If the builder uses `withId()`, `withName()`, the prefix must match the `@JsonPOJOBuilder` configuration. By default, Jackson typically expects the `with` prefix; the example above uses `withPrefix = ""` to accept direct method names.

### 12.1. Builders for Generic Immutable Classes

Generic builders can be trickier because type parameters must be preserved across the builder type and annotations. When designing them, ensure the builder and target type share the same generic semantics.

Illustrative example:

~~~java
@JsonDeserialize(builder = Box.Builder.class)
public final class Box<T> {

    private final T value;

    private Box(Builder<T> builder) {
        this.value = builder.value;
    }

    public T getValue() {
        return value;
    }

    @JsonPOJOBuilder(withPrefix = "")
    public static class Builder<T> {
        private T value;

        public Builder<T> value(T value) {
            this.value = value;
            return this;
        }

        public Box<T> build() {
            return new Box<>(this);
        }
    }
}
~~~

Reading:

~~~java
Box<UserDto> box = mapper.readValue(
    json,
    new TypeReference<Box<UserDto>>() {}
);
~~~

With nested generic builders, test the exact Jackson version and builder signatures. If builder annotations do not preserve type parameters as expected, a custom deserializer or a simpler creator-based immutable class may be needed.

## 13. Null, Missing, and Defaults in Immutable Models

Constructor-based binding must pass a value for every creator parameter. Therefore, clearly define behavior when JSON omits a property or sends `null`.

Example:

~~~java
public record SearchRequest(
    String query,
    Integer page,
    List<String> tags
) {}
~~~

Different inputs:

~~~json
{"query": "jackson"}
~~~

~~~json
{"query": "jackson", "page": null}
~~~

~~~json
{"query": "jackson", "page": 0, "tags": []}
~~~

Meaning:

| State | Possibility in Java |
|---|---|
| `page` missing | `null` or creator default per configuration |
| `page` explicit `null` | `null` for `Integer` |
| `page = 0` | `Integer` with value `0` |
| `tags` missing | Can be `null` |
| `tags = null` | `null` |
| `tags = []` | Empty collection |

If you want `page = 1` by default when missing, express it explicitly in the constructor/builder or mapping layer. Do not assume Jackson automatically applies desired domain defaults.

### 13.1. Primitive or Wrapper?

Primitive `int`/`boolean` cannot hold `null`. Wrappers `Integer`/`Boolean` can.

For request DTOs that must distinguish missing/null/zero, wrappers are usually better. If a field is required, validate after binding or check inside the constructor.

You can enable `FAIL_ON_NULL_FOR_PRIMITIVES` to reject explicit nulls for primitives. However, this feature does not handle all missing property cases; creator property requiredness must be checked separately.

### 13.2. Required Creator Properties

You can use `@JsonProperty(required = true)` on creator parameters in appropriate cases:

~~~java
public record CreateUserRequest(
    @JsonProperty(value = "name", required = true)
    String name
) {}
~~~

Test behavior on your exact Jackson version. The `required` annotation does not replace full validation and should not be relied upon as the sole way to protect invariants.

Another approach is checking inside a compact constructor:

~~~java
public record CreateUserRequest(String name) {
    public CreateUserRequest {
        name = Objects.requireNonNull(name, "name is required");
        if (name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
    }
}
~~~

## 14. Validating Nested Immutable DTOs

Jackson is responsible for parsing and binding. It does not automatically perform all business validation.

Constraints can be placed on fields/components:

~~~java
public record AddressDto(
    @NotBlank String street,
    @NotBlank String city
) {}

public record UserDto(
    @Positive long id,
    @NotBlank String name,
    @NotNull @Valid AddressDto address
) {}
~~~

`@Valid` enables validation to cascade into child objects. For collections:

~~~java
public record TeamDto(
    @NotBlank String name,
    @NotEmpty List<@Valid UserDto> members
) {}
~~~

Bean Validation must be triggered in the application flow, such as via `@Valid` in a Spring controller or explicitly invoking `Validator`. Successful Jackson deserialization does not mean constraints have executed.

### 14.1. Distinguishing Three Error Layers

| Layer | Example | Handling |
|---|---|---|
| Parse/binding | Invalid JSON syntax, string for number | `JsonProcessingException` / mapping error |
| Model invariant | Constructor rejects negative amount | Creator/instantiation error |
| Validation/business | Unsupported city, unauthorized user | Bean Validation or service/domain rule |

Do not catch all errors and replace them with a default DTO. Preserve the reason so the API returns an appropriate error.

## 15. Nested Polymorphic Objects

A nested object can be an interface or abstract class:

~~~java
public interface PaymentMethod {}

public record CardPayment(
    String lastFourDigits
) implements PaymentMethod {}

public record BankTransfer(
    String bankCode,
    String accountReference
) implements PaymentMethod {}
~~~

DTO:

~~~java
public record PaymentDto(
    String paymentId,
    PaymentMethod method
) {}
~~~

Jackson needs to know the concrete subtype. Logical type IDs can be declared:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = BankTransfer.class, name = "bank-transfer")
})
public interface PaymentMethod {}
~~~

JSON:

~~~json
{
  "paymentId": "pay-1",
  "method": {
    "kind": "card",
    "lastFourDigits": "1234"
  }
}
~~~

A generic wrapper can contain a polymorphic object:

~~~java
ApiResponse<PaymentDto> response = mapper.readValue(
    json,
    new TypeReference<ApiResponse<PaymentDto>>() {}
);
~~~

The generic type states that the wrapper holds `PaymentDto`; the discriminator states whether `method` is `CardPayment` or `BankTransfer`.

Do not use broad default typing to solve nested polymorphism from untrusted input. Prefer logical type IDs and a subtype allowlist.

## 16. Generic Inheritance and Type Variable Resolution

Some classes use a generic base:

~~~java
public abstract class PayloadHolder<T> {
    private final T payload;

    protected PayloadHolder(T payload) {
        this.payload = payload;
    }

    public T getPayload() {
        return payload;
    }
}
~~~

Subclass fixing the type:

~~~java
public final class UserPayloadHolder
        extends PayloadHolder<UserDto> {

    @JsonCreator
    public UserPayloadHolder(
        @JsonProperty("payload") UserDto payload
    ) {
        super(payload);
    }
}
~~~

When using a concrete subclass, Jackson gets additional generic info from the superclass signature. However, if the target is `PayloadHolder.class`, type variable `T` remains unresolved.

With complex generic inheritance:

- Supply the full `JavaType`.
- Verify creators on superclass/subclass.
- Avoid declaring the same property at multiple levels.
- Test both the raw base type and concrete subclasses.
- Assert the runtime type of the payload.
- Test behavior when changing the generic hierarchy.

## 17. Annotations and Naming Strategies in Nested DTOs

A mapper may use `SNAKE_CASE` while Java components use camelCase:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
    .build();
~~~

DTO:

~~~java
public record UserDto(
    long userId,
    String displayName,
    AddressDto primaryAddress
) {}
~~~

Expected JSON:

~~~json
{
  "user_id": 101,
  "display_name": "An",
  "primary_address": {
    "street": "12 Nguyen Trai",
    "city": "Ho Chi Minh City"
  }
}
~~~

The naming strategy applies to nested objects according to the mapper configuration. If a property needs a special name, `@JsonProperty` can be used.

Test fixtures must reflect actual wire names, not just Java component names.

## 18. Serialization of Generic and Immutable DTOs

Serialization usually inspects the runtime value of properties, but the declared type can still affect polymorphic metadata, custom serializers, and type-specific configurations.

You can create a writer for a generic `JavaType`:

~~~java
JavaType responseType = mapper.getTypeFactory()
    .constructParametricType(ApiResponse.class, UserDto.class);

ObjectWriter writer = mapper.writerFor(responseType);

String json = writer.writeValueAsString(response);
~~~

For nested generics:

~~~java
JavaType pageType = mapper.getTypeFactory()
    .constructParametricType(Page.class, UserDto.class);

JavaType responseType = mapper.getTypeFactory()
    .constructParametricType(ApiResponse.class, pageType);

ObjectWriter writer = mapper.writerFor(responseType);
~~~

Serialization tests should check:

- Property names at every level.
- Child objects serialized in the right shape.
- Collections as arrays.
- Generic payloads not serialized in unintended forms.
- Null/missing inclusion policy.
- Type discriminators if present.
- `BigDecimal`/date/time formatting if required by the contract.

Do not just check that the JSON string is non-empty. Parse the output into a `JsonNode` and compare it against an independent fixture.

## 19. Using `ObjectReader` and `ObjectWriter` for Generic DTOs

You can create a reader/writer once for a `JavaType`:

~~~java
JavaType targetType = mapper.getTypeFactory()
    .constructParametricType(
        ApiResponse.class,
        mapper.getTypeFactory().constructType(UserDto.class)
    );

ObjectReader reader = mapper.readerFor(targetType);
ObjectWriter writer = mapper.writerFor(targetType);
~~~

Then reuse them:

~~~java
ApiResponse<UserDto> response = reader.readValue(json);
String output = writer.writeValueAsString(response);
~~~

Readers/writers retain the target/source type and operation configuration. They do not replace a separate mapper if different modules or `JsonFactory` settings are required.

With a shared mapper in Spring, create readers/writers after the mapper is fully configured and do not mutate the mapper after serving requests begins.

## 20. Testing Contracts with Independent Fixtures

Round-trip:

~~~java
T source = sample();
String json = mapper.writeValueAsString(source);
T restored = mapper.readValue(json, targetType);
assertEquals(source, restored);
~~~

is a useful test, but insufficient. The serializer and deserializer could share the same incorrect assumption and still pass round-trip.

There should be at least two independent test directions:

1. Deserialize a reviewed JSON fixture into a DTO and assert the object graph.
2. Serialize a DTO into JSON and compare against the contract fixture.

Example fixture:

~~~json
{
  "requestId": "req-100",
  "success": true,
  "data": {
    "page": 1,
    "size": 20,
    "totalElements": 1,
    "items": [
      {
        "id": 101,
        "name": "An",
        "address": {
          "street": "12 Nguyen Trai",
          "city": "Ho Chi Minh City"
        }
      }
    ]
  }
}
~~~

Read test:

~~~java
@Test
void readsPublishedNestedGenericFixture() throws Exception {
    ApiResponse<Page<UserDto>> response = mapper.readValue(
        readFixture("contracts/api-response-page-user.json"),
        new TypeReference<ApiResponse<Page<UserDto>>>() {}
    );

    assertEquals(101L, response.data().items().get(0).id());
    assertEquals(
        "Ho Chi Minh City",
        response.data().items().get(0).address().city()
    );
}
~~~

Fixtures should not be generated during tests from the DTO being tested. Keep JSON independent so DTO changes do not automatically alter the expected contract.

## 21. Comparing `JsonNode` Instead of Raw JSON Strings

JSON objects do not depend on property ordering or whitespace. Raw string comparison can fail even when structure and values are identical.

Instead:

~~~java
JsonNode expected = mapper.readTree(expectedJson);
JsonNode actual = mapper.readTree(actualJson);

assertEquals(expected, actual);
~~~

`JsonNode` equality checks structure and values. For arrays, element order remains significant.

If `BigDecimal` scale is part of the contract, assert separately:

~~~java
BigDecimal amount = actual
    .path("data")
    .path("total")
    .decimalValue();

assertEquals(new BigDecimal("125.50"), amount);
assertEquals(2, amount.scale());
~~~

If only numeric value matters and not scale, use `compareTo()`:

~~~java
assertEquals(0, amount.compareTo(new BigDecimal("125.5")));
~~~

## 22. Testing Nested Null, Missing, Empty, and Defaults

A fixture suite should distinguish:

| JSON | What to Verify |
|---|---|
| `address` missing | Does the constructor accept null/default? |
| `address: null` | Rejected or accepted? |
| `address: {}` | Can an empty object be created? |
| `address.street: null` | What invariant does the nested component have? |
| `items` absent | What is the collection default? |
| `items: null` | Is a null collection accepted? |
| `items: []` | Is an empty collection valid? |
| `data: null` | Is the generic payload nullable? |

With immutable DTOs, constructors are usually the right place to enforce basic invariants. However, defaults for optional fields must be clearly defined and tested separately.

Do not automatically turn missing collections into empty lists if the contract needs to distinguish the two states. If the model always requires a non-null collection, it can be normalized in the constructor, provided the semantics are clearly documented.

## 23. Testing Type Mismatches and Errors in Nested Objects

A payload can have the right root shape while having wrong types deep inside:

~~~json
{
  "data": {
    "items": [
      {
        "id": "not-a-number",
        "address": {
          "city": 123
        }
      }
    ]
  }
}
~~~

Tests should confirm that the mapper rejects mismatched property types per the coercion policy.

Error cases that should have fixtures:

- String into `long`.
- Decimal into `integer`.
- Object into `String`.
- Array into object.
- Nested object missing required property.
- Generic element with wrong shape.
- Unknown discriminator.
- Collection containing null elements if disallowed.
- Constructor invariant failure.
- Builder `build()` rejecting invalid state.

Do not assert the entire internal Jackson message if unnecessary. Check the exception category or map errors to stable application errors.

## 24. Testing Immutable State After Deserialization

After deserialization, test that the object cannot be unintentionally mutated:

~~~java
@Test
void deserializedTeamKeepsImmutableMembers() throws Exception {
    TeamDto team = mapper.readValue(
        """
        {
          "name": "Engineering",
          "members": [
            {"id": 1, "name": "An", "address": {
              "street": "12 Nguyen Trai",
              "city": "Ho Chi Minh City"
            }}
          ]
        }
        """,
        TeamDto.class
    );

    assertThrows(
        UnsupportedOperationException.class,
        () -> team.members().clear()
    );
}
~~~

If a constructor directly assigns the mutable list created by Jackson, tests can catch that the collection has not been wrapped/copied as designed.

Immutability must consider the whole object graph. An immutable record can hold a mutable `List`, mutable `Map`, or mutable nested object. `final` fields alone do not make the entire graph immutable.

## 25. Custom Deserializers for Generic Immutable Types

Usually `TypeReference`/`JavaType` and creators are sufficient. Only use a custom deserializer when mapping has special semantics that annotations/creators cannot express.

For example, a generic wrapper receiving JSON in two different legacy shapes, or needing to convert a complex representation into an immutable value object. A custom deserializer must obtain the right contextual `JavaType` and must not hard-code payload classes if the wrapper needs to be generic.

For generic deserializers, pay attention to:

- Contextualization via `BeanProperty`.
- The target `JavaType`.
- Nested type parameters.
- Deserializer caching and thread-safety.
- Never storing parser or request state in fields.
- Testing multiple payload types on the same mapper.
- Testing nested generic types and null handling.

Do not write a custom deserializer just to avoid passing `TypeReference`. Custom code increases complexity and easily loses type information if handled incorrectly.

## 26. Spring Integration for Immutable Generic DTOs

In Spring MVC, Jackson's `HttpMessageConverter` can deserialize a request body directly into a generic controller parameter when the framework retains generic method/parameter metadata.

Example:

~~~java
@PostMapping("/users/import")
ApiResponse<Page<UserDto>> importUsers(
        @RequestBody ApiResponse<Page<UserDto>> request) {
    return service.importUsers(request);
}
~~~

The framework typically uses the method parameter's generic type metadata to construct the appropriate `JavaType`. However, if code manually reads the body with `ObjectMapper` and only passes `ApiResponse.class`, the generic payload type will be lost.

Example to avoid:

~~~java
ApiResponse response =
    objectMapper.readValue(body, ApiResponse.class);
~~~

If handling the body manually, build a `JavaType` or use a full `TypeReference`.

### 26.1. Testing Through the HTTP Adapter

Mapper unit tests do not verify that Spring's converter is using the right mapper. Use `MockMvc`/`WebTestClient` to send JSON fixtures to endpoints and verify requests bind to nested immutable DTOs.

Tests should verify:

- `Content-Type`.
- Generic types on controller parameters.
- Naming strategy.
- `JavaTimeModule` or additional modules.
- Error responses when nested properties have wrong types.
- Validation after binding.
- Unknown property/coercion policies.

## 27. Common Mistakes

| Error | Cause | Fix |
|---|---|---|
| Generic payload becomes `LinkedHashMap` | Used raw `Class` | `TypeReference` or `JavaType` |
| Nested generic loses type | Only declared outer generic | Pass full nested type |
| `TypeReference<T>` in generic helper does not resolve `T` | Type erasure | Accept `Class`/`TypeReference`/`JavaType` from caller |
| Record fails to deserialize | Incompatible Jackson version or JDK | Check record support and runtime |
| Immutable POJO has no creator | No default constructor/setter | `@JsonCreator` and `@JsonProperty` |
| Constructor parameters bind wrongly | Missing property name metadata | Explicit `@JsonProperty` |
| Nested object becomes `Map` | Incomplete generic/target type | Declare nested DTO and full `JavaType` |
| Collection in DTO remains mutable | Only used `final` reference | Defensive copy |
| Missing and null confused | Model only holds nullable fields | Presence model or explicit validation |
| Primitive null becomes default | Primitives cannot hold null | Wrappers or strict primitive null policy |
| Builder does not receive properties | Prefix mismatch | Configure `@JsonPOJOBuilder` |
| Polymorphic subtype does not resolve | Missing discriminator/allowlist | Logical type ID and subtype mapping |
| Round-trip passes but contract is wrong | Both directions share same assumption | Independent two-way fixtures |
| Tests only check root object | Missed wrong nested types | Assert deep into collection elements |
| Test mapper differs from Spring mapper | Different modules/configuration | Use production mapper and adapter tests |
| Custom deserializer drops generics | Didn't use contextual `JavaType` | Obtain target `JavaType` and test multiple types |

## 28. Design and Testing Workflow

1. Sketch the object graph from root to nested DTOs.
2. Mark which classes are generic and each layer's type parameters.
3. Choose record, constructor creator, or builder for each immutable type.
4. Use explicit `@JsonProperty` for creator parameters and components with custom wire names.
5. Use `TypeReference` when generic types are known at compile time.
6. Use `JavaType`/`TypeFactory` when types are constructed dynamically.
7. Never pass a raw `Class` for a generic root when concrete payload types are needed.
8. Defensively copy `List`/`Set`/`Map` in immutable models.
9. Define missing, null, empty, and default behavior for every important component.
10. Place validation in constructors, Bean Validation, or the domain layer according to responsibility.
11. Use logical discriminators and subtype allowlists if polymorphism is needed.
12. Create JSON fixtures independent of DTO implementations.
13. Test deserialization and serialization separately.
14. Assert runtime types of nested generic elements and child objects.
15. Test invalid shapes, constructor invariants, and collection mutability.
16. Test the actual mapper/converter in Spring.
17. Re-run contract tests when changing Jackson versions, annotations, or DTO hierarchies.

## 29. Principles to Keep

- Generic types need complete runtime information; raw `Class` is usually insufficient.
- Use `TypeReference` for nested types known at compile time.
- Use `JavaType`/`TypeFactory` for dynamic types.
- Generic helpers must accept type information from callers.
- Nested DTOs should have concrete types rather than `Map`/`Object` when the schema is known.
- Records are instantiated via their canonical constructor.
- Immutable POJOs use `@JsonCreator` and `@JsonProperty` for property-based construction.
- Builders must properly declare `@JsonDeserialize` and `@JsonPOJOBuilder`.
- Generic wrappers need both a valid creator and a full generic target type.
- A `final` collection reference does not automatically make a collection immutable; defensively copy it.
- Distinguish missing, explicit null, empty, and default.
- Enforce invariants in the appropriate place; do not confuse binding with business validation.
- Use logical subtype IDs and allowlists for nested polymorphism.
- Test deep into collection elements and nested objects.
- Use independent fixtures, not just round-trips.
- Test against the production mapper and real Spring adapters.

Mapping immutable DTOs with generics and nested objects requires Jackson to know the complete type graph and how to construct each object. `TypeReference` or `JavaType` preserves generic parameters; records, `@JsonCreator`, or builders describe construction; defensive copying and validation protect state after instantiation. By independently testing the JSON contract, nested types, null/missing cases, constructor invariants, and collection mutability, an application can use complex immutable DTOs while maintaining type safety and predictable behavior.
