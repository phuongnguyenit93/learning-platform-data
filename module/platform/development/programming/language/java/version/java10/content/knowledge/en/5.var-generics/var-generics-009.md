# Distinguishing Interface Declarations from Concrete Types Inferred by `var`

## 1. Objectives

In Java, the same `ArrayList<String>` object can be held in a variable declared with the `List<String>` interface or in a variable with the concrete type `ArrayList<String>`. Java 10 added `var` to **infer a local variable's type from its initializer expression**, yet `var` does not automatically select the interface the developer intends to program against.

Both declarations below are valid on Java 17 and later, and both create an `ArrayList` object:

~~~java
// Two independent illustrative lines inside a method:
List<String> byInterface = new ArrayList<>();
var byConcrete = new ArrayList<String>();
~~~

However, **the static types of the variables differ**:

- `byInterface` has compile-time type `List<String>`. It can reference a different `List<String>` implementation object when needed.
- `byConcrete` is inferred by the compiler as `ArrayList<String>` from `new ArrayList<String>()`; public members specific to `ArrayList` can also be called through this variable.
- The actual runtime class at creation time for both objects is `ArrayList`. `var` does not change an object's runtime type, does not turn Java into a dynamically typed language, and introduces no special runtime mechanism.

An even more important point when using **generics** is inference for `new ...<>` (*diamond*). With an explicit declaration type, the compiler has information from the left-hand side to infer type arguments; if both sides ask for inference, the result may be broader than expected, such as `ArrayList<Object>`.

This lesson explains how to choose declarations in modern code. The examples apply to JDK 17+ and rely on Java rules that continue to be supported.

## 2. Static Type, Object Type, and What "Programming to an Interface" Means

Consider two initializations:

~~~java
// Illustrative snippet inside a method; requires importing java.util.List and ArrayList.
List<String> a = new ArrayList<>();
var b = new ArrayList<String>();
~~~

| Question | `List<String> a = new ArrayList<>();` | `var b = new ArrayList<String>();` |
| --- | --- | --- |
| **Static** type of the variable | `List<String>` | `ArrayList<String>` |
| **Runtime** type of the created object | `ArrayList` | `ArrayList` |
| Has `List` operations like `add`, `get`, `size`? | Yes | Yes |
| Can call `ArrayList.ensureCapacity(int)` directly? | No; the `List` type does not expose that method | Yes |
| Can later assign a `LinkedList<String>` object to the same variable? | Yes | No, because `LinkedList` is not a subtype of `ArrayList` |
| Generic type of elements | `String` | `String` |
| Does `var` change the variable's type on later assignments? | Not applicable | No: inferred once at declaration |

The **static type** determines which methods the compiler allows calling and which assignments are valid. The **runtime type** determines which implementation actually executes when calling polymorphic methods. The distinction between these two concepts has long existed in Java and was not created by `var`.

Example:

~~~java
// VALID, illustrated in a method body.
List<String> names = new ArrayList<>();
names.add("Java");
names = new LinkedList<>();
names.add("Kotlin");
System.out.println(names); // [Kotlin]
~~~

The variable `names` has static type `List<String>`, so both `ArrayList<String>` and `LinkedList<String>` can be assigned to it. The original `ArrayList` object does not turn itself into a `LinkedList`: the assignment simply makes the variable reference a different object.

~~~java
// VALID at declaration and when calling class-specific method.
var names = new ArrayList<String>();
names.ensureCapacity(10);

// INVALID if uncommented: LinkedList is not an ArrayList.
// names = new LinkedList<String>();
~~~

Here `names` has static type `ArrayList<String>`, so Java rejects assigning a `LinkedList<String>` object to that variable. `ensureCapacity` is a public operation of `ArrayList` and is **not** part of the `List` contract.

**Do not conclude that interface declarations are always better or that `var` is always better.** The right static type is the one that makes the code both clear in intent and capable of calling the exact operations needed. Interface declarations are advantageous when you want to work against the `List` contract; a concrete type can be reasonable when a piece of code genuinely needs `ArrayList`-specific functionality.

