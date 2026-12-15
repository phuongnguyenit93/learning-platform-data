# Distinguishing Inferred Types from Dynamic Typing in Java

**Type inference is not dynamic typing.** In Java, the compiler can determine the type of an expression, generic argument, lambda parameter, or local variable from context without the programmer writing the full type name. **Once inferred, the type is fixed at compile time and still checked by Java's static type system.**

A Java object also has an **actual class at runtime**. When an `Animal` variable references a `Dog` object, Java can execute `Dog`'s overridden method via **dynamic method dispatch**. This **does not mean** the `Animal` variable turns into a dynamically typed variable, or that Java skips compile-time type checking.

To avoid confusion, separate three concepts:

1. **Static type (*compile-time/static type*)**: used by the compiler to verify assignments, callable methods, overloads, generics, lambda expressions, and method references.
2. **Inferred type (*inferred type*)**: a static type **deduced** by the compiler from data/context rather than written explicitly on the spot.
3. **Runtime class and dynamic dispatch**: the JVM knows which class the real object is an instance of, and can select the appropriate overridden instance method implementation when the program runs.

This lesson belongs to the **Type Inference** topic in Java 8, yet also explains `var` (Java 10+) and pattern matching `instanceof` (Java 16+) because those newer syntaxes are easily mistaken as "Java now has dynamically typed variables". All contents are rules still used in modern Java; the complete example compiles with **JDK 17+**.

## 1. Quick Comparison Table

| Question | Type inference | True dynamic typing | Object's runtime class/type in Java |
| --- | --- | --- | --- |
| When is a variable's type known? | **Compiler** deduces the static type during compilation | Depends on language: assignments/calls may rely heavily on runtime value types | JVM knows the class of the created object |
| Can a `String` variable be reassigned an `int` arbitrarily? | No, if the variable already has type `String` | Possible in some dynamically typed languages, per their rules | Java variables must still obey their declared/static type |
| Are method calls checked before running? | Yes, based on static types and Java rules | May defer many checks to runtime | JVM selects overridden implementation of a statically valid method |
| Is `var` in Java dynamic typing? | **No**. `var` lets the compiler infer a static type | Not applicable | The referenced object still has a runtime class |
| Can a `Dog` object be replaced by a `Cat` in an `Animal` variable? | Yes, since both match static type `Animal` | Does not prove the variable is dynamically typed | Runtime class of referenced object changes; **variable type does not change** |
| Does `List<String>` retain `String` in `getClass()`? | Compiler checks type arguments | Not applicable | Due to **type erasure**, `getClass()` of `ArrayList<String>` and `ArrayList<Integer>` are both `ArrayList` |
| What drives overload vs. override selection? | Overload resolution is based primarily on compile-time info | Depends on language | Java dispatches overridden instance methods at runtime within the chosen method signature |

Shortest example:

~~~java
var title = "Java";  // Java 10+: compiler infers String
title = "Modern";    // Valid
// title = 123;      // WRONG: int cannot be assigned to String
~~~

`title` **cannot "hold just any type"**. It is a `String` variable, merely with shorter declaration syntax than `String title = "Java";`.

## 2. Java Is a Statically Type-Checked Language

Java assigns types to expressions and variables under language rules before the program executes. The compiler decides which operations can be written at a site based on the **knowable static type**.

~~~java
String name = "Lan";
int length = name.length(); // Compiler knows String has length()
~~~

If replaced by:

~~~java
Object value = "Lan";
// int length = value.length(); // WRONG at compile time
~~~

then `length()` does not appear in `Object`'s API, even though the real runtime object is a `String`. It can be accessed after valid type verification/conversion:

~~~java
Object value = "Lan";
if (value instanceof String text) {
    System.out.println(text.length());
}
~~~

**Pattern matching for `instanceof`** in the form `instanceof String text` became a standard feature in Java 16. In Java 8, use `if (value instanceof String) { String text = (String) value; ... }`.

Having to perform this type check and narrowing is proof against the notion that "Java turns variables into dynamic types when it sees an object". The compiler still forbids calling methods outside the **current static type**, unless an allowed type check/conversion mechanism is used.

### `Object` Does Not Mean Dynamic Type

`Object` is the root reference type of Java classes, not a "type-checking bypass". An `Object` variable can hold references to many kinds of matching objects, yet the compiler only permits calling methods in `Object`'s accessible API:

~~~java
Object item = "hello";
System.out.println(item.toString());      // Valid
// System.out.println(item.substring(1)); // WRONG at compile time
~~~

If you are sure the object is a `String`, you can check `instanceof` or cast; casting creates no new object and does not change the runtime class. A wrong cast can cause `ClassCastException` **at runtime**.

## 3. Type Inference Existed in Java 8, Even Without `var`

Type inference did not start in Java 10. Java 8 already enhanced inference for **generic methods**, the **diamond operator**, **lambda expressions**, **method references**, and **target typing**.

### 3.1. Diamond Operator `<>`

~~~java
List<String> names = new ArrayList<>();
names.add("Lan");
String first = names.get(0);
~~~

The left-hand side provides target `List<String>`, so the compiler can infer type argument `String` for `new ArrayList<>()`. This is an example of generic inference at compile time. Java **does not need to inspect the object after creation to decide what type the list holds**.

Wrong snippet:

~~~java
List<String> names = new ArrayList<>();
// names.add(42); // WRONG: Integer is incompatible with String
~~~

The error is caught at compile time. The list's runtime implementation is `ArrayList`, yet the variable's `List<String>` contract forces additions/reads to match.

**Do not confuse:** Java introduced the diamond in Java 7; Java 8 expanded inference across many more contexts. The key point is that these generic inference capabilities are still in active use.

### 3.2. Generic Methods Infer Type Parameters Automatically

~~~java
static <T> T echo(T value) {
    return value;
}
~~~

This is a **method declaration** placed in a class, not a standalone program. With:

~~~java
String result = echo("hello");
Integer number = echo(42);
~~~

the compiler infers the corresponding type argument from call/context information. In the second example, `42` is boxed into `Integer` to match the generic type parameter `T`, which requires a reference type.

When running on JDK 17:

~~~java
String upper = echo("hello").toUpperCase(Locale.ROOT);
~~~

`upper` is `"HELLO"`. The compiler knows the call result matches type `String` in that context, so it allows calling `toUpperCase`. This is an **inferred static type**; the system does not decide on each run which methods `upper` is allowed to invoke.

In complex generic expressions, Java solves type constraints and target types rather than always "looking at the right-hand side once". If inference is insufficient or you need to steer the result, you can write a type witness: `ClassName.<String>echo("hello")`.

### 3.3. Inference for Lambdas and Method References

~~~java
Function<String, Integer> length = String::length;
Predicate<String> longerThan3 = s -> s.length() > 3;
~~~

These are declarations inside a method; `import java.util.function.*;` is required. The static type of `length` is `Function<String,Integer>`; the parameter type of `s` is inferred as `String` from the `Predicate<String>.test(String)` contract.

`String::length` returns `int`, while `Function<String,Integer>` needs wrapper `Integer`; the compiler applies boxing where appropriate. The form `ToIntFunction<String> length = String::length;` can preserve the primitive result.

You cannot create a "targetless" lambda and expect Java to treat it as a dynamically typed value:

~~~java
// WRONG: missing target functional interface
// var fn = s -> s.length();
// var ref = String::length;
~~~

Both lambdas and method references are **poly expressions**: they need a sufficiently informative target type. They do not invent a "function object" with runtime-flexible parameter types.

### 3.4. Target Typing and Generic Results

~~~java
List<String> empty = Collections.emptyList();
~~~

`Collections.emptyList()` is a generic method; the `List<String>` context helps determine the type argument. The same method can be used elsewhere with target `List<Integer>`. It is certainly not the case that elements inside an empty list determine the type at runtime.

Note that not every expression is a poly expression. For certain invocations/conditionals or overloads, inference differs under detailed JLS rules. Understand the principle: **the target type can help the compiler infer**, and this remains entirely a compile-time mechanism.

## 4. `var` (Java 10+) Is Local Type Inference, Not Dynamic Typing

Since **Java 10**, you can write:

~~~java
var message = "Java";
var total = 42;
var people = new ArrayList<String>();
~~~

The compiler infers static types:

~~~java
String message = "Java";
int total = 42;
ArrayList<String> people = new ArrayList<String>();
~~~

The two snippets illustrate **corresponding** types; do not use both at once in the same block due to duplicate variable names. Both forms are type-checked identically. Specifically:

- `message` remains `String` throughout the variable's scope.
- `total` remains primitive `int`.
- `people` has static type **`ArrayList<String>`**, not automatically the interface `List<String>`.

### 4.1. Types Cannot Change Across Subsequent Assignments

~~~java
var count = 10;
count = 20;      // RIGHT
// count = "20";  // WRONG: String cannot be assigned to int
~~~

**The type is inferred once at declaration time**, and does not change when the variable receives a new value.

Conversely:

~~~java
Object value = "Lan";
value = Integer.valueOf(7); // RIGHT because both match Object
~~~

The static type of `value` is always `Object`, not `String` at first and `Integer` later. Accepting multiple object kinds is due to **subtyping**, not a dynamic-type mechanism.

### 4.2. `var` Cannot Be Used Everywhere

`var` is a **reserved type name**, not a data type or a `dynamic` keyword. In modern Java, it supports cases such as **local variables with initializers**, `for`-loop variables, enhanced `for` element variables, and local resources declared in `try-with-resources`. Since Java 11, `var` can also be used for **explicitly typed lambda parameters**, especially to attach annotations when needed.

You cannot declare fields or method return types with `var`:

~~~java
// WRONG: var cannot be used as field/method return type
class Invalid {
    // var field = 1;
    // var getValue() { return 1; }
}
~~~

You cannot declare a `var` local variable without an initializer or with only `null`:

~~~java
// WRONG: insufficient information to infer
// var x;
// var y = null;
~~~

You cannot infer a bare lambda's type from `var` without a target functional interface:

~~~java
// WRONG
// var handler = x -> x.toString();

// RIGHT
Function<Object, String> handler = x -> x.toString();
~~~

`var` can be used when the initializer **already has an explicit functional interface type**, such as `var handler = (Function<Object,String>) (x -> x.toString());`. This is still inferring a static type from an expression with a known type.

### 4.3. Over-Specific Inference Can Make APIs Harder to Maintain

~~~java
var list = new ArrayList<String>();
~~~

Here `list` is `ArrayList<String>`. If the intent is merely "a list of strings", writing:

~~~java
List<String> list = new ArrayList<>();
~~~

can be clearer because it explicitly depends on the **`List` interface** rather than a concrete implementation. Using `var` is not always better than writing an explicit type; choose based on readability and desired abstraction level.

Pay special attention to:

~~~java
var list = new ArrayList<>();
// Inferred type is ArrayList<Object> in this context.
~~~

Do not assume Java "waits until `add(String)`" to infer `ArrayList<String>`. If you want a list of strings, write `new ArrayList<String>()` or state the target type `List<String>` on the left. Java does not use future `add` statements to revise an already-completed inference.

## 5. Static Variable Type Differs from Actual Runtime Class

Consider:

~~~java
abstract class Animal {
    abstract String sound();
}

final class Dog extends Animal {
    @Override String sound() { return "woof"; }
}

final class Cat extends Animal {
    @Override String sound() { return "meow"; }
}
~~~

These are **illustrative type declarations**. Inside a method:

~~~java
Animal pet = new Dog();
System.out.println(pet.sound()); // "woof"
pet = new Cat();
System.out.println(pet.sound()); // "meow"
~~~

**What does not change:** the static type of variable `pet` remains `Animal`. The compiler allows calling `sound()` because `Animal` declares that method.

**What changes:** the object referenced by `pet`: first `Dog`, then `Cat`. The JVM uses **dynamic method dispatch** to choose the corresponding overridden implementation when `pet.sound()` executes.

If `Dog` has its own method `fetch()`, you cannot write `pet.fetch()` just because the preceding line did `pet = new Dog()`:

~~~java
Animal pet = new Dog();
// pet.fetch(); // WRONG at compile time: Animal does not declare fetch()
~~~

Only after an appropriate type check or via a broader interface API can the specialized method be called. This is **polymorphism and static type checking working together**, not Java becoming a dynamically typed language.

### Is a Variable Inferred by `var` from `new Dog()` the Same as `Animal pet`?

~~~java
var dog = new Dog(); // static type Dog
Animal pet = new Dog(); // static type Animal
~~~

Both initially reference a `Dog` object, yet their **static types differ**. With `dog`, the compiler knows `Dog`'s public/package-accessible methods; with `pet`, the compiler relies only on `Animal` and related supertypes. `var`'s job is not to pick which interface or superclass "should be used" architecturally; it infers the type per the initializer and language rules.

