# Proxy Limitations, Same-Object Self-Invocation, and Unintercepted Methods

## Annotations Do Not Automatically Intercept Every Method Call

In Spring Boot, Micrometer can record metrics via direct APIs such as `Counter` and `Timer`, or using annotations like **@Timed** and **@Counted** combined with AOP. Annotations place instrumentation close to business methods, but they only work when calls pass through the corresponding interception mechanism.

Spring AOP is typically implemented via a **proxy** wrapping the Spring bean. The proxy receives external calls, applies advice/aspects, and then forwards execution to the target object. If a call does not pass through the proxy, the aspect has no opportunity to run even though the annotation is present on the method.

Therefore, when a method has `@Timed` without producing a `Timer`, or `@Counted` without incrementing the count, inspect the call path and proxy type before concluding that Micrometer is broken.

This lesson belongs to the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, focusing on instrumenting Java applications with semantically clear meters, Spring Boot integration, and testing instrumentation. Understanding proxy limitations helps avoid missing metrics, recording duplicate durations, or assuming annotations cover every execution path.

## How Do Spring AOP Proxies Work?

### External Calls Pass Through the Proxy

Suppose Spring manages a bean with a method annotated with `@Timed`. When another component retrieves that bean from the `ApplicationContext` and invokes the method, the injected reference is typically a proxy. The proxy locates matching advisors/aspects, runs advice before or after the call, and delegates to the target object.

High-level flow:

~~~text
Caller
  |
  v
Spring bean proxy
  |
  +--> TimedAspect / other advice
  |
  v
Target object method
  |
  v
Return result
  |
  v
Advice records metric
~~~

For calls passing through the proxy, the aspect can time the method, record counts, or apply other AOP behavior. Metric recording depends on the aspect being registered, the pointcut matching the method, and the registry being wired properly.

### Spring AOP Only Intercepts Join Points Visible to the Proxy

Proxy-based Spring AOP focuses on method executions on Spring beans. It does not automatically intercept every operation inside the JVM.

Cases normally not intercepted by proxy-based Spring AOP:

- Internal calls from one method to another on the same target object.
- Calls to objects instantiated directly with `new`, outside the Spring container.
- Constructor invocations or field accesses.
- `static` method calls.
- `private` method calls via `this`.
- Methods or classes that cannot be proxied under the active proxy type, such as `final` classes/methods with CGLIB.

It is crucial to distinguish **a method having an annotation** from **a method being invoked through a proxy**. An annotation only supplies metadata to the aspect; it does not change Java's method dispatch mechanism.

## Self-Invocation: Internal Calls Bypass the Proxy

### Why Does `this.inner()` Not Trigger the Aspect?

Consider this example:

~~~java
@Service
public class InvoiceService {

    public void processInvoice() {
        calculateTax();
    }

    @Timed("invoice.tax.calculation")
    public void calculateTax() {
        // Calculate tax.
    }
}
~~~

If another bean calls `invoiceService.processInvoice()` through the proxy, the proxy intercepts `processInvoice` and forwards to the target object. Inside the target, `calculateTax()` is equivalent to `this.calculateTax()`. That call occurs directly on the target object without routing back through the proxy.

As a result, `TimedAspect` never sees the `calculateTax` call and the `invoice.tax.calculation` meter is not recorded as expected. Making `calculateTax` `public` does not fix self-invocation; the issue lies in the call path, not merely visibility.

If `processInvoice` is also annotated with `@Timed` and invoked through the proxy, the aspect for `processInvoice` can still run. Only the internal call to `calculateTax` is skipped.

### Extracting Measured Methods to Another Spring Bean

The cleanest solution is to place the instrumentation boundary on a separate bean:

~~~java
@Service
public class InvoiceService {

    private final TaxCalculator taxCalculator;

    public InvoiceService(TaxCalculator taxCalculator) {
        this.taxCalculator = taxCalculator;
    }

    public void processInvoice() {
        taxCalculator.calculateTax();
    }
}

