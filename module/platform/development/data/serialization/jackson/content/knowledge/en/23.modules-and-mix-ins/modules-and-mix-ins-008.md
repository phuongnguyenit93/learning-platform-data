# Resolving Conflicts Between Modules, Annotations, and Configuration

In Jackson, the same Java type can be influenced by multiple configuration sources: annotations placed directly on the class or property, annotations added via Mix-ins, serializers/deserializers registered in a `Module`, and `ObjectMapper`-level features. When these sources simultaneously define how a value is read or written, the outcome may differ from what the author of the configuration expected.

To resolve conflicts, first distinguish the role of each source:

- **Model annotations** describe how a class or property participates in JSON.
- **Mix-ins** add or override annotation metadata for a type without editing the source class.
- **Modules** register serializers, deserializers, key serializers, subtypes, modifiers, and other extension components.
- **Mapper configuration** sets global policies such as visibility, naming, inclusion, coercion, and serialization/deserialization features.
- **ObjectReader/ObjectWriter** creates immutable configurations for a specific read or write operation.

There is no universal "source A always beats source B" rule across all extension points. Jackson has common precedence points when looking up serializers/deserializers, though modifiers, contextual serializers, property kinds, and library versions can alter the result. The safe approach is understanding each layer, avoiding unnecessary competing declarations, and verifying with the exact `ObjectMapper` the application uses.

## 1. Jackson Configuration Sources

Consider a property `Money total` that needs to be written to JSON. How it is written can be specified in multiple places:

```java
@JsonSerialize(using = MoneyAnnotationSerializer.class)
public class Money {
    private BigDecimal amount;
    private String currency;
}
```

A module can also register a serializer for `Money`:

```java
SimpleModule module = new SimpleModule("money-module");
module.addSerializer(Money.class, new MoneyModuleSerializer());
```

A Mix-in can attach a different serializer annotation to `Money`:

```java
@JsonSerialize(using = MoneyMixinSerializer.class)
abstract class MoneyMixin {
}
```

The mapper can also disable annotations or change serialization policies:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.disable(MapperFeature.USE_ANNOTATIONS);
mapper.setSerializationInclusion(JsonInclude.Include.NON_NULL);
```

If all of these configurations appear together, do not infer the outcome merely by looking at the order of lines in code. You must know whether Jackson selects the serializer from annotations or modules, how the Mix-in merges into annotation metadata, and whether any modifiers intervene afterward.

## 2. Role and Scope of Annotations

Annotations such as `@JsonProperty`, `@JsonIgnore`, `@JsonInclude`, `@JsonSerialize`, and `@JsonDeserialize` are read by Jackson through annotation introspection.

Some annotations affect property names and presence; some select serializers/deserializers; others alter null handling or type metadata. Annotations can be placed on:

- Class or record.
- Field.
- Getter or setter.
- Constructor/creator parameter.
- A specific property inside a DTO.

The narrower the scope, the more tightly bound the configuration is to a specific data location. For instance, a serializer placed on a property normally governs only that property, whereas a serializer placed on a class can affect everywhere that type is used.

### 2.1. Property-Level vs. Type-Level

Suppose `Money` has a class-level serializer:

```java
@JsonSerialize(using = MoneyObjectSerializer.class)
public class Money {
    private BigDecimal amount;
    private String currency;
}
```

A DTO may need to write the `total` property specifically as a string:

```java
public class Invoice {
    private Money subtotal;

    @JsonSerialize(using = MoneyAsTextSerializer.class)
    private Money total;
}
```

At the `total` position, the annotation attached directly to the property is a specific instruction for that property. `subtotal` continues using `Money`'s normal serialization. This is a reasonable approach when the same Java type requires multiple wire formats depending on context.

Do not put a serializer at the class level solely to handle a single case in one DTO; doing so can affect other APIs using the same type.

## 3. Mix-ins Are an Additional Annotation Layer

A Mix-in allows Jackson to see annotations from another class as metadata attached to the target type or matching member. It is not a serializer and does not transform data itself. A Mix-in only provides annotation metadata; those annotations instruct Jackson to perform specific behavior.

For example, `ExternalMoney` belongs to a third-party library so its source cannot be modified:

```java
public class ExternalMoney {
    public BigDecimal amount() { /* ... */ return null; }
    public String currency() { /* ... */ return null; }
}
```

Create a Mix-in:

```java
@JsonSerialize(using = ExternalMoneySerializer.class)
abstract class ExternalMoneyMixin {
}
```

Registration:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.addMixIn(ExternalMoney.class, ExternalMoneyMixin.class);
```

