# Identifying a Record via `Class.isRecord` in Java Reflection

## 1. Goal: Knowing Whether a Type Is Truly a Record

In applications that inspect data type structure at runtime (serialization, mapping, schema generation, contract testing, developer tools), you may receive a `Class<?>` object without knowing whether that type was declared with `record` or with a regular `class`.

Since **Java 16**, `record` has been an official language feature. Java provides the Reflection method:

~~~java
boolean isRecord = SomeType.class.isRecord();
~~~

**`Class.isRecord()` returns `true` if and only if the `Class` object represents a record class.** For other classes, interfaces, enums, primitive types, and array types, it returns `false`. This is the direct answer to the question *"is this type a record class?"*.

Example:

~~~java
record Point(int x, int y) {}
class PointClass {
    int x;
    int y;
}

System.out.println(Point.class.isRecord());      // true
System.out.println(PointClass.class.isRecord()); // false
~~~

Both declarations can carry the same `x, y` data, but only the first declaration has the nature of a **record class**. Detection is based on type metadata, **not on how many fields the class has, or whether it has getters/setters or `equals/hashCode`**.

The main examples in this lesson use **Java 17+** and stabilized APIs, without relying on the preview record syntax of older releases.

## 2. `isRecord()` Is a Method on `Class`, Not on Each Record Instance

Full signature:

~~~java
public boolean isRecord()
~~~

The method belongs to `java.lang.Class`. Therefore, it checks **a type**, not the values of components inside a record object:

~~~java
record User(long id, String name) {}

Class<?> type = User.class;
boolean yes = type.isRecord(); // true
~~~

With an existing object at runtime:

~~~java
Object value = new User(7L, "Lan");
boolean yes = value.getClass().isRecord(); // true
~~~

**Be careful with `null`:** calling `null.getClass()` throws a `NullPointerException`. If an API needs to accept `null`, check first:

~~~java
static boolean isRecordInstance(Object value) {
    return value != null && value.getClass().isRecord();
}
~~~

This is a helper method that can be placed in any class. It means: *was this non-null object created from a record class?*

For a concrete object, the expression `value instanceof java.lang.Record` can also identify a record instance, because record classes directly extend `java.lang.Record`. However, when you are working with **`Class<?>` metadata** and want to query components via Reflection, `Class.isRecord()` is the appropriate API and expresses the intent most clearly.

## 3. Easily Confused Cases

| `Class<?>` object | `isRecord()` | Reason |
| --- | --- | --- |
| `Person.class` with `record Person(...)` | `true` | Truly a record class |
| `Empty.class` with `record Empty()` | `true` | A record can have **0 components** |
| `GenericBox.class` with `record GenericBox<T>(T value)` | `true` | A record is still a record when it has type parameters |
| `Regular.class` with `class Regular {...}` | `false` | Regular class, even if immutable and having getters |
| `State.class` with `enum State {...}` | `false` | Enum is a different declaration kind |
| `Runnable.class` | `false` | Interface is not a record class |
| `Person[].class` | `false` | This is an **array-representing class**, whose elements can be records |
| `int.class` | `false` | Primitive type |
| `void.class` | `false` | Not a record |
| `java.lang.Record.class` | `false` | This is the **abstract base class**, not itself a record class |

An important case: **`Person[].class.isRecord()` is `false`**, whereas `Person.class.isRecord()` is `true`. If you have an array type and the goal is to identify the **element type**, you need `getComponentType()`:

~~~java
Class<?> arrayType = Person[].class;
System.out.println(arrayType.isRecord());                   // false
System.out.println(arrayType.getComponentType().isRecord()); // true
~~~

`getComponentType()` is only meaningful when `Class.isArray()` is `true`; for non-array types, it returns `null`. Only call `isRecord()` afterward once you have checked appropriately.

A record **nested inside a class**, a **local record inside a method**, or a **generic record** is still a record class. Declaration location and type name do not change the result of `isRecord()`.

