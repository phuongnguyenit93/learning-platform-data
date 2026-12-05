# Overloading Generic Methods and Ambiguous Call Errors

> **Chapter:** Generic Methods  
> **Scope:** How Java selects a call when multiple methods with the same name are applicable; the effects of type parameters, type inference, reference types, `null`, boxing, and varargs; distinguishing **ambiguous calls** from **signature conflicts caused by type erasure**.

Generic methods and method overloading are both practical parts of modern Java. Java 5 added generics, autoboxing/unboxing, and varargs; hence, using them together can make seemingly simple calls confusing. Knowing how the compiler selects a method helps you read standard APIs, design usable libraries, and fix errors like `reference to ... is ambiguous` or `name clash ... have the same erasure`.

**Objective:** After this lesson, you can predict which overload is chosen based on argument types, pinpoint why a call is ambiguous, distinguish errors occurring at method **declaration** vs. **call** sites, and apply API designs that avoid ambiguity.

The examples use Java syntax still relevant today; some examples intentionally put **uncompilable** calls inside comments. Complete classes can be saved into `.java` files matching the `public` class name and run on a modern JDK. There is no need to use JDK 5.

## 1. Recap: generic methods and method overloading

A **generic method** declares one or more of its own type parameters before the return type:

```java
public static <T> T identity(T value) {
    return value;
}

public static <K, V> V read(Map<K, V> source, K key) {
    return source.get(key);
}
```

Type arguments `T`, `K`, `V` are usually inferred from arguments and call context. They belong to the method declaration scope; a method can still be generic even when its enclosing class is not generic. In the snippet above, running the code requires `import java.util.Map;` and placing the methods inside a class.

**Method overloading** allows multiple methods with the same name but different parameter lists:

```java
static void notifyUser(String email) { /* ... */ }
static void notifyUser(String email, String subject) { /* ... */ }
```

Generic methods can also be overloaded. Differences between overloads must be recognized by Java as differences in **method signature**; changing only the return type or parameter variable names does not create a valid overload.

| Concept | Meaning | Checked at |
| --- | --- | --- |
| **Overloading** | Multiple methods with the same name, different parameter lists | Primarily at compile time |
| **Overriding** | Subclass method re-implements a superclass/interface method matching the signature | Compile time checks contract; runtime dispatch selects instance implementation |
| **Generic type inference** | Compiler solves constraints to determine type parameters like `T` | Compile time |
| **Type erasure** | Compiler transforms most type parameter representations to erased forms | When compiling to bytecode |
| **Ambiguous method call** | Multiple overloads match, yet no single most specific method can be chosen | At the call expression |
| **Name clash / same erasure** | Two declarations produce conflicting signatures after type erasure | Right at the declaration |

The last two errors **are not the same**: in one case both methods can be declared yet a specific call is ambiguous; in the other case the two methods cannot coexist under the written signatures.

## 2. Which steps does Java follow to select an overload?

Given an expression such as `process(expression)`, Java does not try running each overload to find a “reasonable” method. The compiler identifies candidates by name, scope, accessibility, and parameter list, then checks applicability in phases:

1. **Strict invocation:** checks methods that match without needing boxing/unboxing; conversions such as primitive widening, reference widening, and appropriate type inference rules may be used.
2. **Loose invocation:** if the previous phase finds no applicable candidates, additionally allows boxing/unboxing and conversions specified for method invocation.
3. **Variable arity (varargs):** if the previous two phases find no applicable candidates, considers packing arguments into an array for varargs methods.
4. **Selecting the *most specific* method:** within the first phase that has applicable candidates, the compiler compares candidates according to rules for parameter types, generics, and related constraints. If no single valid choice can be found, the call is **ambiguous**.

This is a practical code-reading model of the procedure specified in the *Java Language Specification*, section 15.12.2. Type parameter inference and determining *most specific* in modern Java involve more detailed rules than a simple superclass/subclass comparison; do not replace them with a naive rule like “more matching parameters wins”.

**Two things to keep in mind:**

