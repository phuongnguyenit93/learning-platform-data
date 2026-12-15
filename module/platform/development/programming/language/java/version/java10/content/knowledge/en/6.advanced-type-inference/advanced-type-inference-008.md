# Limitations on `var` Type Inference from How a Variable Will Be Used

When declaring a local variable with `var` in Java 10 and above, **the compiler determines the variable's type from the initializer expression right at that declaration**. It **does not read subsequent statements to guess what type the programmer intends the variable to have**. How the variable is later reassigned, passed to methods, has methods invoked on it, or returned is only **checked against the inferred type**, never used to re-infer the type.

This is a rule of modern Java: `var` replaces the explicit type in certain local variable declarations, without creating dynamically typed variables or performing whole-method type inference.

## 1. The Rule: Infer at Declaration, Check Later Uses

~~~java
var number = 10;     // Inferred static type: int
number = 20;         // Valid: still int

// number = 2.5;      // Compile error: double cannot be assigned to int
// number = "mười";   // Compile error: String cannot be assigned to int
~~~

The assignment `number = 20` or needing floating-point numbers later in the code does not cause Java to automatically change `int` to `double`, `Number`, or `Object`.

If you want the variable to have type `double` from the start, actively put that information in the declaration:

~~~java
var number = 10.0;  // double
number = 2.5;       // Valid

// Or write an explicit type:
double otherNumber = 10;
otherNumber = 2.5;
~~~

Java can **convert types at the point of use** according to normal rules: for example, `double d = 10;` is valid due to widening from `int` to `double`. However, conversion capability at a use site **does not change the static type of the original `var` variable**.

### Why did Java design it this way?

Inferring types solely from the initializer expression keeps results stable and easy to verify. If the compiler had to aggregate every subsequent assignment or call, an edit at the end of a method could change the type of a variable at the top of the method, causing confusing errors elsewhere. Java deliberately restricts the scope of local-variable type inference.

The Java specification describes processing a `var` initializer as **a standalone expression, receiving no target type from the variable declaration itself**. From that expression's type, the compiler computes the variable's static type (with detailed rules for generics and *upward projection* where necessary).

## 2. No Backward Inference from Later Assignments

~~~java
var text = "Java";       // String
text = "Java 10";        // Valid

// text = new StringBuilder("Java"); // Invalid: StringBuilder is not String
~~~

Another example when the initializer expression already has a broad type:

~~~java
CharSequence original = "Java";
var value = original;     // CharSequence, because original is declared that way

System.out.println(value.length()); // Valid: CharSequence has length()
// value.toUpperCase();                // Invalid: CharSequence has no toUpperCase()
~~~

`original` actually holds a `String`, yet `var value = original` takes the **static type `CharSequence`** from the expression `original`. A subsequent `toUpperCase()` call cannot force the compiler to infer `value` as `String`.

If you truly want to use `String`, you need an expression validly typed as `String`:

~~~java
String value = "Java";
// Or: var value = "Java"; // String
System.out.println(value.toUpperCase());
~~~

With APIs returning a broad type, adjusting the return type (when matching the contract) or performing safe type checking and conversion is the proper design solution; you should not cast unchecked just to access a method.

## 3. No Type Inference from Subsequent Method Calls

Consider a method accepting a list of strings:

~~~java
static void printNames(java.util.List<String> names) {
    for (var name : names) {
        System.out.println(name);
    }
}
~~~

This is an **illustrative method**, which must be placed inside a Java class. If declared as:

~~~java
var names = new java.util.ArrayList<>(); // ArrayList<Object>
names.add("An");                          // Valid: Object accepts String
names.add(42);                            // Also valid: Object accepts Integer

// printNames(names); // Compile error: ArrayList<Object> incompatible with List<String>
~~~

Even if the code afterward only calls `printNames(names)` or adds string elements, `names` already has type `ArrayList<Object>` because `new ArrayList<>()` **does not receive the desired element type from subsequent statements**.

Two points must be understood:

- `ArrayList<Object>` can hold `String`, `Integer`, and many other reference types; `add("An")` does not cause the generic parameter to switch to `String`.
- `ArrayList<Object>` is not a subtype of `List<String>`. Java's generic type parameters are fundamentally **invariant**: `List<Object>` and `List<String>` are not interchangeable merely because `String` is a subtype of `Object`.

