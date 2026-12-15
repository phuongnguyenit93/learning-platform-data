# Type Erasure and Runtime Type Limitations

In Java 27, **generics** allow the compiler to verify type constraints such as `List<String>`, `Map<String, Integer>`, or `Box<T>` before the program runs. However, most information about **type arguments** is not stored inside individual objects for the JVM to inspect as an independent type at runtime. This mechanism is called **type erasure**.

Understanding type erasure answers practical questions: why `List<String>` and `List<Integer>` share the same class at runtime; why you cannot perform a general `instanceof List<String>` check; why generic arrays are difficult to create; how `ClassCastException` can appear even when code uses generics; and how to validate elements safely when receiving untrusted data.

This article belongs to the **Generics and Type System** chapter of the **JAVA_VERSION_JAVA27 — Java 27 and Related Knowledge** module. All major rules are verified against the Java Language Specification (JLS) for Java SE 27. All solutions use official, active APIs and syntax, without relying on legacy techniques for new code development.

## 1. What Do Generics Check Before Runtime?

Consider the following code:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<>();
names.add("Java");

// names.add(27); // Compile error: Integer is not compatible with String.

String first = names.get(0);
```

`List<String>` tells the compiler:

1. When calling `add`, the passed value must be compatible with `String`.
2. When calling `get`, the expression has static type `String`; the API caller does not need to write an explicit cast in normal usage.
3. Operations violating the type contract are detected **before runtime**, provided the data flow maintains type safety and does not go through unchecked operations.

This does **not** mean the `ArrayList` object stores a runtime field self-describing that "I am `ArrayList<String>`". The JVM still knows the runtime class of the object, but generally does not retain the `String` type argument of each instantiation.

## 2. What Is Type Erasure?

According to JLS §4.6, erasure is a mapping from types that may contain type parameters or type arguments to types that are **no longer parameterized**. Several important rules:

| Type in Source Code | Type After Erasure | Explanation |
|---|---|---|
| `List<String>` | `List` | Type argument is removed |
| `Map<String, Integer>` | `Map` | All type arguments are removed |
| `Box<T>` | `Box` | Type parameter of generic class is removed |
| `T` with `<T>` | `Object` | Unbounded type variable |
| `T` with `<T extends Number>` | `Number` | Leftmost bound is used |
| `T` with `<T extends Number & Comparable<T>>` | `Number` | Takes erasure of the **first bound** |
| `List<String>[]` | `List[]` | Erasure also applies to the array component type |

Erasure is not a simple find-and-delete of `<...>` strings across source files. The compiler must also resolve method calls, verify types, insert necessary casts, and sometimes generate **bridge methods** to preserve overriding polymorphism. Part of the generic information on declarations may still be stored as metadata in the class file; Section 9 explains this distinction.

### 2.1. Unbounded Type Variable

```java
class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
```

Conceptually, after erasure, the `value` field and operations involving `T` are represented using `Object`. This is a mental model for **understanding**, not actual Java code that the compiler emits into a new source file:

```java
// Simulation to understand erasure, NOT source code emitted by javac.
class BoxErased {
    private final Object value;

    BoxErased(Object value) {
        this.value = value;
    }

    Object get() {
        return value;
    }
}
```

When using `Box<String>`, the compiler knows the result has type `String` and can insert a cast check at the corresponding use site where bytecode operates on `Object`.

### 2.2. Bounded Type Variable

```java
static <T extends Number & Comparable<T>> double twice(T value) {
    return value.doubleValue() * 2;
}
```

The erasure of `T` here is `Number`, because `Number` appears first in the bound list. Thanks to this, compiled code can still call `Number.doubleValue()`. The remaining bounds are used to verify the validity of `T` during compilation.

If you want to use a method present only on a subsequent bound, the compiler ensures proper access through the necessary checks/casts; no new "merged runtime class" is created for `Number & Comparable<T>`.

## 3. `List<String>` and `List<Integer>` Share the Same Runtime Class

Two uses of the same generic class with different type arguments do **not** create two independent JVM class versions:

```java
import java.util.ArrayList;
import java.util.List;

