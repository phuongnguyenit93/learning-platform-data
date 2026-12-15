# Java 10 – Hands-on Project: Comparing `var` Type Inference with Explicit Declarations

> **Context:** Java 10 → **Hands-on Project** → **Comparing `var` Type Inference with Explicit Declarations**. The *local variable type inference* feature has existed since **Java 10 (JEP 286)** and remains useful on modern JDKs. This hands-on lesson places both styles side by side and analyzes **static type, generic inference, overload resolution, null/lambda, readability, and API boundaries**. The code was tested with **`javac --release 10` and `javac --release 17`** on Zulu OpenJDK 24.0.2. Java 10 here serves as the language baseline, **not a recommendation to deploy JDK 10, which no longer receives security support**.

## 1. Objectives

After this lesson, you can:

1. Understand that `var` is **compile-time local variable type inference**, not dynamic typing.
2. Compare the static type of a `var` variable against an explicitly typed variable with the same initializer.
3. Recognize that explicit types such as `List<String>`/`Map<String,Integer>` preserve the **interface contract**, whereas `var` may infer a concrete class.
4. Analyze why `var xs = new ArrayList<>()` infers `ArrayList<Object>` without a suitable target type.
5. Understand generic factory methods and type witnesses for `Collections.emptyList()`, `List.of()`, and `Optional.empty()`.
6. Demonstrate that overload resolution can change even when the runtime object stays the same.
7. Determine the type of numeric literals, conditional expressions, arrays, null-casts, and anonymous classes.
8. Use `var` validly in blocks, classic/enhanced `for` loops, and try-with-resources.
9. Understand that `final var` does not make an object immutable.
10. Distinguish Java 10 local variable inference from the `(var x) -> ...` syntax in lambda parameters introduced in **Java 11**.
11. Identify invalid `var` declarations and fix them with explicit types or initializers.
12. Compile a complete program, read verified stdout, and perform refactoring exercises.

**Principle:** `var` **only omits the type written on the left-hand side**, while the compiler still assigns the variable a **deterministic static type from the initializer**. Replacing `Object value = "a"` with `var value = "a"` can change the static type from `Object` to `String`; therefore, **not every substitution of an explicit type with `var` is type-neutral**.

## 2. Is `var` a Data Type?

No. Java 10 has a **restricted type name** `var` recognized by the compiler at permitted local variable declaration sites. It is not a `java.lang.Var` class and does not turn Java into a dynamically typed language.

~~~java
String message = "hello";
var sameMessage = "hello"; // compiler infers String
~~~

Both variables have the same static type `String`. An incompatible assignment:

~~~java
var number = 42;   // int
// number = "42";  // DOES NOT COMPILE: int cannot accept String
~~~

After the declaration, the compiler checks every assignment and method call against the known static type. Subsequent assignments **are not used to re-infer the type**.

### 2.1. Type-Neutral and Non-Type-Neutral Examples

| Explicit version | Version using `var` | Same type? |
| --- | --- | --- |
| `String x = "A";` | `var x = "A";` | Yes, String |
| `int x = 1;` | `var x = 1;` | Yes, int |
| `double x = 1.0;` | `var x = 1.0;` | Yes, double |
| `long x = 1L;` | `var x = 1L;` | Yes, long |
| `int[] x = new int[]{1,2};` | `var x = new int[]{1,2};` | Yes, int[] |
| `Object x = "A";` | `var x = "A";` | No, Object vs String |
| `List<String> x = new ArrayList<String>();` | `var x = new ArrayList<String>();` | No, List vs ArrayList |
| `List<String> x = new ArrayList<>();` | `var x = new ArrayList<>();` | No, List<String> vs ArrayList<Object> |
| `List<String> x = Collections.emptyList();` | `var x = Collections.emptyList();` | No, List<String> vs List<Object> |

To refactor, compare the **actual static types**, rather than just checking whether the printed output looks the same.

## 3. Case 1 – Literals and Primitive Types

~~~java
int explicitInt = 10;
var inferredInt = 10; // int

long explicitLong = 10;
var inferredLong = 10L; // long

double explicitDouble = 1.0;
var inferredDouble = 1.0; // double

float explicitFloat = 1.0f;
var inferredFloat = 1.0f; // float
~~~

`long explicitLong = 10;` assigns an int literal to long via **widening conversion** based on the target type; `var inferredInt = 10;` has no long target, so it keeps the static type int.

| Initializer | Type of `var` |
| --- | --- |
| `10` | int |
| `10L` | long |
| `2.5` | double |
| `2.5f` | float |
| `true` | boolean |
| `'a'` | char |
| `"a"` | String |
| `new int[]{3, 5}` | int[] |

