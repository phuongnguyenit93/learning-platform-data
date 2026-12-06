# Role of Modules Supporting Optional and Additional Java Data Types

Jackson Data Binding can directly map many basic Java types such as `String`, integers, booleans, arrays, collections, and POJOs. However, Java also has specialized data representation types such as `Optional<T>`, `OptionalInt`, `Instant`, `LocalDate`, `Path`, or types from external libraries. These types cannot always be handled properly using only the default serializers/deserializers of core databind.

Jackson addresses most of these needs through **modules**: extension packages that register additional serializers, deserializers, type resolvers, annotation handlers, or object instantiation mechanisms with `ObjectMapper`. For example, `Jdk8Module` supports Java 8 `Optional` types; `JavaTimeModule` supports date/time types in `java.time`; `ParameterNamesModule` helps Jackson use constructor parameter names stored in bytecode.

Modules help Jackson understand how to convert the data types an application uses. Adding a dependency to the build only provides the module on the classpath; the actual mapper must still be configured to use that module, through explicit registration, auto-discovery, or framework configuration. Align module versions with Jackson Core and Databind, and verify the JSON contract produced by the module.

## 1. What Is a Module in the Jackson Ecosystem?

`ObjectMapper` is the central point of serialization and deserialization. The mapper uses serializers to write objects to JSON and deserializers to construct objects from JSON tokens. Special Java types may require dedicated logic to handle their semantics accurately.

A Jackson module is an extension package that registers those components with the mapper. A module can provide:

- Serializers for special Java types.
- Deserializers for special Java types.
- Key serializers/deserializers for `Map` keys.
- Type modifiers or type resolvers so Jackson understands type structure.
- Annotation introspectors or other extension components.
- Handlers supporting object creation or metadata interpretation.

For example, `Optional<String>` is not a JSON object with a `value` field. It is a wrapper that may contain a value or represent an absent state. `Jdk8Module` supplies rules for Jackson to handle that wrapper and convert the inner value to JSON appropriately.

```mermaid
flowchart TD
    A[ObjectMapper] --> B[Core serializers and deserializers]
    A --> C[Registered modules]
    C --> D[Jdk8Module: Optional]
    C --> E[JavaTimeModule: java.time]
    C --> F[ParameterNamesModule: constructor names]
    B --> G[JSON token stream]
    D --> G
    E --> G
    F --> G
```

A module is a mapper extension. It is neither a per-field annotation nor a replacement data type for the domain model.

## 2. Why Does `Optional` Need Dedicated Support?

`Optional<T>` represents a value that may or may not be present. In Java, you can create:

```java
Optional<String> present = Optional.of("An");
Optional<String> absent = Optional.empty();
Optional<String> fromNullable = Optional.ofNullable(null);
```

`present` holds the string `"An"`; `absent` and `fromNullable` hold no value. JSON has no `Optional` wrapper type. When exchanging data, the wrapper must be converted into an appropriate JSON representation.

DTO example:

```java
public record ProfileResponse(
        String username,
        Optional<String> nickname
) {
}
```

With `nickname = Optional.of("An")`, the JSON should contain the inner value:

```json
{
  "username": "an",
  "nickname": "An"
}
```

With `nickname = Optional.empty()`, the default policy of `Jdk8Module` typically writes the property as JSON null:

```json
{
  "username": "an",
  "nickname": null
}
```

Jackson needs to know how to unwrap `Optional`, serialize the inner element, and handle the absent case. `Jdk8Module` registers serializers/deserializers for JDK Optional types to perform this work.

## 3. Adding the Dependency for Jdk8Module

The module supporting `Optional` resides in the `jackson-datatype-jdk8` artifact.

