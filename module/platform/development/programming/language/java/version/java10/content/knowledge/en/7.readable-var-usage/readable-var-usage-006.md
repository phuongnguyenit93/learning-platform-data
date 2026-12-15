# Keeping Explicit Types When Intentionally Limiting the Interface Used (Java 10+)

## 1. Objectives and Scenarios for Application

`var` was added for **initialized local variable declarations** starting in Java 10. It helps reduce type name repetition when the type can be clearly inferred. However, sometimes you want to **deliberately choose a variable's static type to be an interface or superclass** instead of letting the compiler infer the concrete implementation class.

Example:

~~~java
List<String> names = new ArrayList<>();
var concreteNames = new ArrayList<String>();
~~~

With `import java.util.List;` and `import java.util.ArrayList;`:

- `names` has **static type `List<String>`**: the methods you can invoke are determined by the `List` contract.
- `concreteNames` has **static type `ArrayList<String>`**: in addition to `List` methods, the variable also exposes `ArrayList`-specific APIs such as `ensureCapacity(int)`.
- Both can point to an `ArrayList<String>` object. The difference lies in the **compile-time reference type**, not the runtime class of the instantiated object.

This lesson helps you decide when to use `var` and when to keep an explicit declaration such as `List<T>`, `Collection<T>`, `Map<K,V>`, or a domain interface to **restrict which operations can be called through the variable**, clarify the contract, and make implementations easier to swap.

The content uses rules that still apply in modern Java; standalone examples are written for JDK 17+.

## 2. A Variable's Static Type Determines the API the Compiler Permits

Java checks method calls based on the **static type of the receiver expression**. This remains true even when the runtime object belongs to a subclass that has extra methods of its own.

Illustrative example (placed inside a method):

~~~java
List<String> list = new ArrayList<>();
list.add("An");
String first = list.get(0);    // Valid: List<E> defines get(int)
// list.ensureCapacity(20);   // Compile error: List does not declare this method

var arrayList = new ArrayList<String>();
arrayList.ensureCapacity(20);  // Valid: static type is ArrayList<String>
arrayList.add("Binh");
~~~

**Purpose of declaring `List<String>`:** both the reader and the compiler see that this section of code only needs the contract of a list, not control over the internal storage capacity of `ArrayList`.

An important benefit is that you can change the implementation without modifying code that relies solely on `List`:

~~~java
List<String> names = new ArrayList<>();
// You could also replace the line above with:
// List<String> names = new LinkedList<>();
~~~

The two alternatives are **independent options**, not two `names` declarations placed in the same block. If the code only uses `List` operations, both implementations satisfy the type contract. They can still differ in performance, memory usage, and runtime characteristics; using an interface does not guarantee they are equivalent in every respect.

**The restriction here is limiting operations through a reference of the chosen static type.** It is not a security mechanism, nor does it change the runtime object into another class.

## 3. Why Can `var` Expose Implementation APIs?

When writing:

~~~java
var names = new ArrayList<String>();
~~~

The type of the expression `new ArrayList<String>()` is `ArrayList<String>`, so `var` infers **that exact type**. Consequently, `names.ensureCapacity(100)` is a valid call. If the code's goal is only to work through the `List` contract, this approach unintentionally introduces coupling to the implementation.

Comparison table:

| Declaration | Variable's Static Type | Can call `get(int)`? | Can call `ensureCapacity(int)`? |
| --- | --- | --- | --- |
| `List<String> x = new ArrayList<>();` | `List<String>` | Yes | No |
| `var x = new ArrayList<String>();` | `ArrayList<String>` | Yes | Yes |
| `var x = (List<String>) new ArrayList<String>();` | `List<String>` | Yes | No |
| `var x = createList();` when `createList(): List<String>` | `List<String>` | Yes | No |

The `x` variables in the table are **independent declarations**.

Key point: **`var` does not automatically infer an implementation type in every case**. It simply infers the type of the **initializer expression**. If the expression already has an interface type because a method returns an interface or because of an intentional cast, `var` gets the interface type as well.

You should prefer writing `List<String> x = new ArrayList<>();` directly when you want to state a clear API boundary. Adding a cast on the initializer merely to force `var` to infer an interface is usually harder to read with no added benefit.