After registration, Jackson uses annotations from `ExternalMoneyMixin` when introspecting `ExternalMoney`. This allows adding a serializer without editing the original class.

### 3.1. Mix-ins Can Override Annotations on the Target

Mix-ins are merged into the target's annotation view. When the same annotation is declared on the same class/member, metadata from the Mix-in is normally prioritized for that purpose; Mix-ins can also add annotations the target did not declare.

However, do not view this as simple text replacement for every annotation. Some annotations have dedicated merging or metadata accumulation rules; the result depends on how `AnnotationIntrospector` interprets that annotation. For example, subtype, property, and creator declarations can be processed using specialized rules.

If a Mix-in is used to replace an older configuration, check the exact member and exact annotation being replaced. Mix-ins apply per registered target class on the mapper, not per individual request.

### 3.2. One Target Class Has One Active Mix-in

`addMixIn(Target.class, Mixin.class)` binds a Mix-in to the target in the mapper. If called again for the same target with a different Mix-in, the current mapping is replaced with the new one in mapper configuration; do not assume multiple independent Mix-ins automatically stack.

If two APIs need two different Mix-in configurations for the same class, consider two separately configured `ObjectMapper` instances, or design separate DTO/wire models. Do not swap Mix-ins on a shared mapper while requests are running.

## 4. Modules Register Extension Components

Modules are a mapper/factory-level extension mechanism. `SimpleModule` is commonly used to register serializers, deserializers, key serializers, key deserializers, abstract type mappings, subtypes, and serializer/deserializer modifiers.

Example registering a serializer:

```java
SimpleModule module = new SimpleModule("money-module");
module.addSerializer(Money.class, new MoneyModuleSerializer());

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(module);
```

Example registering a deserializer:

```java
SimpleModule module = new SimpleModule("money-module");
module.addDeserializer(Money.class, new MoneyDeserializer());
mapper.registerModule(module);
```

Modules fit when you want centralized configuration, third-party type integration, or domain models kept free of Jackson annotations.

### 4.1. Common Extension Points in a Module

| Component | Role |
| --- | --- |
| `addSerializer()` | Registers a serializer for a Java type |
| `addDeserializer()` | Registers a deserializer for a Java type |
| `addKeySerializer()` | Registers how Map keys are written |
| `addKeyDeserializer()` | Registers how Map keys are read |
| `registerSubtypes()` | Registers subtypes for polymorphic handling |
| `addAbstractTypeMapping()` | Maps an abstract type to an implementation type |
| `setSerializerModifier()` | Intervenes in building/modifying serializers |
| `setDeserializerModifier()` | Intervenes in building/modifying deserializers |
| `setMixInAnnotation()` | Registers a Mix-in through the module |

Not every module uses all extension points. A module can package a related group of configurations, such as the Java Time module registering support for date/time types.

## 5. Annotation Serializers vs. Module-Registered Serializers

This is a frequent conflict. A class has `@JsonSerialize(using = ...)`, while a module also registers a serializer for the same type.

In the standard Databind flow, Jackson checks for a serializer specified by annotations before looking up custom serializers registered via factories/modules. Thus, the annotation serializer is normally selected instead of a serializer registered via `SimpleModule` for the same type.

Example:

```java
@JsonSerialize(using = MoneyAnnotationSerializer.class)
public class Money {
    // ...
}
```

```java
SimpleModule module = new SimpleModule();
module.addSerializer(Money.class, new MoneyModuleSerializer());

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(module);
```

If annotations remain enabled and recognized, expect `MoneyAnnotationSerializer` to be chosen on the normal processing path. Registering a module does not automatically replace a serializer explicitly specified via annotation.

The same must be considered on the deserialization side with `@JsonDeserialize(using = ...)` and module-registered deserializers. Verify with tests on the exact Jackson version rather than assuming serializers and deserializers share identical precedence details across all extension paths.

### 5.1. Making the Module the Primary Configuration Source

If the module must control how the type is represented, the clearest approach is removing competing serializer annotations from application-owned classes/properties. If third-party classes cannot be edited, consider Mix-ins to manage the annotation view intentionally, or use a dedicated mapper with suitable annotation policies.

