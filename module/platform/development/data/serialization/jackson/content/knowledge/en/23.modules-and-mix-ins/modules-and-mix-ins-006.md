# Applying Annotations to Unmodifiable Classes Using Mix-ins

In many projects, the Java types to serialize/deserialize are not owned by the application. They may come from a third-party library, SDK, generated code, legacy module, or an unmodifiable dependency. Nevertheless, the API still needs to rename JSON properties, omit sensitive fields, specify a constructor creator, choose a serializer/deserializer, or add polymorphic metadata.

Jackson Mix-ins allow attaching Jackson annotations to a target type without modifying that type's source code. The application creates an abstract class or interface containing only annotations, then registers it as a mix-in for the type to configure. When Jackson introspects the target, metadata from the mix-in is treated as metadata attached to the corresponding target.

Mix-ins do not create runtime subclasses, do not alter library bytecode, and do not add Java behavior. They only change how Jackson sees annotations during data binding. Therefore, mix-ins are very useful when you need to control JSON mapping of an external class while keeping the dependency source intact.

Examples use Jackson 2.x with the `com.fasterxml.jackson` package. Register mix-ins on the exact `ObjectMapper` the application actually uses for the corresponding HTTP, file, message, or integration path.

## 1. When Are Mix-ins Needed?

Suppose an external library provides the class:

```java
package vendor.sdk;

public class VendorAccount {
    private String userName;
    private String accessToken;

    public VendorAccount() {
    }

    public String getUserName() {
        return userName;
    }

    public void setUserName(String userName) {
        this.userName = userName;
    }

    public String getAccessToken() {
        return accessToken;
    }

    public void setAccessToken(String accessToken) {
        this.accessToken = accessToken;
    }
}
```

The application needs the following JSON changes:

- The `userName` property must appear in JSON under the name `user_name`.
- `accessToken` is allowed to be accepted from an integration payload, but must not be written back in JSON output.
- The source of `VendorAccount` cannot be modified.

You do not need to fork the library or create a subclass just to add annotations. You can create a mix-in:

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

@JsonIgnoreProperties(value = "accessToken", allowSetters = true)
abstract class VendorAccountMixin {
    @JsonProperty("user_name")
    abstract String getUserName();

    @JsonProperty("user_name")
    abstract void setUserName(String userName);
}
```

Register the mix-in:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.addMixIn(VendorAccount.class, VendorAccountMixin.class);
```

From that point on, Jackson uses annotations on `VendorAccountMixin` when processing `VendorAccount` through this mapper. The original `VendorAccount` class remains unchanged.

## 2. How Do Mix-ins Work?

A mix-in is an additional source of annotations for a target type. You can visualize it as:

```text
Original type from library
VendorAccount
  - getUserName()
  - setUserName(...)
  - getAccessToken()
  - setAccessToken(...)
          |
          | Jackson merges metadata
          v
Application-defined mix-in
VendorAccountMixin
  - @JsonProperty("user_name")
  - @JsonIgnoreProperties(...)
          |
          v
ObjectMapper introspects target
          |
          v
JSON mapping based on merged annotations
```

The mix-in is not an object serialized in place of the target. Jackson still constructs or reads `VendorAccount`; the mix-in merely supplies the corresponding annotations.

A mix-in can declare:

- Class-level annotations, such as `@JsonIgnoreProperties`, `@JsonInclude`, `@JsonNaming`, `@JsonTypeInfo`.
- Annotations on getters/setters whose names and signatures match members of the target.
- Annotations on corresponding fields if field access needs to be controlled.
- Annotations on constructors whose signatures match constructors of the target.
- Annotations for serializers, deserializers, creators, identity, or property formats.

Mix-ins are usually abstract classes or interfaces. Methods declared in a mix-in can be abstract because they are only used to match metadata; no getter/setter logic needs to be implemented.

## 3. Registering Mix-ins Using `ObjectMapper.addMixIn()`

