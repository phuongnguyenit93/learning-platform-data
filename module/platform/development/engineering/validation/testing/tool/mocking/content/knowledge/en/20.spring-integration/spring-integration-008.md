# Proxies, AOP, and Observing Original or Wrapped Beans

> **Spring Integration — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> In Java unit tests, Mockito can create mocks, stub responses with `when(...).thenReturn(...)`, check interactions with `verify(...)`, and inspect arguments with `ArgumentCaptor`. However, when an application uses **Spring AOP**, the object injected under a bean's name is sometimes **not an instance of the original business class**. Spring may supply a **proxy** sitting in front of the *target object* to enforce transactions, security, caching, retries, or application-defined advice. This lesson clarifies the difference between **the injected bean**, **Spring AOP proxy**, **real target**, and **Mockito mock/spy**, helping you place stubbing and verification in the right spots—avoiding tests that pass at the unit level while skipping AOP behavior, or brittle tests trying to inspect internal proxy mechanics.

## 1. What Object Can a Variable Named `service` Point To?

Suppose the application has:

```java
public interface CheckoutService {
    Receipt checkout(String orderId);
}

@Service
class DefaultCheckoutService implements CheckoutService {
    @Override
    @Transactional
    public Receipt checkout(String orderId) {
        // Read data, write state, build Receipt...
        return null; // Structure illustration only.
    }
}
```

With appropriate proxy-based transaction management configured, a call from another bean to `CheckoutService` can pass through a Spring AOP proxy. An injected variable:

```java
@Autowired
CheckoutService service;
```

may receive a **proxy** rather than `DefaultCheckoutService` directly. The proxy is generated so eligible calls travel through interceptors before reaching the real target.

```mermaid
flowchart LR
    C[Controller or Spring test] -->|checkout| P[Spring AOP proxy]
    P --> A[Interceptor / advice]
    A --> T[DefaultCheckoutService target]
    T --> R[Repository or gateway]
    R --> T
    T --> A
    A --> P
    P --> C
```

There are two distinct concepts:

- **Target:** the object executing the business logic of `DefaultCheckoutService`.
- **Proxy:** the object callers normally obtain from Spring and invoke; it applies eligible advice and delegates to the target.

**A Mockito mock/spy is a separate concept.** An ordinary Spring AOP proxy **does not automatically become a Mockito mock** merely because Spring generated a proxy. Conversely, a Mockito mock replacing a dependency can be placed in the `ApplicationContext` for other beans to consume.

### Why Does This Distinction Affect Tests?

If you write:

```java
verify(service).checkout("ORD-17");
```

while `service` is a **regular Spring AOP proxy** rather than a Mockito mock/spy, Mockito may throw `NotAMockException`. Mockito `verify` only works on objects actually managed by Mockito.

If you replace the **entire `CheckoutService` with a Mockito mock**, `verify(service).checkout(...)` may run, yet **`DefaultCheckoutService.checkout(...)` logic is never tested at all**. If the goal is to verify transactions or advice, mocking the SUT itself eliminates the very object you meant to observe.

## 2. JDK Dynamic Proxies and Class-Based Proxies

Spring AOP typically generates proxies using two main mechanisms:

| Proxy Type | Characteristics | Testing Risks |
| --- | --- | --- |
| **JDK dynamic proxy** | Proxy implements one or more interfaces of the bean; callers typically inject by interface. | Never arbitrarily cast the proxy to the concrete target class. |
| **Class-based proxy (CGLIB)** | Proxy is a generated subclass of the target class, where supported by the framework. | `final` methods cannot be overridden for advice; `private` methods cannot be advised through overriding either. |

Whether Spring picks a JDK or class-based proxy depends on the **bean's interfaces**, AOP configuration, global proxy settings, and framework version. Do not assume "having an interface guarantees a JDK proxy" if class-based proxying is enabled in the environment.

Inspect at runtime with Spring:

```java
import org.springframework.aop.support.AopUtils;

boolean proxied = AopUtils.isAopProxy(service);
boolean jdk = AopUtils.isJdkDynamicProxy(service);
boolean classBased = AopUtils.isCglibProxy(service);
Class<?> targetType = AopUtils.getTargetClass(service);
```

`AopUtils.getTargetClass(...)` helps identify the **target type**, not return the target instance itself. If a test simply needs to ensure calls pass through advice, invoke the bean from `ApplicationContext` and assert the advice's effect; checking the target class is only a diagnostic step.

### Casting to a Concrete Class Easily Causes Failures

```java
CheckoutService service = context.getBean(CheckoutService.class);

// May fail if service is a JDK dynamic proxy:
// DefaultCheckoutService impl = (DefaultCheckoutService) service;
```

With a JDK dynamic proxy, the object implements `CheckoutService` without **inheriting `DefaultCheckoutService`**. Both tests and production code should inject by interface if that is the bean's contract.

### Class-Based Proxies Do Not Solve Everything

CGLIB allows proxying beans without suitable interfaces, yet it does not turn every method into an advised method. Constraints around `private`, `final`, method visibility, internal calls, and framework setup still apply. Do not enable class-based proxies merely to make a `verify` test on a concrete class run.

