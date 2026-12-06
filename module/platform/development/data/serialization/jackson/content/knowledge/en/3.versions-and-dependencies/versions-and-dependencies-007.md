# Managing Modules for Java Data Type Support

Jackson is designed around extensibility: the core handles JSON processing and data binding, while many Java data types and other formats are supported through modules. Once an application starts using types such as Optional, Instant, LocalDate, Kotlin data classes, or XML, YAML, and CSV, selecting and managing modules becomes part of dependency design.

Good module management must solve three things: **choosing the right module for the data type or format that needs support, keeping Jackson artifact versions compatible, and consistently registering modules on the ObjectMapper actually used by the application.** Simply adding a dependency without checking how the mapper is configured can leave the application still unable to handle the desired data type.

## 1. What is a Jackson module?

In Jackson 2.x, a module is an extension package that can be registered on an ObjectMapper or JsonMapper. A module can add serializers, deserializers, datatype support, introspection rules, mix-ins, or behaviors related to conversion.

Distinguish two concepts:

- **Jackson module:** a library-level extension providing handling for a data type or format.
- **Dependency/artifact:** a package declared in Maven or Gradle to place that extension on the application's classpath.

For example, JavaTimeModule is a module supporting date/time types in java.time. To use this module in an application, the project needs the jackson-datatype-jsr310 dependency, after which the module must be registered on the mapper or auto-registered by the framework according to its configuration.

General flow:

~~~text
Java application
      |
      v
ObjectMapper / JsonMapper
      |
      +---- Jackson core + databind
      |
      +---- JavaTimeModule
      |       -> Instant, LocalDate, LocalDateTime, ...
      |
      +---- Jdk8Module
      |       -> Optional, OptionalInt, ...
      |
      +---- Custom Module
              -> application-specific data types
~~~

Having a dependency on the classpath does not guarantee every ObjectMapper in the application uses it. This is why both dependency management and module registration must be understood.

## 2. Common module groups

### 2.1. Modules supporting Java data types

This group adds support for reading and writing data types not fully handled by basic Databind configuration.

| Module | Artifact | Data types or purpose |
|---|---|---|
| JavaTimeModule | jackson-datatype-jsr310 | Types in java.time such as Instant, LocalDate, LocalDateTime, OffsetDateTime |
| Jdk8Module | jackson-datatype-jdk8 | Optional, OptionalInt, OptionalLong, OptionalDouble, and certain JDK 8 types |
| ParameterNamesModule | jackson-module-parameter-names | Uses constructor parameter names when mapping in appropriate scenarios |
| KotlinModule | jackson-module-kotlin | Kotlin data classes, constructors, nullability, and Kotlin language traits |
| JodaModule | jackson-datatype-joda | Date/time types from Joda-Time |
| Hibernate module | jackson-datatype-hibernate* | Certain integrations with Hibernate proxies and collections |

Do not add the entire list just because they belong to Jackson. Add a module only when the application's actual data model or libraries require it.

**JavaTimeModule** is a module commonly needed in modern Java applications. java.time types should not be handled by arbitrarily converting them to strings in individual services. This module keeps serializer and deserializer behavior centralized and consistent.

Example DTO:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.util.Optional;

public record BookingRequest(
    String customerId,
    LocalDate bookingDate,
    Instant createdAt,
    Optional<String> note
) {}
~~~

For the DTO above, JavaTimeModule handles java.time types; Jdk8Module adds support for Optional. The two modules address two different type groups, so both may be needed.

**ParameterNamesModule** is useful when Jackson needs constructor parameter names to instantiate objects. For regular constructors, the compiler must preserve parameter name metadata, usually via the -parameters compilation flag. Records have dedicated support in modern Jackson 2 versions, so do not assume every record requires this module.

**KotlinModule** is intended for Kotlin applications running on the JVM. It helps Jackson understand Kotlin constructors and features such as data classes, nullability, and default parameter values. The module version must be compatible with the Jackson line and Kotlin version used by the project.

A Hibernate module can support certain proxies and persistent collections, but should not be treated as the default solution for serializing entities directly. Serialization can trigger lazy loading, generate unexpected queries, or expose internal relationships. DTOs remain a safer, easier-to-control boundary for APIs.