Basic API:

```java
mapper.addMixIn(TargetType.class, MixInType.class);
```

Where:

- `TargetType` is the actual type Jackson will serialize/deserialize.
- `MixInType` is the class/interface created by the application to carry annotations.

Example:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.addMixIn(VendorAccount.class, VendorAccountMixin.class);

String json = mapper.writeValueAsString(account);
```

`addMixIn()` registers the mapping on the mapper. You must use the registered mapper for both serialization and deserialization. If controllers or the framework use a different mapper, configuring a mix-in on a local mapper inside a service will not automatically affect HTTP responses.

### 3.1. Registering via `JsonMapper.builder()`

In Jackson 2.x with `JsonMapper`, you can declare mix-ins during mapper construction:

```java
JsonMapper mapper = JsonMapper.builder()
        .addMixIn(VendorAccount.class, VendorAccountMixin.class)
        .build();
```

The builder approach makes clear that configuration is finalized before the mapper is put into use. In applications using a framework-managed `ObjectMapper`, use the framework's configuration point instead of creating a new mapper unused by the framework.

### 3.2. One Mix-in Can Apply to Multiple Targets

If multiple external classes share the same property conventions and compatible accessors, the same mix-in can be registered for each target:

```java
mapper.addMixIn(VendorAccount.class, AccountNamingMixin.class);
mapper.addMixIn(PartnerAccount.class, AccountNamingMixin.class);
```

The condition is that members declared by the mix-in must match the corresponding members of each target. If structures differ, create separate mix-ins for each type to prevent annotations from being ignored or applied to the wrong properties.

## 4. Renaming Properties Using Annotations in a Mix-in

Suppose an external class has `getUserName()` and `setUserName(String)`, while the JSON contract requires `user_name`:

```java
abstract class VendorAccountMixin {
    @JsonProperty("user_name")
    abstract String getUserName();

