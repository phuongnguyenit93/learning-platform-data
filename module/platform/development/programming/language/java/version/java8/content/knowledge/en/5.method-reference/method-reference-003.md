# Bound Instance Method References in Java (`object::instanceMethod`)

## 1. Objectives and Scope

In Java, the expression **`object::instanceMethod`** references an instance method on **a specific receiving object (*receiver*)**. This is a *bound instance method reference*, introduced in Java 8 and still standard syntax across currently maintained JDKs. It is useful when you want to turn an existing method into a concise callback without writing a lambda solely to call that method.

After this lesson, you should be able to:

- Distinguish `object::method` from `Type::instanceMethod`, `Type::staticMethod`, and `Type::new`.
- Choose the right target functional interface and count parameters accurately: the receiver **is already fixed**, so it does not appear in the target function's parameters.
- Explain accurately **when the receiver is evaluated**, when the method is called, how it differs from a lambda, and when a `NullPointerException` occurs.
- Understand object identity: the method reference retains the chosen receiver object, while **mutable state** on that same object is still observed at invocation time.
- Apply it to `Supplier`, `Function`, `Consumer`, `Predicate`, and real-world callbacks; understand limitations regarding exceptions, overloads, side effects, and concurrency.
- Compile and run a standalone program and explain stdout line by line.

Examples use syntax and APIs available since Java 8, practiced on a **modern supported JDK** per project policy. When verifying Java 8 source and API compatibility, use `javac --release 8` if your compiler supports that flag. There is no need to install an old JDK just to learn method references.

## 2. Definition and Mapping Diagram

Example with an existing object:

~~~java
String prefix = "ID-";
java.util.function.Function<String, String> format = prefix::concat;
System.out.println(format.apply("42"));  // ID-42
~~~

Here:

1. `prefix` is the **receiver**, a specific `String` containing `"ID-"`.
2. `concat(String suffix)` is the referenced **instance method**.
3. The target type `Function<String,String>` has abstract method `String apply(String input)`.
4. When `format.apply("42")` is called, the program executes the equivalent of `prefix.concat("42")` on the **bound receiver**.

Diagram:

~~~text
Create reference:     prefix::concat
                          |
                          v
               store receiver = "ID-"
                          |
                 Function<String,String>
                          |
       format.apply("42") -> receiver.concat("42")
                          |
                          v
                        "ID-42"
~~~

**Important:** Creating a method reference does not mean the `concat` method has been called. **Evaluating the receiver expression** happens immediately when `::` is encountered; **executing the referenced method** happens later, when the functional method (`apply`, `get`, `accept`, etc.) is called.

A method reference must appear in a **context with a target type** that is a functional interface, or where the compiler can infer the target type through a method argument, assignment, or cast. `object::method` does not carry a general function type on its own that can be assigned to `Object` without context.

## 3. Distinguishing the Four Forms of Method References

| Form | Example | Where does the receiver come from? | A typical target type |
| --- | --- | --- | --- |
| Bound instance | `prefix::concat` | `prefix` evaluated when creating the reference | `Function<String,String>` |
| Unbound instance | `String::concat` | First argument of the functional method | `BiFunction<String,String,String>` |
| Static method | `Integer::parseInt` | No receiver instance | `Function<String,Integer>` |
| Constructor | `StringBuilder::new` | New object created upon invocation | `Supplier<StringBuilder>` |

Example with the same string concatenation:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

String prefix = "ID-";

// Bound: receiver is fixed, apply needs only one argument.
Function<String, String> bound = prefix::concat;

// Unbound: apply needs both the receiver and the appended string.
BiFunction<String, String, String> unbound = String::concat;

System.out.println(bound.apply("7"));          // ID-7
System.out.println(unbound.apply("ID-", "7"));  // ID-7
~~~

`String::concat` has no fixed receiver, so `BiFunction.apply(first, second)` takes `first` as the receiver and `second` as the argument to `concat`. Meanwhile, `prefix::concat` already has a bound receiver and only needs the remaining argument. **Do not swap the two forms verbatim while keeping the same functional interface**; the arity and parameter meanings will be wrong.

A bound method reference can also target a method **taking no arguments**:

~~~java
import java.util.function.Supplier;
String message = "  Java  ";
Supplier<String> clean = message::trim;
System.out.println("[" + clean.get() + "]"); // [Java]
~~~

Because `trim()` takes no parameters, the target `Supplier<String>` also takes no parameters. This is a clean technique when a UI or callback needs behavior that reads a value from an existing object.

## 4. Key Rule: The Receiver Is Evaluated Immediately and Exactly Once

Consider two seemingly equivalent forms:

~~~java
// Assume registry.current() returns an object with method format(int).
java.util.function.IntFunction<String> bound =
    registry.current()::format;

java.util.function.IntFunction<String> lambda =
    number -> registry.current().format(number);
~~~

**Bound reference:** `registry.current()` runs **immediately at the reference-creation expression**, and the result is retained as the receiver. Calling `bound.apply(n)` multiple times **does not call `registry.current()` again** just to obtain the receiver.

**Lambda:** the body `number -> ...` does not run when the lambda is created. Each call to `lambda.apply(n)` re-evaluates `registry.current()` inside the lambda body. If the registry has switched to pointing to a different object, the lambda can use the new object.

The difference is observable if `registry.current()` logs, increments a query counter, reads active configuration, or changes its return value. In production code, only use a bound reference if **fixing the receiver at callback registration time** matches the business requirement.

### Do Not Confuse "Fixing the Object" with "Freezing Data"

If the receiver is a mutable object, `receiver::method` stores **a reference to the object**, without copying all of its fields. When fields change on **that exact object**, subsequent invocations of the method reference see the new state according to Java Memory Model rules and actual synchronization guarantees.

Conversely, if the `receiver` variable or registry is reassigned to point to **a different object**, the bound reference remains attached to the old object. This is a "retain identity, read state at call time" model, not an immutable snapshot.

### Which Lambda Is Closer to a Bound Reference?

~~~java
// Inside a method:
Formatter saved = registry.current();
java.util.function.IntFunction<String> callback =
    number -> saved.format(number);
~~~

This approach also calls `registry.current()` once and captures the reference `saved` (which must be final/effectively final). It is closely equivalent in terms of **receiving object** to `registry.current()::format` when the receiver is non-null, yet **still differs in null-error timing**: `saved.format(number)` resides inside the lambda body, whereas a bound reference checks the receiver upon creation.

## 5. Null Receiver: Exceptions Arise at Different Times

This rule is especially error-prone when converting a lambda to a method reference:

~~~java
import java.util.function.Supplier;

String absent = null;

// Bound reference: NPE IMMEDIATELY when evaluating the expression.
// Supplier<String> wrong = absent::trim;

// Lambda: created successfully because the body has not run yet.
Supplier<String> later = () -> absent.trim();

// Calling later.get() is what throws NullPointerException.
~~~

If the expression to the left of `::` is an expression name or primary for a bound method reference and evaluates to `null`, Java throws `NullPointerException` **immediately upon creating the method reference**. The corresponding lambda might throw only when the callback is invoked.

This matters when registering handlers, configuring scheduled tasks, or passing callbacks: changing `() -> service.send()` to `service::send` can shift a `null` failure from **task execution time** to **task registration time**. When the failure happens and where it is caught can change.

If a receiver might be absent, handle it deliberately:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

// Given a String name that could be null:
String nonNull = Objects.requireNonNull(name, "name");
Supplier<String> supplier = nonNull::trim;
~~~

The example above is an **excerpt inside a method** and requires `name` to already exist. `Objects.requireNonNull` clearly states the precondition. If absence is a valid business state, design the callback with an absent result or a specified fallback value instead of masking errors automatically.

## 6. Standalone Runnable Example on a Maintained JDK

Create **`BoundMethodReferenceDemo.java`** with UTF-8 encoding:

~~~java
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.IntFunction;
import java.util.function.Supplier;

public class BoundMethodReferenceDemo {
    static final class Formatter {
        String prefix;
        int calls;

        Formatter(String prefix) {
            this.prefix = prefix;
        }

        String format(int value) {
            calls++;
            return prefix + value;
        }
    }

    static final class Registry {
        Formatter current;
        int lookups;

        Registry(Formatter initial) {
            this.current = initial;
        }