## 4. Choosing a Minimal Sufficient Interface Instead of a Concrete Implementation

Not every piece of code needs the entire `List` API. Choose a static type that reflects the exact set of operations actually needed:

| Required Contract | Example Static Type | Core Capabilities |
| --- | --- | --- |
| Only iterating over elements | `Iterable<String>` | `for-each` loop, `iterator()` |
| Iterating, querying size, adding/removing per collection contract | `Collection<String>` | `size()`, `add()`, `remove()`, `iterator()` |
| Positional access and list operations | `List<String>` | `get(int)`, `set(int, E)`, `add(E)` |
| Interacting with key-value mappings | `Map<String, Integer>` | `get(key)`, `put(key,value)`, `containsKey(key)` |

Example using **`Iterable`** when only iteration is needed:

~~~java
Iterable<String> users = new ArrayList<String>();
for (var user : users) {
    System.out.println(user);
}
// users.size(); // Compile error: Iterable does not declare size()
~~~

Example using **`List`** when indexing is needed:

~~~java
List<String> users = new ArrayList<>();
users.add("Lan");
System.out.println(users.get(0)); // Lan
~~~

These two examples are separate blocks; in the first example, the body cannot call `size()` through the `Iterable` type, even though the runtime object is an `ArrayList` and capable of reporting its size.

Pick an interface **fit for the job**. Do not pick a type so narrow that you have to keep casting back; that is a sign the initial contract was unsuitable. Do not pick `Object` when an interface or generic expresses the contract accurately.

## 5. Business Interfaces: Avoiding Dependence on Implementation-Specific Methods

Explicit type selection is not limited to collections. Suppose the code has a notification contract:

~~~java
interface Notifier {
    String send(String recipient);
}

final class EmailNotifier implements Notifier {
    @Override
    public String send(String recipient) {
        return "email to " + recipient;
    }

    String providerName() {
        return "SMTP";
    }
}
~~~

*These are type definitions used in the examples; the complete standalone program is in Section 8.*

Compare:

~~~java
Notifier notifier = new EmailNotifier();
notifier.send("Lan");          // Valid
// notifier.providerName();    // Error: Notifier does not declare providerName()

var concrete = new EmailNotifier();
concrete.send("Lan");          // Valid
concrete.providerName();      // Valid: static type is EmailNotifier
~~~

If the goal of the code being written is only to send notifications, declaring **`Notifier notifier`** makes the usage contract clearer. Later you can create `SmsNotifier` or a test double implementing the same interface without rewriting logic that only relies on `send()`.

**Polymorphism still works:** When calling `notifier.send(...)`, Java can execute the overridden implementation of the actual object. However, the call must first be **valid under the static type `Notifier`** before runtime dispatch applies.

If the code genuinely needs `providerName()`, you can use `EmailNotifier` within that scope, or consider redesigning the interface if that behavior is truly part of the shared contract. Do not cast arbitrarily to break the chosen API boundary.

## 6. When `var` Preserves the Interface via a Factory Return Type

When a method is declared to return an interface, `var` at the call site infers **that interface**:

~~~java
static Notifier createNotifier() {
    return new EmailNotifier();
}

// Inside another method:
var notifier = createNotifier(); // Inferred type is Notifier
notifier.send("An");
// notifier.providerName();      // Compile error
~~~

The two snippets above belong to the same class defining `Notifier` and `EmailNotifier`, not a standalone runnable file.

Even if `createNotifier()` currently always returns `new EmailNotifier()`, the **declared return type in the signature** is still `Notifier`. The compiler does not inspect the runtime object to widen access to `EmailNotifier`-specific APIs.

Similarly:

~~~java
static List<String> createNames() {
    return new ArrayList<>();
}

// At the call site:
var names = createNames(); // Inferred type is List<String>
// names.ensureCapacity(8); // Error: static type is List<String>
~~~

Therefore, using `var` can be completely appropriate **if the initializer's type is clear and already constrained to the desired contract**. The issue is not the `var` keyword itself; the issue is **whether the inferred static type is too concrete or unclear to the reader**.

## 7. Generic Information Is Also Part of the Contract to Constrain

Limiting an API is not just choosing `List` over `ArrayList`; it is also **preserving the exact element type**. Consider:

~~~java
List<String> names = new ArrayList<>();
var concreteNames = new ArrayList<String>();
var unknownElements = new ArrayList<>();
~~~

- `names`: static type `List<String>`.
- `concreteNames`: static type `ArrayList<String>`.
- `unknownElements`: with an empty constructor and no target type, infers `ArrayList<Object>`.

The first two variables both let the compiler prevent adding non-string elements (aside from type-compatible cases). The third only requires elements compatible with `Object`, so it can hold objects of many different classes.

~~~java
var unknownElements = new ArrayList<>();
unknownElements.add("Java");
unknownElements.add(10); // Valid: element type is Object
// unknownElements.get(0).toUpperCase();
// Compile error: get(0) has type Object, which lacks toUpperCase()
~~~

This is not dynamic typing behavior. The static type was decided right at the initializer expression; subsequent `add()` calls do not make Java re-infer `ArrayList<String>`.

**Two clear ways to create an empty list with a specific element type:**

~~~java
List<String> names = new ArrayList<>();
var namesConcrete = new ArrayList<String>();
~~~

The first also expresses the intent to depend on the `List` interface. The second preserves the `String` generic type, while inferring the concrete implementation type `ArrayList<String>`.

If the list does not need modification, another option is `var names = List.of("An", "Binh");`. The `List.of` expression has type `List<String>` and produces a structurally unmodifiable list. However, **mutability is a property of the object and method contract**, not solely of the static type: a `List<String>` variable can still refer to an unmodifiable list.

## 8. Complete Java 17+ Example: Comparing APIs and Implementation Swapping

Create file **ExplicitInterfaceDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.LinkedList;
import java.util.List;

public class ExplicitInterfaceDemo {
    interface Notifier {
        String send(String recipient);
    }

    static final class EmailNotifier implements Notifier {
        @Override
        public String send(String recipient) {
            return "email to " + recipient;
        }

        String providerName() {
            return "SMTP";
        }
    }

    static Notifier createNotifier() {
        return new EmailNotifier();
    }

    static String select(List<String> value) {
        return "List";
    }

    static String select(ArrayList<String> value) {
        return "ArrayList";
    }

    public static void main(String[] args) {
        // Keep the List contract in the declared type.
        List<String> names = new ArrayList<>();
        names.add("An");
        System.out.println("names[0] = " + names.get(0));

        // var with a concrete constructor infers ArrayList<String>.
        var concrete = new ArrayList<String>();
        concrete.ensureCapacity(8);
        concrete.add("Binh");
        System.out.println("concrete[0] = " + concrete.get(0));

        // Overload is selected from the variable's static type.
        System.out.println("overload names = " + select(names));
        System.out.println("overload concrete = " + select(concrete));

        // Limit API to the business interface.
        Notifier notifier = new EmailNotifier();
        System.out.println("notifier = " + notifier.send("Lan"));

        // var with new EmailNotifier() keeps the concrete type.
        var concreteNotifier = new EmailNotifier();
        System.out.println("implementation = "
                + concreteNotifier.providerName());

        // var with a factory returning an interface still infers the interface.
        var fromFactory = createNotifier();
        System.out.println("factory = " + fromFactory.send("Minh"));

        // Swap implementation while keeping the List reference type.
        List<String> replacement = new LinkedList<>();
        replacement.add("Hoa");
        System.out.println("replacement[0] = " + replacement.get(0));

        // names.ensureCapacity(8); // Invalid: List
        // notifier.providerName();  // Invalid: Notifier
        // fromFactory.providerName(); // Invalid: Notifier
    }
}
~~~

Compile and run:

~~~bash
javac ExplicitInterfaceDemo.java
java ExplicitInterfaceDemo
~~~

Exact output:

~~~text
names[0] = An
concrete[0] = Binh
overload names = List
overload concrete = ArrayList
notifier = email to Lan
implementation = SMTP
factory = email to Minh
replacement[0] = Hoa
~~~

