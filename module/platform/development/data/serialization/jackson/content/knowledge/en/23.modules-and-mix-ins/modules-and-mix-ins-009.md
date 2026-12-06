# Evaluating Low-Level Extensions Like Serializer and Deserializer Modifiers

Jackson provides multiple levels of customization when converting between Java objects and JSON. At a simple level, you can use annotations on classes/properties, converters, or a custom serializer/deserializer for a specific type. At a broader level, **serializer modifiers** and **deserializer modifiers** allow intervening in how Jackson constructs default converters: altering property lists, adjusting builders, or wrapping already-created serializers/deserializers.

These low-level extension points are useful when a rule must be applied systematically across many models, or when you need to change how default databinding is assembled in ways single annotations cannot express. However, they also couple configuration more deeply to databind's internal pipeline, widen the blast radius, and make behavior harder to predict when multiple modules intervene together.

This lesson evaluates the roles of `BeanSerializerModifier` and `BeanDeserializerModifier`, how to register them via modules, how they compare with mix-ins and custom serializers/deserializers, and criteria for choosing an appropriately minimal extension level.

## 1. Jackson's Extension Layers

Jackson can be pictured as having several layers ranging from simple declarations to low-level intervention:

```text
JSON <-> Java object
       |
       +-- Annotations on class/property
       |     @JsonProperty, @JsonIgnore, @JsonFormat, @JsonCreator
       |
       +-- Mix-in
       |     Attach annotations to unmodifiable classes
       |
       +-- Converter / custom serializer / deserializer
       |     Convert a specific type or property
       |
       +-- Modules and providers
       |     Register serializers, deserializers, key handlers, subtypes...
       |
       +-- BeanSerializerModifier / BeanDeserializerModifier
             Intervene in building default converters
```

These layers are not mutually exclusive. A module can register serializers for special types while simultaneously providing modifiers to adjust default bean serializers for a group of models.

The key difference is that **custom serializers/deserializers** typically replace how a type or property is handled with application-written logic. In contrast, **modifiers** receive the default converter Jackson has constructed and can adjust or wrap it.

## 2. What Are Serializer Modifiers and Deserializer Modifiers?

Jackson 2.x provides two primary extension points in the databind package:

- `com.fasterxml.jackson.databind.ser.BeanSerializerModifier`
- `com.fasterxml.jackson.databind.deser.BeanDeserializerModifier`

They are designed to alter how serializers/deserializers are created for beans.

### 2.1. BeanSerializerModifier

`BeanSerializerModifier` allows intervening in stages where Jackson builds a serializer for a bean. Common hooks:

| Hook | Role |
|---|---|
| `changeProperties(...)` | Add, remove, or modify the list of property writers before creating the serializer |
| `orderProperties(...)` | Change property ordering |
| `updateBuilder(...)` | Adjust `BeanSerializerBuilder` after property writers have been prepared |
| `modifySerializer(...)` | Replace or wrap the final bean serializer |
| `modifyArraySerializer(...)` | Adjust array serializer |
| `modifyCollectionSerializer(...)` | Adjust collection serializer |
| `modifyCollectionLikeSerializer(...)` | Adjust collection-like type serializer |
| `modifyMapSerializer(...)` | Adjust map serializer |
| `modifyMapLikeSerializer(...)` | Adjust map-like type serializer |
| `modifyEnumSerializer(...)` | Adjust enum serializer |
| `modifyKeySerializer(...)` | Adjust map key serializer |

Not every hook applies to every Java type. For example, `changeProperties` and `modifySerializer` focus on bean serializers; collection, map, enum, and key serializers have dedicated hooks.

### 2.2. BeanDeserializerModifier

`BeanDeserializerModifier` provides corresponding hooks on the read side:

| Hook | Role |
|---|---|
| `updateProperties(...)` | Adjust property definition list before building the bean deserializer |
| `updateBuilder(...)` | Modify `BeanDeserializerBuilder`, such as properties, ignorable properties, or builder settings |
| `modifyDeserializer(...)` | Replace or wrap the default bean deserializer |
| `modifyEnumDeserializer(...)` | Adjust enum deserializer |
| `modifyReferenceDeserializer(...)` | Adjust deserializer for reference types |
| `modifyArrayDeserializer(...)` | Adjust array deserializer |
| `modifyCollectionDeserializer(...)` | Adjust collection deserializer |
| `modifyCollectionLikeDeserializer(...)` | Adjust collection-like deserializer |
| `modifyMapDeserializer(...)` | Adjust map deserializer |
| `modifyMapLikeDeserializer(...)` | Adjust map-like deserializer |
| `modifyKeyDeserializer(...)` | Adjust map key deserializer |

