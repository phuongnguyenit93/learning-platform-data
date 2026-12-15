# `var` and Method Overloading Resolution in Java 10

> This lesson explains how **static types inferred by `var`** affect how Java selects an overloaded method, especially when combined with **generics**, `<>` (diamond), boxing/unboxing, and argument data types. These rules continue to be used on modern JDKs; there is no need to install end-of-life Java 10.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **`var` local-variable type inference** from **overload resolution** (deciding which overload to call).
2. Predict the chosen overload based on the **static type of argument expressions**, even when the actual runtime object belongs to a different subclass.
3. Explain why `var items = new ArrayList<>();` and `List<String> items = new ArrayList<>();` can lead to different overload selections.
4. Distinguish passing a `new ArrayList<>()` expression **directly** into a method from storing it in `var` first before passing.
5. Analyze the ordering of widening, boxing/unboxing, varargs, *most specific* selection, generic inference, and ambiguity errors.
6. Write overloads without signature clash errors after generic *type erasure*, and verify them with a runnable program.

## 2. Two Compiler Decisions to Separate

### 2.1. `var` determines the variable's type right at declaration

Starting in Java 10, `var` for permitted local-variable declarations infers the type from the **initializer**. This is **compile-time** inference, not dynamic typing.

```java
var text = "Java";                   // String
var count = 10;                      // int
var boxed = Integer.valueOf(10);    // Integer
var list = new java.util.ArrayList<>(); // ArrayList<Object>
```

After declaration, the compiler treats `text` as a `String` variable, `count` as `int`, and `list` as `ArrayList<Object>`. The variable does not change type upon subsequent assignments or based on how it is used.

With `var`, the top-level initializer expression is treated as a **standalone expression**, receiving no target type from the left-hand side. With `new ArrayList<>()` taking no arguments, the generic parameter `E` is normally inferred as `Object`; if `String` is desired, write `new ArrayList<String>()` explicitly or pass typed arguments.

### 2.2. Overload resolution uses argument types at the call site

Overloading means multiple methods share the **same name with different parameter lists**. When compiling a call, the compiler finds applicable methods and selects the most specific one in the appropriate phase per the Java Language Specification (JLS §15.12.2).

```java
static String display(Object x) { return "Object"; }
static String display(String x) { return "String"; }
```

The following snippet sits **inside a method**:

```java
var message = "Hello";  // String
Object general = message;
System.out.println(display(message)); // String
System.out.println(display(general)); // Object
```

Both variables reference the same string object at runtime, yet `display(message)` has an argument of static type `String`, whereas `display(general)` has an argument of static type `Object`. The compiler decides the overload signature at **compile time**. Pointing to the same runtime object does not make Java re-pick an overload.

**Key conclusion:** `var` can influence overload selection **indirectly** via the static type inferred for the variable. The `var` keyword itself creates no special overload resolution rules.

## 3. Complete Practice Program (Supported JDK)

Use a **currently vendor-supported and patched LTS JDK distribution**, such as a JDK 21/25 LTS release matching your project policy. The capabilities used in this example have existed since Java 10 or earlier; the lesson does not require running an obsolete Java 10 JDK.

Check in your terminal:

```bash
java -version
javac -version
```

Create a file **`OverloadVarLab.java`** and enter the entire program below:

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.List;

public class OverloadVarLab {
    static String pick(Object x) { return "Object"; }
    static String pick(String x) { return "String"; }

    static String number(int n) { return "int"; }
    static String number(long n) { return "long"; }
    static String number(Integer n) { return "Integer"; }

    static String widenOrBox(long n) { return "long"; }
    static String widenOrBox(Integer n) { return "Integer"; }

    // Valid: erasure of the two parameters is List and Collection.
    static String route(List<String> items) { return "List<String>"; }
    static String route(Collection<?> items) { return "Collection<?>"; }

