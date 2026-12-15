# Type Inference with Explicit Generic Arguments When Using `var` (Java 10+)

## 1. Core Idea

In Java 10 and later, `var` allows declaring a **local variable** without writing the type on the left side of the `=` sign. The compiler infers the static type of the variable from **the type of the entire initializer expression**. When the expression is a generic object creation or generic method call, **explicit type arguments** written inside the expression can determine the exact type that `var` receives.

```java
var names = new ArrayList<String>();          // ArrayList<String>
var ids = new HashMap<String, Integer>();     // HashMap<String, Integer>
var emptyNames = Collections.<String>emptyList(); // List<String>
```

These lines require the appropriate imports from `java.util`. After inference completes, `names`, `ids`, and `emptyNames` are variables **with a fixed static type**. `var` does not turn Java into a dynamically typed language, nor does it disable generic type checking.

In this lesson, it is important to distinguish:

- **Type parameter**: a formal name such as `T`, `E`, `K`, and `V` declared by a generic class or method, for example `class Box<T>`.
- **Explicit type argument**: the actual type passed in, such as `String` or `Integer` in `new ArrayList<String>()` or `Collections.<String>emptyList()`.
- **Type inference**: the process by which the compiler determines missing types, including the type of a `var` variable and omitted type arguments.

Explicit type arguments give the compiler exact information directly inside the expression, especially when a generic expression does not have sufficiently specific input values to infer from on its own.

## 2. Specifying Type Arguments of a **Generic Class** During Object Creation

With the expression `new Class<TypeArgument>(...)`, the `<...>` after the class name specifies the type for the **generic class**:

```java
var names = new ArrayList<String>();             // ArrayList<String>
var ages = new HashMap<String, Integer>();       // HashMap<String, Integer>
var groups = new ArrayList<List<String>>();      // ArrayList<List<String>>
```

Assume `import java.util.*;` is present. These `var` declarations are equivalent in static type to:

```java
ArrayList<String> names = new ArrayList<String>();
HashMap<String, Integer> ages = new HashMap<String, Integer>();
ArrayList<List<String>> groups = new ArrayList<List<String>>();
```

Benefit: the left side does not have to repeat a long generic type, while the expression's type arguments remain clear. The compiler still performs checking:

```java
var names = new ArrayList<String>();
names.add("An");      // valid
// names.add(42);     // compile error: Integer is not compatible with String
String first = names.get(0); // no cast needed
```

Pay attention to the **exact type** of the variable: `var names = new ArrayList<String>()` creates a variable of type `ArrayList<String>`, rather than automatically widening the type to the `List<String>` interface. When you need to use the interface contract to make changing implementations easier, an explicit declaration is often clearer in intent:

```java
List<String> names = new ArrayList<>();
names = new LinkedList<>(); // valid because both are List<String>
```

Conversely, with `var names = new ArrayList<String>()`, directly assigning a `LinkedList<String>` to `names` will fail type checking because the variable was inferred as `ArrayList<String>`.

## 3. Comparing Explicit Type Arguments with the Diamond Operator `<>`

The diamond `<>` asks the compiler to infer type arguments instead of writing them out. The difference becomes clear when declaring the left side with `var`:

| Declaration | Static type of variable | Explanation |
| --- | --- | --- |
| `var a = new ArrayList<String>();` | `ArrayList<String>` | `String` is written explicitly. |
| `var b = new ArrayList<>();` | `ArrayList<Object>` | No other constraints for `E`, inferred as `Object`. |
| `var c = new ArrayList<>(List.of("A", "B"));` | `ArrayList<String>` | Constructor argument is `Collection<String>`, providing inference information. |
| `List<String> d = new ArrayList<>();` | `List<String>` | Target type on the left assists diamond inference; variable is declared as `List<String>`. |
| `var e = new HashMap<String, Integer>();` | `HashMap<String, Integer>` | `K` and `V` are written explicitly. |
| `var f = new HashMap<>();` | `HashMap<Object, Object>` | No information to choose specific `K` and `V`. |

An example that is easy to misread:

```java
var values = new ArrayList<>(); // ArrayList<Object>
values.add("hello");
values.add(10);                 // still valid because E is Object
```

