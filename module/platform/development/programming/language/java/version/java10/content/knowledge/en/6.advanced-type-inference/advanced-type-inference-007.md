# Limitations on Type Inference from Subsequent Assignments

## 1. Core Rule

In Java 10 and above, `var` allows omitting the type name in **local variable declarations that have an initializer expression**. The compiler infers the type when analyzing the declaration, **solely based on the type of the initializer expression and the valid context of that declaration itself**. Assignments, method calls, or conditional branches written **after the declaration** are not used to re-infer the variable's type.

~~~java
// Illustrative snippet inside a method.
var amount = 10;     // Static type: int
amount = 20;         // Valid: still int.
// amount = "twenty"; // INVALID: String does not convert to int.
~~~

With `var`, the first two lines are equivalent in static type to:

~~~java
int amount = 10;
amount = 20;
~~~

This has three practical consequences:

1. **Inference happens once:** changing the value does not change the variable's type. Java remains a statically typed language.
2. **Reassignment is still allowed:** if the variable is not `final`, a new assignment is valid when the right-hand expression can be converted under Java's assignment rules to **the already-determined type**.
3. **No inference from the future:** the compiler does not inspect the rest of the method to pick a common type based on later assignments.

Clearly distinguish **variable type** from **variable value**: a `String` variable can hold `"Java"` and then `"JDK"`; those are two different values of the same type, not a type change at all.