With Maven, Jackson versions should be managed centrally using a BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>${jackson.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.datatype</groupId>
        <artifactId>jackson-datatype-jdk8</artifactId>
    </dependency>
</dependencies>
```

With Gradle:

```kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:$jacksonVersion"))
    implementation("com.fasterxml.jackson.datatype:jackson-datatype-jdk8")
}
```

The BOM ensures Jackson artifacts use the same compatible version. Do not leave `jackson-datatype-jdk8` at a version far removed from `jackson-databind` or `jackson-core`, because internal APIs and module SPIs can change across versions.

Examples in this lesson use the `com.fasterxml.jackson.*` namespace of Jackson 2.x. If the project uses a different major version, use the artifacts, packages, and documentation matching that major version; do not mix modules across major versions.

## 4. Registering Jdk8Module with ObjectMapper

Once the dependency is on the classpath, you can register the module directly:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jdk8.Jdk8Module;

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new Jdk8Module());
```

After registration, the mapper can read and write Optional types supported by the module.

Complete example:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jdk8.Jdk8Module;

import java.util.Optional;

public class OptionalExample {
    public record Profile(String username, Optional<String> nickname) {
    }

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper()
                .registerModule(new Jdk8Module());

        Profile profile = new Profile("an", Optional.of("An"));
        String json = mapper.writeValueAsString(profile);
        System.out.println(json);

        Profile restored = mapper.readValue(json, Profile.class);
        System.out.println(restored.nickname().orElse("No nickname"));
    }
}
```

The JSON output contains the value `"An"`, not a nested object like `{"present":true,"value":"An"}`. When reading back, the module constructs an `Optional` holding the corresponding value.

### 4.1. Configuring the Mapper Using a Builder

In Jackson versions supporting `JsonMapper.builder()`, you can register the module when building the mapper:

```java
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jdk8.Jdk8Module;

ObjectMapper mapper = JsonMapper.builder()
        .addModule(new Jdk8Module())
        .build();
```

The builder helps consolidate configuration before the mapper is used. Whether using `registerModule()` or the builder, complete configuration before sharing the mapper across multiple requests/threads.

## 5. Optional Types Supported by Jdk8Module

`Jdk8Module` supports not only `Optional<T>` but also primitive wrappers:

| Java Type | Meaning | JSON When Present | JSON When Empty |
|---|---|---|---|
| `Optional<T>` | Presence or absence of an object/value | JSON value of `T` | `null` under default policy |
| `OptionalInt` | Presence or absence of an `int` | Integer JSON number | `null` under default policy |
| `OptionalLong` | Presence or absence of a `long` | Integer JSON number | `null` under default policy |
| `OptionalDouble` | Presence or absence of a `double` | JSON number | `null` under default policy |

Example:

```java
public record SensorSummary(
        Optional<String> label,
        OptionalInt sampleCount,
        OptionalLong lastSequence,
        OptionalDouble average
) {
}
```

When the wrappers hold values, Jackson writes the inner values in their corresponding JSON types. When a wrapper is empty, `null` is typically written by default. Whether `NaN`/`Infinity` is accepted for `OptionalDouble` still depends on Jackson's floating-point number policies; the Optional module does not turn those values into standard JSON numbers.

Primitive wrappers avoid boxing in certain Java scenarios, though they are not always necessary in DTOs. Choose types based on code needs and JSON contracts; do not create multiple wrapper layers if an `Optional<T>` or nullable field is already clear enough.

## 6. Optional and Null/Absent Field Policies During Serialization

A common point of confusion is that `Optional.empty()` is not the same as Java `null` at the field level. After the module is registered, an object field can hold a non-null `Optional` reference that has no inner value.

Example:

```java
ProfileResponse response = new ProfileResponse(
        "an",
        Optional.empty()
);

String json = mapper.writeValueAsString(response);
```

Under the default policy, the `nickname` property is typically written as JSON null. If you want to omit the property entirely when the `Optional` has no value, use `NON_ABSENT` inclusion:

```java
import com.fasterxml.jackson.annotation.JsonInclude;

