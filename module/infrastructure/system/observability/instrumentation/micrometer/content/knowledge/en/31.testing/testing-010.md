# Testing Aspects Through Proxied Objects and Skipped Call Cases

Annotations such as `@Timed` and `@Observed` add instrumentation without writing timing code or creating Observations inside every method. However, annotations only take effect when calls pass through the configured aspect. In Spring AOP, this usually means callers must invoke the Spring-created proxy bean rather than invoking the target object directly.

Therefore, an aspect test must verify both sides: when invoked through the proxy, the Timer or Observation is created properly; when a call is bypassed, you must distinguish whether it was due to a skip policy, an `ObservationPredicate`, or a call path that bypassed the proxy. These three cases look identical on a dashboard—no metric appears—but their causes and fixes differ.

## 1. How Do Aspects and Proxies Participate in Calls?

With Spring AOP proxies, the typical call flow is:

~~~mermaid
sequenceDiagram
    participant Test as Test or caller
    participant Proxy as Spring AOP proxy
    participant Aspect as Micrometer aspect
    participant Target as Service target
    participant Registry as Meter/Observation registry
    Test->>Proxy: call annotated method
    Proxy->>Aspect: apply matching advice
    Aspect->>Target: execute method
    Target-->>Aspect: return result or throw error
    Aspect->>Registry: record Timer/Observation
    Aspect-->>Proxy: return result or throw error
    Proxy-->>Test: result
~~~

With Spring AOP proxies, the aspect only gets a chance to run when the call passes through the proxy. If a test calls `new CheckoutService().confirm()`, no proxy sits between caller and target. If a method inside the target calls `this.confirm()`, the internal call also goes straight to the target and bypasses the proxy. If the application uses AspectJ compile-time or load-time weaving, advice is applied at the bytecode level and proxy self-invocation rules no longer apply in the same way.

Micrometer provides common aspects:

| Annotation | Aspect | Observed result |
| --- | --- | --- |
| `@Timed` | `TimedAspect` | Records a Timer for method execution duration. |
| `@Observed` | `ObservedAspect` | Creates an Observation; handlers can turn it into metrics, traces, or other behavior. |
| `@Counted` | `CountedAspect` | Records a Counter for how many times the method is invoked. |

This article uses `@Timed` and `@Observed` as examples. The proxy principles and call-path checks also apply to other aspect annotations.

## 2. Setting Up Testing Dependencies

With Maven, required dependencies typically include Micrometer core, Observation, Spring AOP, AspectJ Weaver, and the Observation test library:

~~~xml
<dependencies>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-core</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-observation</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework</groupId>
        <artifactId>spring-aop</artifactId>
    </dependency>
    <dependency>
        <groupId>org.aspectj</groupId>
        <artifactId>aspectjweaver</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-observation-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.assertj</groupId>
        <artifactId>assertj-core</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Let Spring Boot or the Micrometer BOM manage compatible versions instead of declaring separate scattered versions. If the project already uses `spring-boot-starter-aop` or the corresponding Spring Boot AspectJ starter, AOP dependencies may already be pulled in.

With Gradle, after configuring the BOM:

~~~kotlin
dependencies {
    implementation("io.micrometer:micrometer-core")
    implementation("io.micrometer:micrometer-observation")
    implementation("org.springframework:spring-aop")
    implementation("org.aspectj:aspectjweaver")

    testImplementation("io.micrometer:micrometer-observation-test")
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.assertj:assertj-core")
}
~~~

Not every test needs a Spring Boot context. `AspectJProxyFactory` can construct a proxy directly to test an aspect in a small test; Spring context tests are used when verifying auto-configuration or application bean wiring.

If using the `@SpringBootTest` integration test section below, add `spring-boot-starter-test` in test scope to get Spring Test, JUnit, and AssertJ aligned with the Spring Boot version.

## 3. Testing `@Timed` with `AspectJProxyFactory`

`TimedAspect` is in `micrometer-core`. When using Spring AOP, register the aspect with `MeterRegistry` and invoke the method via the proxy.

Sample service:

~~~java
import io.micrometer.core.annotation.Timed;

public class CheckoutService {

    @Timed(value = "checkout.confirm")
    public String confirm() {
        return "confirmed";
    }
}
~~~

Test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.aop.TimedAspect;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.aop.aspectj.annotation.AspectJProxyFactory;

class TimedAspectTest {

    @Test
    void recordsTimerWhenCallingTheProxiedService() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        AspectJProxyFactory proxyFactory =
                new AspectJProxyFactory(new CheckoutService());
        proxyFactory.addAspect(new TimedAspect(registry));

        CheckoutService service = proxyFactory.getProxy();

        assertThat(service.confirm()).isEqualTo("confirmed");

        Timer timer = registry.find("checkout.confirm").timer();
        assertThat(timer).isNotNull();
        assertThat(timer.count()).isEqualTo(1);
    }
}
~~~

The crucial point in the test is using the `service` variable returned by `proxyFactory.getProxy()`. If the test calls the target object passed into `AspectJProxyFactory`, the aspect will not be triggered.

`SimpleMeterRegistry` is well suited for unit tests because it needs no Prometheus or external backend connection. The test only verifies the meter was registered and count increased properly.

## 4. Verifying Method Execution Even When the Aspect Does Not Create a Timer

Do not check only the meter. An aspect may be configured to skip creating a Timer while still needing to invoke the underlying method. Use `AtomicInteger` or a mock to verify business logic still executes.

~~~java
import io.micrometer.core.annotation.Timed;
import java.util.concurrent.atomic.AtomicInteger;

public class HealthService {

    private final AtomicInteger calls = new AtomicInteger();

    @Timed(value = "health.check")
    public void check() {
        calls.incrementAndGet();
    }

    public int callCount() {
        return calls.get();
    }
}
~~~

When testing, call through the proxy and verify both invocation count and the Timer. This distinguishes "the aspect skipped recording the metric" from "the method never executed."

## 5. Testing the `TimedAspect` Skip Predicate

`TimedAspect` has a constructor accepting `Predicate<ProceedingJoinPoint>`. When the predicate returns `true`, the aspect skips creating a Timer and proceeds to call the target method via `proceed()`.

Example skipping a health check method because another system already measures it:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.aop.TimedAspect;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.aop.aspectj.annotation.AspectJProxyFactory;

class TimedAspectSkipTest {

    public static class HealthService {
        private final AtomicInteger calls = new AtomicInteger();

        @io.micrometer.core.annotation.Timed("health.check")
        public void check() {
            calls.incrementAndGet();
        }

        int calls() {
            return calls.get();
        }
    }

    @Test
    void skipPredicateSkipsTimerButStillExecutesMethod() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        HealthService target = new HealthService();

        TimedAspect aspect = new TimedAspect(
                registry,
                joinPoint -> joinPoint.getSignature()
                        .getName()
                        .equals("check"));

        AspectJProxyFactory proxyFactory = new AspectJProxyFactory(target);
        proxyFactory.addAspect(aspect);
        HealthService service = proxyFactory.getProxy();

        service.check();

        assertThat(target.calls()).isEqualTo(1);
        assertThat(registry.find("health.check").timer()).isNull();
    }
}
~~~

The predicate in the example checks method name for readability. In real applications, it can inspect target class, annotations, or signature to decide whether to skip. Do not put dynamic per-request values into skip conditions if doing so makes instrumentation behavior unpredictable.

The skip predicate only controls `TimedAspect`. It does not block calls, skip transactions, or alter business results.

## 6. Testing `@Observed` Through a Proxy

For `@Observed`, use `ObservedAspect` and `TestObservationRegistry`. The test registry lets you assert name, contextual name, key-values, errors, and start/stop states.

`@Observed` can be placed on a method or class. When placed on a class, matching methods in the class are observed; check Observation counts if the class also has method-level instrumentation or is auto-instrumented by the framework.

Service:

~~~java
import io.micrometer.observation.annotation.Observed;

public class ObservedCheckoutService {