### `getClass()` Reflects the Actual Class, Not the Variable's Static Type

~~~java
Animal pet = new Dog();
System.out.println(pet.getClass().getSimpleName()); // Dog
~~~

`getClass()` returns class information of **the current object**. It does not "return" the declared type name `Animal`. Changing the object to `Cat` changes the result to `Cat`, yet the compiler still knows `pet` as `Animal`.

Important limitations:

- If the variable is `null`, there is no object to ask for a class; `pet.getClass()` causes `NullPointerException`.
- Primitives `int`, `boolean`, etc., are not objects and cannot call `getClass()` directly.
- An object's runtime class may be a subclass, anonymous class, proxy, etc., depending on creation; `getClass()` results cannot be used to recover every generic constraint checked by the compiler.

## 6. Same Runtime Object, Different Overload Due to Static Type

Java has two very different mechanisms:

**Overloading (multiple methods with the same name but different parameters)**: the compiler selects the matching method signature based on type information at the call site, applicability, and most-specific rules. It does not automatically use an argument's runtime class to pick another overload.

**Overriding (a subclass re-implementing an instance method)**: after the compiler determines a valid method, the JVM can select the overridden implementation based on the receiver's runtime class.

Example:

~~~java
static void describe(Object value) {
    System.out.println("overload=Object");
}

static void describe(String value) {
    System.out.println("overload=String");
}
~~~

These are **two static methods** placed inside a class. When calling:

~~~java
Object value = "hello";
describe(value);           // overload=Object
describe((String) value);  // overload=String
~~~

In both calls, the real object is the same `String`. However, in the first call **the static type of the argument expression is `Object`**, so the compiler selects `describe(Object)`. In the second call, the cast makes the expression's static type `String`, so `describe(String)` is selected. This is not runtime dynamic overload selection.

When overridden instance methods exist, only after a signature is chosen does the JVM apply **virtual dispatch** to select the implementation matching the runtime receiver. Do not lump these two rules together as "Java always chooses functions by runtime type".

### What Is Not Virtual Dispatch?

- `static` methods undergo **hiding** rather than overriding via instance virtual dispatch.
- Constructors are not overridden instance methods.
- Fields do not participate in polymorphic method dispatch the way instance methods do.
- `private` methods are not overridden like inherited instance methods.
- For a `final` instance method, subclasses cannot override it, so there is no other overridden implementation to select.

Therefore, saying "Java has dynamic dispatch" **does not mean** every member access and every call is decided dynamically.

## 7. Generic Type Inference Does Not Eliminate Type Checking

Java generics express type relationships at compile time:

~~~java
List<String> names = new ArrayList<>();
names.add("Lan");
String first = names.get(0);
~~~

The compiler requires `names.add(...)` to receive `String` and knows `names.get(...)` returns `String` per the generic API. When compiled, many type arguments are handled via **type erasure**.

Example:

~~~java
List<String> strings = new ArrayList<>();
List<Integer> integers = new ArrayList<>();
boolean sameClass = strings.getClass() == integers.getClass(); // true
~~~

At runtime, both objects are `java.util.ArrayList`. `getClass()` does not distinguish `ArrayList<String>` from `ArrayList<Integer>`. This **does not mean** the two generic variables are "dynamically typed", nor does it permit `List<String>` to add an `Integer` in type-safe code.

### Why Is `instanceof List<String>` Invalid?

~~~java
Object unknown = new ArrayList<String>();
// if (unknown instanceof List<String>) { } // WRONG: non-reifiable type argument check
if (unknown instanceof List<?>) {
    // Only checks that it is a List; does not verify element type String.
}
~~~

`List<?>` is a **reifiable type** in an `instanceof` context; an ordinary `List<String>` cannot have its type argument checked directly at runtime due to erasure. Do not perform an unchecked cast and claim runtime verified every element. If external data is untrusted, check each element or parse/copy into a structure with an explicit contract.

### Generic Invariance Is Also Static Checking

Even when `Dog extends Animal`:

~~~java
List<Dog> dogs = new ArrayList<>();
// List<Animal> animals = dogs; // WRONG: generics are invariant
List<? extends Animal> animals = dogs; // RIGHT for reading Animal data
~~~