### 2.2. Modules supporting data formats

Jackson does not handle JSON alone. Modules in the dataformat group allow using the Jackson model with other formats.

| Format | Common artifact | Common Mapper/API |
|---|---|---|
| XML | jackson-dataformat-xml | XmlMapper |
| YAML | jackson-dataformat-yaml | YAMLMapper |
| CSV | jackson-dataformat-csv | CsvMapper |
| CBOR | jackson-dataformat-cbor | ObjectMapper with CBORFactory |
| Smile | jackson-dataformat-smile | ObjectMapper with SmileFactory |
| Avro | jackson-dataformat-avro | AvroMapper |

Example with XML:

~~~java
import com.fasterxml.jackson.dataformat.xml.XmlMapper;

XmlMapper mapper = new XmlMapper();

String xml = mapper.writeValueAsString(order);
Order restored = mapper.readValue(xml, Order.class);
~~~

Example with YAML:

~~~java
import com.fasterxml.jackson.dataformat.yaml.YAMLMapper;

YAMLMapper mapper = new YAMLMapper();

String yaml = mapper.writeValueAsString(configuration);
Configuration restored =
    mapper.readValue(yaml, Configuration.class);
~~~

The examples above illustrate API usage; the application still needs to declare the corresponding artifact and check the module's supporting dependencies. For example, the YAML module relies on an underlying YAML processing library.

Do not pick a dataformat module merely because it lets you reuse ObjectMapper. XML has namespaces and mixed content; CSV has delimiter and quoting rules; YAML has its own data-type rules. If format structures are complex, verify the mapper's expressiveness and test with real documents before finalizing the design.

### 2.3. Custom application modules

When an application has its own custom data types, you can write a custom module to centralize serializers and deserializers instead of scattering conversion logic across many classes.

For example, the system has a Money type:

~~~java
import java.math.BigDecimal;
import java.util.Currency;

public record Money(
    BigDecimal amount,
    Currency currency
) {}
~~~

The application can define a clear JSON contract:

~~~json
{
  "amount": "125000.00",
  "currency": "VND"
}
~~~

The corresponding serializer and deserializer should be placed in a dedicated module, such as ApplicationJacksonModule. The module can register a serializer for Money and a deserializer that reads the exact two fields amount and currency. That way, DTOs using Money share the same representation rules without manual conversion in each endpoint.

Do not put business rules into a Jackson module. A module should only be responsible for representing and restoring data types. Checking whether an amount is permitted for a transaction, transaction limits, or user permissions still belongs in the business layer.

## 3. Choosing modules based on real needs

Start from the data types appearing in DTOs, entities, or exchange contracts, then select the corresponding modules.

| Indicator in data model | Module to consider | Notes |
|---|---|---|
| Has Instant, LocalDate, LocalDateTime | JavaTimeModule | Standardize timezone and date/time formats |
| Has Optional or OptionalInt | Jdk8Module | Clarify how absent values are represented |
| Uses constructor parameter names for POJOs | ParameterNamesModule | Check that the compiler preserves parameter names |
| Uses Kotlin data classes | KotlinModule | Check Kotlin/Jackson compatibility |
| Uses Joda-Time in legacy systems | JodaModule | Keep only if the model still uses Joda-Time |
| Uses Hibernate proxies or collections | Hibernate module when genuinely needed | DTOs are usually safer for APIs |
| Needs XML/YAML/CSV output | Corresponding dataformat module | Check format-specific features |
| Has custom domain types | Custom-written module | Define a stable JSON contract |

An application may need multiple modules. For instance, a Java backend using Instant, Optional, and XML might need JavaTimeModule, Jdk8Module, and jackson-dataformat-xml. However, adding each module should correspond to an explainable, testable requirement.

## 4. Managing dependency versions

### 4.1. Why align versions?

Jackson comprises multiple interrelated artifacts, such as:

- jackson-core: reads and writes JSON tokens.
- jackson-annotations: annotations used in mapping.
- jackson-databind: mapping between JSON and Java objects.
- jackson-datatype-* and jackson-module-*: extensions.
- jackson-dataformat-*: additional data formats.

