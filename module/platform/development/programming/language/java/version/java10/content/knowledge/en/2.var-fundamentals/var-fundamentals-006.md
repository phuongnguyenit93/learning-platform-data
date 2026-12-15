# Variable Type After Reassignment: `var` in Java 10+

## 1. Objectives and core conclusion

In Java, when you write `var` to declare a local variable, the compiler **infers the type exactly once, from the initializer expression**. Subsequent assignments can change **the value or object the variable references**, but **do not change the variable's static type**.

Example:

```java
var number = 10; // Inferred static type is int
number = 20;     // Valid: type is still int
// number = "20"; // Compile error: String cannot be assigned to int
```

In terms of type checking, the example above is equivalent to:

```java
int number = 10;
number = 20;
```

**Keep in mind:** Java remains a **statically typed** language when using `var`. `var` is not a dynamically typed variable and does not cause the compiler to re-infer the type after each assignment. This rule has applied from Java 10 through modern Java versions.

After this lesson, you will know how to predict a variable's type after reassignment, determine which assignments are valid, distinguish static type from runtime object type, and choose the right declaration when you expect to change values or implementations.

## 2. Distinguishing declaration, type inference, and reassignment

Look at three points in time:

```java
var message = "start"; // (1) Declaration + initialization: infers String
message = "running";   // (2) Reassignment: checks that the new value is compatible with String
message = null;        // (3) Reassignment: null is valid for reference type String
```

| Moment | What the compiler does | What does not happen |
| --- | --- | --- |
| `var message = "start";` | Uses the initializer expression's type and infers `String`. | Does not create an "untyped" variable. |
| `message = "running";` | Checks whether the new assignment is compatible with `String`. | Does not re-run `var` type inference. |
| `message = null;` | Allows `null` because `String` is a reference type. | Does not change the variable's type into a "null type". |

You can think of `var name = initializer;` as a type computation at **compile time**. Afterward, most rules applying to the variable are identical to writing `String name`, `int name`, `List<String> name`, or the corresponding explicit type.

**Terminology note:**

- **Static type / declared type:** the type the compiler uses to check assignments and method calls.
- **Current value:** the data the variable currently holds; it may change after an assignment.
- **Runtime type of the object:** for a reference variable, this is the actual class of the object currently pointed to. This class can differ across assignments, yet must remain compatible with the variable's static type.

## 3. Valid reassignments based on the initial type

In the statement `variable = expression;`, the compiler checks whether the value of `expression` can be **converted in an assignment context** to the fixed type of `variable`. The two sides do not have to have identically written types: Java supports conversions such as **widening primitive conversion**, **widening reference conversion**, and **boxing/unboxing**.

### 3.1. Assigning the exact same type

```java
var count = 1;          // int
count = 2;              // Valid: int -> int

var label = "pending";  // String
label = "done";         // Valid: String -> String
```

If the new value cannot be converted to the static type, the assignment does not compile:

```java
var count = 1;          // int
// count = 2.5;         // Error: double cannot be implicitly assigned to int
// count = "two";       // Error: String cannot be assigned to int
```

### 3.2. Assignment with widening primitive conversion

```java
var total = 10L;     // long
total = 20;          // Valid: int is widened to long; total remains long

var ratio = 1.5;     // double
ratio = 3;           // Valid: int is widened to double; ratio remains double
```

The value `20` starts as an `int` expression, but is converted to `long` **for assignment** into `total`. This is a conversion of the **value**, not a change in the **variable's** type.

The reverse direction is not automatically valid:

```java
var total = 10;      // int
// total = 20L;      // Error: long -> int is a narrowing conversion
// total = 2.5;      // Error: double -> int is a narrowing conversion

total = (int) 2.5;   // Valid via explicit cast; total remains int, value 2
```

Do not mechanically replace `long total = 10;` with `var total = 10;`: the literal `10` shifts the variable's type from `long` to `int`. If you want `long` while using `var`, write `var total = 10L;`.