## 4. After Identification: Using `getRecordComponents()`

`Class.isRecord()` answers whether it **is a record**. If you want to read the structure of a record, call:

~~~java
java.lang.reflect.RecordComponent[] parts =
        Person.class.getRecordComponents();
~~~

The behavior specified by Java SE is:

- If `Class` is a record: returns a **non-null array** of `RecordComponent` instances, in **exact declaration order in the header**.
- If the record has no components, for example `record Empty() {}`: returns a **0-length array**, not `null`.
- If the type **is not a record**: returns **`null`** (not an empty array).

Therefore, the safe usage pattern is:

~~~java
static void showComponentCount(Class<?> type) {
    if (!type.isRecord()) {
        System.out.println("Not a record");
        return;
    }
    System.out.println(type.getRecordComponents().length);
}
~~~

The snippet above is a **method fragment** to place in an appropriate class. Do not write `type.getRecordComponents().length` before being certain `type` represents a record class; for a regular class, that causes a `NullPointerException`.

Distinguishing **not a record** from an **empty record** is useful when writing libraries: these two cases have different contracts, even though the "number of data components" at a glance may both be 0.

## 5. Information You Receive from `RecordComponent`

Each `java.lang.reflect.RecordComponent` describes **one component written in the record header**. Commonly used APIs:

| API | Result | Example / note |
| --- | --- | --- |
| `getName()` | Component name | `id`, `name` |
| `getType()` | `Class<?>` of the component type after erasure | `long.class` or `String.class` |
| `getGenericType()` | `java.lang.reflect.Type` of the declared type, with generic info | For `T value`, may be `TypeVariable<T>` |
| `getAccessor()` | `java.lang.reflect.Method` representing the accessor | Record `User(long id)` has accessor `id()` |
| `getDeclaringRecord()` | `Class<?>` of the record owning the component | Used to identify which record owns the component |
| `getAnnotations()`, `getAnnotation(...)` | Annotations applied to the **record component** | Requires appropriate target declaration and framework policy check |
| `getAnnotatedType()` | Annotated type information | Differs from declaration annotations when using `TYPE_USE` |

**Reading metadata is not the same as reading data from an instance.** `getAccessor()` returns a `Method` descriptor; it does not invoke the accessor or retrieve the `id` value of an object by itself.

If you actually want to invoke the method via Reflection, you can use `Method.invoke(instance)`, in which case you must handle access checks, exceptions from the accessor, and module system restrictions. Do not enable `setAccessible(true)` by default for all types: that goes beyond inspecting structure and can be rejected by Java module access rules.

### Generic Types: `getType()` Differs from `getGenericType()`

With:

~~~java
record Box<T>(T value) {}
~~~

`getType()` of the `value` component is `Object.class` because `T` has no explicit bound and undergoes type erasure at runtime. `getGenericType()` preserves the information that the declared type is **type variable `T`**.

For example, `record Tags(java.util.List<String> values) {}` has `getType() == List.class`, whereas `getGenericType()` can show `List<String>` at the declared type level. Do **not** assume Reflection always knows the actual type argument of each `Box<String>` instance: type erasure still applies.

## 6. Complete, Standalone Java 17+ Program

The file **`RecordInspectionDemo.java`** demonstrates identifying several kinds of `Class<?>`, distinguishing an empty record from a regular class, and using Reflection to print component details.

~~~java
import java.lang.reflect.RecordComponent;
import java.util.List;

public class RecordInspectionDemo {

    record Person(long id, String name) {}
    record Empty() {}
    record Box<T>(T value) {}

    static class Regular {
        private final String name;
        Regular(String name) {
            this.name = name;
        }
        String name() {
            return name;
        }
    }

    enum State { NEW, DONE }