List<String> words = new ArrayList<>();
List<Integer> scores = new ArrayList<>();

System.out.println(words.getClass() == scores.getClass()); // true
System.out.println(words.getClass().getName());            // java.util.ArrayList
```

`getClass()` reflects the runtime class of the object, which in both cases is `java.util.ArrayList`. It does not tell whether the object was originally created under a `List<String>` or `List<Integer>` variable.

An important consequence: **a generic class is not automatically specialized into a new runtime class for each type argument**. The JVM/JIT may still perform runtime optimizations during execution, but that is not a mechanism guaranteeing a separate generic class per `T`.

This differs from how the JVM manages **array** types: a `String[]` array has a runtime component type of `String`, whereas `List<String>` generally does not carry the `String` type argument on each instance.

## 4. Reifiable and Non-Reifiable Types

JLS §4.7 calls types that retain enough information to be represented and identified at runtime **reifiable types**. Concrete type arguments of many generic types are erased, making them **non-reifiable types**.

| Type | Reifiable? | Meaning |
|---|---|---|
| `String` | Yes | Non-generic class |
| `String[]` | Yes | Array with reifiable component type |
| `List<?>` | Yes | Generic type containing only unbounded wildcards |
| `List<String>` | **No** | Concrete type argument `String` is not fully verified at runtime |
| `Map<String, Integer>` | **No** | Both concrete type arguments are erased |
| Type variable `T` | **No** | Actual type of parameter is not available across invocations |
| `List<?>[]` | Yes | Component type `List<?>` is reifiable |

**Reifiable** describes whether a type can be represented/checked at runtime; it does not mean "all elements of a collection are automatically validated". For instance, `List<?>` lets you know a value is a `List`, but does not confirm whether its elements are `String` or `Integer`.

## 5. Limitations of `instanceof` and Pattern Matching

If an input value is declared as `Object`, you cannot use the concrete type argument of a `List` to directly inspect its contents via `instanceof`:

```java
Object input = java.util.List.of("Java", "JVM");

// Invalid with input of type Object:
// if (input instanceof java.util.List<String>) { ... }
```

You can check the collection type in a **reifiability-safe** manner:

```java
static boolean isNonEmptyList(Object input) {
    if (input instanceof java.util.List<?> items) {
        return !items.isEmpty();
    }
    return false;
}
```

`List<?> items` guarantees the object is compatible with `List`, **not** that all elements are `String`. To verify elements, check each element individually:

```java
static boolean isStringList(Object input) {
    if (!(input instanceof java.util.List<?> items)) {
        return false;
    }
    for (Object item : items) {
        if (!(item instanceof String)) {
            return false;
        }
    }
    return true;
}
```

The code above accepts an empty list (because there are no mistyped elements); that is a reasonable choice under the meaning "every element, if present, is a string". If data must contain at least one string, add the condition `!items.isEmpty()`.

**Language precision:** Modern Java has contexts where `instanceof` with a parameterized type is permitted when the **static type of the expression** makes the check safe. Do not infer that every `instanceof SomeGeneric<...>` syntax is strictly forbidden. However, there is no general check on an `Object` for the JVM to automatically verify every type argument of `List<String>` from its element objects. The rule of using `List<?>` and then inspecting elements remains the proper approach for untyped data.

## 6. Why Cannot Generic Arrays Be Created Directly?

Java arrays have a component type checked at runtime. Generics, however, permit non-reifiable type arguments. If creating `new List<String>[10]` were freely allowed, a program could store a `List<Integer>` into the array through a broader array reference without the JVM detecting the wrong type argument.

Therefore, the following constructs are invalid:

```java
// Does not compile:
// java.util.List<String>[] groups = new java.util.List<String>[10];

// Inside a generic class with type variable T:
// T[] array = new T[10];
```

When you need to hold multiple lists, the usual choice is a **nested collection**:

```java
java.util.List<java.util.List<String>> groups =
        new java.util.ArrayList<>();