Specific hooks and signatures may differ across major versions. When implementing, consult the Javadoc for your project's exact Jackson version.

## 3. How Modifiers Participate in the Pipeline

On the serialization side, Jackson analyzes the bean type, discovers properties, creates `BeanPropertyWriter` instances, constructs `BeanSerializerBuilder`, and builds the serializer. Modifiers can intervene in these steps.

On the deserialization side, Jackson analyzes property definitions, builds the builder and settable properties, creates the bean deserializer, and uses it to read objects. Modifiers can change the property model or the final deserializer.

```text
Serialization
  Java type
     |
     v
  Introspect bean properties
     |
     v
  BeanSerializerModifier.changeProperties()
     |
     v
  BeanSerializerModifier.orderProperties()
     |
     v
  BeanSerializerModifier.updateBuilder()
     |
     v
  Create default bean serializer
     |
     v
  BeanSerializerModifier.modifySerializer()
     |
     v
  Serialize JSON


Deserialization
  Java type
     |
     v
  Introspect property definitions
     |
     v
  BeanDeserializerModifier.updateProperties()
     |
     v
  Build settable properties
     |
     v
  BeanDeserializerModifier.updateBuilder()
     |
     v
  Create default bean deserializer
     |
     v
  BeanDeserializerModifier.modifyDeserializer()
     |
     v
  Deserialize Java object
```

The diagram shows a conceptual model of the bean pipeline. Collection, map, enum, key, and reference types have separate serializer/deserializer creation paths. Therefore, if you need to intervene in a container kind, pick the dedicated hook rather than assuming `modifySerializer()` or `modifyDeserializer()` will intercept all types.

## 4. Registering Modifiers via SimpleModule

In Jackson 2.x, `SimpleModule` is a convenient way to register serializers, deserializers, and modifiers:

```java
SimpleModule module = new SimpleModule("api-model-policy");

module.setSerializerModifier(new PublicApiSerializerModifier());
module.setDeserializerModifier(new ImportModelDeserializerModifier());

ObjectMapper mapper = JsonMapper.builder()
        .addModule(module)
        .build();
```

Once the module is added, the mapper uses the modifiers when creating serializers/deserializers within their hook scope.

One module can register multiple kinds of extensions:

```java
SimpleModule module = new SimpleModule("custom-json");

module.addSerializer(Money.class, new MoneySerializer());
module.addDeserializer(Money.class, new MoneyDeserializer());

module.setSerializerModifier(new PublicApiSerializerModifier());
module.setDeserializerModifier(new ImportModelDeserializerModifier());
```

This groups the JSON rules of an integration boundary into one configuration unit. However, do not create one giant module containing unrelated policies. Splitting modules by domain or integration contract makes blast radius easier to reason about.

### 4.1. Configuring the Mapper Before Use

Register the module and finalize configuration before sharing the mapper across multiple threads:

```java
ObjectMapper mapper = JsonMapper.builder()
        .addModule(module)
        .build();
```

Once configuration is complete, the mapper can be reused. Do not toggle modifiers or register modules per request on a mapper shared across threads. If different contracts are needed, create separately configured mappers/readers/writers for each boundary.

## 5. BeanSerializerModifier Example: Removing Internal Properties from Public JSON

An application has multiple public DTOs and wants to exclude internal properties according to a shared convention. If every class had to repeat `@JsonIgnore`, maintenance could become difficult when models come from libraries or are shared across boundaries.

You can create a marker annotation:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface PublicApiModel {
}
```

Modifier:

```java
import com.fasterxml.jackson.databind.BeanDescription;
import com.fasterxml.jackson.databind.SerializationConfig;
import com.fasterxml.jackson.databind.ser.BeanPropertyWriter;
import com.fasterxml.jackson.databind.ser.BeanSerializerModifier;

import java.util.ArrayList;
import java.util.List;

