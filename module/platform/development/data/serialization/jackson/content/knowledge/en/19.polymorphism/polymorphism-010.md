# Checking Sealed Model Support by Version

Java sealed classes and sealed interfaces allow declaring a type hierarchy whose direct subclasses are controlled at compile time. This characteristic fits polymorphic modeling well: a property can hold multiple concrete types, while only types permitted in the hierarchy can extend or implement the root type.

Jackson can serialize and deserialize polymorphic hierarchies using `@JsonTypeInfo`, `@JsonSubTypes`, or mapper subtype registration. However, the ability to **automatically discover subclasses from the `permits` list of a Java sealed type** depends on the Jackson version:

- Jackson Databind 2.x does not automatically use `getPermittedSubclasses()` to register subtypes of a sealed hierarchy. You must declare `@JsonSubTypes`, call `registerSubtypes()`, or use an extension solution compatible with 2.x.
- Jackson 3.0 adds automatic subtype discovery for Java 17 sealed classes/interfaces. When the root type has `@JsonTypeInfo`, the redundant `@JsonSubTypes` list can be omitted; Jackson extracts subtypes from the sealed declaration.

Therefore, when using a sealed model, check the Java version, Jackson Databind version, type id configuration, and mapper setup. The `sealed` keyword in Java code alone does not guarantee every Jackson version knows how to deserialize subtypes.

## 1. Sealed Classes and Sealed Interfaces in Java

Sealed classes were finalized in Java 17. A sealed type declares its allowed direct subtypes with `permits`:

```java
public sealed interface Payment
        permits CardPayment, BankTransfer {
}

public final class CardPayment implements Payment {
}

public final class BankTransfer implements Payment {
}
```

Each direct subtype must declare one of the valid modifiers:

- `final`: disallows any further subclasses.
- `sealed`: continues restricting allowed subtypes.
- `non-sealed`: reopens the inheritance branch, allowing other classes to extend freely.

Example of a multi-level sealed branch:

```java
public sealed interface Payment
        permits CardPayment, BankPayment {
}

public final class CardPayment implements Payment {
}

public sealed abstract class BankPayment implements Payment
        permits DomesticTransfer, InternationalTransfer {
}

public final class DomesticTransfer extends BankPayment {
}

public final class InternationalTransfer extends BankPayment {
}
```

`Payment` permits `CardPayment` and `BankPayment`; `BankPayment` in turn restricts its own direct subtypes. Each sealed type has its own permitted subtype list.

### 1.1. Java Sealed Types Do Not Automatically Create a JSON Discriminator

The `sealed` keyword is a rule of the Java type system. It does not by itself specify which JSON field differentiates subtypes.

For example, if an API receives:

```json
{
  "kind": "card",
  "last4": "4242"
}
```

Jackson still needs to know that `kind` is the type id and that `card` maps to which Java class. That is the responsibility of polymorphic typing mechanisms such as `@JsonTypeInfo` and subtype registration/discovery.

### 1.2. Why Are Sealed Hierarchies Useful for Jackson?

In regular hierarchies, the subtype set can be extended across modules or packages. Jackson must be given the list of permitted subtypes via annotations or registration APIs.

In sealed hierarchies, Java stores information about direct permitted subtypes. Starting in Java 17, reflection can query this list. Jackson 3.0 leverages that metadata to auto-discover subtypes, reducing duplicate declaration of the same list in `@JsonSubTypes`.

However, a sealed hierarchy only restricts declared branches. If a permitted subtype is `non-sealed`, that branch can still be extended further. If the application requires a truly closed set of implementations, consider using `final` or keeping child levels `sealed`.

## 2. Support Matrix by Version

The key difference to remember is automatic subtype discovery, not whether Java can compile sealed types.

