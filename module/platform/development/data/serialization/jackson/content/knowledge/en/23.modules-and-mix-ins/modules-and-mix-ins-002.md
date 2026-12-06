# Managing Module Names, Versions, and Registration Order

Jackson Databind extends `ObjectMapper` through modules. A module can register serializers, deserializers, key serializers, key deserializers, mix-ins, abstract type mappings, modifiers, or other integration components. When an application has multiple modules, naming, version management, and registration order directly affect the final mapper configuration.

A module should be treated as a configuration unit with a stable identity. The module name helps identify the module and supports duplicate registration detection; the version describes the module's release; registration order determines how extensions participate together during serialization/deserialization. If configuration is unclear, a module may be ignored due to duplicate IDs, an intended serializer may not be selected, or development and production environments may produce different JSON.

## 1. What Are Modules Used for in Jackson?

`Module` is Jackson Databind's extension point. Instead of configuring individual serializers directly on `ObjectMapper`, an application can group multiple extensions into a module and register them once.

For example, a module can provide:

- Serializers for business types such as `Money`, `PhoneNumber`, or `UserId`.
- Deserializers for custom data types.
- Key serializers/deserializers for non-`String` `Map` keys.
- Abstract type mappings, such as mapping an interface to a default implementation.
- `BeanSerializerModifier` or `BeanDeserializerModifier` to customize serializer/deserializer creation for beans.
- Annotation introspectors or other extensions supported through `SetupContext`.

Some common modules in the Jackson ecosystem:

| Module | Common Purpose |
|---|---|
| `jackson-datatype-jsr310` | Supports `java.time` types such as `Instant`, `LocalDate`, `OffsetDateTime` |
| `jackson-datatype-jdk8` | Supports certain JDK 8 types such as `Optional` |
| `jackson-module-parameter-names` | Reads constructor parameter names where applicable |
| `jackson-module-kotlin` | Supports Kotlin data classes, constructors, and nullability |
| Hibernate datatype module | Handles certain Hibernate proxies and persistent collections |
| Application-created `SimpleModule` | Registers business serializers/deserializers and extensions |

A module is not a separate `ObjectMapper`. Multiple modules can be registered on the same mapper to combine capabilities. Therefore, you need to control which modules are loaded, which versions are used, and which module has the authority to provide extensions when conflicts occur.

## 2. Modules Have a Name and a Version

Jackson's base `Module` API provides identifying information such as:

- `getModuleName()`: the module name.
- `version()`: version information as `com.fasterxml.jackson.core.Version`.
- `getTypeId()`: the ID used to identify the module when checking for duplicate registrations; by default this is often based on the module name, though implementations can customize it.
- `setupModule(SetupContext)`: where the module registers extensions with the mapper.

Module name and version serve different roles:

- **Name/ID** identifies a kind of module during registration.
- **Version** describes the release version of the module.
- **Dependency version** managed by Maven/Gradle determines which artifact is actually placed on the classpath.

Version metadata inside a module does not replace dependency versions and does not automatically guarantee binary compatibility. A module may report version `1.2.0`, yet if the Jackson Databind artifact on the classpath is incompatible with that module, the application can still encounter linkage or runtime errors.

## 3. Naming SimpleModule

For simple extensions, `SimpleModule` is usually the easiest way to register serializers/deserializers:

```java
import com.fasterxml.jackson.databind.module.SimpleModule;

SimpleModule moneyModule = new SimpleModule("money-module");
moneyModule.addSerializer(Money.class, new MoneySerializer());
moneyModule.addDeserializer(Money.class, new MoneyDeserializer());
```

Provide an explicit and stable name instead of leaving the module unnamed. Names such as `money-module`, `legacy-date-module`, or `partner-api-module` help readers understand the purpose and help detect registering the same module multiple times.

If you need to provide version metadata for the module:

```java
import com.fasterxml.jackson.core.Version;
import com.fasterxml.jackson.databind.module.SimpleModule;

SimpleModule moneyModule = new SimpleModule(
        "money-module",
        Version.unknownVersion()
);
```

`Version.unknownVersion()` is suitable when the module is purely internal application configuration without independent version metadata. For separately published libraries/modules, provide the actual version corresponding to the artifact.

Example using `VersionUtil` to create metadata:

```java
import com.fasterxml.jackson.core.Version;
import com.fasterxml.jackson.core.util.VersionUtil;

Version moduleVersion = VersionUtil.parseVersion(
        "1.4.0",
        "com.example",
        "money-module"
);

SimpleModule moneyModule = new SimpleModule("money-module", moduleVersion);
```