    @JsonProperty("user_name")
    abstract void setUserName(String userName);
}
```

After registration, serialization produces:

```json
{
  "user_name": "an"
}
```

Deserialization can also accept `user_name`:

```java
VendorAccount account = mapper.readValue(
        "{\"user_name\":\"an\"}",
        VendorAccount.class
);
```

Jackson still invokes the real accessors on `VendorAccount`. The abstract methods in the mix-in only provide metadata so Jackson links them to the corresponding property.

### 4.1. Matching Names and Signatures

Method names in the mix-in must correspond to the target's accessors. For getters, match the name and return type; for setters, match the name and parameter type. If the target renames a method or changes types, the mix-in may no longer take effect as expected.

For example, if the target has:

```java
public String getDisplayName() { ... }
public void setDisplayName(String value) { ... }
```

then the mix-in should declare `getDisplayName()` and `setDisplayName(String)`, not an arbitrary method name like `displayName()`.

No method body implementation is needed. Do not call mix-in methods directly in application code.

### 4.2. Annotations on Fields

If the target is detected by Jackson via fields rather than getters/setters, the mix-in can declare fields with the same names to supply annotations:

```java
abstract class VendorConfigMixin {
    @JsonProperty("retry_count")
    Integer retryCount;
}
```

Jackson matches field metadata by field name. However, using accessor methods is usually easier to read and less dependent on visibility if the target has public getters/setters. Check the mapper's actual visibility rules.

## 5. Hiding Sensitive Properties with Mix-ins

You can use `@JsonIgnore` on the corresponding getter:

```java
abstract class VendorAccountMixin {
    @JsonIgnore
    abstract String getAccessToken();
}
```

When serializing `VendorAccount`, the `accessToken` property does not appear. If separate control is needed for read and write directions, use `@JsonProperty(access = ...)` or `@JsonIgnoreProperties` with `allowGetters`/`allowSetters`.

### 5.1. Hide Only on Serialization, Still Accept on Input

The earlier example used:

```java
@JsonIgnoreProperties(value = "accessToken", allowSetters = true)
abstract class VendorAccountMixin {
}
```

This means Jackson skips `accessToken` when writing the object to JSON while still allowing the setter to receive a value during deserialization. This fits certain integration request types, though you should consider whether tokens ought to be accepted directly into shared types.

Another option is setting access direction on the property:

```java
abstract class VendorAccountMixin {
    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    abstract String getAccessToken();
}
```

`WRITE_ONLY` allows receiving a value from JSON into the object without serializing the property back out. `READ_ONLY` is the reverse: the value can be output from the object, while client-sent values are ignored.

### 5.2. Hiding Completely in Both Directions

If a property must not pass through JSON in either direction:

```java
abstract class VendorAccountMixin {
    @JsonIgnore
    abstract String getPrivateKey();
}
```

Remember that this annotation only governs Jackson mapping through mappers that have the mix-in registered. It does not remove the field from the object, does not prevent Java code from accessing the value, does not mask `toString()`, and does not protect logs or databases.

## 6. Adding Class-Level Annotations

A mix-in does not need to declare methods if the goal is adding annotations for the entire type:

```java
@JsonIgnoreProperties({"internalNote", "debugToken"})
@JsonInclude(JsonInclude.Include.NON_NULL)
abstract class VendorAccountMixin {
}
```

Registration:

```java
mapper.addMixIn(VendorAccount.class, VendorAccountMixin.class);
```

The annotations are applied as metadata on the target class:

- `@JsonIgnoreProperties` skips the listed properties.
- `@JsonInclude(NON_NULL)` omits properties with null values from output per inclusion rules.

`NON_NULL` is not a security mechanism. A sensitive property with a non-null value will still be serialized without a dedicated exclusion policy.

Other class-level annotations can be applied similarly, such as `@JsonNaming`, `@JsonTypeInfo`, `@JsonSubTypes`, `@JsonIdentityInfo`, or `@JsonFilter`.

## 7. Adding `@JsonCreator` to External Immutable Classes

Some external types only have parameterized constructors and lack a no-argument constructor or setters. If Jackson cannot infer how to construct the object from JSON, a mix-in can provide `@JsonCreator` and `@JsonProperty` metadata for an existing constructor.

Target:

```java
package vendor.geometry;

public final class ExternalPoint {
    private final int x;
    private final int y;

    public ExternalPoint(int x, int y) {
        this.x = x;
        this.y = y;
    }

    public int getX() {
        return x;
    }

    public int getY() {
        return y;
    }
}
```

Mix-in:

```java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonProperty;

abstract class ExternalPointMixin {
    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    ExternalPointMixin(
            @JsonProperty("x") int x,
            @JsonProperty("y") int y) {
    }
}
```

Registration:

```java
mapper.addMixIn(ExternalPoint.class, ExternalPointMixin.class);
```

Jackson uses the creator metadata from the mix-in to invoke the real constructor of `ExternalPoint`. The constructor declared in the mix-in must match the target constructor in parameter count and types; the mix-in does not supply an alternative runtime constructor.

### 7.1. Why Constructor Signatures Must Match

Jackson must pair the creator annotation with the actual constructor. If the target has constructor `(int x, int y)` while the mix-in declares `(long x, long y)`, the signatures do not match. When the library changes a constructor, an outdated mix-in may stop applying.

With multiple constructors, specify clearly which constructor is the creator. If there is a static factory method instead of a constructor, check whether the corresponding annotation can be attached to the method given the target's structure and Jackson version.

### 7.2. Using Mix-ins for Constructors Without Parameter Names

Even if the library was compiled without storing parameter names, `@JsonProperty` on mix-in parameters still supplies explicit JSON names to Jackson. This avoids depending on the `-parameters` compiler flag or the library's parameter name metadata.

## 8. Attaching Custom Serializers/Deserializers to External Types

Mix-ins can also attach `@JsonSerialize` and `@JsonDeserialize` to classes the application cannot modify.

For example, an SDK provides `VendorMoney`, while the API needs money formatted as a string with currency:

```java
import com.fasterxml.jackson.databind.annotation.JsonSerialize;
import com.fasterxml.jackson.databind.annotation.JsonDeserialize;