| Platform / Jackson | Sealed Type in Java | Does Jackson Auto-Discover Permitted Subtypes? | How to Configure Polymorphism |
|---|---|---|---|
| Java 15/16 preview | Available as a preview language feature | Depends on Jackson and should not be used as a stable baseline | Explicit subtype configuration required |
| Java 17 + Jackson Databind 2.x | Sealed types are a stable Java feature | No automatic support in core Databind 2.x | `@JsonTypeInfo` with `@JsonSubTypes` or `registerSubtypes()` |
| Java 17+ + Jackson 3.0 | Sealed types directly supported | Yes, from the 3.0 branch; implementation introduced in 3.0.0-rc2 and present in 3.0 GA | `@JsonTypeInfo`; subtypes are taken from the sealed declaration, optionally using `@JsonTypeName` for explicit ids |

Jackson 3.0 was officially released on 2025-10-03 and requires Java 17 or higher for 3.x components. Automatic sealed subtype discovery was introduced to the 3.0 branch in 3.0.0-rc2. Because this is a major version 3 feature, do not assume a newer 2.x release will automatically exhibit the same behavior.

### 2.1. What Is and Is Not in Jackson 2.x?

Jackson 2.x has long included polymorphic typing. You can use a sealed interface as the root type and deserialize into subtypes once they are declared:

```java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = BankTransfer.class, name = "bank")
})
public sealed interface Payment
        permits CardPayment, BankTransfer {
}
```

Here the Java compiler enforces the hierarchy with `permits`, while Jackson 2.x obtains the subtype list from `@JsonSubTypes`. Both lists must stay consistent with each other. Jackson 2.x does not read `permits` automatically simply because the root type is declared `sealed`.

If you prefer not to place annotations on the root type, register subtypes on the mapper:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerSubtypes(
    new NamedType(CardPayment.class, "card"),
    new NamedType(BankTransfer.class, "bank")
);
```

With this approach, the root type still needs `@JsonTypeInfo` or an appropriate polymorphic typing setup so Jackson knows where and how to read the type id.

### 2.2. What Changes in Jackson 3.0?

In Jackson 3.0, sealed subtype discovery is integrated into `JacksonAnnotationIntrospector`. For a sealed type with `@JsonTypeInfo`, Jackson can derive subtypes from Java's permitted list:

```java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
public sealed interface Payment
        permits CardPayment, BankTransfer {
}
```

Repeating `@JsonSubTypes` is unnecessary in standard cases. `@JsonTypeName` on each implementation can define stable type ids:

```java
@JsonTypeName("card")
public final class CardPayment implements Payment {
    private String last4;

    public CardPayment() {
    }

    public CardPayment(String last4) {
        this.last4 = last4;
    }

    public String getLast4() {
        return last4;
    }

    public void setLast4(String last4) {
        this.last4 = last4;
    }
}

@JsonTypeName("bank")
public final class BankTransfer implements Payment {
    private String iban;

    public BankTransfer() {
    }

    public BankTransfer(String iban) {
        this.iban = iban;
    }

    public String getIban() {
        return iban;
    }

