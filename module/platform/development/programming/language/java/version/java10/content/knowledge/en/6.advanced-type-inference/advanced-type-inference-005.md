# Upward Type Projection and Eliminating Synthetic Type Variables in `var` Inference

**Topic:** Advanced type inference — Java 10 and above.

In certain expressions using generics and wildcards, the compiler must create **synthetic type variables** to compute intermediate types. When declaring a local variable with `var`, Java does not allow those internal type variables to become long-lived components of the local variable's type. Instead, the language applies **upward projection** to choose a suitable supertype that no longer contains the synthetic type variables to be eliminated.

This is a rule in the Java Language Specification (JLS `14.4.1 and `4.10.5), applied since local-variable `var` appeared in Java 10 and remaining in effect in modern Java. This lesson focuses on that mechanism, type-safety limits, and how to handle situations where specific generic information must be preserved.

## 1. Why Do Synthetic Type Variables Exist?

Consider a list with type:

~~~java
List<? extends Number> numbers = List.of(2, 4);
~~~

`? extends Number` expresses that elements belong to **an unknown type that is a subtype of `Number`**. On certain generic operations, the compiler performs *capture conversion*: replacing the wildcard with a temporary internal type variable to check call validity.

Example generic method:

~~~java
static <T> List<T> identity(List<T> items) {
    return items;
}
~~~

When calling `identity(numbers)`, the compiler must resolve `T` corresponding to the unknown element type of `numbers`. We can picture a temporary type like:

~~~text
List<? extends Number>
        |
        | capture conversion during call checking
        v
List<CAP#1>          // illustrative intermediate type
        |
        | upward projection on var declaration
        v
List<? extends Number>  // type safely retained after declaration
~~~

`CAP#1` is only an **illustrative** notation commonly seen in `javac` error messages; its name, numbering, and display format are compiler details. Programmers cannot write `CAP#1` as a type in Java code.

**Synthetic type variables differ from:**

- `T` declared by the author in `<T>` of a generic class or method: that is a **source-declared type parameter**, not itself a synthetic type variable.
- A value variable like `var number = 2;`: that variable holds data values; `CAP#1` is an internal type placeholder used for compile-time checking.
- `Object` or raw types: eliminating synthetic type variables **does not mean** erasing all generic information.
- Synthetic elements in bytecode or reflection: the topic here is **type inference in the Java language**.

Synthetic type variables may arise during *capture conversion* (`JLS 5.1.10`) or in certain cases when resolving inference variables (`JLS 18.4`). Projection prevents these type variables from escaping the scope of the expression that created them.

## 2. The `var` Rule: Infer, Then Project Upward

For a regular local variable declaration:

~~~java
var result = expression;
~~~

Java determines the type `T` of `expression` as a **standalone expression** (without taking `var` as a target type). Then the type of `result` is:

~~~text
upwardProjection(T, synthetic type variables mentioned in T)
~~~

Useful interpretation:

1. **No synthetic type variables need elimination:** projection returns `T` itself; there is no reason to widen the type.
2. **`T` is itself a synthetic type variable:** projection relies on the **upper bound** of that variable; the bound could be `Number`, `Object`, or another complex type.
3. **A synthetic type variable lies inside a generic type argument**, such as `List<CAP#1>`: the compiler constructs a compatible generic type with a wildcard argument, such as `List<? extends Number>`. Where appropriate, the result may be `? super L` or `?`.
4. **Nested structures** (`List<List<...>>`), arrays, or intersection types: the rule applies recursively according to the type structure.