Artifacts must belong to a compatible version set. If databind belongs to one version while a datatype module belongs to another, the application can hit class linkage errors, missing methods, startup failures, or errors appearing only when serializing a specific data type.

Do not manage versions for individual modules independently if they belong to the same Jackson set. Use a BOM or the platform's dependency management to control versions centrally.

### 4.2. Using the Jackson BOM with Maven

Example of a standalone Java project managing Jackson versions with a BOM:

~~~xml
<properties>
    <jackson.version>2.x.y</jackson.version>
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

    <dependency>
        <groupId>com.fasterxml.jackson.datatype</groupId>
        <artifactId>jackson-datatype-jdk8</artifactId>
    </dependency>
</dependencies>
~~~

The value 2.x.y is a placeholder for the Jackson 2 version chosen by the project; replace it with a specific version approved by your organization. The BOM supplies versions for the artifacts it manages, so the dependencies below do not need to repeat versions.

If a Kotlin module or dataformat module is needed, add the corresponding dependency while still letting the BOM manage its version. Do not add separate versions for individual modules unless there is a verified compatibility reason.

### 4.3. Using the Jackson BOM with Gradle

With Gradle Groovy DSL:

~~~groovy
dependencies {
    implementation platform("com.fasterxml.jackson:jackson-bom:$jacksonVersion")

    implementation "com.fasterxml.jackson.core:jackson-databind"
    implementation "com.fasterxml.jackson.datatype:jackson-datatype-jsr310"
    implementation "com.fasterxml.jackson.datatype:jackson-datatype-jdk8"
}
~~~

Declare the version centrally, for example in gradle.properties:

~~~properties
jacksonVersion=2.x.y
~~~

If the module needs XML, add:

~~~groovy
implementation "com.fasterxml.jackson.dataformat:jackson-dataformat-xml"
~~~

The BOM helps Gradle apply the same version set across Jackson artifacts in the dependency graph. If the project uses a version catalog or convention plugins to manage dependencies, integrate the BOM into the existing mechanism rather than creating a second parallel version management location.

### 4.4. When Spring Boot manages dependencies

In a Spring Boot application, prefer dependency management provided by Spring Boot. Standard web starters already place Jackson on the classpath, and default configuration usually already supports common data types through the appropriate modules.

Example:

~~~groovy
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-web"
}
~~~

If the project needs an additional module not included in the starter, add that module's dependency and let Spring Boot manage the compatible version.

~~~groovy
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-web"
    implementation "com.fasterxml.jackson.dataformat:jackson-dataformat-xml"
}
~~~

Do not let Spring Boot manage Jackson while simultaneously forcing certain Jackson artifacts to another version without compatibility testing. If Jackson must be upgraded independently of Boot's managed version, inspect the entire artifact suite, Spring Boot version, starters, and integration tests before making the change.

## 5. Registering modules on ObjectMapper

Having the dependency is the first step. The mapper must actually receive the module for the module's serializers and deserializers to be used.

### 5.1. Explicit registration

In a standalone Java application using Jackson 2.x, modules can be registered when building JsonMapper:

~~~java
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jdk8.Jdk8Module;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

public final class JacksonConfiguration {

    private JacksonConfiguration() {
    }

    public static JsonMapper createMapper() {
        return JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .addModule(new Jdk8Module())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
            .build();
    }
}
~~~

Explicit registration makes it clear to readers which data types the mapper supports. It also makes configuration highly deterministic, easy to review, and easy to test.

In the example, WRITE_DATES_AS_TIMESTAMPS is disabled so dates and times are represented as strings rather than timestamps/arrays depending on the type. The application must still agree on timezone, precision, and format in its API contract.

### 5.2. Automatic module discovery

Jackson 2.x provides module discovery via Java ServiceLoader:

~~~java
ObjectMapper mapper = new ObjectMapper();
mapper.findAndRegisterModules();
~~~

This approach can automatically find modules declaring service providers on the classpath. It is convenient when an application has many modules and accepts library discovery behavior.

