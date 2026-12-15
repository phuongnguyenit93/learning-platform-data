# Testing proxies with default methods and abstract methods

When testing a Java dynamic proxy, verify both handling branches in `InvocationHandler`: default methods executed via `InvocationHandler.invokeDefault`, and abstract methods handled by the handler or delegated to a real implementation. A good test should observe public results, call order, and exceptions; do not depend on JDK-generated proxy class names or internal bytecode details.

`Proxy`, `InvocationHandler`, and `InvocationHandler.invokeDefault` are current Java APIs. `invokeDefault` has been available since Java 16. The examples in this guide use JUnit Jupiter (JUnit 5) to demonstrate automated testing on JDK 16 and later.

## 1. Identifying the behaviors to test

Suppose an interface has an abstract method providing a base value, along with several default methods using that value to compute results:

```java
public interface PricingService {
    int basePrice();

    default int tax() {
        return 10;
    }

    default int totalPrice() {
        return basePrice() + tax();
    }

    default int discountedTotal(int percent) {
        return totalPrice() * (100 - percent) / 100;
    }

    default int divide(int divisor) {
        return 10 / divisor;
    }
}
```

In the factory below, this interface is nested inside `PricingProxyFactory` so the example can use a dedicated file for the factory; hence the tests reference the type `PricingProxyFactory.PricingService`.

Cases that should be included in the test suite:

- Calling an abstract method directly to confirm the handler returns data.
- Calling a standalone default method to confirm the handler runs the default body.
- Calling a default method that invokes an abstract method to confirm nested calls return to the handler.
- Passing arguments into a default method to confirm arguments are forwarded intact.
- Verifying exceptions thrown inside a default method propagate to the client.
- Verifying `equals`, `hashCode`, and `toString` if the handler defines a custom policy for `Object` methods.

## 2. Creating the proxy used in tests

The factory below creates a proxy for `PricingService`. The handler records the names of invoked business methods, runs default methods via `invokeDefault`, and handles the abstract `basePrice()` method itself.

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.util.List;

public class PricingProxyFactory {
    public interface PricingService {
        int basePrice();

        default int tax() {
            return 10;
        }

        default int totalPrice() {
            return basePrice() + tax();
        }

        default int discountedTotal(int percent) {
            return totalPrice() * (100 - percent) / 100;
        }

        default int divide(int divisor) {
            return 10 / divisor;
        }
    }

    public static PricingService create(
            int basePrice, List<String> calls) {
        InvocationHandler handler = (proxy, method, args) -> {
            if (method.getDeclaringClass() == Object.class) {
                return switch (method.getName()) {
                    case "toString" -> "PricingService proxy";
                    case "hashCode" -> System.identityHashCode(proxy);
                    case "equals" -> proxy == args[0];
                    default -> throw new UnsupportedOperationException(
                            method.toString());
                };
            }

            calls.add(method.getName());

            if (method.isDefault()) {
                Object[] actualArgs = args == null
                        ? new Object[0]
                        : args;
                return InvocationHandler.invokeDefault(
                        proxy, method, actualArgs);
            }

            if (method.getName().equals("basePrice")
                    && method.getParameterCount() == 0) {
                return basePrice;
            }

            throw new UnsupportedOperationException(method.toString());
        };

        return (PricingService) Proxy.newProxyInstance(
                PricingService.class.getClassLoader(),
                new Class<?>[]{PricingService.class},
                handler);
    }
}
```

This factory uses the `calls` list passed from the test to observe the execution flow. In a real application, the handler might log or enforce another policy; the recording list here serves only for testing.

## 3. Testing abstract methods

An abstract method has no body for `invokeDefault` to execute. The handler must compute the result itself or invoke a target implementation. With the factory above, `basePrice()` returns the value passed when creating the proxy.

Place the test method in the `PricingProxyTest` class. The test methods in the following sections are also added to this same class.

```java
class PricingProxyTest {
    @Test
    void abstractMethodIsHandledByInvocationHandler() {
        List<String> calls = new ArrayList<>();
        PricingProxyFactory.PricingService service =
                PricingProxyFactory.create(100, calls);

        assertEquals(100, service.basePrice());
        assertEquals(List.of("basePrice"), calls);
    }
}
```

The test verifies two things: the return value is `100`, and the handler received the `basePrice` call. Checking the call list helps catch cases where the handler accidentally skips or misroutes a method.

## 4. Testing a default method that calls an abstract method

`totalPrice()` is a default method. Its body calls `basePrice()` and `tax()` on `this`. When the default method executes on the proxy via `InvocationHandler.invokeDefault`, those two inner calls continue through the proxy and route back to the handler.

```java
@Test
void defaultMethodCanCallAbstractMethodThroughProxy() {
    List<String> calls = new ArrayList<>();
    PricingProxyFactory.PricingService service =
            PricingProxyFactory.create(100, calls);

    assertEquals(110, service.totalPrice());
    assertEquals(
            List.of("totalPrice", "basePrice", "tax"),
            calls);
}
```

The expected order is `totalPrice`, `basePrice`, `tax`. This test confirms that the default method runs, the abstract method is handled by the handler, and the `tax()` default method is dispatched to the handler again and executes its default body.

## 5. Testing default methods with arguments

Proxy method arguments are passed to the handler as `Object[]`. For primitive parameters like `int`, values are boxed as `Integer`. When the handler forwards the array intact to `invokeDefault`, the JDK performs the appropriate conversion to execute the method.

```java
@Test
void defaultMethodReceivesItsArguments() {
    List<String> calls = new ArrayList<>();
    PricingProxyFactory.PricingService service =
            PricingProxyFactory.create(100, calls);

    assertEquals(88, service.discountedTotal(20));
    assertEquals(
            List.of("discountedTotal", "totalPrice", "basePrice", "tax"),
            calls);
}
```

With a base price of `100`, tax of `10`, and a `20%` discount, the result is `88`. The call list confirms that `discountedTotal(20)` takes the expected path through `totalPrice`, `basePrice`, and `tax`.

## 6. Testing exceptions from default methods

`invokeDefault` invokes the default method body directly. If the body throws an unchecked exception, the handler can let the exception propagate to the client. For example, `divide(0)` throws `ArithmeticException`:

```java
@Test
void exceptionFromDefaultMethodReachesCaller() {
    List<String> calls = new ArrayList<>();
    PricingProxyFactory.PricingService service =
            PricingProxyFactory.create(100, calls);

    assertThrows(ArithmeticException.class, () -> service.divide(0));
    assertEquals(List.of("divide"), calls);
}
```

There is no `InvocationTargetException` here because the handler calls the default method using `InvocationHandler.invokeDefault`, not `Method.invoke`. If a handler delegates to a target using `Method.invoke(target, args)`, exceptions thrown by the target are wrapped in `InvocationTargetException`; in that case, the handler typically calls `getCause()` to propagate the original error.

## 7. Testing Object methods and proxy detection

The `equals`, `hashCode`, and `toString` methods can also be dispatched to the handler. If the handler defines a custom policy for them, test that policy to prevent issues when frameworks or libraries invoke these methods.

```java
@Test
void proxyAndObjectMethodsFollowTheConfiguredPolicy() {
    PricingProxyFactory.PricingService service =
            PricingProxyFactory.create(100, new ArrayList<>());

    assertTrue(Proxy.isProxyClass(service.getClass()));
    assertNotNull(Proxy.getInvocationHandler(service));
    assertEquals("PricingService proxy", service.toString());
    assertEquals(System.identityHashCode(service), service.hashCode());
    assertTrue(service.equals(service));
}
```

In this test, `Proxy.isProxyClass` verifies that the runtime class is a JDK-generated proxy class, and `Proxy.getInvocationHandler` verifies that the proxy has a handler. Do not assert on the generated class name, because internal names and implementation details are not part of a stable API contract.

If you need to verify the exact handler attached to the proxy, you can retrieve `Proxy.getInvocationHandler(service)` and compare it against the handler created by the factory. In a real test design, you could return a structure holding both the proxy and the handler for clearer verification.

## 8. Organizing the JUnit Jupiter test suite

The test methods above can be placed in a single `PricingProxyTest` test class. Common static and regular imports include:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
```