Disabling `MapperFeature.USE_ANNOTATIONS` disables annotation introspection broadly, including annotations on targets and Mix-ins. This is a wide-ranging change that can drop `@JsonProperty`, `@JsonIgnore`, `@JsonCreator`, `@JsonTypeInfo`, and much other metadata. Do not disable it just to fix one serializer if the application still relies on those annotations.

A `BeanSerializerModifier` or `BeanDeserializerModifier` can intervene in serializers/deserializers during the factory build stage. However, a modifier is not a universal switch for overriding every serializer already chosen by annotations; modifier applicability depends on the serializer/deserializer creation path. Identify the specific serializer kind and test before using modifiers as an override mechanism.

## 6. Module Registration Order and Conflicts Across Multiple Modules

A mapper can register multiple modules:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());
mapper.registerModule(applicationModule);
mapper.registerModule(integrationModule);
```

Modules are set up on the mapper/factory in registration order. Inside a single `SimpleModule`, adding multiple handlers for the same type in the same registry may replace the previous entry. Across multiple distinct modules, however, lookup outcomes also depend on how the factory collects and iterates extension objects, the registry kind, and the Jackson version. Do not conclude that a later-registered module always replaces an earlier one.

The reason is that modules can contribute different kinds of components:

- Custom serializer/deserializer lookups.
- Serializer/deserializer modifiers applied in a chain.
- Abstract type resolvers.
- Subtype resolvers.
- Annotation introspectors or Mix-ins.
- Features/configurations mutated by the module during setup.

Each kind has its own combination rules. For modifiers, multiple modifiers can sequentially receive serializers/deserializers already created or processed by prior modifiers. For subtypes, mappings can accumulate. For Mix-ins, mappings for the same target can be replaced. Thus, module order matters, though the outcome depends on the type of configuration each module registers.

### 6.1. Managing Modules in Order

Have a single bootstrap point that creates the mapper and registers modules in a documented order:

```java
public final class JsonMapperFactory {
    public static ObjectMapper create() {
        ObjectMapper mapper = new ObjectMapper();

        mapper.registerModule(new JavaTimeModule());
        mapper.registerModule(createDomainModule());
        mapper.registerModule(createIntegrationModule());

        return mapper;
    }
}
```

Place foundational modules first, followed by application domain and integration modules if that order matches how extensions are registered. Most importantly, do not let multiple modules compete over defining the same type without an explicit convention.

Give modules meaningful names and use `getRegisteredModuleIds()` to inspect registered modules:

```java
System.out.println(mapper.getRegisteredModuleIds());
```

This list helps inspect which modules are registered, though it does not fully show which serializer is ultimately chosen for each property. To verify behavior, serialize/deserialize a representative input.

## 7. Mapper-Wide Configuration vs. Annotations

Mappers have default features applied broadly to serialization/deserialization. Example:

```java
ObjectMapper mapper = new ObjectMapper();

mapper.enable(SerializationFeature.INDENT_OUTPUT);
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
mapper.setSerializationInclusion(JsonInclude.Include.NON_NULL);
```

These settings establish the mapper's default policies. Annotations on classes/properties can provide more specific instructions for a type or property. For example, the mapper sets default inclusion to `NON_NULL`, yet a property can use `@JsonInclude(ALWAYS)` to require writing nulls under Jackson-supported annotation rules.

Similarly, a mapper-level naming strategy may convert `firstName` to `first_name`, while `@JsonProperty("displayName")` assigns an explicit wire name to that property. When conflicts arise, understand which annotation carries explicit intent and which mapper setting acts as a default.

Do not treat every `MapperFeature`, `SerializationFeature`, and `DeserializationFeature` as having the same precedence category. Each feature controls a different part of the pipeline: some affect only default behavior, some alter how Jackson introspects models, and some affect parsers/generators.

## 8. ObjectReader and ObjectWriter for Per-Call Configuration

If an endpoint needs behavior different from the shared mapper, you do not necessarily have to alter global configuration. `ObjectReader` and `ObjectWriter` are immutable configuration objects that can be derived from a mapper to add/remove features for a single read/write.

Example dedicated reader tolerating unknown properties:

```java
ObjectReader tolerantReader = mapper.readerFor(PartnerPayload.class)
        .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

PartnerPayload payload = tolerantReader.readValue(json);
```

Another reader remains strict per the default mapper:

```java
ObjectReader strictReader = mapper.readerFor(InternalCommand.class)
        .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

Dedicated writer enabling pretty printing:

```java
ObjectWriter prettyWriter = mapper.writer()
        .with(SerializationFeature.INDENT_OUTPUT);

String json = prettyWriter.writeValueAsString(value);
```

This reduces the risk of mutating the shared mapper and affecting other requests. However, `ObjectReader`/`ObjectWriter` are not places to arbitrarily register modules or swap Mix-ins per call; if a different annotation/module registry is needed, use a separately pre-configured mapper.

## 9. Do Not Mutate Shared ObjectMapper After Use Begins

`ObjectMapper` is designed to be configured once and reused. After a mapper has been used for reads/writes, changing configuration or registering modules while multiple requests are running can cause unpredictable behavior, especially if serializers/deserializers have already been cached.

Practical rules:

1. Create the mapper during application startup.
2. Register required modules, Mix-ins, and features.
3. Finalize configuration before sharing the mapper across threads.
4. Thereafter use the mapper as a stable configuration.
5. Create `ObjectReader`/`ObjectWriter` for per-call differences.
6. If a completely different set of annotations/modules is needed, create a dedicated mapper instead of mutating the shared mapper.

If you need a copy to create an independent configuration, `ObjectMapper.copy()` can create a new mapper with copied configuration. Copying has overhead and should occur at startup, not per request.

## 10. Common Conflicts

### 10.1. @JsonSerialize on Class vs. Serializer in Module

**Symptom:** module has a serializer registered, yet output still follows the annotation serializer.

**Cause:** in the normal Databind path, serializers specified directly by annotations are typically discovered before custom serializers registered via modules.

**Resolution:** remove the annotation if the module must manage that type, or accept the annotation as the type's convention. For external classes, use a Mix-in intentionally. Write tests confirming the actual serializer invoked.

### 10.2. Annotation on Property vs. Annotation on Class

**Symptom:** one field does not use the type's shared serializer.

**Cause:** the property has its own specific configuration, such as `@JsonSerialize(using = ...)`.

**Resolution:** determine whether this is an intentional exception. If not, remove the property annotation; if so, document the contract for that field.

### 10.3. Annotation on Target vs. Mix-in

**Symptom:** Mix-in annotations do not produce expected behavior.

**Cause:** Mix-in attached to the wrong class/member, a different mapper is used, annotations are disabled, or the annotation has special merging rules.

**Resolution:** check target class, member signatures, `MapperFeature.USE_ANNOTATIONS`, the actual mapper, and output via tests. Do not assume Mix-ins automatically replace all metadata at every level.

### 10.4. Two Modules Registering Serializers for the Same Type

**Symptom:** different serializers are invoked depending on bootstrap configuration.

**Cause:** multiple modules register handlers for the same type or interact via modifiers.

**Resolution:** designate one module as owner of that type, consolidate registrations in one place, or use separate mappers per contract. If relying on registration order, document the order explicitly and lock down behavior with tests on the active Jackson version.

### 10.5. Mapper Configuration Differs from Framework Configuration

**Symptom:** unit tests using `new ObjectMapper()` yield different results than HTTP endpoints.

**Cause:** Spring Boot or the framework registered modules, customizers, Mix-ins, and features on the mapper actually used by HTTP converters.

**Resolution:** inspect the actual mapper bean and converters. Test through the real application configuration or inject the configured mapper rather than creating a new mapper in tests.

## 11. Combined Example: Annotation, Mix-in, and Module Coexisting

Suppose a class comes from an external library:

```java
public class ExternalCode {
    private String value;

    public String getValue() {
        return value;
    }

    public void setValue(String value) {
        this.value = value;
    }
}
```

The application has a serializer registered via a module:

```java
public class CodeModuleSerializer extends StdSerializer<ExternalCode> {
    public CodeModuleSerializer() {
        super(ExternalCode.class);
    }

    @Override
    public void serialize(
            ExternalCode value,
            JsonGenerator generator,
            SerializerProvider provider
    ) throws IOException {
        generator.writeString("module:" + value.getValue());
    }
}
```

Module:

```java
SimpleModule codeModule = new SimpleModule("code-module");
codeModule.addSerializer(ExternalCode.class, new CodeModuleSerializer());
```

Then a Mix-in attaches another serializer annotation:

```java
@JsonSerialize(using = CodeMixinSerializer.class)
abstract class ExternalCodeMixin {
}
```