### 3.3. Boxing and unboxing do not change the variable's type

```java
var primitive = 1;                  // int
primitive = Integer.valueOf(2);     // Valid: Integer is unboxed to int
// primitive = null;                // Error: null cannot be assigned to int

var wrapper = Integer.valueOf(1);  // Integer
wrapper = 2;                       // Valid: int is boxed to Integer
wrapper = null;                    // Valid: Integer is a reference type
```

When `wrapper` is assigned `2`, the variable still has type `Integer`. When `primitive` receives an `Integer`, the variable still has type `int`.

**Caution:** If an `Integer` expression evaluates to `null` and you assign it to an `int`, unboxing can throw a `NullPointerException` at runtime. `var` does not automatically eliminate this risk.

### 3.4. An exception to know: integer constants that fit in `byte`, `short`, or `char`

Do not overgeneralize that "every narrowing conversion in assignment is forbidden." Java allows certain integer **constant expressions** to be implicitly narrowed if the value fits within the target type's range.

```java
var small = (byte) 1; // Inferred type is byte
small = 2;            // Valid: int constant 2 fits in byte range
// small = 200;        // Error: 200 cannot be represented by byte

int next = 3;
// small = next;       // Error: next is an int variable, not an eligible constant expression
```

Even though `small = 2` is valid, the type of `small` remains `byte`. This rule belongs to **assignment conversion**, not a new type-inference mechanism.

## 4. Reference types: the object can change, the variable's type stays fixed

A reference variable holds a reference to an object. Upon reassignment, the pointed-to object can change. **The static type of the variable remains unchanged**.

### 4.1. Assigning another object of the same type

```java
var builder = new StringBuilder("A"); // Static type: StringBuilder
builder = new StringBuilder("B");     // Valid; still StringBuilder
// builder = new StringBuffer("C");   // Error: StringBuffer is not StringBuilder
```

The two `StringBuilder` objects can be distinct, yet that does not mean the variable's type changes.

### 4.2. Subtypes can be assigned to a supertype/interface variable

Given an interface `Pet` and two classes `Dog`, `Cat` both implementing `Pet`:

```java
Pet pet = new Dog(); // Static type: Pet
pet = new Cat();     // Valid: Cat implements Pet
```

After the assignment, the **static type is still `Pet`**, while the current object has runtime class `Cat`. When calling a method defined by `Pet`, Java executes the implementation corresponding to the current object (polymorphism).

If you write `var pet = new Dog();`, the inferred type is `Dog`, so `pet = new Cat();` **is invalid** when `Dog` and `Cat` are sibling classes. `var` does not automatically pick the common type `Pet` just because later assignments might want to use a different class.

Syntactically, you can cast the initializer so `var` infers the interface:

```java
var pet = (Pet) new Dog(); // Inferred static type is Pet
pet = new Cat();           // Valid
```

However, when the **interface is the design intent**, writing `Pet pet = new Dog();` is usually clearer and avoids a cast solely to steer inference.

### 4.3. Widening reference assignment does not make the variable a subtype

```java
Object value = "Java";  // Static type: Object
value = Integer.valueOf(7); // Valid: Integer is an Object
```

Initially `value` points to a `String`, then to an `Integer`. The compiler still sees `value` as `Object`; you cannot directly call methods that exist only on `String` or `Integer`. When you need to handle behavior by runtime type, you can use `instanceof` and pattern matching as appropriate.

Note: `var value = new Object();` also infers `Object`, so it can accept `String` and `Integer` objects later. That is because **the initial type was already broad**, not because `var` turns into dynamic typing.

## 5. Switching implementations: how do generics and interfaces interact?

This is where misconceptions about "the type after reassignment" commonly cause errors.

```java
var names = new java.util.ArrayList<String>(); // ArrayList<String>
names = new java.util.ArrayList<String>();      // Valid
// names = new java.util.LinkedList<String>();  // Error: LinkedList<String> is not ArrayList<String>
```

