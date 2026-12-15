# `var` Combined with Diamond `<>` in Constructor Calls (Java 10+)

## 1. Lesson Objectives

In Java, both `var` and the diamond operator `<>` support type inference to reduce repetition when declaring generic variables. However, they operate at **two different positions**:

- **`var` on the left-hand side**: the compiler infers the **static type of the local variable** from the initializer expression.
- **`<>` in the constructor call**: the compiler infers the **generic type arguments** of the instantiated class, based on the context and arguments passed to the constructor.

Both mechanisms are checked at **compile time**. They do not turn Java into a dynamically typed language and do not attempt to deduce the programmer's intent from statements written afterward.

This lesson focuses on combining `var` with the diamond operator, how to preserve generic type information when creating `List`, `ArrayList`, `Map`, and `HashMap`, and how to avoid unintentionally inferring `Object`. All examples use syntax still applicable in JDK 17+.

## 2. Where Does Diamond Infer Type Arguments From?

Suppose you want to create a list of strings. The explicit way:

~~~java
ArrayList<String> names = new ArrayList<String>();
~~~

With diamond:

~~~java
ArrayList<String> names = new ArrayList<>();
~~~

The compiler sees the left-hand side has type **`ArrayList<String>`**, so the `new ArrayList<>()` call has its type argument inferred as `String`. When declaring against an interface, the same rule applies:

~~~java
List<String> names = new ArrayList<>();
Map<String, Integer> counts = new HashMap<>();
~~~

The examples in this section are snippets placed inside a method, assuming `java.util` classes have been imported.

- `List<String>` provides the **target type** for the `ArrayList` creation expression.
- `Map<String, Integer>` helps diamond infer both the key type `String` and the value type `Integer`.
- `names.add("An")` is allowed; `names.add(100)` is rejected at compile time.
- `counts.put("Java", 10)` is valid; `counts.put(10, "Java")` is rejected by the key/value types.

Diamond **is not a raw type**: the `new ArrayList<>()` syntax still requires the compiler to determine the generic type arguments.

## 3. What Happens When Using `var` and Diamond Together?

Consider these three declarations separately:

~~~java
List<String> first = new ArrayList<>();
var second = new ArrayList<String>();
var third = new ArrayList<>();
~~~

| Declaration | Inferred/Declared Static Type | Source of Generic Information |
| --- | --- | --- |
| `first` | `List<String>` | `String` appears in the target type on the left |
| `second` | `ArrayList<String>` | `String` appears directly in the constructor call |
| `third` | `ArrayList<Object>` | No target type or constructor argument provides a specific element type |

In `var third = new ArrayList<>();`, `var` itself needs to infer the type from the right-hand expression, so **there is no `List<String>` declaration acting as a target type for diamond**. The empty constructor also contains no element data. When there are no more specific constraints, the generic type argument is inferred as `Object`, and the variable's type is **`ArrayList<Object>`**.

This produces behavior that can be misleading:

~~~java
var items = new ArrayList<>(); // ArrayList<Object>
items.add("Java");
items.add(10);                  // int is boxed to Integer

Object a = items.get(0);
// items.get(0).toUpperCase(); // Error: return type is Object
~~~

Both `String` and `Integer` are subtypes of `Object`, so both can be added to `ArrayList<Object>`. This is **static type checking with a broad type**, not changing the type of `items` per element.

**Specifically:** the compiler does not look at subsequent `add` statements to retroactively infer `String` or `Integer`. The variable's type is already determined at declaration.

## 4. Three Ways to Preserve Proper Generic Information

### Approach 1: Explicit type on the left, diamond on the right

~~~java
List<String> names = new ArrayList<>();
Map<String, Integer> ages = new HashMap<>();
~~~

Advantage: type information appears right at the declaration site; the variable depends on the `List` or `Map` interface rather than the implementation class. This approach is very suitable when creating empty collections.

### Approach 2: `var` on the left, explicit generic in the constructor

~~~java
var names = new ArrayList<String>();
var ages = new HashMap<String, Integer>();
~~~

The inferred types are `ArrayList<String>` and `HashMap<String,Integer>`, respectively. Even though `var` is used, the type arguments `String` and `Integer` are not lost at all.

Trade-off: `var names` has static type **`ArrayList<String>`**, not the `List<String>` interface. If the rest of the method should work with the interface, consider Approach 1.