Do not use version metadata to represent the Jackson Databind version if it is not the module's own version. The business module version and the Jackson version are two separate pieces of information.

## 4. Creating a Custom Module Class When Advanced Configuration Is Needed

If you only register serializers/deserializers, `SimpleModule` is sufficient. When more logic is needed in `setupModule`, you can create a class extending `SimpleModule` or `Module`.

Example of a business module:

```java
public final class MoneyModule extends SimpleModule {
    public MoneyModule() {
        super("money-module");

        addSerializer(Money.class, new MoneySerializer());
        addDeserializer(Money.class, new MoneyDeserializer());
        addKeySerializer(CurrencyCode.class, new CurrencyCodeKeySerializer());
        addKeyDeserializer(CurrencyCode.class, new CurrencyCodeKeyDeserializer());
    }
}
```

Then the mapper only needs:

```java
ObjectMapper mapper = JsonMapper.builder()
        .addModule(new MoneyModule())
        .build();
```

Packaging related extensions in a module gives the application a clear configuration point. When upgrading or changing serialization rules, you can inspect this module instead of hunting through scattered registration calls.

For complex modules, consider splitting by responsibility: date/time module, money types module, partner integration module. An overly large module can force applications that only need a small extension to pull in unrelated configurations.

## 5. Managing Jackson Versions with BOM

Jackson Databind, Core, Annotations, and datatype modules generally share a version relationship. Mixing artifacts from incompatible version lines can cause compile errors, `NoSuchMethodError`, `NoClassDefFoundError`, or differing behavior across environments.

With Maven, you can use the Jackson BOM to manage versions consistently:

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
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.datatype</groupId>
        <artifactId>jackson-datatype-jsr310</artifactId>
    </dependency>
</dependencies>
```

With Gradle:

```kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:$jacksonVersion"))
    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("com.fasterxml.jackson.datatype:jackson-datatype-jsr310")
}
```

Letting the BOM manage versions ensures Jackson artifacts are chosen from the same release line. If a framework like Spring Boot already manages Jackson through its own dependency management, follow the framework's BOM/version set or override intentionally; avoid adding another BOM without checking the entire dependency graph.

### 5.1. Do Not Mix Module Versions Arbitrarily

A common mistake is having Databind at a new version while `JavaTimeModule` or the Hibernate module is at an old version. Compiling successfully does not guarantee all runtime APIs are compatible.

Inspect the dependency tree:

```bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Or inspect why a specific version was selected:

```bash
./gradlew dependencyInsight \
  --dependency jackson-databind \
  --configuration runtimeClasspath
```

When upgrading Jackson, check both modules declared directly by the application and modules pulled in transitively by frameworks or other libraries.

## 6. How Should Business Module Versions Be Tracked?

If an application publishes a module shared across multiple services, the module's version should reflect contract changes and compatibility.

For example:

| Module Change | How to Think About Versioning |
|---|---|
| Adding a serializer for a new type without changing existing behavior | Can be a compatible/additive change |
| Changing the output format of a type already used by consumers | Can be a breaking change |
| Changing type IDs, field names, or date/time formats | Typically a contract change requiring migration |
| Removing an old deserializer or legacy format | May break reading previously stored data |
| Upgrading Jackson dependencies without changing contracts | A dependency change; still requires runtime compatibility testing |

Not every application needs custom version metadata for every `SimpleModule`. However, if a module is published as a library, manage the artifact version according to the organization's release policy, publish the compatible Jackson version range, and test against supported versions.

## 7. Registering Modules on ObjectMapper

The most direct way is registering each module explicitly:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());
mapper.registerModule(new Jdk8Module());
mapper.registerModule(new MoneyModule());
```

Or using the builder:

```java
ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .addModule(new Jdk8Module())
        .addModule(new MoneyModule())
        .build();
```

The builder helps group modules and features into a single configuration phase before the mapper is used. This makes configuration easier to read and test, and reduces the risk of another place registering additional modules after the application starts handling requests.

If the mapper is created in Spring, register modules in a centralized configuration or use the auto-configuration mechanism provided by the framework. Avoid creating multiple independent mappers with different modules for the same API category unless there is a clear purpose.

## 8. Module Registration Order Can Affect Results

Modules can register extensions of the same kind, for example two modules both providing a serializer for `Money`. In that case, registration order can affect which extension is selected.

Example with two modules:

```java
SimpleModule compactMoneyModule = new SimpleModule("compact-money-module");
compactMoneyModule.addSerializer(Money.class, new CompactMoneySerializer());