### How to fix

Provide the desired type **right inside the initializer expression**:

~~~java
var names = new java.util.ArrayList<String>(); // ArrayList<String>
names.add("An");
printNames(names);                               // Valid
~~~

Or declare the type on the left so the diamond `<>` receives target type information:

~~~java
java.util.List<String> names = new java.util.ArrayList<>();
names.add("An");
printNames(names); // Valid
~~~

The first example preserves the concrete type `ArrayList<String>`; the second declares via the `List<String>` interface. Choose whichever expresses the contract you intend to use. Do not wait for `add` or `printNames` statements to "teach" the type back to `var`.

## 4. Generic Methods: Limits of Target Typing When Using `var`

This is often the biggest surprise. `Collections.emptyList()` has a generic method signature of the form `<T> List<T> emptyList()`. With an explicit type declaration, Java has a **target type** to infer `T`:

~~~java
java.util.List<String> words = java.util.Collections.emptyList();
// words has type List<String>
~~~

With `var`:

~~~java
var words = java.util.Collections.emptyList();
// words has type List<Object> in this context
~~~

The `emptyList()` call expression has no arguments indicating `T`, and `var` supplies no target type `List<String>` on the left-hand side. The result in this example is `List<Object>`. Statements using `words` later do not retroactively affect the inference result.

~~~java
static void acceptStrings(java.util.List<String> values) {
    System.out.println(values.size());
}

// Place the statements below inside a method:
var values = java.util.Collections.emptyList(); // List<Object>
// acceptStrings(values); // Compile error: List<Object> is not List<String>
~~~

There are three common ways to give the code the proper `List<String>` type:

~~~java
// A. Use an explicit declaration:
java.util.List<String> a = java.util.Collections.emptyList();

// B. Use an explicit type witness right at the generic call:
var b = java.util.Collections.<String>emptyList();

// C. Pass directly into a position that has a target type:
acceptStrings(java.util.Collections.emptyList()); // Valid
~~~

Case C is valid because **the argument of the `acceptStrings` call has target context `List<String>` right where `emptyList()` is called**. That differs completely from creating `var values` first and then passing the variable to the method.

For generic methods that already have arguments supplying type info, `var` still infers a useful type:

~~~java
var singleton = java.util.Collections.singletonList("Java");
// List<String>, because the argument "Java" supplies info about T

var numbers = java.util.List.of(1, 2, 3);
// List<Integer>, because int arguments are boxed to Integer
~~~

Note: `Collections.emptyList()` and `List.of(...)` do not produce lists modifiable via `add`. Mutability is determined by **the returned object/API**, unrelated to `var` or the inferred generic type.

## 5. The Inferred Type Determines Callable Overloads and APIs

Suppose there are two overloads:

~~~java
static void show(CharSequence text) {
    System.out.println("overload=CharSequence");
}

static void show(String text) {
    System.out.println("overload=String");
}
~~~

The snippet above consists of **two methods of the same class**, differing in parameter types and therefore valid.

~~~java
CharSequence base = "hello";
var text = base; // CharSequence

show(text); // Selects show(CharSequence), not show(String)
~~~

Even though `base` holds a `String` object at runtime, Java picks the overload based on the argument's static type **`CharSequence`**. The compiler does not infer backward "because `show(String)` exists, `text` must be `String`."

If you want to select the `String` overload:

~~~java
var text = "hello"; // String
show(text);         // Selects show(String)
~~~

This is also why a method returning an interface can restrict the API afterward. For example, if `getNames()` is declared to return `List<String>` yet creates an `ArrayList<String>`, `var names = getNames();` still has type `List<String>`; calling `names.ensureCapacity(20)` will not compile because `List` has no such method.

## 6. Lambdas, Method References, and Target Type Requirements

Lambdas and method references generally **require a functional interface type as a target type**. Because `var` does not supply a target type for the entire initializer expression, the following lines do not compile:

~~~java
// INVALID:
// var printer = () -> System.out.println("Hello");
// var length = String::length;
~~~

Java does not infer the type of `printer` from your intention to write `printer.run()` later, nor does it guess `length` must be `Function<String, Integer>` because you plan to call `apply()`.

Use an explicit type:

~~~java
Runnable printer = () -> System.out.println("Hello");