### 3.1. Impact on Method Overloading

~~~java
static String overload(int value) { return "int"; }
static String overload(long value) { return "long"; }
~~~

If declared as `long value = 10;`, the compiler selects `overload(long)`; if changed to `var value = 10;`, the compiler selects `overload(int)`. To keep the long type with `var`, use `var value = 10L;`.

Therefore, two variables both displaying `10` are **not enough** to prove they have the same type.

### 3.2. Conditional Expression

~~~java
var choice = true ? 1 : 2L; // long
~~~

The type of the entire conditional expression is determined at compile time according to numeric promotion; it **does not** choose a type depending on which branch executes at runtime. With the two overloads above, `overload(choice)` returns `long`.

## 4. Case 2 – Interface Type vs. Concrete Class

~~~java
List<String> names = new ArrayList<String>();
var names2 = new ArrayList<String>();
~~~

The first snippet has static type `List<String>`, while the second has `ArrayList<String>`. Even though the runtime objects are both ArrayList, the first variable preserves the **interface abstraction**, whereas the second depends on the concrete class.

~~~java
List<String> names = new ArrayList<String>();
names = new LinkedList<String>(); // Valid
~~~

Whereas:

~~~java
var names2 = new ArrayList<String>();
// names2 = new LinkedList<String>(); // DOES NOT COMPILE
~~~

The compiler does not automatically infer the `List` interface "because from a design standpoint it is the cleanest interface." It infers the type of the initializer, which here is `ArrayList<String>`.

**When to use an explicit declaration?** When you want to swap implementations, reduce coupling, or express a contract such as `List`/`Map`/`Set`.

**When is `var` appropriate?** When the constructor already provides enough information, the concrete type is intentional, and removing the redundant type improves readability.

## 5. Case 3 – Diamond `<>` Can Easily Lose the Generic Type

This is a key pitfall of this lesson.

### 5.1. With a Target Type

~~~java
List<String> names = new ArrayList<>();
names.add("Lan");
// names.add(10); // DOES NOT COMPILE
~~~

The compiler receives the target type `List<String>` on the left-hand side and infers the constructor generic parameter as `String`.

### 5.2. Using `var` Without Type Arguments

~~~java
var names = new ArrayList<>();
names.add("Lan");
names.add(10); // VALID: static type ArrayList<Object>
~~~

In this case, `var` does not supply a `String` target as an explicit declaration does. The type is inferred as **`ArrayList<Object>`**. The compiler **does not inspect `add` statements on subsequent lines** to narrow it back to `String`.

A `var` version that preserves the String type:

~~~java
var names = new ArrayList<String>();
~~~

A version that preserves abstraction:

~~~java
List<String> names = new ArrayList<>();
~~~

### 5.3. Same Issue with Map

~~~java
Map<String, Integer> explicit = new HashMap<>();
explicit.put("one", 1);
~~~

but:

~~~java
var inferred = new HashMap<>();
inferred.put("one", 1);
inferred.put(2, "two"); // VALID: HashMap<Object,Object>
~~~

If you want exact type arguments:

~~~java
var inferred = new HashMap<String, Integer>();
~~~

**Do not** settle for an inferred `Object` type out of convenience when the business contract requires `String`/`Integer`.

### 5.4. Generic Invariance

~~~java
var values = new ArrayList<>();
List<String> strings = values; // DOES NOT COMPILE
~~~

`values` has type `ArrayList<Object>`. Java does not treat `List<Object>` as a subtype of `List<String>`; if this were allowed, type safety would be lost. Choose an appropriate explicit type or constructor type arguments at the declaration instead of using an unchecked cast to hide mistakes.

## 6. Case 4 – Generic Factories and Target Typing

~~~java
List<String> explicit = Collections.emptyList();
var inferred = Collections.emptyList();
~~~

With an explicit declaration, `Collections.emptyList()` receives the target type `List<String>` and infers the generic argument String. When using `var`, the expression has no such target, so it typically infers `List<Object>` in this case.

A way to verify:

~~~java
static int countStrings(List<String> values) {
    return values.size();
}
static int countObjects(List<Object> values) {
    return values.size();
}
~~~

~~~java
List<String> first = Collections.emptyList();
var second = Collections.emptyList();

countStrings(first); // Valid
countObjects(second); // Valid
// countStrings(second); // Does not compile
~~~

Using `var` with a type witness:

~~~java
var empty = Collections.<String>emptyList();
~~~

or keep the explicit version because it states the intent more clearly:

~~~java
List<String> empty = Collections.emptyList();
~~~

### 6.1. Other Factories

