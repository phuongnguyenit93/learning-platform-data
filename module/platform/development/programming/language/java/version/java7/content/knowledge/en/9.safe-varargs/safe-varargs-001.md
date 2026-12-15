# Java 7 — Safe Varargs: The Relationship Between Varargs, Arrays, and Generic Type Erasure

## 1. Why must varargs, arrays, and generics be studied together?

In Java, **varargs** syntax allows a method to accept a variable number of arguments, but **underneath it is still an array parameter**. At the same time, Java uses **type erasure** to implement generics. When the element type of varargs is a generic type that **cannot be fully checked at runtime** (*non-reifiable*), this combination can create **heap pollution**: a variable with a seemingly valid generic type actually references a value that does not match its declared type parameter.

Three foundational points:

1. `String... words` corresponds to a `String[]` parameter: the array can check the `String` element type at runtime.
2. `List<String>... groups` corresponds to an array parameter, but at runtime only `List` can be checked as the element type; **the `String` type parameter cannot be checked**.
3. `@SafeVarargs`, introduced in Java 7 and still applicable in modern JDKs, is **a promise by the method author** that the usage of the varargs parameter performs no unsafe generic operations; it **does not** replace type erasure with reified generics, nor does it cause the compiler to automatically prove the code is safe.

This lesson covers Java techniques still used on **Java 17+**, and does not require running the outdated JDK 7 version. Any examples using modern APIs are noted where needed; intentionally invalid snippets will be marked as **does not compile** or **causes a runtime error**.

## 2. Varargs is actually an array parameter

Declaration:

```java
static void printWords(String... words) {
    for (String word : words) {
        System.out.println(word);
    }
}
```

This is an **illustrative method** that needs to be placed inside a Java class. In the method body, the variable `words` has type **`String[]`**: it has `length`, indexing `words[0]`, and can be iterated with an enhanced for loop.

Two forms of calls:

```java
printWords("red", "blue");
printWords(new String[] {"red", "blue"});
```

are both valid. For a call using multiple individual arguments, the compiler prepares an appropriate array to pass to the method. A call that already provides an array of the same type can pass that array reference directly; therefore, **never assume a varargs call always creates a new array copy**.

### 2.1. Syntax rules to know

- Varargs is written as `Type... parameter` and must be the **last formal parameter** of a method or constructor.
- A method can have at most one varargs parameter.
- It can be called with zero arguments, one argument, multiple arguments, or an appropriate array: `f()`, `f(x)`, `f(x,y)`, `f(array)`.
- A zero-argument variable-arity call creates an array of length 0 for the varargs parameter; it does not default to `null`.
- When **passing an existing array**, the method can modify the caller's own array. This is true even for non-generic varargs.

Illustrative code example:

```java
static void changeFirst(String... words) {
    words[0] = "changed";
}

String[] source = {"before"};
changeFirst(source);
System.out.println(source[0]); // changed
```

The snippet above must be placed in an appropriate method/class; the caller passed `source` directly, so assigning `words[0]` is reflected back on the original array. **Do not modify the varargs parameter if the API is only intended to read.**

### 2.2. Concise syntax does not mean a collection

`String...` is not `List<String>` and does not automatically create an immutable collection. An array has a fixed size but mutable elements; a list such as `List.of(...)` has a different contract. When choosing an API, consider whether you want to accept **multiple convenient arguments** or a **collection with a clear lifecycle**.

## 3. Generics are compile-time type information; how does type erasure affect them?

Java generics help catch many type errors at compile time:

```java
List<String> names = new java.util.ArrayList<>();
names.add("Alice");
// names.add(42); // Does not compile: Integer is not String.
```

However, at runtime, the JVM does not retain `String` as a distinct element type on a `List<String>` instance. Both `List<String>` and `List<Integer>` representations use the same runtime class `java.util.List`/the corresponding implementation. Generic type parameters are **erased** according to the rules of the language; the compiler inserts casts where needed at value use sites.

Example:

```java
List<String> names = List.of("Alice");
String first = names.get(0);
```

This is a snippet inside a method, Java 17+. The compiler ensures at the source level that `names.get(0)` is used as a `String` and may insert an appropriate cast at runtime. If an unsafe operation has caused the list to actually contain an `Integer`, the cast at read time can throw `ClassCastException`.