## 3. Where Does AOP Advice Actually Live on the Call Path?

Common Spring mechanisms that may rely on proxy-based interception:

- `@Transactional`: opens, joins, commits, or rolls back transactions per policy.
- `@Cacheable`: checks the cache before executing the method and stores results per configuration.
- `@Async`: dispatches the call to an executor when proxies and async configuration are active.
- `@PreAuthorize`: checks method security when Spring Security is configured accordingly.
- `@Aspect` with `@Before`, `@AfterReturning`, `@Around`: custom advice.

Common requirement: **the call must travel through the proxy and match the advice pointcut**. If a test constructs the SUT with `new DefaultCheckoutService(...)` and calls a method directly, **no Spring AOP proxy** is involved unless you built another interception mechanism yourself.

This **does not make pure Mockito unit tests useless**. It simply defines what each proves:

- Unit tests without Spring verify the **class's business logic** against fake dependencies.
- Spring context tests additionally verify **wiring, proxies, and advice**.
- Infrastructure-level integration tests may be needed to verify **real database transactions**, HTTP, caches, or real security.

### Distinguish "Advice Ran" from "Real Infrastructure Effect Succeeded"

For example, suppose a test calls a proxied bean and observes an `@Around` interceptor running. That alone **does not automatically prove** a database transaction committed properly or rolled back every operation. When data atomicity is required, test at a layer with an actual transaction manager and data source.

## 4. Two Different Test Types, Two Different Conclusions

### 4.1. Pure Mockito Unit Test: Does Not Test Spring AOP

```java
@ExtendWith(MockitoExtension.class)
class QuoteServiceUnitTest {
    @Mock PriceCatalog prices;
    @InjectMocks DefaultQuoteService sut;

    @Test
    void calculates_total_correctly() {
        when(prices.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        Quote result = sut.quote("ORD-17", "BOOK", 2);

        assertEquals(new BigDecimal("250.00"), result.amount());
        verify(prices).unitPrice("BOOK");
    }
}
```

This is an **illustrative pattern**; the interfaces and `Quote` type are fully defined in Section 6. `MockitoExtension` creates mocks and can inject them into the SUT. It **does not start a Spring `ApplicationContext`**, does not create transaction proxies, and does not prove advice runs.

`@InjectMocks` is not mandatory; manual constructor creation:

```java
DefaultQuoteService sut = new DefaultQuoteService(prices);
```

usually makes dependencies clearer. `@InjectMocks` is also no substitute for Spring dependency injection and is not a way to confirm Spring configured proxies properly.

### 4.2. Spring Test: Calling the Proxied Bean Directly

```java
@ExtendWith(SpringExtension.class)
@ContextConfiguration(classes = TestConfig.class)
class QuoteServiceAopTest {

    @Autowired QuoteService service;

    @Test
    void calls_through_proxy() {
        assertTrue(AopUtils.isAopProxy(service));
        // Stub dependent beans; call service and assert advice.
    }
}
```

Spring Test initializes the context per configuration and injects the bean into the test; if the bean has AOP advice, calls from the test to `service` can route through the proxy.

**Never assume a proxy exists merely because `@SpringBootTest` or `@ContextConfiguration` is present.** Matching advisors, aspects, and enabling configuration must exist. A bean with no applicable advisors may remain a plain instance.

## 5. Rules for Picking Which Object to Verify

When a test uses Spring + Mockito, ask **which object is actually a Mockito mock or spy**.

| Object Held by the Test | Should You Call `Mockito.verify(object)`? | Preferred Observation |
| --- | --- | --- |
| Mockito mock of `PriceCatalog` injected into SUT | Yes. | `verify(prices).unitPrice("BOOK")`. |
| Mockito mock of audit/email/payment port | Yes. | Verify outbound request; use captor when inspecting multiple fields. |
| Normal Spring AOP proxy of real SUT | **Not by default.** | Call proxy, assert output; verify boundary mocks or advice effects. |
| Real target that is not a Mockito spy | No. | Assert behavior/state via public API. |
| Genuine Mockito spy, properly used by Spring | Yes, on the **exact spy instance**. | Verify only interactions that are true contracts. |
| Target behind layered proxies | Cannot infer from field name. | Diagnose proxy/target; unwrap only when needed and safe. |

Use Mockito to check:

```java
import org.mockito.Mockito;

boolean mock = Mockito.mockingDetails(object).isMock();
boolean spy = Mockito.mockingDetails(object).isSpy();
```

Use Spring AOP to check:

```java
boolean springProxy = AopUtils.isAopProxy(object);
```

These are **two independent questions**. In complex test setups, an object may involve both a Spring proxy and a Mockito spy. Therefore, `AopUtils.isAopProxy(object)` does not replace `Mockito.mockingDetails(object).isMock()`.

## 6. Complete Example: JUnit 5 + Spring AOP + Mockito

This Java 17+ example illustrates a test **with a real Spring context, without needing Spring Boot**:

- `QuoteService` is an **interface**.
- `DefaultQuoteService` is the **real SUT**, calculating totals using `PriceCatalog`.
- `PriceCatalog` is a Mockito mock registered as a Spring bean.
- `AuditPort` is a Mockito mock registered as a Spring bean.
- `QuoteAdvice` is a real aspect recording an effect into `AuditPort` before `quote(...)` executes.
- The test injects `QuoteService` via Spring, verifies **it is an AOP proxy**, asserts the SUT's output, and verifies calls sent to the two dependency mocks.

Compatible Spring Context, Spring AOP, Spring Test, AspectJ runtime/weaver, JUnit Jupiter, and Mockito dependencies are required. The snippet below is presented in a single Java 17+ test file:

```java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.aspectj.lang.ProceedingJoinPoint;
import org.aspectj.lang.annotation.Around;
import org.aspectj.lang.annotation.Aspect;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mockito;

import org.springframework.aop.support.AopUtils;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.EnableAspectJAutoProxy;
import org.springframework.test.context.ContextConfiguration;
import org.springframework.test.context.junit.jupiter.SpringExtension;

@ExtendWith(SpringExtension.class)
@ContextConfiguration(classes = SpringProxyQuoteTest.TestConfig.class)
class SpringProxyQuoteTest {

    interface PriceCatalog {
        BigDecimal unitPrice(String sku);
    }

    interface AuditPort {
        void record(String event, String orderId);
    }

    interface QuoteService {
        Quote quote(String orderId, String sku, int quantity);
    }

    record Quote(String orderId, BigDecimal amount) { }

    static final class DefaultQuoteService implements QuoteService {
        private final PriceCatalog prices;

        DefaultQuoteService(PriceCatalog prices) {
            this.prices = prices;
        }

        @Override
        public Quote quote(
                String orderId, String sku, int quantity) {
            if (orderId == null || orderId.isBlank()
                    || sku == null || sku.isBlank()
                    || quantity <= 0) {
                throw new IllegalArgumentException("invalid quote");
            }

            BigDecimal unitPrice = prices.unitPrice(sku);
            BigDecimal total = unitPrice.multiply(
                    BigDecimal.valueOf(quantity));
            return new Quote(orderId, total);
        }
    }

    @Aspect
    public static class QuoteAdvice {
        private final AuditPort audit;

        public QuoteAdvice(AuditPort audit) {
            this.audit = audit;
        }

        // bean(...) is a Spring AOP pointcut designator.
        // Targets only the quoteService bean.
        @Around("bean(quoteService) && execution(* *(..))")
        public Object around(ProceedingJoinPoint joinPoint)
                throws Throwable {
            // Demo: QuoteService exposes only one business method.
            String orderId = (String) joinPoint.getArgs()[0];
            audit.record("quote-enter", orderId);

            // Must proceed to execute real SUT logic.
            return joinPoint.proceed();
        }
    }

    @Configuration
    @EnableAspectJAutoProxy(proxyTargetClass = false)
    public static class TestConfig {
        @Bean
        PriceCatalog priceCatalog() {
            return Mockito.mock(PriceCatalog.class);
        }

        @Bean
        AuditPort auditPort() {
            return Mockito.mock(AuditPort.class);
        }

        @Bean
        QuoteService quoteService(PriceCatalog prices) {
            return new DefaultQuoteService(prices);
        }

        @Bean
        QuoteAdvice quoteAdvice(AuditPort audit) {
            return new QuoteAdvice(audit);
        }
    }

    @Autowired
    QuoteService service;

    @Autowired
    PriceCatalog prices;

    @Autowired
    AuditPort audit;

    @Test
    void calling_through_proxy_runs_advice_and_business_logic() {
        // Arrange: stub only the data port, never mock the SUT.
        when(prices.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        // Act: call Spring-injected bean, do not manually instantiate SUT.
        Quote actual = service.quote("ORD-17", "BOOK", 2);

        // Assert: real business code computed the amount.
        assertAll("quote",
                () -> assertEquals("ORD-17", actual.orderId()),
                () -> assertEquals(
                        new BigDecimal("250.00"), actual.amount())
        );

        // Observe proxy: in this config JDK proxy is preferred.
        assertTrue(AopUtils.isAopProxy(service));
        assertTrue(AopUtils.isJdkDynamicProxy(service));

        // A regular Spring AOP proxy is not a Mockito mock.
        assertFalse(Mockito.mockingDetails(service).isMock());

        // Verify mock at dependency boundary.
        verify(prices).unitPrice("BOOK");

        // Audit effect proves advice around the invocation ran.
        verify(audit).record("quote-enter", "ORD-17");
    }
}
```

### Why Does This Configuration Create a Proxy?

- `@Configuration` declares the beans in the test's `ApplicationContext`.
- `@EnableAspectJAutoProxy(proxyTargetClass = false)` enables Spring AOP under the illustrated setup.
- `@Aspect` with pointcut `bean(quoteService)` creates advice targeting the bean named `quoteService`.
- Because the bean is declared via the `QuoteService` interface, in this minimal configuration Spring can use a **JDK dynamic proxy**. The assertion `AopUtils.isJdkDynamicProxy(service)` is specific to this test configuration and **should not be copied as a fixed expectation for all Spring applications**.

### Why Verify `AuditPort` Instead of Verifying `service`?