~~~java
var list = List.of();              // typically List<Object> in this context
var absent = Optional.empty();     // typically Optional<Object>
~~~

Whereas:

~~~java
List<String> list = List.of();
Optional<String> absent = Optional.empty();
~~~

or:

~~~java
var list = List.<String>of();
var absent = Optional.<String>empty();
~~~

all supply the `String` type argument.

`var list = List.of("A", "B");` has type information from its arguments and therefore infers `List<String>`. The unmodifiable collection comes from the contract of `List.of`/`List.copyOf`, **not from `var`**.

## 7. Case 5 – Overload Resolution Can Change Behavior

Two overloads:

~~~java
static String pick(Object value) { return "Object"; }
static String pick(String value) { return "String"; }
~~~

Two variables:

~~~java
Object explicit = "java";
var inferred = "java";
~~~

The runtime value of both is `String`, but the static types are `Object` and `String`. Therefore `pick(explicit)` selects `pick(Object)`, while `pick(inferred)` selects `pick(String)`.

### 7.1. Verified Standalone Runnable Example

Save `OverloadStaticTypes.java`:

~~~java
public class OverloadStaticTypes {
    static String pick(Object value) { return "Object"; }
    static String pick(String value) { return "String"; }

    public static void main(String[] args) {
        Object explicitGeneral = "java";
        var inferredSpecific = "java";
        System.out.println("explicit-overload=" + pick(explicitGeneral));
        System.out.println("var-overload=" + pick(inferredSpecific));
        System.out.println("same-runtime-class=" +
                (explicitGeneral.getClass() == inferredSpecific.getClass()));
    }
}
~~~

~~~bash
javac --release 10 -encoding UTF-8 OverloadStaticTypes.java
java OverloadStaticTypes
~~~

Verified stdout:

~~~text
explicit-overload=Object
var-overload=String
same-runtime-class=true
~~~

This is **overloading selecting the signature at compile time**, not overriding/dynamic dispatch. When reviewing a change from `Object x` to `var x`, you must check downstream overloads even if the code still compiles.

## 8. Case 6 – `null` Literal and Casts

~~~java
String name = null; // Valid
// var name = null; // Does not compile
~~~

A bare `null` literal initializer does not provide a valid static type for local-variable inference.

You can supply a type with a cast:

~~~java
var name = (String) null; // Valid, infers String
~~~

However, declaring `String name = null;` is usually more readable. Once a `var` variable has a reference type, it can still be assigned `null` if it is not `final`:

~~~java
var name = "A"; // String
name = null;    // Valid
~~~

`var` does not enforce a non-null contract.

## 9. Case 7 – Array Literals

~~~java
int[] values = {1, 2};         // Valid
// var values = {1, 2};        // Does not compile
var values = new int[]{1, 2};  // Valid, type int[]
~~~

The `{1, 2}` form requires a target array type; the `new int[]{1, 2}` expression already carries a type. If you want to keep the short `{...}` syntax, use an explicit `int[]` declaration.

## 10. Case 8 – Lambda Expressions and Method References

A lambda expression requires a **target functional interface**.

~~~java
Predicate<String> isShort = s -> s.length() < 4;
~~~

But:

~~~java
// var isShort = s -> s.length() < 4; // Does not compile
~~~

A version with a cast is valid:

~~~java
var isShort =
        (Predicate<String>) s -> s.length() < 4;
~~~

Still, `Predicate<String> isShort = ...` usually expresses the contract more clearly.

The same applies to method references:

~~~java
ToIntFunction<String> length = String::length;
// var length = String::length; // Does not compile, missing target
~~~

### 10.1. `var` in Lambda Parameters Is from Java 11, Not Java 10

~~~java
Predicate<String> nonempty = (var s) -> !s.isEmpty();
~~~

This is **Java 11 / JEP 323** syntax, not an original Java 10 feature. Experiment: `javac --release 10` rejects this lambda parameter `var`, whereas `javac --release 17` compiles it successfully.

Do not mix lambda parameter declaration styles; for example, `(var x, y)` or `(var x, String y)` is invalid. And having `var` inside lambda parameters also **does not** permit bare `var f = x -> ...;`.

## 11. Case 9 – `final var` and Mutability

~~~java
final List<String> explicit = new ArrayList<>();
final var inferred = new ArrayList<String>();

explicit.add("a"); // Valid
inferred.add("b"); // Valid

// inferred = new ArrayList<>(); // Does not compile, final reference
~~~

`final` forbids **reassigning the local variable**, not mutating the referenced object. `var` does not turn an `ArrayList` into an immutable collection. To get an unmodifiable list, use APIs like `List.copyOf`/`List.of` under the appropriate preconditions; that is a different **API contract**.