    public void setIban(String iban) {
        this.iban = iban;
    }
}
```

With `JsonTypeInfo.Id.NAME`, `@JsonTypeName("card")` and `@JsonTypeName("bank")` make JSON use short, intentional names rather than relying on Java class names.

**Note:** `@JsonTypeInfo` is still required to enable polymorphic handling and define the type id mechanism. Jackson 3.0 auto-discovers subtypes; it does not decide on its own that every sealed class must serialize polymorphically or automatically add a discriminator if the root type does not request one.

## 3. Declaring the Type Id with JsonTypeInfo

`@JsonTypeInfo` describes how Jackson writes and reads subtype information. For example:

```java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
public sealed interface Payment
        permits CardPayment, BankTransfer {
}
```

Key attributes:

- `use`: type id resolution strategy, e.g., `NAME`, `CLASS`, or `MINIMAL_CLASS`.
- `include`: location or format for placing the type id into JSON.
- `property`: field name containing the type id when using `As.PROPERTY`.

With the configuration above, JSON looks like:

```json
{
  "kind": "card",
  "last4": "4242"
}
```

When deserializing into `Payment`, Jackson reads `kind`, finds the subtype named `card`, and instantiates `CardPayment`.

### 3.1. Prefer Stable Type Names

For public APIs or long-lived stored data, use `JsonTypeInfo.Id.NAME` paired with explicit names:

```java
@JsonTypeName("card")
public final class CardPayment implements Payment {
    // fields and accessors
}
```

The `card` type id is part of the JSON contract. It does not change simply because the Java class is renamed from `CardPayment` to `CardPaymentDetails`.

Class-name-based strategies such as `Id.CLASS` or `Id.MINIMAL_CLASS` tightly couple JSON data to package/class names. Renaming packages or refactoring can render stored data unable to deserialize. For untrusted data, never use class names as type ids without an appropriate subtype control policy.

### 3.2. Formats for Placing Type Ids

Common `JsonTypeInfo.As` values:

| Format | Meaning | Illustrative JSON |
|---|---|---|
| `PROPERTY` | Type id is a property inside the object | `{"kind":"card","last4":"4242"}` |
| `WRAPPER_OBJECT` | Type id is a key wrapping the object | `{"card":{"last4":"4242"}}` |
| `WRAPPER_ARRAY` | Type id and payload sit inside an array | `["card",{"last4":"4242"}]` |
| `EXISTING_PROPERTY` | Uses an existing model property as the type id | `{"kind":"card","last4":"4242"}` |

`PROPERTY` is generally readable and compatible with REST APIs. `EXISTING_PROPERTY` fits when the discriminator is a real field of the model and the serializer does not need to emit a separate type-id field. Choose one format and keep it consistent across producers and consumers.

## 4. Example for Jackson 2.x: Explicit Subtype Declaration

The following example uses the same Java sealed interface while declaring subtypes via annotations for compatibility with Jackson Databind 2.x.

```java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;
import com.fasterxml.jackson.annotation.JsonTypeName;
import com.fasterxml.jackson.databind.ObjectMapper;

@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = BankTransfer.class, name = "bank")
})
public sealed interface Payment
        permits CardPayment, BankTransfer {
}

@JsonTypeName("card")
public final class CardPayment implements Payment {
    private String last4;

    public CardPayment() {
    }

    public CardPayment(String last4) {
        this.last4 = last4;
    }

    public String getLast4() {
        return last4;
    }

    public void setLast4(String last4) {
        this.last4 = last4;
    }
}

@JsonTypeName("bank")
public final class BankTransfer implements Payment {
    private String iban;

    public BankTransfer() {
    }

    public BankTransfer(String iban) {
        this.iban = iban;
    }

    public String getIban() {
        return iban;
    }

    public void setIban(String iban) {
        this.iban = iban;
    }
}
```

Deserialize:

```java
ObjectMapper mapper = new ObjectMapper();

Payment payment = mapper.readValue(
    "{\"kind\":\"card\",\"last4\":\"4242\"}",
    Payment.class
);

if (payment instanceof CardPayment card) {
    System.out.println(card.getLast4());
}
```

Serialize:

```java
String json = mapper.writeValueAsString(new CardPayment("4242"));
```

The output carries the `kind` discriminator as configured. `@JsonSubTypes` lets Jackson 2.x know that `card` and `bank` are valid subtypes of `Payment`.

### 4.1. Using registerSubtypes() Instead of JsonSubTypes

If you prefer not to place the subtype list in annotations, register them on the mapper:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerSubtypes(
    new NamedType(CardPayment.class, "card"),
    new NamedType(BankTransfer.class, "bank")
);
```

`registerSubtypes()` is a runtime configuration approach. It fits when the implementation list is determined by the composition root or module wiring. Ensure the mapper reading JSON has all necessary subtypes registered before deserializing.

