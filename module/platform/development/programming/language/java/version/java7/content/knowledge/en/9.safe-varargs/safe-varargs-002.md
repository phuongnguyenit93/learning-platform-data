# Reifiable Types and Runtime Type Information — Foundation for Safe Varargs

**Topic:** Java 7 — Safe Varargs  
**Lesson:** Reifiable types and type information remaining at runtime  
**Environment:** Java 17+; the principles of *reifiable types*, *type erasure*, arrays, generic varargs, and `@SafeVarargs` are still used in modern Java.

A Java program can declare `List<String>`, `List<Integer>`, and `List<?>`. The compiler understands these declarations and can reject mistyped operations. However, **the JVM does not keep full generic type argument information on each collection object**. That difference directly affects how `instanceof`, casts, generic arrays, and varargs behave.

**Central question:** After compilation, **which parts of a type can be checked at runtime**, and why can some varargs calls with generic types cause **heap pollution**?

## 1. What is a reifiable type?

According to the Java Language Specification (JLS §4.7), a **reifiable type** is a type whose runtime representation contains enough information for the JVM to perform the corresponding type checks without needing erased generic arguments. This is a term defined in the Java language specification, not an annotation or interface to implement.

Groups to know:

1. **Primitive types:** `int`, `boolean`, `double`, ... have definite runtime types.
2. **Non-parameterized class/interface types**, such as `String`, `Object`, `Runnable` (and non-generic types).
3. **Raw types**, such as `List`, have a runtime representation like `List` but **do not guarantee element types**. Raw types are still reifiable in JLS terms; this **does not make raw types a recommended style**.
4. **Parameterized types whose type arguments are all unbounded wildcards**, such as `List<?>`, `Map<?, ?>`. They can be checked at the raw container level; `?` states that the element type is unknown.
5. **Arrays with a reifiable component type**, such as `String[]`, `int[]`, `List<?>[]`.

Formal details about nested types are fully specified in JLS §4.7; when encountering a complex nested type, check against those exact rules. In application code, the two most valuable distinctions are **`List<?>` versus `List<String>`**, and **`String[]` versus arrays of non-reifiable parameterized types**.

### 1.1. Quick classification table

| Type expression | Reifiable? | What can be known at runtime |
| --- | --- | --- |
| `int`, `String`, `IOException` | Yes | Specific primitive/class type |
| `String[]`, `int[]` | Yes | Array component type |
| `List` (raw) | Yes | Whether the object is a `List`; **cannot** know `E` |
| `List<?>` | Yes | Whether it is a `List`; element type remains unknown |
| `Map<?, ?>` | Yes | Whether it is a `Map`; key/value arguments are not verified |
| `List<String>` | **No** | Cannot check that all elements are `String` via runtime class alone |
| `List<Integer>` | **No** | Cannot check that all elements are `Integer` via runtime class alone |
| `List<? extends Number>` | **No** | Bounded wildcards still carry non-reifiable type parameters |
| `Map<String, Integer>` | **No** | Cannot verify the pair of type arguments |
| `List<String>[]` | **No** | Component is a non-reifiable parameterized type |
| `List<?>[]` | Yes | Component has common runtime type `List` |
| Type variable `T` | Typically **No** | Concrete type of `T` does not exist as a separate runtime class |

**Note:** Reifiable **does not mean** "safe with respect to element data types." Raw `List` is considered reifiable but can hold mixed-type elements. `List<?>` is considered reifiable, yet the compiler **forbids** assigning the result of `get(0)` directly to `String` without an appropriate check.

## 2. Type erasure: what remains and what is erased?

Java generics primarily use **type erasure**. At compile time, the compiler checks type arguments, replaces type variables according to erasure rules, inserts appropriate casts where needed, and may generate bridge methods to preserve overriding.

This allows `ArrayList<String>` and `ArrayList<Integer>` to use **the same runtime class**. The type argument `String` or `Integer` is not attached to each instance for the JVM to check every collection operation.

However, erasure **does not mean all generic metadata is stripped from the class file**:

- **Runtime object:** each instance still has its actual class, such as `java.util.ArrayList`; there is no separate `ArrayList<String>.class` per instance.
- **Generic declaration / signature metadata:** the class file can store signature information for declared fields, methods, superclasses, or interfaces. Reflection can read this metadata via `getGenericType()`, `getGenericReturnType()`, or `getGenericInterfaces()` when present in the class file.
- **Actual element content:** each element is still a runtime object with its own class; iterating and inspecting each element can verify a specific contract.
- **Type parameter of a call / object:** reading generic signatures via reflection **does not let you automatically deduce** the type argument contents of an arbitrary collection object, especially after data has passed through raw APIs or reflection.

Therefore, saying "Java generics only exist at compile time" is **oversimplified**. Generic contracts are checked primarily at compile time, yet declaration metadata still exists; what **does not exist** is a complete runtime representation of each `List<String>` instantiation for `instanceof` to verify element types.

### 2.1. Program to inspect runtime classes

Create the file `RuntimeTypeDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class RuntimeTypeDemo {
    public static void main(String[] args) {
        List<String> words = new ArrayList<>();
        List<Integer> numbers = new ArrayList<>();

        System.out.println(
                "sameClass="
                + (words.getClass() == numbers.getClass()));

        Object supplied = List.of("alpha", "beta");
        System.out.println(
                "isList=" + (supplied instanceof List<?>));

        if (supplied instanceof List<?> items) {
            System.out.println(
                    "elementClass="
                    + items.get(0).getClass().getSimpleName());
        }

        System.out.println(
                "component="
                + String[].class.getComponentType()
                                .getSimpleName());
    }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 -Xlint:all RuntimeTypeDemo.java
java RuntimeTypeDemo
```

**Exact stdout:**

```text
sameClass=true
isList=true
elementClass=String
component=String
```

The `words`/`numbers` pair has different type arguments but the same runtime class `ArrayList`. `supplied instanceof List<?>` is valid because `List<?>` is reifiable; the result only verifies **the container is a List**. When retrieving the first element, `getClass()` tells you that the **element object itself** is `String`; this check does not automatically extrapolate to the entire list.

**Arrays are a different case:** `String[].class.getComponentType()` yields `String` because Java arrays store their component type to support runtime store checks.

## 3. instanceof and Class literals: how far can checks go?

Because `List<String>` is non-reifiable, the compiler does not allow using it to test an arbitrary `Object` expression with `instanceof`:

```java
Object unknown = List.of("a");

// Valid:
boolean listLike = unknown instanceof List<?>;

// Invalid if uncommented:
// boolean onlyStrings = unknown instanceof List<String>;
```

This is an **illustrative snippet inside a method** that already imports `List`. The `instanceof List<String>` form in this example is invalid because the type argument cannot be checked on an arbitrary `Object`. Newer Java versions have specific static type-conversion conditions for `instanceof` in certain cases; **do not mistake** those for a runtime ability to verify collection contents.

Similarly:

```java
Class<?> rawClass = List.class;

// No such class literal exists:
// Class<List<String>> typed = List<String>.class;
```

`List.class` represents the raw runtime class of the `List` interface. There is no separate runtime class token `List<String>.class`. For `Map<String, Integer>`, there is likewise no `Map<String, Integer>.class`.

**Important limitation:** `List.class.isInstance(value)` or `value instanceof List<?>` only identifies the container type. They **do not** guarantee all elements are `String`, nor do they guarantee there are no `null` values, a valid schema, or an immutable list.

### 3.1. Using Class<T> when T is a specific reifiable type

`Class<T>` is useful when you know a checkable runtime class, such as `String.class` or `Integer.class`. You can use `isInstance` or `cast` to check an object:

Create `ClassTokenDemo.java`:

```java
import java.util.List;

public class ClassTokenDemo {
    public static void main(String[] args) {
        Object text = "hello";

        System.out.println(
                "string=" + String.class.isInstance(text));
        System.out.println(
                "cast=" + String.class.cast(text).toUpperCase());
        System.out.println(
                "list=" + List.class.isInstance(List.of(1)));

        try {
            Integer.class.cast(text);
        } catch (ClassCastException ex) {
            System.out.println("rejected-wrong-class");
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ClassTokenDemo.java
java ClassTokenDemo
```

