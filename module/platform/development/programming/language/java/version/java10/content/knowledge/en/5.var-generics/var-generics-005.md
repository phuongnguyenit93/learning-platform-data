# Specifying Explicit Type Arguments When Context Is Insufficient (`var` and Generics in Java)

## Objectives

Java can automatically infer the types of **generic type arguments** in many method or constructor calls. However, when declaring a local variable with `var`, the initializer expression does not have a **target type from the declaration side** to assist inference. If the call takes no parameters or the parameters do not provide enough information, the compiler may infer a broad type such as `Object`, or fail to determine the type needed for a lambda.

In this lesson, you will learn:

- Why `List<String> names = List.of();` and `var names = List.of();` produce different inference results.
- **Type witness** syntax such as `List.<String>of()`, `Collections.<String>emptyList()`, and `Map.<String, Integer>of()`.
- How to use explicit type arguments to clarify generic methods, lambdas, and APIs returning empty values.
- How to distinguish a **generic method** type witness from `<>` (diamond) and **generic class** type arguments.
- When to write an explicit declaration type instead of `var`.

The examples target Java 17 and later and use mechanisms still supported in modern Java.

## 1. Understanding Type Inference Context

Consider Java's generic method:

~~~java
public static <E> List<E> of()
~~~

The notation `<E>` is a **type parameter** declared by the method. The compiler must determine what type `E` is at each call. For a parameterless method like `List.of()`, inference information mainly comes from the **target type**, if present.

~~~java
import java.util.List;

// Example placed inside a method:
List<String> known = List.of();  // E is inferred as String thanks to target type
var unknown = List.of();         // E is inferred as Object
~~~

At the `known` declaration, the compiler knows the expression must conform to `List<String>`. In the `unknown` declaration, the `var` keyword indicates that the variable's type will be determined by **the type of the initializer expression**, rather than supplying `List<String>` as a target. No elements are passed to `of()` to determine `E`, so the inferred type is `Object`; the variable `unknown` has static type `List<Object>`.

This is specified in JLS §14.4.1: the initializer expression of `var` is treated as a *standalone expression* at the declaration site, without receiving an assignment context from the variable's type.

**Consequence:** Java generics are *invariant*: `List<Object>` cannot be used where `List<String>` is required, even when the list is empty.

~~~java
static void useStrings(List<String> values) {
    System.out.println(values.size());
}

// Placed inside the same appropriate class/method:
var unknown = List.of();      // List<Object>
// useStrings(unknown);       // Compile error: requires List<String>
useStrings(List.<String>of()); // Valid
~~~

The snippets in this section illustrate syntax and need to be placed in an appropriate class/method; Section 4 contains a standalone runnable program.

## 2. What Is a Type Witness and Where Is It Written?

A **type witness** is how you write type arguments directly at a **generic method call** instead of letting the compiler guess:

~~~java
List.<String>of()
Collections.<String>emptyList()
Optional.<String>empty()
Map.<String, Integer>of()
~~~

For a `static` method, the typical placement is:

~~~text
ClassName.<Type1, Type2>methodName(args)
~~~

Specifically:

- `List.<String>of()`: selects `E = String`, resulting in type `List<String>`.
- `Collections.<String>emptyList()`: selects `T = String`, resulting in type `List<String>`.
- `Optional.<String>empty()`: selects `T = String`, resulting in type `Optional<String>`.
- `Map.<String, Integer>of()`: selects `K = String`, `V = Integer`, resulting in type `Map<String, Integer>`.

The `<String>` notation is placed **after the dot and before the method name**, not after the method name. For example, `List.of<String>()` **is not valid Java syntax** for passing type arguments to a method; the correct way is `List.<String>of()`.

The specified type arguments must match the number of type parameters and the method's bounds. Because generics use reference types, you use `<Integer>` instead of `<int>`; writing `List.<String>of(123)` is invalid because an `int`/`Integer` value cannot be converted to `String`.

