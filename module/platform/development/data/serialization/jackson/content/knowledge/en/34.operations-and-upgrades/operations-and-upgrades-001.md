# Saving Effective Configuration and Modules for Diagnostics

## 1. Why Save the Actual Jackson Configuration?

An application often does not have just a single `ObjectMapper` with default settings. A mapper can be constructed from multiple sources:

- Configuration written directly by the application.
- Modules registered manually or auto-discovered via `ServiceLoader`.
- Framework customizers such as Spring Boot.
- Annotations on DTOs, mix-ins, and naming strategies.
- Serialization/deserialization features, coercion, and null policies.
- Dedicated configuration for `JsonFactory`, parser, and generator.
- Configuration applied per boundary: REST API, message broker, file import, or persistence.

When a payload suddenly starts being read differently after a deployment, looking only at the DTO or `application.yml` is usually not enough. The actual mapper may have received additional modules, changed features, used a different `JsonFactory`, or been customized by the framework after the bean was created.

For example, the same JSON field can be handled differently if a mapper:

- Enables or disables `FAIL_ON_UNKNOWN_PROPERTIES`.
- Enables `ACCEPT_FLOAT_AS_INT`.
- Registers `JavaTimeModule`.
- Uses a different property naming strategy.
- Adds a mix-in or custom deserializer.
- Uses a different coercion policy or parser constraint.

Therefore, each critical mapper should have a diagnostic record describing the configuration and modules that are actually in effect. This record helps answer: which mapper processed the message, what format it is using, which modules are registered, which features are enabled, and where the configuration came from.

## 2. Distinguishing Declared Configuration from Effective Configuration

There are two different types of information:

- **Declared configuration:** what the development team intended to enable in configuration files or code.
- **Effective configuration:** the final state of the mapper after the builder, modules, framework customizers, mix-ins, and other configuration steps have run.

For example, a configuration file may set `FAIL_ON_UNKNOWN_PROPERTIES = false`, while a customizer that runs afterward re-enables this feature. If only the configuration file is saved, the report will not reflect actual behavior.

The workflow should be:

~~~text
Application properties
        |
        v
Mapper builder / ObjectMapper
        |
        v
Module registration
        |
        v
Framework customizers
        |
        v
Application-specific configuration
        |
        v
Completed mapper
        |
        v
Capture effective snapshot
~~~

Capture the snapshot after the final configuration step and before the mapper starts serving requests. If the system has multiple mappers, capture each instance separately and clearly record its role.

Do not create a new mapper just to inspect its configuration and treat that as the production configuration. The record must come from the exact instance used by the request handler or message consumer.

## 3. What Information Should Be Saved?

A useful diagnostic snapshot typically includes the following groups of information:

| Group | Suggested Fields | Purpose |
|---|---|---|
| Identification | `mapperId`, `role`, `format` | Know which mapper handles which data |
| Versions | application, JDK, Jackson Databind/Core, dataformat module | Detect version drift after deployment |
| Factory | `JsonFactory` class, format name | Know which format the parser/generator belongs to |
| Modules | name, class, version, type ID | Confirm extended serializers/deserializers |
| Serialization | `SerializationFeature` enabled/disabled | Explain JSON/XML/binary output |
| Deserialization | `DeserializationFeature` enabled/disabled | Explain how the mapper reads input |
| Mapper behavior | `MapperFeature`, naming strategy, visibility | Explain how properties are discovered |
| Annotations | `AnnotationIntrospector` and mix-in policy | Identify applied metadata |
| Format defaults | inclusion, locale, timezone, date format class | Explain nulls and dates/times |
| Parser safety | max nesting, string length, number length, duplicate policy | Confirm input limits |
| Provenance | config source, customizer names, build ID | Trace the source of changes |
| Timestamp | `capturedAt`, `environment` | Compare across deployments |

It is not necessary to log every detail on every request. The snapshot is typically generated at startup or when mapper configuration finishes, and can then be exposed via a protected management endpoint or saved as a deployment artifact.

## 4. Naming and Assigning Dedicated Roles to Each Mapper

Many systems have multiple mappers:

- `api-json-in`: reads JSON requests from the REST API.
- `api-json-out`: serializes responses.
- `event-cbor`: reads/writes CBOR messages.
- `legacy-xml`: integrates with a legacy XML system.
- `audit-json`: writes audit events.

Do not store a single generic record named `jacksonMapper` if the application has multiple mappers with different policies.

Example metadata:

~~~json
{
  "mapperId": "event-cbor",
  "role": "MESSAGE_CONSUMER",
  "direction": "READ",
  "format": "CBOR",
  "environment": "production"
}
~~~

`mapperId` should be stable across deployments and meaningful in logs/traces. Do not use object identity or instance hash codes as unique IDs because they are not stable across processes.

If input and output share the same mapper, you can still record `role = api-json` and `direction = READ_WRITE`. However, if the two directions have different features or modules, separating the mappers usually makes diagnostics clearer.

## 5. Recording Modules When Explicitly Registered

Jackson `Module` provides information that can be used to describe the module:

- Module name via `getModuleName()`.
- Version via `version()`.
- Type ID via `getTypeId()`.
- Implementation class name via `getClass().getName()`.

You can create a descriptor:

~~~java
import com.fasterxml.jackson.databind.Module;

public record ModuleDescriptor(
        String className,
        String moduleName,
        String version,
        String typeId
) {
    static ModuleDescriptor from(Module module) {
        return new ModuleDescriptor(
                module.getClass().getName(),
                module.getModuleName(),
                module.version().toFullString(),
                String.valueOf(module.getTypeId())
        );
    }
}
~~~

When registering explicitly, the application can record the descriptor right where the mapper is created:

~~~java
List<Module> modules = List.of(
        new JavaTimeModule(),
        new Jdk8Module()
);

ObjectMapper mapper = new ObjectMapper();
List<ModuleDescriptor> inventory = new ArrayList<>();

for (Module module : modules) {
    mapper.registerModule(module);
    inventory.add(ModuleDescriptor.from(module));
}
~~~

Store the inventory in the exact registration order. Order can matter when multiple modules customize serializers, deserializers, or modifiers for the same type.

The descriptor is metadata only. Do not write the entire module object to logs or snapshots; a module may hold state, collaborators, or objects that cannot be safely serialized.

## 6. Recording Auto-Discovered Modules

If the application uses `ServiceLoader` to locate modules, it can retrieve the discovered list, then register them and record the inventory:

~~~java
List<Module> discovered = ObjectMapper.findModules();

ObjectMapper mapper = new ObjectMapper();
List<ModuleDescriptor> inventory = new ArrayList<>();

for (Module module : discovered) {
    mapper.registerModule(module);
    inventory.add(ModuleDescriptor.from(module));
}
~~~

This approach lets the snapshot know which providers were found on the runtime classpath/module path.

If `findAndRegisterModules()` is called directly, the list of registered modules might not be recorded by the application at registration time. `getRegisteredModuleIds()` can be used as a supplemental signal in versions and configurations that support tracking, but those IDs do not necessarily provide a complete list of classes and versions.

Do not assume every module on the classpath is automatically registered. A module must declare its provider via `ServiceLoader`/JPMS and be visible to the classloader/module layer. Some modules also require explicit registration according to their own documentation.

When a framework adds modules automatically, obtain the inventory from the framework's actual configuration or record modules through customizers/registries controlled by the application. Do not rely solely on the dependency list in the build file: a dependency being present does not prove the module was registered on the mapper.

## 7. Capturing Serialization and Deserialization Feature States

`ObjectMapper` exposes feature states via `SerializationConfig` and `DeserializationConfig`. You can build a map of feature names and states:

~~~java
static Map<String, Boolean> serializationFeatures(
        ObjectMapper mapper
) {
    Map<String, Boolean> result = new LinkedHashMap<>();
    SerializationConfig config = mapper.getSerializationConfig();

    for (SerializationFeature feature : SerializationFeature.values()) {
        result.put(feature.name(), config.isEnabled(feature));
    }
    return result;
}