```text
string=true
cast=HELLO
list=true
rejected-wrong-class
```

`Class.cast` performs an appropriate runtime class check; it helps avoid unchecked casts when the type parameter is a verifiable class token. However, `List.class` only verifies that the object is a `List`: it is **not** a token for the entire `List<String>` or `List<Integer>` type.

## 4. Java arrays retain their component type at runtime

Java arrays know their component type and perform runtime store checks. A wrongly typed element is rejected by the JVM immediately on assignment, even when holding a reference through a supertype such as `Object[]`.

Create `ArrayRuntimeDemo.java`:

```java
import java.util.List;

public class ArrayRuntimeDemo {
    public static void main(String[] args) {
        String[] names = new String[1];
        Object[] alias = names;
        alias[0] = "safe";

        try {
            alias[0] = 42;
        } catch (ArrayStoreException ex) {
            System.out.println("array-store-rejected");
        }

        List<?>[] groups = new List<?>[2];
        groups[0] = List.of("red");
        groups[1] = List.of(10);

        System.out.println(
                groups[0].get(0) + "|" + groups[1].get(0));
        System.out.println(
                "arrayComponent="
                + groups.getClass().getComponentType()
                        .getSimpleName());
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ArrayRuntimeDemo.java
java ArrayRuntimeDemo
```

```text
array-store-rejected
red|10
arrayComponent=List
```

Differences:

- `Object[] alias = names` is valid because Java arrays are **covariant**. The JVM still knows the actual object is `String[]`, so assigning `42` is blocked with `ArrayStoreException`.
- `List<?>[]` is a valid array because `List<?>` is reifiable. However, each element of the array **can be a List holding different value types**.
- `groups.getClass().getComponentType()` yields `List`. The array knows the container component type; it **does not retain the specific type argument** of each `List` inside.
- A `String[]` array and a generic collection `List<String>` have different type-protection mechanisms: arrays check *component class* on assignment; generics check *type arguments* primarily at compile time.

### 4.1. Why can you not create a List<String> array?

The following statement **does not compile**:

```java
// Generic array creation — invalid:
// List<String>[] groups = new List<String>[2];
```

If Java allowed creating `new List<String>[2]` while the runtime only saw `List[]`, the array's type check **could not distinguish** `List<Integer>` from `List<String>`. That would create a hole in type safety.

A `List<?>[]` array is valid not because Java verifies every element has type `String`, but because `?` acknowledges the type argument is **unknown**. When you want a collection of multiple `List<String>` values, prefer:

```java
List<List<String>> batches = new java.util.ArrayList<>();
batches.add(List.of("a"));
batches.add(List.of("b"));
```

This is **illustrative code inside a method**. Nested generic collections let the compiler protect types on `add` calls, avoiding the need to create a non-reifiable generic array.

**Similar error with type variables:**

```java
// Inside a generic method <T>:
// T[] array = new T[10]; // Invalid.
```

There is no runtime component class for `T` if only a type variable is known. If you genuinely need an array with a concrete component type, the API can accept an `IntFunction<T[]>` such as `String[]::new` or a prototype array; do not create an `Object[]` and blindly cast it to `T[]`.

## 5. Why is varargs particularly sensitive to non-reifiable types?

`varargs` (`Type... args` syntax) lets callers pass a flexible number of elements. Fundamentally, when called in varargs form, Java uses **an array** to hold the arguments. For example, `String...` corresponds to `String[]`, which is a reifiable type.

Now consider:

```java
static void process(List<String>... groups) {
    // ...
}
```

This is an **illustrative method**. The varargs element type is `List<String>`, which is **non-reifiable**. The runtime array cannot guarantee that every element is a `List<String>`. The compiler may warn:

- `[unchecked] Possible heap pollution from parameterized vararg type ...` at the method declaration.
- `[unchecked] unchecked generic array creation for varargs parameter ...` at some call sites that create the varargs array.

