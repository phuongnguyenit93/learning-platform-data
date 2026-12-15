# Migrating a Data Class to a Record and Checking Consumer Compatibility

Converting a data class (POJO/DTO) into a `record` can make source code more concise and express immutable data modeling intent clearly. However, this constitutes an API contract change if the class is already exposed to other modules, frameworks, or external applications. A record generates accessors named after components, defines a canonical constructor, implements component-based equality, and cannot participate in class inheritance like a regular class.

Therefore, do not perform bulk conversions simply by replacing `class` with `record`. Check how consumers instantiate the object, read/write properties, compare objects, use reflection, serialize data, and depend on superclasses. This lesson covers a controlled migration path, compatibility levels, and testing strategies on modern JDKs.

## 1. When Is a Data Class Suitable for Conversion to a Record?

A record fits when an object primarily represents a fixed set of values determined at creation time and needs no state changes afterward. An API request/response DTO, query result, message, or configuration object is often a good candidate if its contract is stable.

Before converting, verify these conditions:

- Can the object's state be fully represented by a fixed set of components?
- Can the object be initialized via a constructor instead of creating an empty instance and calling setters?
- Can consumers adopt `id()`-style accessors instead of `getId()`, or can compatibility aliases be kept?
- Does the object need mutation after creation?
- Does the class extend a base class or have subclasses?
- Do your frameworks support records and canonical constructors?
- Does value-based equality match business semantics?
- Do components contain collections, arrays, or mutable objects needing defensive copies?

If the object represents an entity with a lifecycle, identity, lazy loading, proxies, or frequent state transitions, a regular class may still be better suited. Records are a data-modeling tool, not a mandatory replacement for every POJO.

## 2. Example DTO Class Before Migration

Suppose a library exposes the following DTO:

```java
import java.math.BigDecimal;
import java.util.Objects;

public final class PaymentSummary {
    private final String paymentId;
    private final BigDecimal amount;
    private String description;

    public PaymentSummary(
            String paymentId,
            BigDecimal amount,
            String description) {
        this.paymentId = Objects.requireNonNull(paymentId);
        this.amount = Objects.requireNonNull(amount);
        this.description = description;
    }

    public String getPaymentId() {
        return paymentId;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public String getDescription() {
        return description;
    }

    public void setDescription(String description) {
        this.description = description;
    }
}
```

Consumers might write:

```java
PaymentSummary summary = new PaymentSummary(
        "PAY-100",
        new BigDecimal("125.50"),
        "Initial payment");

String id = summary.getPaymentId();
summary.setDescription("Reconciled payment");
```

To convert this class to a record, first decide whether `description` genuinely needs to be mutable. If the business model allows modifying the description after creation, switching straight to a record removes the setter and breaks existing usage. If all data is an immutable snapshot, it can be converted as follows.

## 3. Converting the DTO to a Record

```java
import java.math.BigDecimal;
import java.util.Objects;

public record PaymentSummary(
        String paymentId,
        BigDecimal amount,
        String description) {

    public PaymentSummary {
        Objects.requireNonNull(paymentId, "paymentId");
        Objects.requireNonNull(amount, "amount");
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("amount must not be negative");
        }
    }
}
```

After conversion:

- Components generate accessors `paymentId()`, `amount()`, and `description()`.
- The canonical constructor accepts three parameters in exact component order.
- Components are stored in `private final` fields.
- The record class is `final` and cannot be subclassed.
- `equals`, `hashCode`, and `toString` are implemented based on components.
- The compact constructor allows validating and normalizing data before components are assigned.

New usage example:

```java
PaymentSummary summary = new PaymentSummary(
        "PAY-100",
        new BigDecimal("125.50"),
        "Initial payment");

String id = summary.paymentId();
```

The compact constructor does not need to assign fields explicitly. After the constructor body finishes, Java automatically assigns the validated/adjusted parameters to the corresponding components. To normalize a value, reassign the parameter—such as `paymentId = paymentId.strip();`—before the constructor completes.

## 4. API Differences Consumers Must Handle

Converting a class to a record changes several aspects that clients commonly call directly:

| Aspect | Typical Class/POJO | Record | Impact on consumers |
|---|---|---|---|
| Accessor | `getPaymentId()` | `paymentId()` | Source code calling old getters must be updated or use aliases |
| Mutator | May have `setDescription()` | No generated setters | Clients cannot mutate components after creation |
| Constructor | May have no-arg and multiple overloads | Canonical constructor matching components | Frameworks/clients must supply all component values |
| Inheritance | Can extend other classes if non-`final` | Always `final` and extends `java.lang.Record` | Cannot subclass or retain old base classes |
| Equality | Identity by default unless overridden | Component-based comparison | Maps, Sets, caches, and tests may change behavior |
| Reflection | Fields/getters/constructors per class design | Has record component metadata | Framework introspection may pick different binding paths |
| String representation | Depends on custom `toString()` | Component-based default format | Logs/tests asserting old string formats may fail |

Audit actual usage across your codebase and public contracts. A class that looks like a simple DTO may still be consumed by frameworks or external clients under JavaBeans conventions.

## 5. JavaBeans Getters vs. Record Accessors

Accessors generated from record components match component names without `get` or `is` prefixes:

```java
public record User(String id, String activeName, boolean enabled) {
}
```

The accessors are:

```java
user.id();
user.activeName();
user.enabled();
```

`getId()`, `getActiveName()`, and `isEnabled()` are not generated automatically. This affects code calling getters directly as well as introspection tools relying on JavaBeans conventions.

### Keeping Old Getters via Aliases

To let existing consumers keep calling getters during a transition period, declare ordinary methods:

```java
public record User(String id, String activeName, boolean enabled) {
    @Deprecated(forRemoval = false)
    public String getId() {
        return id;
    }

    @Deprecated(forRemoval = false)
    public String getActiveName() {
        return activeName;
    }

    @Deprecated(forRemoval = false)
    public boolean isEnabled() {
        return enabled;
    }
}
```

These aliases can preserve source and binary call sites when old signatures match. However, they do not make the record a mutable JavaBean; frameworks must recognize records or be configured to invoke the right constructors and accessors.

If consumers rely on `Introspector`, property descriptors, or legacy frameworks searching strictly for `getX()`/`setX()`, test directly against that framework version. Getter aliases alone are insufficient if the framework needs a no-arg constructor and setters to hydrate objects.

## 6. Setters and Immutability: Mutable Semantics Cannot Be Preserved via Aliases

Record components live in `final` fields. Thus, you cannot write a setter that mutates a component like a mutable POJO setter.

The following example is invalid because `description` cannot be reassigned after the constructor completes:

```java
public record PaymentSummary(String description) {
    public void setDescription(String description) {
        this.description = description; // Does not compile
    }
}
```

You could declare a method with the setter's name to preserve binary signatures, yet throwing `UnsupportedOperationException` still breaks consumer behavior. A no-op method is even worse because callers assume data updated when nothing changed. Never add fake aliases to claim compatibility.

If clients need to update data, provide a method returning a new record:

```java
public record PaymentSummary(
        String paymentId,
        BigDecimal amount,
        String description) {

    public PaymentSummary withDescription(String newDescription) {
        return new PaymentSummary(paymentId, amount, newDescription);
    }
}
```

Client usage:

```java
summary = summary.withDescription("Reconciled payment");
```

This is a new immutable API; it is not equivalent to the old setter because the original object does not change. If mutable semantics must be preserved for legacy clients, keep a mutable facade/adapter class and convert to/from the record at an internal boundary.

## 7. Constructors, No-Arg Constructors, and Binary Linkage

A record has a canonical constructor matching its component list. A record with components does not automatically get a no-arg constructor. You may declare an overloaded constructor if valid defaults exist:

```java
public record Coordinate(int x, int y) {
    public Coordinate() {
        this(0, 0);
    }
}
```

However, a no-arg constructor only makes sense when `(0, 0)` is a well-defined default state. Do not add a default constructor just to satisfy a framework if it produces invalid objects.

### Canonical Constructors and Binary Compatibility

Suppose the old class had the constructor:

```java
public PaymentSummary(String paymentId, BigDecimal amount, String description)
```