Some instance methods called on an object also declare their own type parameters, with syntax `object.<Type>method(...)`. Check the method's actual declaration to know whether it has generic type parameters, rather than adding `<Type>` to an arbitrary call.

## 3. When Do You Need to Write Explicit Type Arguments?

### 3.1. Methods without arguments to infer from

Factory methods creating empty values are a common case:

| Declaration | Static type of variable | Meaning |
| --- | --- | --- |
| `var values = List.of();` | `List<Object>` | No elements or target type |
| `var values = List.<String>of();` | `List<String>` | Element type specified explicitly |
| `var values = Collections.emptyList();` | `List<Object>` | No information to choose `T` |
| `var values = Collections.<String>emptyList();` | `List<String>` | Selects `T = String` |
| `var value = Optional.empty();` | `Optional<Object>` | No arguments |
| `var value = Optional.<String>empty();` | `Optional<String>` | Selects `T = String` |
| `var index = Map.of();` | `Map<Object, Object>` | No sample keys/values |
| `var index = Map.<String, Integer>of();` | `Map<String, Integer>` | Selects key and value types |

For calls with no arguments passed in, a type witness explicitly constrains the return type **right at the expression source**. An equivalent alternative for the type contract is an explicit variable declaration:

~~~java
List<String> names = List.of();
Optional<String> maybeName = Optional.empty();
Map<String, Integer> scores = Map.of();
~~~

There is no need to use both a type witness and an explicit variable type simultaneously if the context is already clear.

### 3.2. Lambdas lacking sufficient parameter type information

Some generic methods need to know `T` in order to analyze a lambda. For example, `Comparator.comparingInt` takes a function that extracts an integer from an object of type `T`:

~~~java
// Intentionally illustrates a compile error:
// var invalid = Comparator.comparingInt(s -> s.length());
// No target type yet to infer s as String; length() does not exist on Object.
~~~

You can specify `T` as `String` so the lambda is checked with the appropriate type:

~~~java
var byLength = Comparator.<String>comparingInt(s -> s.length());
// Static type: Comparator<String>
~~~

Or declare the target type instead of using `var`:

~~~java
Comparator<String> byLength = Comparator.comparingInt(s -> s.length());
~~~

Both approaches let the compiler know `s` is `String` and allow calling `String.length()`. **Note:** the error in the lambda example depends on the inner expression not supplying enough type constraints; do not conclude that every call to `Comparator.comparingInt` requires a type witness. For instance, a method reference like `String::length` can provide additional inference information.

### 3.3. Generic calls that already have info from arguments do not need extra forcing

~~~java
var names = List.of("An", "Binh");        // List<String>
var count = Optional.of(42);             // Optional<Integer>
var lengths = List.of(2, 4, 6);          // List<Integer>
~~~

Here the concrete arguments already supply enough information for inference. Writing `List.<String>of("An", "Binh")` is still valid, though usually unnecessary.

With `var`, *not having a target type on the variable declaration itself* does not mean all subexpressions lose context. An expression inside a method or constructor argument can still receive its own context from the enclosing call's signature.

## 4. Complete Java 17+ Program

Save the following code into **ExplicitTypeArgumentsDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Optional;

public class ExplicitTypeArgumentsDemo {
    private static void acceptStrings(List<String> values) {
        System.out.println("List<String>: " + values);
    }

