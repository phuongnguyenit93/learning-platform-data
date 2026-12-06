# Building an Annotation-Driven Handler Registry

## 1. Problem: declaring behavior and building a lookup table automatically

In a Java application with many operations, the program often has to select the right processing code when receiving an action name such as `order.create`, `order.cancel`, or `invoice.issue`. If you write a centralized `if/else` or `switch` chain, every time an action is added you must modify the dispatcher. Another approach is **marking handler methods with an annotation**, reading that metadata at initialization, and building a mapping table:

```text
@Action("order.create") trên phương thức create(...)
                   |
         Quét metadata lúc khởi tạo
                   |
       Map<String, Handler>
         "order.create" -> hàm xử lý create
         "order.cancel" -> hàm xử lý cancel
                   |
         dispatch("order.create", payload)
                   |
             Gọi handler phù hợp
```

This is a practical application of **runtime annotations** and **reflection** in Java. The annotation mechanism has existed since Java 5; APIs such as `@Retention`, `@Target`, `Method.getAnnotation`, and `Method.invoke` are still used in modern Java. Large frameworks can build similar mechanisms, though the example in this lesson implements a small registry using the standard library so every step is clear.

**Learning outcomes:**

- Determine which annotations can be discovered at runtime.
- Separate two responsibilities: **registering behavior once** and **dispatching requests many times**.
- Use reflection to find annotated methods, validate signatures, and put them into a `Map<String, Handler>`.
- Handle duplicate action names, methods violating the contract, and non-existent actions.
- Understand limits regarding class scanning, security, extensibility, and concurrent execution.

## 2. Components of a registry

An annotation-driven registry typically consists of four parts:

| Component | Role |
| --- | --- |
| **Annotation** | Declares an action name attached to a method, e.g., `@Action("order.create")` |
| **Provider** | Class containing the annotated handler methods |
| **Registrar** | Iterates over provided classes, reads annotations, verifies contracts, and builds the lookup table |
| **Dispatcher** | Receives an action name, looks up the matching handler, and passes input data to the handler |

To stay focused, this lesson uses a simple contract: **each handler accepts one `String` and returns one `String`**. Real-world applications may use DTOs, business interfaces, immutable results, and dedicated error-handling policies. What matters is that the registrar knows the **valid signature** before registering a method.

### 2.1. An annotation is only metadata

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Action {
    String value();
}
```

- `@Retention(RetentionPolicy.RUNTIME)` instructs Java to keep the annotation for reflection at runtime; the default for a custom annotation type is `CLASS`, which does not satisfy this case.
- `@Target(ElementType.METHOD)` restricts annotation placement to method declarations.
- `value()` stores the mapping key, such as `"order.create"`. The value in annotation source code must be valid at compile time.

Attaching `@Action` **does not automatically register the method**. There must be registration code that actively retrieves metadata, validates the method, and puts it into the table.

### 2.2. Two important phases

```mermaid
flowchart LR
    A[Khởi tạo ứng dụng] --> B[Danh sách lớp provider]
    B --> C[Reflection đọc annotation]
    C --> D[Kiểm tra chữ ký và tên]
    D --> E[Map tên hành động tới handler]
    F[Nhận yêu cầu] --> G[Tra tên trong Map]
    E --> G
    G --> H[Gọi handler]