Place these imports at the top of `PricingProxyTest.java`. The test snippets in sections 4 through 7 are additional member methods in the class created in section 3; when assembling them, keep a single closing `}` for the class at the end of the file.

Each test creates its own proxy and recording list so state is not shared across tests. JUnit Jupiter manages the execution of `@Test` methods; when running tests in parallel, avoid sharing a mutable list or a proxy whose handler holds unsafe shared state across tests.

When a project already uses JUnit Jupiter, keep the test dependency in the test scope of your build tool. There is no need to add a mocking library just to test basic JDK dynamic proxy behavior; a small handler clearly demonstrates the call flow and expected results.

## 9. What to test and what to avoid

| Should test | Avoid depending on |
|---|---|
| Return values from default and abstract methods | JDK-generated proxy class names |
| Call order through the handler when it is part of the contract | Bytecode or internal method names of the proxy class |
| Accurate argument forwarding and propagation of expected exception types | How the JDK generates or caches proxy classes in memory |
| Application-defined `equals`, `hashCode`, and `toString` policies | Internal call ordering not guaranteed by the API |
| Behavior with zero-argument methods and primitives | Assuming `args` is always a non-`null` array |

Do not write tests that intentionally call `Method.invoke(proxy, args)` until stack overflow to prove the recursion bug. Such tests are flaky, waste resources, and can crash the test runner. Instead, verify directly that the handler uses `InvocationHandler.invokeDefault` for default methods and does not reflectively invoke the same call back onto the proxy.

## 10. Running tests and evaluating results

When running the test suite, ensure JUnit Jupiter is on the test classpath and the application is compiled with JDK 16 or later because the examples use `InvocationHandler.invokeDefault`. For Maven or Gradle projects, run the project's standard test task to get the pass/fail report.

When a test fails, check in order:

1. Does `method.isDefault()` accurately identify the invoked method?
2. Does the handler pass the right `proxy`, `method`, and `args` to `invokeDefault`?
3. Does the abstract-method branch return a data type compatible with the signature?
4. Does the default method invoke additional methods via `this` and produce the expected nested handler calls?
5. Is the exception thrown directly from the default method or wrapped when delegating with `Method.invoke`?

A high-quality proxy test suite verifies the behavior observable through the interface, the path through the handler, and the exception contract. Focusing on those aspects ensures tests remain valid even when the JDK changes internal proxy class implementation details in future versions.