`service` is a **real Spring AOP proxy**. It is not automatically a Mockito mock/spy; `verify(service).quote(...)` is not the right way to prove advice executed.

`audit` is a **Mockito mock** whose `record(...)` method is invoked by the real aspect. Thus:

```java
verify(audit).record("quote-enter", "ORD-17");
```

is concrete evidence that the **advice produced its expected effect**. Meanwhile:

```java
verify(prices).unitPrice("BOOK");
```

shows the **real SUT** used the catalog mock. The test does not need to know how many interceptors Spring placed in the internal chain.

### Why Does This Example Have Only One `@Test`?

Both mocks are created directly inside `@Bean` methods, whereas Spring Test **can cache the `ApplicationContext` across multiple test methods**. If multiple tests share that same context, those mocks could carry over stubbing/invocation history from earlier runs; `MockitoExtension` does not manage resets for manually created `@Bean` mocks.

The example keeps a single main test to illustrate the mechanism accurately. In a real multi-test suite, use **Spring Test's Mockito bean support matching your version**, a framework-managed reset policy, or an explicit context isolation strategy mindful of performance. Never share mutable mocks accidentally.

## 7. Original Bean, Target, and Proxy: How to Observe Object Types?

In a Spring context with AOP, you can distinguish:

```java
assertTrue(AopUtils.isAopProxy(service));

Class<?> targetClass =
        AopUtils.getTargetClass(service);
```

`targetClass` describes the **implementation type** behind the proxy. It is **not** an instance you can pass into `Mockito.verify`.

When diagnosing proxies, you can also inspect APIs like:

```java
AopUtils.isJdkDynamicProxy(service);
AopUtils.isCglibProxy(service);
```

These APIs help explain why:

- Injecting by interface succeeds while casting to the implementation fails.
- A method was not advised due to proxy/visibility constraints.
- A test sees a Spring-wrapped bean instead of the expected concrete class.

**Do not make proxy-type checks the goal of every unit test.** If the application switches from JDK proxies to class-based proxies while behavior remains valid, regular business tests should not fail just because the proxy kind changed.

### `AopTestUtils` When You Truly Need the Target Instance

Spring Test provides a utility:

```java
import org.springframework.test.util.AopTestUtils;

Object target =
        AopTestUtils.getUltimateTargetObject(service);
```

Its purpose is **retrieving the target behind an AOP proxy** in supported testing/diagnostic situations. Exercise extreme caution:

1. Distinguish the **target type** from `AopUtils.getTargetClass(...)` from the **target instance** from `AopTestUtils`.
2. Do not assume the target is a Mockito mock or spy.
3. Unwrapping multiple proxy layers has limits; with non-static `TargetSource` or scoped/dynamic proxies, do not assume a single stable singleton target exists. Improper unwrapping can cause unintended behavior.
4. **Do not invoke business methods directly on the target** if the test intends to verify AOP advice: calling the target **bypasses the proxy**.
5. Do not unwrap just to inspect every private field of the SUT; prefer public APIs and observable effects.

## 8. Spies and AOP: Verify the Exact Instance, Do Not Guess

A tricky situation arises when a **Spring bean is both AOP-proxied and wrapped in a Mockito spy**. In test setups supporting spy beans, the spy may sit **underneath a Spring AOP proxy** or be handled via a suitable wrapping mechanism.

In that case, the `@Autowired service` variable and the object actually tracked by Mockito **may not be identical**. Calling:

```java
verify(service).quote("ORD-17", "BOOK", 2);
```

can fail because `service` is a Spring proxy rather than the Mockito spy.

A cautious diagnostic sequence:

```java
Object exposedBean = service;

boolean isSpringProxy = AopUtils.isAopProxy(exposedBean);
boolean exposedIsMockitoMock =
        Mockito.mockingDetails(exposedBean).isMock();

// Only when warranted and with an appropriate target source:
Object target = AopTestUtils.getUltimateTargetObject(exposedBean);
boolean targetIsSpy = Mockito.mockingDetails(target).isSpy();
```

If `targetIsSpy` is `true`, you may consider verifying on the **exact spy instance** (after casting to the right type). Still, **do not automatically unwrap to verify every internal method**: tests become coupled to implementation details and break easily on refactoring.

### Hypothetical Example After Confirming the Target Is Actually a Spy

```java
// Illustrative only in a test where a spy bean has been properly configured.
Object targetObject = AopTestUtils.getUltimateTargetObject(service);

if (!Mockito.mockingDetails(targetObject).isSpy()) {
    throw new AssertionError("AOP target is not a Mockito spy");
}

DefaultQuoteService targetSpy = (DefaultQuoteService) targetObject;

// Having already called service.quote(...) THROUGH THE PROXY beforehand:
verify(targetSpy).quote("ORD-17", "BOOK", 2);
```

**Do not apply this snippet to the Section 6 example:** in that example, the `DefaultQuoteService` target is a real object, **not a Mockito spy**, so the check above will fail as expected. This snippet only shows how to confirm you are verifying the exact object when a test truly configures a spy bean.

### Why Not Spy the Entire SUT by Default?

