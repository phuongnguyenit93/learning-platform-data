# Retrieving Components in Order with `getRecordComponents()`

## 1. Goal and Scope

When you need to generate a data interface, read the metadata of a `record`, or look up the canonical constructor via reflection, you need to know **which components a record has and in what order they are declared**. Java provides `Class.getRecordComponents()` to solve this requirement directly.

For example, with:

~~~java
record Invoice(String code, int quantity, boolean paid) {}
~~~

the call:

~~~java
RecordComponent[] components = Invoice.class.getRecordComponents();
~~~

returns the `RecordComponent` objects corresponding to `code`, `quantity`, `paid` **in exact record-header order**. Each element describes a component (name, declared type, accessor, annotations, etc.), rather than holding the values of a specific `Invoice` instance.

**Important version note:** `record` and `getRecordComponents()` have been stable APIs since **Java 16**, supported on Java 17 and modern Java releases. This knowledge remains applicable today. If a project is forced to compile with `--release 14`, you cannot use these code examples as a stable feature; the complete programs in this lesson are verified with **`javac --release 17`** and do not require `--enable-preview`.

## 2. Guaranteed Order from the Record Header

A record header lists *record components* using type-and-name syntax:

~~~java
record Purchase(String id, int units, List<String> labels) {}
~~~

The metadata table represented by `getRecordComponents()`:

| Array index | Component name | Declared type |
| ---: | --- | --- |
| 0 | `id` | `String` |
| 1 | `units` | `int` |
| 2 | `labels` | `List<String>` |

This order is an **API guarantee**, not guesswork based on field order in the class file or method order returned by the JVM. If the author changes the header to `record Purchase(int units, String id, List<String> labels) {}`, the returned order also changes to `units`, `id`, `labels`.

A record class can also contain business methods and `static` fields. For example:

~~~java
record Product(String sku, int quantity) {
    static final String KIND = "product";
    String summary() {
        return sku + ":" + quantity;
    }
}
~~~

`getRecordComponents()` returns **two** elements, `sku` and `quantity`, and **does not** return `KIND` or `summary()`. This method reads the component list of the **record class**, not all members of the class.

Each component normally corresponds to a `private final` field and a public accessor of the same name (for example `sku()`). However, `RecordComponent` is **metadata**, not a `Field` object and not the value returned by the accessor.

## 3. Checking for Record Before Iterating

Method signature:

~~~java
public RecordComponent[] getRecordComponents()
~~~

The method belongs to `java.lang.Class`. Three easily confused cases:

| Reflected class | `isRecord()` | `getRecordComponents()` |
| --- | --- | --- |
| `record A(int x) {}` | `true` | Array of length 1 |
| `record Empty() {}` | `true` | **Empty array** of length 0 |
| `String.class`, or a regular class | `false` | **`null`** |

Therefore, a record **with no components** and a class that **is not a record** are two distinct states. Never assume every result is an array and immediately access `.length`: if passed `String.class`, that operation throws a `NullPointerException`.

The illustrative method snippet below is suitable for placement in a utility class (not yet a standalone `main` program):

~~~java
static String[] componentNames(Class<?> type) {
    if (!type.isRecord()) {
        throw new IllegalArgumentException("Expected a record class");
    }
    return java.util.Arrays.stream(type.getRecordComponents())
            .map(java.lang.reflect.RecordComponent::getName)
            .toArray(String[]::new);
}
~~~

For `record Empty() {}`, the result is `String[0]`; for a regular class, the code reports a meaningful input error. You can replace `throw` with another handling strategy if your application contract needs to distinguish the two input kinds differently.

Notably, `java.lang.Record.class` **is not itself a record class**, so `Record.class.isRecord() == false`; it is the superclass that record classes implicitly extend.

## 4. Reading Metadata in `RecordComponent`

The `java.lang.reflect.RecordComponent` class provides these supported APIs:

| API | Return type | Purpose |
| --- | --- | --- |
| `getName()` | `String` | Exact name as declared in the header |
| `getType()` | `Class<?>` | Runtime type; `List<String>` has `Class` `List.class` |
| `getGenericType()` | `Type` | Declared generic type; can show `List<java.lang.String>` |
| `getAccessor()` | `Method` | Accessor method, e.g. `quantity()` |
| `getDeclaringRecord()` | `Class<?>` | Record class declaring the component |
| `getAnnotations()`, `getAnnotation(...)` | Annotation(s) | Annotations readable via reflection on the component |
| `getAnnotatedType()` | `AnnotatedType` | Annotation info at type-use positions |

