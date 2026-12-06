# Distinguishing Explicit Registration from Module Auto-Discovery

## 1. What Are Modules Used for in Jackson?

Jackson Databind can map many common Java types without extra configuration. However, certain data types or mapping rules require dedicated extensions. A **module** is the mechanism for adding serializers, deserializers, type resolvers, mix-ins, or other configuration components to an `ObjectMapper`.

Some common modules:

| Module | Purpose |
|---|---|
| jackson-datatype-jsr310 | Supports date/time types in `java.time`, such as `Instant`, `LocalDate`, `LocalDateTime` |
| jackson-datatype-jdk8 | Supports JDK 8 types such as `Optional` |
| jackson-module-parameter-names | Supports reading constructor parameter names from compiled metadata |
| jackson-module-kotlin | Supports Kotlin features such as constructors, nullability, and data classes |
| Custom module | Registers application-specific serializers/deserializers and rules |

There are two main ways to add modules to a mapper:

1. **Explicit registration:** the application instantiates the module and calls `registerModule(...)`, `registerModules(...)`, or adds the module through a builder.
2. **Auto-discovery:** the application calls `findAndRegisterModules()`. Jackson uses Java `ServiceLoader` to locate modules declared via the Service Provider Interface (SPI) mechanism on the classpath or module path.

Both approaches can produce a mapper supporting the same data types, but they differ in transparency, controllability, and packaging requirements.

## 2. Explicit Registration Using registerModule

The most direct approach is creating an `ObjectMapper` and registering each required module:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());
~~~

After registration, the mapper can use the module's serializers/deserializers to handle `java.time` types.

Multiple modules can be registered:

~~~java
ObjectMapper mapper = new ObjectMapper();

mapper.registerModule(new JavaTimeModule());
mapper.registerModule(new Jdk8Module());
mapper.registerModule(new ParameterNamesModule());
~~~

The module classes must have corresponding dependencies on the classpath. The snippet above merely illustrates selected modules; an application does not need all three if it does not use those data types.

Explicit registration lets readers of the source code see which extensions the mapper is configured with. It also enables precise control over which modules are used in each application or data boundary.

## 3. Registering Multiple Modules Using registerModules or a Builder

If you already have a list of modules, you can register them in a single call:

~~~java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModules(
        new JavaTimeModule(),
        new Jdk8Module()
);
~~~

With `JsonMapper`, you can configure directly in the builder:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .addModule(new Jdk8Module())
        .build();
~~~

The builder is useful when you want to finish configuration before the mapper is used. An `ObjectMapper` should be completely configured before being shared across multiple threads; do not modify configuration while requests are serializing or deserializing.

You can use `JsonMapper.builder()` to set features at the same time:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
        .build();
~~~

Here, the module provides support for time types; the features govern serialization and deserialization behavior. Registering a module does not by itself decide the application's entire date/time or validation policy.

## 4. Auto-Discovery Using findAndRegisterModules

Jackson provides a convenience method:

~~~java
ObjectMapper mapper = new ObjectMapper()
        .findAndRegisterModules();
~~~

This method discovers implementations of `com.fasterxml.jackson.databind.Module` declared via Java `ServiceLoader` and registers them on the mapper.

You can visualize the process:

~~~text
ObjectMapper.findAndRegisterModules()
                 |
                 v
       ServiceLoader.load(Module)
                 |
                 v
    Find providers declared in SPI
                 |
                 v
       Instantiate discovered modules
                 |
                 v
       Register modules into mapper
~~~

Auto-discovery does not mean Jackson scans every JAR and guesses which modules are needed. A module must be properly advertised via the `ServiceLoader` mechanism and must be visible within the active classloader/module layer.

If a library only provides a `SomeModule` class without declaring an SPI provider, `findAndRegisterModules()` does not automatically know to instantiate and register that class. In that case, the application must register it explicitly or add appropriate SPI metadata if it is an application-managed library.