If the goal is knowing the SUT calculates totals properly, `assertEquals(...)` on `Quote` is far more resilient than verifying `DefaultQuoteService.quote(...)`. If you want to know advice ran, verify the `AuditPort` mock or a meaningful advice side effect. Spying the SUT is a specialized technique for legacy or characterization tests, not a mandatory step in every Spring test.

## 9. `@MockitoBean`, `@MockitoSpyBean`, and Legacy Spring Boot APIs

Recent generations of Spring Test provide annotations to **place Mockito mocks/spies into the `ApplicationContext`**. Exact annotation names and behavior depend on the Spring Framework / Spring Boot version your project uses.

| Tool | Role | Key Notes |
| --- | --- | --- |
| Mockito `@Mock` | Creates a test-managed mock; **does not replace Spring beans**. | Useful in pure Mockito unit tests. |
| Mockito `@InjectMocks` | Attempts to inject mocks into an object instantiated for testing. | Does not create a Spring context or AOP proxies. |
| Spring Test `@MockitoBean` | Overrides/replaces a bean in the test `ApplicationContext` with a Mockito mock, in supported versions. | Ideal for isolating dependencies of a **real SUT**. |
| Spring Test `@MockitoSpyBean` | Wraps an existing bean with a spy using supported mechanisms, in supported versions. | Check spy/proxy relationships and constraints on the wrapped bean. |
| Older Spring Boot `@MockBean` / `@SpyBean` | Boot's bean mock/spy mechanism in earlier versions. | Check deprecation/replacement roadmap by version before applying. |

Never mix old and new annotations without knowing which version you are running. For example, a long-lived Spring Boot codebase uses `@MockBean`; an upgraded project can move to `@MockitoBean` per Spring Test support and the matching migration guide.

### Usage Pattern When the Project Supports `@MockitoBean`

```java
@ExtendWith(SpringExtension.class)
@ContextConfiguration(classes = ProductionConfig.class)
class QuoteWiringTest {
    @Autowired QuoteService service;

    @MockitoBean PriceCatalog prices;
    @MockitoBean AuditPort audit;

    @Test
    void behavior() {
        when(prices.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        Quote result = service.quote("ORD-17", "BOOK", 2);

        assertEquals(new BigDecimal("250.00"), result.amount());
        verify(audit).record("quote-enter", "ORD-17");
    }
}
```

This is a **version-specific integration pattern**, not a standalone file from Section 6: `ProductionConfig` must declare the SUT and aspect, and you must import `org.springframework.test.context.bean.override.mockito.MockitoBean` in supported Spring Test versions. Override mocks are managed by Spring Test according to its policy, unlike manually registering `Mockito.mock(...)` in `@Bean` methods.

**Never replace the `QuoteService` bean itself with `@MockitoBean` when the goal is to test its logic or AOP advice.** Doing so replaces the real SUT, and calls may no longer run the production implementation or proxy chain.

### When Does `@MockitoSpyBean` Make Sense?

Use a spy bean when you genuinely need **real methods to execute** while monitoring an interaction, such as a characterization test on a legacy class. However, for beans with `@Transactional`, `@Cacheable`, or `@Async`, verify which bean is being wrapped, which proxy type is exposed, and whether stubbing alters the behavior you intend to test.

Constraints around singleton/bean selection, target resolution, and reset policies must be checked for your Spring version; do not assume every scoped or prototype bean can be spied identically.

## 10. Self-Invocation: Calling via `this` Can Bypass AOP

This is a major source of confusion in Spring tests.

```java
@Service
class InvoiceService {
    public void process(String orderId) {
        // Calling another method on the current object itself.
        this.persistInvoice(orderId);
    }

    @Transactional
    public void persistInvoice(String orderId) {
        // Write to database...
    }
}
```

If the application uses **Spring AOP proxy-based transaction management**, an external caller routes through the proxy to call `process(...)`; yet the internal call `this.persistInvoice(...)` inside the target **does not pass back through the proxy**. Consequently, advice attached specifically to `persistInvoice(...)` may not be applied to self-invocations.

```mermaid
flowchart TD
    E[External caller] --> P[Spring proxy]
    P -->|process| T[InvoiceService target]
    T -->|this.persistInvoice| I[persistInvoice on the same target]
    I -.->|Does not re-enter proxy| T
    X[External caller invokes persistInvoice] --> P
    P -->|Matching advice then calls target| I
```

### Why Do Pure Mockito Tests Miss This?

In a unit test:

```java
InvoiceService sut = new InvoiceService();
sut.process("ORD-99");
```

no proxy exists, so the test only exercises plain Java code. Even if the test sees repository `save(...)` called, that **does not prove `@Transactional` opened a transaction**.

Even Spring context tests must verify the **entry point**: calling `process` differs from calling `persistInvoice` via the proxied bean. Never look at an annotation alone and assume every internal call is advised.

### Design Fixes

- **Extract the method needing its own policy into another collaborator bean**, inject it by interface, and call it through the Spring bean.
- When appropriate, place the transaction boundary on the **public method that callers actually invoke through the proxy**.
- If another AOP mechanism (such as weaving) is required, understand how it works and test it separately; do not treat it as equivalent to proxy mode.

