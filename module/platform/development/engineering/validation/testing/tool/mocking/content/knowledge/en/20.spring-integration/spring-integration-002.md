# Distinguishing `@Mock` from Replacement Beans in `ApplicationContext`

## 1. Both Are Mockito Mocks, Used in Different Places

In Java unit tests, Mockito lets you replace a repository, HTTP client, or payment gateway with a **mock** so the class under test runs without real infrastructure. When moving to testing Spring applications, there is a crucial distinction: **creating a mock in the test class does not automatically replace the bean Spring injects into the service**.

Consider a service receiving its dependency via constructor:

~~~java
final class PaymentService {
    private final PaymentGateway gateway;

    PaymentService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    boolean pay(String orderId, long amountCents) {
        if (orderId == null || orderId.isBlank()
                || amountCents <= 0L) {
            throw new IllegalArgumentException("Invalid request");
        }
        return gateway.authorize(orderId, amountCents);
    }
}
~~~

There are two common testing styles:

1. **Pure Mockito unit test:** the test instantiates `PaymentService` via `new PaymentService(gatewayMock)`. `@Mock` is enough because the test **passes the mock itself** into the service; there is no need to create a Spring `ApplicationContext`.
2. **Spring context test:** Spring creates `PaymentService` and injects the `PaymentGateway` bean from the `ApplicationContext`. To make Spring inject a mock instead of the real bean, you must declare a **bean override in the test context**, such as `@MockitoBean` in supported Spring Framework versions.

The key point:

> `@Mock` creates a Mockito object within the scope of the test. A bean override creates or replaces a **bean inside the Spring ApplicationContext**, ensuring that other beans constructed by Spring receive the replacement object when dependency injection occurs.

Both tools can use the same Mockito APIs like `when(...)` and `verify(...)`, but they differ in **ownership, injection mechanism, and startup cost**.

In the **Spring Integration** chapter, this lesson helps you pick the right tool to isolate dependencies, distinguish unit tests from context tests, avoid verifying the wrong mock instance, and prevent brittle tests when Spring configuration changes.

## 2. Comparison Table: `@Mock`, `@MockitoBean`, and `@MockBean`

| Criterion | Mockito `@Mock` | Spring Test `@MockitoBean` | Legacy Spring Boot `@MockBean` |
| --- | --- | --- | --- |
| Import | `org.mockito.Mock` | `org.springframework.test.context.bean.override.mockito.MockitoBean` | `org.springframework.boot.test.mock.mockito.MockBean` |
| Who manages it? | Mockito / `MockitoExtension` or Mockito initialization mechanism. | Spring TestContext, via the bean override mechanism. | Spring Boot Test in versions that provide this annotation. |
| Automatically replaces a bean in `ApplicationContext`? | **No.** | **Yes**, following bean lookup and override rules. | **Yes**, following the Spring Boot Test mechanism of supported versions. |
| Service under test created by | Usually `new` or `@InjectMocks`. | Usually created by Spring and `@Autowired` into the test. | Usually created by Spring and `@Autowired` into the test. |
| Requires loading a Spring context? | No, if using pure Mockito only. | Yes, within a test that has a Spring TestContext. | Yes, within a test that has a Spring Boot TestContext. |
| Can use `when/verify`? | Yes. | Yes; the replacement object is a Mockito mock. | Yes; the replacement object is a Mockito mock. |
| Typically used when | Testing the logic of a single class and isolating collaborators. | Testing bean wiring, slices, or behavior that requires a Spring context. | Older Spring Boot projects or code not yet migrated to the new API. |

### Version Note

`@MockitoBean` belongs to **Spring Framework TestContext starting in Spring Framework 6.2**, and is used in **Spring Boot 3.4+** projects with compatible dependencies. `@MockBean` is the Spring Boot API widely used in earlier versions; starting with Spring Boot 3.4, it has been **marked deprecated** in favor of migrating to the Spring Framework API.

Therefore, **do not mechanically mix instructions from both library generations**: in an older Boot project that does not yet have `@MockitoBean`, code using the new annotation will not compile. In projects with Spring Framework 6.2+, prefer `@MockitoBean` according to the documentation for the version in use. The main examples in this lesson select **Spring Boot 3.4.x / Spring Framework 6.2.x** to present one concrete platform clearly, without claiming it is the latest release set.