JLS `4.10.5 defines all cases completely, including an auxiliary *downward projection* used to determine lower bounds. Hence there is no simple formula such as "every `CAP` becomes `Object`" or "every `CAP` becomes `? extends`."

**Purpose:** select a type broad enough not to contain restricted synthetic type variables, yet still preserving the safety constraints the program can use. `var` still has a **static type locked in at compile time**.

### Upward projection is not a runtime cast

No new object is created simply because of upward projection. The `identity` method still returns the exact list passed in. This mechanism occurs during **compile-time type analysis**, without modifying collection contents or actual generic info at runtime.

## 3. Case 1 — Upper-Bounded Wildcard (`? extends`)

Suppose:

~~~java
List<? extends Number> numbers = List.of(2, 4);
var projected = identity(numbers);
~~~

During type inference for the call `identity(numbers)`, the compiler may need a temporary capture variable with upper bound `Number`. When the resulting type is attached to `projected` via `var`, upward projection eliminates that capture while **preserving the `? extends Number` bound**.

Therefore, the code below is valid:

~~~java
List<? extends Number> view = projected;
Number firstNumber = projected.get(0);
~~~

`projected.get(0)` can be read safely as type `Number`, because every element in the list is some subtype of `Number`.

However:

~~~java
// projected.add(9);                  // compile ERROR
// List<Number> exact = projected;     // compile ERROR
~~~

The two lines above are **error illustrations**, not enabled in the runnable program:

- `add(9)` is disallowed because the exact element type—whether `Integer`, `Double`, or another subtype of `Number`—is unknown. Adding an `Integer` to a list whose elements accept only `Double` would be unsafe.
- `List<? extends Number>` is not `List<Number>`. Generics in Java are invariant in type arguments; there is no implicit conversion like that above.

**Note on error messages:** even after a `var` variable already has its projected type, `javac` may still show `CAP#1` in diagnostics at a subsequent expression using the wildcard. That may be a *fresh capture conversion* to check that expression; it does not prove the synthetic type variable from the initializer was retained in the `var` declaration.

## 4. Case 2 — The Result Type Is the Capture Variable Itself

A generic method returning a single element:

~~~java
static <T> T first(List<T> items) {
    return items.get(0);
}
~~~

With:

~~~java
List<? extends Number> numbers = List.of(2, 4);
var head = first(numbers);
Number value = head;  // valid
// Integer exact = head; // ERROR: head has type Number
~~~

In the call `first(numbers)`, the intermediate type may be the capture of `? extends Number`. Because the result itself is a bounded type variable, **upward projection chooses the upper bound `Number`** for the `head` declaration.

This does not mean the underlying value is turned into a new `Number` object. The value remains the actual object from the list (here an `Integer`); only the **static type** of `head` does not promise that it is always an `Integer`.

Do not downcast to `Integer` merely to dodge the error if the API genuinely accepts multiple subclasses of `Number`. When an exact `Integer` is needed, establish a clear type contract from the start, such as `List<Integer>` or a method accepting `List<Integer>` directly.

## 5. Case 3 — Lower-Bounded Wildcard (`? super`)

With:

~~~java
List<? super Integer> target = new ArrayList<Number>();
var lower = identity(target);
List<? super Integer> view = lower;
view.add(7);
Object stored = lower.get(0);
~~~

When capturing wildcard `? super Integer`, the internal variable has a **lower bound** `Integer` and a corresponding upper bound. Projection can preserve the direction of the constraint using a type with wildcard **`? super Integer`**, rather than turning all information into `Object`.

Here:

- Writing an `Integer` via `add(7)` is safe: the list accepts `Integer` or a supertype of it.
- Reading an element can only be guaranteed safely as type `Object`. For instance, `Number n = lower.get(0);` is not guaranteed valid for every `List<? super Integer>`.
- A `List<? super Integer>` cannot be assigned to `List<Integer>` or `List<Number>` without concrete type proof.

That is the difference between a **producer (`extends`)** and a **consumer (`super`)** when working with wildcards. Projection must preserve bounds in the appropriate direction to protect type safety.

## 6. Case 4 — Nested Generic Types and Cases Requiring No Projection

A method wrapping a list into a two-level list:

~~~java
static <T> List<List<T>> wrap(List<T> items) {
    return List.of(items);
}
~~~

The result can be used with nested wildcards:

~~~java
List<? extends Number> numbers = List.of(2, 4);
var nested = wrap(numbers);
List<? extends List<? extends Number>> safeView = nested;
Number second = safeView.get(0).get(1);
~~~

The signature of `wrap` combined with the wildcard on `numbers` can create an intermediate type containing a capture at the inner level. Projection brings the `nested` variable to a safely usable type without **letting the internal capture escape as a type name in the next statement**. Assigning to `safeView` and reading out `Number` are both valid.

Conversely, not every `var` needs to alter the type:

~~~java
var texts = List.of("A", "B"); // type List<String>
String value = texts.get(0);  // valid
~~~