Do not default to injecting the proxy into the target itself and calling through a self-reference: that increases coupling, creates circular dependencies, and makes designs harder to follow.

## 11. Transactions, Caching, Security, and Async: Each Mechanism Has Its Own Test Contract

| Mechanism | What Needs Verification | Avoid False Conclusions |
| --- | --- | --- |
| `@Transactional` | Correct transaction boundaries, rollback/commit as required, DB interactions if relevant. | Verifying repository `save` **does not** prove commit succeeded. |
| `@Cacheable` | Whether repeated calls hit the cache per key/condition/TTL requirements. | Unit test calling a `new` object directly does not prove caching AOP. |
| `@PreAuthorize` | Users are permitted/denied properly through method security. | Calling the target directly can bypass the security proxy. |
| `@Async` | Calls through the proxy use the configured executor; completion and exceptions are handled. | Internal calls via `this` may run synchronously instead of being intercepted. |
| Custom `@Around` | Advice runs before/after and handles outcomes or errors per contract. | `AopUtils.isAopProxy` only proves a proxy exists, **not that a specific advice ran**. |

If the requirement involves real transactions, tests should use a suitable data source and transaction manager. If the requirement is pricing logic, a pure Mockito unit test is usually enough. The goal dictates **whether a Spring context is needed**, rather than forcing every test in a Spring project to use `@SpringBootTest`.

## 12. Observing Arguments via `ArgumentCaptor` When the SUT Sits Behind a Proxy

Captors work smoothly **on dependency mocks**, even when the SUT is invoked through a Spring proxy:

```java
interface PaymentPort {
    void charge(ChargeRequest request);
}

record ChargeRequest(
        String orderId, BigDecimal amount, String currency) { }
```

Suppose `PaymentPort` is a Mockito mock injected by Spring into the real target:

```java
ArgumentCaptor<ChargeRequest> captor =
        ArgumentCaptor.forClass(ChargeRequest.class);

// Act already called the SUT through the Spring proxy.
verify(payment).charge(captor.capture());

ChargeRequest sent = captor.getValue();

assertAll("payment request",
        () -> assertEquals("ORD-17", sent.orderId()),
        () -> assertEquals(
                new BigDecimal("250.00"), sent.amount()),
        () -> assertEquals("VND", sent.currency())
);
```

This is a **variant example** with a `PaymentPort` dependency, distinct from `PriceCatalog`/`AuditPort` in Section 6. The key takeaway: the test **does not need to unwrap the SUT's proxy** to see what it sent; simply verify the right mock at the business boundary.

If you only need to check a short property of the request, `argThat(...)` works too. When the request supports value-based `equals`, `verify(payment).charge(expected)` is even cleaner. Do not use a captor just to prove captors work.

### What If the Dependency Is Also an AOP Proxy?

If `payment` is exposed as a Spring proxy wrapping a Mockito mock, `Mockito.verify(payment)` is not necessarily valid because the injected variable may be a regular proxy. Verify which object Mockito actually manages, or structure the test configuration so injection/verification is unambiguous.

Do not arbitrarily unwrap a proxy backed by a dynamic `TargetSource` just to call `verify`. In most tests, a stabler approach is **replacing mocks at unwrapped boundaries**, or asserting observable effects at the right layer.

## 13. Why Should You Avoid `verify` on Every Call of a Spring Proxy?

An easily over-specified test snippet:

```java
verify(spyService).quote("ORD-17", "BOOK", 2);
verify(spyService).validateInput(...);
verify(spyService).mapResult(...);
verifyNoMoreInteractions(spyService);
```

Even when `spyService` is genuinely a valid Mockito spy, such verification locks the test to how the implementation splits internal helpers. An internal refactor preserving outputs and effects can still break the test needlessly.

Prefer:

1. **Asserting the return value** of the real SUT.
2. **Verifying business side effects** (sending a payment command, recording audit, publishing an event).
3. **If the goal is AOP**, verifying advice effects, transactions/caching/security through the right mechanism.
4. **Checking proxy types or interceptor counts** only in dedicated configuration/wiring tests, not spread across unit tests.

`verifyNoMoreInteractions` can be helpful when every extra call to a port is truly forbidden, yet it should not be placed on a spy of the SUT after every test.

## 14. Common Mistakes and How to Fix Them