## 3. Why Does `var` Not Automatically Infer `List`?

`var` is not an abstract-interface creation operator. The compiler infers the type from **the right-hand initializer expression** according to language rules.

~~~java
// Inside a method body:
var first = new ArrayList<String>();  // ArrayList<String>
var second = new LinkedList<String>(); // LinkedList<String>
var third = List.of("Java");          // List<String>
~~~

The type of `third` is `List<String>` because the signature of the static method `List.of(...)` **returns `List<E>`**. It does not become the internal implementation class that `List.of` happens to instantiate at runtime. Applications should not depend on the names of those internal implementation classes; they are not part of the API contract.

The same rule applies to methods you write yourself:

~~~java
// This is an illustrative method belonging to a class.
static List<String> loadNames() {
    return new ArrayList<>(List.of("Java"));
}

// In the calling method:
var names = loadNames(); // Static type of names is List<String>.
~~~

Even though `loadNames()` currently returns an `ArrayList` object at runtime, **the declared return type of the method is `List<String>`**. The `names` variable receives static type `List<String>`. Changing `loadNames()`'s implementation to return a `LinkedList` does not change the static type at call sites.

Thus, to keep the static type `List<String>` in a local variable, two clear options are:

~~~java
// Two separate declarations, one variable each.
List<String> namesA = new ArrayList<>();
var namesB = loadNames(); // loadNames() is declared to return List<String>.
~~~

You could cast an expression to `List<String>` and use `var`, yet unnecessary casting just to hide the interface name usually makes code harder to read. If the **design intent** is type `List<String>`, an explicit interface declaration usually expresses that best.

## 4. `var` and Generic Diamond `<>`: The Most Error-Prone Spot

Diamond `<>` allows inferring generic parameters when instantiating a generic class. However, the information available to the compiler differs depending on context.

### 4.1. With a target type on the left

~~~java
// VALID inside a method:
List<String> words = new ArrayList<>();
Map<String, Integer> scores = new HashMap<>();
~~~

The compiler uses the target type `List<String>` to infer the diamond of `new ArrayList<>()` as `ArrayList<String>`; and uses the target type `Map<String, Integer>` to infer `HashMap<String, Integer>`.

The variable `words` has static type `List<String>`; `scores` has static type `Map<String, Integer>`. This case **is not a raw type**: generics are still checked and type parameters have been inferred.

### 4.2. Omitting both the left-hand type and constructor type arguments

~~~java
// VALID, yet easy to get unexpected results:
var words = new ArrayList<>();
var scores = new HashMap<>();
~~~

With these two expressions having no additional type information in this example, the results are:

- `words`: `ArrayList<Object>`;
- `scores`: `HashMap<Object, Object>`.

Example:

~~~java
// This snippet is valid because elements have type Object.
var mixed = new ArrayList<>();
mixed.add("Java");
mixed.add(10);
System.out.println(mixed); // [Java, 10]
~~~

If the list was meant to accept only strings, the snippet above **cannot** deduce that intent on its own. `var` infers types from the initializer expression, rather than analyzing later `add` calls to "upgrade" the variable's type.

### 4.3. How to preserve generic information while keeping `var`

**Approach A — Write type arguments explicitly on the constructor:**

~~~java
var words = new ArrayList<String>();               // ArrayList<String>
var scores = new HashMap<String, Integer>();       // HashMap<String,Integer>
~~~

**Approach B — Initialize with an expression that already has sufficient generic info:**

~~~java
var words = new ArrayList<>(List.of("Java", "Kotlin"));
// Sufficient info from List.of(...): ArrayList<String>.

var scores = Map.of("Java", 10, "Kotlin", 20);
// Map<String,Integer> per method signature and argument types.
~~~

**Approach C — Use an explicit interface type:**

~~~java
List<String> words = new ArrayList<>();
Map<String, Integer> scores = new HashMap<>();
~~~