The statement `add("hello")` **does not cause the previously inferred type to change from `Object` to `String`**. The type is determined once at declaration, and is not re-inferred from subsequent assignments or method calls.

Two ways to obtain `ArrayList<String>`:

```java
var values1 = new ArrayList<String>();           // specify type argument explicitly
var values2 = new ArrayList<>(List.of("hello")); // constructor has an argument with sufficient information
```

**Do not generalize that combining `var` and diamond always yields `Object`**: a constructor can provide type constraints from its arguments; only when inference information is missing does the result usually become `Object` or another bounded type according to the generic declaration.

## 4. Specifying Type Arguments of a **Generic Method** (Type Witness)

In addition to generic classes, a generic method also declares its own type parameters. When you need to explicitly specify type arguments at a method call site, place `<Type>` **immediately before the method name**, after the class/object name and the dot.

```java
var emptyStrings = Collections.<String>emptyList(); // List<String>
var emptyNumbers = List.<Integer>of();              // List<Integer>
var noValue = Optional.<Long>empty();                // Optional<Long>
var noStrings = Set.<String>of();                    // Set<String>
```

The key syntax is `Collections.<String>emptyList()`, not `Collections.emptyList<String>()`. In Java, a type witness for a **method invocation** is written before the method name.

Example of a simple generic method:

```java
static <T> List<T> one(T value) {
    return List.of(value);
}

// In another method:
var a = one("Java");         // List<String>, infers T from the String argument
var b = MyClass.<Number>one(7); // List<Number>, type witness chooses T = Number
```

In this example, `MyClass` is the name of the class containing the `static one` method; the snippet is illustrative and not a standalone program. The value `7` is boxed into an `Integer` and is compatible with the `Number` parameter.

For methods **without arguments passed in to infer `T`**, writing a type witness is very useful:

```java
var a = Collections.emptyList();            // List<Object>
var b = Collections.<String>emptyList();    // List<String>

var c = List.of();                          // List<Object>
var d = List.<String>of();                  // List<String>

var e = Optional.empty();                   // Optional<Object>
var f = Optional.<Integer>empty();          // Optional<Integer>
```

The two empty lists `a` and `b` have the same number of elements (0), but **different static types**. At compile time, `b` is `List<String>` while `a` is `List<Object>`; `var` does not predict that you will later want to store strings.

A method with arguments can infer the type on its own without a type witness:

```java
var words = List.of("A", "B");         // List<String>
var number = Optional.of(10);         // Optional<Integer>
var scores = Map.of("An", 9);         // Map<String, Integer>
```

Writing `List.<String>of("A", "B")` explicitly is still valid, though usually redundant if the arguments already make the type clear. A type witness is most useful when you need a type different from the default inference, or want to actively express a constraint.

## 5. Why Is `var` Different from a Declaration with a Target Type on the Left?

Compare the following two declarations:

```java
List<String> assigned = Collections.emptyList(); // List<String>
var inferred = Collections.emptyList();          // List<Object>
```

With `assigned`, the target type `List<String>` on the left is part of the context that can influence type inference for the generic method call. With `inferred`, the initializer expression is typed **without a target type coming from an explicit variable type on the left**. With no concrete input for `T`, the compiler chooses `Object`.

Instead of having to write out the entire variable type, you can place the information in the initializer expression:

```java
var inferred = Collections.<String>emptyList(); // List<String>
```

Similarly with diamond:

```java
List<String> declared = new ArrayList<>(); // List<String>
var noContext = new ArrayList<>();         // ArrayList<Object>
var explicit = new ArrayList<String>();    // ArrayList<String>
```

However, not **every** generic method requires a type witness when using `var`. If the method accepts arguments that provide type information, the compiler still infers well:

```java
var copy = new ArrayList<>(List.of("A", "B")); // ArrayList<String>
var list = List.of("A", "B");                  // List<String>
```

**Correct code-reading workflow:** first determine the type of the `new`/generic method call on the right (based on explicit type arguments and inference constraints); then `var` receives that static type. Do not infer a variable's type from how you intend to use it on subsequent lines.

## 6. Type Witnesses Can Actively Choose a Wider Type

A generic method can accept a type argument wider than the specific class type of the passed value, as long as it satisfies the method's bounds:

```java
var oneInteger = Collections.singletonList(7);         // List<Integer>
var oneNumber = Collections.<Number>singletonList(7); // List<Number>
```