        Formatter active() {
            lookups++;
            return current;
        }
    }

    public static void main(String[] args) {
        Formatter first = new Formatter("A=");
        Formatter second = new Formatter("B=");
        Registry registry = new Registry(first);

        // active() is called once immediately.
        IntFunction<String> bound = registry.active()::format;

        // active() only runs when the lambda is called.
        IntFunction<String> deferred =
            value -> registry.active().format(value);

        System.out.println("lookups after bind: " + registry.lookups);

        registry.current = second;
        System.out.println("bound 7: " + bound.apply(7));
        System.out.println("lambda 7: " + deferred.apply(7));
        System.out.println("lookups after calls: " + registry.lookups);

        // Bound still targets first, yet sees new state on first.
        first.prefix = "A*=";
        System.out.println("bound after state: " + bound.apply(9));
        System.out.println("calls first/second: "
            + first.calls + "/" + second.calls);

        String sample = "  Java  ";
        Supplier<String> fixedTrim = sample::trim;
        Function<String, String> anyTrim = String::trim;

        System.out.println("fixed trim: [" + fixedTrim.get() + "]");
        System.out.println("any trim: [" + anyTrim.apply("  World ") + "]");

        StringBuilder builder = new StringBuilder("log");
        Consumer<String> append = builder::append;
        append.accept("+ok");
        System.out.println("builder: " + builder);

        Formatter missing = null;
        try {
            // Failure occurs before the callback has a chance to be called.
            IntFunction<String> impossible = missing::format;
            System.out.println(impossible.apply(1));
        } catch (NullPointerException expected) {
            System.out.println("bound null: creation");
        }

        IntFunction<String> lateFailure = value -> missing.format(value);
        System.out.println("lambda created: yes");
        try {
            lateFailure.apply(1);
        } catch (NullPointerException expected) {
            System.out.println("lambda null: invocation");
        }
    }
}
~~~

**Compile and run** in the directory containing the file, on a modern JDK supporting target 8:

~~~text
javac --release 8 -encoding UTF-8 BoundMethodReferenceDemo.java
java BoundMethodReferenceDemo
~~~

If your project exclusively targets the deployed JDK runtime, use the toolchain and `--release` matching your project contract, rather than forcing every new application to emit Java 8 bytecode.

**Expected stdout, exact 12 lines:**

~~~text
lookups after bind: 1
bound 7: A=7
lambda 7: B=7
lookups after calls: 2
bound after state: A*=9
calls first/second: 2/1
fixed trim: [Java]
any trim: [World]
builder: log+ok
bound null: creation
lambda created: yes
lambda null: invocation
~~~

### Output Explanation

1. `registry.active()::format` calls `active()` immediately: `lookups=1` and the fixed receiver is `first`. `format` itself has not been called yet.
2. Changing `registry.current` to `second` does not alter `bound`'s receiver: `bound.apply(7)` still invokes `first.format(7)` and prints `A=7`.
3. `deferred.apply(7)` executes the lambda body, calls `registry.active()` again, receives `second`, and prints `B=7`; `lookups=2`.
4. When modifying `first.prefix` to `"A*="`, the bound reference still uses `first`, yet the method reads the new field and returns `A*=9`. `first.format` has executed twice, `second.format` once.
5. `sample::trim` fixes the receiver containing `"  Java  "`; `String::trim` has no bound receiver and receives a string via `Function.apply`. Both strip leading/trailing whitespace.
6. `builder::append` matches `Consumer<String>`: although `StringBuilder.append(String)` returns `StringBuilder`, the target `Consumer.accept` returns `void` so the return value is unused; the append still occurs on **the same builder**.
7. `missing::format` throws `NullPointerException` when creating the method reference. `value -> missing.format(value)` is created successfully; NPE occurs only when `apply` is called.

The example clearly illustrates **when the receiver is bound**, **when the method runs**, **object identity**, and **null behavior**, without needing to guess by inspecting compiler-generated bytecode.

## 7. Choosing the Right Functional Interface for a Bound Method

The instance method and target interface must be compatible in **remaining parameter count**, parameter types, return type, and checked exceptions. With a bound reference, **do not include the receiver in the target parameter list** because the receiver is already bound.

