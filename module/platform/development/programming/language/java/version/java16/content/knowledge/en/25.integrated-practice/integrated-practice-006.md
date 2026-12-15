# Writing a Logging Proxy While Preserving Default Methods

In Java, a dynamic proxy allows creating an object that implements one or more interfaces and routes method calls to an `InvocationHandler`. This is useful for adding logging, timing, authorization checks, or tracing without modifying the classes that implement the interface.

One detail that must be handled explicitly is default methods. When a default method is invoked on a proxy, the call still passes through `InvocationHandler.invoke()`. If the handler does not invoke the default method implementation, the default behavior will not run automatically. Since Java 16, the `InvocationHandler.invokeDefault()` API allows a handler to officially invoke the default method implementation directly on the proxy.

This practice builds a proxy for an account service. The proxy logs invocation durations, delegates abstract methods to the real object, and executes default methods using `InvocationHandler.invokeDefault()`. A default method calls back into an abstract method to demonstrate that the nested call continues passing through the proxy and gets logged.

## 1. Practice Objectives

Upon completing this lesson, you will:

- Create a dynamic proxy using `Proxy.newProxyInstance()`.
- Write an `InvocationHandler` to handle interface invocations.
- Add timing logs without altering method return values.
- Preserve default method behavior using `InvocationHandler.invokeDefault()`.
- Understand why a default method calling another method on `this` passes through the proxy again.
- Handle `equals()`, `hashCode()`, and `toString()` explicitly.
- Preserve exceptions thrown by the target object.
- Write tests to verify both behavior and return values.

## 2. Problem Statement

Suppose an application has an `AccountService` interface. The interface provides an abstract method to look up an account owner's name and two default methods to build display labels.

The requirement is to create a proxy that records which method is called and its execution time, while preserving the results of default methods.

Acceptance criteria:

1. Calling `proxy.ownerName(42)` must delegate the call to the real implementation object.
2. Calling `proxy.label(42)` must execute the default method body.
3. When the default method `label()` calls `ownerName()`, the nested call must be intercepted and logged by the proxy.
4. Return values must match the logic of the interface and target object.
5. Exceptions from the target object must be rethrown as the original exception, without exposing `InvocationTargetException`.
6. `equals()`, `hashCode()`, and `toString()` must have well-defined behavior.
7. Sensitive parameter values must not be written to logs.

## 3. Designing an Interface with Default Methods

Create `AccountService.java`:

~~~java
package example.proxy;

public interface AccountService {
    String ownerName(long accountId);

    default String label(long accountId) {
        return "Account#" + accountId
                + " owner=" + ownerName(accountId);
    }

    default String serviceName() {
        return "AccountService";
    }
}
~~~

`ownerName()` is an abstract method. `label()` and `serviceName()` are default methods.

The key line is inside `label()`:

~~~java
return "Account#" + accountId
        + " owner=" + ownerName(accountId);
~~~

When `label()` executes with `this` being the proxy, the call to `ownerName()` also passes through the proxy. The handler receives two invocations: one for `label()` and one for `ownerName()`.

Create the real implementation in `AccountServiceImpl.java`:

~~~java
package example.proxy;

public final class AccountServiceImpl implements AccountService {
    @Override
    public String ownerName(long accountId) {
        return "Customer-" + accountId;
    }
}
~~~

The implementation class does not override the two default methods. This lab chooses the policy of preferring the interface's default method body; abstract methods are forwarded to the real implementation.

## 4. Writing LoggingInvocationHandler

Create `LoggingInvocationHandler.java`:

~~~java
package example.proxy;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.Objects;

