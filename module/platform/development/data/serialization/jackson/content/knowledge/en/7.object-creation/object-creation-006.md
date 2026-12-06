# Mapping Java Records by Version Support Capabilities

## 1. Java Records and JSON Mapping Requirements

A Java `record` is a class declaration focused on carrying data. Components are declared directly in the record header; from there, Java provides the canonical constructor, accessors for each component, and `equals`, `hashCode`, and `toString` methods.

Example:

```java
public record Customer(String id, String name, int age) {
}
```

The declaration above defines a data type with three data components: `id`, `name`, and `age`. Record accessors are named directly after the components, such as `customer.name()`, rather than JavaBean-style getters like `getName()`. Components are also stored in final fields with no standard setters.

These characteristics make records well suited for DTOs, messages, and immutable data objects. When using Jackson, applications typically need two operations:

- **Serialization:** converting a record into JSON based on component values.
- **Deserialization:** reading JSON and instantiating the record via its canonical constructor with the corresponding component values.

Mapping capability depends on the Jackson Databind version. You cannot infer that every Jackson version recognizes records the same way merely because the Java source compiles.

## 2. Record Support Milestones in Jackson

Records were introduced in Java as a preview feature in Java 14 and Java 15, then became a standard feature starting in Java 16. Jackson Databind added native support for Java records starting in the **2.12** release line.

| Environment | Capabilities and Notes |
|---|---|
| Java 14–15 | Records are a preview feature. Preview flags must be enabled at compile and runtime; this is not a suitable choice for new examples if a GA Java release can be used. |
| Java 16+ + Jackson Databind 2.12+ | Native record support is available. Jackson recognizes record components and invokes the canonical constructor during deserialization. |
| Jackson Databind 2.11 and earlier | Lacks native record support as introduced in 2.12. Do not assume record accessors and constructors will be fully recognized by record-specific mechanisms. Upgrade Jackson or use a regular Java class with explicitly annotated creator/parameters, and test on the actual target runtime version. |
| Newer Jackson 2.x | Continues using the 2.x record support mechanism; still align Jackson artifact versions and verify modules for additional data types. |

The 2.12 milestone refers to **Jackson Databind**'s record support. Distinguish this from support for other specific Java types. For instance, Jackson understanding record structure does not mean every component type is supported automatically. If a component is `Instant`, the application still needs the corresponding Java Time module.

For new projects, an easy combination to deploy is Java 17 or newer paired with a Jackson 2.x version supporting records. Java 17 is an LTS release and records are a standard feature, so no preview flags are required.

## 3. Aligning Jackson Artifact Versions

An application using records typically needs `jackson-databind`. That artifact pulls in foundational components such as `jackson-core` and `jackson-annotations`. If a record contains Java Time components, add `jackson-datatype-jsr310`.

Manage Jackson artifacts using a unified version. With Maven, the Jackson BOM selects aligned versions for dependencies in the same release train:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <jackson.version>2.17.2</jackson.version>
</properties>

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
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.datatype</groupId>
        <artifactId>jackson-datatype-jsr310</artifactId>
    </dependency>
</dependencies>
```

`2.17.2` is an illustrative version pinned to give the example a deterministic environment, not a claim about the latest release. When applying to your project, pick an approved version and update that property; the BOM keeps related artifacts synchronized.

With Gradle Kotlin DSL, manage them similarly:

```kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:2.17.2"))
    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("com.fasterxml.jackson.datatype:jackson-datatype-jsr310")
}
```

Do not declare `jackson-databind` at one version while manually picking an incompatible version of `jackson-datatype-jsr310`. If transitive dependencies bring in another version, inspect the dependency tree or dependency insight to verify the actual artifacts on the runtime classpath.

## 4. Jackson Instantiates Records via the Canonical Constructor

With a regular Java class, Jackson can often instantiate an object through a no-argument constructor and assign properties via setters or fields. Records are designed to be immutable and have no standard setters, so the natural way to create instances is calling the canonical constructor.

For the record:

```java
public record Customer(String id, String name, int age) {
}
```

the canonical constructor has parameters matching the component order:

```java
public Customer(String id, String name, int age) {
    this.id = id;
    this.name = name;
    this.age = age;
}
```

When Jackson reads JSON into `Customer`, it maps JSON properties to components and invokes this constructor. Once created, components cannot be reassigned via setters like in a regular mutable POJO.

```text
JSON object
    |
    v
Discover record components
    |
    v
Map values for each component
    |
    v
Invoke canonical constructor
    |
    v
Customer record (constructed object)
```

Because records have no setters, if JSON omits a component or contains an incompatible value, the result depends on component types, deserialization configuration, and checks inside the canonical constructor. Do not assume every missing or null case is automatically rejected.

## 5. Basic Example with a Record and `ObjectMapper`

The following example uses Java 17 and Jackson Databind 2.12 or later. The record uses basic data types to focus on the record-mapping mechanism:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

public class BasicRecordMapping {

    public record Customer(String id, String name, int age) {
    }

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        String input = """
                {
                  "id": "C-100",
                  "name": "An",
                  "age": 28
                }
                """;

        Customer customer = mapper.readValue(input, Customer.class);
        System.out.println(customer.name());

        String output = mapper.writeValueAsString(customer);
        System.out.println(output);
    }
}
```