## 5. Java ServiceLoader and META-INF/services Files

On the classpath, Java `ServiceLoader` typically looks for providers through files in the directory:

~~~text
META-INF/services/
~~~

For Jackson `Module`, the service file name is:

~~~text
META-INF/services/com.fasterxml.jackson.databind.Module
~~~

The file lists the fully qualified class name of each module provider, one provider per line:

~~~text
com.example.jackson.AuditModule
com.example.jackson.LegacyFormatModule
~~~

Listed classes must satisfy `ServiceLoader` provider instantiation rules, typically a public class with a no-argument constructor when declaring providers by class name.

Example custom module:

~~~java
package com.example.jackson;

import com.fasterxml.jackson.databind.module.SimpleModule;

public class AuditModule extends SimpleModule {
    public AuditModule() {
        super("audit-module");
        addSerializer(
                AuditEvent.class,
                new AuditEventSerializer()
        );
    }
}
~~~

When the JAR containing `AuditModule` is packaged with the service file above, the application can discover the module via `findAndRegisterModules()` without directly writing `new AuditModule()` in mapper configuration.

If the provider lives inside a Java Platform Module System (JPMS) module, the module can advertise the service using a `provides` directive in `module-info.java`, for example:

~~~java
provides com.fasterxml.jackson.databind.Module
        with com.example.jackson.AuditModule;
~~~

`ServiceLoader` must still see the provider module in the active module layer. Merely writing `provides` in source while packaging or running with the wrong module path can still cause discovery to fail.

## 6. Writing a Custom Module to Register a Serializer

`SimpleModule` is a convenient class when a module primarily needs to add serializers/deserializers for specific types.

Example serializer:

~~~java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.JsonSerializer;
import com.fasterxml.jackson.databind.SerializerProvider;

import java.io.IOException;

public class AuditEventSerializer extends JsonSerializer<AuditEvent> {
    @Override
    public void serialize(
            AuditEvent value,
            JsonGenerator generator,
            SerializerProvider provider
    ) throws IOException {
        generator.writeStartObject();
        generator.writeStringField("eventId", value.getId());
        generator.writeStringField("action", value.getAction());
        generator.writeEndObject();
    }
}
~~~

Module registering the serializer:

~~~java
public class AuditModule extends SimpleModule {
    public AuditModule() {
        super("audit-module");
        addSerializer(
                AuditEvent.class,
                new AuditEventSerializer()
        );
    }
}
~~~

Explicit registration:

~~~java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new AuditModule());
~~~

Or automatic registration if the module's JAR has SPI metadata:

~~~java
ObjectMapper mapper = new ObjectMapper()
        .findAndRegisterModules();
~~~

Both mappers can use the same `AuditEventSerializer`. The difference lies in how the application locates and instantiates `AuditModule`, not in how the serializer writes JSON.

If the module requires deeper customization, you can extend `Module` and implement `setupModule(...)`. `SimpleModule` suits common serializer/deserializer registrations; complex modules can use `SetupContext` to integrate other Jackson components.

## 7. Comparing the Two Registration Approaches

| Criterion | Explicit Registration | Auto-Discovery |
|---|---|---|
| Invocation | `registerModule`, `registerModules`, builder `addModule` | `findAndRegisterModules` |
| Module source | Application configuration code creates/selects modules | `ServiceLoader` and SPI metadata |
| Code visibility | High; the module list appears directly in configuration | Lower; must inspect dependencies and service metadata |
| Control over module set | Precise, easy to restrict | Depends on providers visible at runtime |
| Ordering | Application actively orders the calls | Depends on discovery process and provider ordering |
| Packaging | No service descriptor needed for directly instantiated modules | Requires proper provider declaration |
| Best suited for | Applications needing stable, explicit configuration | Applications/plugins wanting to auto-detect installed modules |

