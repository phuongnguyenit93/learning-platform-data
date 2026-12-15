# Designing Generic APIs and Controlling Varargs with SafeVarargs

In Java 27, **generics** allow classes, interfaces, and methods to express data type relationships directly in API signatures. The goal is not merely reducing casts: a well-designed generic API helps the compiler prevent bugs, enables reusing logic across multiple types, and accurately describes what callers are allowed to read or write.

When combining generics with **varargs** (variable-arity parameters), an important boundary appears: generics are generally checked at compile time and undergo **type erasure**, whereas varargs are implemented via **arrays**, which enforce element type checks at runtime. This mismatch can lead to **heap pollution** and **unchecked** warnings.

The **@SafeVarargs** annotation is used when a developer can guarantee that a varargs method or constructor **performs no unsafe operations** on its varargs arguments. It is a commitment to type safety, not a tool that automatically fixes dangerous code.

This article focuses on mechanisms and APIs still actively used in Java 27; the examples can be used in modern Java code without obsolete APIs.

## 1. What Is a Generic API?

A generic API uses a **type parameter** instead of fixing a concrete data type. For example, a box holding a single value can carry type **T**:

~~~java
public final class Box<T> {
    private final T value;

    public Box(T value) {
        this.value = value;
    }

    public T value() {
        return value;
    }
}
~~~

Users declare the concrete type at the use site:

~~~java
Box<String> title = new Box<>("Java 27");
Box<Integer> count = new Box<>(27);

String name = title.value();
int number = count.value();
~~~

Here:

- **Box<T>** is a generic class, and **T** is a type parameter.
- **Box<String>** and **Box<Integer>** are parameterized types.
- The **<>** symbol when instantiating objects is the *diamond operator*, allowing the compiler to infer type arguments.
- The **value()** method returns the exact specified type, requiring no manual cast on the user's side.

Compared to an API using **Object** for all data, a generic API expresses constraints at compile time:

~~~java
Box<String> box = new Box<>("text");

// Integer value = box.value(); // Compile error: String is not Integer.
~~~

Generics do **not** make object types fully available at runtime. Java still uses type erasure for most type parameter information; its consequences are presented later.

## 2. Prefer Generic Methods When Type Relationships Belong to a Single Operation

Not every generic operation needs a generic class. If a type parameter relates only to a single method, declaring a generic method keeps the API small and precise.

~~~java
public final class Pairs {
    private Pairs() {}

    public static <T> boolean sameReference(T first, T second) {
        return first == second;
    }
}
~~~

The **<T>** sits **before the return type** and declares the method's type parameter. However, the **sameReference()** method compares reference identity, not content equality. For comparing the values of two objects, use **Objects.equals()**:

~~~java
import java.util.Objects;

public final class Equality {
    private Equality() {}

    public static <T> boolean sameValue(T first, T second) {
        return Objects.equals(first, second);
    }
}
~~~

In this example, the **T** type parameter adds little necessary constraint because **Objects.equals(Object, Object)** already handles the task directly. This is an important design lesson: **do not introduce generics solely to have generic syntax**.

Conversely, when input and output types must be linked together, a type parameter provides clear value:

~~~java
import java.util.Objects;
import java.util.function.UnaryOperator;

public final class Transforms {
    private Transforms() {}

    public static <T> T applyTwice(T value, UnaryOperator<T> operator) {
        Objects.requireNonNull(operator, "operator");
        return operator.apply(operator.apply(value));
    }
}
~~~

Example:

~~~java
String result = Transforms.applyTwice("a", text -> text + "!");

System.out.println(result); // a!!
~~~

The signature **<T> T applyTwice(T, UnaryOperator<T>)** guarantees that the input, operator, and result have compatible types. That is a genuine constraint delivered by a generic API.

## 3. Type Invariance of Generics

A common confusion: if **Dog extends Animal**, is **List<Dog>** a subtype of **List<Animal>**?

The answer is **no**. Generic types in Java are generally **invariant** in their type arguments.

~~~java
class Animal {}
class Dog extends Animal {}

List<Dog> dogs = new java.util.ArrayList<>();

// List<Animal> animals = dogs; // Invalid.
~~~

