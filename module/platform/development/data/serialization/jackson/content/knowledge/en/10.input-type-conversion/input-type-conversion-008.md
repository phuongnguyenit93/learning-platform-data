# Choosing to Explicitly Reject, Accept, or Normalize Input

When Jackson deserializes JSON, input values sometimes do not have the exact type expected by the Java property. An API might send numbers as strings, send decimal numbers to integral properties, or send empty strings in place of optional values. Jackson can convert certain such data forms, but relying entirely on default behavior makes the input contract unpredictable and liable to vary across target types or configurations.

Jackson provides a **coercion configuration** mechanism to explicitly decide how each input shape is handled:

- **Fail:** reject malformed input shapes.
- **TryConvert:** allow the deserializer to attempt conversion to the target type.
- **AsNull:** treat the input as a null value.
- **AsEmpty:** convert the input to an empty value as defined by the target type.

These policies are configured by logical type or specific Java class via `CoercionConfig` and `ObjectMapper`. As a result, an application can intentionally accept certain input shapes, reject unsafe shapes, and normalize empty representations according to business rules.

## 1. Why an Explicit Coercion Policy Is Needed

Suppose a DTO has a quantity property:

```java
public class OrderRequest {
    private int quantity;

    public int getQuantity() {
        return quantity;
    }

    public void setQuantity(int quantity) {
        this.quantity = quantity;
    }
}
```

Properly typed JSON looks like:

```json
{
  "quantity": 12
}
```

However, a client might send:

```json
{
  "quantity": "12"
}
```

This is a JSON string, not a JSON number. Jackson may support converting numeric strings into numeric types under some configurations. Another client might send:

```json
{
  "quantity": 12.7
}
```

This is a JSON number with a fractional part. Converting it to `int` can lose part of the data. If `"twelve"` is sent, the conversion is invalid.

Not every conversion carries the same implications:

| Input | Target Java type | Question to decide |
|---|---|---|
| `"12"` | `int` | Should numeric strings be accepted? |
| `12.7` | `int` | Should losing the fractional part be permitted? |
| `"twelve"` | `int` | Must be rejected because it cannot convert to a number? |
| `""` | `Integer` | Should empty strings be treated as null or an empty value? |
| `[]` | `User` | Should empty arrays be accepted as null/empty? |
| `1` | `List<Integer>` | Should a scalar be accepted as a single-element array? |

An explicit policy makes the API more predictable. For example, a system might accept numeric strings from a legacy partner while rejecting decimal numbers for integral properties to avoid silently corrupting data.

## 2. CoercionConfig and Related Components

Jackson Databind provides the following configuration types:

- `CoercionInputShape`: describes the JSON input shape, such as `String`, `Integer`, `Float`, `Boolean`, `Array`, `Object`, `EmptyString`, `EmptyArray`, or `EmptyObject`.
- `CoercionAction`: describes the action to apply to that input shape.
- `CoercionConfig`: holds coercion policies.
- `MutableCoercionConfig`: the mutable configuration returned by the mapper's configuration API.
- `LogicalType`: logical type groups such as `Integer`, `Float`, `Boolean`, `Textual`, `DateTime`, `POJO`, `Collection`, or `Map`.

Typically, configuration is done through `ObjectMapper`:

```java
ObjectMapper mapper = new ObjectMapper();

mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(CoercionInputShape.String, CoercionAction.Fail);
```

The example above instructs Jackson to reject the `String` input shape when the target belongs to the `Integer` logical type group. Integral types such as `int`, `long`, `Integer`, and `Long` belong to this logical group.

You can retrieve configuration for a specific Java class:

```java
mapper.coercionConfigFor(Integer.class)
    .setCoercion(CoercionInputShape.String, CoercionAction.TryConvert);
```

Or set broader default rules for types without specific configurations:

```java
mapper.coercionConfigDefaults()
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.Fail);
```

Prefer narrow-scoped policies when only one data type has special requirements. Mapper-wide default configurations can affect many different DTOs and modules.

### 2.1. Input shapes

Common `CoercionInputShape` values:

| Shape | JSON example |
|---|---|
| `String` | `"12"`, `"true"`, `"hello"` |
| `Integer` | `12` |
| `Float` | `12.5` |
| `Boolean` | `true`, `false` |
| `Array` | `[1, 2]` |
| `Object` | `{ "id": 1 }` |
| `EmptyString` | `""` |
| `EmptyArray` | `[]` |
| `EmptyObject` | `{}` |
| `Binary` | Binary values supplied by the parser in an appropriate context |