## 12. Case 10 – Loops and try-with-resources

In Java 10, `var` is allowed in the appropriate local declaration forms.

Classic `for`:

~~~java
int sum = 0;
for (var i = 0; i < 3; i++) {
    sum += i;
}
System.out.println(sum); // 3
~~~

Enhanced `for`:

~~~java
Map<String, Integer> data = Map.of("only", 7);
for (var entry : data.entrySet()) {
    System.out.println(entry.getKey() + ":" + entry.getValue());
}
~~~

In the example above, `entry` infers `Map.Entry<String,Integer>`; output is `only:7`.

Try-with-resources:

~~~java
try (var reader = new StringReader("ok")) {
    System.out.println((char) reader.read()); // o
}
~~~

`reader` infers `StringReader` and is still closed when exiting the `try` block. Resource closing and checked exception handling do not change when using `var`.

## 13. Case 11 – Anonymous Classes Retain Their Concrete Type

~~~java
var anonymous = new Object() {
    String label() { return "anonymous-member"; }
};
System.out.println(anonymous.label());
~~~

The compiler can infer the anonymous class type, allowing the new `label()` method to be called through the local variable.

If written as:

~~~java
Object anonymous = new Object() {
    String label() { return "anonymous-member"; }
};
// anonymous.label(); // Does not compile: Object does not have label()
~~~

then the explicit static type `Object` hides that member. This is a **change in the accessible static API**, not `var` enabling dynamic method invocation at runtime. Do not design public APIs around anonymous class methods just to take advantage of `var`.

## 14. Declaration-Site Restrictions to Know

| Code | Valid? | Why |
| --- | --- | --- |
| `var x = 1;` | Yes | `int` initializer |
| `var x = null;` | No | Null literal cannot infer a type |
| `var x;` | No | Missing initializer |
| `var a = 1, b = 2;` | No | Compound `var` declaration |
| `var x = {1, 2};` | No | Array shorthand lacks a target type |
| `var x = new int[]{1,2};` | Yes | Expression has type `int[]` |
| `var x = x;` | No | Self-reference in initializer |
| `var a[] = new int[2];` | No | Bracket pairs after the name are not allowed |
| `class C { var x = 1; }` | No | Field types cannot use `var` |
| `void f(var x){}` | No | Method parameter types cannot use `var` |
| `var f(){return 1;}` | No | Return types cannot use `var` |
| `var p = s -> true;` | No | Bare lambda lacks a target |
| `var p = String::length;` | No | Bare method reference lacks a target |
| `final var x = new ArrayList<String>();` | Yes | Final local `var` |
| `for(var e : list)` | Yes | Enhanced `for` infers element type |
| `try(var r = new StringReader("x"))` | Yes | `AutoCloseable` resource has a clear type |

**Note:** The error lines are examples for studying the compiler; **do not copy them into the runnable file** below.

### 14.1. No Backward Inference from Later Statements

~~~java
var items = new ArrayList<>();
items.add("A");
items.add("B");
~~~

The type remains `ArrayList<Object>`; it does not become `ArrayList<String>`.

### 14.2. Public API Boundaries Require Clear Types

Fields, method parameters, and return types must have explicit types:

~~~java
private List<String> names;

public List<String> findNames() {
    return List.copyOf(names);
}

public void replaceNames(List<String> next) {
    names = List.copyOf(next);
}
~~~

The snippet above shows **illustrative members of a class**, not a standalone file. The clarity of an API contract should not be replaced by local `var` inference.

## 15. Complete Hands-on Program: `VarVsExplicitDemo.java`

Save the exact file `VarVsExplicitDemo.java`. The program compiled successfully with `--release 10` and `--release 17`, producing the stable output below.

~~~java
import java.io.StringReader;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Predicate;

public final class VarVsExplicitDemo {
    static String overload(int value) { return "int"; }
    static String overload(long value) { return "long"; }
    static int countStringList(List<String> values) { return values.size(); }
    static int countObjectList(List<Object> values) { return values.size(); }