### 3.1. Type erasure does not mean the compiler ignores generics

The compiler **still checks** generic constraints at compile time. Type erasure affects how execution works and what can be checked at runtime. Key differences:

| Aspect | Compile-time | Runtime |
| --- | --- | --- |
| `List<String>` and `List<Integer>` | Distinct parameterized types | Share the same raw generic class, no separate runtime check for `String`/`Integer` |
| `String[]` | Knows elements are `String` | Component type `String` remains present and JVM checks it on assignment |
| `List<String>[]` | Parameterized array type can appear in declarations | Cannot be created directly with `new List<String>[n]` |
| `List<?>[]` | Valid for array creation | Runtime knows the component is `List`; the wildcard commits to no specific element type |
| `T[]` in a generic method | Can be used as parameter/reference variable type | Cannot be created with normal `new T[n]` because there is no reified component type for `T` |

Do not interpret "erasure" as "Java is not type-safe". Runtime errors occur when crossing a boundary where generic types cannot be fully checked, using raw types, unchecked casts, or creating **heap pollution**.

## 4. Reifiable and non-reifiable: the runtime checking boundary

A type is called **reifiable** when its required type information is sufficiently available to be distinguished at runtime according to JLS rules.

Reifiable examples (in the context of use as an array element):

- `String`, `Integer`, primitive types, and ordinary classes.
- Raw types such as `List`.
- Parameterized types where **all type arguments are unbounded wildcards**, for example `List<?>`.
- Arrays with a reifiable component type, for example `String[]`, `List<?>[]`.

**Non-reifiable** examples:

- `List<String>`, `List<Integer>`, `Map<String,Integer>`.
- Type variables such as `T` that do not retain a specific runtime component type.
- Arrays whose component type is a non-reifiable parameterized type, such as `List<String>[]`.

This is not an arbitrary convention: it explains why **the JVM can check writing an `Integer` into `String[]` but cannot check the generic contents of a `List<Integer>` when that object is written into `List[]`.**

## 5. Arrays have a runtime component type; generics have type erasure

### 5.1. Arrays are covariant and perform type checks on write

```java
Object[] values = new String[1];
values[0] = "ok"; // Valid.
values[0] = 42;   // Runtime: ArrayStoreException.
```

This is a **snippet intentionally containing a runtime error** on the last line. A `String[]` can be referenced via `Object[]` because arrays are covariant, yet the array object still remembers its `String` component type; the JVM rejects writing an `Integer` into that array.

### 5.2. Standard generics are invariant

```java
List<String> strings = new java.util.ArrayList<>();
// List<Object> objects = strings; // Does not compile.
```

`List<String>` is **not** automatically a subtype of `List<Object>`. If Java allowed this assignment, you could add an `Integer` through `List<Object>` and then read it from `List<String>` as a `String`. Generics prevent this situation at compile time, unless code uses unsafe operations to bypass the check.

### 5.3. When the element is a generic List, array checking is not deep enough

```java
List[] runtimeArray = new List[1];
runtimeArray[0] = List.of(42); // Accepted at runtime: this is still a List.
```

This Java 17+ snippet is valid. At runtime, the array's component type is `List`, **not `List<String>`**. If a reference of type `List<String>[]` (obtained via an unsafe operation) points to the same array above, the program may encounter a `ClassCastException` when reading an element expected to be a `String`.

## 6. Generic varargs turns the issue into an easy-to-hit scenario

Consider the method:

```java
static void processGroups(List<String>... groups) {
    for (List<String> group : groups) {
        System.out.println(group.size());
    }
}
```

This is an **illustrative method**. Syntactically, `groups` is an array with declared type `List<String>[]`. At runtime, however, the array created for a call like this has a runtime component of only `List`. Java may emit warnings:

- **At the declaration site:** `Possible heap pollution from parameterized vararg type ...`.
- **At the variable-arity call site:** `unchecked generic array creation for varargs parameter ...`.

The exact message depends on the compiler and lint flags, but the meaning is: the compiler cannot automatically prove that every operation on this generic array is safe.

A call such as:

```java
processGroups(List.of("first"), List.of("second"));
```

is valid when placed in a class containing the method above, but may emit a warning because the call must create a varargs array containing `List<String>` while the JVM cannot check the generic `String` parameter at the runtime component level.