Jackson separates certain empty shapes from general shapes. For example, `EmptyString` differs from `String`; `EmptyArray` differs from `Array`. Therefore, if you want to handle empty strings specifically, configure that exact shape.

### 2.2. CoercionAction actions

| Action | Meaning |
|---|---|
| `Fail` | Throw an error when encountering the configured input shape. |
| `TryConvert` | Allow the deserializer to perform conversions it supports. |
| `AsNull` | Treat the input as a null value. |
| `AsEmpty` | Use the empty value provided by the target type's deserializer. |

`TryConvert` does not mean Jackson can turn every string into every type. For instance, `"12x"` still cannot become a valid integer. This action permits conversions supported by the deserializer; invalid data can still fail.

`AsEmpty` does not have a single fixed value for all types either. The empty value depends on the target type and deserializer. For collections, it may be an empty collection; for other types, empty value definitions may differ. Define the expected outcome explicitly rather than assuming `AsEmpty` always equals `null` or `0`.

## 3. Rejecting Malformed Input with Fail

When input data must adhere to explicit JSON types, `Fail` is the appropriate choice. For example, the API requires `quantity` to be an integer JSON number, rejecting numeric strings or decimal numbers.

```java
ObjectMapper mapper = new ObjectMapper();

mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(CoercionInputShape.String, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.Float, CoercionAction.Fail);
```

With DTO:

```java
public class OrderRequest {
    private Integer quantity;

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }
}
```

Valid input:

```json
{
  "quantity": 12
}
```

Rejected inputs:

```json
{
  "quantity": "12"
}
```

And:

```json
{
  "quantity": 12.7
}
```

This approach fits when data types are an essential part of the API contract. Clients must send proper JSON numbers and cannot rely on Jackson automatically converting strings or rounding/truncating fractional parts.

### 3.1. Rejecting empty strings separately

Empty strings have their own shape. To also reject empty strings for the integer group:

```java
mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.Fail);
```

If whitespace-only strings need to be handled relative to empty strings, configure additionally:

```java
mapper.coercionConfigFor(LogicalType.Integer)
    .setAcceptBlankAsEmpty(false);
```

`setAcceptBlankAsEmpty(false)` instructs Jackson not to treat blank strings as accepted empty forms under that configuration. Exact handling still depends on shape and Jackson version; when the contract is strict, test both `""` and `"   "` against the actual mapper.

### 3.2. Rejecting structured types instead of scalars

If a numeric property must not accept arrays or objects, configure the corresponding shapes:

```java
mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(CoercionInputShape.Array, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.Object, CoercionAction.Fail);
```

This rule clarifies that numeric properties accept only permitted scalar forms. For a public API, rejecting wrong structures makes client errors easier to spot than silent conversion.

## 4. Accepting Conversion with TryConvert

Not every API controls all of its clients. Some legacy systems may send numbers as strings. When wanting to accept that input shape, enable conversion intentionally.

```java
ObjectMapper mapper = new ObjectMapper();

mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(CoercionInputShape.String, CoercionAction.TryConvert);
```

With JSON:

```json
{
  "quantity": "12"
}
```

Jackson can convert the numeric string into the corresponding integral type. However, strings not representing valid numbers still throw an error:

```json
{
  "quantity": "twelve"
}
```

`TryConvert` enables attempting conversion per deserializer logic, without turning invalid input into an arbitrary value.

### 4.1. Allowing only the needed forms

A common policy is accepting integer strings while rejecting floats:

```java
ObjectMapper mapper = new ObjectMapper();

mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(CoercionInputShape.String, CoercionAction.TryConvert)
    .setCoercion(CoercionInputShape.Float, CoercionAction.Fail);
```

Expected results:

| Input JSON | Result |
|---|---|
| `12` | Accepted as an integer |
| `"12"` | Attempted conversion to an integer |
| `12.5` | Rejected |
| `"twelve"` | Rejected because it cannot convert |

This policy preserves compatibility with clients sending numeric strings while preventing fractional truncation.

### 4.2. Configuring by LogicalType or specific class

`LogicalType` is suitable when multiple Java types share the same policy. For example, rules for the integer group can apply to `int`, `long`, `Integer`, and `Long` properties.

If a specific class needs an exception, configure by class:

```java
mapper.coercionConfigFor(Quantity.class)
    .setCoercion(CoercionInputShape.String, CoercionAction.TryConvert);
```

