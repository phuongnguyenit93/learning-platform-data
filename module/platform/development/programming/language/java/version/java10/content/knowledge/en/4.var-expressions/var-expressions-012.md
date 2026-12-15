# Impact of Changing an Initializer Expression on Variable Type (`var` – Java 10+)

## 1. Objectives and Most Important Principle

With a local variable declaration `var name = expression;`, the Java compiler determines the **static type** of `name` from the **type of the initializer expression** `expression` at that compilation. Consequently, if a developer **edits the initializer expression in source code** and recompiles, the type inferred for `name` can change even though the variable name and the `var` keyword stay unchanged.

```java
// Version A:
var amount = 100;  // amount has type int

// Version B: replaces the declaration above; do not place both in the same block
var amount = 100L; // amount has type long
```

This is a **type change between two versions of source code**. It is **different** from reassigning a value while the program runs:

```java
var amount = 100; // int is already fixed
amount = 200;     // amount is still int
// amount = 200L; // Error: cannot implicitly assign long to int
```

Java continues checking types at compile time; `var` is **not** a dynamic type and does not "learn" a new type from later assignments. This rule was introduced in Java 10 and still applies in modern Java.

After this lesson, you will know how to predict type changes when editing literals, operators, method calls, constructors, conditional expressions, and generics; analyze impacts on assignments, APIs, overloads, and code readability; and verify safety when refactoring.

## 2. Mechanism: Why Changing Only the Right-Hand Side Can Change the Left-Hand Type

Suppose a line reads:

```java
var result = calculate();
```

The compiler performs these typing steps:

1. Determine the type of the **initializer expression** `calculate()`, including overload selection, generic inference, and the rules of that expression itself.
2. For `var`, evaluate the initializer expression in a **standalone** context (without an explicit target type from the left-hand side) and establish the variable's declared type per the rules in Java Language Specification §14.4.
3. Check subsequent assignments, operations, member accesses, and method calls against the **inferred static type**.

If `calculate()` is edited into another expression, step 1 may yield a different result; step 2 infers a new type; step 3 may therefore **compile cleanly, fail to compile, or select a different method**.

**Three things to distinguish:**

- **Initializer expression:** the code to the right of `=` at declaration, e.g., `5 / 2`.
- **Variable's static type:** the type the compiler binds to the variable name, e.g., `int`.
- **Runtime value / runtime class:** the execution result and (for references) the actual object class. Values or objects can change while the static type stays fixed.

An often-overlooked point: `var` can let a small edit on the **right-hand side** ripple across many lines below.

## 3. Changing Literals: `int`, `long`, `double`, `float`, `String`

Literals are the most obvious source of inferred types.

| Before | Type before | After | Type after | Consequence |
| --- | --- | --- | --- | --- |
| `var n = 1;` | `int` | `var n = 1L;` | `long` | Wider numeric range; selected overloads may change. |
| `var x = 1.0;` | `double` | `var x = 1.0f;` | `float` | Precision and matching method parameter types may differ. |
| `var code = 65;` | `int` | `var code = 'A';` | `char` | Related numeric value yet different static type. |
| `var value = 42;` | `int` | `var value = "42";` | `String` | Operators/comparisons and available APIs change. |
| `var flag = true;` | `boolean` | `var flag = "true";` | `String` | A string cannot replace a boolean in an `if` condition. |
| `var data = 3;` | `int` | `var data = 3.0;` | `double` | Operations and conversion results may differ. |

Rows in the table are **alternative versions**, not duplicate declarations in the same block.

Example of immediate impact on downstream code:

```java
// Version A:
var price = 100;          // int
int discounted = price - 10;

// Version B: after changing the declaration, lines using price must be reviewed
var price = 100.0;        // double
// int discounted = price - 10; // Error: double result cannot be implicitly assigned to int
double discounted = price - 10;
```

The error in Version B is a consequence of the **new initializer expression's type**. The fix depends on business logic: use `double`, keep `int`, or pick an appropriate monetary representation. Do not add a narrowing cast just to silence a compile error if data loss is possible.

### Primitive Literals vs. Wrapper Types

```java
var count = 1;                 // int
var boxedCount = Integer.valueOf(1); // Integer
```

Replacing a literal with a method returning `Integer` changes the variable from a **primitive type** to a **reference type**. From then on, `boxedCount = null;` is a valid assignment, whereas `count = null;` is invalid. Unboxing an `Integer` that holds `null` can cause `NullPointerException`.

## 4. Changing Arithmetic Expressions: Not Only Type Changes, Results Can Change Too