| Situation | Why It Is Dangerous | Resolution |
| --- | --- | --- |
| Calling `verify(service)` on a regular Spring proxy. | Proxy is not a Mockito mock. | Verify dependency mocks or assert advice effects. |
| Creating `@Mock Service` and assuming `@Transactional` was tested. | Service logic and Spring proxy may never run. | Use real Spring beans and test transactions at the right layer. |
| Calling `new Service(...)` and expecting `@Cacheable` to work. | No Spring proxy sits on the call path. | Call the bean injected from a caching-enabled context. |
| Unwrapping the target and calling methods directly. | Can bypass AOP. | Invoke the proxy when testing AOP behavior. |
| Casting a JDK proxy to the implementation class. | Proxy may only implement the interface. | Inject/call via the interface. |
| Verifying a spy that is not the object Spring uses. | Invocation history sits on another object. | Verify identity and `Mockito.mockingDetails`. |
| Putting every mock in `@Mock` fields expecting Spring to auto-inject them. | `MockitoExtension` does not replace Spring context beans. | Use bean override annotations or deliberate mock bean configuration. |
| Replacing the SUT with `@MockitoBean`. | The real SUT gets mocked away. | Mock dependency ports; keep the SUT real. |
| Testing `this.method()` as if it goes through a proxy. | Self-invocation bypasses proxy-based advice. | Extract a collaborator or pick the right external boundary. |
| Treating `AopUtils.isAopProxy` as proof of transaction commit. | Proxy exists, yet advice/DB behavior may differ from expectations. | Test real effects per contract. |
| Calling `Mockito.reset(...)` everywhere on shared mock beans. | Can hide invocation history and create order-dependent tests. | Use Spring Test mock management/reset or isolate fixtures. |
| Keeping manual `@Bean` mocks across multiple tests in a cached context unmanaged. | Stubbing and interaction history can leak. | Manage lifecycle/reset per version or isolate contexts. |
| Trying to spy a class with complex I/O in its constructor. | Spy can trigger real logic and external resources. | Extract an adapter/factory and inject mocks/fakes. |
| Verifying exact order of AOP advisors when not part of the contract. | Advice chain configuration can change while behavior stays right. | Assert order only when order is an actual requirement. |

## 15. Diagnostic Workflow When a Test Sees the "Wrong" Bean

Suppose a test hits `NotAMockException` or `ClassCastException`:

**Step 1 — Identify what object the test actually holds.**

```java
Object bean = service;
boolean isProxy = AopUtils.isAopProxy(bean);
boolean isMockitoMock =
        Mockito.mockingDetails(bean).isMock();
boolean isMockitoSpy =
        Mockito.mockingDetails(bean).isSpy();
```

**Step 2 — Inspect proxy kind and target class.**

```java
boolean isJdk = AopUtils.isJdkDynamicProxy(bean);
boolean isCglib = AopUtils.isCglibProxy(bean);
Class<?> targetClass = AopUtils.getTargetClass(bean);
```

**Step 3 — Clarify what the test intends to prove.**

- SUT logic? Call the real SUT and assert results.
- Advice executed? Observe the aspect's effect such as an audit mock.
- Real transactions? Use a Spring integration test with a suitable transaction/database setup.
- Dependency interactions? Verify **dependency mocks**.
- Spy bean? Confirm where the spy actually sits and that the test configured it properly.

**Step 4 — Check whether calls go through the proxy or directly to the target.**

If code calls `new Service(...)`, or calls `this.innerMethod()` on the target, interception may have been bypassed. Do not tweak stubbing data when the root cause is that **the call path misses the Spring proxy**.

**Step 5 — Review context and mock lifecycle.**

Which context was the mock bean registered in? Is Spring Test caching the context? Are two beans sharing a type or qualifiers causing the wrong bean to be injected? Was a mock created in the test while the SUT received a different bean?

**Step 6 — Fix at the right layer.**

Do not use `lenient()` to cure `NotAMockException`; do not enable `proxyTargetClass = true` just to cast a bean. Align the test with the exact object and the exact contract.

## 16. Decision Table by Testing Goal

| Goal | Preferred Approach | What to Check |
| --- | --- | --- |
| Pricing, validation, mapping inside a service | JUnit 5 + `MockitoExtension`; inject mock/fake dependencies. | Assertions on values/exceptions; verify essential ports. |
| Does Spring create a proxy for the bean? | Small Spring context + `AopUtils`. | `isAopProxy`, proxy kind if needed. |
| Does custom advice run? | Call Spring bean through proxy; mock the aspect's effect port. | Audit effect or public state produced by advice. |
| Real transaction commit/rollback | Spring integration test with suitable DB/transaction manager. | Committed/rolled-back data; real boundaries. |
| Caching works via advice | Spring cache test with a suitable cache manager. | Cache behavior by key, expiry/eviction if required. |
| Method security interceptor | Spring Security test with method security enabled. | Right principal/authority, denied/allowed. |
| SUT must send a request to a payment gateway | Mock the port; `ArgumentCaptor`/`argThat` when needed. | Amount, order ID, currency, and required count. |
| Legacy spy bean underneath a Spring proxy | Test with proper spy bean config and target diagnostics. | Verify only the exact spy instance and crucial interactions. |
| Code currently uses self-invocation | Refactor into a collaborator or change boundaries. | Advice runs on the intended public entry point. |

### Balancing Speed and Reliability

- **Unit tests without a Spring context** are typically fast and free of environmental dependencies; suitable for most business scenarios.
- **Small Spring context tests** like `@ContextConfiguration` verify wiring/AOP at a moderate startup cost.
- **`@SpringBootTest`** can suit broad integration scenarios, yet is not a default requirement for testing a multiplication or mapping.

Use many unit tests for logic and targeted Spring integration tests for proxies/AOP. When tests require external systems, isolate adapters or use controlled test environments.

## 17. Pre-Code-Review Checklist for Tests