This example illustrates targeting the Java type `Quantity`. Use the exact target type that Jackson deserializes. If `Quantity` is a value object with a custom deserializer, conversion also depends on whether that deserializer supports corresponding coercion.

### 4.3. Being cautious with broad configurations

Do not enable broad conversion across all types just to fix one specific case. For example, if one endpoint only needs to receive `quantity` as a numeric string from a legacy client, scope the policy to the appropriate logical type or class. A change in defaults can affect numerous DTOs, enums, date/time types, or other scalars.

## 5. Normalizing Input to Null with AsNull

In some APIs, an empty string means "no value provided". You can instruct Jackson to treat `EmptyString` as null for the appropriate target type group.

```java
ObjectMapper mapper = new ObjectMapper();

mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.AsNull);
```

DTOs should use wrapper types if null states need to be stored:

```java
public class SearchRequest {
    private Integer pageSize;

    public Integer getPageSize() {
        return pageSize;
    }

    public void setPageSize(Integer pageSize) {
        this.pageSize = pageSize;
    }
}
```

With JSON:

```json
{
  "pageSize": ""
}
```

Jackson treats the empty string as null according to the configured policy. The application can check for null and apply a business default at the service or validation layer.

### 5.1. Distinguishing AsNull from Nulls.SKIP

`AsNull` is a coercion action: it converts an input shape such as an empty string into a null value during deserialization.

`Nulls.SKIP` is a null-handling policy when assigning to a property. For example:

```java
public class SearchRequest {
    private Integer pageSize = 20;

    @JsonSetter(nulls = Nulls.SKIP)
    public void setPageSize(Integer pageSize) {
        this.pageSize = pageSize;
    }

    public Integer getPageSize() {
        return pageSize;
    }
}
```

If the mapper turns `""` into null and the setter uses `Nulls.SKIP`, assigning null can be skipped, retaining the existing value `20`. Without a skip policy, null can be assigned to the wrapper field.

These two mechanisms address two separate steps:

1. Coercion decides how to interpret the input shape.
2. Null handling decides how to handle a null value once recognized.

Do not view `AsNull` and `Nulls.SKIP` as interchangeable syntaxes.

### 5.2. Null with primitive types

Primitive types like `int` and `boolean` cannot hold null. If coercion returns null for a primitive, Jackson may apply default values per configuration or throw an error if `DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES` is enabled.

For example:

```java
mapper.enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES);
```

If business logic needs to distinguish "no value" from `0` or `false`, use wrapper types `Integer` or `Boolean` in the input DTO. Then validate and convert to the required primitive/domain type in the business processing layer.

## 6. Normalizing Input to an Empty Value with AsEmpty

`AsEmpty` tells Jackson to use the empty value provided by the target type's deserializer. Exact behavior depends on the type.

For collections, an empty array can be treated as an empty collection:

```java
mapper.coercionConfigFor(LogicalType.Collection)
    .setCoercion(CoercionInputShape.EmptyArray, CoercionAction.AsEmpty);
```

However, collection deserializers normally already have their own rules for empty arrays. Verify actual need before adding this configuration. A clearer example is handling an empty shape for a type with a meaningful empty value:

```java
mapper.coercionConfigFor(LogicalType.POJO)
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.AsEmpty);
```

For POJOs, the empty value is determined by the deserializer and may differ across types. Do not assume every POJO can be created from an empty string; if no suitable empty value exists, conversion may not behave as desired.

### 6.1. AsEmpty is not synonymous with creating a business-default object

`AsEmpty` is not a general mechanism for invoking a default constructor and populating arbitrary business defaults. It asks the deserializer to provide an empty value. For custom types, the empty value may need to be defined in a custom deserializer.

If the application needs specific defaults such as `pageSize = 20`, `status = "NEW"`, or an object with invariants, implement them in constructors, setters, creators, or the mapping/service layer. Do not rely on `AsEmpty` to replace domain initialization logic.

## 7. Configuring Empty Strings and Whitespace-Only Strings

Jackson distinguishes normal strings, empty strings, and whitespace-only strings via the blank-string acceptance setting. This can be configured as:

```java
mapper.coercionConfigFor(LogicalType.Integer)
    .setAcceptBlankAsEmpty(true)
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.AsNull);
```

When `setAcceptBlankAsEmpty(true)` is enabled, whitespace-only strings can be treated as empty strings for related coercion rules. Combined with `AsNull`, the application can normalize both `""` and blank strings to null for the integer group.

To distinguish:

- `""` converts to null.
- `"   "` is rejected.
- `"12"` converts to an integer.