@JsonSerialize(using = VendorMoneySerializer.class)
@JsonDeserialize(using = VendorMoneyDeserializer.class)
abstract class VendorMoneyMixin {
}
```

Registration:

```java
mapper.addMixIn(VendorMoney.class, VendorMoneyMixin.class);
```

The serializer/deserializer are real classes provided by the application. The mix-in merely links them to the target type. Jackson still invokes the specified serializer/deserializer when processing `VendorMoney`.

### 8.1. Applying a Custom Deserializer to a Specific Property

If only a single property on the target requires special formatting, declare a method matching the accessor:

```java
abstract class VendorEventMixin {
    @JsonDeserialize(using = LegacyTimestampDeserializer.class)
    abstract Instant getOccurredAt();
}
```

When Jackson reads the corresponding property, it uses the custom deserializer. There is no need to modify `VendorEvent`.

### 8.2. Serializers for Collection Content or Map Keys

`@JsonSerialize` and `@JsonDeserialize` provide attributes such as `contentUsing` and `keyUsing` to configure container elements or map keys. They can be placed on accessors in a mix-in if the target has matching properties.

Example:

```java
abstract class VendorReportMixin {
    @JsonDeserialize(contentUsing = LegacyCodeDeserializer.class)
    abstract List<LegacyCode> getCodes();
}
```

Here, the custom deserializer is applied to each element of `codes`, without replacing the deserializer for the entire `List`.

## 9. Adding Polymorphic Metadata to External Base Classes/Interfaces

If a third-party interface has multiple implementations and JSON needs a discriminator, a mix-in can add `@JsonTypeInfo` along with `@JsonSubTypes`:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = VendorCardEvent.class, name = "card"),
        @JsonSubTypes.Type(value = VendorBankEvent.class, name = "bank")
})
abstract class VendorPaymentEventMixin {
}
```

Register the mix-in for the base type:

```java
mapper.addMixIn(VendorPaymentEvent.class, VendorPaymentEventMixin.class);
```

The JSON can contain:

```json
{
  "kind": "card",
  "last4": "4242"
}
```

Mix-ins allow adding type metadata without modifying the source interface. Subtype lists must still be strictly controlled; do not use arbitrary class names as type IDs from untrusted JSON.

## 10. Adding Object Identity or Filters Using Mix-ins

Graph and output-related annotations can also be attached through mix-ins.

Object identity:

```java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id"
)
abstract class ExternalNodeMixin {
}
```

Filter:

```java
@JsonFilter("externalOutput")
abstract class ExternalReportMixin {
}
```

After registration, the mapper can apply `ObjectIdResolver`/object identity or `FilterProvider` to the corresponding target. Mix-ins only add annotations; resolver configuration, filter providers, and authorization policies must still be supplied at the mapper or application layer.

## 11. Mix-ins Do Not Add New Properties or Behavior

An important limitation: a mix-in is not a subclass and does not extend the target model.

For example, if the target has no `displayLabel` property, declaring this method in a mix-in:

```java
abstract class VendorAccountMixin {
    @JsonProperty("display_label")
    abstract String getDisplayLabel();
}
```

does not create `getDisplayLabel()` on `VendorAccount`. Jackson has no implementation to invoke. To add derived data or a new property, use a DTO/wrapper, custom serializer, or model adapter with actual logic.

Mix-ins can alter metadata of existing properties, but cannot:

- Add real fields to the target.
- Supply runtime getters/setters to the target.
- Change executing constructors or methods.
- Change the actual class instantiated.
- Add conversion logic outside specified serializers/deserializers.

If you need to add a field that does not exist on the target, create a separate DTO or a custom serializer to write that field from available data.