@JsonInclude(JsonInclude.Include.NON_ABSENT)
public record ProfileResponse(
        String username,
        Optional<String> nickname
) {
}
```

When `nickname` is `Optional.empty()`, the output can be:

```json
{
  "username": "an"
}
```

`NON_ABSENT` is designed to exclude absent values of reference types such as `Optional` when the module provides those semantics. It differs from `NON_NULL`: an `Optional.empty()` field itself is still a non-null Java object, so `NON_NULL` does not accurately express the intent to omit absent wrappers.

Inclusion can be placed at the property level:

```java
public record ProfileResponse(
        String username,
        @JsonInclude(JsonInclude.Include.NON_ABSENT)
        Optional<String> nickname
) {
}
```

Or configured on the mapper for suitable DTO types. Clearly decide whether the API should write `null` or omit the field; clients may interpret those two representations differently.

## 7. Distinguishing Empty Optional, JSON Null, and Missing Fields

The following three situations are not equivalent:

```json
{"nickname": "An"}
```

```json
{"nickname": null}
```

```json
{}
```

The first supplies a value. The second sends the property with a `null` value. The third omits the property.

With `Jdk8Module`, an explicit JSON `null` for an `Optional<T>` property is typically converted into `Optional.empty()`. A missing field does not necessarily invoke the property's setter/deserializer. In a mutable bean, if the field is pre-initialized to `Optional.empty()`, it can remain empty when JSON omits the property. If the field is uninitialized, the Java default value may remain `null`. For constructors/record creators, the result depends on how Jackson handles absent creator properties and related configuration; test against your actual DTO type.

Mutable bean example setting an explicit default:

```java
public class ProfileRequest {
    private Optional<String> nickname = Optional.empty();

    public Optional<String> getNickname() {
        return nickname;
    }

    public void setNickname(Optional<String> nickname) {
        this.nickname = nickname;
    }
}
```

When JSON omits `nickname`, the initialized value can be preserved. When JSON contains `"nickname": null`, the `Optional` deserializer supplies an empty value to the setter.

### 7.1. Optional Is Not a Three-State PATCH Model

Some PATCH APIs need to distinguish:

1. Field missing: keep the current value.
2. Field has JSON null: clear the current value.
3. Field has a value: update to the new value.

Using only `Optional<T>` can lose the distinction between missing and `null` depending on binding behavior. If the contract requires three states, use a DTO with a dedicated presence mechanism, a specialized wrapper such as `JsonNullable<T>` from an appropriate supporting library, or read `JsonNode` to check `has()`/`hasNonNull()` before updating.

Example checking presence with the Tree Model:

```java
JsonNode root = mapper.readTree(json);

if (!root.has("nickname")) {
    // Missing field: do not change current nickname.
} else if (root.get("nickname").isNull()) {
    // Present and null field: clear nickname per PATCH contract.
} else {
    // Field has a value: read and update nickname.
    String nickname = root.get("nickname").asText();
}
```

`Optional` describes a potentially absent value in the Java model. It does not automatically provide three-state patch semantics for every request type.

## 8. Nested Optional with Other Java Types Requires Multiple Modules

A DTO may contain `Optional<Instant>`, `Optional<LocalDate>`, or `Optional<OffsetDateTime>`. In that case, two modules have distinct responsibilities:

- `Jdk8Module` handles the `Optional` wrapper.
- `JavaTimeModule` handles the date/time value inside the `Optional`.

Example:

```java
import java.time.Instant;
import java.util.Optional;

public record AuditSummary(
        String eventId,
        Optional<Instant> processedAt
) {
}
```

Register both modules:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jdk8.Jdk8Module;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = new ObjectMapper()
        .registerModule(new Jdk8Module())
        .registerModule(new JavaTimeModule());
```

The JSON can be:

```json
{
  "eventId": "evt-42",
  "processedAt": "2026-11-12T09:30:00Z"
}
```

When `processedAt` is `Optional.empty`, the property follows the configured null/absent policy. Registering only `JavaTimeModule` does not automatically handle the `Optional` wrapper; registering only `Jdk8Module` likewise does not replace the serializer/deserializer for `Instant`.

## 9. JavaTimeModule for Types in java.time