**Keywords:** *non-reifiable varargs*, *unchecked warning*, *heap pollution*. Do not treat warnings merely as IDE display noise; they signal that the language cannot strictly prove type safety if the implementation mishandles the varargs array.

### 5.1. What is heap pollution?

**Heap pollution** occurs when a variable of a parameterized type refers to data **that does not match that type**, commonly via raw types, unchecked casts, or an unsafely used generic varargs array.

In the generic varargs example, the runtime array has a type like `List[]`. Because of array covariance, it can be viewed as `Object[]`. If code assigns a `List<Integer>` into a slot that the `List<String>...` variable expects to hold `List<String>`, the compiler no longer has a safety guarantee. Only when reading the value as a `String` may a `ClassCastException` be thrown.

**Heap pollution does not necessarily throw an exception on the corrupting line itself.** That is why generic varargs warnings must be analyzed across the entire chain of array usage.

## 6. Runnable example: intentionally causing heap pollution

Create `UnsafeVarargsDemo.java`:

```java
import java.util.List;

public class UnsafeVarargsDemo {
    static void corrupt(List<String>... groups) {
        Object[] alias = groups;
        alias[0] = List.of(123);

        String first = groups[0].get(0);
        System.out.println(first);
    }

    public static void main(String[] args) {
        try {
            corrupt(List.of("safe"));
        } catch (ClassCastException ex) {
            System.out.println("pollution-detected");
        }
    }
}
```

Compile **deliberately to observe warnings**:

```bash
javac -encoding UTF-8 -Xlint:unchecked UnsafeVarargsDemo.java
java UnsafeVarargsDemo
```

**Exact stdout** (compiler warnings printed when running `javac` are separate diagnostics, not the stdout of the `java` command):

```text
pollution-detected
```

This is an **intentionally unsafe** example, used only to understand the root cause; **do not use it as a production template**.

Actual steps:

1. The compiler sees the `groups` parameter as a varargs array of `List<String>`.
2. After erasure, the runtime array can only check that the component is `List`; it cannot check the `String` type argument.
3. `Object[] alias = groups` is valid because arrays are reference objects assignable to `Object[]`.
4. `alias[0] = List.of(123)` puts a `List<Integer>` into the array, but the runtime array store check only sees `List` and **does not block it**.
5. `groups[0].get(0)` is assumed by the code to return `String`. The actual data is an `Integer`, so the error happens when the compiler-generated cast to `String` executes.
6. `ClassCastException` is caught in `main` only to record the failure; **catching the exception does not fix heap pollution**.

**Comparison with `String[]`:** When assigning an `Integer` into `String[]` via `Object[]`, the JVM blocks it immediately with `ArrayStoreException`. With `List<String>[]`/varargs, the runtime does not know the generic argument, so there is no analogous check for `String`.

### 6.1. High-risk operations on varargs arrays

Inspect carefully if a varargs method body does any of the following:

- Casts/aliases `List<String>...` or `T...` to `Object[]` and assigns elements that do not satisfy the contract.
- Stores the varargs array reference in a field/shared cache, or **returns** the array so external code can mutate it.
- Passes the array into an API that permits uncontrolled operations on its elements.
- Passes the array to a helper whose mutation/escape contract is unclear.
- Uses unchecked casts/suppression without proving the array only holds the right kind of elements.

Not every generic varargs call causes corruption. A warning reports the **lack of an automatic guarantee**; the implementation and usage determine whether it is truly safe.

## 7. @SafeVarargs: a conditional commitment, not magic

`@SafeVarargs` is a standard annotation since **Java 7**, allowing an API author to assert that a varargs method/constructor causes no heap pollution or unsafe operations on a varargs parameter with a non-reifiable type. It helps suppress certain warnings at the declaration and call sites.

**This annotation does not add runtime type checking.** The compiler trusts the API author's promise; if code misapplies the annotation while still corrupting the array, the program **can still suffer heap pollution**.

Application rules in modern Java:

- `static` methods are eligible.
- `final` instance methods are eligible.
- `private` instance methods are eligible since **Java 9**.
- Constructors are eligible.
- Do not use the annotation on an arbitrarily overridable instance method: a subclass could break the promise.
- The annotation is appropriate when the varargs parameter has a **non-reifiable element type**; do not slap it onto `String...` just to "turn off warnings."