static Map<String, Boolean> deserializationFeatures(
        ObjectMapper mapper
) {
    Map<String, Boolean> result = new LinkedHashMap<>();
    DeserializationConfig config = mapper.getDeserializationConfig();

    for (DeserializationFeature feature : DeserializationFeature.values()) {
        result.put(feature.name(), config.isEnabled(feature));
    }
    return result;
}
~~~

Features commonly worth noting during investigations:

| Feature | Impact |
|---|---|
| `FAIL_ON_UNKNOWN_PROPERTIES` | Reject or ignore unknown properties |
| `FAIL_ON_MISSING_CREATOR_PROPERTIES` | Handling of missing creator parameters |
| `FAIL_ON_NULL_FOR_PRIMITIVES` | Handling of `null` for primitives |
| `ACCEPT_FLOAT_AS_INT` | Whether decimals are allowed for integer types |
| `USE_BIG_INTEGER_FOR_INTS` | Integer type in untyped data |
| `USE_BIG_DECIMAL_FOR_FLOATS` | Decimal type in untyped data |
| `READ_UNKNOWN_ENUM_VALUES_AS_NULL` | How unknown enum values are handled |
| `WRITE_DATES_AS_TIMESTAMPS` | How dates/times are written |
| `INDENT_OUTPUT` | Whether JSON is written with indentation |
| `WRITE_NULL_MAP_VALUES` | How null values in Maps are written, depending on version |

The list of enum features changes across Jackson versions. Recording feature names and states helps compare snapshots between releases, but they must be read alongside the Jackson version to understand exact semantics.

## 8. Recording `MapperFeature` and Naming Strategy

`MapperFeature` controls many general behaviors such as visibility, case-insensitive matching, duplicate module registration tracking, or access overrides.

Its state can be recorded as:

~~~java
static Map<String, Boolean> mapperFeatures(ObjectMapper mapper) {
    Map<String, Boolean> result = new LinkedHashMap<>();
    DeserializationConfig config = mapper.getDeserializationConfig();

    for (MapperFeature feature : MapperFeature.values()) {
        result.put(feature.name(), config.isEnabled(feature));
    }
    return result;
}
~~~

The property naming strategy should also be recorded:

~~~java
PropertyNamingStrategy strategy = mapper.getPropertyNamingStrategy();

String strategyClass = strategy == null
        ? "default"
        : strategy.getClass().getName();
~~~

For example, `SNAKE_CASE` can turn the Java property `displayName` into the JSON key `display_name`. If an environment uses a different strategy, payloads may fail to bind as expected.

In addition to the class name, the snapshot can store an application-assigned configuration label such as `SNAKE_CASE` or `CUSTOM_CUSTOMER_STRATEGY`. Labels are easier to understand than internal implementation names and help distinguish custom instances of the same class.

## 9. Recording `AnnotationIntrospector`, Inclusion, and Locale

`AnnotationIntrospector` determines how Jackson interprets annotation metadata on DTOs. An application may use the default introspector, a combination of multiple introspectors, or a custom introspector.

The effective class can be recorded as:

~~~java
String annotationIntrospectorClass = mapper
        .getDeserializationConfig()
        .getAnnotationIntrospector()
        .getClass()
        .getName();
~~~

Other settings:

~~~java
SerializationConfig serialization = mapper.getSerializationConfig();

String inclusion = serialization
        .getDefaultPropertyInclusion()
        .toString();

String locale = serialization.getLocale().toLanguageTag();
String timeZone = serialization.getTimeZone().getID();
~~~

The inclusion policy can explain why null or empty properties disappear from output. Locale/timezone can affect date/time formatting or certain locale-dependent values.

Record the `DateFormat` class if the mapper uses a custom format:

~~~java
DateFormat dateFormat = serialization.getDateFormat();
String dateFormatClass = dateFormat == null
        ? "default"
        : dateFormat.getClass().getName();
~~~

If you need to know the pattern or timezone of a custom `DateFormat`, store the application-created configuration alongside the snapshot. Do not call `toString()` on arbitrary configuration objects and assume it is always a stable, log-safe format.

## 10. Recording Format and Factory Version