    @Observed(
            name = "checkout.confirm",
            contextualName = "checkout#confirm")
    public String confirm() {
        return "confirmed";
    }
}
~~~

Test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.observation.aop.ObservedAspect;
import io.micrometer.observation.tck.TestObservationRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.aop.aspectj.annotation.AspectJProxyFactory;

class ObservedAspectTest {

    @Test
    void createsObservationForProxiedMethodCall() {
        TestObservationRegistry registry = TestObservationRegistry.create();

        AspectJProxyFactory proxyFactory =
                new AspectJProxyFactory(new ObservedCheckoutService());
        proxyFactory.addAspect(new ObservedAspect(registry));

        ObservedCheckoutService service = proxyFactory.getProxy();

        assertThat(service.confirm()).isEqualTo("confirmed");

        assertThat(registry)
                .doesNotHaveAnyRemainingCurrentObservation()
                .hasSingleObservationThat()
                .hasBeenStarted()
                .hasBeenStopped()
                .hasNameEqualTo("checkout.confirm")
                .hasContextualNameEqualTo("checkout#confirm")
                .doesNotHaveError();
    }
}
~~~

`TestObservationRegistry` belongs to artifact `micrometer-observation-test`. It automatically registers `ObservationValidator`, helping catch invalid lifecycles such as stopping before starting or calling stop multiple times.

Unlike `SimpleMeterRegistry`, `TestObservationRegistry` checks Observations at the lifecycle and context level. If you want to verify that an actual Timer was created, you can register `DefaultMeterObservationHandler` with a `SimpleMeterRegistry` in a separate test.

## 7. Testing Cases Where `ObservationPredicate` Rejects an Observation

`ObservedAspect` creates Observations via `ObservationRegistry`. The registry can register an `ObservationPredicate` to turn an Observation into a no-op based on name or context.

When the predicate rejects an Observation, the method still executes; handlers do not receive the lifecycle of the dropped Observation.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.observation.aop.ObservedAspect;
import io.micrometer.observation.annotation.Observed;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.aop.aspectj.annotation.AspectJProxyFactory;

class ObservedAspectPredicateTest {

    public static class InternalService {
        private final AtomicInteger calls = new AtomicInteger();

        @Observed(name = "internal.refresh")
        public void refresh() {
            calls.incrementAndGet();
        }
    }

    @Test
    void rejectedObservationIsNoopButMethodStillRuns() {
        ObservationRegistry registry = ObservationRegistry.create();
        AtomicInteger starts = new AtomicInteger();

        registry.observationConfig()
                .observationPredicate((name, context) ->
                        !name.equals("internal.refresh"))
                .observationHandler(new ObservationHandler<Observation.Context>() {
                    @Override
                    public boolean supportsContext(Observation.Context context) {
                        return true;
                    }

                    @Override
                    public void onStart(Observation.Context context) {
                        starts.incrementAndGet();
                    }
                });

        InternalService target = new InternalService();
        AspectJProxyFactory proxyFactory = new AspectJProxyFactory(target);
        proxyFactory.addAspect(new ObservedAspect(registry));
        InternalService service = proxyFactory.getProxy();

        service.refresh();

        assertThat(target.calls.get()).isEqualTo(1);
        assertThat(starts).hasValue(0);
    }
}
~~~

This is an intentional bypass at the Observation layer. Unlike `TimedAspect`'s skip predicate, `ObservationPredicate` decides whether the Observation becomes a no-op; it is not a direct filter inside `ObservedAspect`.

## 8. Distinguishing Three Cases Where No Metric Appears

When a test sees no Timer or Observation, first determine whether the call passed through the aspect:

| Case | Is aspect called? | Does business method run? | Observed result |
| --- | --- | --- | --- |
| Call via proxy, not skipped | Yes | Yes | Timer/Observation is created. |
| `TimedAspect` skip predicate returns true | Yes | Yes | No Timer created from that aspect. |
| `ObservationPredicate` returns false | Aspect requests Observation | Yes | Observation becomes no-op; handlers receive no lifecycle. |
| Direct call on target via `new` | No | Yes | No Timer/Observation from aspect. |
| Self-invocation via `this` | No for internal call | Yes | Internal call is not measured by aspect. |
| Method cannot be proxied/advised | No | Yes if validly invoked | No instrumentation from that proxy. |