java.util.function.Function<String, Integer> length =
        String::length;
~~~

Or place the target type right in a cast in the initializer:

~~~java
var printer = (Runnable) () -> System.out.println("Hello");

var length = (java.util.function.Function<String, Integer>)
        String::length;

printer.run();                     // Prints Hello
System.out.println(length.apply("Java")); // Prints 4
~~~

Both approaches supply the target type **before subsequent variable usage occurs**. This is the difference between valid type inference inside an expression and backward inference from future intent.

### Distinguish from lambdas inside an expression that already has a target type

Do not conclude that "whenever `var` is used, any lambda or method reference on the right fails." They can appear **inside** a call that already supplies a target type for its argument:

~~~java
var sizes = java.util.List.of("a", "bb")
        .stream()
        .map(String::length); // Infers Stream<Integer>
System.out.println(sizes.count()); // Prints 2
~~~

`Stream.map` has a functional interface parameter, so `String::length` receives its target type from **`map`'s parameter**. Afterward, the overall expression produces `Stream<Integer>`, and `var sizes` takes that type. Thus the exact limitation is: **a `var` declaration does not itself supply a target type for its initializer**, yet nested expressions inside still follow Java's normal type inference rules.

## 7. Cannot Omit the Initializer and Wait for Usage to Reveal the Type

~~~java
// INVALID:
// var value;
// value = "Java";
~~~

A local variable written with `var` requires an initializer expression right in the declaration. There is no mechanism to infer from an assignment `value = "Java"` appearing later.

Similarly:

~~~java
// INVALID:
// var message = null;
// message = "Java";
~~~

A standalone `null` provides no concrete type for `var` to infer. If you want to allow an initial `null` value, declare the type explicitly:

~~~java
String message = null;
message = "Java";
~~~

An explicitly cast initializer can also specify the type:

~~~java
var message = (String) null; // Type String; current value is null
~~~

However, `(String) null` should only be used when there is a clear reason; an explicit type `String message = null;` is usually easier to read. Both still require handling potential `NullPointerException` if a `null` value is used without checking.

Similarly for arrays: `var values = {1, 2, 3};` does not compile because this shorthand array initializer requires a target type. Write `var values = new int[] {1, 2, 3};` or `int[] values = {1, 2, 3};`.

## 8. Complete Program and Verification Output