**Very important:** A warning **does not mean the method is definitely buggy**. Many methods that only iterate and read with the proper types still work safely. The warning says the design has the **potential** to enter an unsafe state if the array is mutated or exposed improperly. The responsibility for verification belongs to the method author.

## 7. Heap pollution: how a List<Integer> slips into a List<String> slot

This is an **intentionally unsafe** example:

```java
static void unsafe(List<String>... groups) {
    Object[] alias = groups;    // Generic array viewed through Object[].
    alias[0] = List.of(42);     // Allowed at runtime: component is only List.
    String value = groups[0].get(0); // Runtime: ClassCastException.
    System.out.println(value);
}
```

Step-by-step analysis:

1. `groups` has declared type `List<String>[]`, but the runtime array component is `List`.
2. Because Java arrays are covariant, referencing it via `Object[] alias` is valid.
3. `alias[0] = List.of(42)` inserts a list with an `Integer` element. The JVM only checks that this object is a `List`, so it **does not throw `ArrayStoreException`**.
4. Afterwards, the compiler trusts that `groups[0]` contains `String`; reading into a `String` variable generates a corresponding cast.
5. The cast encounters an `Integer` and throws **`ClassCastException`**.

This is called **heap pollution**: a reference with a declared generic type points to data that does not satisfy that type, because we went through an operation that is not fully checked.

### 7.1. Distinguishing the two runtime exceptions

| Error | Example | Why does it happen? |
| --- | --- | --- |
| `ArrayStoreException` | Writing an `Integer` into `String[]` via `Object[]` | The JVM knows the runtime component type is `String` and rejects it immediately on write. |
| `ClassCastException` | Reading an `Integer` as a `String` after making a `List<String>` slot hold a `List<Integer>` | The array has component `List`, so the write slips through; the cast on read detects the type mismatch. |

Not every `ClassCastException` is caused by varargs, but combining generic varargs with array aliasing is a classic error source that Java 7 provides warnings and an annotation to manage.

### 7.2. Why is `new List<String>[2]` not allowed?

```java
List<String>[] bad = new List<String>[2]; // Does not compile.
```

This is an **intentionally invalid compile-time** snippet: Java forbids directly creating an array with a non-reifiable generic component type, because the runtime has no mechanism to fully check every write against `String`.

Meanwhile:

```java
List<?>[] allowed = new List<?>[2];
allowed[0] = List.of("hello");
allowed[1] = List.of(42);
```

This Java 17+ snippet is valid because `List<?>` does not assert that every element must be a `String`; the two lists are allowed to have different type arguments. When reading `allowed[1].get(0)`, the safely inferred type is only `Object` (unless further checked/cast), not `String`.

**Do not use raw `List[]` or unchecked casts just to get past the compiler** if the problem can be expressed with `List<List<String>>` or a standard generic collection.

## 8. @SafeVarargs resolves warnings as a promise, without removing risk

`@SafeVarargs` is a standard annotation introduced in Java 7. Applied properly, it means: *"I have inspected and verified that the implementation of this varargs method/constructor performs no unsafe operations on arguments of non-reifiable types."*

A genuinely safe example:

```java
@SafeVarargs
static <T> List<T> safeCopy(T... items) {
    return new java.util.ArrayList<>(
            java.util.Arrays.asList(items));
}
```

This is an **illustrative method**, placed in a class that imports `java.util.List`. It only reads elements and creates a **new `ArrayList`**, assigns no wrong-typed objects into the array, does not return the array reference to the caller, and does not pass the array to an untrusted method. Even though `Arrays.asList(items)` creates a view backed by the underlying array, the `ArrayList` constructor copies the contents before returning, so the resulting list is not a direct view of the varargs array.

Suppose:

```java
String[] source = {"before"};
List<String> copied = safeCopy(source);
source[0] = "after";
System.out.println(copied.get(0)); // before
```

This snippet inside a Java 17+ method shows that the copy is unaffected when the caller modifies an element of the original array. It also illustrates that **a varargs call can receive an existing array**: the method's implementation must be safe for that case as well.

### 8.1. Conditions for using @SafeVarargs

On Java 17+, the annotation is allowed on a **constructor** or a varargs method **that cannot be overridden** according to the cases permitted by the language, including:

- `static` methods;
- `final` instance methods;
- `private` instance methods (allowed since Java 9);
- constructors with a varargs parameter.

**You cannot place `@SafeVarargs` on an overridable instance method** such as a non-`final` `public void method(T... args)`, because a subclass could change the implementation and break the promise. Nor can you use this annotation on a method that does not declare varargs.

If the parameter is already a reifiable type such as `String...`, `@SafeVarargs` is usually unnecessary; the compiler has no corresponding non-reifiable warning to suppress. Do not mechanically annotate every method that has `...`.

### 8.2. The annotation does not verify safety on its own

The following example uses the annotation **for the wrong purpose**:

```java
@SafeVarargs
static void wronglyTrusted(List<String>... groups) {
    Object[] alias = groups;
    alias[0] = List.of(42); // The unsafe behavior still exists.
}
```

If this annotated method is called in a context expecting `List<String>`, heap pollution can still happen. The annotation can make some declaration/call-site warnings disappear, but it **does not change the runtime representation** and does not forbid executing invalid operations. In fact, code inside the method body may still produce other warnings, depending on the compiler.

Therefore, **do not use `@SafeVarargs` as a way to "silence warnings for a green build"** when you have not proven the implementation is safe.

### 8.3. What about @SuppressWarnings?

`@SuppressWarnings("unchecked")` (and in some cases `"varargs"`) can also reduce warnings, but it is a declaration-scoped warning-suppression tool, **not an API promise for varargs call sites like `@SafeVarargs`**. When a verified unchecked cast must be used in a small spot, restrict suppression right to that spot and explain it with a clear invariant.

If the design allows eliminating unsafe generic varargs altogether, that is usually a better choice than blanket suppression.

## 9. How to write a safe generic varargs method

A method may be appropriate for `@SafeVarargs` when it:

1. **Does not store wrongly typed values into the parameter array.** Avoid assigning a `List<Integer>` into a slot expected to hold `List<String>` through `Object[]` or raw types.
2. **Does not directly return or leak the varargs array** to anywhere that might mutate it improperly; avoid retaining the array reference in uncontrolled long-lived state.
3. **Does not pass the array to untrusted code** that might write wrongly typed elements. A method that only reads the array does not prove that another method it calls also only reads.
4. **Does not perform unfounded unchecked casts** such as `(List<String>[]) new List<?>[n]` and then let other code assume the cast was checked.
5. **Understands clearly who has the right to mutate the input data.** If the caller can pass an existing array, the implementation must not mutate that array against the contract.
6. **Inspects all overloads, exception paths, and other calls** in the method, not only the happy path.
7. **Compiles with warnings enabled and reviews the annotation**; writes tests for write paths and array aliasing if any exist.

For a method that only reads each element and builds a separate list, proving safety is usually much clearer than for a method that returns an array or stores the array in a field.

### 9.1. Copy and view are two different things

```java
@SafeVarargs
static <T> List<T> newList(T... elements) {
    return new java.util.ArrayList<>(
            java.util.Arrays.asList(elements));
}
```

This is an illustrative method. It **copies** elements into a new list. If replaced by `return Arrays.asList(elements);`, the returned list is a view backed by the `elements` array. That does not necessarily lead automatically to heap pollution in every context, but it **makes the varargs array mutable through the view**, so it cannot be assumed safe for every type `T` and every caller. Once an annotation is needed, carefully analyze any path that lets the varargs array escape the method.

**Important:** shallow-copying the **elements** does not deep-clone the objects inside. If the elements are mutable objects, the copied list still references the same elements. Safety against array heap pollution does not mean immutability of the entire object graph.

### 9.2. Purely reading the input array can be valid

```java
@SafeVarargs
static void printGroupSizes(List<String>... groups) {
    for (List<String> group : groups) {
        System.out.println(group.size());
    }
}
```

This is an illustrative, non-standalone method. It only reads list lengths and does not use `Object[]` to perform invalid writes or return the array externally. However, if real code later adds assignments, stores the array in a field, or sends it to another handler, the promise must be re-evaluated.

## 10. Complete Java 17+ example: runtime type, safe copy, heap pollution