The type of an arithmetic expression is determined by Java's rules for the operator and its operands.

```java
var averageA = 5 / 2;   // int, result 2
var averageB = 5.0 / 2; // double, result 2.5
```

Simply adding `.0` to one operand turns **integer division** into **floating-point division**, while changing the variable's type from `int` to `double`. This affects both the computed value and subsequent method calls.

```java
var totalA = 1 + 2;     // int
var totalB = 1 + 2L;    // long: numeric promotion
var text = "1" + 2;     // String, value "12"
```

In string addition, `+` performs string concatenation; replacing a numeric operand with a string changes the **meaning** of the expression, not merely its type.

**Note on using casts:**

```java
var a = (long) 5;  // long
var b = (int) 5L;  // int
```

A cast **inside the initializer** directly participates in determining the inferred type. For narrowing casts, check value bounds and potential data loss. To highlight an important target type, an explicit type declaration is also a solid choice.

## 5. Changing the Initializer Can Change Which Overload Is Called

Java chooses overloads based on the **static types of arguments** at compile time.

Suppose there are two methods:

```java
static String display(int x)  { return "int:" + x; }
static String display(long x) { return "long:" + x; }
```

When declaring:

```java
var number = 7;   // int
display(number);  // Selects display(int)
```

If you **change the declaration** to `var number = 7L;`, the call `display(number)` can select `display(long)` instead.

That is a behavioral change that can occur **even though the method call line itself stayed untouched**. Therefore, when modifying a `var` initializer, check overloaded methods, numeric expressions, and generic APIs using the variable.

## 6. Changing Constructors: Concrete Types and Reassignability Change

Consider two ways to initialize a list:

```java
// Option A:
var items = new java.util.ArrayList<String>(); // ArrayList<String>

// Option B: replaces initializer A with this expression
var items = java.util.List.<String>of();       // List<String>
```

In Option A, `items` has static type **`ArrayList<String>`**. In Option B, its static type is **`List<String>`**. Both share the methods of the `List` interface, yet are not completely equivalent.

**Impact 1 – ability to swap implementations:**

```java
// Option A, if items has type ArrayList<String>:
// items = new java.util.LinkedList<String>(); // Error: LinkedList is not an ArrayList

// Option B, if items has type List<String>:
items = new java.util.LinkedList<String>();    // Valid
```

**Impact 2 – API exposed through the static type:** If a variable has interface type `List<String>`, code can directly call only members declared on `List` (and its supertypes). An `ArrayList`-specific method is no longer available on that variable just because runtime might hold an `ArrayList`.

**Impact 3 – mutability:** `List.of(...)` returns a list that disallows modification via `add`/`remove`. `ArrayList` is a mutable data structure. You must consider an **object's runtime properties** separately from its static type. Two expressions yielding the same interface type **do not guarantee** identical mutability.

### When You Want to Declare a Clear Type Boundary

```java
java.util.List<String> items = new java.util.ArrayList<>();
```

The declared type stays `List<String>` even if you later change the initializer to `new LinkedList<>()`. This is a major benefit of **explicit types** when you want to commit code to depend only on an interface.

## 7. Changing Generic Constructors: Diamond `<>` and Losing Target Type

A small initializer edit can widen a generic type beyond what was intended.

```java
var names = new java.util.ArrayList<String>(); // ArrayList<String>
```

If changed to:

```java
var names = new java.util.ArrayList<>(); // ArrayList<Object>
```

The element type shifts from `String` to `Object`. Because the left-hand side only has `var`, `new ArrayList<>()` receives no `ArrayList<String>` or `List<String>` target type from the declaration. With this empty constructor, the compiler lacks enough evidence to choose `String`, so it infers `Object`.

Consequence:

```java
var values = new java.util.ArrayList<>();
values.add("An");
values.add(10); // Compiles: values has type ArrayList<Object>
```

If a list of strings is desired:

```java
var names = new java.util.ArrayList<String>(); 
// Or:
java.util.List<String> otherNames = new java.util.ArrayList<>();
```

The explicit declaration `List<String> otherNames` supplies a target type so the diamond infers `String`.

### Zero-Argument Factory Methods Also Easily Over-Widen

```java
var empty = java.util.List.of();            // List<Object>
var strings = java.util.List.<String>of();  // List<String>
java.util.List<String> more = java.util.List.of();
```

These examples compile, yet have different element types. Do not wait until calling `add` or using the collection below assuming the generic type will adapt to added data.

### Do Not Assume Every Diamond Expression Infers `Object`

