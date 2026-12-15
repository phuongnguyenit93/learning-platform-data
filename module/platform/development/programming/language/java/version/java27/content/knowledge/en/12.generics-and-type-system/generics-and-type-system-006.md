# Raw Types, Unchecked Warnings, and Heap Pollution in Java

**Generics** allow Java to catch many type-mixing bugs right at compile time. However, the current generic system still permits certain operations that the compiler cannot fully verify, especially when using **raw types**, generic casts, and **varargs with non-reifiable types**. These operations often produce **unchecked warnings**; when the underlying data structure no longer satisfies its declared type, the program enters a state of **heap pollution**.

This article belongs to the **Generics and Type System** chapter of the **Java 27 and Related Knowledge** curriculum. The rules presented are official active Java rules and do not rely on preview features. Raw types remain part of the language to maintain interoperability with APIs that do not declare type arguments, but **they are not a recommended choice when designing new generic code**.

After this lesson, you will be able to:

- Identify raw types and understand why they reduce type safety.
- Distinguish `rawtypes` warnings, unchecked calls, unchecked conversions, and unchecked casts.
- Explain when heap pollution occurs and why `ClassCastException` sometimes surfaces far from the point of origin.
- Understand the role of **type erasure**, **reifiable** types, and generic varargs.
- Use `List<?>`, bounded wildcards, runtime element validation, and `@SafeVarargs` appropriately.
- Handle warnings with sound justification rather than hiding them with broad `@SuppressWarnings` annotations.

## 1. What Do Generics Protect Us From?

Consider a list of user names:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<>();
names.add("An");
names.add("Bình");

// names.add(42); // Compile error: Integer is not a String.
```

The declaration `List<String>` expresses a contract: elements accessed through this generic API have type `String`. The compiler uses the `String` type argument to check `add` calls, the type retrieved by `get`, and related assignments.

```java
String first = names.get(0); // No explicit cast needed.
```

Key point: generic type safety is enforced primarily through **static checking at compile time**. Java does not create a distinct `ArrayList<String>` class at runtime for each type argument. This relates directly to type erasure.

## 2. Type Erasure: The Foundation for Understanding Raw Types

Java generics use **type erasure**. For standard generic classes and methods, the compiler uses type information when checking source code and then erases/replaces many type parameters in the runtime representation. For instance, an unbounded type variable is typically replaced by `Object`; a bounded type variable is replaced by the erasure of the appropriate bound.

Simple model:

```java
class Box<T> {
    private T value;