SimpleModule verboseMoneyModule = new SimpleModule("verbose-money-module");
verboseMoneyModule.addSerializer(Money.class, new VerboseMoneySerializer());
```

Mapper configuration:

```java
ObjectMapper mapper = JsonMapper.builder()
        .addModule(compactMoneyModule)
        .addModule(verboseMoneyModule)
        .build();
```

Both serializers target `Money`. The result depends on the lookup mechanism and extension point used by the modules; do not deduce a universal "last module always wins" rule for every extension type. Serializer providers, deserializer providers, modifiers, mix-ins, and annotations may have different precedence rules.

When two modules conflict, clarify:

1. Which module actually needs to own that type/property?
2. Can the logic be consolidated into a single serializer/module?
3. Are there annotations or mix-ins providing a separate serializer?
4. Is the extension added via `SimpleModule`, a modifier, or another mechanism?
5. What is the actual output when registered in the intended order?

If order matters, document the registration order in centralized configuration and add tests verifying the JSON output. Do not rely on accidental ordering from the classpath or `ServiceLoader`.

## 9. Avoiding Serializer and Deserializer Conflicts

Example of two modules both registering a serializer for one class:

```java
SimpleModule moduleA = new SimpleModule("module-a");
moduleA.addSerializer(Money.class, new MoneySerializerA());

SimpleModule moduleB = new SimpleModule("module-b");
moduleB.addSerializer(Money.class, new MoneySerializerB());
```

If the application registers both, you must determine which serializer represents the final contract. A simple test should serialize a sample `Money` and verify the shape/type/value expected by the API.

Similarly for deserializers: two modules may register different ways of reading the same type. This is especially dangerous if one module accepts an old format while the other enforces a new format.

Do not use multiple overlapping modules as an implicit fallback mechanism. If supporting an older payload version is required, implement explicit compatibility logic inside the deserializer or select a reader based on the contract version.

## 10. Module ID and Duplicate Registration Detection

Jackson has a mechanism to recognize already-registered modules based on their type ID. For modules with duplicate IDs, `MapperFeature.IGNORE_DUPLICATE_MODULE_REGISTRATIONS` controls whether duplicate registrations are skipped. When this feature is enabled, a module whose type ID has already appeared will normally not be set up a second time.

Example:

```java
SimpleModule first = new SimpleModule("money-module");
first.addSerializer(Money.class, new MoneySerializer());

SimpleModule second = new SimpleModule("money-module");
second.addSerializer(Money.class, new AlternativeMoneySerializer());

ObjectMapper mapper = JsonMapper.builder()
        .addModule(first)
        .addModule(second)
        .build();
```

Both modules have the same name/ID. With duplicate registration detection enabled, the second registration may be ignored. Therefore, do not create multiple modules with different configurations sharing the same name and expect the later module to override the earlier one.

A module name should reflect the identity of the module, not an arbitrary repeated string. If two modules are independent, give them distinct IDs. If they are two versions of the same module, choose a single compatible version for the mapper rather than registering both simultaneously.

Do not disable `IGNORE_DUPLICATE_MODULE_REGISTRATIONS` just to force duplicate registration without understanding the side effects. Setting up the same module multiple times can register duplicate extensions, produce unpredictable lookup ordering, or cause differences across mapper initializations.

### 10.1. Modules Without an Explicit ID

If a module does not provide a name/type ID, duplicate detection may not behave as expected. For custom modules or `SimpleModule`, provide an explicit name. If special ID behavior is needed, consider overriding `getTypeId()` according to the API of your Jackson version.

### 10.2. Module Name Is Not the Version

Do not rename a module on every patch version just to bypass duplicate detection. The module ID identifies the module; version metadata describes the release. If the same module is registered twice from two different dependency versions, that is a dependency/classpath issue to resolve, not something to hide behind two different names.

## 11. Auto-Discovering Modules with ServiceLoader

Jackson supports discovering modules published via Java `ServiceLoader`. You can use:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.findAndRegisterModules();
```

Or discover the list of modules and register them:

```java
List<Module> modules = ObjectMapper.findModules();

ObjectMapper mapper = new ObjectMapper();
mapper.registerModules(modules);
```

This is convenient when the classpath contains modules that declare service provider metadata. However:

- Not every module is automatically discovered in all packaging setups.
- Custom modules must properly declare the provider if they are meant to be found by `ServiceLoader`.
- Results depend on the classpath/module path and packaging environment.
- The order of modules found via discovery should not be treated as a stable contract.
- If multiple modules have conflicting extensions, discovery can produce different results across environments.

