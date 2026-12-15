# Distinguishing Reflection Data from a Library's Public Contract When Working with Java Records

> **Scope:** Java 14 – *Record Reflection*. Java 14 originally introduced `record` as a preview feature; **records stabilized in Java 16**, and `java.lang.reflect.RecordComponent` has been an official API since Java 16. This lesson uses Java 17+ and current APIs, without legacy preview syntax or unsuitable older reflection techniques.

## 1. Two Easily Confused Concepts

A Java library may publish a record:

~~~java
public record Invoice(String id, int amount) {}
~~~

At runtime, reflection can return component names `id` and `amount`, types, declaration order, accessor methods, and annotations. However, **the fact that a detail is visible via reflection does not automatically turn that detail into a contract the library commits to maintaining for users**.

**Reflection metadata** describes the compiled and observable structure of a type **at a specific version**. Examples: `Class.isRecord()`, `Class.getRecordComponents()`, `RecordComponent.getName()`, and `RecordComponent.getAccessor()`.

**Public contract** encompasses what the library actually allows consumers to rely on: public types and methods, callable constructors, component names/types/order if a public record is part of the published API, documented behavior, data invariants, errors, and cross-version compatibility policies. If the library has its own JSON/REST/binary API, the **published data-transfer schema** is another contract that must be managed separately.

Separate these three layers:

| Layer | Example | What is guaranteed |
| --- | --- | --- |
| **Runtime structure** | Record has component `id` of type `String`, returned by `getRecordComponents()` | Reflects the currently loaded class structure, per Java Reflection API rules |
| **Library's Java API** | `public Invoice(String id, int amount)`, `id()`, `amount()`, documented `amount >= 0` constraint | Depends on published API and library compatibility policy; public members form the API surface |
| **Data-exchange contract** | JSON keys `"invoice_id"`, `"total_cents"`, required rules, and schema versioning | Exists only when the service/serializer/docs **explicitly specify it**; reflection **does not create this contract automatically** |

A framework can **use reflection to implement** a public contract, but observable data **is no substitute for defining** that contract.

## 2. What Does Record Reflection Provide?

Stable, currently applicable APIs:

| API | Return value / meaning | Key takeaway |
| --- | --- | --- |
| `Class<?>.isRecord()` | `true` if the class is declared as a record | Check before iterating components |
| `Class<?>.getRecordComponents()` | `RecordComponent[]` array, in **exact record-header order** | `null` when class is not a record; empty array when record has no components |
| `RecordComponent.getName()` | Component name in the record header | The Java name in the current class; not automatically a JSON field name |
| `RecordComponent.getType()` | Type as `Class<?>` | For `List<String>`, sees only `List.class` due to type erasure |
| `RecordComponent.getGenericType()` | Declared type as `Type` | Can retain `List<String>` in generic signature; does not auto-validate runtime data |
| `RecordComponent.getAnnotatedType()` | Metadata about annotations at type-use positions | Distinct from declaration annotations on the component itself |
| `RecordComponent.getAccessor()` | `Method` matching the accessor (e.g., `id()`) | Method existing in metadata does not mean every caller has permission to invoke it |
| `RecordComponent.getAnnotations()` / `getAnnotation(...)` | Declaration annotations present at runtime | Depends on `@Retention(RUNTIME)` and appropriate `@Target` |
| `RecordComponent.getDeclaringRecord()` | Record class declaring the component | Helps associate the component with its owning type |

These APIs live in `java.lang` and `java.lang.reflect`; no third-party library is required. `RecordComponent` describes a **record component**, not another name for `java.lang.reflect.Field`.

### 2.1. Checking `null` Properly Before Iterating

~~~java
Class<?> type = String.class;

if (type.isRecord()) {
    for (var component : type.getRecordComponents()) {
        System.out.println(component.getName());
    }
}
~~~