Example for `List<String> labels`: `getType().getTypeName()` returns `java.util.List`, while `getGenericType().getTypeName()` returns `java.util.List<java.lang.String>`. This is **declaration-level information**; it does not prove the actual elements inside every `List` instance are objects of exact runtime class `String`, nor does it eliminate Java's type erasure rules.

`getAccessor()` returns the `Method` reflecting the corresponding accessor. If the accessor is explicitly written in the record, that method is still returned by `getAccessor()`. When calling `Method.invoke(instance)`, Java actually invokes the method; normal reflection access rules and exceptions apply.

To read an annotation on a **record component** position, that annotation must target `ElementType.RECORD_COMPONENT` and have `RetentionPolicy.RUNTIME` to be available at runtime. Annotations on fields, methods, or type-use positions are separate metadata locations; they should not be conflated.

## 5. Complete Java 17+ Program to Verify Ordering Directly

Create the file **`RecordComponentOrderDemo.java`**:

~~~java
import java.lang.reflect.RecordComponent;
import java.util.List;

public class RecordComponentOrderDemo {
    public record Purchase(String id, int units, List<String> labels) {
        public static final String KIND = "purchase";

        public String description() {
            return id + ":" + units;
        }
    }

    public record Empty() {}

    public static void main(String[] args) {
        Class<?> type = Purchase.class;
        System.out.println("isRecord=" + type.isRecord());

        RecordComponent[] components = type.getRecordComponents();
        for (int i = 0; i < components.length; i++) {
            RecordComponent component = components[i];
            System.out.println(i
                    + " | " + component.getName()
                    + " | raw=" + component.getType().getTypeName()
                    + " | generic=" + component.getGenericType().getTypeName()
                    + " | accessor=" + component.getAccessor().getName());
        }

        System.out.println("count=" + components.length);
        System.out.println(
                "emptyCount=" + Empty.class.getRecordComponents().length);
        System.out.println(
                "nonRecordIsNull="
                + (String.class.getRecordComponents() == null));
        System.out.println(
                "RecordSuperclassIsRecord=" + Record.class.isRecord());
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac --release 17 -encoding UTF-8 RecordComponentOrderDemo.java
java RecordComponentOrderDemo
~~~

Verified stdout:

~~~text
isRecord=true
0 | id | raw=java.lang.String | generic=java.lang.String | accessor=id
1 | units | raw=int | generic=int | accessor=units
2 | labels | raw=java.util.List | generic=java.util.List<java.lang.String> | accessor=labels
count=3
emptyCount=0
nonRecordIsNull=true
RecordSuperclassIsRecord=false
~~~

Explanation:

1. `isRecord=true` confirms `Purchase` is a record class.
2. The array order is **`id` → `units` → `labels`**, not sorted alphabetically. Array indices start at `0`.
3. `KIND` is a static field and `description()` is a custom method; neither appears in `components`.
4. For component `labels`, the raw type shows `java.util.List`, while the generic type retains `java.lang.String` in the parameter.
5. Record `Empty` has no components, yet the result is still a non-null array of length `0`.
6. `String.class` is not a record, so `getRecordComponents() == null` evaluates to `true`.
7. `Record.class` is a special-purpose superclass in Java, but it is not itself declared with `record` and `isRecord()` returns `false`.

All data at this step is **class metadata**; no values of a concrete `Purchase` instance have been read yet.

## 6. Reading Values from an Instance by Component Position

If you need to display the data of a record instance, use the metadata array in its known order, then invoke each component's accessor:

~~~java
RecordComponent[] parts = invoice.getClass().getRecordComponents();
for (int i = 0; i < parts.length; i++) {
    Object value = parts[i].getAccessor().invoke(invoice);
    // value corresponds to position i in the record header
}
~~~

This snippet **illustrates logic inside a method**: it requires importing `RecordComponent`, having a valid `invoice` object, and handling `Method.invoke` exceptions. `getAccessor()` returns a zero-argument method. For an accessor returning a primitive type such as `int`, `Method.invoke` boxes the result into a wrapper such as `Integer` to return an `Object`.

From component metadata, you can also look up the **canonical constructor**. Its parameter sequence matches **the component types in exact header order**. Therefore, you can use:

~~~java
Class<?>[] types = java.util.Arrays.stream(parts)
        .map(RecordComponent::getType)
        .toArray(Class<?>[]::new);
java.lang.reflect.Constructor<?> ctor =
        invoice.getClass().getDeclaredConstructor(types);
~~~

The snippet above is also **illustrative code**, without its own `main`. `getDeclaredConstructor` takes `Class<?>` arguments **positionally**; changing the type order can cause the lookup to miss the matching constructor or pick the wrong overload if the code is not carefully designed. This method does not instantiate an object on its own; to create an instance, call `newInstance(...)` with the corresponding values.

### Complete Program: Accessor, Annotation, and Constructor

Create the file **`RecordComponentValuesDemo.java`**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Constructor;
import java.lang.reflect.RecordComponent;
import java.util.Arrays;

public class RecordComponentValuesDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.RECORD_COMPONENT)
    public @interface ColumnLabel {
        String value();
    }

