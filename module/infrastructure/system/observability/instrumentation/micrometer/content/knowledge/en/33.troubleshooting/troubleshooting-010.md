# Annotations have no effect due to missing aspect, missing proxy, or self-invocation

## Three groups of causes to distinguish

Micrometer provides annotations such as @Timed and @Counted to attach measurements to business methods. When the annotation is present yet no Timer or Counter appears, that alone is not enough to conclude the registry or exporter is broken. Annotations are just metadata; an aspect must recognize the annotation and intercept the method call for instrumentation to run.

In Spring Boot, the error usually falls into one of three groups:

1. **Missing aspect or AOP configuration:** the AOP support dependency is missing, TimedAspect/CountedAspect is not registered, or the pointcut does not match the annotation.
2. **Call bypasses the proxy:** the object was created with `new`, the bean is not managed by Spring, the caller holds the target instead of the proxy, or the injection type is incompatible with a JDK proxy.
3. **Self-invocation:** one method calls another method on the same object via `this`, so the internal call does not go back through the proxy.

Only after verifying these three groups should you check whether the meter was registered into MeterRegistry or denied by MeterFilter, then inspect the endpoint or exporter. Separate aspect execution failures from data export failures: the aspect may have run and updated the registry while the backend has not yet received the metric.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, where Java applications use Counter, Gauge, Timer, DistributionSummary, and controlled tags, integrate with Spring Boot, and export metrics to monitoring systems. The workflow below focuses on diagnosing ineffective annotations inside Spring AOP proxies.

## Common symptoms

| Symptom | Possible cause | Check first |
|---|---|---|
| Method has @Timed, but Timer does not appear | Missing TimedAspect or call bypasses proxy | Check aspect bean and AopUtils |
| @Counted does not increment | Missing CountedAspect or self-invocation | Check aspect and call path |
| External method has Timer, internal method does not | Self-invocation | Search for `this.method()` calls |
| Calling bean via interface works, casting to implementation fails | JDK dynamic proxy | Check proxy type and interface |
| Bean has annotations, but is not a proxy | AOP auto-proxy not enabled or no matching advisor | Check dependencies, aspects, and configuration |
| Test instantiating service with `new` records no metrics | Object is outside Spring container | Inject bean from ApplicationContext |
| Timer is in registry, missing in backend | Filter, endpoint, scrape, or exporter | Check registry first, then pipeline |
| Private/final method is not intercepted | Proxy-based AOP limitation | Move instrumentation to an appropriate public method |

A single bug can involve multiple causes at once. For example, a missing AOP starter and self-invocation can coexist. Fixing one cause does not prove the others have been eliminated.

## Step 1: Confirm AOP dependencies and configuration

### Required dependencies

For a Spring Boot application, you need Actuator/Micrometer and the appropriate Spring AOP infrastructure. Gradle example:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("org.springframework.boot:spring-boot-starter-aop")
}
~~~

Spring Boot dependency management should manage compatible versions. The AOP starter provides Spring AOP and auto-proxying support components. Having only the Actuator starter does not mean every Micrometer annotation already has a corresponding aspect.

With manual configuration outside Spring Boot, ensure Spring AOP, AspectJ Weaver, and auto-proxy mechanisms are enabled in a manner appropriate for your Spring version. Do not add duplicate dependencies or configuration if the application already receives them through another starter.

### Registering TimedAspect

Micrometer provides TimedAspect to handle @Timed. If the application does not configure this aspect itself, the annotation may not create a Timer even though MeterRegistry is working.

Example bean registration:

~~~java
@Configuration(proxyBeanMethods = false)
public class MetricsAspectConfiguration {

    @Bean
    TimedAspect timedAspect(MeterRegistry registry) {
        return new TimedAspect(registry);
    }
}
~~~

### Registering CountedAspect

Similarly, @Counted requires CountedAspect:

~~~java
@Configuration(proxyBeanMethods = false)
public class CountAspectConfiguration {

    @Bean
    CountedAspect countedAspect(MeterRegistry registry) {
        return new CountedAspect(registry);
    }
}
~~~

Verify ApplicationContext contains exactly one required aspect bean. Registering an aspect twice can cause a single call to be intercepted multiple times and double-increment metrics.

Do not assume Spring Boot automatically registers TimedAspect or CountedAspect across all versions/configurations. Inspect actual beans and documentation for your Micrometer version. If auto-configuration already provides one, do not register a duplicate bean.

### Checking AOP auto-proxy

With Spring Boot starter AOP, auto-configuration usually sets up proxying for valid advisors. In plain Spring configuration, you may need to enable auto-proxying with appropriate Java configuration, such as:

~~~java
@Configuration
@EnableAspectJAutoProxy
class AopConfiguration {
}
~~~

`@EnableAspectJAutoProxy` enables Spring's proxy-based aspect handling; it does not create `TimedAspect` or `CountedAspect` on its own. Both the aspect bean and the proxy mechanism must be present. Likewise, avoid adding this annotation mechanically if Boot already configures auto-proxying.

## Step 2: Confirm the bean is proxied by Spring

### Checking the bean in ApplicationContext

Spring AOP applies to Spring beans. If code instantiates an object directly with `new`, Spring does not wrap that object in a proxy:

~~~java
PaymentService service = new PaymentService();
service.authorize(command);
~~~

In this case, the annotation is still on the method, yet no Spring proxy intercepts the call.

Inject the bean via constructor or retrieve it from ApplicationContext:

~~~java
@Service
public class CheckoutService {

    private final PaymentService paymentService;

    public CheckoutService(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    public void checkout(PaymentCommand command) {
        paymentService.authorize(command);
    }
}
~~~

If `PaymentService` is managed by Spring and an advisor matches the method, calls through the injected reference can go through the proxy.

### Checking with AopUtils

You can check whether a bean is a proxy:

~~~java
Object bean = applicationContext.getBean(PaymentOperations.class);

boolean proxy = AopUtils.isAopProxy(bean);
boolean jdkProxy = AopUtils.isJdkDynamicProxy(bean);
boolean cglibProxy = AopUtils.isCglibProxy(bean);
~~~

`PaymentOperations` in this example is the service interface. If the project uses JDK proxies, fetching the bean by interface is the right way to inspect it. Do not assume you can fetch a proxy by concrete implementation class.

`AopUtils.isAopProxy` returning false shows the retrieved bean is not an AOP proxy. However, `true` only confirms the bean has a proxy; you still must verify that the aspect, advisor, and specific method are intercepted.

You can check the aspect bean separately:

~~~java
assertThat(applicationContext.getBeansOfType(TimedAspect.class))
    .hasSize(1);
~~~

If using @Counted, check `CountedAspect` accordingly. Checking that the bean exists and checking that the method is actually intercepted are two separate verifications.

## Step 3: Check proxy type and method signature

### JDK dynamic proxy

A JDK proxy creates an object implementing the target's interfaces. Callers must invoke methods declared on the interface.

~~~java
public interface PaymentOperations {
    Receipt authorize(PaymentCommand command);
}

@Service
public class DefaultPaymentService implements PaymentOperations {

    @Timed("payment.authorize")
    @Override
    public Receipt authorize(PaymentCommand command) {
        return gateway.authorize(command);
    }
}
~~~

When using JDK proxies, inject `PaymentOperations`. Do not cast the proxy to `DefaultPaymentService` because the proxy object is not necessarily an instance of the implementation class.

Methods present only on the implementation and not on the interface cannot be invoked through that JDK proxy type. Put APIs requiring interception on the interface or choose class-based proxies if appropriate.

### CGLIB class-based proxy

CGLIB creates a subclass to override methods and weave advice. Because it relies on Java inheritance, limitations apply:

- Final classes cannot be subclassed.
- Final methods cannot be overridden.
- Private methods cannot be overridden.
- Static methods are not intercepted like instance methods through a proxy.
- Visibility and package/module restrictions can affect overriding.

Placing annotations on non-final public instance methods is the most predictable choice for proxy-based Spring AOP.

### Checking proxy-target-class

Spring Boot can be configured to use class-based proxies:

~~~yaml
spring:
  aop:
    proxy-target-class: true
~~~

`true` requests class-based proxies in the corresponding auto-proxy mechanism; `false` allows JDK proxies when a bean implements interfaces. Default values and interactions with other configurations can depend on the Spring Boot version.

Changing proxy type does not fix self-invocation. Both JDK and CGLIB require calls to enter through the proxy. CGLIB also cannot override final or private methods.

### Checking visibility and annotation placement

For proxy-based AOP, place annotations on public methods called from other beans. Private methods cannot be intercepted via standard proxy method interception. Static methods are also not instance methods for proxies to intercept.

Protected or package-private methods can behave differently depending on proxy type and Spring version; do not rely on them if predictable behavior between JDK and CGLIB is needed.

If an annotation is on a private method called by a public method, move the measurement to the public boundary or extract the operation into a separate bean if it has an independent responsibility.

## Step 4: Find self-invocation

### Why do internal calls bypass aspects?

Consider this example:

~~~java
@Service
public class InvoiceService {