If annotations and the mapper register the same class with different type ids, establish clear naming rules and avoid overlapping configurations that cause confusion.

## 5. Example for Jackson 3.0: Auto-Discovering Permitted Subclasses

With Jackson 3.0, you can keep `@JsonTypeInfo` on the root type and omit `@JsonSubTypes` in a sealed hierarchy:

```java
import com.fasterxml.jackson.annotation.JsonTypeInfo;
import com.fasterxml.jackson.annotation.JsonTypeName;
import tools.jackson.databind.json.JsonMapper;

@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
public sealed interface Payment
        permits CardPayment, BankTransfer {
}

@JsonTypeName("card")
public final class CardPayment implements Payment {
    private String last4;

    public CardPayment() {
    }

    public CardPayment(String last4) {
        this.last4 = last4;
    }

    public String getLast4() {
        return last4;
    }

    public void setLast4(String last4) {
        this.last4 = last4;
    }
}

@JsonTypeName("bank")
public final class BankTransfer implements Payment {
    private String iban;

    public BankTransfer() {
    }

    public BankTransfer(String iban) {
        this.iban = iban;
    }

    public String getIban() {
        return iban;
    }

    public void setIban(String iban) {
        this.iban = iban;
    }
}

JsonMapper mapper = JsonMapper.builder().build();

Payment payment = mapper.readValue(
    "{\"kind\":\"card\",\"last4\":\"4242\"}",
    Payment.class
);
```

In Jackson 3.0, the introspector can extract `CardPayment` and `BankTransfer` from `Payment`'s permitted subclasses. `@JsonTypeName` supplies the `card` and `bank` ids so JSON does not depend on class names.

### 5.1. Package Name Changes in Jackson 3

Jackson 3 is a major version that is not fully API-compatible with 2.x. Core/Databind packages moved from `com.fasterxml.jackson...` to `tools.jackson...`.

For example:

| Component | Jackson 2.x | Jackson 3.x |
|---|---|---|
| `ObjectMapper` | `com.fasterxml.jackson.databind.ObjectMapper` | `tools.jackson.databind.ObjectMapper` |
| `JsonMapper` | `com.fasterxml.jackson.databind.json.JsonMapper` | `tools.jackson.databind.json.JsonMapper` |
| `JsonParser` | `com.fasterxml.jackson.core.JsonParser` | `tools.jackson.core.JsonParser` |
| `JsonTypeInfo` | `com.fasterxml.jackson.annotation.JsonTypeInfo` | Still uses `com.fasterxml.jackson.annotation.JsonTypeInfo` |

Jackson 3.0 uses the `jackson-annotations` 2.x line, so annotation imports remain under `com.fasterxml.jackson.annotation`. When upgrading, do not mechanically rewrite all imports with one rule; verify each module and artifact.

## 6. Both Java and Jackson Must Meet Runtime Requirements

To use sealed classes/interfaces reliably, the project should compile and run with Java 17 or higher:

```java
public sealed interface Result
        permits Success, Failure {
}
```

If the build uses a Java toolchain, set the corresponding toolchain. Gradle example:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

If compiling with Maven compiler plugin, set the release:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

These are example configurations for Java 17. Jackson 3.x also requires JDK 17+, while Jackson 2.x can run on older Java baselines depending on the release. Even if the application runs on Java 17, using Jackson 2.x still does not automatically provide sealed subtype discovery.

## 7. Supporting Multi-Level Sealed Hierarchies

A sealed type can permit a direct subtype that is itself sealed. For example:

```java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
public sealed interface Payment
        permits CardPayment, BankPayment {
}

@JsonTypeName("card")
public final class CardPayment implements Payment {
}

@JsonTypeName("bank")
public sealed abstract class BankPayment implements Payment
        permits DomesticTransfer, InternationalTransfer {
}

@JsonTypeName("domestic")
public final class DomesticTransfer extends BankPayment {
}

@JsonTypeName("international")
public final class InternationalTransfer extends BankPayment {
}
```

