# Impact of Renaming, Changing Types, and Adding Components on Public APIs

Records are great for representing data with stable structure, yet the components of a public record form part of the API visible to clients. Component names, types, and order affect accessors, the canonical constructor, reflection, `equals`, `hashCode`, `toString`, serialization, and record patterns on newer JDKs. Therefore, changing a component is not merely renaming an internal field.

Records were finalized in Java 16 and continue to be supported on modern JDKs. This lesson focuses on source compatibility, binary compatibility, and behavioral compatibility when APIs evolve. Record patterns were standardized in Java 21, so they apply only to clients compiled on JDK 21 or later.

## 1. Record Components Form the Public API

The declaration:

```java
public record Customer(String id, String name) {
}
```

creates a record class with these primary API elements:

- Two components: `id` and `name`.
- Two accessors: `id()` and `name()`.
- Canonical constructor `Customer(String id, String name)`.
- Component-based implementations of `equals`, `hashCode`, and `toString`.
- Record metadata readable via `Class.isRecord()` and `Class.getRecordComponents()`.

The record class is `final`, components are stored in `private final` fields, and the constructor initializes the record's state. Clients can depend directly on accessor names, return types, constructor signatures, or component metadata. Frameworks may also inspect components to generate JSON properties, map data, generate schemas, or invoke the canonical constructor.

Therefore, a public record should be treated as an API contract. When changing components, assess the impact on pre-compiled clients, client source code, persisted data, and frameworks introspecting the record.

## 2. Distinguishing Source, Binary, and Behavioral Compatibility

These three concepts precisely describe the impact of changes:

| Compatibility type | Question to answer | Example failure |
|---|---|---|
| Source compatibility | Does existing client source code still compile against the new API? | `customer.name()` no longer exists |
| Binary compatibility | Do pre-compiled client `.class` files still link and run against the new API? | `NoSuchMethodError` when an old accessor or constructor is removed |
| Behavioral compatibility | Does the program still produce the same results and data as before? | `equals()` changes, `toString()` format changes, JSON field renames |

A change can preserve binary compatibility while breaking behavioral compatibility. Conversely, adding an overloaded constructor can preserve old binary call paths while still changing record metadata and breaking clients relying on reflection.

## 3. Renaming a Component

Suppose the initial API version publishes:

```java
public record Customer(String id, String name) {
}
```

A client calls the accessor:

```java
Customer customer = new Customer("C-100", "Lan");
System.out.println(customer.name());
```

A later version renames `name` to `displayName`:

```java
public record Customer(String id, String displayName) {
}
```

This change creates the accessor `displayName()` and removes the automatically generated accessor `name()`.

### Impact on Source Code

Client source calling `customer.name()` fails to compile against the new API. Clients must update to `customer.displayName()` or use a compatibility method provided by the API.

### Impact on Compiled Binaries

Component names are not part of the canonical constructor's JVM method descriptor. Both constructors share the exact same bytecode-level descriptor:

```text
Customer(String, String)
```

Thus, if you only rename a component while keeping types and order unchanged, existing canonical constructor calls can still link. However, the accessor name changes and the old method descriptor disappears. Pre-compiled binary clients calling `Customer.name():String` may throw `NoSuchMethodError` when run against the new version.

### Impact on Reflection and Frameworks

`Class.getRecordComponents()` returns the new name `displayName`. Frameworks reading record metadata may generate a new property name, alter JSON keys, or change constructor parameter names during mapping. Exact behavior depends on the framework and configuration, yet this must be treated as a public schema change.

Default `toString()` also uses component names, changing output from `Customer[id=C-100, name=Lan]` to `Customer[id=C-100, displayName=Lan]`. Never use a record's `toString()` as a stable storage or wire format.

### Renaming While Keeping the Old Accessor

If older clients must keep working, add an alias method with the old name:

```java
public record Customer(String id, String displayName) {
    /** @deprecated Use displayName() instead. */
    @Deprecated(forRemoval = false)
    public String name() {
        return displayName;
    }
}
```

The `name()` method preserves the old signature so source and binary clients can still call it. This is a normal author-declared method, not a record component. Reflection via `getRecordComponents()` still returns only `id` and `displayName`; `toString()` also uses the new component name.

If the constructor preserves component types and order, the old constructor descriptor stays intact. However, an accessor alias only preserves the method call path; it does not automatically restore component metadata, JSON schemas, or serialization behavior.

## 4. Changing a Component's Type

Suppose the old API was:

```java
public record Invoice(String amount) {
}
```

The new API wants `BigDecimal` for exact monetary representation:

```java
public record Invoice(java.math.BigDecimal amount) {
}
```

Changing the type directly alters two primary elements:

- Canonical constructor changes from `Invoice(String)` to `Invoice(BigDecimal)`.
- Accessor changes from `String amount()` to `BigDecimal amount()`.

Because parameter and return types appear in JVM descriptors, old binary clients invoking the `String`-based constructor or accessor will not find matching methods in the new API without compatibility adapters. Source clients must also adjust how values are created and consumed.

### Preserving Old Constructor and Accessor Using a Renamed Component

If a migration path is needed, change the component to a new name and type, and provide an overloaded constructor plus an alias method:

```java
import java.math.BigDecimal;

public record Invoice(BigDecimal amountValue) {
    public Invoice(String amount) {
        this(new BigDecimal(amount));
    }

    /** @deprecated Use amountValue() to receive BigDecimal. */
    @Deprecated(forRemoval = false)
    public String amount() {
        return amountValue.toPlainString();
    }
}
```

This example retains the `Invoice(String)` constructor and `amount():String` accessor for older clients while the new API uses `amountValue():BigDecimal`. Conversion rules must be clearly defined: string formatting, rounding, scale, and invalid-input handling are all business decisions.

In Java, you cannot declare two methods differing only in return type while sharing the same name and parameter list. Therefore, if you keep the component named `amount` and change its type, you cannot simply add an old `amount()` accessor returning the old type in Java source. Use a new component name with an old-named alias, or publish an adapter or separate API version.

### Changing Generic Types May Leave JVM Descriptors Unchanged

Example:

```java
public record Batch(java.util.List<String> items) {
}
```

Changed to:

```java
public record Batch(java.util.List<java.util.UUID> items) {
}
```

Due to generic type erasure, the accessor in both versions has a JVM descriptor returning `List`. Binary linkage may succeed, yet the source type contract and generic signature have changed. Old clients may fail to compile on rebuild or hit `ClassCastException` when reading elements and casting under old assumptions.

Therefore, never conclude a type change is compatible merely because the JVM descriptor happens to remain unchanged. Evaluate generic signatures, nullability, conversion rules, and actual data.

## 5. Adding a New Component

Suppose the initial version is:

```java
public record Point(int x, int y) {
}
```

A later version adds `z`:

```java
public record Point(int x, int y, int z) {
}
```

The canonical constructor changes from `Point(int, int)` to `Point(int, int, int)`. Without keeping the old constructor, source clients calling `new Point(10, 20)` will fail to compile, and pre-compiled binaries calling descriptor `(II)V` may throw `NoSuchMethodError`.

Adding a component also introduces a new accessor `z()`, alters reflection component lists, and adds `z` to generated methods like `equals`, `hashCode`, and `toString`.

### Preserving the Old Constructor via an Overload

If a default value for the new component has clear meaning, you can retain the old constructor:

```java
public record Point(int x, int y, int z) {
    public Point(int x, int y) {
        this(x, y, 0);
    }
}
```

Old source clients continue calling `new Point(10, 20)` via the two-argument overload. Old binaries can also link against the retained `(II)V` constructor descriptor. New clients can call the three-argument canonical constructor or use `z()`.

A default of `0` makes sense only for this 2D-to-3D coordinate example where `z = 0` is meaningful. For business data, never pick `null`, `0`, empty strings, or arbitrary defaults merely to keep old constructors compiling. Any default value must be defined in the contract.

### Overloaded Constructors Do Not Preserve All Behaviors

Even when the old constructor is kept, the new record carries extra state. Two objects previously equal when `x` and `y` matched may no longer be equal if `z` differs. `hashCode()` and `toString()` also change with the new component. Clients using the record as keys in `HashMap` or `HashSet` must re-evaluate behavior.

## 6. Reordering Components

Component order is part of the canonical constructor and record metadata. Example:

```java
public record Range(int start, int end) {
}
```

Reordered to:

```java
public record Range(int end, int start) {
}
```

Because both components have type `int`, the constructor descriptor remains `(II)V`. Binary clients still link, yet the meaning of the two arguments is swapped. `new Range(10, 20)` still compiles and runs, while storing reversed state. This is a subtle behavioral breaking change because neither compilation nor linkage fails.

If the two components have different types, reordering changes the constructor descriptor and can break binary compatibility. In both cases, the order returned by `getRecordComponents()` and the component order in record patterns are affected.

Avoid reordering components of a published public record. If a new data layout is needed, consider creating a clearly named new type or factory methods whose parameter names make intent explicit.

## 7. Record Patterns Make Component Shape a Source Contract

Record patterns were finalized in Java 21. Clients can destructure records directly:

```java
record Point(int x, int y) {
}

static int manhattanDistance(Object value) {
    if (value instanceof Point(int x, int y)) {
        return Math.abs(x) + Math.abs(y);
    }
    return -1;
}
```