The Java Time API has multiple date/time types with distinct semantics. `JavaTimeModule` resides in the `jackson-datatype-jsr310` artifact and provides serializers/deserializers for commonly used types such as:

- `Instant` — an absolute point on the timeline.
- `LocalDate` — a calendar date without time or timezone.
- `LocalTime` — a local time without date or timezone.
- `LocalDateTime` — a local date and time without offset/zone.
- `OffsetDateTime` — a date and time with a UTC offset.
- `ZonedDateTime` — a date and time attached to a `ZoneId`.
- `Duration`, `Period`, `Year`, `YearMonth`, and several other Java Time types.

Maven dependency:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.datatype</groupId>
    <artifactId>jackson-datatype-jsr310</artifactId>
</dependency>
```

Registration:

```java
ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JavaTimeModule());
```

For JSON APIs, you should typically enforce ISO-8601 string format rather than leaving defaults as timestamps/arrays in configurations that might write dates/times as numbers:

```java
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

Example:

```java
public record EventResponse(
        Instant occurredAt,
        LocalDate businessDate,
        LocalDateTime localAppointment
) {
}
```

The JSON can contain:

```json
{
  "occurredAt": "2026-11-12T09:30:00Z",
  "businessDate": "2026-11-12",
  "localAppointment": "2026-11-12T16:30:00"
}
```

`LocalDateTime` does not contain a timezone, so an absolute point in time cannot be inferred solely from that string. Choose Java types according to business semantics, not merely the desired JSON format.

## 10. ParameterNamesModule for Constructor-Based Deserialization

Some immutable classes only have constructors, with no setters or no-argument constructor. Jackson needs to know which constructor parameter corresponds to which JSON property.

Example:

```java
public class Money {
    private final BigDecimal amount;
    private final String currency;

    public Money(BigDecimal amount, String currency) {
        this.amount = amount;
        this.currency = currency;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public String getCurrency() {
        return currency;
    }
}
```

`ParameterNamesModule` can help Jackson read constructor parameter names from metadata stored in bytecode by the compiler. The module resides in the `jackson-module-parameter-names` artifact:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.module</groupId>
    <artifactId>jackson-module-parameter-names</artifactId>
</dependency>
```

Registration:

```java
ObjectMapper mapper = new ObjectMapper()
        .registerModule(new ParameterNamesModule());
```

For parameter names to be retained in bytecode, the Java build must enable the `-parameters` compiler option. Without that metadata, the module cannot guess variable names stripped by the compiler. With Jackson, you can also declare them explicitly using `@JsonCreator` and `@JsonProperty`:

```java
public class Money {
    private final BigDecimal amount;
    private final String currency;

    @JsonCreator
    public Money(
            @JsonProperty("amount") BigDecimal amount,
            @JsonProperty("currency") String currency
    ) {
        this.amount = amount;
        this.currency = currency;
    }
}
```

When `@JsonCreator` and `@JsonProperty` are already applied completely, the parameter names module may not be needed for that constructor.

### 10.1. Java Records in Modern Jackson

Records have explicit component names in metadata and are supported directly by modern Jackson 2 versions (record support was added in 2.12). With records, `ParameterNamesModule` is generally not needed merely to recognize component names. However, use a suitable Jackson version and keep artifacts aligned.

```java
public record Money(BigDecimal amount, String currency) {
}
```

If the project uses an older version or has special constructors/classes, verify actual support and use explicit annotations when needed.

## 11. Other Modules Supporting Additional Java and Library Types

Jackson has a module ecosystem for many data types beyond core. Common modules include:

| Module/Artifact | Type Group or Need | Notes |
|---|---|---|
| `jackson-datatype-jdk8` / `Jdk8Module` | `Optional`, `OptionalInt`, `OptionalLong`, `OptionalDouble` | Supports JDK Optional wrappers. |
| `jackson-datatype-jsr310` / `JavaTimeModule` | `java.time` | Modern date/time, requires format and timezone conventions. |
| `jackson-module-parameter-names` | Constructor parameter names | Requires compiler `-parameters` metadata when relying on parameter names. |
| `jackson-datatype-jdk7` / `Jdk7Module` | Certain JDK 7 types such as `java.nio.file.Path` | Use when the contract genuinely needs to represent file-system types. |
| `jackson-datatype-guava` / `GuavaModule` | Guava collection/value types | Needed when domain/API uses Guava types supported by the module. |
| `jackson-datatype-joda` / `JodaModule` | Joda-Time | Useful for legacy systems not yet migrated to `java.time`. |
| `jackson-datatype-hibernate` | Hibernate proxies and collections | ORM integration matching Hibernate version; does not replace DTOs/fetch plans. |
| `jackson-module-kotlin` | Kotlin data classes, constructors, and nullability | Used in Kotlin applications; must align compatible Kotlin/Jackson versions. |

Do not install every module. Only add a module when the application's data types or integration contracts require it. Each additional dependency must have its version managed and its actual serialization/deserialization behavior tested.

## 12. Auto-Discovering Modules with ServiceLoader

Besides explicit registration, `ObjectMapper` provides:

```java
ObjectMapper mapper = new ObjectMapper()
        .findAndRegisterModules();