During deserialization, Jackson reads `id`, `name`, and `age`, then constructs `Customer` via its canonical constructor. During serialization, Jackson reads values from the record components to produce JSON.

No setters are needed, nor do you need to write a no-arg constructor for the record. The canonical constructor serves as the record's instantiation point.

## 6. Renaming JSON Properties via Annotations on Record Components

Java component names do not have to match the API's JSON property names. You can place `@JsonProperty` directly on a component:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public record Customer(
        @JsonProperty("customer_id") String id,
        @JsonProperty("full_name") String name,
        int age
) {
}
```

With this definition, JSON uses `customer_id` and `full_name`, while Java code continues accessing `customer.id()` and `customer.name()`.

```json
{
  "customer_id": "C-100",
  "full_name": "An Nguyen",
  "age": 28
}
```

Common Jackson property annotations such as `@JsonProperty`, `@JsonAlias`, `@JsonFormat`, or `@JsonInclude` can be applied to record components when supported by the target and annotation type. Place annotations on components to clearly show which data carries the metadata.

For example, `@JsonAlias` can accept legacy names when reading JSON during an API transition:

```java
public record Customer(
        @JsonProperty("customer_id")
        @JsonAlias("id")
        String id,
        @JsonProperty("full_name") String name
) {
}
```

Here, `customer_id` is the canonical name used for serialization; `id` is an alias accepted during deserialization. Define a clear retirement timeline for aliases to avoid supporting deprecated API names indefinitely.

## 7. Records with Java Time Components

Record mapping and Java Time type support are two distinct capabilities. Jackson Databind 2.12+ understands record structure, yet to handle `Instant`, `LocalDate`, or `LocalDateTime`, the application must register `JavaTimeModule` from `jackson-datatype-jsr310`.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

import java.time.Instant;

public class RecordWithTime {

    public record AuditEvent(String eventId, Instant occurredAt) {
    }

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = JsonMapper.builder()
                .addModule(new JavaTimeModule())
                .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
                .build();

        String input = """
                {
                  "eventId": "EV-42",
                  "occurredAt": "2025-03-08T10:15:30Z"
                }
                """;

        AuditEvent event = mapper.readValue(input, AuditEvent.class);
        String output = mapper.writeValueAsString(event);

        System.out.println(event.occurredAt());
        System.out.println(output);
    }
}
```

Disabling `WRITE_DATES_AS_TIMESTAMPS` makes the example write `Instant` as an ISO-8601 date-time string. Without registering the Java Time module, the mapper can fail to find an appropriate serializer or deserializer for `Instant`, even though record mapping is supported by the Jackson version.

## 8. Validating Data in the Canonical Constructor

One benefit of records is placing invariant checks directly in the compact canonical constructor. Jackson calls this constructor when instantiating the record, so these checks also execute when reading JSON.

```java
import java.math.BigDecimal;

public record Product(String sku, BigDecimal price, int quantity) {
    public Product {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (price == null || price.signum() < 0) {
            throw new IllegalArgumentException("price must be non-negative");
        }
        if (quantity < 0) {
            throw new IllegalArgumentException("quantity must be non-negative");
        }
    }
}
```

A compact constructor lets you validate and normalize parameters before record fields are assigned automatically. If JSON data yields an invalid combination of components, the constructor can throw an exception and Jackson reports a deserialization error (usually wrapped in a Jackson mapping exception).

Keep invariant validation intrinsic to the data type inside the constructor, such as required identifiers or non-negative quantities. Rules requiring database access, user permissions, or system state belong in the service layer, because a record constructor should not depend on application infrastructure.

## 9. Handling Missing, Null, or Wrong-Type Components

Records have no setters to fill in values after initialization. Therefore, input data must be validated before or while Jackson calls the canonical constructor.

For reference components such as `String`, `BigDecimal`, or `Instant`:

- If JSON omits the corresponding property, the value passed to the constructor depends on creator-property configuration and how Jackson handles missing properties.
- If JSON includes the property with value `null`, Jackson passes null for the reference component unless configuration or target type enforces another rule.
- If JSON has an incompatible type—such as a string that cannot be converted into a number under current settings—mapping may fail.

For primitive components such as `int` or `boolean`, Java has no null value. To reject JSON null for primitives, enable `FAIL_ON_NULL_FOR_PRIMITIVES`. For creator properties, enable features like `FAIL_ON_MISSING_CREATOR_PROPERTIES` and `FAIL_ON_NULL_CREATOR_PROPERTIES` when the data contract requires every component to be supplied and non-null.

Example stricter configuration:

```java
ObjectMapper strictMapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
        .build();
```

Do not enable all of these features mechanically. Select them according to the API contract: one component might legitimately be optional, while another is mandatory. If the constructor already checks `null` or invalid values, align error messages and exception mapping at the API layer.

## 10. When Are `@JsonCreator` and `@JsonProperty` Needed?

With records and Jackson Databind 2.12+, native record support recognizes the canonical constructor, so in typical cases you do not need to add `@JsonCreator` just for Jackson to instantiate the record.