```

**Initialization:** usually scans only once and publishes the registry after verifying all mappings. **Execution:** looks up the action name in the `Map`; there is no need to re-scan classes on every request.

## 3. Complete Java example: registrar and dispatcher

Create the file `AnnotationRegistryDemo.java` below. The example uses nested classes so it can run easily from a single file, requiring **Java 11+** because it uses `String.isBlank()` and `Map.copyOf()`. The annotation/reflection concepts remain foundations introduced in Java 5.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class AnnotationRegistryDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface Action {
        String value();
    }

    @FunctionalInterface
    private interface Handler {
        String handle(String input);
    }

    public static final class OrderHandlers {
        @Action("order.create")
        public static String create(String orderId) {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("orderId is required");
            }
            return "Created order " + orderId;
        }

        @Action("order.cancel")
        public static String cancel(String orderId) {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("orderId is required");
            }
            return "Cancelled order " + orderId;
        }
    }

    public static final class InvoiceHandlers {
        @Action("invoice.issue")
        public static String issue(String invoiceId) {
            if (invoiceId == null || invoiceId.isBlank()) {
                throw new IllegalArgumentException("invoiceId is required");
            }
            return "Issued invoice " + invoiceId;
        }
    }

    public static final class ActionRegistry {
        private final Map<String, Handler> handlers;

        public ActionRegistry(Class<?>... providerClasses) {
            Objects.requireNonNull(providerClasses, "providerClasses");
            Map<String, Handler> discovered = new HashMap<>();

            for (Class<?> providerClass : providerClasses) {
                Objects.requireNonNull(providerClass, "providerClass");

                for (Method method : providerClass.getDeclaredMethods()) {
                    Action metadata = method.getAnnotation(Action.class);
                    if (metadata == null) {
                        continue;
                    }

                    // Hợp đồng: public static String handle(String input).
                    int modifiers = method.getModifiers();
                    boolean correctSignature =
                            Modifier.isPublic(modifiers)
                            && Modifier.isStatic(modifiers)
                            && method.getReturnType() == String.class
                            && method.getParameterCount() == 1
                            && method.getParameterTypes()[0] == String.class;

                    if (!correctSignature) {
                        throw new IllegalArgumentException(
                                "Invalid @Action signature: " + method);
                    }

                    String actionName = metadata.value();
                    if (actionName.isBlank()
                            || !actionName.equals(actionName.strip())) {
                        throw new IllegalArgumentException(
                                "Invalid action name: " + actionName);
                    }

                    Handler handler = input -> invoke(method, input);
                    Handler previous =
                            discovered.putIfAbsent(actionName, handler);
                    if (previous != null) {
                        throw new IllegalStateException(
                                "Duplicate action: " + actionName);
                    }
                }
            }

            // Hoàn tất việc kiểm tra rồi mới công bố bảng đăng ký.
            this.handlers = Map.copyOf(discovered);
        }

        private static String invoke(Method method, String input) {
            try {
                return (String) method.invoke(null, input);
            } catch (IllegalAccessException e) {
                throw new IllegalStateException(
                        "Cannot access handler: " + method, e);
            } catch (InvocationTargetException e) {
                Throwable cause = e.getCause();
                if (cause instanceof RuntimeException) {
                    throw (RuntimeException) cause;
                }
                if (cause instanceof Error) {
                    throw (Error) cause;
                }
                throw new IllegalStateException(
                        "Handler failed: " + method, cause);
            }
        }

        public String dispatch(String actionName, String input) {
            Objects.requireNonNull(actionName, "actionName");
            Handler handler = handlers.get(actionName);
            if (handler == null) {
                throw new IllegalArgumentException(
                        "Unknown action: " + actionName);
            }
            return handler.handle(input);
        }

        public Set<String> supportedActions() {
            return handlers.keySet();
        }
    }

    public static void main(String[] args) {
        ActionRegistry registry = new ActionRegistry(
                OrderHandlers.class, InvoiceHandlers.class);

        System.out.println(
                registry.dispatch("order.create", "ORD-101"));
        System.out.println(
                registry.dispatch("invoice.issue", "INV-20"));
        System.out.println(
                registry.dispatch("order.cancel", "ORD-101"));

        // registry.dispatch("order.refund", "ORD-101");
        // Ném IllegalArgumentException vì action chưa được đăng ký.
    }
}
```

Expected output:

```text
Created order ORD-101
Issued invoice INV-20
Cancelled order ORD-101
```

The example keeps handlers as **`public static` methods** so the registry does not have to instantiate objects or manage dependencies itself. This is a simplifying convention for the lesson, **not a limitation of runtime annotations**. Applications using dependency injection can register handler instances created and managed externally.

## 4. Explaining the registration process

### 4.1. Scanning only the provided classes

```java
new ActionRegistry(OrderHandlers.class, InvoiceHandlers.class);
```

The registrar uses `getDeclaredMethods()` to inspect methods **declared directly** in each class and calls `getAnnotation(Action.class)` to select methods with matching metadata. `getDeclaredMethods()` includes non-public methods as well, but the example actively **rejects** annotated methods that violate the contract.

The JDK reflection library **does not automatically scan every class on the classpath/module path** just because it has annotations. For automatic class discovery, an application needs a bootstrap mechanism, configuration registration, a controlled scanner, or a supporting framework.

In the example, the class list is explicitly specified to ensure predictable registration of permitted actions.

### 4.2. Why validate the signature?

The registrar specifies that a valid action must have the signature:

```java
public static String anyName(String input)
```

The following declarations must be rejected:

```java
// Các phương thức sau minh họa lỗi, không thuộc ví dụ chạy ở trên.
//
// @Action("order.cancel")
// private static String hidden(String id) { return id; }
//
// @Action("order.cancel")
// public String instanceHandler(String id) { return id; }
//
// @Action("order.cancel")
// public static void noResult(String id) { }
//
// @Action("order.cancel")
// public static String wrongType(int id) { return "" + id; }
```

Without upfront validation, a `Method.invoke` call could fail later with `IllegalAccessException`, `IllegalArgumentException`, or a return-type cast error. **Failing fast** at initialization catches misconfiguration before the application accepts requests.

### 4.3. Handling duplicate action keys

Two methods with the same `@Action("order.create")` create ambiguity: which function should be called?

```java
Handler previous = discovered.putIfAbsent(actionName, handler);
if (previous != null) {
    throw new IllegalStateException("Duplicate action: " + actionName);
}
```

This pattern chooses a **no-duplicates policy**. Because all handler values are non-`null`, `putIfAbsent` suffices to detect collisions. If handler overriding is allowed, define an explicit precedence rule instead of relying on reflection return order.

**Do not depend on the order of `getDeclaredMethods()`**: the API does not guarantee returning methods in source-code declaration order.

### 4.4. Publish the registry only when complete

```java
this.handlers = Map.copyOf(discovered);
```

`Map.copyOf` (Java 10+) creates an **unmodifiable** map copy. The registry assigns its `final` field only once validation is complete; if a signature error or duplicate key occurs, the constructor fails and never returns an invalid registry.

`Map.copyOf` does not guarantee iteration order. Key-based lookups remain accurate. If an API needs to list names in a fixed order, build a sorted list when presenting them rather than relying on map iteration order.

## 5. Dispatching actions and error handling

The dispatcher receives an action name and looks up the registered handler:

```java
public String dispatch(String actionName, String input) {
    Objects.requireNonNull(actionName, "actionName");
    Handler handler = handlers.get(actionName);
    if (handler == null) {
        throw new IllegalArgumentException(
                "Unknown action: " + actionName);
    }
    return handler.handle(input);
}
```

The registry only invokes **handlers present in the registered table**. It does not use the action name to call `Class.forName(...)` or arbitrarily pick a method via user-supplied strings. This is an important boundary when receiving external events, messages, or HTTP requests.

### 5.1. Where does `InvocationTargetException` come from?

`Method.invoke(...)` performs the reflective invocation. When **the invoked method itself throws an exception**, reflection wraps that error in `InvocationTargetException`. In the example, the registrar unwraps the cause using `getCause()`, rethrows `RuntimeException` or `Error`, and wraps checked exceptions if any.

This lets callers see the actual business error. For instance, if `""` is passed to `order.create`, the handler throws `IllegalArgumentException` because the ID is empty. This is an error from the **handler**, distinct from an **unknown action name** error from the registry.

### 5.2. Classifying errors for application handling

| Error | Stage detected | Handling approach |
| --- | --- | --- |
| Annotation absent on method | Registration | Skip that method |
| Method has annotation but wrong signature | Registration | Reject configuration, report clear method name |
| Duplicate action name | Registration | Reject registry; fix key or policy |
| Action name does not exist | Dispatch | Return controlled error to caller |
| Handler rejects input data | Execution | Apply application validation and error mapping rules |
| Reflection cannot access method | Execution or configuration verification | Check accessibility and module rules; do not open reflection access indiscriminately |

The lesson example uses exceptions to clarify causes. A production service usually maps errors to dedicated result types, structured error payloads, or corresponding protocol statuses.

## 6. Why is `RUNTIME` necessary but not sufficient?

Consider:

```java
@Retention(RetentionPolicy.CLASS)
@Target(ElementType.METHOD)
@interface BuildOnlyAction {
    String value();
}
```

With `CLASS`, metadata may exist in the class file but is **not exposed to reflection APIs at runtime**. `SOURCE` is not even kept in the class file. For `method.getAnnotation(Action.class)` to read the annotation at runtime, `RetentionPolicy.RUNTIME` is required.

However, having `RUNTIME` is still not enough for an action to appear in the registry. You also need:

1. The class containing the method included in the provider list.
2. The registrar actually inspecting the method rather than skipping it due to scan scope.
3. A valid signature and action key.
4. Successful registry initialization and usage during dispatch.

A common mistake is **assuming that writing an annotation automatically registers the method**. Java has no such mechanism without code or a framework processing the metadata.

### `getDeclaredMethods()`, `getMethods()`, and inheritance