If the new record keeps the exact same component order and types, its canonical constructor has the identical JVM descriptor. Binary clients calling that constructor can still link. However, that alone does not guarantee full API compatibility: getters, setters, superclasses, reflection, and equality may all have changed.

Reordering components, changing types, or adding/removing components typically changes the canonical constructor's descriptor. Binary clients calling the old descriptor will hit `NoSuchMethodError` unless a matching overload is preserved.

Parameter names are not part of JVM method descriptors, yet they can be read via reflection or used by frameworks. Component order is also part of metadata and canonical constructor parameter order, so do not alter it arbitrarily.

## 8. Inheritance and Classes Depending on a Base Class

Records are always `final` with fixed superclass `java.lang.Record`. A record can `implements` interfaces, yet cannot `extends` another business class.

If the legacy POJO extended `BaseDto`, had `protected` fields, or used template methods from a base class, it cannot be converted directly into a record while keeping that inheritance layout. If clients subclassed the old POJO, changing that same class name into a record is a breaking change because records cannot be extended.

Options to handle this:

- Replace inheritance with composition when the relationship only reused data.
- Move shared behavior into interfaces or external services where appropriate.
- Introduce a new record for data transport while keeping the old class as a facade/adapter.
- Publish a new type or API package/version if the inheritance hierarchy was part of the public contract.

Do not force an entity/domain model hierarchy into records just to trim lines of code. Clarify identity, lifecycle, and extensibility requirements before deciding.

## 9. Equality and `hashCode` Shift to Value Semantics

If the old class did not override `equals()` and `hashCode()`, two distinct instances were normally unequal even with identical fields. Records generate equality from components.

Example:

```java
public record UserKey(String tenant, String userId) {
}

UserKey first = new UserKey("acme", "U-10");
UserKey second = new UserKey("acme", "U-10");

System.out.println(first.equals(second)); // true
```

Converting a class that relied on identity equality into a record alters behavior in `HashMap`, `HashSet`, caches, deduplication, and tests. Two keys previously treated as distinct can become equal by value.

Conversely, if the old class defined equality over a subset of fields differing from all new components, converting to a record changes equality semantics. Verify which components genuinely define domain equality.

Do not use a record for entity identity merely because it holds several fields. If two objects with identical data represent two distinct entities, default value equality may not fit.

## 10. Records Have Shallow Immutability: Check Mutable Components

Component fields are `final`, yet referenced objects can be mutable. Example:

```java
public record SearchRequest(String query, List<String> filters) {
}
```

Clients can still mutate the list after record creation:

```java
List<String> filters = new ArrayList<>();
filters.add("active");

SearchRequest request = new SearchRequest("orders", filters);
filters.add("admin"); // request.filters() observes the change
```

To enforce an immutable snapshot, make a defensive copy in the compact constructor:

```java
public record SearchRequest(String query, List<String> filters) {
    public SearchRequest {
        filters = List.copyOf(filters);
    }
}
```

`List.copyOf` produces a list that cannot be modified via the returned reference; it also rejects `null` elements. Define your null policy before using it. For maps and sets, `Map.copyOf`/`Set.copyOf` can be used when semantics and ordering fit.

For arrays, clone both on input and on accessor return if you want to protect state:

```java
public record Payload(byte[] bytes) {
    public Payload {
        bytes = bytes.clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
```

Note: default record equality for array components does not compare array contents using `Arrays.equals`; it uses the component's `equals` semantics, where arrays inherit identity equality. If content-based equality is needed for arrays, override `equals`/`hashCode` or pick a more appropriate data type.

## 11. Validation and Normalization During Migration

Legacy POJOs might validate inside constructors, setters, or a separate `validate()` method. When migrating to a record, invariants should move into the canonical constructor so every instance is valid immediately after creation.

```java
import java.util.Objects;

public record UserProfile(String userId, String email) {
    public UserProfile {
        userId = Objects.requireNonNull(userId, "userId").strip();
        email = Objects.requireNonNull(email, "email").strip();

        if (userId.isEmpty()) {
            throw new IllegalArgumentException("userId is required");
        }
        if (!email.contains("@")) {
            throw new IllegalArgumentException("email is invalid");
        }
    }
}
```

During migration, compare old validation behavior carefully:

- Did old setters allow temporarily invalid intermediate states?
- Did old constructors normalize data the same way the new compact constructor does?
- How were `null`, empty strings, whitespace, and defaults handled?
- Did any clients rely on errors throwing only when setters were called or upon saving?

Records encourage validating invariants at construction time. While often a positive improvement, it is still a behavioral change that must be communicated if consumers previously relied on partially built states.

## 12. Frameworks, JavaBeans, and Data Mapping

Not every framework treats records the same way. Before migrating a framework-managed DTO, confirm your framework version supports:

- Detecting records via reflection.
- Reading record components and `componentName()` accessors.
- Invoking the canonical constructor with exact component order and types.
- Mapping JSON properties, validation annotations, and generic types.
- Generating schemas or query projections from records.

An older JavaBeans framework may look for `getX()` and `setX()`, then require a no-arg constructor to hydrate objects. Records do not satisfy that mutable bean contract by default. Getter aliases help only partway; if the framework requires setters, keep a dedicated mutable DTO or upgrade/configure the framework for record support.

For example, with JSON, renaming components can alter property names under default serializer settings. If external APIs require keeping the JSON contract, annotate property names explicitly as supported by the framework and write contract tests against the exact library version.

With ORMs/entities, distinguish DTOs/projections from entities having identity and lifecycle. Some frameworks support records for projections or query results, while entities needing proxies, lazy loading, or mutation may not suit records. Verify specific framework requirements rather than assuming support from another feature.

## 13. Serialization and Persisted Data

If the old class implemented `Serializable`, do not assume migrating to a record preserves readability of all previously serialized data. Records follow distinct serialization rules: during deserialization, the canonical constructor is invoked. Components, types, and constructor validation can all affect reading data written by older versions.

If records are used with Java object serialization:

- Generate fixtures using the old class version and test deserializing them with the new record version.
- Test component renames, additions/removals, and type changes.
- Verify whether the new canonical constructor rejects legacy data.
- Never treat `serialVersionUID` as an automatic cure-all for schema changes.

For long-term storage or cross-service communication, prefer versioned schemas and serializers with explicit compatibility rules (such as JSON/Avro/Protobuf per system standards). Never use a record's `toString()` output as a serialization format.

## 14. Low-Risk Migration Roadmap

A practical roadmap breaks down into steps:

1. **Inventory consumers:** find constructors, getters/setters, subclasses, reflection, serialization, framework mappings, and equality usages.
2. **Classify contracts:** distinguish internal APIs, public library APIs, wire schemas, and persisted data.
3. **Verify semantics:** decide whether the object is genuinely immutable/value-based, and which components need defensive copies.
4. **Create the new record or migrate the type:** preserve component names, types, and order where possible; avoid unrelated changes in the same release.
5. **Provide adapters:** keep getter aliases or constructor overloads when they preserve semantics; keep a mutable facade if clients still need setters.
6. **Update framework/config:** confirm record support and mappings for serializers, validators, and ORMs.
7. **Run compatibility tests:** source, binary, behavior, reflection, serialization, and integration.
8. **Communicate migration:** deprecate old APIs, supply replacement examples, and publish removal timelines if applicable.
9. **Release with proper versioning:** use a major version or new API type/package for breaking changes.
10. **Monitor post-release:** watch for linkage, mapping, and data errors from upgraded clients.

Keeping the exact same class name is not mandatory when conversion introduces major semantic shifts. Creating `PaymentSummaryRecord` or `PaymentSummaryV2` during transition is sometimes safer than directly replacing a widely consumed public class.

## 15. Example Adapter Preserving Legacy Mutable APIs

If legacy clients require setters while new core code wants an immutable record, maintain a mutable facade converting to and from the record:

```java
import java.math.BigDecimal;

public record PaymentSnapshot(
        String paymentId,
        BigDecimal amount,
        String description) {
}

public final class LegacyPaymentSummary {
    private String paymentId;
    private BigDecimal amount;
    private String description;

    public LegacyPaymentSummary(
            String paymentId,
            BigDecimal amount,
            String description) {
        this.paymentId = paymentId;
        this.amount = amount;
        this.description = description;
    }

    public String getPaymentId() {
        return paymentId;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public String getDescription() {
        return description;
    }

    public void setDescription(String description) {
        this.description = description;
    }

    public PaymentSnapshot toRecord() {
        return new PaymentSnapshot(paymentId, amount, description);
    }

    public static LegacyPaymentSummary fromRecord(PaymentSnapshot snapshot) {
        return new LegacyPaymentSummary(
                snapshot.paymentId(),
                snapshot.amount(),
                snapshot.description());
    }
}
```