On the second line, `T` is explicitly specified as `Number`; the value `7` is boxed into an `Integer` and can be passed to the type parameter `Number`. The variable `oneNumber` therefore has type `List<Number>`. Java does not change the runtime class of the `Integer` object into a `Number` class; this is a **static type relationship** of the list.

However, an explicit type argument must **match the bounds and parameters** of the API:

```java
// var bad1 = Collections.<String>singletonList(7);
// invalid: 7 (Integer after boxing) cannot be used as String

// var bad2 = new ArrayList<int>();
// invalid: a generic type argument must be a reference type, primitive int cannot be used

var correct1 = Collections.<Integer>singletonList(7);
var correct2 = new ArrayList<Integer>();
```

Use `Integer` instead of `int` when a generic element type is needed. When a method declares a bound, such as `<T extends Number>`, a `String` type witness will be rejected because it does not satisfy the bound.

## 7. What Explicit Generic Arguments Do **Not** Change

### They do not automatically convert between different generic types

Generics in Java have **invariance**: `List<String>` is not a subtype of `List<Object>`.

```java
var strings = List.<String>of("A", "B"); // List<String>
// List<Object> objects = strings;     // compile error
List<?> readable = strings;            // valid when reading regardless of element type
```

If you need a list of `Object`, design it from the expression type, such as `var objects = new ArrayList<Object>();`; do not mistakenly assume that `List<String>` is a `List<Object>`.

### They do not turn an unmodifiable collection into a mutable one

`Collections.<String>emptyList()`, `List.<String>of()`, and `List.of("A")` still return lists that cannot be structurally modified under the API contract, even though the generic type is explicitly written. For example:

```java
var empty = Collections.<String>emptyList();
// empty.add("An"); // compiles in terms of types, but throws UnsupportedOperationException at runtime
```

If you want to add elements, use `var mutable = new ArrayList<String>();`. **Type checking** and **data mutability** are two different aspects.

### They do not provide runtime information that has been erased by type erasure

Generic type arguments are primarily checked at compile time. For example, `ArrayList<String>` and `ArrayList<Integer>` use the same `ArrayList` class at runtime due to *type erasure*. `var` does not make generic element information appear in `getClass()`, and a type witness does not turn generics into a reflection-based type-checking mechanism.

### They do not make a variable's type change later

`var typed = new ArrayList<String>();` has the type `ArrayList<String>` throughout the variable's scope. Whether the collection is empty, has elements added or removed, or is assigned a new `ArrayList<String>`, that type does not change.

## 8. Complete Example (Java 17+)

Save to a file named `GenericWitnessDemo.java`:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

public class GenericWitnessDemo {
    static class Box<T> {
        private final T value;

        Box(T value) {
            this.value = value;
        }

        T get() {
            return value;
        }
    }