public final class LoggingInvocationHandler
        implements InvocationHandler {

    private static final System.Logger LOGGER =
            System.getLogger(LoggingInvocationHandler.class.getName());

    private final Object target;

    public LoggingInvocationHandler(Object target) {
        this.target = Objects.requireNonNull(target, "target");
    }

    @Override
    public Object invoke(
            Object proxy,
            Method method,
            Object[] args) throws Throwable {

        if (method.getDeclaringClass() == Object.class) {
            return invokeObjectMethod(proxy, method, args);
        }

        Object[] actualArgs = args == null ? new Object[0] : args;
        long startedAt = System.nanoTime();

        LOGGER.log(
                System.Logger.Level.DEBUG,
                "Invoking {0}",
                method.toGenericString());

        try {
            Object result;

            if (method.isDefault()) {
                result = InvocationHandler.invokeDefault(
                        proxy, method, actualArgs);
            } else {
                result = invokeTarget(method, actualArgs);
            }

            return result;
        } catch (Throwable failure) {
            LOGGER.log(
                    System.Logger.Level.WARNING,
                    "Invocation failed: " + method.toGenericString(),
                    failure);
            throw failure;
        } finally {
            long elapsedNanos = System.nanoTime() - startedAt;
            LOGGER.log(
                    System.Logger.Level.DEBUG,
                    "Finished {0} in {1} ns",
                    method.getName(),
                    elapsedNanos);
        }
    }

    private Object invokeTarget(
            Method method,
            Object[] args) throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException exception) {
            Throwable cause = exception.getCause();
            throw cause == null ? exception : cause;
        }
    }

    private Object invokeObjectMethod(
            Object proxy,
            Method method,
            Object[] args) {

        return switch (method.getName()) {
            case "equals" -> proxy == args[0];
            case "hashCode" -> System.identityHashCode(proxy);
            case "toString" ->
                    "LoggingProxy[" + target.getClass().getName() + "]";
            default -> throw new UnsupportedOperationException(
                    method.toGenericString());
        };
    }
}
~~~

### Why Does the Handler Check for Default Methods?

The key snippet:

~~~java
if (method.isDefault()) {
    result = InvocationHandler.invokeDefault(
            proxy, method, actualArgs);
} else {
    result = invokeTarget(method, actualArgs);
}
~~~

`method.isDefault()` indicates whether the method is an interface default method. `InvocationHandler.invokeDefault()` invokes the corresponding default implementation directly on the proxy itself.

This is an official API available since Java 16. There is no need to use private lookup workarounds or custom method handles to call default methods in standard scenarios.

### Why Not Use method.invoke(proxy, args)?

Do not write:

~~~java
return method.invoke(proxy, args);
~~~

Because `method` represents the interface method on the proxy, `Method.invoke(proxy, ...)` calls the method on the proxy again. The call loops back into `InvocationHandler.invoke()`, which can cause infinite recursion.

For default methods, use `InvocationHandler.invokeDefault(proxy, method, args)`. For abstract methods that must be forwarded to the real implementation, use `method.invoke(target, args)`.

### Why Unwrap InvocationTargetException?

`Method.invoke()` wraps exceptions thrown by the target method inside an `InvocationTargetException`. The handler must rethrow `getCause()` to preserve the original exception.

Without unwrapping this wrapper, callers may see a reflection exception instead of the exception declared by the API. The proxy runtime also has its own rule: checked exceptions not declared in the interface signature may be wrapped into `UndeclaredThrowableException`.

### Why Handle Object Methods Separately?

Calls to `equals()`, `hashCode()`, and `toString()` on the proxy are also routed to the handler. The lab chooses identity semantics:

- A proxy only equals itself.
- Hash code is based on the proxy's identity.
- `toString()` describes the proxy and target type, avoiding calling `target.toString()` to prevent unintended logging or recursive calls.

This is a clear policy for the proxy. If an application requires domain-object equality or wants to delegate Object methods to the target, design and test that contract separately.

## 5. Creating the Proxy and Running a Demo

Create `ProxyDemo.java`:

~~~java
package example.proxy;

import java.lang.reflect.Proxy;

public final class ProxyDemo {
    public static void main(String[] args) {
        AccountService target = new AccountServiceImpl();

        AccountService proxy = (AccountService) Proxy.newProxyInstance(
                AccountService.class.getClassLoader(),
                new Class<?>[] { AccountService.class },
                new LoggingInvocationHandler(target));

        System.out.println(proxy.ownerName(42));
        System.out.println(proxy.label(42));
        System.out.println(proxy.serviceName());
        System.out.println(proxy);
        System.out.println(proxy.equals(proxy));
        System.out.println(proxy.equals(target));
    }
}
~~~