Approach B does not mean every `new GenericClass<>(...)` infers as desired. Argument types, constructor overloads, and specific context still govern the result; when certainty is needed, provide generic parameters at the declaration.

### 4.4. Distinguishing `Object` from raw types

`ArrayList<Object>` is a **generic type parameterized with `Object`**, whereas bare `ArrayList` with no type arguments is a **raw type**. Raw types lose generic checking and can produce unchecked warnings. `var words = new ArrayList<>();` infers `ArrayList<Object>` in the example above; it **does not** make the variable a raw type.

~~~java
// Illustration: both are properly declared with generics.
var objects = new ArrayList<>();           // ArrayList<Object>
var strings = new ArrayList<String>();     // ArrayList<String>

// VALID:
objects.add("Java");
objects.add(10);
strings.add("Java");

// INVALID if uncommented: element does not have type String.
// strings.add(10);
~~~

Java generics are also **invariant**: `List<String>` is not a subtype of `List<Object>` even though `String` is a subtype of `Object`. `var` does not change this generic rule.

## 5. Impact on API Authoring and Swapping Implementations

When a parameter or return type does not depend on `ArrayList`-specific features, using an interface usually expresses intent better:

~~~java
// Illustrative methods inside a class.
public static void printNames(List<String> names) {
    names.forEach(System.out::println);
}

public static List<String> createNames() {
    return new ArrayList<>(List.of("Java", "Kotlin"));
}
~~~

Because `printNames(List<String>)` accepts the interface, callers can pass any compatible `List<String>` implementation. Because `createNames()` publishes type `List<String>`, its body can be changed to construct a `LinkedList` while preserving the source contract at call sites that do not rely on implementation details.

**`var` is not permitted as the type of a field, method parameter, or method return type.** API boundaries must still declare explicit concrete, interface, or generic types.

For local variables inside a method, choose the form that expresses intent:

~~~java
// When only general List operations are needed and implementation can change:
List<String> items = new ArrayList<>();

// When actually using a public feature specific to ArrayList:
var buffer = new ArrayList<String>();
buffer.ensureCapacity(100);

// When a method already returns a sufficiently clear interface type:
var result = createNames(); // List<String>, per createNames()'s signature.
~~~

You do not need to convert every local `var` variable to `List`: for instance, an `ArrayList` object created, used a few times, and discarded within a small block rarely causes significant architectural coupling. However, if subsequent code calls `ensureCapacity` merely because the concrete type happened to be inferred, consider whether that behavior is truly required.

### Coupling can form unintentionally

~~~java
// Initially:
var names = new ArrayList<String>();
names.ensureCapacity(50);

// After refactoring the initializer:
var names = new LinkedList<String>();
// names.ensureCapacity(50); // Does not compile: LinkedList lacks this method.
~~~

If the code only needs `List` behavior, declaring `List<String> names` from the outset makes the abstraction boundary visible to readers and lets the compiler prevent calls to implementation-specific APIs.

On the other hand, if performance requirements genuinely need `ArrayList.ensureCapacity`, using type `ArrayList<String>` is justified. The decision should rest on the required behavior, not merely on syntactic brevity.

## 6. `var` Does Not Change Runtime Objects, Immutability, or Performance on Its Own

These are three separate concepts:

1. **Static type of the variable** (`List<String>`, `ArrayList<String>`) is determined at compile time.
2. **Actual class of the object** remains whatever the expression constructs or the called method returns.
3. **Data mutability** is an object's contract/behavior, not inferred solely from `var` or the `List` interface.

For example, `List.of(...)` and `List.copyOf(...)` create **unmodifiable** lists per the API contract. This is independent of the variable declaration:

~~~java
// Illustrative snippets inside a method:
List<String> direct = List.of("Java");
var inferred = List.of("Java"); // Static type is also List<String>.
~~~

Both can call `get(0)` and both expose the `add` method on the `List` interface at compile time, yet calling `add` throws `UnsupportedOperationException` at runtime because the list forbids modification.