    public static void main(String[] args) {
        var names = new ArrayList<String>(); // ArrayList<String>
        names.add("An");
        names.add("Binh");

        var noHint = new ArrayList<>(); // ArrayList<Object>
        noHint.add("An");
        noHint.add(10);

        var typedEmpty = Collections.<String>emptyList(); // List<String>
        var unconstrained = Collections.emptyList();      // List<Object>
        var optionalNumber = Optional.<Long>empty();      // Optional<Long>
        var typedSet = Set.<String>of();                   // Set<String>
        var singleNumber = Collections.<Number>singletonList(7); // List<Number>

        var map = new HashMap<String, List<Integer>>();
        map.put("ids", List.of(1, 2));
        var box = new Box<String>("hello"); // Box<String>
        var words = List.of("red", "blue");  // List<String>

        List<String> targetTyped = new ArrayList<>();
        targetTyped.add("ok");

        System.out.println("names=" + names);
        System.out.println("noHint=" + noHint);
        System.out.println("typedEmpty=" + typedEmpty.size()
                + ", unconstrained=" + unconstrained.size());
        System.out.println("optionalNumber=" + optionalNumber.isPresent()
                + ", typedSet=" + typedSet.size());
        System.out.println("singleNumber=" + singleNumber);
        System.out.println("map=" + map);
        System.out.println("box=" + box.get());
        System.out.println("words=" + words + ", targetTyped=" + targetTyped);
    }
}
```

Compile and run:

```bash
javac GenericWitnessDemo.java
java GenericWitnessDemo
```

Output:

```text
names=[An, Binh]
noHint=[An, 10]
typedEmpty=0, unconstrained=0
optionalNumber=false, typedSet=0
singleNumber=[7]
map={ids=[1, 2]}
box=hello
words=[red, blue], targetTyped=[ok]
```

Explanation:

- `names` has type `ArrayList<String>` because the type argument `String` is written explicitly in `new`.
- `noHint` has type `ArrayList<Object>` because the diamond has no concrete facts; adding `String` or `Integer` does not change the type.
- `typedEmpty` is determined to be `List<String>` thanks to the `<String>` type witness, whereas `unconstrained` is `List<Object>`.
- `singleNumber` is `List<Number>` even though the runtime element is an `Integer`.
- `map` is `HashMap<String, List<Integer>>`; `box` is `Box<String>`, because the class's type argument is written explicitly.
- `targetTyped` receives the declared type `List<String>` on the left, which helps diamond inference when calling the constructor.

## 9. Common Pitfalls and How to Avoid Them

| Situation | Cause | Recommended way to write it |
| --- | --- | --- |
| `var xs = new ArrayList<>();` and assuming `xs` is `ArrayList<String>` | No type argument or constraint from the constructor. | `var xs = new ArrayList<String>();` |
| `var xs = Collections.emptyList();` and assigning to `List<String>` | `xs` already has type `List<Object>`. | `var xs = Collections.<String>emptyList();` |
| `Collections.emptyList<String>()` | Type witness placed in the wrong position. | `Collections.<String>emptyList()` |
| `var xs = new ArrayList<int>();` | Primitive types cannot be used as type arguments. | `var xs = new ArrayList<Integer>();` |
| `var xs = Collections.<String>singletonList(7);` | Type witness conflicts with the type of the passed argument. | `Collections.<Integer>singletonList(7)` or choose another valid type. |
| `var a = List.<String>of(); a.add("x");` | `List.of` creates an unmodifiable list, not a type inference error. | Use `new ArrayList<String>()` when modification is needed. |
| Thinking `var` re-infers after `add(...)` or `put(...)` | Variable type is locked at declaration. | Provide type information from the initializer expression. |

There is no need to write a type witness on every call: when `List.of("a", "b")` or `Optional.of(1)` already has arguments with enough information, letting the compiler infer automatically is shorter and clearer. Conversely, for empty factories, when forcing an exact generic type, or when actively choosing a wider type, a type witness is often worth using.

## 10. Self-Check

Determine the static type of each variable:

```java
var a = new ArrayList<String>();
var b = new ArrayList<>();
var c = new ArrayList<>(List.of("x", "y"));
var d = Collections.<Integer>emptyList();
var e = Optional.empty();
var f = Optional.<Double>empty();
var g = List.<Number>of(1, 2.5);
```

**Answers:**

1. `a`: `ArrayList<String>` because the class type argument is written explicitly.
2. `b`: `ArrayList<Object>` because the diamond is not constrained by concrete information.
3. `c`: `ArrayList<String>` because the constructor receives a `List<String>`.
4. `d`: `List<Integer>` thanks to the method type witness.
5. `e`: `Optional<Object>` because the factory call has no arguments or target type from an explicit declaration.
6. `f`: `Optional<Double>` thanks to the type witness.
7. `g`: `List<Number>` thanks to the `Number` type witness; `1` and `2.5` are boxed into compatible subclasses of `Number`.

The check examples use `java.util.ArrayList`, `List`, `Collections`, and `Optional`.

**Key takeaway:** `var` takes its type from **the typed initializer expression**. Explicit type arguments in `new Class<String>()` or `SomeClass.<String>genericMethod()` ensure the expression carries the desired generic type. When not written explicitly, the result depends on the inference facts actually present in the call, not on how you plan to use the variable later.

## Official References

- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286).
- [Java Language Specification, §14.4.1 — Local Variable Declarators and Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4.1).
- [Java Language Specification, §15.9 — Class Instance Creation Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.9).
- [Java Language Specification, §15.12 — Method Invocation Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12).
- [Dev.java — Type Inference](https://dev.java/learn/language/fp/generics/type-inference/).