This is a **snippet placed inside a method**, not a standalone runnable program. For `String.class`, `isRecord()` is `false` and `getRecordComponents()` returns `null`. For `record Empty() {}`, `isRecord()` is `true` while the components array has length `0`. Do not equate **not a record** with a **record with zero components**.

### 2.2. Component Order Is Guaranteed; Field Order Is Not

`getRecordComponents()` returns components **in the order declared in the header**, which determines canonical constructor parameter order. By contrast, `getDeclaredFields()` retrieves fields declared by the class and **does not guarantee order**; it can also include static fields or implementation-generated members. Do not infer record components from the order of `getDeclaredFields()` or `getDeclaredMethods()`.

Records do not allow declaring additional regular instance fields beyond component fields, yet they can still have static fields, methods, nested types, etc. Those members are visible via their corresponding reflection APIs while **not being components**.

### 2.3. Generic Types Do Not Mean Data Validation

For `List<String> tags`:

- `component.getType()` is `java.util.List.class`.
- `component.getGenericType().getTypeName()` can be `"java.util.List<java.lang.String>"`.
- The JVM **does not therefore guarantee** every element in the list at runtime is a `String`; Java generic types are subject to *type erasure* and can be bypassed by raw types or unchecked operations.

Reflection reveals the **declared type**, and does not replace validation, null checks, or business invariants.

## 3. Complete Example: Reading Record Metadata with Java 17+

Save as **`RecordReflectionDemo.java`**. The program uses a public nested record so accessor methods can be invoked via reflection from a valid scope, along with a custom annotation to illustrate runtime metadata.

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.RecordComponent;
import java.util.List;
import java.util.Objects;

public class RecordReflectionDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.RECORD_COMPONENT)
    public @interface WireName {
        String value();
    }

    public record Invoice(
            @WireName("invoice_id") String id,
            List<String> tags,
            int amount) {

        public Invoice {
            Objects.requireNonNull(id, "id");
            if (id.isBlank() || amount < 0) {
                throw new IllegalArgumentException("invalid invoice");
            }
            tags = List.copyOf(Objects.requireNonNull(tags, "tags"));
        }
    }

    public record Empty() {}

    public static void main(String[] args)
            throws ReflectiveOperationException {

        Class<Invoice> type = Invoice.class;
        System.out.println(type.isRecord());

        RecordComponent[] components = type.getRecordComponents();
        for (RecordComponent part : components) {
            System.out.println(
                    part.getName() + ":" + part.getType().getSimpleName()
                    + " | accessor=" + part.getAccessor().getName());
        }

        System.out.println(
                components[1].getGenericType().getTypeName());

        WireName annotation =
                components[0].getAnnotation(WireName.class);
        System.out.println(annotation.value());

        Invoice invoice = new Invoice("I-7", List.of("PAID"), 7);
        System.out.println(components[0].getAccessor().invoke(invoice));

        System.out.println(
                String.class.getRecordComponents() == null);
        System.out.println(
                Empty.class.getRecordComponents().length);
    }
}
~~~

Compile and run on JDK 17 or later:

~~~bash
javac --release 17 -encoding UTF-8 RecordReflectionDemo.java
java RecordReflectionDemo
~~~

**Stdout:**

~~~text
true
id:String | accessor=id
tags:List | accessor=tags
amount:int | accessor=amount
java.util.List<java.lang.String>
invoice_id
I-7
true
0
~~~

**Explanation:**

1. `isRecord()` is `true` because `Invoice` is a record. The three component lines preserve **header order**: `id`, `tags`, `amount`.
2. `getType()` gives only `List`, whereas `getGenericType()` shows the declared generic type argument.
3. `@WireName("invoice_id")` is an **illustrative annotation** with `@Retention(RUNTIME)` and `@Target(RECORD_COMPONENT)`, so `getAnnotation` can read it.
4. `getAccessor()` returns the `Method` for `id()`. `invoke(invoice)` calls the accessor and prints `I-7`; in this example, the class and accessor are public and within an accessible scope.
5. `String` is not a record ⇒ `getRecordComponents() == null`. `Empty` is an empty record ⇒ the returned array has length 0.