| Lookup method | Meaning |
| --- | --- |
| `getDeclaredMethods()` | Methods declared directly in the class, across visibility levels |
| `getMethods()` | `public` methods of the class, including inherited public methods |
| `method.getAnnotation(Action.class)` | Annotation attached to the specific `Method` inspected, if retained at runtime |

`@Inherited` **does not cause method annotations to be inherited** upon overriding. It only has specific inheritance semantics for annotations on **class declarations**. If a framework wants to merge annotations from superclass or interface methods, the framework must define and implement its own lookup rules.

In the example, `getDeclaredMethods()` and two explicit provider classes were chosen to avoid accidentally pulling in inherited methods.

## 7. Extending the design in real applications

### 7.1. Object handlers instead of static methods

A registry can use an interface instead of reflection on **every invocation**:

```java
@FunctionalInterface
interface CommandHandler {
    String handle(String input);
}

Map<String, CommandHandler> actions = Map.of(
        "order.create", id -> "Created order " + id,
        "order.cancel", id -> "Cancelled order " + id);

String result = actions.get("order.create").handle("ORD-200");
```

With this approach, the lookup table still uses a Map without needing annotations/reflection. This fits well if the application only has a few fixed actions. When annotations are needed, reflection can be used **for discovery at initialization**, then mapped to handler instances created by dependency injection, or to appropriate `MethodHandle`s.

Do not assume reflection is fast enough or too slow; optimize only after measuring overhead on critical paths.

### 7.2. Instance methods and dependency management

The main example uses static methods to keep the signature simple. If actions need repositories, transactions, or other services, a better approach is usually:

- Let the application container create and manage handler instances.
- The registrar receives **already-created instances**, inspects methods on each instance, and verifies contracts.
- Store the instance + method pair (or an adapter function) to invoke on the right object.

Avoid instantiating objects reflectively without a clear policy for constructors, lifecycle, configuration, and access permissions.

### 7.3. Provider discovery

Class scanning can be organized in several ways:

| How providers are supplied | When appropriate |
| --- | --- |
| Explicit `Class<?>` list | Small applications needing precise control |
| External bootstrap configuration | Selecting modules/handlers per environment |
| Dependency injection container | Applications with many services and dependency management |
| `ServiceLoader` with a provider interface | Systems extensible via service contracts |
| Dedicated classpath/module scanner | Frameworks supporting annotation discovery with custom rules |

`ServiceLoader` does not automatically locate methods carrying `@Action`. It locates **service providers** declared under its own mechanism; combining it with annotations requires additional registration code.

## 8. Performance, concurrency, and deployment safety

### 8.1. Scan once, use many times

Scanning methods, reading annotations, and verifying metadata carry a cost. This lesson performs that work in the registry constructor; afterward each request simply looks up the key in a `Map` and calls the handler. With `HashMap`, key lookup typically has constant average cost, though real performance also depends on action count, callbacks, and internal work.

There is no need to call `getDeclaredMethods()` on every `dispatch`. If configuration changes, build a **new registry** and publish it in a controlled manner rather than mutating a table currently used by multiple requests.

### 8.2. Immutable table after creation

`Map.copyOf(discovered)` prevents callers from mutating table structure via the created map. Combining a `final` field with not leaking `this` during constructor execution builds a stable registry for **safe concurrent reads after safe publication**.

However, an immutable map **does not guarantee handlers are thread-safe**. If a handler accesses shared mutable state, databases, caches, or network connections, the handler itself must meet its own concurrency and lifecycle requirements.

### 8.3. Do not treat annotations as an authorization mechanism

An external string should never allow arbitrary Java method invocation. A provider-list registry serves as a **dispatch allowlist**, yet **does not replace authentication and authorization checks**. Before executing sensitive actions, verify whether the caller is authorized to operate on the specific resource.

Do not infer "has `@Action` means safe for all users"; annotations may only describe mapping, not security policy.

### 8.4. Keep reflection scope controlled

In applications using the Java Platform Module System (JPMS), reflective access may be restricted by type/method visibility and module `exports`/`opens` directives. Avoid using `setAccessible(true)` indiscriminately to bypass boundaries. The example uses `public static` methods in explicitly declared public classes and catches `IllegalAccessException` on invocation to report concrete errors.

### 8.5. Choose stable action keys

Do not expose reflected method names as a default public protocol. Java names can change during refactoring, whereas a key like `"order.create"` can stay stable for events or APIs. Document keys, input preconditions, and return postconditions as part of the application contract.

If keys travel over HTTP/message brokers and are stored long-term, account for versioning, data compatibility, and handling rules for unknown actions.