    // Return type does not determine which overload is chosen.
    static String value(Object x) { return "Object"; }
    static Integer value(String x) { return 7; }

    static String which(Object x) { return "Object"; }
    static String which(String x) { return "String"; }
    static String which(Integer x) { return "Integer"; }

    public static void main(String[] args) {
        var name = "Java";
        Object asObject = name;

        System.out.println("pick(name): " + pick(name));
        System.out.println("pick(asObject): " + pick(asObject));

        var primitive = 10;
        var boxed = Integer.valueOf(10);
        var wide = 10L;
        System.out.println("number: " + number(primitive) + ", "
                + number(boxed) + ", " + number(wide));
        System.out.println("widenOrBox: " + widenOrBox(primitive)
                + ", " + widenOrBox(boxed));

        var guessed = new ArrayList<>();           // ArrayList<Object>
        var empty = Collections.emptyList();       // List<Object>
        List<String> typed = new ArrayList<>();
        var witness = Collections.<String>emptyList();
        var fromArgs = new ArrayList<>(List.of("A", "B"));

        System.out.println("route(guessed): " + route(guessed));
        System.out.println("route(empty): " + route(empty));
        System.out.println("route(typed): " + route(typed));
        System.out.println("route(witness): " + route(witness));
        System.out.println("route(fromArgs): " + route(fromArgs));
        System.out.println("route(new ArrayList<>()): "
                + route(new ArrayList<>()));

        var chosen = value("abc");
        System.out.println("value(\"abc\") type/value: "
                + chosen.getClass().getSimpleName() + "/" + chosen);

        var typedNull = (String) null;
        Object objectNull = typedNull;
        System.out.println("which(typedNull): " + which(typedNull));
        System.out.println("which(objectNull): " + which(objectNull));
    }
}
```

In the folder containing the file, run:

```bash
javac OverloadVarLab.java
java OverloadVarLab
```

`javac` produces the bytecode file `OverloadVarLab.class`; `java` runs using the **class name**, without the `.class` extension. No Maven, Gradle, or external libraries are needed.

### Exact output

```text
pick(name): String
pick(asObject): Object
number: int, Integer, long
widenOrBox: long, Integer
route(guessed): Collection<?>
route(empty): Collection<?>
route(typed): List<String>
route(witness): List<String>
route(fromArgs): List<String>
route(new ArrayList<>()): List<String>
value("abc") type/value: Integer/7
which(typedNull): String
which(objectNull): Object
```

The program only prints the chosen overload name or deterministic values; it does not print collections with unstable iteration order. Every output line is based on static types and concrete method definitions in the code.

## 4. Analyzing the Overloads in the Lab

### 4.1. `pick(String)` and `pick(Object)`

`name` has inferred type `String`, so both `pick(Object)` and `pick(String)` can accept it, yet `String` is more specific than `Object`: `pick(String)` is called.

`asObject` is declared as `Object` even though it holds a `String`. An argument of static type `Object` cannot be implicitly converted to `String`, so only the `pick(Object)` overload is applicable.

You can verify the same rule with:

```java
// These lines sit inside a method.
String s = "A";
Object o = s;
pick(s);         // pick(String)
pick(o);         // pick(Object)
pick((String)o); // pick(String), after a valid and accurate cast.
```

Casting can change which overload the compiler picks, yet an invalid cast at runtime can throw `ClassCastException`. Do not cast merely to "win" an overload when data compatibility is uncertain.

### 4.2. Primitives, wrappers, widening, and boxing

The three overloads `number(int)`, `number(long)`, and `number(Integer)` illustrate key conversion categories:

| Variable | Static Type | `number(...)` Overload | Why |
| --- | --- | --- | --- |
| `var primitive = 10;` | `int` | `number(int)` | Exact match for `int`. |
| `var boxed = Integer.valueOf(10);` | `Integer` | `number(Integer)` | Exact match for reference type. |
| `var wide = 10L;` | `long` | `number(long)` | Exact match for `long`. |

The `widenOrBox` situation is subtler because only two overloads exist: `long` and `Integer`. With an `int` argument, `widenOrBox(long)` applies via *primitive widening* (`int` → `long`) right in the strict phase; boxing (`int` → `Integer`) is only considered in a later phase if no method applies in the strict phase. Thus `widenOrBox(primitive)` selects `long`.

With an argument that is already `Integer`, `widenOrBox(Integer)` matches directly and is chosen before needing unboxing plus widening. There is no rule like "always prefer wrapper overloads" or "always prefer primitive overloads".

**General ordering of overload resolution** per JLS:

1. Search applicable overloads by *strict invocation*: allows identity, primitive widening, reference widening, and certain corresponding conversions; does not yet use boxing/unboxing or variable-arity varargs invocation.
2. If no overload is applicable, search next by *loose invocation* (additionally allows boxing/unboxing with valid conversions).
3. If still none apply, consider varargs methods with variable arity.
4. Within the **first phase that has applicable methods**, choose the most specific method; if there is no unique choice, the call may be ambiguous and fail to compile.

Not every combination of widening, boxing, and varargs is convertible; consult the JLS when encountering complex overloads.

### 4.3. Generic results of `var` can change overload selection

This is the core point when the topic `var` intersects generics.

The lab declares:

```java
static String route(List<String> items) { return "List<String>"; }
static String route(Collection<?> items) { return "Collection<?>"; }
```

These two overloads are valid because after type erasure their signatures remain distinct (`List` and `Collection`).

**Case A — `var` with no-arg diamond:**

```java
var guessed = new ArrayList<>(); // ArrayList<Object>
route(guessed);                   // Collection<?>
```

With `var`, the left-hand side supplies no target type for `new ArrayList<>()`; here the type argument is inferred as `Object`. Because generics are **invariant**, `ArrayList<Object>` **is not** `List<String>`. The overload `route(List<String>)` does not apply; `route(Collection<?>)` applies.

**Case B — `var` from an under-constrained generic factory:**

```java
var empty = Collections.emptyList(); // List<Object>
route(empty);                         // Collection<?>
```

`emptyList()` is a `<T> List<T>` generic method with no arguments. With no target type on the left, the compiler infers `T=Object`. Calling `route(empty)` is therefore handled similarly to Case A.

**Case C — explicitly declaring the generic type:**

```java
List<String> typed = new ArrayList<>();
route(typed); // List<String>
```

`typed` has type `List<String>` at compile time. Both overloads apply, and `List<String>` is more specific than `Collection<?>`, so `route(List<String>)` is chosen.

**Case D — adding a type witness on the right-hand side of `var`:**

```java
var witness = Collections.<String>emptyList(); // List<String>
route(witness);                                 // List<String>
```

The `<String>` type witness supplies type info so the generic method returns `List<String>`, even though the left side still uses `var`.

**Case E — constructor receiving typed arguments:**

```java
var fromArgs = new ArrayList<>(List.of("A", "B")); // ArrayList<String>
route(fromArgs);                                   // List<String>
```

`List.of("A", "B")` has compatible type `List<String>`; the information comes from the **initializer**, so `ArrayList<String>` is inferred without needing a target type from the left.

### 4.4. Special point: passing `new ArrayList<>()` directly

Compare two calls right inside the lab:

```java
route(new ArrayList<>()); // List<String>