~~~java
// Java 17+, illustrative snippet:
var source = new ArrayList<>(List.of("Java"));
var copy = List.copyOf(source); // List<String> is inferred.
source.add("Kotlin");
System.out.println(copy);      // [Java]
~~~

`copy` does not change when elements are added to `source`, matching the `List.copyOf` contract. This API has existed since Java 10 and remains supported.

**`final var`** only prevents reassigning the variable; it does not make the collection unmodifiable:

~~~java
final var data = new ArrayList<String>();
data.add("Java"); // VALID: mutating the object's contents.
 // data = new ArrayList<String>(); // INVALID if uncommented: reassigning final.
~~~

Likewise, `List<String> data = new ArrayList<>();` and `var data = new ArrayList<String>();` do not introduce extra runtime cost merely from differing local-variable declarations. Changing implementations, data structures, and algorithms is what can affect behavior and performance; avoid claiming better performance simply from using `var`.

## 7. Complete Java 17+ Example: Interfaces, Concrete Types, Factories, and Generics

Save the file **`InterfaceVsVarDemo.java`**. The code uses public APIs still supported on modern JDKs.

~~~java
import java.util.ArrayList;
import java.util.LinkedList;
import java.util.List;

public class InterfaceVsVarDemo {

    static List<String> createNames() {
        return new ArrayList<>(List.of("Java", "Kotlin"));
    }