| Receiver method | Bound reference | Matching target | How to invoke |
| --- | --- | --- | --- |
| `String trim()` | `text::trim` | `Supplier<String>` | `get()` |
| `String concat(String value)` | `prefix::concat` | `Function<String,String>` | `apply(value)` |
| `boolean startsWith(String prefix)` | `text::startsWith` | `Predicate<String>` | `test(prefix)` |
| `String format(int value)` | `formatter::format` | `IntFunction<String>` | `apply(int)` |
| `void log(String message)` | `logger::log` | `Consumer<String>` | `accept(message)` |
| `int compare(String a,String b)` | `comparator::compare` | `Comparator<String>` | `compare(a,b)` |

`logger` in the table represents an application-defined object having `log(String)`; do not assume it is a specific library's API. `comparator::compare` takes two parameters even though the receiver is bound, because `compare(a,b)` actually takes two arguments.

### A Value-Returning Method Can Adapt to a `void` Callback

`Consumer<String> append = builder::append;` in Section 6 is valid even though `append` returns an object. This is a **void-compatible method reference**: the return value is ignored when the target SAM returns `void`. The reverse is not equivalent: a `void print(String)` method cannot be assigned to `Function<String,String>` because `apply` must return a `String`.

### Common Type Errors

~~~java
String prefix = "ID-";

// VALID: receiver is bound, one String input.
java.util.function.Function<String, String> f = prefix::concat;

// INVALID: BiFunction requires two inputs, while bound concat needs only one.
// java.util.function.BiFunction<String, String, String> wrong = prefix::concat;

// VALID: unbound form needs the String receiver as its first argument.
java.util.function.BiFunction<String, String, String> g = String::concat;
~~~

The error marked `INVALID` here is a **non-compiling illustration**, commented out so it can sit alongside valid code.

## 8. A Bound Method Reference Is Not Automatic Currying Syntax

It is easy to confuse `object::method` with general *partial application* for arbitrary parameters. In reality, this syntax **only fixes the receiver instance**; it does not pre-select an arbitrary parameter of the method.

Given:

~~~java
class TicketService {
    boolean eligible(String ticketCode, int threshold) {
        return ticketCode.length() >= threshold;
    }
}
~~~

`service::eligible` still requires **both parameters of the method**:

~~~java
// Inside a method:
TicketService service = new TicketService();

java.util.function.BiPredicate<String, Integer> both =
    service::eligible;

// Fixing threshold=5 additionally requires a lambda:
java.util.function.Predicate<String> minFive =
    code -> service.eligible(code, 5);
~~~

`service::eligible` binds `service` but **does not pre-bind `threshold`**. When you need to fix any other business parameter, a lambda is the direct and clear expression. Avoid creating multiple layers of method references if doing so makes the code harder to read.

## 9. Integration in Modern Applications

### Service Object Callbacks

~~~java
import java.util.List;
import java.util.function.Consumer;

class NotificationSink {
    void emit(String message) {
        System.out.println("Sent: " + message);
    }
}

// Inside a method:
NotificationSink sink = new NotificationSink();
Consumer<String> consumer = sink::emit;
List<String> messages = java.util.Arrays.asList("A", "B");
messages.forEach(consumer);
~~~

`sink::emit` ensures every callback invocation runs on the same `sink`. This is an excerpt for callback registration; a real example should clearly specify `sink`'s lifecycle, potential exceptions, and whether callbacks execute concurrently. A bound callback can keep the referenced object **reachable**; avoid holding onto resources that ought to be released.

### Pre-Configured Formatters or Comparators

If a `formatter` or `comparator` object has immutable configuration, `formatter::format` or `comparator::compare` clearly indicates using a pre-selected configuration. If the receiver's configuration is mutable and shared across threads, the method reference itself provides neither synchronization nor a snapshot.

When language/locale precision is required, do not use locale-less `String::toLowerCase` as a global normalization for business comparisons. If locale handling is truly needed, use a locale/collation API with explicit parameters and test internationalized data; that choice is **outside the scope** of the bound reference mechanism.

### Streams and Lazy Evaluation

~~~java
String prefix = "CODE-";
java.util.function.Function<String, String> addPrefix = prefix::concat;