`@JsonProperty` remains useful for renaming JSON components or clarifying property names. `@JsonCreator` matters more for regular Java classes with multiple constructors or an unsuitable no-arg constructor. When using an explicit creator for a non-record class, you can declare:

```java
public class LegacyCustomer {
    private final String id;
    private final String name;

    @JsonCreator
    public LegacyCustomer(
            @JsonProperty("id") String id,
            @JsonProperty("name") String name
    ) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

This is a regular immutable class, not a record. The example shows how explicit constructor mapping can be used when maintaining code compatible with Jackson versions lacking native record support. Verify the exact library version, compiler parameter metadata, and project annotation configuration; `ParameterNamesModule` should not be treated as an automatic replacement for native record support.

## 11. Controlling Unknown Properties and Schema Changes

A record has a fixed set of declared components. When JSON from another system adds new properties, the mapper handles them according to `FAIL_ON_UNKNOWN_PROPERTIES`:

- Feature enabled: properties not declared by the record can cause deserialization to fail.
- Feature disabled: unknown properties are typically ignored, allowing older consumers to continue reading payloads with added fields.

Choose the policy based on compatibility requirements. If the API evolves by adding fields while older consumers continue working, ignoring new properties may fit. If payloads must adhere strictly to a schema, failing on unknown properties catches mismatches early.

You can place `@JsonIgnoreProperties(ignoreUnknown = true)` on a record to ignore unknown properties for that type. Avoid toggling the global feature while also scattering annotations across many classes without a clear convention, since mixing class-level and mapper-level policies makes behavior harder to predict.

When renaming a JSON component, consider `@JsonAlias` to accept old names during the transition. Serialization still uses the canonical name specified by `@JsonProperty`; aliases primarily assist reading. After the compatibility window ends, you can remove the alias along with the old API version.

## 12. Designing Version Compatibility Tests

When testing a project across multiple Jackson versions, separate the question "Does Java compile the record?" from "Does Jackson map the record?". The compiler checks Java syntax; Jackson Databind governs runtime mapping capability.

A practical test matrix might look like:

| Test Case | Java | Jackson Databind | Goal |
|---|---|---|---|
| R01 | 17 | 2.11.x | Confirm this milestone precedes native record support; do not expect automatic record mapping like newer lines |
| R02 | 17 | 2.12.x | Verify the first milestone with record support |
| R03 | 17 | 2.17.2 | Verify serialization and canonical-constructor deserialization on the version pinned in the examples |
| R04 | 21 | Project's Jackson version | Verify compatibility on the application's target JDK runtime |

For each run, record:

- The actual JDK version at runtime.
- Versions of `jackson-databind`, `jackson-core`, `jackson-annotations`, and related Jackson modules.
- Serialization output of a sample record.
- Deserialization result from JSON into the record.
- Behavior for missing, null, wrong-type components, and unknown properties.

If an older version does not map records as expected, do not just tweak annotations and guess the cause. First verify that runtime dependencies match the intended version, then check native support for that Jackson line. A sustainable fix is upgrading to a record-supporting version or using a regular DTO/class with an explicitly annotated constructor during transition.

## 13. Choosing Between a Record and a Regular POJO

Records fit when data has a fixed structure, components are determined at creation, and objects should be immutable. Examples include response DTOs, events, query results, or intermediate data structures.

A regular POJO may fit better when:

- You need to construct an empty object and populate properties across multiple steps.
- Setters are needed to support a specific framework or binding workflow.
- The object has an explicit mutable lifecycle.
- Compatibility with older Jackson versions lacking native record support is required.
- The model has complex behavior rather than simply representing an immutable set of values.

Do not convert every DTO class into a record solely for shorter syntax. Evaluate object lifecycle, validation, library compatibility, and the JSON contract before choosing.

## 14. Implementation Principles

- Use Java 16 or later to use records as a standard language feature; Java 17 is a common LTS choice.
- Use Jackson Databind 2.12 or later for native record mapping in the Jackson 2.x line.
- Align versions of `jackson-databind`, `jackson-core`, `jackson-annotations`, and related modules with a BOM.
- Register dedicated modules for special components like Java Time; record support does not replace datatype modules.
- Use `@JsonProperty` on components when JSON names differ from Java names.
- Put invariant validation inside the compact canonical constructor; put system-dependent checks in the service layer.
- Specify how missing, null, wrong-type components, and unknown properties are handled.
- Test both serialization and deserialization on the exact JDK and Jackson versions of the deployment environment.

## 15. Conclusion

Jackson Databind natively supports Java records starting from version 2.12. On Java 16 or later, Jackson can recognize record components, read JSON, and invoke the canonical constructor to instantiate objects; during serialization, it reads component values to produce JSON. `@JsonProperty` renames properties, and separate modules like `JavaTimeModule` remain necessary for their respective data types. When working with older versions, do not assume automatic record mapping works; upgrade Jackson or use a regular Java class with explicitly annotated creators and properties. Pinning versions, testing both conversion directions, and defining missing/null behavior keeps record mapping predictable across runtime environments.