    public record Invoice(
            @ColumnLabel("Code") String code,
            int quantity,
            boolean paid) {}

    public static void main(String[] args)
            throws ReflectiveOperationException {
        Invoice invoice = new Invoice("INV-7", 12, true);
        Class<?> type = invoice.getClass();
        RecordComponent[] parts = type.getRecordComponents();

        for (int i = 0; i < parts.length; i++) {
            RecordComponent part = parts[i];
            Object value = part.getAccessor().invoke(invoice);
            ColumnLabel label = part.getAnnotation(ColumnLabel.class);
            String display = label == null ? "-" : label.value();

            System.out.println(i + ":" + part.getName()
                    + "=" + value + "; label=" + display);
        }

        Class<?>[] constructorTypes = Arrays.stream(parts)
                .map(RecordComponent::getType)
                .toArray(Class<?>[]::new);
        Constructor<?> canonical =
                type.getDeclaredConstructor(constructorTypes);
        Object rebuilt = canonical.newInstance("INV-8", 20, false);
        System.out.println("rebuilt=" + rebuilt);
    }
}
~~~

Commands:

~~~bash
javac --release 17 -encoding UTF-8 RecordComponentValuesDemo.java
java RecordComponentValuesDemo
~~~

Verified stdout:

~~~text
0:code=INV-7; label=Code
1:quantity=12; label=-
2:paid=true; label=-
rebuilt=Invoice[code=INV-8, quantity=20, paid=false]
~~~

Explanation:

- `Invoice` has header `(String code, int quantity, boolean paid)`, so the metadata list is **`code, quantity, paid`** in that order.
- `Method.invoke(invoice)` reads values via accessors on the `invoice` instance, producing `INV-7`, `12`, and `true`.
- Annotation `@ColumnLabel("Code")` has runtime retention and target `RECORD_COMPONENT`, so `getAnnotation(ColumnLabel.class)` returns label `Code` for position `0`; the other two components lack this annotation and print `-`.
- The type sequence `String.class, int.class, boolean.class` obtained from `getType()` is passed to `getDeclaredConstructor(...)` to locate the canonical constructor.
- `newInstance("INV-8", 20, false)` constructs a new instance with the exact argument positions, after which `toString()` displays the record as shown.

This example reflects on **a public nested record** inside a public class to illustrate the happy path. A reflection-based library in a real environment must handle access permissions and method/constructor errors: `IllegalAccessException`, `InvocationTargetException`, `InstantiationException`, or other constructor errors may occur depending on types and data.

## 7. Do Not Use `getDeclaredFields()` as the Source of Record Header Order

A common mistake is inferring order from general reflection APIs:

| API | Returned data | Guarantees record header order? |
| --- | --- | --- |
| `getRecordComponents()` | Declared record components | **Yes** |
| `getDeclaredFields()` | Fields declared in the class (including other static fields) | **No** |
| `getDeclaredMethods()` | Methods declared in the class (including accessors and custom methods) | **No** |
| `getMethods()` | Public methods and eligible inherited methods | **No** |

Even if a specific JVM happens to return fields "in order", the Java API **does not guarantee** the order of `getDeclaredFields()`. Fields can also include fields other than components, such as `KIND` in the example. `getDeclaredMethods()` is also not a component table: it can include `description()`, and method order is not guaranteed.

Sorting the `getRecordComponents()` array by name is only appropriate if the application **wants a different order** for business requirements. If the goal is "in declaration order", keep the array returned by the API as-is.

Do not equate "component" with "field value": `RecordComponent` describes a slot in the header; to obtain the **current value of an instance**, use the accessor on an appropriate instance.

## 8. Limitations and Design Decisions

**Order can change when the record definition changes.** For example:

~~~java
record Event(String id, long time) {}
~~~

and the revised version:

~~~java
record Event(long time, String id) {}
~~~

are not two declarations placed in the same file/package; these are **two different versions** of the type. The API returns the exact order of each version, but data encoded purely by position can lose compatibility after a header change. For long-lived storage or communication formats, use a versioned schema or map by published names instead of assuming position `0` is permanently the `id` field.

**Generic metadata is declaration information.** `getGenericType()` can reflect `List<String>` or type variable `T`. It does not verify all runtime values in a collection. If you need to validate values, read the instance and check the actual data.

**Reflection is subject to access control.** For a non-public record or a record inside a module that does not grant appropriate access, calling `getAccessor().invoke(...)` or `Constructor.newInstance(...)` may be disallowed. Do not treat `setAccessible(true)` as a guaranteed solution; respect module boundaries or design appropriate public APIs.

**Accessors can be explicitly written.** When a record author explicitly declares an accessor, calling `getAccessor().invoke(...)` **executes a method**: the method may compute values or throw exceptions. Record metadata does not guarantee that every accessor is side-effect free.

**An empty record is not an error.** `record Empty() {}` has an empty component array. Reflection tools should handle this case naturally if the contract allows it, while distinguishing it from non-record classes that return `null`.

**Annotations have distinct targets and retention.** `getAnnotation(...)` on `RecordComponent` only applies to annotations present at the component position itself and retained until runtime. If you need annotations on the accessor method or field, that is a separate reflection path and should not be mixed into determining component order.

## 9. Practice Checklist and Common Mistakes

1. **Start with a valid `Class<?>`:** obtain it from `MyRecord.class` or `instance.getClass()`; check `isRecord()` when unsure of the type.
2. **Do not confuse `null` with an empty array:** non-record → `null`; empty record → `RecordComponent[0]`.
3. **Retrieve components only with the proper API:** `getRecordComponents()` returns header order; `getDeclaredFields()` has no such guarantee.
4. **Iterate by index when position matters:** `for (int i = 0; i < parts.length; i++)` explicitly tracks position `i`.
5. **Read the right metadata:** `getName()` for name, `getType()` for runtime class, `getGenericType()` for declared generic type, `getAccessor()` for method.
6. **Distinguish schema from value:** metadata APIs do not read values automatically; invoke the accessor on an appropriate instance.
7. **When looking up the constructor, preserve type order:** `Arrays.stream(parts).map(RecordComponent::getType)` gives the canonical constructor's parameter types in header order.
8. **When building generic tools, handle reflection errors:** access permissions, constructor errors, and exceptions thrown during accessor invocation can all occur.
9. **When storing data positionally, manage schema changes:** a single header reorder can change how data is interpreted.
10. **Check Java version:** the API is stable on Java 16+, and examples use Java 17+; do not use it in code required to be compatible with Java 14 without preview.

## 10. Quick Self-Check

**Question 1.** Given `record Pair(int right, int left) {}`, what is the name of the component at position `0`? **`right`**, following header order, not alphabetical order.

**Question 2.** Given `record Empty() {}`, is `getRecordComponents() == null` true? **No**; the API returns an array of length `0`.

**Question 3.** Given `String.class`, what does `getRecordComponents()` return? **`null`**, because `String` is not a record.

**Question 4.** How do you read the name without reading a value? **`RecordComponent.getName()`**. How do you read the value from an instance? **`getAccessor().invoke(instance)`**, when access permissions allow.

**Question 5.** Does `getType()` on `List<String>` show `String` in the generic parameter? **No**; to get the full declared type, use **`getGenericType()`**.

**Question 6.** Can you use the type sequence from `getType()` in component order to find the canonical constructor? **Yes**, because constructor parameter order matches the record header.

**Question 7.** Why should you not use `getDeclaredFields()` to obtain order? Because **there is no array order guarantee** and the field set can include fields other than components.

## Official Documentation

- Oracle Java SE 17, `Class.getRecordComponents()` and `Class.isRecord()`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html#getRecordComponents()
- Oracle Java SE 17, `java.lang.reflect.RecordComponent` class: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/RecordComponent.html
- Java Language Specification 17, §8.10 *Record Classes* and §8.10.1 *Record Components*: https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.10
- Oracle Java SE 17, *Record Classes*: https://docs.oracle.com/en/java/javase/17/language/records.html
- OpenJDK JEP 395, *Records* (finalized feature since Java 16): https://openjdk.org/jeps/395