**Before annotating**, review the body, helpers it calls, whether the array leaks or gets aliased, and what happens to the varargs elements.

### 7.1. Safe example: only reading inputs and creating a new List

Create `SafeVarargsDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class SafeVarargsDemo {
    @SafeVarargs
    static <T> List<T> merge(List<? extends T>... sources) {
        List<T> result = new ArrayList<>();

        for (List<? extends T> source : sources) {
            result.addAll(source);
        }

        return List.copyOf(result);
    }

    public static void main(String[] args) {
        System.out.println(
                merge(List.of("a"), List.of("b", "c")));
        System.out.println(
                merge(List.of(1), List.of(2, 3)));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all SafeVarargsDemo.java
java SafeVarargsDemo
```

```text
[a, b, c]
[1, 2, 3]
```

Why the annotation is **justified**:

1. `merge` only **reads** the `List<? extends T>` references in the varargs array; it replaces no slot in the array.
2. It does not return the array, store an array alias in a field, or let external callbacks modify the array.
3. Each source list is only read via `addAll` to place elements into a new `ArrayList<T>`.
4. `List.copyOf` provides a list that cannot be modified via ordinary mutator methods; the example uses `List.of` so the data contains no nulls. If the input contained `null`, `List.copyOf` would reject it — that is `List.copyOf`'s own contract, not a property of the annotation.
5. A `static` method is a valid target for `@SafeVarargs`; it cannot be overridden by a subclass to break the commitment.

**Do not overuse:** If you really only want to accept **a list of lists**, a type like `List<List<T>>` or `Collection<? extends Collection<? extends T>>` can be simpler and avoids generic varargs warnings. `@SafeVarargs` is useful when the API needs the convenience of variable arguments; it is not an obligation to make every method with `...` look "clean."

### 7.2. Do not use @SuppressWarnings in place of verification

`@SuppressWarnings("unchecked")` merely tells the compiler to hide certain diagnostics within the annotated scope. It **does not** prove a generic varargs method is safe; putting suppression at the class level can hide other important warnings.

If a design requires an unchecked operation, minimize its scope, document the type invariant, and write tests catching malformed data paths. In generic varargs, prefer **eliminating array overwriting/escaping behavior** or redesigning the API before considering suppression.

**Also do not automatically add `@SafeVarargs` to a method just because there is a lint warning.** The body of `UnsafeVarargsDemo` remains unsafe even with the annotation; hiding the warning only makes the risk harder to spot.

## 8. Runtime metadata via reflection: what stays, what is lost?

Some people think Java retains **no** generic information at runtime. That is false. Reflection can read the **declared generic signature** of fields, methods, and supertypes when the corresponding metadata is in the class file.

Create `ReflectionSignatureDemo.java`:

```java
import java.lang.reflect.Field;
import java.util.List;

public class ReflectionSignatureDemo {
    static final class Model {
        List<String> names = List.of("alpha");
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        Field field = Model.class.getDeclaredField("names");

        System.out.println(
                "raw=" + field.getType().getSimpleName());
        System.out.println(
                "generic=" + field.getGenericType().getTypeName());
        System.out.println(
                "listLike="
                + field.getType().isInstance(List.of(123)));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ReflectionSignatureDemo.java
java ReflectionSignatureDemo
```

```text
raw=List
generic=java.util.List<java.lang.String>
listLike=true
```

`field.getGenericType()` indicates that the field **is declared** as `List<String>`, so the generic signature string can be read. Yet `field.getType().isInstance(List.of(123))` still returns `true` because `getType()` is `List.class` and only checks the raw runtime interface.

**Core difference:** Reflection lets you inspect *declaration metadata*; it does not give a runtime array component its own `List<String>`, nor does it automatically check element data inside a `List` object. Serialization/deserialization libraries can use `ParameterizedType`/type references to learn the expected schema, yet they still need to **perform appropriate validation/conversion**; merely holding a type descriptor cannot guarantee real data always conforms.

## 9. Protecting at data boundaries: checking each element