A mapper can use JSON, XML, YAML, Smile, CBOR, or CSV. The factory class and format name are important details:

~~~java
JsonFactory factory = mapper.getFactory();

String factoryClass = factory.getClass().getName();
String formatName = factory.getFormatName();
String factoryVersion = factory.version().toFullString();
String databindVersion = mapper.version().toFullString();
~~~

Example snapshot:

~~~json
{
  "mapperId": "event-cbor",
  "formatName": "CBOR",
  "factoryClass": "com.fasterxml.jackson.dataformat.cbor.CBORFactory",
  "factoryVersion": "2.x",
  "databindVersion": "2.x"
}
~~~

The version strings in the example only illustrate the structure. Obtain actual values from runtime; do not hardcode versions from the build file if the application might load multiple versions through classloaders or dependency conflicts.

`formatName` can be `null` for a custom factory. In that case, the class name and application-provided metadata serve as the identifying markers.

## 11. Parser Constraints and Factory Features Need Dedicated Recording

Not all parser/generator settings are `DeserializationFeature` or `SerializationFeature`. Some settings belong to `JsonFactory`, `JsonParser`, or `JsonGenerator`:

- Strict duplicate detection.
- `StreamReadConstraints` such as max nesting depth, max string length, and max number length.
- Parser features for comments, trailing commas, or single quotes if allowed.
- Generator features for quoting, escaping, or output target.
- Input/output decorators.

These values should be saved at factory creation time because not every Jackson version provides a complete introspection API for every setting.

Example configuration with clear provenance:

~~~java
record ParserPolicy(
        boolean strictDuplicateDetection,
        int maxNestingDepth,
        int maxStringLength,
        int maxNumberLength
) {
}

ParserPolicy parserPolicy = new ParserPolicy(
        true,
        100,
        1_000_000,
        1_000
);
~~~

Then use that same policy to build both the factory and the snapshot. This ensures the report reflects the values the application actually passed to the builder, rather than trying to reverse-engineer details not exposed by public APIs.

Do not record assumed limits or defaults from a different version. If the application does not configure a constraint, clearly record `DEFAULT`/`UNSPECIFIED` along with the corresponding Jackson version.

## 12. Building a Structured Snapshot

A `record` can be used to represent the snapshot:

~~~java
public record MapperSnapshot(
        String mapperId,
        String role,
        String direction,
        String formatName,
        String factoryClass,
        String factoryVersion,
        String databindVersion,
        String propertyNamingStrategy,
        String annotationIntrospector,
        String defaultInclusion,
        String locale,
        String timeZone,
        String dateFormatClass,
        String configurationSource,
        String capturedAt,
        List<ModuleDescriptor> modules,
        Map<String, Boolean> serializationFeatures,
        Map<String, Boolean> deserializationFeatures,
        Map<String, Boolean> mapperFeatures,
        ParserPolicy parserPolicy
) {
}
~~~

The snapshot should be immutable data or an independent copy. Do not retain references to `ObjectMapper` or module instances inside the diagnostic record.

When generating the snapshot, also record:

- Application version/build ID.
- Environment or deployment ID.
- Name of the bean or config factory that created the mapper.
- List of customizers applied.
- Ordered module inventory.
- Capture timestamp.

There is no need to dump everything into one giant JSON document. You can split the module inventory and feature maps into subfields to make diffing easier.

## 13. Example of Capturing a Snapshot from a Real Mapper

The example below combines the helpers presented above:

~~~java
static MapperSnapshot snapshot(
        String mapperId,
        String role,
        String direction,
        String source,
        ObjectMapper mapper,
        List<ModuleDescriptor> modules,
        ParserPolicy parserPolicy
) {
    JsonFactory factory = mapper.getFactory();
    SerializationConfig serialization = mapper.getSerializationConfig();
    DeserializationConfig deserialization = mapper.getDeserializationConfig();

    PropertyNamingStrategy naming = mapper.getPropertyNamingStrategy();
    DateFormat dateFormat = serialization.getDateFormat();

    return new MapperSnapshot(
            mapperId,
            role,
            direction,
            factory.getFormatName(),
            factory.getClass().getName(),
            factory.version().toFullString(),
            mapper.version().toFullString(),
            naming == null ? "default" : naming.getClass().getName(),
            deserialization.getAnnotationIntrospector()
                    .getClass().getName(),
            serialization.getDefaultPropertyInclusion().toString(),
            serialization.getLocale().toLanguageTag(),
            serialization.getTimeZone().getID(),
            dateFormat == null ? "default" : dateFormat.getClass().getName(),
            source,
            Instant.now().toString(),
            List.copyOf(modules),
            serializationFeatures(mapper),
            deserializationFeatures(mapper),
            mapperFeatures(mapper),
            parserPolicy
    );
}
~~~

This function takes the module inventory and `ParserPolicy` from the place where the mapper is created. This is intentional: a reliable snapshot needs to combine what can be introspected from the mapper with configuration metadata controlled by the application.

## 14. Safely Exporting the Snapshot as JSON

You can serialize the snapshot into readable JSON using a dedicated diagnostic mapper:

~~~java
ObjectMapper diagnosticMapper = new ObjectMapper();

String json = diagnosticMapper
        .writerWithDefaultPrettyPrinter()
        .writeValueAsString(snapshot);
~~~

The diagnostic mapper should be simple and stable, independent of the mapper being inspected. If you use the broken mapper itself to serialize the report, exporting the snapshot could also fail or produce output in the very format being diagnosed.

The JSON snapshot can be written to:

- Structured startup logs.
- An artifact file attached to the deployment.
- A management endpoint requiring authentication.
- A configuration inventory system.
- An internal dashboard comparing environments.

Do not expose the full snapshot through an unauthenticated endpoint. Lists of modules, versions, customizers, and settings can reveal implementation details useful to an attacker.

## 15. Attaching the Snapshot to the Actual Framework-Managed `ObjectMapper`

In a framework-managed application, retrieve the exact bean used by controllers or message converters. Do not instantiate a `new ObjectMapper()` inside a diagnostic service and treat it as the production mapper.

Example with Spring:

~~~java
@Component
public class JacksonDiagnostics {
    private final ObjectMapper applicationMapper;

    public JacksonDiagnostics(ObjectMapper applicationMapper) {
        this.applicationMapper = applicationMapper;
    }

    public MapperSnapshot snapshot() {
        return snapshot(
                "application-json",
                "HTTP_API",
                "READ_WRITE",
                "Spring-managed ObjectMapper bean",
                applicationMapper,
                recordedModules,
                parserPolicy
        );
    }
}
~~~

This is an architectural example. `recordedModules` and `parserPolicy` must be supplied from the application's actual configuration; do not infer them from the dependency list.

If the framework has multiple `ObjectMapper` beans or multiple `HttpMessageConverter`s, clearly identify which bean handles which endpoint. An application might accidentally use a different mapper from the one the development team is inspecting.

With Spring Boot, sources may include `spring.jackson` properties, `Jackson2ObjectMapperBuilderCustomizer`, `Module` beans, and converter configurations. Record the customizer/configuration class names and application order if that affects behavior.

## 16. Storing Provenance to Know Where Configuration Came From

Recording only the final state shows what the mapper is doing, but not why. Provenance records the source of configuration:

| Source | Example Metadata |
|---|---|
| Default Jackson | `DEFAULT` |
| `application.yml` | `application.yaml: spring.jackson.deserialization` |
| Java configuration | `JsonConfiguration.createApiMapper` |
| Module bean | `JavaTimeModule bean` |
| `ServiceLoader` | provider class from SPI |
| Framework customizer | `CustomerJacksonCustomizer` |
| Environment override | `APP_JACKSON_FAIL_UNKNOWN=true` |
| Tenant/route configuration | `tenant-specific mapper policy` |

There is no need to store all environment variables or application properties. Only store the source name and configuration values approved for disclosure.

If multiple sources set the same feature, record both the final value and the source identified as the last override. This helps explain why the config file does not match runtime behavior.

## 17. Comparing Snapshots Across Deployments

Snapshots are most valuable when compared across:

- Local, staging, and production.
- Application versions before and after deployment.
- Producers and consumers.
- Reader mappers and writer mappers.
- Instances within the same cluster.

Example diff:

~~~text
mapperId: api-json-in
Jackson Databind: 2.16.x -> 2.17.x
FAIL_ON_UNKNOWN_PROPERTIES: true -> false
ACCEPT_FLOAT_AS_INT: true -> false
Modules:
  + com.fasterxml.jackson.datatype.jsr310.JavaTimeModule
Property naming:
  default -> SnakeCaseStrategy
~~~

A small diff can explain a large change in behavior. For example, switching property naming to `SNAKE_CASE` can cause JSON names to be recognized differently than before.

Do not treat every diff as a bug. A change may be intentional. Store snapshots alongside release notes or expected configurations to distinguish unintended drift from approved changes.

## 18. Writing Tests to Verify Actual Configuration

Snapshots can be used in configuration tests:

~~~java
@Test
void apiMapperHasExpectedConfiguration() {
    ObjectMapper mapper = configuration.createApiMapper();

    assertTrue(
            mapper.getDeserializationConfig()
                    .isEnabled(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    );

    assertFalse(
            mapper.getDeserializationConfig()
                    .isEnabled(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
    );

    assertEquals(
            "com.fasterxml.jackson.databind.PropertyNamingStrategies$SnakeCaseStrategy",
            mapper.getPropertyNamingStrategy().getClass().getName()
    );
}
~~~

Implementation class names in assertions are examples and may differ by version or configuration method. In more stable tests, you can verify actual behavior using sample payloads instead of relying on internal class names.

Module test:

~~~java
@Test
void mapperRegistersJavaTimeModule() {
    ObjectMapper mapper = configuration.createApiMapper();

    assertTrue(
            mapper.getRegisteredModuleIds()
                    .contains("jackson-datatype-jsr310")
    );
}
~~~

The test above is only appropriate if the registered module type ID is that exact string and the mapper is tracking module IDs. Not all modules use the same ID. A more reliable approach is to check the inventory recorded by the application upon registration and add tests for serializing/deserializing actual `JavaTime` types.

## 19. Introspection Has Limits: Not Everything Can Be Read Back

`ObjectMapper` provides many APIs to read current state, but there is no universal API guaranteed to reconstruct the entire original configuration or the provenance of every change.

Some details are difficult or impossible to infer completely:

- Module class/version if only the module ID remains.
- Order in which customizers ran if the application did not record it.
- Parser constraint values if the version does not provide corresponding getters.
- Coercion overrides per logical type/property.
- Full mix-in mappings across all types without a dedicated registry.
- Custom serializers/deserializers and internal dependencies inside a module.
- Default typing and validators, and the step at which they were installed.
- Interaction between property-level annotations and mix-ins for a specific type.
- Configuration applied via another mapper wrapper or converter.

Therefore, use two sources together:

1. **Runtime introspection:** read the state exposed by the mapper/factory public APIs.
2. **Configuration registry:** record modules, customizers, coercion policies, parser policies, and configuration sources right where they are created.

Do not use reflection to read Jackson's private internal fields to fill every gap. That approach easily breaks on version upgrades and couples diagnostic code to implementation details.

## 20. Recording Coercion and Null Policies

Coercion can change how Jackson interprets the same JSON token. For example, the string `"12"` may be accepted for an integer in one configuration but rejected in another.

If the application uses `coercionConfigFor(...)`, store the policy at the configuration site:

~~~java
record CoercionPolicy(
        String logicalType,
        String inputShape,
        String action
) {
}
~~~

Example metadata:

~~~json
[
  {
    "logicalType": "Integer",
    "inputShape": "String",
    "action": "Fail"
  },
  {
    "logicalType": "Float",
    "inputShape": "EmptyString",
    "action": "AsNull"
  }
]
~~~

Similarly, record the null policy if the application uses `JsonSetter.Nulls` or default setter behavior:

- `SET`: apply `null` to the property.
- `SKIP`: skip the `null` value.
- `FAIL`: reject explicit `null`.
- `AS_EMPTY`: use the empty value provided by the deserializer.
- `DEFAULT`: use the default policy.

Policies can be set at the class/property level, so a global mapper snapshot cannot replace inspecting annotations and contract tests for specific DTOs.

## 21. Recording Mix-ins and Custom Serializers/Deserializers

Mix-ins can change the annotations Jackson applies to a third-party type. Custom serializers/deserializers can completely alter representation or validation.

Record an application-managed registry:

~~~java
record MappingExtension(
        String targetType,
        String extensionType,
        String implementationClass,
        String configurationSource
) {
}
~~~

Example:

~~~json
[
  {
    "targetType": "com.example.ExternalUser",
    "extensionType": "MIX_IN",
    "implementationClass": "com.example.jackson.ExternalUserMixin",
    "configurationSource": "ExternalUserJacksonConfiguration"
  },
  {
    "targetType": "com.example.Money",
    "extensionType": "CUSTOM_DESERIALIZER",
    "implementationClass": "com.example.jackson.MoneyDeserializer",
    "configurationSource": "MoneyModule"
  }
]
~~~

It is not always possible to enumerate every registered serializer/deserializer after a module runs `setupModule()`. A registry at the configuration site preserves intent and provenance. Add tests for critical types to verify that the extensions actually take effect.

## 22. Do Not Put Secrets or User Data in Snapshots

Snapshots are for configuration diagnostics, not dumping application state. Do not record:

- API keys, passwords, access tokens, or secrets.
- Actual payload contents.
- User field values.
- Connection strings containing credentials.
- Environment variables containing secrets.
- Custom serializer objects that may retain sensitive data.

Record class names, module names, versions, feature flags, policy labels, and approved configuration sources. If raw configuration needs to be stored for investigation, use a secret/config management system with separate access controls and redaction.

Diagnostic endpoints should:

- Allow access only to authenticated admins/operators.
- Not be exposed on public ingress.
- Audit access operations.
- Be disableable or restricted in production.
- Return filtered data excluding payloads.

## 23. Monitoring Drift Across a Cluster

In a multi-instance cluster, individual instances can accidentally run different configurations due to:

- Images or dependencies with different versions.
- Inconsistent environment variables.
- A pod not restarted after a config change.
- Different classpath/module paths.
- Customizers activated by profile.
- Different feature flags or tenant policies.

You can publish a snapshot fingerprint:

~~~text
mapperId + format + module inventory + feature map + parser policy
                         |
                         v
                 Stable fingerprint
~~~

Fingerprints help detect when two instances with the same role have different configurations. Normalize key/list ordering before hashing so the fingerprint is deterministic.

Do not hash the mapper object directly or use `Object.hashCode()`. Serialize a canonical representation of the snapshot and hash the bytes with a stable algorithm such as SHA-256.

When fingerprints differ, display a diff of the configuration fields so operators know whether the difference lies in modules, features, or versions.

## 24. Diagnostic Workflow When Jackson Behavior Changes

When a payload starts serializing or deserializing differently after a deployment:

1. Identify the `mapperId` and boundary that processed the payload.
2. Retrieve the snapshot from the exact instance and environment.
3. Compare it against the snapshot from the previous deployment.
4. Check Jackson Core/Databind and dataformat module versions.
5. Check the module inventory and registration order.
6. Check serialization/deserialization features and `MapperFeature`.
7. Check naming strategy, visibility, annotation introspector, and mix-in registry.
8. Check coercion, null policy, and parser constraints.
9. Identify which customizer or config source changed.
10. Reproduce using the exact mapper factory/configuration and a fixture payload.

Do not debug using a newly created `ObjectMapper` with default configuration and conclude that production payloads must produce the same result.

## 25. Example Complete Diagnostic Report

A snapshot can be exported in the following format:

~~~json
{
  "mapperId": "api-json-in",
  "role": "HTTP_API",
  "direction": "READ",
  "formatName": "JSON",
  "factoryClass": "com.fasterxml.jackson.core.JsonFactory",
  "factoryVersion": "runtime-value",
  "databindVersion": "runtime-value",
  "applicationVersion": "2026.11.12+build.42",
  "environment": "staging",
  "configurationSource": "ApiJacksonConfiguration",
  "capturedAt": "2026-11-12T08:00:00Z",
  "modules": [
    {
      "className": "com.fasterxml.jackson.datatype.jsr310.JavaTimeModule",
      "moduleName": "jackson-datatype-jsr310",
      "version": "runtime-value",
      "typeId": "jackson-datatype-jsr310"
    }
  ],
  "features": {
    "FAIL_ON_UNKNOWN_PROPERTIES": true,
    "ACCEPT_FLOAT_AS_INT": false,
    "USE_BIG_DECIMAL_FOR_FLOATS": true
  },
  "propertyNamingStrategy": "default",
  "parserPolicy": {
    "strictDuplicateDetection": true,
    "maxNestingDepth": 100,
    "maxStringLength": 1000000,
    "maxNumberLength": 1000
  }
}
~~~

`runtime-value` entries are placeholders in the example; actual snapshots must obtain versions from runtime. Do not hardcode them in diagnostic reports.

A concise report can store full feature maps; the example above shows only key features for readability.

## 26. Common Mistakes

### Saving configuration files instead of mapper state

Configuration files express intent and do not necessarily reflect customizers and modules applied later. Capture the mapper after the final configuration step.

### Creating a second mapper for diagnostics

A new mapper may not match the production mapper. Inject the exact instance in use.

### Recording only dependencies in the build file

Dependency presence does not prove a module was registered. Record the module inventory at the registration site and verify behavior.

### Recording only module IDs

A module ID may not include class/version or may be null/non-unique in the way the application expects. Save the descriptor's class, name, version, and type ID.

### Not recording module order

Registration order can affect extension precedence. Store the list in actual registration order.

### Dumping the entire configuration or environment

This can expose secrets and sensitive data. Save only filtered, necessary metadata.

### Assuming introspection can read every setting

Coercion, parser constraints, customizer provenance, and extension registries may not be fully readable back. Record them at configuration time.

### Checking only the snapshot without testing behavior

A snapshot shows which features/modules are registered, but does not prove serializers/deserializers for a specific DTO behave as expected. Add contract tests.

## 27. Diagnostics Design Checklist

Before taking mapper diagnostics to production:

- [ ] Every mapper has a stable `mapperId` and role.
- [ ] The snapshot is captured after all builders/customizers.
- [ ] The snapshot comes from the actual mapper instance serving requests/messages.
- [ ] Jackson Databind, Core, and dataformat versions are recorded from runtime.
- [ ] Module inventory includes class, name, version, type ID, and order.
- [ ] `SerializationFeature`, `DeserializationFeature`, and `MapperFeature` are recorded.
- [ ] Naming strategy, inclusion, locale, timezone, and annotation introspector are recorded.
- [ ] Parser constraints and factory policies are recorded from the configuration source.
- [ ] Coercion, null policy, mix-ins, and custom extensions have dedicated registries when needed.
- [ ] Configuration provenance and application build ID are saved.
- [ ] The snapshot contains no secrets or user payloads.
- [ ] Snapshot endpoints/files have access controls.
- [ ] Tests compare expected configuration and actual behavior.
- [ ] Snapshots can be diffed across releases and cluster instances.

## 28. Conclusion

For reliable Jackson diagnostics, save the final state of the mapper after all modules and customizers have run. The snapshot should identify the mapper by role, format, and versions; record modules by class/name/version/type ID and order; and capture serialization/deserialization features, `MapperFeature`, naming strategy, annotation introspector, inclusion, locale/timezone, and parser policies. Runtime introspection cannot fully recover every coercion, mix-in, customizer, or parser constraint, so record provenance and registries right where configuration happens. In framework-managed applications, capture the actual `ObjectMapper` bean in use. Snapshots should be filtered to avoid leaking secrets or payloads, comparable across releases and instances, and paired with contract tests. That way, when serialization or deserialization behavior changes, operations teams can pinpoint the mapper, module, feature, and configuration source responsible instead of guessing from config files.