Do not use a skip predicate to mask a proxy bug. If a method never goes through the proxy, the predicate is not even invoked.

## 9. Testing Self-Invocation

Example of a public method calling an annotated method on the same object:

~~~java
import io.micrometer.core.annotation.Timed;

public class BillingService {

    public void process() {
        calculateFee();
    }

    @Timed("billing.calculate.fee")
    public int calculateFee() {
        return 100;
    }
}
~~~

Test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.aop.TimedAspect;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.aop.aspectj.annotation.AspectJProxyFactory;

class SelfInvocationTest {

    @Test
    void internalThisCallDoesNotPassThroughProxy() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        AspectJProxyFactory factory =
                new AspectJProxyFactory(new BillingService());
        factory.addAspect(new TimedAspect(registry));

        BillingService service = factory.getProxy();

        service.process();
        assertThat(registry.find("billing.calculate.fee").timer()).isNull();

        service.calculateFee();
        assertThat(registry.find("billing.calculate.fee").timer().count())
                .isEqualTo(1);
    }
}
~~~

The call `service.process()` goes through the proxy, but `process()` is not annotated with `@Timed`. When the target calls `calculateFee()` via `this`, that call does not re-enter the proxy. Only the direct call `service.calculateFee()` from the test passes through the proxy and creates the Timer.

Usually the cleanest fix is moving the instrumented operation to a separate bean and injecting that bean. Self-injection can also invoke the proxy, though it couples the class to proxy mechanics. `AopContext.currentProxy()` is a last resort because it ties business code directly to Spring AOP.

## 10. Testing an Unproxied Target

A small test helps identify a common mistake:

~~~java
@Test
void directTargetCallDoesNotCreateTimer() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    CheckoutService target = new CheckoutService();
    AspectJProxyFactory factory = new AspectJProxyFactory(target);
    factory.addAspect(new TimedAspect(registry));
    CheckoutService proxy = factory.getProxy();

    // Calling the target bypasses the aspect.
    target.confirm();
    assertThat(registry.find("checkout.confirm").timer()).isNull();

    // Calling the proxy invokes the aspect.
    proxy.confirm();
    assertThat(registry.find("checkout.confirm").timer().count()).isEqualTo(1);
}
~~~

In this test, `registry` has been wired to the aspect via the proxy factory, yet calling `target.confirm()` hits the target directly and bypasses the proxy. Only `proxy.confirm()` triggers the aspect. Comparing the two calls verifies that annotations do not magically create meters without a proxy or weaving mechanism.

Do not instantiate annotated Spring beans with `new` in integration tests when the goal is to test auto-proxying. Retrieve the bean from `ApplicationContext`.

## 11. Methods and Classes Not Proxied as Expected

Spring AOP uses JDK dynamic proxies or CGLIB:

| Proxy type | Characteristic | Limitations to test |
| --- | --- | --- |
| JDK dynamic proxy | Proxies interfaces implemented by the target. | Callers must use the interface; methods not on the interface cannot be invoked through a JDK proxy. |
| CGLIB class proxy | Creates a subclass of the target class. | Cannot proxy `final` classes; cannot advise `final` or `private` methods because they cannot be overridden. |

To minimize differences between tests and production, prefer public methods on Spring beans, and verify proxy type in context tests if proxy configuration is part of requirements.

For example, do not expect `private` or `final` methods to be advised by a CGLIB proxy:

~~~java
public class OrderService {

    @Timed("orders.public")
    public void confirm() {
        // A public method can be advised through the proxy.
    }

    @Timed("orders.private")
    private void validateInternally() {
        // A proxy cannot override this private method.
    }

    @Timed("orders.final")
    public final void finalizeOrder() {
        // A CGLIB subclass cannot override this final method.
    }
}
~~~

If using JDK proxies, test through the interface and methods declared on the interface. If using CGLIB, classes and methods must be subclass-overridable. AspectJ compile-time or load-time weaving has different semantics from Spring proxies and does not share the same self-invocation limitations; do not mix the two mechanisms when analyzing test results.