@Service
public class TaxCalculator {

    @Timed("invoice.tax.calculation")
    public void calculateTax() {
        // Calculate tax.
    }
}
~~~

`InvoiceService` calls `TaxCalculator` through the injected bean. When `TaxCalculator` is Spring-managed and proxied, the `calculateTax` call passes through its proxy so `TimedAspect` can intercept it.

This also creates clear responsibility boundaries: `InvoiceService` orchestrates the workflow; `TaxCalculator` performs tax calculation; instrumentation sits on the public call between the two components.

Do not split a bean solely to add an annotation if doing so makes the domain model confusing. However, when two operations have independent responsibilities and need separate measurement, a bean boundary is usually the most testable design.

### Other Approaches and Trade-Offs

There are several other ways to handle self-invocation, each requiring careful consideration:

| Approach | How It Works | Limitations |
|---|---|---|
| Extract to another bean | Calls pass through the injected bean's Spring proxy | May require adjusting responsibility boundaries |
| Self-injection | Inject the bean's own proxy and call through that reference | Risks circular dependencies or confusing design |
| `AopContext.currentProxy()` | Fetch the current proxy and invoke the method via the proxy | Requires exposing proxy; couples code tightly to Spring AOP context |
| AspectJ weaving | Weaves aspects into bytecode instead of relying solely on proxies | More complex build/runtime configuration and debugging |

Prefer extracting responsibilities into another bean when appropriate. Self-injection or `AopContext` should only be used with a concrete design reason and solid understanding of proxy lifecycles. If you genuinely need to intercept self-invocation, `private` methods, or join points beyond proxy reach, consider AspectJ weaving rather than expecting Spring proxies to do it.

## JDK Dynamic Proxies and CGLIB Proxies

Spring AOP can use two primary proxy types. The proxy type determines which methods can be invoked through the proxy.

### JDK Dynamic Proxies

A JDK proxy creates a proxy object implementing the interfaces provided by the target. Callers typically interact through the interface.

~~~java
public interface PaymentService {
    void pay();
}

@Service
public class DefaultPaymentService implements PaymentService {

    @Timed("payment.execute")
    @Override
    public void pay() {
        // Process payment.
    }
}
~~~

With JDK dynamic proxies, calls through the interface pass through the proxy. Methods that exist only on the concrete class and not on the interface cannot be accessed through that interface proxy type.

If code injects the concrete implementation or casts inappropriately, type errors can occur or calls might accidentally hit the target instead of the proxy. Inject interfaces when configured for JDK proxies and verify the actual bean type.

### CGLIB Class-Based Proxies

CGLIB creates a subclass of the target class to override methods and insert advice. This allows proxying beans without interfaces, but brings Java inheritance limitations:

- `final` classes cannot be subclassed.
- `final` methods cannot be overridden to insert advice.
- `private` methods cannot be overridden.
- `static` methods are not dispatched polymorphically like instance methods and cannot be intercepted this way.
- Visibility, package, and module constraints can affect overriding capability.

Therefore, when using CGLIB, prefer non-`final` classes and methods, with `public` methods acting as clear interception APIs. Do not rely on annotations placed on `private` or `final` methods to produce metrics.

### Choosing the Proxy Type in Spring Boot

Spring Boot provides the `proxy-target-class` setting to control the proxy type for auto-proxying:

~~~yaml
spring:
  aop:
    proxy-target-class: true
~~~

Setting `true` requests class-based proxies in the corresponding auto-proxy mechanisms; `false` permits JDK dynamic proxies when the bean implements an interface. Defaults may depend on version and configuration, so check the documentation for your Boot version and inspect the actual bean type.

Changing the proxy type does not solve self-invocation. Both JDK proxies and CGLIB require calls to pass through the proxy. CGLIB also cannot intercept `private`/`final` methods via overriding.

## Which Methods Can Be Intercepted?

### `public` Methods Are the Safest Boundary