    static void inspect(Class<?> type) {
        System.out.println(type.getSimpleName() + ": " + type.isRecord());

        if (!type.isRecord()) {
            return;
        }

        RecordComponent[] components = type.getRecordComponents();
        System.out.println("  components=" + components.length);

        for (RecordComponent component : components) {
            System.out.println(
                "  " + component.getName()
                + " | raw=" + component.getType().getSimpleName()
                + " | generic=" + component.getGenericType().getTypeName()
                + " | accessor=" + component.getAccessor().getName() + "()"
            );
        }
    }

    static boolean isRecordInstance(Object value) {
        return value != null && value.getClass().isRecord();
    }

    public static void main(String[] args) {
        inspect(Person.class);
        inspect(Empty.class);
        inspect(Box.class);
        inspect(Regular.class);
        inspect(State.class);
        inspect(Person[].class);
        inspect(Record.class);
        inspect(int.class);

        System.out.println(
            "instance person=" + isRecordInstance(new Person(7L, "Lan"))
        );
        System.out.println("instance null=" + isRecordInstance(null));
        System.out.println(
            "generic instance="
                + isRecordInstance(new Box<>(List.of("a", "b")))
        );
    }
}
~~~

**Compile and run** (save the file as UTF-8, using JDK 17 or later):

~~~bash
javac -encoding UTF-8 RecordInspectionDemo.java
java RecordInspectionDemo
~~~

**Exact expected output:**

~~~text
Person: true
  components=2
  id | raw=long | generic=long | accessor=id()
  name | raw=String | generic=java.lang.String | accessor=name()
Empty: true
  components=0
Box: true
  components=1
  value | raw=Object | generic=T | accessor=value()
Regular: false
State: false
Person[]: false
Record: false
int: false
instance person=true
instance null=false
generic instance=true
~~~

### Result Analysis

1. `Person` is a record with two components, printed in exact header order: `id` then `name`. The accessors are named `id()`, `name()`, not JavaBeans-style getters like `getId()`.
2. `Empty` is a valid record even with no components, so `isRecord() == true` and `getRecordComponents().length == 0`.
3. `Box<T>` is still a record. Reflection shows `raw=Object` for the unbounded `T` and `generic=T` for the generic type information retained in the declaration.
4. `Regular` has a `final` field and a `name()` method, yet is a regular class. Having a record-like structure **does not make** `isRecord()` return `true`.
5. `State` is an enum, `Person[]` is an array class, `java.lang.Record` is the base class, and `int` is a primitive. None of them is a record class.
6. `isRecordInstance` checks runtime values null-safely; a generic record instance is still an instance of a record class.

**Note on output:** the program prints only strings, booleans, and well-defined Reflection type names, without printing object hash values or identities, so the output does not depend on memory addresses.

## 7. Application: A Class-Checking Helper for Mapping Tools

When writing a serializer or mapper with dedicated record handling, you should have a clear branching point:

~~~java
import java.lang.reflect.RecordComponent;
import java.util.Objects;

static String describeShape(Class<?> type) {
    Objects.requireNonNull(type, "type");

    if (!type.isRecord()) {
        return "ordinary type";
    }

    RecordComponent[] components = type.getRecordComponents();
    return "record with " + components.length + " component(s)";
}
~~~

This is a **method fragment**, which can be placed in a class containing mapping code. The `isRecord()` branch guarantees `getRecordComponents()` is non-null.

If a tool needs to describe a record as a schema, it can iterate over the components, read their names and types, and build the schema in header order. If the tool needs to construct a record object from data, **another design step** is needed: finding the canonical constructor, type-checking each input value, validating the data, and invoking the constructor in component order. `Class.isRecord()` itself is only a **classification step**; it does not instantiate objects or perform JSON/SQL mapping on its own.

For libraries handling **all** Java types, avoid misusing a record branch to replace logic for classes, enums, collections, arrays, or sealed types. They have different contracts and reflection APIs.

### Identifying the Element Type of a One-Dimensional Array

If an application receives `Person[].class` and wants to determine whether the array holds records, the helper should state its intent clearly:

~~~java
static boolean isArrayOfRecords(Class<?> type) {
    return type != null
            && type.isArray()
            && type.getComponentType().isRecord();
}
~~~