Explanation:
1. `names` is declared as `List<String>`, so code can only call members of `List`; `ensureCapacity()` is not part of that API.
2. `concrete` infers `ArrayList<String>`, so `ensureCapacity(8)` is valid. This call adjusts `ArrayList`'s backing capacity without **changing the element count**, so the output still has only `Binh`.
3. The two overloads `select(List<String>)` and `select(ArrayList<String>)` are chosen by the compiler based on the **static type at the call site**. Thus `select(names)` returns `List` even though the runtime object is also an `ArrayList`; `select(concrete)` returns `ArrayList`.
4. `notifier` has interface type `Notifier`, so it only sees `send()`. In the same class, `concreteNotifier` has type `EmailNotifier` and can also call `providerName()`.
5. `fromFactory` uses `var` yet is inferred as `Notifier` because `createNotifier()` returns the interface type. `var` does not expose methods specific to the runtime class.
6. `replacement` instantiates `LinkedList` while keeping type `List<String>`. The `add`/`get` logic operates through the shared contract, allowing another implementation to be used when appropriate.

Section 8 is a standalone runnable program; the short snippets in other sections are illustrative within their stated context.

## 9. Boundaries That Explicit Types Do **Not** Guarantee

### 9.1. An Interface Does Not Imply Read-Only Data

~~~java
List<String> values = List.of("A", "B");
// values.add("C"); // Valid syntax per List, but will throw
// UnsupportedOperationException at runtime.
~~~

`List` declares the `add` method, so the compiler accepts the call as type-valid. However, the object returned by `List.of` does not support structural modification; executing it throws `UnsupportedOperationException`. **Declaring `List` is not a promise that the list is mutable.** If immutability guarantees are needed, design and choose objects accordingly; do not infer it mechanically from `var` or an interface name.

### 9.2. An Interface Does Not Prevent Casting or Runtime Class Checks

~~~java
List<String> values = new ArrayList<>();
if (values instanceof ArrayList<String> arrayList) {
    arrayList.ensureCapacity(100);
}
~~~

In Java 17+, `ArrayList<String>` is a valid type to check with pattern matching `instanceof` in this case. However, frequently checking and reaching into implementation-specific APIs undermines the benefit of interface-based design. Only do so when business requirements truly need the specific operation and safety is guaranteed. When simply iterating/adding/removing elements, keep operations on `List`.

### 9.3. Static Types Do Not Bypass `private`, `protected`, or Package-Private Access

Even if `var obj = new Concrete();` infers `Concrete`, Java still enforces member access rules. You cannot call a `private` method of another class just because the concrete type was inferred.

### 9.4. Explicit Types on Local Variables Do Not Design the Whole API

When designing a library or service, **method parameters, return types, and fields** are usually the key places to express contracts. `var` for local variables does not replace type declarations in those positions in Java 17. For example:

~~~java
static List<String> loadNames() {
    return new ArrayList<>();
}
~~~

The return type `List<String>` tells callers what contract is provided. At the call site, `var names = loadNames();` will infer `List<String>`, so the API boundary is still preserved.

## 10. When Should You Intentionally Keep an Explicit Type?

| Situation | Preferred Style | Reason |
| --- | --- | --- |
| Want to use `List` without coupling to `ArrayList` | `List<String> users = new ArrayList<>();` | Constrains API to the contract and eases swapping implementations |
| Only need to iterate elements | `Iterable<User> users = ...;` | Expresses the smallest sufficient operation scope |
| Notification code only needs `send` | `Notifier notifier = new EmailNotifier();` | Clarifies the business abstraction |
| Need to call `ArrayList`-specific methods | `var list = new ArrayList<String>();` or explicit `ArrayList<String>` | Concrete class is genuinely required |
| Factory already returns a well-designed interface | `var service = factory.create();` | `var` still infers the interface from the return signature |
| Creating an empty collection needing exact generics | `List<String> list = new ArrayList<>();` | Expresses both `String` and the desired interface |
| Target type name helps readers understand variable role | Appropriate explicit type | Reduces need for readers to trace back to the expression |

There is no need to force every declaration to `List` or `Collection`. If the feature you are writing genuinely needs a concrete API, the concrete type is a reasonable choice. What matters is that **the abstraction level of the declaration accurately reflects the operations that the code is allowed to depend on**.

## 11. Common Mistakes and Misconceptions

**Misconception 1: "`var` and `List<String>` are always identical when both initialize with `new ArrayList<String>()`."**

No. `var` retains the expression type `ArrayList<String>`; declaring `List<String>` retains the interface type. Both may point to the same implementation instance, yet they expose different sets of available methods.