java.util.List<String> result =
    java.util.Arrays.asList("1", "2").stream()
        .map(addPrefix)
        .collect(java.util.stream.Collectors.toList());
// result = ["CODE-1", "CODE-2"]
~~~

`prefix::concat` is evaluated when creating `addPrefix`; the `concat` method is invoked when the Stream pipeline is run by the terminal operation `collect`. Do not confuse **receiver evaluation** with Stream pipeline execution, especially when finding the receiver via a method call has side effects.

## 10. Overloads, Dynamic Dispatch, and Exceptions

### Overloads Are Selected Based on Target Type

If the receiver has multiple methods with the same name:

~~~java
class Writer {
    void write(String value) {
        System.out.println(value);
    }

    void write(int value) {
        System.out.println(value);
    }
}
~~~

The compiler uses the target functional interface to find the matching method:

~~~java
// Inside a method:
Writer writer = new Writer();
java.util.function.Consumer<String> stringWriter = writer::write;
java.util.function.IntConsumer intWriter = writer::write;
~~~

Both references bind the receiver `writer` yet have different target signatures. If overloads cause ambiguity, write an explicitly typed lambda or cast the target when appropriate. Do not guess the selected method solely from the name after `::`.

### A Fixed Receiver Does Not Mean the Method Is "Frozen"

A bound method reference binds **an object**. If the method is virtual and the object belongs to a subclass overriding that method, Java's **dynamic dispatch** rules still apply. `object::method` does not turn the method into a static method or freeze its implementation body. If the object has mutable fields, the method still reads those fields according to normal rules.

### Checked Exceptions Must Match the Contract

~~~java
import java.io.IOException;
import java.util.function.Supplier;

class FileReaderService {
    String read() throws IOException {
        throw new IOException("I/O failed");
    }
}

// Inside a method:
FileReaderService service = new FileReaderService();

// ERROR: Supplier.get() does not declare throws IOException.
// Supplier<String> wrong = service::read;
~~~

To preserve the checked exception contract, define an appropriate functional interface:

~~~java
@FunctionalInterface
interface CheckedSupplier<T> {
    T get() throws java.io.IOException;
}

// Inside a method:
FileReaderService service = new FileReaderService();
CheckedSupplier<String> allowed = service::read;
~~~

When calling `allowed.get()`, the caller must catch `IOException` or declare `throws IOException`. Do not use "sneaky throws" or swallow errors just to force a reference to fit `Supplier`; choose an adapter with explicit error handling if a library API requires `Supplier`.

## 11. Lifecycle, Thread Safety, and Reliability

1. **Receiver reference is retained:** A `service::send` callback holds the `service` object as its receiver. If the callback outlives the service, design a registration/deregistration lifecycle so resources are not retained unintentionally.
2. **No automatic thread-safety guarantees:** Multiple threads calling `builder::append` concurrently on a single `StringBuilder` is unsafe without access control. A method reference does not replace synchronization or thread-safe structures.
3. **Null error timing is part of behavior:** `nullableService::send` fails immediately at creation time; an equivalent lambda might fail later during processing. This affects test placement and error handling.
4. **Do not rely on the callback's own identity:** Java does not guarantee that evaluating a method reference twice creates a new object each time, nor that two references are equal under `==`. If you need to unregister a listener using the same reference, store the registered callback variable and use that exact variable.
5. **No automatic state snapshots:** Mutating fields on the receiver does not change the reference yet can change the output. For immutable behavior, design an immutable receiver or explicitly capture a data snapshot.
6. **Avoid side effects in methods used as predicates/mappers:** When used in Streams or parallel pipelines, side-effectful methods can make results unpredictable. Place side effects at proper boundaries and test them.
7. **Clarify ownership and cancellation:** Callbacks bound to UI components, connections, subscriptions, or tasks need a release and cancellation plan per the corresponding API; keeping method references in a long-lived registry can extend receiver lifetimes.
8. **Measure performance before optimizing:** Choose between lambdas and method references based on semantics and readability. Do not assume a method reference always allocates less or runs faster than a lambda, as the JVM is free to optimize both forms.

## 12. Common Mistakes and How to Fix Them