If an external API returns `Object`/`List<?>`, do not convert it straight to `List<String>` with an unchecked cast. `instanceof List<?>` only checks at the container level. To guarantee **all** elements are `String`, iterate and copy into a typed list.

Create `ValidatedBoundaryDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class ValidatedBoundaryDemo {
    static List<String> requireStrings(Object candidate) {
        if (!(candidate instanceof List<?> items)) {
            throw new IllegalArgumentException("not-a-list");
        }

        List<String> result = new ArrayList<>();
        for (int i = 0; i < items.size(); i++) {
            Object item = items.get(i);
            if (!(item instanceof String text)) {
                throw new IllegalArgumentException(
                        "not-string-at-" + i);
            }
            result.add(text);
        }

        return List.copyOf(result);
    }

    public static void main(String[] args) {
        System.out.println(
                requireStrings(List.of("red", "blue")));

        try {
            requireStrings(List.of("red", 42));
        } catch (IllegalArgumentException ex) {
            System.out.println(ex.getMessage());
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ValidatedBoundaryDemo.java
java ValidatedBoundaryDemo
```

```text
[red, blue]
not-string-at-1
```

This code contains **no unchecked casts**. It genuinely validates each element before creating and returning a new `List<String>`, while avoiding aliasing the source collection that could still be mutated later.

Some limitations to know:

- `null` does not satisfy `instanceof String` and will be rejected. If the application permits `null`, a different policy is needed; `List.copyOf` also does not accept `null`.
- Checking and copying may require ensuring a consistent snapshot if the source collection can be modified **concurrently** by another thread. `List.copyOf` does not solve all concurrency issues.
- For `List<List<String>>`/`Map<String, List<Integer>>`, you must validate **every level**. Checking `instanceof List<?>` or `Map<?,?>` only verifies the outermost structure.
- Making a copy does not automatically make mutable objects inside immutable. In this example, the elements are `String`, so sharing the verified elements themselves is appropriate.

## 10. Misconceptions to avoid

| Misconception | Reality |
| --- | --- |
| "`List<String>` and `List<Integer>` are two runtime classes." | Both can be instances of the same `ArrayList.class`, differing in compile-time contract. |
| "Raw types being reifiable means raw types should be used." | Reifiability describes runtime representation checkability; raw types lose generic guarantees and should generally be avoided. |
| "`List<?>` is reifiable, so it definitely contains Strings." | The `?` wildcard means the type argument is **unknown**; only the container can be checked. |
| "`List<? extends Number>` is reifiable because Number has a class." | A bounded wildcard still does not make the type argument reifiable. |
| "`List<String>.class` exists." | Only `List.class` exists; there is no separate class literal for a parameterized instantiation. |
| "`instanceof List<String>` checks every String inside." | There is no runtime check of the full generic argument with that operator. |
| "Arrays and generics check types at the same time." | Arrays have component-type checks at runtime; generic type arguments are checked primarily by the compiler. |
| "Creating `new List<String>[10]` is normal." | Generic array creation with a non-reifiable component is rejected. |
| "Varargs is just pretty syntax; it doesn't affect types." | Varargs is implemented via an array; non-reifiable components can lead to unchecked warnings and heap pollution. |
| "`@SafeVarargs` makes the JVM check generic elements." | The annotation is a commitment by the API author; it adds no runtime checks. |
| "`@SuppressWarnings` fixes heap pollution." | Suppression only hides diagnostics; wrongly typed data can still slip through. |
| "Reflection reading `List<String>` means the object already has Strings." | Reflection can read the declared signature; it does not automatically verify all runtime elements. |

## 11. How to safely review generic varargs

When encountering a method with signature `static <T> ... method(List<T>... values)` or `T... values`, follow this workflow:

1. **Determine whether the component type is reifiable.** `String...` differs from `List<String>...` and `T...`.
2. **Read all warnings** using `javac -Xlint:unchecked -Xlint:varargs`. Do not treat every warning as a false positive.
3. **Find aliases of the array:** `Object[] alias = values`, field assignments, method calls that may retain or mutate the array, and calls that return the array externally.
4. **Check if anything writes to the varargs array.** If so, verify it is impossible to insert an element with the wrong type argument.
5. **Check how each element is used.** Reading as `String` can throw `ClassCastException` after heap pollution occurs.
6. **Consider whether the API can accept `List`/`Collection` instead of varargs** to avoid creating an array of a non-reifiable type.
7. **Only apply `@SafeVarargs` with evidence** that the body and called helpers do not break type safety and do not let the array escape.
8. **Write tests for boundary cases:** empty lists, single elements, multiple lists, lists with `null` (if permitted), untrusted data, and runtime type mismatches.
9. **Do not rely on test count as the sole proof:** you need reasoning about code invariants; tests only verify representative cases.
10. **Document the contract for callers:** ownership/mutation of input collections, nullability, whether the list is copied or aliased, and exceptions that may be thrown.

A method like `merge` in Section 7 can use varargs safely because it **only reads** and creates a new result. A method like `corrupt` in Section 6 corrupts the array from within; **do not annotate it to hide the bug**.

## 12. Exercises

**Exercise 1 — Type classification.** Identify which types are reifiable: `String`, `List`, `List<?>`, `List<String>`, `Map<?,?>`, `Map<String, Integer>`, `String[]`, `List<?>[]`, `List<String>[]`. Explain why raw `List` is reifiable yet still dangerous.

**Exercise 2 — Runtime class.** Run `RuntimeTypeDemo`, replace `ArrayList<String>` with `LinkedList<String>`, and observe `getClass()`. Explain the difference between the actual implementation class and the type argument.

**Exercise 3 — Array store.** Run `ArrayRuntimeDemo`. Try replacing a `List<?>` element with a `String` (via `Object[]`) to see which container class the array's runtime store check validates.

**Exercise 4 — Generic varargs warnings.** Compile `UnsafeVarargsDemo` with `-Xlint:unchecked`. Identify the warning at the declaration and at the call site, then point out the line that causes heap pollution. Do not use `@SafeVarargs` to hide the warnings in this code.

**Exercise 5 — @SafeVarargs.** Run `SafeVarargsDemo`. Try removing the annotation and observe the warnings; then explain why the original method is safe under the "no mutation, no exposing the varargs array" invariant.

**Exercise 6 — Reflection.** Run `ReflectionSignatureDemo`. Compare `getType()` with `getGenericType()` and answer why `List.of(123)` still satisfies `List.class.isInstance(...)`.

**Exercise 7 — Validate boundaries.** Run `ValidatedBoundaryDemo`. Try passing a list mixed with `Integer`, `null` values, and nested structures, then design a thorough validation function before returning `List<String>`.

## 13. Key takeaways

- **Reifiable** refers to the ability to represent/check a type at runtime; `List<?>`/`Map<?,?>` are reifiable but **do not prove element types**.
- **Type erasure** removes type arguments from the runtime class of a generic instantiation, though generic declaration metadata may still appear in the class file and via reflection.
- **Arrays retain their component type at runtime**, enabling `ArrayStoreException`; `List<String>` has no separate runtime class to check generic arguments.
- **Generic varargs use arrays**, so non-reifiable components can produce `unchecked` warnings and heap pollution if the implementation misbehaves.
- **`@SafeVarargs` is a conditional commitment by the author**, not an automatic error-fixing system. Use it only on eligible methods/constructors verified to perform no unsafe operations.
- **When element types are unknown, use `<?>` and validate at the boundary**; do not substitute an unchecked cast to `List<String>`.
- **Java 17+ practice** still requires these principles when designing generic APIs, varargs, reflection, collections, and dynamic data processing.

## Official references

- [JLS §4.7 — Reifiable Types](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.7): definition and classification of reifiable types.
- [JLS §4.6 — Type Erasure](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.6): type erasure rules.
- [JLS §8.4.1 — Formal Parameters](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.4.1): varargs parameters and non-reifiable element types.
- [SafeVarargs JavaDoc — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/SafeVarargs.html): annotation contract and notes on heap pollution.
- [Class JavaDoc — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Class.html): `isInstance()`, `cast()`, and runtime classes.