This facade preserves mutable semantics for legacy clients while letting new services/domain code accept `PaymentSnapshot`. Adapters make the conversion boundary explicit, though you must decide ownership, when snapshots are taken, and which representation is the source of truth. Avoid letting both representations be mutated independently without synchronization rules.

## 16. Testing Consumer Compatibility

A thorough migration test suite validates multiple contract layers rather than only checking that the record instantiates.

### Source Compatibility

Compile sample clients against the new API. Audit calls to old getters, setters, constructors, subclasses, and framework mappings. If a breaking change is intentional, update sample clients to document the new migration pattern.

### Binary Compatibility

Compile a consumer against the old class version, then run that consumer's bytecode against the new API artifact. Verify whether old method descriptors remain present or whether linkage errors such as `NoSuchMethodError`, `AbstractMethodError`, or `IncompatibleClassChangeError` arise.

Keeping the canonical constructor descriptor unchanged does not mean the whole binary API is preserved. Test getters, setters, constructor overloads, and superclasses separately.

### Behavioral Compatibility

Verify:

- Values after construction and after converting from the old class.
- Validation behavior and exception types.
- Equality/`hashCode` and behavior in maps, sets, and caches.
- Whether previous update operations remain supported or were replaced by value-returning APIs.
- `toString()` if tests or logs depend on the legacy format.

### Reflection and Framework Compatibility

Test `Class.isRecord()`, `getRecordComponents()`, component names/types/order, accessors, and the constructor chosen by frameworks. Run contract tests using the exact versions of JSON serializers, validators, ORMs, or dependency injection used in the application.

### Serialization Compatibility

Create serialized payloads or message fixtures from the prior version. Read them with the new version and confirm mappings, defaults, validation, and errors behave as expected. For schemas outside Java serialization, verify JSON keys or schema registry contracts.

## 17. Pre-Merge Review Checklist

- [ ] Is the object genuinely an immutable value/data carrier?
- [ ] Have all consumers been inventoried?
- [ ] Are JavaBeans getter aliases needed for legacy clients?
- [ ] Are mutable setter semantics strictly required to be preserved?
- [ ] Do the canonical constructor and legacy overloads retain matching descriptors?
- [ ] Do any clients subclass or rely on a base class?
- [ ] Does the new `equals`/`hashCode` affect collections, caches, or identity semantics?
- [ ] Are mutable components defensively copied where needed?
- [ ] Do frameworks and serializers support records at the exact runtime versions?
- [ ] Have legacy serialization fixtures and wire schemas been tested?
- [ ] Have source, binary, behavior, and reflection compatibility tests been run?
- [ ] Have breaking changes, deprecations, and migration guidance been published?

## 18. Takeaways

- Records suit data with stable structure and clear value semantics.
- Record accessors use component names like `id()`, and do not generate `getId()`.
- Getter aliases can preserve part of the source/binary API; mutable setters cannot preserve their semantics in a record.
- Canonical constructors can retain old descriptors if parameter count, types, and order stay unchanged.
- Records are `final`, so old class inheritance hierarchies cannot be preserved.
- `equals`/`hashCode` switch to component-based value semantics, which can alter map/set/cache behavior.
- Records are shallowly immutable; collections, arrays, and mutable objects require defensive copies when snapshots are needed.
- Frameworks must support record constructors/accessors; JavaBeans binders relying solely on no-arg/setters may be incompatible.
- Serialization, JSON schemas, and reflection require dedicated testing.
- Use adapters/facades or versioned APIs when legacy client semantics must be preserved.

Migrating a data class to a record is both a design change and potentially an API change. By inventorying consumers, clarifying value semantics, keeping adapters where necessary, and testing source/binary/behavioral compatibility, teams can adopt records without unexpected client disruptions.