- Overload selection is usually based on the **compile-time type** of the argument expression. An actual runtime subclass object does not cause Java to pick an overload taking the subclass.
- **The return type alone cannot be used to declare two different overloads**. With modern generic calls, the context's *target type* can participate in type inference, yet you should not expect variable assignment to always resolve an ambiguous overload.

### 2.1. Example: declared type determines the overload

```java
public class StaticTypeDemo {
    static String describe(Number value) {
        return "Number";
    }

    static String describe(Integer value) {
        return "Integer";
    }

    public static void main(String[] args) {
        Number asNumber = Integer.valueOf(7);
        Integer asInteger = Integer.valueOf(7);

        System.out.println(describe(asNumber));  // Number
        System.out.println(describe(asInteger)); // Integer
        System.out.println(describe(7));         // Integer: boxing int -> Integer
    }
}
```

Even though `asNumber` references an `Integer` object, `describe(asNumber)` still selects `describe(Number)` because the variable's declared type is `Number`.

## 3. Overloading a generic method with a specific overload

You can overload a generic method accepting any argument with a method specifically accepting `String`:

```java
public class GenericAndSpecificDemo {
    static <T> String label(T value) {
        return "generic: " + value;
    }

    static String label(String value) {
        return "string: " + value;
    }

    public static void main(String[] args) {
        System.out.println(label("Java")); // string: Java
        System.out.println(label(42));     // generic: 42
        System.out.println(label(null));   // string: null
    }
}
```

These are two valid signatures: `<T> label(T)` has an erased parameter type of `Object`, whereas `label(String)` has parameter type `String`. With `String` or `null`, the `String` overload is more specific and is chosen. With `42`, only the generic method accepts an applicable type.

**There is no rule that “non-generic methods always take precedence”.** For example, when a generic overload has an applicable and more specific parameter type, it can still beat a non-generic overload.

### 3.1. Which generic overload is more specific?

Another valid case is one overload taking any `Collection` and another taking specifically `List`:

```java
import java.util.Collection;
import java.util.List;

public class SpecificCollectionDemo {
    static <T> String kind(Collection<T> items) {
        return "Collection";
    }

    static <T> String kind(List<T> items) {
        return "List";
    }

    public static void main(String[] args) {
        List<String> names = List.of("An", "Binh"); // Java 9+
        System.out.println(kind(names)); // List
        System.out.println(kind(null));  // List
    }
}
```

Here `List` is a subtype of `Collection`. The call `kind(null)` is not ambiguous because the two overloads have a clear more-specific relationship. Therefore, **passing `null` does not automatically guarantee an error**.

## 4. Ambiguity errors when two generic overloads have unrelated bounds

Consider two methods with the same name, each bounding `T` by a different type:

```java
public class BoundedOverloadDemo {
    static <T extends Number> String inspect(T value) {
        return "number";
    }

    static <T extends CharSequence> String inspect(T value) {
        return "text";
    }

    public static void main(String[] args) {
        System.out.println(inspect(10));      // number
        System.out.println(inspect("Java"));  // text

        // System.out.println(inspect(null)); // LỖI: ambiguous

        System.out.println(inspect((Number) null));       // number
        System.out.println(inspect((CharSequence) null)); // text
    }
}
```

Both overloads are **valid declarations** because the parameter erasures are `Number` and `CharSequence`, respectively. However, when calling `inspect(null)`:

1. `null` is compatible with the reference-type parameter in both overloads.
2. `Number` and `CharSequence` have no subtype relationship in a direction that determines a single most specific overload.
3. The compiler cannot select a unique method, so it reports an **ambiguous method call** error.

Casting at the call site, like `inspect((Number) null)`, supplies a **clear static type** and resolves the error for illustrative purposes. In application code, if `null` is valid data, it is better to design the API to handle absent values explicitly rather than scattering `null` casts everywhere.

### 4.1. The same object can satisfy two overloads

Not only `null` causes ambiguity. A class can implement two interfaces with no subtype relationship, causing a concrete argument to satisfy both overloads:

```java
public class InterfaceAmbiguityDemo {
    static <T extends Runnable> void execute(T action) {
        System.out.println("Runnable");
    }

    static <T extends AutoCloseable> void execute(T resource) {
        System.out.println("AutoCloseable");
    }

    static final class Job implements Runnable, AutoCloseable {
        @Override
        public void run() {
            System.out.println("running");
        }

        @Override
        public void close() {
            System.out.println("closed");
        }
    }

    public static void main(String[] args) {
        Job job = new Job();

        // execute(job); // LỖI: ambiguous
        execute((Runnable) job);       // Runnable
        execute((AutoCloseable) job);  // AutoCloseable
    }
}
```

Both overloads see `Job` as valid, yet neither overload is more specific than the other. For an API you control, the clearer approach is usually separate names reflecting business meaning, such as `runAction(Runnable)` and `closeResource(AutoCloseable)`.

## 5. Ambiguity errors with generic collections and `null`

This is a common case when designing APIs taking `List<T>`, `Set<T>`, or other collection types:

```java
import java.util.List;
import java.util.Set;

public class CollectionOverloadDemo {
    static <T> void printAll(List<T> elements) {
        System.out.println("List: " + elements);
    }

    static <T> void printAll(Set<T> elements) {
        System.out.println("Set: " + elements);
    }

    public static void main(String[] args) {
        printAll(List.of("A", "B"));   // List: [A, B]
        printAll(Set.of("A", "B"));    // Set: ... (thứ tự không bảo đảm)

        // printAll(null);             // LỖI: ambiguous

        List<String> missingList = null;
        printAll(missingList);         // Chọn overload List
    }
}
```

Both declarations are valid because the parameters after erasure are `List` and `Set`. Calling `printAll(null)` is ambiguous since these two interfaces have no subtype relationship to select a single overload. When assigning `null` to a `List<String>` variable, the variable's static type helps pick the `List` overload, though the method must still handle `null` values itself if allowed. The example above only prints the reference, so it does not dereference `null`.

**Design lesson:** If callers often pass potentially absent values, consider a single method taking a common input type with a clear contract, or use two method names describing distinct behaviors. APIs overloading many unrelated types are often awkward to use with `null`.

## 6. When does Java report `name clash` due to type erasure?

Java generics apply **type erasure**: most type argument information such as `<String>` and `<Integer>` no longer distinguishes parameter lists at runtime. Thus the two methods below **cannot be declared together in the same class**:

```java
// KHÔNG BIÊN DỊCH: hai khai báo có cùng erasure là inspect(List).
static void inspect(List<String> names) { }
static void inspect(List<Integer> numbers) { }
```

Similarly:

```java
// KHÔNG BIÊN DỊCH: cùng erasure receive(List).
static void receive(List<Integer> values) { }
static void receive(List<? extends Number> values) { }
```

And a generic method is not distinguished from an `Object` method just by adding `<T>`:

```java
// KHÔNG BIÊN DỊCH: sau erasure đều là show(Object).
static <T> void show(T value) { }
static void show(Object value) { }
```

With unbounded `<T>`, `T` erases to `Object`. With `<T extends Number>`, `T` erases to the leftmost bound `Number`. That is why the two bounded overloads `Number` and `CharSequence` in section 4 **can be declared**, even though a call with `null` can be ambiguous.

### 6.1. Difference between the two error types

| Situation | Can the declarations validly coexist? | When is the error reported | Example |
| --- | --- | --- | --- |
| **Name clash / same erasure** | No, if the signatures conflict as written | When compiling the declarations | `f(List<String>)` and `f(List<Integer>)` |
| **Ambiguous method call** | Yes | When compiling a specific call | `f(List<T>)`, `f(Set<T>)`, then calling `f(null)` |
| **No suitable overload found** | Multiple valid declarations may exist | When no candidate accepts the arguments | Only `f(String)` exists and calling `f(123)` |

You cannot “fix” a name clash by adding casts at call sites, because the error happens before any call. You must **change the API**:

```java
static void inspectNames(List<String> names) { /* ... */ }
static void inspectScores(List<Integer> scores) { /* ... */ }
```

Or use a single shared generic method if both cases truly share the same contract:

```java
static <T> int count(List<T> elements) {
    return elements.size();
}
```

Do not use raw type `List` or `Object` casts to hide errors. They lose type-safety information and fail to address how the API should distinguish behaviors.

### 6.2. Return types do not distinguish two overloads

```java
// KHÔNG BIÊN DỊCH: chỉ khác kiểu trả về.
static String load(String id) { return id; }
static Integer load(String id) { return id.length(); }
```

The signatures of the two methods are identical. You need to pick one result type, rename the methods, or differentiate parameters by real meaning; you cannot write `String x = load("A")` to ask the compiler to select an overload solely from the receiving variable's type.

## 7. How does type inference interact with overloading?

For generic methods, the compiler must solve constraints for type parameters to know whether an overload is applicable:

```java
static <T extends Number> void audit(T value) {
    System.out.println("number");
}

static <T extends CharSequence> void audit(T value) {
    System.out.println("text");
}
```

- `audit(Integer.valueOf(5))`: infers `T` compatible with `Number`; the `CharSequence` overload is inapplicable.
- `audit("ok")`: infers a type satisfying `CharSequence`; the `Number` overload is inapplicable.
- `audit(null)`: both bounds accept `null`, yet neither overload is most specific; the result is ambiguous.

**Do not treat type inference as a mechanism that always picks the “actually intended type”.** If multiple valid inferences exist for overloads with no priority ordering, the compiler still has to report ambiguity.

### 7.1. Target types in modern Java

Since Java 8, generic type inference and *poly expressions* can use target type context in language-defined positions. This is helpful, yet does not guarantee resolving an ambiguous overload. Example:

```java
public class InferenceContextDemo {
    static <T> T emptyValue() {
        return null;
    }

    static void consume(String value) {
        System.out.println("String");
    }

    static void consume(Integer value) {
        System.out.println("Integer");
    }

    public static void main(String[] args) {
        // consume(emptyValue()); // LỖI: ambiguous

        String text = emptyValue();
        consume(text);             // String

        Integer count = emptyValue();
        consume(count);            // Integer
    }
}
```

In `consume(emptyValue())`, the generic expression `emptyValue()` can match both target parameter types. Because the two `consume` overloads have no more-specific relationship, the compiler cannot know on its own whether the author wanted `String` or `Integer`. A local variable with an explicit declared type makes the caller's intent clear.

The `emptyValue()` method returning `null` merely illustrates overload selection; in application design, prefer explicit result contracts over methods arbitrarily returning `null`.

### 7.2. When the argument type is a generic collection

Suppose we have:

```java
static <T> void collect(Collection<T> values) { /* ... */ }
static <T> void collect(List<T> values) { /* ... */ }
```

With a `List<String>` variable, both overloads apply, but the `List<T>` overload is more specific. If there are only two unrelated overloads such as `List<T>` and `Set<T>`, a call with `null` becomes ambiguous again. Having both be generic methods does **not** settle the outcome by itself.

When accepting `List<Integer>` and `List<Number>`, also remember **invariance**: `List<Integer>` is not a subtype of `List<Number>`. You cannot rely on those generic type arguments to create two separate overloads because they will have the same erasure `List`.

## 8. Boxing, widening, and varargs make results surprising

Java 5 brought autoboxing/unboxing and varargs into the language. They remain fundamental when calling modern APIs, including generic methods. Knowing which phase applies helps predict overloads accurately.

### 8.1. Primitive widening can be chosen before boxing

```java
public class BoxingOverloadDemo {
    static String classify(long value) {
        return "long";
    }

    static String classify(Integer value) {
        return "Integer";
    }

    public static void main(String[] args) {
        System.out.println(classify(5));                 // long
        System.out.println(classify(Integer.valueOf(5))); // Integer
    }
}
```