### Approach 3: Use diamond while passing generic info via constructor arguments

~~~java
List<String> original = List.of("An", "Binh");
var copied = new ArrayList<>(original);
copied.add("Chi");
~~~

The `ArrayList` constructor receives a source collection whose element type is already known. From `List<String>`, the compiler infers `E = String`; then `var` infers **`ArrayList<String>`**.

Shorter example:

~~~java
var names = new ArrayList<>(List.of("An", "Binh"));
// names has type ArrayList<String>
names.add("Chi");
// names.add(42); // Compile error: Integer is not String
~~~

Here the `String` type information comes from the `List.of("An", "Binh")` expression passed to the constructor. Therefore **`var` combined with diamond is not automatically wrong**: what matters is whether the constructor has enough type data.

## 5. When the Source Is an Empty Collection

This is a case where it is very easy to infer a broader type than intended:

~~~java
var a = new ArrayList<>();                    // ArrayList<Object>
var b = new ArrayList<>(List.of());           // ArrayList<Object>
var c = new ArrayList<String>();              // ArrayList<String>
var d = new ArrayList<>(List.<String>of());   // ArrayList<String>
List<String> e = new ArrayList<>();            // List<String>
~~~

Explanation:
1. `a`: empty constructor and no target type to infer `String`.
2. `b`: `List.of()` takes no elements, so it provides no specific element type either; in this context it infers `Object`.
3. `c`: `String` is written directly on the constructor.
4. `d`: `List.<String>of()` uses a **type witness** to explicitly state the source list is `List<String>`; `ArrayList`'s diamond infers `String`.
5. `e`: `List<String>` on the left provides the target type.

`List.of(...)` creates a list whose elements cannot be added or removed, whereas `new ArrayList<>(List.of(...))` creates a **modifiable `ArrayList` copy**. Copying does not turn `ArrayList` into an immutable collection.

When you need an empty list with a clear element type, prefer the straightforward way:

~~~java
List<String> names = new ArrayList<>();
// or
var names2 = new ArrayList<String>();
~~~

The two statements use two different variable names so they can sit in the same block. It is not that `var` always forces specifying the generic on the constructor; this is a choice to avoid under-constrained inference.

## 6. Complete Example That Compiles and Runs on Java 17+

Create a file **VarDiamondDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class VarDiamondDemo {
    public static void main(String[] args) {
        // No element info: ArrayList<Object>.
        var mixed = new ArrayList<>();
        mixed.add("Java");
        mixed.add(10);
        System.out.println("mixed size = " + mixed.size());
        System.out.println("mixed types = "
                + mixed.get(0).getClass().getSimpleName() + ", "
                + mixed.get(1).getClass().getSimpleName());

        // Use var while explicitly specifying generic at constructor.
        var names = new ArrayList<String>();
        names.add("An");
        names.add("Binh");
        System.out.println("names first = "
                + names.get(0).toUpperCase());

        // Target type on the left helps diamond infer String.
        List<String> typed = new ArrayList<>();
        typed.add("Chi");
        System.out.println("typed first = "
                + typed.get(0).toUpperCase());

        // Constructor infers from List<String> argument.
        var copied = new ArrayList<>(List.of("Mai", "Lan"));
        copied.add("Hoa");
        System.out.println("copied = "
                + String.join(", ", copied));

        // Explicitly specify both generic arguments for Map.
        var ages = new HashMap<String, Integer>();
        ages.put("An", 20);
        System.out.println("age of An = " + ages.get("An"));

        // Target type via the Map interface.
        Map<String, Integer> scores = new HashMap<>();
        scores.put("Java", 100);
        System.out.println("score Java = " + scores.get("Java"));

        // Copy from an empty list with Long type witness.
        var ids = new ArrayList<>(List.<Long>of());
        ids.add(5L);
        System.out.println("first id = " + ids.get(0));
    }
}
~~~

Run in the folder containing the file, using JDK 17 or later:

~~~bash
javac VarDiamondDemo.java
java VarDiamondDemo
~~~

**Exact output:**

~~~text
mixed size = 2
mixed types = String, Integer
names first = AN
typed first = CHI
copied = Mai, Lan, Hoa
age of An = 20
score Java = 100
first id = 5
~~~

