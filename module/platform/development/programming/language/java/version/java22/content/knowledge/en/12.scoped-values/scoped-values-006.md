# Nested Scopes, Binding Shadowing, and Context Restoration on Scope Exit

## 1. Background and Objectives

Within a request, most processing may use the `vi-VN` locale, while a document export step needs `en-US`. That step may call several other methods in turn. We want every method in the document export step to see `en-US`, and then request processing to immediately resume seeing `vi-VN` as soon as that step finishes, even if an exception occurs.

`ScopedValue` solves this situation with **time-bounded bindings tied to the execution flow**. This lesson focuses on three operations: opening a child scope, reading the nearest binding of the same key, and returning to the previous context when the child scope ends.

Regarding versions: Java 22 provided Scoped Values in its second preview, JEP 464; this was not the first release where the feature appeared. Starting in Java 25, Scoped Values became a final API under JEP 506. The content below preserves the principles that still apply and uses the `ScopedValue.where(...).run(...)` or `.call(...)` syntax. Complete programs target **JDK 25** as the baseline runtime, requiring no preview flags just to use `ScopedValue`. See the [JDK 22 release notes](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html) and [JDK 25 release notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html).

After this lesson, you should be able to explain what value `get()` reads at each point in a call chain, where restoration happens on `return` or exceptions, and the limits of context restoration.

## 2. Keys, Bindings, and Dynamic Scope

Suppose we have a key:

```java
private static final ScopedValue<String> LANGUAGE = ScopedValue.newInstance();
```

Three concepts must be kept distinct:

| Concept | In the Example | Meaning |
| --- | --- | --- |
| Key | The `LANGUAGE` object | Identifies which contextual data to read |
| Binding | `LANGUAGE` associated with `"vi-VN"` | Value active during a single scoped execution |
| Dynamic scope | The execution of the task passed to `run` or `call`, together with synchronous calls inside it | Determines where the binding can be read on the current thread |

`static final` keeps the reference to the key fixed. It does not turn the language into a single shared value across all requests.

### 2.1. Rule for Reading at a Point in Time

For a specific key, you can reason in sequence:

1. Consider the bindings currently active on the current thread.
2. Select the nearest binding of **that exact key object**.
3. If there is no binding, the key is *unbound*; calling `get()` throws `NoSuchElementException`.

This is a reasoning model based on scope layers, not a requirement to build a stack yourself or rely on JVM implementation details.

### 2.2. Dynamic Scope Does Not Equal Curly Braces

A `{ ... }` block or an ordinary method call does not create a new binding by itself. A binding exists while the task passed to `run` or `call` is executing. Methods called directly or indirectly by the task can read the context if they have access to the key.

A method declared at the bottom of a class still sees the binding of the scope calling it. Where a method is declared does not determine the value it reads. These rules are described in the [Java 25 `ScopedValue` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html).

## 3. Three Nesting Levels and Binding Shadowing

**Rebinding** opens a child scope using a different value for the same key. Inside the child scope, the new binding **shadows** the outer binding. When the child scope ends, the outer binding becomes visible again.

Save the following program as `NestedScopesDemo.java` if you want to try running it:

```java
public class NestedScopesDemo {
    private static final ScopedValue<String> LANGUAGE =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        show("0. before");

        ScopedValue.where(LANGUAGE, "vi-VN").run(() -> {
            show("1. request");
            exportDocument();
            show("6. request again");

            ScopedValue.where(LANGUAGE, "fr-FR")
                    .run(() -> show("7. sibling"));

            show("8. after sibling");
        });

        show("9. after");
    }

    private static void exportDocument() {
        ScopedValue.where(LANGUAGE, "en-US").run(() -> {
            show("2. export");

            ScopedValue.where(LANGUAGE, "ja-JP").run(() -> {
                show("3. appendix");
                renderFooter();
            });

            show("5. export again");
        });
    }

    private static void renderFooter() {
        show("4. footer");
    }

    private static void show(String step) {
        System.out.println(step + " -> " + LANGUAGE.orElse("<unbound>"));
    }
}
```

Run with JDK 25:

```shell
javac NestedScopesDemo.java
java NestedScopesDemo
```

Expected output:

```text
0. before -> <unbound>
1. request -> vi-VN
2. export -> en-US
3. appendix -> ja-JP
4. footer -> ja-JP
5. export again -> en-US
6. request again -> vi-VN
7. sibling -> fr-FR
8. after sibling -> vi-VN
9. after -> <unbound>
```

The context layers can be traced as follows:

```text
Outside request: unbound
└── LANGUAGE = vi-VN
    ├── LANGUAGE = en-US
    │   └── LANGUAGE = ja-JP
    │       └── renderFooter() reads ja-JP
    │   End appendix: reads en-US again
    ├── End export: reads vi-VN again
    ├── LANGUAGE = fr-FR
    └── End sibling: reads vi-VN again
End request: unbound
```

Three points to notice from the example:

- `renderFooter()` does not create its own scope, yet still sees `ja-JP` because it is called within that scope.
- The `fr-FR` scope starts after the `en-US` scope has ended, so when it exits, the value returns to `vi-VN`.
- Outside the outermost scope, the key returns to its initial unbound state. The string `"<unbound>"` is only the fallback value passed to `orElse` in the example, not a bound value.

There is no need to call an unbind operation manually. If the key already had a binding before this code ran, when it ends it reverts to that previous binding rather than always becoming unbound.

## 4. `call`: Returning a Result While Still Ending the Scope

Use `run` for tasks that do not return a result; use `call` when a result is needed. In the final Java 25 API, the task for `call` has the target type `ScopedValue.CallableOp`, which supports returning a value and throwing exceptions. Lambdas keep the call concise; see the [`CallableOp` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.CallableOp.html).

Program `ScopeResultDemo.java`:

```java
public class ScopeResultDemo {
    private static final ScopedValue<String> LANGUAGE =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(LANGUAGE, "vi-VN").run(() -> {
            String selected = ScopedValue.where(LANGUAGE, "en-US")
                    .call(() -> {
                        return LANGUAGE.get();
                    });

            System.out.println("result = " + selected);
            System.out.println("current = " + LANGUAGE.get());
        });

        System.out.println("bound = " + LANGUAGE.isBound());
    }
}
```

Expected output:

```text
result = en-US
current = vi-VN
bound = false
```

`return` inside the lambda ends the child task and returns the read string to `call`. By the time the assignment to `selected` finishes, the child binding has already ended. The fact that the variable `selected` still holds the string `en-US` does not extend the binding.

For a method returning a computed result, the same principle applies: the result data can outlive the computation scope; reading `LANGUAGE.get()` later depends on the context at the time of reading.

## 5. Exceptions and the Placement of `catch` and `finally`

### 5.1. Restoration Occurs When the Child Task Exits