    public static void main(String[] args) throws Exception {
        int explicitInt = 10;
        var inferredInt = 10;
        long explicitLong = 10;
        var inferredLong = 10L;
        System.out.println("explicit-int-overload=" + overload(explicitInt));
        System.out.println("var-int-overload=" + overload(inferredInt));
        System.out.println("explicit-long-overload=" + overload(explicitLong));
        System.out.println("var-long-overload=" + overload(inferredLong));

        List<String> explicitStrings = new ArrayList<>();
        var concreteStrings = new ArrayList<String>();
        explicitStrings.add("a");
        concreteStrings.add("b");
        System.out.println("explicit-list-type-size=" + countStringList(explicitStrings));
        System.out.println("var-typed-list-size=" + countStringList(concreteStrings));

        var broadList = new ArrayList<>();
        broadList.add("text");
        broadList.add(42);
        System.out.println("var-diamond-object-list=" + countObjectList(broadList));
        List<String> contextualList = new ArrayList<>();
        contextualList.add("typed");
        System.out.println("explicit-diamond-string-list=" +
                countStringList(contextualList));

        Map<String, Integer> explicitMap = new HashMap<>();
        var specificMap = new HashMap<String, Integer>();
        var broadMap = new HashMap<>();
        explicitMap.put("one", 1);
        specificMap.put("two", 2);
        broadMap.put("three", 3);
        broadMap.put(4, "four");
        System.out.println("explicit-map-size=" + explicitMap.size());
        System.out.println("var-specific-map-size=" + specificMap.size());
        System.out.println("var-diamond-map-size=" + broadMap.size());

        List<String> targetedEmpty = Collections.emptyList();
        var inferredEmpty = Collections.emptyList();
        System.out.println("explicit-generic-empty=" + countStringList(targetedEmpty));
        System.out.println("var-generic-empty=" + countObjectList(inferredEmpty));

        final var finalReference = new ArrayList<String>();
        finalReference.add("mutable");
        System.out.println("final-var-mutable-object=" + finalReference.size());

        var anonymous = new Object() {
            String label() { return "anonymous-member"; }
        };
        System.out.println("anonymous-access=" + anonymous.label());

        var choice = true ? 1 : 2L;
        System.out.println("conditional-overload=" + overload(choice));
        var nullableString = (String) null;
        System.out.println("cast-null-accepted=" + (nullableString == null));

        int sum = 0;
        for (var i = 0; i < 3; i++) { sum += i; }
        System.out.println("for-index-sum=" + sum);
        for (var entry : Map.of("only", 7).entrySet()) {
            System.out.println("foreach-entry=" + entry.getKey() + ":" +
                    entry.getValue());
        }
        try (var reader = new StringReader("ok")) {
            System.out.println("resource-first-char=" + (char) reader.read());
        }

        Predicate<String> explicitlyTypedLambda = s -> s.startsWith("a");
        var inferredFromCast = (Predicate<String>) s -> s.startsWith("a");
        System.out.println("explicit-lambda=" +
                explicitlyTypedLambda.test("abc"));
        System.out.println("var-lambda-cast=" + inferredFromCast.test("abc"));

        var ints = new int[] {3, 5};
        System.out.println("array-element-sum=" + (ints[0] + ints[1]));
        var immutable = List.copyOf(explicitStrings);
        System.out.println("copyof-size=" + immutable.size());
    }
}
~~~

### 15.1. Build Targeting Java 10

~~~bash
mkdir -p out10
javac --release 10 -encoding UTF-8 -d out10 VarVsExplicitDemo.java
javap -verbose -classpath out10 VarVsExplicitDemo
java -cp out10 VarVsExplicitDemo
~~~

On the tested JDK 24, `javap` confirms:

~~~text
minor version: 0
major version: 54
~~~

Class-file major version 54 is the **Java 10** target. `--release 10` does not change the actual compiler version and does not prove the code was tested on a real Java 10 runtime.

### 15.2. Build Targeting Java 17

~~~bash
mkdir -p out17
javac --release 17 -encoding UTF-8 -d out17 VarVsExplicitDemo.java
javap -verbose -classpath out17 VarVsExplicitDemo
java -cp out17 VarVsExplicitDemo
~~~

Verified header:

~~~text
minor version: 0
major version: 61
~~~

To claim compatibility with a Java 17 runtime, run tests on an actual Java 17 runtime. A class major version 61 result verifies the **bytecode target**, not a substitute for integration tests.

### 15.3. Exact Verified Stdout

~~~text
explicit-int-overload=int
var-int-overload=int
explicit-long-overload=long
var-long-overload=long
explicit-list-type-size=1
var-typed-list-size=1
var-diamond-object-list=2
explicit-diamond-string-list=1
explicit-map-size=1
var-specific-map-size=1
var-diamond-map-size=2
explicit-generic-empty=0
var-generic-empty=0
final-var-mutable-object=1
anonymous-access=anonymous-member
conditional-overload=long
cast-null-accepted=true
for-index-sum=3
foreach-entry=only:7
resource-first-char=o
explicit-lambda=true
var-lambda-cast=true
array-element-sum=8
copyof-size=1
~~~

### 15.4. Evidence for the Comparisons