**Do not confuse an annotation with a serializer:** `@WireName` is merely metadata defined by the program. Java has no built-in mechanism that turns it into JSON key `invoice_id`, serializes it, or commits to API compatibility. A library or adapter **must be written and configured to read that annotation** if you want it to drive data output rules.

## 4. "Visible via Reflection" Differs from "Public for Long-Term Use"

### 4.1. What Is the Public Java API of a Record?

When a library publishes `public record Invoice(String id, int amount)` in an accessible package (especially under the Java Platform Module System, the package must be exported appropriately), Java exposes an API surface such as:

- The `Invoice` type itself and its canonical constructor; for a public record, the canonical constructor has public access.
- Public accessors `id()`, `amount()`.
- `equals`, `hashCode`, `toString` per the record contract, unless validly overridden by the library.
- Additional public methods declared by the library.
- Published invariants and data semantics, e.g., currency unit is cents, non-negative, whether `null` is accepted.

When developers rely on `new Invoice("I-7", 700)` or `invoice.amount()`, they depend on the actual **public Java API**, not merely reflection. Reflection can *identify* those same methods, yet is not the sole definition of public behavior.

### 4.2. An Internal Record Still Has Metadata

~~~java
private record CacheEntry(String internalKey, long expiresAt) {}
~~~

This is an **illustrative declaration inside a class**. From code inside the enclosing class, `CacheEntry.class.isRecord()` still returns `true` and `getRecordComponents()` still reports the component names. However, `CacheEntry` is **private**: the library must not treat `internalKey` or `expiresAt` as a public API for users simply because reflection can observe them.

In particular, `getDeclaredFields()` and `getDeclaredMethods()` inspect **declared members**, which can include private or compiler-generated parts. That list **is not a catalog of members that library users are guaranteed access to**.

### 4.3. When Reflective Accessor Invocation Is Still Blocked

`RecordComponent.getAccessor()` returns a `Method`, yet `Method.invoke(...)` must pass Java access checks. `IllegalAccessException` can occur if the record/class/method is not accessible from the call site. With the module system, a package that is not `exports` (or not `opens` for deep reflection) also restricts access scope.

Do not use `setAccessible(true)` as a default workaround to "bypass" API design. On modern JDKs, module strong encapsulation can block it with `InaccessibleObjectException`, and bypassing access boundaries couples code to implementation details. When building libraries/frameworks, intentionally design public accessors, package exports, or module-opening contracts.

If you must invoke accessors via reflection, handle both access errors and exceptions thrown by the accessor itself. `Method.invoke(...)` can wrap exceptions from the target method inside `InvocationTargetException`; check `getCause()` when logging appropriately rather than treating all failures as "missing component."

## 5. A Common Trap: Auto-Deriving a JSON Schema from Component Names

Suppose a library has the record:

~~~java
public record Invoice(String id, int amount) {}
~~~

A hastily written mapper might iterate `getRecordComponents()` and use `getName()` as keys to produce:

~~~text
{"id":"I-7","amount":700}
~~~

This is **illustrative JSON data**, not output automatically generated by Java. If the public API published the structure:

~~~text
{"invoice_id":"I-7","total_cents":700}
~~~

then those two structures are **two different contracts**. Reflection accurately returns the Java names `id`/`amount`, yet **knows nothing** about the `invoice_id` alias, cent units, required rules, default values, `null`-skipping policies, or API versioning.

Reflection can be convenient when building frameworks, but you still must explicitly decide mapping rules, what annotations mean, how older versions are handled, and how compatibility is tested.

### Standalone Example: Public Adapter with Fixed Keys

Save the code as **`PublicContractDemo.java`**:

~~~java
import java.util.Map;
import java.util.Objects;

public class PublicContractDemo {

    // Internal type: reflection metadata still exists,
    // yet the private type itself is not public API.
    private record InternalOrder(String id, int cents) {}