```java
var names = new java.util.ArrayList<>(java.util.List.of("An"));
// ArrayList<String>: constructor receives Collection<String>, providing info to infer
```

Generic inference depends on **the entire expression and type constraints**, including constructor arguments, rather than solely on the presence of `<>`.

## 8. Changing Method Calls: Declared Return Type Governs `var`'s Type

```java
static java.util.List<String> loadNames() {
    return new java.util.ArrayList<>(java.util.List.of("An"));
}
```

When called:

```java
var names = loadNames(); // Static type: List<String>
```

Although `loadNames()`'s implementation currently returns an `ArrayList<String>` object, the type of the method call expression is **`List<String>`** per the method declaration. If `loadNames()` internally switches to returning a `LinkedList` while **keeping its signature `List<String>`**, the inferred type of `names` does not change.

Conversely, **changing the initializer** to `new ArrayList<String>()` gives the variable type `ArrayList<String>`; downstream assignments and accessible members may change.

When refactoring:

- Check the **declared return type** of the invoked method, including generic methods.
- Check whether the initializer now invokes a **different overload** after changing arguments.
- Do not deduce a variable's type from the **runtime class** of the returned object.
- If the return type is a complex generic/wildcard, prefer an explicit type to clarify the contract when helpful to readers.

Static factory call example:

```java
var fixed = java.util.List.of("An", "Binh"); // List<String>
var mutable = new java.util.ArrayList<String>(fixed); // ArrayList<String>
```

Both initializers start with the same data yet differ in static type and object mutability.

## 9. Conditional Expressions and `null`: Type Comes from the Whole Expression

For the ternary operator `condition ? whenTrue : whenFalse`, the compiler determines the type of **the conditional expression according to Java's rules**. `var` infers from that resulting type.

```java
boolean enabled = true;
var level = enabled ? 1 : 2L;      // long
var state = enabled ? "ON" : "OFF"; // String
var optional = enabled ? "ON" : null; // String
```

Changing one branch can alter the inferred type:

```java
var count = enabled ? 1 : 2;      // int
var countLong = enabled ? 1 : 2L; // long
```

**`var value = null;` is invalid** because a bare `null` literal has no type to infer, whereas `var value = (String) null;` has type `String`. Similarly, the conditional expression `enabled ? "ON" : null` has type `String` and is therefore valid with `var`.

Avoid guessing the type of any conditional expression by looking at just one branch. For complex reference types and generics, Java applies type-combination rules (including least upper bound). If the common type is not obvious or matters to the API, verify with the compiler and consider an explicit type declaration.

## 10. Changing the Initializer Can Sometimes Make `var` Invalid

Not every expression has a valid type in a `var` context.

### 10.1. `null` Literal

```java
var text = "Hello"; // Valid, String
// var text = null;  // Error: cannot infer type from null
String text = null; // Valid with an explicit type
```

These are three **alternative options**; do not place declarations with the same name in the same block.

### 10.2. Lambda or Method Reference Without a Target Type

```java
// var parser = Integer::parseInt; // Error: method reference requires target type
// var parser = s -> Integer.parseInt(s); // Error: lambda requires target type

java.util.function.ToIntFunction<String> parser = Integer::parseInt;
// parser.applyAsInt("42") returns int 42
```

`var` does not supply a functional interface type to a standalone lambda or method reference. Switching from a well-typed factory call to a bare lambda/method reference can turn valid code into a compile error.

### 10.3. Methods Returning `void`

```java
// var value = System.out.println("Hello"); // Error: no return value
```

`println(...)` is valid as a statement, yet produces no typed value to initialize a variable. Use a value-returning call, or keep printing as a separate statement.

### 10.4. Bare Array Initializer

```java
var numbers = new int[] {1, 2, 3}; // Valid, int[]
// var numbers = {1, 2, 3};         // Error: requires array type context
```

Use `new int[] {...}` if you want `var` to infer an array type.

### 10.5. Self-Reference or Omitting the Initializer

```java
// var next = next + 1; // Error: cannot self-reference inside initializer
// var next;            // Error: var requires an initializer
```

Attempting to edit an initializer into an expression referencing the not-yet-declared variable does not solve the issue; a source value with an established type is required.

## 11. How Does the New Type Affect Downstream Operations?

After editing an initializer, review **the variable's entire scope**. Practical impacts can include:

| Where variable is used | Before initializer edit | After initializer edit | What to check |
| --- | --- | --- | --- |
| Reassignment | `int n` accepts `int` | `long n` accepts `int` and `long` | Assignability and implicit conversions. |
| Operators | `int` integer division | `double` floating-point division | Computed values and rounding. |
| Overloads | `f(int)` selected | `f(long)` may be selected | Method behavior. |
| Collections | `ArrayList<String>` | `ArrayList<Object>` | Generic type safety and element APIs. |
| Interface type | `ArrayList<String>` | `List<String>` | Accessible members, implementation swapping. |
| Nullable reference | `int` | `Integer` | `null` assignability, unboxing risk. |
| Null initializer | Typed expression | `null` literal | Does the code still compile? |
| Factory method | API returns `List<String>` | Constructor returns `ArrayList<String>` | Static type and mutability. |

**Changing the initializer does not always change the type.** For example:

```java
var name = "An";      // String
// Change initializer to:
var name = "Binh";    // still String
```

Or:

```java
var names = java.util.List.of("An");          // List<String>
// Change initializer:
var names = java.util.List.copyOf(java.util.List.of("Binh")); // still List<String>
```

The two key criteria for assessing impact are **the static type of the new expression** and **where the variable is used**; changing data or expression form does not automatically mean the type changes.

## 12. Standalone Runnable Java 17+ Example

Create a file **`InitializerTypeImpactDemo.java`**:

```java
import java.util.ArrayList;
import java.util.LinkedList;
import java.util.List;

public class InitializerTypeImpactDemo {
    static String display(int value) {
        return "int:" + value;
    }

    static String display(long value) {
        return "long:" + value;
    }

    static List<String> loadNames() {
        return new ArrayList<>(List.of("An", "Binh"));
    }

    public static void main(String[] args) {
        var whole = 5 / 2;            // int
        var decimal = 5.0 / 2;        // double

        var small = 7;                // int
        var large = 7L;               // long

        var fixed = List.of("An", "Binh"); // List<String>
        var mutable = new ArrayList<String>(fixed); // ArrayList<String>
        mutable.add("Mai");

        var unknownType = new ArrayList<>(); // ArrayList<Object>
        unknownType.add("An");
        unknownType.add(42);

        var fromMethod = loadNames(); // List<String>
        fromMethod = new LinkedList<>(List.of("Lan"));

        var state = true ? "ready" : null; // String
        var choice = true ? 1 : 2L;        // long
        var view = (CharSequence) "abc";   // CharSequence

        System.out.println("whole=" + whole);
        System.out.println("decimal=" + decimal);
        System.out.println("small=" + display(small));
        System.out.println("large=" + display(large));
        System.out.println("fixed=" + fixed);
        System.out.println("mutable=" + mutable);
        System.out.println("unknownType=" + unknownType);
        System.out.println("fromMethod=" + fromMethod);
        System.out.println("state=" + state);
        System.out.println("choice=" + choice);
        System.out.println("viewLength=" + view.length());
    }
}
```

Commands in the directory containing the file (JDK 17+):

```bash
javac -encoding UTF-8 InitializerTypeImpactDemo.java
java InitializerTypeImpactDemo
```

**Exact stdout:**

```text
whole=2
decimal=2.5
small=int:7
large=long:7
fixed=[An, Binh]
mutable=[An, Binh, Mai]
unknownType=[An, 42]
fromMethod=[Lan]
state=ready
choice=1
viewLength=3
```

### Reading Results by Expression Changes

- `whole` and `decimal` differ by just one literal `5`/`5.0`, yet have different division types and values.
- `small`/`large` are `int`/`long`, calling different `display` overloads.
- `fixed` is declared via factory expression `List.of`; `mutable` via constructor `new ArrayList<String>`; static types and object mutability differ.
- `unknownType` accepts both `String` and `Integer` because the empty diamond constructor creates `ArrayList<Object>`.
- `fromMethod` has type `List<String>` because that is `loadNames()`'s declared return type, even though the method instantiates `ArrayList` internally. Thus the variable can accept a new `LinkedList<String>`.
- `state` is `String` because the whole conditional expression has type `String`; `choice` is `long` because the numeric expression combines `int` and `long`.
- `view` has static type `CharSequence` from the cast in the initializer; callable methods are checked against `CharSequence`.

## 13. Safe Refactoring Strategy

Before changing the initializer of a `var` declaration:

1. **Note the old type.** Use the IDE's type info or determine the whole expression's type per the JLS; for generics, verify all type arguments.
2. **Determine the new type before editing other lines.** Inspect literals, operators, constructors, generic arguments, factories, or method signatures.
3. **Review every usage of the variable.** Especially reassignments, overloaded calls, subclass-only operations, numeric arithmetic, generic methods, and member accesses.
4. **Compile and run meaningful tests.** Some changes cause compile errors; others still compile while silently altering behavior, such as integer vs. floating-point division or different overloaded methods.
5. **Keep type intent clear during code review.** If refactoring frequently swaps implementations or the type is an important contract, consider writing explicit types.
6. **Add casts only for valid business reasons.** Casting merely to "preserve the old type" can hide data conversions or lose precision.