Register both:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(codeModule);
mapper.addMixIn(ExternalCode.class, ExternalCodeMixin.class);
```

In the normal annotation processing path, the Mix-in makes the serializer annotation present in `ExternalCode`'s annotation view; serializers specified via annotations are normally picked before custom serializers registered from modules. Hence, merely seeing `codeModule` registered is not enough to conclude `CodeModuleSerializer` will run.

If the module is meant to be the single source, remove the competing Mix-in serializer configuration or use another mapper without the competing Mix-in. If the Mix-in is meant to be the single source, do not register a module serializer for the same type. A type should have one clear owner for its wire format within a mapper.

## 12. Serialization and Deserialization Configurations Can Differ

Do not assume a serializer choice automatically determines reverse deserialization. Jackson has two pipelines:

| Direction | Annotation | Module API |
| --- | --- | --- |
| Java → JSON | `@JsonSerialize` | `addSerializer()` |
| JSON → Java | `@JsonDeserialize` | `addDeserializer()` |
| Map key → JSON field name | `@JsonSerialize(keyUsing = ...)` | `addKeySerializer()` |
| JSON field name → Map key | `@JsonDeserialize(keyUsing = ...)` | `addKeyDeserializer()` |

For instance, a type written as a string may require custom parsing when read back. Both the serializer and deserializer must be registered, or a module providing both must be used. With only a serializer, JSON output may be valid while reading back still uses the default deserializer and fails.

## 13. Global Annotation Control with USE_ANNOTATIONS

`MapperFeature.USE_ANNOTATIONS` controls whether Jackson uses annotation introspection.

```java
ObjectMapper mapper = new ObjectMapper();
mapper.disable(MapperFeature.USE_ANNOTATIONS);
```

When disabled, Jackson ignores annotations on models and Mix-ins during introspection. This can be useful when a mapper should operate purely on modules and programmatic configuration, though its impact is very broad:

- `@JsonProperty` may no longer rename fields.
- `@JsonIgnore` may no longer exclude properties.
- `@JsonCreator` may no longer define creators.
- `@JsonSerialize` and `@JsonDeserialize` no longer select handlers.
- `@JsonTypeInfo` and related metadata may no longer apply.

Therefore, only disable annotations when the mapper is designed to ignore all annotations. If the goal is merely changing the serializer for one type, resolving the conflict at that type/property/module is safer and clearer.

## 14. Naming Strategy, Property Names, and Mix-ins

A mapper can use a naming strategy:

```java
mapper.setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);
```

Then `firstName` is normally converted to `first_name`. An explicit annotation like `@JsonProperty("displayName")` assigns a specific wire name for that property. A Mix-in can also add `@JsonProperty` for an external class.

If JSON output has unexpected field names, check in order:

1. Is there `@JsonProperty` or `@JsonAlias` on the target?
2. Is there a Mix-in attaching a different name annotation?
3. Which naming strategy does the mapper use?
4. Does the mapper have annotation introspection enabled?
5. Is a custom serializer writing field names manually?

A custom serializer writing `writeFieldName()` manually does not necessarily follow bean property naming strategies, because the serializer builds the JSON structure itself. This is one reason to use `provider.defaultSerializeValue()` for child values or stick to the default bean serializer when structural changes are unnecessary.

## 15. Null and Inclusion Configuration from Multiple Sources

A property can be influenced by the mapper's default inclusion and annotations on classes/properties:

```java
mapper.setSerializationInclusion(JsonInclude.Include.NON_NULL);
```

```java
@JsonInclude(JsonInclude.Include.ALWAYS)
private String note;
```

The mapper provides the global policy; annotations can specify per-type or per-property behavior. Besides `NON_NULL`, Jackson has options like `NON_EMPTY`, `NON_DEFAULT`, and `CUSTOM`, each with specific semantics for data types and serializers.

If a field still appears despite the mapper setting `NON_NULL`, inspect annotations and custom serializers. A serializer writing properties manually does not necessarily pass through the same bean property inclusion mechanism. Do not assume global inclusion settings will strip tokens actively written by a custom serializer.

## 16. Verifying Which Serializer/Deserializer Is Actually Selected

Do not check only whether the mapper registered the module or Mix-in. Write a small test with inputs/outputs clearly showing which handler was invoked:

```java
public class MarkerSerializer extends StdSerializer<Money> {
    public MarkerSerializer() {
        super(Money.class);
    }