    public static void main(String[] args) {
        List<String> byInterface = new ArrayList<>(List.of("A"));
        var byConcrete = new ArrayList<String>(List.of("B"));

        System.out.println(byInterface.getClass().getSimpleName());
        System.out.println(byConcrete.getClass().getSimpleName());

        byInterface = new LinkedList<>(List.of("C"));
        System.out.println(byInterface);

        byConcrete.ensureCapacity(8);
        byConcrete.add("D");
        System.out.println(byConcrete);

        var byFactory = createNames();
        byFactory = new LinkedList<>(List.of("E"));
        System.out.println(byFactory);

        var inferredStrings = new ArrayList<>(List.of("F", "G"));
        inferredStrings.add("H");
        System.out.println(inferredStrings);

        var broad = new ArrayList<>();
        broad.add("I");
        broad.add(10);
        System.out.println(broad);

        var snapshot = List.copyOf(byConcrete);
        System.out.println(snapshot);
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 InterfaceVsVarDemo.java
java InterfaceVsVarDemo
~~~

**Exact stdout:**

~~~text
ArrayList
ArrayList
[C]
[B, D]
[E]
[F, G, H]
[I, 10]
[B, D]
~~~

### Reading the output in order

1. The first two `ArrayList` lines demonstrate that both variables initially point to `ArrayList` objects. However, `byInterface`'s static type is `List<String>`, whereas `byConcrete`'s is `ArrayList<String>`.
2. `byInterface = new LinkedList<>(...)` compiles because `LinkedList<String>` implements `List<String>`. `println` outputs `[C]`.
3. `byConcrete.ensureCapacity(8)` compiles because `ArrayList` exposes this method; adding `"D"` afterward prints `[B, D]`. `ensureCapacity` only adjusts internal capacity when needed; it **does not** add elements.
4. `byFactory` receives static type `List<String>` from `createNames()`'s signature, even though inside the factory method the object was created with `ArrayList`. Reassigning `LinkedList<>` is therefore valid and prints `[E]`.
5. `new ArrayList<>(List.of("F", "G"))` has sufficient generic info to infer `ArrayList<String>`; adding `"H"` is valid, printing `[F, G, H]`.
6. `new ArrayList<>()` lacks element info, so `broad` infers `ArrayList<Object>`; it accepts both the string `"I"` and the number `10`, printing `[I, 10]`.
7. `List.copyOf(byConcrete)` returns an unmodifiable list containing the current elements of `byConcrete`; at copy time, that is `[B, D]`.

The commented-out error snippets in earlier sections are **not** included in the complete program; this file compiles with JDK 17+ supporting `--release 17`, with no external libraries needed.

## 8. Same Expression, Different Things the Caller Is Allowed to Do

Consider these statements, assuming they sit inside a method with appropriate imports:

~~~java
List<String> interfaceList = new ArrayList<>();
var concreteList = new ArrayList<String>();

interfaceList.add("A"); // VALID
concreteList.add("B");  // VALID

// interfaceList.ensureCapacity(20); // Does not compile: List does not declare it.
// concreteList.ensureCapacity(20);  // VALID: ArrayList declares it.
~~~

The compiler checks the `ensureCapacity` call against the **receiver variable's static type**, rather than "seeing" the runtime object is an `ArrayList` and letting every method on the object be called.

Conversely:

~~~java
// Illustrating assignments:
List<String> interfaceList = new ArrayList<>();
interfaceList = new LinkedList<>(); // VALID

var concreteList = new ArrayList<String>();
// concreteList = new LinkedList<String>(); // Does not compile.
~~~

After declaration, `var` does not continually re-infer the type from assignments. From then on, the compiler performs the exact same checks as if you had explicitly written `ArrayList<String> concreteList`.

**Choosing an abstract type is a design decision.** Java cannot infer merely from `new ArrayList<String>()` that the author only truly wanted the `List<String>` interface, because some programs need to use `ArrayList`-specific members.

## 9. Frequently Confused Scenarios in Generic Code

| Scenario | Result / Reality | Appropriate Practice |
| --- | --- | --- |
| `List<String> x = new ArrayList<>();` | `x` is `List<String>`, diamond infers `String` from target type. | Suitable when wanting to work through the interface. |
| `var x = new ArrayList<String>();` | `x` is `ArrayList<String>`. | Use when the concrete type is clear/needed. |
| `var x = new ArrayList<>();` | In this case `x` is `ArrayList<Object>`. | Add `String` in constructor or use `List<String>` on the left. |
| `var x = new ArrayList<>(List.of("A"));` | `x` is `ArrayList<String>`. | Valid because the argument provides inference info. |
| `var x = List.of("A");` | Static type `List<String>`, runtime is an internal `List.of` API implementation. | Do not rely on internal implementation names. |
| `var x = createNames();` where `createNames()` returns `List<String>` | Static type `List<String>`. | Check the factory signature when reading code. |
| `var x = new HashMap<>();` | Type `HashMap<Object,Object>` in this case. | Use `new HashMap<String,Integer>()` or `Map<String,Integer>` on the left. |
| `List<Object> x = new ArrayList<String>();` | Does not compile: generics are invariant. | Design generic/wildcard parameters as needed; do not try to force a cast. |
| `var x = null;` | Does not compile: lacks type to infer. | Explicitly declare the appropriate type if initial value is `null`. |
| `var x = new ArrayList<String>(); x = new LinkedList<String>();` | Does not compile because `x` is already `ArrayList<String>`. | Declare `List<String> x` from the start if switching implementations is needed. |

### Distinguishing generics from actual element types at runtime

Due to type erasure, at runtime Java does not store `ArrayList<String>` as a separate class distinct from `ArrayList<Integer>`. Calling `getClass()` on both objects yields the `ArrayList` class. The ability to block `strings.add(10)` comes from **compile-time generic type checking**, not from checking a separate `ArrayList<String>` class at runtime.

Therefore, `getClass().getSimpleName()` only illustrates the concrete implementation class; it **does not prove** the generic type `String` or `Object`. Inspect the declaration and compile-time checks to determine the generic type.

## 10. Guidelines for Choosing `List<T>`, `ArrayList<T>`, or `var`

### When to prefer interface declarations

- The code only needs operations exposed by `List`, `Map`, `Set`, or an appropriate interface.
- You want to clearly communicate the ability to switch among compatible implementations in that code.
- The variable lives long enough or goes through many processing steps, so an explicit abstract type helps readers see dependency boundaries.
- You are declaring parameters, return types, or fields; `var` cannot be used in those positions. Depending on the contract, interface declarations usually avoid exposing implementation details.

### When `var` makes code clearer

- The initializer expression already shows the type readers need to know; e.g., `var names = List.of("Java");` or `var index = 0;`.
- The concrete type is intentional and directly identifiable, such as `var buffer = new ArrayList<String>();` accompanied by `buffer.ensureCapacity(...)`.
- You are using the result of a factory/method with a clearly published return type, and do not need to repeat a long generic type on a local variable.
- The variable's lifetime is short and inference does not obscure data meaning; the variable name describes its role well.

### When to avoid `var` or supply additional information

- `var items = new ArrayList<>();` when `String` elements are actually desired. This easily infers `Object`.
- The initializer is a method call whose return type is hard to see, while knowing the generic type matters for understanding the code.
- The expression instantiates a concrete object, yet subsequent code should only rely on the interface; an interface declaration reminds readers and the compiler that implementation-specific methods are not needed.
- Refactoring is likely to change the instantiated class and lines using the variable depend on concrete methods; consider an interface type to prevent accidental coupling.

A useful practical rule is **do not write `var` merely because you can**. Decide which abstraction needs to be expressed and how clear the initializer is first; then pick the more readable form.

## 11. Self-Check with Five Short Exercises

**Question 1.** With `var values = new ArrayList<String>();`, what is the static type of `values`? Can `new LinkedList<String>()` be assigned afterward?

**Answer:** `ArrayList<String>`; `LinkedList<String>` cannot be assigned because it does not inherit from `ArrayList<String>`.

**Question 2.** With `List<String> values = new ArrayList<>();`, does `values.ensureCapacity(5)` compile?

**Answer:** No; the `List` interface does not declare `ensureCapacity`. Even though the actual object is an `ArrayList`, the call is checked against the static type `List<String>`.

**Question 3.** With `var values = List.of("A", "B");`, does the variable have static type `ArrayList<String>` or `List<String>`?

**Answer:** `List<String>`; the signature of `List.of` returns `List<E>`. The runtime implementation type is not something you need to determine to use this API.

**Question 4.** With `var values = new ArrayList<>();`, why do both `values.add(5)` and `values.add("A")` compile?

**Answer:** Because there is no other generic info, the compiler infers `ArrayList<Object>`; the number `5` is boxed into `Integer`, and both `Integer` and `String` are subtypes of `Object`. If `String` is wanted, supply explicit generic arguments or target type.

**Question 5.** If `static List<String> fetch() { return new ArrayList<>(); }`, what static type does the variable in `var result = fetch();` have?

**Answer:** `List<String>`. The variable receives the published return type of `fetch()`. It does not infer backward into the implementation to choose `ArrayList<String>`.

## 12. Official References Still Applicable

- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): defines `var` for local variables, inference from initializer, and scope since Java 10.
- [OpenJDK — Local Variable Type Inference Style Guidelines](https://github.com/openjdk/amber-docs/blob/master/site/guides/lvti-style-guide.md): especially guideline G5 on "programming to the interface" for local variables; weighing readability and implementation coupling.
- [OpenJDK — Local Variable Type Inference FAQ](https://github.com/openjdk/amber-docs/blob/master/site/guides/lvti-faq.md): explains `var` is static type inference, not dynamic typing; warns about diamond when both sides lack generic info.
- [Oracle Java 17 — Local Variable Type Inference](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html): Java 10+ syntax and examples still applicable.
- [Oracle Java SE 17 API — List](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html), [ArrayList](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ArrayList.html), [LinkedList](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/LinkedList.html): comparing methods published on the interface and implementations.
- [Oracle Java SE 17 API — List.copyOf](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): Java 10 method returning an unmodifiable list; independent of `var` or `List` declaration style.

**Key takeaway:** `List<String> x = new ArrayList<>()` has a static type **chosen by the author on the left**; `var x = new ArrayList<String>()` has a static type **inferred from the right-hand expression** as `ArrayList<String>`. Automatic inference does not replace API design decisions or abstraction choices. When using generic diamond, verify that enough type information is present so the compiler does not infer `Object` unintentionally.