This is an illustrative snippet in the context of `Dog` and `Animal` declarations. With the `? extends Animal` wildcard, elements can be read as `Animal`; **you cannot arbitrarily add a `Cat`** to a list that may actually be `List<Dog>`. This is type safety based on compile-time information, not runtime guessing.

## 8. Inferred Types Can Depend on Context, Not "Reading Data at Runtime"

Certain Java expressions are *poly expressions*: their type meaning is influenced by the target type. This is especially important for lambdas/method references and generic methods.

~~~java
Function<String, Integer> toLength = String::length;
ToIntFunction<String> toPrimitiveLength = String::length;
~~~

The same method reference `String::length` placed into two target functional interfaces:
- `Function<String,Integer>` receives wrapper `Integer` after boxing.
- `ToIntFunction<String>` receives primitive `int`.

With target `Consumer<String>`, the compiler can allow discarding the return value of a `void`-compatible method invocation; hence:

~~~java
List<String> log = new ArrayList<>();
Consumer<String> append = log::add;       // List.add returns boolean, Consumer returns void
Function<String, Boolean> appendAndReport = log::add;
~~~

Both can add elements, yet `append` does not give the boolean to the caller. **Different target types do not make `log` or the `add` method "dynamic"**; they create two callback contracts checked at compile time.

When overloaded methods accept different functional interfaces, inference constraints can become intricate. If the compiler reports ambiguity or inference does not match intent, declaring an explicitly typed intermediate variable is usually clearer than inserting casts indiscriminately.

### Inference Does Not Always Pick the "Most Specific Type You Wanted"

~~~java
var items = new ArrayList<>(); // infers ArrayList<Object> in this case
List<String> strings = new ArrayList<>(); // target clarifies String
~~~

Running code may look similar before elements are added, yet **the generic contracts differ**. When an API needs explicit types or stable public boundaries, writing explicit types reduces the risk of accidental signature changes during refactoring.

## 9. Runnable Java 17 Program: Comparing Each Mechanism

The following program proves via stdout: diamond, `var`, object runtime class, dynamic dispatch, overloading, generic/lambda inference, and type erasure. It also uses pattern matching for `instanceof` per Java 16+.

Save with exact name **InferredVsRuntimeTypeDemo.java**:

~~~java
import java.util.*;
import java.util.function.*;

public class InferredVsRuntimeTypeDemo {
    abstract static class Animal {
        abstract String sound();
    }
    static final class Dog extends Animal {
        @Override String sound() { return "woof"; }
        String fetch() { return "ball"; }
    }
    static final class Cat extends Animal {
        @Override String sound() { return "meow"; }
    }

    static <T> T echo(T value) { return value; }
    static void describe(Object value) {
        System.out.println("overload=Object");
    }
    static void describe(String value) {
        System.out.println("overload=String");
    }

    public static void main(String[] args) {
        List<String> names = new ArrayList<>();
        names.add("Lan");
        String first = names.get(0);
        System.out.println("diamond=" + first);

        var text = "Java";
        text = "Modern";
        System.out.println("var=" + text);

        var precise = new ArrayList<String>();
        precise.add("An");
        System.out.println("precise=" + precise.get(0));

        Animal pet = new Dog();
        System.out.println("runtime=" + pet.getClass().getSimpleName()
                + ",sound=" + pet.sound());
        pet = new Cat();
        System.out.println("runtime=" + pet.getClass().getSimpleName()
                + ",sound=" + pet.sound());

        Object value = "hello";
        describe(value);
        describe((String) value);
        System.out.println("objectClass=" + value.getClass().getSimpleName());

        String upper = echo("hello").toUpperCase(Locale.ROOT);
        System.out.println("generic=" + upper);

        Function<String, Integer> length = String::length;
        Predicate<String> longerThan3 = s -> s.length() > 3;
        System.out.println("targetTyping=" + length.apply("Java")
                + "," + longerThan3.test("Java"));

        List<String> strings = new ArrayList<>();
        List<Integer> integers = new ArrayList<>();
        System.out.println("erasure=" + (strings.getClass() == integers.getClass()));

        Object unknown = new Dog();
        if (unknown instanceof Dog dog) {
            System.out.println("pattern=" + dog.fetch());
        }
    }
}
~~~

Run with JDK 17+:

~~~bash
javac --release 17 -encoding UTF-8 InferredVsRuntimeTypeDemo.java
java InferredVsRuntimeTypeDemo
~~~