At each level, the sealed declaration defines direct permitted subtypes. If JSON data is deserialized into `Payment`, the type id must point to a valid subtype of `Payment`, such as `card` or `bank`. If deserializing into `BankPayment`, the matching subtypes are `domestic` and `international`.

Do not assume subclasses at every level are mutually interchangeable at every position. The type id must identify a subtype valid for the base type being deserialized.

### 7.1. non-sealed Branches Reopen the Hierarchy

For example:

```java
public sealed interface Payment
        permits CardPayment, PluginPayment {
}

public final class CardPayment implements Payment {
}

public non-sealed class PluginPayment implements Payment {
}
```

`PluginPayment` is a direct permitted subtype, yet because it is declared `non-sealed`, other classes can extend it. The sealed root no longer describes every concrete class that may appear under that branch.

For plugins or extension points, register and control concrete implementations appropriately. Do not treat a sealed root as a complete allowlist if any branch is reopened via `non-sealed`.

## 8. Type Ids and Subtype Names

When using `JsonTypeInfo.Id.NAME`, Jackson needs a name linking JSON to a Java class. It can be declared via:

- `@JsonTypeName("card")` on the subtype.
- `@JsonSubTypes.Type(value = CardPayment.class, name = "card")` on the base type in Jackson 2.x.
- `NamedType` via `registerSubtypes()`.
- Jackson's default naming rules if no custom name is declared.

For durable APIs, use explicit names. For example:

```java
@JsonTypeName("card")
public final class CardPayment implements Payment {
}
```

The `card` type id is the contract; the class name can be refactored independently.

### 8.1. Avoid Relying on Class Names in JSON

`Id.CLASS` places the fully qualified class name into JSON, including package and class names. This couples the schema to source code structure and is inconvenient during refactoring or cross-system integration.

For JSON from untrusted sources, do not enable broad polymorphic deserialization. Use `Id.NAME` with clearly defined subtypes and govern the valid subtype list. A sealed hierarchy narrows the subtype list, but does not replace secure type id design.

### 8.2. Handling Unknown Type Ids

If JSON contains:

```json
{
  "kind": "crypto-wallet",
  "address": "..."
}
```

yet the hierarchy has no subtype with id `crypto-wallet`, Jackson normally throws a subtype-not-found error. This helps detect producer and consumer drift.

If fallback support is desired, consider `defaultImpl` in `@JsonTypeInfo` or a custom type resolver, while clearly defining how unrecognized data is handled. A fallback must never mask an invalid type id or permit instantiating unintended types.

## 9. Testing Sealed Type Support by Version

Do not rely solely on code compiling cleanly. Verify serialization, deserialization, type ids, and the runtime version.

### 9.1. Testing Subtype Deserialization

With the mapper and model matching your version:

```java
String json = """
    {
      "kind": "card",
      "last4": "4242"
    }
    """;

Payment payment = mapper.readValue(json, Payment.class);

assertInstanceOf(CardPayment.class, payment);
assertEquals("4242", ((CardPayment) payment).getLast4());
```

This test verifies the mapper resolves type id `card` to the expected implementation.

### 9.2. Testing Subtype Serialization

```java
Payment payment = new CardPayment("4242");
String json = mapper.writerFor(Payment.class).writeValueAsString(payment);

JsonNode tree = mapper.readTree(json);
assertEquals("card", tree.get("kind").asText());
assertEquals("4242", tree.get("last4").asText());
```

Using a writer typed to the base `Payment` tests polymorphic type ids against the base contract. If serializing a concrete type directly, verify that type metadata still applies as intended.

### 9.3. Testing Round-Trip

```java
Payment original = new CardPayment("4242");
String json = mapper.writerFor(Payment.class).writeValueAsString(original);
Payment restored = mapper.readValue(json, Payment.class);

assertInstanceOf(CardPayment.class, restored);
assertEquals("4242", ((CardPayment) restored).getLast4());
```