## 3. Two Very Different Dependency Injection Diagrams

### Mockito Unit Test: The Test Controls the Object Graph

~~~text
JUnit + MockitoExtension
        |
        +--> @Mock PaymentGateway
        |
        +--> new PaymentService(gatewayMock)
                         |
                         v
                    gatewayMock

Does not start a Spring ApplicationContext.
~~~

The test verifies the real `PaymentService`, yet **does not verify whether Spring registers the bean or injects the right qualifier**. This is usually the fast, focused, and preferred choice when an object has only a few clear dependencies.

### Spring Context Test: Spring Controls the Object Graph

~~~text
Spring TestContext
        |
        v
ApplicationContext
        |
        +--> @Bean PaymentGateway [replaced by mock via @MockitoBean]
        |
        +--> @Bean PaymentService
                 |
                 +--> constructor injection PaymentGateway
                           |
                           v
                       mock bean
        |
        +--> @Autowired PaymentService into the test
        +--> @MockitoBean PaymentGateway into the test
~~~

The test can now verify both **behavioral results** and **whether the bean is actually wired to the replacement mock**. In exchange, creating a Spring context is usually more expensive than a pure Mockito unit test.

**Do not confuse "Spring context loaded" with "integration testing all real infrastructure"**: if `PaymentGateway` has been replaced by a mock, the test does not call the real gateway and does not prove that the actual payment adapter works properly.

## 4. Pure Unit Test: `@Mock` Is Enough

The following example is a self-contained test file requiring no Spring:

~~~java
package demo;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class PaymentServiceUnitTest {

    interface PaymentGateway {
        boolean authorize(String orderId, long amountCents);
    }

    static final class PaymentService {
        private final PaymentGateway gateway;

        PaymentService(PaymentGateway gateway) {
            this.gateway = gateway;
        }

        boolean pay(String orderId, long amountCents) {
            if (orderId == null || orderId.isBlank()
                    || amountCents <= 0) {
                throw new IllegalArgumentException(
                    "Invalid payment request");
            }
            return gateway.authorize(orderId, amountCents);
        }
    }

    @Mock
    PaymentGateway gateway;

    @Test
    void approvedPaymentReturnsTrue() {
        when(gateway.authorize("ORD-21", 259_900L))
            .thenReturn(true);

        // Test instantiates the real object and injects the mock.
        PaymentService service = new PaymentService(gateway);

        assertTrue(service.pay("ORD-21", 259_900L));
        verify(gateway).authorize("ORD-21", 259_900L);
    }

    @Test
    void invalidInputDoesNotContactGateway() {
        PaymentService service = new PaymentService(gateway);

        assertThrows(IllegalArgumentException.class,
            () -> service.pay(" ", 259_900L));

        verifyNoInteractions(gateway);
    }
}
~~~

**Why does this run without Spring?**

- `@ExtendWith(MockitoExtension.class)` initializes the `@Mock` field for each test and manages the Mockito lifecycle.
- `PaymentService` is instantiated with `new`, receiving the exact `gateway` that the test stubbed.
- `when(...)` specifies the mocked return value; `verify(...)` confirms an important business interaction occurred.
- The invalid-input test stubs nothing, because the service must reject **before** touching the gateway.
- There is no `@SpringBootTest`, `@Autowired`, or `ApplicationContext` to load.

If the goal is solely **validation rules and calling the gateway**, this approach is usually fast, simple, and unaffected by bean configuration changes.

### Is `@InjectMocks` Spring Injection?

No. Mockito can also construct `PaymentService` using:

~~~java
@Mock
PaymentGateway gateway;

@InjectMocks
PaymentService service;
~~~

In a test class with `MockitoExtension`, `@InjectMocks` attempts to create or inject mocks/spies into the annotated target according to Mockito's capabilities and rules. This is **not** Spring's `@Autowired`, does not read all Spring bean definitions, and does not verify container configuration.

When a service has a clear constructor, writing `new PaymentService(gateway)` is usually more transparent because you see exactly which dependencies are passed. `@InjectMocks` is helpful in some tests, but it does not turn a unit test into a Spring context test.