- `explicit-int-overload` and `var-int-overload`: both `int`.
- `explicit-long-overload` and `var-long-overload`: both `long`.
- `explicit-list-type-size` and `var-typed-list-size`: both forms remain compatible with a method accepting `List<String>`, but their static types `List`/`ArrayList` differ.
- `var-diamond-object-list=2`: accepts `String` and `Integer`, type `ArrayList<Object>`.
- `explicit-diamond-string-list=1`: target type `List<String>` protects the generic constraint.
- `var-diamond-map-size=2`: `HashMap<Object,Object>` accepts keys/values of different types.
- `explicit-generic-empty` and `var-generic-empty`: both size 0, but different static generic types.
- `final-var-mutable-object=1`: `final` does not make the object immutable.
- `anonymous-access`: the anonymous class type is preserved enough to invoke the method.
- `conditional-overload=long`: conditional expression has type `long`.
- `cast-null-accepted=true`: cast gives an explicit type for inference.
- `for-index-sum`, `foreach-entry`, `resource-first-char`: three valid locations for `var`.
- `explicit-lambda` and `var-lambda-cast`: lambdas have a functional-interface target.
- `array-element-sum`: the `new int[]` initializer infers `int[]`.
- `copyof-size`: `List.copyOf` keeps the API unmodifiable, unrelated to whether the variable is written with `var`.

Stdout does not print `HashMap` iteration order, avoiding reliance on unguaranteed ordering.

## 16. Twelve Verified Compile-Negative Tests

Each snippet below **intentionally fails to compile** and was checked individually with `javac --release 10`; do not paste them into the program in Section 15. The cases:

### 16.1. Null or Missing Initializer

~~~java
class Null {
    void test() {
        var x = null; // COMPILE ERROR
    }
}
~~~

~~~java
class NoInitializer {
    void test() {
        var x; // COMPILE ERROR
    }
}
~~~

### 16.2. Compound, Array Shorthand, Self-Reference

~~~java
class Compound {
    void test() {
        var x = 1, y = 2; // COMPILE ERROR
    }
}
~~~

~~~java
class ArrayLiteral {
    void test() {
        var x = {1, 2}; // COMPILE ERROR
    }
}
~~~

~~~java
class SelfReference {
    void test() {
        var x = x; // COMPILE ERROR
    }
}
~~~

### 16.3. Missing Target for Lambda or Method Reference

~~~java
class LambdaWithoutTarget {
    void test() {
        var f = (String s) -> s.length(); // COMPILE ERROR
    }
}
~~~

~~~java
class MethodRefWithoutTarget {
    void test() {
        var f = String::length; // COMPILE ERROR
    }
}
~~~

### 16.4. Field, Method Parameter, Return Type

~~~java
class VarField {
    var value = 10; // COMPILE ERROR
}
~~~

~~~java
class VarParam {
    void test(var value) {} // COMPILE ERROR
}
~~~

~~~java
class VarReturn {
    var test() { return 10; } // COMPILE ERROR
}
~~~

### 16.5. Assigning Incompatible Generic Type After `var`

~~~java
import java.util.*;
class DiamondMismatch {
    void test() {
        var xs = new ArrayList<>();
        List<String> text = xs; // COMPILE ERROR
    }
}
~~~

~~~java
import java.util.*;
class EmptyListMismatch {
    void test() {
        var xs = Collections.emptyList();
        List<String> text = xs; // COMPILE ERROR
    }
}
~~~

All 12 cases were rejected by the compiler as expected. Diagnostic wording varies by `javac` version and locale, so check for a **non-zero exit code**, rather than matching exact error text verbatim.

### 16.6. Compiling `var` Lambda Parameters by Release

~~~java
import java.util.function.Predicate;
class LambdaVar11 {
    Predicate<String> predicate = (var s) -> s.length() > 1;
}
~~~

Verified: `javac --release 10` fails, while `javac --release 17` succeeds, matching JEP 323 (Java 11). This is a version difference to note explicitly, not a "usage of `var` invalid on every JDK."

## 17. Code Review Guidelines: `var` or Explicit?

**Prefer `var` when:**

- The initializer makes the type obvious: `var amount = 10L;`, `var file = Path.of("a.txt");`.
- The constructor states full generic arguments and the concrete type is genuinely needed: `var map = new HashMap<String, Integer>();`.
- A loop or resource has a long type whose source is clear: `for (var entry : map.entrySet())`, `try (var reader = ...)`.
- The variable name conveys the meaning and repeating the static type adds no value.
- It does not unintentionally alter static abstraction, generic constraints, or overload semantics.

**Prefer explicit declarations when:**