This rule is stated directly in [OpenJDK JEP 286](https://openjdk.org/jeps/286) and the [Local Variable Type Inference FAQ](https://github.com/openjdk/amber-docs/blob/master/site/guides/lvti-faq.md). It still applies in modern Java; this lesson does not rely on removed APIs or legacy usage.

## 2. Why Must `var` Have an Initializer?

The compiler does not allow deferring the variable type decision until the first future assignment:

~~~java
// DOES NOT compile: illustrative error snippet, do not place in runnable examples.
var message;
message = "Hello";
~~~

Reason: `var` is only meaningful when the compiler already sees an initializer expression right in the declaration. Without an initializer, the compiler has no valid source of information to choose a type for the variable.

Proper way to write it if the value is already available:

~~~java
var message = "Hello"; // Type String.
message = "Java";       // Valid, still String.
~~~

Proper way to write it if the value is only computed in a subsequent conditional branch:

~~~java
// Valid snippet inside a method that already has boolean useShortName.
String message;
if (useShortName) {
    message = "JDK";
} else {
    message = "Java Development Kit";
}
System.out.println(message);
~~~

Here `String message;` is an **explicitly typed declaration**. Java still checks *definite assignment*: before reading `message`, every path reaching the read must guarantee the variable has been assigned a value. This is completely different from the compiler inferring a type across branches.

A `var` variable also cannot be initialized with an untyped `null` literal:

~~~java
// INVALID: cannot infer a type from a standalone null literal.
var result = null;

// VALID: must express the type right in the initializer.
String result2 = null;
var result3 = (String) null; // Type String provided by the cast.
~~~

In business code, `String result = null` is usually easier to read than casting just to use `var`; consider designing null states explicitly.

## 3. Subsequent Assignments Are Checked Against the Inferred Type

### 3.1. Primitive variables

~~~java
// Illustrating valid and erroneous lines inside a method.
var count = 1;     // int
count = 2;         // Valid.
count = (int) 3L;  // Valid: cast converts long to int.
// count = 3L;     // Invalid: long to int is a narrowing conversion.
// count = 3.5;    // Invalid: double to int.
~~~

Casts can lose data; the example above only shows the type rule. It does not turn `count` into a `long`. If floating-point numbers are needed, pick an appropriate type **right in the initializer**:

~~~java
var rate = 1.0;  // double
rate = 2.5;      // Valid.
~~~

Do not confuse `+=` with simple assignment `=`: compound assignment operators have their own type conversion rules, which can include narrowing conversions. To determine a variable's type, look at the type inferred at the declaration; do not guess the type from whether a `+=` expression compiles.

### 3.2. Reference variables

~~~java
var title = "Java"; // String
title = "JDK";      // Valid.
// title = 17;      // Invalid: Integer/int cannot be assigned to String.
title = null;       // Valid for a String reference variable.
~~~

`title = null` does not erase type information. After the assignment, the compiler still treats `title` as having static type `String`; calling a method on a null reference at runtime can throw `NullPointerException`.

If you intend for a variable to accept multiple object types, state the appropriate supertype/interface from the outset:

~~~java
Number value = Integer.valueOf(1);
value = Double.valueOf(2.5); // Valid: both Integer and Double are Number.

var value2 = (Number) Integer.valueOf(1);
value2 = Double.valueOf(2.5); // Valid: the initializer already has type Number.
~~~

By contrast:

~~~java
var value = Integer.valueOf(1); // Integer
// value = Double.valueOf(2.5); // Invalid.
~~~

The compiler does not widen `Integer` to `Number` just because a later assignment appears. If assigning multiple subtypes is required, choose a suitable common type at declaration time.

## 4. Polymorphism: One Interface, Multiple Implementations

A very common real-world scenario when working with collections:

~~~java
// Illustrative snippet in a method, with java.util.ArrayList and LinkedList.
var names = new ArrayList<String>();  // Static type: ArrayList<String>.
names.add("Java");
// names = new LinkedList<String>(); // INVALID.
~~~

`LinkedList<String>` and `ArrayList<String>` both implement `List<String>`, yet `LinkedList` is not a subtype of `ArrayList`. The compiler does not infer backward that `names` ought to have type `List<String>` to reconcile the two assignments.

If **the intent is to swap implementations**, declare the interface type:

~~~java
// VALID when importing List, ArrayList, LinkedList.
List<String> names = new ArrayList<>();
names = new LinkedList<>();
names.add("Java");
~~~

Or use a factory whose **published return type is the interface**:

~~~java
// Method belonging to a class; this is an illustrative snippet.
static List<String> createNames() {
    return new ArrayList<>(List.of("Java"));
}

// Inside the calling method:
var names = createNames();            // Type List<String>.
names = new LinkedList<String>();     // Valid.
~~~

The second approach is valid because `createNames()` has return type `List<String>`. The type of `names` is inferred **from the method signature at the initializer**, not from the `new LinkedList<>()` assignment on the next line.

This helps distinguish:

| Initial declaration | Variable's static type | Can `new LinkedList<String>()` be assigned later? |
| --- | --- | --- |
| `var x = new ArrayList<String>();` | `ArrayList<String>` | No |
| `ArrayList<String> x = new ArrayList<>();` | `ArrayList<String>` | No |
| `List<String> x = new ArrayList<>();` | `List<String>` | Yes |
| `var x = createNames();` with method returning `List<String>` | `List<String>` | Yes |
| `var x = List.of("Java");` | `List<String>` | Yes, if the variable is not final |

**Note:** `List.of(...)` returns an *unmodifiable* list; that does not make the reference variable `final`. `x = new LinkedList<>()` can still be valid even though calling `x.add(...)` on the initial `List.of` list would throw `UnsupportedOperationException`. Mutability of an object and reassignability of a variable are two separate properties.

## 5. Generics: Subsequent `add` Calls Do Not Decide the Element Type

`var` inference does not read element-adding statements below to guess whether the author wanted `String`, `Integer`, or a common type.

~~~java
// VALID; elements are not constrained to String.
var items = new ArrayList<>(); // Type: ArrayList<Object>.
items.add("Java");
items.add(10);
~~~

At declaration time, `new ArrayList<>()` has no explicit target type for the generic parameter. In this case the compiler infers `ArrayList<Object>`. Subsequent `items.add(...)` calls **do not turn** that type into `ArrayList<String>` or a new common interface type.

Therefore:

~~~java
var items = new ArrayList<>();
items.add("Java");
Object first = items.get(0);  // Valid, return type is Object.
// String text = items.get(0); // Does not compile: Object does not convert to String.
// items.get(0).length();      // Does not compile: Object has no length().
~~~

A common point of confusion: `ArrayList<Object>` is **not** a raw type. It is a parameterized generic type with concrete type argument `Object`, still checked by the compiler. It differs from the old declaration `ArrayList items = new ArrayList();` which declares no generic parameter.

### To constrain to `String`, provide the information in the initializer

~~~java
var items = new ArrayList<String>(); // ArrayList<String>
items.add("Java");
// items.add(10);                    // Does not compile.

List<String> names = new ArrayList<>(); // Variable type List<String>.
names.add("Java");
// names.add(10);                      // Does not compile.
~~~

Or use an initializer expression that already carries generic information:

~~~java
var items = new ArrayList<>(List.of("Java", "Kotlin"));
// Type of items: ArrayList<String>.
items.add("JDK"); // Valid.
~~~

Note that `new ArrayList<>(List.of(...))` is inferred thanks to the argument's type **right inside the initializer expression**. This is valid local inference on the spot, not based on later assignments/adds.

### Two particularly confusing examples

~~~java
var empty = List.of(); // List<Object> in this case.
empty = List.of("A");  // May compile: RHS is checked against target type List<Object>.
Object value = empty.get(0);
// String s = empty.get(0); // Does not compile: element type of empty is still Object.
~~~

The assignment `empty = List.of("A")` does not prove `empty` changed into `List<String>`. Java can use the **already-determined target type** `List<Object>` to resolve the generic call `List.of(...)` on the right-hand side, yet that only affects that assignment and does not change the type of `empty`.

With other generic factory calls, the specific interpretation may vary by signature and context; the firm principle is: **an already-inferred variable type is never rewritten by later assignments**.

## 6. Conditionals and Code Branches: Determine the Type Right at the Declaration

Suppose a program selects a data structure based on configuration:

~~~java
// INVALID: cannot declare var and then assign in each branch.
var cache;
if (useLinkedList) {
    cache = new LinkedList<String>();
} else {
    cache = new ArrayList<String>();
}
~~~

The clear fix is:

~~~java
// VALID inside a method that already has boolean useLinkedList.
List<String> cache;
if (useLinkedList) {
    cache = new LinkedList<>();
} else {
    cache = new ArrayList<>();
}
cache.add("Java");
~~~

Or choose the value using a conditional expression with an **explicit target type**:

~~~java
List<String> cache = useLinkedList
        ? new LinkedList<>()
        : new ArrayList<>();
cache.add("Java");
~~~

In the second case, both branches are checked in the `List<String>` context. If `List<String>` were replaced with `var`, the compiler would have to determine a type for the entire conditional expression; the result could be a complex common type per language rules, with no guarantee it matches the interface you intended to use.

With modern `switch` expressions, you can also pick an explicit target type:

~~~java
// Illustrative in a method with boolean preferLinkedList.
List<String> cache = switch (preferLinkedList ? "linked" : "array") {
    case "linked" -> new LinkedList<>();
    default -> new ArrayList<>();
};
~~~

All branches of the `switch` expression are checked under appropriate type compatibility/target typing rules. What remains to remember is: the compiler infers **from the initializer expression and the immediate context right there**, not from value-modifying statements afterward.

## 7. Do Not Confuse Inference from an Initializer with Inference in a Method Call

Java has multiple type inference mechanisms. Inferring generic type arguments of a method call can rely on argument types and, when the expression is a *poly expression*, also on the **target type context** at the call site. However, this is not a mechanism that goes back to update the fixed type of a `var` variable.

Example:

~~~java
// Method declaration inside a class.
static <T> List<T> singleton(T value) {
    return List.of(value);
}

// Inside the calling method:
var words = singleton("Java"); // List<String>.
words = List.of("JDK");         // Valid, still List<String>.
~~~

The type `List<String>` is determined from **the call `singleton("Java")` at the initializer**. `words = List.of("JDK")` afterward is merely checked for assignability to `List<String>`.

If you wanted to reuse the variable for a list of integers:

~~~java
var words = singleton("Java"); // List<String>.
// words = singleton(42);      // Invalid: result is not List<String>.
~~~

`var` does not turn a `List<String>` into a "general-purpose list variable" on every assignment.

### Lambdas and method references do not supply a target type for `var` on their own

A standalone lambda or method reference needs a target functional interface:

~~~java
// INVALID: lambda lacks a functional interface target.
var predicate = text -> text.isBlank();

// VALID: target type is explicitly declared.
java.util.function.Predicate<String> predicate =
        text -> text.isBlank();
~~~

You cannot rescue the `var predicate = ...` declaration above by intending to assign another `Predicate` to `predicate` on a later line. The target type is needed **right at the initializer expression**. Since Java 11, `var` may appear in lambda parameters as `(var text) -> ...` once a target functional interface exists; that does not change this principle.

## 8. Complete Java 17+ Program

The following program illustrates valid assignments, concrete type restrictions of `var`, generic diamond, and choosing an interface type when swapping implementations is anticipated.

Save with the exact filename **`LaterAssignmentInferenceDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.LinkedList;
import java.util.List;

public class LaterAssignmentInferenceDemo {

    static List<String> initialNames() {
        return new ArrayList<>(List.of("Java", "Kotlin"));
    }

    public static void main(String[] args) {
        var number = 10;
        number = 20;
        System.out.println("number=" + number);

        var message = "A";
        message = "B";
        System.out.println("message=" + message);

        var concrete = new ArrayList<String>();
        concrete.add("Java");
        System.out.println("concrete=" + concrete);

        List<String> flexible = new ArrayList<>();
        flexible = new LinkedList<>(List.of("Kotlin"));
        System.out.println("flexible=" + flexible);

        var fromMethod = initialNames();
        fromMethod = new LinkedList<>(List.of("JDK"));
        System.out.println("fromMethod=" + fromMethod);

        var broad = new ArrayList<>();
        broad.add("A");
        broad.add(7);
        System.out.println("broad=" + broad);

        Object first = broad.get(0);
        System.out.println("first=" + first);

        var typed = new ArrayList<String>();
        typed.add("A");
        String typedFirst = typed.get(0);
        System.out.println("typedFirst=" + typedFirst);

        var chosen = true ? List.of("Java") : List.of("Kotlin");
        chosen = List.of("JDK");
        System.out.println("chosen=" + chosen);

        List<String> branchNames;
        boolean useLinkedList = true;
        if (useLinkedList) {
            branchNames = new LinkedList<>(List.of("L"));
        } else {
            branchNames = new ArrayList<>(List.of("A"));
        }
        System.out.println("branchNames=" + branchNames);
    }
}
~~~

Compile and run on JDK 17 or newer supporting `--release 17`:

~~~bash
javac --release 17 LaterAssignmentInferenceDemo.java
java LaterAssignmentInferenceDemo
~~~

**Exact stdout:**

~~~text
number=20
message=B
concrete=[Java]
flexible=[Kotlin]
fromMethod=[JDK]
broad=[A, 7]
first=A
typedFirst=A
chosen=[JDK]
branchNames=[L]
~~~

### Why does the program produce that output?

- `number` is inferred as `int` from `10`; assigning `20` is valid. `message` is inferred as `String` from `"A"`; assigning `"B"` is valid.
- `concrete` is inferred as `ArrayList<String>` from the constructor. The program only mutates its **contents** via `add("Java")`; there is no assignment to a different implementation.
- `flexible` is declared `List<String>`; assigning `LinkedList<>(List.of("Kotlin"))` is valid, so only the new list `[Kotlin]` is printed.
- `fromMethod` is inferred as `List<String>` from the **published return type** of `initialNames()`. Thus assigning a `LinkedList<String>` to it is valid.
- `broad` is inferred as `ArrayList<Object>`, allowing `"A"` and an `Integer` boxed from `7` to be added. `broad.get(0)` has **compile-time type `Object`**, even though the first runtime value is actually a string; `println` displays `A`.
- `typed` is inferred as `ArrayList<String>` due to the explicit generic argument; `typed.get(0)` can be assigned to `String typedFirst` without a cast.
- `chosen` has type `List<String>` from a conditional expression whose two branches return `List<String>`. Assigning `List.of("JDK")` afterward is valid because it has the same type.
- `branchNames` is declared `List<String>`. Both branches assign compatible implementations and the variable is definitely assigned before calling `println`. Since `useLinkedList` is `true`, the final result is `[L]`.

### Trying intentional compile errors

The next four snippets **are only for reading and testing separately**—do not insert them into the runnable file if you want to keep the output above:

~~~java
// Error 1: cannot declare var without an initializer.
var later;
later = 10;

// Error 2: type is already int; assigning String is invalid.
var size = 1;
size = "large";

// Error 3: type is already ArrayList<String>; cannot assign LinkedList<String>.
var data = new ArrayList<String>();
data = new LinkedList<String>();

// Error 4: get() returns Object when var infers ArrayList<Object>.
var objects = new ArrayList<>();
objects.add("Java");
String text = objects.get(0);
~~~

Exact error messages may differ across compiler versions, but the root cause is a missing initializer or violating assignment rules for the already-determined static type. A subsequent assignment does not cause the compiler to re-pick the initial variable type.

## 9. Mutating Object State Does Not Mean Changing the Variable's Type

This is an important distinction when learning collection APIs and mutable objects:

~~~java
// Valid snippet inside a method.
var builder = new StringBuilder();
builder.append("Java");
builder.append(" 10");
String text = builder.toString(); // "Java 10"
~~~

`builder` always has static type `StringBuilder`. `append(...)` modifies **the state of the object** the variable refers to; the compiler does not re-infer the variable's type when contents change.

Similarly:

~~~java
var values = new ArrayList<String>();
values.add("A");
values.add("B");
values.remove("A");
System.out.println(values); // [B]
~~~

All `add` and `remove` calls are operations on the object. The type `ArrayList<String>` does not change. Even when a valid assignment replaces the object:

~~~java
var values = new ArrayList<String>();
values = new ArrayList<>(List.of("C"));
System.out.println(values); // [C]
~~~

The variable's type remains `ArrayList<String>`; only the referenced object changes.

With `final var`, Java forbids **reassigning the variable**, yet still allows state-mutating operations if the object supports them:

~~~java
final var values = new ArrayList<String>();
values.add("A"); // Valid.
// values = new ArrayList<String>(); // Invalid: final variable.
~~~

`final` and collection immutability are two different concepts. A list from `List.of(...)` cannot have its contents modified by contract, even though a variable holding it may be declared non-`final`.

## 10. A Commonly Misunderstood Exception: Flow-Sensitive Type Checks Do Not Change `var` Type

Java 17 supports *pattern matching for instanceof* as follows:

~~~java
// Valid snippet inside a method, Java 17+.
var item = (Object) "Java"; // Static type of item: Object.
if (item instanceof String text) {
    System.out.println(text.length()); // 4
}
// item.length(); // Invalid: item is still Object.
~~~

Inside the `if` branch, the compiler knows pattern variable `text` has type `String` and allows calling `length()`. That **does not change the static type of `item`**. Likewise, the compiler does not use assignments in later branches to turn `item` into a new `String` type.

This point also distinguishes `var` from control-flow analysis: the compiler can verify definite assignment, narrow usage via a pattern in a given scope, or determine branch reachability; however, local-variable type inference for `var` finished at the declaration.

## 11. Common Errors and How to Fix Them

| Symptom | Why does it happen? | Fix |
| --- | --- | --- |
| `var x; x = 1;` does not compile | Missing initializer in `var` declaration. | Write `var x = 1;` or `int x; x = 1;` if later assignment is needed. |
| `var x = 1; x = "one";` does not compile | Type of `x` is `int`, never re-inferred. | Choose the right type for the purpose or split variables by role; do not rely on dynamic type switching. |
| `var names = new ArrayList<String>(); names = new LinkedList<String>();` does not compile | `names` already has static type `ArrayList<String>`. | Write `List<String> names = new ArrayList<>();` from the start. |
| `var items = new ArrayList<>();` then `items.add("A")` still gives `get(0)` type `Object` | Diamond infers `Object` when generic info is absent in the initializer; `add` does not change element type. | Write `var items = new ArrayList<String>();` or `List<String> items = new ArrayList<>();`. |
| `var x = null;` does not compile | A null literal provides no type to infer. | Declare an explicit type or use a typed initializer. |
| Thinking `var result = factory();` has the type of the runtime implementation | Compiler relies on the **published return type of `factory`**, without entering runtime. | Check the signature of `factory()`. |
| Seeing `List.of("A")` assigned to a `List<Object>` variable and thinking the variable turned into `List<String>` | Assignment context can drive RHS generic inference; the LHS type remains `List<Object>`. | Check the variable's initial type and the type of `get(...)`. |
| Thinking `add`, `append`, or `remove` changes the variable's type | Those are calls mutating object state. | Distinguish replacing an object, mutating object state, and changing types; Java does not change variable types. |
| Thinking `instanceof String s` promotes an `Object` variable to `String` | The pattern introduces a new variable `s` of type `String` in the valid scope. | Use pattern variable `s`; the original variable retains its declared type. |

These errors are all detected or explained by current type rules. Do not search for compiler flags or internal APIs to "let `var` switch types automatically": that behavior is not part of the Java language.

## 12. Practical Code Design Checklist

1. **Determine the variable's purpose before declaring it.** Will it hold only values of one concrete type, or does it need multiple implementations of an interface? If multiple subtypes are needed, state the appropriate interface/supertype from the start.
2. **Look at the initializer.** With `var`, check whether the RHS type, method return signature, and generic arguments are sufficiently clear.
3. **Inspect diamond carefully.** `var list = new ArrayList<>()` easily becomes `ArrayList<Object>`. Use `new ArrayList<String>()`, supply a typed argument, or write `List<String>` on the left.
4. **Distinguish assignment from content mutation.** `list = otherList` swaps references; `list.add(item)` mutates the object; neither triggers re-inference of the variable's type.
5. **When a value comes from multiple branches**, use an explicitly typed declaration and ensure definite assignment, or use a conditional/switch expression with an appropriate target type.
6. **Keep APIs clear.** `var` is syntax for local variables with initializers, never for field types, parameters, or method return types. Do not obscure abstractions merely to reduce character count.
7. **Compile with the proper target**, e.g. `javac --release 17` when a project must run on Java 17, and test the application on the actual runtime. Do not treat IDE hint messages as substitutes for language rules.

### Self-Check

**Question 1.** Is `var count = 0; count = 1L;` valid?

No. `count` has type `int` from `0`; assigning a `long` to an `int` with a plain assignment is invalid without an appropriate conversion. The compiler does not re-infer `long`.

**Question 2.** Is `var name = "Java"; name = "Kotlin";` valid?

Yes. Both values have type `String`; reassignment is allowed because the variable is not `final`.

**Question 3.** Is `var names = new ArrayList<String>(); names = new LinkedList<String>();` valid?

No. `names` is `ArrayList<String>`. To use both implementations, declare `List<String> names` at the start.

**Question 4.** Does `var names = new ArrayList<>(); names.add("Java");` make `names` become `ArrayList<String>`?

No. Without other type info, `new ArrayList<>()` infers `ArrayList<Object>`. Calling `add` does not redefine the generic parameter.

**Question 5.** What type does `var names = createNames();` have when `createNames()` is declared to return `List<String>`?

`List<String>`, regardless of whether the runtime implementation returned by `createNames()` is `ArrayList` or `LinkedList`.

**Question 6.** Does `List<String> names; if (flag) names = new ArrayList<>(); else names = new LinkedList<>();` work?

Yes, provided every path assigns it before use. This is an **explicitly** typed declaration combined with definite assignment checking; it is not `var` inferring from later assignments.

**Question 7.** Is `final var names = new ArrayList<String>(); names.add("Java");` valid?

Yes. `final` forbids reassigning the `names` reference, but does not forbid calling `add` on the mutable `ArrayList` object.

## 13. Still-Applicable Authoritative Sources

- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): defines local-variable type inference from initializer expressions and the scope of `var` since Java 10.
- [OpenJDK FAQ — Local Variable Type Inference, Q6](https://github.com/openjdk/amber-docs/blob/master/site/guides/lvti-faq.md#q6-why-is-an-initializer-required-on-the-left-hand-side-of-a-var-declaration): explains why `var` requires an initializer and does not use assignments on later lines.
- [Original JEP OpenJDK FAQ — "How do we infer the type of a variable that has multiple assignments?"](https://cr.openjdk.org/~briangoetz/jep-286/lvti-faq.html): states directly that the type is inferred *solely* from the initializer.
- [Oracle Java 17 — Local Variable Type Inference](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html): `var` syntax and limitations on JDK 17.
- [OpenJDK — Local Variable Type Inference Style Guidelines](https://github.com/openjdk/amber-docs/blob/master/site/guides/lvti-style-guide.md): how to weigh clarity, especially when initializers reveal concrete types or lack generic info.
- [Java SE 17 — Java Language Specification, `14.4 Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.4): language rules for local variable declarations.
- [Java SE 17 — Java Language Specification, `5.2 Assignment Contexts](https://docs.oracle.com/javase/specs/jls/se17/html/jls-5.html#jls-5.2): type checking in assignments after declaration.

**Takeaway:** `var` only fills in a variable's type **at declaration time** using information from the initializer. The compiler does not go back and alter that type when encountering `=`, `add(...)`, loops, or conditional branches later on. When a variable needs to accept multiple implementations, or a collection needs a specific generic type, supply the appropriate abstraction and type information right at the declaration.