Save as **`VarUsageInferenceDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.function.Function;

public class VarUsageInferenceDemo {

    static void show(CharSequence value) {
        System.out.println("overload=CharSequence");
    }

    static void show(String value) {
        System.out.println("overload=String");
    }

    public static void main(String[] args) {
        var count = 10;                 // int
        count = 20;                     // Valid, still int

        var mixed = new ArrayList<>();  // ArrayList<Object>
        mixed.add("An");
        mixed.add(7);

        var typed = new ArrayList<String>(); // ArrayList<String>
        typed.add("Java");

        var empty = Collections.emptyList(); // List<Object>
        List<String> typedEmpty = Collections.emptyList();
        var singleton = Collections.singletonList("Java"); // List<String>

        CharSequence base = "hello";
        var inferred = base;           // CharSequence, even though runtime is String

        System.out.println("count=" + count);
        System.out.println("mixed=" + mixed);
        System.out.println("typed=" + typed);
        System.out.println("empty=" + empty.size());
        System.out.println("typedEmpty=" + typedEmpty.size());
        System.out.println("singleton="
                + singleton.get(0).toUpperCase(Locale.ROOT));
        System.out.println("chars=" + inferred.length());
        show(inferred);

        var action = (Runnable) () -> System.out.println("lambda=ok");
        action.run();

        var len = (Function<String, Integer>) String::length;
        System.out.println("len=" + len.apply("Java"));

        var sizes = List.of("a", "bb").stream().map(String::length);
        System.out.println("streamCount=" + sizes.count());
    }
}
~~~

The program uses features compatible with **Java 10 and above**; it can be compiled and run with **JDK 17+**:

~~~bash
javac VarUsageInferenceDemo.java
java VarUsageInferenceDemo
~~~

`stdout` output:

~~~text
count=20
mixed=[An, 7]
typed=[Java]
empty=0
typedEmpty=0
singleton=JAVA
chars=5
overload=CharSequence
lambda=ok
len=4
streamCount=2
~~~

Points to explain:

- `mixed` remains `ArrayList<Object>` after both `add` calls; `typed` is typed as `ArrayList<String>` right in the initializer.
- `empty` is inferred as `List<Object>`, whereas `typedEmpty` is `List<String>` thanks to the explicit target type.
- `singleton` gets `String` from the argument passed directly into the generic method.
- `inferred` has static type `CharSequence`, so it selects the `show(CharSequence)` overload.
- `action` and `len` use target types in casts; `sizes` gets `Stream<Integer>` via the target type of `map` and in-expression type inference.
- The program does not need to query runtime types to alter inference results; all types are determined at compile time.

## 9. How to Avoid Inference Errors from "Intended Usage"

| Desired outcome | Appropriate declaration | Reason |
| --- | --- | --- |
| Need `double` for later assignments | `var total = 0.0;` or `double total = 0;` | Do not wait for later assignments to change `int` |
| Need a list of strings to add elements to | `var names = new ArrayList<String>();` | `String` is right in the initializer |
| Want to depend on the `List<String>` interface | `List<String> names = new ArrayList<>();` | Clearly states the contract to use |
| Need an empty generic `List<String>` | `List<String> xs = Collections.emptyList();` | Supplies target type to the generic method |
| Want to use `var` with an empty generic list | `var xs = Collections.<String>emptyList();` | Supplies type argument at the call |
| Need to store a lambda for later invocation | `Runnable action = () -> ...;` | Lambda requires a functional-interface target |
| Want to use `var` with a lambda | `var action = (Runnable) () -> ...;` | Cast supplies the target type |
| Need a variable initially `null` | `String name = null;` | Standalone `null` cannot determine a type |
| Need the `String` API | `String s = ...;` or `var s = "Java";` | Guarantees static type is `String` |

**Guideline for choosing how to write it:** before using `var`, ask yourself "what type does the initializer expression have **right now**?" If looking only at the initializer does not reveal the desired type, clarify it with valid generic arguments/casts or use an explicit type on the variable. Reading the code becomes easier, and incompatible errors are caught at the declaration site.

## 10. Self-Check Exercise

Given these independent snippets:

~~~java
// A
var a = 1;
// a = 1.5;

// B
var b = new java.util.ArrayList<>();
b.add("Java");
// String text = b.get(0);

// C
var c = java.util.Collections.emptyList();
// java.util.List<String> names = c;

// D
java.util.List<String> d = java.util.Collections.emptyList();

// E
var e = (java.util.function.Function<String, Integer>) String::length;
System.out.println(e.apply("Java"));
~~~

**Determine:** Does A turn into `double` if `1.5` is used later? Does B automatically become `ArrayList<String>` after calling `add("Java")`? Is C compatible with `List<String>`? Are D and E valid?

**Answer:**

1. A has type `int`; assigning `1.5` triggers a compile error, and the type does not change.
2. B has type `ArrayList<Object>`; `add("Java")` is allowed, yet `b.get(0)` has static type `Object` and cannot be assigned directly to `String`.
3. C has type `List<Object>`; it cannot be assigned directly to `List<String>`.
4. D is valid and has type `List<String>` thanks to the target context in the declaration.
5. E is valid, `e` has type `Function<String, Integer>`, and prints `4`; the cast supplies the target type for the method reference.

## 11. Takeaways

- **`var` infers from the initializer at declaration time**, not from how the variable is used afterward.
- Reassigning, calling methods, or passing the variable to an API **does not change the already-inferred static type**.
- For generics, `var` does not supply a target type for the whole initializer; `new ArrayList<>()` and `Collections.emptyList()` can infer `Object` when info is missing.
- Direct lambdas/method references need a target type; a `var` declaration does not supply that type, though a cast or a method parameter inside the expression can.
- When a concrete type contract is needed for downstream code, **write an explicit type or put type info into the initializer expression**.

### References

- [Java Language Specification, `14.4 — Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4) — rules for inferring the initializer's type in `var`.
- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286) and [Local Variable Type Inference FAQ](https://cr.openjdk.org/~briangoetz/jep-286/lvti-faq.html) — scope and limits of inferring from the initializer expression.
- [dev.java — Generic Type Inference](https://dev.java/learn/generics/type-inference/) — target typing when calling generic methods.