Exact stdout **compiled and verified by execution**:

~~~text
diamond=Lan
var=Modern
precise=An
runtime=Dog,sound=woof
runtime=Cat,sound=meow
overload=Object
overload=String
objectClass=String
generic=HELLO
targetTyping=4,true
erasure=true
pattern=ball
~~~

### Reading Each Output Line

1. **`diamond=Lan`**: `List<String> names = new ArrayList<>();` lets the compiler infer type argument `String`; `get(0)` has static return type `String`.
2. **`var=Modern`**: `var text = "Java"` infers `String`, so assigning another `String` succeeds; assigning an integer directly causes a compile error.
3. **`precise=An`**: `var precise = new ArrayList<String>();` infers **`ArrayList<String>`**, not a dynamic generic variable.
4. **`runtime=Dog` and `runtime=Cat`**: `pet`'s static type is always `Animal`, while the referenced object's class changes. `sound()` runs the corresponding overridden implementation.
5. **`overload=Object` then `overload=String`**: `describe(value)` chooses the `Object` overload from the variable's static type. Casting to `String` changes the static type of the **argument expression**, selecting the `String` overload.
6. **`objectClass=String`**: the actual runtime object is `String`, not the variable's declared type `Object`.
7. **`generic=HELLO`**: the generic method `echo` is inferred by the compiler as compatible with `String`, allowing `toUpperCase(Locale.ROOT)` on the result.
8. **`targetTyping=4,true`**: method reference `String::length` is typed via `Function<String,Integer>` (boxing `int` to `Integer`); the predicate lambda accepts `String` and returns `boolean`.
9. **`erasure=true`**: two `ArrayList` instances have different compile-time type arguments yet the same runtime `Class` after type erasure.
10. **`pattern=ball`**: pattern matching `instanceof Dog dog` checks and introduces a pattern variable of static type `Dog` in the true-branch scope. This is **compiler/JVM-governed type checking and narrowing**, with no dynamically typed variables.

Code snippets intentionally designed not to compile in the theory sections are solely for error analysis and are not included in the runnable file.

## 10. Errors Occurring at Compile Time vs. Runtime

Static/dynamic is sometimes confused because Java also has **runtime exceptions** related to types. That does not make Java a language with dynamically typed variables.

| Situation | When is it detected? | Why |
| --- | --- | --- |
| `var x = "A"; x = 1;` | Compile time | Variable was already inferred as `String` |
| `Object x = "A"; x.length();` | Compile time | `Object`'s API has no `length()` |
| `List<String> xs = new ArrayList<>(); xs.add(1);` | Compile time | Generic contract requires `String` |
| `var x = null;` | Compile time | Missing an inferable type from initializer |
| `Function<String,Integer> fn = s -> s.trim();` | Compile time | `String` result is incompatible with `Integer` |
| `Object x = "A"; Integer n = (Integer) x;` | Runtime (`ClassCastException`) | Syntactically/broadly valid cast, but object is not an `Integer` |
| `Object x = null; x.getClass();` | Runtime (`NullPointerException`) | No object to retrieve class from |
| `Animal a = new Dog(); a.sound();` | Both phases | Compiler accepts method on `Animal`; runtime chooses `Dog` override |
| `Object x = "A"; describe(x);` with `Object`/`String` overloads | Compile-time signature selection | Runtime class `String` does not automatically alter chosen overload |

Exceptions on casts or dereferencing are not evidence that type checking was "all moved to runtime". Java combines extensive static guarantees with checks requiring actual object data, exactly per the language contract.

### Losing Type Safety via Raw Types or Unchecked Casts Is Not Type Inference

~~~java
List<String> strings = new ArrayList<>();
// Do not use a raw List to insert Integer, or unchecked casts to bypass checks.
~~~

Java permits certain interactions with legacy/raw APIs for compatibility, yet raw types or unchecked casts can cause late runtime failures. In new code, prefer precise generic types and validate data at boundaries. **Do not mistake runtime failures for "intentional dynamic typing".**

## 11. `instanceof`, Reflection, and Runtime Type Information Differ from Type Inference

At runtime, you can inspect the **actual class** of an object and branch control flow based on it:

~~~java
Object value = "hello";
if (value instanceof String text) {
    System.out.println(text.toUpperCase(Locale.ROOT));
}
~~~