## 12. Testing That Exceptions Are Still Timed

`TimedAspect` records time whether the method returns normally or throws an exception. Tests should verify the exception still propagates to the caller and the Timer count still increments:

~~~java
import io.micrometer.core.annotation.Timed;

public class FailingService {

    @Timed("checkout.failure")
    public void fail() {
        throw new IllegalStateException("payment unavailable");
    }
}
~~~

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.micrometer.core.aop.TimedAspect;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.aop.aspectj.annotation.AspectJProxyFactory;

class TimedAspectExceptionTest {

    @Test
    void recordsTimerAndPropagatesException() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        AspectJProxyFactory factory =
                new AspectJProxyFactory(new FailingService());
        factory.addAspect(new TimedAspect(registry));

        FailingService service = factory.getProxy();

        assertThatThrownBy(service::fail)
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("payment unavailable");

        assertThat(registry.find("checkout.failure").timer().count())
                .isEqualTo(1);
    }
}
~~~

For `@Observed`, `TestObservationRegistry` can verify the Observation ended with an error. Test technical errors separately from normal business outcomes; a declined or rejected business outcome does not necessarily have to be represented as an exception.

## 13. Testing Asynchronous Methods

Micrometer `TimedAspect` supports `CompletableFuture`: the Timer stops when the future completes, not merely when the method returns the future. Thus, tests must wait for the future to complete before asserting count.

~~~java
import io.micrometer.core.annotation.Timed;
import java.util.concurrent.CompletableFuture;

public class AsyncCheckoutService {

    @Timed("checkout.async")
    public CompletableFuture<String> confirmAsync() {
        return CompletableFuture.supplyAsync(() -> "confirmed");
    }
}
~~~

Test:

~~~java
@Test
void recordsAsyncTimerWhenFutureCompletes() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    AspectJProxyFactory factory =
            new AspectJProxyFactory(new AsyncCheckoutService());
    factory.addAspect(new TimedAspect(registry));
    AsyncCheckoutService service = factory.getProxy();

    assertThat(service.confirmAsync().join()).isEqualTo("confirmed");

    assertThat(registry.find("checkout.async").timer().count())
            .isEqualTo(1);
}
~~~

In applications using `@Async`, Spring's advisor ordering and executor can affect when observation happens. Write integration tests with the real async configuration if the measured duration needs to include background processing wait time. Do not use `Thread.sleep()` to wait; wait on `CompletableFuture`, latches, or explicit completion conditions.

## 14. Testing Aspects Configured by Spring Boot

Tests using `AspectJProxyFactory` verify the aspect in isolation. When you need to verify the real application has annotation scanning enabled, retrieve beans from the Spring context.

In Spring Boot versions supporting observability annotations, enable:

~~~yaml
management:
  observations:
    annotations:
      enabled: true
~~~

And ensure `aspectjweaver` is present on the classpath. AOP starter names may vary across Spring Boot lines; use your project version's dependency management.

An integration test can use `@SpringBootTest` to obtain the bean:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.observation.tck.TestObservationRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.aop.support.AopUtils;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;

@SpringBootTest(properties =
        "management.observations.annotations.enabled=true")
@Import(CheckoutObservationIntegrationTest.ObservationTestConfig.class)
class CheckoutObservationIntegrationTest {

    @TestConfiguration
    static class ObservationTestConfig {

        @Bean
        @Primary
        TestObservationRegistry testObservationRegistry() {
            return TestObservationRegistry.create();
        }
    }

    @Autowired
    CheckoutFacade checkoutFacade;

    @Autowired
    TestObservationRegistry observationRegistry;

    @Test
    void springManagedBeanIsObserved() {
        assertThat(AopUtils.isAopProxy(checkoutFacade)).isTrue();
        checkoutFacade.confirm();

        assertThat(observationRegistry)
                .hasObservationWithNameEqualTo("checkout.confirm")
                .that()
                .hasBeenStarted()
                .hasBeenStopped();
    }
}
~~~