    public static Map<String, Object> toPublicFields(
            String id, int cents) {

        Objects.requireNonNull(id, "id");
        if (cents < 0) {
            throw new IllegalArgumentException("negative cents");
        }

        InternalOrder model = new InternalOrder(id, cents);

        // API names keys intentionally, not derived from getName().
        return Map.of(
                "order_id", model.id(),
                "total_cents", model.cents());
    }

    public static void main(String[] args) {
        var fields = toPublicFields("T-9", 750);
        System.out.println(InternalOrder.class.isRecord());
        System.out.println(fields.get("order_id"));
        System.out.println(fields.get("total_cents"));
        System.out.println(fields.containsKey("id"));
    }
}
~~~

~~~bash
javac --release 17 -encoding UTF-8 PublicContractDemo.java
java PublicContractDemo
~~~

~~~text
true
T-9
750
false
~~~

`InternalOrder` is a private record, so it still has runtime metadata, yet is not a public data type returned to callers. `toPublicFields` is a **public method** with a contract returning `Map<String,Object>`; in the example, the adapter defines two keys `order_id` and `total_cents`. You should **document these keys** if they are part of the API clients depend on. Renaming the internal component `id` remains possible if the adapter is updated while preserving the public data keys.

`Map.of` returns an unmodifiable map and **does not promise key iteration order**; the example fetches values by key rather than printing the whole map as a canonical format. The example is also **not a JSON serializer**: a real HTTP/JSON API still needs serialization, type/null rules, schema checks, and data compatibility.

## 6. Distinguishing Java Contracts, Metadata, and Framework Rules

| Observation | Is it a public contract? | What decisions should rest on |
| --- | --- | --- |
| `getRecordComponents()` gives names/order/types of a published `public record` | Header components directly affect the Java API; may be a compatibility constraint | API docs, constructor/accessor signatures, and versioning policy |
| `getRecordComponents()` of a private/package-internal record | Does not automatically become a public API commitment | Access boundaries and what the library publishes |
| `getDeclaredFields()` returns a private field | Not automatically | Implementation detail; avoid depending on it |
| `getAnnotation(WireName.class)` returns `invoice_id` | Becomes a contract only if tools/docs define the annotation's meaning | The framework's annotation-processing rules |
| `getGenericType()` returns `List<String>` | It is **declared** type info; does not guarantee runtime data has been checked | Type contract, validation, compatibility |
| `getAccessor()` returns method `id()` | A public method can be valid API; whether it is callable depends on access | Class/method visibility, exports, not relying on private reflection |
| Default `toString()` prints component names | Useful for debugging; does not become a wire format | Use an explicit serializer/schema for communication |
| Library commits to `invoice_id` in JSON | Yes, if published as API | Schema and versioning tests, even when Java model names change |
| Reflection sees a new field added by compiler/tool | Not necessarily an API change | Do not depend on unpromised ordering or details |

Thus, the statement "reflection shows what the current type is" is **true, yet insufficient** to conclude "library users can rely on it forever."

## 7. Library Compatibility When a Record Changes

Suppose a library initially publishes:

~~~java
public record Customer(String id, String name) {}
~~~

A client application may use constructor `new Customer(id, name)`, accessors `id()/name()`, record equality, and metadata via `getRecordComponents()`.

| Change in library version | What does metadata reflect? | Risk to public contract |
| --- | --- | --- |
| Rename `name` → `displayName` | `getName()` and accessor change | Callers using `name()` can break; name-based formatters also change |
| Add `int tier` | Components array gains an element; canonical constructor signature changes | Code calling the old constructor may no longer compile/link unless an overload is kept |
| Swap order of `id` and `name` (same type) | `getRecordComponents()` order changes | JVM signature may still match due to identical types, yet positional constructor semantics and mappings can break silently |
| Change `List<String>` → `List<Integer>` | `getType()` may still be `List.class`, `getGenericType()` changes | Generic contract, source compatibility, and data semantics change |
| Add/remove runtime annotation used by serializer | Reflected annotations change | Wire mapping may change if the framework actually depends on the annotation |
| Change validation rule in canonical constructor | Component metadata may **stay unchanged** | Object creation behavior and business errors have changed |
| Add private static helper | `getDeclaredMethods()` may change | Does not necessarily affect public Java API |
| Change `toString()` rendering | Component metadata may stay unchanged | If clients parse `toString`, clients are fragile for relying on a debug representation |