public final class PublicApiSerializerModifier
        extends BeanSerializerModifier {

    @Override
    public List<BeanPropertyWriter> changeProperties(
            SerializationConfig config,
            BeanDescription beanDesc,
            List<BeanPropertyWriter> beanProperties
    ) {
        if (!beanDesc.getBeanClass().isAnnotationPresent(PublicApiModel.class)) {
            return beanProperties;
        }

        List<BeanPropertyWriter> result =
                new ArrayList<>(beanProperties);

        result.removeIf(writer ->
                writer.getName().startsWith("internal")
        );

        return result;
    }
}
```

DTO:

```java
@PublicApiModel
public class UserResponse {
    private String id;
    private String name;
    private String internalRiskScore;
    private String internalNote;

    // Getters and setters
}
```

During serialization, the modifier removes properties whose names start with `internal` from the writer list. JSON retains only the public fields.

Example:

```json
{
  "id": "U-100",
  "name": "An"
}
```

This example illustrates a serialization policy based on a marker type. In real applications, use an explicit property allowlist or dedicated annotations when security rules matter. Rules based on field name prefixes break easily when properties are renamed and do not substitute for sensitive data controls at API boundaries.

### 5.1. Serialization Modifiers Do Not Change Deserialization

Removing a property in `BeanSerializerModifier` only affects the write direction. It does not automatically prevent consumers from sending that property during deserialization.

If both directions must be controlled, define a separate policy for the deserializer, or use appropriate annotations/DTOs. Never assume a single modifier automatically synchronizes serialization and deserialization.

## 6. BeanDeserializerModifier Example: Adjusting the Property Model

On the read side, a modifier can adjust the property list before the builder creates the bean deserializer. For example, an import DTO needs to ignore a deprecated legacy property.

```java
public final class ImportModelDeserializerModifier
        extends BeanDeserializerModifier {

    @Override
    public BeanDeserializerBuilder updateBuilder(
            DeserializationConfig config,
            BeanDescription beanDesc,
            BeanDeserializerBuilder builder
    ) {
        if (LegacyImportRequest.class.isAssignableFrom(
                beanDesc.getBeanClass()
        )) {
            builder.addIgnorable("obsoleteFlag");
        }

        return builder;
    }
}
```

With this configuration, `obsoleteFlag` is marked ignorable in the bean deserializer for the target model kind. This intervenes deeply in the builder, so verify API signatures and behavior on your exact Jackson version.

Another approach is using `updateProperties(...)` to filter or modify `BeanPropertyDefinition` entries before property writers/readers are created. This hook acts on property metadata, not runtime values of individual objects.

### 6.1. When Should You Avoid Modifiers for a Single Property?

If only one field needs to be ignored or renamed, annotations are usually clearer:

```java
@JsonIgnore
private String obsoleteFlag;
```

Or:

```java
@JsonProperty("legacy_name")
private String currentName;
```

Use a modifier when a policy must apply across many models, when classes cannot be edited, or when you need to manipulate metadata/builders in ways annotations cannot express.

## 7. Wrapping the Default Serializer with modifySerializer

The `modifySerializer()` hook receives the bean serializer Jackson built. You can return the original serializer, a replacement serializer, or a delegating wrapper.

Conceptual example: wrapping a serializer to record metrics when a model type is serialized:

```java
@Override
public JsonSerializer<?> modifySerializer(
        SerializationConfig config,
        BeanDescription beanDesc,
        JsonSerializer<?> serializer
) {
    if (!AuditedResponse.class.isAssignableFrom(beanDesc.getBeanClass())) {
        return serializer;
    }

    return new AuditingSerializer(serializer);
}
```

The wrapper must delegate writing to the original serializer:

```java
public final class AuditingSerializer extends JsonSerializer<Object> {
    private final JsonSerializer<Object> delegate;

    @SuppressWarnings("unchecked")
    public AuditingSerializer(JsonSerializer<?> delegate) {
        this.delegate = (JsonSerializer<Object>) delegate;
    }