groups.add(java.util.List.of("Java", "JVM"));
groups.add(java.util.List.of("JDK", "JLS"));
```

`new List<?>[10]` is a different case: the element type `List<?>` is reifiable, so that syntax can be valid. However, it still provides no runtime information that every element of the inner lists is a `String`.

### 6.1. Comparison with Array Element Store Checks

```java
Object[] values = new String[1];
// values[0] = 42; // Throws ArrayStoreException at runtime.
```

Arrays truly know their `String` component type, so the JVM can block assigning an `Integer` into that array. A regular `List<String>` has no runtime type-argument check on every call if type safety has already been broken via an unchecked operation.

## 7. Why Cannot `new T()` or `T.class` Be Used?

In a class or generic method taking parameter `T`, type erasure means the JVM does not necessarily know the constructor or runtime class of `T`:

```java
class Factory<T> {
    // Invalid:
    // T value = new T();
    // Class<T> type = T.class;
}
```

To instantiate values transparently, pass an external **factory**, such as `Supplier<T>`:

```java
import java.util.function.Supplier;

static <T> T create(Supplier<? extends T> factory) {
    return factory.get();
}

StringBuilder text = create(StringBuilder::new);
text.append("Java 27");
```

Here, the caller decides how to instantiate `T`; the generic function does not assume every type has a no-arg constructor. If a runtime class is needed, another option is passing `Class<T>`, though `Class<T>` only represents **denotable** runtime types such as `String.class`, rather than preserving an arbitrary `List<String>` in a class literal.

Additionally, you cannot declare a field `static T shared;` in a `Container<T>` class, because static members belong to the shared class rather than a specific `Container<String>` instantiation. A static **generic method** declaring its own `<T>` is still valid:

```java
static <T> T identity(T value) {
    return value;
}
```

## 8. Heap Pollution and Where Does `ClassCastException` Come From?

**Heap pollution** occurs when a variable of a parameterized type points to data that does not actually satisfy its declared type. It is commonly associated with raw types, unchecked casts, or unsafe varargs/array operations.

The following example **intentionally illustrates unsafe code** and is not a pattern to use in new codebases:

```java
import java.util.ArrayList;
import java.util.List;

List<String> words = new ArrayList<>();

List raw = words;  // Raw type, should not be used in new code.
raw.add(27);       // Unchecked warning at compile time.

String word = words.get(0); // ClassCastException at runtime.
```

Why does the error appear **when reading** rather than during `add`? After erasure, `ArrayList` only accepts an `Object` reference at that site; the constraint "the list only contains `String`" is not automatically checked by the JVM from the instance's type argument. When the result of `get(0)` is used as `String`, the required cast fails.

**Raw types** still exist in the language to interoperate with unparameterized APIs, but should not be used as a design pattern for new code. The compiler emits an `unchecked` warning because it cannot prove the operation preserves the type contract.

To view detailed warnings during compilation:

```bash
javac -Xlint:unchecked Example.java
```

Casting from `Object` to `List<String>` also cannot validate the elements:

```java
Object source = java.util.List.of(10, 20);

// May emit an unchecked warning:
// List<String> strings = (List<String>) source;
// String text = strings.get(0); // May throw ClassCastException.
```

Do not fix the issue by sprinkling `@SuppressWarnings("unchecked")` widely. Suppress warnings only at the smallest possible scope **after** you have proof or checks ensuring the conversion is genuinely safe.

### 8.1. Varargs of Non-Reifiable Types

A variable-arity parameter `List<String>...` is implemented via an array, while `List<String>` is non-reifiable. This can create a type-safety loophole:

```java
// Example illustrating the hazard: DO NOT write new code this way.
static void unsafe(java.util.List<String>... batches) {
    Object[] array = batches;
    array[0] = java.util.List.of(42);
    String value = batches[0].get(0); // ClassCastException.
}
```

The compiler may warn about a varargs parameter of a non-reifiable type and at corresponding call sites. On a genuinely safe method, `@SafeVarargs` allows the developer to assert that using the varargs array does not cause heap pollution or dangerously expose the array. The annotation does **not** make the JVM check type arguments automatically.

Example of safe usage in a `static` method:

```java
import java.util.ArrayList;
import java.util.List;