**Technical conclusion from the table:** Reflection does not by itself determine *source compatibility*, *binary compatibility*, *behavioral compatibility*, or *wire/schema compatibility*. To conclude, you must verify the **specific contract** of each consumption layer.

Renaming a component in a public record is not "just changing metadata": the accessor name changes too. Conversely, changing a private field in a class without separate guarantees may be strictly an implementation change. Evaluate by visibility and published documentation, not by "visibility" via reflection.

## 8. Annotation and Generic Metadata Require Careful Interpretation

### 8.1. `@Target` Determines Location, `@Retention` Determines When It Can Be Read

An annotation can be used on a record component, field, method, parameter, or type use **if its `@Target` declaration permits it**. With annotation:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.RECORD_COMPONENT)
@interface WireName {
    String value();
}
~~~

This is a **declaration snippet**, requiring `import java.lang.annotation.*`. `RecordComponent.getAnnotation(WireName.class)` can read that annotation when attached to a component. Do not infer that the annotation also appears on the field, accessor, or constructor parameter: each reflection site has its own target/propagation rules. `getAnnotatedType()` serves **type-use annotations**, distinct from declaration annotations on the component itself.

If retention is `SOURCE` or `CLASS`, do not expect the annotation to appear via runtime reflection as above. Every annotation-based system needs explicit handling rules and tests at the exact reading site.

### 8.2. Generic Reflection Does Not Recover All Information

`getGenericType()` reflects the type declaration, yet does not replace runtime data checking or resolve every type in a framework. You may encounter generic type variables, parameterized types, and different class loaders; corrupted signature metadata or missing referenced classes can cause generic type reading to fail.

If building a mapper/automated tool, decide how to handle `Type` systematically. Avoid casting every `Type` to `Class<?>` or assuming `getType()` retains all generic arguments. If the goal is merely displaying metadata to learners, type names and generic type names suffice.

## 9. Safe Reflection Practices in Libraries

1. **Identify public types properly.** Do not assume every discovered record is a public DTO; private/internal records still carry metadata.
2. **Check `isRecord()`** or null results before iterating. Preserve component order as promised by the API, rather than relying on field order.
3. **Use public accessors for values** where appropriate: `getAccessor()`, then invoke only in contexts with access rights. Do not open private fields merely to save typing.
4. **Explicitly document schemas and versioning.** If an API requires stable keys, map explicitly or use framework-supported, tested annotations/configurations.
5. **Do not treat metadata as validation.** Constructors can validate input, accessors can have logic, and a generic component still does not prove runtime data is valid.
6. **Handle reflection errors.** Distinguish non-record classes, inaccessible types, invocation failures, unresolvable generic signatures, and business errors from accessors.
7. **Respect module boundaries.** Do not open package/private members deeply just for convenience; module `exports/opens` contracts should be intentional.
8. **Consider overhead.** Tools calling reflection repeatedly can cache `RecordComponent[]`/`Method` metadata keyed by `Class<?>`, with an appropriate class loader policy that does not keep old class loaders alive indefinitely.
9. **Write tests against the public contract.** Test the API/wire format, not just that `getRecordComponents()` returns the right element count.

### A Rule Supporting Compatibility Verification

For a public Java library, at least three kinds of checks are needed **as dictated by real usage**:

- **Java API tests**: a client compiles against/calls published constructors and accessors, verifying key exceptions and invariants.
- **Metadata tests**: if the library **publishes** reflection/annotation rules, verify names, order, types, and annotations that consumer frameworks actually use.
- **External data tests**: if JSON/REST/protocols exist, compare against the locked schema (key names, types, optional/required, null, default data, and version).