1. **Is the SUT a real object?** Do not replace the bean under test with a Mockito mock.
2. **Does the test really need Spring AOP?** If not, prefer pure unit tests.
3. **If AOP is needed, does the test call the bean from the Spring context through its proxy?**
4. **Is the bean a JDK proxy or class-based proxy?** Inspect only when needed; avoid reckless casts.
5. **Is `Mockito.verify` called on an actual Mockito mock/spy?**
6. **Was the target unwrapped?** Never invoke the target directly when verifying advice.
7. **Is self-invocation or a `private`/`final` method preventing advice from running?**
8. **Are dependency mocks actually injected into the target?** Never assume `@Mock` fields automatically replace beans.
9. **Do mock/spy bean annotations match the Spring Test/Boot version?**
10. **Is stubbing scoped to the test branch?** Avoid resets/`lenient` to hide broken setup.
11. **Are business outputs asserted before verifying interactions?**
12. **Is there evidence of the advice's effect?** Do not stop at asserting `isAopProxy`.
13. **Is request data checked via captors/matchers at the right level?**
14. **Are test contexts isolated or mock resets managed according to lifecycle?**
15. **Avoid over-constraining proxy types or advice order** unless it is part of the contract.
16. **If real transactions/caching/security are required, are there tests at the right integration layer?**

## 18. Self-Check Questions

**1. Does `@Autowired CheckoutService service` guarantee `service` is a direct instance of `DefaultCheckoutService`?**  
No. If Spring AOP applies, the bean may be a proxy. With a JDK dynamic proxy, the variable implements `CheckoutService` without having type `DefaultCheckoutService`.

**2. Can you call `verify(service).checkout(...)` on an ordinary Spring AOP proxy?**  
Not by default. `verify` requires an object managed by Mockito; a regular Spring proxy is not a Mockito mock. Assert outputs and verify dependency mocks or advice effects instead.

**3. What does `AopUtils.isAopProxy(service)` prove?**  
It indicates the bean is a Spring AOP proxy. By itself, it does not prove a specific advice executed, a transaction committed, or a cache was used.

**4. Why doesn't a unit test with `new DefaultQuoteService(prices)` test `@Transactional`?**  
Because no Spring context or proxy participates. Unit tests check the class's Java logic, not Spring's transaction advice.

**5. Does `AopUtils.getTargetClass(service)` return the target instance?**  
No. It returns target type information. When you genuinely need to inspect the target instance, Spring Test provides `AopTestUtils`, though you must consider the target source and avoid calling it directly when testing AOP.

**6. Why can `NotAMockException` occur even when `service` is a proxy?**  
Because a Spring proxy is not necessarily a Mockito mock. "Being a proxy" and "being a mock" are independent properties.

**7. If a test replaces `QuoteService` with `@MockitoBean`, what is lost?**  
The SUT's real implementation does not run during normal mock calls; the test no longer proves the real service's logic or transaction advice. Replace dependencies like `PriceCatalog` instead.

**8. Does `@MockitoBean` work in every Spring/Boot version?**  
No. APIs depend on version. Projects may use `@MockBean` on older Boot versions; check dependencies and corresponding migration guides.

**9. Does `this.persistInvoice()` inside the same target go through the Spring AOP proxy?**  
In typical proxy-based Spring AOP, **no**. Self-invocation bypasses the proxy, so advice attached solely to that method may not run.

**10. What should the test observe to prove the `@Around` aspect in the example ran?**  
Verify the `audit.record("quote-enter", "ORD-17")` effect on the Mockito mock while asserting the output computed by the SUT invoked through the Spring proxy.

**11. If the proxy is a JDK dynamic proxy, is casting to the implementation always safe?**  
No. Inject by interface. Cast only when the runtime type truly permits it and there is a valid reason.

**12. Why shouldn't you verify every helper on an SUT spy?**  
Because the test becomes bound to implementation details. Renaming helpers or refactoring internals can break the test even when outputs and business effects stay unchanged.

**13. When Spring caches an `ApplicationContext` across tests, what issue can mocks registered manually with `@Bean` encounter?**  
Mocks retain stubbing state and invocation history; if reset/isolation is not managed, later tests may observe calls from earlier tests. Use appropriate Spring Test mechanisms or design isolated fixtures.

**14. Can `@Transactional` and `@Cacheable` be thoroughly tested solely by Mockito verifying a repository?**  
No. Repository verification only shows a call happened, not that a transaction committed, rolled back, or hit cache. Test the real effects of those mechanisms at the right layer.

**15. Should you always use `@SpringBootTest` for unit tests in a Spring application?**  
No. Logic unit tests are usually enough with JUnit 5 + Mockito; use a Spring context when the goal is wiring, proxies, AOP, or integration contracts.

**Conclusion:** In a Spring application, **an injected bean may be an AOP proxy**, distinct from the **real target executing logic** and distinct from a **Mockito mock/spy**. Use `AopUtils`/`Mockito.mockingDetails` to distinguish objects when diagnosing, call the **bean through its proxy** when testing advice, and place `verify` on **the right mocks at dependency boundaries**. Avoid calling targets directly or relying on self-invocation when expecting AOP to work, never replace the real SUT with a mock, and pick pure unit tests or Spring context tests based on what needs proving.