@SafeVarargs
static <T> List<T> flatten(List<? extends T>... batches) {
    List<T> result = new ArrayList<>();
    for (List<? extends T> batch : batches) {
        result.addAll(batch);
    }
    return List.copyOf(result);
}
```

The function does not mutate the varargs array structure, does not insert mistyped values into it, and does not let the array escape. Only use `@SafeVarargs` after verifying it is truly safe. In simpler code, you can also avoid non-reifiable varargs by accepting `List<? extends List<? extends T>>`.

## 9. Reflection: Generic Metadata May Still Be Retained on Declarations

Erasure **does not mean** every generic signature disappears from class files. The compiler can store type declaration information in metadata such as the `Signature` attribute. Reflection supports reading declarations like `List<String>` on fields, methods, or parameterized superclasses.

```java
import java.lang.reflect.Field;
import java.util.List;

class Repository {
    List<String> tags = List.of("java");
}

Field field = Repository.class.getDeclaredField("tags");

System.out.println(field.getType().getTypeName());
System.out.println(field.getGenericType().getTypeName());
```

Expected output:

```text
java.util.List
java.util.List<java.lang.String>
```

The two queries reflect two different views:

- `getType()` returns the runtime class/interface type after erasure for this declaration.
- `getGenericType()` can return a `ParameterizedType` recording the type argument information **on the declaration** of `tags`.

That information **does not prove** that every element currently inside the `tags` instance is a `String`. Reflection reads metadata of the declaration structure; it does not automatically validate the actual contents of a collection at runtime. In particular, given only an arbitrary `ArrayList` object, `object.getClass()` cannot deduce the arbitrary type argument of the variable that once pointed to it.

## 10. Keeping Type Checks at Runtime with `Class<T>`

When receiving input from an uncertainly typed source (parsed JSON, plugins, reflection data, legacy API results), you can pass a **runtime type token** `Class<T>` and check each element with `Class.cast`.

```java
import java.util.ArrayList;
import java.util.List;

static <T> List<T> checkedCopy(Iterable<?> source, Class<T> type) {
    List<T> output = new ArrayList<>();
    for (Object item : source) {
        output.add(type.cast(item));
    }
    return List.copyOf(output);
}

List<String> titles =
        checkedCopy(List.of("JDK", "JVM"), String.class);
```

For an element that is not a `String`, `String.class.cast(...)` throws `ClassCastException` **right at the check point**; the result is never silently mislabeled. `Class.cast(null)` returns `null`, but `List.copyOf(...)` disallows `null` elements, so this design also enforces non-null elements. You can change how the copy is built if the contract intends to accept `null`.

**Limitation:** `Class<T>` works well when `T` is a type with a concrete class token like `String`, `Integer`, or an application class. It does not fully represent nested types such as `List<String>`. For multi-level nested data, you must validate recursively or use a library/data format with an appropriate type descriptor system; descriptors merely guide data processing and do not make the JVM restore erased type arguments on individual instances.

### 10.1. Using Element-Checking Collection Wrappers

Java also provides wrappers that check element types when adding elements through the wrapper:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> names =
        Collections.checkedList(new ArrayList<>(), String.class);
names.add("Java"); // Valid.
```

This wrapper checks additions performed through itself. It cannot automatically sanitize mistyped elements **already present** before wrapping, and does not protect against other code holding an alias to the backing collection and inserting data directly. For untrusted input data, **validating and copying into a new collection** is usually easier to control.

## 11. Bridge Methods: Why Does Overriding Still Work After Erasure?

Suppose a generic superclass declares a method taking `T`, and a subclass binds `T` to `String`:

```java
class Handler<T> {
    void handle(T value) {
        System.out.println("Base: " + value);
    }
}

class StringHandler extends Handler<String> {
    @Override
    void handle(String value) {
        System.out.println("String: " + value);
    }
}

Handler<String> handler = new StringHandler();
handler.handle("Java");
```