You can run these checks across the library/JDK versions the project actually supports. Never treat "a program still compiles" as sole proof that clients did not experience behavioral or data-format changes.

## 10. Common Misconceptions

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| "`getRecordComponents()` sees a field so it is a public field" | The API returns `RecordComponent`, not `Field` | Record components have separate accessors and backing fields; access modifiers still apply |
| "`getDeclaredFields()` returns exact header order" | Reflection does not guarantee field order | Use `getRecordComponents()` to get component order |
| "Just adding `@WireName` automatically renames JSON keys" | Java does not auto-implement serializers for custom annotations | A framework/adapter must be configured to apply it |
| "`getType()` is enough for `List<String>`" | Type erasure hides type arguments from `Class<?>` | Use `getGenericType()` when generic metadata is truly needed |
| "`getGenericType()` proves every element is a `String`" | Metadata reflects declarations, not validating runtime object graphs | Validate input contracts and data |
| "`getAccessor()` can always be invoked" | Reflection must still obey access control and module boundaries | Use publicly accessible APIs and handle access errors |
| "Reading a private component via reflection means it is public API" | Observability differs from usage rights and compatibility commitments | Rely on visibility, exports, and documentation |
| "Renaming private or public components is harmless" | Public records change both accessors and metadata; constructors/semantics may change | Evaluate versioning by consumers and signatures |
| "Default `toString()` is a JSON schema" | `toString()` is for display; its format is not a protocol | Use a published serializer/schema |
| "Unchanged metadata means unchanged API" | Validation, exceptions, and semantics can change while metadata stays identical | Test the behavioral contract |

## 11. Practice Exercises

1. Create `record Book(String isbn, String title)` and print `getRecordComponents()` in order. Try `String.class` and `record Empty() {}` to distinguish null vs. an empty array.
2. Change `List<String>` to `List<Integer>` in a sample record; compare `getType().getName()` and `getGenericType().getTypeName()`. Explain type erasure limits.
3. Create an annotation with `@Target(RECORD_COMPONENT)`, `@Retention(RUNTIME)`; read it via `getAnnotation()`. Try changing retention to observe the effect.
4. Create a private nested record and call `isRecord()` from the enclosing class. Explain why it does not automatically become a public API type.
5. Suppose an API publishes key `invoice_id`, while the internal record currently uses `id`. Write an adapter that outputs the data and tests the key name. Rename the component to `reference`, keeping the external schema compatible.
6. Try swapping the order of two components of the same `String` type; observe the difference between metadata order and canonical constructor parameter meaning.
7. Write an impact table for adding a component to a public record: what needs to be rechecked regarding source/binary compatibility, annotations, schema, and validation behavior?
8. Create an explicit accessor for a record; use `getAccessor()` and call the method within an accessible scope. Explain why metadata does not guarantee every caller has permission to invoke it.

## 12. Official Sources for Reference

- [Oracle Java SE 25 – Class.getRecordComponents](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html#getRecordComponents()): returns null if not a record; component order matches record header.
- [Oracle Java SE 25 – RecordComponent](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/RecordComponent.html): `getType`, `getGenericType`, `getAccessor`, annotations, and related declarations.
- [Oracle Java SE 25 – Record Classes](https://docs.oracle.com/en/java/javase/25/language/records.html): records at the language level and usage.
- [Java SE 21 Language Specification §8.10 – Record Classes](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.10): component, constructor, and accessor contracts.
- [Oracle Java SE 25 – java.lang.reflect](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/package-summary.html): general reflection APIs.

**Takeaway:** Reflection is **how you observe an existing class**, whereas a public contract is **the promise of what clients are allowed to rely on**. With a public record, published components are real API with compatibility impact; however, internal reflection details, custom annotations, and component names do not automatically become a data-exchange schema. Good libraries define, document, and test these contracts separately.