**Misconception 2: "Using `var` guarantees coupling to the implementation class."**

No. `var users = loadUsers();` still infers `List<User>` if `loadUsers()`'s signature declares a return type of `List<User>`. Look at **the type of the initializer**.

**Misconception 3: "Declaring an interface turns the runtime object into an interface."**

No. `List<String> users = new ArrayList<>();` still creates an `ArrayList` object. Choosing the reference type only affects compile-time API visibility through that variable and compile-time decisions such as overload resolution.

**Misconception 4: "Once an interface is chosen, you can never change the implementation."**

On the contrary, a variable with an interface static type makes swapping a compatible implementation easy without rewriting calls tied to the contract. Still, you must re-evaluate performance, `null` handling, element ordering, mutability, and relevant runtime behaviors.

**Misconception 5: "The narrower the interface, the better."**

Over-constraining forces repeated casts or prevents expressing requirements. Choose the **smallest interface that is sufficient for the job**, and maintain that boundary as long as it satisfies the business logic.

**Misconception 6: "`List` guarantees data can be modified."**

No. The interface declares `add`, yet an implementation may reject that optional operation. Mutability depends on the contract and actual object.

## 12. Self-Check Questions

**Question 1.** Why does `List<String> list = new ArrayList<>();` disallow calling `list.ensureCapacity(20)`?

**Answer:** The static type of `list` is `List<String>`; `ensureCapacity(int)` is not declared in the `List` interface.

**Question 2.** What is the inferred type of `var list = new ArrayList<String>();`? Can it call `ensureCapacity(20)`?

**Answer:** `ArrayList<String>`. Yes, because `ensureCapacity` is a method on `ArrayList`.

**Question 3.** If `loadUsers()` is declared to return `List<User>` while internally creating an `ArrayList<User>`, what type does `var users = loadUsers();` infer?

**Answer:** `List<User>`, matching the method's declared return type. `var` does not widen to `ArrayList<User>` based on the runtime class.

**Question 4.** Does declaring `List<String> names = new ArrayList<>();` make switching to `new LinkedList<>()` easier?

**Answer:** Yes at the static contract level: code calling only the `List` API usually needs no declaration change. You must still evaluate the behavior and performance of the new implementation against actual requirements.

**Question 5.** Why is `var names = new ArrayList<>();` risky if you want a list of strings?

**Answer:** The empty constructor lacks type information and has no target type, so it typically infers `ArrayList<Object>`. To preserve the `String` element type, use `List<String> names = new ArrayList<>();` or `var names = new ArrayList<String>();`.

**Question 6.** Does using the `Notifier` interface block every possible way to call `EmailNotifier`-specific APIs?

**Answer:** It restricts calls **through references of static type `Notifier`** at compile time. It does not change the runtime class, does not forbid another reference typed as `EmailNotifier`, and is not a security boundary.

**Question 7.** In the complete example, why do `select(names)` and `select(concrete)` invoke two different overloads?

**Answer:** `names` has static type `List<String>`, whereas `concrete` has `ArrayList<String>`. Java resolves overloads based on static types and method applicability rules at compile time.

## 13. Lesson Summary

- `var` infers a **static type**, yet it does not express the **desired abstraction level** when the initializer instantiates a concrete implementation class.
- When you want to intentionally limit the API so code depends on a contract, write explicit types such as `List<String>`, `Collection<T>`, `Map<K,V>`, or a domain interface.
- A variable declared with an interface type sees only **the members exposed by that interface**; at runtime it can still use concrete implementations and dynamic dispatch.
- `var` **remains appropriate** when the initializer already returns that interface, such as `var service = factory.create();` with a clearly declared return type.
- Do not confuse static API boundaries with immutability or security; design and verify those properties separately.
- Balance readability, implementation coupling, and exact generic types; choose a type **clear enough and narrow enough for the job**.

**Currently applicable references:**
- [Oracle — Local Variable Type Inference (JDK 17)](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html)
- [Java Language Specification 17 — Local Variable Declarations (§14.4)](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.4)
- [OpenJDK — Local Variable Type Inference Style Guidelines](https://openjdk.org/projects/amber/guides/lvti-style-guide)