## 12. A Mix-in Must Match the Right Target Type

Registering:

```java
mapper.addMixIn(VendorAccount.class, VendorAccountMixin.class);
```

only sets metadata for the specified target. If the application serializes another subclass, check annotation inheritance rules and register a mix-in for the subtype if that subtype has its own structure or policy.

Example:

```java
mapper.addMixIn(VendorAccount.class, VendorAccountMixin.class);
mapper.addMixIn(SpecialVendorAccount.class, SpecialVendorAccountMixin.class);
```

Do not assume a base class mix-in will accurately describe all specific properties of every subclass. For polymorphic hierarchies, test each concrete subtype and actual JSON output.

## 13. How Are Annotations from the Target and Mix-in Merged?

Mix-ins are designed to supplement or override target annotations during Jackson introspection. If the same annotation is declared on both the target and the mix-in, the annotation from the mix-in is generally treated as the preferred configuration source for the corresponding target. However, the final result also depends on annotation type, member location, property merging rules, and Jackson version.

For example, if the target already has:

```java
@JsonProperty("userName")
public String getUserName() { ... }
```

The mix-in can specify:

```java
abstract class VendorAccountMixin {
    @JsonProperty("user_name")
    abstract String getUserName();
}
```

The expected result is that the property uses the name `user_name` per the mix-in configuration. Confirm this with tests on the actual mapper, especially when the target has multiple annotations or accessors participating in one logical property.

Do not place conflicting annotations across fields, getters, setters, and constructors and rely on an implicit precedence rule. Keep mix-ins simple, declare only the metadata needing change, and test the output.

## 14. One Target with Multiple Different JSON Policies

`ObjectMapper` maintains one mix-in mapping per target type in its configuration. Calling `addMixIn()` multiple times for the same target with different mix-ins can replace the earlier local mapping with the later one.

Do not use a single mapper and swap mix-ins per request to change output policy. Mappers can be cached and shared across multiple threads; changing configuration after use begins can produce unpredictable behavior.

If the same target needs two different JSON contracts, consider:

- Creating two separately configured `ObjectMapper` instances and using them at isolated integration boundaries.
- Using separate DTOs for each output format.
- Using JSON Views or property filters if the difference is solely the field set and can be safely controlled via `ObjectWriter`.

Example with two mappers:

```java
ObjectMapper publicMapper = new ObjectMapper();
publicMapper.addMixIn(VendorAccount.class, PublicVendorAccountMixin.class);

ObjectMapper partnerMapper = new ObjectMapper();
partnerMapper.addMixIn(VendorAccount.class, PartnerVendorAccountMixin.class);
```

Each mapper has an independent policy. Do not swap mix-ins back and forth on a mapper actively serving requests.

## 15. Combining Mix-ins with `SimpleModule`

Mix-ins and modules serve two complementary parts of configuration:

- Mix-ins supply annotation metadata for target types.
- `SimpleModule` registers serializers, deserializers, key serializers, key deserializers, subtypes, or other Databind components.

Example:

```java
SimpleModule module = new SimpleModule("vendor-json");
module.addSerializer(VendorMoney.class, new VendorMoneySerializer());
module.addDeserializer(VendorMoney.class, new VendorMoneyDeserializer());

ObjectMapper mapper = new ObjectMapper();
mapper.addMixIn(VendorAccount.class, VendorAccountMixin.class);
mapper.registerModule(module);
```

Configuration can be consolidated into a mapper creation method so all integrations use the same rules:

```java
public ObjectMapper createVendorMapper() {
    ObjectMapper mapper = new ObjectMapper();
    mapper.addMixIn(VendorAccount.class, VendorAccountMixin.class);
    mapper.addMixIn(ExternalPoint.class, ExternalPointMixin.class);
    mapper.registerModule(new VendorJsonModule());
    return mapper;
}
```

Finalize all configuration before sharing the mapper. If a framework manages the mapper, register mix-ins and modules in the framework's builder/configuration.