This function only checks **an array whose direct element type is a record**. For `Person[][].class`, the direct element type is `Person[].class` (still an array class), so the function returns `false`. To identify multi-dimensional arrays, you must traverse `getComponentType()` repeatedly down to the innermost element type:

~~~java
static boolean isNestedArrayOfRecords(Class<?> type) {
    if (type == null || !type.isArray()) {
        return false;
    }
    do {
        type = type.getComponentType();
    } while (type.isArray());
    return type.isRecord();
}
~~~

These are two standalone illustrative helpers. They inspect the **element type declaration**; they do not infer from the actual contents of an `Object[]` array that might contain mixed record instances of different types.

## 8. Identifying a Record Does Not Mean Records Are Automatically Supported

Seeing `type.isRecord() == true` **does not mean**:

- A framework automatically knows which constructor, field names, or JSON/SQL syntax to use.
- A record has a no-arg constructor or setters; records are typically constructed via the canonical constructor.
- A record is always deeply immutable. Components of type `List`, arrays, or mutable objects still need a snapshot/copy policy.
- A record only has generated methods: a record can declare additional methods and override `equals`, `hashCode`, `toString`, or accessors per the Java contract.
- A record never has annotations or validation logic. A compact canonical constructor can normalize/validate data.
- Any class with the same component names or `final` fields automatically becomes a record.

If you write your own mapper, you must consider nullable data, primitive vs. boxed types, parameterized types, constructor visibility, module boundaries, annotation targets, and error messages. `RecordComponent.getType()` helps determine the runtime type; `getGenericType()` helps read the declared type, though it does not eliminate type erasure.

With Spring/Jackson and modern libraries, check **record support for the exact version in use**, how annotations apply, and constructor binding in the framework's own official documentation. Do not assume compatibility based solely on `isRecord()`.

## 9. Differences from Error-Prone Checks

### 9.1. Do Not Identify by Class Name

~~~java
boolean guess = type.getSimpleName().endsWith("Record");
~~~

This is wrong because type names are arbitrary. A record can be named `Person`; a regular class can be named `AuditRecord`. Only `Class.isRecord()` checks the nature of the type.

### 9.2. Do Not Merely Check for `final` Fields, Constructors, or Accessors

A regular class can be immutable, have `final` fields, an all-args constructor, and an `id()` method; it is still not a record. `isRecord()` relies on type information provided by the Java runtime.

### 9.3. Do Not Replace with a Habitual Superclass Check

Every record class directly extends `java.lang.Record`, but if the goal is simply to ask "is this a record class?", writing:

~~~java
boolean correct = type.isRecord();
~~~

is clearer and more directly supported by the API than inferring indirectly from `getSuperclass()`. In particular, `Record.class.isRecord()` is still `false`.

### 9.4. Do Not Confuse `getRecordComponents()` with `getDeclaredFields()`

The two APIs have different purposes:

- `getRecordComponents()` expresses the **data contract in the record header**, with declaration order, types, and corresponding accessors.
- `getDeclaredFields()` reflects the **fields** declared in the class and does not guarantee declaration order. It is not a general way to reconstruct a record's component contract.

If generating a schema from a record header, start from `RecordComponent[]`. If inspecting fields for a specific technical purpose, apply separate `Field` rules; do not equate fields with record components.

### 9.5. Do Not Confuse "Empty Record" with "Not a Record"

~~~java
record Marker() {}

System.out.println(Marker.class.isRecord());                 // true
System.out.println(Marker.class.getRecordComponents().length); // 0
System.out.println(String.class.getRecordComponents() == null); // true
~~~

An empty record has valid metadata as a 0-length array; a regular class returns `null`. This is an important distinction when building type-inspection tools.

## 10. Exceptions, Access Rights, and Reflection Cost