The primitive argument `5` has type `int`. Converting `int -> long` is **primitive widening**, applicable in the strict phase. Converting `int -> Integer` requires **boxing**, considered only in the loose phase if no overload matched earlier. Hence `classify(5)` picks `long`, not `Integer`.

When passing an `Integer` into `classify`, the `Integer` overload matches directly and is chosen.

**Note:** Not every conversion chain is valid. For instance, Java does not automatically perform a chain `int -> long -> Long` just to match a `Long` overload. Pass argument types matching the business meaning and avoid designing overloads overly reliant on automatic conversions.

### 8.2. Two varargs overloads can be ambiguous even with no arguments

```java
public class VarargsAmbiguityDemo {
    static void emit(String... values) {
        System.out.println("String array: " + values.length);
    }

    static void emit(Integer... values) {
        System.out.println("Integer array: " + values.length);
    }

    public static void main(String[] args) {
        emit("A", "B");          // String array: 2
        emit(1, 2);              // Integer array: 2

        // emit();               // LỖI: ambiguous
        // emit(null);           // LỖI: ambiguous

        emit(new String[0]);     // String array: 0
        emit(new Integer[0]);    // Integer array: 0
    }
}
```

Both overloads are valid because the erasures of the varargs parameters are `String[]` and `Integer[]`. With no arguments, both can be invoked with an empty array in the varargs phase, with neither overload being more specific. With `null`, both array parameters are compatible with null yet lack a subtype relationship for precedence.

**Do not view varargs as “always accepting multiple elements”.** Inside `Type... values`, `values` is a `Type[]` array. A call with a single array-typed argument can be treated as a fixed-arity call.

### 8.3. Even with only one varargs overload, `null` still needs attention

```java
static void tags(String... values) {
    System.out.println(values == null ? "null array" : values.length);
}

// Với duy nhất overload trên:
tags((String[]) null); // null array
tags((String) null);   // 1: mảng một phần tử có giá trị null
```

Calling `tags(null)` without a cast can be interpreted as passing **a null `String[]` array**, and `javac` may warn about an unclear varargs call. When distinguishing “no array” from “an array containing one null element”, use an explicit type, or better yet choose an API contract without this ambiguity.

### 8.4. Generic varargs and type safety

With a signature `static <T> void inspectAll(T... values)`, the varargs parameter is an array whose component type depends on `T`. Non-*reifiable* generic types can trigger warnings related to possible **heap pollution** when creating or using varargs arrays.

Warnings should not be silenced mechanically. `@SafeVarargs` is appropriate only when the implementation is genuinely safe—for example, not writing an element of the wrong type through an array alias and not exposing the array where it could be unsafely mutated. For new APIs, a `List<? extends T>` or `Collection<? extends T>` parameter sometimes expresses the contract more clearly than generic varargs. `@SafeVarargs` has existed since Java 7 and continues to be supported in modern Java.

## 9. Overloading vs. overriding: do not confuse dispatch mechanisms

Overloading is resolved at **compile time** using the static types of arguments. After choosing the signature of an instance method, **overriding** allows the JVM to pick the implementation based on the actual runtime type of the receiving object.

```java
public class DispatchDemo {
    static class Base {
        String act(Number value) {
            return "Base/Number";
        }
    }

    static class Child extends Base {
        @Override
        String act(Number value) {
            return "Child/Number";
        }

        String act(Integer value) {
            return "Child/Integer";
        }
    }

    public static void main(String[] args) {
        Base base = new Child();
        Number number = Integer.valueOf(3);
        System.out.println(base.act(number)); // Child/Number

        Child child = new Child();
        System.out.println(child.act(number));              // Child/Number
        System.out.println(child.act(Integer.valueOf(3))); // Child/Integer
    }
}
```

In `base.act(number)`, variable `base` has static type `Base`; `Child`'s `act(Integer)` overload is not in the set of methods selectable through type `Base`. After Java selects the `act(Number)` signature, the call is dispatched to `Child`'s overridden implementation at runtime.

