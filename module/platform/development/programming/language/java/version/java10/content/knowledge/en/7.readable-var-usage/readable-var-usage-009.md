# Checking the Impact of `var` on Overloading and Implementation Swapping

**Topic:** Readable `var` usage — Java 10 and later. This lesson aims to recognize when local-variable type inference improves readability and when it couples code to a concrete implementation type, especially in **overloaded** method calls and when swapping one implementation for another. The rules still apply to modern Java; complete examples are checked with `javac --release 10` and run on modern JDKs.

## 1. `var` Preserves the Static Type of the Initializer Expression

With the declaration:

~~~java
var names = new ArrayList<String>();
~~~

the compiler determines the static type of `names` as **`ArrayList<String>`**. The `var` keyword only saves writing the type name on the left; it **does not mean** `names` is dynamically typed, typed as `Object`, or typed as the `List<String>` interface.

Meanwhile, in:

~~~java
List<String> names = new ArrayList<>();
~~~

the variable's static type is **`List<String>`**, even though the instantiated object is also `ArrayList<String>`. This difference defines **the contract visible to calling code at compile time**.

| Declaration Style | Variable's Static Type | Can reassign a `LinkedList<String>`? | Can call `ArrayList`-specific APIs? |
| --- | --- | --- | --- |
| `var list = new ArrayList<String>();` | `ArrayList<String>` | No | Yes, if the method is available on `ArrayList` |
| `ArrayList<String> list = new ArrayList<>();` | `ArrayList<String>` | No | Yes |
| `List<String> list = new ArrayList<>();` | `List<String>` | Yes | No, if the method is not on `List` |
| `var list = List.of("a", "b");` | `List<String>` | Can assign another `List<String>` | No `ArrayList`-specific APIs |

A `var` declaration **does not automatically pick the most abstract type**. If the initializer returns an interface type like `List.of(...)`, `var` infers the interface type; if the initializer has an implementation type like `new ArrayList<String>()`, it infers the implementation type. To know for certain, inspect the **static type of the right-hand expression**.

## 2. Overloading Differs from Overriding

Before looking at `var`'s impact, distinguish two mechanisms:

- **Overloading:** Multiple methods share the same name with different parameter lists. The compiler selects a matching signature at **compile time**, considering method name, static types of arguments, allowed type conversions, specificity, and JLS `15.12` rules. `varargs`, boxing, and generic inference may also participate depending on the call.
- **Overriding:** An implementation provides a different body for the same method contract from a superclass or interface. For instance method calls subject to dynamic dispatch, **the executed implementation** is chosen at runtime based on the actual object after the method signature has been determined.

`var` can produce a **different static type** than declaring `List<String>`, and therefore can change **which overload is selected**. However, `var` does not alter the overload resolution algorithm, nor does it disable overriding or dynamic dispatch.

### Illustrative Example with Overloaded Methods

~~~java
static void inspect(List<String> values) { /* general handling */ }
static void inspect(ArrayList<String> values) { /* ArrayList-specific handling */ }
static void inspect(LinkedList<String> values) { /* LinkedList-specific handling */ }
~~~

These three overloads are valid because their parameter types remain distinct after erasure (`List`, `ArrayList`, `LinkedList`). With `var a = new ArrayList<String>();`, the `inspect(ArrayList<String>)` overload is the most specific candidate. With `List<String> a = new ArrayList<>();`, the call `inspect(a)` relies solely on the static type `List<String>` to resolve the overload, so it picks `inspect(List<String>)`.

**Do not rely on the runtime object "actually being an `ArrayList`" to predict overload selection.** Once code goes through a variable declared as `List<String>`, the `ArrayList`-specific overload is not chosen just because the runtime object is an `ArrayList`.

## 3. Runnable Example: Changing Implementation Alters Overload Selection