There are no restricted synthetic type variables needing projection in this `List<String>` result, so the type is preserved as-is. Using `var` does not automatically widen `List<String>` into `List<?>` or `List<Object>`.

### Having no name in source code is not synonymous with synthetic type variables

Java allows `var` to preserve the **anonymous class** type of an initializer, for example:

~~~java
var local = new Object() {
    String label() { return "anonymous"; }
};
System.out.println(local.label()); // valid, anonymous class methods can be called
~~~

An anonymous class type has no explicit name to write in a Java declaration, yet it **is not automatically projected to `Object`** because the rule only eliminates **synthetic type variables in the restricted set**. Merely "not having a writable type name" is not the criterion for discarding all type information.

## 7. Standalone Example Runnable on Java 10 and Above

Save the following program with the exact name **`UpwardProjectionDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class UpwardProjectionDemo {
    static <T> List<T> identity(List<T> items) {
        return items;
    }

    static <T> T first(List<T> items) {
        return items.get(0);
    }

    static <T> List<List<T>> wrap(List<T> items) {
        return List.of(items);
    }

    public static void main(String[] args) {
        List<? extends Number> source = List.of(2, 4);
        var upper = identity(source);
        List<? extends Number> upperView = upper;
        Number number = upper.get(0);
        System.out.println("upper=" + number);
        System.out.println("size=" + upperView.size());

        var head = first(source);
        Number headAsNumber = head;
        System.out.println("head=" + headAsNumber);

        var nested = wrap(source);
        List<? extends List<? extends Number>> nestedView = nested;
        Number second = nestedView.get(0).get(1);
        System.out.println("nested=" + second);

        List<? super Integer> target = new ArrayList<Number>();
        var lower = identity(target);
        List<? super Integer> lowerView = lower;
        lowerView.add(7);
        Object stored = lower.get(0);
        System.out.println("lower=" + stored);

        var plain = List.of("A", "B");
        String text = plain.get(0);
        System.out.println("plain=" + text);

        var anonymous = new Object() {
            String label() { return "anonymous"; }
        };
        System.out.println("anon=" + anonymous.label());
    }
}
~~~

Compile with Java 10 syntax using a modern JDK that supports `--release 10`, then run:

~~~bash
javac --release 10 UpwardProjectionDemo.java
java UpwardProjectionDemo
~~~

**Exact stdout:**

~~~text
upper=2
size=2
head=2
nested=4
lower=7
plain=A
anon=anonymous
~~~

Output explanation:

1. `upper` and `upperView` safely preserve the upper bound: elements can be read as `Number`.
2. `head` is used as `Number` when the generic method's result returns a captured value.
3. `nestedView` demonstrates that nested wildcards still allow reading data according to the `Number` bound.
4. `lower` receives a list whose element type lies in the `? super Integer` range; `Integer` can be added, while reading back must use the guaranteed `Object` type.
5. `plain` is an example of regular inference needing no synthetic type variable elimination; `anonymous` illustrates that an anonymous class type still keeps its `label()` member.

This is a complete executable program with no dependencies on other code or files. `List.of` has been present since Java 9 and `var` since Java 10, so all components are compatible with Java 10 source.

## 8. Compile-Error Scenarios for Comparison

The erroneous lines below **are only type-checking examples**, not standalone runnable code:

~~~java
List<? extends Number> input = List.of(2, 4);
var upper = identity(input);

// upper.add(9);               // INVALID: exact element type is unknown
// List<Number> exact = upper;  // INVALID: wildcard differs from explicit Number

var head = first(input);
// Integer exactHead = head;   // INVALID: static type of head is Number
~~~

The errors on `add(9)` and `List<Number> exact = upper` are direct consequences of wildcard bounds; the error on `Integer exactHead = head` arises because `Number` does not implicitly convert down to `Integer`. When an exact type is needed, fix the **generic contract** or the initial declaration. Do not use raw types or unchecked casts to suppress compiler checks.

**Distinguish the root error from `CAP#1` messages:** `javac` diagnostics may list a fresh capture at the site checking `add` or assignment. What must be understood is that the usable public type of the variable still may not bypass the wildcard and its bounds; one should not rely on `CAP#n` names as an API.