If the record changes from two components to three, source code using `Point(int x, int y)` must be updated to match the new shape. Likewise, reordering or changing component types can break pattern compilation or alter variable bindings.

Record patterns are a Java 21+ feature; Java 16 introduced records without finalized record patterns. When publishing public records consumed by clients on modern JDKs, include record patterns in source compatibility checks if your API encourages destructuring records.

## 8. Impact on `equals`, `hashCode`, and `toString`

The compiler generates these methods from record components. Thus, component changes can alter behavior even when method names and signatures stay identical.

Example adding `z` to `Point`:

```java
Point first = new Point(1, 2, 0);
Point second = new Point(1, 2, 5);

System.out.println(first.equals(second)); // false
```

Before `z` was added, two points sharing `x` and `y` were equal under the compiler-generated contract. Once `z` is added, `z` participates in equality. If the record is used as a map/set key, cache key, deduplication key, or test assertion value, outcomes can change.

`toString()` also exposes new components and updated component names. Never use default `toString()` as JSON, an external log contract, a cache key, or a long-term wire format. If a stable format is needed, define a dedicated serializer or formatting method.

## 9. Serialization and Data Schemas

Records can implement `Serializable`, yet record serialization follows special rules: upon deserialization, the record's canonical constructor is invoked. Values in the stream are matched to components by name; components lacking a matching stream field receive default values, and stream fields not matching any component may be ignored per record serialization rules.

Consequently, renaming or changing component types affects serialized data:

- Renaming a component can stop old data from mapping to the new component; the new component may receive a default value.
- Adding a component leaves old data without a value for it; the canonical constructor receives the default value for that component.
- Changing a type can make stream field types incompatible with the new component and cause deserialization failures.
- Reordering components is not a safe schema migration strategy; serialization maps by name, whereas the canonical constructor receives arguments in component order.

Do not assume `serialVersionUID` automatically solves all record schema changes. If records are persisted long-term, stored in distributed caches, or exchanged across application versions, test with fixtures serialized by old versions and deserialized by new versions. For durable protocols or public wire formats, prefer versioned schemas and serializers with explicit compatibility rules instead of relying directly on Java object serialization.

## 10. Frameworks and Reflection Can Depend on Component Metadata

Many frameworks detect records via `Class.isRecord()` and `getRecordComponents()`, then use component names, types, accessors, or canonical constructors. Component changes can affect:

- JSON properties and field names in API requests/responses.
- Mappings from database rows, query projections, or message payloads.
- Validation annotations and metadata on record components.
- Constructor-based dependency injection or configuration binding.
- Auto-generated OpenAPI/JSON Schemas and API documentation.
- Expressions, templates, or configuration mappings referencing property names.

Not all frameworks handle records identically. Some offer annotations to rename JSON properties or customize constructor mapping. Check your specific framework, version, and configuration rather than inferring behavior from the Java language alone.

For example, if a serializer outputs component `name` as JSON key `name`, renaming the component to `displayName` can alter the wire contract to `displayName`. If external APIs must keep the old key, configure an explicit alias or serializer mapping and write contract tests.

## 11. Summary Matrix of Change Impacts

| Change | Source compatibility | Binary compatibility | Behavior/metadata |
|---|---|---|---|
| Rename component, keep types and order | Callers of old accessor need updates unless aliased | Constructor descriptor unchanged; old accessor disappears without alias | Record metadata, property names, `toString`, and serialization mapping change |
| Change component type | Clients typically need updates for the new type | Constructor/accessor descriptors usually change; erasure may preserve descriptor while changing contract | May alter conversions, `equals`/`hashCode`, and serialization |
| Add component | Canonical constructor calls need updates unless overloaded | Canonical constructor descriptor changes; overload can keep linkage | Component metadata, equality, hash code, `toString`, serialization, and record patterns change |
| Reorder components | May still compile while swapping argument/pattern meaning | If type descriptors match, linkage can succeed | Data meaning and component order change; high risk of silent bugs |
| Add old accessor alias | Can preserve old source callers | Preserves old method descriptor if signature matches | Record component reflection ignores alias; alias needs deprecation policy |
| Add old constructor overload | Can preserve old source calls | Can preserve old constructor descriptor | Does not preserve semantics if new component affects `equals`/`hashCode`/`toString` |

## 12. Strategies for Safely Evolving Public Records

### Keep Components Stable

Before publishing a record, treat component names, types, and order as a long-term contract. Prefer clear, stable representations; avoid placing volatile internal structures directly into public records.

### Use Aliases and Overloads for Controlled Migration