With Spring AOP proxies, place annotations on `public` methods invoked from other beans. This aligns with business APIs and avoids many differences across JDK proxies, CGLIB, and framework versions.

`protected` or package-private methods may be intercepted in certain class-based proxy setups and Spring versions, but are not always accessible through JDK interface proxies. `private` methods cannot be proxied via method overriding. `static` methods are not instance methods and are not intercepted as ordinary proxy calls.

If a method needing instrumentation is a `private` helper, consider measuring the `public` method wrapping it or extracting the helper into a separate bean if it is truly an independent business unit.

### `final` Classes or Methods

Example:

~~~java
@Service
public final class ReportService {

    @Timed("report.generate")
    public void generate() {
        // Generate report.
    }
}
~~~

With class-based proxies, a `final` class cannot be subclassed. Likewise, a `final` method cannot be overridden. If the project uses JDK proxies via interfaces, the target class can be `final` in some cases because the proxy does not need to subclass the target; however, calls must still go through the interface proxy and the method must be declared on the interface.

Do not blindly remove `final` as a kneejerk fix. Choose a proxy model that fits your architecture and identify clearly which methods need interception. If keeping a class `final` is an important design requirement, use an interface proxy or another suitable form of instrumentation.

## Configuring `@Timed` and `TimedAspect`

### Registering the Aspect

Micrometer's `@Timed` annotation supplies metadata for `TimedAspect`. In standard Spring AOP configurations, register the aspect bean and ensure Spring AOP is present.

Gradle example:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("org.springframework.boot:spring-boot-starter-aop")
}
~~~

Spring Boot dependency management should manage compatible Micrometer versions. If you do not use the AOP starter, ensure Spring AOP and the corresponding AspectJ Weaver library are on the classpath.

Register `TimedAspect`:

~~~java
@Configuration(proxyBeanMethods = false)
public class MetricsAopConfiguration {

    @Bean
    TimedAspect timedAspect(MeterRegistry registry) {
        return new TimedAspect(registry);
    }
}
~~~

Do not assume merely adding the annotation makes the aspect appear automatically. Check your project version's auto-configuration; if no `TimedAspect` bean exists, register it explicitly as shown.

### Placing the Annotation on a `public` Method

~~~java
@Service
public class PaymentService {

    @Timed(
        value = "payment.processing",
        extraTags = {"operation", "charge"}
    )
    public Receipt charge(PaymentCommand command) {
        return paymentGateway.charge(command);
    }
}
~~~

When the bean is called from another bean through its proxy, `TimedAspect` can record a `Timer` for the `charge` invocation. `value` sets the meter name; `extraTags` adds static tags. Use only tags with finite value sets; do not put command IDs, customer IDs, or exception messages into tags.

`@Timed` does not substitute for picking the right measurement boundary. If a method only submits asynchronous work and returns immediately, method duration can differ from completion duration. Check asynchronous/reactive support in your exact Micrometer version and the method's return type. If you need to measure until the work truly finishes, use `Timer.Sample` in callbacks or dedicated reactive instrumentation.

### `@Counted` and `CountedAspect`

Similarly, `@Counted` requires a supporting aspect:

~~~java
@Configuration(proxyBeanMethods = false)
public class CountMetricsConfiguration {

    @Bean
    CountedAspect countedAspect(MeterRegistry registry) {
        return new CountedAspect(registry);
    }
}
~~~

Method example:

~~~java
@Service
public class OrderService {

    @Counted("orders.submit.invocations")
    public void submit(OrderCommand command) {
        // Process order.
    }
}
~~~

`CountedAspect` counts how many times the method is invoked through the proxy according to annotation settings. If the method is called internally via `this.submit(...)`, that call bypasses the proxy and may not be counted. Also clarify whether you want to count method invocation attempts or successful business outcomes; if you only want successes, record a `Counter` at the point where success is confirmed rather than wrapping the whole method with an annotation.

## Async and Reactive: Method Duration Is Not Always Work Duration