Here:
- `instanceof` performs an appropriate runtime check.
- Pattern variable `text` has **static type `String`** in the applicable scope after the check succeeds.
- `toUpperCase` is still verified by the compiler as a valid method for `String`.

**Reflection** (`Class<?>`, `java.lang.reflect.Method`, ...) can query class metadata and invoke methods by name at runtime, subject to its own access rules and exceptions. That is a specialized runtime API; **it does not turn normal Java variables into dynamically typed variables** and does not replace all compiler checks.

For instance, `value.getClass()` only returns the class object; you cannot arbitrarily recover generic type arguments from `getClass()` after erasure. Certain declared type metadata can be observed by reflection on signatures/fields/methods, which is different from knowing the generic contents of every collection instance.

### When Subtype-Specific Behavior Is Truly Needed

If there is a stable hierarchy where subtypes implement a shared contract, **polymorphic overriding** is usually clearer than a long `if (obj instanceof ...)` chain. For data models needing branching across variants, consider sealed types or modern pattern matching where supported by the target JDK, yet these are **type modeling and checking tools**, not dynamic type inference.

Avoid overusing reflection merely to call methods already definable in a common interface: an explicit static type contract makes code easier to maintain and test.

## 12. Common Misconceptions

| False claim | Problem | Correct understanding |
| --- | --- | --- |
| "With `var`, Java is a dynamic language." | `var` only omits writing the type at supported declarations | Compiler infers a **static type** |
| "`var` appeared in Java 8." | `var` local-variable inference is Java 10+ | Java 8 had generic/lambda inference, not `var` |
| "`var x = 1` can be reassigned a `String` later." | Type of `x` is fixed as `int` | Subsequent assignments must be `int`-compatible |
| "`Object` is a dynamic type." | Callable API stays `Object`'s API | Only the runtime object may belong to subclasses |
| "`Animal pet = new Dog()` gives `pet` type `Dog`." | Variable type stays `Animal` | Runtime object is `Dog` |
| "`getClass()` reports the variable's inferred type." | It reports the real object's class | Variable's static type is not part of that result |
| "Overloading always chooses by runtime class." | Overload resolution happens at compile time | Runtime override dispatch is a separate concept |
| "With multiple overloads, the compiler picks one arbitrarily at runtime." | Java uses applicability/most-specific rules | Read static types and call signatures |
| "`List<String>` and `List<Integer>` have different runtime classes." | Type erasure with the same implementation | `getClass()` is `ArrayList` for both in the example |
| "`instanceof List<String>` validates element types." | Non-reifiable type arguments cannot be checked directly | Use `List<?>` and validate data when needed |
| "`var list = new ArrayList<>()` definitely creates `ArrayList<String>` if `String` is added later." | Compiler does not look at future `add` calls to revise the type | Infers `ArrayList<Object>`; declare the desired type |
| "Lambdas do not need a target type." | Lambdas are poly expressions | Require an informative functional interface |
| "Generic type inference depends on runtime object class." | Inference solves constraints at compile time | Runtime class is not the input to inference |
| "Runtime `ClassCastException` means Java is not type-safe." | Operations like downcasting need runtime checks | Dynamic checks complement the static type system |
| "Pattern variable `dog` is dynamic." | `instanceof Dog dog` pairs a check with static type `Dog` | Not a variable with arbitrary type |
| "Fields/method returns can use `var`." | `var` is not a universal type | Use explicit type declarations for APIs |
| "Dynamic method dispatch means fields/static methods are dynamic too." | Dynamic dispatch applies to instance method overriding | Static method hiding and field access follow their own rules |

## 13. Choosing How to Write Code in Real Projects

**For public APIs:** Prefer explicit parameter and return types. They communicate the contract to callers and avoid accidental coupling to concrete implementations.

**For local variables with clear initializers:** `var` (Java 10+) can reduce type repetition while preserving type safety. However, if the initializer is hard to read or the inferred type is overly specific, use an explicit type:

~~~java
List<String> recipients = new ArrayList<>();
// instead of seeing only "var recipients = buildComplexExpression();"
~~~

**For generic collections:** Use concrete type arguments and the diamond when a target exists. Avoid raw types and unnecessary unchecked casts.

**For callbacks:** Choose `Function`, `Predicate`, `Consumer`, `Supplier`, etc. first; the compiler uses the target type to infer lambdas/method references. If overloading is complex, declare a clearly typed intermediate variable.