The example assumes `CheckoutFacade` is a Spring bean with an `@Observed` method. The `TestObservationRegistry` bean is marked `@Primary` so annotation components use the test registry. If application configuration manually builds an `ObservationRegistry` or `ObservedAspect`, ensure they receive this same registry. Spring Boot does not create `TestObservationRegistry` in normal applications.

If you only need to check auto-proxying, inject `ApplicationContext`, retrieve the bean from context, and verify it is an AOP proxy via `AopUtils.isAopProxy(bean)`. Then call the bean and inspect the registry.

## 15. Avoiding Double Measurement with Auto-Instrumentation

Spring Boot and its starters may already instrument HTTP servers, Spring MVC controllers, Spring Data repositories, or clients. Adding `@Timed` or `@Observed` to a method already auto-instrumented can create two observations for a single operation.

There are three ways to handle this:

- Remove the manual annotation if auto-instrumentation already answers the required questions.
- Disable auto-instrumentation at the appropriate scope and keep the annotation.
- Use `TimedAspect`'s skip predicate so the aspect does not create a Timer for join points already measured by another component.

Spring Boot also supports `ObservationPredicate` to exclude Observations by name/context. When testing, verify the exact number of observations or Timers; checking only "at least one" can miss double counting.

Do not use a skip predicate to exclude a controller expecting Spring MVC instrumentation to also be turned off. `TimedAspect`'s predicate only controls that aspect; other automatic components have their own policies.

## 16. Testing `TimedAspect` with Controller Skipping

A practical use case is skipping controllers if Spring MVC already records request durations:

~~~java
import io.micrometer.core.aop.TimedAspect;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.context.annotation.Bean;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.RestController;

@Bean
TimedAspect timedAspect(MeterRegistry registry) {
    return new TimedAspect(registry, joinPoint -> {
        Class<?> targetClass = joinPoint.getTarget().getClass();
        return targetClass.isAnnotationPresent(RestController.class)
                || targetClass.isAnnotationPresent(Controller.class);
    });
}
~~~

In a test, create a target annotated with `@RestController` and a `@Timed` method, invoke it via the proxy, and verify:

1. The method still executes.
2. No Timer is created by `TimedAspect`.
3. If the test configures Spring MVC instrumentation, the corresponding HTTP metric is still produced by that component.

This tests instrumentation coordination policy, not just an isolated aspect. Do not use `SimpleMeterRegistry` to conclude MVC auto-instrumentation ran if the test did not initialize the necessary web components.

## 17. `@Timed` Does Not Automatically Support All Meta-Annotations

`TimedAspect` does not support meta-annotations on `@Timed`. If you define a custom annotation and annotate it with `@Timed`, do not assume the aspect will detect the underlying annotation.

~~~java
@Timed("checkout.operation")
public @interface CheckoutTimed {
}
~~~

~~~java
@CheckoutTimed
public void confirm() {
    // Do not assume TimedAspect will intercept this as @Timed.
}
~~~

If you want to use composed annotations, you need a separate aspect or an instrumentation mechanism designed to recognize that annotation. Write tests verifying that the pointcut actually matches before adopting it broadly.

## 18. Checking Proxies and Registries in Tests

When a test sees no meter, check in order:

1. **Right object:** is the called variable actually a proxy?
2. **Right registry:** does the aspect receive the same `MeterRegistry` the test is inspecting?
3. **Right annotation:** is the annotation on a method/class supported by the pointcut?
4. **Right method:** can the method be proxied/advised by the proxy type in use?
5. **Right call path:** does the call pass through the proxy or is it self-invocation?
6. **Is it skipped:** did a skip predicate or `ObservationPredicate` filter it out?
7. **Is it double-measured:** did auto-instrumentation create a differently named meter?
8. **Has it completed:** for futures, did the test await completion before asserting?

A quick check in tests:

~~~java
import org.springframework.aop.support.AopUtils;

assertThat(AopUtils.isAopProxy(service)).isTrue();
~~~