This distinction also applies to generic methods: **type inference and overload selection happen at compile time; overridden instance method selection happens at runtime**. Java may generate bridge methods to preserve overriding behavior across type erasure; that is a compilation detail, not a reason to treat overloading as dynamic dispatch.

## 10. Troubleshooting strategies by root cause

When encountering `reference to methodName is ambiguous` or `both method ... match`, check in order:

1. **Identify the static type of each argument.** The declared variable type matters more than the actual runtime class held; `null` has no concrete object type to distinguish unrelated overloads.
2. **List all accessible overloads.** Write down parameter lists and generic bounds, including methods inherited from superclasses or interfaces.
3. **Check applicability by phase.** See whether an overload uses widening in the strict phase or needs boxing/unboxing or varargs in a later phase.
4. **Compare specificity.** If reference-type parameters lack an appropriate subtype relationship or multiple generic methods can infer valid types, the risk of ambiguity rises.
5. **Fix right at the API usage intent.** Use explicitly typed intermediate variables, separately named overloads, or parameter signatures matching the domain concept. Casts are only justified when expressing an intentional, safe choice.

When encountering `name clash`, `same erasure`, or duplicate signature declaration errors:

1. Write out each method's signature **after erasure**, including the first bound type if any.
2. Check whether they differ only in type arguments like `<String>` and `<Integer>`, or only in parameter names / return type.
3. Fix the **declaration** with different method names or a shared generic design. Changing call sites cannot resolve two conflicting declarations.

### 10.1. Quick fix selection table

| Problem | Example | Appropriate fix |
| --- | --- | --- |
| `null` matches two unrelated parameters | `f(List<T>)`, `f(Set<T>)` | Supply explicit type from caller; if designing the API, consider two meaningful names |
| One object implements multiple interfaces | `f(Runnable)` and `f(AutoCloseable)` | Call method by intended role; better to name by behavior |
| Two overloads differ only in generic type argument | `f(List<String>)` and `f(List<Integer>)` | Rename, redesign contract, or unify into a generic method |
| Primitive widened before boxing | `f(long)` and `f(Integer)` | Pass explicit type; do not rely on boxing to distinguish business logic |
| Too many varargs forms | `f(String...)` and `f(Integer...)` | Use different names or explicitly typed array/list parameters |
| Generic inference cannot distinguish overloads | `f(make())` when `make()` can infer multiple types | Explicitly typed intermediate variable or more specific API contract |

### 10.2. A more readable API design

Suppose a system processes both lists of email recipients and lists of task IDs. Both data kinds are `List<String>`, so even though their meanings differ, you cannot write two overloads differing only in the “semantics” of the variables:

```java
// KHÔNG THỂ PHÂN BIỆT BẰNG OVERLOAD:
// static void submit(List<String> emailAddresses) { ... }
// static void submit(List<String> taskIds) { ... }
```

Name by task:

```java
static void submitEmailBatch(List<String> emailAddresses) { /* ... */ }
static void submitTaskBatch(List<String> taskIds) { /* ... */ }
```

Method names express intent more clearly; the API also needs no casting tricks, null workarounds, or runtime checks to separate the two cases.

## 11. Common misconceptions

| Claim | Assessment and explanation |
| --- | --- |
| “Non-generic methods always beat generic methods.” | **False.** Java evaluates applicability and specificity by overload rules; being generic does not by itself decide precedence. |
| “The actual runtime type of an object decides the overload.” | **False.** Calls are analyzed using static types of expressions; runtime dispatch applies only to overriding after signature selection. |
| “Two overloads differing in `List<String>` and `List<Integer>` are valid.” | **False.** Both share the erasure `List`, so the declarations conflict. |
| “Calling with `null` is always ambiguous.” | **False.** If there is a most specific overload, such as `List` vs. `Collection`, Java can still choose it. |
| “Ambiguous errors and same-erasure errors are the same.” | **False.** Ambiguity happens at a call to valid overloads; same erasure happens right at declaration time. |
| “Boxing is always preferred when a wrapper of a numeric type exists.” | **False.** The strict phase can pick primitive widening before the loose phase with boxing. |
| “Adding varargs avoids unmatched calls.” | **Insufficient.** Multiple varargs overloads can be ambiguous when passing zero args or `null`. |
| “Casting `null` is the best way to fix an API.” | **Should not be the default.** Casting can fix a specific call, but often indicates an unclear API contract. |