Business output:

~~~text
Customer-42
Account#42 owner=Customer-42
AccountService
LoggingProxy[example.proxy.AccountServiceImpl]
true
false
~~~

Detailed logging depends on the logger configuration. When DEBUG level is enabled, calling `label(42)` produces one log entry for `label()` and a nested log entry for `ownerName()`.

## 6. Understanding the Call Flow of a Default Method

When calling:

~~~java
proxy.label(42);
~~~

the execution flow is:

~~~text
Caller
  |
  v
Proxy.label(42)
  |
  v
LoggingInvocationHandler.invoke(label)
  |
  v
InvocationHandler.invokeDefault(proxy, label, args)
  |
  v
AccountService.default label()
  |
  | this.ownerName(42)
  v
Proxy.ownerName(42)
  |
  v
LoggingInvocationHandler.invoke(ownerName)
  |
  v
method.invoke(target, args)
  |
  v
AccountServiceImpl.ownerName(42)
~~~

The default method runs with the proxy as its receiver. Consequently, another interface call from inside the default method still goes through the proxy and is handled by the handler.

This is an important contrast to calling `method.invoke(target, args)` even for default methods. In that case, the default method runs with the target as its receiver; the internal `this.ownerName()` call goes straight to the target and bypasses the proxy.

## 7. Testing Behavior with JUnit Jupiter

Create `LoggingInvocationHandlerTest.java` in the test source set:

~~~java
package example.proxy;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.lang.reflect.Proxy;
import org.junit.jupiter.api.Test;

class LoggingInvocationHandlerTest {

    private AccountService createProxy(AccountService target) {
        return (AccountService) Proxy.newProxyInstance(
                AccountService.class.getClassLoader(),
                new Class<?>[] { AccountService.class },
                new LoggingInvocationHandler(target));
    }

    @Test
    void delegatesAbstractMethodToTarget() {
        AccountService proxy = createProxy(new AccountServiceImpl());

        assertEquals("Customer-42", proxy.ownerName(42));
    }

    @Test
    void invokesDefaultMethodOnProxy() {
        AccountService proxy = createProxy(new AccountServiceImpl());

        assertEquals(
                "Account#42 owner=Customer-42",
                proxy.label(42));
        assertEquals("AccountService", proxy.serviceName());
    }

    @Test
    void objectMethodsUseIdentitySemantics() {
        AccountService proxy = createProxy(new AccountServiceImpl());
        AccountService anotherProxy =
                createProxy(new AccountServiceImpl());

        assertTrue(proxy.equals(proxy));
        assertFalse(proxy.equals(anotherProxy));
        assertEquals(System.identityHashCode(proxy), proxy.hashCode());
        assertTrue(proxy.toString().startsWith("LoggingProxy["));
    }
}
~~~

The tests above verify the results of the abstract method, default methods, and Object methods. To verify conclusively that nested calls are received by the handler, you can add a test handler that records method names:

~~~java
@Test
void defaultMethodCallsBackThroughTheProxy() {
    AccountService target = new AccountServiceImpl();
    java.util.List<String> calls = new java.util.ArrayList<>();

    AccountService proxy = (AccountService) Proxy.newProxyInstance(
            AccountService.class.getClassLoader(),
            new Class<?>[] { AccountService.class },
            (currentProxy, method, args) -> {
                calls.add(method.getName());

                if (method.getDeclaringClass() == Object.class) {
                    return switch (method.getName()) {
                        case "equals" -> currentProxy == args[0];
                        case "hashCode" ->
                                System.identityHashCode(currentProxy);
                        case "toString" -> "TestProxy";
                        default -> throw new UnsupportedOperationException();
                    };
                }

                Object[] actualArgs =
                        args == null ? new Object[0] : args;
                if (method.isDefault()) {
                    return java.lang.reflect.InvocationHandler.invokeDefault(
                            currentProxy, method, actualArgs);
                }
                try {
                    return method.invoke(target, actualArgs);
                } catch (java.lang.reflect.InvocationTargetException e) {
                    throw e.getCause();
                }
            });

    assertEquals(
            "Account#7 owner=Customer-7",
            proxy.label(7));
    assertEquals(
            java.util.List.of("label", "ownerName"),
            calls);
}
~~~