## 5. Spring Context Test: Replacing a Real Bean with `@MockitoBean`

In this example, we intentionally create a minimal `ApplicationContext`:

- There is a real `PaymentGateway` bean (`OfflinePaymentGateway`), to demonstrate **replacement**.
- There is a `PaymentService` bean, instantiated by Spring via constructor injection.
- The test declares `@MockitoBean(enforceOverride = true)` for `PaymentGateway`.
- After the context is built, the test uses `@Autowired PaymentService` and verifies that the service receives the mock replaced into the context.

### 5.1. Illustrative Maven Dependencies

The project uses Spring Boot 3.4.x or a compatible Spring Boot/Spring Framework set:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The dependency snippet above **assumes the project already uses the Spring Boot parent or BOM for version management**. Do not add a separate Mockito/JUnit version independently when Spring Boot manages a compatible dependency set. To use `@MockitoBean`, make sure `spring-test` in the dependency tree has this API (Spring Framework 6.2+).

### 5.2. Self-Contained Test File

Create `src/test/java/demo/SpringBeanReplacementTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@SpringBootTest(classes = SpringBeanReplacementTest.TestApp.class)
class SpringBeanReplacementTest {

    interface PaymentGateway {
        boolean authorize(String orderId, long amountCents);
    }

    // Real implementation, never called once the bean is replaced.
    static final class OfflinePaymentGateway
            implements PaymentGateway {

        @Override
        public boolean authorize(String orderId, long amountCents) {
            throw new IllegalStateException(
                "Do not call the real gateway in the context test");
        }
    }

    static final class PaymentService {
        private final PaymentGateway gateway;

        PaymentService(PaymentGateway gateway) {
            this.gateway = gateway;
        }

        boolean pay(String orderId, long amountCents) {
            if (orderId == null || orderId.isBlank()
                    || amountCents <= 0L) {
                throw new IllegalArgumentException(
                    "Invalid payment request");
            }
            return gateway.authorize(orderId, amountCents);
        }
    }

    @SpringBootConfiguration
    @Import(Wiring.class)
    static class TestApp {
        // Minimal root Spring Boot test configuration.
    }

    @Configuration(proxyBeanMethods = false)
    static class Wiring {

        @Bean
        PaymentGateway paymentGateway() {
            return new OfflinePaymentGateway();
        }

        @Bean
        PaymentService paymentService(PaymentGateway gateway) {
            return new PaymentService(gateway);
        }
    }

    @Autowired
    ApplicationContext applicationContext;

    @Autowired
    PaymentService paymentService;

    @MockitoBean(enforceOverride = true)
    PaymentGateway paymentGateway;

    @Test
    void replacementIsTheBeanActuallyInjectedBySpring() {
        // The bean fetched from context is the exact Mockito mock on the test field.
        assertSame(
            paymentGateway,
            applicationContext.getBean(PaymentGateway.class));

        when(paymentGateway.authorize("ORD-21", 259_900L))
            .thenReturn(true);

        assertTrue(paymentService.pay("ORD-21", 259_900L));
        verify(paymentGateway).authorize("ORD-21", 259_900L);
    }

    @Test
    void gatewayCanRejectPaymentWithoutCallingRealAdapter() {
        when(paymentGateway.authorize("ORD-22", 100_000L))
            .thenReturn(false);

        assertFalse(paymentService.pay("ORD-22", 100_000L));
        verify(paymentGateway).authorize("ORD-22", 100_000L);
    }

    @Test
    void invalidPaymentDoesNotUseReplacementBean() {
        assertThrows(IllegalArgumentException.class,
            () -> paymentService.pay(" ", 100_000L));

        verifyNoInteractions(paymentGateway);
    }
}
~~~

Here `@SpringBootTest` enables testing with a Spring context. `TestApp` and `Wiring` provide the exact beans needed for the example, avoiding scanning the entire real application.

When Spring creates `PaymentService`, the `PaymentGateway` dependency is resolved to the replaced **mock bean**. Therefore:

1. `applicationContext.getBean(PaymentGateway.class)` is the same instance as the `paymentGateway` field on the test (verified with `assertSame`).
2. `paymentService` is **injected by Spring** from the `ApplicationContext`, not instantiated by the test itself.
3. `verify(paymentGateway).authorize(...)` observes calls made by the service because the service is using **that exact replacement bean**.
4. The real method `OfflinePaymentGateway.authorize(...)` does not run when the test calls the service, because the bean has been replaced.
5. `@MockitoBean(enforceOverride = true)` requires the target bean to exist to **override** it; if the target bean is missing, context setup fails rather than silently creating a new bean.

You do not need to add `@ExtendWith(MockitoExtension.class)` just to make `@MockitoBean` work. `@SpringBootTest` integrates with Spring TestContext/`SpringExtension`; bean override mechanics and mock lifecycles here are managed by Spring Test, not merely by Mockito's `@Mock` annotation.

Run in a Maven project with an appropriate JUnit Jupiter configuration:

~~~powershell
mvn -Dtest=SpringBeanReplacementTest test
~~~

The expected result for this file is **3 tests, 0 failures, 0 errors** when the Spring Test version supports `@MockitoBean` and the Spring Boot context is configured as in the example. This is an expected result, not information from running Maven in this workspace.

## 6. Why Cannot `@Mock` Replace a Bean Automatically?

Suppose a test has `@SpringBootTest`, Spring has created `PaymentService` in the context, and we merely add:

~~~java
@Mock
PaymentGateway paymentGateway;

@Autowired
PaymentService paymentService;
~~~

This is **not how you replace a bean**. Even if `@Mock` is initialized by `MockitoExtension` or `openMocks(...)`, it is still just a field on the test. Spring does not automatically decide to use that field in place of the `PaymentGateway` bean registered in the context.

A likely scenario:

~~~text
ApplicationContext:
    Real PaymentGateway -------> PaymentService bean

Test instance:
    @Mock PaymentGateway mock (a separate object)

when(mock.authorize(...)).thenReturn(true)
paymentService.pay(...)
verify(mock).authorize(...) -> Wanted but not invoked
~~~

In the worst case, `paymentService.pay(...)` still calls the real gateway, causing the test to accidentally hit an external environment or throw an exception. Therefore, if the service is obtained via `@Autowired` from the context, **do not assume a standalone `@Mock` field has automatically replaced the service's dependency**.

The right fix depends on your goal:

- If you only want to test service logic, **drop the Spring context** and instantiate `new PaymentService(mock)` yourself.
- If you want to test Spring wiring/slices, use **`@MockitoBean`** to register a replacement bean in the context and obtain the service via `@Autowired`.

Avoid fixing this by adding `@InjectMocks PaymentService service` to a Spring context test while also having another `@Autowired` service. Doing so can leave **two `PaymentService` instances**, one created by Mockito and one managed by Spring; the test can easily stub or verify the wrong object.

## 7. How Does `@MockitoBean` Replace Beans?

### By Type, Name, and Qualifier

With a **single bean** of type `PaymentGateway`, declaring:

~~~java
@MockitoBean
PaymentGateway paymentGateway;
~~~

is usually enough for Spring Test to identify the bean to replace. If there are **multiple beans of the same type**, you must specify which bean belongs to the test contract, for instance using an appropriate name or qualifier:

~~~java
@MockitoBean(name = "primaryPaymentGateway")
PaymentGateway primaryPaymentGateway;
~~~

And if configuration strictness must be preserved:

~~~java
@MockitoBean(
    name = "primaryPaymentGateway",
    enforceOverride = true)
PaymentGateway primaryPaymentGateway;
~~~

These snippets illustrate **bean selection syntax**, not additions to the main test. `name` must match the exact bean name registered in the real application.

**Important:** by default `@MockitoBean` can apply a **replace-or-create** strategy: if no suitable bean is found to replace, the framework may create a new mock bean. This is a useful feature for supplying a dependency to a test context, but it can also **mask the fact that an expected bean was never registered**.

If the test is written to verify **replacing an exact bean that must exist**, use `enforceOverride = true` as in the main example. If the test merely needs a fake collaborator for a slice context, allowing bean creation can be a valid intent.

### When Is the Bean Replaced?

Spring TestContext processes bean overrides while preparing the context/bean definitions, before the relevant dependencies are injected into service beans under normal configuration. As a result, `PaymentService` receives the replacement object when Spring builds the bean.

There is no need to manually call `applicationContext.getBeanFactory().registerSingleton(...)` in individual tests to insert a mock. Manually mutating the bean factory after the context is built is usually complex and may fail to replace references the service already holds.

### What If a Bean Was Autowired via Field or Qualifier?

Depending on configuration, Spring can select beans based on type, qualifier, and name. The test must ensure the **bean override targets the exact bean that the service actually injects**. When multiple gateways exist, replacing the wrong bean can lead to two symptoms:

1. `verify(...)` on the mock sees no interactions because the service uses a different bean.
2. The service keeps calling the real implementation even though the test has a Mockito mock field.

In that situation, inspect the bean definitions, qualifiers at the injection point, and `@MockitoBean(name = ...)`; do not rush to switch matchers to `any()` because the root cause is not in the call arguments.

## 8. `@MockBean` in Legacy Spring Boot Code and Migration Direction

Many Spring Boot codebases prior to 3.4 contain the pattern:

~~~java
import org.springframework.boot.test.mock.mockito.MockBean;

@SpringBootTest
class LegacyPaymentContextTest {

    @MockBean
    PaymentGateway gateway;

    @Autowired
    PaymentService service;
}
~~~

`@MockBean` here is the **Spring Boot Test API** for adding or replacing a mock bean in the context, not pure `@Mock`. Since Spring Boot 3.4, this annotation has been marked deprecated and compatible applications can migrate to:

~~~java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@SpringBootTest
class PaymentContextTest {

    @MockitoBean
    PaymentGateway gateway;

    @Autowired
    PaymentService service;
}
~~~

These are two **version comparison snippets**, not standalone runnable files: `PaymentGateway` and `PaymentService` must be defined and the context must have corresponding configuration.

**Do not swap imports mechanically across every project.** Spring Framework 6.2+ introduces a new bean override mechanism; some attributes, reset options, bean lookup rules, or extension integrations differ. When upgrading, re-run context tests to ensure the right bean is actually replaced and all semantics required by the tests remain intact.

If a project is still on an older Spring Boot version without `@MockitoBean`, you can continue using `@MockBean` per the API supported by that version. The takeaway here is **distinguishing standalone mocks from mocks managed by Spring in the context**, rather than forcing every project onto one import regardless of version.

## 9. `@MockitoBean` Is Not Like `@MockitoSpyBean`

When learning bean overrides, distinguish a **mock that replaces all behavior** from a **spy wrapping a real bean**:

| Option | Behavior of Unstubbed Methods | When to Use |
| --- | --- | --- |
| Pure `@Mock` | Mockito returns default values if unstubbed. | Unit tests without starting Spring. |
| `@MockitoBean` | Bean in context is replaced by a Mockito mock; unstubbed calls use Mockito defaults. | Need container, but must isolate a collaborator. |
| `@MockitoSpyBean` | Wraps a real bean with a Mockito spy; unstubbed methods usually run for real. | Need to observe or intercept part of a real bean's behavior in a controlled way. |

With a Spring spy, real methods **can write to a database, make HTTP calls, or mutate state**, because it is not an empty mock. When stubbing a spy, consider using the `doReturn(...).when(spy).method(...)` API family to avoid accidentally calling the real method while setting up with `when(spy.method())`.

Do not use `@MockitoSpyBean` simply in place of `@MockitoBean` when you want to ensure the test does not touch infrastructure. Spies serve a different purpose and can make tests harder to control if the real bean has side effects.

## 10. Lifecycle, Reset, and the Cost of a Spring Context

### `@Mock` in Unit Tests

With `MockitoExtension` and JUnit Jupiter's default lifecycle, mocks are managed per test. Stubs and verifications from test A should not become preconditions for test B.

### Mock Beans in Spring Context Tests

Spring TestContext uses **ApplicationContext caching** to avoid rebuilding the entire context for every test. Therefore, do not assume Spring loads a fresh context when moving to another test. Mockito bean override utilities manage/reset mocks between tests according to supported settings; under default configuration there is usually a **reset after each test**.

Several consequences:

- Do not use `verify` history from an earlier test as a precondition for a later test.
- Do not leave stubbing on a mock bean expecting it to persist across the whole test suite.
- Do not overuse `@DirtiesContext` just to "clean Mockito": it forces Spring to discard the cached context, which is usually far slower than the appropriate mock reset mechanism.
- If beans are replaced with different configurations across test classes, Spring may create **separate cached contexts**; a test suite with many unnecessary overrides can become significantly slower.

### Is Strict Stubbing the Same?

`MockitoExtension` usually applies strict stubbing to mocks it manages. With Spring Test bean overrides, mock initialization/reset is **managed by Spring**, and you should not assume the exact strictness rules, lifecycle, and `UnnecessaryStubbingException` reporting are identical to a unit test using only `MockitoExtension`.

To reduce redundant setup in both kinds of tests, still declare:

~~~java
when(gateway.authorize("ORD-21", 259_900L))
    .thenReturn(true);
~~~

**inside the exact test that needs it**, not in a shared `@BeforeEach` that also runs for validation tests that never call the gateway. This keeps tests self-contained and maintainable even when the specific strictness mechanics of the two test types differ.

## 11. When to Choose a Unit Test, Slice Test, or `@SpringBootTest`?

| Goal | Recommended Setup | Reason |
| --- | --- | --- |
| Check `PaymentService` logic, validation, gateway interaction | **JUnit + `@Mock` + real service via `new`**. | Fast, minimal Spring configuration coupling, failures easy to pinpoint. |
| Check a controller with Spring MVC mapping/validation | **`@WebMvcTest`** with mock beans for suitable dependencies. | Loads MVC scope instead of the full application. |
| Check that Spring injects the right bean, qualifier, profile, or configuration | **Spring context test** with selective `@MockitoBean`. | Has a real container to verify wiring; mocks only at boundaries needing isolation. |
| Check Spring Security filters, transaction wiring, or complex bean lifecycle | Appropriate Spring test context, replacing only external dependencies when needed. | Part of the behavior lives inside the container, which pure unit tests can miss. |
| Check real repository/JPA mapping | `@DataJpaTest` or integration test with a test database. | Replacing the repository with a mock will not test queries or real mappings. |
| Check that a real HTTP/DB/queue adapter works correctly | Integration/contract test in an isolated test environment. | A mock bean does not execute the real adapter. |

Example with an MVC slice:

~~~java
@WebMvcTest(OrderController.class)
class OrderControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    OrderService orders;

    // Test MVC request/response here.
}
~~~

This is a **structural sketch**, not a standalone test file: `OrderController`, `OrderService`, imports, and corresponding endpoints are required. The point is to show that when a controller created by Spring MVC Test needs a dependency, a replacement mock bean can supply that collaborator inside the slice context.

**Good practice:** do not use `@SpringBootTest` for every test just because the project uses Spring Boot. A pure service with constructor injection usually needs no container to prove its logic.

## 12. Diagnosing Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `Wanted but not invoked` when verifying an `@Mock` field | The `@Autowired` service uses a different Spring bean, not the field mock. | Use a unit test injecting `@Mock` manually, or replace the bean with `@MockitoBean`. |
| Test calls real HTTP despite creating `@Mock Gateway` | The mock is not wired into the `ApplicationContext` object graph. | Check wiring and use a bean override at the right scope. |
| Context fails to load after `@MockitoBean(enforceOverride = true)` | No suitable bean found to override. | Check bean definitions, type, name, and qualifier; if you want to **add** a new bean, do not enforce override. |
| Test replaces the wrong bean sharing an interface | Multiple `PaymentGateway` beans exist; selection by type/name is ambiguous. | Use `name`/`@Qualifier` matching the bean the service receives. |
| Cannot resolve `@MockitoBean` at compile time | `spring-test` is too old or dependencies are out of sync. | Check the Spring Framework version; on older Spring Boot use the API supported by that version. |
| Test expects `@MockBean` but Boot upgrade shows deprecation warnings | Legacy API is retained for compatibility during transition. | Evaluate migrating to `@MockitoBean` and run tests to protect semantics. |
| Stubbing disappears between two tests | The mock bean was reset according to the test lifecycle. | Each test declares the stubbing it needs; do not rely on an earlier test. |
| Context tests are slow | Broad context loading, many overrides, or unshared context cache. | Prefer unit tests/slices and reduce configuration differences across test classes. |
| `@MockitoSpyBean` accidentally triggers I/O | Spy still runs unstubbed real methods. | Choose a full mock replacement, or isolate I/O with a clearer design. |
| Test is green yet real payments do not run | Gateway was mocked so no real HTTP/transaction occurred. | Add integration/contract tests specifically for the adapter. |

### A Tricky Pitfall: Bean Overrides Can Mask Missing Configuration

Suppose a Spring slice test lacks a `PaymentGateway` bean. If the test writes `@MockitoBean PaymentGateway gateway`, Spring TestContext can **add a mock bean** to satisfy the dependency. The test runs, yet that does not prove the production application defines a `PaymentGateway` bean under the corresponding profile.

This is not necessarily an error: in a controller slice, supplying a mock dependency can be completely intentional. However, if the test is meant to confirm that the application configures the gateway properly, you must use `enforceOverride = true` where supported and check the appropriate context.

**Ask before replacing a bean:** "Does this test need *a fake collaborator to exercise a branch*, or does it need *to prove the real bean exists and is wired properly*?" Those two goals lead to different override strategies.

## 13. Practice Exercises and Evaluation Criteria

Starting from `PaymentServiceUnitTest` and `SpringBeanReplacementTest` above, try these independent scenarios:

1. **Measure conceptual cost:** list the components needed to run the `@Mock` unit test versus the `@MockitoBean` context test. Only the second requires an `ApplicationContext` and bean configuration.
2. **Distinguish instances:** in the context test, keep `assertSame(paymentGateway, applicationContext.getBean(PaymentGateway.class))`. Explain why this proves the mock belongs to Spring's object graph.
3. **Break it intentionally:** change the `@MockitoBean` field to `@Mock` and configure a separate Mockito mock in an experimental test. Observe why the Spring-created `PaymentService` does not necessarily use that mock. Restore the proper override immediately.
4. **Test invalid input:** run the test without stubbing `PaymentGateway` and confirm `verifyNoInteractions(...)`. Do not add unnecessary "just in case" stubs.
5. **Detect a missing bean:** temporarily remove the `@Bean PaymentGateway paymentGateway()` declaration from the test configuration while keeping `@MockitoBean(enforceOverride = true)` and observe the context creation failure. Compare with the meaning of replace-or-create.
6. **Multiple implementations:** suppose the application has `primaryPaymentGateway` and `backupPaymentGateway`. Write a test configuration that overrides only the bean the service injects, avoiding name and qualifier mismatches.
7. **Choose test levels:** for service validation, Spring MVC controller wiring, JPA queries, and HTTP adapters, decide which tests should use `@Mock`, `@MockitoBean`, slice tests, or real integration tests.

Before finishing a Spring test that uses Mockito, check:

- Is the object under test **instantiated by the test** or **injected by Spring**?
- Is the mock passed directly into the constructor, or is it a **bean replaced by Spring**?
- Does the bean override select the right type/name/qualifier?
- Is the test loading a Spring context merely to assert pure logic?
- Are there unused stubs, excessive interaction verifications, or accidental calls to real implementations?
- If a dependency is replaced with a mock, is there another test checking the real adapter/DB/HTTP at the appropriate level?

**Completion criteria:** learners can explain why `@Mock` **does not automatically replace beans in `ApplicationContext`**, know how to use `@MockitoBean` (or `@MockBean` in projects using the legacy API) to replace dependencies of a Spring-managed service, and choose a cost-effective test level that still protects the right contract.

**Key takeaway:** `@Mock` manages **a fake object within a Mockito test's scope**; `@MockitoBean` manages **a mock bean placed into the Spring ApplicationContext** so container-created beans receive the replacement dependency. When only testing logic, prefer `@Mock` and manual constructor injection. When verifying wiring or Spring context behavior, use bean overrides at the right scope, declare just enough stubbing, and do not treat a mock bean as proof that the real adapter works.