Round-trip tests confirm both serializer and deserializer agree on type ids. This test is essential when migrating from Jackson 2.x to 3.x or altering subtype registration.

### 9.4. Testing Disallowed Subtypes

Try a type id outside the hierarchy or unregistered:

```java
String unknownType = """
    {
      "kind": "unknown-payment",
      "reference": "X-1"
    }
    """;

assertThrows(JsonProcessingException.class,
    () -> mapper.readValue(unknownType, Payment.class));
```

Specific exception names and exception APIs may differ between Jackson 2.x and 3.x; what matters is that tests confirm unrecognized subtypes are rejected per application policy.

## 10. Checking the Actual Jackson Version in the Application

In projects with multiple modules or frameworks, the runtime Jackson version may differ from what a developer expects was declared. For instance, framework dependency management might select a different `jackson-databind` version than the one written in a submodule.

Check your build tool's dependency tree:

**Maven:**

```bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-databind
```

**Gradle:**

```bash
./gradlew dependencyInsight \
  --dependency jackson-databind \
  --configuration runtimeClasspath
```

With Jackson 3, group/package namespaces change; adjust dependency filters to your project's actual coordinates. Never mix `jackson-core`/`jackson-databind` 2.x with 3.x in the same application configuration.

You can print versions from class packages or read artifact metadata when investigating at runtime. However, the runtime classpath dependency tree usually shows clearly which dependency pulled in that version.

### 10.1. Checking Modules and Frameworks Too

The application might use:

- Spring Boot or another framework managing Jackson versions.
- Additional Jackson modules for Kotlin, Scala, Java Time, or other datatypes.
- A third-party library bundling a Jackson dependency.

When upgrading major versions, check compatibility across all modules and frameworks. Sealed discovery resides in Databind; upgrading only `jackson-annotations` without upgrading `jackson-databind` does not provide this feature.

## 11. If the Project Still Uses Jackson 2.x

Upgrading to Jackson 3 is not strictly necessary just to use Java sealed types. Options include:

1. Declare `@JsonTypeInfo` and `@JsonSubTypes` on the root type.
2. Call `registerSubtypes()` when configuring the mapper.
3. Use an external module compatible with Jackson 2.x if the project accepts that dependency; verify the exact module, Databind, and Java versions in use.
4. Write a subtype resolver or custom type handling if a specialized contract is needed.

An external module was previously developed to add sealed subtype support for Jackson 2.x; the corresponding implementation was later integrated into Jackson Databind 3.0. If choosing an external module, inspect that module's maintenance status and compatibility matrix rather than assuming every 2.x version is compatible.

For most projects, `@JsonSubTypes` or `registerSubtypes()` is simpler with fewer dependencies. Maintain the subtype list alongside the sealed declaration so a subtype permitted in Java is never omitted from Jackson configuration.

## 12. Checklist for Upgrading from Jackson 2.x to 3.x

When moving to Jackson 3.0 auto-discovery, check:

1. The project compiles and runs on JDK 17 or higher.
2. All Core/Databind artifacts and related modules have migrated to compatible major versions.
3. Core/Databind package imports have switched to `tools.jackson...`.
4. Annotation imports still use `com.fasterxml.jackson.annotation...` matching the annotations line Jackson 3 uses.
5. The base sealed type has `@JsonTypeInfo` with appropriate type id strategy and property.
6. Subtypes are listed in `permits` and can be accessed/instantiated as required by the model.
7. `@JsonTypeName` assigns stable ids to subtypes when using `Id.NAME`.
8. Prior `@JsonSubTypes` annotations can be removed if they only duplicate permitted subtypes without adding extra needed metadata.
9. Manually registered subtypes or those from external modules have been reviewed to avoid redundant/conflicting settings.
10. Tests cover serialization, deserialization, round-trips, unknown type ids, and multi-level hierarchies.
11. The runtime dependency tree confirms the application actually runs Jackson 3.0+.
12. Other Jackson 3 API/behavior changes are checked; a major version upgrade changes more than just sealed subtype discovery.