- You want an interface contract: `List<String> data = new ArrayList<>();`.
- A generic factory needs a target type: `List<String> empty = Collections.emptyList();`.
- An initializer like `process()` does not let the reader easily infer the type.
- A supertype is needed to allow assigning a different implementation or intentionally selecting an overload.
- A lambda or method reference needs a functional-interface target type.
- The type matters at API boundaries or during code review.

There is no rule that "fewer characters is cleaner"; the OpenJDK Amber style guide emphasizes **type clues, readability, and the human reader**.

## 18. Safe Refactoring Workflow

1. Note the old static type, such as `List<String>`.
2. Determine the initializer's type in a **standalone context** when switching to `var`.
3. Check whether diamond `<>` or a generic factory relied on the old target type.
4. If the new type differs, decide whether that change is intentional.
5. Check downstream overloads, assignments, and method calls that use the variable.
6. Keep the explicit type if it guards an abstraction or module interface.
7. If `var` is beneficial, add type arguments on the constructor or method where needed.
8. Compile for the right target with `javac --release`.
9. Run tests, especially when overloads or generic behavior may differ.
10. Re-review the variable name and how easily the initializer's type can be deduced.

### 18.1. Type-Neutral Refactor Example

~~~java
String title = "Java";
~~~

to:

~~~java
var title = "Java";
~~~

Same static type `String`; a safe local refactor if the code style permits it.

### 18.2. Non-Type-Neutral Refactor Example

~~~java
List<String> names = new ArrayList<>();
~~~

to:

~~~java
var names = new ArrayList<>();
~~~

changes the type to `ArrayList<Object>` in this context. This can introduce a bug where the compiler accepts broader code than intended, allowing `Integer` elements to be inserted without rejection.

### 18.3. Overload Case Without a Compiler Warning

~~~java
Object value = "java";
pick(value);
~~~

changed to:

~~~java
var value = "java";
pick(value);
~~~

may select a different overload while **still compiling successfully**. This is why unit tests are more valuable than compile checks alone for some refactors.

## 19. Application Scenarios Requiring Careful Thought

### 19.1. Repository/Service Method Returns

~~~java
static List<String> loadNames() {
    return List.of("Lan", "Mai");
}
~~~

Both:

~~~java
List<String> names = loadNames();
var names2 = loadNames();
~~~

have static type **`List<String>`**, because the method invocation has an explicit static return type. `var` does not infer a "runtime concrete type" from inside the method implementation. When the method name and return semantics are clear, `var` is often reasonable.

### 19.2. Abstraction and Swapping Implementations

If code needs to switch from `ArrayList` to `LinkedList` without editing other lines, explicit `List<String>` is the right choice. If `var` infers concrete `ArrayList`, the ability to swap implementations can be narrowed.

### 19.3. Naming Variables When Using `var`

Compare:

~~~java
var x = service.compute();
~~~

with:

~~~java
ResultSummary summary = service.compute();
~~~

The explicit version clarifies type information even when `compute()` is vague. If the method and variable are renamed for richer semantics, `var summary = service.createSummary();` may be clear enough. **Consider the real context** rather than forcing `var` everywhere.

### 19.4. Type Declarations Provide Local Type-Checking

~~~java
List<String> names = repository.load();
~~~

If `load()` returns an incompatible type, the compiler rejects it immediately at the declaration. `var names = repository.load();` might accept a "broader" or unintended type, causing errors to surface farther away or go unnoticed if the code only calls general APIs. An explicit type is sometimes useful **documentation and a compile-time assertion**.

## 20. Exercises with Solutions

**Q1.** Does `var` switch Java to dynamic typing? — **No**, the type is inferred at compile time.

**Q2.** Is `var n = 1` an `int` or a `long`? — **`int`**.

**Q3.** How to use `var` and get a `long` literal? — `var n = 1L;`.

**Q4.** Do `long n = 1;` and `var n = 1;` have the same type? — **No**, `long` and `int` respectively.

**Q5.** What is the type of `var xs = new ArrayList<>()`? — `ArrayList<Object>` in a context with no other target.

**Q6.** What is the type of `List<String> xs = new ArrayList<>()`? — `List<String>`, with the constructor inferring the generic `String`.

**Q7.** What is the type of `var xs = new ArrayList<String>()`? — `ArrayList<String>`.

**Q8.** Why does `List<String> xs = varListOfObject` fail? — Generic invariance: `List<Object>` is not a `List<String>`.

**Q9.** What is the type of `var xs = Collections.emptyList()`? — `List<Object>` in the example.

**Q10.** How to use `var` with an empty `List` of `String`? — `Collections.<String>emptyList()`.

**Q11.** Do `Object x = "A"` and `var x = "A"` have the same type? — **No**, `Object` vs `String`.

**Q12.** Why can those two variables call different overloads? — Overloads are selected based on static type.