For applications requiring deterministic configuration, explicit module registration in order at a single location is usually easier to control. Use discovery when a plugin system genuinely needs auto-detection and already enforces rules controlling ordering/IDs.

## 12. Registering Modules in Spring or Other Frameworks

In Spring Boot applications, Jackson is typically configured by the framework, which provides a shared `ObjectMapper`. Creating a new mapper with `new ObjectMapper()` inside a service can lose modules or customizers registered by the framework.

A common approach is providing a `Module` bean:

```java
@Configuration
public class JacksonConfiguration {
    @Bean
    public Module moneyModule() {
        SimpleModule module = new SimpleModule("money-module");
        module.addSerializer(Money.class, new MoneySerializer());
        module.addDeserializer(Money.class, new MoneyDeserializer());
        return module;
    }
}
```

Spring Boot can automatically detect `Module` beans and register them with the auto-configured mapper depending on the framework version/configuration. Verify the mechanism of the Spring Boot version in use and avoid simultaneously registering the same module in multiple places.

If the application requires strict ordering control, use the customizer/builder mechanism supported by the framework and verify the final mapper with an integration test. Do not assume bean creation order or package scan order will yield the desired serializer order.

## 13. Mix-ins and Modules: Two Different Mechanisms That Can Work Together

A module can register mix-ins or annotation introspectors; a mix-in itself is a way to add annotations to a class whose source code the application does not own.

Example:

```java
abstract class ExternalUserMixIn {
    @JsonProperty("user_name")
    abstract String getName();
}

ObjectMapper mapper = new ObjectMapper();
mapper.addMixIn(ExternalUser.class, ExternalUserMixIn.class);
```

A mix-in changes the metadata Jackson sees for a type. A module can package this operation alongside other serializers/deserializers. If multiple places attach a mix-in to the same target class, the later configuration can replace the earlier mix-in according to the mapper API; thus it should also be managed centrally.

Annotations on classes/properties, mix-ins, and module-registered serializers can all participate in selecting how serialization works. Do not assume solely from module order that a custom serializer will always win over an annotation or vice versa in every case. Check the specific extension point and the actual output.

## 14. Module Order and Serializer Modifiers

`BeanSerializerModifier` and `BeanDeserializerModifier` intervene in how Jackson constructs serializers/deserializers for beans. Multiple modules can register modifiers of the same kind.

For example, one modifier may alter the property list before the bean serializer is created. If another module subsequently renames, removes, or modifies that list, the outcome depends on the chain of modifiers applied.

Therefore, when using modifiers:

- Keep each modifier focused on a single responsibility.
- Do not assume application order if the API/version does not guarantee it.
- Avoid having two modifiers mutate the same property in conflicting ways.
- Write integration tests with the full set of actual modules.
- If order is mandatory, organize the logic inside a single modifier or a composite module with an explicit order.

## 15. Do Not Register Modules After the Mapper Has Started Being Used

`ObjectMapper` is designed to be shared and thread-safe when configuration is completed before performing reads/writes. The mapper caches serializers/deserializers. Changing modules or features after the application has started serializing can cause unpredictable behavior or fail to apply uniformly to types that have already been cached.

Initialize the mapper in a single phase:

```text
Create JsonFactory / JsonMapper builder
             |
             v
Register modules in a defined order
             |
             v
Configure features, mix-ins, and subtypes
             |
             v
Build ObjectMapper
             |
             v
Publish mapper for application use
             |
             v
Read/write throughout application lifecycle
```

Do not register new modules per request or after the mapper has already processed data. If a different serialization behavior is needed for a single call, create an `ObjectWriter` or `ObjectReader` with dedicated configuration instead of mutating the shared mapper.

## 16. Using ObjectReader and ObjectWriter for Per-Use-Case Configuration

`ObjectReader` and `ObjectWriter` are immutable configuration objects suitable for read/write variations derived from an already configured mapper.

Example:

```java
ObjectWriter compactWriter = mapper.writer();
ObjectWriter prettyWriter = mapper.writerWithDefaultPrettyPrinter();

String compactJson = compactWriter.writeValueAsString(value);
String prettyJson = prettyWriter.writeValueAsString(value);
```

Or configuring the root type:

```java
ObjectWriter paymentWriter = mapper.writerFor(Payment.class);
ObjectReader paymentReader = mapper.readerFor(Payment.class);
```

These readers/writers are not a way to register new modules for a single request. They reuse the mapper's module configuration and add read/write options per use case. If an entirely different set of serializer modules is required, create a separate mapper during initialization and manage its lifecycle separately.