**For hierarchies with many subtypes:** Put shared behavior into an interface/base class with overridden methods rather than branching via `getClass()==...`, unless the problem genuinely requires distinguishing exact runtime classes.

**For external data:** Do not rely on type inference to validate JSON/HTTP/database payloads. Reading data from external environments still requires parsing, validation, null control, and error handling. Type inference only helps **the compiler understand your Java code**; it does not validate external data automatically.

### Checklist Before Concluding "This Is Dynamic Typing"

1. What is the variable's **compile-time declared or inferred type**?
2. What is the runtime object's current class? Can it be swapped for another subclass **valid for the variable's type**?
3. Is the call an **overload** or an **override**?
4. If using `var`, what type does the initializer supply? Are you on JDK 10+?
5. Are generic type arguments checked at compile time, or does the code rely on unchecked casts?
6. Which parts of the program genuinely need runtime checks: casts, `instanceof`, reflection, or deserialization?
7. Would an explicit type make intent and API boundaries clearer?

## 14. Comprehension Check Exercises

1. At which phase does `var name = "Lan"; name = 123;` fail? What type does the variable have after inference?
2. `Object x = "Java";` and `String y = "Java";` can reference objects of the same runtime class; why does the compiler accept only `y.length()`?
3. `Animal pet = new Dog();`: state `pet`'s static type and the object's runtime class. After `pet = new Cat();`, which part changes?
4. Why can `describe(Object)` and `describe(String)` give different results when the argument is `Object ref = "text"` versus `(String) ref`?
5. Compare `List<String> xs = new ArrayList<>();` with `var xs = new ArrayList<String>();` in terms of the variable's static type.
6. With `var xs = new ArrayList<>();`, which type argument does the compiler infer? How do you require `String`?
7. Why do `Function<String,Integer> length = String::length;` and `ToIntFunction<String> length = String::length;` have different result types yet neither is dynamic typing?
8. Write a generic method `<T> T identity(T value)`, then call it with a string and a number. Which type does the compiler infer at each call?
9. Do `new ArrayList<String>()` and `new ArrayList<Integer>()` have different `getClass()` values? Why?
10. Why is `obj instanceof List<String>` invalid? If you must validate every element coming from an untrusted API, what should you do?
11. With a `Dog` object assigned to `Animal`, why does `sound()` run `Dog`'s implementation while `fetch()` produces a compile error?
12. Does Java 8 support lambda type inference? Does it support declaring local variables with `var`?
13. When `Object value = null;`, does `value.getClass()` fail because of type inference or because there is no object at runtime?
14. When using `instanceof Dog dog`, does `dog` have a static type or dynamic type? What is the minimum JDK to use this syntax?
15. When is an explicit type `List<String>` more beneficial than `var` in interface-oriented code?

## Applicable Official Documentation

- [Java Language Specification SE 26 — Chapter 18: Type Inference](https://docs.oracle.com/javase/specs/jls/se26/html/jls-18.html)
- [Java Language Specification SE 26 — §15.12 Method Invocation (Overload and Runtime Dispatch)](https://docs.oracle.com/javase/specs/jls/se26/html/jls-15.html#jls-15.12)
- [Java Language Specification SE 26 — §15.27 Lambda Expressions](https://docs.oracle.com/javase/specs/jls/se26/html/jls-15.html#jls-15.27)
- [Java Language Specification SE 26 — §14.4 Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se26/html/jls-14.html#jls-14.4)
- [Oracle Java 18 Language Guide — Local Variable Type Inference](https://docs.oracle.com/en/java/javase/18/language/local-variable-type-inference.html)
- [Java SE 17 — java.util.function](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/package-summary.html)
- [Java SE 17 — java.util.List](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html)

**Conclusion:** In Java, **an inferred type is still a static type** checked by the compiler before execution. `var` only makes declarations shorter; generics, the diamond, and lambda target typing are all compile-time mechanisms as well. **Runtime classes and polymorphic override dispatch** explain why the same `Animal` variable can invoke `Dog`'s implementation and then `Cat`'s, yet never allow the variable to arbitrarily switch to an incompatible type. Distinguishing these three layers helps you accurately understand compile errors, casts, generic erasure, overloading, and polymorphic behavior in modern Java.