    @Override
    public void serialize(
            Money value,
            JsonGenerator generator,
            SerializerProvider provider
    ) throws IOException {
        generator.writeString("MARKER-ANNOTATION");
    }
}
```

The module serializer has a different marker:

```java
generator.writeString("MARKER-MODULE");
```

Serialize the same object with the production mapper and inspect the marker. For deserialization, each deserializer can populate a marker field or throw a distinct error in tests. This reveals the actual handler selected instead of guessing from configuration order.

Verify cases including:

- Type serialized directly at root.
- Type appearing as a DTO property.
- Type inside a collection/map.
- Whether property-level annotations differ from type-level.
- With Mix-in registered and without Mix-in registered.
- Modules registered in the application's actual order.
- Annotations enabled/disabled.
- `ObjectReader`/`ObjectWriter` feature overrides.

## 17. Design Rules to Prevent Conflicts

1. **Choose one owner for each type's wire format.** If a class annotation already specifies a serializer, do not register another module serializer for the same type unless explicitly intended.
2. **Use property-level configuration for local exceptions.** Do not change the type-wide serializer just to alter a single field.
3. **Use Mix-ins for unmodifiable classes.** Treat Mix-ins as an annotation overlay layer, not a standalone handler registry.
4. **Use Modules for centralized configuration.** Group related serializers, deserializers, and subtypes into a clearly named module.
5. **Manage module ordering.** Document bootstrap order clearly, but do not rely on a universal "last wins" rule for all extension points.
6. **Keep mappers stable after bootstrap.** Create readers/writers for per-call variations; use separate mappers when a different registry is needed.
7. **Test against the production mapper.** Manually created mappers in unit tests may lack framework modules, Mix-ins, or customizers.
8. **Do not disable annotations globally for a single conflict.** `USE_ANNOTATIONS` affects much critical metadata.
9. **Separate serializers and deserializers.** Both directions have separate configurations and handlers.
10. **Record the Jackson version.** Detailed factory, module, and modifier rules must be verified against the actual dependency.

## 18. Quick Troubleshooting Table by Symptom

| Symptom | First Source to Check | Resolution |
| --- | --- | --- |
| Module serializer does not run | `@JsonSerialize` on class/property or Mix-in | Check whether annotation serializer is chosen before module |
| Shared serializer overridden on one field | Property-level `@JsonSerialize` | Keep if intentional exception; otherwise remove local annotation |
| Mix-in has no effect | `USE_ANNOTATIONS`, target mapping, actual mapper | Inspect mapper, class/member signatures, and annotation introspection |
| Modules A and B write differently | Duplicate handler or modifier registrations | Assign one module to own the type; lock order with tests |
| Wrong JSON field names | `@JsonProperty`, Mix-in, naming strategy, custom serializer | Determine whether names come from introspection or manual writes |
| Null still appears | Property inclusion, class annotation, custom serializer | Check specific inclusion and property serialization path |
| Test differs from endpoint | Production mapper has different modules/customizers | Inject the real mapper or test via application context |
| Reads work but writes fail (or vice versa) | Asymmetric serializer/deserializer registration | Configure and test both directions separately |

## 19. Key Takeaways

- Class/property annotations describe model metadata; property-level annotations are usually specific instructions for a single property.
- Mix-ins add or override annotation metadata on a target without editing the original class; they are not standalone serializers.
- `Module` registers serializers, deserializers, key handlers, subtypes, abstract mappings, and modifiers.
- In the normal Databind path, serializers/deserializers specified directly via annotations are normally looked up before custom handlers registered via modules.
- Later-registered modules often replace duplicate mappings in some simple registries, but there is no universal "last module always wins" rule across all extension points.
- Modifiers have their own pipeline; do not treat them as a universal override for annotation handlers.
- Mapper-wide features establish general policies; annotations can supply more specific behavior per type/property.
- `ObjectReader` and `ObjectWriter` allow overriding certain features per call without mutating the shared mapper.
- `MapperFeature.USE_ANNOTATIONS` disables annotation introspection broadly, including Mix-ins; use only when a mapper is designed to ignore annotations.
- Register modules/Mix-ins before sharing the mapper; use a separate mapper if a different registry is needed.
- Verify behavior using the actual production mapper and tests clearly showing which serializer/deserializer is selected.

When multiple configuration sources affect the same type, determine which source owns that wire format. Use annotations for conventions close to the model, Mix-ins for metadata on unmodifiable classes, Modules for centralized registration, and readers/writers for per-call differences. Avoiding competing declarations and verifying results on your exact Jackson version keeps configuration predictable, testable, and safe from unintended changes.