## 13. Common Misconceptions

**Java 17 has sealed classes, so Jackson 2.x finds subtypes automatically.** False. Java provides permitted subclass metadata; core Databind 2.x does not use that metadata automatically. Subtypes must be declared or handled via an appropriate extension.

**Jackson 3.0 removes `@JsonTypeInfo` as well.** False. Sealed discovery eliminates redundant `@JsonSubTypes` lists; `@JsonTypeInfo` is still required to enable and define polymorphic type handling.

**`@JsonSubTypes` and `permits` are the same mechanism.** `permits` is a Java compiler/runtime rule; `@JsonSubTypes` is Jackson subtype metadata. In Jackson 2.x, both are typically needed when a hierarchy is sealed and JSON requires polymorphism.

**Sealed types guarantee every branch is completely closed.** Not if a permitted subtype is `non-sealed`. That branch can still acquire new implementations.

**Class names can be used as type ids without affecting schemas.** Package/class names can change during refactoring. Use `Id.NAME` and `@JsonTypeName` to stabilize the contract.

**Upgrading jackson-core or annotations is enough.** Sealed subtype auto-detection is a Databind 3.0 feature. Verify the `jackson-databind` dependency and full version alignment.

**Code compiling means polymorphic deserialization works.** Compilation only checks the Java hierarchy. Run tests against the actual mapper to verify type ids, subtype discovery, and constructors/creators.

## 14. Process for Checking Support by Version

When receiving a sealed model from an application, check in order:

1. Identify the JDK used to compile and run; stable sealed types require Java 17+.
2. Identify the actual `jackson-databind` version in the runtime dependency tree.
3. If on Jackson 2.x, verify whether `@JsonSubTypes`, `registerSubtypes()`, or an add-on module provides the subtype list.
4. If on Jackson 3.0+, verify that the base sealed type has `@JsonTypeInfo`.
5. Verify that direct subtypes appear in `permits` and have stable type ids via `@JsonTypeName` where needed.
6. Check whether any `non-sealed` branch opens the subtype set unexpectedly.
7. Verify imports/package namespaces match the Jackson major version.
8. Deserialize JSON for each subtype and verify the concrete class instantiated.
9. Serialize using the base type to verify the discriminator appears accurately.
10. Test an unknown type id and verify rejection/fallback behavior against the contract.

## Conclusion

Sealed classes/interfaces became a finalized Java feature in Java 17, yet automatic discovery of permitted subtypes varies by Jackson version. Core Databind 2.x still requires declaring subtypes via `@JsonSubTypes`, `registerSubtypes()`, or a compatible extension. Jackson 3.0, starting in 3.0.0-rc2 and present in GA, automatically discovers subtypes of Java 17 sealed types when the base type is annotated with `@JsonTypeInfo`; `@JsonTypeName` provides stable type ids. When auditing or upgrading, verify the JDK, runtime Databind version, package namespaces, type id configuration, and test both serialization and deserialization.

## References

- [Jackson 3.0 Release Notes](https://github.com/FasterXML/jackson/wiki/Jackson-Release-3.0) — JDK 17 requirement, release date, and automatic detection of Java 17 sealed classes.
- [Jackson Databind PR #5025](https://github.com/FasterXML/jackson-databind/pull/5025) — implementation and examples of subtype discovery from permitted subclasses.
- [Jackson 3.0.0-rc2 notes](https://cowtowncoder.medium.com/jackson-3-0-0-rc2-minor-update-593306f89e2c) — why `@JsonSubTypes` can be omitted while `@JsonTypeInfo` remains necessary.
- [Java Sealed Classes](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.1.6) — declaration rules for sealed classes and permitted direct subclasses.