If this assignment were permitted, external code could add an **Animal** that is not a **Dog** into a list intended strictly for **Dog**:

~~~java
// Suppose it were allowed—this would be a type-safety hole:
// List<Animal> animals = dogs;
// animals.add(new Animal());
// Dog firstDog = dogs.get(0);
~~~

Generics prevent such errors right at compile time.

### Wildcards for Reading Capability

If an API only needs to **read** objects as **Animal**, it can accept lists of subtypes:

~~~java
import java.util.List;

static void printAnimals(List<? extends Animal> animals) {
    for (Animal animal : animals) {
        System.out.println(animal.getClass().getSimpleName());
    }
}
~~~

The method accepts **List<Animal>**, **List<Dog>**, and lists of other subclasses. However, you cannot arbitrarily add an **Animal** to **List<? extends Animal>** because the actual list may contain only **Dog**.

### Wildcards for Writing Capability

If an API needs to **write** **Dog** objects, use a lower-bounded wildcard:

~~~java
import java.util.Collection;

static void addDog(Collection<? super Dog> destination) {
    destination.add(new Dog());
}
~~~

**Collection<? super Dog>** can be **Collection<Dog>**, **Collection<Animal>**, or **Collection<Object>**. Code can add **Dog**, yet when reading an element back, the only guaranteed minimum type is **Object**.

### PECS: Producer Extends, Consumer Super

The **PECS** principle summarizes the intent:

- **Producer extends:** if a data source only needs to allow reading values of type **T**, use **? extends T**.
- **Consumer super:** if a data destination needs to accept values of type **T**, use **? super T**.

Example of an element-transfer method:

~~~java
import java.util.Collection;

static <T> void appendAll(
        Collection<? super T> destination,
        Iterable<? extends T> source) {
    for (T element : source) {
        destination.add(element);
    }
}
~~~

Usage:

~~~java
List<Dog> dogs = List.of(new Dog(), new Dog());
List<Animal> animals = new java.util.ArrayList<>();

appendAll(animals, dogs);

System.out.println(animals.size()); // 2
~~~

The **appendAll()** contract widens the set of passable data while preserving type safety. No casts or raw types are needed.

## 4. Choosing a Wildcard or a Type Parameter?

A **wildcard** expresses a flexible type relationship in a single position. A **type parameter** is typically useful when multiple positions in the same signature must be linked.

For example, a method that only reads a collection:

~~~java
static void displayAll(Iterable<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
~~~

There is no need to write **<T> void displayAll(Iterable<T>)** just to use T once if there is no additional contract reason.

Conversely, a generic method can connect the types of source, destination, and result:

~~~java
import java.util.Collection;
import java.util.List;

static <T> List<T> copyIntoList(Collection<? extends T> source) {
    return List.copyOf(source);
}
~~~

Here, **T** describes the element type of the returned list, while **? extends T** allows accepting collections containing compatible subtypes. **List.copyOf()** returns an unmodifiable list that disallows null elements.

### Bounded Type Parameter

When logic requires a specific capability from objects, declare a type bound:

~~~java
static <T extends Comparable<? super T>> T larger(T left, T right) {
    return left.compareTo(right) >= 0 ? left : right;
}
~~~

The bound **T extends Comparable<? super T>** requires **T** to be comparable with values of type T. Using **? super T** inside the bound helps accept types that implement **Comparable** for an appropriate superclass.

~~~java
String greater = larger("apple", "banana");

System.out.println(greater); // banana
~~~

If using a caller-supplied **Comparator<? super T>**, the API can also control comparison criteria without requiring every type to implement **Comparable**.

## 5. Designing Readable Signatures and Type Inference

A good generic API lets callers invoke it naturally without writing explicit type witnesses or complex casts.

Example:

~~~java
static <T> List<T> singleton(T element) {
    return List.of(element);
}

List<String> words = singleton("Java");
List<Integer> numbers = singleton(27);
~~~

The compiler infers T from arguments, target types, and call context.

### Avoid Raw Types

Raw types drop type argument information and forfeit part of the compiler's checking ability:

~~~java
import java.util.ArrayList;
import java.util.List;

List raw = new ArrayList<String>();

raw.add(42); // Operations via a raw type produce an unchecked warning.
~~~

Do not use raw types just to avoid generic compatibility errors. If you truly do not know the element type and only need to read, **List<?>** is usually more appropriate:

~~~java
List<?> unknown = List.of("A", "B");

Object first = unknown.get(0);
// unknown.add("C"); // Cannot add arbitrary values.
~~~

**List<?>** represents a list of an unknown element type while retaining a level of type safety; it is not an alias for **List<Object>**.

### Do Not Force Callers to Pass Concrete Collections

If only iterating over data, an **Iterable<? extends T>** signature may be better than **ArrayList<T>**. If indexed access or preserving order is needed, **List<? extends T>** may be required.

Design should reflect **the capabilities genuinely needed**, not current implementation details.

## 6. Why Do Generics and Arrays Have Different Rules?

Java arrays have a runtime component type and allow subtyping according to reference element types. This mechanism has runtime checking:

~~~java
Object[] objects = new String[1];

// objects[0] = Integer.valueOf(42);
// If executed, the operation above throws ArrayStoreException.
~~~

The **objects** variable is declared with type **Object[]**, yet the actual array has type **String[]**. The JVM checks element types on writes to prevent an **Integer** from being placed into a String array.

Meanwhile, generic types such as **List<String>** and **List<Integer>** do not have separate runtime arrays for each type argument. After type erasure, type argument information is no longer available in a way that lets the JVM directly check elements as with **String[]**.

Consequently, Java does not permit directly creating arrays with non-reifiable generic component types:

~~~java
// List<String>[] groups = new List<String>[3];
// Compile error: generic array creation.
~~~

If you need a collection of lists, you can usually use a **List<List<String>>** instead of a generic array:

~~~java
List<List<String>> groups = new java.util.ArrayList<>();

groups.add(List.of("A", "B"));
groups.add(List.of("C"));
~~~

This is a simpler representation when there is no special requirement to use arrays.

## 7. Reifiable and Non-Reifiable Types

A **reifiable** type is a type with sufficient information for the JVM to represent and check at runtime under Java's rules.

Common examples:

- **String** and **String[]** are reifiable types.
- **int** and **int[]** are reifiable types.
- **List<?>** is a reifiable parameterized type because all of its type arguments are unbounded wildcards.
- **List<String>**, **List<Integer>**, and type variables **T** are generally **non-reifiable**.

The type argument of **List<String>** is not stored as a separate runtime type that the JVM can inspect via **instanceof List<String>**.

~~~java
Object value = List.of("A");

if (value instanceof List<?>) {
    System.out.println("It is a list");
}

// if (value instanceof List<String>) { ... }
// Invalid: cannot directly check List<String> at runtime.
~~~

The boundary between reifiable and non-reifiable types is the main reason **generic varargs** require careful attention.

## 8. Varargs Is Effectively an Array Parameter

The varargs syntax in declarations uses **...**:

~~~java
static int sum(int... numbers) {
    int total = 0;

    for (int number : numbers) {
        total += number;
    }

    return total;
}
~~~

Callers can pass a variable number of arguments:

~~~java
System.out.println(sum());         // 0
System.out.println(sum(1, 2, 3));  // 6

int[] values = {4, 5};
System.out.println(sum(values));   // 9
~~~

In implementation and signature, **int... numbers** is handled as **int[] numbers**. At a varargs call with individual arguments, the compiler packs them into an array; if a compatible array already exists, the caller can pass that array directly.

An important syntax rule: a method may have **at most one varargs parameter**, and it must be **the last parameter in the parameter list**.

~~~java
static void record(String category, String... entries) {
    System.out.println(category + ": " + entries.length);
}
~~~

Varargs such as **String...** and **int...** generally do not have the specific type-safety issues of generic varargs because their component types are reifiable.

## 9. Generic Varargs and Compiler Warnings

Combining varargs with parameterized types:

~~~java
import java.util.List;

static void printGroups(List<String>... groups) {
    for (List<String> group : groups) {
        System.out.println(group);
    }
}
~~~

The apparent type of **groups** is **List<String>[]**, while the generic element type **List<String>** is non-reifiable. The JVM cannot directly verify whether every list inside the array is truly a **List<String>**.

Therefore, the compiler may warn:

- **Possible heap pollution from parameterized vararg type ...** at the method declaration site.
- **Unchecked generic array creation for varargs parameter ...** at the call site.

Exact messages depend on the compiler and warning configuration. A warning does not assert that every call is currently failing; it indicates that type safety is not automatically guaranteed for all implementations.

Example:

~~~java
printGroups(List.of("red", "blue"), List.of("green"));
~~~

Iterating and printing elements can itself be safe. The issue is that **the method receives a varargs array whose elements' full generic types cannot be validated at runtime**, and the method body could potentially do something dangerous with it.

## 10. What Is Heap Pollution?

**Heap pollution** occurs when a variable or storage structure of a parameterized type holds a value inconsistent with the type trusted by the source code.

The following example deliberately illustrates an **unsafe** operation and must not be used as a pattern for implementing APIs:

~~~java
import java.util.List;

class UnsafeVarargsDemo {
    static void corrupt(List<String>... groups) {
        Object[] array = groups;

        // Replace a List<String> with a List<Integer>.
        // The runtime only knows this is a List[] array.
        array[0] = List.of(42);

        // Compiled under the promise that groups[0] is List<String>.
        String text = groups[0].get(0);
        System.out.println(text);
    }

    public static void main(String[] args) {
        corrupt(List.of("safe"));
    }
}
~~~

Sequence of events:

1. The varargs call allocates an array to hold **List** objects.
2. The assignment **Object[] array = groups** exposes the same array through a broader reference.
3. **array[0] = List.of(42)** places a **List<Integer>** into a slot where the method's code expects **List<String>**.
4. When running **String text = groups[0].get(0)**, code needs to convert the element value to String but receives an **Integer**, leading to **ClassCastException**.

Notable point: the array element assignment in step 3 passes runtime type checking because the array checks for **List**, not the inner generic argument **String**.

The example intentionally creates **heap pollution** to demonstrate the hazard. Never add **@SafeVarargs** to **corrupt()** to silence warnings: the annotation would make a false promise about safety.

## 11. What Does `@SafeVarargs` Mean?

**java.lang.SafeVarargs** is an annotation for constructors or methods with varargs parameters. By applying the annotation, the API author declares that the implementation performs no unsafe operations on the varargs parameter and may be used without emitting the corresponding unchecked warnings at call sites under the applicable rules.

Example with a method that only reads lists:

~~~java
import java.util.List;

class Reports {
    @SafeVarargs
    static void printAll(List<String>... groups) {
        for (List<String> group : groups) {
            for (String entry : group) {
                System.out.println(entry);
            }
        }
    }
}
~~~

In the example, the method only iterates over the array and lists, writes no mistyped values into the array, and neither stores nor returns the varargs array for external code to mutate. Provided arguments respect the type contract, this implementation is an appropriate use of **@SafeVarargs**.

### The Annotation Does Not Create Runtime Type Checks

**@SafeVarargs**:

- Does not turn a **List<String>[]** into an array with full runtime generic type checking.
- Does not cause Java to abandon type erasure.
- Does not copy the array automatically.
- Does not stop a method body from intentionally writing mistyped elements.
- Does not replace designing a safe API.

Dangerous code **does not become safe** simply by being marked **@SafeVarargs**. The compiler may emit additional warnings if it detects suspicious operations in the method body (for instance, with appropriate lint options), yet cannot prove complete safety for every implementation.

### When Is the Annotation Needed?

For varargs of **reifiable** types like **String...** or **int...**, there are generally no specific unchecked generic-array warnings to address. **@SafeVarargs** is most valuable when working with varargs having **non-reifiable** components, such as **T...** or **List<String>...**.

## 12. Where Can `@SafeVarargs` Be Placed?

Java restricts where **@SafeVarargs** can be used because an overridable method could not uphold safety promises for unknown subclass implementations.

In modern Java, **@SafeVarargs** can be attached to:

| Location | Permitted? | Reason |
|---|---|---|
| **static** varargs method | Yes | Static methods are not overridden by instance polymorphism |
| **final** instance varargs method | Yes | Subclasses cannot override the method |
| **private** instance varargs method | Yes | Private methods are not overridden; supported since Java 9 |
| Constructor with varargs | Yes | Constructors are not overridden |
| Overridable instance method | No | Cannot guarantee subclass implementations |
| Abstract method or overridable default interface method | No | Fails the non-overridability requirement |
| Method without a varargs parameter | No | The annotation is strictly for varargs methods/constructors |

Examples of valid forms:

~~~java
import java.util.Arrays;
import java.util.List;

final class SafeFactory<T> {
    private final List<T> items;

    @SafeVarargs
    SafeFactory(T... items) {
        this.items = List.copyOf(Arrays.asList(items));
    }

    @SafeVarargs
    static <E> List<E> snapshot(E... values) {
        return List.copyOf(Arrays.asList(values));
    }

    @SafeVarargs
    private final void inspect(T... values) {
        for (T value : values) {
            System.out.println(value);
        }
    }

    List<T> items() {
        return items;
    }
}
~~~

The constructor, static method, and private final method above are all permitted placements. **private final** is a valid combination, though **final** is not required for a private method to qualify for the annotation.

**Do not** put **@SafeVarargs** on an overridable instance method and expect the compiler to waive the restriction. If a method needs to be overridable by subclasses, redesign the API to avoid generic varargs at that boundary.

## 13. Safe Pattern: Defensive Copying Instead of Returning the Varargs Array

A generic factory taking varargs can create an immutable **snapshot** of its elements:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public final class Snapshots {
    private Snapshots() {}

    @SafeVarargs
    public static <T> List<T> immutableOf(T... elements) {
        Objects.requireNonNull(elements, "elements");
        return List.copyOf(Arrays.asList(elements));
    }
}
~~~

Usage:

~~~java
List<String> colors = Snapshots.immutableOf("red", "green", "blue");

System.out.println(colors); // [red, green, blue]
~~~

Safety analysis:

1. **elements** is received as a varargs array.
2. The method writes no elements of another type into the array.
3. **Arrays.asList(elements)** creates a list view over the array for reading elements.
4. **List.copyOf(...)** creates an unmodifiable list preserving element order and disallowing null.
5. The method returns only the resulting list, **not** the view created by **Arrays.asList()** or the **elements** array itself.

Thus, the varargs array does not leak out through the method's return value. If the caller passes an existing array, subsequent modifications to that array do not change the returned snapshot. However, creating a snapshot only copies **element references**, not deep copies of mutable objects.

### Difference from `Arrays.asList()`

~~~java
String[] source = {"A", "B"};

List<String> view = Arrays.asList(source);

source[0] = "Changed";

System.out.println(view.get(0)); // Changed
~~~

**Arrays.asList()** creates a fixed-size list **backed by** the array. It does not provide an independent defensive copy from the input array. Do not return this view directly if the API must ensure callers cannot observe changes to an internal array.

**List.copyOf()** creates an unmodifiable list under the Java Collections contract; in this **Arrays.asList(source)** scenario, the result no longer depends on subsequent element changes to **source**.

## 14. Safe Pattern: Merging Lists with Generic Varargs

A practical case: merging multiple lists of subtypes into a single result list with a common type.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class MergeLists {
    private MergeLists() {}

    @SafeVarargs
    public static <T> List<T> flatten(List<? extends T>... groups) {
        Objects.requireNonNull(groups, "groups");

        List<T> result = new ArrayList<>();

        for (List<? extends T> group : groups) {
            result.addAll(Objects.requireNonNull(group, "group"));
        }

        return List.copyOf(result);
    }
}
~~~

Example:

~~~java
List<Integer> integers = List.of(1, 2);
List<Double> decimals = List.of(3.5, 4.5);

List<Number> all = MergeLists.flatten(integers, decimals);

System.out.println(all); // [1, 2, 3.5, 4.5]
~~~

Meaning of the signature:

- **<T>** is the common element type of the result.
- **List<? extends T>...** allows source lists to contain compatible subtypes of T.
- Iterating over **groups** is read-only; the method does not write into the varargs array.
- Does not retain **groups**, return the array, or pass the array to external code that could mutate it.
- The result uses **List.copyOf()**, so it cannot be modified through the returned list API.

This is a fitting example for **@SafeVarargs**, while also applying PECS to a real API.

### The Null Case

**List.copyOf()** does not accept null elements. Consequently, **flatten()** above rejects nulls inside source lists when building the result; the example also rejects a null varargs array and any null source list element.

If the business domain genuinely permits null elements, design and document an appropriate contract rather than using **List.copyOf()** and assuming nulls are preserved.

## 15. Things to Avoid with Generic Varargs

### Do Not Return the Varargs Array Directly

Example to avoid:

~~~java
static <T> T[] exposed(T... values) {
    return values;
}
~~~

The method returns the exact array it received. If this array can be observed and mutated through another reference, the API risks uncontrolled mutations or type-unsafe interactions.

When a result array is needed, the contract must specify the array type and copying clearly. A modern design is accepting an **IntFunction<T[]>** so the caller supplies an appropriate array factory:

~~~java
import java.util.List;
import java.util.function.IntFunction;

static <T> T[] copyToArray(
        List<? extends T> source,
        IntFunction<T[]> arrayFactory) {
    return source.toArray(arrayFactory.apply(source.size()));
}
~~~

Example:

~~~java
String[] names = copyToArray(
        List.of("Lan", "Minh"),
        String[]::new);
~~~

Here, the caller supplies how to create **String[]**. There is no need to create a **T[]** array via syntax Java forbids.

### Do Not Write Incompatible Generic Elements into the Array

Code like this is dangerous:

~~~java
static void overwrite(List<String>... groups) {
    Object[] rawArrayView = groups;
    rawArrayView[0] = List.of(123);
}
~~~

Avoid casting or widening an array reference so that mistyped values can be written. That directly breaks the promise of a generic API.

### Do Not Store the Varargs Array Elsewhere

Example to avoid:

~~~java
class Holder {
    private static Object[] lastValues;

    static <T> void remember(T... values) {
        lastValues = values;
    }
}
~~~

A varargs array stored in shared state can be read or modified outside the original call context. The harm depends on how the array is later used, but this is not a reliable pattern for committing to **@SafeVarargs**.

If long-term storage is needed, copy into a data structure with a clear contract instead of retaining the array supplied by the caller or compiler.

### Avoid Passing the Array to Untrusted Helpers

Even if the current method does not directly write elements, passing the varargs array to a helper that could mutate or expose it also invalidates the **@SafeVarargs** promise.

Do not judge safety merely by searching for an assignment statement in the body. Trace the entire path of the array: **who receives the reference, who can mutate it, and whether the array escapes the call scope**.

## 16. When to Choose Collection Instead of Varargs?

Varargs are helpful when callers frequently pass a small number of elements inline at the call site:

~~~java
List<String> tags = Snapshots.immutableOf("java", "generics", "api");
~~~

Yet varargs are not always the best API. If source data already exists as a **Collection<T>**, forcing callers to convert it into an array makes the API awkward and introduces extra type issues.

Example:

~~~java
import java.util.Collection;
import java.util.List;

static <T> List<T> snapshot(Collection<? extends T> source) {
    return List.copyOf(source);
}
~~~

Callers can pass an existing collection directly:

~~~java
List<String> existing = List.of("A", "B");
List<String> copied = snapshot(existing);
~~~

Depending on needs, you can provide one overload for **Collection** and one safe varargs overload. However, weigh overload ambiguity and public API surface size; do not create many overloads just because you can.

| Situation | Design Direction to Consider |
|---|---|
| Calling with a few explicit elements | Varargs can be readable |
| Data is already in a List/Collection | Accept Collection or Iterable directly |
| Want to preserve element type and read from source | **Collection<? extends T>** or **Iterable<? extends T>** |
| Want to add elements of type T to destination | **Collection<? super T>** |
| Want to create an unmodifiable snapshot | **List.copyOf()**, with an explicit null policy |
| Want an array with the right runtime type | Accept an array factory or appropriate **Class<T>**; do not write **new T[]** |
| Varargs holds non-reifiable types | Check for heap pollution and use **@SafeVarargs** only when truly safe |

## 17. `@SuppressWarnings` Does Not Replace `@SafeVarargs`

**@SuppressWarnings("unchecked")** tells the compiler not to display a category of warnings within its applied scope. It does not speak specifically to a varargs method's safety contract for callers.

**@SafeVarargs** is designed for eligible varargs constructors/methods that are **genuinely safe**, to avoid warnings arising from non-reifiable varargs at declarations and call sites according to Java's rules.

Do not apply **@SuppressWarnings("unchecked")** to an entire class or file just to clean up compiler output. If an unchecked cast cannot be avoided inside a generic API's internals:

1. Choose a design that needs no cast first.
2. If still required, limit suppression to the smallest reasonable scope.
3. Clearly explain why the cast is safe based on a specific invariant.
4. Write tests covering the actually supported data types.

Example using **Class<T>** to perform runtime type checking without unchecked casts:

~~~java
import java.util.Objects;

public final class TypedValues {
    private TypedValues() {}

    public static <T> T requireType(Object value, Class<T> type) {
        return Objects.requireNonNull(type, "type").cast(value);
    }
}
~~~

Usage:

~~~java
String text = TypedValues.requireType("hello", String.class);
Integer number = TypedValues.requireType(10, Integer.class);
~~~

**Class.cast()** performs type checking against the passed token. However, **String.class** only provides type information for String; this approach does **not** solve fully checking a type like **List<String>** at runtime after erasure.

## 18. Comprehensive Example: Building a Safe Generic API

The following example is a standalone program demonstrating:

- A generic factory accepting varargs and performing defensive copying.
- A method accepting multiple sources of different element types via bounded wildcards.
- A source/destination method following PECS.
- No leaking of the varargs array.
- **@SafeVarargs** placed properly on non-overridable static methods.
- Using collections instead of varargs when data is already in collection form.

Save to **GenericApiDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.List;
import java.util.Objects;

public final class GenericApiDemo {
    private GenericApiDemo() {}

    @SafeVarargs
    public static <T> List<T> snapshot(T... values) {
        Objects.requireNonNull(values, "values");
        return List.copyOf(Arrays.asList(values));
    }

    @SafeVarargs
    public static <T> List<T> merge(List<? extends T>... groups) {
        Objects.requireNonNull(groups, "groups");

        List<T> result = new ArrayList<>();

        for (List<? extends T> group : groups) {
            result.addAll(Objects.requireNonNull(group, "group"));
        }

        return List.copyOf(result);
    }

    public static <T> void appendAll(
            Collection<? super T> destination,
            Iterable<? extends T> source) {
        Objects.requireNonNull(destination, "destination");
        Objects.requireNonNull(source, "source");

        for (T item : source) {
            destination.add(item);
        }
    }

    public static void main(String[] args) {
        // 1. Generic factory, varargs of type T.
        List<String> names = snapshot("Lan", "Minh", "An");
        System.out.println(names);

        // 2. Original data is an array: result is an independent snapshot.
        String[] input = {"first", "second"};
        List<String> snapshot = snapshot(input);
        input[0] = "changed";

        System.out.println(snapshot.get(0));

        // 3. Merge lists of subtypes of Number.
        List<Number> numbers = merge(
                List.of(1, 2),
                List.of(3.5, 4.5));

        System.out.println(numbers);

        // 4. Use PECS to add Dog to Collection<Animal>.
        class Animal {}
        class Dog extends Animal {}

        List<Dog> dogs = List.of(new Dog(), new Dog());
        List<Animal> animals = new ArrayList<>();

        appendAll(animals, dogs);
        System.out.println(animals.size());

        // 5. Snapshot result does not allow modification.
        try {
            names.add("New");
        } catch (UnsupportedOperationException exception) {
            System.out.println("immutable list");
        }
    }
}
~~~

Output:

~~~text
[Lan, Minh, An]
first
[1, 2, 3.5, 4.5]
2
immutable list
~~~

Explanation:

1. **snapshot(T... values)** accepts a parameter array and uses **List.copyOf()** to produce an unmodifiable list decoupled from element changes in the source array.
2. **merge(List<? extends T>... groups)** reads source lists and returns a result with common type **T**; it neither mutates nor exposes the varargs array.
3. **appendAll(Collection<? super T>, Iterable<? extends T>)** uses wildcards in their proper roles to accept subtype sources and supertype destinations.
4. **@SafeVarargs** is valid because both varargs methods are **static**, and the implementations neither cause heap pollution nor leak the array.
5. **List.copyOf()** rejects null elements, so these sample factories commit to not supporting null elements. Do not add a rule allowing null without updating how the result is constructed.
6. **UnsupportedOperationException** in the example merely illustrates that the returned list does not support **add()**; API design does not rely on catching exceptions to modify lists.

The example does not run performance benchmarks or memory measurements. When optimization is needed, measure actual behavior rather than assuming varargs or collections are always faster in every case.

## 19. Common Errors and Warnings

| Symptom | Cause | Solution |
|---|---|---|
| **unchecked generic array creation** warning | Calling varargs with a non-reifiable component | Determine whether the method is safe; apply **@SafeVarargs** appropriately or switch to Collection |
| **Possible heap pollution** warning | Generic varargs declaration where the compiler cannot guarantee safety | Audit the varargs array, avoid mistyped writes, and do not let the array escape |
| Late **ClassCastException** | A mistyped value entered a generic structure via unchecked operations | Find the source of heap pollution; do not patch only with casts |
| **ArrayStoreException** | Writing an element incompatible with the runtime array type | Respect the array's component type; avoid unsafe array covariance |
| Cannot write **new T[]** | Type parameter is non-reifiable at runtime | Use a collection, or accept an array factory |
| **List<Dog>** cannot be assigned to **List<Animal>** | Generic invariance | Use wildcards according to read/write capability |
| **@SafeVarargs** compile error | Placed on a non-varargs or overridable method | Place only on static, final, or private varargs methods or constructors |
| Still getting ClassCastException despite **@SafeVarargs** | The annotation provides no runtime protection and does not fix unsafe code | Eliminate the actual heap pollution in the implementation |
| Unmodifiable list still reflects element changes | Copying the list is only a shallow copy | Design immutable elements or perform a deep copy when required |
| Using **@SuppressWarnings("unchecked")** too broadly | Hides warnings instead of addressing root causes | Minimize suppression scope, document, and test |
| Varargs method throws on null | Varargs array or element violates the contract | Add null checks and document the API clearly |

## 20. Checklist for Designing Generic APIs and SafeVarargs

Before publishing a generic API in Java 27, ask yourself:

- Does the type parameter genuinely describe a relationship among input, output, or multiple parameters?
- If only reading data, could **? extends T** or **?** make the API more flexible?
- If adding values of type T to a destination, is **? super T** more appropriate?
- Is the method requiring a concrete collection when it is not genuinely necessary?
- Are there any raw types, unchecked casts, or wrong assumptions about generic information at runtime?
- Is a generic array genuinely needed, or is **List** safer and easier to understand?
- Is varargs a real benefit to callers, or does it just introduce a hard-to-control parameter type?
- With generic varargs, are there writes into the array, conversions to **Object[]**, storing the array in a field, or returning the array outward?
- Is the varargs array passed to a helper without knowing for sure what the helper does with it?
- If using **@SafeVarargs**, is the method/constructor a permitted placement and is the safety promise true?
- Is the returned result a view, a snapshot, or a mutable collection? Is the null policy stated clearly?
- Have calls been tested with multiple element types (including subtypes) and invalid inputs?

## Conclusion

A well-designed generic API expresses **data type relationships** using type parameters and wildcards without forcing callers to cast or use raw types. The **PECS** principle helps determine how to design read sources and write destinations; **bounded types** let APIs require the exact capabilities objects must have.

When combining generics with varargs, remember that varargs is an **array at runtime**, whereas generic arguments like **List<String>** are usually **non-reifiable**. Thus, heap pollution and unchecked warnings can arise. Only apply **@SafeVarargs** when the method or constructor is in a permitted placement **and** the implementation genuinely does not compromise type safety or unsafely expose the varargs array.

In Java 27, the reliable default choice is usually: **use the right abstraction, copy defensively when needed, keep null contracts explicit, and prioritize type safety over merely making compiler warnings disappear**.