    @Override
    public void serialize(
            Object value,
            JsonGenerator generator,
            SerializerProvider provider
    ) throws IOException {
        recordSerialization(value.getClass());
        delegate.serialize(value, generator, provider);
    }
}
```

This is an illustrative skeleton. A production wrapper must consider and delegate other capabilities of the original serializer such as `serializeWithType()`, `isEmpty()`, `isUnwrappingSerializer()`, `getDelegatee()`, `replaceDelegatee()`, and contextualization if the original serializer implements `ContextualSerializer`. Omitting these behaviors can break polymorphic type handling, property-level configuration, or property-contextualized serializers.

If the goal is merely HTTP-layer metrics, a framework filter/interceptor may be more appropriate because it observes requests/responses at the boundary. Do not use a serializer modifier for general logging when it can be measured at a higher layer without touching the JSON pipeline.

## 8. Wrapping the Default Deserializer with modifyDeserializer

Similarly, `modifyDeserializer()` receives the constructed bean deserializer. You can use it to add behavior before or after delegating deserialization.

Design example:

```java
@Override
public JsonDeserializer<?> modifyDeserializer(
        DeserializationConfig config,
        BeanDescription beanDesc,
        JsonDeserializer<?> deserializer
) {
    if (!AuditedInput.class.isAssignableFrom(beanDesc.getBeanClass())) {
        return deserializer;
    }

    return new AuditingDeserializer(deserializer);
}
```

A wrapper like `AuditingDeserializer` should call the delegate to perform default binding, then record metrics or check lightweight postconditions.

Do not implement a wrapper by overriding only `deserialize()` while ignoring other methods. Deserializers can support contextualization, resolution, update-in-place, null values, empty values, and polymorphic types. If the wrapper does not forward those behaviors properly, it can alter databinding semantics.

When an entirely new deserializer is needed for a specific type, registering `JsonDeserializer<T>` directly is usually simpler and easier to control. Modifiers fit when selectively intervening in an already-constructed default deserializer.

## 9. How Do Modifiers Differ from Custom Serializers/Deserializers?

| Criterion | Custom Serializer/Deserializer | Bean Modifier |
|---|---|---|
| Goal | Define from scratch how a type or property is read/written | Adjust or wrap the default converter |
| Scope | Registered type/property | Can target multiple beans by metadata/type |
| Complexity | Handles tokens or output directly for target type | Must understand factory lifecycle and hooks |
| Reusing default behavior | Usually no, unless delegating explicitly | A common goal |
| Use case | Value objects with custom wire formats | Cross-cutting policies across many beans |
| Risk | Bugs in parsing/formatting logic | Broad pipeline changes, interaction with other modules |
| Readability | Easy to understand when logic centers on one type | Harder to trace if multiple modifiers intervene |

Examples:

- `MoneyDeserializer` parsing a string or object into `Money`: custom deserializer.
- A modifier wrapping all bean serializers of a response group to apply a common policy: modifier.
- A serializer writing `Money` as a custom ISO string: custom serializer.
- A modifier removing internal properties on every DTO bearing a marker annotation: modifier.

## 10. How Do Modifiers Differ from Mix-ins?

A mix-in is a mechanism for attaching annotations to classes whose source the application cannot or prefers not to edit. For example, a third-party class has a field to exclude:

```java
public abstract class ExternalUserMixIn {
    @JsonIgnore
    abstract String getInternalToken();
}
```

Registration:

```java
ObjectMapper mapper = JsonMapper.builder().build();

mapper.addMixIn(
        ExternalUser.class,
        ExternalUserMixIn.class
);
```

Jackson reads annotations on the mix-in as additional metadata for the target class during introspection.

| Criterion | Mix-in | Serializer/Deserializer Modifier |
|---|---|---|
| Mechanism | Adds annotation metadata | Intervenes in serializer/deserializer construction |
| Fits | Renaming, ignoring, creators, formatting, type info | Editing property writers/definitions, builders, or wrapping delegates |
| Needs token-handling code? | No | May be needed |
| Scope | Target class registered on mapper | Can apply across multiple beans/types |
| Impact on original class | Source untouched | Source untouched, alters runtime pipeline |
| Complexity | Usually low | Usually higher |
| Dynamic logic customization | Limited to annotations | More flexible |

If you only need to add `@JsonIgnore`, `@JsonProperty`, `@JsonCreator`, or `@JsonFormat` to a third-party class, a mix-in is usually the right choice. Modifiers are for cases needing low-level structural or behavioral changes to serializers/deserializers.

## 11. Modifiers and Modules: Related but Distinct Concepts

`Module` is the unit that registers extensions with Jackson. A modifier is one of the extensions a module can register.

With `SimpleModule`:

```java
SimpleModule module = new SimpleModule("integration-json");

module.setSerializerModifier(new IntegrationSerializerModifier());
module.setDeserializerModifier(new IntegrationDeserializerModifier());