## 16. Integrating with Spring or a Framework-Managed ObjectMapper

In Spring applications, Jackson is usually configured by the framework and that mapper is used in HTTP message converters. If you construct a separate `new ObjectMapper()` inside a service, mix-ins only apply to that private mapper.

You can register mix-ins in `Jackson2ObjectMapperBuilder` configuration:

```java
@Configuration
public class JacksonConfiguration {
    @Bean
    public Jackson2ObjectMapperBuilderCustomizer vendorMixIns() {
        return builder -> {
            builder.mixIn(VendorAccount.class, VendorAccountMixin.class);
            builder.mixIn(ExternalPoint.class, ExternalPointMixin.class);
        };
    }
}
```

Exact class names and configuration styles depend on the Spring Boot/Spring Framework version. In some versions, configuration can be done via a `Jackson2ObjectMapperBuilder` bean, a customizer, or directly on the `ObjectMapper` bean. What matters is registering on the mapper used by HTTP converters.

After configuring, test the actual endpoint or message converter rather than testing only a manually created mapper in a unit test. If the application has multiple mappers/qualifiers, document clearly which mapper serves the public API and which serves partners.

## 17. Package Organization and Naming Mix-ins

Mix-ins should live in the application's JSON configuration package, not inside an external dependency's package. For example:

```text
com.example.integration.vendor
  ├── VendorClient.java
  ├── VendorAccountMapper.java
  └── jackson
      ├── VendorAccountMixin.java
      ├── ExternalPointMixin.java
      └── VendorJsonModule.java
```

Mix-in names should indicate the target or purpose, such as `VendorAccountMixin`, `ExternalPointMixin`, `PublicVendorEventMixin`. If there are multiple contracts for the same target, names should clearly distinguish `Public...Mixin` and `Partner...Mixin`.

Placing mix-ins near integration configuration helps reviewers see the target, annotations, and registering mapper in the same area of code. Avoid scattering `addMixIn()` calls across unrelated services.

## 18. Testing Mix-ins with Realistic JSON

For the `VendorAccountMixin` example, verify both the write and read directions.

```java
class VendorAccountJsonTest {
    private final ObjectMapper mapper = new ObjectMapper()
            .addMixIn(VendorAccount.class, VendorAccountMixin.class);

    @Test
    void renamesUserNameAndHidesTokenOnSerialization() throws Exception {
        VendorAccount account = new VendorAccount();
        account.setUserName("an");
        account.setAccessToken("secret-value");

        String json = mapper.writeValueAsString(account);
        JsonNode node = mapper.readTree(json);

        assertEquals("an", node.path("user_name").asText());
        assertFalse(node.has("userName"));
        assertFalse(node.has("accessToken"));
        assertFalse(json.contains("secret-value"));
    }

    @Test
    void acceptsTokenOnInputWhenAllowSettersIsEnabled() throws Exception {
        String json = """
                {
                  "user_name": "an",
                  "accessToken": "incoming-secret"
                }
                """;

        VendorAccount account = mapper.readValue(json, VendorAccount.class);

        assertEquals("an", account.getUserName());
        assertEquals("incoming-secret", account.getAccessToken());
    }
}
```

This example assumes `VendorAccountMixin` uses `@JsonIgnoreProperties(value = "accessToken", allowSetters = true)` as in section 1. If policy requires completely rejecting incoming tokens, remove `allowSetters` or use an appropriate request DTO and update the test.

### 18.1. Testing Constructor Creators

For immutable types, verify JSON can instantiate the target properly:

```java
ExternalPoint point = mapper.readValue(
        "{\"x\":10,\"y\":20}",
        ExternalPoint.class
);

assertEquals(10, point.getX());
assertEquals(20, point.getY());
```

Also verify serialization to ensure property names still conform to the contract. If the target changes its constructor, this test will catch that the mix-in no longer matches.