Create the following file **`VarargsErasureDemo.java`**. The `unsafe` part is **intentionally kept unsafe to reproduce the error**; do not use that pattern in production.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class VarargsErasureDemo {
    static void strings(String... words) {
        System.out.println("String component: "
                + words.getClass().getComponentType().getTypeName());
    }

    @SafeVarargs
    static <T> List<T> safeCopy(T... items) {
        return new ArrayList<>(Arrays.asList(items));
    }

    @SafeVarargs
    static void readGroups(List<String>... groups) {
        System.out.println("List component: "
                + groups.getClass().getComponentType().getTypeName());
        System.out.println("First: " + groups[0].get(0));
    }

    static void unsafe(List<String>... groups) {
        Object[] alias = groups;
        alias[0] = List.of(42);
        String value = groups[0].get(0);
        System.out.println(value);
    }

    public static void main(String[] args) {
        strings("one", "two");
        List<String> group = List.of("alpha");
        readGroups(group);
        System.out.println("Safe copy: " + safeCopy("red", "blue"));

        String[] original = {"before"};
        List<String> copied = safeCopy(original);
        original[0] = "after";
        System.out.println("Independent copy: " + copied.get(0));

        try {
            unsafe(group);
        } catch (ClassCastException ex) {
            System.out.println("Unsafe: " + ex.getClass().getSimpleName());
        }
    }
}
```

Compile and run on JDK 17+ with warnings enabled:

```bash
javac --release 17 -Xlint:unchecked VarargsErasureDemo.java
java VarargsErasureDemo
```

During the **compilation** phase, `javac` will warn about `List<String>...` in `unsafe` and the call `unsafe(group)`, in a format depending on the compiler version. These are **warnings**, not stdout lines of the program.

**Exact stdout when running:**

```text
String component: java.lang.String
List component: java.util.List
First: alpha
Safe copy: [red, blue]
Independent copy: before
Unsafe: ClassCastException
```

### 10.1. Line-by-line analysis

- `String component: java.lang.String`: varargs `String...` receives an array whose runtime component is `String`.
- `List component: java.util.List`: at runtime `List<String>...` can only check the `List` component, without the `String` type argument.
- `First: alpha`: `readGroups` only reads properly typed data, with no heap pollution in that call.
- `Safe copy: [red, blue]`: the `safeCopy` method creates a separate list from the varargs.
- `Independent copy: before`: when the caller passes an existing `String[] original` and then mutates it, the copied list does not change.
- `Unsafe: ClassCastException`: writing a `List<Integer>` through `Object[]` makes the data no longer conform to `List<String>[]`. When reading the number `42` as a `String`, the cast fails; the catch block in the demo catches the error so the program terminates in a controlled way.

**Learning purpose:** Observe precisely that declaring `List<String>...` looks type-safe yet can still be broken by operations through an array alias. In real code, you must **eliminate the unsafe operation** rather than relying on `catch (ClassCastException)` to deal with the aftermath.

## 11. Why is testing compile warnings important?

With varargs having non-reifiable elements, compiler warnings signal a boundary that cannot be fully proven by the type system. Enable the checks:

```bash
javac --release 17 -Xlint:unchecked VarargsErasureDemo.java
```

Some projects also use `-Xlint:varargs` to display warnings related to varargs behavior inside the method body, even when `@SafeVarargs` is present in some cases. Do not assume that adding the annotation means there is nothing left worth inspecting.

Workflow for reading warnings:

1. **Read the method signature:** is the element type `String` (reifiable) or `List<String>`/`T` (non-reifiable)?
2. **Identify the warning site:** declaration, call site, or operation inside the method body?
3. **Check for array mutation/alias/leak:** casting to `Object[]`, assigning elements, storing in a field, returning the array or a view backed by the array.
4. **If truly safe:** write unit tests, document invariants, and only apply `@SafeVarargs` on an eligible method/constructor.
5. **If it cannot be proven:** change the API to use a collection or copy data so it does not depend on a non-reifiable generic array.

Do not use `-Xlint:none` or project-wide suppression to "solve" the issue; that only hides information from the compiler.

## 12. When should generic varargs be replaced by Collection/List?

Not every API that accepts multiple groups of data needs varargs. For a set of lists processed as a collection, the signature:

```java
static void processGroups(List<List<String>> groups) {
    for (List<String> group : groups) {
        System.out.println(group.size());
    }
}
```

is a simple alternative that avoids creating a varargs array with `List<String>` elements. The snippet is an illustrative method.

Call:

```java
processGroups(List.of(
        List.of("red", "blue"),
        List.of("green")));