The output is `String: Java`. After erasure, `Handler`'s method has a signature taking `Object`, whereas the concrete method in `StringHandler` takes `String`. The compiler can generate a **bridge method** in `StringHandler` to preserve polymorphism:

```java
// Illustrating the bridge concept, NOT source code written manually.
// void handle(Object value) {
//     handle((String) value);
// }
```

A bridge method is a compiler-generated bytecode detail, not an API that programmers should call directly. You can inspect it with `javap -c -v StringHandler` or via reflection using `Method.isBridge()`. Do not rely on bridge methods to implement business logic.

### 11.1. Two Overloads with the Same Erasure Cannot Coexist

Another consequence of erasure is a **name clash**:

```java
// Invalid because both erase to process(List):
// void process(List<String> names) { ... }
// void process(List<Integer> numbers) { ... }
```

Rename methods by intent (`processNames`, `processNumbers`), add a distinct extra parameter, or design a unified generic method. Do not try to distinguish overloads solely by type argument, because the runtime does not have two different JVM signatures here based purely on `String` vs. `Integer`.

## 12. Distinguishing `List<Object>`, `List<?>`, and Bounded Wildcards

Erasure does not allow generic types to be substituted arbitrarily for one another at **compile time**. Java generics are generally **invariant**:

```java
List<String> strings = List.of("A");
// List<Object> objects = strings; // Does not compile.
List<?> unknown = strings;        // Valid.
```

| Declared Type | Readable As | Can Add |
|---|---|---|
| `List<Object>` | `Object` | Any object matching `Object` |
| `List<?>` | `Object` | Cannot add non-null values in general |
| `List<? extends Number>` | `Number` | Cannot add an arbitrary `Number` because exact subtype is unknown |
| `List<? super Integer>` | `Object` | Can add `Integer` |

These constraints are enforced by the **compiler** even though the runtime erasure may be `List` for all of them. Wildcards do not automatically verify that "every element is a Number" if the program has already gone through a mistyped alias or unchecked operation.

When designing APIs, leverage type parameters and wildcards to express read/write rights accurately; add runtime validation when data enters from outside the type-safety boundary.

## 13. Complete Example Running on Java 27

Save the file `ErasureDemo.java`:

```java
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.List;

public class ErasureDemo {
    static final class Box<T> {
        private final T value;

        Box(T value) {
            this.value = value;
        }

        T get() {
            return value;
        }
    }

    static final class Repository {
        List<String> tags = List.of("Java");
    }

    static <T> List<T> checkedCopy(Iterable<?> input, Class<T> type) {
        List<T> output = new ArrayList<>();
        for (Object item : input) {
            output.add(type.cast(item));
        }
        return List.copyOf(output);
    }

    static String describe(Object value) {
        if (value instanceof List<?> items) {
            return "List with " + items.size() + " elements";
        }
        return "Not a List";
    }

    public static void main(String[] args) throws ReflectiveOperationException {
        Box<String> text = new Box<>("Java");
        Box<Integer> number = new Box<>(27);

        System.out.println(text.getClass() == number.getClass());
        System.out.println(describe(List.of("JVM", "JDK")));

        List<String> valid = checkedCopy(List.of("A", "B"), String.class);
        System.out.println(valid);

        try {
            checkedCopy(List.of("A", 42), String.class);
        } catch (ClassCastException ex) {
            System.out.println("Blocked mistyped element");
        }

        Field field = Repository.class.getDeclaredField("tags");
        System.out.println(field.getType().getTypeName());
        System.out.println(field.getGenericType().getTypeName());
    }
}
```

Run:

```bash
java --version
java ErasureDemo.java
```

Output:

```text
true
List with 2 elements
[A, B]
Blocked mistyped element
java.util.List
java.util.List<java.lang.String>
```

This sample illustrates three **distinct** facts: the same runtime class across multiple instantiations of `Box<T>`; `instanceof List<?>` only confirms the collection class; and generic information of a **field declaration** can still be read via reflection. The `checkedCopy` function enables validating each actual element when required.