## 17. Inspecting Which Modules Are Registered

When debugging configuration, you can inspect the module IDs recorded by the mapper:

```java
Set<Object> moduleIds = mapper.getRegisteredModuleIds();
moduleIds.forEach(System.out::println);
```

The API and return type depend on the Jackson version, but in versions supporting `getRegisteredModuleIds()`, this is a useful way to confirm a module with a given ID was recorded. It does not prove that a specific serializer from the module will definitely be chosen for a property.

To verify the serializer actually works, serialize a sample object and inspect the output:

```java
String json = mapper.writeValueAsString(
        new Money("USD", new BigDecimal("12.50"))
);

JsonNode tree = mapper.readTree(json);
assertTrue(tree.isObject());
assertEquals("USD", tree.get("currency").asText());
assertTrue(tree.get("amount").isNumber());
```

If the output does not match the expected shape, check module registration, duplicate module IDs, annotations, mix-ins, serializer lookup, and the actual mapper injected into the component.

## 18. Centralized and Deterministic Configuration Example

A factory can group modules in the order chosen by the application:

```java
public final class ApplicationJsonMapper {
    private ApplicationJsonMapper() {
    }

    public static ObjectMapper create() {
        return JsonMapper.builder()
                .addModule(new JavaTimeModule())
                .addModule(new Jdk8Module())
                .addModule(new MoneyModule())
                .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
                .disable(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE)
                .build();
    }
}
```

The application uses this single factory in dependency injection configuration. Do not call `ApplicationJsonMapper.create()` repeatedly inside controllers/services because each call creates a new mapper and cache, and may lead to inconsistent configuration.

If module order matters because two modules share overlapping extensions, document the reason at the registration site and test the output for affected types. Better yet, eliminate the conflict by registering only one module responsible for that type.

## 19. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Module has no effect | Not registered, or the mapper in use is not the configured mapper | Check beans/factories and actual output |
| Second module is not set up | Duplicate module type ID with duplicate detection enabled | Use a single module for that ID; name modules properly |
| Serializer is not selected | Another extension, annotation, or mix-in interferes | Check final configuration and write property tests |
| Behavior differs between local and production | Different discovery/classpath or module order | Register explicitly and check dependency tree |
| `NoSuchMethodError` or linkage error | Incompatible Jackson artifacts/modules | Use BOM and inspect runtime dependency graph |
| Mapper changes behavior after running | Module registered or feature changed too late | Complete configuration before publishing the mapper |
| Spring uses an unexpected mapper | Creating `new ObjectMapper()` instead of injecting configured mapper | Use the mapper bean or centralized factory |
| Same module is set up multiple times | Registered from multiple config paths or module lacks clear ID | Centralize registration and give a stable module ID |
| Discovery produces nondeterministic order | Relying on `findAndRegisterModules()` when conflicts exist | Register modules explicitly in order |

## 20. Workflow for Managing Modules in an Application

When adding or upgrading modules, follow this sequence:

1. Identify which extensions a module provides and which types/properties are affected.
2. Choose a stable, unique module name within the mapper's scope and provide appropriate version metadata if the module is published separately.
3. Manage versions of Jackson Core, Databind, Annotations, and datatype modules using a BOM or the framework's dependency management.
4. Inspect the dependency tree to catch versions pulled in via transitive dependencies.
5. Register modules in a single location before the first read/write.
6. If multiple modules have overlapping extensions, resolve the conflict or document the order explicitly and test the result.
7. Do not rely on `ServiceLoader` order if serialization output must be deterministic.
8. Inspect registered module IDs if supported by the API version.
9. Test actual output of important serializers/deserializers, not merely that the module is present.
10. Run integration tests on a runtime classpath matching the deployment environment.

## 21. Key Takeaways

Modules group serializers, deserializers, and Jackson extensions into a single configuration unit. Module names/type IDs help identify modules and detect duplicate registrations; version metadata describes the module release but does not replace dependency versions. Use stable names, meaningful version metadata, and manage Jackson artifacts with a unified BOM or dependency management.

Registration order can affect results when modules provide overlapping extensions, though precedence rules depend on the specific extension point; do not mechanically apply "last module always wins." Register explicitly in one configuration phase, avoid duplicate module IDs, do not mutate the mapper after it is in use, and verify actual JSON through tests. `findAndRegisterModules()` is convenient for `ServiceLoader`, but discovery order should not be relied upon for conflicting configurations requiring determinism.