```

This is Java 17+ code when placed in a class containing the method above. The API can use `Collection<? extends List<String>>` if it needs to accept multiple collection kinds and fits the requirements; avoid overly complex wildcards when unnecessary.

### 12.1. Decision table

| Problem | Reference design | Reason |
| --- | --- | --- |
| Accepting several strings, integers, or regular values | `String...`, `int...` | Reifiable element type, convenient syntax. |
| Creating a copy of multiple generic elements | `@SafeVarargs static <T> List<T> copy(T... items)` | If the implementation copies and causes no unsafe aliasing/leaks. |
| Accepting multiple `List<String>`, read-only in a helper | `@SafeVarargs` on an eligible method | Requires review to ensure no heap pollution; can be reasonable for call-site convenience. |
| Accepting a collection of lists for pipeline processing | `List<List<String>>` or `Collection<...>` | No need for a generic varargs array; clearly describes the data structure. |
| Wanting to store the element list long-term | Appropriate `List<T>`/copy | Avoid holding a reference to the caller's varargs array without controlled ownership. |
| Needing an exact runtime component type to create an array | Pass `IntFunction<T[]>`/factory or `Class<T>` where appropriate | Type erasure forbids normal `new T[n]`; a factory lets the caller specify the concrete array. |

**There is no rule that "generic varargs is always wrong."** Safety comes from the implementation and API contract. If a method only produces immediate data and does not leak the array, generic varargs can be reasonable. If a method operates on a large dynamic set, needs multiple transformations/streams, or wants to avoid generic arrays, a collection is usually more expressive.

## 13. Common misconceptions

**Misconception 1 — "Varargs is a List."** False. At the method declaration and runtime levels, varargs is an array; `List` is a separate collection API.

**Misconception 2 — "Generic `List<String>` keeps the String type at runtime."** Not under Java's generics model: type erasure does not preserve `String` as a runtime type argument used for array checking.

**Misconception 3 — "`new List<String>[10]` definitely works because List is a valid class."** No. Creating an array with a non-reifiable generic component is a compile-time error.

**Misconception 4 — "`String[]` and `List<String>[]` are equally runtime-safe."** No. `String[]` checks the `String` runtime component type; `List<String>[]` has no runtime component carrying the full `String` argument.

**Misconception 5 — "ArrayStoreException and ClassCastException are the same."** No. `ArrayStoreException` occurs when attempting to write an element of the wrong runtime component type; `ClassCastException` can occur later when reading data affected by heap pollution.

**Misconception 6 — "A compiler warning means the code is definitely buggy."** No. A warning indicates that safety cannot be proven automatically; read-only code may be valid upon review.

**Misconception 7 — "Just adding @SafeVarargs makes the JVM check the generic array."** No. The annotation does not change the runtime representation or create reified generics; it is a responsible commitment by the author.

**Misconception 8 — "@SafeVarargs can be used on any overridable method."** No. Only constructors or methods belonging to JLS-permitted categories such as `static`/`final`/`private` on modern JDKs.

**Misconception 9 — "Passing String[] to String... always creates a new array."** No. An existing array can be passed directly; if the method modifies elements, the caller observes the change.

**Misconception 10 — "`Arrays.asList(items)` is always an independent copy."** No. It is a list view backed by the array; to get a copy, you can create `new ArrayList<>(Arrays.asList(items))`.

**Misconception 11 — "Raw types help resolve warnings more safely."** No. Raw types remove many compile-time checks; limit or eliminate them if a suitable generic API exists.

**Misconception 12 — "You can catch ClassCastException to legitimize unsafe logic."** No. You must fix the source of heap pollution, not merely mask the error at the read site.

## 14. Checklist when reviewing a generic varargs API

Before adding `@SafeVarargs` or accepting a method with `T...`/`List<T>...`:

1. **Know exactly that the parameter is an array:** `T...` creates `T[]` at the declaration; it is not a collection.
2. **Classify the element type:** reifiable or non-reifiable?
3. **Audit write operations:** is an `Object[]` alias or raw array borrowed to replace elements?
4. **Audit escaping references:** is the array returned, stored in a field, registered in a callback, or returned as an array-backed view?
5. **Audit secondary calls:** is the array passed to another method that might mutate or retain it?
6. **Check ownership:** the caller may pass an existing array; is the method allowed to mutate it?
7. **Enable compiler warnings:** at minimum `-Xlint:unchecked`, and consider `-Xlint:varargs`.
8. **Only add @SafeVarargs when proven:** the method/constructor is eligible and all paths cause no heap pollution or unsafe array leaks.
9. **Consider non-varargs APIs:** `Collection<T>`, `List<T>`, `List<List<T>>`, or an appropriate domain type.
10. **Test calls with an existing array as well:** do not test only separate arguments; confirm the result is copied when the contract requires it.
11. **Keep errors at the right layer:** a `ClassCastException` appearing later may originate from an unchecked operation elsewhere; find the source of type pollution instead of only handling the read error.
12. **Use a modern JDK:** the rules from Java 7 remain in Java 17+, but project code should compile against the intended target release.

## 15. Self-check questions

**1.** What parameter does `static void f(String... s)` receive inside the method body? — **`String[]`**. It has `length` and allows accessing `s[0]`.

**2.** Why does `List<String>...` emit a warning? — Because the generic component `List<String>` is non-reifiable; the runtime array can only check `List`, not the `String` type argument.

**3.** Is `new List<String>[2]` valid? — **No**, it is a generic array creation error at compile time.

**4.** Is `new List<?>[2]` valid? — **Yes**. The component type `List<?>` is reifiable; each list element may contain data with different generic types.

**5.** What error does `Object[] a = new String[1]; a[0] = 42;` cause? — **`ArrayStoreException`** immediately on the write operation.

**6.** Through an `Object[]` alias of an array with runtime component `List`, is writing `List<Integer>` into a slot expecting `List<String>` guaranteed to throw `ArrayStoreException`? — **No**. Runtime only checks `List`; the error can arise later upon reading/casting.

**7.** Does the `@SafeVarargs` annotation make the JVM distinguish `List<String>` from `List<Integer>` at runtime? — **No**, it is only a commitment from the author and affects compiler warnings.

**8.** Can a method `static <T> List<T> copy(T... items)` that copies every element into a new `ArrayList` and does not leak the array use `@SafeVarargs`? — **Yes**, provided every execution path genuinely avoids unsafe array usage.

**9.** Can a public, non-final, overridable instance method be annotated with `@SafeVarargs`? — **No**, the method must belong to a JLS-permitted category.

**10.** A caller passes `String[] arr` directly to `f(String... s)`. If the method modifies `s[0]`, does the caller see it? — **Yes, it can be seen**, because the array is passed by reference; copying does not happen by default.

**11.** When should `List<List<String>>` be used instead of `List<String>...`? — When the API inherently accepts a collection of multiple groups, wants to avoid generic array creation, and needs clear collection semantics.

**12.** If compile warnings disappear after adding `@SafeVarargs`, does that prove the method is safe? — **Not yet**. You must review writes/aliases/leaks/call chains and write tests.

## Official documentation (still applicable rules)

- [Java Language Specification 17 §8.4.1 — Formal Parameters, Variable Arity](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.4.1): varargs syntax and rules.
- [Java Language Specification 17 §4.6 — Type Erasure](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.6): how generic type erasure works.
- [Java Language Specification 17 §4.7 — Reifiable Types](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.7): reifiable/non-reifiable concepts.
- [Java Language Specification 17 §9.6.4.7 — @SafeVarargs](https://docs.oracle.com/javase/specs/jls/se17/html/jls-9.html#jls-9.6.4.7): annotation usage conditions and warning-related behavior.
- [Java SE 17 API — SafeVarargs](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/SafeVarargs.html): meaning of the promise and safety notes.
- [Java Language Specification 17 §10 — Arrays](https://docs.oracle.com/javase/specs/jls/se17/html/jls-10.html): component type and array rules.
- [Java SE 17 API — Arrays.asList](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Arrays.html#asList(T...)): array-backed list; distinction from a true copy.

**Key takeaway:** **Varargs uses arrays; generic type arguments are erased at runtime.** With `String...`, the runtime component type is complete; with `List<String>...`, the array only knows its elements are `List`. Eliminate unsafe aliases/writes, do not expose the array, use `@SafeVarargs` only when verified, and choose `List/Collection` when that is the right data model.