Save the following program as **`VarOverloadDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.LinkedList;
import java.util.List;

public class VarOverloadDemo {
    static void inspect(List<String> values) {
        System.out.println("overload=List");
    }

    static void inspect(ArrayList<String> values) {
        System.out.println("overload=ArrayList");
    }

    static void inspect(LinkedList<String> values) {
        System.out.println("overload=LinkedList");
    }

    public static void main(String[] args) {
        var concreteA = new ArrayList<String>();
        var concreteB = new LinkedList<String>();
        inspect(concreteA);
        inspect(concreteB);

        List<String> abstraction = new ArrayList<>();
        inspect(abstraction);
        abstraction = new LinkedList<>();
        inspect(abstraction);

        var inferred = new ArrayList<>();
        Object item = "hello";
        inferred.add(item);
        System.out.println("inferred=" + inferred.get(0));
    }
}
~~~

Compile and run with a JDK supporting target Java 10:

~~~bash
javac --release 10 VarOverloadDemo.java
java VarOverloadDemo
~~~

**Exact output:**

~~~text
overload=ArrayList
overload=LinkedList
overload=List
overload=List
inferred=hello
~~~

Breakdown of each call:

1. `concreteA` has static type `ArrayList<String>`, so `inspect(concreteA)` picks the `ArrayList` overload.
2. `concreteB` has static type `LinkedList<String>`, so the same-named call picks the `LinkedList` overload.
3. `abstraction` has static type `List<String>`, so even though the object was created via `new ArrayList<>()`, the selected method is still `inspect(List<String>)`.
4. After `abstraction = new LinkedList<>();`, the variable's type remains `List<String>`. The selected overload **does not change**.
5. `inferred` from `new ArrayList<>()` without clear element context gets type `ArrayList<Object>`. Later calls adding an `Object` do not make the compiler re-infer `ArrayList<String>`.

**Practical implication:** If overloads contain different logic, replacing `new ArrayList<>()` with `new LinkedList<>()` in a `var` declaration can alter **compile-time behavior selection**. Use an explicit interface type to shield callers from overload shifts when swapping implementations under a stable contract.

## 4. `var` Changes Coupling to the Implementation

Suppose you need to switch from `ArrayList` to `LinkedList` due to workload characteristics or a design decision.

### Case: Declared by Implementation

~~~java
var queue = new ArrayList<String>();
queue.add("A");
// queue = new LinkedList<String>(); // DOES NOT COMPILE
~~~

The type of `queue` is fixed as `ArrayList<String>`. `LinkedList<String>` does not extend `ArrayList<String>`; both implement interfaces like `List`, yet that **does not make them directly assignable to one another**.

If you edit the initializer to `new LinkedList<String>()`, the code itself may still compile when only using shared APIs, yet **the inferred static type changes to `LinkedList<String>`**. An overload that previously matched `ArrayList` may switch to `LinkedList` or `List`. Methods specific to `ArrayList` can also stop compiling.

Illustrative example:

~~~java
var values = new ArrayList<String>();
values.ensureCapacity(100); // ArrayList method

// If you change only the constructor to new LinkedList<String>(),
// the ensureCapacity(100) call no longer compiles.
~~~

This is an **illustrative snippet inside a method**, without a standalone `main`.

### Case: Declared by Interface Contract

~~~java
List<String> queue = new ArrayList<>();
queue.add("A");
queue = new LinkedList<>();
queue.add("B");
~~~

Calling code relies only on the `List<String>` contract. Both implementations satisfy the declared type, so swapping instances is valid. Overloads accepting `List<String>` are also chosen consistently through this variable.

**Limits of substitutability:** Implementing `List` does not mean every implementation has identical performance, ordering behavior in all cases, mutability, or extra-contractual traits. For example, `List.of(...)` creates a list that forbids adding/removing; `ArrayList` and `LinkedList` above permit `add`. You must check **behavioral contracts**, not just compilation.

## 5. `var` and Argument Types Also Affect Overloads

Overload selection depends on the **static type of arguments**, including `var` variables. This is not limited to collections.

Program **`VarStaticTypeDemo.java`**:

~~~java
public class VarStaticTypeDemo {
    static void view(Object value) {
        System.out.println("type=Object");
    }

    static void view(CharSequence value) {
        System.out.println("type=CharSequence");
    }

    static void view(String value) {
        System.out.println("type=String");
    }

    public static void main(String[] args) {
        var concrete = "java";
        CharSequence general = "java";

        view(concrete);
        view(general);

        var primitive = 5;
        int sum = primitive + 2;
        System.out.println("sum=" + sum);
    }
}
~~~

Run:

~~~bash
javac --release 10 VarStaticTypeDemo.java
java VarStaticTypeDemo
~~~

Stdout:

~~~text
type=String
type=CharSequence
sum=7
~~~

`concrete` is inferred as `String`, so it selects `view(String)`; `general` has static type `CharSequence`, so it selects `view(CharSequence)`, even though both reference a Java string at runtime.

In the last snippet, `var primitive = 5;` infers `int`, not `Integer`. When overloads include primitive, boxed, and differently sized numeric parameters, **distinguishing primitives from wrappers** can matter. Check the static type before predicting overload results.

## 6. Overriding Still Depends on the Actual Implementation

To avoid confusing overriding with overloading, consider an interface whose method signature is implemented differently across classes. Here is a standalone program **`VarDispatchDemo.java`**:

~~~java
public class VarDispatchDemo {
    interface Formatter {
        String format(String text);
    }

    static final class Brackets implements Formatter {
        @Override
        public String format(String text) {
            return "[" + text + "]";
        }
    }

    static final class Uppercase implements Formatter {
        @Override
        public String format(String text) {
            return text.toUpperCase();
        }
    }

    static void print(Formatter formatter) {
        System.out.println("dispatch=" + formatter.format("java"));
    }

    public static void main(String[] args) {
        Formatter formatter = new Brackets();
        print(formatter);

        formatter = new Uppercase();
        print(formatter);
    }
}
~~~

Compile and run:

~~~bash
javac --release 10 VarDispatchDemo.java
java VarDispatchDemo
~~~

Output:

~~~text
dispatch=[java]
dispatch=JAVA
~~~

The invoked method is always **`Formatter.format(String)` by contract**, yet the actual implementation executed is `Brackets` and then `Uppercase`. That is *dynamic dispatch* of an overridden method.

Comparison:

| Question | Overloading | Overriding |
| --- | --- | --- |
| "Among same-named methods, which signature is called?" | Resolved primarily at compile time using static types and applicability rules | Not the core question of overriding |
| "In which class does the implementation of the selected instance signature reside?" | Overload resolution does not determine runtime implementation | Determined at runtime based on the actual object |
| Where does `var` have an effect? | Can give an argument/receiver a more concrete static type than an explicit interface declaration | Does not alter existing dynamic dispatch rules |

In API design, avoid overloading on concrete implementations if callers expect every `List` to behave uniformly. When you want implementation-based polymorphism, an interface with overridden methods is the clearer mechanism.

## 7. Check Inferred Generic Types Before Calling Overloads

`var` combined with the diamond operator `<>` can yield an unintended type:

~~~java
var names = new ArrayList<>();  // ArrayList<Object>
names.add("An");
~~~

Suppose there is a method:

~~~java
static void consume(List<String> names) {
    System.out.println(names.size());
}
~~~

Then `consume(names)` **does not compile**: `ArrayList<Object>` is not a `List<String>`. Adding a string after the declaration does not alter the already inferred generic type argument. This can also prevent an intended overload from applying, or cause a more general overload to be chosen, depending on the overload set.

To preserve the `String` element type and expose the general contract, choose:

~~~java
List<String> names = new ArrayList<>();
consume(names);
~~~

If you still want `var`, supply the type argument on the initializer:

~~~java
var names = new ArrayList<String>();
consume(names);
~~~

**Special note:** you cannot overload two methods that differ only in generic type arguments, such as `consume(List<String>)` and `consume(List<Integer>)`, because both have the same parameter *erasure* (`List`). When designing overloads, methods must have validly distinct erased signatures; using `var` at call sites does not remove this restriction.

## 8. `var` Does Not Supply a Target Type for a Standalone Lambda

The following declaration **does not compile**:

~~~java
// var operation = value -> value.trim(); // ERROR: lambda needs a target functional interface
~~~

With a lambda, its static type must be determined via a **target functional interface**. `var` on a local variable declaration does not supply a target type to infer lambda parameter types. Instead, write:

~~~java
java.util.function.Function<String, String> operation = value -> value.trim();
~~~

Distinguish this case from `var result = someMethod(...)`: in a method call, overload resolution and argument expression rules already determine the initializer's return type in context; `var` receives that result type. Never assume replacing an explicit declaration with `var` **always** preserves target typing for every kind of initializer, especially *poly* expressions like lambdas and method references.

A safe rule when refactoring:

1. If the initializer creates a concrete object, determine the exact inferred type of `var`.
2. If the initializer depends on target-type context, check whether the syntax remains valid and whether the compiler still picks the same overload.
3. Never change `List<String> names = new ArrayList<>();` to `var names = new ArrayList<>();` and assume the generic type stays `String`.

## 9. Checklist When Swapping Implementations

Suppose the requirement is "switch from `ArrayList` to `LinkedList` without changing the usage contract." Check these points:

| Item to Check | Risk with `var` | How to Handle |
| --- | --- | --- |
| Variable type from initializer | May be a concrete implementation class | Use an explicit interface type like `List<String>` if that is the contract to keep |
| Selected overload | Switching `ArrayList` to `LinkedList` may make another overload match | Ensure calls pass through a common interface type; review API overloads |
| Implementation-specific methods | `ensureCapacity` exists only on `ArrayList` | Avoid implementation-specific APIs when implementation swapping is desired |
| Generic type arguments | `new ArrayList<>()` after `var` may infer `Object` | State the generic type explicitly or use an explicit target type |
| Reassignability | `var x = new ArrayList<String>();` cannot be assigned `LinkedList<String>` | Declare `List<String> x` from the start |
| Runtime behavior | Swapping implementations can change memory traits, operations, mutability support, or performance | Verify business requirements and actual performance of each implementation |
| Testing | Compiling alone does not prove the right overload was chosen and behavior stayed intact | Write tests covering closely matched overloads |

### Practical Review Workflow

- Locate `var` variables initialized with `new SomeImplementation<...>()` and methods receiving those variables as arguments.
- In the IDE, inspect **the inferred type** of the variable and **the overload signature actually selected**. When needed, use explicit typed assignments or a small test program to verify with `javac`.
- Check whether called APIs have distinct overloads by implementation (`List` vs. `ArrayList`/`LinkedList`).
- If the implementation is an internal detail and the contract is an interface, replace the declaration with a clear interface type; re-check compilation, behavioral tests, and key runtime operations.
- Do not change declarations mechanically just to eliminate `var`: if the initializer already returns an appropriate interface and the inferred type is clear, `var` remains a good choice.

## 10. Common Errors and How to Spot Them

**Error 1 — Assuming `var` acts like `Object` or an arbitrary supertype.** In fact, Java selects a concrete inferred type from the initializer. `var list = new ArrayList<String>();` is equivalent in variable type to `ArrayList<String> list = new ArrayList<>();`.

**Error 2 — Thinking overload resolution uses the runtime implementation.** With `List<String> list = new ArrayList<>();`, an overload accepting `ArrayList<String>` is not automatically preferred. Overloads are resolved from the static type `List<String>`.

**Error 3 — Assuming swapping implementations only affects performance.** With a `var` variable, changing the initializer can alter static type, overload selection, and method accessibility. Those changes can affect compilation or runtime outcomes.

**Error 4 — Confusing overloading with overriding.** Same-named `inspect(List)` and `inspect(ArrayList)` are two overloads; the same `Formatter.format(String)` across two implementations is overriding/dynamic dispatch.

**Error 5 — Using `var` with an empty diamond and losing generics.** `var x = new ArrayList<>();` can infer `ArrayList<Object>`, making calls requiring `List<String>` invalid.

**Error 6 — Thinking `var` is purely syntactic, so refactors need no checks.** `var` does not change semantics when it preserves the exact same **static type**, yet replacing an explicit interface declaration with `var` often **fails to preserve the same type** when the right-hand side is a concrete implementation class.

## 11. Self-Check

1. Given `var items = new ArrayList<String>();` and two overloads `handle(List<String>)`, `handle(ArrayList<String>)`, which overload is chosen by `handle(items)`?
2. If you change it to `List<String> items = new ArrayList<>();`, which overload is chosen?
3. When `List<String> items` is reassigned from `ArrayList` to `LinkedList`, does the selected overload change with the runtime class?
4. Why does `var items = new ArrayList<String>(); items = new LinkedList<String>();` fail to compile?
5. In `VarDispatchDemo`, why does `formatter.format("java")` produce two different outputs even though the variable is declared as `Formatter`?
6. Why is `var names = new ArrayList<>();` unsuitable for a method requiring `List<String>`?
7. When should an explicit interface type be preferred over `var`?

**Answers:** (1) `handle(ArrayList<String>)`; (2) `handle(List<String>)`; (3) no, overload selection uses static type `List<String>`; (4) `var` infers `ArrayList<String>`, to which `LinkedList<String>` cannot be assigned; (5) dynamic dispatch selects the overridden implementation of the actual runtime object; (6) it infers `ArrayList<Object>` due to missing generic info; (7) when you need a stable contract, support for swapping implementations, or to avoid exposing methods/overloads tied to a concrete class.

## 12. Current Reference Materials

- **JEP 286 — Local-Variable Type Inference (Java 10):** https://openjdk.org/jeps/286
- **Java Language Specification `14.4 — Local Variable Declarations:** https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4
- **Java Language Specification `15.12 — Method Invocation Expressions:** https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12
- **Java Language Specification `8.4.9 — Overloading:** https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.9
- **Java Language Specification `8.4.8.1 — Overriding:** https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8.1

These concepts are active language rules currently used in Java; when applying them to a specific project, always check the Java source level and the actual overloads present in the project's APIs.