**Q13.** Does `var x = null` compile? — **No**.

**Q14.** Does `var x = (String)null` compile? — **Yes**, though it is usually less clear than `String x = null`.

**Q15.** Does `var x = {1,2}` compile? — **No**; requires `new int[]{1,2}` or an explicit `int[]`.

**Q16.** Does a bare lambda `var p = x -> ...` compile? — **No**, it requires a functional-interface target.

**Q17.** Is `(var x) -> ...` Java 10 or Java 11? — **Java 11**, JEP 323.

**Q18.** Does `final var list` make the object immutable? — **No**, it only prevents reassigning the variable.

**Q19.** Is `for (var i=0;...)` valid? — **Yes**.

**Q20.** Is `for (var entry : map.entrySet())` valid? — **Yes**.

**Q21.** Is `try (var r = new StringReader("x"))` valid? — **Yes**, the resource type is clear.

**Q22.** Can `var` be used as a method return type? — **No**.

**Q23.** Can `var` be used for class fields or method parameters? — **No**.

**Q24.** Can `var anonymous = new Object(){ String f(){return "a";}};` call `f`? — **Yes**, the anonymous type is inferred.

**Q25.** What is the type of `var x = true ? 1 : 2L`? — **`long`**.

**Q26.** Does `var` re-infer its type from assignments after declaration? — **No**.

**Q27.** Why can `List<String> xs = ...` be better than `var`? — It expresses the abstraction/interface and provides a clear target type.

**Q28.** Does compiling cleanly after a refactor guarantee behavior is preserved? — **Not necessarily**; overload selection may have changed.

## 21. Practical Checklist Before Finalizing a Refactor

- [ ] Accurately determined the inferred type from the initializer.
- [ ] Compared static types of the old and new declarations.
- [ ] Evaluated whether the abstraction/interface still matches intent.
- [ ] Checked diamond `<>` and generic factories that require a target type.
- [ ] Checked overloads, assignments, and generic method arguments.
- [ ] Checked suffixes of primitive literals and conditional expressions.
- [ ] Did not use `var` on fields, method parameters, or return types.
- [ ] No bare `null`, lambda, method reference, or array shorthand.
- [ ] No multiple variable declarators or self-reference in `var`.
- [ ] Understood that `final var` does not make an object immutable.
- [ ] Distinguished Java 10 `var` from Java 11 lambda-parameter `var`.
- [ ] Verified types and variable names are clear to readers.
- [ ] Compiled and ran tests on the appropriate JDK/runtime.
- [ ] Separated intentional compile-error examples from runnable programs.
- [ ] Did not introduce obsolete Java syntax/flags in place of current knowledge.

## 22. Official Current References

1. [OpenJDK JEP 286 – Local-Variable Type Inference](https://openjdk.org/jeps/286): goals, mechanism, allowed sites, and conditions in Java 10.
2. [Oracle Java SE 17 – Local Variable Type Inference](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html): syntax and applicable style guidance.
3. [Java SE 25 JLS `14.4 – Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4): rules for initializers, array shorthand, multiple declarators, and self-references.
4. [OpenJDK Amber – Style Guidelines for Local Variable Type Inference](https://openjdk.org/projects/amber/guides/lvti-style-guide): readability/type clues and choosing between `var` and explicit types.
5. [OpenJDK JEP 323 – Local-Variable Syntax for Lambda Parameters](https://openjdk.org/jeps/323): Java 11 `(var x) -> ...` syntax.
6. [Java SE 25 JLS `15 – Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html): overload resolution, poly expressions, and conditional types.
7. [Java SE 25 JLS `5 – Conversions and Contexts](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html): assignment/widening contexts and conversions.
8. [Oracle Java SE 17 – javac](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html): `--release` compilation and diagnostics.
9. [Oracle Java SE 17 – javap](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javap.html): class-file inspection.
10. [Java SE 17 – Collections.emptyList](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collections.html#emptyList()): generic factory.
11. [Java SE 17 – List](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html): `List.of` and `List.copyOf`.
12. [Java SE 17 – ArrayList](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ArrayList.html): concrete generic list implementation.
13. [Java SE 17 – HashMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/HashMap.html): concrete generic map implementation.
14. [Java SE 17 – Predicate](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/Predicate.html): lambda target.

**Summary:** Use `var` to reduce repetitive type noise when the initializer is already clear and the inferred static type is the desired type. If an explicit declaration preserves an interface, provides a target for a generic factory or diamond, or determines overload selection, replacing it with `var` can change compile-time behavior. Choose between **`var` and explicit types based on type safety, clarity, abstraction, and tests**, not minimum character count.