## 12. Practice exercises

**Exercise 1 — Predict overloads:**

```java
static <T> String choose(T value) { return "generic"; }
static String choose(String value) { return "String"; }

choose("A");
choose(100);
choose(null);
```

Write the results of the three calls and explain based on static types, not on which method was declared first.

**Exercise 2 — An ambiguous call:**

```java
static <T extends Number> void print(T value) { }
static <T extends CharSequence> void print(T value) { }

// print(null);
```

Why are both declarations valid yet the call fails? Write two explicitly typed calls to select each overload.

**Exercise 3 — Conflict due to erasure:**

```java
// static void store(List<String> items) { }
// static void store(List<Long> items) { }
```

Write the parameter types of both methods after erasure, explain why they cannot be overloaded, and propose different names or a shared generic method.

**Exercise 4 — Boxing or widening?**

```java
static String size(long value) { return "long"; }
static String size(Integer value) { return "Integer"; }

size(1);
size(Integer.valueOf(1));
```

Determine each call's result, stating the overload resolution phase that causes Java to make that choice.

**Exercise 5 — Ambiguous varargs:**

```java
static void batch(String... names) { }
static void batch(Integer... ids) { }

// batch();
// batch(null);
```

Explain why it is ambiguous. Write a call creating a typed empty array to select the `String...` overload.

### Answer hints

| Exercise | Required points |
| --- | --- |
| 1 | `choose("A")` → `String`; `choose(100)` → `generic`; `choose(null)` → `String` because that overload is more specific. |
| 2 | Different erasures (`Number` and `CharSequence`), so declarations are valid. `print((Number) null)` and `print((CharSequence) null)` select each overload. |
| 3 | Both erase to `store(List)`. Can rename to `storeNames` / `storeIds` or use `static <T> void store(List<T> items)` if behavior is identical. |
| 4 | `size(1)` → `long` (widening in strict phase); `size(Integer.valueOf(1))` → `Integer` (direct match). |
| 5 | Both varargs overloads can take 0 arguments or `null`; neither is most specific. `batch(new String[0])` picks `String...`. |

## 13. Checklist when reading a complex overloaded call

- [ ] I know the **static type** of each argument, including generic expressions and `null`.
- [ ] I have found all accessible methods with the same name, including inherited overloads.
- [ ] I can distinguish candidates applicable in strict, loose, and varargs phases.
- [ ] I understand which overload is most specific and why, or can explain exactly why it is ambiguous.
- [ ] I do not use return types to distinguish two declarations with identical signatures.
- [ ] I check erased signatures when overloads use `List<T>`, `Map<K, V>`, or bounded type parameters.
- [ ] I prefer method names and parameter types that express clear contracts rather than relying on casts or automatic conversions.
- [ ] I distinguish compile-time overload decisions from runtime overriding implementation selection.

## References

- [Java Language Specification — Method Invocation Expressions, §15.12](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12): overload selection process, applicability checks, and *most specific* selection.
- [Java Language Specification — Method Signatures, §8.4.2](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.2): method signatures, subsignatures, and related rules.
- [Java Language Specification — Type Erasure, §4.6](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): why differing type arguments do not distinguish overloads.
- [Java Language Specification — Type Inference, §18](https://docs.oracle.com/javase/specs/jls/se25/html/jls-18.html): constraints and type inference in modern Java.
- [Dev.java — Generics](https://dev.java/learn/generics/): official documentation on generic methods and types.

> **Remember:** Overloading is the problem of **finding the applicable and most specific method at compile time**. When combining generic methods with `null`, wildcards, boxing, or varargs, type inference and overload selection rules must be considered. If two declarations have the same erasure, fix the **API signature**; if the declarations are valid yet a call is ambiguous, clarify the **argument types or API semantics**.