### Before–After Illustration: Preserving an Interface Contract

Before:

```java
var data = new java.util.ArrayList<String>(); // ArrayList<String>
// data = new java.util.LinkedList<String>();  // compile error
```

After, if the intent is to allow swapping implementations:

```java
java.util.List<String> data = new java.util.ArrayList<>();
data = new java.util.LinkedList<>(); // valid
```

When switching from `ArrayList` to `LinkedList`, explicitly declaring `List<String>` keeps the type contract stable. Avoid forcing `var data = (List<String>) new ArrayList<String>();` when an explicit type states the intent more clearly.

### Before–After Illustration: Preserving Integer Arithmetic

If integer division is intentional:

```java
var pageCount = 5 / 2; // int, value 2
```

If a decimal result is desired:

```java
var average = 5.0 / 2; // double, value 2.5
```

Update code according to concrete business requirements, because type choice directly affects computed values.

## 14. Self-Check Exercises

Each snippet is an **independent** scenario; do not run duplicate variable declarations together.

**Question 1.** When `var x = 1;` is changed to `var x = 1L;`, how does the type change? Is `x = 2;` still valid?

**Question 2.** When `var p = 4 / 2;` is changed to `var p = 4.0 / 2;`, how do the type and value of `p` change?

**Question 3.** What is the type of `items` in `var items = new ArrayList<>();` (assuming `ArrayList` is imported)? If changed to `new ArrayList<String>()`, what changes?

**Question 4.** Given `List<String> loadNames()`, what is the type of `var names = loadNames();`? If the method body changes `new ArrayList<>()` to `new LinkedList<>()` while keeping the signature intact, does `names`'s type change?

**Question 5.** Why cannot `var value = "42";` and `var value = 42;` be swapped arbitrarily in arithmetic operations?

**Question 6.** Is `var action = () -> System.out.println("Hi");` valid? How to fix it?

**Question 7.** When changing `var something = List.of("A");` to `var something = new ArrayList<String>(List.of("A"));`, what should you review besides the type name?

**Answers:**

1. From `int` to `long`. `x = 2;` remains valid because `int` widens to `long` on assignment.
2. From `int` with value `2` to `double` with value `2.0`; the type changes even though the represented value carries the same mathematical meaning in this example.
3. `new ArrayList<>()` in a `var` context with no arguments is inferred as `ArrayList<Object>`; `new ArrayList<String>()` gives `ArrayList<String>`, strengthening element type checking.
4. `List<String>`. It does not change when only the implementation inside the method body changes while the return signature stays `List<String>`.
5. `"42"` is `String` while `42` is `int`; applicable operators and methods differ, potentially changing results or causing compile errors.
6. Invalid because the lambda lacks a target type. Example fix: `Runnable action = () -> System.out.println("Hi");`.
7. Static type changing from `List<String>` to `ArrayList<String>`; object changing from an unmodifiable list to a mutable list; review APIs, assignments, logic relying on mutability, and tests.

## 15. Summary and Currently Valid References

- When using `var`, **the variable's type depends on the full type of the initializer** at the current compilation.
- **Editing the initializer in source code** can change the type upon recompilation; **reassigning values at runtime** does not change a variable's type.
- Literals, operators, casts, method calls, constructors, generics, diamond `<>`, and conditional expressions can all affect the inferred type.
- Changing an initializer can impact **overload resolution, assignment checks, numeric precision, available APIs, generic types, and runtime behavior**.
- `var` has no explicit target type on the left-hand side; to preserve a type contract across implementation changes, explicit types are often more maintainable.

Official documentation:

- [Java Language Specification SE 26 – §14.4 Local Variable Declarations](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html#jls-14.4): `var` type inference from an initializer as a standalone expression.
- [Java Language Specification SE 26 – §15.2 Expressions](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html#jls-15.2): expressions and type contexts.
- [Java Language Specification SE 26 – §15.25 Conditional Operator](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html#jls-15.25): typing of conditional expressions.
- [JEP 286 – Local-Variable Type Inference](https://openjdk.org/jeps/286): design of `var` since Java 10.
- [OpenJDK Project Amber – Local Variable Type Inference Style Guidelines](https://openjdk.org/projects/amber/guides/lvti-style-guide): balancing type inference and code readability.