    void set(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
```

At the erased representation level, the signatures of some members take a form similar to:

```java
// Illustration of erasure, not literal Java source code generated.
class Box {
    private Object value;

    void set(Object value) {
        this.value = value;
    }

    Object get() {
        return value;
    }
}
```

The compiler inserts necessary casts at use sites. Where applicable, it also generates *bridge methods* to preserve polymorphism after erasure.

### 2.1. Runtime Does Not Know Whether a List's Elements Were Declared as String or Integer

```java
List<String> words = new ArrayList<>();
List<Integer> numbers = new ArrayList<>();

System.out.println(words.getClass() == numbers.getClass()); // true
```

Both are instances of the same `ArrayList` class. Given an arbitrary `List` object, the JVM has no reliable proof that all of its elements are `String` solely from the type parameter written in the source variable declaration.

**Note:** some generic information on class, field, or method declarations may still be saved in metadata and read via reflection. That does not mean every instance carries a type argument capable of proving the entire runtime contents of a collection.

### 2.2. Reifiable and Non-Reifiable Types

A *reifiable type* is a type with enough information to be represented/checked at runtime under Java's rules. Examples:

| Type | Reifiable? | Explanation |
|---|---|---|
| `String` | Yes | Non-generic class |
| `int` | Yes | Primitive type |
| `List` | Yes | Raw type |
| `List<?>` | Yes | All type arguments are unbounded wildcards |
| `List<String>` | No | Type argument `String` is not reified |
| `List<? extends Number>` | No | Bounded wildcard, not an unbounded wildcard |
| `T` in `class Box<T>` | No | Type variable |
| `String[]` | Yes | Array with reifiable component type |
| `List<String>[]` | No | Non-reifiable component type |

Therefore:

```java
static boolean isSomeList(Object value) {
    return value instanceof List<?>; // Valid.
}

// Invalid:
// if (value instanceof List<String>) { ... }
```

An `instanceof List<String>` check cannot verify the exact type argument at runtime. Use `List<?>` when you only need to know a value is a list, then inspect individual elements if needed.

## 3. What Is a Raw Type?

A **raw type** is the use of a generic type name **without supplying a type argument list**. Examples:

```java
List rawList = new ArrayList<String>(); // Raw List.
Box rawBox = new Box<Integer>();        // Raw Box.
```

Compare:

```java
List<String> strings = new ArrayList<>(); // Parameterized type.
List<?> unknown = strings;                // Parameterized type with wildcard.
List raw = strings;                       // Raw type.
```

`List<?>` is **not** a raw type. It still participates in generic type checking; it simply does not declare a concrete element type at the reference site. This is an important distinction.

Raw types are permitted in Java to support interoperating with declarations and libraries that lack sufficient generic type information. However, using raw types causes many vital compiler checks to be bypassed or reduced to warnings.

### 3.1. Example of a Raw Type Breaking Type Safety

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<>();
List raw = names;        // Raw alias pointing to the same object.
raw.add(42);            // Unchecked call warning.
String name = names.get(0); // May throw ClassCastException.
```

Even though `names` has type `List<String>`, another raw variable can still reference the same list and add an `Integer` to it.

The compiler may warn at `raw.add(42)`; it does not necessarily emit a compile error. This warning is valuable because the call is no longer checked for compatibility with `String` under the list's contract.

### 3.2. A Raw Type Does Not Mean Object Is the Declared Type Argument

These two declarations differ semantically:

```java
List raw = new ArrayList<String>();
List<Object> objects = new ArrayList<>();
```

`List<Object>` genuinely has `Object` as its type argument. The compiler checks its operations against `List<Object>`. Raw `List` drops type argument information and can lead to unchecked operations when using methods whose signatures depend on type parameters.

Nor should `List<Object>` be confused with `List<?>`:

```java
List<String> strings = List.of("Java");
List<?> view = strings;    // Valid.

// List<Object> values = strings; // Invalid: generics are invariant in type arguments.
```

`List<String>` is not a subtype of `List<Object>`, even though `String` is a subtype of `Object`.

## 4. What Is an Unchecked Warning?

An *unchecked warning* is a warning emitted when the compiler permits an operation for compatibility reasons, yet cannot fully verify that generic constraints are satisfied.

It differs from an ordinary compile error: bytecode can still be generated and executed. However, **an unchecked warning must not be treated as harmless simply because the program appears to run in a few test cases**.

Common scenarios:

| Situation | Example | Risk |
|---|---|---|
| Unchecked call | `raw.add(42)` | Writes an incompatible value into an object used as a generic collection |
| Unchecked conversion | `List<String> xs = raw` | Attaches a `String` contract to an unverified reference |
| Unchecked cast | `(List<String>) object` when runtime can only verify the raw type | Cast may succeed while inner elements are not actually `String` |
| Non-reifiable varargs | `method(List<String>... groups)` | Can create a non-reifiable array and introduce unsafe aliases |
| Raw type lint | `List raw` | Drops type arguments; usually reported via `-Xlint:rawtypes` |

**Distinction note:** a `rawtypes` warning is not identical to an `unchecked` warning. A raw declaration may be flagged by `-Xlint:rawtypes` without yet triggering a specific unchecked call; subsequent assignments or method calls then trigger `unchecked`.

### 4.1. Viewing Detailed Warnings During Compilation

With `javac`, you can request explicit warning output:

```bash
javac -Xlint:unchecked -Xlint:rawtypes GenericsWarningsDemo.java
```

Or:

```bash
javac -Xlint:all GenericsWarningsDemo.java
```

`-Xlint:unchecked` focuses on generic operations that cannot be fully checked, while `-Xlint:rawtypes` helps detect declarations/uses of raw types. Depending on configuration, the compiler may initially print only a note asking to enable `-Xlint:unchecked` instead of showing details immediately.

Exact warnings and diagnostic lines may vary slightly across compiler versions and code contexts. What matters is identifying **which operation** generated the warning and **which type contract** cannot be proven.

## 5. Unchecked Call: Calling a Method Through a Raw Reference

Example:

```java
import java.util.ArrayList;
import java.util.List;

class UncheckedCallExample {
    static void demo() {
        List<String> names = new ArrayList<>();
        List raw = names;
        raw.add(99);     // Unchecked call to add(E).
    }
}
```

The general signature of `List<E>.add(E)` depends on `E`. When using raw `List`, `E` is omitted, so the compiler cannot check whether the argument `99` matches the actual element type.

The danger is not limited to `99`; a raw alias can be passed across multiple methods, causing mistyped data to surface far from the write site.

A practical rule is **never let a raw reference have write access to a generic collection** whenever avoidable.

## 6. Unchecked Conversion: Converting a Raw Reference to a Parameterized Type

Example:

```java
List raw = new ArrayList<Integer>();
raw.add(10);

List<String> names = raw; // Unchecked conversion warning.
```

This converts from `List` to `List<String>`, while the runtime has no general mechanism to verify that the list truly contains only `String`.

Suppose execution continues:

```java
String first = names.get(0); // ClassCastException here.
```

A list containing `Integer` has been treated as `List<String>`. **Heap pollution occurred prior to the failing read**: the unchecked assignment put the reference into a state inconsistent with the variable's generic type.

### 6.1. Why Does the Error Sometimes Surface Late?

At the assignment `names = raw`, the JVM generally only needs to know whether the object is a `List`. It cannot verify `List<String>` by validating type arguments from the object.

When `names.get(0)` is used in a context requiring `String`, the compiler emits the appropriate cast. If the actual element is an `Integer`, the cast fails and throws `ClassCastException`.

Thus:

```text
Raw/unchecked operation
        |
        v
Generic reference no longer matches its contract
        |
        v
Program may continue running for a while
        |
        v
Element is read with a concrete type
        |
        v
ClassCastException
```

An error log pointing only to `get(0)` is not enough to find the root cause. You must trace the path of the reference and prior unchecked writes/casts.

## 7. Unchecked Cast: Casting Without Proving Contents

Casting an object to `List<String>` differs from casting it to `String`.

```java
Object source = new ArrayList<Integer>(List.of(1, 2, 3));

// Used solely to illustrate dangerous behavior:
@SuppressWarnings("unchecked")
List<String> strings = (List<String>) source;

String first = strings.get(0); // ClassCastException.
```

The cast `(List<String>) source` itself can succeed because the runtime verifies the object is a `List`, without being able to confirm every element is a `String`. In this example, `@SuppressWarnings("unchecked")` **only hides the warning**; it adds no extra type checks whatsoever.

**Do not copy this warning suppression into production.** It is placed in the example solely to show that an unchecked cast can still fail when the data is used.

### 7.1. Check Elements Instead of Trusting Unchecked Casts

When ingesting data of unknown element types, copy into a new collection and verify each element:

```java
import java.util.ArrayList;
import java.util.List;

static <T> List<T> checkedCopy(Iterable<?> source, Class<T> elementType) {
    List<T> result = new ArrayList<>();
    for (Object item : source) {
        result.add(elementType.cast(item));
    }
    return result;
}
```

Usage:

```java
List<?> incoming = List.of("An", "Bình");
List<String> names = checkedCopy(incoming, String.class);
```

If `incoming` contains an `Integer`, `elementType.cast(item)` throws `ClassCastException` **at the conversion boundary**, instead of letting mistyped data propagate through the system.

Note that `Class.cast(null)` returns `null`. If the contract rejects null elements, add `Objects.requireNonNull(item)` or an explicit check.

### 7.2. `Class<T>` Cannot Solve All Nested Generic Types

Java has no `List<String>.class` in the same sense as `String.class`. Because type arguments are not fully reified, `Class<T>` is best suited for checking direct element types like `String`, `Integer`, or a specific class.

For `List<List<String>>`, you must inspect the outer list, inner lists, and each element with appropriate logic; a `List.class.cast(...)` call does not verify that a nested generic structure is properly typed.

## 8. Heap Pollution: Definition and Mechanism

According to the Java Language Specification, **heap pollution** occurs when a variable of a parameterized type refers to an object that is not actually of that parameterized type.

Example:

```java
List<Integer> source = new ArrayList<>();
source.add(1);

List raw = source;
List<String> target = raw; // Unchecked conversion.
```

`target` is declared as `List<String>`, yet refers to a list constructed and used as `List<Integer>`. Passing `target` into an API expecting `List<String>` breaks the type invariant.

### 8.1. Heap Pollution and `ClassCastException` Are Not the Same

- **Heap pollution** is a state where a generic type contract is violated.
- **`ClassCastException`** is an observable runtime consequence when the program tries to use a value as an incompatible type.

Heap pollution **can exist without throwing an exception yet**—for instance, if the mistyped list is never read in a context requiring `String`.

Conversely, `ClassCastException` can happen with ordinary casts without heap pollution:

```java
Object number = 42;
// String text = (String) number; // Throws ClassCastException, no generics involved.
```

Do not equate every `ClassCastException` with heap pollution.

### 8.2. An Unchecked Warning Does Not Guarantee Heap Pollution Has Occurred

A warning reports **a risk that safety cannot be proven**, not certainty that mistyped data is present.

```java
List raw = new ArrayList<String>();
raw.add("An");

List<String> names = raw; // Unchecked conversion.
```

If the list in practice only ever contains `String` throughout its lifetime, the code may still run as expected even though the compiler cannot prove it.

Therefore, when adopting an API with raw types, evaluate it based on **evidence about the data and write access**, not merely on the fact that one test run did not fail.

### 8.3. Seeing No Warnings Does Not Guarantee Safety

A build may show no warnings because:

- Appropriate diagnostic flags are not enabled.
- Warnings are hidden with `@SuppressWarnings`.
- Some binaries were compiled separately with another compiler or from older source code.
- Aliasing arrays of non-reifiable types introduces risk where a specific write does not emit its own warning.

Thus, the goal is to **eliminate the root cause and preserve type contracts**, rather than merely making the build output look warning-free.

## 9. How Do Raw Types Differ from Wildcards?

Wildcards are part of the current generic system, allowing flexible type expression while keeping static type checks.

### 9.1. `List<?>`: A List of Unknown Element Type

```java
List<String> strings = new ArrayList<>(List.of("A", "B"));
List<?> unknown = strings;

Object first = unknown.get(0); // Safe read as Object.

// unknown.add(42);    // Compile error.
// unknown.add("C");   // Also a compile error.
unknown.add(null);     // Permitted at the type level.
```

Because the compiler does not know the type argument of `unknown`, it forbids adding any non-`null` object that might corrupt the element type.

Compare:

```java
List raw = strings;
raw.add(42); // May compile with an unchecked warning.
```

**When you only need to read or iterate a list without knowing its element type, `List<?>` is generally preferable to raw `List`.**

### 9.2. `? extends T` and `? super T`

Wildcard bounds can describe flexible APIs while avoiding unchecked casts:

```java
static double sum(List<? extends Number> numbers) {
    double total = 0;
    for (Number n : numbers) {
        total += n.doubleValue();
    }
    return total;
}

static void addDefaults(List<? super Integer> target) {
    target.add(10);
    target.add(20);
}
```

- `? extends Number`: can **read** elements as `Number`; generally cannot add concrete values because the exact subtype is unknown.
- `? super Integer`: can **write** `Integer`; reading is generally guaranteed only as `Object`.

The mnemonic **PECS** (*Producer Extends, Consumer Super*) is helpful in many collection APIs. Still, always check the actual contract: wildcards do not replace validating data from an untrusted source.

### 9.3. The `<>` (Diamond) Operator Does Not Turn a Raw Type into a Generic Type

```java
List<String> names = new ArrayList<>(); // Generic, compiler infers String.
List raw = new ArrayList<>();           // Variable is still raw List.
```

`<>` on an object-creation expression requests type argument inference for the constructor/class; it **cannot fix** a variable on the left declared as a raw type.

## 10. Java Arrays and Generics: Why Is Mixing Them Dangerous?

Arrays enforce **component type checks at runtime**. Example:

```java
String[] names = new String[1];
Object[] objects = names;

// objects[0] = 123; // Throws ArrayStoreException at runtime.
```

The runtime knows the actual array has component type `String`, so it catches attempts to store an `Integer`.

With generics, the `String` information in `List<String>` is not similarly reified:

```java
// Invalid: generic array creation.
// List<String>[] groups = new List<String>[2];
```

Directly creating an array with a non-reifiable parameterized component type as above is prohibited. If freely allowed, code could exploit an `Object[]` alias to insert a list with a different type argument while the runtime cannot check the generic argument.

### 10.1. Arrays of `List<?>` Can Be Valid

```java
List<?>[] groups = new List<?>[2];

groups[0] = List.of("Java");
groups[1] = List.of(42);
```

`List<?>` is reifiable, so it can serve as an array's component type under Java language rules. However, this does not allow turning `groups[0]` into `List<String>` without checking.

When you need to store multiple collections with the same generic type, a `List<List<T>>` is usually clearer and safer than a `List<T>[]` array.

## 11. Varargs with Non-Reifiable Types Can Cause Heap Pollution

A varargs parameter like `String... args` is processed via an array. For a non-reifiable element type like `List<String>`, creating the corresponding array at runtime is sensitive.

The example below is **intentionally unsafe** to demonstrate the bug:

```java
import java.util.List;

class DangerousVarargs {
    static void breakTypes(List<String>... groups) {
        Object[] objects = groups;
        objects[0] = List.of(42); // Runtime can only check List.
        String text = groups[0].get(0); // ClassCastException.
        System.out.println(text);
    }

    static void demo() {
        breakTypes(List.of("A"), List.of("B"));
    }
}
```

What happens:

1. The varargs call must pass arguments as an array.
2. At runtime, the array's reifiable component type is `List`, not preserving the `List<String>` constraint.
3. `Object[] objects = groups` creates an **alias** pointing to the same array.
4. Assigning `List.of(42)` into `objects[0]` is not checked against the list's type argument.
5. Element `groups[0]` is now a `List<Integer>`, even though the array variable is declared as `List<String>[]`.
6. `groups[0].get(0)` in a `String` context throws `ClassCastException`.

This is an example of **heap pollution via a non-reifiable array**. The compiler can warn about varargs with a non-reifiable element type and at call sites creating generic arrays. Assigning through `Object[]` inside the method body might not emit a separate unchecked warning.

### 11.1. What Do Generic Varargs Warnings Mean?

```java
static void process(List<String>... groups) {
    for (List<String> group : groups) {
        System.out.println(group.size());
    }
}
```

Iterating as above can itself be safe if the method neither modifies nor exposes the varargs array; however, the compiler still warns because **the signature permits** forming a non-reifiable array at the call site.

A warning does not mean every generic varargs method corrupts types; it reminds the author to verify how the method handles the array and received data.

## 12. Using `@SafeVarargs` Properly

`@SafeVarargs` is a **responsible commitment by the author** that the method or constructor performs no unsafe operations on its non-reifiable varargs parameter.

It can suppress unchecked warnings at the varargs declaration and at related call sites. **The annotation does not make an unsafe operation safe at runtime.**

### 12.1. Example of a Truly Safe Varargs Method

```java
import java.util.ArrayList;
import java.util.List;

class Lists {
    @SafeVarargs
    static <T> List<T> concatenate(List<? extends T>... groups) {
        List<T> result = new ArrayList<>();
        for (List<? extends T> group : groups) {
            result.addAll(group);
        }
        return result;
    }
}
```

This method:

- Only **reads** elements of the `groups` array.
- Does not write an incompatible `List` into any array slot.
- Does not return or store the varargs array elsewhere, preventing external aliases from mutating the array contents.
- Copies **list elements** into a new `ArrayList<T>` under the compiler's generic checks.

Usage example:

```java
List<String> all = Lists.concatenate(
        List.of("Java", "SQL"),
        List.of("HTTP")
);
System.out.println(all); // [Java, SQL, HTTP]
```

`List<? extends T>` enables reading elements without unchecked casts. Because the method does not expose the varargs array, callers cannot alter array elements through a returned alias.

### 12.2. Do Not Use the Annotation to Hide a Dangerous Method

```java
// DO NOT annotate with @SafeVarargs: the method body is unsafe.
static void corrupt(List<String>... groups) {
    Object[] sameArray = groups;
    sameArray[0] = List.of(123);
}
```

Adding `@SafeVarargs` may silence warnings at call sites, yet data can still be corrupted. This is a **false promise**, not a fix.

### 12.3. Where Is `@SafeVarargs` Permitted?

Under current Java language rules, this annotation can only be placed on:

- `static` varargs methods.
- `final` instance varargs methods.
- `private` instance varargs methods.
- Constructors with a varargs parameter.

It cannot be used on non-varargs methods, or overridable instance methods outside those permitted cases. For varargs with reifiable element types such as `String...` or `int...`, the annotation is generally unnecessary and the compiler may warn that it is redundant.

Even when syntactically valid, the author must still prove that the method body cannot lead to unsafe varargs behavior.

## 13. Does `@SuppressWarnings("unchecked")` Fix Bugs?

**No.** `@SuppressWarnings` merely tells the compiler not to report certain warning categories within the annotated declaration's scope. It does not validate data, alter erasure, or prevent `ClassCastException`.

Dangerous example:

```java
@SuppressWarnings("unchecked")
static List<String> unsafe(Object source) {
    return (List<String>) source;
}
```

This method does not inspect elements. If `source` is a `List<Integer>`, the method can still return a reference declared as `List<String>`.

### 13.1. When Unchecked Casts Are Unavoidable

There are APIs or internal structures requiring operations the compiler cannot prove, even when the author has proof of safety (for instance, certain array creations via reflection with a controlled runtime component type).

When this is truly necessary:

1. Look for a design without unchecked casts first.
2. Identify the **invariant** that makes the cast safe.
3. Add runtime checks where possible.
4. Restrict `@SuppressWarnings("unchecked")` to the narrowest method or local variable.
5. Document the reasoning in a comment and protect it with tests, especially mistyped-data and boundary tests.

Example illustrating reflective array creation:

```java
import java.lang.reflect.Array;

static <T> T[] newTypedArray(Class<T> componentType, int size) {
    if (componentType.isPrimitive()) {
        throw new IllegalArgumentException("Require a reference component type");
    }
    @SuppressWarnings("unchecked")
    T[] result = (T[]) Array.newInstance(componentType, size);
    return result;
}
```

Explanation: `Array.newInstance(componentType, size)` creates an array whose **runtime component type is strictly `componentType`**, so the cast is backed by a verifiable invariant. This applies when `Class<T>` represents a reifiable component type; do not generalize this technique into "creating `List<String>[]` safely" by ignoring type erasure.

### 13.2. Distinguishing Suppressing `rawtypes` vs. `unchecked`

```java
@SuppressWarnings("rawtypes")
static void exampleDeclaration() {
    List raw = new ArrayList();
}
```

`rawtypes` targets using raw types; `unchecked` targets operations that are not fully type-checked. These are two distinct warning categories. Placing `@SuppressWarnings({"rawtypes", "unchecked"})` on an entire class just to get a "clean" build usually hides more problems than it solves.

**Principle:** diagnose each warning and eliminate its cause at the API boundary first; suppression is strictly a conditional last resort.

## 14. Designing APIs to Avoid Raw Types

### 14.1. Declare Type Parameters on Methods

Instead of an API returning a raw collection:

```java
// Avoid this style in new designs:
static List getItems() {
    return new ArrayList();
}
```

Use a concrete type when elements are known:

```java
static List<String> getNames() {
    return List.of("An", "Bình");
}
```

Or use a generic method when the result type truly depends on the input:

```java
static <T> List<T> singleton(T value) {
    return List.of(value);
}
```

Note that `List.of` does not accept `null` elements. If `null` must be supported by the contract, choose the corresponding data structure and factory.

### 14.2. Use Wildcards When the Type Argument Is Unknown

```java
static void printAll(Iterable<?> items) {
    for (Object item : items) {
        System.out.println(item);
    }
}
```

The method does not need to know the element type, so `Iterable<?>` expresses intent better than raw `Iterable`.

If you only need to check the size of a collection:

```java
static int sizeOf(List<?> items) {
    return items.size();
}
```

There is no reason to use raw `List`.

### 14.3. Use Generic Type Constraints When Parameters Must Be Linked

```java
static <T> void copy(
        List<? extends T> source,
        List<? super T> destination
) {
    destination.addAll(source);
}
```

Here the compiler knows every element read from `source` is valid to write into `destination`, without casts or raw aliases.

The goal of generics is to **express type relationships in signatures** so the compiler checks them for us.

## 15. Integrating with Existing Raw Type APIs

Some systems must interoperate with legacy APIs or extensions lacking generic information. This is where raw types remain meaningful for compatibility.

Suppose we receive a list from an API that does not declare type arguments:

```java
// Illustrating an external source returning a raw type:
// List result = legacyClient.loadItems();
```

**Do not** pass the raw result straight through the application as `List<String>` using an unchecked cast. Instead, place a **type-checking adapter at the boundary**:

```java
static List<String> toStrings(List<?> input) {
    List<String> result = new ArrayList<>();

    for (Object element : input) {
        if (!(element instanceof String text)) {
            throw new IllegalArgumentException(
                    "Unexpected element: " + element
            );
        }
        result.add(text);
    }

    return List.copyOf(result);
}
```

This method only accepts non-null elements that are actually `String`, copies them into a new list, and returns a structurally unmodifiable list. If `input` contains a wrong type or null, the method rejects it right at the boundary.

This `toStrings` implementation needs no unchecked cast because the `instanceof String text` pattern verifies each element at runtime.

### 15.1. Why Copy?

If you return an alias to a mutable raw list, other code could still insert mistyped elements **after** the adapter's check. Copying the data creates a clear defensive boundary and prevents structural mutations to the original collection from corrupting the returned collection.

However, **copying the list does not make the elements inside immutable**. If elements are mutable objects, their internal state can still change; the contract must specify whether deep copying or element immutability is required.

### 15.2. Where Is `Collections.checkedList` Useful?

`Collections.checkedList(list, String.class)` returns a view that performs runtime type checks on writes going through that view:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> backing = new ArrayList<>();
List<String> guarded = Collections.checkedList(backing, String.class);

guarded.add("Java");
```

This view is helpful when sharing a collection with code that might access it via a raw reference. However, it **does not provide absolute protection** if other code holds an alias to `backing` and modifies the underlying list directly, bypassing the view.

Nor does a `checkedList` retroactively turn a list that already holds mistyped elements into a valid one by checking all existing items; input data must still be validated separately if prior heap pollution is a risk.

## 16. Complete Example: Safe Code Without Unchecked Casts

Save the following as `GenericsSafetyDemo.java`. It combines runtime boundary validation and `@SafeVarargs` on a method that strictly reads its varargs array.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class GenericsSafetyDemo {

    public static <T> List<T> checkedCopy(
            Iterable<?> source,
            Class<T> elementType
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(elementType, "elementType");

        List<T> result = new ArrayList<>();

        for (Object element : source) {
            result.add(Objects.requireNonNull(
                    elementType.cast(element),
                    "element"
            ));
        }

        return result;
    }

    @SafeVarargs
    public static <T> List<T> concatenate(
            List<? extends T>... groups
    ) {
        List<T> result = new ArrayList<>();

        for (List<? extends T> group : groups) {
            result.addAll(Objects.requireNonNull(group, "group"));
        }

        return result;
    }

    public static void main(String[] args) {
        List<?> inbound = List.of("An", "Bình");
        List<String> names = checkedCopy(inbound, String.class);

        List<String> combined = concatenate(
                names,
                List.of("Chi")
        );

        System.out.println(combined);

        try {
            checkedCopy(List.of("An", 42), String.class);
        } catch (ClassCastException exception) {
            System.out.println("Invalid element type");
        }
    }
}
```

Compile and run:

```bash
javac -Xlint:unchecked -Xlint:rawtypes GenericsSafetyDemo.java
java GenericsSafetyDemo
```

Expected output:

```text
[An, Bình, Chi]
Invalid element type
```

### 16.1. Why Doesn't This Program Need Raw Types?

- `Iterable<?>` accepts data with unknown element types, while only permitting reads as `Object`.
- `Class<T>.cast` checks types at the point of conversion to a `List<T>`.
- `concatenate` uses the `? extends T` wildcard to read from multiple compatibly typed lists.
- The varargs array is never overwritten and never returned or retained as an alias.
- `@SafeVarargs` is a justified commitment about the method's behavior, not a way to hide bugs.
- Conversion steps surface type errors at the input boundary, making root causes quicker to identify.

### 16.2. Why Is the Returned List Mutable?

The `checkedCopy` and `concatenate` methods return a new `ArrayList`. They do not promise immutability; who is allowed to modify the returned list is an API design consideration.

If you want to return a structurally unmodifiable `List`, you can use `List.copyOf(result)` **once elements are guaranteed non-null**; `List.copyOf` rejects null. With mutable element objects, an unmodifiable list still does not guarantee deep immutability.

## 17. Intentionally Unsafe Example: Warning Far from Failure

For contrast, the following program compiles but is **not code to use in production systems**:

```java
import java.util.ArrayList;
import java.util.List;

public class RawTypeFailureDemo {

    public static void main(String[] args) {
        List<String> names = new ArrayList<>();

        List raw = names;
        raw.add(42); // Unchecked call warning.

        try {
            String name = names.get(0);
            System.out.println(name);
        } catch (ClassCastException exception) {
            System.out.println("Detected invalid element at read time");
        }
    }
}
```

Expected output:

```text
Detected invalid element at read time
```

The line breaking the contract is `raw.add(42)`; the line detecting the error is `names.get(0)`. They can reside in completely different classes and application layers. Therefore, when troubleshooting a `ClassCastException` involving generic collections, always look for:

- Assignments from raw types to parameterized types.
- Casts to generic collections without element validation.
- Element writes through raw aliases.
- Creation or sharing of varargs arrays with non-reifiable element types.
- Warning suppressions lacking clear safety invariants.

## 18. Workflow for Handling Warnings During Code Review

When encountering `unchecked` or `rawtypes` in a build, follow this sequence:

1. **Enable specific diagnostics:** `javac -Xlint:unchecked -Xlint:rawtypes`, or configure your build tool accordingly.
2. **Locate the exact expression:** identify the raw declaration, method call, assignment, or cast generating the warning.
3. **Identify the lost contract:** what type should the elements be, who can modify the collection, and who produces the data?
4. **Fix signatures first:** add appropriate type parameters, wildcards, or type bounds.
5. **For external data:** validate element types at the boundary and copy if needed to prevent aliasing.
6. **For varargs:** evaluate whether the varargs array is written to or exposed; only use `@SafeVarargs` if the method is truly safe.
7. **If suppression is unavoidable:** document the safety proof and minimize the annotation's scope.
8. **Test failure paths:** test mistyped data, null, mutated collections, and edge cases.
9. **Evaluate compatibility:** changing an API from raw to generic can affect source compatibility and client warnings; plan migration when a library has multiple consumers.

### 18.1. Fix Warnings at Their Origin, Not Where the Error Surfaces

Suppose service A creates `List<String>`, adapter B converts it to raw, and service C reads elements. `ClassCastException` may blow up in service C, yet the lasting fix usually belongs in **adapter B** or in the API contract at the A–B–C boundary.

Catching `ClassCastException` at every read site and skipping bad elements can conceal corrupted data and make the system harder to diagnose.

### 18.2. Do Not Equate Warning Suppression with Migration

When forced to stay compatible with an unmodifiable raw API, isolate the exposure inside a small adapter:

```text
External raw API
       |
       v
Adapter: read as List<?>, validate each element
       |
       v
New List<String> with clear invariants
       |
       v
Internal services use generics safely
```

Letting raw types spread throughout the application means losing the primary benefits of generics across multiple layers.

## 19. Common Misconceptions

| Misconception | Reality |
|---|---|
| Raw `List` and `List<Object>` are the same | Raw omits type arguments; `List<Object>` is still a parameterized type |
| `List<?>` is the same as raw `List` | `List<?>` still enforces type checking and disallows arbitrary element additions |
| Having a warning guarantees heap pollution | A warning only reports an operation whose safety cannot be proven; invalid data might not exist |
| Having no warnings guarantees no heap pollution | Warnings may be suppressed, code compiled separately, or array aliases may hide risks |
| An unchecked cast checks every element | Runtime typically checks only the raw collection type |
| Heap pollution always throws an exception immediately | It may fail only later when data is read or used as a specific type |
| Every `ClassCastException` is heap pollution | Ordinary invalid casts can also throw `ClassCastException` |
| `new List<String>[5]` is valid | Generic array creation with a non-reifiable component type is forbidden |
| `List<?>[]` is also forbidden | Unbounded wildcard types are reifiable; arrays of them can be valid |
| `@SafeVarargs` makes the runtime check types automatically | The annotation is solely an author commitment and affects warnings |
| `@SuppressWarnings("unchecked")` fixes type bugs | It only hides warnings |
| `instanceof List<String>` can be used | Type arguments are non-reifiable; use `List<?>` and check elements |
| Simply adding `<>` in `new ArrayList<>()` fixes it | A variable declared raw remains raw even if the constructor uses diamond |
| `Collections.checkedList` protects all aliases | The view only guards writes performed through the view itself |
| A raw mutable collection can be stored and cast later when needed | Raw aliases can break type constraints at any time |

## 20. Practice Exercises

### Exercise 1: Classifying Warnings

Consider the code:

```java
List<String> words = new ArrayList<>();
List raw = words;
raw.add(10);
List<String> copy = raw;
```

Identify which statements can generate `rawtypes`, `unchecked call`, and `unchecked conversion` warnings when `-Xlint` options are enabled. Point out when heap pollution occurs and where `ClassCastException` can happen.

### Exercise 2: Converting a Raw Type to a Wildcard

Rewrite this method so it does not use a raw type:

```java
static void showItems(List items) {
    for (Object item : items) {
        System.out.println(item);
    }
}
```

Then try passing `List<String>` and `List<Integer>`, and explain why the new method still works for both.

### Exercise 3: Writing a Type-Checking Adapter

Suppose an API returns `List<?> values`. Write a method `toIntegers(List<?> values)` that returns a new `List<Integer>`, rejecting any non-`Integer` element and any `null` element. Do not use unchecked casts or suppression.

### Exercise 4: Finding Heap Pollution in Varargs

Analyze why the following code is dangerous:

```java
static void dangerous(List<String>... parts) {
    Object[] array = parts;
    array[0] = List.of(99);
    System.out.println(parts[0].get(0).length());
}
```

Fix the method so it only reads and copies data. Evaluate whether `@SafeVarargs` is appropriate after the fix.

### Exercise 5: Explaining `@SafeVarargs`

For each declaration below, determine whether `@SafeVarargs` is permitted and whether it is worthwhile:

```java
static <T> void a(T... items) { }

final <T> void b(T... items) { }

private <T> void c(T... items) { }

public <T> void d(T... items) { }

static void e(String... items) { }
```

Note that syntactic validity of **annotation placement** differs from whether **the method body is genuinely safe**.

### Exercise 6: Observing When Failure Occurs

Write a program that creates a `List<String>`, uses a raw alias to add an `Integer`, and then:

1. Prints `list.size()`.
2. Iterates the list via `List<?>`, printing each element as `Object`.
3. Reads the `Integer` element through the variable declared as `List<String>` into a `String` variable.

Explain why the first two steps can succeed while the final step fails.

### Exercise 7: Reviewing a Boundary Adapter

You receive a mutable collection from an external library. Propose how to construct your own `List<String>` and decide the rules:

- Should `null` be permitted?
- If an element has the wrong type, throw an error or skip it?
- Does the original order need to be preserved?
- Should data be copied immediately at the boundary?
- Should an immutable list be returned?

Explain how these decisions help preserve type contracts and prevent heap pollution from spreading into domain logic.

## 21. Summary

A **raw type** is the use of a generic type name without type arguments. Java still supports it to maintain interoperability, yet raw references forfeit many guarantees of generic type checking.

An **unchecked warning** indicates that the compiler permitted an operation whose parameterized types cannot be fully verified. Common cases include unchecked calls, conversions, casts, and varargs with non-reifiable types. `rawtypes` is a separate warning group for using raw types.

**Heap pollution** is the condition where a reference of a parameterized type does not accurately reflect the actual data type it points to. The consequence may only surface later as a `ClassCastException`. Type erasure explains why the runtime cannot check all type arguments, while generic varargs and array aliasing demonstrate risks even without direct raw casts.

When working with modern Java generics, **prefer parameterized types, wildcards, and boundary data validation**. For non-reifiable varargs, apply `@SafeVarargs` only when the method body is genuinely safe. Use `@SuppressWarnings("unchecked")` only in minimal scopes with clear evidence. A low-warning build is only valuable when type contracts are also preserved.

## References

- [Java Language Specification, Java SE 26 — §4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se26/html/jls-4.html#jls-4.6)
- [Java Language Specification, Java SE 26 — §4.7 Reifiable Types](https://docs.oracle.com/javase/specs/jls/se26/html/jls-4.html#jls-4.7)
- [Java Language Specification, Java SE 26 — §4.8 Raw Types](https://docs.oracle.com/javase/specs/jls/se26/html/jls-4.html#jls-4.8)
- [Java Language Specification, Java SE 26 — §4.12.2 Variables of Reference Type / Heap Pollution](https://docs.oracle.com/javase/specs/jls/se26/html/jls-4.html#jls-4.12.2)
- [Java Language Specification, Java SE 26 — §5.1.9 Unchecked Conversion](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-5.html#jls-5.1.9)
- [Java Language Specification, Java SE 26 — §9.6.4.7 @SafeVarargs](https://docs.oracle.com/javase/specs/jls/se26/html/jls-9.html#jls-9.6.4.7)
- [Java SE 26 API — @SafeVarargs](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/SafeVarargs.html)