Both `ArrayList<String>` and `LinkedList<String>` implement `List<String>`, yet **`names` was inferred as the concrete class `ArrayList<String>`**. Assigning a `LinkedList<String>` will not make the compiler widen `names` to `List<String>`.

When you need to switch implementations, declare the interface:

```java
java.util.List<String> names = new java.util.ArrayList<>();
names = new java.util.LinkedList<>(); // Valid: both are List<String>
```

Another notable case:

```java
var items = java.util.List.of("An");        // Static type: List<String>
items = new java.util.ArrayList<String>(); // Valid: still List<String>
items.add("Binh");                          // Valid on the current ArrayList
```

`List.of(...)` creates a list whose **elements cannot be modified**; it does not make the **variable** `final`. Once `items` is assigned a new `ArrayList`, calling `add` operates on the new object. Distinguish:

- **Variable reassignment:** changing the held reference, e.g., `items = ...`.
- **Object mutation:** calling `items.add(...)` or a content-modifying method.
- **Static type:** `List<String>` across both assignments in the example above.
- **Modifiability of the object:** depends on the current implementation, not solely on `var`.

### The diamond operator `<>` trap

```java
var values = new java.util.ArrayList<>(); // Usually infers ArrayList<Object>
values.add("An");
values.add(42);                           // Also valid because elements are Object
```

If the intent is a list of `String`, write `var values = new ArrayList<String>();` (with appropriate imports) or `List<String> values = new ArrayList<>();`. Subsequent `add` calls or assignments **do not make the compiler recompute** the variable's generic type.

## 6. `null`, `final`, and common points of confusion

### 6.1. `null` does not determine a type in an initializer

```java
// var text = null; // Invalid: cannot infer type from the null literal

var text = "hello"; // String
text = null;        // Valid: static type remains String

String otherText = null; // Valid: already has an explicit type
```

For primitive variables such as `int` or `boolean`, `null` cannot be a value of the variable.

### 6.2. `final var` forbids reassignment, not locking the object

```java
final var names = new java.util.ArrayList<String>();
names.add("An"); // Valid: the ArrayList object is still mutable
// names = new java.util.ArrayList<String>(); // Error: cannot reassign a final variable
```

`final` controls whether the **variable can be reassigned**. `var` controls how the **type is written at declaration**. The two properties are independent.

### 6.3. `+=` follows different rules from `=`

For numeric types, compound assignment operators can perform an implicit conversion according to Java's own rules:

```java
var count = 5;   // int
count += 2.8;    // Valid: the addition result is converted back to int, count is 7
// count = count + 2.8; // Error: the sum has type double
```

This does **not** mean the type of `count` changes to `double` and then back to `int`. The type of `count` is `int` from start to finish. For monetary values, measurements, or calculations with fractional parts, avoid using `+=` in ways that cause unintended truncation.

## 7. Compilable and runnable Java 17+ example

Create a file named **`ReassignmentTypeDemo.java`** with the following full content:

```java
import java.util.ArrayList;
import java.util.LinkedList;
import java.util.List;

public class ReassignmentTypeDemo {
    interface Pet {
        String speak();
    }

    static final class Dog implements Pet {
        @Override
        public String speak() {
            return "woof";
        }
    }

    static final class Cat implements Pet {
        @Override
        public String speak() {
            return "meow";
        }
    }

    public static void main(String[] args) {
        var count = 1;                // int
        count = 5;                    // int

        var distance = 10L;           // long
        distance = 3;                 // int -> long

        var price = 10.0;             // double
        price = 7;                    // int -> double

        var label = "initial";        // String
        label = null;                 // String, value null

        var names = new ArrayList<String>(List.of("An"));
        names = new ArrayList<String>(List.of("Binh"));
        names.add("Lan");             // Mutates object, does not reassign

        List<String> queue = new ArrayList<>();
        queue = new LinkedList<>(List.of("Nam"));

        Pet pet = new Dog();
        var firstSound = pet.speak(); // String
        pet = new Cat();             // Static type remains Pet

        System.out.println("count=" + count);
        System.out.println("distance=" + distance);
        System.out.println("price=" + price);
        System.out.println("labelNull=" + (label == null));
        System.out.println("names=" + names);
        System.out.println("queue=" + queue);
        System.out.println("firstSound=" + firstSound);
        System.out.println("currentSound=" + pet.speak());
        System.out.println("runtimeClass=" + pet.getClass().getSimpleName());
    }
}
```