Neither approach is universally right for every system. If the mapper is a critical part of the API contract, explicit registration usually keeps configuration readable and reproducible. If the application is designed as a plugin platform, discovery can reduce configuration edits whenever a new provider is added.

## 8. Registration Order and Module Conflicts

Modules can register serializers, deserializers, modifiers, or configurations affecting the same Java type. If two modules both customize one type, registration order can affect which component is used.

With explicit registration, order is directly visible:

~~~java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new BaseFormatModule());
mapper.registerModule(new ApplicationOverrideModule());
~~~

If `ApplicationOverrideModule` is intended to replace a previously registered serializer, verify the precedence behavior of the extension kind in use and test the result. Do not assume every module type follows the same override rules.

With auto-discovery, do not rely on an undocumented order to resolve conflicts. If two modules must be applied in a specific order, explicit registration is easier to control.

Jackson includes detection for some duplicate module registrations based on the module's type ID and the `MapperFeature.IGNORE_DUPLICATE_MODULE_REGISTRATIONS` setting. Whether a duplicate registration is skipped also depends on whether the module provides an appropriate type ID. Therefore, do not call `registerModule` repeatedly expecting the later call to always replace the earlier configuration.

A mapper should have a single clear module configuration. If different behavior is needed for an API or payload type, consider creating a separate fully configured mapper rather than mutating the shared mapper after the application starts handling requests.

## 9. Special Note Regarding JavaTimeModule

`JavaTimeModule` is the standard module for handling `java.time` types. Register it explicitly:

~~~java
ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JavaTimeModule());
~~~

Do not assume `findAndRegisterModules()` will reliably auto-discover `JavaTimeModule`. `JavaTimeModule` documentation notes that this module does not support auto-registration in the usual way since Jackson 2.10 due to the legacy `JSR310Module`; explicit registration is recommended.

This illustrates an important principle: having a dependency on the classpath does not guarantee every module is automatically discovered by `ServiceLoader`. Check the documentation of the specific module and test the mapper in the actual runtime environment.

After registration, features such as `WRITE_DATES_AS_TIMESTAMPS` still determine the date/time output format. The module provides type mapping capability; mapper features and annotations decide the specific policy.

## 10. Aligning Module Versions with Jackson Databind

Jackson modules are typically released in version lines aligned with Jackson Core and Databind. Mixing mismatched versions can cause binary linkage errors, `NoSuchMethodError`, `NoClassDefFoundError`, or incompatible behavior.

With Maven, you can use the Jackson BOM to manage versions consistently:

~~~xml
<properties>
    <jackson.version>2.17.2</jackson.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>2.17.2</version>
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
~~~

The version in the example only illustrates how to use the BOM, not a recommendation for the latest version. Use the version line selected by your project and ensure Jackson modules are compatible with one another.

In Gradle, you can use the platform BOM:

~~~kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:2.17.2"))
    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("com.fasterxml.jackson.datatype:jackson-datatype-jsr310")
}
~~~

If a framework already manages Jackson versions, follow that framework's BOM or dependency management. Do not add a separate module version that skews the artifacts the framework uses.

## 11. Reasons Auto-Discovery May Fail to Find a Module

If you call `findAndRegisterModules()` but a module does not behave as expected, check in order:

1. **Missing dependency:** the module JAR is absent from the runtime classpath or module path.
2. **Missing SPI descriptor:** the custom module lacks `META-INF/services/com.fasterxml.jackson.databind.Module`.
3. **Wrong provider name:** the line in the service file is not the fully qualified class name or the class does not exist.
4. **Provider instantiation failure:** the provider fails `ServiceLoader` rules or its constructor throws an error.
5. **Classloader cannot see provider:** a plugin environment, application server, or container uses a separate classloader.
6. **Metadata lost during packaging:** shading/uber-JAR tools overwrite or fail to merge service descriptor files.
7. **Module does not support discovery:** some modules require explicit registration.
8. **Mapper is not the one actually used:** the framework may create and manage a different `ObjectMapper` instance than the one the application just configured.