However, auto-discovery makes mapper behavior dependent on whatever dependencies happen to be on the classpath. When a new library is added, the set of discovered modules can change. When clear, predictable configuration is needed, register modules explicitly.

Do not mix auto-discovery and duplicate registration across multiple mechanisms without understanding how Jackson handles registration. Pick one consistent strategy per mapper.

### 5.3. Registering modules in Spring Boot

In Spring Boot, applications usually use the ObjectMapper created by auto-configuration. Spring Boot and Jackson builders have integration mechanisms to register compatible modules present on the classpath and Module beans declared in the context.

If you only need a standard module, you can usually declare the dependency and let existing Boot configuration handle it. If additional configuration is needed, use Jackson2ObjectMapperBuilderCustomizer or declare Module beans appropriate to the Spring Boot version in use.

Example of registering a custom module as a bean:

~~~java
import com.fasterxml.jackson.databind.module.SimpleModule;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JacksonModuleConfiguration {

    @Bean
    public SimpleModule applicationJacksonModule() {
        SimpleModule module = new SimpleModule("application-module");

        // Register serializers/deserializers for custom data types.
        // module.addSerializer(...);
        // module.addDeserializer(...);

        return module;
    }
}
~~~

This is a skeleton example illustrating where registration goes. When a module has real serializers/deserializers, register them in this bean or package them into a dedicated Module.

Do not arbitrarily instantiate a new ObjectMapper inside a controller or service. If Spring uses mapper A to read requests while business code instantiates mapper B, two parts of the same application can behave differently.

### 5.4. Configuring the mapper before use

ObjectMapper can be used concurrently once configuration is complete. Therefore, register modules, features, naming strategies, and mix-ins before the mapper begins handling requests.

Avoid code like:

~~~java
ObjectMapper mapper = sharedMapper;

// Another thread may be using the mapper at this moment.
mapper.registerModule(new JavaTimeModule());
~~~

Mutating configuration after a mapper has been shared can cause unpredictable behavior across threads or processing runs. If a different configuration is needed, create a separate mapper with a clear rule set rather than mutating a shared mapper at runtime.

## 6. Verifying that a module actually works

Do not only verify that the dependency resolved cleanly. Test serialization and deserialization behavior for the data type the module was added for.

Example test for JavaTimeModule:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.LocalDate;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

class JacksonModuleTest {

    @Test
    void shouldSerializeAndDeserializeLocalDate() throws Exception {
        ObjectMapper mapper = JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .build();

        LocalDate original = LocalDate.of(2026, 11, 12);

        String json = mapper.writeValueAsString(original);
        LocalDate restored = mapper.readValue(json, LocalDate.class);

        assertEquals(original, restored);
    }
}
~~~

For real APIs, test DTOs instead of testing only a scalar. For example, test a request containing LocalDate, Instant, and Optional to confirm the whole contract works as expected.

Cases should include:

- Valid values and boundary values.
- Missing fields, null fields, and Optional.empty().
- Dates/times with different timezones or offsets.
- Legacy JSON that must remain readable after version upgrades.
- Unknown fields if the contract allows extensibility.
- Payloads with wrong types or formats must be handled explicitly.

For dataformat modules, test both round-trip conversion and format-specific characteristics. XML requires testing namespaces/attributes if used by the contract; CSV requires testing quotes, delimiters, and newlines; YAML requires testing data types and nested structures.

## 7. Diagnosing dependency and registration errors

### 7.1. Java 8 date/time type not supported error

A common message states that Jackson cannot find a serializer/deserializer for a type such as LocalDate or Instant.

Common causes are:

- jackson-datatype-jsr310 has not been added.
- The dependency exists, but the mapper being used did not register JavaTimeModule.
- The application creates an ObjectMapper manually, bypassing Spring Boot configuration.
- Multiple different ObjectMappers exist in the same application.

How to resolve:

1. Inspect the dependency tree.
2. Identify which ObjectMapper is actually being used.
3. Register JavaTimeModule or fix framework configuration.
4. Add tests for DTOs containing date/time types.

### 7.2. NoSuchMethodError or class compatibility errors