    public static void main(String[] args) {
        List<String> contextual = List.of();        // Guided by target type
        var inferredEmpty = List.of();              // List<Object>
        var explicitEmpty = List.<String>of();      // List<String>
        var viaCollections = Collections.<String>emptyList();

        var created = new ArrayList<String>();     // ArrayList<String>
        var fromElements = new ArrayList<>(List.of("An", "Binh"));

        var scores = Map.<String, Integer>of();    // Map<String, Integer>
        var optional = Optional.<String>empty();   // Optional<String>
        var byLength = Comparator.<String>comparingInt(s -> s.length());

        acceptStrings(contextual);
        acceptStrings(explicitEmpty);
        acceptStrings(viaCollections);
        acceptStrings(created);
        acceptStrings(fromElements);

        // acceptStrings(inferredEmpty); // Compile error if uncommented

        System.out.println("inferredEmpty size: " + inferredEmpty.size());
        System.out.println("scores size: " + scores.size());
        System.out.println("optional fallback: " + optional.orElse("khong co"));
        System.out.println("length comparison: " + byLength.compare("An", "Binh"));
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac ExplicitTypeArgumentsDemo.java
java ExplicitTypeArgumentsDemo
~~~

Exact output:

~~~text
List<String>: []
List<String>: []
List<String>: []
List<String>: []
List<String>: [An, Binh]
inferredEmpty size: 0
scores size: 0
optional fallback: khong co
length comparison: -1
~~~

Output explanation:

1. `contextual`, `explicitEmpty`, `viaCollections`, and `created` are all compatible with the `List<String>` parameter of `acceptStrings`.
2. `inferredEmpty` remains `List<Object>`. An empty list has `size() == 0`, yet **equal length does not prove identical generic types**. The call `acceptStrings(inferredEmpty)` is commented out because it does not compile.
3. `fromElements` is `ArrayList<String>`: the constructor receives a `Collection<String>` from `List.of("An", "Binh")`, so the context from the constructor argument is enough to infer `String`.
4. `scores` has type `Map<String, Integer>` and is empty, so its size is 0.
5. `optional` is `Optional<String>`; because it is empty, `orElse("khong co")` returns the fallback string.
6. The comparator computes the lengths of `"An"` and `"Binh"`, which are 2 and 4 respectively; the comparison result is `-1`.

Do not use `getClass()` to prove `List<String>` differs from `List<Object>`: **type erasure** means generic type argument information is not preserved for inspection that way at runtime. In this lesson, the method signature `acceptStrings(List<String>)` demonstrates the difference **at compile time**.

## 5. Distinguishing Type Witnesses from Constructor `<>` (Diamond)

Both syntaxes use angle brackets `< >`, but they have different effects.

**Type witness of a generic method:**

~~~java
var names = List.<String>of();    // Method return type: List<String>
~~~

**Type argument of a generic class during object creation:**

~~~java
var names = new ArrayList<String>(); // Variable has type ArrayList<String>
~~~

**Diamond allows inferring a class's type arguments from context:**

~~~java
List<String> names = new ArrayList<>();  // Has target type List<String>
~~~

With `var`, diamond does not automatically know the desired element type when the constructor takes no arguments:

~~~java
var unknown = new ArrayList<>();         // ArrayList<Object>
var known = new ArrayList<String>();    // ArrayList<String>
~~~

If the constructor receives data with clear generics, diamond can infer from the parameter:

~~~java
var names = new ArrayList<>(List.of("An", "Binh")); // ArrayList<String>
~~~

Do not use the **raw type** `new ArrayList()` instead of diamond or type parameters; raw types lose generic checking and can generate *unchecked* warnings. When an empty list that allows adding `String` elements is needed, `new ArrayList<String>()` is more appropriate than `List.<String>of()`, because lists created by `List.of()` do not allow modification.

## 6. When Specifying a Concrete Type Is Still Invalid

A type witness clarifies the desired type, yet **does not bypass the constraints of a generic method**.

~~~java
// The following lines are commented out because they intentionally illustrate errors:
 
// var numbers = List.<int>of();          // int is a primitive type, cannot be used as a type argument
// var strings = List.<String>of(123);    // Integer is not compatible with String
// var result = List.of<String>();       // Type witness placed in the wrong position
// var flag = Boolean.<String>valueOf("true"); // valueOf does not declare a type parameter T
~~~

With an API that has a type bound `<T extends Number>`, a type witness like `<String>` will also be rejected because `String` does not satisfy the bound. Read the generic signature of a method before specifying type arguments.

Note several other issues that a type witness cannot solve on its own:

- **Incompatible input data:** the arguments and the specified type must still be compatible.
- **Inferred result does not express the API intent:** sometimes an explicit interface declaration (`List<String>`) is easier to maintain than letting `var` infer a concrete implementation class.
- **Confusing the type name with collection mutability:** `List.<String>of()` returns an unmodifiable list, even though its type is `List<String>`.
- **Unsafe casts:** avoid trying to patch overly broad inference with raw casts or unchecked casts; specifying type arguments or declaring a target type upfront is usually safer.

## 7. Workflow for Choosing How to Write It in Real Code

When a `var` declaration involves generics, ask yourself in order:

1. **Does the initializer expression already have type information from arguments?** `var names = List.of("An", "Binh");` is clear enough and usually does not need a type witness.
2. **Is there a desired target type such as `List<String>` or `Optional<Long>`?** If that type is an important contract for readers, write `List<String> names = List.of();` directly.
3. **Want to keep `var` with an under-constrained generic method?** Specify a type witness: `var names = List.<String>of();`, `var maybe = Optional.<Long>empty();`.
4. **Calling a generic class constructor?** With a no-arg constructor and `var`, write `new ArrayList<String>()` explicitly. With a constructor given `Collection<String>` data, diamond can infer on its own.
5. **Is there a lambda whose parameter type cannot be determined?** Check whether a type witness on the generic method, an explicit variable type, or explicit lambda parameter types make the type clear.

Quick comparison examples:

~~~java
// Return type made clear via target type:
List<String> emptyNames = List.of();

// Concise, element type still clear thanks to type witness:
var emptyNames2 = List.<String>of();

// Mutable list with clear generic type:
var writableNames = new ArrayList<String>();

// Arguments suffice for inference so no witness is needed:
var existingNames = List.of("An", "Binh");
~~~

## 8. Self-Check

Predict the static type of the variables below (each line is independent):

~~~java
var a = List.of();
var b = List.<String>of();
var c = Optional.empty();
var d = Optional.<Integer>empty();
var e = new ArrayList<>();
var f = new ArrayList<String>();
var g = new ArrayList<>(List.of("Java"));
List<String> h = List.of();
var i = Comparator.<String>comparingInt(s -> s.length());
~~~

**Answers:**

| Variable | Static Type |
| --- | --- |
| `a` | `List<Object>` |
| `b` | `List<String>` |
| `c` | `Optional<Object>` |
| `d` | `Optional<Integer>` |
| `e` | `ArrayList<Object>` |
| `f` | `ArrayList<String>` |
| `g` | `ArrayList<String>` |
| `h` | `List<String>` |
| `i` | `Comparator<String>` |

Explain further: why can't you call `acceptStrings(a)` if `acceptStrings` accepts `List<String>`? Because `a` has type `List<Object>`, and generics do not allow directly converting this type to `List<String>`. It can be fixed by changing the declaration to `var a = List.<String>of();` or `List<String> a = List.of();`.

## 9. Standard References and Takeaways

- [Java Language Specification §14.4.1 — Local Variable Declarators and Types](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.4.1): the initializer expression of `var` is evaluated without an assignment context at the declaration.
- [Java Language Specification §15.12.2 — Method Invocation](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.12.2): method call checking, overload selection, and generic type arguments.
- [Dev.java — Type Inference](https://dev.java/learn/generics/type-inference/): the role of target type context and type witnesses.
- [Java Tutorials — Type Inference](https://docs.oracle.com/javase/tutorial/java/generics/genTypeInference.html): distinguishing generic method type witnesses from generic class diamond syntax.

**Key takeaway:** `var` infers **the type of the initializer expression**, rather than providing a target type for a generic method to guess according to your wishes. When input data is missing, use an **explicit declaration type** or a **type witness** like `List.<String>of()`. For generic constructors, use class type arguments or diamond when sufficient context is present. These choices still preserve Java's static type checking.