var guessed = new ArrayList<>();
route(guessed);           // Collection<?>
```

**Why does the same `new ArrayList<>()` expression behave differently?**

- When passed **directly** to `route(...)`, the diamond is an expression that can receive a **target type from the parameter context of a candidate overload**. The compiler can infer `ArrayList<String>` to match `route(List<String>)`, and this overload is more specific than `route(Collection<?>)`.
- When stored first into `var guessed`, the compiler already determined the standalone type `ArrayList<Object>`. In the later call, `guessed` is a variable with a fixed type, so the compiler does not go back and change its type argument to `String`.
- This is the difference between **type inference in an argument expression** and **type inference when initializing a `var` variable**. Do not interpret this as "`var` always picks the more general overload"; the outcome depends on the expression and overload signatures.

In real code, if the list holds `String`s by contract, the safe way is to write it explicitly: `List<String> list = new ArrayList<>();` or `var list = new ArrayList<String>();`. Do not rely on an outer overload to mask inferring the type argument as `Object`.

## 5. Return Type Is Not a Signal for Choosing an Overload

Add two overloads as in the lab:

```java
static String value(Object x) { return "Object"; }
static Integer value(String x) { return 7; }
```

The statement `var chosen = value("abc");` selects `value(String)` because the type of **argument `"abc"`** is `String`. Hence the type of `chosen` is `Integer` and its value is `7`.

The following case **intentionally does not compile**:

```java
String desired = value("abc"); // Error: Integer cannot be assigned to String.
```

The compiler **does not switch to `value(Object)`** just because that overload returns `String` matching the left-hand side. Overload selection is decided based on method name, argument types/expressions, formal parameters, applicability, and specificity — **not on the return type desired by the left-hand side**. Only after selection is result type conversion checked.

One distinction to note: for **a single generic call** whose result depends on a type variable, a target type from assignment can participate in inferring **type arguments of the already-chosen call**. That does not mean using a target type to switch to a different overload. With `var`, the initializer receives no target type from the declaration, so the generic result can be broader when argument information is missing.

## 6. `null` and Ambiguity Errors Between Overloads

The lab has three overloads: `which(Object)`, `which(String)`, `which(Integer)`.

```java
var typedNull = (String) null; // var infers String
Object objectNull = typedNull;
which(typedNull);              // String
which(objectNull);             // Object
```

Even though both values are `null` at runtime, their static types differ. `which(typedNull)` has argument type `String`, so it selects `which(String)`. `which(objectNull)` has argument type `Object`, so it only selects `which(Object)`.

The following two snippets **do not compile**:

```java
var untyped = null; // Invalid: var cannot infer a type from standalone null.
which(null);        // Invalid: ambiguous between which(String) and which(Integer).
```

With the `null` literal, both `String` and `Integer` can accept it, yet neither type is a subtype of the other. Having `which(Object)` as well does not resolve the ambiguity, because the two more specific overloads still lack a unique winner.

If you truly want to specify an overload, you can write `which((String) null)` or `which((Integer) null)`. Prefer this **only when there is clear domain meaning**; for potentially missing data, checking `null` early is usually better than creating ambiguous overloaded calls.

## 7. Major Limitation of Overloading with Generics: Type Erasure

The following snippet is **intentionally invalid; do not place it into the runnable program**:

```java
static void save(List<String> items) { }
static void save(List<Integer> items) { } // Name clash error.
```

After *type erasure*, both signatures become equivalent to `save(List)`, so Java does not allow declaring them as two separate overloads in the same class.

Conversely, the lab's valid example has:

```java
static String route(List<String> items) { return "List<String>"; }
static String route(Collection<?> items) { return "Collection<?>"; }
```

The erasures of the two parameters differ (`List` vs. `Collection`). Thus overload selection can depend on `List<String>` vs. `List<Object>` at **compile time**, while the JVM does not use erased generic type arguments to re-select overloads at runtime.

Do not design APIs with overloads distinguished solely by `List<String>`/`List<Integer>`; instead use distinct method names, distinct domain wrapper types, or a generic API with a clearly designed contract.

## 8. Overload Differs from Override and Runtime Dispatch

- **Overload**: methods with the same name and different parameter lists; the compiler decides **which signature** at the call site.
- **Override**: a subclass reimplements an instance method with the same signature; the JVM can select the **implementation** based on the receiver object's runtime type, after the method signature was already determined by the compiler.

`var` does not change the dynamic dispatch rules of overriding. The `pick`/`route` examples in the lab are all `static` methods, helping observe compile-time overload decisions without adding overriding into the mix.

If a `var` variable has an interface or superclass static type, available overloads at the call site are determined from that static type. The runtime object belonging to a subclass with extra overloads of its own does not make the compiler reconsider the compiled call's overload.

## 9. Common Errors and How to Handle Them

| Symptom | Cause | Fix |
| --- | --- | --- |
| `var xs = new ArrayList<>()` calls `Collection<?>` overload instead of `List<String>` | `xs` is `ArrayList<Object>`; generics are invariant. | Write `new ArrayList<String>()` or declare `List<String> xs`. |
| `var xs = Collections.emptyList()` fails to hit `List<String>` overload | `xs` has type `List<Object>` due to missing target and arguments. | `Collections.<String>emptyList()` or `List<String> xs = ...`. |
| `pick(object)` calls `Object` even though runtime object is a string | Compiler uses the static type of the argument. | Fix API or declare/check the right type early; avoid arbitrary casts. |
| `widenOrBox(primitive)` calls `long` instead of `Integer` | Primitive widening is considered in strict invocation before boxing. | Specify the desired signature clearly; if wrapper is truly needed, create `Integer.valueOf(...)`. |
| `which(null)` is reported as ambiguous | `String` and `Integer` are incomparable in specificity. | Avoid ambiguous overloads; use a clear target type when appropriate. |
| Expecting compiler to choose the overload returning the left-hand type | Return type does not decide overload selection. | Choose distinct names/parameter types; handle the chosen result type. |
| Two overloads `List<String>` and `List<Integer>` report name clash | Type erasure produces identical signatures. | Rename API, use wrapper types, or design a generic method. |
| Replacing an explicit declaration with `var` causes downstream build errors | Refactor accidentally changed the inferred generic type. | Inspect the type inferred by IDE/compiler; add generic type on the right. |

### API design guidance

Avoid forcing overly close overloads just to save method names. The overloads used in the lab were chosen to **explain the mechanics**. In project code, domain-descriptive names like `saveTextOrders`/`saveNumericOrders` are often easier to read and harder to mis-call than relying on a web of ambiguous generic overloads.

Also avoid placing overloads with completely different business behaviors under one identical name. API consumers should be able to predict logic from signatures, rather than reverse-engineering all overload resolution rules at every call.

## 10. Self-Practice Exercises (with Answers)

### Exercise 1 — Static type or runtime type?

Assuming `pick(Object)` and `pick(String)` as in the lab:

```java
Object value = "Hello";
var copy = value;
System.out.println(pick(copy));
System.out.println(pick((String) copy));
```

**Answer:** Prints `Object` then `String`. `copy` has static type `Object` because it takes the type from expression `value`. The cast `(String) copy` has static type `String` and succeeds when the runtime data is indeed a string.

### Exercise 2 — Diamond and generics

Predict the chosen overload names:

```java
var a = new ArrayList<>();
var b = new ArrayList<String>();
List<String> c = new ArrayList<>();
System.out.println(route(a));
System.out.println(route(b));
System.out.println(route(c));
```

**Answer:** `Collection<?>`, `List<String>`, `List<String>`, respectively. `a` has type argument `Object` due to no target, whereas `b`/`c` carry `String` from the constructor or explicit declaration.

### Exercise 3 — Empty generic method

Compare:

```java
var a = Collections.emptyList();
var b = Collections.<String>emptyList();
List<String> c = Collections.emptyList();
```

**Answer:** `a` has type `List<Object>`, while `b` and `c` are `List<String>`. With the lab's `route` overloads, `route(a)` selects `Collection<?>`, whereas `route(b)`/`route(c)` select `List<String>`.

### Exercise 4 — Boxing vs. widening

Given `widenOrBox(long)` and `widenOrBox(Integer)`:

```java
var first = 5;
var second = Integer.valueOf(5);
System.out.println(widenOrBox(first));
System.out.println(widenOrBox(second));
```

**Answer:** Prints `long` then `Integer`. For `int`, primitive widening applies in the strict phase; for `Integer`, the matching-type method applies directly.

### Exercise 5 — Can return type help selection?

Given `value(Object)` returning `String` and `value(String)` returning `Integer`, predict:

```java
var a = value("Java");
String b = value("Java");
```

**Answer:** The first line compiles and `a` is `Integer`; the second line fails to compile because `value(String)` was selected and returns `Integer`, which cannot be assigned to `String`. The compiler does not switch to `value(Object)` to match variable `b`.

### Exercise 6 — Java code called directly vs. via `var`?

```java
System.out.println(route(new ArrayList<>()));
var list = new ArrayList<>();
System.out.println(route(list));
```

**Answer:** Prints `List<String>` then `Collection<?>`. In the direct call, the candidate overload passes parameter context to the diamond. When stored in a `var` variable, the generic type was already fixed as `ArrayList<Object>`.

### Exercise 7 — Which are compile-time errors?

Examine the snippets below, **analyze only, do not paste into the lab file**:

```java
var nothing = null;
which(null);
static void store(List<String> x) { }
static void store(List<Integer> x) { }
```

**Answer:** `var nothing = null` lacks an initializer type; `which(null)` is ambiguous between `String` and `Integer`; the two `store` declarations clash in signature after erasure. To test the two `store` declarations separately, place them inside a valid class; they cannot coexist in the same class.

## 11. Checklist When Using `var` with Overloads in Projects

- [ ] Determine the actual static type of each `var` variable right at the declaration line.
- [ ] Explain clearly why Java chooses an overload: applicability, strict/loose/varargs phase, and specificity.
- [ ] Do not infer overloads from the runtime type of the argument object.
- [ ] Know that `var x = new ArrayList<>()` differs from `List<String> x = new ArrayList<>()` in generic type.
- [ ] Check under-constrained generic factories: `Collections.emptyList()`, `Optional.empty()`, etc.
- [ ] Distinguish a diamond expression as a direct argument from a diamond expression stored in `var`.
- [ ] Do not use an overload's return type as a criterion for overload selection.
- [ ] Do not declare overloads differing only in generic parameters erased by type erasure.
- [ ] Run `OverloadVarLab.java` on a maintained JDK, matching all 13 output lines exactly.
- [ ] When refactoring, add a type witness or explicit generic type if the inferred type widens to `Object`.

## 12. Practical Application

When replacing a declaration `List<Foo> x = new ArrayList<>();` with `var x = new ArrayList<>();`, treat it as a **static type** change, not merely syntactic shortening. Review every method call using `x`: which overloads still apply, which are excluded due to generic invariance, and is any type checking lost? If you only want to shorten the left-hand side while preserving the contract, use `var x = new ArrayList<Foo>();` or keep explicit `List<Foo>`. `Foo` here is an illustrative application type name.

For public APIs with overloads, choose signatures that are sufficiently distinct and meaningful, and test `null`, boxing, generic type inference, and superclass/interface calls. These behaviors are defined in the JLS and continue to apply in modern JDKs; they do not depend on using an outdated Java 10 runtime.

## Official Reference Documentation

- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): scope of `var` inference and initializers as standalone expressions.
- [Java SE 25 JLS §14.4.1 — Local Variable Declarators and Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4.1): local-variable type inference rules with `var`.
- [Java SE 25 JLS §15.12 — Method Invocation Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12): applicability, most specific, strict/loose/varargs ordering, and return type checking.
- [Java SE 25 JLS §15.9 — Class Instance Creation Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.9): diamond and type context of object creation expressions.
- [Java SE 25 JLS §4.6 — Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): why two overloads differing only in generic type arguments cause a name clash.