`isRecord()` only inspects class metadata and creates no instances. `getRecordComponents()` also does not invoke constructors or accessors. However, if you proceed to use Reflection to **invoke** methods or constructors, those steps come with additional conditions:

1. `Method.invoke(...)` can fail due to access permissions, or code inside the accessor can throw an exception (wrapped according to Reflection rules).
2. Invoking a constructor via Reflection must supply valid arguments; a record's compact constructor can throw `IllegalArgumentException` if the data does not meet requirements.
3. The Java module system can restrict reflective access to members not exported/opened to the calling module. Do not treat being able to read component names as proof that calling arbitrary accessors/constructors is permitted.
4. Checking metadata inside very large loops can be optimized by caching per `Class<?>` if a measurable benefit exists; avoid holding class loader references longer than necessary in plugin/hot-reload systems.
5. When input is an arbitrary class name, loading a class via `Class.forName(...)` has different class loading/initialization behavior than using an already available `Class` object. Do not load arbitrary user-supplied classes without an explicit allowlist policy.

For a pure `isRecord()` check, there is no need to call `setAccessible(true)`, read private fields, invoke constructors, or iterate through all methods of the class.

## 11. Test Design: Which Cases Must Be Covered?

When writing a tool that uses `Class.isRecord()`, you should test at least:

| Input | Expectation |
| --- | --- |
| Record with multiple components | `isRecord() == true`, exact component count and order |
| `record Empty()` | `true` and an empty components array, **non-null** |
| Generic record `Box<T>` | `true`; `getType` may be erased type, `getGenericType` preserves type variable |
| Regular immutable class | `false` despite `final` fields and accessors |
| Enum or interface | `false` |
| `Record.class` | `false` |
| `Person[].class` | `false`; direct element type is a record |
| `int.class` and `void.class` | `false` |
| `null` object passed to safe helper | Returns `false`, no NPE |
| Calling `getRecordComponents()` on a regular class | Returns `null` |
| Record overriding accessor / `equals` | Still a record because the declaration kind has not changed |

If a library operates across multiple class loaders or modules, add tests using actual classes in that environment to confirm **invocation access permissions**. Those tests are distinct from determining whether a class is a record.

## 12. Practice Exercises

**Exercise 1 — Replacing a class with a record.** Declare `class ProductView` with immutable `id`, `name`, then declare `record ProductViewRecord(long id, String name) {}`. Run `isRecord` on both and explain why a class with a similar API still returns `false`.

**Exercise 2 — Empty record.** Write `record Empty() {}`. Predict `Empty.class.isRecord()`, `Empty.class.getRecordComponents().length`, and `String.class.getRecordComponents()`. Distinguish the three results `true`, `0`, and `null`.

**Exercise 3 — Two-dimensional record array.** Use `Person.class`, `Person[].class`, and `Person[][].class`. Try `isRecord()` directly and the `isNestedArrayOfRecords` helper; explain why the two checks have different purposes.

**Exercise 4 — Generic component.** Create `record Pair<T>(T left, T right) {}`. Print `getType()` and `getGenericType()` for each component; explain type erasure, and why `isRecord()` does not depend on type parameters.

**Exercise 5 — Schema generation.** Write a helper that accepts `Class<?>`, rejects non-record types, and then produces `name:type` strings in exact component order. Test with `record Customer(long id, String email) {}` and `record Empty() {}`; do not invoke constructors or read instances.

## Still-Applicable Official Documentation

- [Java SE 25 API — Class.isRecord and Class.getRecordComponents](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html#isRecord()): definition of a record class, how to identify it, and result structure.
- [Java SE 25 API — RecordComponent](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/RecordComponent.html): component name, type, generic type, accessor, and metadata.
- [Oracle — Record Classes, Java 25](https://docs.oracle.com/en/java/javase/25/language/records.html): the record feature and related Reflection.
- [Java SE 25 API — java.lang.Record](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Record.html): common base class of record classes.
- [OpenJDK JEP 395 — Records](https://openjdk.org/jeps/395): design standardized in Java 16.