### 18.2. Testing the Application's Real Mapper

If the application has a mapper managed by Spring or another framework, test the actual bean configuration or endpoint integration. Testing a standalone `new ObjectMapper()` does not prove the framework uses the same mix-in.

## 19. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Annotations in mix-in have no effect | Mix-in not registered, or a different mapper is used | Register on the mapper actually performing data binding |
| Property is not renamed | Mix-in method does not match target getter/setter | Match name, return type, and parameter types |
| Constructor creator is not recognized | Mix-in signature does not match target constructor | Match parameter count/order/types and add `@JsonCreator`/`@JsonProperty` |
| Mix-in creates a nonexistent field | Mistaking mix-in for a subclass | Use a DTO or custom serializer to add new data |
| Secrets still appear in logs | Mix-in only governs that Jackson mapper | Establish a separate logging policy and avoid logging sensitive objects |
| A subtype does not receive expected annotations | Mix-in registered only on base type or another target | Check concrete types and register suitable mix-ins |
| Two policies overwrite each other | Multiple `addMixIn()` calls for the same target on the same mapper | Consolidate annotations or use separate mappers |
| Tests pass but real API fails | Tests use a manually created mapper, framework uses another | Test the actual mapper bean/message converter |
| Target and mix-in annotations conflict | Metadata merged by introspection rules | Maintain a single clear config source and inspect JSON output |
| Mix-in does not alter method behavior | Mix-ins only add annotations, not implementations | Write a serializer/deserializer or adapter with actual logic |

## 20. When to Use Mix-ins, DTOs, or Custom Serializers?

| Need | Suitable Approach |
|---|---|
| Adding `@JsonProperty`, `@JsonIgnore`, `@JsonFormat` to external classes | Mix-in |
| Adding `@JsonCreator` to an existing constructor | Mix-in matching constructor |
| Adding `@JsonTypeInfo`/`@JsonSubTypes` to an external interface | Mix-in or subtype registration in a module |
| Selecting a serializer/deserializer for an entire external type | Mix-in with `@JsonSerialize`/`@JsonDeserialize` or module registration |
| Changing only public/admin field lists | Separate DTO, JSON View, or property filter |
| Adding computed fields absent from target | DTO or custom serializer |
| Complex JSON structural transformation | Custom serializer/deserializer or adapter |
| Two systems requiring completely different contracts | Separate DTOs/mappers per integration |

Mix-ins fit best when the existing object structure is already sufficient and the application only needs to change how Jackson interprets annotations. When data transformation or additional logic is required, choose a real adapter class with behavior.

## 21. Implementation Checklist

Before introducing a mix-in into an application, confirm:

1. The target class is actually the type Jackson serializes/deserializes.
2. The mapper used at the integration boundary has the right mix-in registered.
3. Methods/fields/constructors in the mix-in match target members.
4. Annotations are placed at the right scope: class, property, or creator parameter.
5. Input and output policies are clearly distinguished.
6. Mix-in is not confused with adding Java properties or logic.
7. No other mix-in unexpectedly overrides the mapping of the same target.
8. Mapper configuration is finalized before concurrent use.
9. Serialization, deserialization, nested properties, and constructors (if any) are all tested.
10. Logs, exports, caches, and other data paths outside the mapper are checked.

## 22. Conclusion

Jackson Mix-ins allow adding or adjusting annotations on an external class without modifying its source code. Create an abstract class/interface containing annotations, declare members matching the target's getters/setters/constructors, and register it via `ObjectMapper.addMixIn()` or a builder. Mix-ins can rename properties, hide fields, add creator metadata, select serializers/deserializers, or configure polymorphism and object identity.

Mix-ins only change the metadata Jackson sees; they do not add fields, provide implementations, or alter runtime types. Register them on the right mapper, keep signatures matching the target, finalize configuration before use, and test actual JSON output. When new data or logic is needed, use DTOs or custom serializers instead of expecting mix-ins to extend classes.