The additional test uses a small handler to record invocation order. It proves that when the default method calls `ownerName()` on `this`, the proxy still receives the second call.

## 8. Extension Exercises

After completing the core lab, try these requirements:

### Exercise A: Per-Method Timing Metrics

Instead of only logging the duration of each invocation, record the total call count and total duration per method name. Use thread-safe structures if multiple threads call the proxy concurrently.

Requirements:

- Do not alter return values.
- Do not retain references to arguments or results after the invocation finishes.
- Allow exporting per-method statistics when requested by the application.

### Exercise B: Handling Inherited Default Methods

Create a parent interface:

~~~java
public interface NamedService {
    default String category() {
        return "general";
    }
}
~~~

Have `AccountService` extend `NamedService`. Verify that `category()` is still recognized by the handler as a default method and can be invoked using `InvocationHandler.invokeDefault()`.

The `Method` object may be declared on a superinterface. The interface declaring the method must be a valid superinterface of the proxy class.

### Exercise C: Multiple Interfaces with Same-Signature Default Methods

Create two interfaces that both declare a default method with the same name and parameter types. When the proxy implements both, determine which `Method` object is passed to the handler and write an explicit policy for selecting the default method.

Do not rely on the caller's interface reference type to assume the handler always receives the `Method` from that interface. For methods with matching signatures across multiple proxy interfaces, Proxy rules may supply the `Method` from the interface appearing first in the interface array.

### Exercise D: Testing Exceptions

Have the target throw a checked exception declared on the interface. Verify the caller receives the original exception. Then try throwing an undeclared checked exception and observe the proxy's `UndeclaredThrowableException` rule.

### Exercise E: Policy for Overridden Default Methods

In the basic lab, the handler prefers the interface's default method body whenever `method.isDefault()` is true. If the target class overrides the default method and the application needs to preserve that override, adjust dispatch to call the target in that case.

Write tests for both cases:

- Target does not override: the interface's default method executes.
- Target overrides: the proxy executes the target's implementation per the chosen policy.

Do not change the policy implicitly; document the proxy's contract clearly.

## 9. Common Errors

| Error | Consequence | Fix |
|---|---|---|
| Not handling methods where `isDefault()` is true | Default method does not run as expected | Call `InvocationHandler.invokeDefault()` |
| Calling `method.invoke(proxy, args)` | Handler may recurse infinitely | Invoke default methods with `invokeDefault()` |
| Invoking default method on the target | Internal calls may bypass the proxy | Invoke default methods on the proxy when nested calls must be intercepted |
| Not unwrapping `InvocationTargetException` | Callers receive reflection wrapper instead of original exception | Rethrow `getCause()` |
| Logging all arguments | May leak tokens, passwords, or personal data | Log only method, correlation ID, and sanitized data |
| Ignoring Object methods | `equals`, `hashCode`, `toString` may behave unexpectedly | Define and test an explicit policy |
| Assuming proxy intercepts all calls inside target | Self-invocations on target do not go through proxy | Only calls passing through the proxy are intercepted |
| Assuming proxy preserves target overrides while always calling default | Overridden implementation may be skipped | Choose policy explicitly: default body or delegate to target |
| Not checking interfaces/class loader | Proxy creation fails due to invisible or invalid interfaces | Use a class loader that sees all interfaces |

## 10. Limitations of JDK Dynamic Proxies

JDK dynamic proxies only create proxies for interfaces. They do not dynamically subclass concrete classes to intercept every method.

Key points to remember:

- The proxy class is dynamically generated and implements the supplied interfaces.
- Interfaces must be visible from the chosen class loader and satisfy Proxy API constraints.
- Method calls through the proxy are routed to the handler; direct calls on the target are not intercepted.
- Sealed interfaces cannot be arbitrarily implemented by dynamically generated proxy classes; check Proxy API restrictions if the design uses sealed types.
- Methods with matching signatures across multiple interfaces follow specific `Method` selection rules; do not rely on the caller's interface reference type.
- Reflection and invocation handlers add overhead. For very hot call paths, benchmark before adopting broadly.