## 9. Distinguishing from Easily Confused Concepts

| Concept | Role | Is it upward projection in `var`? |
| --- | --- | --- |
| *Capture conversion* | Creates an internal type variable to handle wildcards during generic checking | It is a **source** producing type variables that need projection, not synonymous with projection |
| *Inference variable resolution* | Solves constraints of generic inference; sometimes creates new type variables | Can produce synthetic type variables that need elimination |
| *Upward projection* | Produces a suitable supertype no longer containing restricted synthetic type variables | **Yes**, this is the rule determining the type of a `var` local variable |
| *Downward projection* | Auxiliary operation finding a suitable subtype where possible; used when determining some wildcard lower bounds | Not the overall result of `var`; used internally inside the projection algorithm |
| *Type erasure* | Generic compilation mechanism representing most type information at runtime | **Different**: upward projection is a static type-checking step, not dropping generics when emitting bytecode |
| *Widening conversion* like `int -> long` | Value type conversion based on expression context | **Different** from type projection involving wildcard capture |
| `var` with anonymous class | Can preserve a type with no explicit declarable name | Does not by default drop anonymous class methods |
| `var x = new ArrayList<>()` | Infers generic type arguments from constraints at the initializer | Can lead to `ArrayList<Object>` if type info is missing; **does not mean** capture variable projection is always needed |

If `var list = new ArrayList<>();` infers `ArrayList<Object>`, that is the issue of **missing type argument inference info** for the diamond operator. It differs from the `identity(List<? extends Number>)` situation, where the compiler creates a capture and must project so that the synthetic type variable does not escape the statement scope.

## 10. Applying This in Real Projects

- When an expression returns a generic containing a wildcard, do not assume `var` will preserve a concrete type parameter like `List<Integer>`. Read the method signature and examine `extends`/`super`.
- If primarily **reading** values from `List<? extends Number>`, use `Number` or an appropriately bounded interface; avoid casting down to `Integer` without guarantees.
- If primarily **adding** values into `List<? super Integer>`, adding `Integer` is safe; when reading, only `Object` is guaranteed.
- When an API needs an exact type, consider writing an explicit type such as `List<Integer> result = ...` or adjusting the data source and generic methods to pass the proper type information.
- If an error message contains `CAP#n`, recognize it as a sign that the compiler is processing a wildcard via capture conversion. Review the bounds rather than trying to name or reference `CAP#n` directly.
- To observe the **static type**, use assignments/method calls checked by the compiler or the IDE's type display feature. Calling `getClass()` cannot reveal wildcards and full generic arguments due to type erasure.

You do not need to manually call any "upward projection" function in Java: it is part of the language. The goal when writing code is to provide clear generic contracts, know which operations are safe, and understand why an assignment is rejected.

## 11. Self-Check

1. Is `CAP#1` in generic errors a programmer-declared type name or an internal symbol?
2. Why does `var upper = identity(numbers);` with `numbers` of type `List<? extends Number>` allow reading `Number` but disallow `upper.add(9)`?
3. With `var head = first(numbers);`, why is assigning to `Number` valid while assigning directly to `Integer` can be invalid?
4. For `List<? super Integer> target`, which operations are guaranteed safe: `target.add(7)`, `Number n = target.get(0)`, or `Object x = target.get(0)`?
5. Why can `var obj = new Object() { String label(){ return "ok"; } };` still call `obj.label()`?
6. Is upward projection synonymous with type erasure or converting all types to `Object`?

**Answer:** (1) a compiler symbol used for synthetic capture type variables; (2) it preserves the `Number` upper bound but does not know the exact subclass; (3) the static type after projection suffices to guarantee `Number`, without promising `Integer`; (4) `add(7)` and reading as `Object`; (5) the anonymous class type is preserved because there are no synthetic type variables needing elimination under this rule; (6) no, projection preserves necessary type constraints whenever possible and takes place at compile time.

## 12. Specification References

- **Java Language Specification `14.4.1 — Local Variable Declarators and Types:** https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4.1
- **Java Language Specification `4.10.5 — Type Projections:** https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.10.5
- **Java Language Specification `5.1.10 — Capture Conversion:** https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.10

The rules above are current Java type rules, not a technique specific to older JDKs or a removed API.