## 9. Common mistakes

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Forgetting `@Retention(RUNTIME)` | `getAnnotation` returns `null` despite annotation in source | Choose runtime retention |
| Thinking Java automatically discovers every provider | Action does not appear in registry | Register classes or integrate a supported discovery tool |
| Not validating handler signatures | Reflection errors appear only when invoking the action | Verify signatures immediately at registration |
| Using `put` to overwrite duplicate keys silently | Unexpected handler gets called | Detect duplicate keys and fail fast |
| Relying on `getDeclaredMethods()` order | Behavior varies across environments | Use uniquely identifying keys; sort if displaying |
| Calling reflection every time to find a handler | Repeated scan cost and weak control | Build the registry at bootstrap |
| Using user-supplied class/method names as reflection targets | Excessive code invocation surface | Dispatch only through a controlled table |
| Treating an immutable map as meaning every action is thread-safe | Race conditions in handler logic | Design handlers with proper concurrency rules |
| Expecting `@Inherited` to propagate to overriding methods | Annotation not found | Define explicit superclass method lookup logic if needed |

## 10. Exercises and self-check questions

### Exercise 1: Why is the action not found?

Suppose you wrote:

```java
@Target(ElementType.METHOD)
@interface Command {
    String value();
}

class Commands {
    @Command("ping")
    public static String ping(String input) {
        return "pong";
    }
}
```

When calling `Commands.class.getDeclaredMethod("ping", String.class).getAnnotation(Command.class)` at runtime, what is the result?

**Answer:** `null`. Omitting `@Retention` defaults retention to `CLASS`, which is not visible to Java reflection. Add `@Retention(RetentionPolicy.RUNTIME)` to `Command` to read the metadata at runtime.

### Exercise 2: Two methods with the same key

Two different provider classes both have `@Action("order.create")`. Under the policy in the example `ActionRegistry`, what happens?

**Answer:** While building the registry, `putIfAbsent` detects the duplicate key and the constructor throws `IllegalStateException`. There is no precedence rule based on scan order; change one key or design a clearly documented override policy.

### Exercise 3: Wrong method contract

```java
@Action("order.summary")
public static int summary(String orderId) {
    return 10;
}
```

**Question:** Why is this method rejected in the example?

**Answer:** The registrar requires returning `String`, whereas the method returns `int`. For this lesson, the fix is returning a proper `String`, or updating the registry contract and all callers if business logic truly requires another type.

### Exercise 4: Designing an extension mechanism

The application wants plugins to supply new behaviors with their own dependencies and configuration-driven loading. Should a `Class.forName` call on a string from user requests be added to the dispatcher?

**Answer:** No. Design a configured/controlled provider-loading mechanism, such as `ServiceLoader` combined with an interface and registration rules, or a container. After validation, place valid handlers into the registry; the dispatcher only looks up registered keys and still enforces business authorization.

### Exercise 5: Extending the example

Add an `@Action("order.status")` handler that takes an order ID and returns a status string. Verify that:

1. The method contract is `public static String ...(String ...)`.
2. The containing class is in the constructor's provider list.
3. No other provider uses the same key.
4. The registry finds the action and the dispatcher invokes it successfully.
5. Non-existent actions produce a clear error.

**Hint:**

```java
@Action("order.status")
public static String status(String orderId) {
    if (orderId == null || orderId.isBlank()) {
        throw new IllegalArgumentException("orderId is required");
    }
    return "Status of " + orderId + ": NEW";
}
```

The function above only illustrates registration. A real application must read status from a trusted data source and verify access permissions on the order.

## 11. References

- [Java SE 25 API — Retention](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html), [RetentionPolicy](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/RetentionPolicy.html), and [Target](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Target.html): requirements for using annotations in a runtime registry.
- [Java SE 25 API — AnnotatedElement](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html): accessing annotation metadata via reflection.
- [Java SE 25 API — Class](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): `getDeclaredMethods()`, `getMethods()`, and method lookup scope.
- [Java SE 25 API — Method](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): `invoke` and error handling during reflective calls.
- [Java SE 25 API — Map](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): lookup operations and unmodifiable map copies.
- [Java Language Specification — `9.7 Annotations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7): language rules for annotations.

**Key takeaway:** Annotations supply metadata; the registrar actively reads metadata, verifies contracts, and builds a mapping table; the dispatcher only invokes registered handlers. This design stays clean when keeping discovery at initialization, failing fast on errors, using stable keys, and enforcing security/concurrency rules in actual processing code.