If you need to intercept methods on a class that does not implement an interface, consider other solutions such as decorators, instrumentation, or an appropriate framework proxy. Do not treat JDK dynamic proxies as a replacement for all forms of AOP.

## 11. Safe and Low-Noise Logging

Logging proxies often run on business execution paths. Therefore:

- Do not log all arguments by default.
- Do not record passwords, access tokens, session IDs, payment details, or personal data.
- Use method signatures, durations, and controlled correlation IDs.
- Choose appropriate log levels; DEBUG typically suits invocation details, WARNING/ERROR suits failures.
- Use `System.nanoTime()` to measure duration; do not use `System.currentTimeMillis()` as an elapsed-time clock.
- Avoid heavy synchronous I/O inside the handler when latency matters.
- If using asynchronous logging, ensure a bounded queue and an explicit backpressure/drop policy.

The example in this lesson logs only the method signature and duration, not parameter values.

## 12. Practice Completion Workflow

1. Create an interface with one abstract method and at least one default method.
2. Create a real implementation for the abstract method.
3. Create `LoggingInvocationHandler` wrapping the target.
4. Handle Object methods explicitly.
5. Use `InvocationHandler.invokeDefault()` for default methods.
6. Delegate abstract methods via reflection and unwrap `InvocationTargetException`.
7. Create the proxy using `Proxy.newProxyInstance()`.
8. Run the demo to observe outputs and nested logs.
9. Run JUnit tests for abstract methods, default methods, and Object methods.
10. Experiment with inherited default methods, exceptions, and interfaces with matching method signatures.
11. Benchmark if the proxy is used on a hot path.

## 13. Review Checklist

- [ ] The proxy implements only the necessary interfaces.
- [ ] The handler distinguishes default methods from abstract methods.
- [ ] Default methods are invoked via `InvocationHandler.invokeDefault()`.
- [ ] `method.invoke(proxy, args)` is not called for default methods.
- [ ] Calls from a default method to another method are understood and tested.
- [ ] Abstract methods are delegated to the target.
- [ ] `InvocationTargetException` is unwrapped to preserve the original exception.
- [ ] `equals()`, `hashCode()`, and `toString()` have explicit semantics.
- [ ] Logging does not expose sensitive data.
- [ ] Duration uses `System.nanoTime()`.
- [ ] Tests cover inherited default methods and exceptions.
- [ ] The policy when a target overrides a default method is documented.
- [ ] Verified that the class loader and interfaces are valid for the Proxy API.

## 14. Key Takeaways

- Every interface call through a JDK dynamic proxy goes through `InvocationHandler`.
- Default methods also go through the handler; they do not run automatically unless the handler dispatches to the default body.
- `InvocationHandler.invokeDefault()` has been available since Java 16 and is the official API for invoking default methods on a proxy.
- A default method invoked on the proxy can call another method and trigger another invocation through the handler.
- Use `Method.invoke(target, args)` for abstract methods that must delegate to the target.
- Unwrap `InvocationTargetException` to preserve the target's original exception.
- Handle `equals()`, `hashCode()`, and `toString()` as part of the proxy contract.
- Proxies only intercept calls made through the proxy; self-invocations on the target are not intercepted.
- Avoid logging sensitive data and measure overhead before using proxies on hot paths.
- Choose an explicit default-method policy when the target class also overrides the method.

This practice combines dynamic proxies, logging, and default methods to illustrate an important Java 16 capability: handlers can invoke a default method's body through an official API while keeping the proxy as the receiver. Consequently, nested calls inside default methods continue passing through the handler and can be observed without modifying business interfaces or classes.

## References

- [InvocationHandler — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/InvocationHandler.html) — `invoke()` and `invokeDefault()` contracts.
- [Proxy — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Proxy.html) — creating dynamic proxies and invocation routing rules.
- [InvocationHandler — Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/lang/reflect/InvocationHandler.html) — the `invokeDefault()` API introduced in Java 16.