```

This method finds discoverable modules via Java's `ServiceLoader` mechanism on the classpath and registers them. It is convenient when an application has a well-defined set of modules declared in dependencies.

However, auto-discovery also means mapper behavior depends on whichever modules happen to be on the runtime classpath. When a new dependency is added, the mapper may pick up extra serializers/deserializers not directly shown in configuration code. For systems requiring deterministic and easily auditable configuration, explicit registration makes it clear which modules are in use.

Do not call `findAndRegisterModules()` on every request. Create and configure the mapper once at the composition root, then reuse it.

## 13. Having the Dependency Does Not Guarantee the Mapper Uses the Module

A common configuration mistake is adding the dependency while still creating new mappers via:

```java
ObjectMapper mapper = new ObjectMapper();
```

A manually constructed mapper like this does not automatically gain all modules simply because the dependencies are on the classpath. You must register the modules or use discovery:

```java
ObjectMapper mapper = new ObjectMapper()
        .registerModule(new Jdk8Module())
        .registerModule(new JavaTimeModule());
```

In applications using Spring Boot or another framework, the framework may auto-configure the mapper and register `Module` beans depending on the active version/configuration. In that case, use the framework-provided mapper or inspect the actual builder/customizer. If you instantiate a separate `new ObjectMapper()` inside a service, that mapper can bypass all framework module configuration.

Avoid creating multiple inconsistent mappers within the same application. Centralizing configuration in one place ensures APIs, message producers, consumers, and tests share the same JSON rules when needed.

## 14. Module Configuration Order and Scope

Modules can register serializers/deserializers for specific types. If multiple modules or custom modules handle the same type, configuration and registration order can affect which component is selected. Therefore:

- Avoid registering two modules with overlapping responsibilities unless you clearly understand precedence.
- Register custom serializers/deserializers intentionally when overriding default behavior.
- Use separate mappers for integrations with different contracts if needed.
- Complete configuration before the mapper is used concurrently.
- Do not modify modules or features of a singleton mapper per request.

`ObjectMapper` is designed to be safely reused once configuration is completed before use. If you need a variation for a single write, use `ObjectWriter`; if you need a mapper with a different module set, create and configure a separate instance before sharing it.

## 15. Optional Inside Collections, Maps, and Generic Wrappers

`Jdk8Module` handles `Optional` not only on direct properties but also when `Optional` is a container element, provided Jackson has sufficient type information.

Example list of `Optional`:

```java
List<Optional<String>> aliases = List.of(
        Optional.of("An"),
        Optional.empty(),
        Optional.of("Nguyen")
);
```

Reading JSON into a generic type:

```java
List<Optional<String>> aliases = mapper.readValue(
        json,
        new TypeReference<List<Optional<String>>>() {}
);
```

Map with `Optional` values:

```java
Map<String, Optional<Instant>> timestamps = mapper.readValue(
        json,
        new TypeReference<Map<String, Optional<Instant>>>() {}
);
```

The `Optional<Instant>` case requires both `Jdk8Module` and `JavaTimeModule`. `TypeReference` preserves the generic structure; the modules supply conversion rules for each type inside that structure.

If you only pass `List.class` or `Map.class`, generic parameters are erased and Jackson may construct `List<Object>`/`Map<String,Object>` with dynamic value types. Use `TypeReference` or `JavaType` when element types matter.

## 16. Modules and Mix-ins Solve Different Problems

Both modules and mix-ins extend Jackson's behavior, but their roles differ:

| Mechanism | Primary Role | Example |
|---|---|---|
| Specialized module | Registers support for a group of Java or library types | `Jdk8Module` handles `Optional`; `JavaTimeModule` handles `java.time`. |
| `SimpleModule` | Registers application-written serializers/deserializers/key handlers | Serializer for `Money`, deserializer for `GeoPoint`. |
| Mix-in annotation | Adds Jackson annotations to classes whose source cannot be modified | Applying `@JsonIgnore` or `@JsonProperty` to an external library class. |

A mix-in does not itself provide conversion logic for a complex type. If a library defines a type unsupported by Jackson, adding only a mix-in is not necessarily enough; a module with serializers/deserializers may be needed. Conversely, if a type is already supported by a module but the application wants to rename or ignore a property, a mix-in may be the right tool.

Example of a mix-in that only adjusts annotations:

```java
abstract class ExternalUserMixin {
    @JsonIgnore
    abstract String getInternalToken();
}