An exception escaping a task does not keep the child binding alive in outer handling code. `run` and `call` restore the previous binding before propagating the exception outward. This is specified in the [`ScopedValue.Carrier` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html#run(java.lang.Runnable)).

Program `ExceptionScopeDemo.java` intentionally throws an error to observe this:

```java
public class ExceptionScopeDemo {
    private static final ScopedValue<String> LANGUAGE =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        try {
            ScopedValue.where(LANGUAGE, "vi-VN").run(() -> {
                try {
                    ScopedValue.where(LANGUAGE, "en-US").run(() -> {
                        try {
                            System.out.println("inner = " + LANGUAGE.get());
                            throw new IllegalStateException("export failed");
                        } finally {
                            System.out.println(
                                    "inner finally = " + LANGUAGE.get());
                        }
                    });
                } catch (IllegalStateException ex) {
                    System.out.println("outer catch = " + LANGUAGE.get());
                    throw ex;
                } finally {
                    System.out.println("outer finally = " + LANGUAGE.get());
                }
            });
        } catch (IllegalStateException ex) {
            System.out.println("outside bound = " + LANGUAGE.isBound());
        }
    }
}
```

Expected output:

```text
inner = en-US
inner finally = en-US
outer catch = vi-VN
outer finally = vi-VN
outside bound = false
```

This sequence comes from two distinct boundaries:

1. `finally` inside **the child task** runs while the child task has not yet finished, so it still sees `en-US`.
2. After the child task completes abruptly with an exception, the inner `run` call exits. The `catch` inside the outer task sees `vi-VN` already restored.
3. The outer task's `finally` still runs under the `vi-VN` binding.
4. The exception continues outside the outermost `run` call; here the key is already unbound.

The processing order of `try`, `catch`, and `finally` follows [JLS §14.20.2](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.20.2). What matters when reading code is which task a `finally` block resides inside.

### 5.2. Catching an Exception Inside the Child Task Does Not Exit the Scope

If the `en-US` task catches the error itself and continues running, subsequent statements in that task still read `en-US`. Likewise, the `finally` of a smaller `try` block inside the task does not end the binding by itself. The restoration boundary is when the task executed by `run` or `call` actually finishes.

| Execution Point | Context in the Example |
| --- | --- |
| Inside the child task body | `en-US` |
| Inside a `catch` or `finally` still belonging to the child task | `en-US` |
| After the child `run` call, still inside the outer task | `vi-VN` |
| After the outermost `run` call | Unbound |

Restoring a binding does not mean the error is ignored. Tasks still need error-handling policies appropriate to their business logic.

## 6. Shadowing Applies Separately Per Key

A request often has multiple contextual pieces of data, such as a request ID and a language. A child scope can change the language while keeping the request ID.

Program `MultipleKeysDemo.java`:

```java
public class MultipleKeysDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();
    private static final ScopedValue<String> LANGUAGE =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-42")
                .where(LANGUAGE, "vi-VN")
                .run(() -> {
                    print("request");

                    ScopedValue.where(LANGUAGE, "en-US")
                            .run(() -> print("export"));

                    print("after export");
                });
    }

    private static void print(String step) {
        System.out.println(step + " -> "
                + REQUEST_ID.get() + " / " + LANGUAGE.get());
    }
}
```

Expected output:

```text
request -> req-42 / vi-VN
export -> req-42 / en-US
after export -> req-42 / vi-VN
```

In the export scope, `LANGUAGE` is rebound, while `REQUEST_ID` is still read from the outer scope. This pattern is useful when a library needs a temporary option while logging still needs the original request ID.

A key is identified by the `ScopedValue` object, not the Java variable name. Creating another `ScopedValue.newInstance()` that also has type `String` produces a different key. Binding the new key does not shadow the old key. Therefore, creating a new key inside a method is not a way to override the context of a key already used by other methods.

## 7. Application: Replacing Part of a Context with a New Object

When multiple properties need to travel together, they can be packaged in an immutable record. A child scope creates a new instance with a different option while preserving the request-identifying properties.

Program `RequestContextDemo.java`:

```java
public class RequestContextDemo {
    private record RequestContext(String requestId, String language) {}

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        var incoming = new RequestContext("req-42", "vi-VN");

        ScopedValue.where(CONTEXT, incoming).run(() -> {
            log("start");
            exportInLanguage("en-US");
            log("continue");
        });
    }

    private static void exportInLanguage(String language) {
        RequestContext parent = CONTEXT.get();
        var exportContext = new RequestContext(parent.requestId(), language);

        ScopedValue.where(CONTEXT, exportContext).run(() -> {
            log("export");
            render();
        });
    }

    private static void render() {
        log("render");
    }

    private static void log(String step) {
        RequestContext current = CONTEXT.get();
        System.out.println(step + " -> "
                + current.requestId() + " / " + current.language());
    }
}
```

Expected output:

```text
start -> req-42 / vi-VN
export -> req-42 / en-US
render -> req-42 / en-US
continue -> req-42 / vi-VN
```

Here, a record of two strings avoids mutating context data in place. If the record contains collections or mutable objects, immutability must be designed separately for those components; declaring a record itself does not freeze the entire object graph.

Grouping data into a single key also clarifies the unit of context: when rebinding `CONTEXT`, you select the entire context object for the child scope. You must explicitly carry forward the properties that need to be preserved, such as `requestId` in the example.

## 8. Creating a `Carrier` Does Not Open a Scope Yet

There are two separate points in time:

```java
var english = ScopedValue.where(LANGUAGE, "en-US");
```

This statement creates a `Carrier` holding the mapping. `LANGUAGE.get()` on the current thread is not yet changed by creating the carrier.

```java
english.run(() -> render());
```

Only this second call runs `render()` under the `en-US` binding. When that call ends, the thread returns to the context that existed before the call.

`Carrier` is immutable: calling `where` on a carrier returns a new carrier. With the `LANGUAGE` and `REQUEST_ID` keys declared as in the multiple-keys example:

```java
var base = ScopedValue.where(LANGUAGE, "en-US");
var forRequest = base.where(REQUEST_ID, "req-42");

forRequest.run(() -> {
    // Both LANGUAGE and REQUEST_ID are bound in this task.
});
```

`base` still retains its original mapping. This prepares a group of mappings, rather than opening two layers of dynamic scope. Details on immutability and accumulating mappings are in the [`Carrier.where` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html#where(java.lang.ScopedValue,T)).

This distinction is especially useful when code prepares a task in one place and executes it elsewhere: you must look for the actual `run` or `call` invocation to determine the binding's lifetime.

## 9. Limits of Context Restoration

### 9.1. Restoring a Binding Does Not Undo Side Effects

When a child scope exits, what is restored is **the binding seen when reading the key**. Operations such as writing files, sending requests, updating a database, or mutating a collection are not automatically rolled back.

For example, if an outer scope and a child scope both hold a reference to the same `ArrayList`, adding an element to the list persists after the child scope ends. Scoped Values do not make copies of the list and do not provide transactions to undo changes.

Therefore, to keep context easy to reason about, bind immutable data and create a new object when a temporary variation is needed. Distinguish:

- **Time-bounded binding:** the key resolves to a reference for a defined execution span.
- **Immutable object:** the object's contents cannot be modified through other references.

These two properties complement each other, but do not replace each other.

### 9.2. A Lambda Does Not Capture Bindings When Created

The following is a method placed in a class with the `LANGUAGE` key as in earlier examples:

```java
private static Runnable createDeferredTask() {
    return ScopedValue.where(LANGUAGE, "en-US")
            .call(() -> (Runnable) () ->
                    System.out.println(LANGUAGE.orElse("<unbound>")));
}
```

If called in sequence:

```java
Runnable task = createDeferredTask();
task.run();
```

and the thread has no other binding, the expected output is:

```text
<unbound>
```

The returned task only contains the behavior of reading the key when it runs. The `en-US` binding already ended when `createDeferredTask()` returned. If that same task is run inside a `vi-VN` scope, it will read `vi-VN`.

If you need to retain a piece of data for later work, take the needed data as an explicit input, or intentionally open a new scope when executing the work. Holding onto a result object, a lambda, or a carrier does not extend a binding that has already ended.

### 9.3. Switching Threads Requires an Appropriate Context-Propagation Mechanism

The examples in this article follow synchronous call chains on the same thread. Do not infer that submitting a task to an executor, using `CompletableFuture`, or creating a thread manually will automatically carry the sender's bindings.

`StructuredTaskScope` has a dedicated inheritance mechanism: it captures bindings when opening the scope and threads running subtasks inherit that context. A subtask can open a child scope to rebind a key; when the child scope exits, it returns to the inherited value. On JDK 25, `StructuredTaskScope` is still in preview, even though `ScopedValue` is final. See [inheriting scoped values in `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html#Inheritance).

When not using a context-propagation mechanism explicitly defined by an API or framework, treat crossing threads as a boundary that requires dedicated handling. Do not infer the lifetime of an asynchronous task solely from brace positions in source code.

## 10. How to Apply This in Application Code

When a temporary context is needed, determine in order:

1. **Which key needs to change?** Reuse the exact key object that downstream methods read.
2. **Which part of processing needs to see the new value?** Place that call inside the task passed to `run` or `call`.
3. **Which context must be preserved?** With multiple keys, rebind only the key that needs changing; with a context record, create a new instance and keep the necessary properties.
4. **Is the read point inside or outside the child task?** In particular, check the placement of `catch`, `finally`, and deferred callbacks.
5. **Are there side effects or thread switches?** These require separate policies beyond the binding restoration mechanism.

For example, in the document export step, the `en-US` scope should wrap the content generation process and helper calls requiring that language. Once the export step completes, request processing continues in `vi-VN`. If an exception occurs, error-handling code outside the export step reads the restored request context again.

When reading a `get()` call, the deciding question is: **on the currently executing thread, what is the nearest active binding for this exact key?** From there, you can determine the value inside the child scope, upon returning to the parent scope, and after exiting the entire binding chain.