When renaming, keep the old accessor via an alias method marked deprecated. When adding a component, consider keeping the old constructor if a valid default exists. When changing types, introduce a new component with explicit conversion to keep old accessors/constructors during migration when safe to do so.

Do not keep aliases indefinitely if they clutter the API. Document deprecation timelines, planned removal versions, and migration paths.

### Introduce New API Types for Breaking Changes

When major structural changes are needed, consider creating `CustomerV2` or a new DTO in a new API package/version. Adapters can convert between old and new types. This makes compatibility boundaries clearer than repeatedly modifying a published record.

### Use a Class When Structure Must Evolve Frequently

Records fit data carriers with stable state and semantics. If an API frequently adds fields or needs fine-grained control over constructors, validation, mutability, or multiple creation paths, a regular class with factories/builders and explicit accessors may be a better choice.

### Encapsulate Volatile Data in Dedicated Components

Instead of repeatedly adding top-level components to a public record, group fast-changing data into its own type:

```java
public record CustomerProfile(
        String displayName,
        String email,
        String phone) {
}

public record Customer(String id, CustomerProfile profile) {
}
```

This does not eliminate the need to version `CustomerProfile`, yet keeps the evolving boundary isolated in one type and prevents the top-level constructor from endlessly growing parameter counts.

## 13. Testing Compatibility When Modifying Records

Once a public record is released, maintain tests for each contract layer:

1. **Source compatibility:** compile a sample client using the old API against the new source/API.
2. **Binary compatibility:** compile a client against the old API, then run those `.class` files against the new API to catch `NoSuchMethodError`, `NoSuchMethodException`, or other linkage errors.
3. **Constructor compatibility:** verify old overloads still exist with expected descriptors.
4. **Accessor compatibility:** verify old aliases return equivalent values and carry proper deprecation annotations.
5. **Reflection compatibility:** check `Class.isRecord()`, `getRecordComponents()`, names, types, and component order.
6. **Behavioral compatibility:** check `equals`, `hashCode`, `toString`, and map/set key behavior.
7. **Serialization compatibility:** deserialize fixtures produced by previous versions and verify migrated values.
8. **Framework contract:** check JSON properties, database mappings, validation, and generated schemas.
9. **Record patterns:** if clients use Java 21+, recompile record patterns against the new shape.

Example inspection of record metadata:

```java
import java.lang.reflect.RecordComponent;

public class RecordApiInspection {
    public static void main(String[] args) {
        Class<Customer> type = Customer.class;

        if (!type.isRecord()) {
            throw new IllegalStateException("Customer is no longer a record");
        }

        for (RecordComponent component : type.getRecordComponents()) {
            System.out.printf("%s : %s%n",
                    component.getName(),
                    component.getType().getTypeName());
        }
    }
}
```

Metadata tests are particularly valuable when frameworks or clients rely on reflection to map components automatically.

## 14. Review Checklist for Public Record Changes

Before merging a change, reviewers should confirm:

- Which components changed name, type, or order? Were any components added or removed?
- Does the old canonical constructor descriptor still exist? If not, is this an intentionally versioned breaking change?
- Does the old accessor need an alias and deprecation period?
- Does any default value for a new component have clear business meaning?
- Did `equals`, `hashCode`, or `toString` semantics change?
- Do reflection, JSON/schemas, database mappings, or validation rely on component metadata?
- Is there serialized data from older versions that must still be read?
- Do clients using record patterns on JDK 21+ need updates?
- Have migration guides and contract tests been updated?

If a change removes an old constructor/accessor or alters a wire schema, clearly announce it as a breaking change, specify the target version, and supply adapters or migration instructions.

## 15. Takeaways

- A public record's component names, types, and order are part of its API.
- Renaming a component changes its accessor and record metadata; constructor descriptors change only if types or type order change.
- Changing types usually alters constructor/accessor descriptors; generic erasure can mask binary changes without preserving source or behavioral compatibility.
- Adding a component changes the canonical constructor; overloaded constructors can keep old call sites working yet do not preserve `equals`/`hashCode`/`toString` semantics.
- Reordering components of the same type may still link while silently reversing argument meaning.
- Record patterns are a Java 21+ feature and depend on the record's component shape.
- Record serialization maps fields by component name and invokes the canonical constructor; always test against older serialized fixtures.
- Accessor aliases, constructor overloads, adapters, and versioned DTOs are migration tools; select them based on real compatibility needs.
- When structures evolve frequently, consider a regular class or versioned schemas instead of an unstable public record.

Records make data modeling concise and clear, yet exposed components create contracts clients can rely upon. Evaluating source, binary, behavioral, reflection, and serialization compatibility together lets APIs evolve safely on modern Java.