If using `AspectJProxyFactory`, the variable returned from `getProxy()` must be the test subject. If using a Spring context, fetch the bean with `getBean()` or inject it rather than instantiating the target with `new`.

## 19. Minimum Test Matrix

| Case | Call expectation | Instrumentation expectation |
| --- | --- | --- |
| Public method called through proxy | Method runs once. | One Timer/Observation is created. |
| Method throws exception through proxy | Exception propagates to caller. | Timer still recorded; Observation has error. |
| `TimedAspect` skip predicate returns true | Method still runs. | No Timer from TimedAspect. |
| `ObservationPredicate` returns false | Method still runs. | Observation is no-op; handlers receive no lifecycle. |
| Direct target call | Method runs. | Aspect does not run. |
| Self-invocation | Internal method runs. | Internal call bypasses proxy. |
| Private/final method with class proxy | Depends on Java call visibility. | Not advised by CGLIB. |
| Async future | Future completes. | Timer stops after future completes. |
| Other auto-instrumentation present | Request/repository still runs. | Verify no unintended duplicate observations are created. |
| Meta-annotation containing `@Timed` | Method runs. | TimedAspect does not support meta-annotations. |

## 20. Common Mistakes

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Calling target instead of proxy | Method runs yet no Timer appears. | Call Spring-managed bean or proxy from `AspectJProxyFactory`. |
| Self-calling via `this` | External calls through proxy are advised, internal calls are not. | Extract method to another bean or intentionally call self proxy. |
| Aspect not registered | Annotation present yet no meter appears. | Register `TimedAspect`/`ObservedAspect` or enable framework annotation support. |
| Missing AspectJ Weaver | Aspect is not proxied/woven per config. | Add appropriate AOP dependency. |
| Skip predicate returns true | No Timer despite method running. | Check skip condition and unit-test predicate separately. |
| `ObservationPredicate` returns false | No Observation handler callbacks. | Check predicate and Observation name/context. |
| Private/final method | Proxy cannot advise method. | Place instrumentation on proxiable public methods. |
| Double-measuring controller or repository | Abnormally inflated counts or durations. | Choose one instrumentation mechanism or configure skip. |
| Asserting right after future returns | Timer not yet recorded. | Await future completion then assert. |
| Test checks only meter existence | Misses wrong counts or unproxied target calls. | Check proxy, count, method invocation count, and lifecycle. |
| Test uses a different registry from aspect | Inspected registry is always empty. | Inject the same registry into both aspect and test. |

## 21. Pre-Completion Aspect Test Checklist

- [ ] Verified the invoked object is a proxy.
- [ ] Tested at least one successful method call through the proxy.
- [ ] Checked Timer count or Observation lifecycle.
- [ ] Verified the business method executed the expected number of times.
- [ ] Tested exceptions and corresponding observation results.
- [ ] Tested `TimedAspect` skip predicate if used.
- [ ] Tested `ObservationPredicate` if Observations are filtered.
- [ ] Distinguished intentional skipping from self-invocation or direct target calls.
- [ ] Considered JDK/CGLIB proxy limitations on methods and classes.
- [ ] Tested async methods by awaiting future completion.
- [ ] Checked auto-instrumentation to avoid double measurement.
- [ ] Used `TestObservationRegistry` for Observation tests and `SimpleMeterRegistry` for meter tests.
- [ ] Used the exact registry injected into the aspect.

Testing aspects is not merely checking that annotations are present. Tests must invoke the right proxy object, confirm the method executes, verify the Timer or Observation is recorded, and deliberately cover skip cases. When data is missing, determine whether the aspect was skipped by policy or the call bypassed the proxy; those are two different bugs requiring two different kinds of tests.

## References

- [Micrometer Timers - `@Timed` and `TimedAspect`](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer Observation Components - `@Observed` aspect testing](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Micrometer Observation Testing - `TestObservationRegistry`](https://docs.micrometer.io/micrometer/reference/observation/testing.html)
- [TimedAspect Javadoc - skip predicate](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/aop/TimedAspect.html)
- [Spring Framework - AOP Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html)
- [Spring Boot - Observability annotations and duplicate observations](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