## 14. Common Mistakes and Alternatives

| Mistake / Situation | Why Is It a Problem? | Solution |
|---|---|---|
| Assuming `new ArrayList<String>()` has a different runtime class from `new ArrayList<Integer>()` | Both use the same generic class after erasure | Rely on static checks and validate data across trust boundaries |
| Thinking `instanceof List<?>` guarantees elements are `String` | Wildcards do not retain a concrete type argument | Iterate and check individual elements |
| Directly casting `Object` to `List<String>` | Only checks the reifiable part; may emit an unchecked warning | Validate and copy each element with `Class<T>` |
| Creating `new T()` or `new T[10]` | No arbitrary runtime class/array component type for `T` | Pass `Supplier<T>`, a type token, or use a collection |
| Creating `new List<String>[10]` | Non-reifiable array creation is prohibited | Use `List<List<String>>` |
| Mixing raw types with parameterized types | Can cause heap pollution and `ClassCastException` | Do not use raw types in new designs; handle interop separately |
| Suppressing all unchecked warnings | Hides unverified runtime risks | Inspect data sources and narrow suppression scope |
| Marking `@SafeVarargs` on a method that leaks the array or writes mistyped values | The annotation is only a promise and does not fix bugs | Audit varargs usage or change the API to avoid non-reifiable arrays |
| Using `getClass()` to inspect type arguments | An instance's class does not retain ordinary type arguments | Use reflection on declarations, or pass a runtime type token |
| Overloading differing only by `List<String>` and `List<Integer>` | Name clash after erasure | Use distinct names or revise the signature design |
| Treating a `final` collection or `List<String>` as runtime data validation | `final` only prevents reference reassignment; generics mainly perform static checking | Distinguish immutability, type safety, and runtime validation |

## 15. Checklist When Working with Generics and Runtime

1. **Compile-time or runtime condition?** If you only call well-typed generic APIs, let the compiler check. If receiving `Object` or external system data, runtime validation is required.
2. **Is the checked type reifiable?** `String` and `List<?>` can be used directly in appropriate checks; `List<String>` cannot be generally validated solely by `instanceof` on `Object`.
3. **Are there unchecked warnings?** Each warning is a place to investigate the data source and why a cast is safe, not merely something to silence.
4. **Are generic arrays or non-reifiable varargs used?** Prefer `List<T>`; if varargs are needed, check for heap pollution risks.
5. **Do individual element types need to be guaranteed?** Pass `Class<T>` and check each element, or use an appropriate nested type validation strategy.
6. **Is reflection returning declaration metadata rather than data truth?** Do not use `ParameterizedType` on a field to assume the collection actually contains only the declared elements.
7. **Do subtypes alter signatures after erasure?** Understand bridge methods and avoid overloads with colliding erasures.

Summary principle: **generics protect type structure primarily at compile time; the JVM still checks reifiable classes and casts at runtime, but cannot automatically verify erased type arguments.** When data crosses untrusted boundaries, add runtime validation on the spot rather than expecting `List<String>` to safeguard every element on its own.

## 16. Official References

- [Java SE 27 — JLS §4.6: Type Erasure](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.6): definition of erasure for parameterized types, type variables, arrays, and methods.
- [Java SE 27 — JLS §4.7: Reifiable Types](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.7): distinguishing types with full runtime information from non-reifiable types.
- [Java SE 27 — JLS §4.8: Raw Types](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.8): meaning and limitations of raw types.
- [Java SE 27 — JLS §4.12.2: Variables of Reference Type](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.12.2): heap pollution and risks from unchecked operations.
- [Java SE 27 — JLS §15.20.2: The instanceof Operator](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.20.2): constraints on type checks.
- [Java SE 27 — JLS §10: Arrays](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-10.html): generic array creation restrictions and runtime array store checks.
- [Java SE 27 — java.lang.Class](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Class.html): `Class.cast` and type checking with class tokens.
- [Java SE 27 — java.util.Collections.checkedList](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collections.html#checkedList(java.util.List,java.lang.Class)): wrapper that checks element types on writes.