A method may return `CompletableFuture`, `Mono`, or `Flux`. In those cases, the Java method often finishes before the asynchronous work completes.

Example:

~~~java
public CompletableFuture<Result> processAsync() {
    return CompletableFuture.supplyAsync(this::doWork);
}
~~~

If an aspect only measures from method entry until returning the future, the `Timer` reflects future creation/submission time rather than `doWork` completion time. Some `TimedAspect` implementations support completion tracking for specific return types, but that capability depends on the version and asynchronous type.

For tasks needing measurement accurately until completion, start a sample at entry and stop it in the callback:

~~~java
Timer.Sample sample = Timer.start(registry);

CompletableFuture<Result> future = service.processAsync();

future.whenComplete((result, error) -> {
    Timer timer = registry.timer(
        "service.async.duration",
        "outcome",
        error == null ? "success" : "failure"
    );
    sample.stop(timer);
});
~~~

Adjust this example to guarantee the callback finishes the sample once, `outcome` tags belong to a bounded set, and each sample maps to a single execution. For Reactor, prefer Observation/reactive instrumentation with proper context propagation; do not assume a synchronous proxy can automatically measure the full lifecycle of a stream.

## Why Are Manually Created Objects Not Intercepted?

Spring AOP only automatically proxies beans managed within the `ApplicationContext`. Objects instantiated directly:

~~~java
PaymentService service = new PaymentService();
service.charge(command);
~~~

do not pass through a Spring-created proxy. Method annotations have no AOP effect in this case unless the application manually creates and applies a proxy by other means.

Inject beans via constructor injection or use beans managed by the `ApplicationContext`. In tests, invoke beans retrieved from the Spring context rather than instantiating target classes with `new` when testing aspects.

Also avoid calling target objects unwrapped from a proxy. If code holds references to both the proxy and the underlying target and calls the target directly, target calls bypass advice.

## How to Inspect Proxies and Verify Metrics

### Checking Whether a Bean Is a Proxy

Spring provides the `AopUtils` utility:

~~~java
Object bean = applicationContext.getBean(PaymentService.class);

boolean proxy = AopUtils.isAopProxy(bean);
boolean jdkProxy = AopUtils.isJdkDynamicProxy(bean);
boolean cglibProxy = AopUtils.isCglibProxy(bean);
~~~

These results show whether Spring created a proxy and which proxy type it is. However, having a proxy alone does not prove `TimedAspect` matched the method; verify the aspect bean, pointcut, and meter after invocation.

### Integration Test for `@Timed`

Test example:

~~~java
@SpringBootTest
class PaymentServiceMetricsTest {

    @Autowired
    PaymentService paymentService;

    @Autowired
    MeterRegistry registry;

    @Test
    void recordsTimerWhenCalledThroughSpringProxy() {
        paymentService.charge(new PaymentCommand());

        Timer timer = registry.find("payment.processing")
            .tag("operation", "charge")
            .timer();

        assertThat(timer).isNotNull();
        assertThat(timer.count()).isEqualTo(1);
    }
}
~~~

The test must use a Spring-injected bean. Calling `new PaymentService(...)` bypasses the proxy and does not test AOP.

In real tests, mock gateways or use fixtures so live payment systems are not called. If a method has multiple branches, test both success and exception paths according to the aspect's recording semantics.

### Testing Self-Invocation

You can create a service with an outer method calling an annotated method in the same class. Invoke the outer method through the proxy and verify that the inner method's `Timer` is not created. Then extract the inner method to another bean and verify that the `Timer` appears when called through the bean proxy.

This test pinpoints the exact root cause instead of merely seeing zero counts on a dashboard.

### Checking Interception Conditions

Diagnostic checklist:

1. Is the bean created by Spring?
2. Does the caller obtain the bean via `ApplicationContext` or dependency injection?
3. Is the bean actually a proxy?
4. Is the project using JDK or CGLIB proxies?
5. Is the method on the interface if using JDK proxies?
6. Is the method `public` and non-`final`?
7. Is the call a self-invocation via `this`?
8. Is `TimedAspect` or `CountedAspect` registered?
9. Is the injected `MeterRegistry` the same registry being observed?
10. Is a `MeterFilter` or enablement property rejecting the meter?
11. Do tests call the method through a proxy and verify the registry?
12. If asynchronous, does the `Timer` stop at true completion?

## When Should You Use AspectJ Weaving?

Spring AOP proxies work well for most instrumentation at `public` method boundaries between Spring beans. If you need to intercept self-invocation, `private` methods, constructors, or join points invisible to proxies, AspectJ weaving may be a better fit.

AspectJ weaves advice into bytecode at compile time or load time rather than relying purely on an external proxy around the target. It covers a broader range of join points, but requires build/runtime configuration, agents, or weaving plugins depending on the deployment mode.

Do not switch to AspectJ just to fix a simple self-invocation if responsibilities can be cleanly separated into another bean. Weaving increases build, debugging, and deployment complexity; choose it only when broader interception scope is a genuine requirement.

## Common Mistakes

**Assuming annotations automatically intercept every method.** The aspect must be registered and calls must pass through the proxy.

**Calling internal methods via `this`.** Self-invocation bypasses the proxy, so annotations on inner methods are not applied.

**Creating beans with `new`.** Objects outside the Spring container do not have Spring-managed proxies.

**Placing annotations on `private` methods.** Proxy-based Spring AOP cannot intercept `private` methods via method overriding.

**Using `final` classes or `final` methods with CGLIB.** CGLIB cannot subclass `final` classes or override `final` methods.

**Assuming JDK proxies intercept every method on the concrete class.** JDK proxies only expose the interfaces implemented by the proxy.

**Changing `proxy-target-class` to fix self-invocation.** Neither JDK nor CGLIB proxies turn internal target calls into proxy calls.

**Measuring async methods until method return and calling it processing time.** Verify whether the aspect tracks completion of the return type; otherwise use samples or reactive instrumentation.

**Registering aspects multiple times.** Multiple aspects or duplicate instrumentation can record metrics repeatedly. Check beans and AOP configuration before adding new configuration.

**Checking only the metrics endpoint.** Missing metrics can stem from unintercepted proxies, missing aspects, rejecting filters, or failing exporters. Trace from the call site to the registry and then to the backend.

## Annotation and AOP Design Checklist

Before using `@Timed` or `@Counted`, verify:

1. Is the method called through a Spring bean proxy?
2. Is the bean managed by `ApplicationContext` or instantiated with `new`?
3. Is the method self-invoked from the same target object?
4. Is the proxy JDK or CGLIB?
5. Is the method `public`, non-`private`, and non-`final`?
6. Is the class `final` when using CGLIB?
7. Is `TimedAspect` or `CountedAspect` registered exactly once?
8. Is the `MeterRegistry` used by the aspect the expected export registry?
9. Does the annotation produce bounded tags and stable meter names?
10. Are async/reactive methods measured until actual completion?
11. Do tests verify proxying, invocation, and meters in the registry?
12. If interception beyond proxy limits is needed, is AspectJ weaving truly necessary?

## Conclusion

Annotations such as `@Timed` and `@Counted` only record metrics when the corresponding aspect is registered and calls pass through the AOP mechanism. With Spring AOP proxies, calls from other beans can be intercepted; internal calls via `this`, manually instantiated objects, `private`/`static` methods, and some `final` classes/methods can bypass proxies or be unproxiable under the active proxy strategy.

Prefer instrumenting `public` methods of Spring beans, extract measured operations into separate beans when self-invocation causes omissions, verify JDK/CGLIB proxies, and inspect `TimedAspect`/`CountedAspect`. For async or reactive code, measure until work actually completes; for interception needs beyond proxy limits, consider AspectJ weaving. Integration tests should retrieve beans from the Spring context and assert meters in the registry to prove instrumentation works properly.