| Situation | Cause | Fix |
| --- | --- | --- |
| Compiler reports incompatible functional target | Miscounted arguments by forgetting the bound receiver | Read method and SAM signatures; pick `Function` or `BiFunction` appropriately |
| `NullPointerException` right when registering callback | Expression on the left of `::` returns null | Validate/initialize receiver beforehand; use an intentional null policy |
| Callback keeps calling the old service | Bound reference retained the receiver selected at creation | Use a lambda to look up the service at invocation time if business logic requires updates |
| Callback sees confusing new state | The old object is still mutable | Use an immutable receiver or synchronize state properly |
| `incompatible thrown types` | Method throws a checked exception not allowed by the SAM | Use a target SAM declaring `throws` or a handling adapter |
| Ambiguous method overload | Target type is insufficient to distinguish overloads | Specify parameter types or use a transparent lambda/cast |
| Lost ordering/side effects with Stream | Confusing receiver binding with lazy pipeline evaluation | Separate reference creation time from terminal operation execution time |
| Unable to remove listener | Recreating another reference and assuming `==` is the same object | Keep the exact callback instance used during registration |
| Race condition on mutable receiver | Multiple callbacks mutating the receiver concurrently | Synchronize access or choose a thread-safe design |

## 13. Self-Check Exercises

**Exercise 1 — Counting receiver lookups:** Write a `Registry` class whose `lookup()` increments a counter. Create `Function<String,String> f = registry.lookup()::format;` and `Function<String,String> g = s -> registry.lookup().format(s);`. Invoke each callback three times. Predict the `lookup` count: **1** from bound, **3** from lambda (total **4**), assuming no other calls.

**Exercise 2 — Swapping instances:** Create two formatters with prefixes `"OLD-"` and `"NEW-"`; bind `old::format`, then switch the registry to `new`. Predict that the bound reference still uses the old formatter, whereas the lambda querying the registry each time can use the new formatter.

**Exercise 3 — Null timing:** Given `String absent = null`, compare `Supplier<String> a = absent::trim;` and `Supplier<String> b = () -> absent.trim();`. Identify the exact line that fails at callback creation time and the line that fails when `get()` is called.

**Exercise 4 — Bound vs. unbound:** Write `Function<String,String> bound = "P-"::concat;` and `BiFunction<String,String,String> unbound = String::concat;`. Verify that `bound.apply("1")` and `unbound.apply("P-","1")` both return `"P-1"`; explain why the argument counts differ.

**Exercise 5 — Mutating receiver state:** Write a class with a `suffix` field and a `decorate(String)` method. After binding `formatter::decorate`, change `suffix` on the same formatter; predict that the callback reflects the new data while still using the same object.

**Exercise 6 — Void-returning Consumer:** Bind `StringBuilder::append` as a bound reference `builder::append` to `Consumer<String>`. Explain why `accept` is valid even though `append` returns `StringBuilder`; run it twice and verify the builder contents.

**Exercise 7 — Exception contract:** Write a method `String load() throws IOException` on an object. Try assigning `object::load` to `Supplier<String>` and `CheckedSupplier<String>`. Explain why only the second target is valid when checked exceptions can escape.

**Exercise 8 — Callback ownership:** In a listener API with `addListener`/`removeListener`, register using a variable `Consumer<Event> listener = handler::handle;` and unregister using that exact variable. Compare with rewriting `handler::handle` inline and explain why you should not rely on the identity of a new expression.

**You have met the objectives when** you can explain which receiver was bound and when, distinguish null error timing, apply the right functional interface, run the program in Section 6 matching the output, and choose between a bound reference and a lambda based on the application's lifecycle and routing requirements.

## 14. Official References

- Java Language Specification §15.13 Method Reference Expressions, especially §15.13.3 Run-Time Evaluation: https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.13.3
- Java Language Specification §15.27 Lambda Expressions (comparing lambda rules): https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27
- Java SE API `java.util.function`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/package-summary.html
- `IntFunction` Documentation: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/IntFunction.html

**Takeaway:** `object::method` holds **a specific receiving object evaluated immediately**, while the method invocation itself still occurs when the functional callback is executed. These two distinct points in time are the key to understanding nulls, state, registries, lifecycles, and safe refactoring in modern Java.