Compile and run in the directory containing the file using JDK 17 or newer:

```bash
javac -encoding UTF-8 ReassignmentTypeDemo.java
java ReassignmentTypeDemo
```

**Exact output:**

```text
count=5
distance=3
price=7.0
labelNull=true
names=[Binh, Lan]
queue=[Nam]
firstSound=woof
currentSound=meow
runtimeClass=Cat
```

**Analysis:**

1. `count` is `int` both before and after receiving `5`.
2. `distance` is `long` even though the next assigned expression is `int`; `price` is `double` even when receiving `int`.
3. `label` retains type `String` after receiving `null`.
4. `names` is `ArrayList<String>`; the new assignment creates a different `ArrayList`. `add` only modifies the contents of the current object.
5. `queue` has type `List<String>`, so it can switch from `ArrayList` to `LinkedList`.
6. `pet` has static type `Pet`; its runtime class is `Dog` and then `Cat`, leading to different `speak()` results. `firstSound` is a string retrieved before reassigning `pet`, so it remains `"woof"`.

This example does not rely on `Map` iteration order or random values to determine stdout.

## 8. Compile-error cases and how to fix them

The following snippets **intentionally contain errors** to highlight misconceptions; do not add them directly to the runnable program in section 7.

### Error A: Assuming `var` changes type with a new value

```java
var x = 100;   // int
x = "100";     // Error: String cannot be assigned to int
```

**Fix:** If the variable truly holds text, choose `String x = "100";` from the outset. If both numbers and text are needed at different times, design a clear API and data model; use `Object` only when multi-type storage is intentional.

### Error B: Assuming `var` automatically widens `int` to `long`

```java
var duration = 1; // int
duration = 10L;   // Error: long -> int cannot be assigned implicitly
```

**Fix:** `var duration = 1L;` or `long duration = 1;`.

### Error C: Assuming two implementations of the same interface are interchangeable for any variable

```java
var list = new java.util.ArrayList<String>();
list = new java.util.LinkedList<String>(); // Error
```

**Fix:** `List<String> list = new ArrayList<>();` (with imports) if you want flexibility to switch implementations.

### Error D: Confusing `final` with object immutability

```java
final var list = new java.util.ArrayList<String>();
list.add("ok");                            // Valid
list = new java.util.ArrayList<String>();  // Error: final
```

**Fix:** Use `final` only when you want to prevent reassignment. To restrict content changes, choose a data structure or API with appropriate immutability guarantees.

### Error E: Assuming changing the runtime class unlocks methods on the static type

```java
Object value = "Java";
value = new java.util.ArrayList<String>();
// value.add("An"); // Error: Object does not declare method add
```

**Fix:** Use a type/interface that provides the operations actually needed, or check the type before handling specialized operations.

## 9. Choosing `var` or an explicit type when reassigning

Consider practical needs before writing a declaration:

| Situation | Suggested declaration | Why |
| --- | --- | --- |
| Local counter variable with a clear type source | `var count = 0;` | `int` is clear from the initializer, small scope. |
| Variable needing `long` for arithmetic or API | `long size = 0;` or `var size = 0L;` | Preserves the intended type right at declaration. |
| Only replacing the object with instances of the same class | `var builder = new StringBuilder();` | Concrete class type is clear from the constructor. |
| Wanting to switch `ArrayList` to `LinkedList` | `List<String> list = new ArrayList<>();` | Expresses the interface as the type contract. |
| Wanting to accept multiple `Pet` implementations | `Pet pet = new Dog();` | Static type is broad enough and intent is obvious. |
| Not wanting the variable reassigned | `final var name = "A";` | Keeps the inferred type while forbidding reassignment. |
| Initializer's return type is ambiguous | Explicit type (e.g., `List<Item> items = loadItems();`) | Reduces lookup effort and avoids type misunderstandings. |