configure `EmptyString` as `AsNull`, `String` as `TryConvert`, and set `setAcceptBlankAsEmpty(false)`. Verify behavior with the application's Jackson version, as blank-string classification is a detail that must be tested alongside coercion config.

For example:

```java
ObjectMapper mapper = new ObjectMapper();
MutableCoercionConfig integerCoercion = mapper.coercionConfigFor(LogicalType.Integer);

integerCoercion
    .setAcceptBlankAsEmpty(false)
    .setCoercion(CoercionInputShape.String, CoercionAction.TryConvert)
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.AsNull);
```

For inputs with strict requirements, test `""`, `" "`, `"12"`, and `"twelve"` individually rather than assuming all strings take the same path.

## 8. Distinguishing Coercion from Other DeserializationFeatures

Jackson has historical features to control specific conversion cases. They can still be useful, but should not be confused with input-shape coercion mechanisms.

| Feature | Related case |
|---|---|
| `ACCEPT_FLOAT_AS_INT` | Permits or rejects converting JSON floats to integer types. |
| `ACCEPT_SINGLE_VALUE_AS_ARRAY` | Permits reading a scalar as a one-element collection. |
| `UNWRAP_SINGLE_VALUE_ARRAYS` | Permits reading a one-element array into a scalar type. |
| `ACCEPT_EMPTY_STRING_AS_NULL_OBJECT` | Controls certain cases turning empty strings into null for object types. |
| `ACCEPT_EMPTY_ARRAY_AS_NULL_OBJECT` | Controls certain cases turning empty arrays into null for object types. |
| `FAIL_ON_NULL_FOR_PRIMITIVES` | Rejects assigning JSON null to primitive types. |

For example, if the API wants to accept scalar `7` as list `[7]`, that is a collection-structure feature:

```java
mapper.enable(DeserializationFeature.ACCEPT_SINGLE_VALUE_AS_ARRAY);
```

If a one-element array should be read as a scalar, that is the reverse direction:

```java
mapper.enable(DeserializationFeature.UNWRAP_SINGLE_VALUE_ARRAYS);
```

These two features control wrapping/unwrapping array structures. They are not the same as converting strings to numbers or empty strings to null. For applications using Jackson versions with `CoercionConfig`, prefer explicit coercion configuration for the shapes requiring control while checking whether legacy features also affect the same scenario.

### 8.1. ALLOW_COERCION_OF_SCALARS

`MapperFeature.ALLOW_COERCION_OF_SCALARS` is a broad switch governing coercion between scalar types. Disabling this feature restricts certain scalar conversions, though less granularly than choosing individual input shapes and actions.

```java
mapper.disable(MapperFeature.ALLOW_COERCION_OF_SCALARS);
```

When needing specific policies such as "allow numeric strings but reject floats for Integer", `CoercionConfig` expresses intent more clearly. If an application uses this broad feature, check how it interacts with specific rules in the current Jackson version.

## 9. Configuring by Scope: Defaults, LogicalType, and Java Class

Jackson allows setting coercion policies at multiple scopes.

### 9.1. Defaults for the mapper

`coercionConfigDefaults()` returns the default configuration used as fallback:

```java
mapper.coercionConfigDefaults()
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.Fail);
```

This policy can affect many target types. Only set it at defaults if it truly represents an application-wide rule.

### 9.2. LogicalType for type groups

`coercionConfigFor(LogicalType)` sets rules for a logical type group:

```java
mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(CoercionInputShape.String, CoercionAction.Fail);
```

This is useful when all integers in the application need the same policy. Groups like `Float`, `Boolean`, `Textual`, `DateTime`, `POJO`, `Collection`, and `Map` help limit impact by data category.

### 9.3. Specific Java class

`coercionConfigFor(Class<?>)` is used when one Java type requires a special exception:

```java
mapper.coercionConfigFor(ExternalId.class)
    .setCoercion(CoercionInputShape.String, CoercionAction.TryConvert);
```

This is useful when two types share a logical type yet have different input contracts. Configure the exact target class Jackson processes; if the type has a custom deserializer, verify that the deserializer supports the desired policy.

### 9.4. Separate reader/mapper configuration for a processing flow

Coercion config belongs to mapper configuration, so if independent flows need different policies, consider separate mappers configured upfront and reused. `ObjectReader` can alter many `DeserializationFeature` flags, but not every coercion configuration API has a direct variant on the reader.