Especially with shaded JARs, multiple dependencies can contribute content to the same service file. Build configuration must merge service descriptors rather than keeping only the last file. If a provider's descriptor is lost, auto-discovery cannot find that provider.

## 12. When Should You Choose Explicit Registration?

Explicit registration is suitable when:

- The API needs readable and reproducible mapper configuration.
- Only an approved set of modules is allowed to participate in deserialization.
- Module application order affects serializers/deserializers.
- A module does not advertise SPI or requires custom constructor parameters.
- The application needs clear control over which modules are enabled in each environment.
- You need to prevent a new dependency from accidentally adding modules to a shared mapper.

Centralized configuration example:

~~~java
public final class JsonConfiguration {
    private JsonConfiguration() {
    }

    public static ObjectMapper createMapper() {
        return JsonMapper.builder()
                .addModule(new JavaTimeModule())
                .addModule(new Jdk8Module())
                .build();
    }
}
~~~

The module list becomes an explicit part of application configuration. When upgrading or adding a module, changes are reviewed in a single place.

## 13. When Should You Choose Auto-Discovery?

Auto-discovery is suitable when the application is designed to be extended via plugins or module providers:

- The application does not know all installed modules at build time.
- Plugins package their own modules and SPI descriptors.
- Runtime classloader/module layers are explicitly managed.
- There are no ordering conflicts among discovered modules.
- Adding a new provider is a supported part of the architecture.

Example:

~~~java
ObjectMapper mapper = new ObjectMapper()
        .findAndRegisterModules();
~~~

If the system needs to record exactly which modules were discovered, you can inspect the provider list via `ObjectMapper.findModules()` in a diagnostic tool. This is a discovery operation; the application can then explicitly register the inspected list if ordering control is needed.

Do not use auto-discovery merely because the call is shorter. You need to know which JARs are allowed to supply modules and how those modules affect how the application reads data.

## 14. Is a Mix-in a Module?

Mix-ins and modules are related but are not the same concept:

- **Mix-in:** supplies annotations from another class so Jackson applies them to a target type without modifying the target class.
- **Module:** a configuration unit that can register serializers, deserializers, mix-ins, and other extension components with a mapper.

Mix-ins can be registered directly:

~~~java
mapper.addMixIn(
        ThirdPartyUser.class,
        ThirdPartyUserMixin.class
);
~~~

This call is explicit configuration on the mapper. Jackson does not scan the classpath for every class whose name ends with `Mixin`. If you want a module to provide a mix-in, the module must perform that registration during module setup.

Example mix-in:

~~~java
abstract class ThirdPartyUserMixin {
    @JsonProperty("display_name")
    abstract String getDisplayName();
}
~~~

After registration, Jackson uses annotations on the mix-in as additional metadata for `ThirdPartyUser`, while the external library class source code remains untouched.

## 15. Testing the Mapper After Module Registration

Do not only test that `registerModule` or `findAndRegisterModules` runs without throwing an exception. Verify the actual behavior provided by the module.

Java Time test example:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.junit.jupiter.api.Test;

import java.time.LocalDate;

import static org.junit.jupiter.api.Assertions.*;

class ModuleRegistrationTest {
    @Test
    void explicitRegistrationSupportsJavaTime() throws Exception {
        ObjectMapper mapper = JsonMapper.builder()
                .addModule(new JavaTimeModule())
                .build();

        LocalDate date = LocalDate.of(2025, 3, 8);
        String json = mapper.writeValueAsString(date);

        LocalDate restored = mapper.readValue(json, LocalDate.class);
        assertEquals(date, restored);
    }
}
~~~

For a custom module, verify the registered serializer or deserializer:

~~~java
@Test
void customModuleUsesRegisteredSerializer() throws Exception {
    ObjectMapper mapper = new ObjectMapper()
            .registerModule(new AuditModule());

    String json = mapper.writeValueAsString(
            new AuditEvent("E-1", "created")
    );

    JsonNode tree = mapper.readTree(json);
    assertEquals("E-1", tree.path("eventId").asText());
    assertEquals("created", tree.path("action").asText());
}
~~~

With auto-discovery, tests must run against the actual artifact/runtime the application deploys. If tests only run in the IDE while the packaged JAR loses service descriptors, production behavior can differ.

Cases to test:

| Case | What to Verify |
|---|---|
| Explicit registration | The selected module actually changes mapper behavior |
| Auto-discovery | `ServiceLoader` sees the provider at runtime |
| Missing SPI descriptor | The module is not assumed to be auto-discovered |
| Two modules customizing the same type | Output matches the designed registration order |
| Module version upgrade | Mapper still serializes/deserializes properly |
| Mix-in | Annotations on the mix-in are applied to the target type |
| Framework-managed mapper | The configured mapper is the mapper the application actually uses |

## 16. Common Mistakes

### Thinking Adding a Dependency Is Enough

A dependency only places the module classes on the runtime classpath. Auto-discovery also needs provider metadata; explicit registration needs a configuration call. Some modules also require explicit registration according to their own documentation.

### Using findAndRegisterModules Without Checking Providers

This method only finds modules that `ServiceLoader` can see and that have been declared. Modules lacking an SPI descriptor will not be automatically added to the mapper.

### Registering Modules After the Mapper Has Been Used

Configure the mapper before sharing it across threads or starting to process requests. Changing configuration after the mapper is active can make behavior between requests unpredictable.

### Mixing Jackson Versions

A module incompatible with the Databind/Core version can cause runtime errors. Use a BOM or the framework's dependency management to align versions.

### Assuming Every Module Can Be Auto-Discovered

Check the module documentation. `JavaTimeModule` is an example where explicit registration is recommended by the module since Jackson 2.10.

### Allowing Unnecessary Modules into the Mapper

Auto-discovery can make the module set depend on runtime dependencies. With untrusted data, control which serializers/deserializers and subtypes the mapper is permitted to use.

### Confusing Mix-ins with Service Providers

A mix-in class is not automatically discovered by `ServiceLoader` simply by being on the classpath. It must be registered directly or registered by a module.

## 17. Selection and Troubleshooting Workflow

When configuring a mapper, you can follow this sequence:

1. List the Java types the application needs to serialize/deserialize.
2. Identify which module provides support for each type.
3. Read each module's documentation to see whether it supports auto-registration or requires explicit registration.
4. If deterministic configuration is required, register explicitly in the chosen order.
5. If using plugin discovery, verify SPI descriptors or JPMS `provides` in the runtime artifact.
6. Align Jackson versions using a BOM or dependency management.
7. Write tests confirming serializer/deserializer behavior, not just that mapper initialization succeeds.
8. Verify the actual mapper used by the framework or application.

If auto-discovery does not find a module, first verify the dependency is present at runtime, then check service metadata and classloaders. If the mapper has the module but produces wrong results, inspect serializer/deserializer conflicts, registration order, and versions.

## 18. Conclusion

Explicit registration uses `registerModule`, `registerModules`, or builder `addModule` so the application actively selects and orders Jackson extensions. Auto-discovery uses `findAndRegisterModules()` based on Java `ServiceLoader`, so modules must advertise providers via `META-INF/services/com.fasterxml.jackson.databind.Module` or JPMS service declarations and be visible to the classloader. Explicit registration fits when readable configuration, stable ordering, and a controlled module set are needed; auto-discovery fits plugin architectures with managed SPI. Always align module versions with Databind/Core, check module-specific requirements like `JavaTimeModule`, and test actual mapper behavior. Mix-ins are supplementary metadata for target types; a mix-in class itself does not automatically become a module or get auto-discovered.