mapper.addMixIn(ExternalUser.class, ExternalUserMixin.class);
```

This example does not replace serializers for `Optional` or Java Time; it only adds annotation metadata for an external type.

## 17. Testing Module Behavior

Do not merely verify that the module is registered; check the actual JSON. A small test can confirm that a present `Optional` is written as its inner value and an empty `Optional` follows the inclusion policy.

```java
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jdk8.Jdk8Module;
import org.junit.jupiter.api.Test;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;

class Jdk8ModuleTest {
    @JsonInclude(JsonInclude.Include.NON_ABSENT)
    record Profile(String username, Optional<String> nickname) {
    }

    private final ObjectMapper mapper = new ObjectMapper()
            .registerModule(new Jdk8Module());

    @Test
    void serializesPresentOptionalAsItsValue() throws Exception {
        String json = mapper.writeValueAsString(
                new Profile("an", Optional.of("An"))
        );

        JsonNode tree = mapper.readTree(json);
        assertEquals("An", tree.path("nickname").asText());
    }

    @Test
    void omitsAbsentOptionalWithNonAbsentInclusion() throws Exception {
        String json = mapper.writeValueAsString(
                new Profile("an", Optional.empty())
        );

        JsonNode tree = mapper.readTree(json);
        assertFalse(tree.has("nickname"));
    }