Do not mutate coercion config on a singleton mapper per request. If two endpoints have different input contracts, use two pre-configured mappers or isolate normalization/validation in a request mapper layer to avoid mutating shared configuration state.

## 10. Combined Example: Policies for an Order Import Request

Suppose an API receives requests with these rules:

- `quantity` must be a JSON integer; reject numeric strings or decimals.
- `pageSize` may accept numeric strings from legacy clients.
- Empty strings for `pageSize` are normalized to null.
- Non-numeric strings are still rejected.

DTO:

```java
public class OrderImportRequest {
    private Integer quantity;
    private Integer pageSize;

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }

    public Integer getPageSize() {
        return pageSize;
    }

    public void setPageSize(Integer pageSize) {
        this.pageSize = pageSize;
    }
}
```

To express different policies per property, split DTO fields into distinct subtypes/wrapper types or use custom deserializers/property-level deserialization configuration. `CoercionConfig` targets logical types or classes rather than attaching rules directly to ordinary field names.

If two fields use distinct wrapper types, e.g., `StrictQuantity` and `LegacyPageSize`, policies can be configured by class:

```java
mapper.coercionConfigFor(StrictQuantity.class)
    .setCoercion(CoercionInputShape.String, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.Float, CoercionAction.Fail);

mapper.coercionConfigFor(LegacyPageSize.class)
    .setCoercion(CoercionInputShape.String, CoercionAction.TryConvert)
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.AsNull)
    .setAcceptBlankAsEmpty(false);
```

In practice, these wrappers need appropriate deserializers or creators to receive their values. If creating dedicated types is undesirable, use custom deserializers or split request DTOs per endpoint contract.

The key point is not to assume `CoercionConfig` can select properties by field name. Rules target logical types or target Java classes. If two fields of the same type need different rules, choose a property-level mechanism like a custom deserializer or separate DTO design.

## 11. Verifying Coercion Policies with Small Examples

When configuring coercion, test every input shape and confirm both outputs and errors. Example:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(CoercionInputShape.String, CoercionAction.TryConvert)
    .setCoercion(CoercionInputShape.Float, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.AsNull);

Integer first = mapper.readValue("\"12\"", Integer.class);
Integer second = mapper.readValue("\"\"", Integer.class);
System.out.println(first);  // 12
System.out.println(second); // null
```

Cases to test:

| Input | What to verify |
|---|---|
| `12` | Valid integer is preserved. |
| `"12"` | Numeric string converts if rule is `TryConvert`. |
| `12.5` | Rejected if float-to-integer is set to `Fail`. |
| `"12.5"` | Do not assume equivalence to JSON float; verify conversion from string. |
| `""` | Handled per `EmptyString` rule. |
| `"   "` | Confirm `setAcceptBlankAsEmpty` takes effect as intended. |
| `"abc"` | Rejected because it cannot convert to an integer. |
| `null` | Verify null handling and target type. |
| `[]` | Verify array policy if endpoint may receive malformed structures. |

When verifying errors, catch `JsonProcessingException` or the appropriate exception at the call site to inspect path/property details. Do not turn every coercion error into null if doing so loses visibility into invalid data.

## 12. Input Policy Design Principles

- Choose `Fail` for fields where JSON type is a strict part of the contract.
- Choose `TryConvert` when compatibility with legacy data sources is needed and conversion has clear semantics.
- Choose `AsNull` when a specific input shape is defined as providing no value.
- Choose `AsEmpty` when the target type's empty value is meaningful and well-defined.
- Distinguish `String` from `EmptyString`, and test whitespace strings separately.
- Use `LogicalType` for group policies, class-level for type-specific exceptions, and defaults for general fallbacks.
- Do not assume coercion policies are selected by property name; if two properties of the same type need different rules, use a custom deserializer or separate DTOs.
- Distinguish coercion from `@JsonSetter(nulls = ...)` and array/scalar handling features.
- Configure mappers before sharing and reusing them; never mutate coercion config per request on a singleton mapper.
- Test valid inputs, mistyped inputs, empty inputs, nulls, and boundary values against the application's actual mapper.

## Conclusion

Coercion configuration clearly defines whether Jackson must reject, convert, or normalize an input JSON shape. `CoercionInputShape` describes the received data, while `CoercionAction` selects `Fail`, `TryConvert`, `AsNull`, or `AsEmpty`. Use `LogicalType` for general rules across a type group, class-level configuration for exceptions, and defaults for fallback. When designing an API contract, permit conversions intentionally, reject data carrying a risk of information loss, and convert inputs to null/empty only when business semantics are unambiguous.