mapper.registerModule(module);
```

With a custom module, you can override `setupModule()` and register modifiers via `SetupContext`:

```java
public final class IntegrationModule extends Module {
    @Override
    public String getModuleName() {
        return "integration-json";
    }

    @Override
    public Version version() {
        return Version.unknownVersion();
    }

    @Override
    public void setupModule(SetupContext context) {
        context.addBeanSerializerModifier(
                new IntegrationSerializerModifier()
        );

        context.addBeanDeserializerModifier(
                new IntegrationDeserializerModifier()
        );
    }
}
```

Custom modules fit when grouping many extensions, having dedicated configuration, or registering at a composition root. For a single small modifier, `SimpleModule` usually requires less boilerplate.

### 11.1. Module Order and Multiple Modifiers

A mapper can receive multiple modules. If several modules add modifiers, registration order and application order in the factory pipeline can affect the outcome. For example, the first modifier renames a property while the second filters by name; ordering can change which property gets dropped.

Do not rely on accidental ordering. Instead:

- Group related rules into the same module when possible.
- Avoid two modifiers editing the same property in conflicting ways.
- Register modules in an explicit order where the mapper is built.
- Write integration tests checking final output/input on the fully configured mapper.
- Document which modifier owns a policy to avoid overlapping responsibilities.

## 12. When Are Low-Level Modifiers Worth Using?

Modifiers are usually worth considering in one of these situations:

### 12.1. Cross-Cutting Policy Across Many Beans

For example, a group of response models carries a marker annotation and all internal properties must be removed during serialization. A modifier applies one rule in one place rather than duplicating logic across DTOs.

### 12.2. Unmodifiable Classes Where Mix-ins Are Insufficient

If you must modify property writer lists, sort properties by dynamic metadata, or wrap default serializers, mix-in annotations may fall short. Modifiers provide a deeper intervention point.

### 12.3. Keeping Most Default Databinding

A modifier can delegate to the original serializer/deserializer and add only a narrow behavior. This can be better than rewriting all token handling for a complex bean.

### 12.4. Frameworks or Libraries Building JSON Policies

A Jackson-based library can supply a module for users to register once and apply policies to marked types. Here modifiers shine because deep integration with the factory pipeline is required.

### 12.5. Adjusting Bean Metadata Before Handler Creation

Some rules must modify the property model before serializers/deserializers are built. This is why `changeProperties`, `updateProperties`, or builder hooks exist instead of post-processing objects after reading.

## 13. When Are Modifiers the Wrong Choice?

Do not use a modifier simply because it offers many hooks or seems more powerful than annotations.

| Need | Usually Simpler Choice |
|---|---|
| Omitting one field | `@JsonIgnore` or mix-in |
| Renaming a property | `@JsonProperty`, naming strategy, or mix-in |
| Reading a custom scalar format | Converter or custom deserializer |
| Writing a value object as a scalar | Custom serializer |
| Null policy | `@JsonSetter`, `Nulls` |
| Selecting subtypes | `@JsonTypeInfo`, subtype registry |
| Varying responses per user/request | DTO mapping in service/controller |
| Business validation | Bean Validation / domain service |
| Request/response logging | Framework filter/interceptor or observability layer |

One sign a modifier is overused is needing to check many specific class names, special property names, and runtime flags to decide behavior. In that case, splitting DTOs or modules by contract is often better than maintaining a hard-to-trace global rule engine.

## 14. Blast Radius and Maintainability

Modifiers are registered on the mapper/module and can impact any type satisfying hook conditions. This alters the behavior of classes the modifier author does not directly own.

Common risks:

- A new DTO accidentally matches the condition and gets altered output.
- A property rename prevents the filtering rule from matching.
- Another module adds a custom serializer/deserializer, causing the modifier not to be called as expected.
- A wrapper fails to delegate all capabilities of the original serializer/deserializer.
- Upgrading the Jackson version changes SPI APIs or pipeline ordering.
- Global configuration impacts other APIs sharing the mapper.

To reduce risk:

1. Restrict scope using explicit marker annotations, base classes, or packages.
2. Avoid conditions based on class name substrings when explicit metadata can be used.
3. Do not mutate the global mapper per request.
4. Write tests for the complete mapper after all modules are registered.
5. Document the policy and affected types.
6. Check release notes/Javadoc when upgrading major versions.
7. Prefer public extension APIs over accessing databind internal fields or classes.

## 15. Thread Safety and Modifier Lifecycle

Jackson normally caches constructed serializers/deserializers for reuse. Therefore, modifiers and the handlers they produce should be stateless or hold only immutable configuration.

Avoid:

- Storing current user or request context in modifier fields.
- Mutating shared property lists after serializers have been cached.
- Holding one request's parser/generator for use in another request.
- Creating a new mapper inside every hook.
- Re-registering modules repeatedly on a shared mapper.

If a policy requires per-request data, use appropriate contextual/provider APIs or move that decision to the application layer. Serializers/deserializers are infrastructure components that can be used concurrently by many threads.

## 16. Modifiers and Non-Bean Types

The names `BeanSerializerModifier`/`BeanDeserializerModifier` contain "Bean" because they primarily intervene in the bean pipeline. Jackson has dedicated hooks for arrays, collections, maps, enums, reference types, and map keys.

For example, if you need to alter how all `Map` instances are serialized, look at `modifyMapSerializer()`; if you need to alter how map keys are read, look at `modifyKeyDeserializer()`. Do not try to treat a map as a POJO using `changeProperties()`.

Some types have serializers/deserializers registered directly by modules or handled specially. Bean modifiers are not universal filters intercepting every token and every type. Before writing one, identify the actual target type, what the serializer/deserializer factory selects, and the corresponding hook.

## 17. Example Module Organization for an API Boundary

You can group public API policies into one module:

```java
public final class PublicApiJacksonModule extends SimpleModule {
    public PublicApiJacksonModule() {
        super("public-api-json");

        setSerializerModifier(new PublicApiSerializerModifier());
        setDeserializerModifier(new PublicApiDeserializerModifier());

        addSerializer(Money.class, new MoneySerializer());
        addDeserializer(Money.class, new MoneyDeserializer());
    }
}
```

Build the mapper:

```java
ObjectMapper publicApiMapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .addModule(new PublicApiJacksonModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .build();
```

This mapper represents a specific boundary. If the persistence layer or message consumers have different contracts, use another mapper with corresponding modules.

You do not need a separate mapper for every endpoint. Only split when JSON policies genuinely differ and sharing a mapper would cause conflicts.

## 18. Testing Modifiers

Because modifiers act during handler creation, tests should use a mapper with the module registered as in the real application.

### 18.1. Testing Serializer Modifiers

```java
@Test
void shouldRemoveInternalPropertiesFromPublicModel() throws Exception {
    SimpleModule module = new SimpleModule();
    module.setSerializerModifier(new PublicApiSerializerModifier());

    ObjectMapper mapper = JsonMapper.builder()
            .addModule(module)
            .build();

    UserResponse response = new UserResponse();
    response.setId("U-100");
    response.setName("An");
    response.setInternalNote("private");

    JsonNode json = mapper.readTree(
            mapper.writeValueAsString(response)
    );

    assertEquals("U-100", json.path("id").asText());
    assertFalse(json.has("internalNote"));
}
```

This test verifies wire format output. Add tests for classes lacking the marker annotation to ensure the modifier does not act outside its scope.

### 18.2. Testing Deserializer Modifiers

If a modifier marks properties ignorable or alters the builder, test both when the property is present and when it is absent:

```java
@Test
void shouldIgnoreLegacyPropertyForImportRequest() throws Exception {
    SimpleModule module = new SimpleModule();
    module.setDeserializerModifier(
            new ImportModelDeserializerModifier()
    );

    ObjectMapper mapper = JsonMapper.builder()
            .addModule(module)
            .build();

    LegacyImportRequest request = mapper.readValue(
            """
            {
              "name": "batch-1",
              "obsoleteFlag": true
            }
            """,
            LegacyImportRequest.class
    );

    assertEquals("batch-1", request.getName());
}
```

This test assumes the builder modifier marked `obsoleteFlag` as ignorable and the class has a `name` property. If mapper unknown-property policies vary, verify behavior under the actual configuration.

### 18.3. Testing Module Interactions

When multiple modules are registered together, test the final mapper with:

- Production module ordering.
- Directly registered custom serializers/deserializers.
- Mix-ins added to the mapper.
- Property-level annotations.
- Root/generic types where applicable.
- Classes outside the modifier's scope.

These are contract tests, not merely isolated modifier tests.

## 19. Criteria for Choosing the Extension Level

Use the table below when deciding on a solution:

| Question | If the Answer Is "Yes" |
|---|---|
| Only need to change annotation metadata? | Use annotations or mix-ins |
| Only one type needs a custom wire format? | Use a custom serializer/deserializer |
| Only converting one source type to one target type? | Consider a converter |
| Need to apply a rule across many default beans? | Consider a modifier |
| Need to modify property writers/definitions or builders? | Modifiers are the right extension point |
| Need to handle all collections/maps/enums? | Choose the specialized hook for that kind |
| Need to vary by request/user? | Move logic to the application layer or controlled contextual API |
| Logic depends heavily on private databind details? | Reconsider design due to high upgrade cost |

A good modifier has narrow scope, clear applicability conditions, preserves default behavior outside its changes, and has tests for both matching and non-matching cases.

## 20. Common Mistakes

**Using a modifier to rename a single property.** Annotations or mix-ins are easier to read.

**Assuming BeanSerializerModifier applies to every type.** Arrays, collections, maps, enums, and keys have separate hooks; directly registered custom serializers can follow different paths.

**Wrapping a serializer without delegating serializeWithType.** Polymorphic type metadata can be lost or written incorrectly.

**Wrapping a deserializer while skipping contextualization/null/update methods.** Property annotations, null handling, or update-in-place may break.

**Mutating shared metadata lists directly.** Understand the lifecycle and avoid holding mutable state once handlers are cached.

**Using a global modifier for a single API.** A shared mapper can alter output at other boundaries. Use properly scoped mappers/modules.

**Registering multiple modifiers that edit the same property.** Results depend on order and become hard to predict. Consolidate policies or define explicit order.

**Storing request-specific state in a modifier.** Modifiers can be used concurrently. Hold only immutable configuration.

**Using low-level hooks instead of validation.** Modifiers are not the right place for full business rules.

**Not testing the mapper after registering all modules.** Testing a modifier in isolation misses conflicts when running alongside mix-ins or other custom serializers.

## 21. Controlled Modifier Implementation Workflow

1. **Describe the behavior to change:** which properties, read or write direction, which group of types?
2. **Check higher-level solutions:** are annotations, mix-ins, converters, or dedicated serializers/deserializers sufficient?
3. **Identify the right hook:** property list, builder, bean serializer/deserializer, or collection/map/enum hook?
4. **Restrict scope:** marker annotations, base types, or explicit metadata conditions.
5. **Preserve default behavior:** delegate to the original handler if only adding one behavior.
6. **Design statelessly:** store no request state; keep handler configuration immutable.
7. **Register via a module:** build the complete mapper at the composition root.
8. **Check module order:** avoid two extensions modifying the same metadata piece.
9. **Write contract tests:** verify output/input, out-of-scope types, and module interactions.
10. **Evaluate upgrades:** review Javadoc/release notes when changing Jackson major versions.

## 22. Conclusion

`BeanSerializerModifier` and `BeanDeserializerModifier` are low-level extension points allowing Jackson to customize how default serializers/deserializers are created. They can modify property metadata, property ordering, builders, or wrap final handlers; arrays, collections, maps, enums, and keys have separate hooks. Registering modifiers via `SimpleModule` or custom modules groups policies into a configuration boundary.

Modifiers are worthwhile when a cross-cutting rule applies to many beans or when intervening in the lifecycle in ways annotations cannot express. If you only need to add annotations to classes you do not own, mix-ins are usually simpler; if a type has a custom format, custom serializers/deserializers are usually clearer. Narrowing modifier scope, keeping handlers stateless, delegating full capabilities, and testing the mapper after all modules are registered will reduce risk as the application evolves or Jackson versions are upgraded.

## References

- [Jackson Databind — BeanSerializerModifier API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/ser/BeanSerializerModifier.html)
- [Jackson Databind — BeanDeserializerModifier API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/deser/BeanDeserializerModifier.html)
- [Jackson Databind — BeanSerializerBuilder API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/ser/BeanSerializerBuilder.html)
- [Jackson Databind — BeanDeserializerBuilder API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/deser/BeanDeserializerBuilder.html)
- [Jackson Databind — SimpleModule API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/module/SimpleModule.html)
- [Jackson Databind — Module API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/Module.html)
- [Jackson Annotations — JsonIgnore API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/JsonIgnore.html)