These errors usually relate to Jackson artifact versions being out of sync or a transitive dependency pulling in a different version.

How to resolve:

- Inspect jackson-core, jackson-annotations, jackson-databind, and modules in use.
- Use a BOM or dependency management to align them.
- Find the direct or transitive dependency forcing another version.
- Avoid arbitrary exclusions or overrides before understanding the dependency graph.

Maven:

~~~bash
mvn dependency:tree
~~~

Gradle:

~~~bash
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
~~~

You can run dependencyInsight for other artifacts to locate the conflicting module. On Windows, use gradlew.bat instead of ./gradlew.

### 7.3. Dependency exists but Spring Boot does not use the module

Confirm whether the code injects the Spring-managed ObjectMapper or creates a new mapper with new ObjectMapper(). Check customizer configurations, Module beans, and excluded auto-configurations.

A frequent mistake is declaring the module properly yet calling a manual mapper created inside a utility class. That manual mapper does not automatically inherit Spring Boot's full configuration.

### 7.4. Serializer is overridden or output differs from expectations

If multiple modules register serializers for the same data type, registration order and how modules are configured can affect the outcome. Check:

- Do multiple modules register a serializer for the same type?
- Are any custom serializers or mix-ins interfering?
- Which builder created the mapper?
- Is auto-discovery picking up unexpected modules?
- Are there multiple ObjectMappers with different configurations?

Keep a single central configuration point and write tests expressing the expected JSON. Do not fix issues by adding another module via trial and error.

## 8. Principles to maintain in a project

1. **Add modules only for specific needs.** Add the corresponding module for the data types that need support.
2. **Centralize version management.** Use the Jackson BOM or Spring Boot dependency management; avoid version skew across core, databind, and modules.
3. **Use consistent mappers.** Components sharing a contract should use consistent ObjectMapper configurations.
4. **Register modules before use.** Do not mutate a shared mapper's configuration after concurrent processing begins.
5. **Separate custom modules by responsibility.** Serializers only define data representation; business logic belongs in services/domain.
6. **Do not serialize entities carelessly.** Prefer DTOs; use Hibernate modules only when proxy and lazy-loading impacts are understood.
7. **Test contracts.** Test input/output JSON before and after changing modules or upgrading versions.
8. **Inspect the dependency graph on errors.** Runtime errors can originate from a transitive dependency rather than the direct dependency just declared.

## 9. Workflow for adding a new module

Suppose a new DTO adds an Instant field and the application currently cannot handle this type. The workflow should proceed as follows:

~~~text
Identify data type needing support
              |
              v
Identify corresponding module
              |
              v
Add dependency
              |
              v
Verify BOM / dependency version
              |
              v
Register on active ObjectMapper
              |
              v
Write serialize + deserialize tests
              |
              v
Run API integration tests
              |
              v
Confirm JSON matches contract
~~~

In this example, the needed module is JavaTimeModule from the jackson-datatype-jsr310 artifact. If Spring Boot already manages and registers the appropriate module, creating a mapper or registering it manually may be unnecessary. In a standalone Java application, add the dependency and register the module explicitly or via the chosen discovery mechanism.

When upgrading Jackson versions, apply a similar workflow across the entire dependency graph: identify the target version, check the BOM and modules, run contract tests, and then deploy. Upgrading a single artifact while related artifacts remain on older versions easily produces hard-to-trace bugs.

## 10. Selection summary

A Java application does not need every Jackson module installed. The module set should reflect the data types and formats the application actually exchanges.

- Use JavaTimeModule for java.time.
- Use Jdk8Module for Optional and supported JDK 8 types.
- Use KotlinModule for Kotlin models on the JVM.
- Use dataformat modules when XML, YAML, CSV, or corresponding formats are needed.
- Use custom modules when domain-specific types require a centralized representation contract.
- Use a BOM or Spring Boot dependency management to keep artifacts compatible.
- Verify that the running mapper has received the module and test real JSON payloads.

Proper module management allows Jackson to scale to requirements while keeping the dependency graph readable, ObjectMapper behavior consistent, and data contracts free from unexpected changes.