    public void process() {
        calculateTax();
    }

    @Timed("invoice.tax.calculation")
    public void calculateTax() {
        // Calculate tax.
    }
}
~~~

Another bean calls `process()` through the proxy. The proxy intercepts `process` and delegates to the target object. Inside the target, `calculateTax()` is equivalent to `this.calculateTax()`. That call happens directly on the target without going back through the proxy, so `TimedAspect` never receives the `calculateTax` call.

Making `calculateTax` public does not solve the issue. The cause is self-invocation, not just visibility.

### Preferred fix: extract into another bean

~~~java
@Service
public class InvoiceService {

    private final TaxCalculator taxCalculator;

    public InvoiceService(TaxCalculator taxCalculator) {
        this.taxCalculator = taxCalculator;
    }

    public void process() {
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

`InvoiceService` calls `TaxCalculator` through the injected bean. If `TaxCalculator` is proxied, the call passes through the proxy and the aspect can execute.

This works well when `TaxCalculator` represents a distinct responsibility. Do not split a bean solely to add an annotation if doing so complicates the domain model.

### Other approaches

| Approach | Advantage | Limitation |
|---|---|---|
| Extract bean | Clear proxy boundary, easy to test | Requires reorganizing components |
| Self-injection | Can invoke the bean's own proxy | Easy to create circular dependencies, harder-to-read code |
| AopContext.currentProxy() | Calls via current proxy | Requires exposing proxy, couples code to Spring |
| AspectJ weaving | Can intercept join points outside proxies | More complex build/runtime and debugging |

Prefer extracting a bean when appropriate. Self-injection or `AopContext` should only be used with concrete justification. AspectJ weaving fits when interception requirements truly exceed proxy limitations.

## Step 5: Verify the aspect ran before checking the exporter

### Create a minimal integration test

Use Spring Boot Test to pull the bean from context, invoke the method through the proxy, and inspect `MeterRegistry`:

~~~java
@SpringBootTest
class TimedAspectIntegrationTest {

    @Autowired
    PaymentOperations paymentOperations;

    @Autowired
    MeterRegistry registry;

    @Test
    void recordsTimerWhenInvokedThroughSpringProxy() {
        paymentOperations.authorize(new PaymentCommand());

        Timer timer = registry.find("payment.authorize").timer();

        assertThat(timer).isNotNull();
        assertThat(timer.count()).isEqualTo(1);
    }
}
~~~

In real tests, mock the gateway or use fixtures to avoid calling a real payment system. If the method runs multiple times in the same context, reset or isolate the registry so counts from earlier tests do not skew results.

This test must use the bean injected by Spring. If `PaymentService` is instantiated with `new`, the test will not exercise the AOP proxy.

### Reproducing self-invocation in a test

Create a service whose outer method calls an annotated method in the same class. Invoke the outer method through the proxy and confirm the inner method's Timer is not recorded. Then extract the method into another bean and confirm the Timer appears.

This test proves the call path is the root cause. It also prevents regressions if a refactor later merges the two beans back together.

### Checking @Counted

For `@Counted`, verify `CountedAspect` is registered and invoke the method through the proxy. Then verify a Counter is created with the expected name and tags, and its count increases by the exact number of calls.

If the goal is counting business successes, verify whether recording happens after business logic succeeds. `@Counted` normally counts aspect invocations; it does not inherently know that only successful outcomes should be counted.

## Step 6: If the aspect runs but no meter appears

After confirming the aspect and proxy, inspect `MeterRegistry`.

### Checking meter name and type

The meter name may differ due to conventions or default annotation names. Set an explicit name on the annotation:

~~~java
@Timed(value = "payment.authorize")
public Receipt authorize(PaymentCommand command) {
    return gateway.authorize(command);
}
~~~

After calling the method, inspect the registry in a test:

~~~java
registry.getMeters().forEach(meter ->
    System.out.println(meter.getId())
);
~~~

Do not dump all meters on production request paths. Use tests or protected diagnostic endpoints.

### Checking MeterFilter and enable properties

Meters can be rejected by `management.metrics.enable` or `MeterFilter`. Check `DENY` filters by name, tags, and `maximumAllowableMetrics`/`maximumAllowableTags` limits.

If a meter is filtered out, the aspect may still run yet the registry will not register the requested meter. Use `SimpleMeterRegistry` or a context test with real filters to isolate.

### Checking which registry the aspect uses

`TimedAspect` requires a `MeterRegistry`. If the application has multiple registries or creates custom registries, confirm the aspect writes to the registry used by the exporter.

Do not create a standalone `SimpleMeterRegistry` in production configuration just to satisfy the aspect if the application needs to export through a Prometheus or OTLP registry. In Spring Boot, inject the context-managed registry and verify bean types/registry composition.

## Step 7: Separating instrumentation errors from export errors

If the meter is in the registry and its count increments, the annotation executed. Check next:

1. Does the Prometheus registry expose samples via `scrape()`?
2. Is `/actuator/prometheus` exposed and accessible?
3. Is the Prometheus server scraping the target successfully?
4. Does the OTLP registry export to the right endpoint, protocol, and path?
5. Does the Collector have the right receiver and metrics pipeline?
6. Does the backend receive and store the right resource attributes, names, and tags?

Do not use the backend's lack of a metric to conclude the aspect is broken. Check `MeterRegistry` first to isolate instrumentation vs. pipeline errors.

## Quick diagnostic diagram

~~~text
Annotation produces no metric
          |
          v
Has TimedAspect / CountedAspect?
       /             \
     No               Yes
     |                 |
Register aspect    Is bean a proxy?
                       /       \
                     No         Yes
                     |           |
              Check Spring   Does call go via proxy?
              bean/AOP config     /       \
                                 No         Yes
                                 |           |
                           Fix self-call   Is method intercepted
                           or new object    by proxy?
                                              /     \
                                            No       Yes
                                            |         |
                                     Check JDK/   Is metric in
                                     CGLIB/vis.   registry?
                                                     /     \
                                                   No       Yes
                                                   |         |
                                              Filter/name/  Export,
                                              registry      scrape,
                                                            backend
~~~

The diagram provides an isolation order. If multiple conditions are wrong, fix and verify each condition rather than stopping at the first branch.

## Investigation checklist

When an annotation has no effect, check in order:

1. Are Actuator/Micrometer and Spring AOP dependencies present?
2. Is `TimedAspect` or `CountedAspect` registered exactly once?
3. Is auto-proxying enabled?
4. Is the bean created by Spring and do callers use the proxied bean?
5. Does `AopUtils` confirm the bean is a proxy?
6. Is the proxy JDK or CGLIB?
7. With JDK proxies, is the method declared on the exposed interface?
8. With CGLIB, are the class or method final?
9. Is the method an appropriate public instance method?
10. Are there internal calls via `this`?
11. Are objects created with `new` or targets unwrapped?
12. Does the aspect match the method and annotation?
13. Does the Timer/Counter appear and increment in `MeterRegistry`?
14. Are `MeterFilter` or `management.metrics.enable` denying the meter?
15. Does the aspect use the same registry the exporter publishes?
16. Are endpoints, scrapes, OTLP transport, and the Collector working?

Record evidence at each step: bean name/type, `AopUtils` results, method call count, meter name/tags/count in registry, and exporter status. This avoids changing configuration based on guesswork.

## Common pitfalls

**Just adding @Timed and waiting for metrics to appear.** Annotations require `TimedAspect` and an AOP proxy.

**Assuming Actuator auto-registers every aspect.** Verify actual aspect beans per your version and configuration.

**Adding @EnableAspectJAutoProxy without creating TimedAspect.** Auto-proxying does not automatically supply the aspect handling `@Timed`.

**Instantiating services with `new`.** The object does not go through a Spring proxy.

**Calling internal methods with `this`.** Self-invocation bypasses the proxy even if the method is marked public.

**Switching JDK to CGLIB to fix self-invocation.** Both require calls to go through the proxy.

**Putting annotations on private or final methods.** Proxy-based interception cannot intercept those methods normally.

**Injecting a concrete class when the bean is a JDK proxy.** Use the interface implemented by the proxy.

**Registering an aspect twice.** Can double-record Timers/Counters for one invocation.

**Looking only at dashboards during investigation.** Inspect `MeterRegistry` first to confirm whether the aspect recorded data.

**Counting invocations while naming the metric business success.** Redefine semantics or record the Counter at the business success point.

## Conclusion

`@Timed` or `@Counted` annotations do not execute by themselves. The corresponding aspect must exist, Spring must create a proxy for the bean, and callers must invoke the method through the proxy. Missing any of these conditions can prevent the metric from appearing.

Check dependencies and aspect beans first, verify proxying with `AopUtils`, inspect proxy type and method constraints, and then look for self-invocation or `new` objects. Once the aspect runs, inspect `MeterRegistry`, `MeterFilter`, and the registry used by the exporter before investigating endpoints or backends. Prefer extracting the measured operation into another Spring bean to establish a clear proxy boundary, and use integration tests invoking beans from the Spring context to confirm metrics are recorded properly.