**Things to observe:**
- `mixed` has type `ArrayList<Object>`, so it accepts both strings and boxed numbers. `getClass()` only reflects the object's class at runtime; it does not change the static type of elements read via `mixed.get(...)`.
- `names` has type `ArrayList<String>`; therefore `get(0).toUpperCase()` passes compile-time checking.
- `typed` has static type `List<String>`, while the object is `ArrayList<String>`. The distinction between interface and implementation class is an intentional design choice.
- `copied` infers `ArrayList<String>` thanks to the element type of the list passed to the constructor.
- `ages` preserves both key and value types accurately; `scores` does the same but is declared via the `Map` interface.
- `ids` has type `ArrayList<Long>` because `List.<Long>of()` supplies concrete generic information.

The program does not depend on `HashMap` iteration order: it only retrieves values by known keys, so the output above is deterministic.

## 7. Cases That Do Not Compile and How to Fix Them

The examples below are **intentionally invalid**; they are not part of the complete program in Section 6.

### 7.1. Assuming `add` calls help infer `String`

~~~java
var words = new ArrayList<>(); // ArrayList<Object>
words.add("one");
words.add("two");
// String first = words.get(0); // Error: Object cannot be directly assigned to String
~~~

Fix by explicitly specifying the type right in the initializer or target type:

~~~java
var words = new ArrayList<String>();
words.add("one");
String first = words.get(0);
~~~

The two examples are two independent snippets and are not placed in the same scope because the variable name `words` collides.

### 7.2. Confusing `ArrayList<Object>` with `List<String>`

~~~java
var data = new ArrayList<>();
// List<String> names = data; // Compile error
~~~

`data` has type `ArrayList<Object>`. Java generics are **invariant**: `List<Object>` is not `List<String>`, even though every `String` object is an `Object`. You cannot automatically "narrow" the element type upon assignment.

Proper fix: choose `List<String> data = new ArrayList<>();` or `var data = new ArrayList<String>();` from the start when the actual intent is a list of strings.

### 7.3. Using `var new HashMap<>()` while expecting the compiler to infer Map key/value from `put` calls

~~~java
var map = new HashMap<>(); // HashMap<Object, Object>
map.put("Java", 10);
map.put(7, "seven");       // Still valid under generic Object/Object
~~~

Fix so the compiler validates the data:

~~~java
var map = new HashMap<String, Integer>();
map.put("Java", 10);
// map.put(7, "seven"); // Error: wrong key type and wrong value type
~~~

### 7.4. Confusing diamond with raw type

~~~java
var typed = new ArrayList<>(); // ArrayList<Object>, generic
~~~

The `<>` syntax triggers generic type inference; it does not disable generics. A raw form like `new ArrayList()` provides no type arguments and can lose useful type checking. In modern Java code, prefer parameterized types and avoid using raw types to "bypass" inference errors.

### 7.5. Confusing generic type inference with variable type inference

~~~java
var list = new ArrayList<>(List.of(1, 2, 3));
list.add(4);
System.out.println(list.get(0).intValue()); // 1
~~~

The first line involves **two logical steps**: diamond infers `Integer` from the constructor argument, then `var` infers the `ArrayList<Integer>` type of the complete expression. From there, method calls on elements are checked as `Integer`, not `Object`.

## 8. `var` Can Expose the Implementation Type Instead of the Interface

Compare these two declarations:

~~~java
List<String> names = new ArrayList<>();
var otherNames = new ArrayList<String>();
~~~

Both manage `String` elements, but differ in the **static type of the variable**:
- `names`: `List<String>`, representing the list operation contract.
- `otherNames`: `ArrayList<String>`, allowing calls to `ArrayList`-specific methods as well.

For example, `otherNames.ensureCapacity(100)` is valid because the static type is `ArrayList<String>`, whereas `names.ensureCapacity(100)` is invalid when the variable only has static type `List<String>`. That is a difference in the available API, not in element data.

Therefore, you should not convert **every** interface-typed declaration to `var` by default. When reducing coupling to the implementation class is needed, an explicit `List<T>` or `Map<K,V>` declaration remains the clear choice.

## 9. Type Erasure and Correctly Interpreting Runtime Results

Given:

~~~java
var strings = new ArrayList<String>();
var objects = new ArrayList<>();
// strings.add(42); // Compile error: Integer is invalid for ArrayList<String>
objects.add(42);    // Valid for ArrayList<Object>
~~~

Java checks generic type arguments during compilation. Due to **type erasure**, most generic parameter information is no longer reflected as a distinct class at runtime: `strings.getClass()` and `objects.getClass()` both refer to the `ArrayList` class.

You cannot use a `getClass()` call to deduce whether an instance is `ArrayList<String>` or `ArrayList<Object>`. It is the **compile-time declared type** that governs operations such as `add` and the return type of `get`.

When reading an `Object` and actually needing to use the `String` API, narrow the type safely:

~~~java
var mixed = new ArrayList<>();
mixed.add("Java");
Object value = mixed.get(0);
if (value instanceof String text) {
    System.out.println(text.toUpperCase()); // JAVA
}
~~~

Pattern matching `instanceof` here is valid in JDK 17+. It does not turn `mixed` into `ArrayList<String>`; `text` is simply a type-checked variable scoped to the conditional branch.

## 10. Choosing the Right Style

| Need | Recommended Declaration | Reason |
| --- | --- | --- |
| Empty list with specific element type, preferring interface | `List<String> list = new ArrayList<>();` | Has target type, avoids inferring `Object` |
| Empty list while wanting to use `var` | `var list = new ArrayList<String>();` | Generic is clear enough on constructor |
| Copy from an existing `List<String>` | `var copy = new ArrayList<>(source);` | Type of `source` helps infer `String` |
| Empty map with defined key/value | `Map<String,Integer> map = new HashMap<>();` | Keys and values are strictly checked from the start |
| Collection genuinely needing to hold multiple object types | Specify `List<Object>` intentionally | Shows a deliberate choice of wide element type so readers do not guess wrongly |
| No need to mutate the list | `var names = List.of("A", "B");` | Infers `List<String>`; no need to create an extra `ArrayList` |

Practical rule: check **whether the inferred type matches the intended data contract** before picking the shortest syntax. If the right-hand expression already clearly reveals the type, `var` can be very helpful. If both sides require inference without sufficiently informative arguments, write the generic explicitly on one side.

## 11. Self-Check Questions

**1. What type does `var list = new ArrayList<>();` usually have?**  
`ArrayList<Object>`, because there is no target type and the empty constructor gives no specific element type.

**2. Why can `List<String> list = new ArrayList<>();` accept `String`?**  
The target type `List<String>` helps diamond infer the generic argument `String`.

**3. What type does `var list = new ArrayList<>(List.of("A", "B"));` have?**  
`ArrayList<String>`, because the `String` type is inferred from the source elements passed into the constructor.

**4. Do the two statements below have the same static type?**

~~~java
List<String> a = new ArrayList<>();
var b = new ArrayList<String>();
~~~

No. Variable `a` has static type `List<String>`, while variable `b` has static type `ArrayList<String>`; both preserve the exact element type `String`.

**5. Does `var list = new ArrayList<>(); list.add("A");` make `list` become `ArrayList<String>`?**  
No. The static type was already decided at the declaration line; subsequent `add` statements do not participate in re-inference.

**6. Is `new ArrayList<>()` equivalent to `new ArrayList()`?**  
No. The diamond asks for generic inference; the form without type arguments in `new ArrayList()` is a raw type and should be avoided in modern Java code.

## 12. Key Takeaways

- **`var`** infers the **variable's** type, while **`<>`** infers the **constructor's generic arguments**.
- With `var list = new ArrayList<>();`, lack of type information leads to `ArrayList<Object>`; this is still completely **statically typed**.
- You can safely combine `var` and diamond if the **constructor argument** carries enough type information, such as `new ArrayList<>(List.of("A"))`.
- To ensure `List<String>`, `Map<String,Integer>`, or another generic type, put that information in the **target type** or the **constructor**, rather than relying on later usage statements.
- In code needing a clear interface contract, explicit `List<T>` and `Map<K,V>` are often easier to maintain.

**Further reading:** [Oracle — Local Variable Type Inference (JDK 17)](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html), [Dev.java — Type Inference](https://dev.java/learn/generics/type-inference/), and [OpenJDK — Local Variable Type Inference Style Guidelines](https://github.com/openjdk/amber-docs/blob/master/site/guides/lvti-style-guide.md).