Principle: **choose the declared type to express the contract you want to maintain throughout the variable's scope**. When changing values, check compatibility with that contract. Using `var` is simply a way for the compiler to fill in the initial type name for you.

### Checklist when reading or reviewing code

1. Identify the **initializer expression** of the `var` variable.
2. Determine the **static type** inferred at the declaration line, including generics and numeric literal kinds.
3. For each reassignment, evaluate **assignment conversion** to the **initial static type**.
4. If assigning a different object, distinguish the **runtime class** from the **static type**.
5. If implementations will be swapped, consider declaring an explicit **interface/supertype**.
6. Distinguish **reference reassignment**, **object state mutation**, and **assigning `null`**.
7. If encountering `final` or `+=`, apply their specific rules; do not infer that `var` allows changing types.

## 10. Self-check

**Question 1.** After `var x = 1; x = 2;`, what is the type of `x`?

**Question 2.** Does `var x = 1L; x = 2;` compile? What is the type of `x` after the assignment?

**Question 3.** Does `var x = "Hello"; x = null;` compile? What is the type of `x`?

**Question 4.** Does `var items = new ArrayList<String>(); items = new LinkedList<String>();` (with both classes imported) compile? Rewrite it so switching implementations is valid.

**Question 5.** Given `Pet pet = new Dog(); pet = new Cat();` where both classes implement `Pet`, what are the static type and runtime class of `pet` after the second statement?

**Question 6.** Why does `var count = 3; count += 2.5;` compile while `count = count + 2.5;` does not? What type does `count` have afterward?

**Question 7.** Given `final var names = new ArrayList<String>();`, how do `names.add("Lan");` and `names = new ArrayList<String>();` differ?

**Answers:**

1. `int`. Value changes, type does not.
2. Yes. `int` is widened to `long` upon assignment; `x` is always `long`.
3. Yes. `x` still has type `String`; `null` is valid for references.
4. No, because the inferred type is `ArrayList<String>`. Use `List<String> items = new ArrayList<>(); items = new LinkedList<>();`.
5. Static type `Pet`; the current object has runtime class `Cat`.
6. Compound assignment `+=` has a rule converting the result to the variable's type; regular assignment `=` does not implicitly narrow a `double` result to `int`. `count` remains `int` (value `5`).
7. `add` modifies the object's contents so it is valid; `names = ...` reassigns a `final` variable so it fails.

## 11. Summary and authoritative sources

- **`var` type inference occurs only at declaration.**
- **Every reassignment must be compatible with the fixed static type.**
- **Value, runtime object, and static type are three distinct concepts.**
- **Conversion during assignment is not re-inferring the type.**
- **When you need to swap implementations, declare an interface/supertype if appropriate.**
- **`final` controls reassignment; object mutability is a separate matter.**

Further reading that remains applicable:
- [JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): how `var` infers types from initializers.
- [OpenJDK / Project Amber — FAQ on `var`](https://github.com/openjdk/amber-docs/blob/master/site/guides/lvti-faq.md): directly addresses questions about variables with multiple assignments.
- [Java Language Specification `14.4 — Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se26/html/jls-14.html#jls-14.4): local variable declarations and type inference.
- [Java Language Specification `5.2 — Assignment Contexts](https://docs.oracle.com/javase/specs/jls/se26/html/jls-5.html#jls-5.2): valid conversions in assignments.
- [Java Language Specification `15.26 — Assignment Operators](https://docs.oracle.com/javase/specs/jls/se26/html/jls-15.html#jls-15.26): `=` and compound assignment operators.