    @Test
    void readsPresentOptional() throws Exception {
        Profile profile = mapper.readValue(
                "{\"username\":\"an\",\"nickname\":\"An\"}",
                Profile.class
        );

        assertEquals(Optional.of("An"), profile.nickname());
    }
}
```

If the contract expects `Optional.empty` to be written as `null`, remove `NON_ABSENT` and write a test verifying the node is null. If the field should be omitted, keep `NON_ABSENT` inclusion. Tests should reflect the policy clients are allowed to rely on.

### 17.1. Testing Optional<Instant>

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jdk8.Jdk8Module;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = new ObjectMapper()
        .registerModule(new Jdk8Module())
        .registerModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

Tests should verify that `Optional<Instant>` is written as an ISO string and read back as a present `Optional`. If only one of the two modules is registered, the test will catch the missing type support.

## 18. Common Mistakes When Using Modules

### 18.1. Adding the Dependency but Forgetting to Register the Module

Having the class on the classpath does not mean every `ObjectMapper` uses the module. Check the injected mapper or register the module explicitly.

### 18.2. Registering Only Jdk8Module for Optional<LocalDate>

`Jdk8Module` handles the `Optional` wrapper; `LocalDate` inside requires `JavaTimeModule`. A nested type can require multiple modules with complementary responsibilities.

### 18.3. Using `NON_NULL` to Omit Optional.empty

`Optional.empty` is still a non-null `Optional` object. To exclude absent values, use `JsonInclude.Include.NON_ABSENT` and verify the behavior on your Jackson version.

### 18.4. Treating Optional as a Way to Distinguish Every Request State

`Optional` represents value presence/absence in Java, but does not automatically guarantee distinguishing a missing field from an explicit JSON `null` across all DTO types. For PATCH requiring three states, use a presence-aware model or inspect the JSON tree.

### 18.5. Creating a Manual Mapper When the Framework Already Configures One

A new mapper can omit modules, naming strategies, date formats, or custom serializers configured by the application. Reuse the framework-managed mapper or configure a dedicated instance completely.

### 18.6. Mixing Module and Databind Versions

Jackson modules must be compatible with the Core/Databind version. Use a BOM or dependency management to avoid transitive version conflicts.

### 18.7. Using Modules as a Substitute for DTO Design

Modules help Jackson understand data types; they do not decide which fields may be exposed, who is authorized to view them, or what shape a JSON contract should take. Those decisions belong to API design and the application layer.

## 19. Workflow for Configuring Modules in an Application

When a project needs to add support for a new Java type, you can follow this sequence:

1. **Identify the types to support:** `Optional`, Java Time, `Path`, Guava, Kotlin, or other library types.
2. **Select the corresponding artifact:** add only the modules needed.
3. **Align versions:** use the Jackson BOM or existing dependency management.
4. **Identify the actual mapper:** framework-created mapper or manual mapper.
5. **Register the module:** explicit registration or controlled auto-discovery.
6. **Define the JSON contract:** null/absent handling, date/time formats, number precision, and generic types.
7. **Test both directions:** serialize and deserialize present, empty, null, and missing-field cases.
8. **Verify scope:** ensure the module is applied to the right mappers and integrations.
9. **Do not mutate a running mapper:** finish configuration before sharing the mapper concurrently.

## 20. Choosing a Module by Need

| Need | Module/Approach |
|---|---|
| Reading/writing `Optional<T>` and primitive Optionals | `Jdk8Module` from `jackson-datatype-jdk8` |
| Reading/writing `Instant`, `LocalDate`, `LocalDateTime`, `ZonedDateTime` | `JavaTimeModule` from `jackson-datatype-jsr310` |
| Immutable constructors based on bytecode parameter names | `ParameterNamesModule` and compiler `-parameters`, or explicit creator/property annotations |
| Supporting `Path` in JSON contracts | Consider `Jdk7Module` and verify desired representation |
| Supporting Guava types | `GuavaModule` |
| Supporting legacy Joda-Time | `JodaModule` |
| Supporting Hibernate proxies/collections | Hibernate module matching ORM version, combined with DTOs/fetch plans |
| Adding annotations to unmodifiable types | Mix-ins |
| Custom serializer/deserializer for domain value objects | `SimpleModule` or `@JsonSerialize`/`@JsonDeserialize` annotations |

Modules help Jackson understand Java data types outside the basic types handled out-of-the-box by databind. `Jdk8Module` provides rules for `Optional` and primitive wrappers; `JavaTimeModule` handles `java.time`; `ParameterNamesModule` supports constructor parameter names when bytecode contains the appropriate metadata. Other modules can support additional JDK or library types. Add the right dependencies, align versions with Jackson Core/Databind, register on the actual mapper, and test JSON representations. In particular, explicitly define whether `Optional.empty` is written as `null` or omitted, distinguish `null` from missing fields according to API needs, and combine required modules for nested types such as `Optional<Instant>`. Modules extend conversion capabilities; data contracts, access control, and validation must still be designed at the application layer.
